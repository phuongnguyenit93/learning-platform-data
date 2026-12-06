# Receive–Process–Forward Transactions in the Same JMS Session

> **Chapter:** Acknowledgments and Transactions  
> **Context:** A Java application reads a message from an input queue on ActiveMQ Classic or Artemis, transforms its content, and sends it to a downstream queue. The goal is to guarantee **there is no state of "received without sending" or "sent without acknowledging input"** when the work consists solely of JMS operations belonging to **the same local transaction**. Examples use Java 17, `jakarta.jms`, and a broker with persistence enabled.

## 1. The Invariant to Uphold

Suppose an order intake pipeline:

```text
orders.received  ──▶  [Java validation worker]  ──▶  orders.validated
                               │
                               └──▶ orders.rejected (invalid data)
```

For each source message, the valid outcome is **one of two states**:

1. **Commit:** the source message is acknowledged as consumed, and the result message is sent to the target queue in the same transaction.
2. **Rollback:** the source message is not acknowledged as consumed and may be redelivered; none of that transaction's output messages **are published**.

If processing determines the payload is **permanently invalid** (for example, empty content), the worker can send a rejection record to `orders.rejected` **and then commit**. That is an intentional business decision, distinct from rolling back when the system hits a transient failure.

| Transaction Outcome | `orders.received` | `orders.validated` or `orders.rejected` |
|---|---|---|
| `commit()` succeeds | Input is acknowledged/removed from pending state | Corresponding output is published |
| `rollback()` succeeds | Input is restored for redelivery, per broker policy | Sends made in the transaction are discarded |
| Worker dies before commit, transaction uncommitted | Broker recovers input when connection/session is lost | No output from the uncommitted transaction |
| Connection lost **during** commit | **Cannot conclude** from client alone | **Cannot conclude**; reconciliation required |

**Limitation:** JMS local transaction atomicity only covers send/receive operations belonging to **one `Session`** managed by a single provider/broker. It does not automatically cover an `UPDATE` in PostgreSQL, a REST API call, or sends across two independent `ConnectionFactory` instances.

## 2. Mechanism: One Session Holds Both Receive and Send

According to Jakarta Messaging, a transacted Session groups **received messages** and **sent messages** into one atomic unit of work. The broker does not consider the source message fully acknowledged and does not allow others to consume the output until the transaction commits. `commit()` or `rollback()` ends the current transaction and **automatically starts the next transaction** on the Session.

```text
JMS Connection
└── Session(SESSION_TRANSACTED) ── TX #41
    ├── MessageConsumer.receive(orders.received)
    │   └── input = order-981
    ├── process/validate (local computation, no external side effects)
    ├── MessageProducer.send(orders.validated, normalized-order-981)
    └── session.commit()
         ├── ACK input order-981
         └── publish output normalized-order-981
              ↓
         TX #42 starts automatically
```

The critical point is not **sharing a Connection**, but **sharing a Session**. Each Session has an independent transaction even when created from the same Connection:

```java
// NOT ATOMIC if using two separate transacted sessions.
Session inputSession  = connection.createSession(Session.SESSION_TRANSACTED);
Session outputSession = connection.createSession(Session.SESSION_TRANSACTED);

// inputSession receives input; outputSession sends output.
// outputSession.commit() and inputSession.commit() are TWO separate steps.
// If the process dies between the two steps, one side committed and the other did not.
```

Similarly, two `JMSContext` instances created independently via `createContext(SESSION_TRANSACTED)` **do not** share a transaction. When atomic receive–process–forward is desired, all involved `MessageConsumer` and `MessageProducer` instances must be created from **one transacted Session**.

### Role of Each API

| API | Behavior in a Transacted Session |
|---|---|
| `connection.createSession(Session.SESSION_TRANSACTED)` | Creates a local transaction; replaces legacy `createSession(true, Session.SESSION_TRANSACTED)` |
| `session.createConsumer(input)` and `session.createProducer(output)` | Same Session => same transaction |
| `consumer.receive(...)` | Places received message into uncommitted input set |
| `producer.send(message)` | Places message into transaction's output set; **send returning does not mean output is committed** |
| `session.commit()` | Atomically acknowledges input and publishes output per provider contract |
| `session.rollback()` | Reverts receives and discards uncommitted sends |
| `message.acknowledge()` | Not used to replace commit on a transacted Session |
| `session.close()` with an uncommitted transaction open | Provider must roll back the open transaction |

In Java SE, `SESSION_TRANSACTED` mode means acknowledgment modes such as `AUTO_ACKNOWLEDGE` or `CLIENT_ACKNOWLEDGE` no longer govern input acknowledgment: **the transaction commit itself** decides.

## 3. Java Code: One Local Transaction for the Entire Pipeline

This example uses a `ConnectionFactory` supplied by the wiring layer. The worker body calls no Classic/Artemis classes, only `jakarta.jms`. The program processes **one message per transaction**, making reconciliation easy and limiting how long uncommitted messages are held.

### 3.1. Complete Worker

**`ReceiveProcessForward.java`:**

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import jakarta.jms.TransactionRolledBackException;

import java.util.Locale;

public final class ReceiveProcessForward {
    public enum Outcome { NO_MESSAGE, FORWARDED, REJECTED }

    // Commit may have occurred on the broker even if the client received no response.
    public static final class CommitInDoubtException extends RuntimeException {
        public CommitInDoubtException(String messageId, JMSException cause) {
            super("Commit outcome unknown; sourceMessageId=" + messageId, cause);
        }
    }

    private ReceiveProcessForward() {}

    public static Outcome processOne(
            ConnectionFactory factory,
            String user,
            String password,
            boolean injectFailureBeforeCommit) throws JMSException {

        try (Connection connection = factory.createConnection(user, password);
             Session session = connection.createSession(Session.SESSION_TRANSACTED)) {

            Queue input = session.createQueue("orders.received");
            Queue validated = session.createQueue("orders.validated");
            Queue rejected = session.createQueue("orders.rejected");

            // ALL producer/consumer instances share ONE transacted Session.
            try (MessageConsumer consumer = session.createConsumer(input);
                 MessageProducer validProducer = session.createProducer(validated);
                 MessageProducer rejectProducer = session.createProducer(rejected)) {

                validProducer.setDeliveryMode(DeliveryMode.PERSISTENT);
                rejectProducer.setDeliveryMode(DeliveryMode.PERSISTENT);
                connection.start(); // Required for receive() in traditional JMS API.

                Message received = consumer.receive(3000);
                if (received == null) {
                    return Outcome.NO_MESSAGE;
                    // No send/receive to commit; close handles cleanup.
                }

                String sourceId = received.getJMSMessageID();
                Outcome outcome;
                try {
                    String raw = received instanceof TextMessage
                            ? ((TextMessage) received).getText() : null;

                    if (raw == null || raw.isBlank()) {
                        // Permanent data error: send rejection result and COMMIT
                        // to avoid rolling back into an infinite loop.
                        TextMessage rejection = session.createTextMessage(
                            "Invalid order payload: empty or not TextMessage");
                        rejection.setStringProperty("sourceMessageId",
                            sourceId == null ? "unknown" : sourceId);
                        rejectProducer.send(rejection);
                        outcome = Outcome.REJECTED;
                    } else {
                        // Pure in-memory illustrative transformation.
                        String normalized = raw.strip().toUpperCase(Locale.ROOT);
                        TextMessage output = session.createTextMessage(normalized);
                        output.setStringProperty("sourceMessageId",
                            sourceId == null ? "unknown" : sourceId);

                        String orderId = received.getStringProperty("orderId");
                        if (orderId != null) {
                            output.setStringProperty("orderId", orderId);
                        }
                        validProducer.send(output);
                        outcome = Outcome.FORWARDED;
                    }

                    // Fault injection: intentionally fail AFTER SEND but BEFORE COMMIT.
                    if (injectFailureBeforeCommit) {
                        throw new IllegalStateException("test: fail before commit");
                    }
                } catch (JMSException | RuntimeException processingFailure) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackFailure) {
                        processingFailure.addSuppressed(rollbackFailure);
                    }
                    throw processingFailure;
                }

                // Intentionally place commit OUTSIDE the normal processing catch block.
                // A network error here may be COMMIT IN-DOUBT and must not
                // be assumed to be a guaranteed rollback.
                try {
                    session.commit();
                    return outcome;
                } catch (TransactionRolledBackException knownRollback) {
                    // JMS spec confirms the transaction rolled back.
                    // Caller can retry per redelivery policy.
                    throw knownRollback;
                } catch (JMSException commitFailure) {
                    throw new CommitInDoubtException(sourceId, commitFailure);
                }
            }
        }
    }
}
```

**Why Is It Structured This Way?**

1. `Session.SESSION_TRANSACTED` appears **once**, and that same Session creates the consumer and both producers. Whether sending to `orders.validated` or `orders.rejected`, acknowledging the input happens only on `session.commit()`.
2. When `validProducer.send(output)` runs and `injectFailureBeforeCommit=true`, `session.rollback()` reverts **both** the input receive and the output send. The input is not lost simply because `receive()` was called.
3. On a permanent payload error, the worker does not roll back infinitely; instead it creates a rejection message **in the same transaction** and commits; the input is not consumed before its replacement outcome exists.
4. When the provider throws `TransactionRolledBackException`, the worker preserves the confirmed rollback signal. On **other commit errors with unknown outcome**, do not silently retry on the same Session: the broker may have committed while the response was lost. The worker throws `CommitInDoubtException` so the coordinator can reconcile and recover the connection.
5. `try-with-resources` closes producer/consumer/session/connection even on exception. It is not proof that a transaction reporting `IN_DOUBT` rolled back; closing only rolls back **transactions not yet committed on the broker**.

> **Do not place** DB writes, card charges, external API calls, or file writes with side effects inside `normalized = ...` assuming they roll back along with JMS. Any external side effect outside the broker requires additional transactional protocols or idempotency mechanisms.

### 3.2. Choosing a Provider Matching the Broker

With Java 17 + `jakarta.jms`, choose **one provider** per application:

| Broker | Maven Dependency | Example Factory | Wire Protocol |
|---|---|---|---|
| ActiveMQ Classic 6.4.x | `org.apache.activemq:activemq-client:6.4.0` | `new org.apache.activemq.ActiveMQConnectionFactory("tcp://localhost:61616")` | OpenWire |
| Artemis 2.57.0 | `org.apache.artemis:artemis-jakarta-client:2.57.0` | `new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory("tcp://localhost:61616")` | Core |

Wiring example for **Classic**:

```java
import jakarta.jms.ConnectionFactory;

ConnectionFactory factory = new org.apache.activemq.ActiveMQConnectionFactory(
    "tcp://127.0.0.1:61616");

ReceiveProcessForward.Outcome outcome =
    ReceiveProcessForward.processOne(factory, user, password, false);
System.out.println(outcome);
```

Wiring example for **Artemis** (run in a separate application):

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
try {
    ReceiveProcessForward.Outcome outcome =
        ReceiveProcessForward.processOne(factory, user, password, false);
    System.out.println(outcome);
} finally {
    factory.close(); // close Artemis factory created by the application
}
```

These wiring snippets live in a method where `user`/`password` variables are supplied from a trusted secret source. Classic 5.x typically uses `javax.jms` in its traditional artifact; do not mix `javax.jms.Session` with `jakarta.jms.Session`. Connection URIs and credentials must match the running broker's transport listener and authorization rules.

In production code, factories/connections can be reused across a worker's lifecycle or through a bounded pool, rather than recreated per message. **The mandatory invariant remains that each processing stream uses its own Session and never shares one Session concurrently across multiple threads.**

## 4. Timeline: Rollback Does Not Mean Sending Twice

An observer might see `producer.send(output)` executed and worry that output exists when processing fails. On a transacted Session, that operation is **staged in the transaction**, not yet effective as a committed output.

```text
Time            Session T                    orders.received   orders.validated
--------------------------------------------------------------------------------
t0              receive(input A)             A in-flight       empty
t1              send(output A')              A unacked         A' not visible
t2              processing fails, rollback() A redeliverable   empty
t3              re-receive A (new TX)        A in-flight       empty
t4              send(output A')              A unacked         A' not visible
t5              commit() succeeds            A acked           A' visible
```

The worker logs show `send` called **twice**, yet after rollback and normal commit, the broker publishes output only from the **committed transaction**. Do not confuse a “send called” log with “output delivered”.

**Subtlety:** if one transaction receives **two messages** and sends **three messages**, and then rolls back, all two receives and three sends are reverted together. A transaction is Session-scoped, not automatically per-message. Using one input per transaction aids traceability and avoids rolling back a whole batch if one item fails.

## 5. Two Scenarios That Cause Design Bugs

### 5.1. Two Independent Sessions or Two JMSContexts

```java
// Wrong if expecting receive and forward to be atomic.
try (Connection connection = factory.createConnection(user, password);
     Session receiveSession = connection.createSession(Session.SESSION_TRANSACTED);
     Session sendSession = connection.createSession(Session.SESSION_TRANSACTED)) {
    // receiveSession receives message A.
    // sendSession sends A' and calls sendSession.commit().
    // Before receiveSession.commit(), worker dies => A is unacked, A' is sent.
}
```

**Sharing a Connection does not create a shared local transaction.** Switch to a single Session, or if truly spanning multiple resource managers, use JTA/XA with an appropriate coordinator.

### 5.2. Sending Then Waiting for Reply Before Commit in the Same Transaction

```java
// Invalid: request is uncommitted so responder cannot see it yet.
Message request = session.createTextMessage("validate me");
producer.send(request);
Message reply = replyConsumer.receive(5000);  // likely to time out
session.commit();                              // too late
```

A responder outside the transaction will **not receive the request before commit**, so waiting for a reply before committing creates a deadlock/wait loop. For request/reply, split transaction boundaries: commit publishing the request first, then open a transaction to receive the reply; or use an asynchronous workflow/Saga pattern.

### 5.3. Sending to a Different Broker

`orders.received` on broker A and `orders.validated` on broker B **cannot** be automatically bundled into a single local JMS Session on A. A client cannot create a producer for `ConnectionFactory` B from Session A and treat them as the same transaction. Nor should bridges/clusters be assumed to provide atomic cross-broker transactions by default; read and test the guarantees of your specific topology.

If you need atomic **DB + JMS** changes, consider transactional outbox + idempotent consumer; if true atomic commit across XA-capable resources is required, use JTA/XA and configure recovery. XA carries different costs, operations, and limitations from a local Session and is not enabled merely by passing `SESSION_TRANSACTED`.

## 6. Deployment Conditions on ActiveMQ Classic and Artemis

Examples use persistent queues. Both brokers have different implementations while adhering to JMS local transaction semantics.

| Topic | Classic | Artemis |
|---|---|---|
| Local transaction management | Broker receives send/ACK commands carrying a transaction ID; `TransactionStore` holds them until commit or rollback | Broker processes sends/ACKs as a local transaction on the session; commit/rollback is confirmed over the protocol |
| Durability after commit | Depends on broker `persistent=true`, message `PERSISTENT`, and persistence adapter (e.g., KahaDB) | With durable messages/queues and `journal-sync-transactional=true`, broker syncs the transaction journal before returning commit confirmation |
| Input redelivery after rollback | Classic client/broker redelivery policy, backoff, retry limits | `address-settings`: `redelivery-delay`, `max-delivery-attempts`, dead-letter address |
| Operational checks | JMX queue size, in-flight, enqueue/dequeue, transaction logs | Management/JMX, queue delivering count, journal/error logs |
| Connection drop on commit | Outcome may be unknown if response is lost | Some failover branches clearly report rollback, but losing response during commit can still be in-doubt |

**Artemis — verify durability in `broker.xml` (inside the existing `<core>` block):**

```xml
<!-- Illustrative config; do not add a duplicate <core> in the file. -->
<journal-sync-transactional>true</journal-sync-transactional>
```

This is the common default per Artemis documentation; do not set it to `false` for throughput if transactions must survive crashes. You must also use durable queues and `DeliveryMode.PERSISTENT` messages, and ensure storage itself is genuinely durable in your deployment model.

**Classic — minimal check:**

```xml
<!-- Excerpt of broker attributes already in conf/activemq.xml. -->
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-lab"
        persistent="true">
    <!-- persistenceAdapter (e.g. KahaDB) must be configured properly. -->
</broker>
```

This snippet **is not a complete Classic config file**; do not delete existing transport, security, or persistence elements to replace them. Persistence configuration alone also does not extend local JMS transactions to cover a business database.

### 6.1. Rollback, Delay, and DLQ Apply Only to *Input*

If the transaction rolls back, the source message may be redelivered per broker policy. Once allowed delivery attempts are exceeded, DLQ policy can move the **input** to a dead-letter destination; that is an operational mechanism distinct from the application intentionally sending a **rejection event** and committing.

- `orders.rejected` in this example is a **business outcome** for permanently malformed data, sent and committed by the worker in its Session.
- DLQ is a **broker mechanism** for messages that fail processing across delivery attempts per policy.
- Do not mix both result types into a single queue without clearly defining semantics, schemas, and retry/replay ownership.

There is no need to call `message.acknowledge()` on the input after sending the output: `session.commit()` already performs the input acknowledgment.

## 7. Handling Errors at the Right Point, Especially Commit Errors

| Where Did the Error Occur? | Default Decision | Reason |
|---|---|---|
| Input data permanently invalid | Send rejection event **in the Session**, then commit | Avoid repeating an input that can never be processed |
| Logic/transform or dependency error before commit | `rollback()` and let redelivery/backoff handle it | No output has been published |
| `producer.send` error before commit | Attempt Session rollback; if session state is uncertain, close connection and raise error | Transaction has not committed successfully; do not treat individual sends as independent |
| `session.commit()` succeeds | Record `COMMITTED` | Input ACK and output travel in the same transaction |
| `session.commit()` throws explicit `TransactionRolledBackException` | Record provider-confirmed rollback, prepare retry per policy | Provider reported the transaction rolled back |
| `session.commit()` connection drop/timeout/inconclusive exception | Record `IN_DOUBT`, stop broken Session, and reconcile | Commit may have succeeded while ACK back to client was lost |

**Why doesn't `rollback()` in `catch(commitFailure)` resolve in-doubt?** If the broker already committed and only the response was lost, a subsequent rollback request cannot undo a finished transaction. Do not log “rollback success => output does not exist” after a commit timeout.

The application should attach an **immutable business ID** to inputs and propagate it to outputs, such as `orderId`/`eventId`. When downstream consumers receive output, they need **idempotency** for side effects outside JMS. In an uncertain commit situation, use the event ID and broker/consumer logs to reconcile before manual replay; avoid creating a new event with a new ID.

### 7.1. Why Workers Should Not Do Slow Work Inside a Transaction

Holding an input in a transaction too long causes:

- Message stays in-flight, unavailable to other consumers.
- Multi-message transactions consume memory, hold broker resources, and lengthen commit time.
- When a process dies, many inputs/outputs must roll back together.
- Failover or network timeouts make `IN_DOUBT`/retry rates harder to manage.

Therefore, keep local processing brief, set appropriate receive/dependency timeouts, and **do not make HTTP/DB calls with side effects** before commit unless designed with idempotency. If long-running work is needed (e.g., generating PDFs, calling AI models, payment processing), split into stages using outbox/workflow patterns instead of keeping a JMS transaction open for minutes.

## 8. Hands-On Verification of Each State

Prepare two target queues `orders.validated`, `orders.rejected` and one source queue `orders.received` on the same Classic/Artemis broker. Use a lab broker, not queues with real data. Ensure ACLs allow reading the source and sending to both targets.

### 8.1. Seed Input Using a Separate Transaction

The snippet below creates **one durable input message**. This is **a separate transaction** to stage test data and does not participate in the worker's processing transaction:

```java
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

public final class SeedOrder {
    public static void enqueue(
            ConnectionFactory factory, String user, String password,
            String orderId, String body) throws Exception {
        try (Connection connection = factory.createConnection(user, password);
             Session session = connection.createSession(Session.SESSION_TRANSACTED)) {
            Queue input = session.createQueue("orders.received");
            try (MessageProducer producer = session.createProducer(input)) {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                TextMessage message = session.createTextMessage(body);
                message.setStringProperty("orderId", orderId);
                producer.send(message);
                session.commit();  // input can now be received by the worker
            }
        }
    }
}
```

### 8.2. Three Core Test Cases

| Test | Setup and Worker Invocation | What Must Be Observed |
|---|---|---|
| **A — commit succeeds** | Seed `order-981` with body `hello`; `processOne(factory,u,p,false)` | Returns `FORWARDED`; source no longer has that input, target has exact message `HELLO` with `orderId=order-981` |
| **B — rollback after send** | Seed `order-982` with body `retry me`; call `processOne(factory,u,p,true)` and catch `IllegalStateException` | Output `RETRY ME` **does not appear**; input is eligible for redelivery. Call `processOne(factory,u,p,false)` again to commit once |
| **C — invalid data** | Seed `order-983` with empty body; `processOne(factory,u,p,false)` | Returns `REJECTED`; input is ACKed; `orders.rejected` has error message, `orders.validated` has no message from `order-983` |

Non-consuming verification tips:

- Use JMX or the management console to read pending message counts per queue; inspect IDs and properties via `QueueBrowser`.
- An input's `JMSMessageID` is stable across normal redeliveries; use `orderId` or business correlation IDs to compare messages before/after.
- To avoid interference, run on empty lab queues with only **one worker/consumer** during testing. After rollback there may be a redelivery delay; wait per policy before checking.
- Do not confirm solely via `QueueSize=0`: messages may be in-flight or taken by another consumer; check the output side too.

**Suggested Artemis config for rollback testing** (add inside existing `<address-settings>`):

```xml
<address-setting match="orders.received">
    <redelivery-delay>1000</redelivery-delay>
    <max-delivery-attempts>10</max-delivery-attempts>
</address-setting>
```

For Classic, redelivery policy can be configured on the client/broker depending on version; do not copy Artemis `address-setting` XML into `activemq.xml`. This test only needs one clean rollback and does not require complex DLQ configuration.

### 8.3. Additional Fault Injection: Network Drop Right at Commit

To test the **`IN_DOUBT`** branch, you need a network proxy or fault-injection mechanism between Java and the broker that can sever the response path after the commit request reaches the broker. A random `docker stop` **does not guarantee** hitting this exact window.

A test run can yield:

- Broker **did not commit**: input returns, no output.
- Broker **committed but response was lost**: input is ACKed, output exists.

**Both outcomes are valid** from the client's viewpoint when an exception occurs between commit and response. Collect message IDs, timestamps, transaction logs, queue states, and output `orderId` for reconciliation. If the provider returns a specialized exception confirming transaction rollback (e.g., an Artemis failover branch), classify it specifically per the provider's contract; do not lump all commit errors into one conclusion.

## 9. Completion Criteria and Applicability Limits

An implementation meets the requirements for **receive–process–forward in the same JMS Session** when:

1. Input consumer and all output producers are created by **the same transacted Session**.
2. The success path marks DONE only after `session.commit()`; never after `receive()` or `send()`.
3. Errors before commit trigger rollback; verified that input can be redelivered and uncommitted output is not visible.
4. Permanently malformed data is handled intentionally with a rejection event + commit, distinct from transient errors.
5. Network errors during commit are handled as `IN_DOUBT` unless the provider gives clear rollback proof; do not arbitrarily retry creating new side effects.
6. The Session is not shared concurrently across multiple threads, and non-JMS resources are not implicitly assumed covered.

**Conclusion:** With one broker and one transacted `Session`, this pattern bundles consuming input and publishing output into **a single local JMS transaction**. It is a strong tool for message transformation steps between queues/topics on the same provider; it **is not** synonymous with distributed transactions or exactly-once guarantees for all system side effects.

## References

1. [Jakarta Messaging 3.1 Specification — Session transactions](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): `commit`, `rollback`, acknowledgment, and same-Session input/output transactions.
2. [Jakarta EE Tutorial — JMS Concepts](https://jakarta.ee/learn/jakartaee-tutorial/current/messaging/jms-concepts/jms-concepts.html): transacted `JMSContext`, warning on request/reply before commit, and container-managed differences.
3. [Jakarta Messaging — Connection.createSession API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/connection): `SESSION_TRANSACTED` in Java SE and Jakarta EE/JTA limitations.
4. [ActiveMQ Classic — How Do Transactions Work](https://activemq.apache.org/components/classic/documentation/how-do-transactions-work): TransactionStore and buffering of sends/ACKs prior to commit.
5. [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): rollback, redelivery, and Classic policies.
6. [Apache Artemis — Guarantees of Sends and Commits](https://artemis.apache.org/components/artemis/documentation/latest/send-guarantees.html): `journal-sync-transactional` and durability after commit confirmation.
7. [Apache Artemis — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html): failover handling in transactions, specialized rollback, and commit in-doubt.
8. [Apache Artemis — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): delayed redelivery upon rollback.

# Session.recover and Redelivery in Non-Transacted Sessions

> **Chapter:** Acknowledgments and Transactions  
> **Scope:** Java JMS clients working with Apache ActiveMQ Classic or Apache ActiveMQ Artemis; focuses on `Session.recover()` in **non-transacted sessions** (`transacted=false`).

## 1. The Problem to Solve: Received but Unable to Acknowledge Yet

Suppose `payment-worker` receives a `PaymentRequested` message from a queue. The worker inspects the payload and discovers a downstream dependency is temporarily failing. If the message **has not been ACKed yet**, the worker can ask the JMS provider **to recover the session's delivery stream**, giving delivered-but-unacknowledged messages a chance to be redelivered.

In JMS, the corresponding operation is:

```java
session.recover();
```

**Exact definition:** `Session.recover()` stops the session's message delivery during recovery and restarts delivery from **the oldest delivered-but-unacknowledged message** in that session. Messages still missing an ACK are **redelivered**, with the appropriate redelivery indicator. This is a recovery operation on an **active session**; it is not calling `producer.send()` again, does not create a new business message, and does not reverse an ACK that has already been accepted.

For example, a consumer using `CLIENT_ACKNOWLEDGE`:

```text
Queue:      M1  M2  M3
                 |
Consumer:  receives M1 -> ACK M1
           receives M2 -> unacked
           receives M3 -> unacked
                 |
           session.recover()
                 |
Broker:    redelivers M2, M3
           DOES NOT redeliver M1 due to recover (already ACKed)
```

This outcome assumes no expiry, selector, priority, competing consumer, or other policy alters delivery order. The lab below uses a dedicated queue to verify this case.

## 2. Conditions for `recover()` to Actually Take Effect

### 2.1. The Session Must Be Non-Transacted

This method is only for a `Session` created with `transacted=false`:

```java
Session s = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
s.recover(); // Valid for a non-transacted session.
```

Conversely:

```java
Session tx = connection.createSession(
        true, Session.SESSION_TRANSACTED);

// Do not call tx.recover(): transacted sessions use commit/rollback.
tx.rollback();
```

If you call `recover()` on a transacted session, the JMS API specifies throwing `javax.jms.IllegalStateException` (a subclass of `JMSException`). In a transacted session, `rollback()` is the mechanism for aborting the transaction's receives/sends.

### 2.2. Effect Depends on the ACK Mode

| Mode in Non-Transacted Session | ACK Point | What Can `recover()` Replay? | Suitable as an Explicit Retry Example? |
|---|---|---|---|
| `CLIENT_ACKNOWLEDGE` | Application explicitly calls `message.acknowledge()` | Messages **delivered in the session but not yet ACKed** | **Yes**; clear ACK boundary |
| `AUTO_ACKNOWLEDGE` + synchronous `receive()` | Provider auto-acknowledges when `receive()` returns successfully per JMS semantics | Auto-ACKed messages are usually **no longer available** to recover | **No**, do not use expecting business error retry after `receive()` |
| `AUTO_ACKNOWLEDGE` + `MessageListener` | Provider acknowledges when callback completes successfully per JMS semantics | Outcome depends on callback completion timing and exception/recovery rules | Must be tested; avoid assuming same behavior as `receive()` |
| `DUPS_OK_ACKNOWLEDGE` | Provider may ACK lazily/periodically | Deliveries **not yet actually ACKed** at recover time | May produce duplicates; scope is not deterministic like CLIENT_ACK |
| `SESSION_TRANSACTED` | Transaction uses `commit()/rollback()` | `recover()` is invalid | Use `rollback()` |

**Key takeaway:** `recover()` is not a “retry any message ever read” button. It only affects **unacked deliveries in the session**, governed by the session's acknowledgment mode.

### 2.3. Scope Is Session-Wide

A single `Session` can create multiple consumers. If consumers A and B share **the same session**, `recover()` applies to unacked messages delivered within that session, not solely the message whose callback/function saw an error.

Similarly, in `CLIENT_ACKNOWLEDGE`, `message.acknowledge()` normally acknowledges **all messages consumed in the session** up to the time of the call, not just the instance on which it was invoked.

Therefore, when each task group needs independent ACK/retry decisions, consider using **a separate session per processing stream**. A JMS `Session` is also designed for sequential use, not concurrent sharing across multiple threads.

## 3. How a `recover()` Call Unfolds

```mermaid
sequenceDiagram
    participant B as Broker
    participant S as JMS Session CLIENT_ACKNOWLEDGE
    participant H as Business Handler
    B->>S: Dispatch M1
    S->>H: Receive M1
    H-->>S: Processing succeeds
    S-->>B: ACK M1
    B->>S: Dispatch M2
    S->>H: Receive M2
    H-->>S: Processing fails
    H->>S: session.recover()
    Note over S: Recover unacked deliveries
    B->>S: Redeliver M2
    S->>H: M2, JMSRedelivered=true
    H-->>S: Processing succeeds
    S-->>B: ACK M2
```

Steps to distinguish:

1. **Message is dispatched:** Broker sends the message to the JMS client. It may sit in the prefetch buffer before the business handler processes it.
2. **Application consumes:** `receive()` or `onMessage()` receives the delivery. With `CLIENT_ACKNOWLEDGE`, reception does not finish delivery responsibility.
3. **Application calls `recover()`:** Session restarts unacked delivery flow; provider coordinates with broker and retry configuration.
4. **Redelivery:** Message may return with `JMSRedelivered=true`; `JMSXDeliveryCount` may help observe delivery attempts depending on version/client.
5. **ACK after successful processing:** Only then is the queue/subscription copy acknowledged.

**Distinguish two layers:**

- **JMS semantics** stipulate that unacked messages are redelivered upon recover.
- **Broker/client implementation** determines prefetch buffer details, re-dispatch timing, retry delay, delivery counting, multi-consumer interaction, and when messages move to DLQ.

Do not treat `recover()` as a guarantee of “redelivered in exactly 1 second” or “guaranteed to return to the exact same consumer” without verifying the active policies.

## 4. Java Hands-On: ACK M1, Recover M2/M3, Then ACK Again

We use **one dedicated queue**, a single consumer, and **non-transacted `CLIENT_ACKNOWLEDGE`** so the boundary is easy to see. The producer also uses a non-transacted session; the experiment focuses on consumer `recover()` semantics.

### 4.1. Dependencies and Prerequisites

The example uses the ActiveMQ Classic JMS client speaking OpenWire:

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The application can connect to **ActiveMQ Classic** or **Artemis with an OpenWire acceptor**, using the actual port (e.g., `tcp://localhost:61616`). Permissions to create queues, send, and receive are required. For brokers requiring authentication, the program reads `BROKER_USER` and `BROKER_PASSWORD` from the environment. Pick a dependency supported by your project; `javax.jms` in this example is not the `jakarta.jms` namespace.

### 4.2. Complete Code

Create `SessionRecoverDemo.java`:

```java
import java.util.UUID;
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

public final class SessionRecoverDemo {

    public static void main(String[] args) throws JMSException {
        String url = args.length > 0
                ? args[0] : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection = user == null || user.isEmpty()
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            Session sendSession = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            Session receiveSession = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);

            try {
                String queueName = "demo.recover." + UUID.randomUUID();
                Queue sendQueue = sendSession.createQueue(queueName);
                Queue receiveQueue = receiveSession.createQueue(queueName);

                MessageProducer producer =
                        sendSession.createProducer(sendQueue);
                MessageConsumer consumer =
                        receiveSession.createConsumer(receiveQueue);

                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    send(producer, sendSession, "M1");
                    send(producer, sendSession, "M2");
                    send(producer, sendSession, "M3");

                    connection.start();

                    // M1 is ACKed: subsequent recover cannot undo this.
                    Message m1 = required(consumer.receive(5000), "M1");
                    expectEvent(m1, "M1");
                    trace("first", m1);
                    m1.acknowledge();

                    // M2 and M3 are consumed but unacked.
                    Message m2 = required(consumer.receive(5000), "M2");
                    Message m3 = required(consumer.receive(5000), "M3");
                    expectEvent(m2, "M2");
                    expectEvent(m3, "M3");
                    trace("before recover", m2);
                    trace("before recover", m3);

                    receiveSession.recover(); // Non-transacted only.

                    // M2/M3 are the two remaining unacknowledged messages.
                    Message again2 =
                            required(consumer.receive(10000), "M2 replay");
                    Message again3 =
                            required(consumer.receive(10000), "M3 replay");
                    expectEvent(again2, "M2");
                    expectEvent(again3, "M3");
                    trace("after recover", again2);
                    trace("after recover", again3);

                    // CLIENT_ACKNOWLEDGE: ACKs all consumed
                    // unacked messages in the session, including M2 and M3.
                    again3.acknowledge();

                    Message extra = consumer.receive(1000);
                    if (extra != null) {
                        System.out.println("Unexpected remaining message: "
                                + extra.getJMSMessageID());
                    } else {
                        System.out.println("Queue test: no more deliveries");
                    }
                } finally {
                    try {
                        consumer.close();
                    } finally {
                        producer.close();
                    }
                }
            } finally {
                try {
                    receiveSession.close();
                } finally {
                    sendSession.close();
                }
            }
        } finally {
            connection.close();
        }
    }

    private static void send(
            MessageProducer producer, Session session, String eventId)
            throws JMSException {
        TextMessage m = session.createTextMessage(
                "PaymentRequested: " + eventId);
        m.setStringProperty("eventId", eventId);
        producer.send(m);
    }

    private static Message required(Message message, String label) {
        if (message == null) {
            throw new IllegalStateException(
                    "Timed out waiting for " + label);
        }
        return message;
    }

    private static void expectEvent(
            Message message, String expected) throws JMSException {
        String actual = message.getStringProperty("eventId");
        if (!expected.equals(actual)) {
            throw new IllegalStateException(
                    "Expected " + expected + ", got " + actual);
        }
    }

    private static void trace(String stage, Message m)
            throws JMSException {
        String count = "n/a";
        if (m.propertyExists("JMSXDeliveryCount")) {
            count = String.valueOf(
                    m.getIntProperty("JMSXDeliveryCount"));
        }
        System.out.printf(
                "%s eventId=%s redelivered=%s deliveryCount=%s%n",
                stage,
                m.getStringProperty("eventId"),
                m.getJMSRedelivered(),
                count);
    }
}
```

**Expected result on a clean test queue:** M1 is received and ACKed once; M2 and M3 are received before recover, then received again; each delivery after recover has `JMSRedelivered=true` per redelivery semantics. `JMSXDeliveryCount` typically increments on redelivery when supported by the provider, though exact values and increment timing should be checked against your broker/version.

Sample log (do not treat counts as fixed guarantees):

```text
first eventId=M1 redelivered=false deliveryCount=1
before recover eventId=M2 redelivered=false deliveryCount=1
before recover eventId=M3 redelivered=false deliveryCount=1
after recover eventId=M2 redelivered=true deliveryCount=2
after recover eventId=M3 redelivered=true deliveryCount=2
Queue test: no more deliveries
```

Because the queue is created with a UUID, each run uses a fresh name; in environments with a fixed queue or multiple consumers, results may differ due to stale backlog or competing consumption. The demo does not delete the server-side queue; use a test environment and clean up queues with admin tools once verified no messages need to be kept.

### 4.3. Why Not Set prefetch=1 in This Experiment?

The demo intentionally receives **M2 and M3 before ACKing** to prove recover handles multiple unacked deliveries. On a client/broker with **prefetch/credit equal to 1**, the second receive may not get M3 until M2 is ACKed, causing the experiment to time out.

Therefore, when running this example, keep prefetch large enough for the unacked messages (the ActiveMQ Classic client default usually suffices) or configure `>= 2` appropriate for your client/broker. **Do not** infer from a timeout that `recover()` is broken.

In production, large prefetch increases in-flight messages at the client, so configure it according to workload and processing time.

## 5. How `recover()` Differs from `rollback()`, `stop()/start()`, and Reconnect

| Operation | Scope and Conditions | Cancels Completed ACKs? | Key Outcome to Remember |
|---|---|---|---|
| `Session.recover()` | **Non-transacted** session; recovers unacked deliveries | **No** | Redelivers unacked messages delivered in the session |
| `Session.rollback()` | **Transacted** session | Cancels operations of the current transaction, not previously committed transactions | Rolls back receives/sends in the transaction |
| `Connection.stop()` | Connection; temporarily pauses delivery to consumers | **No** | Pauses delivery; by itself is not a redelivery command |
| `Connection.start()` | Connection; starts/resumes delivery | **No** | Resumes delivery; not a replay of full history |
| Closing/losing connection with unacked messages | The connection and its sessions/consumers | Does not undo effective ACKs | Broker handles incomplete deliveries and may redeliver to another consumer |

**Common misconception:** calling `recover()` after `receive()` returns in an `AUTO_ACKNOWLEDGE` session hoping the broker will resend the message after a database error. By then, auto-ACK may already be complete, leaving no unacked messages to recover. If ACK must depend on business outcome, use `CLIENT_ACKNOWLEDGE` or a transacted session as required.

### 5.1. Why Recover Does Not Replace Producer Retry

Suppose a producer calls `send()`, the network drops before receiving the response, and the producer does not know whether the broker accepted the message. This is the **uncertain send outcome** problem on the producer side. Consumer `Session.recover()` does not solve that; the producer needs a stable `eventId` and appropriate idempotent/outbox design.

`recover()` only concerns **redelivering unacked deliveries of a consuming session**.

## 6. Surprising Cases When Using `recover()`

### 6.1. AUTO_ACKNOWLEDGE After `receive()`

```java
Session s = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
Message message = consumer.receive(5000);

// Under JMS semantics, successful receive leads to auto-ACK.
// Business processing error below may happen after ACK.
writeToDatabase(message);

// At this point s.recover() does not reverse the completed ACK.
s.recover();
```

This snippet **illustrates sequence**, with `consumer` created from `s`. To control retries at the application level, use a mode permitting post-business ACK and design downstream deduplication.

### 6.2. CLIENT_ACKNOWLEDGE with Overly Broad ACK

```java
Message m1 = consumer.receive(5000);
Message m2 = consumer.receive(5000);

// If both belong to the same CLIENT_ACKNOWLEDGE session:
m2.acknowledge(); // ACKs both m1 and m2 consumed in the session.
session.recover(); // Cannot ask broker to redeliver m1.
```

If m1 has not finished business processing successfully and the application ACKs m2, it is easy to **lose automatic retry for m1**. When independent control per task is required, process and ACK sequentially one message at a time or separate sessions.

### 6.3. Multiple Consumers, Selectors, Priority, and Redelivery Delay

`recover()` restarts unacked delivery, but does not guarantee **identical** ordering across every receive when multiple consumers, priority, selectors, message expiration, scheduling, and redelivery delay are involved.

If a queue has consumers A and B, an unacked message from A may be redelivered by the broker to either A or B depending on policy and connection state. Do not write business logic depending on “after recover it will come back to this exact thread”.

### 6.4. `MessageListener` and Asynchronous Error Handling

With a listener, when the callback finishes affects automatic ACK. If using `CLIENT_ACKNOWLEDGE` and wanting to retry immediately inside a listener, understand the provider's rules for calling `recover()` from a callback: recovery effects typically only take effect after `onMessage()` exits.

Do not create a tight loop inside the callback calling `recover()` repeatedly or share a session across threads; this can cause a redelivery storm or block the receive thread. With a synchronous consumer, handling errors and deciding on recover inside a controlled loop is usually easier to reason about.

### 6.5. Repeated Recover on Unrecoverable Errors

If a message has an invalid schema or invalid business data, calling `recover()` and immediately reprocessing can create a **hot retry loop**. Distinguish:

- **Transient errors:** database overload, HTTP 503, dependency timeout; can be retried boundedly with backoff.
- **Permanent errors:** unsupported schema, missing required fields, rule violations that waiting cannot fix; require quarantine/DLQ or explicit business handling.

ActiveMQ Classic and Artemis have their own redelivery/poison message/DLQ policies; interaction with `recover()` and how delivery counts increment must be **tested on the actual version**. Do not assume every recover call equals exactly one broker counter step in all clients.

## 7. Applying in a Real Handler Without Repeating Side Effects

A synchronous processing loop can illustrate the intent:

```java
// Session was created with CLIENT_ACKNOWLEDGE.
while (running) {
    Message message = consumer.receive(1000);
    if (message == null) {
        continue;
    }

    try {
        // Must check eventId in DB for idempotency.
        processAndCommitBusinessData(message);
        message.acknowledge();
    } catch (TransientDependencyException transientError) {
        session.recover();
        // Avoid a hot retry loop; coordinate with broker policy
        // or add a bounded retry mechanism with delay.
    } catch (PermanentValidationException badData) {
        // Record/quarantine in a controlled way; decide to ACK or
        // route to DLQ per contract, do not recover infinitely.
        handleInvalidMessage(message, badData);
    }
}
```

**This is intentionally pseudocode:** `TransientDependencyException`, `PermanentValidationException`, `processAndCommitBusinessData`, and `handleInvalidMessage` are application components. `handleInvalidMessage` must explicitly decide ACK/quarantine per business rules; merely logging and continuing can leave the message stuck unacked or ACK it unintentionally.

### 7.1. Idempotency Remains Mandatory

A common scenario:

```text
1. Consumer reads M42 and updates the database.
2. Database commit succeeds.
3. Connection drops before the broker receives the ACK.
4. M42 is redelivered.
5. Another consumer sees M42 one more time.
```

`recover()` and redelivery provide **at-least-once processing** in many failure scenarios; they do not automatically guarantee exactly-once side effects. Use a stable business `eventId` and a unique constraint/inbox in **the same transaction as the business update**. When calling external payment/email APIs, consider an idempotency key on the target system.

### 7.2. With Topic Subscriptions

Session recover affects unacked deliveries of **the subscription belonging to that session**. A durable topic subscriber that has already ACKed a message is not forced to receive it again just because another subscription called recover. In Artemis, each subscription typically maps to a multicast queue; the ACK and redelivery state of that queue is independent of other subscriptions.

## 8. Testing and Debugging Observability

### 8.1. Short Test Matrix

| Test Case | Setup | Expectation |
|---|---|---|
| Unacked -> recover | CLIENT_ACKNOWLEDGE receives M1, no ACK, calls recover | M1 is redelivered; `JMSRedelivered` reflects repeated delivery |
| ACK before recover | ACK M1, receive M2 unacked, call recover | M1 is not recovered; M2 is redelivered |
| Two unacked messages | Receive M2/M3, call recover once | Both unacked messages are redelivered in the simple scenario |
| Sync AUTO_ACK | `receive()` succeeds then recover | Do not expect redelivery of auto-ACKed message |
| Transacted session | Call `recover()` | `IllegalStateException`; use `rollback()` |
| Small prefetch | Prefetch=1, try receiving two messages before ACK | Second receive may block/timeout; not a recover bug |
| Permanent data error | Always recover the same message | Risk of hot retry; test limit/backoff/DLQ |
| Crash before ACK | Kill consumer then reconnect | Unacked message may redeliver per broker policy |
| Multiple consumers on same queue | Consumer A recovers/fails, consumer B still active | No guarantee next delivery always goes to A |

### 8.2. Useful Logs and Metrics

For a message, record at least:

```text
eventId=payment-42
destination=payments.in
consumer=payment-worker-1
ackMode=CLIENT_ACKNOWLEDGE
action=receive|recover|acknowledge
jmsRedelivered=true|false
jmsxDeliveryCount=2
handlerResult=success|transient_error|permanent_error
```

This is a **log template**; not every provider supplies `JMSXDeliveryCount` under the same conditions. Do not log full sensitive payloads. Compare ready, in-flight/delivering, dispatched, acknowledged, redelivery, and DLQ counts according to your broker's metric definitions.

If `recover()` was called but the message is not received again, check in order:

1. Is the session genuinely **non-transacted**?
2. Is the consumer using `CLIENT_ACKNOWLEDGE`, or was the message auto-ACKed?
3. Did an earlier `acknowledge()` call acknowledge **all consumed messages** in the session?
4. Was the message affected by selector/expiry/priority/retry delay?
5. Is another consumer, prefetch buffer, or another session involved?
6. Does the broker still have the queue/subscription and valid consume permissions?
7. Do transport logs show the client/session lost connectivity during recover?

## 9. Applied Exercises

1. A consumer receives M1, ACKs M1, receives M2 without ACKing, and calls `recover()`. Which message must be considered for redelivery? Why?
2. Why does `recover()` not fix a business error occurring **after `receive()`** in AUTO_ACKNOWLEDGE?
3. Two consumers sharing one CLIENT_ACKNOWLEDGE session have received M1 and M2. The second consumer calls `acknowledge()` on M2. Is M1's delivery still unacked?
4. Distinguish `recover()`, `rollback()`, and `Connection.stop()` by scope and ACK state.
5. A worker frequently recovers due to invalid schemas. How would you design bounded retries and quarantine?
6. DB data committed before the JMS ACK was recorded by the broker. How do you prevent duplicate side effects when the message is redelivered?

## 10. References

- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — definitions of session recovery, acknowledgment modes, and message redelivery. When using `javax.jms`, consult the corresponding JMS 1.1/2.0 API.
- [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling) — Classic redelivery and poison message scenarios.
- [ActiveMQ Classic — What is the prefetch limit for?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for) — why messages may already be dispatched into the client buffer.
- [ActiveMQ Artemis — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html) — redelivery delay, delivery count, and DLQ.
- [ActiveMQ Artemis — Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html) — using JMS sessions and the Artemis client.

**Key takeaway:** `Session.recover()` is for **non-transacted sessions**, restarting delivery of **delivered-but-unacked messages in the session**. It does not revoke completed ACKs, does not replace `rollback()` of a transacted session, and does not solve producer retries. For reliable applications, pair proper ACK boundaries with idempotency and bounded redelivery policies.

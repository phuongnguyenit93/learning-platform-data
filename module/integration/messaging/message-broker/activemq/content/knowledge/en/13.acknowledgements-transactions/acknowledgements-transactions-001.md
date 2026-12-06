# AUTO_ACKNOWLEDGE and Acknowledgment Timing by Message Reception Method

> **Chapter:** Acknowledgments and Transactions  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis via Java/JMS. This lesson focuses on **automatic acknowledgment timing** when a consumer uses synchronous reception versus an asynchronous **MessageListener** callback; the consequences when business code throws an error; and how to verify behavior with the broker.

## 1. The Real Question Behind AUTO_ACKNOWLEDGE

Suppose a consumer reads a **ChargePayment** command and calls a payment service. When is the broker allowed to consider the message successfully received by the consumer?

With **Session.AUTO_ACKNOWLEDGE** (or **JMSContext.AUTO_ACKNOWLEDGE**) mode, the application **does not call message.acknowledge()** to acknowledge individual messages. The JMS provider determines the acknowledgment point based on **how the consumer receives the message**:

| Reception Method | Acknowledgment Point per JMS Contract | Consequence for Business Processing |
|---|---|---|
| **Synchronous:** MessageConsumer.receive(), receive(timeout), receiveNoWait() | After the **receive** call successfully returns a message to the application | Processing code **after** receive runs when the message has already been acknowledged at the JMS level |
| **Synchronous via Simplified API:** JMSConsumer.receive(), receiveBody(...) | Same: after the receive call returns successfully | An error after retrieving the body does not automatically undo the receipt |
| **Asynchronous:** MessageListener.onMessage(message) invoked by the JMS provider | When the **onMessage** callback completes and **returns successfully** | Work must actually finish **before the callback returns** if you want to tie it to the auto-ack point |

**The points defined above are logical points of the JMS API.** Wire-level ACKs, ACK batching, counter updates, or durable state writes on the broker may be optimized by the provider. Therefore, do not infer individual ACK frames or disk flushes from the exact moment a Java line executes.

What does not change whether using ActiveMQ Classic or Artemis:

- **AUTO_ACKNOWLEDGE only covers messaging-side acknowledgment**; it does not certify a database transaction or an external payment gateway.
- **There is no corresponding application rollback operation** in a non-transacted AUTO_ACKNOWLEDGE session.
- If the consumer or connection dies **before the acknowledgment point completes**, the broker may redeliver; redelivery timing depends on policy and provider.
- For errors inside a **MessageListener**, especially when the callback throws a **RuntimeException**, **do not assume every provider will definitely redeliver in the same way**. To explicitly control commit/rollback, use a transacted session and design for idempotency.

**Learning outcomes:** be able to draw the ACK position in both timelines; predict the consequences of errors before/after that point; and run experiments to distinguish a message that is **dispatched**, **acked**, and **business-completed**.

## 2. Timeline A: Synchronous Reception via receive()

The consumer calls **receive()** or **receive(timeout)** on a MessageConsumer and receives a Message.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant J as JMS Provider
    participant B as Broker
    participant DB as Database
    C->>J: receive(5000)
    J->>B: Receive / dispatch message when available
    B-->>J: Message M
    J-->>C: receive returns M successfully
    Note over C,J: AUTO_ACKNOWLEDGE: acknowledgment point of receive
    C->>DB: Start business processing
    DB-->>C: Error / timeout
    Note over C: Error after receive does not roll back ACK
~~~

Note the condition **“successfully returns a message”**:

- **receive()** waits until a message arrives or the connection/consumer is closed or an error occurs.
- **receive(5000)** waits up to approximately 5 seconds; if no message is available, it returns **null**. There is no message to ack.
- **receiveNoWait()** returns immediately; if there is no message, there is no ACK either.
- When a message is present, at the JMS level the automatic ACK is tied to the completed **receive** operation and does **not** wait for the subsequent block of application code to finish.

### 2.1. Example of an Error After receive

~~~java
import javax.jms.JMSContext;
import javax.jms.JMSConsumer;
import javax.jms.Message;
import javax.jms.Queue;

// factory is a ConnectionFactory compatible with the broker.
// Queue "lab.autoack.sync" has been provisioned on the test broker.
try (JMSContext ctx = factory.createContext(
        user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

    Queue queue = ctx.createQueue("lab.autoack.sync");
    JMSConsumer consumer = ctx.createConsumer(queue);

    Message message = consumer.receive(5000);
    if (message == null) {
        System.out.println("Queue is empty");
        return;
    }

    System.out.println("Received " + message.getJMSMessageID());

    // Error occurs AFTER receive has returned successfully.
    // It does not cause the provider to cancel the ACK in AUTO_ACKNOWLEDGE.
    throw new IllegalStateException("Database not responding");
}
~~~

Under normal running conditions with a properly functioning provider, **the message is already ACKed when receive returns**. Replacing the thrown exception with a business retry loop does not put the message back onto the queue either. If the process dies within a network failure window where the ACK has not yet been recorded by the broker, redelivery is still possible, but **you should not rely on that failure to design retries**.

### 2.2. Common Mistake with Synchronous Reception

~~~java
Message m = consumer.receive(5000);
if (m != null) {
    try {
        chargeCard(m);  // May fail.
    } catch (Exception e) {
        // False expectation: there is no AUTO_ACK mechanism to "leave the message"
        // just because processing code catches an error here.
        logError(e);
    }
}
~~~

If **chargeCard** fails after receive, the message may already be completed at the messaging layer. The application cannot simply **rethrow the exception** and expect the broker to know that a completed ACK needs to be rolled back.

**Design note:** AUTO_ACKNOWLEDGE + synchronous receive is an appropriate choice when losing automatic retry after reception **is acceptable**, or when the application has its own mechanism to persist work. For **payments, inventory changes, and tasks that cannot be dropped**, a more controlled acknowledgment strategy is needed.

## 3. Timeline B: Asynchronous Reception via MessageListener.onMessage()

When the JMS provider invokes a **MessageListener**, the application processes the message inside the callback. With AUTO_ACKNOWLEDGE, the logical acknowledgment point lies **after onMessage finishes normally**.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant J as JMS Provider
    participant L as MessageListener
    participant DB as Database
    B->>J: Dispatch message M
    J->>L: onMessage(M)
    L->>DB: Synchronous business processing
    DB-->>L: Success
    L-->>J: onMessage returns normally
    Note over J,B: AUTO_ACKNOWLEDGE: ACK for successful callback
    J->>B: ACK per provider mechanism
~~~

The essential difference from **receive()**: the processing **inside onMessage** sits before the logical ACK point. However, this is only meaningful if the callback **actually waits** for the processing work to complete.

### 3.1. Listener Processes Synchronously and Returns Successfully

~~~java
consumer.setMessageListener(message -> {
    try {
        // Perform business logic synchronously here.
        // Do not return before the required operations complete.
        processAndCommitBusinessResult(message);

        // When onMessage returns normally, the JMS provider
        // can perform AUTO_ACKNOWLEDGE.
    } catch (Exception e) {
        // Needs a verified error strategy;
        // see section 4 on exceptions and redelivery.
        throw new IllegalStateException("Processing failed", e);
    }
});
~~~

**What must be understood accurately:** a normal callback return is the signal the JMS provider uses to complete automatic acknowledgment. It **does not verify** that the application's database has committed; if **processAndCommitBusinessResult** merely offloads the work elsewhere and returns, the provider still sees the callback as successful.

### 3.2. “Fire-and-forget in the callback” Easily ACKs Too Early

~~~java
consumer.setMessageListener(message -> {
    executor.submit(() -> {
        // Runs later on another thread.
        updateDatabase(message);
    });

    // onMessage returns immediately:
    // AUTO_ACKNOWLEDGE may ACK before the task even starts.
});
~~~

Even if **executor.submit** succeeds, the task may fail, the process may crash, or the executor may be shut down. The broker does not know the outcome of the task because the callback has already returned.

If the work must finish before ACK:

- Finish the work and check the result **inside the callback** before returning; or
- Use an architecture with transactions/idempotency and explicit acknowledgment; or
- Durably persist the request into an inbox/database before the callback returns, then let another worker process it through a recoverable workflow.

Do not block the callback indefinitely if downstream is slow; set timeouts, bound concurrency, and clearly define the consequences after a timeout.

## 4. Listener Throws an Exception: How It Differs from Explicit Rollback

This is the part most easily over-assumed. With AUTO_ACKNOWLEDGE, **a callback throwing a RuntimeException does not turn the session into a transacted session**. The JMS provider detects that the callback terminated abnormally, but **redelivery / consumer suspension / logging behavior can differ across providers and configurations**.

| Outcome in onMessage | ACK Point under AUTO_ACKNOWLEDGE | What to Observe |
|---|---|---|
| Processing finishes, callback **returns normally** | Automatic ACK proceeds per listener semantics | Queue has no pending message left after ACK completes |
| Catches exception, **logs and returns** | Provider sees callback **succeeded** and may ACK the message | Failed message may lose its chance for retry |
| Throws **RuntimeException** out of callback | Not a successful callback; provider handles error per implementation/policy | Whether redelivery occurs, delay, delivery count, errors in broker log |
| Submits task to executor and returns | ACK may complete before task processes | Task failure does not automatically return the message to the queue |
| Commits DB then process crashes before listener ACK | Broker may redeliver the message | Idempotency needed so business side effects are not repeated |

### 4.1. Catching and Ignoring Exceptions Turns Failure into “Success”

~~~java
consumer.setMessageListener(message -> {
    try {
        writeToDatabase(message);
    } catch (RuntimeException ex) {
        logger.error("Cannot process", ex);
        // Not rethrown, no transaction:
        // callback finishes normally -> AUTO_ACK.
    }
});
~~~

This is a critical bug when the system expects messages to be redelivered during a temporary database outage. **Logging an error does not change the ACK state.**

### 4.2. Throwing an Exception Is Also Not a Reliable Retry Policy

~~~java
consumer.setMessageListener(message -> {
    validateAndProcess(message);
    // If validateAndProcess throws RuntimeException out:
    // behavior of the exact JMS provider and redelivery policy must be measured.
});
~~~

In real deployments, Classic and Artemis have their own **redelivery policy / delivery attempt / DLQ** mechanisms. How RuntimeException is handled also depends on the client, session, connection, and listener container framework. Therefore, do not write business requirements like **“just throw and the broker will definitely retry N times”** without verifying it.

**When guaranteed rollback at the JMS level is needed**, use **SESSION_TRANSACTED** and explicit **commit/rollback** (section 8). When business side effects must be guaranteed, add **inbox/idempotency** because a standalone JMS transaction does not span an external database.

## 5. ACK Point and Broker State Are Two Different Layers

**Logical ACK** is an API contract. On the broker side, the broker also manages **dispatched messages**, **in-flight/delivering**, **pending**, **dequeue/ack count**, and storage.

~~~text
Broker queue:
  [Pending message] -> [Dispatched / delivering] -> [Acknowledged / removed]

Consumer sync AUTO_ACK:
  receive returns Message
                 ^ Logical ACK point tied to successful receive
  business processing starts afterward

Consumer async AUTO_ACK:
  onMessage starts -> business processing -> onMessage returns
                                           ^ Logical ACK point
~~~

**Do not infer “messageCount = 0” means the database has finished updating.** The broker may have already dispatched the message to the client while the application is still processing; how each counter is calculated depends on the broker/version.

### 5.1. Client Prefetch and Optimized ACK

ActiveMQ Classic has a **prefetch** mechanism, and some client configurations can **optimize/batch ACKs**. Artemis has **consumer window/credit** and different dispatch mechanics. These affect how many messages the broker pushes in advance and when counter changes become visible.

Key points:

- **Dispatched** does not mean **acknowledged**.
- A message sitting in the client buffer may not yet have been handed to business code.
- Optimization settings can make **the time an ACK is sent over the network** differ from the logical API point.
- Do not use dashboard lag or ACK frame counts to redefine AUTO_ACKNOWLEDGE.

To analyze an experiment, record in parallel **logs before/after receive or onMessage**, **message count**, **delivering count**, **ack/dequeue count**, and **JMSRedelivered** if provided by the provider.

## 6. Runnable Example: Comparing receive with MessageListener

This lab uses the **JMS 2.x API with the javax.jms namespace** and the **ActiveMQ Artemis JMS client**. When using ActiveMQ Classic, replace the client factory with Classic's compatible **org.apache.activemq.ActiveMQConnectionFactory**, ensuring the correct broker/protocol. If your project is already on **jakarta.jms**, swap the API and client library accordingly; do not mix namespaces.

**Preparation:**

1. A test Artemis broker with an appropriate Core acceptor, for example **tcp://localhost:61616** when actually configured that way.
2. Provision two separate **ANYCAST queues**: **lab.autoack.sync** and **lab.autoack.listener**, or configure auto-create in the lab namespace; avoid using real production business queues.
3. An account with send/consume permissions; set **MQ_URL**, **MQ_USER**, **MQ_PASSWORD** via environment variables.
4. Maven/Gradle with the **org.apache.activemq:artemis-jms-client** dependency compatible with the project's Java/JMS version. Do not pin a version incompatible with the broker.
5. One test message will be used per run; if the queue contains stale data, inspect or clean it separately in the lab environment.

The program supports five modes:

- **send-sync** / **send-listener**: sends a persistent message to the corresponding queue.
- **sync-fail**: reads synchronously and intentionally throws an error after receive returns.
- **listen-ok**: callback finishes work and returns.
- **listen-catch**: callback simulates an error, catches the exception, and returns normally.

~~~java
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class AutoAckTimingLab {
    private static final String SYNC_QUEUE = "lab.autoack.sync";
    private static final String LISTENER_QUEUE = "lab.autoack.listener";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Use send-sync | send-listener | sync-fail "
                + "| listen-ok | listen-catch");
        }

        String mode = args[0];
        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String password = required("MQ_PASSWORD");

        ConnectionFactory factory =
            new ActiveMQConnectionFactory(url);

        switch (mode) {
            case "send-sync":
                send(factory, user, password, SYNC_QUEUE);
                break;
            case "send-listener":
                send(factory, user, password, LISTENER_QUEUE);
                break;
            case "sync-fail":
                receiveThenFail(factory, user, password);
                break;
            case "listen-ok":
                listen(factory, user, password, false);
                break;
            case "listen-catch":
                listen(factory, user, password, true);
                break;
            default:
                throw new IllegalArgumentException("Unknown mode: " + mode);
        }
    }

    private static void send(ConnectionFactory factory,
                             String user, String password,
                             String queueName) throws Exception {
        try (JMSContext ctx = factory.createContext(
                 user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            Queue queue = ctx.createQueue(queueName);
            String id = UUID.randomUUID().toString();
            TextMessage message = ctx.createTextMessage(
                "{\"type\":\"LabJob\",\"id\":\"" + id + "\"}");
            message.setStringProperty("jobId", id);

            ctx.createProducer()
               .setDeliveryMode(DeliveryMode.PERSISTENT)
               .send(queue, message);

            System.out.println("Sent jobId=" + id
                + " JMSMessageID=" + message.getJMSMessageID());
        }
    }

    private static void receiveThenFail(
            ConnectionFactory factory, String user, String password)
            throws Exception {
        try (JMSContext ctx = factory.createContext(
                 user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            Queue queue = ctx.createQueue(SYNC_QUEUE);
            JMSConsumer consumer = ctx.createConsumer(queue);
            Message message = consumer.receive(5000);

            if (message == null) {
                System.out.println("No message in five seconds");
                return;
            }

            System.out.println("receive() RETURNED jobId="
                + message.getStringProperty("jobId"));
            System.out.println("JMSRedelivered="
                + message.getJMSRedelivered());

            // Error after successful receive does not revoke AUTO_ACK.
            throw new IllegalStateException(
                "Injected business failure AFTER receive()");
        }
    }

    private static void listen(
            ConnectionFactory factory, String user, String password,
            boolean catchFailure) throws InterruptedException {

        try (JMSContext ctx = factory.createContext(
                 user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            // Explicitly start after the listener has been registered.
            ctx.setAutoStart(false);
            Queue queue = ctx.createQueue(LISTENER_QUEUE);
            JMSConsumer consumer = ctx.createConsumer(queue);
            CountDownLatch callbackReturned = new CountDownLatch(1);

            consumer.setMessageListener(message -> {
                try {
                    System.out.println("onMessage BEGIN jobId="
                        + message.getStringProperty("jobId"));

                    if (catchFailure) {
                        try {
                            throw new IllegalStateException(
                                "Injected DB failure");
                        } catch (RuntimeException ex) {
                            System.out.println(
                                "Caught and swallowed: "
                                + ex.getMessage());
                            // Business operation still FAILED.
                        }
                    } else {
                        // Lab only logs; replace with a real transaction in production code.
                        System.out.println("Business work SUCCESS");
                    }

                    System.out.println("onMessage RETURN NORMALLY");
                } catch (Exception ex) {
                    // Convert checked exceptions into RuntimeException
                    // to demonstrate the MessageListener contract properly.
                    throw new IllegalStateException(ex);
                } finally {
                    callbackReturned.countDown();
                }
            });

            ctx.start();

            if (!callbackReturned.await(10, TimeUnit.SECONDS)) {
                System.out.println("No callback within ten seconds");
            }
            // callbackReturned signals finally was entered, not broker ACK;
            // observe broker metrics to confirm the final outcome.
            consumer.close();
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "Missing environment variable: " + name);
        }
        return value;
    }
}
~~~

**Note on CountDownLatch:** the callback calls **countDown()** in **finally**, meaning the latch only confirms the callback has reached its end, **not that the broker has recorded the ACK**. Only when the listener returns normally does the provider complete the acknowledgment point; read queue/ACK metrics after the consumer closes cleanly.

### 6.1. Scenario 1 — Synchronous, Error After receive

~~~text
Terminal A:
    AutoAckTimingLab send-sync

Terminal B:
    AutoAckTimingLab sync-fail

Observed:
    receive() RETURNED jobId=...
    Exception: Injected business failure AFTER receive()
~~~

After the **sync-fail** consumer exits, wait for the broker to update state and inspect the **lab.autoack.sync** queue. Under normal conditions, the message was already ACKed when receive returned, so it **does not automatically return to the queue just because business code threw an exception**.

If the message unexpectedly reappears, do not jump to the conclusion “AUTO_ACKNOWLEDGE retries business errors”; check the provider log, whether the connection failed before ACK, stale consumers, jobId, and redelivery policy.

### 6.2. Scenario 2 — Listener Returns After Successful Processing

~~~text
Terminal A:
    AutoAckTimingLab send-listener

Terminal B:
    AutoAckTimingLab listen-ok

Log:
    onMessage BEGIN jobId=...
    Business work SUCCESS
    onMessage RETURN NORMALLY
~~~

Per JMS, automatic acknowledgment occurs **after onMessage completes successfully**. With a single message in the queue, the broker will transition to the acked state and have no pending/in-flight messages remaining once processing settles.

### 6.3. Scenario 3 — Listener Swallows the Exception

~~~text
Terminal A:
    AutoAckTimingLab send-listener

Terminal B:
    AutoAckTimingLab listen-catch

Log:
    onMessage BEGIN jobId=...
    Caught and swallowed: Injected DB failure
    onMessage RETURN NORMALLY
~~~

Even though the simulated business operation failed, the callback **returned normally**. With AUTO_ACKNOWLEDGE, the provider has grounds to ACK the message. This is a more important lesson than merely seeing an exception in the logs.

**Do not run listen-ok and listen-catch concurrently on the same queue when measuring each scenario**: competing consumers can split messages, making it nondeterministic which consumer receives which message.

## 7. Experimenting with an Error Directly Inside MessageListener

To investigate RuntimeException behavior, temporarily modify the **lab environment** callback to throw an exception out of onMessage:

~~~java
consumer.setMessageListener(message -> {
    System.out.println("onMessage ENTER");
    throw new IllegalStateException("Intentional listener failure");
});
~~~

Keep the connection open long enough and record:

- The broker/Java client in use (Classic/OpenWire or Artemis/Core), version, and configuration.
- On the first delivery, the values of **JMSRedelivered** and **JMSXDeliveryCount** if provided by the provider.
- Whether the callback is invoked again, whether there is a delay, or whether the consumer is stopped.
- Broker logs, queue pending/delivering counts, dequeue/ack counters, and DLQ.
- After stopping the consumer, where the message actually resides.

**Do not assert a fixed redelivery count** without configuring a policy. Even less should you treat throwing a RuntimeException as a “JMS rollback command” with guarantees equivalent to **SESSION_TRANSACTED**.

If the listener runs through a **container framework** such as Spring JMS, inspect the listener container mode and session used by the framework. A container may receive messages **via internal receive() calls and then invoke the business listener**, causing the observed ACK point to differ from registering a **MessageListener** directly on a JMSConsumer. Do not infer from the word **AUTO_ACKNOWLEDGE** in a Spring config file that the application callback is always called before ACK.

## 8. When AUTO_ACKNOWLEDGE Does Not Meet Business Requirements

A system requiring reliable retries for **payment commands**, **inventory deduction**, or **invoice recording** usually needs control over when a message is completed.

### 8.1. Brief Comparison of Modes

| Session Mode | ACK/Rollback Control | When Appropriate |
|---|---|---|
| **AUTO_ACKNOWLEDGE** | Provider acknowledges at receive / successful callback | Fast processing where risk of error after sync receive is acceptable or separate recovery exists |
| **CLIENT_ACKNOWLEDGE** | Application explicitly calls **message.acknowledge()** after processing; ACK may cover **all unacked consumed messages in the session** | Need post-business ack and accept careful session management |
| **SESSION_TRANSACTED** | Application calls **commit()** or **rollback()** on the JMS session | Need explicit decision between completion or redelivery |
| **DUPS_OK_ACKNOWLEDGE** | Provider is allowed to lazy-ack; higher chance of duplicate delivery | Workloads that tolerate duplicates and implement idempotency |

This table only highlights the differences needed to decide in this lesson; transactions, client ack, and DLQ can be studied in depth in separate topics.

### 8.2. Switching from Sync AUTO_ACK to a JMS Transaction

~~~java
try (JMSContext ctx = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {

    Queue queue = ctx.createQueue("billing.payment.commands.v1");
    Message message = ctx.createConsumer(queue).receive(5000);

    if (message != null) {
        try {
            // Requires idempotency and a business transaction here.
            processAndCommitBusinessResult(message);

            ctx.commit();   // Finalize receive at the JMS level.
        } catch (RuntimeException ex) {
            ctx.rollback(); // Message is eligible for redelivery per policy.
            throw ex;
        }
    }
}
~~~

**Correct order:** commit the appropriate business work first, then commit JMS. However, a **failure window still exists between the two commits**, because a JMS session is not automatically atomic with an external database. If the database commits and the process dies before the JMS commit, the broker may redeliver the message.

Solve this with a stable **commandId/eventId** and an **idempotent inbox/unique constraint**, or use another transactional integration design evaluated separately. Do not promise “exactly-once business effects” merely by changing AUTO_ACKNOWLEDGE to SESSION_TRANSACTED.

### 8.3. With Client Acknowledge

~~~java
try (JMSContext ctx = factory.createContext(
        user, password, JMSContext.CLIENT_ACKNOWLEDGE)) {

    Queue queue = ctx.createQueue("lab.manualack.commands");
    Message message = ctx.createConsumer(queue).receive(5000);
    if (message != null) {
        processAndCommitBusinessResult(message);
        message.acknowledge();
    }
}
~~~

This pattern defers acknowledgment until after processing; however, **CLIENT_ACKNOWLEDGE in JMS does not necessarily acknowledge only the single message in hand**: within the same session, it typically acknowledges all previously consumed messages that the session has not yet ACKed. If you must manage each message independently, carefully design session/consumer boundaries and concurrency, or use an appropriate transaction.

## 9. Classic and Artemis Differences to Verify

The **ACK point rules** in section 1 derive from the JMS API, so they are identical at the contract level. However, actual behavior on errors and metrics must be verified against the product, version, and client:

| Verification Topic | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Typical Java client | ActiveMQ Classic JMS client, typically OpenWire | Artemis JMS client, typically Core; version/namespace must match |
| Consumer buffering | Prefetch policy | Consumer window/credits and dispatch |
| Optimized ACK | Client options such as optimized acknowledgement in certain configs/versions | Provider-specific client/protocol mechanisms; Classic defaults do not apply |
| Listener errors | RuntimeException, connection/session, and client/broker redelivery policy | RuntimeException, consumer delivery policy, and address-settings |
| Redelivery, DLQ | Classic-specific redelivery and dead-letter strategy | max-delivery-attempts, redelivery delay, dead-letter-address in address-settings |
| Observability | Queue metrics via console/JMX and client logs | Queue/consumer metrics, management API/console, and logs |

**Standard verification approach:** run the exact code with the exact client–protocol pair and read counters before/after each run; if replacing Classic with Artemis, do not assume identical metric names or identical behavior when a listener throws an exception.

### 9.1. Three Mistakes from Mixing Layers

- **Confusing prefetched with acknowledged:** the broker pushing a message into the client buffer does not mean business processing is complete.
- **Confusing AUTO_ACKNOWLEDGE with a redelivery guarantee:** a callback exception can lead to provider-specific behavior; acknowledgment depends on the reception point.
- **Confusing JMS ack with database commit:** the broker has no visibility into external transactions. Idempotency and outbox/inbox address failure windows spanning two systems.

## 10. Checklist for Verifying ACK Timing

Before approving a consumer using **AUTO_ACKNOWLEDGE**, answer these questions:

- [ ] Does the consumer call **synchronous receive()**, **receiveBody()**, or is **MessageListener.onMessage()** invoked by the JMS provider?
- [ ] Has the corresponding logical ACK point been drawn on a diagram and explained in code review?
- [ ] If **receive** has returned and the database then fails, does the application have another recovery mechanism?
- [ ] If using a listener, does the callback **wait** for processing to finish or merely submit to an executor?
- [ ] Is there any **catch-and-return-normally** block that could turn an error into an ACK?
- [ ] When the listener throws RuntimeException, has provider behavior been tested empirically for the exact version/client/retry policy?
- [ ] Are **queue pending, delivering, ACK/dequeue** checked, and is **jobId** used to distinguish messages?
- [ ] Have failures when the connection drops **before and after** the ACK point been tested, avoiding assumptions that the ACK definitely reached the broker?
- [ ] If the business flow needs safe retries, have **SESSION_TRANSACTED** or explicit ack and idempotency been evaluated?
- [ ] When using a **listener container framework**, have you identified how the container receives messages and when it auto-ACKs?
- [ ] Are tests run on a lab broker rather than production payment queues or production data?

### Self-Check Questions

1. A consumer calls **receive(5000)** and gets **null**. Is any message ACKed? **No.**
2. A consumer calls **receive(5000)**, receives a message, and then throws an exception during the database write. Does the exception roll back AUTO_ACK? **No.**
3. **onMessage** calls synchronous processing that succeeds and then returns. Where is the logical ACK point? **After the callback completes normally.**
4. **onMessage** catches an exception and does not rethrow it. What does the provider see? **The callback finished normally**, so AUTO_ACK can complete.
5. **onMessage** only calls **executor.submit** and returns. If the task fails later, does the broker automatically know? **No.**
6. A consumer uses AUTO_ACK, yet a message is still redelivered after a broker crash. Does this strictly contradict the ACK timing table? **No**; there are still communication failure windows and ACKs not yet durably recorded by the broker.
7. Does switching the session to **SESSION_TRANSACTED** make the database commit and JMS commit atomic? **No**; external transaction coordination/idempotency design is still needed.

**Conclusion:** With **AUTO_ACKNOWLEDGE**, the most critical distinction is that **synchronous receive is acknowledged upon successful receipt**, whereas **asynchronous MessageListener is acknowledged after the callback returns successfully**. Misplaced error handling, swallowing exceptions, or returning before a task finishes can mark a message processed even when business work is incomplete. Choose the acknowledgment mode matching each task's reliability requirement, and verify using both logs and broker state under intentional failure scenarios.

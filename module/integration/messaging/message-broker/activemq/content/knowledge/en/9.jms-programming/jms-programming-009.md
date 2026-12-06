# ExceptionListener, JMSException, and Business Errors in Handlers

> **Chapter:** JMS Programming  
> **Scope:** Java/JMS with Apache ActiveMQ Classic and Artemis. This lesson focuses on **detecting, classifying, and reacting to errors when sending/receiving messages**. Runnable examples use `javax.jms` with ActiveMQ Classic 5.x; the Artemis comparison uses `jakarta.jms` and its matching client.

When a consumer fails to process a message, operators often see the same symptom: "job stuck" or "message reappearing." Yet the root cause can lie in three completely different layers: an asynchronously broken JMS connection, a JMS call throwing an exception, or business logic unable to complete. **The layer of origin determines where to catch the error and what recovery action to take.** Confusing them leads to two severe bugs: accidentally acknowledging an unprocessed message, or endlessly resending a message that can never succeed.

## 1. Three error categories, three response mechanisms

| Error group | Where detected | Example | What to do? |
|---|---|---|---|
| **Asynchronous connection error** | `Connection.setExceptionListener(...)` when the provider detects a serious connection failure. | Sudden broker disconnect, connection transport no longer usable. | Notify worker lifecycle/supervisor; stop accepting new work, assess connection health, and recreate resources per policy. |
| **Synchronous JMS operation error** | API call throws `JMSException`: `createConnection`, `send`, `receive`, `commit`, `rollback`, `close`... | Authentication failure, transport failure during send, transaction commit with unclear outcome. | Catch at the relevant call site, log context, assess retryability, and **never assert total failure if outcome is indeterminate**. |
| **Business processing error** | Code inside `onMessage` or application service methods. | Invalid payload schema, external payment gateway unresponsive, business key already exists. | Decide whether retryable; **roll back** on transient errors, or move to a controlled rejection channel and **commit** on permanent errors. |

**`ExceptionListener` is not a general-purpose error catcher for your application.** It does not automatically receive exceptions from your own `onMessage`, does not replace `try/catch (JMSException)`, and is not a callback for every time the broker rejects a business message.

```mermaid
flowchart TD
    A["Producer / JMS consumer"] --> B{"Where does the error occur?"}
    B -->|"Provider detects async<br/>connection error"| C["ExceptionListener"]
    B -->|"JMS API call<br/>throws exception"| D["catch JMSException"]
    B -->|"Payload processing / service<br/>call fails"| E["Business exception"]
    C --> F["Signal supervisor<br/>manage connection lifecycle"]
    D --> G["Log context + evaluate<br/>possibly indeterminate outcome"]
    E --> H{"Can error be fixed by retrying?"}
    H -->|"Yes"| I["rollback / do not ack<br/>redelivery per policy"]
    H -->|"No"| J["quarantine / reject record<br/>commit JMS transaction"]
```

The diagram illustrates the decision flow and cannot show all persistence, timeout, and HA policies of a broker. One exception can cross multiple layers: for instance, a connection drop triggers the `ExceptionListener` callback **and** makes `Session.commit()` throw `JMSException` around the same moment. Do not count these two signals as two independent incidents if they share one root cause.

## 2. `ExceptionListener`: signal of a serious connection-level failure

### 2.1. When is the callback invoked?

JMS defines the interface:

```java
import javax.jms.ExceptionListener;
import javax.jms.JMSException;

ExceptionListener listener = new ExceptionListener() {
    @Override
    public void onException(JMSException problem) {
        System.err.println("JMS connection problem: "
                + problem.getMessage());
    }
};
connection.setExceptionListener(listener);
```

Providers invoke this callback to report **serious connection problems detected asynchronously**. Characteristics:

- The callback belongs to **`Connection`**, not tied to a single queue, topic, message, or business unit.
- An error may surface on a synchronous API call before the callback runs, or the callback may run while the worker is idle. **There is no guarantee every error goes through the callback.**
- The provider may invoke it from a provider-managed thread; callback ordering relative to logs and exceptions on other threads should not be used as a synchronization protocol.
- **Do not wait for the callback to catch errors from `createConnection()`**: creating the connection can already throw `JMSException` before a listener is registered.
- The callback has **no return value** to tell the broker to automatically roll back a business action or mark a message "invalid."

Register the listener after creating the connection and before `start()`:

```java
Connection connection = factory.createConnection();
connection.setExceptionListener(problem -> {
    logJms("ASYNC_CONNECTION_FAILURE", problem);
    unhealthy.set(true);  // Application AtomicBoolean
    stopSignal.countDown(); // CountDownLatch signaling management thread
});

// Initialize Session, Consumer, MessageListener...
connection.start();
```

`unhealthy` and `stopSignal` in this snippet are thread-safe objects created by the application; the complete runnable example below shows their declarations. This snippet is isolated here to emphasize **the callback only emits a signal**, rather than executing the entire reconnect sequence itself.

### 2.2. What to avoid inside the callback

Do not arbitrarily perform the following inside `onException`:

- Calling `Session.commit()` or `rollback()` on a session currently used by an `onMessage` thread. `Session` is not designed for concurrent multi-thread calls.
- Running an infinite retry loop directly inside the callback; a long-blocked callback can pin an essential provider thread.
- Performing slow network I/O, database queries, sending emails, or unnecessary blocking synchronization.
- Assuming any connection remains usable merely because an `isClosed()` method has not reported an error; delivery state may already be broken.
- Deleting/acking a specific message when the callback does not even indicate how far that message progressed.

A safer pattern is **minimal logging → mark worker unhealthy → notify management thread → close old resources cleanly → create new connection/session/consumer**. If using the provider's failover transport, understand the client's auto-reconnect behavior so two reconnect loops do not fight each other.

### 2.3. Does `ExceptionListener` replace a health check?

No. The listener indicates the provider **detected** certain connection incidents; it does not guarantee instant detection of every application hang. For real operations, combine:

- Appropriate timeouts and transport policies.
- Connection, in-flight message, processing latency, and backlog metrics.
- Health/readiness checks verifying the worker can still accept and process work.
- Logging with correlation ID, message ID, and connection/broker endpoint.

A consumer still connected yet stuck inside a business HTTP call may **never fire any `ExceptionListener` callback**.

## 3. `JMSException`: errors thrown directly by the JMS API

`JMSException` is the checked exception of classic JMS APIs (`javax.jms` and corresponding `jakarta.jms` APIs). Catch it at the call site and preserve diagnostic details:

```java
try {
    producer.send(message);
} catch (JMSException ex) {
    System.err.println("Send JMS failure: " + ex.getMessage());
    System.err.println("JMS errorCode: " + ex.getErrorCode());
    Exception linked = ex.getLinkedException();
    if (linked != null) {
        System.err.println("Linked exception: " + linked);
    }
    throw ex; // Let orchestration layer decide retry or stop.
}
```

`getErrorCode()` and `getLinkedException()` provide diagnostic clues and may be `null`. Do not rely on vendor-specific message strings or error codes to decide "safe to retry" without understanding their semantics. Providers may also attach causes to the exception chain; logging systems should preserve original stack traces.

### 3.1. Questions to ask when a JMS API call fails

| Call | What may remain unknown when `JMSException` is thrown? | Cautious action |
|---|---|---|
| `createConnection()` | Was the connection actually created/accepted by the broker? | Close any created resource, verify endpoint/auth/TLS, and retry with limits. |
| `producer.send()` | Did the broker accept the message before the link dropped? | **Never resend blindly** if duplicate messages cause side effects; use a request/idempotency key. |
| `consumer.receive()` | Did the connection/session break or did timeout just return `null`? | Distinguish timeout `null` from exceptions; assess connection health. |
| `session.commit()` | Did the broker commit and lose the response, or did it not commit? | Treat as **indeterminate outcome** until proven; delivery may repeat. |
| `session.rollback()` | Did the broker record the rollback? | Mark the session untrusted on error and stop using it; let broker handle unacked/redelivery per policy. |
| `connection.close()` | Did closing or resource release finish? | Log cleanup error without hiding the original exception. |

**Crucial distinction:** `receive(timeout)` returning `null` because no message arrived within the wait window is a valid result, **not a `JMSException`**. Meanwhile, an exception from `send` or `commit` does not prove the broker never accepted the message.

### 3.2. When is retrying safe?

**Opening a new connection** can generally be retried with bounded backoff. **Sending a business message** needs an idempotency key so duplicate sends do not trigger duplicate execution. **Commit** can leave an uncertain state, so you cannot assume "nothing happened, just do it again."

For example, Order Service sends `PaymentRequested(paymentRequestId=PAY-123)`. If `send` throws an error after the broker already accepted it, a producer retry can create two messages. The payment consumer must guard against duplicate side effects via `paymentRequestId`, such as a database unique constraint or an idempotency table updated in the business transaction. `JMSMessageID` is not a stable substitute for a business key when producer retries create fresh messages.

## 4. Business errors inside `MessageListener.onMessage`

`MessageListener` has the signature:

```java
void onMessage(Message message);
```

The method **does not declare `throws JMSException`**, and an error in business code does not turn into a `JMSException` automatically. When processing fails, the application must classify the failure and choose how to conclude the delivery.

### 4.1. Transient errors: roll back for reprocessing

For example, a Payment Gateway call times out or the database is temporarily unavailable. If the message is valid and retrying can succeed:

1. Log `messageId`, `businessId`, and error type.
2. In a **transacted JMS session**, call `session.rollback()` while the session is still usable.
3. Broker/client applies configured redelivery and delay rules.
4. Cap attempt counts and move to **DLQ** or manual handling if still failing.
5. Ensure repeated execution causes no duplicate side effects.

### 4.2. Permanent errors: quarantine, then mark complete deliberately

For example, malformed JSON schema, unsupported currency, or missing required field. Redelivering the same payload hundreds of times will never fix the data. Two common strategies:

- **Broker-managed DLQ:** roll back/reject and let redelivery/max-attempts policies route the message to DLQ after an appropriate cap. Exact behavior depends on Classic/Artemis and client/broker policies.
- **Application quarantine:** the application writes a **rejection record** to a dedicated queue (such as `orders.rejected`), then commits consumption of the original message **in the same JMS transaction**. This makes sense when an error is known to be unfixable by retry and requires recording detailed reasons.

**Never accidentally send a message to quarantine and also roll back the original**: doing so places a copy in the rejection queue while the original gets redelivered, causing duplicates. With a transacted JMS session, sending the rejection record and acknowledging the original in the same `commit()` keeps both JMS actions in one local transaction.

### 4.3. Unpredictable programming bugs

`NullPointerException`, uncaught parse errors, or other unchecked exceptions usually indicate bugs. Do not silently swallow them and return normally, nor assume throwing `RuntimeException` from `onMessage` always makes the broker roll back identically across every acknowledgment mode/provider. With a transacted session, if safe to operate, you can roll back and signal to stop the worker after logging. For connection/broken-session errors, stop using the session and let recovery handle unconfirmed state.

### 4.4. Differences by acknowledgment mode

| Consumer mode | If business processing fails | Easy mistake |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Provider confirms per JMS receive/listener-return semantics. Depending on how handler exits and provider, app may lose control over retry timing. | Catching exception and **returning normally** can treat the message as finished. |
| `CLIENT_ACKNOWLEDGE` | App explicitly calls `message.acknowledge()` after success; closing/recovering session can trigger redelivery per JMS rules. | One `acknowledge()` can confirm **every message consumed in the same session**, not only the current message. |
| **Transacted session** | `session.commit()` completes JMS receives/sends in transaction; `session.rollback()` returns delivery to redeliverable state. | Mixing `message.acknowledge()` with transactions; assuming JMS commit commits external databases/HTTP. |

For the in-depth example below, we use a **transacted session** so response rules are easy to observe: success → `commit()`; transient failure → `rollback()`; permanently invalid payload → send rejection record and `commit()`. In a transacted session, the acknowledgment mode argument does not govern confirmation.

## 5. Operational pattern: separating the connection supervisor from the message handler

A worker has two streams of responsibility:

```mermaid
sequenceDiagram
    participant B as ActiveMQ broker
    participant T as JMS transport / provider
    participant S as Worker supervisor
    participant H as MessageListener.onMessage
    participant Q as Queue orders.rejected
    B->>T: Deliver message M1
    T->>H: onMessage(M1)
    alt Business succeeds
        H->>T: session.commit()
        T-->>B: Confirm transaction
    else Transient error
        H->>T: session.rollback()
        T-->>B: Redelivery per policy
    else Permanently invalid payload
        H->>Q: Send rejection record (same JMS session)
        H->>T: session.commit()
        T-->>B: Commit M1 receive and rejection send
    end
    Note over B,T: Connection can also fail in any branch
    T-->>S: ExceptionListener.onException(JMSException)
    S->>S: Mark unhealthy, exit worker loop
    S->>T: Close / recreate connection per policy
```

The **connection supervisor** owns connection lifecycle; the **message handler** owns commit/rollback decisions for a message within its session scope. Both threads share thread-safe signals like `AtomicBoolean` or `CountDownLatch`, **never sharing the same `Session` concurrently across threads**.

Three final states to distinguish:

- **Committed:** The receive/send JMS transaction completed. The original message is no longer pending on the input queue because it was processed or quarantined by business choice.
- **Rolled back:** The delivery did not complete; the message may be redelivered by the broker, exhaust attempts, or move to DLQ per policy.
- **Unknown:** `commit()` or the connection failed at a point where it is unknown whether the broker recorded the transaction. Never label it "committed" or "rolled back"; close the untrusted session, inspect the broker, and rely on idempotency against duplicates.

## 6. Runnable example: JMS worker with three error branches

The example below uses **ActiveMQ Classic 5.x** and `javax.jms` against a local broker, defaulting to `tcp://127.0.0.1:61616`. Two dedicated lab queues are:

- `lab.orders.in`: input queue.
- `lab.orders.rejected`: stores rejection records for invalid payloads, sent **in the same JMS transaction** as completing consumption of the original message.

The program supports two commands:

- `send` creates three messages: `ORDER|41|OK`, `ORDER|42|INVALID`, and `ORDER|43|TEMP`.
- `work` runs an asynchronous message listener for an observation window, registers `ExceptionListener`, and handles errors across the three branches.

`TEMP` simulates a **persistent** transient error to observe rollback and redelivery; after exceeding the Classic client/broker limit, the message can move to DLQ per dead-letter strategy. Do not treat it as an example of "self-healing retry": errors resolve only when the dependent system recovers or business conditions change.

### 6.1. Maven configuration

Create a small Maven project with `pom.xml` and `src/main/java/lab/JmsFailureWorker.java`. Illustrative dependency for Classic:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.activemq</groupId>
  <artifactId>jms-failure-worker</artifactId>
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

`5.18.4` is an example version to reproduce the lab, not a claim of the latest release. Pick client/broker versions compatible with your actual environment and JDK. `javax.jms` belongs to this context; when switching to the Artemis `jakarta.jms` client, use different dependencies and packages as shown in section 9.

### 6.2. Complete Java source code

```java
package lab;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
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

public final class JmsFailureWorker {
    private static final String INPUT = "lab.orders.in";
    private static final String REJECTED = "lab.orders.rejected";

    private JmsFailureWorker() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"work".equals(args[0]))) {
            throw new IllegalArgumentException("Usage: send | work");
        }

        String brokerUrl = System.getenv("ACTIVEMQ_BROKER_URL");
        if (brokerUrl == null || brokerUrl.isBlank()) {
            brokerUrl = "tcp://127.0.0.1:61616";
        }
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        // ActiveMQ Classic client-specific redelivery policy.
        // These are not standard JMS API methods.
        factory.getRedeliveryPolicy().setInitialRedeliveryDelay(1000L);
        factory.getRedeliveryPolicy().setMaximumRedeliveries(3);

        try {
            if ("send".equals(args[0])) {
                sendSamples(factory);
            } else {
                runWorker(factory);
            }
        } catch (JMSException problem) {
            logJms("SYNCHRONOUS_API_FAILURE", problem);
            throw problem;  // Notify process/supervisor that startup failed.
        }
    }

    private static Connection openConnection(
            ActiveMQConnectionFactory factory) throws JMSException {
        String user = System.getenv("ACTIVEMQ_USER");
        String password = System.getenv("ACTIVEMQ_PASSWORD");
        return (user == null || user.isBlank())
                ? factory.createConnection()
                : factory.createConnection(user, password);
    }

    private static void sendSamples(ActiveMQConnectionFactory factory)
            throws JMSException {
        Connection connection = openConnection(factory);
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue(INPUT);
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    String[] requests = {
                        "ORDER|41|OK",
                        "ORDER|42|INVALID",
                        "ORDER|43|TEMP"
                    };
                    for (String request : requests) {
                        TextMessage message =
                                session.createTextMessage(request);
                        producer.send(message);
                        System.out.println("SENT " + request
                                + " | " + message.getJMSMessageID());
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

    private static void runWorker(ActiveMQConnectionFactory factory)
            throws Exception {
        CountDownLatch stop = new CountDownLatch(1);
        Connection connection = openConnection(factory);
        try {
            // Callback receives signal from provider; never touch Session here.
            connection.setExceptionListener(problem -> {
                logJms("ASYNC_CONNECTION_FAILURE", problem);
                stop.countDown();
            });

            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue input = session.createQueue(INPUT);
            Queue rejected = session.createQueue(REJECTED);

            // Producer and Consumer share session => same local JMS transaction.
            MessageProducer rejectProducer =
                    session.createProducer(rejected);
            rejectProducer.setDeliveryMode(DeliveryMode.PERSISTENT);

            MessageConsumer consumer = session.createConsumer(input);
            consumer.setMessageListener(message ->
                    onDelivery(message, session, rejectProducer, stop));

            connection.start();
            System.out.println("WORKER READY; observing up to 45 seconds.");
            // Exit early if transport hits a serious failure.
            stop.await(45, TimeUnit.SECONDS);
            System.out.println("Worker finished observation window.");
        } finally {
            // Only management thread closes connection; it owns session/consumer.
            connection.close();
        }
    }

    private static void onDelivery(
            Message message, Session session, MessageProducer rejectProducer,
            CountDownLatch stop) {
        try {
            int attempt = message.propertyExists("JMSXDeliveryCount")
                    ? message.getIntProperty("JMSXDeliveryCount") : -1;
            System.out.println("DELIVERY id="
                    + message.getJMSMessageID()
                    + " redelivered=" + message.getJMSRedelivered()
                    + " deliveryCount=" + attempt);

            processBusiness(message);
            session.commit();
            System.out.println("BUSINESS_OK; JMS COMMIT");

        } catch (PermanentBusinessException invalid) {
            try {
                // Complete original receive + send rejection in the SAME session.
                TextMessage record = session.createTextMessage(
                        "INVALID_PAYLOAD: " + invalid.getMessage());
                String messageId = message.getJMSMessageID();
                if (messageId != null) {
                    record.setStringProperty(
                            "originalJmsMessageId", messageId);
                }
                record.setStringProperty("reasonCode", "VALIDATION_FAILED");
                rejectProducer.send(record);
                session.commit();
                System.out.println("REJECTED; JMS COMMIT");
            } catch (JMSException jmsFailure) {
                // Commit may already have occurred; do not guess outcome.
                logJms("REJECT_OR_COMMIT_UNKNOWN", jmsFailure);
                stop.countDown();
            }

        } catch (RetryableBusinessException temporary) {
            System.err.println("BUSINESS_RETRYABLE: "
                    + temporary.getMessage());
            rollbackOrStop(session, stop);

        } catch (JMSException jmsFailure) {
            // JMS API error, including cases where commit outcome is unknown.
            logJms("JMS_API_OR_COMMIT_UNKNOWN", jmsFailure);
            stop.countDown();

        } catch (RuntimeException unexpected) {
            System.err.println("UNEXPECTED_HANDLER_BUG: " + unexpected);
            rollbackOrStop(session, stop);
            // In real systems, also flag an incident/increment error metrics.
        }
    }

    private static void rollbackOrStop(
            Session session, CountDownLatch stop) {
        try {
            session.rollback();
            System.out.println("JMS ROLLBACK; awaiting redelivery policy");
        } catch (JMSException rollbackFailure) {
            logJms("ROLLBACK_FAILED", rollbackFailure);
            stop.countDown();
        }
    }

    private static void processBusiness(Message message)
            throws JMSException, PermanentBusinessException,
                   RetryableBusinessException {
        if (!(message instanceof TextMessage)) {
            throw new PermanentBusinessException(
                    "Only TextMessage accepted");
        }
        String body = ((TextMessage) message).getText();
        if (body == null || !body.startsWith("ORDER|")) {
            throw new PermanentBusinessException("Invalid ORDER format");
        }
        String[] fields = body.split("\\|", -1);
        if (fields.length != 3 || fields[1].isBlank()) {
            throw new PermanentBusinessException("Missing orderId/status");
        }
        if ("INVALID".equals(fields[2])) {
            throw new PermanentBusinessException(
                    "Syntactically valid payload violating business rules");
        }
        if ("TEMP".equals(fields[2])) {
            throw new RetryableBusinessException(
                    "Simulated dependent service unavailable");
        }
        if (!"OK".equals(fields[2])) {
            throw new PermanentBusinessException("Unsupported status");
        }
        // Demo only prints log; real implementation must handle side effects idempotently.
        System.out.println("PROCESSED orderId=" + fields[1]);
    }

    private static void logJms(String stage, JMSException problem) {
        System.err.println(stage + ": " + problem.getMessage()
                + " | errorCode=" + problem.getErrorCode());
        Exception linked = problem.getLinkedException();
        if (linked != null) {
            System.err.println("linked: " + linked);
        }
    }

    private static final class PermanentBusinessException
            extends Exception {
        PermanentBusinessException(String message) {
            super(message);
        }
    }

    private static final class RetryableBusinessException
            extends Exception {
        RetryableBusinessException(String message) {
            super(message);
        }
    }
}
```

**Why does this pattern control errors better than `try/catch` that just logs?**

1. `onDelivery` classifies errors semantically instead of lumping everything into a generic `Exception`.
2. **Unfixable** business errors emit a rejection record and commit the original receive within one **local JMS transaction**.
3. Transient errors roll back so messages can be redelivered per policy; the demo does not hand-roll a resend loop.
4. `JMSException` on `commit` is logged as an **indeterminate outcome** and triggers stop; the code does not continue reusing the session as if healthy.
5. `ExceptionListener` only logs and signals the management thread; it never touches `Session` inside the provider callback.
6. All worker JMS `Session`/producer/consumer calls occur strictly within its listener flow, never shared for concurrent commits from connection callbacks.

**Intentional limitations of the demo:** Only one consumer/session is used to keep transactions clear; there is no external database, retry circuit breaker, readiness endpoint, JMX monitoring, graceful restart after 45 seconds, or alerting. Calling `close()` on the management thread can error if the connection is already broken; this program lets that exception surface, whereas production code should record it without letting cleanup errors overwrite original failure details.

## 7. Running the lab and reading the output properly

### 7.1. Prerequisites before running

- ActiveMQ **Classic 5.x** running standalone and accepting clients at the configured URL; default URL in code is `tcp://127.0.0.1:61616`.
- If the broker enables authentication, set `ACTIVEMQ_USER` and `ACTIVEMQ_PASSWORD` in the terminal running Java. Never hardcode credentials in source or commit them to Git.
- Use queues `lab.orders.in` and `lab.orders.rejected` solely in a **lab broker**; ensure they hold no backlog from previous runs. Redelivery/DLQ behavior depends on broker and client configuration.
- No other worker is consuming `lab.orders.in`. If competing consumers exist, observed logs split across processes.

Run the worker in terminal A:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.JmsFailureWorker" "-Dexec.args=work"
```

Once `WORKER READY` appears, open terminal B in the same project and send the samples:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.JmsFailureWorker" "-Dexec.args=send"
```

The `-D` arguments are quoted so they work in both PowerShell and Bash. The sample worker runs up to **45 seconds** and closes the connection; to observe again, re-run `work`. If the sender runs before the consumer, persistent messages may already wait in the queue, so seeing delivery logs right when the worker starts is not necessarily an error.

### 7.2. Expected output and interpretation

Logs may look similar to:

```text
WORKER READY; observing up to 45 seconds.
DELIVERY id=ID:... redelivered=false deliveryCount=1
PROCESSED orderId=41
BUSINESS_OK; JMS COMMIT

DELIVERY id=ID:... redelivered=false deliveryCount=1
REJECTED; JMS COMMIT

DELIVERY id=ID:... redelivered=false deliveryCount=1
BUSINESS_RETRYABLE: Simulated dependent service unavailable
JMS ROLLBACK; awaiting redelivery policy
DELIVERY id=ID:... redelivered=true deliveryCount=2
BUSINESS_RETRYABLE: ...
JMS ROLLBACK; awaiting redelivery policy
...
```

`JMSXDeliveryCount` is a standardized property that providers may supply; if absent, the code prints `-1`. `JMSRedelivered` values and line ordering are not a strict clock; timeouts, prefetched messages, and client policies can change exact output.

| Message | Application logic | JMS reaction | Where to verify |
|---|---|---|---|
| `ORDER|41|OK` | Processed successfully. | `commit()`, original message completed. | `lab.orders.in` no longer holds this pending item. |
| `ORDER|42|INVALID` | Unretryable business error. | Sends rejection record then `commit()`s **in the same session**. | `lab.orders.rejected` contains record with reason and original JMSMessageID. |
| `ORDER|43|TEMP` | Simulates sustained dependency outage. | `rollback()`, redelivered until policy cap. | Redelivery counts on client, backlog, or broker-configured DLQ. |

**DLQ observation:** With ActiveMQ Classic, `RedeliveryPolicy` in the example caps redeliveries at 3. Once exceeded, how the client reports a *poison message* and how the broker routes it to a dead-letter destination depends on specific policies/broker setup. Never assume a queue named `ActiveMQ.DLQ` always exists or receives all errors; verify the actual dead-letter strategy in force.

**Quarantine observation:** `lab.orders.rejected` is a queue to which the **application** explicitly sends records. It is not automatically a broker-managed DLQ. Origin, message structure, and triage workflows of the two queues must be distinguished in metrics and dashboards.

### 7.3. Intentionally triggering a connection error to see the difference

On a **dedicated lab broker**, once the worker connects, stop the broker normally or use a prepared fault-test environment. You may see the callback:

```text
ASYNC_CONNECTION_FAILURE: ... | errorCode=...
```

Or a `session.commit()` / `producer.send()` call may throw `JMSException` before or around the time the callback runs. **There is no fixed order between the two signals.** The sample worker signals stop so the management thread closes resources; it never attempts to reuse the broken session inside the callback.

If the client uses failover transport with auto-reconnect, you will observe different behavior from direct TCP connections. Evaluate against your provider's documentation and config, and avoid building an application reconnect loop that collides with the provider's built-in recovery.

## 8. Code patterns prone to losing messages or duplicating processing

### 8.1. Swallowing business errors under `AUTO_ACKNOWLEDGE`

```java
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
consumer.setMessageListener(message -> {
    try {
        chargePayment(message);
    } catch (PaymentUnavailableException problem) {
        logger.error("Cannot charge payment", problem);
        // BUG: listener returns normally despite business failure.
    }
});
```

`chargePayment`, `PaymentUnavailableException`, and `logger` are hypothetical business symbols illustrating a **design bug**, not a complete program. With an asynchronous listener using `AUTO_ACKNOWLEDGE`, returning **normally** from the callback can cause the provider to consider delivery complete, depending on mode/provider details. An error log alone **does not request redelivery**.

When business logic needs control over completion, use an explicit acknowledgment/transaction strategy rather than expecting the provider to infer "error" from log entries.

### 8.2. Throwing unchecked exceptions assuming the broker always retries

```java
consumer.setMessageListener(message -> {
    processBusiness(message);
    // What if processBusiness throws RuntimeException?
});
```

You cannot claim uniform retry behavior across every acknowledgment mode, client, container, and broker when `onMessage` throws an unhandled exception. Some environments redeliver; others have distinct confirmation, logging, listener-closing, or transaction-handling behaviors. **Explicitly control `commit()` / `rollback()` in a transacted session or use container transaction management**, and test failure paths on your exact stack.

### 8.3. Treating `CLIENT_ACKNOWLEDGE` as "ack per message"

```java
Message m1 = consumer.receive(1000);
Message m2 = consumer.receive(1000);
if (m2 != null) {
    m2.acknowledge();
}
```

In `CLIENT_ACKNOWLEDGE`, `acknowledge()` can confirm **previously consumed messages in the same session**. If `m1` has not yet finished business processing when the code acks `m2`, the application can lose the chance to retry `m1`. When batching acknowledgments, design explicit session/transaction boundaries.

### 8.4. Sending a failed message to a reject queue and rolling back the original

```java
// Wrong if this producer uses a different uncoordinated session/transaction:
rejectedProducer.send(rejection);
inputSession.rollback();
```

Here the rejection queue receives a copy while the original message can redeliver; the app can record multiple rejections. In section 6's example, `rejectProducer` and `consumer` **share the same transacted `Session`**, followed by a single `commit()`, so both JMS actions move together. That guarantee applies strictly within the broker's JMS transaction scope and does not extend automatically to external databases.

### 8.5. Treating JMS commit and database write as two independent steps

```text
1. Update ORDER-41 status in database: COMMITTED.
2. session.commit() on broker: connection lost / outcome UNKNOWN.
3. Broker redelivers ORDER-41 message.
4. Another consumer tries updating ORDER-41 again.
```

This is why message-receiving code must be **idempotent** with respect to business keys such as `orderId` or `paymentRequestId`. A JMS transacted session guarantees the JMS transaction boundary (receives and sends within the same session); it does not automatically provide atomicity with an uncoordinated database transaction. Use transactional outbox/inbox, processing status with unique constraints, or a genuine distributed transaction mechanism when warranted. Never rely on `JMSMessageID` as a unique business key when producer retries can generate new messages.

## 9. Comparing ActiveMQ Classic and Artemis: similar API, different redelivery policy

The three error classes share similar meaning on Classic and Artemis under JMS, yet **client packages**, **JMS versions**, and **where redelivery/DLQ are configured** must be checked separately.

| Aspect | ActiveMQ Classic 5.x in examples | ActiveMQ Artemis with Jakarta Messaging client |
|---|---|---|
| Illustrative Java API | `javax.jms.Connection`, `javax.jms.JMSException`, `javax.jms.MessageListener`. | `jakarta.jms.Connection`, `jakarta.jms.JMSException`, `jakarta.jms.MessageListener`. |
| Connection factory | `org.apache.activemq.ActiveMQConnectionFactory`. | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`. |
| Example Maven client | `org.apache.activemq:activemq-client:5.18.4`. | `org.apache.activemq:artemis-jakarta-client:2.38.0`. |
| `ExceptionListener` | Attached to JMS connection, receives async connection errors. | Same JMS purpose; exact callback and failover behavior depend on client/transport. |
| `JMSException` | Error from synchronous JMS API. | Matching checked exception in `jakarta.jms` API. |
| Redelivery/DLQ | Classic client `RedeliveryPolicy` can cap redeliveries; broker dead-letter strategy determines final destination. | Typically configured via Artemis `address-setting` such as `redelivery-delay`, `max-delivery-attempts`, `dead-letter-address`. |
| Transaction | JMS `Session.commit()` / `rollback()`. | Same local JMS transaction semantics; does not automatically wrap external DBs. |

**Never change only the Maven dependency line while keeping old imports:** `javax.jms.JMSException` and `jakarta.jms.JMSException` are distinct Java types. Variables, exception handlers, `MessageListener`, and factories must belong to the same API generation.

### 9.1. Example of initializing a listener on Artemis

Minimal Java snippet for Artemis/Jakarta:

```java
import jakarta.jms.Connection;
import jakarta.jms.JMSException;
import jakarta.jms.Session;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisListenerSetup {
    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        String username = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        Connection connection =
                factory.createConnection(username, password);
        try {
            connection.setExceptionListener(problem -> {
                System.err.println("ARTEMIS ASYNC CONNECTION FAILURE: "
                        + problem.getMessage());
                // Signal thread-safe supervisor; never touch
                // Session from this callback.
            });

            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                // Create consumer and MessageListener here.
                // Use commit/rollback inside the handler.
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

This is a **setup and resource-cleanup** snippet, not a message-receiving worker yet. In real use, add the consumer, keep the connection alive during the worker's lifecycle, and close after stopping the listener. URL `tcp://127.0.0.1:61616` assumes the lab Artemis broker enables a matching acceptor; obtain actual ports and security settings from the running instance.

If a local broker permits unauthenticated connections and you omit environment variables, you can replace `createConnection(username, password)` with `createConnection()`. With authentication enabled, supply valid credentials. Never confuse Artemis's factory with Classic's factory even though both share the simple class name `ActiveMQConnectionFactory`.

### 9.2. Artemis manages redelivery and DLQ on the broker

An example **sub-snippet** inside `<address-settings>` in `broker.xml`:

```xml
<address-setting match="lab.orders.in">
    <redelivery-delay>1000</redelivery-delay>
    <max-delivery-attempts>4</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
</address-setting>
```

This snippet **is not a full `broker.xml`**; place it inside the existing `<address-settings>` element of your Artemis instance. Also configure/verify the **DLQ address and receiving queue** (or auto-creation of dead-letter resources if supported by version/config). The value `4` defines Artemis's delivery-attempt policy, and **must not be compared directly** with Classic client's `maximumRedeliveries=3` as if both counted identically.

In the Classic example, `factory.getRedeliveryPolicy()` is an **ActiveMQ Classic extension**, not a standard method on `jakarta.jms.ConnectionFactory`. On Artemis, verify broker-side policies and message routing to DLQ before concluding client rollbacks will cap as expected.

**An operational difference:** When Artemis has a `MULTICAST` address with multiple subscription queues, processing failures, backlogs, and DLQs on **each receiving queue** can progress independently. Business exception classification still sits in the handler; routing determines which queues receive messages and does not turn payload bugs into connection errors.

### 9.3. When using `JMSContext` instead of classic `Session`

JMS 2.0/Jakarta Messaging also offers the simplified `JMSContext` API. Errors on those APIs surface as **`JMSRuntimeException`** (unchecked) instead of checked `JMSException` on classic methods. Therefore:

- Do not write a single `catch (JMSException)` assuming it covers every `JMSContext` path.
- You must still distinguish JMS provider exceptions from **business exceptions**.
- Despite the convenience API, transaction boundaries and duplicate-prevention mechanisms must still be designed and verified.

This lab chose `Connection`/`Session` to clearly separate `ExceptionListener`, checked `JMSException`, and application-defined business exceptions.

## 10. Classifying business errors so retries make sense

Not every HTTP 5xx, database error, or unexpected response warrants the same retry policy. Decisions must hinge on **whether retrying the exact same message can produce a valid result**.

| Situation in handler | Recommended class | Reason | Handling |
|---|---|---|---|
| Schema missing `orderId` or invalid enum | Usually **permanent** | Repeating the same payload never fixes the error. | Rejection record/quarantine, commit original receive or capped DLQ policy. |
| Database temporarily out of connections | **Retryable** | Dependency can recover. | Rollback, backoff, cap attempts, monitor DLQ. |
| HTTP 503 from inventory service | Retryable with deadline | Recoverable yet risks backlog buildup. | Retry with backoff, circuit breaker, idempotency. |
| HTTP timeout **after calling payment** | **Indeterminate business outcome** | External service may have charged while response dropped. | Query status by paymentRequestId before calling again; never retry blindly. |
| Record already processed with same idempotency key | Logical success / duplicate | Side effect already finished previously. | Verify outcome, mark message complete per workflow. |
| Missing permissions on static resource | Needs configuration check | Likely persistent deployment mistake, not transient blip. | Operations alert; never tight-loop retry at high speed. |
| `NullPointerException` from bug | Implementation bug | Same input keeps failing until code is fixed. | Track incident, bounded rollback or quarantine; ship fix. |
| Broker connection lost during `commit()` | **JMS infrastructure / unknown** | Unknown whether transaction committed. | Retire untrusted session, recover connection, rely on idempotency. |

### 10.1. "Unretryable" errors are sometimes transient for the *system*

Suppose a producer emits a new enum value before the consumer is upgraded. The old handler classifies it as "invalid," yet once the new version deploys the payload becomes valid. If routed to a rejection queue right away, you need a **reprocessing workflow** after upgrading the consumer. Therefore, error codes/quarantine records should preserve minimum metadata: reason, schema version, business key, message source, timestamp, correlation ID, and a safe payload reference.

Never dump raw sensitive payloads (payment details or personal data) into public logs, alerts, or open rejection records. Quarantine stores need ACLs, retention policies, and access controls just like any store of potentially sensitive failure data.

### 10.2. A message can fail across multiple layers

Suppose a handler calls an external service:

1. External service processes successfully.
2. Handler begins `session.commit()`.
3. Broker records the commit, yet the response to the client drops.
4. `JMSException` is raised; connection supervisor also receives callback.
5. Worker recreates connection. If the broker never committed, the message may redeliver; if committed, it is no longer pending.

A broader `catch` cannot solve this: you must accept **indeterminate cross-system state** and use idempotency/reconciliation. In logs, always distinguish "request sent," "response received," "JMS committed," and "side effect verified."

## 11. Rules for organizing threads, resources, and lifecycle

### 11.1. A `Session` is not a shared utility across threads

In JMS, a session provides a single-threaded messaging context. When using `MessageListener` on a consumer, the broker/client orchestrates callbacks; **never let `ExceptionListener` or an external HTTP thread call `commit()` on the actively processing session**. Use separate independent sessions for concurrent workers, or an orchestrator ensuring only the session-owning thread touches it.

One connection can host multiple sessions, yet a serious connection error affects all underlying sessions. Hence manage connections at the supervisor layer and individual handlers/sessions at the worker layer.

### 11.2. Never close the connection directly inside the transport error callback

If the provider calls `ExceptionListener` while a `MessageListener` is running business logic, closing the connection directly inside the callback can race with an active commit/rollback. The lab's signal + supervisor pattern separates duties, yet in production **closing from the supervisor must still coordinate pausing reception and waiting for active handlers to exit**.

A typical sequence:

1. Mark the instance **unhealthy/not ready** and stop accepting new jobs.
2. Let active handlers complete within a bounded window if the connection still responds; otherwise record unknown outcome.
3. Close resources in a sensible order and log cleanup errors.
4. Reconnect with **bounded** exponential backoff and jitter—never tight-loop reconnects.
5. Create fresh sessions, consumers, and listeners; re-enable readiness only after health verification.

If using the **provider's failover/reconnect**, coordinate with it rather than running an application reconnect loop alongside a provider-driven loop.

### 11.3. Define container or framework responsibilities clearly

In applications using Spring JMS, Jakarta EE message-driven beans, or framework listener containers, the container may own sessions, transactions, and recovery. In that setup, **never arbitrarily call `session.commit()` or manually close the connection** if the framework manages lifecycle. Configure transaction managers, error handlers, and retry/DLQ at the framework layer. This lab is a **standalone JMS** example where the application directly owns the session.

## 12. Observing errors to know whether to fix client, broker, or business logic

A single `JMSException: connection failed` line is not enough to determine whether a message was lost. On failures, link **message → processing attempt → transaction → connection/broker** with meaningful fields.

| Log/metric field | What it helps explain |
|---|---|
| `stage`: `CONNECT` / `SEND` / `RECEIVE` / `COMMIT` / `ROLLBACK` / `BUSINESS` | At which step did failure happen, and which transaction might be impacted? |
| `exceptionClass`, `message`, `errorCode`, `linkedException` | Distinguishes JMS provider exceptions from business exceptions; pinpoints network/auth/storage causes. |
| `destination`, `brokerEndpoint`, `consumerInstance` | Is the client connected to the intended queue and broker? |
| `JMSMessageID` and `JMSCorrelationID` | Correlates delivery attempts and trace hops; never substitutes for business idempotency keys. |
| `businessKey`: `orderId`, `paymentRequestId` | Detects duplicate request execution across different JMS message IDs. |
| `JMSRedelivered`, `JMSXDeliveryCount` if present | Was the message redelivered, and what delivery count did broker/client record? |
| `transactionOutcome`: `COMMITTED` / `ROLLED_BACK` / `UNKNOWN` | Never log "ROLLED_BACK" when `commit()` merely threw an error. |
| `retryPolicy`, `backoff`, `DLQCount`, `queueBacklog` | Are transient errors triggering retry storms or growing backlog? |

**Structured log example (illustrative):**

```json
{
  "stage": "BUSINESS",
  "exceptionClass": "RetryableBusinessException",
  "destination": "lab.orders.in",
  "businessKey": "ORDER-43",
  "jmsMessageId": "ID:example",
  "redelivered": true,
  "deliveryCount": 2,
  "transactionOutcome": "ROLLED_BACK",
  "action": "RETRY_BY_BROKER_POLICY"
}
```

When `commit()` fails from a disconnect, the accurate value is `"transactionOutcome": "UNKNOWN"` until proven otherwise. Never force a success/failure label just to make dashboards look tidy. Also never log raw sensitive bodies, passwords, tokens, or card numbers; log allowed business keys, correlation IDs, and error codes.

### 12.1. Symptom-based diagnostic runbook

| Symptom | Priority checks | Remediation direction |
|---|---|---|
| Worker fails to initialize connection | `createConnection` error, host/port, TLS, credentials, `JMSSecurityException` if any. | Fix config, retry connect with backoff; listener cannot substitute for startup failures. |
| `ExceptionListener` fires, yet handler logs no business errors | Transport/broker, network, failover settings; inspect active sessions. | Treat connection as unhealthy, gather logs, recover connection per worker lifecycle. |
| `onMessage` repeatedly throws schema errors | Body/schema version and validation rules; business error codes. | Quarantine payload with reason, or apply bounded retry/DLQ policy. |
| Message redelivered even though external service succeeded | Lost ack/commit, crash after side effect, or unknown transactionOutcome. | Use idempotency key and reconcile side effects; review transaction boundaries. |
| Message "vanishes" after handler logs error and returns | Active ack mode, swallowed exceptions? | Fix commit/rollback/ack contract; add business-error tests. |
| Single `acknowledge()` clears multiple messages | Multiple messages on one `CLIENT_ACKNOWLEDGE` session. | Define session boundaries, switch to transactions, or design explicit batching. |
| DLQ grows rapidly after external API outage | Retry delay, max attempts, timeouts, circuit breaker, recovery capacity. | Throttle retry storms, restore dependency, use safe reprocessing workflow. |
| Duplicate business effects appear after broker restart | Redelivered messages or producer retries creating new JMS IDs. | Unique business-layer idempotency key and outcome reconciliation. |

### 12.2. Recommended metrics

A JMS worker needs observability across at least five groups:

1. **Connection health:** async callback count, reconnect count, time from disconnect to ready.
2. **JMS API errors:** `JMSException` count by stage and broker endpoint, especially `commit outcome unknown` counts.
3. **Business errors:** invalid payloads, retryable errors, unexpected exceptions by type and schema version.
4. **Processing progress:** consumer count, backlog, in-flight, throughput, processing latency, and message age.
5. **Retry/quarantine/DLQ:** redelivery count, terminal error rate, rejected queue and DLQ depth, reprocessing time.

Monitoring only "process is alive" is insufficient: the connection may be broken or consumers may be stuck inside business calls while the JVM stays up.

## 13. Hands-on failure testing matrix

You can use a dedicated lab broker to test the behaviors below. Only perform infrastructure fault tests on an isolated test instance you control; avoid shared brokers.

| Scenario | How to reproduce | Expected signals | Pass criterion |
|---|---|---|---|
| Valid payload | Send `ORDER|41|OK`. | `BUSINESS_OK; JMS COMMIT`. | Message leaves pending state after commit. |
| Unfixable payload | Send `ORDER|42|INVALID`. | `REJECTED; JMS COMMIT`. | Rejection record exists; original completes without infinite retries. |
| Temporary dependency failure | Send `ORDER|43|TEMP`. | `ROLLBACK` and redelivery per Classic policy. | Bounded retries/DLQ work without duplicate side effects. |
| No message | `receive(timeout)` in a separate synchronous consumer on an empty queue. | Returns `null` on timeout. | No bogus `JMSException` logged. |
| Broker stops while worker active | Stop lab broker while worker is connected. | Async callback and/or JMS API errors depending on timing. | Worker stops treating broken session as healthy. |
| Bad authentication | Supply wrong credentials when creating connection. | Exception from connection API. | Does not wait on `ExceptionListener` as sole error signal. |
| Broker disconnects mid-commit | Controlled fault injection at boundary. | Outcome may be unknown. | System never labels it "commit failed"; safe reprocessing via idempotency. |
| Crash after side effect, before ack | In an integration test, terminate worker at that point. | Message may redeliver. | Business state is not duplicated thanks to idempotency key. |

Not every failure mode can be verified with a plain broker stop. Lost commit responses, timeouts after broker accepts a send, callback races, and power loss typically require controlled fault injection. The lab above lets you observe branching error policies; it is not proof of end-to-end exactly-once or HA.

## 14. Scenario questions with answers

**Question 1.** A producer calls `send()` and catches `JMSException`. Can it conclude the broker never received the message?

**Answer:** No. The broker may have accepted the message before the response dropped. Retries must account for duplicates, use a business idempotency key, and verify state if business rules require it.

**Question 2.** `onMessage` calls a REST API and gets HTTP 503. Will `ExceptionListener` be invoked so the app retries?

**Answer:** No standard JMS mechanism turns a business REST error into an `ExceptionListener` callback. The handler classifies it as retryable, rolls back the transaction, or uses managed retries.

**Question 3.** A consumer uses `AUTO_ACKNOWLEDGE`; the handler catches `IllegalArgumentException`, logs it, and returns normally. Is the message guaranteed to be redelivered?

**Answer:** No. Returning normally can cause the provider to consider delivery complete in an asynchronous AUTO_ACK flow. Choose an appropriate acknowledgment/transaction mode and test it.

**Question 4.** A malformed message is sent to `orders.rejected` and the original is committed in the same transacted session. Is that the same as a broker DLQ?

**Answer:** While both isolate bad messages, **the mechanism differs**. The rejected queue receives records explicitly written by the application per classification; a DLQ is managed by broker/client redelivery policies and dead-letter strategies. Separate monitoring, retention, and reprocessing workflows are needed.

**Question 5.** `session.commit()` throws `JMSException`; should you immediately call `rollback()` and treat the message as unprocessed?

**Answer:** You cannot be sure the transaction never committed. The broker may already have recorded it. Treat the outcome as indeterminate, retire the untrusted session, and rely on idempotency/reconciliation to handle potential redelivery.

**Question 6.** When migrating a worker from Classic to Artemis, is changing only the broker URL enough?

**Answer:** No. You must pick the right client factory and dependencies, align `javax.jms` or `jakarta.jms`, map redelivery/DLQ policies, and verify failover/transactions on the new broker. Identical `ActiveMQConnectionFactory` simple class names do not imply equivalent implementations.

## 15. Key takeaways

**`ExceptionListener`** is an asynchronous signal of a serious **connection-level** failure and should notify a supervisor. **`JMSException`** arises directly from **JMS API** calls; errors during `send` or `commit` in particular can leave indeterminate outcomes. **Business errors inside `onMessage`** must be classified explicitly: commit/ack on success; roll back for bounded retries on transient errors; quarantine permanently invalid payloads and complete the original within the right transaction boundary.

In both ActiveMQ Classic and Artemis, guarding against message loss and duplicate side effects requires combining **acknowledgments/transactions, redelivery/DLQ, idempotency, and connection-state monitoring**. A lone `try/catch` or standalone error callback never replaces these boundaries.

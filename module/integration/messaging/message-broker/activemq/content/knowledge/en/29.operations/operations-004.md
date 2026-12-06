# Graceful Shutdown, Pausing Delivery, and Handling In-Flight Messages

> **Chapter:** Operations  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis in asynchronous communication with queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Focus:** Coordinating shutdown across layers: stopping new workload ingress, pausing consumer delivery, letting active callbacks finish, committing/rolling back transactions properly, releasing JMS resources, and stopping the broker within operational deadlines. This guide distinguishes **JMS Connection.stop**, **consumer/session close**, **queue pause**, **address block**, **broker graceful shutdown**, and how to verify no messages are lost during deploys/restarts.

## 1. "Stopping the Application" Does Not Equal "Finishing Message Processing"

A worker receives `CreateInvoice` commands from queue `billing.invoice.jobs`. When the process is stopped abruptly, three states may exist:

1. Messages not yet dispatched by the broker: still sitting in the queue.
2. Messages already dispatched or sitting in a prefetch buffer whose callbacks have not finished.
3. Callbacks that have written data to the database while the JMS transaction has not committed/acked yet.

Closing the process immediately while in state 2 or 3 can trigger message redelivery. Redelivery is necessary to protect delivery guarantees, but if side effects were already committed before the JMS commit, business logic may execute twice.

**Graceful shutdown** must define clear boundaries for what work may still start, how far in-flight work is allowed to finish, and what happens to uncommitted work when the shutdown deadline expires.

### 1.1. Four Goals to Achieve

- **Quiesce ingress:** stop accepting new work from upstream or throttle producers.
- **Stop new delivery:** stop dispatching new messages to the worker preparing to shut down.
- **Drain in-flight:** wait for already-started callbacks/handlers to finish and finalize transactions.
- **Release resources:** close consumers, sessions, connections, and finally the broker in the proper order.

No single operation accomplishes all four. For example, JMS `Connection.stop()` only pauses **delivery to consumers on that connection**; it **does not stop producers from sending messages over that connection**. Artemis `QueueControl.pause()` stops delivering messages from the queue, yet the broker still accepts/routes new messages. Broker graceful shutdown manages server lifecycle and client connections—it does not independently prove business side effects are complete.

```mermaid
flowchart TD
    A["RUNNING<br/>producer + consumer active"] --> B["QUIESCING_INGRESS<br/>stop new ingress"]
    B --> C["STOP_NEW_DELIVERY<br/>pause consumer dispatch"]
    C --> D["DRAIN_IN_FLIGHT<br/>wait for current callbacks / handlers"]
    D --> E{"All transactions<br/>committed or rolled back?"}
    E -->|Yes| F["CLOSE RESOURCES<br/>consumer → session → connection"]
    F --> G["STOPPED"]
    E -->|Grace deadline expired| H["ABORT / FORCE CLOSE<br/>record in-doubt, let broker recover"]
    H --> G
```

### 1.2. Scope of This Guide

This guide focuses on:

- Portable JMS APIs for `Connection`, `MessageConsumer`, `Session`, transactions, and acknowledgments.
- How to pause/resume queues in ActiveMQ Classic and Artemis.
- How to block ingress on an Artemis address.
- Broker graceful shutdown and Classic administrative commands.
- Spring `DefaultMessageListenerContainer` and application shutdown deadlines.
- Testing rolling deployments, process termination, redelivery, and message integrity.

## 2. Distinguishing Layers of "Pause" and "Stop"

| Operation | Stops Producers Sending? | Stops Broker Dispatch? | Waits for Running Listeners? | Impact on Uncommitted Messages |
|---|---|---|---|---|
| `Connection.stop()` | **No** | Yes, for all consumers on the connection | **Yes**: must wait for active listeners to return | Session stays open; app can commit/rollback before closing |
| `MessageConsumer.close()` | No | Closes that consumer | Yes: waits for active `receive`/listener on that consumer to finish | Does not automatically ack/rollback the session's transaction |
| `Session.close()` | No | Closes consumers on the session | Yes: orderly shutdown of message processing | **Transacted session rolls back in-progress transaction** |
| `Connection.close()` | Closes connection so producers cannot use it either | Closes sessions/consumers | Waits for in-progress processing per JMS contract | In-progress transacted session transactions roll back |
| Classic `QueueViewMBean.pause()` | No | **Yes**: pauses queue dispatch | Does not replace counting/waiting for business callbacks | Pending messages stay in queue; in-flight must be checked separately |
| Artemis `QueueControl.pause()` | No | **Yes**: queue receives but does not deliver | Does not replace app-side drain counter | Messages stay in queue; in-flight must be reconciled separately |
| Artemis `AddressControl.block()` | **Throttles producers**: issues no more credits | Does not automatically pause consumers | No | Existing queue can keep draining via consumers |
| Artemis `AddressControl.pause()` | No; address still accepts messages | Pauses delivery for queues bound to the address | Does not automatically wait for app callbacks | New messages still accepted, not yet delivered |
| Broker graceful shutdown | Stops accepting new connections per broker policy | On server shutdown, resources stop | Waits for clients to disconnect per config | Does not prove all business transactions completed |

**A good shutdown workflow usually combines several operations.** The application coordinates ingress and listener lifecycle; the broker provides pause/block and server shutdown; JMS transactions determine whether a message is confirmed or must be redelivered.

## 3. Portable JMS: Connection.stop Is the Starting Point to Halt Delivery

Jakarta Messaging 3.1 defines `Connection.stop()` as temporarily pausing message delivery to all consumers of the connection:

- Synchronous `receive()` calls block and receive no new messages while the connection is stopped.
- Messages are not delivered to any `MessageListener` while stopped.
- The `stop()` call does not return until delivery has been paused.
- If a listener is running, the provider must wait for that listener to return before `stop()` returns.
- Connection/session services remain available to completing listeners.
- `Connection.stop()` **does not affect sending** over the connection.

Thus, `stop()` can be called from a coordinating thread outside the listener to prevent new callbacks and wait for active callbacks to finish.

### 3.1. Do Not Call Connection.stop From Inside That Connection's Listener

The JMS specification allows a provider either to throw `IllegalStateException` or to stop the connection while waiting for other listeners to finish. Because both behaviors are permitted, portable code should invoke `stop()` from a **lifecycle thread**, shutdown hook, or another control thread.

Wrong:

```java
consumer.setMessageListener(message -> {
    // Do not do this: calling stop() on the very connection
    // running this callback is not portable.
    connection.stop();
});
```

Structurally correct:

```java
// Shutdown coordinator thread:
connection.stop(); // waits for running callbacks to return

// Listener thread only processes and commits/rolls back its message.
```

### 3.2. stop Does Not Close the Connection or Stop Producers

After calling `connection.stop()`:

- `connection.start()` can be called to resume delivery.
- Producers on the same connection can still send messages.
- The broker can still accept messages from other producers.
- The queue continues accumulating pending messages while consumers are paused.

Therefore, if the goal is maintenance of **the broker or destination itself**, stop upstream producers or apply broker-level ingress controls first. If you only want to pause a listener group, `Connection.stop()` may suffice.

### 3.3. MessageConsumer.close and Session.close Have Different Semantics

`MessageConsumer.close()`:

- Releases the consumer.
- Waits for an active `receive()` call on that consumer to finish.
- If a `MessageListener` is running on another thread, waits for the listener to return.
- Does not alter session acknowledgment or transaction state.

`Session.close()`:

- Stops all message processing for the session in an orderly manner.
- Waits for running listeners/`receive()` calls to complete.
- If the session is transacted, **rolls back any in-progress transaction**.
- Does not require closing individual producers/consumers first; closing the session suffices for the provider to release session resources.

`Connection.close()` closes associated sessions and resources. If a transacted session has an uncommitted transaction, that transaction must roll back.

**Do not use `consumer.close()` as a substitute for `session.commit()`.** A consumer only manages a subscription/consumer handle; acknowledgment and transactions belong to the session.

## 4. Acknowledgment Determines What Happens to In-Flight Messages

Graceful shutdown must know which acknowledgment mode the worker uses. The exact same connection close can yield different outcomes depending on mode.

| Mode | On Successful Processing | When Listener/Worker Stops Mid-Flight | On Session/Connection Close |
|---|---|---|---|
| `AUTO_ACKNOWLEDGE` | Provider auto-acks per JMS rules when listener or sync receive completes | If listener has not completed, message may be redelivered on connection loss; must test provider path | Does not force-ack incomplete messages; running callback is allowed to finish per contract |
| `CLIENT_ACKNOWLEDGE` | App calls `message.acknowledge()` | If unacked, message may redeliver | Close does not auto-force acknowledge |
| `DUPS_OK_ACKNOWLEDGE` | Provider may ack lazily and duplicates can occur | Unacked messages may redeliver | Tolerating duplicates is part of semantics |
| `SESSION_TRANSACTED` | App calls `session.commit()` | Uncommitted transactions roll back/recover | Closing a transacted session rolls back in-progress transactions |

### 4.1. Why Transactions Suit Workers Needing Controlled Drain

With a transacted session, each transaction groups message receives and sends into one unit of work. On commit:

- Input messages in the transaction are acknowledged.
- Output messages sent in the same transaction are finalized.
- The broker can release messages from the queue per transaction semantics.

On rollback:

- Input messages are recovered/redelivered.
- Output messages sent inside the transaction are discarded.

A worker processing one message per commit can be expressed as:

```java
Message message = consumer.receive(1000L);
if (message != null) {
    try {
        processBusinessOperation(message);
        session.commit();
    } catch (Exception failure) {
        session.rollback();
    }
}
```

During shutdown, the active listener is allowed to finish processing and commit. If the grace deadline expires or the process is killed before commit, the uncommitted transaction will be recovered by the broker when the connection/session closes or drops.

### 4.2. Database Commit Before JMS Commit Can Create Duplicates

Example:

```text
1. Consumer receives event E-100.
2. Database commits invoice E-100 successfully.
3. Process is killed before session.commit().
4. Broker redelivers E-100 to another worker.
5. Worker executes business logic again.
```

A JMS transaction does not automatically wrap a local database transaction. For safe shutdown/retries:

- Use a stable `eventId` across redeliveries.
- Maintain an inbox/unique constraint in the database keyed by the business event key.
- Make business operations idempotent.
- If DB + broker atomicity is required, consider JTA/XA or transactional outbox/inbox per topology.
- Never generate a new business ID simply because a message was redelivered.

**The goal of graceful shutdown is to finish work within the deadline; idempotency protects the system when work cannot finish within that deadline.**

## 5. Java Lab: Transacted Listener Completing Callbacks Before Closing

The lab uses ActiveMQ Classic client 5.19.12, Java 17, and Maven. The example runs against a Classic broker over OpenWire. With Artemis, the same JMS semantics apply, though native Jakarta projects use `jakarta.jms` and matching client artifacts; do not mix `javax.jms` and `jakarta.jms` in the same source.

### 5.1. Maven pom.xml

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.operations</groupId>
  <artifactId>graceful-jms-consumer</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

### 5.2. Java GracefulJmsConsumer.java

Create `src/main/java/demo/GracefulJmsConsumer.java`:

```java
package demo;

import org.apache.activemq.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageListener;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.time.Instant;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public final class GracefulJmsConsumer {
    private static final String QUEUE = "lab.operations.work";

    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        Connection connection;
        if (user == null || user.isBlank()) {
            connection = factory.createConnection();
        } else {
            if (password == null) {
                throw new IllegalArgumentException(
                        "BROKER_PASSWORD is required with BROKER_USER");
            }
            connection = factory.createConnection(user, password);
        }

        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        Queue queue = session.createQueue(QUEUE);
        MessageConsumer consumer = session.createConsumer(queue);

        CountDownLatch stopRequested = new CountDownLatch(1);
        AtomicBoolean closed = new AtomicBoolean(false);

        MessageListener listener = message -> {
            String eventId = safeEventId(message);
            try {
                process(message);
            } catch (Exception processingFailure) {
                try {
                    session.rollback();
                    System.err.println(
                            "ROLLED_BACK eventId=" + eventId
                            + " reason=" + processingFailure.getMessage());
                } catch (JMSException rollbackFailure) {
                    processingFailure.addSuppressed(rollbackFailure);
                    System.err.println(
                            "ROLLBACK_FAILED eventId=" + eventId
                            + " reason=" + rollbackFailure.getMessage());
                    stopRequested.countDown();
                }
                return;
            }

            try {
                session.commit();
                System.out.println(
                        "COMMITTED eventId=" + eventId
                        + " at=" + Instant.now());
            } catch (JMSException commitFailure) {
                // Commit outcome may be unknown if the response
                // was lost after the broker processed the transaction.
                System.err.println(
                        "COMMIT_OUTCOME_UNKNOWN eventId=" + eventId
                        + " reason=" + commitFailure.getMessage());
                stopRequested.countDown();
            }
        };

        consumer.setMessageListener(listener);

        Runtime.getRuntime().addShutdownHook(
                new Thread(stopRequested::countDown,
                        "graceful-shutdown-signal"));

        try {
            connection.start();
            System.out.println("LISTENER_STARTED queue=" + QUEUE);

            // Main/lifecycle thread waits for SIGTERM, Ctrl+C, or commit error.
            stopRequested.await();

            System.out.println("STOP_REQUESTED at=" + Instant.now());

            // Must be called from coordinator thread, not inside onMessage.
            // stop() blocks new delivery and waits for active callback to finish.
            connection.stop();

            // After stop(), no listener callback is still running.
            consumer.close();
            session.close(); // transacted session: rolls back if in-progress
            connection.close();
            closed.set(true);

            System.out.println("LISTENER_STOPPED at=" + Instant.now());
        } finally {
            if (!closed.get()) {
                closeQuietly(consumer);
                closeQuietly(session);
                closeQuietly(connection);
            }
        }
    }

    private static void process(Message message) throws Exception {
        if (!(message instanceof TextMessage textMessage)) {
            throw new IllegalArgumentException(
                    "Expected TextMessage, got "
                    + message.getClass().getName());
        }

        String eventId = message.getStringProperty("eventId");
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        // Replace with real business logic. DB/API side effects need idempotency
        // by eventId because DB commit and JMS commit are not atomic by default.
        System.out.println("PROCESSING eventId=" + eventId
                + " body=" + textMessage.getText());

        Thread.sleep(1500L);
    }

    private static String safeEventId(Message message) {
        try {
            String eventId = message.getStringProperty("eventId");
            return eventId == null ? "<missing>" : eventId;
        } catch (JMSException ignored) {
            return "<unreadable>";
        }
    }

    private static void closeQuietly(MessageConsumer consumer) {
        try {
            consumer.close();
        } catch (Exception ignored) {
            // Preserve the original shutdown failure.
        }
    }

    private static void closeQuietly(Session session) {
        try {
            session.close();
        } catch (Exception ignored) {
            // Closing a transacted session rolls back work in progress.
        }
    }

    private static void closeQuietly(Connection connection) {
        try {
            connection.close();
        } catch (Exception ignored) {
            // Broker will recover uncommitted work after connection loss.
        }
    }
}
```

### 5.3. Why Ordering in Code Matters

1. The shutdown hook only signals `stopRequested`; it does not directly call JMS methods.
2. The main thread calls `connection.stop()` to halt delivery and wait for running listeners to return.
3. Once `stop()` returns, active callbacks have finished; only then are consumer/session/connection closed.
4. `session.close()` is the final safeguard: if a transaction is still open, the JMS provider must roll it back.
5. `closed` avoids duplicate cleanup; it **does not** replace transaction state or idempotency.

### 5.4. Bounding Shutdown Time

`Connection.stop()` takes no timeout parameter. If `process()` hangs indefinitely or waits on an external dependency with no timeout, `stop()` can wait forever.

In production:

- Set strict timeouts on DB/API and all external calls.
- Enforce a business deadline per message.
- Set the orchestrator's `terminationGracePeriodSeconds` larger than expected drain duration.
- Track active callback count and callback start timestamps.
- When the grace deadline expires, allow the process to be force-terminated per policy; uncommitted messages will be recovered/redelivered by the broker.
- Use idempotency for cases where side effects completed before the JMS commit was confirmed.

Do not arbitrarily call `Thread.stop()` to forcibly interrupt callbacks. It can leave locks/transactions/resources in an inconsistent state.

## 6. Pausing Workers Using Synchronous Receive

A worker polling with `consumer.receive(timeout)` has no `onMessage` callback, so shutdown coordination differs slightly.

Pattern:

```java
while (!draining.get()) {
    Message message = consumer.receive(1000L);

    if (message == null) {
        continue;
    }

    try {
        process(message);
        session.commit();
    } catch (Exception failure) {
        session.rollback();
    }
}
```

On shutdown:

1. Set `draining=true` from a control thread.
2. Optionally call `connection.stop()` to halt delivery on the connection.
3. Because `receive(1000)` has a finite timeout, the polling thread exits the loop once `receive` returns `null` and observes the drain flag.
4. Join the worker thread to ensure processing outside JMS APIs has finished.
5. Close consumer, session, and connection.

If `consumer.close()` is called from the coordinator thread while another thread is in `receive()`, the JMS provider must wait for the active `receive()` to finish; `receive()` may return `null` or a message depending on state at close time. Therefore, the worker must still handle a final returned message properly before exiting. **Never treat `null` alone as a shutdown signal**, since `null` can also be a normal timeout.

## 7. Spring JMS: Stopping Listener Containers and Waiting for Callbacks

With Spring `DefaultMessageListenerContainer` (DMLC), listener lifecycle is managed by the container. Do not manually close a `Connection` or `Session` owned by the container.

Java configuration example:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.listener.DefaultMessageListenerContainer;
import org.springframework.jms.listener.SessionAwareMessageListener;

@Configuration
public class InvoiceListenerConfiguration {

    @Bean
    DefaultMessageListenerContainer invoiceListener(
            ConnectionFactory connectionFactory,
            SessionAwareMessageListener<?> invoiceHandler) {

        DefaultMessageListenerContainer container =
                new DefaultMessageListenerContainer();

        container.setConnectionFactory(connectionFactory);
        container.setDestinationName("billing.invoice.jobs");
        container.setMessageListener(invoiceHandler);
        container.setSessionTransacted(true);
        container.setConcurrentConsumers(4);
        container.setMaxConcurrentConsumers(4);
        container.setReceiveTimeout(1000L);
        container.setRecoveryInterval(5000L);

        return container;
    }
}
```

`SessionAwareMessageListener` in the example is a listener variant that receives the `Session` in its callback. A standard `MessageListener` can be used if the handler does not need direct session access; transactions are still managed by the container.

Stopping the container and awaiting callbacks:

```java
import org.springframework.jms.listener.DefaultMessageListenerContainer;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ListenerShutdown {

    public static void stopAndAwait(
            DefaultMessageListenerContainer container,
            long timeoutSeconds) throws InterruptedException {

        CountDownLatch stopped = new CountDownLatch(1);

        container.stop(stopped::countDown);

        if (!stopped.await(timeoutSeconds, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "JMS listener did not stop within "
                    + timeoutSeconds + " seconds");
        }
    }
}
```

Spring's `stop(Runnable callback)` invokes the callback once listener processing has genuinely stopped. Use the callback to coordinate lifecycle shutdown, then let the Spring context/container perform its resource destruction steps.

### 7.1. Spring Boot Shutdown Timeout

You can configure the duration for a lifecycle shutdown phase:

```yaml
spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
```

This value is the timeout for Spring-managed lifecycle phases; it **does not automatically place timeouts on DB calls or message handlers**. Handlers still need their own timeouts, and DMLC must be managed properly via lifecycle.

`server.shutdown=graceful` only governs graceful shutdown of the embedded web server. Do not assume JMS listeners, producers, or custom executors automatically drain properly just from enabling that web server setting.

### 7.2. Things to Avoid with DMLC

- Do not call `connection.close()` on a connection owned by DMLC.
- Do not call `session.commit()` manually if a transaction manager/container controls the session.
- Do not call `container.stop()` from inside a callback running on that very listener if avoidable; coordinate from a lifecycle thread.
- Do not assume `stop()` clears queues or drains backlogs; it only stops the listener.
- Do not use an external `CachingConnectionFactory` as an independent cache if DMLC stop/restart depends on container-managed connection caching. Spring recommends letting the listener container manage resource caching aligned with its lifecycle.

## 8. ActiveMQ Classic: Pausing Dispatch, Stopping Broker, and Failover

### 8.1. Pause/Resume Queue via JMX

Classic `QueueViewMBean` provides:

- `pause()`: pauses dispatch to consumers.
- `resume()`: resumes dispatch.
- `isPaused()`: checks pause state.

Example queue MBean:

```text
org.apache.activemq:
  type=Broker,
  brokerName=<brokerName>,
  destinationType=Queue,
  destinationName=<queueName>
```

When `pause()` is called:

- Pending messages remain in the queue.
- Producers can still send new messages.
- Existing consumers may still hold already-dispatched in-flight messages.
- `pause()` must not be treated as waiting for business callbacks to finish.

For queue maintenance, use this sequence:

1. Stop upstream producers or throttle ingress.
2. Call `QueueViewMBean.pause()` to stop dispatching new messages.
3. Wait for the consumer application's in-flight counter to reach 0.
4. Reconcile `InFlightCount`, `QueueSize`, transaction state, and business outcomes.
5. Close consumers or proceed with broker shutdown.
6. When maintenance finishes, call `resume()` if the broker stays running and the queue needs to resume delivery.

**Classic `pause()` is not a producer block.** If upstream keeps sending, queue backlog can still grow while paused.

### 8.2. Example Calling QueueViewMBean via JMX

The snippet below illustrates administrative calls through an authenticated `MBeanServerConnection` connected to the broker:

```java
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;

static void pauseClassicQueue(
        MBeanServerConnection jmx,
        String brokerName,
        String queueName) throws Exception {

    ObjectName objectName = new ObjectName(
            "org.apache.activemq:type=Broker,"
            + "brokerName=" + ObjectName.quote(brokerName)
            + ",destinationType=Queue,"
            + "destinationName=" + ObjectName.quote(queueName));

    jmx.invoke(
            objectName,
            "pause",
            new Object[0],
            new String[0]);
}

static void resumeClassicQueue(
        MBeanServerConnection jmx,
        String brokerName,
        String queueName) throws Exception {

    ObjectName objectName = new ObjectName(
            "org.apache.activemq:type=Broker,"
            + "brokerName=" + ObjectName.quote(brokerName)
            + ",destinationType=Queue,"
            + "destinationName=" + ObjectName.quote(queueName));

    jmx.invoke(
            objectName,
            "resume",
            new Object[0],
            new String[0]);
}
```

`ObjectName.quote()` escapes broker/queue names containing special characters. Remote JMX access must be secured; never expose unauthenticated JMX ports to public networks.

### 8.3. BrokerService.stopGracefully Is Specific to Broker Networks

ActiveMQ Classic has the API:

```java
brokerService.stopGracefully(
        "openwire",
        "orders\\..*",
        60_000L,
        1_000L);
```

Parameters:

- `connectorName`: regex matching the connector clients are connected to.
- `queueName`: regex matching queues to monitor.
- `timeout`: maximum wait duration.
- `pollInterval`: interval between checks.

Per the Classic API, this method:

1. Stops the specified connector.
2. Checks pending messages on queues matching the regex.
3. Assumes clients fail over to another broker and pending messages are forwarded.
4. Once no pending messages remain per the check condition, stops the broker.

This suits specific network-of-brokers/failover topologies. It is **not** a generic wait-for-all-business-callbacks mechanism for applications, does not replace checking worker transactions/in-flight work, and does not guarantee external DB side effects have finished.

### 8.4. Stopping Classic via Script

For background brokers, the Classic script provides:

```bash
bin/activemq stop
```

The script attempts a shutdown task first. Per the shell script documentation, if the shutdown task does not finish within 30 seconds (configurable), the script kills the process. Thus, this command is a **process stop command with fallback**, not a verified application drain plan.

For foreground brokers, `Ctrl+C` lets the JVM run shutdown hooks. Avoid `kill -9` or forced process termination as routine operations; only force-terminate after the grace deadline expires and the runbook records in-flight state.

## 9. ActiveMQ Artemis: Pausing Queues, Blocking Addresses, and Graceful Server Shutdown

Artemis provides distinct controls at the queue, address, and server levels. Choose the right level.

### 9.1. QueueControl.pause and resume

`QueueControl.pause()`:

- Stops queue delivery to consumers.
- The queue still accepts messages routed to it.
- When `resume()` is called, delivery resumes for waiting messages.

Appropriate when you want to **temporarily pause dispatch** for a queue while investigating/maintaining consumers. Because producers can still send, backlog can grow during the pause.

MBean ObjectName format:

```text
org.apache.activemq.artemis:
  broker=<brokerName>,
  component=addresses,
  address="<address>",
  subcomponent=queues,
  routing-type="anycast",
  queue="<queueName>"
```

The MBean interface is `org.apache.activemq.artemis.api.core.management.QueueControl`. Administrators can invoke `pause()`/`resume()` via JMX, management messages, or Web Console.

### 9.2. AddressControl.pause vs. AddressControl.block

| Operation | Producer Sending Messages | Queue Delivery | Scope |
|---|---|---|---|
| `AddressControl.pause()` | Messages are still accepted/routed | Pauses delivery to queues bound to the address | All queues bound to the address; newly created queues also stay paused until resume |
| `AddressControl.block()` | Stops issuing producer credits to existing and new producers | Queues can continue delivering to drain | Halts ingress through the address via credit flow control |
| `AddressControl.resume()` | Resumes address operation after pause | Delivery resumes | Resumes address |
| `AddressControl.unblock()` | Resumes issuing producer credits | Does not resume a paused queue | Resumes producer flow |

**To quiesce ingress while draining queues, `block()` is more appropriate than `pause()`.** When blocked, producers may wait for credits; upstream applications need timeouts/backpressure and must not tie up request threads indefinitely.

### 9.3. Queue Disable and Enable

`QueueControl.disable()` prevents new messages from being routed to the queue, while consumers can keep operating to inspect existing messages. When `enable()` is called, the queue resumes receiving routed messages.

Use this to isolate a queue from routing during investigation. It is distinct from queue pause:

- `pause`: still receives messages, does not deliver.
- `disable`: does not receive messages routed to the queue.
- `block address`: stops granting producer credits on the address.
- `resume`: resumes delivery after pause.

Do not use disable to "pause consumers" if producers still need the queue to accept messages during maintenance.

### 9.4. Configuring Graceful Shutdown on an Artemis Broker

In `etc/broker.xml`, add or update two properties inside the existing `<core>` element:

```xml
<core>
  <!-- Existing core configuration -->

  <graceful-shutdown-enabled>true</graceful-shutdown-enabled>
  <graceful-shutdown-timeout>30000</graceful-shutdown-timeout>

  <!-- Existing core configuration -->
</core>
```

Meaning:

- `graceful-shutdown-enabled=true`: when broker shutdown is requested, it blocks new client connections and waits for existing connections to be closed by clients before completing shutdown.
- `graceful-shutdown-timeout=30000`: waits up to 30 seconds before forcibly disconnecting remaining connected clients.
- Default `graceful-shutdown-enabled=false`.
- Default `graceful-shutdown-timeout=-1`, meaning wait indefinitely.

**Broker graceful shutdown waits for connections to close, not for queues to empty.** If clients hold long-lived connections without a self-closing lifecycle, the broker can wait indefinitely when timeout is `-1`. Conversely, setting too short a timeout can sever connections while listeners are still running.

A proper maintenance plan still requires quiescing producers, draining consumers, and closing client connections before requesting broker shutdown.

## 10. Operational Procedure: Rolling Shutdown of a Consumer Instance

Suppose three replicas process queue `billing.invoice.jobs`. The goal is to deploy a new replica without creating processing gaps or duplicate side effects.

### Step 1 — Stop Accepting New Business Requests on the Stopping Instance

- Mark the instance as not-ready so the load balancer stops sending new requests.
- If an HTTP endpoint produces messages, stop accepting new requests or route to other replicas.
- Ensure internal outboxes/producers do not keep emitting new events during shutdown if hosted in the same instance.
- Do not assume `Connection.stop()` prevents producer sends; it only pauses delivery to consumers.

### Step 2 — Stop Listener Delivery

- For raw JMS listeners: call `Connection.stop()` from the lifecycle thread.
- For Spring DMLC: call `container.stop(callback)`.
- For broker-managed maintenance: use queue pause if pausing dispatch at the queue level.
- Do not pause the whole queue if remaining replicas still need to process messages from that queue.

### Step 3 — Wait for In-Flight Callbacks

Monitor:

- Number of running handlers.
- Longest active handler duration.
- Transactions in progress/awaiting commit.
- Abnormal spikes in redelivery/rollback.
- Pending database/API calls.

When `Connection.stop()` or the DMLC callback signals listeners have stopped, verify the application in-flight counter is at 0.

### Step 4 — Finalize Transactions and Close Resources

- Callback succeeded: commit transaction.
- Callback failed: roll back per policy, record error/metrics.
- Commit exception: mark outcome unknown, rely on idempotency and reconcile business state.
- Close application-owned consumer/session/connection; let the Spring container manage resources it owns.

### Step 5 — Verify Instance Stopped

- No active listeners remain.
- No in-flight business operations remain.
- Connections are closed.
- Queue still holds normal pending messages for remaining replicas to process.
- Durable subscriptions were not unintentionally unsubscribed.

### Step 6 — Deploy/Start the New Instance

When the new instance is ready:

- Listeners re-register on queues/subscriptions.
- Consumer count rises to expected level.
- Throughput/commit rate returns to normal.
- Redelivery does not spike abnormally.
- Oldest outstanding age stays within SLO.

## 11. Broker Maintenance Procedure: Quiesce Ingress Then Drain

### 11.1. Artemis

1. Put upstream producers into drain/maintenance mode.
2. Call `AddressControl.block()` on addresses to quiesce if stray producers must be blocked.
3. Keep consumers running to drain current backlog.
4. Wait for queue depth, delivering count, and business in-flight counts to reach acceptable levels.
5. Stop listeners/client connections in a controlled manner.
6. Request broker shutdown with `graceful-shutdown-enabled=true`.
7. Verify process stopped, backup/HA node is ready, and persistent data state is intact.

If you need to **temporarily pause delivery** while keeping the broker accepting messages, use queue/address pause instead of block. If you need to block ingress while still draining, use address block.

### 11.2. Classic

1. Stop upstream producers or coordinate producer failover.
2. If queue dispatch needs pausing, call `QueueViewMBean.pause()`.
3. Wait for consumer applications to finish running callbacks, commit/rollback, and verify `InFlightCount`.
4. For network-of-brokers/failover topologies with designed forwarding, consider `BrokerService.stopGracefully(connectorName, queueNameRegex, timeout, pollInterval)`.
5. Stop the broker via script/JMX once drain conditions are met.
6. Verify the persistent store and standby/backup broker per HA design.

Do not use `stopGracefully()` as a blanket substitute for draining business transactions across all topologies. That API relies on connector/queue matching and specific failover/forwarding mechanics.

## 12. Grace Deadlines, Timeouts, and Force Termination

Graceful shutdown cannot wait indefinitely in orchestrated environments. Establish a unified deadline.

Example:

```text
terminationGracePeriodSeconds = 90s

0s    : instance receives SIGTERM / drain signal
0-5s  : readiness=false, stop new ingress
5s    : pause consumer delivery
5-60s : active callbacks complete and commit/rollback
60s   : verify in-flight, close JMS resources
75s   : clean up executors/HTTP/server
90s   : orchestrator may force-kill process if still running
```

Milestones are illustrative; base them on p99 handler duration, downstream timeouts, broker response times, and consumer concurrency.

### 12.1. What Happens When the Grace Deadline Expires?

- Committed transactions: messages are acknowledged per transaction semantics.
- Uncommitted transactions: closing or losing the session/connection causes the broker to recover/redeliver.
- Callback committed DB but not JMS: message may re-run; inbox/idempotency must prevent duplicates.
- Commit response lost: outcome may be unknown; reconcile `eventId` and business state.
- Process receives SIGKILL: no shutdown hook cleanup runs; the broker detects connection loss and recovers unacked messages.

**Never promise exactly-once simply because shutdown is graceful.** Exactly-once business effects require dedicated idempotency/transactional boundaries.

### 12.2. Timeouts Must Be Set at Every Layer

| Timeout | Protects What | If Too Short | If Too Long |
|---|---|---|---|
| Handler timeout | DB/API/business processing | Rolls back work that could still succeed | Prolonged shutdown |
| JMS send/receive timeout | Threads waiting on broker | Early exceptions, requires controlled retries | Threads held indefinitely |
| Graceful listener timeout | Waiting for active callbacks to finish | Force shutdown while still in-flight | Deployment hangs |
| Artemis `graceful-shutdown-timeout` | Waiting for clients to disconnect | Force-disconnects working clients | Broker waits too long |
| Kubernetes termination grace | Time for process to stop cleanly | SIGKILL before cleanup | Slow rollouts, stale pods linger |

Do not set every timeout to the same number. The grace deadline must exceed the time needed for listener stop + resource cleanup; handler timeouts must be shorter than the remaining allowed window.

## 13. Topics and Durable Subscriptions When Consumers Pause

With queues, messages wait in the queue until a consumer receives and acks them. With topics, subscription type matters:

- **Non-durable subscription:** offline subscribers can miss messages published while offline.
- **Durable subscription:** the broker retains messages for the subscription per policy, even when consumers temporarily disconnect.
- **Shared durable subscription:** multiple consumers can share processing of a durable subscription depending on provider/JMS version.

When shutting down a durable subscriber:

- Close consumers/connections properly.
- Keep `clientID`/subscription identity intact per configuration.
- Do not call `unsubscribe(subscriptionName)` if the intent is only to pause the subscriber.
- Upon restart, recreate consumers on that durable subscription to receive the backlog.

`unsubscribe()` deletes the durable subscription and may purge its waiting backlog per provider semantics. Never use it during routine graceful shutdown.

With Classic Virtual Topics, each consumer group has its own queue; shutting down one group retains backlog in that group's queue. With Artemis multicast, each subscription queue has its own backlog and lifecycle. Monitor each subscription queue while draining.

## 14. Observability: Knowing When Drain Is Truly Complete

A `Shutdown complete` log line is not enough. Metrics and logs are needed for each phase.

| Metric/Log | Meaning | Completion Condition |
|---|---|---|
| `shutdown_phase` | RUNNING/QUIESCING/DRAINING/CLOSING/STOPPED | Reaches STOPPED |
| `readiness` | Is instance accepting new requests? | Not-ready before stopping listeners |
| `listener_active_count` | Currently running listener callbacks | Drops to 0 |
| `inflight_business_count` | Currently executing business handlers | Drops to 0 |
| `jms_transaction_in_progress` | Uncommitted/unrolled-back transactions | Drops to 0 |
| `jms_commit_total` | Successful commits | Stops increasing after stop |
| `jms_rollback_total` | Rollbacks | Classified by reason |
| `jms_commit_unknown_total` | Unknown commit outcomes | Reconciled |
| `queue_message_count` | Broker backlog | Matches shutdown objective |
| `queue_delivering_count` | Dispatched unacked messages | Drops to 0 when queue drain is required |
| `consumer_count` | Registered consumers | Drops by expected instance count |
| `redelivery_total` | Redelivered messages | No abnormal spike after shutdown |
| `shutdown_duration_seconds` | Duration from signal to stop | Within grace budget |
| `shutdown_deadline_exceeded_total` | Shutdown missed deadline | Covered by alert/runbook |

### 14.1. Do Not Equate an Empty Queue with Finished Business Work

A queue can be empty while messages sit in consumer prefetch/in-flight buffers. Conversely, a queue holding backlog is not necessarily an error when shutting down only one consumer replica while remaining replicas keep processing.

For Artemis, inspect `QueueControl.getMessageCount()` alongside `getDeliveringCount()` and application in-flight metrics. For Classic, inspect `QueueSize` and `InFlightCount` on the destination MBean alongside handler metrics. Broker numbers are only half the picture; DB/API transactions need their own metrics.

## 15. Failure Injection: Testing Shutdown Before Production

Run the following tests in a dedicated lab/staging environment.

### Test 1 — Shutdown While Listener Is Processing

1. Send a message with a 5-second handler delay.
2. When `PROCESSING` is logged, send SIGTERM/Ctrl+C.
3. Observe `Connection.stop()` waiting for the callback.
4. Verify `COMMITTED` is logged before `LISTENER_STOPPED`.
5. Verify the message is not redelivered if commit succeeded.

### Test 2 — Shutdown While Transaction Is Uncommitted

1. Send a message.
2. Stop the process before the callback calls `session.commit()`.
3. Start a new consumer.
4. Verify the message is redelivered and `JMSRedelivered`/delivery count reflects retry per provider.
5. Verify business side effects are idempotent.

### Test 3 — Pause Queue While Producers Keep Sending

1. Send a batch of messages to a lab queue.
2. Call Classic `QueueViewMBean.pause()` or Artemis `QueueControl.pause()`.
3. Keep producers sending.
4. Verify delivery stops and backlog grows.
5. Call `resume()` and verify consumers resume receiving.
6. Verify no messages were purged/discarded.

### Test 4 — Artemis Address Block

1. Send messages normally.
2. Call `AddressControl.block()`.
3. Attempt to publish from existing and new producers.
4. Observe producers blocking on credits per configuration/client.
5. Let consumers drain the queue.
6. Call `unblock()` and verify producers resume sending.
7. Verify upstream has proper timeouts/backpressure rather than holding request threads indefinitely.

### Test 5 — Artemis Graceful Shutdown Timeout

1. Enable `graceful-shutdown-enabled=true`.
2. Keep a client connection open.
3. Request broker shutdown.
4. Verify the broker waits for the client to disconnect.
5. Test with a finite timeout and verify the broker force-disconnects after the deadline.
6. Verify unacked messages are recovered/redelivered.

### Test 6 — Spring DMLC Stop Callback

1. Run DMLC with 4 concurrent consumers.
2. Produce 4 messages with a handler delay.
3. Call `stop(callback)`.
4. Verify the callback runs only after listener processing has stopped.
5. Restart the container in lab and verify listeners re-register.
6. During real application shutdown, let the Spring context destroy resources via lifecycle.

### Test 7 — Commit Response Lost

1. Trigger a network interruption right around `session.commit()`.
2. Record `eventId`, JMS Message ID, and DB business state.
3. Do not blindly retry with a new business ID.
4. Restart the worker and reconcile inbox/idempotency.
5. Verify the business effect was written only once even if the message redelivered.

## 16. Self-Verification Exercises

### Exercise 1 — Does Connection.stop Block Producers?

A single connection is shared by a producer and a consumer. The app calls `connection.stop()` and then the producer calls `send()`. What happens?

**Answer:** `stop()` pauses delivery to consumers on the connection; sending is unaffected. To block producers, stop the producer/app or use broker ingress controls.

### Exercise 2 — Closing a Transacted Session

A listener receives a message, runs partial processing, and the process closes `Session` before `commit()`. Is the message acknowledged?

**Answer:** No. Closing a transacted session must roll back the in-progress transaction; the message may be redelivered.

### Exercise 3 — Does MessageConsumer.close Auto-Rollback?

A consumer is receiving a message in a transacted session. The app calls `consumer.close()` from a management thread. Does the transaction necessarily roll back?

**Answer:** No. Consumer close releases the consumer and waits for active `receive`/listeners to finish; transactions belong to the session. The app can still commit/rollback per session semantics. Only closing the transacted session rolls back an in-progress transaction.

### Exercise 4 — Artemis Queue Pause

`QueueControl.pause()` is called while producers keep sending messages. Does the queue accept new messages?

**Answer:** Yes. Queue pause halts delivery, yet the queue still accepts messages routed to it. Backlog can grow.

### Exercise 5 — Artemis Address Pause vs. Block

To block producers while draining a queue, should you choose `AddressControl.pause()` or `AddressControl.block()`?

**Answer:** `block()` stops issuing producer credits to existing and new producers; queues can keep delivering messages to drain. `pause()` halts delivery on queues bound to the address while still accepting messages.

### Exercise 6 — Classic QueueViewMBean.pause

A queue's dispatch is paused, yet `QueueSize` keeps rising. Is pause broken?

**Answer:** No. Classic pause only pauses dispatch to consumers; producers can still enqueue new messages.

### Exercise 7 — Artemis Broker Graceful Shutdown

`graceful-shutdown-enabled=true`, `graceful-shutdown-timeout=-1`. One client never closes its connection. Does the broker stop?

**Answer:** It may wait indefinitely. `-1` means unlimited; configure a finite timeout if operations require a deadline.

### Exercise 8 — Topic Durable Subscriber

An app stops a durable subscriber and calls `unsubscribe()`. When it restarts, does the old backlog remain?

**Answer:** You cannot assume it remains; `unsubscribe` removes the durable subscription and its backlog per provider semantics. Routine pause/shutdown should only close consumers/connections while preserving the subscription.

### Exercise 9 — Empty Queue While Handlers Still Run

Queue depth is 0, `InFlightCount=4`, and the app has 4 active callbacks processing. Can the process be terminated immediately?

**Answer:** Not if you want a graceful drain. Wait for callbacks to finish, commit/rollback, and verify in-flight reaches 0 or the grace deadline expires.

### Exercise 10 — Database Commit Succeeded, JMS Commit Uncertain

A consumer finishes writing to the DB, then loses connection while calling `session.commit()`. Can you conclude the message will not redeliver?

**Answer:** No. The commit outcome may be unknown; the broker may redeliver if the transaction was not committed. Use a stable `eventId` and inbox/idempotency to prevent duplicate business effects.

## 17. Operations Checklist

- [ ] Explicit lifecycle states exist: RUNNING → QUIESCING → DRAINING → CLOSING → STOPPED.
- [ ] Upstream ingress is stopped before expecting backlogs to drain.
- [ ] Understood that `Connection.stop()` only halts delivery; producer sends can still operate.
- [ ] `Connection.stop()` is called from a coordinator thread, not from a listener on that same connection.
- [ ] Timeouts set for handlers, DB/APIs, and grace periods.
- [ ] Listeners commit transactions on success and roll back on retryable errors.
- [ ] Understood that closing a transacted session rolls back uncommitted transactions.
- [ ] External code never closes sessions/connections owned by a Spring listener container.
- [ ] For Classic, distinguished `QueueViewMBean.pause()` from `BrokerService.stopGracefully()`.
- [ ] For Artemis, distinguished `QueueControl.pause()`, `AddressControl.pause()`, `AddressControl.block()`, and queue disable.
- [ ] Artemis `graceful-shutdown-timeout` has a finite value per SLA, avoiding infinite wait defaults where deadlines are required.
- [ ] Durable subscriptions are never unsubscribed when merely pausing consumers.
- [ ] Metrics exist for in-flight, transactions, redeliveries, queue delivering, drain duration, and deadline exceeded.
- [ ] Idempotency/inbox covers side effects committed prior to JMS ack.
- [ ] Tested shutdown mid-callback, uncommitted transactions, producer blocks, and broker restarts in staging.

## 18. Technical Conclusion

**Graceful shutdown is a coordination protocol across the application, JMS client, and broker.**

- Stop ingress to avoid creating new work.
- Stop delivery so workers do not start additional callbacks.
- Wait for active callbacks to finish and commit/roll back transactions.
- Close consumers/sessions/connections respecting ownership.
- Stop the broker only once HA policy, backlog, and connection lifecycles are verified.

With **ActiveMQ Classic**, `QueueViewMBean.pause()` halts dispatch; `BrokerService.stopGracefully()` stops a connector and waits for pending queues to forward under specific failover topologies. With **Artemis**, `QueueControl.pause()` pauses delivery, `AddressControl.block()` stops producer credits to quiesce ingress, and `graceful-shutdown-enabled` waits for client disconnects before stopping the server.

In every case, **never treat queue depth 0 or a shutdown-complete log as proof that all business work finished**. Verify in-flight callbacks, transaction outcomes, business state, and redeliveries after restart.

## 19. Official References

1. [Jakarta Messaging 3.1 — Connection API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/connection) — `Connection.stop()`, `start()`, `close()`, and delivery pause semantics.
2. [Jakarta Messaging 3.1 — Session API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session) — transactions, commit/rollback, and rollback on closing a transacted session.
3. [Jakarta Messaging 3.1 — MessageConsumer API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/messageconsumer) — `receive()`, `close()`, and waiting for running receives/listeners.
4. [Jakarta Messaging 3.1 Specification — Closing a Connection and Session](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — shutdown ordering, pending receives, listener completion, and transaction rollback.
5. [Spring Framework 6.2 — DefaultMessageListenerContainer](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/jms/listener/DefaultMessageListenerContainer.html) — `stop(Runnable)`, post-stop callback, and lifecycle.
6. [ActiveMQ Classic — QueueViewMBean API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/QueueViewMBean.html) — `pause()`, `resume()`, `isPaused()`.
7. [ActiveMQ Classic — BrokerService API](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/BrokerService.html) — `stopGracefully(connectorName, queueName, timeout, pollInterval)`.
8. [ActiveMQ Classic — Unix Shell Script](https://activemq.apache.org/components/classic/documentation/unix-shell-script) — `activemq stop`, shutdown task, and process fallback timeout.
9. [ActiveMQ Artemis — Management API](https://artemis.apache.org/components/artemis/documentation/latest/management.html) — `QueueControl.pause/resume`, `AddressControl.pause/resume/block/unblock`, acceptors, and broker management.
10. [ActiveMQ Artemis — Graceful Server Shutdown](https://artemis.apache.org/components/artemis/documentation/latest/graceful-shutdown.html) — `graceful-shutdown-enabled` and `graceful-shutdown-timeout`.

# Connection and Channel Lifecycle and Resources to Close in RabbitMQ

## 1. Lesson Objectives

In an asynchronous messaging system with RabbitMQ, getting a publisher to send a message or a consumer to read a message is only part of the problem. The application must also manage **connections**, **channels**, and **consumers** throughout its runtime, detect network errors, stop processing safely, and release resources at the right time.

This lesson belongs to the **Connections and Channels** chapter of the RabbitMQ module. This knowledge serves as the foundation for using the Java Client or Spring AMQP, and directly affects publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and clustered broker operations.

After this lesson, you will be able to:

1. Explain the relationship between a TCP connection, an AMQP channel, and a consumer.
2. Describe the lifecycle of opening, using, encountering errors, recovering, and closing connections and channels.
3. Identify which resources the application must close, which the framework manages, and which exist independently on the broker.
4. Distinguish closing a channel from closing a connection and canceling a consumer subscription.
5. Write Java Client code that properly releases resources; use Spring AMQP with proper ownership responsibilities.
6. Analyze the consequences of closing a channel while publisher confirms or consumer acknowledgements are still in flight.
7. Detect connection/channel leaks via the Management UI and administrative commands.

## 2. Understanding the Three Resource Layers Correctly

An AMQP 0-9-1 application communicates with RabbitMQ through a layered structure:

~~~mermaid
flowchart LR
    subgraph APP["Java Application"]
      P["Publisher"]
      C["Consumer"]
      CF["ConnectionFactory"]
      CH1["Channel #1<br/>publish"]
      CH2["Channel #2<br/>consume"]
      CH3["Channel #3<br/>another publish"]
      CON["AMQP Connection<br/>TCP socket"]
      CF --> CON
      P --> CH1
      P --> CH3
      C --> CH2
      CH1 --> CON
      CH2 --> CON
      CH3 --> CON
    end
    CON <-->|"TCP / AMQP 0-9-1"| B["RabbitMQ Broker"]
~~~

- **Connection:** An AMQP connection running over a TCP connection (or TLS over TCP when configured). A connection carries authentication details, virtual host, heartbeat, and parameters negotiated with the broker.
- **Channel:** A logical communication stream **multiplexed** inside a connection. Each channel has an identifier scoped to the connection, maintains its own state, and can send/receive AMQP methods.
- **Consumer:** A subscription to receive messages from a queue **on a channel**. A single channel can have multiple consumers per the protocol; a listener container typically manages channels and consumers for the application.
- **Queue, exchange, binding:** Resources **on the broker** used to store or route messages; they are not socket objects that must be `close()`d after each operation.
- **ConnectionFactory:** A client-side object holding configuration to **create** connections. In the plain Java Client, a factory is not equivalent to an open connection; in Spring, `CachingConnectionFactory` is also responsible for managing and reusing resources.

A connection can hold many channels, but **a channel cannot exist without its parent connection**. Closing a connection renders the channels and consumers belonging to that connection unable to continue operating.

### 2.1. Example of Two Functions in the Same Application

Suppose `Order Service` both publishes `OrderPlaced` events and consumes `ReserveInventoryResult` commands:

~~~text
Order Service process
  └── AMQP connection (TCP to RabbitMQ node)
      ├── Channel A: publish OrderPlaced
      ├── Channel B: publish from another thread
      └── Channel C: consume ReserveInventoryResult
          └── Consumer subscription bound to the corresponding queue
~~~

This model saves TCP handshake overhead compared to creating a connection per message. However, **multiple threads should not concurrently use the same `com.rabbitmq.client.Channel` object** to publish; use a dedicated channel per thread or a properly managed channel pool.

## 3. Lifecycle of an AMQP Connection

### 3.1. Stages

| Stage | What Happens | What to Watch |
| --- | --- | --- |
| **Configuration** | Set host, port, virtual host, username/password, TLS, heartbeat, timeout | `ConnectionFactory` is only configuration, not yet an open TCP connection |
| **TCP/TLS Establishment** | Client connects to broker over TCP and performs TLS handshake if enabled | Can fail due to DNS, firewall, port, certificates, or a stopped broker |
| **AMQP Handshake** | Client/broker negotiate authentication, parameters, and open the virtual host | Includes methods such as `connection.start`, `connection.tune`, `connection.open` |
| **Active** | Create channels, publish, consume, and receive heartbeats | Connections should be reused long-term |
| **Interruption** | Network loss, broker restart, resource exhaustion, or protocol error | Distinguish transient errors from intentional closes |
| **Recovery or Shutdown** | Client/framework reconnects if configured; on shutdown, stop accepting new work and close resources | Retry/reconnect must not be treated as a guarantee that messages were processed |
| **Closed** | Socket and channels belonging to the connection stop operating | A closed connection must not continue to be used as an open connection |

The handshake steps can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant A as Java Client
    participant B as RabbitMQ
    A->>B: TCP connect (and TLS if configured)
    A->>B: AMQP protocol header
    B-->>A: connection.start
    A->>B: connection.start-ok (authentication)
    B-->>A: connection.tune
    A->>B: connection.tune-ok
    A->>B: connection.open (virtual host)
    B-->>A: connection.open-ok
    A->>B: channel.open
    B-->>A: channel.open-ok
    Note over A,B: Active: publish / consume / heartbeat
    A->>B: channel.close
    B-->>A: channel.close-ok
    A->>B: connection.close
    B-->>A: connection.close-ok
~~~

The diagram illustrates a **normal protocol close**. When an application is killed, loses power, or suddenly drops off the network, the `close/close-ok` sequence may not occur; the broker detects the dead connection via the socket, heartbeat, or timeout instead of a graceful close command.

### 3.2. Why Should Connections Be Long-Lived?

Creating a new connection incurs TCP/TLS, authentication, AMQP negotiation, socket allocation, and OS resource costs. If every message calls `newConnection()` and then `close()`, latency rises and the broker must handle many short-lived connections.

Common practices:

- Create few connections and **reuse them across many operations** throughout the service lifecycle.
- Create channels according to the needed concurrency; use long-lived channels or a pool instead of rapidly opening and closing them.
- Consider separating publisher and consumer connections when isolating load or handling broker publisher blocking.
- Name connections after the application/instance for easier observability instead of seeing only IP and port.

**There is no rule saying "an application may only use one connection."** The right count depends on concurrency, isolation, throughput, broker limits, and client architecture. The goal is to minimize churn while preventing execution threads from interfering with each other.

### 3.3. Heartbeat and Dead Connection Detection

RabbitMQ and the client can negotiate a heartbeat timeout to detect unresponsive connections. Heartbeat helps detect network drops or dead peers before TCP reports an error.

Notes:

- Heartbeat is **not** a signal confirming message processing.
- Too short a timeout in a jittery network can cause unnecessary connection closures.
- When the broker temporarily loses connectivity, a publisher must not assume the last message reached the broker; publisher confirms and proper reconciliation are required.
- Intentional connection closure by the application is a **normal shutdown**, which usually does not trigger automatic recovery in the plain Java Client.

## 4. Lifecycle of an AMQP Channel

A channel is the unit for executing AMQP operations: declaring queues, binding, publishing, consuming, acking/nacking, and confirming. One connection can create many channels with **different channel numbers**. Channel count is bounded by the negotiated `channel_max` parameter and available resources.

~~~text
Connection #1
   |
   +-- Channel #1 : open -> declare -> publish -> confirm -> close
   |
   +-- Channel #2 : open -> basic.consume -> deliveries -> cancel -> close
   |
   +-- Channel #3 : open -> protocol error -> broker closes channel
   |
Connection #1 : may remain open after Channel #3's isolated error
~~~

### 4.1. Operations That Change Channel State

| Operation / Situation | Outcome |
| --- | --- |
| `connection.createChannel()` | Requests opening a new logical channel |
| `channel.queueDeclare(...)` or `exchangeDeclare(...)` | Creates/declares broker resources if valid; does **not** automatically close the channel |
| `channel.basicPublish(...)` | Sends a message on the channel; a successful call does not confirm the consumer processed it |
| `channel.basicConsume(...)` | Registers a consumer on the channel; returns a **consumer tag** to manage the subscription |
| `channel.basicCancel(consumerTag)` | Cancels **one consumer subscription**; does not necessarily close the channel or connection |
| `channel.close()` | Closes the channel; consumers and incomplete operations on the channel are affected |
| `connection.close()` | Closes the connection and all its child channels |
| Broker sends a channel exception | The offending channel is closed; the connection may continue operating |

A channel is **not** a queue, and closing a channel **does not automatically delete a durable queue**. A queue is only deleted by an explicit delete command or by queue-type lifecycle rules, such as exclusive/auto-delete queues when their conditions are met.

### 4.2. Common Channel Exceptions

Certain AMQP violations can cause **the broker to close the channel**, even while the TCP connection stays open:

| AMQP Error Code | Illustrative Situation | Appropriate Response |
| --- | --- | --- |
| `404 NOT_FOUND` | Consuming a nonexistent queue or publishing to a nonexistent exchange | Check names, vhost, declaration order, topology |
| `406 PRECONDITION_FAILED` | Redeclaring an existing queue with incompatible properties; acking with an invalid delivery tag | Fix topology contract or ack logic; do not retry identically |
| `403 ACCESS_REFUSED` | User lacks permission on the resource | Check configure/write/read permissions and vhost |
| `405 RESOURCE_LOCKED` | Accessing an exclusive queue owned by another connection | Check the usage scope of the exclusive queue |

After an error, **do not reuse the closed channel**. Fix the root cause, create a new channel when appropriate, and restore application state. Calling the failing API might not throw synchronously right away because the broker sends channel-close signals asynchronously.

### 4.3. Why Not Share One Channel Across Threads?

The RabbitMQ Java Client recommends avoiding sharing a single `Channel` across multiple threads. In particular, **concurrent publishing on the same channel** can cause improper frame interleaving, protocol errors, and broken publisher confirm correctness; double-acks or acking the wrong delivery tag also become likely.

Safer approaches:

- Each publishing thread owns its own channel while in use; or exclusively checks out a channel from a pool and returns it.
- Consumers or listener containers manage the receiving channel and corresponding delivery tags.
- Avoid storing a `Channel` in a singleton and letting every request thread call `basicPublish` without concurrency control.
- Never share delivery tags across channels: a delivery tag is only meaningful on the **channel that delivered that message**.

Channels are relatively lighter than TCP connections, but not free. Very high channel counts consume memory and management overhead; excessive opening and closing creates unnecessary load.

## 5. Distinguishing Resources to Close from Resources to Keep

This is the most important principle when designing application code:

| Resource | Who Owns It? | When Does It End? | Common Action |
| --- | --- | --- | --- |
| Directly created `com.rabbitmq.client.Connection` | The Java code that created it | When the owning service or unit of work stops | `connection.close()` |
| Directly created `com.rabbitmq.client.Channel` | The Java code that created it | When the channel is no longer needed; typically at end of owner lifecycle | `channel.close()` |
| Consumer registered via `basicConsume` | Registering code or listener manager | When wanting to stop receiving new messages | `channel.basicCancel(consumerTag)` then stop channel cleanly |
| In-flight callbacks/processing tasks | Application / executor | When processing finishes or is stopped cleanly | Drain, coordinate threads, wait appropriately for completion |
| Java Client `ConnectionFactory` | Application | Typically kept as a configuration object; not a connection itself | Do not call `connection.close()` on the factory |
| Spring `CachingConnectionFactory` | Spring `ApplicationContext` or bean owner | When the Spring context closes | Let the framework destroy the bean; do not close the physical connection from every publisher |
| Spring `RabbitTemplate` | Spring | Follows bean/context lifecycle | Reuse the bean; framework checks out/returns channels |
| `@RabbitListener` / listener container | Spring | When container stops / context shuts down | Framework cancels consumers and manages channel lifecycle |
| Durable queue/exchange/binding | RabbitMQ broker | Per policy or when explicitly deleted | `queueDelete`/`exchangeDelete` if deletion is truly desired, **not `close()`** |
| Virtual host / user | RabbitMQ broker | Per administrative decision | Administered independently; not deleted when the app exits |

Also distinguish **logical close** from **physical close**:

- With the plain Java Client, `channel.close()` typically sends an actual AMQP channel close request.
- With Spring's `CachingConnectionFactory`, "closing" a framework-managed channel may **return it to the cache** for reuse; the application should not assume the socket or physical channel was immediately closed.
- If code manually borrows a channel from a factory/pool, it must **return it according to the owner's contract** and not retain references indefinitely.

**Ownership rule:** whoever directly creates and owns a resource's lifecycle must provide the corresponding cleanup path. When the framework creates and manages it, go through the framework's API and let the framework close it at the right time.

## 6. Java Client Examples: Properly Opening and Closing Resources

### 6.1. Finite Publisher Using `try-with-resources`

The example below is for a command-line program that sends a message and exits; **it is not a pattern for creating a new connection per message** in a continuously running service.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class PublishOnce {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass-change-me");
        factory.setVirtualHost("/");

        // Connection name helps locate the application in Management UI.
        try (Connection connection = factory.newConnection("rabbitmq-publish-lab");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("lab.jobs", true, false, false, null);
            channel.confirmSelect();

            byte[] payload = "create-job:42".getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                "",                      // Default exchange
                "lab.jobs",              // Routing key
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                payload
            );

            // Wait for broker to confirm publish before exiting.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publish confirmed by broker");
        } // Closes channel first, then closes connection.
    }
}
~~~

Understand the exact behavior:

1. `newConnection(...)` creates the AMQP connection; `createChannel()` creates the child channel.
2. `queueDeclare(...)` declares a durable queue on the broker.
3. `confirmSelect()` enables publisher confirms for **this channel**.
4. `waitForConfirmsOrDie(...)` waits for publisher confirm responses, or throws an exception on nack/timeout.
5. `try-with-resources` calls `close()` in **reverse order** of creation: channel then connection, even if an exception occurs.

**Publisher confirm does not mean a consumer has processed the message.** Nor does it prove the message was routed when using an exchange/routing key with no path to a queue; if unroutable messages must be detected, combine `mandatory` and publisher returns per system design.

If an exception or timeout occurs while waiting for confirm, the publish status may be **uncertain**; retries must be designed to tolerate duplicates. Production programs need idempotency keys or reconciliation, never assuming a resend will produce only a single execution.

### 6.2. Long-Running Services Must Not Create a Connection per Call

The following snippet illustrates an **anti-pattern**:

~~~java
// DO NOT use per HTTP request / per message:
void publishBad(ConnectionFactory factory, byte[] payload) throws Exception {
    try (Connection conn = factory.newConnection();
         Channel channel = conn.createChannel()) {
        channel.basicPublish("", "lab.jobs", null, payload);
    }
}
~~~

It creates a new TCP connection and channel for **every** call, increasing overhead and not waiting for publisher confirms. For services handling many requests, maintain a long-lived connection and obtain channels appropriately per thread/pool, or use Spring's `RabbitTemplate` so the framework manages them.

Example managing a long-lived connection in a plain Java Client component:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class RabbitClientOwner implements AutoCloseable {
    private final Connection connection;

    public RabbitClientOwner(ConnectionFactory factory) throws Exception {
        this.connection = factory.newConnection("order-service");
    }

    // Each caller owns the created channel and must close/return it properly.
    public Channel openChannel() throws Exception {
        return connection.createChannel();
    }

    @Override
    public void close() throws Exception {
        connection.close(); // When the entire service stops.
    }
}
~~~

`RabbitClientOwner` illustrates **connection ownership**, not a full channel pool/manager. Callers must close the returned channel using `try/finally`, avoid using one channel concurrently across threads, and the owner must coordinate stopping callers before closing the connection.

### 6.3. Long-Running Consumer: Subscribe, Ack, Cancel, Then Close

A consumer cannot open a channel inside a short `try-with-resources` block and immediately return from the method: closing the channel stops the consumer from receiving messages.

Minimal console application example running until the user presses Enter:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public class ConsumeUntilEnter {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername("labuser");
        factory.setPassword("labpass-change-me");

        try (Connection connection = factory.newConnection("rabbitmq-consume-lab");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("lab.jobs", true, false, false, null);
            channel.basicQos(10); // Limit to at most 10 unacked deliveries.
            
            DeliverCallback handle = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8
                );

                boolean processed = false;
                try {
                    System.out.println("Received: " + body);
                    // TODO: Replace with real business logic and idempotency.
                    processed = true;
                } catch (RuntimeException error) {
                    System.err.println("Processing failed: " + error);
                }

                if (processed) {
                    channel.basicAck(tag, false);
                } else {
                    // Error isolation example: do not requeue infinitely.
                    channel.basicNack(tag, false, false);
                }
            };

            String consumerTag = channel.basicConsume(
                "lab.jobs", false, handle, tag ->
                    System.out.println("Consumer canceled: " + tag)
            );

            System.out.println("Press Enter to stop consumer...");
            System.in.read();
            channel.basicCancel(consumerTag);
            // Real applications must wait for in-flight callbacks to finish.
        } // After processing stops: channel.close(), connection.close().
    }
}
~~~

Key points to note:

- `basicConsume(queue, false, ...)` selects **manual acknowledgement**.
- `basicQos(10)` limits unacked messages the consumer may hold; it is not a global publish rate limit.
- The delivery tag belongs to **the current channel**; do not ack it on another channel.
- `basicCancel(consumerTag)` requests canceling the subscription. It **does not delete the durable queue** and does not mean all running callbacks have finished.
- In the console example, closing happens immediately after `basicCancel`. **Production needs a mechanism to drain/wait for in-flight work** before closing the channel to avoid aborting processing or sending acks after the channel has closed.
- `basicNack(..., requeue=false)` removes the message from the current delivery; it is only **dead-lettered** if the queue has a matching DLX, otherwise the message may be discarded. Retry/DLQ policies must be designed separately.
- When a network error invalidates the channel/connection before ack, unacked messages may be redelivered by the broker after connection loss; business code must tolerate duplicate processing.

Real consumers are generally better suited to Spring AMQP's **listener containers**, where consumer lifecycle, callbacks, threads, and channels are managed by the framework per configuration.

## 7. Spring AMQP: Who Closes Resources?

With Spring Boot using `spring-boot-starter-amqp`, a basic configuration looks like:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    virtual-host: /
    requested-heartbeat: 30s
    connection-timeout: 5s
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
~~~

`RabbitTemplate` and `@RabbitListener` can share the connection factory auto-configured by Spring Boot. The password in the example is for lab use only; real configurations must fetch it from an appropriate secrets management mechanism.

### 7.1. Spring Manages Connections and Channels

In the common case, Spring uses `CachingConnectionFactory`:

- Creates/reuses connections and caches channels when publishers or consumers need them.
- `RabbitTemplate` checks out a channel to send/receive and returns it per framework mechanics after the operation.
- The listener container holds resources needed for consumers while the listener runs, and stops them when the application stops.
- When `ApplicationContext` shuts down, lifecycle-managed beans are closed/destroyed according to the framework shutdown sequence.

Example:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;
import org.springframework.stereotype.Component;

@Configuration
class AmqpConfig {
    @Bean
    Queue jobQueue() {
        return QueueBuilder.durable("lab.jobs").build();
    }
}

@Service
class JobPublisher {
    private final RabbitTemplate rabbit;

    JobPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publish(String job) {
        rabbit.convertAndSend("", "lab.jobs", job);
        // DO NOT manually close RabbitTemplate's internal Connection/Channel.
    }
}

@Component
class JobListener {
    @RabbitListener(queues = "lab.jobs")
    public void onJob(String job) {
        System.out.println("Processing job: " + job);
        // With Spring acknowledge-mode=AUTO, returning normally
        // lets the container ack upon successful processing.
    }
}
~~~

For `@RabbitListener`, **Spring listener container's `AUTO`** means the framework decides acknowledgement after the listener finishes. It is **not synonymous** with the AMQP client's `autoAck=true`, which bypasses consumer acknowledgement altogether.

Do not perform operations like the following inside a `publish` method or listener:

~~~java
// Wrong resource ownership:
rabbit.getConnectionFactory().createConnection().close();
// Closing a framework connection on every request can
// disrupt other tasks and provides no benefit.
~~~

If you manually obtain a connection/channel from a Spring connection factory, read the factory's contract carefully and **close/return the resource in a `finally` block**. Closing a framework-wrapped channel may simply return it to the cache rather than physically closing it.

### 7.2. `CachingConnectionFactory`: Cache Size Is Not a Default Limit

`CachingConnectionFactory` typically uses a shared connection and caches channels. Per Spring AMQP documentation, `channelCacheSize` defaults to **25** for the described versions; this value ordinarily specifies the number of idle channels kept in the cache, **not a default hard limit on the total number of open channels**.

Only when `channelCheckoutTimeout` is configured greater than 0 does `channelCacheSize` act as a **limit on channels created per connection**, causing callers to wait for a free channel until timeout.

Do not tune these limits arbitrarily. Observe concurrent channels, channel exhaustion errors, latency, and throughput before making changes.

### 7.3. Do Not Enable Two Recovery Mechanisms Uncontrolled

RabbitMQ Java Client 4.x enables **automatic connection recovery** by default. Spring AMQP has its own connection/channel recovery mechanism and normally **disables the underlying Java Client's automatic recovery** to avoid two mechanisms competing.

If you manually construct `com.rabbitmq.client.ConnectionFactory` and pass it into `CachingConnectionFactory`, review recovery settings rather than assuming defaults match Spring Boot auto-configuration. `RabbitAdmin` can redeclare bean-managed queues/exchanges/bindings when the connection is re-established; do not manually re-register duplicate consumers that cause two consumers or conflicts.

### 7.4. Stopping Listeners at the Right Time

In Spring Boot, when an application receives a shutdown signal, the framework typically stops listener containers and cancels subscriptions per its managed lifecycle. For long-running work, consider configuring a wait limit for in-flight processing before the process is forcibly terminated.

For consumers with high concurrency:

1. Stop accepting new work from HTTP/schedulers or external callers.
2. Stop or pause listeners/containers according to application APIs and procedures.
3. Wait for handlers currently processing to finish within the allowed shutdown window.
4. Ensure ack/nack completes before the channel closes, or accept redelivery if unacked.
5. Close the context/connection manager last.

Do not call `System.exit(...)` or abruptly close the physical connection inside a normal listener.

## 8. Graceful Shutdown: Stop Order Matters More Than the Close Call

Closing a socket immediately can lose track of publish outcomes and force unacked deliveries to be redelivered.

~~~mermaid
flowchart TD
    S["Application stop requested"] --> A["Stop accepting new publish tasks"]
    A --> B["Stop receiving new deliveries<br/>cancel/stop consumers"]
    B --> C["Wait for in-flight tasks to finish<br/>with an explicit timeout"]
    C --> D["Complete ack/nack on still-open channels"]
    D --> E["Wait for pending publisher confirms<br/>or persist uncertain state"]
    E --> F["Close application-owned channels"]
    F --> G["Close owned connections / context"]
    G --> H["Process exits"]
~~~

The diagram shows a **principle**, not a rigid mandate that every application execute every step in one fixed sequence: systems may separate publishers and consumers. What matters is **not closing resources that an active task still depends on**.

### 8.1. When a Publisher Has Unconfirmed Messages

Suppose a publisher calls `basicPublish`, and then the application closes the channel before receiving the publisher confirm:

- The message may or may not have reached the broker.
- The application does not yet know whether the broker confirmed it.
- Retrying after restart can cause duplicates.

For important messages, track confirms, persist unconfirmed messages, bound drain time, and use retry/idempotency or an outbox. **Do not treat `channel.close()` as a form of publisher confirm.**

### 8.2. When a Consumer Has Unacked Messages

For example, three messages were delivered to a consumer; one finished processing and was acked, while two remain unacked. If the connection is closed or lost:

- The acked message is no longer awaiting delivery in that queue.
- Unacked messages are typically returned by RabbitMQ to a deliverable state and may be picked up by another consumer.
- If a handler committed to the database successfully but the ack never reached the broker, the same message may be processed **again**.

That is why consumers need **idempotency**. Moreover, when the broker returns messages to the queue, delivery order can change; never rely strictly on ordering after a failure.

### 8.3. Canceling a Consumer Does Not Mean Deleting the Queue

| Command / Behavior | Meaning | Impact on Queue |
| --- | --- | --- |
| `basicCancel(consumerTag)` | Stops one subscription | Normal durable queues remain |
| `channel.close()` | Closes the channel and consumers on it | Normal durable queues remain |
| `connection.close()` | Closes the socket/connection and all child channels | Normal durable queues remain |
| `queueDelete(...)` | Requests deleting the queue | Queue is deleted if the operation is valid |
| `queue auto-delete` | Queue auto-deletes when conditions related to the last consumer are met | May disappear after the consumer stops |
| `queue exclusive` | Queue bound to the ownership of the declaring connection | Usually deleted when the owning connection closes/drops |

With **exclusive queues**, stopping the connection can delete the queue. With auto-delete queues, auto-deletion rules depend on the queue having had a consumer and when the last consumer disappears. This affects request/reply and temporary queues.

Do not use exclusive/auto-delete for work queues that must exist independently of an application instance unless that is an intentional design choice.

## 9. Connection Failures and Automatic Recovery

### 9.1. Distinguishing Situations

| Incident | Typical Impact Scope | Remediation Approach |
| --- | --- | --- |
| Application intentionally calls `connection.close()` | Connection and all child channels | Normal shutdown; reopen when restarting the service |
| Network drop or broker restart | Connection and its channels | Recovery/reconnect, topology recovery per client/framework mechanism |
| Broker closes channel due to `404`/`406` | Offending channel | Fix operation or topology contract; create a new channel, do not infinitely retry the broken operation |
| Exhausted channels at `channel_max` | Cannot open more channels | Check for leaks or concurrency; tune pool/limits |
| Broker low on RAM/disk, connection blocked | Publishers may be blocked/stalled | Monitor resource alarms, apply backpressure, separate publisher/consumer when appropriate |
| Wrong credentials/vhost during initial connect | Connection fails to open | Fix security configuration; do not expect automatic retries to fix a wrong password |

### 9.2. Plain Java Client Recovery

In RabbitMQ Java Client 4.x, automatic connection and topology recovery are enabled by default; they can also be configured explicitly:

~~~java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setUsername("labuser");
factory.setPassword("labpass-change-me");
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);
~~~

When a network error occurs on an already-open connection, the recovery mechanism can:

- Reconnect to the broker.
- Reopen recoverable channels.
- Restore settings such as `basic.qos` and publisher confirms.
- Redeclare queues/exchanges/bindings and consumers tracked by the client for topology recovery.

**Important limitations:**

1. **Does not auto-recover initial connection failures.** If `newConnection()` fails at startup, the application needs an application- or framework-level retry/backoff policy.
2. **Does not recover channels closed due to protocol errors.** For example, a channel closed due to `404 NOT_FOUND` will not come back to life via connection recovery.
3. **Does not buffer and resend every publish during a network outage.** Messages published while the connection is down or recovering must be tracked by the application; publisher confirms and safe retries are needed.
4. **Delivery tags can change when a channel recovers.** Unacked messages may be redelivered; do not rely on old delivery tags after recovery.
5. **Do not recover consumers twice.** When topology recovery already re-registers consumers automatically, application code attempting to re-register them on top can cause errors or duplicate processing.
6. With the Java Client using topology recovery and direct channels, **do not prematurely close channels that declared topology needing recovery**; closing the channel may prevent associated recovery metadata from being retained as expected.

In Spring AMQP, follow the framework's strategy; do not copy Java Client settings straight into Spring while ignoring Spring's own mechanisms.

## 10. Observing and Detecting Connection/Channel Leaks

### 10.1. Monitoring via Management UI

When the RabbitMQ Management Plugin is enabled, useful tabs typically include:

- **Connections:** Connection name, client properties, user, vhost, connection state, channel count.
- **Channels:** Which connection a channel belongs to, consumers, publish/ack rates, and unacknowledged deliveries.
- **Queues and Streams:** Consumer count, `messages_ready`, and `messages_unacknowledged`.
- **Overview:** Summary of connection, channel, queue, and message counts, plus processing rates.

In labs, name connections after the application via `factory.newConnection("order-publisher")` to see which connection belongs to which component. Do not put passwords or sensitive data into connection names.

### 10.2. Administrative Commands

If the broker runs in a container named `rabbitmq-lab`:

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_connections name state channels
docker exec rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
docker exec rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
~~~

With Docker Compose having a `rabbitmq` service, you can replace the prefix with `docker compose exec rabbitmq`.

These commands only observe broker state; they do not delete messages or close resources. Supported field names/details may vary between versions; if an error occurs, check the help output of your `rabbitmqctl` version.

### 10.3. Signs to Investigate

| Observation | Likely Cause | What to Check |
| --- | --- | --- |
| Connection count grows steadily per request | Every request creates a new connection and fails to close it | Search for `newConnection()` calls in the request handling path |
| Channel count grows up to the limit | Channels created but not returned/closed, unbalanced pool | Channel ownership, `finally` blocks, listener concurrency |
| Connection count repeatedly spikes up and down | Crash/reconnect loop, heartbeat too low, misconfiguration | App and broker logs; sockets, timeouts, memory/disk alarms |
| Consumer count drops to 0 while service stays up | Consumer canceled, channel closed, or listener not yet recovered | `404/406` errors, listener logs, topology |
| `messages_unacknowledged` increases | Slow handler, forgotten ack, or mismatched prefetch/concurrency | Ack logic, thread pool, downstream database |
| Publish hangs / latency rises | Connection blocked due to resource alarms; queue full or slow broker | Memory/disk, blocked connections, queue depth |

**Do not conclude every long-lived connection is a leak.** RabbitMQ connections and channels are designed to be long-lived. The warning sign is counts **growing unboundedly** or resources not being released when an owner truly terminates.

## 11. Design Scenarios and Hands-On Exercises

### Scenario A — An API Calls Publish 500 Times per Second

A developer puts `newConnection()` and `createChannel()` inside the handler method for each HTTP request. RabbitMQ shows many connections constantly opening and closing.

**Analysis:** Each TCP/AMQP handshake adds overhead, increases latency, and consumes sockets. The usual solution is a managed shared connection with appropriate per-thread/pooled channels, or `RabbitTemplate` with caching; add publisher confirms if publish acceptance assurance is required.

### Scenario B — Two Threads Publish Simultaneously on One Channel

Two request threads use a static `Channel` variable to send concurrently. Occasionally a channel/connection exception occurs.

**Analysis:** The Java Client does not recommend sharing a channel for concurrent publishing; frames can interleave improperly. Replace with per-thread/per-task channels or a pool granting exclusive ownership during use.

### Scenario C — Closing a Connection While a Callback Is Still Running

A consumer commits successfully to the database, but the connection closes before `basicAck` reaches the broker. After restarting, RabbitMQ redelivers the message.

**Analysis:** This is an expected possibility for unacked deliveries. You need idempotency based on message ID or business key, and a draining shutdown to minimize interrupted work.

### Scenario D — A Spring App Tries to Close the Channel After Every `RabbitTemplate.convertAndSend`

A developer tries to extract the underlying physical channel from the template and call `close()` after sending.

**Analysis:** `RabbitTemplate` already checks out and returns channels via framework mechanics. Interfering with internal connections/channels can break managed lifecycles and disrupt other publishers/consumers.

### Scenario E — RabbitMQ Restarts During Publisher Confirms

A publisher fails to receive a confirm due to a network drop and automatically retries the same order-creation command without an idempotency key.

**Analysis:** Missing a confirm means the status is uncertain, not that the first publish failed. Retry design requires idempotency or an outbox and reconciliation mechanisms.

### Local RabbitMQ Exercises

1. Start RabbitMQ with the Management Plugin using Docker/Compose from the lab setup section; open the **Connections** and **Channels** pages.
2. Run the `PublishOnce` program. Observe the connection appear while the program runs and disappear after it exits. The program may finish very quickly, so observe via logs/connection name or controlled repetition.
3. Run `ConsumeUntilEnter`. Observe an open connection, active channel, and consumer on queue `lab.jobs`.
4. Use Management UI to publish a few messages to `lab.jobs`, and observe them being received and acked by the consumer.
5. Press Enter to stop the consumer and verify consumer count drops while the durable queue remains.
6. When running strictly in the **lab**, try creating a channel and redeclaring the same queue name with different properties to observe `406 PRECONDITION_FAILED`. Do not perform this experiment on production data.
7. Answer: why can a channel closed due to `406` not continue to be used, even though the connection may remain open?

**Completion criteria:** You can point out which resources have lifecycles tied to the Java process, which have lifecycles managed by Spring, and which are retained by RabbitMQ; and you can explain the consequences of closing channels/connections while publisher confirms or consumer acknowledgements are incomplete.

## 12. Rules to Remember

- **Connection** is an AMQP connection over TCP; it should be long-lived and reused appropriately for the application's scale.
- **Channel** is a logical stream over a connection; do not share a single Java Client `Channel` across multiple concurrently publishing threads.
- **Consumer** is a subscription on a channel; `basicCancel` stops the subscription without deleting normal durable queues.
- **Closing a channel** affects consumers and operations on that channel; **closing a connection** affects all child channels.
- **The owner that creates a resource is responsible for closing or returning it**. With `RabbitTemplate`/`@RabbitListener`, let Spring manage the lifecycle.
- **Publisher confirms, consumer acknowledgements, and shutdown** must be coordinated to minimize uncertain publish outcomes and unintended redeliveries.
- **Automatic reconnect is not an exactly-once guarantee**; resending and duplicate handling remain the application's responsibility.
- **Queues/exchanges/bindings** are broker resources. Closing a connection does not delete durable queues; exclusive and auto-delete queues follow their own rules.
- Monitor connection/channel counts, consumer counts, unacked messages, and broker errors to detect resource leaks or stalls.

### References

- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)

# Safely Stopping Consumers While Work Is In Flight in RabbitMQ

## 1. Why Is Stopping Consumers Safely Part of Reliability?

A Billing Worker receives a `ChargeInvoice` message from queue `billing.charge`. After receiving the message, the worker calls a payment gateway, writes to the database, and then sends a consumer acknowledgement (ACK) back to RabbitMQ. Right while that transaction is running, the orchestrator sends `SIGTERM` to roll out a new version.

If the process exits immediately, the broker can redeliver the message once the connection closes. If the charge succeeded yet the broker never received the ACK, the new version could **execute the same payment again**. If the application ACKs **before** persisting data and then crashes, the broker considers the message done even though business logic never finished.

Therefore, **stopping a consumer safely** is never as simple as calling `channel.close()` or killing the process. You must coordinate three steps:

1. **Stop receiving new work** from the queue.
2. **Finish or cleanly resolve in-flight work** with accurate ACK/NACK.
3. **Close channels/connections** within the allowed shutdown window, with a plan for redelivery if a timeout hits.

This lesson belongs to the **Message Consuming** chapter in the RabbitMQ module, building on exchanges, queues, bindings, routing, and Java/Spring AMQP. Shutdown decisions also connect to publisher confirms when republishing, retries/DLX, quorum queues, load limits, security, and cluster operations.

### Learning Objectives

After this lesson, you will be able to:

- Explain `basic.cancel`, `basic.cancel-ok`, **consumer tags**, **delivery tags**, and `unacknowledged` deliveries.
- Distinguish **graceful drain**, **bounded shutdown**, and **forced stop**.
- Write a Java Client consumer using manual ACK that unsubscribes and finishes received messages before closing its channel.
- Control Spring AMQP listener containers via `RabbitListenerEndpointRegistry`, understanding `shutdownTimeout`, `forceStop`, `forceCloseChannel`, and prefetch.
- Handle `SIGTERM` and Kubernetes rolling updates without turning shutdown into a continuous requeue loop.
- Apply **idempotency**, timeouts, and observability to reduce duplicate/loss risks.
- Verify real behavior using the RabbitMQ Management UI, CLI, and controlled labs.

> **Guarantee scope:** No single `basicCancel` call creates "exactly-once business processing". Under at-least-once delivery, applications must expect **redelivery** and protect business logic with idempotency, transactions, and explicit retry policies.

## 2. Resources Involved During Shutdown

~~~mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X["Exchange"]
    X -->|"binding / routing"| Q["Queue billing.charge"]
    Q -->|"basic.deliver"| C["Consumer subscription<br/>consumerTag=T"]
    C -->|"handler calls DB / API"| H["In flight"]
    H -->|"basic.ack(deliveryTag)"| Q
    H -.->|"basic.nack / reject"| Q
    S["SIGTERM / stop requested"] -->|"basic.cancel(T)"| C
~~~

A queue can live for days while a **consumer subscription** lives only for one connection session. Keep these distinct:

| Concept | Example | During shutdown |
| --- | --- | --- |
| **Queue name** | `billing.charge` | Durable queues are normally **not deleted** when a consumer stops |
| **Consumer tag** | `amq.ctag-...` | Used to cancel one exact subscription via `basic.cancel` |
| **Delivery tag** | `42` | Sequence number on the **receiving channel** to ACK/NACK a delivery |
| **Channel** | An AMQP channel in a connection | Can remain alive after a consumer is cancelled |
| **Connection** | TCP/AMQP connection | Closing connection closes all its channels and consumers |
| **Ready messages** | Not yet delivered to a consumer | Remain in the queue for other instances |
| **Unacknowledged messages** | Delivered yet not yet ACKed | Are not auto-ACKed or NACKed by calling `basic.cancel` |

A consumer tag **is not** a delivery tag. Never pass a consumer tag to `basicAck`; never pass a delivery tag to `basicCancel`. One queue can have multiple consumers, each with its own tag.

### 2.1. One Queue with Many Workers vs. Multiple Queues

If three instances consume `billing.charge`, they normally **share** deliveries. Stopping one instance does not halt message processing: the other two continue receiving. Conversely, if three services own three queues bound to one exchange, each queue has an independent backlog and consumer lifecycle.

An instance's shutdown goal is **ending only its own subscriptions**, never deleting queues or altering shared exchanges/bindings.

## 3. `basic.cancel` Ends the Subscription, Not In-Flight Work

Per RabbitMQ, the client sends:

~~~text
basic.cancel(consumerTag)
    -> broker cancels subscription
    -> basic.cancel-ok(consumerTag)
~~~

Once cancellation takes effect, the broker stops dispatching **new** deliveries to that subscription. However, messages sent by the broker before cancellation took effect may still be sitting in the socket, callback dispatcher, or business handler.

~~~mermaid
sequenceDiagram
    participant A as Consumer application
    participant B as RabbitMQ
    participant Q as Queue
    A->>B: basic.consume(queue, autoAck=false)
    B-->>A: basic.consume-ok(consumerTag=T)
    Q-->>A: basic.deliver(deliveryTag=81)
    A->>A: Start processing delivery 81
    A->>B: basic.cancel(T)
    B-->>A: basic.cancel-ok(T)
    Note over A: Delivery 81 is still in flight<br/>cancel does not auto-ACK/NACK
    A->>A: Finish business work
    A->>B: basic.ack(deliveryTag=81)
    A->>B: channel.close, connection.close
~~~

**Critical rule:** `basic.cancel` **neither drops nor requeues** unacknowledged deliveries. Those deliveries remain on the channel until ACKed/NACKed or until the channel/connection closes per broker rules.

### 3.1. Effects You Should Not Attribute to Cancel

| Action | Does `basic.cancel` do this? |
| --- | --- |
| Stop the subscription with the specified consumer tag | **Yes** |
| Stop other consumers on the same queue | No |
| Stop publishers sending messages | No |
| Automatically ACK already-received deliveries | No |
| Automatically NACK/requeue all unacked deliveries | No |
| Clear Ready backlog | No |
| Immediately close the channel or connection | No |
| Delete a normal durable queue | No |
| Move messages to a DLQ | No |
| Finish running handlers or DB transactions | No |

**Lifecycle exception:** if a queue is configured `autoDelete=true` and the cancelled consumer is the last consumer after the queue previously had consumers, RabbitMQ can **delete the queue** per auto-delete rules. Critical work queues should normally be durable, non-exclusive, and non-auto-delete.

### 3.2. Race Window During Cancel

Deliveries dispatched before the broker processed `basic.cancel` can arrive at callbacks **while** the application waits for `basic.cancel-ok`. If you build a custom async executor, never just check `inFlight=0` and immediately close the connection while callbacks could still be awaiting dispatch to that executor.

Account for **deliveries waiting in the client dispatch queue**, accepted-but-unstarted tasks, and actively running tasks. Framework listener containers usually handle this coordination more reliably than hand-rolled code.

## 4. Why Does Closing a Channel Early Cause Redelivery?

When a channel/connection holding unacked deliveries closes or drops, RabbitMQ normally returns those unacknowledged deliveries to a deliverable state. Another consumer or a subsequent startup can receive them again.

~~~mermaid
flowchart TD
    R["Message delivered, unacked"] --> P{"How does service stop?"}
    P -->|"Wait for success"| A["Business commit then ACK"]
    A --> DONE["Close channel after drain"]
    P -->|"Close channel before ACK"| X["Broker can requeue"]
    X --> RE["Another consumer gets redelivery"]
    RE --> ID["Idempotency needed against duplicate effects"]
    P -->|"Unrecoverable business error"| N["NACK requeue=false<br/>DLX if configured"]
~~~

### 4.1. Two Common Risk Windows

**Window A — ACK Before Business Commit**

~~~text
Consumer ACKs -> broker removes delivery
              -> DB commit fails / process dies
              => Business work may be lost
~~~

**Window B — Commit Before ACK**

~~~text
DB commit succeeds -> process dies before broker receives ACK
                   -> broker redelivers
                   => Business logic may run twice
~~~

Window B fits the **at-least-once + idempotency** model better: keep data safe and block duplicate side effects at the business layer. When coordinating DB writes with publishing new events, consider a **transactional outbox**. RabbitMQ ACK is not an atomic transaction spanning the broker and an independent database.

### 4.2. ACK Must Use the Right Channel and Delivery Tag

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false); // false = ACK just this one delivery
~~~

A delivery tag is valid only on the **channel that delivered the message**. Never persist delivery tags in a DB to ACK after reconnecting on a new channel. Never pass `multiple=true` carelessly when processing deliveries in parallel, as that risks wrong ACKs or double-ACKs.

## 5. Two Stop Strategies: Drain or Return Work to the Queue

No single option fits every workload.

| Strategy | How it works | Pros | Risks / trade-offs |
| --- | --- | --- | --- |
| **Drain in-flight** | Cancel, wait for handlers to finish, ACK/NACK, then close | Cuts redeliveries during rollouts; less duplicate work | Can exceed shutdown deadline if handlers run too long |
| **Bounded drain + fallback** | Wait up to deadline; if unfinished, close channel and accept requeue | Bounded shutdown duration; orchestration-friendly | Can cause redeliveries and duplicate side effects |
| **Force stop** | Stop after current record, requeue prefetched per framework capability | Hands work to other instances fast | More redeliveries; can disrupt ordering/latency |
| **ACK first then stop** | ACK even though business work isn't finished | Looks like fast shutdown | **Unsafe** for critical jobs |

**General advice:** for short tasks, bounded drain is a sensible default. For multi-hour jobs, do not force the process to stay alive until completion when infrastructure grants only tens of seconds; design **checkpoints, leases, idempotency, and resumability**.

### 5.1. Deadlines Are Budgets, Not Completion Guarantees

Example workload: handler p99 is 8 seconds, prefetch is 5, two consumers. If each consumer runs callbacks sequentially, draining already-prefetched items can take longer than 8 seconds; if an external API stalls, it takes even longer.

Measure **elapsed time from stop request to in-flight completion** under realistic conditions, then size shutdown timeouts and orchestration grace periods with margin. Never put `Thread.sleep` for a few seconds in production and call that graceful shutdown.

## 6. Preconditions: ACK Mode, Prefetch, and Handler Timeouts

### 6.1. AMQP `autoAck` and Spring `AUTO` Are Not the Same

| Setting | When broker considers the message acknowledged |
| --- | --- |
| Java Client `basicConsume(queue, true, ...)` | **AMQP auto-ack**: does not wait for business logic |
| Java Client `basicConsume(queue, false, ...)` | Must call `basicAck`/`basicNack`/`basicReject` |
| Spring `AcknowledgeMode.AUTO` | Container ACKs after listener succeeds per policy |
| Spring `AcknowledgeMode.MANUAL` | Listener must ACK/NACK on channel |
| Spring `AcknowledgeMode.NONE` | Sends no manual ACK; equivalent to AMQP auto-ack |

To preserve safe redelivery if a service crashes mid-flight, **never use AMQP `autoAck=true` for tasks with critical side effects**. In Spring, `AUTO` means something different; the framework still manages acknowledgement after the handler.

### 6.2. Prefetch Caps Unacked Deliveries

~~~java
channel.basicQos(5); // RabbitMQ typically applies limit per consumer
channel.basicConsume(queueName, false, deliver, cancel);
~~~

With 3 instances × 2 consumers/instance × prefetch 5, the system can hold up to about **30 unacked deliveries** before consumers stop taking more. This limit counts **messages**, not bytes; large messages create memory pressure when shutdown must drain many items.

In Spring AMQP, default prefetch can be quite high depending on version (current docs often mention 250), so **explicitly configure an appropriate value** for slow tasks or large payloads. Batching and AUTO ACK can also shift ACK timing; do not reason from prefetch alone.

### 6.3. Handlers Need Explicit Timeouts and Cancellation

Ideally, every task enforces timeouts for:

- Database or payment gateway connections.
- External API calls.
- Business locks/transactions.
- File/stream uploads or CPU work.
- Internal retries.

`basic.cancel` **does not** abort a hung HTTP call or interrupt a Java thread. If a handler timeout exceeds the shutdown grace period, make an explicit choice between forced termination and resumable checkpointing on another worker.

## 7. Recommended Graceful Shutdown Flow

~~~mermaid
flowchart TD
    S["Receive SIGTERM / stop"] --> R["Readiness=false / stop new requests"]
    R --> I["Stop receiving new deliveries<br/>basic.cancel or container.stop"]
    I --> W["Wait for in-flight handlers<br/>bounded deadline"]
    W --> C{"In-flight finished?"}
    C -->|"Yes"| K["ACK/NACK per outcome<br/>after business commit"]
    K --> CLOSE["Close channel and connection"]
    C -->|"No, deadline reached"| F["Record incomplete state, block new work<br/>close channel cleanly"]
    F --> RE["Broker can redeliver<br/>other consumer uses idempotency"]
    RE --> CLOSE
    CLOSE --> EXIT["Process exits"]
~~~

These steps should run **at most once and be safe if invoked repeatedly** (idempotent shutdown), because the same app can receive stop signals from the Spring context, OS signal handlers, operators, or watchdogs.

### 7.1. Responsibility Table

| Order | Responsible component | Success indicator |
| --- | --- | --- |
| 1 | Orchestrator / app lifecycle | No new tasks/requests enter the instance |
| 2 | Consumer manager | Subscription cancelled; broker confirmed / container stopped intake |
| 3 | Handler / work executor | In-flight work completed or safely transitioned to retryable state |
| 4 | Business transaction | Clean commit/rollback; idempotency record consistent |
| 5 | AMQP channel | Matching deliveries ACKed/NACKed, or closed for broker requeue |
| 6 | Connection / resource manager | Zero leaked channels/connections |
| 7 | Monitoring | Ready/Unacked, redeliveries, shutdown duration, and DLQ within thresholds |

**Never move Step 5 ahead of Step 4** for workloads that cannot afford losing business messages.

## 8. Java Client: Safe Lab with One In-Flight Message

This example uses Java 11+, the RabbitMQ Java Client (`com.rabbitmq:amqp-client`), and a lab broker at `localhost:5672`. Set environment variables `RABBITMQ_USER` and `RABBITMQ_PASSWORD`. The program:

1. Declares a **server-named, non-durable, exclusive** queue to avoid touching production queues.
2. Registers a consumer with **manual ACK**, prefetch 1.
3. Publishes **two messages**: one enters processing, one remains Ready.
4. While the first handler is running, calls `basicCancel`.
5. Waits for the handler to ACK the first message before closing the channel.
6. Verifies the second message remains Ready, unharmed by the cancel.

### 8.1. Complete Program

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SafeConsumerShutdownLab {

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("graceful-stop-lab");
             Channel consumerChannel = connection.createChannel();
             Channel publisherChannel = connection.createChannel()) {

            // Temporary queue. exclusive=true cleans up when
            // declaring connection closes; do not use for data
            // that must survive restarts.
            AMQP.Queue.DeclareOk declared =
                consumerChannel.queueDeclare(
                    "", false, true, false, null);
            String queue = declared.getQueue();

            consumerChannel.basicQos(1);

            CountDownLatch handlerStarted =
                new CountDownLatch(1);
            CountDownLatch handlerFinished =
                new CountDownLatch(1);

            String consumerTag = consumerChannel.basicConsume(
                queue,
                false, // manual acknowledgement
                (tag, delivery) -> {
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();

                    try {
                        handlerStarted.countDown();
                        String body = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);

                        // Simulate time-consuming business logic.
                        Thread.sleep(2_000L);
                        System.out.println("Processed " + body);

                        // ACK after business work succeeds.
                        consumerChannel.basicAck(deliveryTag, false);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        System.err.println("Handler interrupted");
                        // Do not ACK if processing did not finish.
                        // Closing channel lets broker requeue.
                    } catch (Exception e) {
                        System.err.println("Handler failed: " + e);
                        // Lab leaves unacked so when channel closes,
                        // RabbitMQ can redeliver.
                    } finally {
                        handlerFinished.countDown();
                    }
                },
                tag -> System.err.println(
                    "Broker cancelled unexpectedly: " + tag)
            );

            publisherChannel.confirmSelect();
            publisherChannel.basicPublish(
                "", queue, null,
                "task-1".getBytes(StandardCharsets.UTF_8));
            publisherChannel.basicPublish(
                "", queue, null,
                "task-2".getBytes(StandardCharsets.UTF_8));
            publisherChannel.waitForConfirmsOrDie(5_000);

            if (!handlerStarted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Consumer did not start task-1");
            }

            // task-1 is running; task-2 stays Ready due to prefetch=1.
            consumerChannel.basicCancel(consumerTag);
            System.out.println("Cancelled " + consumerTag);

            if (!handlerFinished.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Handler did not finish before deadline");
            }

            // With 1 task ACKed, task-2 remains undelivered.
            AMQP.Queue.DeclareOk state =
                consumerChannel.queueDeclarePassive(queue);
            System.out.println(
                "Ready messages = " + state.getMessageCount());
        }
        // Connection closes -> lab's exclusive queue is removed.
    }
}
~~~

### 8.2. Expected Output

~~~text
Cancelled amq.ctag-...
Processed task-1
Ready messages = 1
~~~

The order of the first two lines can vary with thread scheduling, yet given the lab assumptions the meaning holds:

- `basicCancel` ends the **subscription** without losing `task-1` in flight.
- The handler completes and ACKs `task-1`; no requeue is needed for it.
- `task-2` stays Ready because it had not been delivered before cancel under prefetch 1.
- The temporary queue lives on the connection until it closes; upon closing, the exclusive queue is deleted per lab design.

**This is intentionally a single-handler, two-message demo**, not a full implementation for a multi-threaded worker. Do not use a temporary exclusive queue if testing persistence/redelivery across connection closes: use a dedicated durable lab queue in that experiment instead.

### 8.3. Why Does the Publisher Use a Separate Channel?

The Java Client recommends **not sharing a single channel across multiple threads publishing concurrently**. The code creates separate `publisherChannel` and `consumerChannel` instances to clarify ownership. Callbacks ACK via the **receiving `consumerChannel`**, never via `publisherChannel`.

In production, keep connections/channels relatively long-lived, shut them down via their resource owner, and never close a shared connection while other publishers or consumers still need it.

## 9. Java Client: When Workers Process Asynchronously on an Executor

For parallel tasks, callbacks often hand work off to a thread pool:

~~~text
RabbitMQ delivery callback
  -> read deliveryTag and payload
  -> register in in-flight tracking
  -> enqueue onto bounded executor
  -> worker processes / commits
  -> ACK/NACK on exact channel
~~~

**The challenge is more than counting active threads.** A delivery can be:

- Already sent by the broker yet not yet dispatched to the callback.
- Passed to the callback yet not yet picked up by an executor thread.
- Currently executing.
- Committed to the DB yet not yet ACKed.
- ACKed on the socket while the app does not yet know if the broker received it due to connection loss.

### 9.1. Minimum Contract for an Executor

1. The executor has a **bounded queue** and explicit rejection policy; never allow unbounded RAM backlogs.
2. In-flight tracking is registered **before** submitting the task to the executor.
3. Rejected enqueue attempts must be resolved cleanly via ACK/NACK, or left unacked for broker requeue on channel close; never falsely mark them "done".
4. Stop the pool from accepting new tasks once the stop phase begins.
5. ACK each delivery via `basicAck(tag, false)` on the right channel; `multiple=true` is unsafe when multiple threads ACK out of order.
6. The consumer callback and stop coordinator need a **synchronization barrier** so no already-dispatched callback slips through unregistered.
7. On timeout, abort/roll back work safely before closing the channel; if an external call cannot be aborted, guard against **two workers executing concurrent side effects**.
8. The connection/channel owner handles closing—never let individual tasks close shared resources.

### 9.2. Coordination Pseudocode

~~~text
onDelivery(delivery):
  if stopping:
    # Never start new side effects during shutdown.
    # Settle delivery or let channel close => redelivery.
    return
  registerInFlight(deliveryTag)
  submitToBoundedExecutor:
    try:
      processIdempotently(eventId, body)
      ACK(deliveryTag) on receiving channel
    catch PermanentError:
      NACK(deliveryTag, requeue=false) // DLX if configured
    catch TransientError:
      NACK or let broker redeliver per backoff policy
    finally:
      unregisterInFlight(deliveryTag)

onShutdown:
  markNotReady()
  stopping = true
  basicCancel(consumerTag)
  waitForCallbackDispatchQuiescence()
  waitForAllRegisteredTasksWithinDeadline()
  if deadlineExpired:
    stop/reject new side effects; close channel; accept redelivery
  else:
    close channel
  close owning connection
~~~

This pseudocode is a **design pattern**, not compilable copy-paste code. If sharing one channel across worker threads, respect Java Client concurrency constraints; you may need to serialize ACK operations on a channel-owning thread. **Never use `multiple=true` ACKs** for deliveries processed out of order.

### 9.3. You Must Also Wait for Callback Dispatch

Suppose you call `basicCancel` and observe `inFlightCount=0`. You cannot immediately conclude all messages are done, because a delivery sent by the broker before cancel may still be waiting in client dispatch.

In a custom-executor setup, you need a way to determine the **quiescence point where no older callback can register new tasks**; exact mechanics depend on the client dispatcher and how cancel is synchronized. If you cannot prove this cleanly, use a framework listener container built for lifecycle management, or close the channel and rely on RabbitMQ redelivery plus idempotency.

## 10. What Should You Do If Shutdown Times Out?

A finite deadline can expire due to a hung DB, unresponsive API, long CPU job, or unusually large message.

### 10.1. Never Force-ACK to Exit Faster

Wrong:

~~~java
// Anti-pattern: ACK when business logic may not have finished.
channel.basicAck(deliveryTag, false);
future.cancel(true);
~~~

The broker removes the delivery while the task was cancelled mid-flight, creating a **risk of lost work**.

### 10.2. Never Hot-Retry Immediately

If processing is interrupted, immediately requeueing to the same queue under heavy load can spin messages endlessly. Especially on quorum queues, evaluate delivery limits, delayed retry/backoff, and DLX per version/config. Unrecoverable errors should be rejected/dead-lettered per business policy.

### 10.3. Handling Deadline Expiration

Depending on the system:

- Attempt to cancel safely interruptible tasks via context cancellation/interrupts.
- Reserve a brief window for transactions nearly ready to commit to finish.
- Emit incomplete-work telemetry without logging sensitive payloads.
- Close the channel cleanly when unable to continue so the broker can redeliver unacked messages.
- Have the new instance **check idempotency** before re-calling APIs or writing the DB.
- For very long jobs, use checkpoints/progress records to resume from confirmed state rather than restarting unconditionally.

In container environments, when the orchestrator sends `SIGKILL` after the grace period, shutdown hooks cannot run at all. Therefore **crash recovery** matters just as much as graceful shutdown on the happy path.

## 11. Spring AMQP: The Container Owns the Consumer

With Spring Boot and `spring-boot-starter-amqp`, consumers are created by listener containers. Applications generally do not call `basicConsume` and `basicCancel` directly per listener.

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(
        id = "billingChargeListener",
        queues = "billing.charge",
        containerFactory = "drainingRabbitListenerFactory"
    )
    public void consume(String eventJson) {
        // Validate / parse / process idempotently.
        processBusiness(eventJson);
    }

    private void processBusiness(String json) {
        // Implement business transaction here.
    }
}
~~~

`billingChargeListener` is the **Spring listener endpoint ID**, not the AMQP consumer tag. One container can run multiple consumer registrations depending on `concurrency`.

If the listener uses `AcknowledgeMode.AUTO`, Spring sends ACKs per handler completion and container policy. If the handler throws an exception, requeue vs. DLX depends on exception type and error handler/requeue policy; never assume every exception automatically enters a DLQ.

### 11.1. Declare Queues with the Right Lifecycle

`@RabbitListener(queues="billing.charge")` does not ensure the queue already exists. Queues/exchanges/bindings must be prepared by `RabbitAdmin` or provisioning/IaC. For business data requiring backlog retention while apps are offline, use durable, non-exclusive, non-auto-delete queues with matching message persistence and confirms.

Never stop consumers by deleting queues or unbinding exchanges when the goal is simply shutting down one instance.

## 12. Spring Configuration: Small Prefetch and Clear Stop Timeouts

Spring AMQP offers two main containers for AMQP 0-9-1: **SimpleMessageListenerContainer (SMLC)** and **DirectMessageListenerContainer (DMLC)**. Both have lifecycle and shutdown semantics; exact properties and availability depend on version.

Example using `SimpleRabbitListenerContainerFactory` in compatible Spring AMQP versions:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DrainingListenerConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory
    drainingRabbitListenerFactory(ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);

        factory.setContainerCustomizer(container -> {
            container.setShutdownTimeout(30_000L);
            container.setForceStop(false);
            container.setForceCloseChannel(true);
        });

        return factory;
    }
}
~~~

**Points to understand:**

- `setPrefetchCount(5)` limits unacked/buffered deliveries per consumer.
- `setShutdownTimeout(30_000L)` sets the wait time during container stop (**milliseconds**).
- `setForceStop(false)`: default behavior in versions supporting this property attempts to **process already-prefetched messages** when stopping.
- `setForceCloseChannel(true)`: if shutdown timeout expires while consumers remain unresponsive, the container can close the channel, requeueing unacked messages.
- This example creates two consumers in **one instance**; account for instance count and SMLC/DMLC semantics in your app version.

Spring AMQP documentation notes a default `shutdownTimeout` of around **5 seconds** in supported reference versions; **never rely on defaults** for handlers needing 20–30 seconds. This setting **does not extend external API timeouts or Kubernetes grace periods**.

### 12.1. Basic Spring Boot YAML

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
~~~

This configures Spring Boot's **default simple container** when listeners use that factory. When a listener specifies `containerFactory="drainingRabbitListenerFactory"`, check settings on that custom bean; do not assume YAML and custom factories automatically merge.

### 12.2. `forceStop=false` vs. `forceStop=true`

| Property | Typical stop behavior | When appropriate |
| --- | --- | --- |
| `forceStop=false` | Container cancels consumer then drains prefetched deliveries within timeout | Short tasks aiming to reduce rollout redeliveries |
| `forceStop=true` | Stops after current message finishes; remaining prefetched messages requeue | Fast handover, especially with exclusive / Single Active Consumer |
| `forceCloseChannel=true` | If shutdown exceeds timeout, closes hung channels and requeues unacked | Protects shutdown deadline |
| `shutdownTimeout` | Caps wait time for in-flight work during stop | Size from p99 processing, prefetch, and grace period |

These descriptions follow **Spring AMQP documentation**, not an absolute guarantee every message finishes on stop. `forceStop` requires a supporting Spring AMQP version (introduced around 2.4.14/3.0.6+ for containers); check your project's API before copying.

### 12.3. Batch ACKs Affect Draining

In SMLC, `batchSize`/transaction settings can delay ACKs until batch conditions are met; in DMLC, `messagesPerAck` and `ackTimeout` behave similarly. When fast shutdown or exact per-message tracking matters, verify the **actual ACK mode** rather than looking only at `@RabbitListener`.

If a message finished in Java yet its ACK was still buffered in a batch, a process crash can trigger redelivery. Idempotency must cover that case.

## 13. Spring: Start/Stop via `RabbitListenerEndpointRegistry`

To stop a single listener without shutting down the entire application context, use the **Spring listener container ID**:

~~~java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class BillingConsumerController {
    private final RabbitListenerEndpointRegistry registry;

    public BillingConsumerController(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pause() {
        MessageListenerContainer container =
            requireContainer();
        container.stop();
    }

    public void resume() {
        MessageListenerContainer container =
            requireContainer();
        container.start();
    }

    public boolean running() {
        return requireContainer().isRunning();
    }

    private MessageListenerContainer requireContainer() {
        MessageListenerContainer container =
            registry.getListenerContainer("billingChargeListener");
        if (container == null) {
            throw new IllegalStateException(
                "Missing listener billingChargeListener");
        }
        return container;
    }
}
~~~

`container.stop()` lets the framework coordinate cancellation, prefetched deliveries, and shutdown timeouts. If you must wait for **stop completion** inside complex async orchestration, use the appropriate lifecycle callback API for your container and version before closing dependent resources.

Never manually call `Channel.basicCancel` on a channel managed by a Spring listener container: you can break the framework's lifecycle and recovery state.

### 13.1. Stopping in Groups

An app can host multiple `@RabbitListener`s. `RabbitListenerEndpointRegistry` can list container IDs or stop the registry per lifecycle. When the orchestrator shuts down **the entire instance**, ensure no listener remains accepting new work. During targeted maintenance on one workflow, stop only that workflow's listener to limit disruption.

### 13.2. Registry ID Is Not the Consumer Tag

Spring endpoint ID `billingChargeListener` locates the container. An AMQP consumer tag (such as `amq.ctag-...`) identifies one live subscription on the broker. When the container restarts, the consumer tag can change. Never hardcode a tag copied from logs into Spring code to start/stop listeners.

## 14. Spring MANUAL ACK: Caveats When Stopping

If business logic needs explicit ACK/NACK control, declare:

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class ManualBillingListener {

    @RabbitListener(
        id = "manualBillingListener",
        queues = "billing.manual",
        ackMode = "MANUAL"
    )
    public void receive(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        try {
            processIdempotently(payload);
            channel.basicAck(deliveryTag, false);
        } catch (Exception problem) {
            // If error is unrecoverable: DLX receives it if
            // the queue has dead-lettering configured properly.
            channel.basicNack(deliveryTag, false, false);
            System.err.println(
                "Processing failed (do not requeue): " + problem);
        }
    }

    private void processIdempotently(String payload) {
        // Business transaction + deduplication here.
    }
}
~~~

This is a **skeleton**: the business function is unimplemented. Never copy `requeue=false` blindly; transient errors can use delayed retries via DLX/TTL/scheduler to avoid hot requeues.

### 14.1. With Asynchronous Processing

If a listener returns immediately after handing work to another executor, `AcknowledgeMode.AUTO` can ACK **too early** unless the framework is configured with a supported async listener contract. Use supported async return types for your framework version, or use **MANUAL** mode with strict ACK/timeout tracking.

Never spawn a thread and return from `@RabbitListener` expecting the container to know the task is still running. That is a common reliability and shutdown bug.

### 14.2. ACK/NACK While the Channel Is Closing

Even when business commits succeed, `basicAck` can fail if the connection dropped. Never conclude "the commit didn't happen" from an ACK failure. When a new consumer receives the redelivered event, it checks the idempotency record and ACKs without repeating side effects.

## 15. Single Active Consumer, Exclusive Consumer, and Handover

Some queues allow at most one active consumer at a time:

- **Single Active Consumer (SAC):** the broker keeps other consumers on standby and picks one active consumer.
- **Exclusive consumer:** one subscription demands exclusive reading on a classic queue per broker rules.
- **Single consumer:** app sets `concurrency=1`, though other instances can still consume the same queue without SAC.

During a rolling update:

1. Old instance is active.
2. New instance becomes ready and subscribes (with SAC, enters standby).
3. Stop old active consumer via shutdown procedure.
4. Broker lets new consumer receive work per queue mechanics.

~~~mermaid
sequenceDiagram
    participant Old as Old consumer (active)
    participant B as RabbitMQ queue
    participant New as New consumer (standby)
    New->>B: basic.consume
    Note over B: SAC keeps New on standby
    Old->>B: basic.cancel
    B-->>Old: basic.cancel-ok
    Note over Old: Process/ACK in-flight per policy
    B-->>New: New deliveries once promoted active
    Note over New: Check idempotency on redeliveries
~~~

With SAC needing fast failover, `forceStop=true` in Spring can make sense to yield remaining prefetched messages to the new consumer after the current message; with long drains, the old consumer can hold unprocessed messages longer. Neither SAC nor quorum queues guarantee every side effect runs exactly once. Verify **processing order**, delivery limits, and actual ACK policies.

## 16. Rolling Deployment with Multiple Instances

Suppose three instances Worker A/B/C consume `billing.charge`. During a deploy, only instance A stops:

~~~text
T0: A, B, C all consuming queue
T1: A marked NotReady
T2: A cancels subscription, finishes in-flight
T3: B, C keep receiving new messages
T4: A closes channel and exits
T5: New instance D becomes Ready and consumes
~~~

**You do not need to stop publishers or delete the queue** for A to shut down. If the application has only one consumer total, backlog can grow during the consumer gap; ensure sufficient retention and capacity.

### 16.1. Do Not Confuse Readiness with Consumer Stop

Setting HTTP `readiness=false` tells load balancers to stop routing new HTTP requests to the instance, **yet RabbitMQ does not stop sending AMQP deliveries just because a readiness probe failed**. Stop listeners/cancel consumers or close connections explicitly per lifecycle.

Recommended sequence:

1. Start instance shutdown.
2. Stop accepting new requests or work from other sources if any.
3. Stop/cancel RabbitMQ listeners.
4. Drain handlers within a bounded deadline.
5. Close remaining resources and exit.

Spring Boot stops listeners automatically via `ApplicationContext` shutdown lifecycle; if you add manual stop logic, avoid **uncoordinated double-stops**.

## 17. SIGTERM, Kubernetes, and Grace Periods

In Kubernetes, Pod termination can involve a `preStop` hook, `SIGTERM`, and then forced `SIGKILL` once `terminationGracePeriodSeconds` expires.

Illustrative Kubernetes YAML:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: billing-worker
  template:
    metadata:
      labels:
        app: billing-worker
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: billing-worker
          image: example.registry/billing-worker:VERSION
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
~~~

This is **not** a complete production manifest; replace image, resources, secrets, health endpoints, and RBAC for your project. `terminationGracePeriodSeconds: 60` is an **example budget**, not a universal constant for every handler.

### 17.1. Calculating the Shutdown Budget

Suppose total grace period is 60 seconds:

| Step | Example budget |
| --- | ---: |
| Signal handling and readiness propagation | 3 seconds |
| Stop subscriptions / callback dispatch | 5 seconds |
| Wait for handlers to process, commit, and ACK | 40 seconds |
| Close connections/resources and flush metrics | 5 seconds |
| Scheduling/network buffer | 7 seconds |
| **Total** | **60 seconds** |

These numbers are **budget examples**. If Spring's `shutdownTimeout=30s` while infra allows only 10s, the container can be killed before graceful drain finishes. If a `preStop` hook sleeps, that time **counts inside the grace period**, not on top of it.

### 17.2. Spring Boot Graceful Shutdown and RabbitMQ

Spring Boot supports graceful shutdown for web servers, yet that does not prove RabbitMQ handlers finished. `RabbitListener` containers are **`SmartLifecycle` components** managed by the Spring context; check stop order and timeouts for your version.

If a consumer handles both HTTP and AMQP, check dependency order: listeners should stop before closing DB connection pools or HTTP clients so in-flight handlers still have resources. Never shut down the database before listeners finish their transactions.

### 17.3. `SIGKILL` Must Be Tolerated

If a process receives `SIGKILL` or a node crashes, shutdown hooks never run. Once the broker detects the lost connection (which takes detection time), unacked messages are normally made eligible for redelivery. Therefore:

- Business transactions must be idempotent.
- Consumers must tolerate the `redelivered` flag without relying on it as the sole dedupe key.
- External APIs should receive idempotency keys where supported.
- Recovery must verify committed state before executing side effects.

## 18. Retries, Dead-Lettering, and Poison Messages During Shutdown

A genuine processing failure is **different** from the process stopping mid-flight.

| Situation | Usually appropriate action | Note |
| --- | --- | --- |
| Handler succeeded | Commit then ACK | Wrong-channel ACK causes errors |
| Unfixable data error | NACK/reject `requeue=false` | Routes to DLX if configured |
| Retryable transient error | Retry with backoff/cap | Avoid tight requeues |
| Shutdown timeout before business commit | Never fake-ACK; close channel safely after partial cleanup | Accept broker redelivery |
| Commit succeeded yet ACK failed | Let redelivery happen; new consumer checks idempotency | Never roll back a valid commit just because ACK failed |
| Queue lacks DLX yet NACK `requeue=false` | Message may be dropped | Configure proper error path before production |

If implementing delayed retries via retry queues and DLXs, stopping **must not delete retry queues or DLQs**. Consumers only stop their subscriptions; keep topology intact.

### 18.1. Quorum Queues and Delivery Limits

Quorum queues can enforce **delivery limits**, dead-letter strategies, and retry policies depending on version. When a process gets killed repeatedly on the same message, the delivery count increments until the message dead-letters or drops per config. Repeatedly crashing on a poison event must be fixed in the handler/DLQ rather than endlessly raising retries.

### 18.2. Consumer Acknowledgement Timeout by Version

RabbitMQ **4.3+** documentation describes an acknowledgement timeout mechanism applying to **quorum queues**: when a delivery goes unacked past the timeout, the broker cancels AMQP 0-9-1 consumers supporting `consumer-cancel-notify` (or otherwise closes the channel), returning the message for redelivery. Docs cite a default timeout of 30 minutes, configurable via policies/arguments and broker version.

On older RabbitMQ releases, scope and timeout handling can **differ**, so never generalize one rule across all classic/quorum queues. Verify your actual version and effective configuration before relying on timeouts operationally.

**Broker timeout is not the app's shutdown timeout.** Never pick a handler timeout longer than the broker allows for holding unacked deliveries, or the consumer can be cancelled mid-flight.

## 19. Idempotency and Deduplication After Redelivery

Unavoidable scenario:

~~~text
T1: Consumer processes eventId=evt-103 and COMMITS DB
T2: SIGTERM -> channel closes before broker receives ACK
T3: Broker redelivers evt-103 to another consumer
T4: New consumer must recognize business work is already complete
~~~

### 19.1. Business-Based Deduplication Keys

Publishers should assign a stable `eventId` or business operation ID when creating the **logical message**, kept identical across retries. Consumers must never use `deliveryTag` or `consumerTag` for deduplication.

A transactional inbox design:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Transaction pseudocode:

~~~text
BEGIN DATABASE TRANSACTION

INSERT (consumer_name, event_id) INTO processed_events
  -- unique violation => event was already processed earlier

If not yet processed:
  Update business state inside the SAME transaction.
  COMMIT.
  After commit, send RabbitMQ ACK.

If already processed:
  Skip side effects.
  ACK RabbitMQ delivery.
~~~

When a consumer must call an external API like a payment gateway, the DB transaction **does not cover** the external API. Use API idempotency keys, outbox/operation status tracking, and reconciliation to prevent duplicate side effects across crashes at the boundary.

### 19.2. `redelivered=true` Is Not the Only Indicator

The `redelivered` flag tells you the broker is re-sending a delivery previously dispatched under AMQP semantics. Logical duplicates can also happen **without** broker redelivery—for example, a publisher re-sending the same event ID after losing a confirm. Always deduplicate by **event/business ID**, not just `redelivered`.

## 20. Publisher Confirms and Consumer Shutdown

Producers and consumers have two independent confirmation mechanisms:

- **Publisher confirm:** broker confirms the publish.
- **Consumer acknowledgement:** consumer confirms a delivery was processed or resolved.

If a consumer needs to **republish a message** to a retry exchange or new queue during shutdown, consider:

1. Republish with a stable ID and matching properties.
2. Enable publisher confirms and watch **mandatory returns** if the target might be unroutable.
3. ACK the old message only after the new republish confirms at the required durability level.
4. Tolerate the window where republish succeeds yet old ACK fails: that can leave two logical copies, requiring idempotency.
5. Never treat a non-throwing `basicPublish` return as proof the message reached the new queue.

During most normal shutdowns, **there is no need to manually republish unacked messages**. Closing the channel lets the broker handle redelivery cleanly; manual republish pipelines add more states to coordinate.

## 21. Observing Shutdown: Watch Ready, Unacked, and Consumer Count Together

### 21.1. RabbitMQ Management UI

If the Management Plugin runs at `http://localhost:15672`:

1. Open **Queues and Streams** and select `billing.charge`.
2. Record `Consumers`, `Ready`, and `Unacked` before stopping.
3. Initiate stopping one consumer/instance.
4. Watch consumer count drop; `Unacked` may persist while handlers finish.
5. If a channel closes with unacked messages, observe redelivery and Ready/Unacked changes.
6. Inspect ACK/NACK rates, queue depth, consumer capacity, DLQ, and connection/channel closures.
7. Check consumer counts from **other instances** rather than inferring from one process.

Never click **Purge** or **Delete Queue** to "stop a worker"; those are destructive data/topology actions, not equivalents of `basicCancel`.

### 21.2. CLI on a Lab Broker

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

If using a virtual host other than `/`, specify the right vhost. Exact field names and syntax can differ across RabbitMQ versions; run `rabbitmqctl ... --help` on your running broker.

### 21.3. Recommended Application Metrics

| Metric / log field | Purpose |
| --- | --- |
| `consumer_shutdown_requested_total` | How many stop requests occurred |
| `consumer_shutdown_duration_seconds` | Actual time to complete shutdown |
| `consumer_inflight_tasks` | Tasks received yet not ACKed/NACKed |
| `consumer_cancel_total` | Cancelled subscriptions, distinguishing client vs. broker initiated |
| `consumer_ack_total` / `nack_total` | Delivery completion outcomes |
| `consumer_redelivery_total` | Rise in reprocessing after deploys/crashes |
| `consumer_processing_duration_seconds` | p50/p95/p99 handler latency |
| `consumer_dedup_hits_total` | Duplicate events caught |
| `consumer_shutdown_timeout_total` | Shutdown deadline expirations |
| `rabbitmq_ready` / `rabbitmq_unacked` | Backlog and pending deliveries |
| `dlq_depth` / `retry_depth` | Failed or retry-waiting messages |
| `broker_memory_disk_alarm` | Broker resource pressure |

These are **suggested application/dashboard metric names**, not claims that all are native RabbitMQ metrics. When logging, include `eventId`, `consumerTag`, `deliveryTag`, `queue`, and `shutdownPhase` without leaking sensitive payloads or secrets.

## 22. Hands-On Labs: Graceful Stop and Forced Stop

### 22.1. Preparation

Use local Docker/Compose RabbitMQ with the Java Client or Spring Boot and a **dedicated durable lab queue** if testing redelivery across connection restarts. Never touch production queues.

Create test messages with clear `eventId`s and small bodies. Keep prefetch low (1–2) so in-flight counts are easy to trace.

### 22.2. Experiment A — Successful Drain

1. Register a consumer with `autoAck=false` and `prefetch=1`.
2. Publish two messages `evt-1` and `evt-2`.
3. Have `evt-1`'s handler run for several seconds.
4. While it is running, request cancellation.
5. Wait for the handler to commit + ACK `evt-1`.
6. Verify `evt-2` remains Ready, the consumer stopped, and no duplicate side effects occurred.
7. Register a new consumer, receive and ACK `evt-2`.

**Expected conclusion:** Cancel does not drop queued messages; already-received deliveries still require processing and ACK.

### 22.3. Experiment B — Channel Closes Before ACK

1. Use a dedicated durable queue, persistent messages, and publisher confirms.
2. Have the consumer receive `evt-3` with manual ACK and intentionally **not ACK**.
3. Close the consumer's channel/connection in the lab.
4. Register a new consumer on the **same queue**.
5. Observe `evt-3` redelivers, noting `redelivered` and unchanged event ID.
6. Run the idempotency check, then ACK the event.

**Expected conclusion:** At-least-once makes redelivery normal; logical deduplication is the application's job.

### 22.4. Experiment C — Spring `forceStop`

1. Create a listener with prefetch 5 and a ~2-second handler per message.
2. Publish 10 messages to the lab queue.
3. Run with `forceStop=false` and a generous shutdown timeout; record how many messages complete before the container stops.
4. Repeat on a fresh lab queue or cleanly reset event IDs with `forceStop=true`.
5. Observe the container finishes the current message and returns remaining prefetched messages to the broker so other consumers can pick them up.
6. Compare stop duration, Ready/Unacked, and redelivery count.

**Note:** Exact counts depend on consumer count, handler speed, stop timing, and Spring version. Record real measurements rather than assuming fixed numbers.

### 22.5. Experiment D — `SIGTERM` / Kubernetes

1. Run 2–3 worker instances on the same queue.
2. Send a stop signal to **one** instance holding in-flight work.
3. Verify that instance stops taking new deliveries while remaining instances continue processing.
4. Measure `shutdown_duration` against your grace period.
5. Repeat with a handler slower than the timeout; observe redelivery/dedupe.
6. Read broker and consumer logs to account for unacked messages.

### 22.6. Results Log Sheet

| Scenario | Prefetch | In-flight at stop | Stop duration | Ready after stop | Redeliveries | ACKed cleanly? |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| Java drain | … | … | … | … | … | … |
| Channel closed before ACK | … | … | … | … | … | … |
| Spring `forceStop=false` | … | … | … | … | … | … |
| Spring `forceStop=true` | … | … | … | … | … | … |
| `SIGTERM` timeout | … | … | … | … | … | … |

## 23. Hard Scenarios and How to Decide

### 23.1. Message Takes 30 Minutes, Grace Period Is 60 Seconds

You cannot force a 30-minute handler into 60 seconds using `basicCancel` or prefetch tweaks. Consider breaking up the job, checkpointing progress, idempotency, and resumability. If holding an external reservation/lease, enforce TTLs and safe takeover. Coordinate broker `consumer_timeout` and orchestration shutdown timeouts together.

### 23.2. Payment Succeeded Yet ACK Failed

Never roll back a valid payment merely because ACK failed. On redelivery, verify `paymentOperationId` against the ledger/gateway; if already settled, record idempotent state and ACK. If status cannot be confirmed, route to reconciliation rather than blindly charging again.

### 23.3. Zero Consumers Remain After a Rollout

Durable queues retain backlog per policy, though disk/queue limits can trigger backpressure. Watch Ready and oldest message age; ensure at least one healthy instance is ready before draining all old instances when high availability is required.

### 23.4. Poison Message Triggers Repeated Shutdowns

If a message crashes consumers repeatedly, the broker redelivers it over and over. Apply retry limits, DLQ/quarantine, and fix the payload/schema instead of extending grace periods or adding replicas.

### 23.5. Broker Proactively Cancels the Consumer

RabbitMQ emits **consumer cancel notifications** when a queue is deleted or certain broker/quorum timeouts occur. Distinguish this from intentional stops. Never re-subscribe infinitely in a callback if the queue is invalid or an operator is performing topology maintenance.

### 23.6. Connection Auto-Recovers While App Wants to Stop

The Java Client/Spring AMQP can auto-recover subscriptions after connection loss. Once shutdown starts, **suppress recovery from spawning new consumers**, or route both through one lifecycle owner. Never let two recovery loops re-register the same subscription simultaneously.

## 24. Common Mistakes

| Mistake | Consequence | Good practice |
| --- | --- | --- |
| Closing connection immediately on `SIGTERM` | Unacked redelivers; possible duplicates | Cancel, drain with deadline, then close |
| Thinking `basicCancel` auto-ACKs/NACKs | Messages stay unacked | Settle each received delivery explicitly |
| Using AMQP `autoAck=true` for faster stops | Lost work if handler fails | Manual ACK or Spring AUTO tied to handler |
| ACKing before business commit | Lost side effects | Commit then ACK + idempotency |
| ACKing on another channel | `UNKNOWN_DELIVERY_TAG`, channel closes | ACK on the exact receiving channel |
| Using `basicAck(tag, true)` across worker threads | Double ACK / wrong delivery range | ACK individually with `multiple=false` |
| Assuming `Ready=0` means no in-flight work | Unacked messages remain | Track both Ready/Unacked and active handlers |
| Believing `readiness=false` stops AMQP intake | Broker keeps pushing deliveries | Stop listeners / cancel consumers |
| Spring `shutdownTimeout` > Pod grace period | `SIGKILL` hits mid-drain | Coordinate timeout budgets |
| Confusing Spring `AUTO` with AMQP `autoAck` | Misreading message loss/rerouting | Distinguish both semantics |
| Setting `forceStop=true` yet expecting full prefetch drain | Prefetched deliveries may requeue | Pick mode to match your goal |
| Listener offloads to thread pool and returns right away | Framework may ACK prematurely | Supported async API or MANUAL ACK |
| Cancelling consumer by deleting the queue | Lost messages or breaks other instances | Stop subscription/container only |
| Using `auto-delete` on a work queue needing backlog | Queue vanishes when last consumer exits | Durable, non-auto-delete |
| Retrying poison messages with infinite requeue | Hot loop, overloaded queue/CPU | DLQ, backoff, delivery limits |
| Deduplicating by `deliveryTag` | Tags do not survive channels/recovery | Stable event ID / business operation ID |
| Assuming graceful stop eliminates duplicates completely | Crashes at ACK time still occur | Design for at-least-once + idempotency |

## 25. Review Questions and Checklist

### 25.1. Questions

1. How does `basic.cancel` differ from `channel.close` for unacked deliveries?
2. Where are consumer tags and delivery tags used, and what are their scopes?
3. Why does `basic.cancel-ok` not prove all handlers have finished?
4. If 5 messages remain Unacked after cancel, what must happen before closing the channel?
5. Why can committing to the DB before ACK still cause redelivery and duplicates?
6. How does Spring `AcknowledgeMode.AUTO` differ from AMQP `autoAck=true`?
7. How does prefetch affect drain duration when messages process slowly?
8. What is the difference between `forceStop=false` and `forceStop=true` on a Spring container?
9. How does Spring's `shutdownTimeout` relate to Kubernetes `terminationGracePeriodSeconds`?
10. Why does `readiness=false` not automatically stop RabbitMQ from sending deliveries?
11. When should you pair single active consumer with `forceStop=true`?
12. When a worker successfully calls a payment API yet ACK fails, how do you avoid double-charging?
13. According to current docs, which queue type does RabbitMQ 4.3 apply delivery acknowledgement timeout to?
14. When a Spring listener delegates to a thread pool and returns immediately, what is the ACK risk?
15. When shutdown times out, why should you not ACK all messages to "clean up"?
16. Does a durable queue get deleted when a consumer cancels? What about an auto-delete queue?
17. If publishers keep sending while all consumers are stopped, which metrics should you watch?
18. Why can a `redelivered=false` delivery still duplicate a previously processed logical event?
19. How do quorum queues, DLX, and delivery limits affect post-crash redelivery?
20. Which signals confirm a rolling deployment did not stall processing for too long?

### 25.2. Production Checklist

- [ ] Critical work queues have durable lifecycles, never unintended `auto-delete`.
- [ ] Manual ACK or Spring AUTO is configured based on business outcomes.
- [ ] Stable idempotency keys and transactional deduplication exist.
- [ ] Timeouts exist for DB/API/handlers—no indefinite waits.
- [ ] Prefetch and concurrency match payload size, downstream capacity, and drain budget.
- [ ] Stop signals execute once; intake stops before closing resources.
- [ ] Tracking covers dispatching callbacks, queued tasks, and actively running tasks.
- [ ] In-flight work drains within deadline and ACKs/NACKs on the right channel/tag.
- [ ] Timeout fallback exists: never fake-ACK; accept controlled redelivery.
- [ ] Spring container `shutdownTimeout`, `forceStop`, and `forceCloseChannel` are chosen intentionally.
- [ ] Pod grace period covers drain, resource teardown, and margin.
- [ ] Readiness integrates with listener lifecycle rather than replacing cancellation.
- [ ] Retries use backoff, DLQ/delivery limits, and poison-message remediation.
- [ ] Publisher confirms/returns exist if shutdown republishes to retry topology.
- [ ] Monitoring tracks Ready, Unacked, consumer count, shutdown duration, redelivery, and dedupe hits.
- [ ] Connection drops and `SIGKILL` are treated as real expected events.
- [ ] Tokens, PII, and full payloads are excluded from shutdown logs.
- [ ] Tested drain, forced close, Spring `forceStop`, and rolling deploys in an isolated lab.

## 26. Conclusion

To **stop consumers safely while work is in flight**, treat shutdown as a multi-step protocol:

1. **Stop supplying new work** to the instance: cancel consumers or stop listener containers.
2. **Wait for already-received work** to complete within an explicit deadline.
3. **Commit/roll back business work, then ACK/NACK** on the receiving channel.
4. **Close channels/connections**, with a plan for redelivery on timeouts or crashes.
5. **Monitor Ready, Unacked, and event IDs** to reconcile and spot duplicate processing or backlogs.

RabbitMQ guarantees `basic.cancel` will not drop or requeue in-flight deliveries; Spring AMQP adds listener container lifecycles with `shutdownTimeout`, `forceStop`, and `forceCloseChannel`. Yet neither replaces **idempotency, well-timed ACKs, bounded retries, DLQs, resource quotas, and safe deployment workflows**.

For a business worker, a good shutdown is not necessarily the fastest shutdown; it is one that can **account for the outcome of every message**, survive mid-flight crashes, and let new instances pick up without causing corrupt side effects.

### References

- [RabbitMQ — Consumers: Cancelling a Consumer](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Cancellation Notifications](https://www.rabbitmq.com/docs/consumer-cancel)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)

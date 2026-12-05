# Broker-Initiated Consumer Cancellation and Handling Disappeared Queues

In a Spring AMQP application, `@RabbitListener` may be consuming messages normally when **RabbitMQ actively cancels the consumer**. A classic cause is that the queue being consumed was deleted. At that point, **the TCP connection to the broker may still be open**, yet the subscription no longer exists. If a system only checks whether the app is running or RabbitMQ is connected, the outage can go undetected.

The topic **Broker-Initiated Consumer Cancellation and Handling Disappeared Queues** belongs to the **Connection Recovery** chapter of the `SPRING_AMQP` module. This lesson focuses on the interplay between `@RabbitListener`, listener containers, `RabbitAdmin`, `RabbitTemplate`, exchanges, queues, bindings, consumer acknowledgments, and error recovery. The goal is to know **what can self-recover, what requires operational action, and what data cannot be brought back by reconnecting**.

After this lesson, you will be able to:

- Distinguish **broker-initiated `basic.cancel`**, app-initiated `basic.cancel`, **closed channels**, **lost connections**, and **queues missing at startup**.
- Explain the impact of queue deletion on active consumers, queued messages, and in-flight deliveries.
- Configure `SimpleRabbitListenerContainerFactory` with `missingQueuesFatal`, recovery intervals, and an appropriate topology ownership model.
- Use `RabbitAdmin` to re-declare queues/exchanges/bindings when **permitted**, while avoiding recreating intentionally deleted queues.
- Monitor `MissingQueueEvent`, `ListenerContainerConsumerFailedEvent`, and `ConsumeOkEvent`, verify recovery, and prevent lost or duplicate business work.

## 1. A Consumer Is a Subscription, Not Just a Connection

When `@RabbitListener(queues = "invoice.commands")` runs, Spring AMQP uses a listener container to register one or more **consumer subscriptions** on `invoice.commands`. Each subscription has a **consumer tag** identifying it to both broker and client.

```mermaid
flowchart LR
    P["RabbitTemplate<br/>publish command"] --> X["invoice.exchange<br/>direct exchange"]
    X -->|"invoice.create"| Q["invoice.commands<br/>queue"]
    Q -->|"basic.deliver"| C["Consumer subscription<br/>consumerTag"]
    C --> L["@RabbitListener<br/>InvoiceHandler"]
    L -->|"basic.ack or basic.nack"| Q
    Q -.->|"Queue deleted<br/>broker basic.cancel"| C
```

A single **connection** can hold multiple **channels**, and each channel can hold registered consumers. The broker cancelling **one consumer** does not mean the entire connection was lost. Exchanging heartbeats or publishing on another channel **does not prove the listener still holds an active subscription**.

### Commonly Confused States

| Event | Protocol Signal | Connection/Channel | What Must Be Handled |
| --- | --- | --- | --- |
| App intentionally stops consumer | Client sends `basic.cancel`; broker replies `basic.cancel-ok` | May stay open | Intentional stop; do not automatically treat as an incident |
| Broker actively cancels consumer | Broker sends `basic.cancel` asynchronously if client supports consumer-cancel-notify | **May stay open** | Subscription lost; diagnose why and recover if valid |
| Consuming non-existent queue | `basic.consume`/passive declare causes channel error `404 NOT_FOUND` | Affected channel closes | Inspect topology; declare valid queue or wait for owner to restore |
| Declare arguments mismatch existing queue | `406 PRECONDITION_FAILED` error | Channel usually closes | Fix queue type/durable/arguments mismatch; do not retry infinitely |
| Network loss/broker restart | TCP/AMQP connection unusable | Old connection and channels drop | Recover connection, channels, topology, and consumers |
| Business processing throws exception | Listener container handles exception per ack/retry policy | Subscription not necessarily lost | Message processing error; distinguish from consumer cancellation |

RabbitMQ extends AMQP 0-9-1 with **consumer cancel notifications**: clients advertise `consumer_cancel_notify=true` so the broker can send `basic.cancel` asynchronously when a consumer is unexpectedly lost (such as when its queue is deleted or becomes unavailable). The official RabbitMQ Java client enables this capability by default.

In the raw Java client, `Consumer.handleCancel(consumerTag)` is separate from `handleCancelOk` for client-initiated cancellations. When using **Spring AMQP**, observe and control behavior via listener containers and Spring application events; do not register an extra Java-client recovery loop competing with the Spring container.

## 2. How Does a Disappeared Queue Affect Data?

Consider `invoice.commands` holding three categories of messages:

| Pre-Incident State | After Queue Deletion | What to Do? |
| --- | --- | --- |
| Messages **ready** in queue | **Lost with the deleted queue** | Use upstream source/outbox/business backup to replay if possible |
| Messages **unacked** by consumer | Cannot rely on old queue to redeliver once deleted | Inspect business state; recover from event source if needed |
| Messages **ACKed** previously | Already removed from the queue | Rely on committed business data |
| Producer publishing while binding/queue missing | Messages may be **unroutable** and dropped unless guarded | Enable publisher confirms/returns, `mandatory`, outbox/retries |
| New queue with same name recreated | **New queue has none of the old message history** | Re-declare bindings and perform controlled replay if needed |

**Durable queues are not immune to deletion.** `durable=true` protects queue definitions across restarts under normal conditions; it does not make delete an undoable operation. `persistent` messages also cannot restore messages deleted along with a queue.

### 2.1. Cancelling a Consumer Does Not Automatically Requeue In-Flight Deliveries

When **only the consumer is cancelled**, RabbitMQ does not automatically requeue or discard all delivered-but-unacked messages; in-flight deliveries continue following **channel** lifecycle rules. Closing the channel normally makes the broker requeue unacked deliveries **if their queue still exists**.

Therefore:

1. **Consumer cancelled while queue still exists:** in-flight deliveries can still be processed or requeued on channel close, depending on channel state.
2. **Queue was deleted:** there is no old queue left to requeue messages into; handle potential data loss rather than promising queue recreation restores messages.
3. **Connection drops while queue still exists:** unacked deliveries can be redelivered once consumers recover; committed side effects may repeat if not idempotent.

**Never use `consumerTag` or `deliveryTag` as business keys.** They change across registrations and deliveries. Keep a stable `eventId` or `commandId` in messages and the database.

## 3. Reasons a Consumer Gets Cancelled

Queues do not vanish only when an operator runs a delete command. Related causes include:

| Cause | Example | Investigation Path |
| --- | --- | --- |
| Operator/IaC deletes queue | Renaming a queue or removing an old queue during deployment | Audit logs/topology change workflow; who owns the queue? |
| `auto-delete` queue | Last consumer cancels subscription or disconnects | Check queue flags and how the app recreates it |
| `exclusive` queue | Owning connection closes or drops | Each instance needs its own queue; avoid misusing static names |
| Queue with `x-expires` | Queue sat unused long enough for the broker to expire it | Check TTL policy and whether idle expiration is intended |
| Clustered queue temporarily unavailable | Node/leader/quorum failure | Check health, queue type, replicas/quorum before "fixing" |
| Wrong permissions/vhost or bad declaration | App points to wrong vhost, lacks rights, or declares incompatible args | Separate `ACCESS_REFUSED`, `NOT_FOUND`, and `PRECONDITION_FAILED` |
| Intentional subscription change | Deployment retires an old queue | Update container/`@RabbitListener`; do not resurrect retired queues |

**Do not confuse "queue temporarily unavailable" with "queue deleted."** For quorum queues, losing quorum makes the queue unable to serve normally; once infrastructure recovers, the exact same queue can come back. In an actual deletion, the old queue instance does not reappear on reconnect.

`auto-delete` queues are meant for ephemeral resources. Using one for orders that must wait until processed risks accidental deletion if the last consumer disconnects. For critical workloads, use **durable queues with clearly managed lifecycles**; for temporary reply queues, use broker-named or `AnonymousQueue` appropriately to avoid name contention on reconnect.

## 4. A Realistic Incident Sequence and Proper Response

Suppose `invoice.commands` belongs to topology managed by a Spring AMQP application:

```mermaid
sequenceDiagram
    participant A as Spring listener container
    participant B as RabbitMQ broker
    participant O as Operator / IaC
    participant P as RabbitTemplate publisher
    A->>B: basic.consume(invoice.commands)
    B-->>A: basic.consume-ok
    O->>B: Delete invoice.commands
    B-->>A: basic.cancel (consumer cancel notify)
    Note over A,B: TCP connection may remain healthy
    A->>B: Passive declare / attempt consumer restart
    B-->>A: 404 NOT_FOUND while queue is missing
    P->>B: Publish invoice.create
    B-->>P: basic.return NO_ROUTE if mandatory and unroutable
    Note over O,B: Only authorized owner restores topology
    O->>B: Declare proper queue + binding
    A->>B: Retry basic.consume
    B-->>A: basic.consume-ok
```

This diagram illustrates **one possible sequence**, without promising `RabbitAdmin`, retry, or producer callbacks always arrive in this exact order. With `RabbitAdmin` and auto-declaration enabled, the app can recreate the queue/binding during listener recovery. Conversely, if an operator owns topology, the listener may wait until the owner restores it.

**Why doesn't TCP reconnect solve everything?** When the connection stays healthy while a consumer is cancelled, a health check running `connection.isOpen()` still reports green. You must verify **the queue exists, consumer subscriptions are registered, and business messages are progressing**.

## 5. Which Spring AMQP Layers Handle Recovery?

In a typical Spring AMQP app, responsibilities split as follows:

| Component | Responsibility | Limitations |
| --- | --- | --- |
| `CachingConnectionFactory` | Manages/allocates connections and channels, reconnecting on connection loss | Does not know whether a consumer's DB transaction committed |
| `SimpleMessageListenerContainer` (SMLC) | Creates, monitors, and recovers consumers; checks queues at startup/recovery | Requires a valid queue to subscribe successfully |
| `DirectMessageListenerContainer` (DMLC) | Monitors consumers directly and recovers via its own mechanism (e.g. `monitorInterval`) | Do not mechanically apply all SMLC-specific retry properties |
| `RabbitAdmin` | Declares topology managed via Spring beans and re-declares under suitable conditions | Does not recover deleted messages; does not handle queue schema migrations |
| `RabbitTemplate` | Publishes messages and handles publisher confirms/returns if enabled | Publishing does not prove listeners processed work or bindings still match |
| `@RabbitListener` | Executes business handler when consumer receives a delivery | Never invoked once the subscription is gone |

Spring AMQP handles consumer recovery inside the **listener container**. When a container receives a broker cancellation, it attempts recovery; if only some queues in its configured list are missing, the container can keep serving existing queues while retrying missing ones. That behaves differently from an app listening to a single queue where all subscriptions drop.

Never layer **RabbitMQ Java client automatic recovery** over Spring AMQP's recovery without fully understanding the interaction: two systems may end up recreating consumers and topology simultaneously. In standard Spring AMQP applications, rely on Spring components for recovery.

## 6. Understanding `missingQueuesFatal`, Retries, and `autoDeclare`

These are two independent decisions:

1. **If queues are missing, should the app fail fast or keep waiting?** → `missingQueuesFatal`.
2. **Who is authorized to recreate queues/exchanges/bindings?** → `RabbitAdmin`, topology beans, and `autoDeclare`.

### 6.1. `missingQueuesFatal=true`

For **SMLC**, `missingQueuesFatal=true` by default. If none of the listener's queues are ready after startup checks/retries, it is treated as a fatal error that can fail context startup. If queues vanish while the container is running, after failed retries the container can stop.

This fits cases where **missing queues represent a deployment bug** and the app should fail loudly instead of sitting idle. It is not a message-preservation feature.

### 6.2. `missingQueuesFatal=false`

When set to `false`, SMLC can enter **recovery mode** if queues are missing and keep retrying per `recoveryInterval`/`recoveryBackOff` after passive declaration attempts fail. This works well when queues are provisioned asynchronously or operators expect the app to **wait for topology restoration**.

However, `false` **does not create queues**, **does not resurrect deleted messages**, and **does not mean the service is ready**. If a queue is permanently missing, the listener can keep retrying forever while the app's HTTP health endpoint still looks healthy.

### 6.3. Additional Parameters

| Property | Role | Notes |
| --- | --- | --- |
| `declarationRetries` | Retry count when passive queue declaration fails | Default is typically 3 retries after initial attempt (4 total) |
| `failedDeclarationRetryInterval` | Delay between passive declare attempts | SMLC typically defaults to 5 seconds |
| `recoveryInterval` / `recoveryBackOff` | Cadence for restarting consumers after non-fatal errors | SMLC; tune to SLA, avoiding aggressive retry storms |
| `retryDeclarationInterval` | When listening to multiple queues and some are missing, wait interval to re-check missing ones | SMLC; typically defaults to 60 seconds |
| `autoDeclare` | Lets the container ask `RabbitAdmin` to re-declare related topology on missing queues | Needs proper admin and permissions; may recreate queues unexpectedly |
| `mismatchedQueuesFatal` | Checks whether broker queue settings match managed declarations | Detects drift; does not convert classic queues to quorum |
| `monitorInterval` | DMLC consumer monitoring/recovery cycle | Not SMLC's `recoveryInterval` |

Defaults and applicability vary across Spring AMQP versions and container types. Check against your exact framework version; never assume SMLC parameters carry identical semantics on DMLC.

## 7. Example A: Application Owns Topology and Allows Redeclaration

In learning environments or services **owning** their queues, declare exchanges, queues, and bindings as Spring beans. A properly configured `RabbitAdmin` declares them and re-declares when missing.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoiceTopology {
    @Bean
    DirectExchange invoiceExchange() {
        return new DirectExchange("invoice.exchange", true, false);
    }

    @Bean
    Queue invoiceCommands() {
        return QueueBuilder.durable("invoice.commands").build();
    }

    @Bean
    Binding invoiceCommandsBinding(Queue invoiceCommands,
                                   DirectExchange invoiceExchange) {
        return BindingBuilder.bind(invoiceCommands)
                .to(invoiceExchange)
                .with("invoice.create");
    }
}
```

Spring Boot with `spring-boot-starter-amqp` normally provides `RabbitAdmin` unless auto-declaration is disabled. This example defines a **durable queue**, **durable exchange**, and explicit binding.

If the queue is deleted, redeclaration brings the consumer back to life, yet **the new queue is empty**—previously deleted messages do not return. Protect publishes during unroutable windows with publisher returns/confirms and an outbox if lost commands are unacceptable.

### 7.1. Listener Container Configured to Wait for Recovery

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoiceListenerConfig {
    @Bean("invoiceListenerFactory")
    SimpleRabbitListenerContainerFactory invoiceListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMissingQueuesFatal(false);
        factory.setRecoveryInterval(10_000L);
        factory.setPrefetchCount(20);
        factory.setConcurrentConsumers(1);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return factory;
    }
}
```

**Why pick `missingQueuesFatal=false` here?** If an authorized process is recreating the queue, the container keeps waiting and retrying consumer registration without restarting the whole application. For business queues where **a missing queue is an unacceptable error**, choose `true` to fail fast and surface broken deployments.

`setPrefetchCount(20)` raises the number of unacked deliveries held by the consumer; on channel close, unacked deliveries can be redelivered if the queue still exists, requiring idempotency in the handler.

### 7.2. Listener Acknowledging After Business Commit

```java
import java.io.IOException;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

@Component
public class InvoiceCommandsListener {
    private final InvoiceService service;

    public InvoiceCommandsListener(InvoiceService service) {
        this.service = service;
    }

    @RabbitListener(id = "invoice-command-listener",
                    queues = "invoice.commands",
                    containerFactory = "invoiceListenerFactory")
    public void handle(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            if (eventId == null || eventId.isBlank()) {
                channel.basicReject(tag, false);
                return;
            }
            // Separate @Transactional service bean, idempotent by eventId.
            service.createInvoiceOnce(eventId, message.getBody());
            channel.basicAck(tag, false);  // Only after DB commit
        } catch (TransientDataAccessException ex) {
            channel.basicNack(tag, false, true); // Demo; needs backoff in production
        } catch (InvalidInvoiceCommandException ex) {
            channel.basicReject(tag, false);    // Goes to DLQ if DLX configured
        }
    }
}
```

`InvoiceService` and `InvalidInvoiceCommandException` are domain classes **implemented by the application**. `createInvoiceOnce` must persist business changes and the idempotency key in **the same database transaction** before returning. Never rely on `redelivered` to judge uniqueness.

This example demonstrates ACK ordering; production needs bounded **retries with backoff and dead-lettering**, plus handling for exceptions outside the listed branches. Repeated `basicNack(..., requeue=true)` can cause hot loops.

When the queue still exists and the consumer loses its connection right after DB commit and before the broker receives `basicAck`, the message may redeliver. Idempotency prevents issuing a duplicate invoice. **When the queue was deleted**, idempotency alone cannot restore unprocessed messages: you need an upstream outbox/source of truth for end-to-end guarantees.

## 8. Example B: Infrastructure Owns Topology, Application Only Waits

In multi-team shared-broker environments, **operators or IaC** often own exchanges, queues, and bindings. The application should not accidentally recreate a queue that an operator intentionally deleted, as doing so can mask migration failures or declare stale topology.

Corresponding design:

1. Define `invoice.commands`, `invoice.exchange`, and the binding in platform RabbitMQ definitions/IaC.
2. The application **does not declare** those three as `Queue`/`Exchange`/`Binding` beans for `RabbitAdmin` to auto-redeclare.
3. Configure the listener container **not to auto-declare topology**, while optionally continuing passive declaration retries if allowed.
4. Readiness/alerts report that the consumer is unsubscribed so the owner can diagnose and restore via IaC.

Example adjusting the section 7 factory when **no app-managed topology beans exist**:

```java
@Bean("externallyManagedInvoiceFactory")
SimpleRabbitListenerContainerFactory externallyManagedInvoiceFactory(
        ConnectionFactory connectionFactory) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setMissingQueuesFatal(false);
    factory.setRecoveryInterval(10_000L);
    factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    factory.setContainerCustomizer(container ->
            container.setAutoDeclare(false));
    return factory;
}
```

This is a separate `@Bean` method inside `@Configuration` using similar imports to section 7. It creates a **different** factory; to use it, point `@RabbitListener`'s `containerFactory` to `"externallyManagedInvoiceFactory"`. Setting `autoDeclare=false` on the container **does not disable an independent `RabbitAdmin`** declaring other topology beans in the same context: manage declare permissions and bean definitions explicitly.

**Never set `missingQueuesFatal=false` just to turn a health check green.** If consumers cannot process work, report degraded/not-ready status on that service even if its HTTP server or a RabbitMQ connection remains open.

### When Should You Fail Fast?

If a queue must exist upfront and nothing provisions it asynchronously, **`missingQueuesFatal=true`** makes deployments fail early and is often easier to operate. If you use indefinite retries, pair them with alerting and readiness reflecting real subscriptions. No single choice fits every service.

## 9. Observing Lifecycle via Spring Application Events

Spring AMQP emits events from listener containers. Useful events for this topic:

| Event | When Useful? | Do Not Over-Infer |
| --- | --- | --- |
| `MissingQueueEvent` | Container detected a configured queue does not exist | Does not tell who deleted it or how many messages were lost |
| `ListenerContainerConsumerFailedEvent` | Consumer hit an error; includes reason, throwable, fatal flag | Not every failure is queue deletion |
| `ConsumeOkEvent` | Broker confirmed a new subscription with queue and consumer tag | Does not prove business messages are being processed |
| `AsyncConsumerRestartedEvent` (SMLC) | Consumer restarted after an error | Does not mean lost messages were recovered |
| `ListenerContainerIdleEvent` | Listener received no messages within threshold | Insufficient to prove queue loss; queue may simply be empty |

Example logging/metrics event listener:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ConsumeOkEvent;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.amqp.rabbit.listener.MissingQueueEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceConsumerEvents {
    private static final Logger log =
            LoggerFactory.getLogger(InvoiceConsumerEvents.class);

    @EventListener
    public void onMissingQueue(MissingQueueEvent event) {
        log.error("RabbitMQ queue missing: {}", event.getQueue());
        // Increment metric rabbit_consumer_missing_queue_total
    }

    @EventListener
    public void onConsumerFailure(
            ListenerContainerConsumerFailedEvent event) {
        log.error("Rabbit consumer failed; fatal={}, reason={}",
                event.isFatal(), event.getReason(), event.getThrowable());
        // Record consumer failure; classify root cause.
    }

    @EventListener
    public void onSubscribe(ConsumeOkEvent event) {
        log.info("Rabbit consumer subscribed: queue={}, tag={}",
                event.getQueue(), event.getConsumerTag());
        // Subscription active; keep monitoring business progress.
    }
}
```

These events surface incident signals, yet they are **not a single source of truth for readiness**. A `ConsumeOkEvent` can be followed immediately by another cancellation, and an app may run multiple containers/instances. Reflect true live state by combining listener container state, broker state, and time-series metrics.

**Important warning:** never fire an email/chat notification on every recovery retry attempt; that can generate thousands of duplicate alerts. Aggregate metrics, set time thresholds, and alert per service/queue.

## 10. Publishers Can Lose Messages While a Queue Temporarily Disappears

Even when consumers recover cleanly, producers can publish between the moment a queue is deleted and when its binding is restored:

```text
Time T0: queue invoice.commands exists
Time T1: queue is deleted; binding to queue disappears
Time T2: RabbitTemplate publishes invoice.create
Time T3: broker receives publish but no destination queue exists
Time T4: queue/binding is re-declared

The message sent at T2 does NOT appear in the recreated queue at T4.
```

With `RabbitTemplate`, enable **publisher confirms/returns** and `mandatory=true` to detect unroutable messages in standard topology:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

```java
@Bean("invoicePublisher")
RabbitTemplate invoicePublisher(ConnectionFactory connectionFactory) {
    RabbitTemplate template = new RabbitTemplate(connectionFactory);
    template.setMandatory(true);
    return template;
}
```

The `@Bean` snippet goes inside a `@Configuration` class with imports for `RabbitTemplate`, `ConnectionFactory`, and `Bean`.

**Publisher confirm `ack=true` does not mean the message routed to a queue.** If an exchange accepts the publish while no matching binding exists, the broker sends `basic.return NO_ROUTE` (when `mandatory=true`) and still emits confirm ACK. If the exchange itself is missing, you hit a channel error instead of `NO_ROUTE`.

When commands must not be lost during temporary queue disappearance, use a **transactional outbox** or durable event source on the producer, marking completion only after a valid confirm and zero returns. If a publish outcome is unknown due to timeout or connection drop, retry with the same `eventId`; consumers must be **idempotent** to prevent double execution.

An **alternate exchange** can route otherwise unroutable messages elsewhere, so seeing no return does not guarantee delivery to the expected business queue. Verify actual bindings and topology.

## 11. Runbook for Investigating a Disappeared Queue

Instead of immediately restarting the app, diagnose in order:

1. **Confirm what is missing:** which queue name, vhost, listener container, instance, and consumer tag? Compare `MissingQueueEvent`/`ConsumerFailedEvent` timestamps with broker logs.
2. **Check broker state:** was the queue actually deleted or merely unavailable? Inspect queue type (classic/quorum), replica/quorum status, nodes, connections/channels, permissions, and `404`/`403`/`406` errors.
3. **Identify topology ownership:** app `RabbitAdmin`, platform/IaC, or another service? Before recreating anything, check whether an intentional migration or deletion happened.
4. **Check exchanges and bindings:** a recreated queue without its binding still drops producer traffic. Verify routing keys, vhosts, and permissions.
5. **Restore via approved process:** if the queue should exist, recreate it with exact type/durable/arguments/policies, exchange, and binding. If it only lost quorum, repair quorum rather than creating a conflicting queue.
6. **Verify consumer subscription:** confirm `basic.consume-ok`/`ConsumeOkEvent`, broker consumer count, listener container state, and an end-to-end test message.
7. **Reconcile messages:** audit the outbox, unconfirmed publishes, event IDs, DLQs, and database results. Messages lost with a deleted queue must undergo **controlled replay** from durable upstream storage if available.
8. **Close incident on business verification:** confirm new and backlogged work is processing, no duplicate side effects occurred, and alerts cleared.

Suggested inspection commands on a test RabbitMQ or environment with read permissions:

```bash
# List queues with consumer counts and backlogs in vhost "/".
rabbitmqctl list_queues -p / name type durable consumers messages_ready messages_unacknowledged

# List registered consumers.
rabbitmqctl list_consumers -p /

# Inspect exchanges/bindings in RabbitMQ Management UI:
# Exchanges -> invoice.exchange; Queues -> invoice.commands.
```

**Never delete a queue in production to test recovery.** In an isolated test environment with synthetic data, you can simulate deleting a queue and restoring topology; deleting a queue permanently drops that queue's data.

## 12. Hands-On: Observing Broker Cancel, Missing Queue, and Self-Recovery

Set up a development RabbitMQ instance, a Spring Boot app with `spring-boot-starter-amqp`, the topology and listener from section 7, and the publisher with confirms/returns from section 10. Include `eventId` in messages to check deduplication.

### Scenario A — Broker Deletes Queue While Consumer Is Running

1. Send a few test messages and verify `@RabbitListener` processes them cleanly.
2. In your **test environment**, delete `invoice.commands` via Management UI or admin tools without deleting `invoice.exchange`.
3. Observe the broker emitting `basic.cancel` (since the client supports consumer cancellation notifications). The Spring listener reports failure/missing queue and starts recovery depending on config.
4. While the queue is missing, publish a command with `mandatory=true`; check return/confirm callbacks. **Do not expect that command to appear in the queue once recreated**.
5. Let `RabbitAdmin` re-declare—or recreate the queue and binding via IaC—depending on your test's **ownership model**.
6. Verify `ConsumeOkEvent`, active consumers on the queue, and end-to-end processing of a new command.

**Expected output:** listeners recover subscriptions once valid topology returns, yet messages inside the old deleted queue do not come back. Replay from an outbox or auditable source using stable event IDs if tasks must be recovered.

### Scenario B — Queue Does Not Exist at Startup

1. Disable auto-declaration or use the externally managed topology model in a test environment.
2. Ensure `invoice.commands` has not been created yet.
3. With `missingQueuesFatal=true`, observe fail-fast behavior after retries when no queue is available.
4. With `missingQueuesFatal=false`, observe the container continuing retries while the app reports not-ready for command consumption.
5. Create the queue, exchange, and binding properly; wait for the listener to subscribe and process a new test message.

**Expected output:** the two flags change **startup/recovery strategy** without altering the rule that deleted messages cannot be recovered by reconnecting alone.

### Scenario C — Two Queues, Only One Disappears

If one listener container listens to `queue-A` and `queue-B`, delete only `queue-B` in a test environment. Spring AMQP can keep serving the surviving queue while trying to recover the missing one. Observe per-queue consumer counts and `retryDeclarationInterval`.

**Expected output:** distinguish **partially degraded service** from **complete worker halt**. Do not check only total application consumer count.

### Scenario D — Broker/Connection Restart While Durable Queue Remains Intact

1. Use durable queues and persistent messages in a test environment on a broker supporting clean restarts.
2. Cut the connection and observe reconnection plus consumer subscription restoration.
3. Verify unacked deliveries are redelivered after the old channel closes; `eventId` blocks duplicate side effects.
4. Compare with the **deleted queue** scenario to contrast the two data-recovery outcomes.

**Expected output:** connections and consumers recover while the queue survives; messages that committed to the DB before ACK loss redeliver. By contrast, actual queue deletion loses the queue's existing messages.

## 13. Monitoring and Alerting: "Connected" Is Not Enough

| Category | Signal | Why It Matters |
| --- | --- | --- |
| Broker topology | Queue exists on right vhost, type, durability, and bindings | Detects deletions or bad deployments |
| Subscription | Per-queue consumer count, `ConsumeOkEvent`, consumer failed/missing queue | Proves listeners are actually subscribed |
| Connection/channel | Reconnect counts, channel close codes `404`/`403`/`406`, heartbeats | Separates network outages from topology errors |
| Publisher | Returned `NO_ROUTE`, confirm NACK/unknown, outbox pending | Prevents losing commands while queues are missing |
| Delivery | `messages_ready`, `messages_unacknowledged`, redelivery rate, DLQ depth | Tracks backlog and duplicates post-recovery |
| Business | Event IDs lacking results past SLA, blocked duplicates, missing invoices | Measures end-to-end success |

Internal metrics can follow organizational naming conventions such as `rabbit_consumer_missing_queue_total`, `rabbit_consumer_restarts_total`, `rabbit_consumer_subscribed`, and `outbox_oldest_pending_seconds`. These are **illustrative application-defined metric names**, not built-in RabbitMQ defaults.

Urgent alert condition: a critical queue's consumer count stays at 0 past threshold while producers keep publishing or outbox pending grows. Conversely, a positive consumer count does not prove business completion: listeners could be stuck on slow transactions or retrying the same poison message.

Use **workload-aware readiness**: a queue-processing service is ready only when required subscriptions are active and its data pipeline is healthy per system criteria. Keep this distinct from liveness (process alive). Checking only whether a RabbitMQ connection is open misses broker-initiated cancellations.

## 14. Common Operational Mistakes

| Mistake | Consequence | Proper Practice |
| --- | --- | --- |
| "The connection is open, so consumers are fine." | Broker may already have cancelled the subscription | Track consumer/queue lifecycle events and broker counts |
| "Reconnecting is enough to bring back a deleted queue." | Deleted queues do not return without declaration | Clarify ownership; restore topology with proper rights |
| "If a durable queue is deleted, messages survive." | Messages inside a deleted queue are lost | Outbox/source of truth, reconciliation, and replay |
| "`missingQueuesFatal=false` auto-creates queues." | Listener retries endlessly while queue never appears | Distinguish recovery policy from `RabbitAdmin` |
| "Always let `RabbitAdmin` recreate every queue." | Can mask intentional migrations or deletions | Establish clear ownership; auto-declare only when permitted |
| "Recreating a queue with the same name restores old messages." | New queue is empty | Replay from durable upstream sources if available |
| "`basic.cancel` always requeues unacked messages immediately." | In-flight deliveries are not requeued by cancel alone | Watch channel lifecycle; ack/reject/close cleanly |
| "Very fast retries yield better recovery." | High logs/CPU; extra load on struggling broker | Backoff, alerts, and bounds at each layer |
| "Publisher confirm ACK proves a consumer exists." | Exchange can accept publishes even with no route | Use `mandatory` returns and topology checks |
| "`RabbitAdmin` can change queue type on an existing queue." | Triggers `406 PRECONDITION_FAILED` mismatch | Run planned migrations; never re-declare conflicting args |

## 15. Principles to Remember

1. **Broker consumer cancellation is a subscription event**; it does not require losing the connection. Detect via consumer lifecycle and queue state, not TCP pings alone.
2. **A disappeared queue is a topology or queue-lifecycle incident.** Determine whether it was genuinely deleted, temporarily unavailable, or blocked by permissions/config before acting.
3. **Listener recovery and data recovery are separate.** Re-registering consumers and re-declaring queues only restores **future** message intake.
4. **Define topology ownership explicitly.** App-owned queues can use `RabbitAdmin`; infra-owned queues use IaC/operator workflows with waiting containers where appropriate.
5. **Use `missingQueuesFatal` intentionally.** Fail fast on mandatory configs; retry with alerts/readiness when delayed queue creation is expected.
6. **Prevent lost commands during missing-queue windows with publisher confirms/returns and an outbox.** Missing bindings can silently drop routed commands even when the broker confirms ACK.
7. **Prevent duplicate side effects with idempotent consumers.** After connection/channel recovery, deliveries that committed before ACK reached the broker may be redelivered.

## 16. Self-Check Questions

1. Why can RabbitMQ cancel a consumer while the application's TCP connection remains open?
2. How does a broker-initiated `basic.cancel` differ from an app-initiated `basic.cancel` and `basic.cancel-ok`?
3. When an operator deletes a durable queue, does recreating a queue with the same name restore old messages? Why or why not?
4. If a consumer is cancelled while its channel stays open, can you assume all unacked deliveries are immediately requeued?
5. Does `missingQueuesFatal=false` automatically re-declare missing queues? Which components and permissions are required to re-declare?
6. Why should IaC-managed topologies be careful with `RabbitAdmin` auto-redeclaration?
7. A producer publishes while a queue and its binding are missing. Why isn't publisher confirm `ack=true` enough to ensure the command reached the queue?
8. What do `MissingQueueEvent` and `ConsumeOkEvent` indicate? Why don't they prove business processing completed?
9. After the broker reconnects and redelivers a message that committed to the database before the consumer crashed, how do you prevent creating a second invoice?
10. How do you distinguish a genuinely deleted queue from a quorum queue temporarily lacking quorum?

## References

- [RabbitMQ — Consumer Cancel Notification](https://www.rabbitmq.com/docs/consumer-cancel): broker-initiated `basic.cancel` and the `consumer_cancel_notify` capability.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): subscription lifecycle, `basic.consume`, consumer cancel, in-flight deliveries, and recovery.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue durability, auto-delete, exclusive queues, queue expiration.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failures, message redelivery, and consumer recovery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack/nack, publisher confirms, redelivery.
- [Spring AMQP — Listener Container Queues](https://docs.spring.io/spring-amqp/reference/amqp/listener-queues.html): missing queues, consumer cancellation, dynamic queue lists.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `missingQueuesFatal`, `autoDeclare`, retries, and recovery for SMLC/DMLC.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, auto-declaration, queues/exchanges/bindings, and manual declarations.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `MissingQueueEvent`, `ListenerContainerConsumerFailedEvent`, `ConsumeOkEvent`.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener container and connection recovery.

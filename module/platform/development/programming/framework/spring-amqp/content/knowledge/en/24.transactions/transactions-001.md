# channelTransacted and Local AMQP Transactions

When integrating RabbitMQ with **Spring AMQP**, an application may need to send multiple related messages or acknowledge (ACK) an incoming message only after processing completes. The `channelTransacted` property on `RabbitTemplate` and the listener container allows Spring to use an **AMQP transactional channel**, executing `tx.commit` or `tx.rollback` when work finishes.

However, **local AMQP transactions are not equivalent to ACID database transactions**. They operate on a single AMQP channel, do not automatically cover SQL tables, other channels, or tasks running on different threads, and RabbitMQ does not guarantee absolute atomicity even if a broker failure occurs during `tx.commit`. Understanding this exact scope helps prevent message loss, mistaken ACKs, and duplicate business processing when building reliable asynchronous systems.

This lesson belongs to the **Transactions** chapter of the **SPRING_AMQP** module: combining `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK mechanisms, retries, dead-lettering, and ways to observe behavior during both success and failure.

## 1. What Is a Local AMQP Transaction?

### 1.1. One Transaction Bound to One Channel

AMQP 0-9-1 provides the `tx` command class:

| Command | Meaning |
|---|---|
| `tx.select` | Places the **current channel** into transactional mode. The broker replies with `tx.select-ok`. |
| `basic.publish` | Publishes a message on that channel; its effect belongs to the transaction until commit. |
| `basic.ack`, `basic.reject` | Acknowledges or rejects a delivery; RabbitMQ allows handling these operations within a transaction. |
| `tx.commit` | Requests the broker to commit the operations of the current transaction; the broker returns `tx.commit-ok`. |
| `tx.rollback` | Discards uncommitted operations belonging to the current transaction; the broker returns `tx.rollback-ok`. |

Diagram of a send cycle:

```text
Application                    RabbitMQ
    |                             |
    | ------- tx.select --------> |
    | <----- tx.select-ok ------- |
    |                             |
    | ------ basic.publish -----> |  not yet considered committed
    | ------ basic.publish -----> |
    |                             |
    | ------- tx.commit --------> |
    | <------ tx.commit-ok ------ |
    |                             |
    |       new transaction       |
```

Once a channel enters tx mode, it remains in that mode after `tx.commit`; subsequent operations belong to the next transaction. Similarly, `tx.rollback` ends the active transaction and the channel remains in transactional mode.

**Important scope:** a transaction is created per **channel**, not per connection, exchange, queue, or entire application. Two channels on the same connection do not implicitly share a transaction.

### 1.2. What Does a Transaction Include and Exclude?

| Operation | Part of AMQP transaction? | Notes |
|---|---|---|
| Publishing a message via `basic.publish` | Yes | Commit/rollback applies within the channel scope. |
| ACKing a delivery via `basic.ack` | Yes | The ACK part is committed/rolled back; the fact that the broker already sent the delivery is separate. |
| Rejecting a delivery via `basic.reject` | Yes in modern RabbitMQ | Requeue/DLX still depends on the reject flag and broker configuration. |
| Receiving a delivery or `basic.get` | **No** | Rollback does not automatically "undo receiving." |
| Creating/deleting exchanges, queues, bindings | **No** | Topology declarations must be managed independently. |
| Writing SQL, calling HTTP, writing to the filesystem | **No** | These are resources outside the RabbitMQ channel. |
| Publishing from another channel | **No** | Each channel has its own transaction. |

Pay special attention to receiving messages: a pure AMQP `tx.rollback` **does not automatically requeue a delivery just received**. When a Spring AMQP listener fails, the framework combines rollback with a separate **reject/requeue** operation based on the container configuration. Therefore, redelivery cannot be explained merely by saying "on rollback, the message goes back to the queue automatically."

### 1.3. Practical Guarantees of RabbitMQ

RabbitMQ treats AMQP transactions more like a mechanism for batching publishes/acks than an ACID database transaction. According to broker semantics:

- `tx.commit-ok` for a publish indicates that the broker has accepted responsibility and the effects of the transaction have become observable.
- When the broker encounters an error during commit, RabbitMQ **does not guarantee atomicity** in an "all or nothing" sense, even when publishing to a single queue; when multiple queues are affected, the risk of partial effects being recorded is even more significant.
- An ACK inside a committed transaction still does not prove that business logic in the target consumer has executed, and subsequent broker failures can still lead to redelivery.
- Routing errors, missing exchanges, and topology changes follow independent rules; a transaction does not guarantee that a message will always reach the desired queue.

Therefore, **rollback when the application throws an exception** should be understood as the *expected outcome under normal broker operating conditions*, not extrapolated into an absolute guarantee during connection loss, broker crashes, or multi-resource participation.

## 2. channelTransacted in Spring AMQP

Spring supports AMQP transactions on two commonly used components:

- **`RabbitTemplate`:** `setChannelTransacted(true)` instructs send/receive operations through the template to use a transactional channel. If no Spring transaction is active, individual template operations typically complete on their own with a commit or rollback.
- **Listener container:** `setChannelTransacted(true)` causes the container to use a transactional channel during consumption, ACK/reject, and listener execution completion.

By default, `channelTransacted` is **`false`**. Setting this property is a component initialization configuration decision; having `@Transactional` on a service method **does not automatically enable** AMQP transactions if `channelTransacted=false`.

### 2.1. Comparison Table

| Component | `channelTransacted=false` | `channelTransacted=true` |
|---|---|---|
| `RabbitTemplate` publish | Publishes without using an AMQP tx | Publish is inside an AMQP tx; committed/rolled back when the transaction ends |
| `RabbitTemplate` with consecutive calls | Calls are not grouped into a single AMQP tx | **Only grouped** when sharing a transactional context/channel; calls are not implicitly merged |
| Listener succeeds | Container ACKs per ack mode, without `tx.commit` | Container performs ACK and commit according to the transaction lifecycle |
| Listener throws an exception | Container rejects/requeues per error policy | Container rolls back and handles reject/requeue per error policy |
| Spring DB transaction | Independent of AMQP operations | Can synchronize AMQP commit/rollback with the outer transaction, but **is not XA** |

**An easily overlooked detail:** `channelTransacted=true` on `RabbitTemplate` is a necessary condition for an AMQP transaction, but **not sufficient** for two `convertAndSend(...)` calls on two lines to automatically share the same transaction. To explicitly group multiple operations, they must be placed inside an appropriate transaction, such as `RabbitTransactionManager`.

## 3. Hands-On with RabbitTemplate: Local Publish Transactions

Let us build an example that publishes two events about an order. Both route to the same queue for easy observation. These sections use Spring Boot, Spring AMQP, and Java; the example assumes RabbitMQ is running and the application has permission to declare topology.

### 3.1. Declaring the Exchange, Queue, Bindings, and Template

```java
@Configuration
public class OrderPublishTxConfiguration {

    @Bean
    Declarables orderEventTopology() {
        DirectExchange exchange = new DirectExchange("orders.events");
        Queue queue = QueueBuilder.durable("orders.events.queue").build();

        return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue)
                        .to(exchange).with("orders.created"),
                BindingBuilder.bind(queue)
                        .to(exchange).with("orders.audited")
        );
    }

    @Bean("txRabbitTemplate")
    RabbitTemplate txRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }

    @Bean("rabbitTransactionManager")
    RabbitTransactionManager rabbitTransactionManager(
            ConnectionFactory connectionFactory) {
        return new RabbitTransactionManager(connectionFactory);
    }
}
```

Typical imports:

```java
import org.springframework.amqp.core.*;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
```

Here `orders.events` is a direct exchange, and `orders.events.queue` is a durable queue with two bindings. In production deployments, beans declaring topology and transactions should be placed in clearly managed configuration. **Declaring exchanges/queues/bindings is not part of an AMQP transaction** and is not automatically rolled back alongside a publish command.

`RabbitTransactionManager` uses a RabbitMQ `ConnectionFactory`; the template and the manager must reference the same factory so the template obtains the exact Rabbit channel bound to the transaction.

### 3.2. Grouping Two Publishes into the Same Transaction

```java
@Service
public class OrderEventPublisher {

    private final RabbitTemplate txRabbitTemplate;

    public OrderEventPublisher(
            @Qualifier("txRabbitTemplate") RabbitTemplate txRabbitTemplate) {
        this.txRabbitTemplate = txRabbitTemplate;
    }

    @Transactional(transactionManager = "rabbitTransactionManager")
    public void publishPair(String orderId, boolean failAfterFirstPublish) {
        txRabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                "CREATED:" + orderId);

        if (failAfterFirstPublish) {
            throw new IllegalStateException("Error before the second event");
        }

        txRabbitTemplate.convertAndSend(
                "orders.events",
                "orders.audited",
                "AUDITED:" + orderId);
    }
}
```

Key imports:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
```

`@Transactional(transactionManager = "rabbitTransactionManager")` instructs Spring to open a transaction using **RabbitTransactionManager**, so the two send calls through `txRabbitTemplate` participate in the same AMQP channel/transaction bound to the current thread.

Under normal operating conditions:

- `publishPair("A001", false)`: both publishes are committed when the method completes; the target queue receives two events.
- `publishPair("A002", true)`: the first command was sent into the transaction, but the method throws an exception; the transaction is rolled back; `CREATED:A002` is not expected to appear in the queue.
- An exception occurring **after commit has completed** cannot go back and cancel that transaction.

**Invocation note:** `@Transactional` relies on Spring's proxy mechanism. Call `publishPair` from another bean through the Spring bean proxy; calling `this.publishPair(...)` from within the same class typically bypasses the transaction advice, causing the template calls to become separate local transactions.

### 3.3. Do Two Independent convertAndSend Calls Share a Transaction?

Consider code **not** enclosed in `@Transactional`:

```java
public void publishWithoutOuterTransaction(String orderId) {
    txRabbitTemplate.convertAndSend(
            "orders.events", "orders.created", "CREATED:" + orderId);

    // If an error is thrown here, the publish above may have already committed.
    validate(orderId);

    txRabbitTemplate.convertAndSend(
            "orders.events", "orders.audited", "AUDITED:" + orderId);
}
```

Each `RabbitTemplate` operation may open and commit its own local AMQP transaction. If `validate` throws an exception, the first event **may already have been sent successfully**. Therefore, `setChannelTransacted(true)` is no substitute for an intentional transaction boundary on the service method.

Another way to control scope is `TransactionTemplate` with `RabbitTransactionManager`, which fits when programmatic control is needed instead of annotations. In either approach, however, a local transaction still covers only RabbitMQ resources, not the DB.

## 4. channelTransacted in @RabbitListener

### 4.1. Lifecycle of a Delivery

A listener container typically sets the acknowledgment mode to `AUTO`: the framework ACKs if the listener succeeds, or rejects/NACKs if the listener fails. With `channelTransacted=true`, ACK/reject is handled together with the AMQP transaction lifecycle according to the container's mechanism.

```text
RabbitMQ                       Spring listener container
    |                                      |
    | -------- delivery M --------------> |
    |                                      v
    |                               invoke @RabbitListener
    |                                    /       \
    |                              success      exception
    |                                  |             |
    |                              ACK + commit   rollback
    |                                                |
    |                                           reject/requeue
    |                                                |
    |                                     per defaultRequeueRejected
    |                                         and exception type
```

The diagram is a logical description: the order of ACK, rollback, and reject commands is managed by the Spring container. **AMQP rollback alone does not automatically return a received delivery to the queue**; Spring must explicitly resolve the failed delivery via a reject/requeue operation or when the channel closes.

### 4.2. Source Queue and Dead-Letter Example

```java
@Configuration
@EnableRabbit
public class OrderConsumeTxConfiguration {

    @Bean
    Declarables orderWorkTopology() {
        DirectExchange input = new DirectExchange("orders.input");
        DirectExchange dlx = new DirectExchange("orders.dlx");

        Queue work = QueueBuilder.durable("orders.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();
        Queue dead = QueueBuilder.durable("orders.dead").build();

        return new Declarables(
                input, dlx, work, dead,
                BindingBuilder.bind(work)
                        .to(input).with("orders.process"),
                BindingBuilder.bind(dead)
                        .to(dlx).with("orders.failed")
        );
    }

    @Bean("txListenerFactory")
    SimpleRabbitListenerContainerFactory txListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setChannelTransacted(true);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);

        return factory;
    }
}
```

Typical imports:

```java
import org.springframework.amqp.core.*;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
```

The `setDefaultRequeueRejected(false)` directive is an **intentional choice for the lab**, causing unprocessable messages to go to the DLX if the topology is valid. The default value is typically `true`; leaving it as-is can cause a redelivery loop if there is no retry/backoff. Production systems need to classify business errors versus infrastructure errors and design bounded retries.

### 4.3. Listener with Local AMQP Transactions

```java
@Component
public class OrderWorkListener {

    @RabbitListener(
            queues = "orders.work",
            containerFactory = "txListenerFactory")
    public void process(String orderId) {
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is blank");
        }

        if ("FAIL".equals(orderId)) {
            throw new IllegalStateException("Simulated processing error");
        }

        // Replace with actual order processing logic.
        System.out.println("Processed order " + orderId);
    }
}
```

Key imports:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
```

Send a message to `orders.input` with routing key `orders.process`:

| Message | Listener | Container Transaction | Expected Outcome |
|---|---|---|---|
| `"A001"` | Completes normally | ACK and commit | Delivery leaves `orders.work` |
| `"FAIL"` | Throws exception | Rollback, processes reject with `requeue=false` | Broker dead-letters to `orders.dead` if DLX is working |
| `""` | Throws input validation error | Rollback, reject | Invalid message may appear in DLQ |
| Valid message, but broker loses connection at commit | Application logic already ran | Commit outcome may be uncertain | Redelivery may occur; idempotency is required |

Be careful to distinguish that `println`, database writes, or HTTP calls **are not rolled back** just because the Rabbit transaction rolls back. The example only illustrates message lifecycle and does not yet implement a retry policy for real workloads.

### 4.4. Requeue and Controlling Exceptions

Spring AMQP relies on container policy and exception type to decide reject/requeue after a failure:

- `defaultRequeueRejected=true`: typically requests requeue when the listener fails; with recurring errors, this can congest the system.
- `defaultRequeueRejected=false`: typically rejects without requeue; the message can enter the DLQ when the source queue has a suitable DLX.
- `AmqpRejectAndDontRequeueException`: requests no requeue in cases handled by the container, useful for invalid payload errors.
- `ImmediateRequeueAmqpException`: requests immediate requeue regardless of default configuration in the normal processing path.

Transactions do not replace retries. When delay/backoff is needed, use a retry interceptor, TTL/DLX retry queues, or application-orchestrated retry mechanisms, along with retry limits and observability.

Do not manually call `channel.basicAck(...)` in a listener using `AUTO` without changing the acknowledgment design, because the container will also ACK/commit the delivery. Duplicate ACKs can cause the channel to close with a protocol error.

## 5. How Does RabbitTransactionManager Differ from Database @Transactional?

Spring manages transactions through `PlatformTransactionManager`, but **which manager is used** determines which resources actually participate.

| Configuration | Managed Resource | What Is Not Guaranteed |
|---|---|---|
| `RabbitTransactionManager` + `@Transactional("rabbitTransactionManager")` | RabbitMQ channel used by Spring AMQP on the same factory/thread | Does not automatically manage JDBC or HTTP |
| `DataSourceTransactionManager` + `@Transactional("dataSourceTransactionManager")` | JDBC connection | Does not automatically create an AMQP transaction if `channelTransacted=false` |
| DB transaction manager + `channelTransacted=true` | Can synchronize AMQP commit/rollback with the outer transaction | **Not an atomic commit/XA** between DB and RabbitMQ |
| No outer manager, `RabbitTemplate.channelTransacted=true` | Local AMQP transaction for the template operation | Does not automatically group across multiple methods or threads |
| Listener container `channelTransacted=true` | Consuming channel's transaction | Does not cover side effects of business code outside the broker |

### 5.1. Why Shouldn't This Be Called a "Shared Transaction" by Default?

Consider a method that both updates a DB and publishes:

```java
@Transactional(transactionManager = "dataSourceTransactionManager")
public void approveOrder(String orderId) {
    orderRepository.markApproved(orderId);
    txRabbitTemplate.convertAndSend(
            "orders.events", "orders.created", "CREATED:" + orderId);
}
```

Assuming `txRabbitTemplate` has `channelTransacted=true` enabled, Spring can synchronize the AMQP transaction with the **current thread's** DB transaction. A business error before commit can cause both branches to roll back. However, there is still a **gap between the commit steps**:

1. The DB commit succeeds.
2. Spring proceeds to complete the AMQP transaction.
3. The broker or connection fails before the AMQP commit is confirmed.
4. The DB has changed, yet the event may not have appeared or the publish status is uncertain.

This pattern is described as **Best Efforts One Phase Commit**: it attempts to synchronize transactions, but there is no XA coordinator guaranteeing both commit or both roll back in every scenario. If high business safety is needed, consider the **transactional outbox**: write the business record and the outbox record in **a single DB transaction**, then let a separate worker publish with confirms/returns and retries; consumers must still be idempotent.

Another case when coordinating a listener with a DB requires special attention: when configuring a `PlatformTransactionManager` on the listener container, the framework opens an outer transaction for processing the delivery. If the DB rolls back, the AMQP transaction is also rolled back; however, the risk of failure during the final commit phase still exists.

### 5.2. Distinguishing Sync Transactions from Spawning New Threads

Spring transactions are typically bound to the current thread. The following code **does not** automatically carry the Rabbit transaction to a new thread:

```java
@Transactional(transactionManager = "rabbitTransactionManager")
public void publishAsync(String orderId) {
    CompletableFuture.runAsync(() ->
        txRabbitTemplate.convertAndSend(
            "orders.events", "orders.created", orderId));
}
```

`CompletableFuture.runAsync` may execute after the calling thread's transaction has committed; send operations from another thread will not implicitly participate in the same transaction. If atomic intent is needed between background tasks and business logic, design a separate boundary or an outbox; avoid assuming transaction context is automatically propagated to an executor.

## 6. Commonly Confused Choices

### 6.1. AMQP Transactions vs. Publisher Confirms

| Criterion | `channelTransacted=true` | Publisher confirms |
|---|---|---|
| Purpose | Coordinates commit/rollback of AMQP operations on a channel | Receives broker acknowledgment that a publish was processed |
| Mechanism | `tx.select`, `tx.commit`, `tx.rollback` | `confirm.select` and publish ACKs/NACKs |
| Throughput | Typically lower; commit must wait for a round-trip | Typically suitable for high-throughput publish flows |
| Multi-operation control | Can group inside one transaction context | Each publish has a confirm outcome; the application manages state |
| Can both be used simultaneously on the same channel? | **No** | **No** |

RabbitMQ does not allow a single channel to be in both transactional mode and confirms mode at the same time. Do not enable every confirmation mechanism and assume they all work together on one channel. When using publisher confirms, applications typically combine persistent messages, durable queues, `mandatory` + returns for unroutable cases, retries, and idempotency.

**Transactions do not confirm that the business consumer has processed the message**. Both `tx.commit-ok` and publisher confirms reflect broker-side processing, not the outcome of business logic on the receiving side.

### 6.2. Transactions vs. Durable Messages/Queues

`channelTransacted` handles commit/rollback boundaries, whereas **durable queues**, **persistent messages**, and queue storage mechanisms determine durability aspects across broker restarts. Creating a durable queue does not make every message persistent. Transactions do not replace durability configuration either.

If you publish to an exchange with no binding to any queue, the transaction can commit while the message still **does not reach any target queue**; you must combine routing checks, `mandatory`, and publisher returns on appropriate publish paths.

### 6.3. Does Rollback Always Send a Message to the DLQ?

No. There are three separate decisions:

1. Does the channel transaction commit or roll back?
2. After a listener error, does the Spring container reject with `requeue=true` or `false`?
3. If rejected without requeue, does the source queue have a valid DLX and target binding?

If the source queue has no DLX configured, a message rejected without requeue may **be discarded**. If requeued, the message may be processed repeatedly. If the broker encounters an error at commit, redelivery or uncertain outcomes may occur even after Java code has finished.

### 6.4. Catching an Exception and Not Rethrowing It

```java
@RabbitListener(queues = "orders.work", containerFactory = "txListenerFactory")
public void unsafeListener(String orderId) {
    try {
        processBusiness(orderId);
    } catch (Exception ex) {
        log.error("Cannot process {}", orderId, ex);
        // Not rethrown!
    }
}
```

If the method returns normally, the container may treat the delivery as successful and ACK/commit. The transaction **does not automatically know** that business logic failed if the exception is swallowed. To let the message retry or go to the DLQ, rethrow the exception by design or perform intentional error handling and ensure completion.

### 6.5. Performance Overhead

Transactions require round-trips with the broker to complete commit/rollback; throughput is lower than publisher confirms when sending many messages. Creating very large transactions or performing slow I/O inside them holds channels/resources longer. Measure publish latency, commit rate, `messages_unacknowledged`, broker CPU/memory, and redeliveries before adopting them broadly.

## 7. Choosing a Solution by Requirement

| Requirement | Solution to Consider | Reason |
|---|---|---|
| Send several synchronous AMQP operations needing a logical commit boundary | `RabbitTransactionManager` and `RabbitTemplate.channelTransacted=true` | Easy to express transaction boundaries, within broker semantics limits |
| ACK a message after a listener runs successfully | Listener with `AcknowledgeMode.AUTO`, consider `channelTransacted=true` | Container controls acknowledgment and transaction completion |
| High-throughput publisher needing to know the broker received the message | Publisher confirms + returns | More efficient than frequent AMQP transactions |
| Route failed messages to a DLQ | Appropriate NACK/reject + DLX | Transactions do not decide error routing |
| Update DB and guarantee events are emitted after commit | Transactional outbox + publisher confirms, retry | Handles the gap between DB and RabbitMQ |
| Call HTTP alongside sending to RabbitMQ | Idempotency, compensation, or workflow/saga | AMQP transactions do not roll back HTTP calls |
| Handle duplicate messages from redelivery | Business ID + deduplication/idempotency | Commit/ACK outcome may be uncertain after connection failure |

There is no need to enable transactions everywhere. Clarify whether the true requirement is **channel-level rollback**, **publish confirmation**, or **cross-resource business consistency**.

## 8. Hands-On Lab: Observing Commit, Rollback, and Requeue

Prepare RabbitMQ with the exchanges/queues/bindings from sections 3–4. On the RabbitMQ Management UI, monitor `Ready`, `Unacked`, and message counts in the DLQ. Use a distinct message ID or order ID for each run.

### 8.1. Experiment 1: Grouping Two Publishes

1. Call `publishPair("TX-OK", false)` from another Spring bean. Verify that the `orders.events.queue` queue receives two events.
2. Call `publishPair("TX-FAIL", true)`. The expected outcome is that the method throws `IllegalStateException`; when the broker operates normally, no `CREATED:TX-FAIL` event is committed.
3. Remove `@Transactional(transactionManager = "rabbitTransactionManager")` or invoke the method internally bypassing the proxy; repeat `TX-FAIL` and compare. When template calls are independent, the first event may have already committed before the error occurred.
4. Record the message count in the queue and the caller's stack trace. Do not assume rollback happened merely because the Java method threw an exception.

### 8.2. Experiment 2: Failing Listener and Dead-Lettering

1. Publish `"A001"` to `orders.input` with routing key `orders.process`. Observe the message being processed and ACKed/committed.
2. Publish `"FAIL"`; the listener throws an exception. With `defaultRequeueRejected=false`, the broker can move the message to `orders.dead` because the source queue has a DLX.
3. Try setting `defaultRequeueRejected=true` in a test environment and replay `"FAIL"`. Observe that the message can be redelivered repeatedly; stop the experiment early to avoid a tight loop.
4. Use a message with a fixed `messageId` to simulate duplicate processing: an idempotent handler must skip an ID that has already been completed.

### 8.3. Experiment 3: Difference from a DB

In a test environment, run a method that saves an order to the DB and then sends to RabbitMQ in a synchronized transaction. Check the two normal branches: throwing before commit and not throwing. Then simulate the broker becoming unavailable during the completion phase to understand the consistency gap. This is why an outbox should be implemented for business flows that cannot afford to lose events.

**Signals to record:** the chosen transaction manager, the listener/container factory in use, whether the bean was called through a proxy, ACK/NACK, redelivered message count, DLX path, publish confirm/return if applicable, and business ID.

## 9. Self-Check Questions

1. When `channelTransacted=true` is enabled on `RabbitTemplate`, do two consecutive `convertAndSend` calls automatically belong to the same transaction?
2. Does a pure AMQP `tx.rollback` automatically requeue a message already delivered by the broker to a consumer?
3. Does an AMQP transaction cover creating an exchange/queue or updating a SQL table?
4. Why doesn't `@Transactional(transactionManager = "rabbitTransactionManager")` guarantee rollback of JDBC changes?
5. If the DB has committed but RabbitMQ commit fails, does Spring's transaction synchronization model guarantee all-or-nothing?
6. Can publisher confirms and `tx.select` be enabled on the same AMQP channel?
7. Why can a message still be redelivered even though the listener code previously ran successfully?

**Suggested answers:** (1) No; a shared transaction context is required, (2) No, Spring handles reject/requeue separately, (3) No, (4) The manager only manages RabbitMQ resources, (5) No, that is Best Efforts One Phase Commit, (6) No, (7) The ACK/commit may not have been recorded by the broker or the broker encountered a failure causing the message to be redelivered.

## 10. Summary

`channelTransacted=true` causes `RabbitTemplate` and the listener container to use a transactional AMQP channel. It allows **committing/rolling back publish and ACK/reject operations on a channel**, especially when combined with `RabbitTransactionManager` to define the transaction boundary of a group of operations. In a listener, Spring must pair rollback with a reject/requeue mechanism; **AMQP rollback does not automatically return received deliveries to the queue**.

The most important limitation is scope: **a RabbitMQ channel is different from a system-wide business transaction**. AMQP transactions do not cover DBs or HTTP, do not share a channel with confirms, and RabbitMQ does not provide absolute ACID atomicity when a commit failure occurs. Use publisher confirms for high throughput, an outbox for consistency with the database, DLX/retries for error handling, and business IDs/idempotency to withstand redelivery.

### References

- [Spring AMQP Reference — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, Spring transaction synchronization, `RabbitTransactionManager`, and rollback of received messages.
- [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): `tx` scope, atomicity, and limitations during broker commit.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between consumer acknowledgments, publisher confirms, and transactional channels.

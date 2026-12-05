# Publishing Multiple Messages in the Same Channel Scope with Spring AMQP

When you need to emit dozens or hundreds of events sequentially using `RabbitTemplate`, a subtle detail is that **each ordinary publish call may borrow a different channel** from `CachingConnectionFactory`. That is normally fine, but if you want to send a group of messages on the same AMQP channel and wait for the broker to confirm the whole group, you need an explicit execution scope. Spring AMQP provides `RabbitTemplate.invoke(...)` with `OperationsCallback` for this purpose.

This lesson belongs to the **Message Publishing** chapter of the **SPRING_AMQP** module: integrating RabbitMQ using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practicing routing, delivery confirmations, retries, dead-lettering, transactions, and observability for reliable asynchronous processing. The focus here is **sending multiple messages within the same channel scope**, combining publisher confirms properly, and understanding the boundaries of this approach.

## 1. What will you learn?

After this lesson, you will be able to:

1. Distinguish an AMQP **connection**, **channel**, **publish command**, and **`RabbitTemplate` callback scope**.
2. Explain the difference between multiple standalone `convertAndSend(...)` calls and multiple calls inside `invoke(OperationsCallback)`.
3. Write a publisher that sends a group of messages on the same channel and waits for confirmation via `waitForConfirms(...)` or `waitForConfirmsOrDie(...)`.
4. Recognize publisher confirms, publisher returns, and channel errors without confusing them with consumer acknowledgements.
5. Distinguish **same channel**, **batch publishing**, **transactions**, and **exactly-once processing guarantees**.
6. Avoid multithreading mistakes, holding channels too long, duplicate resends, and channel cache exhaustion; and know how to test against real RabbitMQ.

## 2. The connection → channel → multiple publishes model

AMQP 0-9-1 allows a single TCP/AMQP connection to multiplex multiple logical channels. A Spring application typically uses `CachingConnectionFactory` to allocate, cache, and reuse channels for `RabbitTemplate` as well as listener containers.

~~~mermaid
flowchart LR
    APP["Java Service"] --> RT["RabbitTemplate"]
    RT --> CF["CachingConnectionFactory"]
    CF --> CON["AMQP connection<br/>TCP/TLS"]
    CON --> CH1["Channel #1"]
    CON --> CH2["Channel #2"]
    CH1 --> R["RabbitMQ broker"]
    CH2 --> R
    R --> E["Exchange"]
    E --> Q["Queue"]
    Q --> L["@RabbitListener"]
~~~

| Unit | What is its role? | What cannot be inferred |
|---|---|---|
| **Connection** | Network/AMQP session between client and broker | A connection does not hold only one channel |
| **Channel** | Logical protocol stream for publishing, consuming, and receiving confirms | A channel does not mean one queue or one transaction |
| **Publish** | Sends one message to an exchange with a routing key | Does not mean a listener has processed it |
| **`invoke` scope** | Keeps operations using the same dedicated channel inside the callback | Does not merge messages into one message or one commit |

Example:

~~~java
rabbitTemplate.convertAndSend("orders.events", "order.created", "A");
rabbitTemplate.convertAndSend("orders.events", "order.created", "B");
rabbitTemplate.convertAndSend("orders.events", "order.created", "C");
~~~

These three calls **might** reuse the same channel if a channel is returned to the cache and checked out again, but there is **no guarantee**, especially when multiple threads publish concurrently. Each operation has its own framework-managed channel borrow/return lifecycle.

Usually this is not a bug: independent calls do not need to know the channel ID. However, if you want to wait for confirms for **all messages in a group on the exact channel that published them**, you must establish an explicit scope.

## 3. RabbitTemplate.invoke(...): a controlled channel scope

Since Spring AMQP 2.0, `RabbitTemplate` provides the `invoke` method, accepting a `RabbitOperations.OperationsCallback<T>`. The callback receives a `RabbitOperations` instance; calls made **on that instance, on the same thread, inside the callback** share **the same dedicated channel**.

~~~mermaid
sequenceDiagram
    participant S as Publisher service
    participant T as RabbitTemplate
    participant CH as Dedicated channel
    participant B as RabbitMQ broker
    S->>T: invoke(operations -> ...)
    T->>CH: Open / acquire channel for scope
    S->>T: operations.convertAndSend(M1)
    T->>CH: basic.publish(M1)
    CH->>B: Publish M1
    S->>T: operations.convertAndSend(M2)
    T->>CH: basic.publish(M2)
    CH->>B: Publish M2
    S->>T: operations.waitForConfirmsOrDie(timeout)
    T->>CH: Wait publisher confirms
    B-->>CH: Publisher ack/nack
    CH-->>T: Result or timeout error
    T-->>S: End invoke
    Note over T,CH: Scope ends; channel handled per framework lifecycle
~~~

The callback interface looks like:

~~~java
@FunctionalInterface
public interface OperationsCallback<T> {
    T doInRabbit(RabbitOperations operations);
}
~~~

This is an **illustrative signature** to explain the API, not an interface to redeclare in your project. In usage:

~~~java
Boolean result = rabbitTemplate.invoke(operations -> {
    operations.convertAndSend("orders.events", "order.created", "M1");
    operations.convertAndSend("orders.events", "order.created", "M2");
    return true;
});
~~~

Both `convertAndSend` operations execute on the same channel within this scope. With ordinary `RabbitTemplate` calls, the channel may return to the cache after each individual operation. By contrast, `invoke` dedicates a channel for the duration of the callback; when the scope ends, the framework closes the dedicated channel per its lifecycle rules, except that a `PublisherCallbackChannel` may be returned to the cache once all confirms arrive depending on version and configuration. **Do not assume the exact same channel persists into the next `invoke` call.**

Key takeaway: `invoke` means **multiple operations in one scope share a channel**; it does not mean `RabbitTemplate` pins one exclusive channel for the entire lifetime of the bean.

## 4. Complete example: publishing a group of events

Suppose a publisher emits order events to direct exchange `orders.events` with routing key `order.created`. To focus on the channel, the example sends a **String** (text format); to send JSON DTOs, configure a JSON `MessageConverter` appropriate for your Spring AMQP version.

### 4.1. Declaring the topology used in the lab

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRoutingConfiguration {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q").build();
    }

    @Bean
    Binding ordersCreatedBinding(DirectExchange ordersExchange,
                                 Queue ordersCreatedQueue) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
~~~

With an active `RabbitAdmin` and proper permissions, Spring can declare the exchange, queue, and binding on the broker. If topology is managed by infrastructure, do not create duplicate definitions with differing properties. Ensure producer and consumer share the same virtual host.

### 4.2. Sending multiple messages in scope

~~~java
import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderBatchPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderBatchPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public int publishOrders(List<String> orderIds) {
        if (orderIds == null || orderIds.isEmpty()) {
            return 0;
        }

        return rabbitTemplate.invoke(operations -> {
            for (String orderId : orderIds) {
                operations.convertAndSend(
                        "orders.events",
                        "order.created",
                        "OrderCreated:" + orderId
                );
            }
            return orderIds.size();
        });
    }
}
~~~

Reading the example step by step:

1. `invoke` begins a scope with a dedicated channel.
2. All `operations.convertAndSend(...)` calls stay inside the callback and run on the calling thread.
3. `RabbitTemplate` uses the message converter to turn each String into body bytes and publishes each message to the exchange.
4. `return orderIds.size()` only returns how many times **publish was invoked**; it **does not prove** the broker accepted them or a consumer processed them.
5. The callback finishes and the framework releases the channel according to its lifecycle.

These are **multiple separate AMQP publish commands**, not one message holding an entire `List`. If business logic wants a single JSON array message, that is a different payload design.

### 4.3. Consumer receiving the events

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = "orders.created.q")
    public void onOrderCreated(String body) {
        // Handle business logic safely when the message may be redelivered.
        System.out.println("Received " + body);
    }
}
~~~

Having the listener accept `String` matches the example's text payload. `@RabbitListener` does not use the publisher's channel; consumers have their own channels managed by the listener container. **Sharing a channel across publish commands does not mean publisher and consumer share a channel.**

## 5. Publishing a group and then waiting for publisher confirms

A crucial use case for `invoke` is **waiting for all publisher confirms** after sending a group of messages. To use `waitForConfirms(...)` and `waitForConfirmsOrDie(...)`, the connection factory must have publisher confirms enabled and both calls must occur **inside the `invoke` scope**.

In Spring Boot versions supporting the corresponding property:

~~~properties
spring.rabbitmq.publisher-confirm-type=simple
~~~

`ConfirmType.SIMPLE` is convenient for waiting on group confirms without per-message correlation infrastructure. Spring AMQP also offers `ConfirmType.CORRELATED` to track confirms with `CorrelationData`. Choose the setting matching your publisher's goal and check documentation for your **exact Spring Boot/Spring AMQP version**.

### 5.1. waitForConfirms(timeout): returns a boolean result

~~~java
import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishAndConfirm(List<String> ids) {
        if (ids.isEmpty()) {
            return;
        }

        boolean allAcked = rabbitTemplate.invoke(operations -> {
            for (String id : ids) {
                operations.convertAndSend(
                        "orders.events", "order.created", "OrderCreated:" + id
                );
            }
            return operations.waitForConfirms(10_000);
        });

        if (!allAcked) {
            throw new IllegalStateException(
                    "At least one publish was negatively confirmed"
            );
        }
    }
}
~~~

At the group level, `waitForConfirms(10_000)` waits for pending confirms on **the scope's dedicated channel** with a millisecond timeout. It returns `true` when all pending publisher confirmations are acks; it can return `false` on nacks and throw exceptions on timeout/channel errors depending on circumstances.

`allAcked = true` does not mean every message reached the **intended** queue or that `@RabbitListener` ran; you still need **publisher returns** to detect unroutable publishes, and separate handling for business outcomes.

### 5.2. waitForConfirmsOrDie(timeout): throws if confirms fail

~~~java
public void publishAndRequireConfirms(
        RabbitTemplate rabbitTemplate, List<String> payloads) {

    rabbitTemplate.invoke(operations -> {
        for (String payload : payloads) {
            operations.convertAndSend(
                    "orders.events", "order.created", payload
            );
        }
        operations.waitForConfirmsOrDie(10_000);
        return null;
    });
}
~~~

`waitForConfirmsOrDie` fits when you want the scope to fail with an exception if the broker nacks or the wait times out. This is a **group-level publish outcome failure** and does not indicate which specific IDs the broker accepted. When the outcome is uncertain, resending the entire group can produce **duplicate messages**. Production code needs an outbox or per-event publish state with idempotency keys to decide retries safely.

**Do not call:**

~~~java
// WRONG: waitForConfirms outside a proper invoke scope.
rabbitTemplate.convertAndSend(
        "orders.events", "order.created", "OrderCreated:O-1001");
rabbitTemplate.waitForConfirmsOrDie(10_000);
~~~

Because the channel may have been returned to the cache after the standalone send call, `waitForConfirmsOrDie` has no scoped dedicated channel to wait on. Spring AMQP requires template-level confirm-waiting methods to be called inside `invoke`.

## 6. A scope is one channel, not an atomic transaction

This is the most important reliability point. Suppose you send M1, M2, and M3 inside `invoke`:

~~~text
Channel A:
    basic.publish(M1)
    basic.publish(M2)
    basic.publish(M3)
    waitForConfirms(...)
~~~

The broker may have already accepted M1 and M2 before the channel fails prior to confirming M3. **Sharing the same channel does not create an atomic commit unit for those three publishes**; there is no automatic rollback of M1/M2 if M3 fails.

| Mechanism | Primary guarantee | What it does NOT guarantee |
|---|---|---|
| `RabbitTemplate.invoke` | Operations inside the callback on the same thread share a channel | Atomicity, exactly-once |
| Publisher confirms | Broker reports channel-level publish outcomes | Consumer completion, guaranteed arrival in intended queue |
| Publisher returns | Unroutable messages can be returned when `mandatory=true` | Consumer processing success |
| AMQP channel transaction | `txSelect/txCommit/txRollback` for supported operations in a transaction | Distributed ACID transaction across RabbitMQ and a database |
| Consumer acknowledgement | Consumer reports delivery processing outcome to broker | End-to-end business status known to producer |
| Transactional outbox | Records event intent in the same DB transaction as business state | Automatic broker/consumer deduplication without idempotency |

You cannot use publisher confirms and channel transactions **simultaneously on the same channel**, because those are two mutually exclusive AMQP control modes. If a group of publishes requires AMQP transactions, look into `channelTransacted` or dedicated transaction management; if you need atomicity between a database and RabbitMQ, you generally need an outbox or a suitable orchestration pattern.

### When code is already inside a listener transaction

Spring AMQP can bind a **transactional channel** to the listener container thread when both the template and container are configured as transacted. In that case, eligible operations may already run inside the same transactional context without needing `invoke` just to share a channel. This is a special case—consult the transaction guide for your exact version.

Do not mechanically wrap `invoke` and `@Transactional` together and assume the publish group simultaneously gets confirms and atomic commits. Choose an explicit **goal**: either ensure publishes are confirmed by the broker, or place publishes inside a local AMQP transaction.

## 7. Publisher confirms differ from publisher returns and exchange errors

A group of messages **acked** by the broker can still include unroutable messages. For instance, using direct exchange `orders.events`:

- M1 has routing key `order.created`, matching a binding.
- M2 has routing key `order.unknown`, matching no binding.
- M3 has routing key `order.created`, matching a binding.

If `mandatory=false`, M2 can be dropped while the publisher still receives a confirm ack for that publish. If `mandatory=true` and publisher returns are enabled, the broker can return M2 via `basic.return` / `312 NO_ROUTE` while the confirm still acks. Thus `waitForConfirmsOrDie` does not replace **returns**.

### 7.1. Enable returns if you need to detect unroutable messages

For Spring Boot versions supporting these properties:

~~~properties
spring.rabbitmq.publisher-confirm-type=simple
spring.rabbitmq.publisher-returns=true
spring.rabbitmq.template.mandatory=true
~~~

To observe them, register a `ReturnsCallback` **on the exact `RabbitTemplate` used for publishing**:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Centralized configuration on the application's template bean:
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "NO_ROUTE? reply=%d reason=%s exchange=%s key=%s%n",
            returned.getReplyCode(),
            returned.getReplyText(),
            returned.getExchange(),
            returned.getRoutingKey()
    );
});
~~~

In this snippet, `rabbitTemplate` is the configured bean and the registration belongs where the application **owns the callback**. `RabbitTemplate` supports only one primary returns callback; multiple components should not overwrite each other. Also verify `mandatory` and `publisher-returns` are genuinely enabled, and if you construct the template/factory manually, configure them directly rather than assuming Boot properties auto-apply.

### 7.2. Missing exchange

If any publish targets a non-existent exchange, the broker can close the channel with `404 NOT_FOUND`. This differs from `basic.return NO_ROUTE`. When a channel closes while waiting for confirms, the entire scope can fail or leave uncertainty about which messages the broker accepted.

Log the exception/channel shutdown, mark the group state as **uncertain** if appropriate, and rely on idempotency for retries. Never treat the absence of a return callback as proof that messages were routed to a queue.

## 8. When you need per-message confirmation: CORRELATED instead of group outcome

`waitForConfirms` returns an aggregate outcome for pending publishes on the channel. When you need to know **which specific message ID acked/nacked and which returned**, `ConfirmType.CORRELATED` with `CorrelationData` is usually a better fit.

Example of sending individual messages with correlation IDs:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation = new CorrelationData("event-1001");
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "OrderCreated:O-1001",
        correlation
);

// With a ConfirmType.CORRELATED connection factory,
// you can inspect correlation.getFuture() per your version's API.
~~~

With `ConfirmType.CORRELATED`, you can register a `ConfirmCallback` or observe `CorrelationData.getFuture()` per your Spring AMQP version's API. When `publisherReturns` and `mandatory` are enabled, `CorrelationData` can also help correlate returned messages in supported versions.

**Do not treat `SIMPLE` and `CORRELATED` as two independent switches on the same connection factory.** They are `ConfirmType` choices corresponding to two distinct confirm-handling models. When you want a **group-level** result, scoped `invoke` with `waitForConfirmsOrDie` is simpler; when you need **per-event** status, use correlation IDs/futures/outbox.

### Per-confirm callbacks inside invoke

Spring AMQP also offers this overload:

~~~java
<T> T invoke(
    RabbitOperations.OperationsCallback<T> action,
    com.rabbitmq.client.ConfirmCallback acks,
    com.rabbitmq.client.ConfirmCallback nacks
);
~~~

This is an **illustrative API signature**. Both callbacks in this overload are RabbitMQ Java client `com.rabbitmq.client.ConfirmCallback` instances receiving **channel-scoped delivery tag and `multiple` flag**, which **differs** from `RabbitTemplate.ConfirmCallback` receiving `CorrelationData`.

~~~java
rabbitTemplate.invoke(operations -> {
    operations.convertAndSend("orders.events", "order.created", "M1");
    operations.convertAndSend("orders.events", "order.created", "M2");
    operations.waitForConfirmsOrDie(10_000);
    return null;
}, (deliveryTag, multiple) -> {
    System.out.println("Publisher ACK tag=" + deliveryTag);
}, (deliveryTag, multiple) -> {
    System.err.println("Publisher NACK tag=" + deliveryTag);
});
~~~

The delivery tag in confirms is **channel-scoped**, not a global business message ID. `multiple=true` means a confirm can cover multiple sequence numbers; do not assume a 1-to-1 correspondence between each callback invocation and log order.

## 9. ChannelCallback and RabbitTemplate.execute(...): lower-level API

If you need direct access to `com.rabbitmq.client.Channel`, `RabbitTemplate.execute(ChannelCallback<T>)` lets you use **the same channel within a callback**:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.core.ChannelCallback;

rabbitTemplate.execute((ChannelCallback<Void>) channel -> {
    byte[] first = "OrderCreated:O-1001"
            .getBytes(StandardCharsets.UTF_8);
    byte[] second = "OrderCreated:O-1002"
            .getBytes(StandardCharsets.UTF_8);

    channel.basicPublish("orders.events", "order.created", null, first);
    channel.basicPublish("orders.events", "order.created", null, second);
    return null;
});
~~~

This snippet issues **two direct `basic.publish` commands**, bypassing `RabbitTemplate`'s `MessageConverter`. Passing `null` for AMQP `BasicProperties` also omits content type, delivery mode, `messageId`, and headers. Before using this in production, manage the corresponding metadata explicitly.

| Criterion | `RabbitTemplate.invoke` | `RabbitTemplate.execute(ChannelCallback)` |
|---|---|---|
| API level | `RabbitOperations` and template operations | RabbitMQ Java client `Channel` |
| Same channel inside callback | Yes | Yes |
| `convertAndSend` / converter | Available directly on `operations` | Must serialize bytes manually for `basicPublish` |
| Template-level `waitForConfirms` | Designed for `invoke` scope | Low-level confirms require managing channel mechanics directly |
| Best suited for | Multiple Spring AMQP operations + waiting for confirms | Cases needing `Channel` APIs not exposed by abstractions |
| Risk | Misinterpreting scope/confirms/transactions | Forgetting metadata, manual confirm/transaction handling, and channel errors |

Do not call `channel.close()` inside a template callback, as the framework owns the channel lifecycle. Do not leak or retain the channel reference outside the callback or pass it to another thread.

## 10. A scope is not a physical batch

In this lesson, a **group of messages** means multiple sequential publish calls inside an `invoke` callback. That differs from:

- **A single message whose body is a JSON array** holding multiple records.
- **`BatchingRabbitTemplate`** or a batching strategy combining payloads into a framework batch format.
- **RabbitMQ Streams**, which have a different producer/confirmation model from standard AMQP 0-9-1 queues.
- **AMQP transactions** grouping operations under `txSelect/txCommit`.

| Approach | Unit sent to broker | What consumers typically see | Suitable scenario |
|---|---|---|---|
| `invoke` + N `convertAndSend` | N separate AMQP messages | N separate deliveries when routed/consumed | Need same channel and group confirmation |
| `convertAndSend` a List as JSON | One message with a JSON array body | One delivery containing N logical elements | Consumer business logic processes the whole group |
| Framework batching | Batch envelope/custom format per strategy | May require consumer de-batching | Throughput optimization when both sides agree on format |
| Local AMQP transaction | Operations wrapped in channel transaction | Messages committed per transaction | Need broker transaction and accept the overhead |

Do not describe `invoke` as a "bulk API sending 100 messages in one network frame" or a "batch commit." Individual publish calls remain separate, publisher confirms remain tied to channel sequence numbers, and routing is performed per message by the broker.

## 11. Message ordering and thread boundaries

Operations inside an `invoke` callback execute **on the same thread** and the same channel, so publish command order is preserved within the callback. However, there is no blanket guarantee that **all consumers across all queues finish processing in that order**.

Tricky example:

~~~text
Thread A: invoke(...publish M1, M2...)
Thread B: invoke(...publish M3, M4...)
~~~

Threads A and B may use **two different dedicated channels**. Each thread's `invoke` imposes no cross-scope ordering between them. Once multiple consumers, retries/requeues, priorities, or multiple queues are involved, processing order can diverge from event creation order.

### Do not offload work to another thread inside the callback

~~~java
// WRONG: no guarantee a runnable on an executor stays in the same scope/channel.
rabbitTemplate.invoke(operations -> {
    executor.execute(() ->
            operations.convertAndSend(
                    "orders.events", "order.created", "M2"));
    operations.convertAndSend(
            "orders.events", "order.created", "M1");
    return null;
});
~~~

The snippet above illustrates an **anti-pattern**, not code to copy. An `invoke` callback is thread-bound; a deferred runnable may execute outside the scope, on another channel, or cause races. Never pass `operations` or a channel into a `CompletableFuture`, thread pool, or instance field.

If strict ordering is required when multiple threads publish to one queue, serialize at the publisher or apply appropriate publisher channel constraints. Spring AMQP documents using a **separate publisher connection factory, channel cache size 1, and positive channel checkout timeout** for certain strict multithreaded ordering problems; the trade-off is lower throughput and contention risk. Do not force the entire application's consumers onto a single channel just to constrain publisher ordering.

## 12. Channel cache, timeouts, and scope duration

`invoke` holds a channel until the callback completes. Therefore, overly long callbacks increase active channel usage and can cause waiting or timeout errors when channel checkouts are bounded.

| Setting | What to understand |
|---|---|
| `spring.rabbitmq.cache.channel.size` | Number of idle channels cached; **not always a hard limit** when checkout timeout = 0 |
| `spring.rabbitmq.cache.channel.checkout-timeout` | When positive, cache size acts as a channel limit and callers wait for an available channel |
| `spring.rabbitmq.publisher-confirm-type` | Selects confirm mode (`simple`, `correlated`, etc.) |
| `waitForConfirmsOrDie(timeout)` | Timeout waiting for the broker to confirm pending publisher sequences on the channel |
| `spring.rabbitmq.requested-heartbeat` | Detects unresponsive peer connections; **not** a per-publish timeout |

Spring Boot lab example:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: simple
    cache:
      channel:
        size: 20
        checkout-timeout: 2s
~~~

20 channels and 2 seconds are only illustrative. With a positive `checkout-timeout`, channels become bounded and concurrent scopes contend for them. Do not set `size=1` with many publishers/consumers in production without thorough capacity evaluation, especially when sharing a connection factory.

**Best practice:** keep callbacks short, containing only necessary publishes and confirm waits. Avoid external API calls, slow DB queries, or `Thread.sleep(...)` inside `invoke`. For tens of thousands of messages, split work into bounded chunks to avoid holding channels too long, huge timeouts, and messy partial failures.

## 13. Designing safe retries when a group fails

Suppose a group has 3 events with fixed `eventId`s:

~~~text
E1: evt-101
E2: evt-102
E3: evt-103
~~~

The producer publishes E1 and E2; before all confirms arrive, the connection drops. Possible states:

| E1 | E2 | E3 | What can the producer know for sure? |
|---|---|---|---|
| Accepted by broker | Accepted by broker | Not sent | Without matching confirms, publisher state is **uncertain** |
| Accepted by broker | Not accepted | Not sent | Cannot assume the entire group failed |
| Not accepted | Not accepted | Not accepted | Safe to retry, but cannot deduce this solely from connection loss |

Consequently, **retrying the whole group** on timeout/exception can produce duplicate events. Key principles:

1. Identify events with **stable event IDs**; retries keep the same logical event ID.
2. For critical workflows, store event creation state in a **transactional outbox** or equivalent reliable mechanism.
3. Separate transient connection errors from permanent routing errors (`NO_ROUTE`, missing exchange) and data errors.
4. Design consumers to be **idempotent** by event ID, preventing duplicate payments or invoices.
5. Track group timeout frequency, publisher nacks, returns, and DLQ counts—not merely whether `convertAndSend` returned without throwing.
6. Never assume a successful `waitForConfirmsOrDie` is a transaction between RabbitMQ and a database.

A typical outbox flow stores the event alongside business data in one DB transaction, after which a worker reads the outbox, publishes with stable IDs, confirms, and marks the events sent. If a confirm is lost after the broker accepted the message, the worker may resend; the consumer still handles duplicates safely.

## 14. Observing channels and publish groups

A published group should record:

- Application-assigned **`batchId`** correlating a single `invoke` execution.
- Distinct **`eventId`** per logical event; do not use channel numbers or delivery tags as business IDs.
- **`exchange`**, **`routing key`**, **`virtual host`**, and message count sent.
- Scope start/end timestamps, confirm wait duration, and group `ack/nack/timeout` outcome.
- Returned message counts (`NO_ROUTE`), channel/connection errors, and retry attempts.

**Illustrative** log example:

~~~text
publish.scope.start batchId=batch-2026-01 count=3 exchange=orders.events
publish.scope.confirmed batchId=batch-2026-01 count=3 elapsedMs=37
publish.scope.start batchId=batch-2026-02 count=3 exchange=orders.events
publish.scope.failed batchId=batch-2026-02 reason=confirm-timeout
~~~

Do not log full bodies or headers if they contain personal data or secrets. In the RabbitMQ Management UI, monitor connection/channel counts, channel churn, publish/confirm rates, queue depth, and consumer ack rates; never assume an "open" channel is publishing successfully.

### Signs of scope overload

- Channel count spikes with concurrency.
- Callers hit `AmqpTimeoutException` checking out channels from a bounded cache.
- Confirm wait times climb when the broker slows down or hits resource alarms.
- Continuous publisher retries amplify traffic, worsening backlog and consumer lag.

Remediation should be data-driven: bound concurrent scopes, tune channel cache and executors, reduce group size, and fix bottlenecks in the broker, queue, or consumer. **Merely raising timeouts** does not cure a growing backlog.

## 15. Hands-on test scenarios

### Preparation

1. Use a test RabbitMQ broker and the `orders.events` → `orders.created.q` topology from Section 4.
2. Configure publisher confirms as `simple`.
3. Ensure a `@RabbitListener` consumer reads text messages, or pause the listener when inspecting queues.
4. Add `eventId` or `batchId` to logs and use distinct test message names to avoid colliding with real data.

### Test A — Two calls on the same channel

Send M1 and M2 inside one `invoke`, add `waitForConfirmsOrDie`, and check logs. Expected result: no exception thrown if the broker confirms both. To prove same-channel execution, use the `invoke` overload taking ack/nack callbacks and inspect publisher sequence tags within the **scope**; do not rely on channel numbers staying identical across separate scopes.

### Test B — Without invoke

Call `convertAndSend` three times directly, then attempt `RabbitTemplate.waitForConfirmsOrDie` outside a callback. Explain why this API requires a dedicated scope. Do not ship this anti-pattern in real code.

### Test C — Wrong routing key

Change the routing key from `order.created` to `order.unknown`. With a direct exchange having only the first binding, enabling `mandatory=true` and publisher returns delivers `NO_ROUTE`. Group publisher confirms may still ack. This demonstrates **confirm does not equal routed-to-expected-queue**.

### Test D — Missing exchange

Publish a message to an undeclared `orders.missing` exchange in the test vhost. Observe the `404 NOT_FOUND` error / channel shutdown and the scope's outcome, as well as recovery behavior. Do not run this on a shared broker without topology control.

### Test E — Connection loss while waiting for confirms

Run in an isolated test environment; simulate a connection drop after sending a few events but before the group outcome is fully known. Verify the producer records an **uncertain** state and the consumer avoids duplicate side effects upon retry.

### Test F — Concurrent scopes

Have two threads invoke `invoke` simultaneously, each with its own `batchId`. Observe channel usage and message order. Explain why two scopes do not establish a shared publish order. Increase concurrency only if the broker, application executor, and channel cache handle the load.

### Result matrix to record

| Test | Same channel within scope | Publisher confirm | Additional verification needed |
|---|---|---|---|
| A: `invoke` two messages | Yes | Group ack if broker confirms | Queue receipt and consumer processing separately |
| B: Standalone sends | Not guaranteed | Waiting for confirms on template outside scope is invalid | Use correlated confirms if per-event tracking is needed |
| C: Wrong routing | Possibly | May still ack | Publisher return and bindings |
| D: Missing exchange | Scope may fail due to channel close | May lack confirm / throw exception | Channel 404 error |
| E: Disconnect | Scope does not finish normally | Outcome may be unknown | Idempotency and outbox |
| F: Two concurrent scopes | Each scope gets its own channel | Per-scope result | Do not infer global ordering |

## 16. Thought exercises and suggested answers

### Exercise 1 — Is invoke a transaction?

A developer says: "Three `convertAndSend` calls inside one `invoke` will either all succeed or all fail." Is that statement true or false?

**Hint:** false. The messages remain separate publishes; sharing a channel does not create atomic commit/rollback. Some messages may already be accepted by the broker before the rest fail.

### Exercise 2 — Where should you wait for confirms?

You want to wait for confirmation of all 20 events on the same channel. Should you call `waitForConfirmsOrDie` after the callback or inside the callback?

**Answer:** inside the `invoke` callback, after sending all events. The template method requires a dedicated channel scope.

### Exercise 3 — Acked, yet a message never reached the queue

The broker confirms ack for all publishes, yet the consumer missed one event due to a wrong routing key. Is that a contradiction?

**Hint:** no. Publisher ack confirms the broker handled the publish; the message can still be unroutable. Enable `mandatory=true`, returns, and monitor `NO_ROUTE`.

### Exercise 4 — Running async inside invoke

A developer calls `CompletableFuture.runAsync` inside `invoke`, publishing through the `operations` variable from inside the future. What is the risk?

**Hint:** the scope is thread-bound; the future may run outside the scope and not share the channel, causing ordering/lifecycle bugs. Keep publish calls synchronous inside the callback or give each worker its own scope.

### Exercise 5 — Group outcome vs per-event outcome?

An application wants to know that event `evt-302` failed out of 500 events and retry only that event. Is group `waitForConfirmsOrDie` sufficient?

**Hint:** no. A group outcome provides no per-event mapping. Use `ConfirmType.CORRELATED`, `CorrelationData` with stable IDs, or per-event publish state/outbox tracking.

### Exercise 6 — Resource optimization

A publisher has 50 threads, each holding an `invoke` scope for 30 seconds while calling an external API. What happens?

**Hint:** scopes pin channels for a long time, risking channel exhaustion when the cache is bounded and driving up latency. Move I/O outside the scope, size groups moderately, and monitor channels, timeouts, and confirms.

### Exercise 7 — Ensuring order across multiple threads

If two threads send to the same queue and ordering is a business requirement, is wrapping each thread in `invoke` enough?

**Hint:** no. Two scopes do not share a channel, so there is no cross-thread ordering. Consider serializing on the publisher or using bounded channels on a dedicated publisher connection per documentation; you must also consider consumer concurrency/requeues.

## 17. Project adoption checklist

- [ ] Verify `RabbitTemplate.invoke(OperationsCallback)` is available in your Spring AMQP version (API since 2.0).
- [ ] Publish using the `operations` instance passed to the callback; never retain it outside the scope or hand it to another thread.
- [ ] Distinguish `RabbitTemplate.invoke` from `execute(ChannelCallback)` and payload/framework batching.
- [ ] Enable publisher confirms and choose `ConfirmType.SIMPLE` for group waiting or `CORRELATED` for per-event tracking where appropriate.
- [ ] Call `waitForConfirms` or `waitForConfirmsOrDie` **inside the `invoke` scope**.
- [ ] If unroutable detection is required, enable mandatory + publisher returns and monitor `NO_ROUTE` separately from confirm acks.
- [ ] Handle missing exchanges/channel closures and uncertain outcomes; never blindly retry entire groups.
- [ ] Never equate same-channel with an atomic transaction, publisher ack with consumer ack, or confirms with exactly-once.
- [ ] Attach `eventId`/`batchId`, keep IDs stable across retries, and implement consumer idempotency.
- [ ] Keep scopes short, bound messages/batch and concurrent scopes, and monitor channel cache/checkout timeouts.
- [ ] Account for ordering across multiple threads, channels, and consumers if business logic requires ordering.
- [ ] Test against real RabbitMQ: valid publish, `NO_ROUTE`, missing exchange, broker reconnect, nack/timeout, and consumer redelivery.

## 18. Reference sources for version verification

- [Spring AMQP Reference — AmqpTemplate, Scoped Operations](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `invoke`, `waitForConfirms`, `waitForConfirmsOrDie`, channel callbacks, and multithreading limits.
- [Spring AMQP 3.2 — Scoped Operations](https://docs.spring.io/spring-amqp/reference/3.2/amqp/template.html): 3.2 branch docs for Spring AMQP 3.x projects.
- [Spring AMQP Reference — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel cache, and publisher connections.
- [Spring AMQP API — RabbitTemplate / RabbitOperations](https://docs.spring.io/spring-amqp/api/): signatures for `invoke`, `OperationsCallback`, and publisher confirms per version.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): distinguishing broker `basic.ack` from consumer acknowledgements.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): logical channels, lifecycle, channel errors, and limits.

**Key takeaway:** `RabbitTemplate.invoke(...)` lets **multiple publish operations inside a single same-thread callback share a dedicated channel**, making it well suited when waiting for publisher confirms across a group. However, sharing a channel **does not create a transaction**, **does not guarantee messages reach the expected queue**, and **does not eliminate duplicate-processing risks**. Only by combining confirms, returns, logging, stateful retries, and idempotent consumers can a Spring AMQP publishing flow operate reliably and verifiably.

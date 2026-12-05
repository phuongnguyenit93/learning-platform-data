# Synchronous Consumption with RabbitTemplate.receive() in Spring AMQP

When integrating RabbitMQ with Spring AMQP, most applications process messages continuously using `@RabbitListener`. However, some tasks need to **actively fetch a single message at a specific time**: queue inspection tools, administrative commands, scheduled job steps, or low-volume processing tasks. In such cases, `RabbitTemplate.receive()` and its overloads allow the application to perform **synchronous polling** from a queue.

This lesson belongs to the **Message Consumption** chapter of the **SPRING_AMQP** module — learning to integrate RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practicing routing, delivery acknowledgements, retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing. The focus is on understanding when `receive()` returns, configuring queue/timeout, receiving the body or an object, and especially **understanding acknowledgement semantics** before using polling for business logic.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how `RabbitTemplate.receive()` differs from `@RabbitListener` and when to choose polling.
2. Distinguish `receive()`, `receive(queueName)`, `receive(timeoutMillis)`, and `receive(queueName, timeoutMillis)`.
3. Properly handle `null` when a queue is empty, read `Message` body/properties, or use `receiveAndConvert(...)` to receive objects.
4. Understand `basic.get` on the immediate receive path and temporary consumers on the timeout receive path, along with their respective resource costs.
5. Evaluate the risk of a message already being acked before business logic finishes; distinguish regular polling from controlled consumer acknowledgement.
6. Design bounded polling loops with backoff, logging, and realistic RabbitMQ tests without silently losing messages from the queue.

## 2. What Is Synchronous Consumption?

With synchronous consumption, **the application thread actively calls a method to fetch a message**, then continues processing the returned result. If no message is available, the API can return `null` immediately or wait until a timeout you specify. This differs from `@RabbitListener`, where a listener container maintains a consumer and invokes a callback when the broker delivers a message.

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> E["Exchange"]
    E -->|"Binding / routing key"| Q["Queue"]
    Q -->|"Fetch when app calls receive()"| T["Task thread<br/>RabbitTemplate.receive()"]
    T --> B{"Message available?"}
    B -->|"Yes"| H["Read body/properties<br/>process data"]
    B -->|"No"| N["null<br/>no message available"]
~~~

A queue may have **multiple competing consumers**: `@RabbitListener`, a polling application, and consumers from other services. Each message is delivered to **only one receive operation** at a time according to broker mechanics; you cannot assume `receive()` will get a message just because a producer recently published one when another consumer might take it first.

| Criterion | `RabbitTemplate.receive()` | `@RabbitListener` |
|---|---|---|
| Who initiates consumption? | Code actively calls at the needed time | Listener container registers a consumer and awaits deliveries |
| Execution style | Synchronous on the calling thread | Callback coordinated by the container |
| Empty queue | Returns `null` immediately or waits up to timeout | Consumer remains registered, waiting for messages to arrive |
| Load profile | Typically for low volume or on-demand tasks | Typically suitable for continuous, high-throughput processing |
| Ack/retry handling | Requires special understanding of template receive semantics | Container has its own ack modes, retries, and error handling |
| Repeated cost | Frequent calls incur polling overhead | Long-lived consumers avoid creating temporary consumers per wait |

**Synchronous consumption does not mean request/reply.** `receive()` only fetches a message from a queue; it does not send a request or wait for an RPC reply. `convertSendAndReceive(...)` and `sendAndReceive(...)` are different APIs.

## 3. Four Basic receive Overloads

Spring AMQP supports these common overloads:

~~~java
Message receive();
Message receive(String queueName);
Message receive(long timeoutMillis);
Message receive(String queueName, long timeoutMillis);
~~~

The signatures above are **API summaries for learning**, not methods you declare yourself in an application. `Message` here is `org.springframework.amqp.core.Message`, not `jakarta.jms.Message` or `org.springframework.messaging.Message`.

| Call | Target Queue | Wait Behavior |
|---|---|---|
| `receive()` | Template's default receive queue | Uses `receiveTimeout` on the template (default 0) |
| `receive("orders.pull.q")` | Directly passed queue | Uses `receiveTimeout` on the template (default 0) |
| `receive(1500)` | Default receive queue | Waits up to 1,500 ms |
| `receive("orders.pull.q", 1500)` | Directly passed queue | Waits up to 1,500 ms |
| `receive("orders.pull.q", 0)` | Directly passed queue | Does not wait; returns `null` if no message |
| `receive("orders.pull.q", -1)` | Directly passed queue | Waits indefinitely per API contract, unless the connection is lost or an error occurs |

**Distinguishing timeout values:**

- `0`: checks the current queue and returns immediately according to the API's non-blocking behavior (may still take time for network I/O and RPC).
- **Positive**: waits up to the specified duration for a message to appear, e.g., `2000` is **2 seconds**.
- **Negative**: requests waiting indefinitely; avoid using directly on request threads, stoppable schedulers, or constrained resources.

The `receive` timeout measures the wait for a **message**, which does not mean the entire call will finish at that exact millisecond if there is connection, handshake, channel, or network error overhead.

### Default receive queue

Overloads **without a queue name** require `defaultReceiveQueue` to be configured on the template. You can set it as follows:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// rabbitTemplate is an injected and properly configured bean.
rabbitTemplate.setDefaultReceiveQueue("orders.pull.q");

Message message = rabbitTemplate.receive();
~~~

If no default receive queue is configured, `receive()` cannot infer a queue name from an exchange or routing key; it may throw a configuration error. In multi-domain code, `receive("orders.pull.q")` is usually clearer. Do not confuse `defaultReceiveQueue` with RabbitMQ's **default exchange**: one is a queue name used when receiving, while the other is the empty-named exchange used when publishing.

## 4. Non-Waiting: receive() and basic.get

By default, `RabbitTemplate` uses `receiveTimeout = 0`. In that case, the immediate receive path uses the AMQP **`basic.get`** operation to ask the broker for a single message from the queue.

~~~mermaid
sequenceDiagram
    participant APP as Application thread
    participant RT as RabbitTemplate
    participant B as RabbitMQ broker
    APP->>RT: receive("orders.pull.q", 0)
    RT->>B: basic.get(queue)
    alt Queue has an available message
        B-->>RT: basic.get-ok + body/properties
        RT-->>APP: Message
    else Queue is empty
        B-->>RT: basic.get-empty
        RT-->>APP: null
    end
~~~

This is a **one-shot pull**: no consumer is kept alive simply because you called `receive()`. Calling it twice means actively querying the broker twice; each receive returns **at most one** message.

Common misconceptions:

1. `receive()` **does not automatically create the queue**. The queue must already exist in the right virtual host, and the account must have the necessary permissions.
2. `null` means no message was available **at the time of the call and within the wait window**, not proof that the queue will remain empty or that the producer never sent anything.
3. Because it must communicate with the broker, `receive(..., 0)` is still an I/O operation; "not waiting for a message" does not mean the method is guaranteed to finish in 0 ms.
4. A message may be taken first by another consumer; do not treat `null` as a routing bug before checking bindings, queues, producers, and other consumers.

## 5. Waiting: receive(queue, timeout) Uses a Temporary Consumer

When the timeout is **non-zero**, Spring AMQP uses a waiting receive mechanism in which a temporary consumer is registered via `basic.consume` while waiting for a delivery. After receiving a message or timing out, the temporary consumer is canceled/cleaned up according to the template's lifecycle. This is an important difference from immediate `basic.get`.

~~~mermaid
sequenceDiagram
    participant APP as Application thread
    participant RT as RabbitTemplate
    participant B as RabbitMQ broker
    APP->>RT: receive("orders.pull.q", 2000)
    RT->>B: basic.consume (temporary consumer)
    B-->>RT: consumer registered
    alt Delivery arrives within wait window
        B-->>RT: deliver Message
        RT-->>APP: Message
    else 2 seconds elapse without delivery
        RT-->>APP: null
    end
    RT->>B: Cancel / clean up temporary consumer
~~~

Example:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class PullOnce {
    private final RabbitTemplate rabbitTemplate;

    public PullOnce(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean tryReceiveOnce() {
        Message message = rabbitTemplate.receive("orders.pull.q", 2_000);
        if (message == null) {
            return false;
        }

        System.out.println("Message bytes: " + message.getBody().length);
        return true;
    }
}
~~~

Under low workload, a positive timeout can let a task wait for an incoming message instead of repeatedly querying the broker. However, because **each wait incurs the overhead of registering a temporary consumer**, this approach is usually suboptimal for continuous, high-throughput consumption. If the goal is to process every message as soon as it arrives, `@RabbitListener` with a long-lived consumer is a better fit.

**Version dependency:** starting in Spring AMQP 2.4.8, with a non-zero timeout, the template supports adding consumer arguments for `basic.consume` (such as consumer priority). Check the Reference/Javadoc for your **exact version** before copying examples that use `addConsumerArg(...)`.

## 6. Setting Up a Minimal Practice Environment

Assume a Spring Boot application has the `spring-boot-starter-amqp` dependency and can connect to RabbitMQ. We create a direct exchange, a durable queue, and a binding to actively send and receive.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PullDemoTopology {

    @Bean
    DirectExchange pullExchange() {
        return new DirectExchange("orders.pull.x", true, false);
    }

    @Bean
    Queue pullQueue() {
        return QueueBuilder.durable("orders.pull.q").build();
    }

    @Bean
    Binding pullBinding(DirectExchange pullExchange, Queue pullQueue) {
        return BindingBuilder.bind(pullQueue)
                .to(pullExchange)
                .with("order.created");
    }
}
~~~

If Spring Boot/Spring AMQP auto-configures a suitable `RabbitAdmin`, these beans can be declared on the broker when a connection and `configure` permissions are present. In an environment where topology is already managed via IaC, avoid declaring duplicate or conflicting configurations. Verify that the queue/exchange/binding exist in the **same virtual host** for both the producer and the polling consumer.

Publisher creating a message:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PullDemoPublisher {
    private final RabbitTemplate rabbitTemplate;

    public PullDemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.pull.x",
                "order.created",
                "OrderCreated:" + orderId
        );
    }
}
~~~

The prerequisite for receiving is that the message **has already been routed into the queue** and has not been taken by another consumer or discarded by queue policies. `RabbitTemplate.receive("orders.pull.q")` does not pull directly from the exchange `orders.pull.x`.

## 7. Receiving Raw Message and Reading Message Properties

With `receive(...)`, the return type is `org.springframework.amqp.core.Message`, containing a `byte[]` body and `MessageProperties`.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class PullMessageInspector {
    private final RabbitTemplate rabbitTemplate;

    public PullMessageInspector(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void inspectOnce() {
        Message message = rabbitTemplate.receive("orders.pull.q", 0);
        if (message == null) {
            System.out.println("Queue currently has no available messages.");
            return;
        }

        MessageProperties properties = message.getMessageProperties();
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8
        );

        System.out.println("body=" + body);
        System.out.println("contentType=" + properties.getContentType());
        System.out.println("messageId=" + properties.getMessageId());
        System.out.println("receivedExchange=" + properties.getReceivedExchange());
        System.out.println("receivedKey=" + properties.getReceivedRoutingKey());
    }
}
~~~

This snippet **assumes** the body is actually UTF-8 text; do not decode arbitrarily if the producer sends Avro, protobuf, compressed data, or JSON with a different charset. In real applications, do not log the raw body if it contains personal data, financial data, or secrets.

| Property | Practical Meaning |
|---|---|
| `getBody()` | Byte array of the retrieved message |
| `getContentType()` | Payload format hint such as `text/plain`, `application/json` |
| `getContentEncoding()` | Charset/encoding hint if set by the producer |
| `getMessageId()` | Message ID if present; useful for tracing/idempotency |
| `getReceivedExchange()` | Exchange to which the broker originally received the publish |
| `getReceivedRoutingKey()` | Routing key of the delivery |
| `getHeaders()` | Application headers attached by producer/framework |

**Note:** A message returned by `receive()` does not come with an open channel on which you can arbitrarily call `basicAck(deliveryTag)` after the method returns. Having delivery metadata in `MessageProperties` does not mean the caller owns the AMQP channel of that delivery.

## 8. Configuring receiveTimeout: On the Template or Per Call?

In Spring Boot versions that support the corresponding property, you can configure:

~~~properties
spring.rabbitmq.template.receive-timeout=2s
~~~

When Spring Boot auto-configures `RabbitTemplate` and applies that property, `rabbitTemplate.receive("orders.pull.q")` will wait up to about 2 seconds for a message instead of returning `null` immediately when none is available.

Or configure directly:

~~~java
// Illustrates configuration during template initialization only.
rabbitTemplate.setReceiveTimeout(2_000L);
~~~

Note: do not repeatedly mutate `setReceiveTimeout` on a shared `RabbitTemplate` bean across concurrent requests. If different tasks need different timeouts, use the overload:

~~~java
Message immediate = rabbitTemplate.receive("orders.pull.q", 0);
Message waitOneSecond = rabbitTemplate.receive("orders.pull.q", 1_000);
Message waitFiveSeconds = rabbitTemplate.receive("orders.pull.q", 5_000);
~~~

The calls above are **three separate receive attempts**, and each attempt can fetch a distinct message; do not treat them as three ways to re-read the same message.

### Receive timeout is not reply timeout

| Property/API | Use Case |
|---|---|
| `spring.rabbitmq.template.receive-timeout` | `receive()` or `receiveAndConvert()` actively fetching a message from a queue |
| `spring.rabbitmq.template.reply-timeout` | `convertSendAndReceive()` waiting for an RPC reply |
| `spring.rabbitmq.connection-timeout` | Establishing the network connection to RabbitMQ |
| Listener container `receiveTimeout` | Throttling internal receive/batch loops of the listener container, distinct from template timeout |

If an HTTP request waits on `receive(..., 30_000)` and the broker sends no message, you tie up an HTTP worker for the entire wait. Consider web-tier timeouts, task cancellation, and thread pools before using polling in an API.

## 9. receiveAndConvert(): Getting an Object Instead of Message

`receive()` returns a **raw Message**. If you need a Java object, `receiveAndConvert(...)` uses the template's configured `MessageConverter` to convert the payload.

~~~java
Object result = rabbitTemplate.receiveAndConvert("orders.pull.q", 1_000);

if (result == null) {
    System.out.println("No message to convert.");
} else if (result instanceof String text) {
    System.out.println("Text: " + text);
} else {
    System.out.println("Java payload type: " + result.getClass().getName());
}
~~~

With `SimpleMessageConverter`, text messages may convert to `String`, while others may convert to `byte[]` or Java types based on content type/serialization. **Do not assume** `receiveAndConvert` will return a JSON DTO by default if no appropriate JSON converter is attached.

Example JSON converter configuration for **Spring AMQP 3.x / Jackson 2**:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AmqpPollingConverterConfig {

    @Bean
    MessageConverter amqpMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

On **Spring AMQP 4.0+ with Jackson 3**, the converter class for the newer generation is `JacksonJsonMessageConverter`. The two classes belong to different Jackson branches; do not mix Jackson 2 `com.fasterxml.jackson.databind.ObjectMapper` with the Jackson 3 mapper. Check the Javadoc, BOM, and dependency tree for your actual version. Defining a `MessageConverter` bean may be applied by Boot to the auto-configured template depending on the version branch; if a template is created manually, verify its wiring separately.

### Typed receiveAndConvert with generic types

With a `SmartMessageConverter` that supports target types, you can use `ParameterizedTypeReference`:

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<OrderCreated>> type =
        new ParameterizedTypeReference<>() {};

List<OrderCreated> events = rabbitTemplate.receiveAndConvert(
        "orders.pull.q",
        2_000,
        type
);
~~~

`OrderCreated` here is an application DTO; the example assumes the producer sent **a single message whose body is a JSON array**. The method **does not automatically pull multiple messages from the queue and combine them into a List**. If the queue has no message, the result may be `null`; if the converter does not support `SmartMessageConverter` or the payload differs from the expected schema, a conversion error may occur.

## 10. Critical Point: Acknowledgement of Standard receive()

With a **non-transactional** `RabbitTemplate`, the `receive(..., 0)` path uses `basic.get` with **auto-ack**; the `receive(queue, non-zero timeout)` path uses a temporary consumer and the template performs acknowledgement upon receipt before returning the result to the caller.

This has a major consequence: **the broker may already consider the message processed before your business logic actually finishes processing it**.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ broker
    participant T as RabbitTemplate.receive()
    participant APP as Business code
    B-->>T: Deliver Message
    Note over B,T: Non-transactional receive is acknowledged at the receive layer
    T-->>APP: return Message
    APP->>APP: saveOrderToDatabase()
    Note over APP: If an exception is thrown here,<br/>there is no auto-nack for the fetched message
~~~

Risky example:

~~~java
Message message = rabbitTemplate.receive("payments.tasks.q", 0);
if (message != null) {
    paymentService.charge(message.getBody()); // May fail after the message has already been acked.
}
~~~

If `paymentService.charge(...)` throws an exception, `receive()` does not go back to the broker to `basicNack`/requeue the message. The message may already be gone from the queue. This is why **you should not use standard polling for workflows requiring guaranteed per-task processing**, especially payments, invoicing, or operations that cannot afford losing work.

### What happens when channelTransacted is enabled?

`RabbitTemplate.setChannelTransacted(true)` allows AMQP operations to run through a **transactional channel**. When the template performs a standalone `receive` outside an enclosing Spring transaction, the local AMQP transaction may be committed before the method returns the message to the caller. Therefore:

- **Do not assume** that merely enabling `channelTransacted=true` means a business exception *after* `receive()` will roll back the message.
- If you want receive commit/rollback tied to a broader processing scope, you must properly configure and verify **Spring transactions / thread-bound channels**, distinguishing RabbitMQ transactions from database transactions.
- An AMQP transaction is not an XA/atomic transaction spanning RabbitMQ and a database. For critical business logic, prefer a consumer pattern with explicit acks, idempotency, and/or an outbox as needed.

| Receive Method | When is the message acked? | What if business code fails? |
|---|---|---|
| Non-transactional `receive(queue, 0)` | Broker auto-acks when `basic.get` succeeds | Message is no longer there to auto-requeue |
| Non-transactional `receive(queue, timeout > 0)` | Template acks delivery before returning message | Subsequent business errors do not auto-nack |
| `receive` with transactional channel | Follows transaction scope and how the framework commits/rolls back | Actual transaction boundary must be verified |
| `@RabbitListener` with container `AUTO` | Container acks after handler succeeds per policy | Has error handling/reject/requeue paths |
| `@RabbitListener` with `MANUAL` | Application calls `basicAck/basicNack` on the delivery channel | Full ack control, but failures must be handled properly |

The listener container's **AUTO** (`AcknowledgeMode.AUTO`) is **not the same** as RabbitMQ's **auto-ack/noAck** when fetching via `basic.get`. In a container, AUTO means the framework decides whether to send an ack based on the handler's outcome; in `basic.get(..., autoAck=true)`, the broker considers the message acked immediately upon delivery.

## 11. If You Need Manual Ack, Do Not Use Standard receive()

If you need to **ack only after business logic completes**, standard `RabbitTemplate.receive()` is not an API that lets the caller hold a delivery tag and delay the ack arbitrarily. There are two better approaches:

1. **Preferred:** `@RabbitListener` with `AcknowledgeMode.AUTO` or `MANUAL`, with clearly designed retries and DLX. Suitable for continuous processing and safer.
2. If synchronous/one-shot polling is strictly required: use the lower-level `RabbitTemplate.execute(ChannelCallback)` API to call `Channel.basicGet(queue, false)`, process on the **same channel**, and then explicitly call `basicAck` or `basicReject/basicNack`.

Low-level example, solely to illustrate the ack boundary:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.function.Consumer;
import com.rabbitmq.client.GetResponse;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class ManualAckPoller {
    private final RabbitTemplate rabbitTemplate;

    public ManualAckPoller(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean pollOne(Consumer<String> businessHandler) {
        return rabbitTemplate.execute(channel -> {
            GetResponse response = channel.basicGet("orders.pull.q", false);
            if (response == null) {
                return false;
            }

            long tag = response.getEnvelope().getDeliveryTag();
            String body = new String(
                    response.getBody(), StandardCharsets.UTF_8
            );

            try {
                businessHandler.accept(body);
                channel.basicAck(tag, false);
                return true;
            } catch (Exception failure) {
                channel.basicReject(tag, false); // Do not requeue; may route to DLX.
                throw failure;
            }
        });
    }
}
~~~

The snippet above performs acknowledgement **on the same channel** as `basicGet(queue, false)`, because a delivery tag is only valid within that channel. `basicReject(tag, false)` requests no requeue; the message only reaches a DLQ if the broker has an appropriate DLX and binding configured. For transient errors, a bounded retry/backoff policy is more appropriate than unconditional rejection. If `basicAck` fails due to a connection loss, the processing outcome may be uncertain and the message may be redelivered.

This is an **advanced** example: you must design transaction boundaries, error classification, retries, observability, and check the Spring AMQP/RabbitMQ version in use. Do not store the `channel`/delivery tag to ack on another thread after `execute` returns. For critical tasks, `@RabbitListener` or a container consumer is usually much easier to maintain.

## 12. When Is Polling Suitable, and When Is It Not?

| Scenario | Polling with `receive()` | Recommendation |
|---|---|---|
| Admin tool inspecting a test message from a queue | Suitable | Remember this operation can **remove the message** from the queue |
| Scheduled job consuming low-volume non-critical notifications | Can be suitable | Use a schedule, finite timeout, and monitor message counts |
| Checking for an empty queue in an integration test | Suitable under isolated conditions | Assert `null` against a dedicated test queue |
| Payment worker, invoicing, or critical task processing | Do not use plain non-transactional receive | `@RabbitListener` with clear ack/retry/idempotency |
| Systems handling thousands of messages/second | Continuous polling is a poor fit | Long-lived consumers with appropriate concurrency/prefetch |
| Waiting for an RPC response from another service | Another API is better suited | Use `convertSendAndReceive`/replyTo/correlation |
| Wanting to fetch "all currently available messages" | Must loop multiple times with races | Set a cap; do not treat a queue snapshot as stable |

**Avoid busy polling:** code like `while(true) { rabbitTemplate.receive("q", 0); }` can cause excessive round trips, spike CPU/broker load, and generate useless traffic when the queue is empty. Use a scheduler/backoff or switch to a listener.

## 13. Designing a Bounded Polling Job

Suppose a scheduled task needs to process **at most 20 messages per run**. The code below illustrates orchestration only; it **does not change the auto-ack nature** of `receive()`.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class BoundedPollingJob {
    private final RabbitTemplate rabbitTemplate;

    public BoundedPollingJob(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Scheduled(fixedDelayString = "${app.poll.interval-ms:2000}")
    public void poll() {
        int count = 0;
        while (count < 20) {
            Message message = rabbitTemplate.receive("metrics.sample.q", 0);
            if (message == null) {
                break;
            }

            String text = new String(
                    message.getBody(), StandardCharsets.UTF_8
            );
            System.out.println("sample=" + text);
            count++;
        }
        System.out.println("receivedCount=" + count);
    }
}
~~~

For `@Scheduled` to work, the application must enable scheduling, e.g., with `@EnableScheduling` in a Spring configuration. The property `app.poll.interval-ms` here is an **application-defined property**, not a standard RabbitMQ configuration. The queue `metrics.sample.q` is an illustrative name and must exist.

Explanation of design choices:

- `max 20` prevents a single run from occupying the thread indefinitely if the queue keeps receiving messages.
- `receive(..., 0)` avoids creating a new waiting consumer for each iteration inside the loop.
- If the queue is empty, the job exits early rather than spinning continuously.
- `fixedDelay` controls the interval between the **end of one run** and the **start of the next** in standard scheduler setups.
- **Not suitable for messages requiring guaranteed processing**, because exceptions while printing/writing/forwarding after `receive` do not automatically requeue the message.

If multiple instances run the same cron/scheduler, they will compete for messages; if business logic does not allow concurrency, a coordination mechanism or proper consumer group design is needed. If backpressure is required, pause polling or reduce the rate instead of using an infinite negative timeout.

## 14. Cases to Distinguish When Troubleshooting

| Symptom | What Could It Be? | What to Check |
|---|---|---|
| `receive()` returns `null` immediately | Queue is empty; default timeout = 0 | Check queue ready count, queue name, other consumers |
| `receive(queue, 2000)` returns `null` after ~2 seconds | No delivery arrived within the wait window | Do not confuse timeout with connect failure |
| `receive()` without queue name throws an error | `defaultReceiveQueue` not set | Use the queue-name overload or configure the default |
| Broker reports `404 NOT_FOUND`, channel closes | Queue does not exist in the current virtual host | Verify queue, permissions, topology, and vhost |
| `receiveAndConvert` throws conversion exception | Invalid body/contentType/DTO/type mapping | Inspect bytes, converter, and schema; remember the acked-message risk |
| `receive()` returns message, business logic fails, message missing from queue | Non-transacted template acked on receive | Choose an appropriate listener/ack strategy |
| Queue still has many messages, but poller frequently gets `null` | Other consumers taking deliveries, race, wrong vhost/queue | Observe consumer count, ready/unacked counts |
| CPU/broker requests spike when queue is empty | Busy-loop `receive(queue, 0)` | Add bounds/scheduler/backoff |
| Poller receives slowly despite messages present | Slow broker/network, temporary consumer, channel/caching, or flow control | Measure latency, connections/channels, timeouts, and logs on both sides |
| Does a message go to DLQ after poller fails? | Only if appropriate reject/nack/dead-lettering is configured | Do not assume non-transacted auto-ack produces DLQ entries |

### Do not confuse "queue is empty" with "no messages in the system"

A publish can fail because the exchange does not exist, routed to the wrong queue, returned as `NO_ROUTE`, or is waiting in another queue. Polling from `orders.pull.q` only answers **whether that queue has a deliverable message at that moment**. To trace a message's path, check publisher confirms/returns, exchanges, bindings, queue ready/unacked counts, and other consumers.

## 15. Connections, Channels, and Timeouts in Synchronous Consumption

`RabbitTemplate` obtains channels through `ConnectionFactory`; with `CachingConnectionFactory`, channels may be reused after the operation. When multiple threads call `receive` concurrently, channel availability affects application latency and timeouts.

- **Connection timeout:** time limit for establishing the network connection; distinct from waiting for a message.
- **Channel checkout timeout:** if caching is configured with a channel limit, callers may have to wait for a free channel before receiving.
- **receive timeout:** wait duration for a delivery once the appropriate receive operation begins.
- **Heartbeat:** detects AMQP connection loss; does not prove a polling job processed a message successfully.

A `receive(queue, -1)` can hold a thread/channel during a very long wait. If channels are scarce, multiple requests waiting indefinitely can exhaust resources. Use finite timeouts in workers or design a long-lived consumer when continuous waiting is needed.

Do not store a `Message` and assume a transaction/channel will stay open until business logic completes. For template-managed acks, holding onto the Java object longer does not change the delivery state already acknowledged to the broker.

## 16. Practice Testing Against a Real RabbitMQ Broker

To avoid interference from active listeners, use a **dedicated test queue** and stop all other consumers on that queue. Verify the topology has been created before running tests.

### Experiment A — Empty queue

~~~java
Message empty = rabbitTemplate.receive("orders.pull.q", 0);
assert empty == null;
~~~

Precondition: the test queue is genuinely empty and has no concurrent producers. For standard JUnit assertions, use AssertJ/JUnit instead of the `assert` keyword (since Java assertions may be disabled unless the JVM option is enabled).

### Experiment B — Receiving a single message

~~~java
rabbitTemplate.convertAndSend(
        "orders.pull.x", "order.created", "OrderCreated:O-1001");

Message received = rabbitTemplate.receive("orders.pull.q", 2_000);
if (received == null) {
    throw new AssertionError("Expected a message");
}
String payload = new String(
        received.getBody(), StandardCharsets.UTF_8);
if (!"OrderCreated:O-1001".equals(payload)) {
    throw new AssertionError("Unexpected payload: " + payload);
}
~~~

Precondition: no competing consumers, correct exchange/binding, and the publisher actually succeeded. To avoid flaky tests, integration tests need a stable test broker, a clean test queue, and appropriate publisher confirms where needed.

### Experiment C — Receiving a second time

After B receives the sole message:

~~~java
Message second = rabbitTemplate.receive("orders.pull.q", 0);
if (second != null) {
    throw new AssertionError("Unexpected second message");
}
~~~

Note that the message is removed from the queue; this is not a **peek** API that inspects data while leaving the message intact. Do not use polling on a production queue if you only want to visually inspect its contents.

### Experiment D — Timeout and timing measurement

With an empty queue, call `receive("orders.pull.q", 1_000)`. Measure elapsed time with `System.nanoTime()` and verify the result is `null`. Do not assert an exact 1000 ms duration because scheduling, network, JVM pauses, or resource overhead can cause variance.

### Experiment E — Conversion error

Set the JSON contentType on a message with malformed JSON or a body incompatible with the DTO, then call `receiveAndConvert`. Capture the exception and verify whether the message remains in the queue. On a non-transacted template, **the message is usually already acked during the receive step**, so there is no guarantee of redelivery after a conversion error.

### Experiment F — Manual ack via low-level API

On a dedicated queue, run `basicGet(queue, false)` once inside `execute(ChannelCallback)`; try `basicReject(tag, false)` and observe the DLQ (if configured) or `basicNack(tag, false, true)` to verify requeuing. Avoid creating an infinite poison-message loop; use a test environment, a limited consumer count, and stable message IDs.

### Expected Results Matrix

| Scenario | Call | API Result | Additional Verification |
|---|---|---|---|
| A | `receive(queue, 0)` | `null` | Queue is empty at test time |
| B | `receive(queue, 2000)` | `Message` | Payload and properties match |
| C | Second receive when only one message was sent | `null` | Not a peek; message was consumed |
| D | `receive(queue, 1000)` when empty | `null` after wait | Timeout is not exact to the millisecond |
| E | `receiveAndConvert` with invalid JSON | Converter error may occur | Was the message acked or still in a transaction? |
| F | Raw `basicGet(queue, false)` + reject/nack | Follows requeue flag and broker config | Do not use `receive()` to delay acks |

## 17. Self-Check Exercises

### Exercise 1 — Does calling receive 5 times guarantee 5 messages?

A queue has only 3 messages and no new producers. A thread calls `receive("q", 0)` five times. Is every call guaranteed to return a `Message`?

**Answer:** No. If there are no other consumers and no message-discard policies, the first three calls can retrieve the three messages, and the last two return `null`. In practice, other consumers or queue policies can alter the outcome; there is no guarantee of always getting five messages.

### Exercise 2 — Negative timeout

Does `receive("q", -1)` mean "try once and ignore errors" or "wait indefinitely"?

**Answer:** It requests waiting indefinitely, unless the connection fails or the operation is interrupted per the API semantics. It is unsuitable for HTTP request threads that require bounded response times.

### Exercise 3 — Difference between receive and receiveAndConvert

What does `receive("q")` return, and what does `receiveAndConvert("q")` return?

**Answer:** The first API returns `org.springframework.amqp.core.Message` or `null`; the second returns an object processed by `MessageConverter` or `null`. It is not guaranteed to be a JSON DTO unless a suitable converter is configured.

### Exercise 4 — Failure after receive

A service fetches a payment task using `receive()`, then fails while writing to the database. Why does the queue not redeliver the message automatically?

**Answer:** A template in non-transacted mode already acked at the receive layer. A business exception thrown after the method returns does not automatically turn into a consumer nack. Choose a different listener/ack strategy for critical business logic.

### Exercise 5 — basic.get with manual ack

Why must you use `Channel.basicGet(queue, false)` and ack on the **same channel**, rather than taking a delivery tag from a `Message` and acking on a new channel?

**Answer:** A delivery tag is only valid on the channel that delivered the message, and `RabbitTemplate.receive()` does not grant ownership of that channel to the caller after the call returns.

### Exercise 6 — Polling or listener?

A system receiving 20,000 events/second needs retries, DLQ, and duplicate handling. Do you choose a `receive(queue, 5000)` loop or `@RabbitListener`?

**Hint:** Prefer a long-lived listener container managing concurrency/prefetch, ack/retry/DLX, and idempotency. Polling with temporary consumers incurs overhead, makes post-`receive` outcomes hard to control, and is unsuitable for high throughput.

### Exercise 7 — Queue is empty even though producer logged "sent"

The producer calls `convertAndSend` successfully, yet `receive()` returns `null`. Name at least four possible causes.

**Hint:** Wrong routing key/binding, different exchange or vhost, another consumer already received it, producer lacks publisher confirms, message expired by TTL/overflow, or unroutable publish without returns enabled. `receive()` does not explain the full publish state.

### Exercise 8 — Creating a scheduled job

Write a job that runs every 5 seconds, fetches at most 10 non-critical messages per run, and exits immediately when the queue is empty. If the requirement changes so that critical messages must never be lost, how must the design change?

**Hint:** Use `@Scheduled` + a bounded `receive(queue, 0)` loop for non-critical data. For critical data, switch to a listener that acks after processing, or a raw channel with proper acks and error, idempotency, and DLQ strategies.

## 18. Project Implementation Checklist

- [ ] Choose the right queue (and virtual host), confirming the queue exists and has the right binding.
- [ ] When using the no-arg `receive()`, configure `defaultReceiveQueue`; otherwise, use the explicit queue-name overload.
- [ ] Distinguish `receiveTimeout = 0` (immediate `basic.get`), positive timeout (waiting temporary consumer), and negative timeout (indefinite wait).
- [ ] Handle `null` normally; do not treat it as an exception or proof the producer did not send.
- [ ] Do not decode `byte[]` arbitrarily; use contentType/encoding and a compatible JSON converter when needed.
- [ ] Understand that `receiveAndConvert` is not an API for fetching a batch of multiple messages.
- [ ] Remember that **non-transactional `receive()` acknowledges delivery at the receive layer**, without waiting for business code to succeed.
- [ ] Do not use plain `receive()` for tasks requiring guaranteed processing; choose `@RabbitListener` with appropriate ack/error handlers.
- [ ] If synchronous manual ack is mandatory, use `basicGet(..., false)` on an explicitly managed channel and test failure paths.
- [ ] Avoid tight busy-polling loops; use a scheduler/backoff, per-run message caps, and finite timeouts.
- [ ] Monitor queue ready/unacked counts, received message counts, conversion errors, consumer counts, and DLQs.
- [ ] Write real RabbitMQ tests for empty queue, message arrival, timeout, conversion failure, competing consumers, and lost connection.
- [ ] Check API documentation for your Spring AMQP version, especially options related to timeouts and consumer arguments.

## 19. Official References

- [Spring AMQP — Polling Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/polling-consumer.html): `receive` behavior, overloads, timeouts, and `receiveAndConvert`.
- [Spring AMQP — RabbitTemplate API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): signatures for `receive`, `setReceiveTimeout`, `setDefaultReceiveQueue`.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, Spring transaction scope, and rollback.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ack modes, concurrency, listener error handling.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): meaning of broker auto-ack and consumer manual acknowledgement.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, competing consumers, and how the broker dispatches deliveries.

**Key Takeaway:** `RabbitTemplate.receive()` is an API for **actively fetching a single message synchronously from a queue**, returning a `Message` or `null`. By default, it checks immediately via `basic.get`; a positive timeout uses a temporary consumer to wait. Most importantly, in non-transactional mode, the broker acknowledges the message at the receive step **before business code finishes processing it**. Therefore, use polling only for fitting scenarios and choose a consumer container/ack strategy when you need guaranteed per-message processing with retries and full observability.

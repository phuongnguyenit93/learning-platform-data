# replyTo, expiration, and priority

In Spring AMQP, a message does not consist solely of its **body**. Message properties can also specify where to send a response, how long the message is allowed to wait in a queue, and its priority when the broker picks the next message to dispatch. Three commonly encountered properties are **`replyTo`**, **`expiration`**, and **`priority`**.

This lesson belongs to the **Message Structure** chapter of the **SPRING_AMQP** module. We use **`RabbitTemplate`**, **`@RabbitListener`**, exchanges, queues, and RabbitMQ bindings to understand how these three properties behave in asynchronous processing; at the same time, we examine ACKs, retries, dead-lettering, transactions, and observability to prevent losing, duplicating, or processing expired messages.

After this lesson, you will be able to:

1. Explain why `replyTo` is a **reply address**, not a request-forwarding address.
2. Configure request/reply with `RabbitTemplate.convertSendAndReceive(...)` and `@RabbitListener`, distinguishing `replyTo`, `correlationId`, and timeouts.
3. Use `MessageProperties.setExpiration(...)` to set **per-message TTL** and distinguish it from `x-message-ttl` and `x-expires`.
4. Use `MessageProperties.setPriority(...)` with priority-capable queues to raise dispatch priority when a backlog exists.
5. Understand how these three fields interact with routing, prefetch, DLQs, publisher confirms, idempotency, and RabbitMQ limits across queue types and versions.

> API scope: **Spring AMQP over RabbitMQ AMQP 0-9-1**, i.e., `spring-rabbit`. AMQP 1.0 has its own properties and sender/receiver model; do not treat the examples below as a universal API for all AMQP clients.

## 1. Where do these three fields sit in message structure?

A Spring AMQP message normally has two parts:

- **`body`**: the payload bytes, such as the string `"order-123"` or JSON containing an event.
- **`MessageProperties`**: metadata such as `contentType`, `messageId`, `correlationId`, `replyTo`, `expiration`, `priority`, `deliveryMode`, and extension headers.

```mermaid
flowchart TD
    PUB[Application publishing message]
    MSG["AMQP message<br/>Body: order-123<br/>replyTo: rpc.responses<br/>expiration: 30000<br/>priority: 5<br/>correlationId: req-42"]
    EX{{Exchange}}
    Q[(Queue)]
    C[Consumer @RabbitListener]
    PUB --> MSG --> EX
    EX -->|routing key + binding| Q
    Q --> C
```

**Note:** exchanges use routing keys and bindings to decide **which queue receives the message**. The three properties covered here **do not replace routing keys or bindings**.

| Property | Type on AMQP 0-9-1 wire protocol | Example | Primary meaning |
| --- | --- | --- | --- |
| `replyTo` | Short string (reply address) | `"rpc.responses.client-a"` | Tells the request handler where to send the **reply** |
| `expiration` | Short string holding **milliseconds** | `"30000"` | Maximum duration the message may remain queued before expiring |
| `priority` | 8-bit unsigned integer, 0–255 | `5` | Broker prioritizes the message when the queue type supports it |
| `correlationId` (related) | Short string | `"req-42"` | Matches a reply back to its corresponding request |
| `messageId` (related) | Short string | `"event-123"` | Message/event identifier for tracking and deduplication |

`replyTo` and `correlationId` commonly appear together in request/reply, yet serve two different functions. `expiration` and `priority` often appear together in deadline/importance-sensitive job processing, yet are also independent mechanisms.

### 1.1. Setting properties with Spring AMQP

`RabbitTemplate.convertAndSend` has an overload accepting a `MessagePostProcessor`, allowing you to adjust `MessageProperties` **after the converter builds the message and before it is sent**:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class ExamplePublisher {

    private final RabbitTemplate rabbitTemplate;

    ExamplePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",             // exchange
                "order.confirmed",           // routing key
                orderId,                     // converted body
                message -> {
                    var props = message.getMessageProperties();
                    props.setMessageId("evt-" + orderId);
                    props.setCorrelationId("trace-" + orderId);
                    props.setExpiration("30000");  // 30 seconds in queue
                    props.setPriority(5);
                    // Omit replyTo if this is a one-way event.
                    return message;
                });
    }
}
```

In this example, `replyTo` is intentionally omitted because `order.confirmed` is a **one-way event** requiring no response over RabbitMQ. `expiration` and `priority` only take practical effect if the target queue and broker support them.

## 2. `replyTo`: where to send the request's response

### 2.1. The request/reply pattern

In an RPC interaction over RabbitMQ, the requester sends a message to a request queue. The responder receives and processes it, then sends a response message to the address specified in the request's `replyTo`.

```mermaid
sequenceDiagram
    participant API as Requester (RabbitTemplate)
    participant Q as rpc.requests queue
    participant Worker as Responder (@RabbitListener)
    participant Reply as Reply address/queue
    API->>Q: Request (replyTo, correlationId)
    Q->>Worker: Delivery
    Worker->>Worker: Compute result
    Worker->>Reply: Publish reply (matching correlationId)
    Reply-->>API: Deliver reply
    API->>API: Correlate reply with request
```

`replyTo` does not automatically create a reply queue merely by existing in properties. The requester must use a **real reply-receiving mechanism**, such as RabbitMQ's Direct Reply-To or a dedicated queue with an active consumer.

### 2.2. `replyTo` vs. `correlationId` and routing key

| Field | Question answered | Example |
| --- | --- | --- |
| Routing key when sending request | Where will the exchange route the request? | `rpc.calculate` |
| `replyTo` | To which address should the result be sent? | `rpc.replies.client-a` |
| `correlationId` | Which request does this reply belong to? | `req-2026-001` |
| `messageId` | How is this specific message identified? | `msg-calculate-001` |

Suppose a client issues three requests concurrently. All three can share the **same reply queue**, provided each reply is matched to the right request via `correlationId` (or the template's correlation mechanism). If the responder fails to preserve correlation, the client can time out or be unable to determine which request produced a result.

### 2.3. Simple pattern: `convertSendAndReceive` + returning a value from `@RabbitListener`

In Spring AMQP, `RabbitTemplate` has built-in request/reply support. To run the example, the `rpc.calculate` queue must exist (created beforehand by `RabbitAdmin` or provisioning).

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class CalculationRpcClient {

    private final RabbitTemplate rabbitTemplate;

    CalculationRpcClient(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    String calculate(String input) {
        Object result = rabbitTemplate.convertSendAndReceive(
                "",                 // default exchange
                "rpc.calculate",    // request queue
                input);

        if (result == null) {
            throw new IllegalStateException("RPC reply timeout");
        }
        return (String) result;
    }
}
```

Responder:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class CalculationRpcServer {

    @RabbitListener(queues = "rpc.calculate")
    public String calculate(String request) {
        // Illustrative: real business logic may access a DB/API.
        return "result-for-" + request;
    }
}
```

When a `@RabbitListener` method returns a value, the listener infrastructure can automatically build a reply message and send it to the request's `replyTo`. On the client side, `RabbitTemplate` manages the reply destination and correlation per configuration. With the default converter, simple String request/reply works out of the box; for DTO/JSON payloads, both sides need compatible converters.

**Do not manually call `setReplyTo(...)` in the `convertSendAndReceive` example above**: the template sets the reply address and matches responses automatically in the standard flow.

### 2.4. RPC timeout differs from message TTL

Per Spring AMQP documentation, `convertSendAndReceive(...)` **defaults to waiting around 5 seconds** and returns `null` if no reply arrives. This can be configured:

```java
@Bean
RabbitTemplate rpcRabbitTemplate(
        org.springframework.amqp.rabbit.connection.ConnectionFactory factory) {

    RabbitTemplate template = new RabbitTemplate(factory);
    template.setReplyTimeout(3_000L); // 3 seconds
    return template;
}
```

If Spring Boot already auto-configures `RabbitTemplate`, normally customize the existing bean or use version-appropriate properties to avoid accidentally creating two separate templates.

**`replyTimeout`** is **how long the client waits for a response**. It **does not cancel** the request in the queue, stop an already-running consumer, or undo side effects after the client stops waiting.

**`expiration`** on the message is the TTL evaluated by RabbitMQ while the message remains in the queue. For instance, if a request has `expiration="30000"` while the client has `replyTimeout=3000ms`: after 3 seconds the client times out, whereas the request may still be queued or already processed by a worker. Hence, retrying RPC calls without idempotency easily executes business actions twice.

### 2.5. RabbitMQ Direct Reply-To

RabbitMQ supports the **`amq.rabbitmq.reply-to`** pseudo-queue so replies travel straight through the broker to the requester's channel/connection. When RabbitMQ supports it, `RabbitTemplate` generally **prefers Direct Reply-To** in its default RPC setup instead of creating a dedicated reply queue per request.

Characteristics:

- No physical queue named `amq.rabbitmq.reply-to` needs to be declared.
- No durable buffer exists for replies; the delivery model is **at-most-once for replies**.
- If the requester disconnects or misses the reply, the reply can be lost.
- `DirectReplyToMessageListenerContainer` helps the template manage receiving replies and correlation.
- A reply being accepted by the broker does not guarantee the requester actually received the response.
- Direct Reply-To is convenient for relatively short RPCs where results can be re-requested upon timeout.

**If losing a reply is unacceptable**, evaluate using a real reply queue with matching durability and recovery policies; you will need to manage correlation/consumers and ensure the underlying business result is not duplicated.

### 2.6. Configuring a fixed reply queue

When not using Direct Reply-To, the requester can use a dedicated reply queue, such as `rpc.replies.client-a`. In this setup:

1. The reply queue must exist with appropriate consume permissions.
2. The client runs a dedicated reply listener/container wired to `RabbitTemplate`.
3. Each template/client instance needs its **own reply queue** unless an appropriate distribution/correlation mechanism is configured: multiple instances competing on one reply queue can steal each other's replies.
4. Replies must carry the matching `correlationId` for the request; within `RabbitTemplate`, Spring handles correlation per configuration.
5. If TTL or a DLQ applies to replies, define how late responses are handled.

Do not simply call `setReplyAddress("rpc.replies.client-a")` expecting `RabbitTemplate` to receive replies automatically: when using a fixed address, you must configure a **reply listener container** per the documentation.

### 2.7. `@SendTo` as a fallback when a request lacks `replyTo`

A listener can declare a default reply destination:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.stereotype.Component;

@Component
class DefaultReplyServer {

    @RabbitListener(queues = "rpc.calculate")
    @SendTo("rpc.default-replies")
    public String calculate(String request) {
        return "result-for-" + request;
    }
}
```

`@SendTo("rpc.default-replies")` here uses the default exchange with the queue name as routing key. **`@SendTo` is only used when the inbound message lacks `replyTo`/`replyToAddress`**; if the requester already specified `replyTo`, that address takes precedence. The lab must ensure queue `rpc.default-replies` exists before running.

The `@SendTo` pattern is handy when there is a default reply destination, but it does not eliminate the need for correlation when multiple RPCs run concurrently.

## 3. `expiration`: maximum queue wait time for a message

### 3.1. `expiration` is a relative TTL, not a timestamp

In AMQP 0-9-1, the `expiration` field is a **string containing an integer number of milliseconds**:

| Value | Meaning | Valid? |
| --- | --- | --- |
| `"5000"` | 5 seconds | Yes |
| `"60000"` | 1 minute | Yes |
| `"0"` | 0 ms: deliver immediately if ready consumer conditions allow, otherwise expire | Yes, though semantics must be understood |
| `"2026-11-26T12:00:00Z"` | Absolute ISO 8601 timestamp | **Not** a valid RabbitMQ `expiration` value |
| `"5s"` | String with time unit suffix | **Not** a valid TTL format |

RabbitMQ interprets `expiration="30000"` to mean the message may be held for at most **30,000 ms in a queue** before the broker discards or dead-letters it per configuration. This is not a deadline for a task once it is already being processed.

### 3.2. Sending a message with per-message TTL

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class ExpiringNotificationPublisher {

    private final RabbitTemplate template;

    ExpiringNotificationPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void sendOneTimeCode(String userId) {
        template.convertAndSend(
                "notifications.events",
                "otp.created",
                userId,
                message -> {
                    var props = message.getMessageProperties();
                    props.setMessageId("otp-" + java.util.UUID.randomUUID());
                    props.setExpiration("30000"); // wait at most 30 s
                    return message;
                });
    }
}
```

If no consumer is ready within 30 seconds, the message becomes eligible for expiration in the queue. Once delivered to a consumer, `expiration` **is not a timer that aborts the Java method**. For OTPs, the consumer should still check `expiresAt` in the payload or verify validity before sending or applying side effects.

### 3.3. Distinguishing three TTL mechanisms

| Mechanism | Where configured | Example | Effect |
| --- | --- | --- | --- |
| **Per-message TTL** | Message property `expiration` | `"30000"` | Bounds the age of **that specific message** in a queue |
| **Per-queue message TTL** | Queue argument `x-message-ttl` or RabbitMQ policy `message-ttl` | `60000` (number) | Bounds the age of **messages in that queue** |
| **Queue TTL** | Queue argument `x-expires` or policy `expires` | `600000` | Deletes **the queue itself** after eligible idle duration |

`x-message-ttl` and `x-expires` are completely different things. Queue `x-expires` does not mean messages inside expire after that many ms while the queue stays active.

### 3.4. Declaring queue TTL in Spring AMQP

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class NotificationQueues {

    @Bean
    Queue expiringJobs() {
        return QueueBuilder.durable("notifications.otp.q")
                .ttl(60_000)        // x-message-ttl: 60 seconds
                .build();
    }
}
```

Here `QueueBuilder.ttl(int)` sets `x-message-ttl` (message TTL), **not `x-expires`**. To have a queue expire when unused requires its own argument/feature. In production, if operations owns the topology, queues should be provisioned via IaC/policies; never casually change arguments on an existing queue.

When **both** `expiration="30000"` on a message and `x-message-ttl=60000` on the queue are present, RabbitMQ applies the **shorter** TTL, i.e., 30 seconds. If a message has a 120-second TTL but the queue allows only 60 seconds, the effective limit is 60 seconds.

### 3.5. TTL is evaluated per queue; fan-out to multiple queues can expire differently

An event can flow through a topic exchange to multiple queues:

```mermaid
flowchart LR
    X{{orders.events}}
    Q1[(email.q<br/>message TTL 30s)]
    Q2[(audit.q<br/>message TTL 10m)]
    E[Email worker]
    A[Audit worker]
    X --> Q1 --> E
    X --> Q2 --> A
```

The two queues receive independent copies of the message. The same event can expire in `email.q` while remaining in `audit.q`. Expiring in one queue **does not delete copies** in other queues. This is why a single TTL field should never be treated as a system-wide “event cancellation”.

### 3.6. Expiration, dead-lettering, and queue metrics

In RabbitMQ, when a message expires:

- The broker **does not deliver** expired messages to consumers via normal delivery.
- If the queue has a properly configured **dead-letter exchange**, expired messages can be dead-lettered; without a valid DLX target, messages may be dropped.
- **Physical reclamation and stats updates** can lag behind the TTL instant, especially with per-message TTL. Expired messages may still be counted in queue stats until the broker reaches them for expiration processing.
- On classic queues, low-priority messages sitting behind high-priority ones may delay TTL detection/removal due to how RabbitMQ manages the head of the queue.
- A rejected/requeued message can retain its original expiration rules per broker behavior, rather than resetting a full fresh TTL on every retry.

With **per-message TTL**, RabbitMQ typically dead-letters when the message reaches the head of the queue (quorum/classic have distinct rules and additional mechanics when policies change). Modern quorum queues include priority-bucket TTL scanning mechanisms. Therefore, **TTL is a delivery eligibility boundary, not a guarantee that queue counters drop instantaneously**.

### 3.7. TTL is not a retry delay

A common mistake is setting `expiration="5000"` on the main message expecting RabbitMQ to **wait 5 seconds before delivering the message**. In reality, if a consumer is ready, the message can be delivered immediately; TTL only caps the maximum wait time.

To implement **delayed retries**, you typically need a retry queue with no consumers, a TTL, and a DLX routing back to the processing queue, or a broker-supported delayed-message mechanism. Avoid infinite retry cycles and define exactly how each retry updates expiration/headers.

Do not use TTL as a substitute for a **business deadline**. Once a message enters a consumer, also check `expiresAt` or current business state before executing irreversible actions.

## 4. `priority`: queue dispatch priority for messages

`priority` is a **message property** specifying the priority of that message when RabbitMQ picks the next delivery **if the queue supports message priorities**. Higher numbers generally mean higher priority.

### 4.1. For classic queues, `x-max-priority` must be declared

On a classic queue, if the producer sets `MessageProperties.priority=5` but the queue lacks `x-max-priority`, RabbitMQ **does not turn the queue into a priority queue automatically**.

Example configuring a classic priority queue:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class PriorityQueueConfig {

    static final String JOBS_QUEUE = "jobs.priority.v1";

    @Bean
    Queue priorityJobs() {
        return QueueBuilder.durable(JOBS_QUEUE)
                .withArgument("x-queue-type", "classic")
                .maxPriority(5)
                .build();
    }
}
```

`maxPriority(5)` sets `x-max-priority=5`. This is a **queue declaration argument**; do not attempt to change it on an existing queue simply by editing the bean and restarting, as RabbitMQ may return `PRECONDITION_FAILED` for mismatched arguments.

RabbitMQ recommends choosing a **small number of priority levels** (e.g., 2–4 useful levels) because classic priority queues incur extra CPU and memory overhead. Messages without a priority property are treated as priority **0** in classic queues; priorities higher than the queue's max are capped at the ceiling.

### 4.2. Sending messages with `priority`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class PriorityJobPublisher {

    private final RabbitTemplate template;

    PriorityJobPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void send(String jobId, int priority) {
        if (priority < 0 || priority > 5) {
            throw new IllegalArgumentException("priority must be 0..5");
        }

        template.convertAndSend(
                "",                       // default exchange
                PriorityQueueConfig.JOBS_QUEUE,
                jobId,
                message -> {
                    message.getMessageProperties().setPriority(priority);
                    return message;
                });
    }
}
```

You can test:

```java
publisher.send("daily-report", 1);
publisher.send("fraud-check", 5);
publisher.send("weekly-summary", 2);
```

If **all three are waiting in the queue**, a priority queue can dispatch `fraud-check` ahead of `weekly-summary`, followed by `daily-report`. If `daily-report` was already delivered to a consumer before `fraud-check` was published, the higher priority **does not recall** the already-delivered message.

### 4.3. Classic and quorum queues differ across RabbitMQ versions

| Queue type / RabbitMQ version | Message priority |
| --- | --- |
| **Classic** | Requires `x-max-priority` on queue declaration; messages without priority default to 0 |
| **Quorum prior to RabbitMQ 4.0** | No message priority mechanism like classic priority queues |
| **Quorum RabbitMQ 4.0–4.2** | Maps to two priority groups (normal/high) with roughly a 2:1 dispatch ratio |
| **Quorum from RabbitMQ 4.3** | **32 strict priority levels from 0 to 31**, no `x-max-priority` needed |
| **RabbitMQ stream** | Different storage and reading model; AMQP 0-9-1 priority queue assumptions do not directly apply |

In quorum 4.3+, `x-max-priority` **is not a switch to enable priority** and does not need to be set. Messages without a priority default to **4**; priorities outside 0–31 are clamped to the bounds. Consumer prefetch, redelivery, and concurrent processing still affect observed completion order.

Always **verify the actual RabbitMQ version and queue type** in your environment before choosing priority numbers or designing SLAs. An example written for classic queues should not be copied blindly to quorum queues.

### 4.4. Message priority vs. consumer priority

| Message priority | Consumer priority |
| --- | --- |
| **Which message** is pulled from the queue first? | **Which consumer** receives messages when ready? |
| Producer sets `MessageProperties.priority` | Consumer registers `x-priority` argument; Spring provides `@RabbitListener(priority = "...")` |
| Classic requires `x-max-priority` | Does not require `x-max-priority` |
| Lets urgent jobs jump ahead of normal jobs in backlog | Lets primary workers take work, with fallbacks stepping in when primaries are blocked |
| Does not guarantee **completion** time | Does not guarantee only a single consumer runs |

These two mechanisms are independent. If a requirement states “VIP jobs must only run on VIP workers”, setting priority alone **is not sufficient**; separate queues/routing or dedicated access controls are required.

### 4.5. Prefetch and ACK change what you observe

Suppose a consumer has `prefetch=20`:

1. The broker has already dispatched 20 normal messages to the consumer, unacked.
2. An urgent `priority=5` message arrives in the queue.
3. The broker cannot “revoke” deliveries already in flight.
4. The urgent message must wait until the consumer has free prefetch capacity and the broker dispatches again from the queue.
5. Multiple parallel consumers can also **finish** normal messages before an urgent one.

Therefore, when testing priority, **stop consumers first, build a backlog spanning priority levels, then start a consumer with low prefetch**. Priority is a dispatch rule, not a global completion order guarantee.

## 5. Using `replyTo`, `expiration`, and `priority` together

All three properties can coexist on **the same request message**:

```text
Exchange:       "" (default exchange)
Routing key:    "rpc.priority-requests"
Body:           "recalculate:order-123"

messageId:      "req-msg-123"
correlationId:  "req-123"
replyTo:        "rpc.replies.client-a"
expiration:     "10000"      (10-second request TTL)
priority:       5            (request priority level)
```

**Correct interpretation:**

- The exchange routes the request to queue `rpc.priority-requests` by routing key.
- If the queue supports message priority, it **considers `priority=5` when dispatching** from the ready backlog.
- If the request waits past its validity window, `expiration="10000"` causes it to expire in the queue (per TTL mechanics).
- When a worker receives and processes it, `replyTo` indicates where to send the reply; `correlationId` helps the client identify it as the reply to request `req-123`.
- The **request's** `expiration` does not automatically apply a TTL to the **reply**, nor does it force the client to wait exactly 10 seconds.
- A request delivered to a worker before TTL expiry can still finish after more than 10 seconds. The client needs appropriate timeouts, status checks, and idempotency.

### 5.1. When using `convertSendAndReceive`, do not arbitrarily overwrite `replyTo`

You can set `expiration` and `priority` on an RPC request via `MessagePostProcessor` while letting `RabbitTemplate` manage the reply side:

```java
@Service
class PriorityRpcClient {

    private final RabbitTemplate template;

    PriorityRpcClient(RabbitTemplate template) {
        this.template = template;
    }

    String request(String orderId) {
        Object reply = template.convertSendAndReceive(
                "", "rpc.priority-requests", orderId,
                message -> {
                    var props = message.getMessageProperties();
                    props.setExpiration("10000");
                    props.setPriority(5);
                    // Do not call setReplyTo here.
                    return message;
                });

        if (reply == null) {
            throw new IllegalStateException("No RPC response before timeout");
        }
        return (String) reply;
    }
}
```

For `priority` to take effect on a **classic queue**, `rpc.priority-requests` must be declared with `x-max-priority`. For quorum queues, semantics depend on the RabbitMQ version as shown in section 4.3.

If you want to build a manual RPC flow and **set `replyTo` yourself**, you must manage consuming replies, correlation, timeouts, and late responses yourself. That is a larger design task than simply setting one property.

### 5.2. Suppose the request expires before a worker picks it up

```mermaid
flowchart TD
    S["Publish request<br/>TTL=10s, priority=5"]
    R{Request delivered<br/>before TTL expires?}
    W[Worker processes request]
    E[Request expired in queue]
    RE[Responder sends reply to replyTo]
    DL{Queue has valid DLX?}
    D[Dead-lettered per config]
    Z[Dropped from queue]
    TIME[Requester may time out]
    S --> R
    R -->|Yes| W --> RE
    R -->|No| E --> DL
    DL -->|Yes| D
    DL -->|No| Z
    D --> TIME
    Z --> TIME
    RE --> TIME
```

`TIME` is **one possibility**, not inevitable: if the reply returns before `replyTimeout`, the requester receives the result normally. TTL stops the request from being delivered after expiring in the queue; timeout is a **requester-side** decision.

## 6. Reliable design with these three properties

### 6.1. Publisher confirms and returns

`RabbitTemplate.convertAndSend` returning after a publish call does not mean the consumer has processed the message. For critical messages:

- Enable publisher confirms and handle `CorrelationData`/confirm callbacks accordingly.
- Enable publisher returns with `mandatory` when unroutable messages must be detected.
- Record `messageId`/`correlationId` for tracing.
- Do not confuse **publisher confirm correlation data** with **message `correlationId`** used for request/reply matching: they serve two different confirmation layers.

When a request is accepted by the broker yet times out on the client, **never assume the request did not run**.

### 6.2. ACK, retry, DLQ

With `@RabbitListener`, the container's ACK mode and error handler govern whether a message is requeued or dead-lettered. Setting `priority=5` or `expiration="10000"` **does not configure ACK/retry**.

- Transient errors: bounded retries with backoff and attempt limits.
- Permanent errors: reject without requeue, route to DLQ if topology defines an appropriate DLX.
- Poison messages: avoid unbounded retry loops clogging the queue.
- Redelivery: can alter ordering; on newer quorum queues, returned messages follow specific priority handling rules.
- Idempotency: the same `eventId`/`requestId` must not cause duplicate side effects when the requester retries or the broker redelivers.

**TTL must not be used as a “no-DLQ needed solution”**. An expired message can carry diagnostics worth investigating, especially when SLAs are breached.

### 6.3. Transactions and outbox

If a database transaction commits and the application crashes before publishing, the event can be lost regardless of `priority` or `expiration`. When events originate from important DB mutations, evaluate **transactional outbox** or an equivalent consistency pattern; the receiver also needs idempotency.

For state-mutating RPCs, a client timeout must not be equated with rolling back the worker's transaction. Separate **job status** from **returned response** so retries remain safe.

### 6.4. Business deadline vs. TTL

A helpful pattern for deadline-sensitive tasks:

```json
{
  "eventId": "evt-123",
  "orderId": "ord-123",
  "createdAt": "2026-11-26T08:00:00Z",
  "expiresAt": "2026-11-26T08:00:30Z",
  "priorityClass": "urgent"
}
```

Include `expiresAt` in the payload for the consumer to verify **right before applying side effects**; include `expiration="30000"` in AMQP properties so the broker bounds **queue wait time**. Account for delays between publish and enqueue as well as replays/retries. Never assume request `expiration` is preserved unchanged across every form of republishing.

Meanwhile, `priorityClass` is a **business rule**: the producer maps it to `MessageProperties.priority` according to queue type/version; never blindly trust arbitrary priority numbers supplied by external clients.

## 7. Common configuration mistakes

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| RPC returns `null` even though worker logs show processing | Reply arrived after timeout, wrong `replyTo`/reply listener, correlation mismatch | Check `replyTimeout`, reply destination, correlation, and logs on both sides |
| Reply lost when requester disconnects | Direct Reply-To has no buffer, at-most-once | Handle idempotent retries or use a real reply queue when durability is needed |
| `@SendTo` is set yet replies go elsewhere | Request's `replyTo` takes precedence over `@SendTo` | Inspect request properties and actual reply queues |
| Request exceeded TTL yet still shows in queue stats | Per-message TTL may not yet be physically reclaimed | Watch queue age and DLX activity; do not assume it will still be delivered |
| `expiration="30s"` does not work | RabbitMQ expects an integer ms string, not unit suffixes | Use `"30000"` |
| `expiration` set yet worker runs slowly | TTL governs queue wait time, does not interrupt in-flight execution | Add deadline checks in business logic |
| `priority=5` yet FIFO order barely changes | Classic queue missing `x-max-priority` or queue has no backlog | Check queue arguments/type and test with a backlog |
| Changing `x-max-priority` throws `PRECONDITION_FAILED` | Queue already exists with different arguments | Create a new queue version and cut over routing; never recklessly delete a queue with backlog |
| Low-priority messages starve forever | High-priority traffic arrives continuously, strict priority, or under-capacity | Separate queues/SLAs, rate-limit high priority, dedicate workers |
| Retrying the same request creates two records | Client timed out/retried after worker already committed | Use idempotency keys and reconcile state |
| DLQ empty despite messages expiring | Missing DLX/route, or expired messages have not reached dead-lettering point | Inspect policy, bindings, and queue-type TTL behavior |
| Message published yet no reply arrives | Publisher confirm is not consumer ACK or reply confirmation | Trace from request queue to listener, then separately along reply path |

## 8. Hands-on exercises per property

**Setup:** Local/test RabbitMQ and a Spring Boot application with `spring-rabbit`, `RabbitTemplate`, and `@RabbitListener`. Provision lab queues using `RabbitAdmin`/`Declarables` or management tools. Use dedicated lab names; never modify arguments on production queues holding live data.

### Exercise A — Observing `replyTo` and `correlationId`

1. Create queue `rpc.calculate` and a listener returning a string.
2. Call `RabbitTemplate.convertSendAndReceive("", "rpc.calculate", "123")`.
3. Inspect request properties in debugger/logs: `replyTo` and `correlationId` set by the template mechanism.
4. Increase server processing delay past `replyTimeout`; check whether the client receives `null` or throws an application exception.
5. Stop the client before the server replies; observe Direct Reply-To behavior.
6. Test `@SendTo` on the listener with a request lacking `replyTo`, then with a request carrying `replyTo` to compare precedence.

**Completion criteria:** distinguish request routing, reply destination, and correlation; explain why timeouts do not cancel work already accepted by a worker.

### Exercise B — Observing `expiration`

1. Create queue `lab.expiration.q` and pause its consumer.
2. Publish a message with `setExpiration("5000")`.
3. After more than 5 seconds, start the consumer and verify the message is not delivered as a valid active message.
4. Enable DLX/DLQ with matching topology, repeat, and observe the expired message entering the DLQ (noting physical reclamation may lag).
5. Create another queue with `x-message-ttl=3000` and send a message with `expiration="5000"` to verify the shorter limit wins.
6. Test `x-expires` separately and explain why it governs **queue** lifecycle, not individual message lifetime.

**Completion criteria:** do not confuse TTL with timeout, delay, or queue expiry.

### Exercise C — Observing `priority`

1. Create classic queue `lab.priority.q` with `x-max-priority=5`.
2. With no consumer running, publish jobs with priorities 1, 5, and 2.
3. Start a single consumer with low prefetch and observe the delivery order from the backlog.
4. Repeat on a classic queue **without** `x-max-priority`.
5. Keep the consumer running before publishing to see that priority does not reorder deliveries already dispatched.
6. If your environment includes quorum 4.2 and 4.3+, compare two-bucket semantics against 32 strict levels.

**Completion criteria:** know which queues support priority and explain why priority does not guarantee completion order.

### Exercise D — Combining all three properties

1. Create a priority request queue and a reply mechanism per lab configuration.
2. Send 10 normal requests and one urgent request with `priority=5` and `expiration="10000"`.
3. Attach `correlationId`/requestId to correlate responses across concurrent requests.
4. Deliberately induce a requester-side timeout; retry with the same requestId and verify idempotent handling.
5. Measure queue wait time, worker processing time, RPC timeout, DLQ count, and redelivery count.
6. Summarize: which fields affect reply routing, queue expiration, and dispatch priority, and which concerns must be solved at the business layer.

## 9. Production readiness checklist

- **`replyTo`:** Do you truly need RPC over the broker? Can replies be lost with Direct Reply-To? Do timeouts trigger client retries? Are correlation and idempotency solid?
- **`expiration`:** Is TTL set on the message or queue, and is the unit milliseconds? Is there a payload deadline checked after receipt? Have DLX/DLQ and replay been tested?
- **`priority`:** Which queue type and RabbitMQ version are running? Does classic have `x-max-priority`? Do prefetch/concurrency dilute priority effects? Is there starvation risk?
- **Operations:** Are publisher confirms/returns, queue depth/age, reply timeout rate, DLQ, retries, correlationId/messageId, and end-to-end latency monitored?
- **Deployment:** Have application and operations teams aligned on queues/exchanges/bindings, arguments/policies, access permissions, and migration plans?

## 10. Key Takeaways

**`replyTo` determines where replies are sent** in request/reply designs; `correlationId` matches replies back to requests. **`expiration` controls message TTL in the queue**, expressed as an integer millisecond string, not an overall processing deadline. **`priority` affects queue dispatch order when supported by the queue type and RabbitMQ version**, and cannot recall messages already dispatched to consumers.

These three fields enrich the **body**, but do not replace exchanges, routing keys, bindings, ACKs, publisher confirms, retries, dead-lettering, or idempotency. Reliable asynchronous processing in Spring AMQP requires designing **message properties, business contracts, and broker operations** together.

### References

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `RabbitTemplate.sendAndReceive`, `convertSendAndReceive`, correlation, reply timeout, and reply queues.
- [Spring AMQP — Reply Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): `@RabbitListener` return values, `@SendTo`, and `replyTo` precedence.
- [Spring AMQP — MessageProperties API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/MessageProperties.html): `setReplyTo`, `setExpiration`, `setPriority`.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate` and `MessagePostProcessor`.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): pseudo-queue, at-most-once, and reply loss risks.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-message/per-queue TTL, expiration timing, and dead-lettering.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): classic/quorum priority, `x-max-priority`, prefetch, and ordering impact.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): expired/rejected messages, DLX, and dead-letter reasons.

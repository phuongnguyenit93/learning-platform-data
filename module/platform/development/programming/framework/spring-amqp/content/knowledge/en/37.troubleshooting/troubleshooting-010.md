# RPC Timeouts, Correlation Mismatches, and Late Replies

## 1. The Problem: Does Missing a Reply Mean the RPC Failed?

In the **Troubleshooting** chapter of the **SPRING_AMQP** module, we have worked with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, retries, dead-lettering, and RabbitMQ observability tools. One tricky failure in asynchronous systems is **messaging-based RPC (request/reply)**: the requester sends a message to a worker, waits for a result, and either **times out** or receives a reply with a mismatched correlation.

For example, the Order API asks the Pricing Service for a SKU's price:

1. Order API calls `RabbitTemplate.convertSendAndReceive(...)`.
2. `RabbitTemplate` attaches `replyTo` and **correlation** metadata to match the answer.
3. RabbitMQ routes the request to `pricing.quote.requests.q`.
4. The Pricing worker computes the price and sends a reply to `replyTo`.
5. `RabbitTemplate` matches the reply to the pending request and returns the result to Order API.

Any of these failures can happen:

- **Request never reached the worker**: wrong exchange, routing key, queue, vhost, permissions, or connection.
- **Request reached the worker, yet the worker is slow**: downstream DB/API stall, retries, overload, or work taking longer than the timeout.
- **Worker finished, yet the reply never reached the requester**: wrong `replyTo`, network drop, requester crashed, or Direct Reply-To dropped the reply.
- **Reply arrived yet failed to match**: missing or wrong `correlationId`, wrong correlation key, duplicate correlation, or another consumer pulled from the reply queue.
- **Reply arrived after the requester gave up**: known as a **late reply**; this does not prove the business operation failed.

> **Diagnostic principle:** A timeout means **outcome unknown within the time budget**, not "the worker never ran" or "safe to retry with a new business ID." Trace the request, broker delivery, worker commit, reply routing, correlation, and response timing.

This article explains **Spring AMQP over AMQP 0-9-1** request/reply mechanics, compares Direct Reply-To against fixed reply queues, details `replyTimeout`, `replyTo`, and `correlationId`, and shows how to gather evidence, test faults, and recover safely.

## 2. The Path of an RPC and Four Distinct IDs

### 2.1. Normal Flow

```mermaid
sequenceDiagram
    participant API as Requester / Order API
    participant T as RabbitTemplate
    participant MQ as RabbitMQ
    participant W as @RabbitListener Pricing
    API->>T: convertSendAndReceive(sku)
    Note over T: Generate correlationId / replyTo<br/>register pending reply
    T->>MQ: Publish request -> pricing.quote.requests.q
    MQ->>W: Deliver request
    W->>W: Compute price / persist business state if needed
    W->>MQ: Publish reply to request.replyTo<br/>preserving correlation
    MQ->>T: Reply delivered to requester
    Note over T: Match pending correlation
    T-->>API: Return result
```

**There are at least four different identifiers:**

| Attribute | Purpose | Interchangeable? |
| --- | --- | --- |
| `correlationId` | Matches one **reply** to one **pending** request in the client/template | Does not replace a business ID or confirm processing |
| `replyTo` | Specifies **the destination address** where the worker sends the reply | Not a correlation key and does not prove the requester is alive |
| `messageId` | Identifies a message/event in the application or logs | Not automatically equal to `correlationId` |
| `operationId` / idempotency key | Identifies a **logical business mutation** across retries | **Must stay stable** across timeouts or disconnects |

`CorrelationData` is also a Spring class used for **publisher confirms**: it links a **publish attempt** to a broker confirm/return, which is **different** from `messageProperties.correlationId` used for request/reply. Do not confuse them just because both contain the word "correlation."

### 2.2. A Typical AMQP Request

```text
exchange       = pricing.rpc.x
routingKey     = pricing.quote
queue          = pricing.quote.requests.q
replyTo        = amq.rabbitmq.reply-to     (value sent by client)
correlationId  = 92c5...                  (managed by template)
messageId      = 74f1...                  (logical request/event)
contentType    = text/plain
body           = SKU-2026-001
```

When Direct Reply-To is used, RabbitMQ translates `reply-to` into a **requester-specific** address like `amq.rabbitmq.reply-to.<opaque>` for the worker to reply to. This is not an ordinary durable queue; never declare, purge, or attach a DLX to that address.

With a fixed reply queue, `replyTo` can be a real queue name such as `orders.rpc.reply.pod-a`. In both approaches, **the worker must reply to the exact `replyTo` it received**, and Spring or the responder code must preserve proper correlation.

## 3. `RabbitTemplate` Timeout Behavior

Spring AMQP offers two families of methods:

- `sendAndReceive(...)`: sends and receives raw `org.springframework.amqp.core.Message`.
- `convertSendAndReceive(...)`: converts an object to a message, then converts the reply back using a `MessageConverter`.

By default, send-and-receive methods **time out after 5 seconds and return `null`**. Adjust this via `RabbitTemplate.setReplyTimeout(milliseconds)`. The unit is **milliseconds**, not seconds.

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;

@Bean
RabbitTemplate pricingRpcTemplate(ConnectionFactory connectionFactory) {
    RabbitTemplate template = new RabbitTemplate(connectionFactory);
    template.setReplyTimeout(3_000L); // 3 seconds, example
    return template;
}
```

In Spring Boot versions that auto-configure the default `RabbitTemplate`, there is also `spring.rabbitmq.template.reply-timeout`, though **never assume** that property applies to custom templates created manually by the application. For manual bean examples, `setReplyTimeout` is the direct configuration source.

### 3.1. How Many Things Can a Timeout Mean?

```mermaid
flowchart TD
    A["RPC returns null on replyTimeout"] --> B{"Did request reach the queue?"}
    B -->|No| C["Check exchange/binding/vhost<br/>mandatory returns/publish errors"]
    B -->|Yes| D{"Did worker pick up the request?"}
    D -->|No| E["Consumer count/ready/unacked<br/>permissions, prefetch, stuck consumer"]
    D -->|Yes| F{"Did worker finish business logic?"}
    F -->|No| G["DB/API latency, retries, thread dumps"]
    F -->|Yes| H{"Was reply published to replyTo?"}
    H -->|No| I["Responder exception<br/>reply routing / connection"]
    H -->|Yes| J{"Did reply reach right requester & correlation?"}
    J -->|No| K["Direct Reply-To drop<br/>shared fixed queue contention<br/>correlation mismatch"]
    J -->|Yes, but late| L["Late reply: pending entry already expired"]
```

A `null` return can stem from **many different branches**. Collect evidence in order: publish -> queue -> worker -> reply -> correlation -> business outcome. Never raise the timeout to 60 seconds as a knee-jerk "fix" when the root cause is a bad binding or two pods consuming the same reply queue.

### 3.2. Distinguish Timeouts, Returns, and Exceptions

| Observation at requester | Common meaning | Next step |
| --- | --- | --- |
| `convertSendAndReceive(...) == null` | No matching reply arrived within `replyTimeout` | Trace delivery chain and worker state |
| `AmqpMessageReturnedException` | Mandatory request was unroutable (with returns enabled) | Check exchange/routing key/binding/vhost |
| Connection/auth/channel exception | Could not open or use AMQP connection/channel | Check TLS, credentials, vhost, RabbitMQ health |
| Reply conversion error | Reply arrived yet converter/schema mismatched | Check `contentType`, reply payload, DTO, and converter |
| Outer client timeout (HTTP/Resilience4j) | HTTP/circuit-breaker budget expired earlier or differs from `replyTimeout` | Align **all timeout layers** |
| Async template future fails with timeout | Specific behavior of `AsyncRabbitTemplate` | Do not confuse with synchronous `RabbitTemplate` returning `null` |

**Note:** When sending requests with `mandatory=true`, Spring AMQP can throw `AmqpMessageReturnedException` instead of waiting the full 5 seconds if the message is unroutable. This requires publisher returns enabled on the connection factory and **not registering a separate custom `ReturnsCallback` on the same `RabbitTemplate`** that handles request/reply returns. When using publisher confirms with `CorrelationData`, confirms only confirm broker publish acceptance, not that a worker replied.

## 4. A Safe Baseline Configuration to Reproduce Failures

Examples use **Spring Boot 3.x, Spring AMQP 3.x, Java 17+**, AMQP 0-9-1. Spring AMQP 4.x retains the RabbitMQ AMQP 0-9-1 branch via matching APIs, though you should verify versions and dependency management before copying.

### 4.1. Queue/Exchange/Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PricingRpcTopology {

    @Bean
    DirectExchange pricingRpcExchange() {
        return new DirectExchange("pricing.rpc.x", true, false);
    }

    @Bean
    Queue pricingRequestQueue() {
        return QueueBuilder.durable("pricing.quote.requests.q").build();
    }

    @Bean
    Binding pricingRequestRoute(Queue pricingRequestQueue,
                                DirectExchange pricingRpcExchange) {
        return BindingBuilder.bind(pricingRequestQueue)
                .to(pricingRpcExchange)
                .with("pricing.quote");
    }
}
```

With Direct Reply-To, **there is no `@Bean Queue` for `amq.rabbitmq.reply-to`** and no custom reply listener container. Spring's `RabbitTemplate` uses the appropriate mechanism automatically if the broker supports it.

### 4.2. `RabbitTemplate` Configured with Explicit Timeout and Unroutable Error Reporting

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.support.ListenerExecutionFailedException;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PricingRpcClientConfig {
    private static final Logger log =
            LoggerFactory.getLogger(PricingRpcClientConfig.class);

    @Bean("pricingRpcTemplate")
    RabbitTemplate pricingRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);

        template.setReplyTimeout(3_000L);
        template.setMandatory(true);

        // Default: no fixed reply queue/replyAddress configured.
        // When RabbitMQ supports it -> Spring uses Direct Reply-To.
        template.setReplyErrorHandler(error -> {
            if (error instanceof ListenerExecutionFailedException failure) {
                // Never print raw body/credentials; attach a dedicated metric if needed.
                log.warn("RPC reply delivery failed: type={}",
                        failure.getClass().getSimpleName());
            }
            else {
                log.warn("RPC reply callback failed: type={}",
                        error.getClass().getSimpleName());
            }
        });
        return template;
    }
}
```

`setReplyErrorHandler(...)` applies to **reply delivery failures in `DirectReplyToMessageListenerContainer`** on supported versions—such as replies arriving late or missing correlation. Do not treat it as guaranteed to fire for **every** reply dropped by the broker: Direct Reply-To has no buffer, so if the requester disconnects first, no delivery reaches the listener to trigger the handler.

Spring Boot configuration for publisher returns and logging:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-returns: true
    publisher-confirm-type: correlated

logging:
  level:
    org.springframework.amqp.rabbit.core.RabbitTemplate: DEBUG
```

`guest/guest` credentials are **for local RabbitMQ examples only**; never use them in production. Avoid leaving DEBUG enabled long-term under high load, as it can expose metadata or add overhead. With returns enabled here, avoid registering a separate `template.setReturnsCallback(...)` on the same instance dedicated to `sendAndReceive` without checking Spring AMQP's contract.

### 4.3. Requester

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class PricingRpcClient {
    private final RabbitTemplate rpc;

    PricingRpcClient(@Qualifier("pricingRpcTemplate") RabbitTemplate rpc) {
        this.rpc = rpc;
    }

    public String quote(String sku) {
        Object reply = rpc.convertSendAndReceive(
                "pricing.rpc.x", "pricing.quote", sku);

        if (reply == null) {
            // Unknown outcome: worker may already have finished processing.
            throw new PricingResultUnavailableException(
                    "Pricing RPC timed out; query result by operationId");
        }
        return (String) reply;
    }
}
```

`PricingResultUnavailableException` is an application-defined exception, not a built-in Spring AMQP class. In real systems, attach a durable `operationId` so clients can query results later instead of re-sending side-effecting requests with a brand-new ID after a timeout.

The snippet uses `String` request/reply payloads to keep the focus on timeouts and correlation; production services should use versioned JSON DTOs with schema checks and size limits.

### 4.4. Responder Using `@RabbitListener` Auto-Reply

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PricingRpcResponder {

    @RabbitListener(
            id = "pricingQuoteRpc",
            queues = "pricing.quote.requests.q")
    public String quote(String sku) {
        // Call domain service, enforce timeouts and concurrency limits.
        return "QUOTE:" + sku + ":100000";
    }
}
```

**When the method returns a value**, Spring AMQP packages and sends the reply to the inbound message's `replyTo` while preserving correlation via listener infrastructure; when requests provide `replyTo`, **`@SendTo` is unnecessary**. `@SendTo` is only a fallback address when the request omits `replyTo`; placing it by mistake thinking it overrides `replyTo` for all requests can misroute replies.

This Spring AMQP example covers RPC over **AMQP 0-9-1**, not `spring-rabbitmq-client`/`RabbitAmqpTemplate` for AMQP 1.0. For AMQP 1.0, consult that module's dedicated lifecycle docs and APIs.

## 5. Correlation Mismatches: Classifying Root Causes

### 5.1. How Must the System Match Replies?

In classic request/reply, the requester registers a **pending reply** keyed by correlation; when a reply arrives, the template looks up the matching pending request. If none matches, the reply must never be handed "at random" to another request.

Modern Spring AMQP uses the **AMQP `correlationId` property** as its default reply-queue correlation mechanism. `RabbitTemplate` normally **generates its own correlation ID** and does not necessarily use an application-set value unless `userCorrelationId=true` is configured.

Both `replyTo` and the ID must match:

```text
Request:
  correlationId = rpc-unique-A
  replyTo = orders.rpc.reply.instance-A

Expected reply:
  correlationId = rpc-unique-A
  destination = orders.rpc.reply.instance-A

Broken reply:
  correlationId = rpc-unique-B
  destination = orders.rpc.reply.instance-A

=> Reply reached the right queue, yet fails to match pending request A.
```

**Never reuse a correlation ID across two concurrently pending requests.** Spring docs warn that when applications supply correlation IDs manually, they must be **unique**; collisions cause cross-talk and overwrite pending mappings.

### 5.2. Typical Causes

| Symptom | Possible cause | What to verify |
| --- | --- | --- |
| Reply has body yet `correlationId` is blank | Responder manually published reply without copying property | Inspect manual reply code and inbound/outbound props |
| Reply correlation differs from request | Mistakenly copied `messageId`/business ID or overwrote header | Compare both messages' properties |
| Timeouts began right after an upgrade | One side uses legacy `spring_reply_correlation`, other uses `correlationId` | Check template `correlationKey` settings |
| Random errors after setting `userCorrelationId=true` | Client sends duplicate or null correlation IDs | Generate unique IDs per in-flight RPC and test concurrently |
| Reply reaches queue yet requester misses it | Multiple requesters share one fixed reply queue and compete | Ensure a unique reply queue per requester instance |
| Direct Reply-To lacks correlation header | Responder skipped copying property, or client correlates by channel | Inspect `useChannelForCorrelation` and client config |
| `@RabbitListener` returns `void` | No automatic reply sent | Return a result or publish reply to exact `replyTo` |
| Header has the right ID yet still fails to match | Reply arrived after timeout and pending entry was evicted | Compare timestamps against `replyTimeout` |

### 5.3. Never Confuse Correlation Keys with Business Keys

In a payment service, `paymentId` may repeat across multiple status queries. An RPC `correlationId` can change on every query attempt to match replies, whereas `paymentId`/`operationId` must remain invariant for queries or idempotent retries.

Proper model:

```text
paymentOperationId = PAY-123             (durable business key)
attempt 1 correlationId = rpc-001       (in-flight RPC A)
attempt 2 correlationId = rpc-002       (in-flight RPC B)
both operations refer to PAY-123        (never charge twice)
```

A late reply from attempt 1 **must never complete attempt 2** just because both share `paymentId`. Keep pending RPC correlation decoupled from business state. If the service offers a status query API by `operationId`, prefer reconciling state over issuing a new side-effecting request.

## 6. Manual Reply Responders: Metadata Copy Bugs Are Common

When a `@RabbitListener` method returns an object, Spring infrastructure handles reply routing and correlation. However, some systems must publish replies manually (cross-language frameworks, forwarding across services, or async workflows). In that case **the responder is responsible** for reading `replyTo` and copying `correlationId` per the request protocol.

### 6.1. Correct Manual Responder Example for Routing and Correlation

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class ManualQuoteResponder {

    private final RabbitTemplate replyPublisher;

    ManualQuoteResponder(RabbitTemplate replyPublisher) {
        this.replyPublisher = replyPublisher;
    }

    @RabbitListener(
            id = "manualPricingQuote",
            queues = "pricing.quote.requests.manual.q")
    public void reply(Message request) {
        var requestProps = request.getMessageProperties();
        String replyTo = requestProps.getReplyTo();
        String correlation = requestProps.getCorrelationId();

        if (replyTo == null || replyTo.isBlank()
                || correlation == null || correlation.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "RPC request lacks replyTo/correlationId");
        }

        String sku = new String(
                request.getBody(), StandardCharsets.UTF_8);
        String result = "QUOTE:" + sku + ":100000";

        var replyProps = new MessageProperties();
        replyProps.setCorrelationId(correlation);
        replyProps.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        var reply = new Message(
                result.getBytes(StandardCharsets.UTF_8), replyProps);

        // Use default exchange and replyTo address as routing key
        // when request replyTo is a queue name / AMQP 0-9-1 Direct Reply-To.
        replyPublisher.send("", replyTo, reply);
    }
}
```

**This is an alternative to the responder in Section 4.4**, using a **dedicated queue `pricing.quote.requests.manual.q`** which must be declared and bound if run. Never register both handlers on the same queue expecting both to handle one request. This snippet shows only the manual reply protocol; production also needs **input validation, reply publish permissions, timeouts, retries, and idempotency**.

If the request `replyTo` uses Spring's `exchange/routingKey` custom-address format, **parse the address properly** or use Spring AMQP's `Address` class—never blindly pass it as a routing key to `""`. With AMQP 0-9-1 Direct Reply-To, the broker rewrites `replyTo` per client, so responders must reply to **the exact address received**, never hardcode `amq.rabbitmq.reply-to`.

### 6.2. Anti-Patterns to Avoid

```java
// WRONG: setting correlationId to a business ID the requester isn't waiting on.
replyProps.setCorrelationId(orderId);

// WRONG: hardcoding pseudo-queue name instead of using received replyTo.
replyPublisher.send("", "amq.rabbitmq.reply-to", reply);

// WRONG: sharing one fixed reply queue across multiple requester Pods.
replyPublisher.send("", "orders.rpc.reply.shared", reply);
```

**These snippets are anti-patterns—never run them in production.**

Exception: when the requester sets `useChannelForCorrelation=true` with Direct Reply-To (Spring AMQP 2.3.7+), the broker/template can match replies using **the channel that sent the request** without copying correlation headers in the traditional way. That is a specialized mode that must be tested end-to-end and **never used to paper over missing correlation in fixed reply queue setups**.

### 6.3. Correlation Header vs Custom Correlation Key

Spring AMQP 1.1 originally used `spring_reply_correlation`; modern versions default to `correlationId`. If a very old service exchanges manual requests/replies with a modern one, align `correlationKey` or upgrade both sides.

Never "set both headers and guess" without tests: trace exactly where Spring creates the pending key, where the worker reads the request, where the reply is built, and where the reply is matched. **One explicit, tested contract** beats vague fallbacks.

## 7. Direct Reply-To: Why Can Replies Vanish?

### 7.1. Real Properties of `amq.rabbitmq.reply-to`

RabbitMQ supports **Direct Reply-To**, letting requesters receive replies without declaring/deleting a queue per RPC. In AMQP 0-9-1, the pseudo-queue `amq.rabbitmq.reply-to` is consumed in no-ack mode on the corresponding channel. The broker routes replies directly to the requester via the temporary address.

**It is NOT a durable queue:**

- Does not appear as a normal queue in `rabbitmqctl list_queues` or the Management UI.
- Provides zero message buffering or persistence.
- Reply delivery semantics are **at-most-once**; replies can drop if the requester disconnects.
- You cannot attach normal queue DLX/TTL settings to the pseudo-queue to rescue replies after a requester disconnects.
- Replies arrive only while the corresponding connection/channel remains alive in the right context.

RabbitMQ documentation calls this a **volatile queue**: unbuffered and capable of dropping replies. <https://www.rabbitmq.com/docs/direct-reply-to>

### 7.2. When Does Spring Use Direct Reply-To?

When no fixed reply queue is configured and the broker supports it, `RabbitTemplate` chooses Direct Reply-To automatically (since Spring AMQP 1.4.1; in 2.0+ it defaults to `DirectReplyToMessageListenerContainer` to reuse consumers). You do NOT need to:

- Declare `Queue("amq.rabbitmq.reply-to")`.
- Configure a `@RabbitListener` on the pseudo-queue.
- Build a custom reply listener container.

`RabbitTemplate.setUseDirectReplyToContainer(false)` reverts to legacy per-request consumers; avoid flipping it casually to "fix timeouts" since it creates more channel/consumer churn. `useTemporaryReplyQueues=true` requests temporary queues instead of Direct Reply-To when no `replyAddress` is set.

### 7.3. A Reply Lost on Direct Reply-To

```mermaid
sequenceDiagram
    participant R as Requester
    participant Q as RabbitMQ
    participant W as Worker
    R->>Q: Request replyTo=amq.rabbitmq.reply-to
    Q->>W: Deliver request
    W->>W: Commit DB, compute result
    Note over R: replyTimeout expires / client disconnects
    R-->>R: Returns null or reports UNKNOWN
    W->>Q: Publish reply
    Q--xR: Requester channel gone<br/>reply may be dropped
    Note over W,Q: Worker success does not mean<br/>requester received the reply
```

**Important:** when a responder publishes a reply with `mandatory=true` to Direct Reply-To, broker routing checks do not guarantee the requester is still alive; never treat the absence of `basic.return` as proof the caller received the reply. Persist business outcomes under `operationId` so requesters can look them up if needed.

### 7.4. When Should You Avoid Direct Reply-To?

If business rules **cannot tolerate lost replies**, or replies must be inspected/replayed after a requester restarts, consider a **per-requester fixed reply queue** or switch to **async commands/events + status queries by `operationId`**. Fixed reply queues can buffer replies, yet **still do not automatically restore in-memory pending waiters after a process restart**; true recovery requires persisted request state and correlation.

## 8. Fixed Reply Queues: Higher Visibility, Easier to Misconfigure

### 8.1. Diagram

```text
Requester Pod A                            Requester Pod B
  RabbitTemplate A                           RabbitTemplate B
      replyTo=A.reply.q                          replyTo=B.reply.q
         ^                                            ^
         |                                            |
       RabbitMQ <---- @RabbitListener worker ----> RabbitMQ
```

Spring AMQP requires **each requester instance or each `RabbitTemplate` to use a unique fixed reply queue**. If both Pod A and Pod B consume `shared.reply.q`, RabbitMQ applies **competing dispatch**: Pod A's reply may be handed to Pod B's listener, which lacks pending correlation A. Pod A times out even though the worker replied successfully.

### 8.2. Proper Fixed Reply Queue Configuration for One Requester

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class FixedReplyQueueConfig {

    // This name is strictly for the single demo requester instance.
    @Bean
    Queue replyQueueForInstanceA() {
        return QueueBuilder.nonDurable(
                "orders.rpc.reply.instance-a").build();
    }

    @Bean("fixedReplyRpcTemplate")
    RabbitTemplate fixedReplyRpcTemplate(ConnectionFactory factory) {
        var template = new RabbitTemplate(factory);
        template.setReplyAddress("orders.rpc.reply.instance-a");
        template.setReplyTimeout(5_000L);
        template.setUseDirectReplyToContainer(false);
        return template;
    }

    @Bean
    SimpleMessageListenerContainer fixedReplyListener(
            ConnectionFactory factory,
            @Qualifier("fixedReplyRpcTemplate") RabbitTemplate template) {
        var container = new SimpleMessageListenerContainer(factory);
        container.setQueueNames("orders.rpc.reply.instance-a");
        container.setMessageListener(template);
        return container;
    }
}
```

**Enable this setup only when intentionally choosing fixed queues**; do not mix it with the Direct Reply-To `pricingRpcTemplate` bean from Section 4 without tracking which requester uses which template. Use explicit `@Qualifier` annotations whenever multiple templates exist.

Items to verify:

- `setReplyAddress(...)` on the template must match **the exact queue consumed by the listener**. If the reply address is `exchange/routingKey`, bindings must route to that reply queue.
- The reply container must call `setMessageListener(template)`, because **`RabbitTemplate` itself tracks pending replies**. Never swap in a random `@RabbitListener` that just logs the body and assume correlation still works.
- The queue must exist and the requester must have consume permissions; auto-declaration requires `RabbitAdmin` or prior provisioning.
- With multiple instances, `orders.rpc.reply.instance-a` must be replaced by a **unique address per Pod/template**. Use stable instance identities and cleanup policies so restarts do not leak orphaned queues forever.
- Even if a reply queue is durable across restarts, **`RabbitTemplate`'s in-memory pending map is not restored automatically**. Replies are retained yet treated by a freshly restarted app as late/unknown. True recovery requires a **persistent correlation store** or an event-driven workflow instead of sync RPC.

### 8.3. Warning When `replyAddress` Differs from Reply Queue Name

If `replyAddress` specifies a custom route, e.g.:

```text
replyAddress = "my.reply.exchange/worker-a"
listener consumes = "orders.rpc.reply.instance-a"
```

then you must ensure:

- Exchange `my.reply.exchange` exists.
- Binding `worker-a -> orders.rpc.reply.instance-a` exists.
- The reply publisher has permission to publish to that exchange.
- The `RabbitTemplate` reply listener consumes the right queue.
- No other Pod runs `orders.rpc.reply.instance-b` or steals messages as a competing consumer.

When `replyAddress` is a plain queue name, Spring can match listener queue names directly. With `exchange/routingKey`, containers cannot always verify bindings automatically; inspect broker topology directly.

## 9. Late Replies: Sources, Consequences, and Handling Options

### 9.1. What Is a Late Reply?

Suppose `replyTimeout=3s`:

```text
T+0.000s   Requester sends command, pending correlation = C1.
T+1.000s   Worker receives command, external API call takes 5 seconds.
T+3.000s   Requester times out; pending C1 is removed.
T+6.000s   Worker commits and publishes reply correlation=C1.
T+6.010s   Reply arrives when nobody is waiting for C1 anymore.
```

With Direct Reply-To, the reply may already have been **dropped by the broker** if the requester disconnected, or reached the container with no pending C1 so `replyErrorHandler` logs a delivery failure. With a fixed reply queue, the reply sits in the real queue and reaches the template **after timeout**; modern Spring AMQP can **reject without requeueing** unmatched late replies. If that reply queue configures a DLX, late replies can land in a DLQ for inspection.

**Never claim every late reply reaches a DLQ.** Direct Reply-To has no durable queue to dead-letter from, and fixed queues require an active container, reject semantics, and working DLX/bindings/permissions.

### 9.2. Why Do Replies Arrive Late Even When the Worker Succeeds?

- Downstream DB or third-party API p99 latency exceeds `replyTimeout`.
- Large request queue backlog or prefetch delays worker pickup.
- Worker performs internal retries before returning.
- Stop-the-world JVM GC, saturated thread pools, or network jitter.
- RabbitMQ connection/channel reset followed by worker recovery.
- Controller/HTTP timeout is shorter than `RabbitTemplate.replyTimeout`, so the caller drops before the template finishes.
- Outbox/transaction commit delays reply publishing, inflating end-to-end latency.

Always measure **total elapsed time** from requester publish to reply receipt, not just execution time inside `@RabbitListener`.

### 9.3. A Late Reply Must Never Satisfy a Different Request

Spring's `RabbitTemplate` keys its pending map by correlation, so a late reply **will not** accidentally fulfill another request after timeout. If your app manages pending futures manually in a `Map`, enforce unique correlation IDs, clean up expired entries, and verify "reply belongs to expected `operationId`" before completing futures.

If you want to capture and serve **late results** to users, maintain a state store outside `RabbitTemplate` keyed by `operationId`. For instance, on requester timeout return HTTP `202 Accepted` with `GET /operations/{operationId}`, while the worker persists the result and emits `OperationCompleted`. Never use sync RPC with RAM-only pending maps as a durable state store.

## 10. Reply Error Handlers and Cleanup: Setting Realistic Expectations

### 10.1. Monitoring `DirectReplyToMessageListenerContainer` Failures

Since Spring AMQP 2.0.11/2.1.3, `RabbitTemplate` provides `setReplyErrorHandler(...)` to handle reply delivery failures when using **`DirectReplyToMessageListenerContainer`**, such as late replies or missing correlation headers.

```java
template.setReplyErrorHandler(error -> {
    // Runs at the reply delivery layer; does NOT revive
    // an already timed-out pending request.
    metrics.counter("app.rabbit.rpc.reply.delivery.errors").increment();
    log.warn("Direct RPC reply delivery error: {}",
            error.getClass().getSimpleName());
});
```

This snippet is illustrative and assumes `metrics`/`log` exist in scope. **Never print raw failed reply bodies in production logs**: they may contain sensitive data. Never use `correlationId`/`operationId` as Prometheus labels; keep them in traces/logs subject to security policies.

**This handler is not guaranteed to run** when the broker drops a reply after the requester disconnects. Never treat "zero reply errors" as proof that zero replies were lost.

### 10.2. The `replyTimedOut` Hook

Since Spring AMQP 2.1.2, `RabbitTemplate` exposes `protected void replyTimedOut(String correlationId)` for subclasses to observe timeouts. When overriding:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

class ObservableRpcTemplate extends RabbitTemplate {

    ObservableRpcTemplate(ConnectionFactory cf) {
        super(cf);
    }

    @Override
    protected void replyTimedOut(String correlationId) {
        try {
            // Metric/log timeout deadline; NO payload.
            // metrics.counter("app.rabbit.rpc.timeout").increment();
        }
        finally {
            // Call super to preserve default cleanup behavior.
            super.replyTimedOut(correlationId);
        }
    }
}
```

This is solely an **observation hook**, not a way to "extend a pending future" past timeout. Spring manages cleanup; follow the Javadoc for your exact framework version. If you do not need the hook, recording timeouts in the service layer upon receiving `null` is usually simpler.

## 11. Late Replies on Fixed Reply Queues: DLQ Is Only an Investigation Channel

On a fixed reply queue, you can configure a DLX to capture rejected replies:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue rpcRepliesA() {
    return QueueBuilder.nonDurable("orders.rpc.reply.instance-a")
            .deadLetterExchange("orders.rpc.late.dlx")
            .deadLetterRoutingKey("late")
            .build();
}

@Bean
DirectExchange rpcLateDlx() {
    return new DirectExchange("orders.rpc.late.dlx", true, false);
}

@Bean
Queue rpcLateDlq() {
    return QueueBuilder.durable("orders.rpc.late.dlq").build();
}

@Bean
Binding rpcLateBinding(Queue rpcLateDlq,
                       DirectExchange rpcLateDlx) {
    return BindingBuilder.bind(rpcLateDlq)
            .to(rpcLateDlx).with("late");
}
```

**This replaces** `replyQueueForInstanceA` from Section 8.2—never register two `Queue` beans with the same name and different arguments.

When the fixed-reply template receives an expired reply and rejects it with `AmqpRejectAndDontRequeueException`, the broker dead-letters it into `orders.rpc.late.dlq` if DLX/bindings are ready. However:

- A reply that **never arrived** at the fixed queue due to wrong routing cannot be saved by that queue's DLX.
- A reply arriving after a requester restart will not restore in-RAM pending correlation.
- The DLQ holds potentially sensitive reply payloads: govern retention, access, logging, and reprocessing.
- **Never auto-replay late replies** into new requests: the pending correlation expired; reconcile by `operationId`.
- If the DLX route or target queue fails, dead-lettering can fail depending on queue type/strategy; test against real RabbitMQ.

With Direct Reply-To, **this DLX pattern cannot be used** because no durable reply queue exists.

## 12. Ordered Troubleshooting: From Requester to Responder

### Step 1 — Confirm Which Layer's Timeout Actually Fired

Record:

```text
HTTP request deadline             = 2500 ms
RabbitTemplate.replyTimeout       = 3000 ms
Worker DB query p99               = 2000 ms
Worker downstream API timeout     = 5000 ms
Network + queue wait              = variable
```

If HTTP times out at 2.5 seconds, callers abandon requests before `RabbitTemplate` even returns `null` at 3 seconds. If the worker's downstream API timeout is 5 seconds, a 3-second RPC **cannot be reliable** unless the API is almost always fast. Define an end-to-end deadline, budget queue wait/processing/reply explicitly, and eliminate conflicting timeouts across layers.

### Step 2 — Inspect Exchange, Bindings, Queue, and Vhost

Illustrative read-only commands (adjust vhost/names):

```bash
rabbitmqctl list_queues -p /orders name messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
```

Interpret results:

- `pricing.quote.requests.q` missing -> provisioning/permissions/startup failure.
- Exchange missing -> publisher likely hits channel exceptions; do not assume `NO_ROUTE` returns.
- Exchange exists without binding `pricing.quote` -> mandatory return or silent drop if not mandatory.
- Queue `messages_ready` rising, `consumers=0` -> worker not subscribed.
- High `messages_unacknowledged`, rising worker p99 -> stuck processing, prefetch, or ack issues.
- Multiple vhosts -> request published to a different vhost than the worker, despite matching queue names.

**Never look for the Direct Reply-To pseudo-queue with `rabbitmqctl list_queues`**: it does not appear as a normal queue.

### Step 3 — Confirm the Worker Actually Received the Request

Collect inside the listener:

- Validated `operationId` or business key from the payload.
- `messageId`, `correlationId`, `replyTo` (sanitized logs only).
- Receipt timestamp and business start/finish timestamps.
- DB transaction outcome, retry attempts, container ID, and node.
- Reply publish timestamp and any publish errors.

A request can be **ACKed** without producing a reply if the responder returns `void`, throws while publishing the reply, or offloads async work without proper lifecycle wiring. Consumer ACK never proves the requester received a reply.

### Step 4 — Compare Reply Metadata

With fixed queues:

```text
Request sent by instance A:
  replyTo = orders.rpc.reply.instance-a
  correlationId = C-001

Reply observed:
  routedTo = orders.rpc.reply.instance-b  <-- WRONG
  correlationId = C-001

or:
  routedTo = orders.rpc.reply.instance-a
  correlationId = C-999                   <-- WRONG
```

With Direct Reply-To, check requester connection/channel health, `RabbitTemplate`'s reply listener infrastructure, and error handlers; do not try to inspect messages inside the pseudo-queue.

### Step 5 — Distinguish "No Reply" from "Late Reply"

If the worker finished after the requester timed out, it is a **late reply** or delivery-dropped reply. Actions:

1. Reconcile business state using `operationId`.
2. If committed, return/expose the persisted result; **never repeat side effects**.
3. If uncommitted and policy permits retry, resend with the **same idempotency key**.
4. If ambiguous, report `UNKNOWN/RECONCILING` rather than assuming `FAILED`.
5. Track late replies for SLO tuning and load shedding instead of assuming raising timeouts always fixes it.

## 13. Quick Diagnostic Decision Table by Symptom

| Symptom in logs/dashboards | Most likely cause | How to confirm | Remediation |
| --- | --- | --- | --- |
| Most RPCs return `null` after exactly 5s | Using default timeout and receiving no reply | Check `replyTimeout`, reply listener, consumers | Fix where the reply is lost; adjust timeout only with evidence |
| Timeouts started after scaling replicas | Two instances share one fixed reply queue | Reply queue `consumers > 1`, correlation mismatches | Switch to Direct Reply-To or per-instance unique queues |
| Worker logs success, requester times out | Wrong `replyTo`, late reply, or dropped reply | Compare timestamps, correlation, broker reply routing | Copy `replyTo` faithfully; reconcile business outcome |
| Only concurrent requests get wrong results | Duplicate `correlationId` under `userCorrelationId=true` | Inspect uniqueness on pending map | Mint unique IDs per in-flight RPC and test concurrently |
| Timeout + `NO_ROUTE` / `AmqpMessageReturnedException` | Wrong exchange/routing key/binding | RabbitMQ bindings and returns | Fix topology and test mandatory returns |
| No reply queue visible in Management | Using Direct Reply-To | Check template/broker mode | Normal behavior of the pseudo-queue |
| Reply queue ready climbs while requester times out | Listener not consuming queue or wrong queue | Reply listener config, `replyAddress` vs queue | Wire `setMessageListener(rabbitTemplate)` to the right queue |
| Replies land in DLQ after worker succeeds | Fixed reply arrived past timeout and template rejected | DLQ, timestamps, `x-death` | Review latency/deadlines; never replay blindly |
| Reply lacks correlation after manual publish | Responder skipped copying ID | Inbound/outbound properties | Use auto-reply or copy correlation properly |
| Reply has valid ID yet no pending requester | Late reply, requester restarted, or wrong instance | Logs, pod lifecycle, timeout | Reconcile via persisted operation status |
| Error handler silent even though replies vanish | Direct Reply-To dropped before client delivery | Connection/consumer lifecycle, broker metrics | Never rely on `replyErrorHandler` to prove zero loss |
| Worker stalls before replying | DB/API latency, thread pool, GC, retry storm | p99, traces, thread dumps, unacked | Cap concurrency, add timeouts/backoff, cut queue wait |
| Reply arrives yet conversion throws | JSON/schema/`contentType` mismatch | Converter logs, reply content type | Align DTO/versions and handle errors explicitly |
| Timeouts after switching to async API | Confused `AsyncRabbitTemplate.receiveTimeout` with sync timeout | Future completion/cancel logs | Follow async API timeout contract instead of expecting `null` |

## 14. Logging, Tracing, and Metrics: Visibility at Both Ends

### 14.1. Structured Logs Without Secrets

Requester:

```text
time=... component=rpc_client operationId=OP-124
requestId=REQ-3 listener=pricingQuoteRpc exchange=pricing.rpc.x
routingKey=pricing.quote timeoutMs=3000 outcome=TIMEOUT
elapsedMs=3001
```

Responder:

```text
time=... component=pricing_worker operationId=OP-124
requestId=REQ-3 correlationRef=C-52
queue=pricing.quote.requests.q businessOutcome=COMMITTED
processingMs=4100 replyAttempted=true
```

Propagate `operationId`/`requestId` across services, **yet never assume they equal `correlationId`** since templates generate their own correlation IDs. When logging correlation values, prevent sensitive data leaks or log injection from untrusted publishers.

### 14.2. Recommended Metrics

| Metric (suggested app name) | Type | Safe labels |
| --- | --- | --- |
| `app.rabbit.rpc.calls` | Counter | `service,operation,outcome` |
| `app.rabbit.rpc.duration` | Timer | `service,operation,outcome` |
| `app.rabbit.rpc.timeout` | Counter | `service,operation` |
| `app.rabbit.rpc.reply.delivery.errors` | Counter | `service,reason_class` |
| `app.rabbit.rpc.worker.processing` | Timer | `worker,operation,outcome` |
| `app.rabbit.rpc.worker.reply.publish.failures` | Counter | `worker,reason_class` |
| Broker ready/unacked/consumer count | Gauge | `queue,vhost` |
| DB/API p95/p99, pool pending, 429/503 | Timer/Gauge/Counter | `service,downstream` |

These are **custom application metric names**, not defaults emitted by Micrometer/Spring AMQP. Never put `messageId`/`correlationId`/`operationId` in **metric labels** due to high cardinality. Use controlled trace/log span attributes to locate individual requests.

### 14.3. Timeout vs Latency Percentile

If timeout is 3 seconds while worker p99 takes 4 seconds, timeouts cannot be cured simply by adding consumers. Break down:

\[
T_{\text{RPC}} =
T_{\text{publish}} +
T_{\text{queue wait}} +
T_{\text{worker}} +
T_{\text{reply route}} +
T_{\text{receive}}
\]

Components can overlap depending on implementation, so the formula is a **mental model**, not an instruction to sum unrelated histograms without shared traces. Measure end-to-end requester timers alongside step spans. Measure queue wait using producer/consumer timestamps with **synchronized clocks**, avoiding skewed clocks that falsely suggest slow RPCs.

If an SLA demands sub-1-second responses while 5% of worker requests take over 5 seconds, **synchronous RPC is the wrong API contract**; return HTTP 202 and process asynchronously.

## 15. Post-Timeout Retries Must Rely on Idempotency and State

### 15.1. Only Idempotent Requests Are Safe to Retry, Not Arbitrary Side Effects

Consider a side-effecting call like payment authorization:

```text
RPC AuthorizePayment(OP-500) -> timeout
Worker already authorized, reply arrived late or dropped

Retry AuthorizePayment(OP-NEW) -> risks authorizing a second time
Retry AuthorizePayment(OP-500) -> gateway enforces idempotency on OP-500
                                  -> returns prior result or reconciles
```

A safe design:

1. Client supplies a stable **`operationId`**; server enforces uniqueness on `operationId`.
2. Worker checks inbox/DB state before invoking side-effecting APIs.
3. If a result already exists, return or emit the stored result without re-running the mutation.
4. If the outcome is **UNKNOWN**, query the external provider by idempotency key / external transaction ID.
5. Commit any new result to the DB before publishing the reply (use an outbox if losing replies is critical).
6. Requester timeouts map to **UNKNOWN/PENDING**, never blindly assuming FAILED/ROLLBACK.

### 15.2. When Replies Must Never Be Lost

Direct Reply-To gives **at-most-once** reply semantics. When guaranteed retrievability is required:

- Model the operation as an **async command** with a durable `operationId`.
- Worker stores results and `PENDING/COMPLETED/FAILED/UNKNOWN` state in the DB.
- Publish `OperationCompleted` via a transactional outbox to a durable event exchange/queue.
- Requester or frontend polls `GET /operations/{id}` or receives push notifications.
- Use inbox/idempotency to deduplicate result events.

This is an **application-protocol change**, not merely renaming a pseudo-queue. Fixed reply queues improve buffering, yet cannot resurrect a dead Java thread to return a synchronous RPC call.

### 15.3. Deadlines and Cancellation

A requester timeout **does not mean** the worker was cancelled. Once sent through RabbitMQ, a message may already be ACKed and executing, or still queued; RabbitMQ does not roll back worker business transactions when a client stops waiting.

If cancellation is required, implement an explicit **cancellation command with `operationId`**, state workflows, and clear "not yet mutated" guards. Compensation requires a dedicated business action (void/refund)—never `basicNack` to undo a DB commit.

## 16. Testing Timeouts, Correlation, and Late Replies

Do not stop at unit tests like `verify(rpcTemplate).convertSendAndReceive(...)`. To test Direct Reply-To drops, exchange routing, fixed-reply DLXs, and listener wiring, use **real RabbitMQ** (e.g., Testcontainers). Handler logic, idempotency, and service timeouts can be covered with unit tests.

### 16.1. Cases to Cover

| Test ID | Scenario | Expected |
| --- | --- | --- |
| RPC-01 | Responder replies within timeout | Client receives exact reply; error handler not invoked |
| RPC-02 | Worker sleeps longer than `replyTimeout` | Client returns `null`/unknown; worker still finishes |
| RPC-03 | Request exchange/routingKey lacks binding | Mandatory return/exception when enabled; no pointless timeout wait |
| RPC-04 | Responder returns `void` or forgets reply | Worker may ACK; client times out |
| RPC-05 | Manual responder returns wrong `correlationId` | Reply fails to match pending; reply delivery error observed |
| RPC-06 | Manual responder drops `replyTo` | Reply misrouted; client times out |
| RPC-07 | `userCorrelationId=true` with duplicate IDs | Verify cross-talk/duplicate protection; setup rejects/avoids collisions |
| RPC-08 | Two requesters share one fixed reply queue | Replies hit wrong requester; switch to unique queues |
| RPC-09 | Fixed reply arrives after timeout | Reply rejected; DLQ receives it if DLX configured |
| RPC-10 | Direct Reply-To requester disconnects before reply | Reply may drop; no pending recovery |
| RPC-11 | Reply matches ID yet schema is invalid | Conversion fails; never treated as business success |
| RPC-12 | Worker DB commits yet reply is lost | Client retries with same `operationId`; effect occurs once |
| RPC-13 | Requester restarts mid-RPC | In-memory pending gone; query persisted outcome |
| RPC-14 | Scale requester 1 -> 3 Pods | Direct Reply-To works independently; fixed queues unique per Pod |
| RPC-15 | Worker has high DB/API p99 | Timeout alerts + worker latency/queue age isolate bottleneck |
| RPC-16 | Two status queries for the same `businessId` | Distinct RPC correlations; no cross-completion |

### 16.2. Testing Timeouts with a Slow Responder

In an integration test where a requester calls the template and a test responder intentionally sleeps, configure `replyTimeout=200ms` and responder delay `800ms` in the test profile, then **assert the requester returns `null`** rather than expecting an arbitrary exception. Simplified example:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class DelayedQuoteResponder {
    static final CountDownLatch RECEIVED = new CountDownLatch(1);

    @RabbitListener(queues = "pricing.quote.test.q")
    public String quote(String sku) throws InterruptedException {
        RECEIVED.countDown();
        Thread.sleep(800); // Test fixture only.
        return "QUOTE:" + sku;
    }
}
```

```java
// In a JUnit test against real RabbitMQ, template wired to the test queue.
rpcTemplate.setReplyTimeout(200L);
Object reply = rpcTemplate.convertSendAndReceive(
        "pricing.rpc.test.x", "pricing.quote.test", "SKU-1");

org.junit.jupiter.api.Assertions.assertNull(reply);
org.junit.jupiter.api.Assertions.assertTrue(
        DelayedQuoteResponder.RECEIVED.await(2, TimeUnit.SECONDS));
```

**Pre-provision** `pricing.quote.test.q` and test exchange/bindings, and isolate/disable competing responders so requests hit the right worker. After timeout, use Awaitility or test hooks to verify the worker **actually finishes** and inspect outcomes. Here `Thread.sleep` only simulates a slow worker, while async assertions should rely on Awaitility/latches to avoid flakiness.

### 16.3. Testing Correlation Errors with a Manual Reply

In the manual responder from Section 6, under a **test profile** set:

```java
replyProps.setCorrelationId("wrong-" + correlation);
// Fault injection for tests only, NEVER in production.
```

Expected: the requester registered the original correlation so it ignores the mismatched reply. With Direct Reply-To, the delivery failure triggers `replyErrorHandler` upon reaching the requester container. With fixed queues, invalid replies are rejected/DLQ'd per config. **Diagnostic evidence must show both request and reply correlations**, not merely assert `null`.

### 16.4. Testing a Shared Fixed Reply Queue

Start two requester instances sharing `orders.rpc.reply.shared`, each with its own template and listener; dispatch concurrent requests with unique correlation IDs. Due to RabbitMQ's competing dispatch:

- Requester A waits on C1.
- The reply for C1 lands on B's consumer.
- Template B has no pending C1 -> delivery failure/reject.
- Requester A times out.

This is a **negative test** proving the configuration is broken, never a production design. Test the fixed setup with unique per-requester queues to verify zero cross-delivery. **Never trust a single run** for race-condition bugs; run multiple iterations and verify receiver identities.

### 16.5. Verifying Side Effects Are Not Duplicated

For read-only price lookups, retries are low risk; for payments or reservations, test:

1. Worker commits DB, reply arrives late, requester times out.
2. Requester retries with the **exact same `operationId`**.
3. Worker sees the unique inbox row or persisted result and **skips repeating the side effect**.
4. Assert **one database/gateway operation**, even though the worker handled two deliveries.
5. If the gateway times out after commit, trigger reconciliation instead of marking failed.

Never put `@Transactional` on the entire end-to-end test method assuming worker threads see uncommitted test data. Query the database in a fresh transaction to verify committed state.

## 17. Production Incident Runbook

### 17.1. Evidence Collection in the First 10–15 Minutes

Do not change code before identifying the failing branch. Record:

- **Impact:** RPC timeout rate, affected operations, start time, recent deployments/versions.
- **Requester:** actual `replyTimeout`, nulls/exceptions, HTTP/client deadlines, pod restarts, connections/channels.
- **Publisher:** exchange/routing key/vhost, mandatory returns, publisher confirms, network errors.
- **Broker:** request queue ready/unacked/consumers; reply queue if fixed; bindings and node health.
- **Worker:** listener receive count, queue wait time, processing p50/p95/p99, DB/API errors, worker commits.
- **Reply:** `replyTo`, correlation, publish/receive timestamps, late replies/errors/DLQ.
- **Business:** whether `operationId` completed; can state be queried/reconciled?

### 17.2. Actions by Failure Category

| Failure group | Do | Do NOT |
| --- | --- | --- |
| Wrong routing | Fix bindings/vhost or target queue; verify mandatory returns | Only raise `replyTimeout` |
| Slow worker | Optimize DB/API, tune concurrency/prefetch, set downstream timeouts | Scale infinitely and crush the DB |
| Correlation mismatch | Use auto-reply or copy faithfully; verify keys and uniqueness | Force all requests to share one `correlationId` |
| Shared fixed reply | Give each requester its own reply queue or switch to Direct Reply-To | Add more consumers to the shared queue hoping it helps |
| Direct Reply-To drop | Retry idempotently or move to durable async results | Expect a DLQ on the pseudo-queue |
| Late reply | Reconcile status by `operationId`; adjust SLAs/protocols | Apply a late reply to another request |
| Repeated timeouts post-deploy | Check both client/worker versions, converters, schemas | Roll back blindly without checking side-effect states |
| Payment/side effect unknown | Pause duplicate mutations, query provider, reconcile | Mint a new operation with a fresh idempotency key |

### 17.3. When Should You Drop Synchronous RPC?

If jobs routinely take seconds to minutes, queue backlogs fluctuate, or replies must be durable, prefer:

```text
POST /operations (Idempotency-Key: OP-123)
  -> 202 Accepted + operationId
  -> persist command/outbox
  -> worker executes + persists result
  -> publish OperationCompleted
  -> GET /operations/OP-123 or webhook/SSE
```

This way, client timeouts or restarts **never lose result data**. `RabbitTemplate` request/reply remains ideal for **short RPCs, lightweight queries, and safely repeatable calls**, especially where Direct Reply-To avoids queue-creation overhead.

## 18. Common Misconceptions

**"`convertSendAndReceive` returned `null`, so the worker did nothing."** False: the worker may have committed while the reply was dropped or arrived late.

**"Publisher confirm ACK means the RPC succeeded."** False: confirms cover only broker publish receipt; reply delivery and business completion are separate boundaries.

**"`messageId` and `correlationId` must be identical."** False: one identifies the message, the other links a reply to a pending request.

**"Just set `userCorrelationId=true` to fix mismatches."** False: enabling it shifts uniqueness responsibility to your app; null or duplicate IDs cause cross-talk.

**"Raising the timeout fixes everything."** False if no worker subscribes, `replyAddress` is wrong, or another instance consumes your fixed reply queue.

**"`@SendTo` always overrides `replyTo`."** False: when an inbound request includes `replyTo`, auto-reply uses that address. `@SendTo` is a fallback per Spring's listener contract.

**"Direct Reply-To is a normal queue so I can attach a DLX."** False: it is a volatile, zero-buffer, at-most-once pseudo-queue.

**"Having `replyErrorHandler` guarantees every lost reply is logged."** False: the broker can drop replies before any client delivery ever invokes the handler.

**"Sharing one fixed reply queue across 5 requester Pods saves resources."** It routes replies to the wrong consumer; Spring AMQP requires unique queues per requester instance/template in that model.

**"On timeout, retry the payment with a new operation ID."** That risks executing the side effect twice. Retry with a stable ID, or query/reconcile first.

**"Just requeue late replies until the requester picks them up."** The pending entry already timed out; infinite requeues form a poison loop. On fixed queues, isolate in a DLQ for triage—never replay blindly.

**"Counting handler invocations equals counting business mutations."** Idempotent consumers may receive redeliveries and skip duplicates; measure committed business effects separately.

## 19. Pre-Incident-Closure Checklist

- [ ] Pinpointed whether timeout fired at **Spring `RabbitTemplate`**, HTTP client, or another layer?
- [ ] Verified runtime `replyTimeout` in milliseconds, not just config files?
- [ ] Proved the request reached the exchange, routed to the queue, and reached a worker?
- [ ] With mandatory returns, handled `AmqpMessageReturnedException` rather than waiting for `null`?
- [ ] Confirmed whether **Direct Reply-To** or **fixed reply queue** is active at runtime?
- [ ] If Direct Reply-To, team understands pseudo-queue has no buffering, durability, or DLQ?
- [ ] If fixed reply queue, each requester/template owns a unique queue and the listener container wires `RabbitTemplate`?
- [ ] Request `replyTo` and `correlationId` copied consistently into replies?
- [ ] If `userCorrelationId=true`, IDs are guaranteed unique across concurrent pending RPCs?
- [ ] Measured worker p99, queue wait, publish/reply latency, and downstream bottlenecks?
- [ ] Late replies logged and reconciled by `operationId` rather than assumed failed?
- [ ] Avoided high-cardinality message/correlation IDs in metric labels and sensitive payloads in logs?
- [ ] Side-effecting RPC retries guarded by DB or downstream provider idempotency?
- [ ] Real-RabbitMQ integration tests cover late replies, correlation mismatches, shared fixed queues, and consumer restarts?
- [ ] Verified fixed-reply DLQ messages are **not** mistaken for successful business completions?
- [ ] Confirmed SLO still suits sync RPC or migrated to async commands + persisted results?

**Conclusion:** An RPC timeout in Spring AMQP is a **signal that no result arrived within the deadline**, not a guarantee that the worker failed. To resolve it accurately, separate publish/routing, worker execution, reply routing, correlation, and late delivery; configure `RabbitTemplate.replyTimeout`, `replyErrorHandler`, Direct Reply-To, or fixed reply queues properly; measure end-to-end latency; and retry strictly around **idempotent business operations**. When replies must be durable or work takes longer, replacing sync RPC with **async commands + outbox + persisted results + reconciliation** makes systems far easier to observe and recover.

## References

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `sendAndReceive`/`convertSendAndReceive`, 5-second default timeout, `replyTimedOut`, `replyErrorHandler`, correlation keys, fixed reply queues, and late replies.
- [Spring AMQP — Reply Management with @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): `@SendTo`, reply-to precedence, automatic replies, reply post-processors, and correlation.
- [Spring AMQP — RabbitTemplate and Publisher Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `mandatory`, `ReturnsCallback`, `CorrelationData`, publisher confirms, and limitations.
- [Spring AMQP — RabbitTemplate 3.2 Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.8/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): `replyTimedOut`, `setReplyTimeout`, `setReplyErrorHandler`, and correlation configuration.
- [Spring AMQP — AsyncRabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `receiveTimeout` on async APIs, future timeouts, and pending cancellation.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): zero-buffer, at-most-once, requester disconnect behavior, pseudo-queue, and metrics.
- [RabbitMQ — RPC Tutorial](https://www.rabbitmq.com/tutorials/tutorial-six-java): `replyTo`, `correlationId`, idempotency, and handling duplicate replies.
- [RabbitMQ — Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between publisher confirms, consumer acknowledgements, and RPC business outcomes.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject without requeue, DLX/DLQ, and limits of dead-lettering.

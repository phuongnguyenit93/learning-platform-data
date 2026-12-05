# Publisher Confirm/Return in Request–Reply Flows

In **Spring AMQP**, an application can use `RabbitTemplate` to send a request over RabbitMQ and wait for a result (reply) from a `@RabbitListener`. Although this call looks like a synchronous function, underneath it still performs **two independent publishes** across the network and broker. It is therefore essential to distinguish:

1. **Publisher confirm**: did RabbitMQ accept or reject the **request** publish?
2. **Publisher return**: did the request reach an exchange without **routing to any queue**?
3. **Reply**: did the responder process the request and send back a result that the requester received?

These three signals answer **three different questions**. A publisher confirm with `ack=true` does not guarantee a reply was received; a request returned with `NO_ROUTE` can still receive a confirm `ack=true`; and a reply timeout does not prove the business operation was not executed.

This lesson belongs to the **Request and Reply** chapter of the `SPRING_AMQP` module. Its goal is configuring `RabbitTemplate`, exchanges, queues, and bindings to practice request–reply with publisher confirms, publisher returns, correlation, timeouts, and reliable error handling.

## 1. Seeing Both Publishes Clearly in One RPC

A realistic example: an API needs the latest price of a product from a pricing service. The requester sends the product code to `pricing.rpc` with routing key `price.lookup`. The responder listening on `pricing.rpc.requests` computes the price and replies via the `reply-to` address supplied by the requester.

```mermaid
sequenceDiagram
    participant A as Requester / RabbitTemplate
    participant B as RabbitMQ
    participant Q as pricing.rpc.requests
    participant R as Responder / @RabbitListener
    A->>B: Publish request<br/>exchange + routing key + reply-to
    alt No binding/queue receives request
        B-->>A: basic.return (mandatory=true)
        B-->>A: publisher confirm ACK
    else Request is routed
        B->>Q: Enqueue request
        B-->>A: publisher confirm ACK
        Q->>R: Deliver request
        R->>B: Publish reply to reply-to
        B-->>A: Deliver reply (if requester is still listening)
        R->>B: Consumer ACK request (per container)
    end
```

The diagram illustrates the two branches and **does not promise exact ordering** between publish confirms, responder execution, and replies. Publisher confirms arrive asynchronously; the responder may process very quickly, or network timing may deliver the reply before the confirm callback runs. Consumer acknowledgement on the responder side is a **separate** mechanism from publisher confirms.

| Stage | Sender | Observation Mechanism | What Is Known |
| --- | --- | --- | --- |
| Requester → exchange/queue | Requester | `publisher confirm` | Broker accepted the publish per the target queue's durability guarantees; `ack=false` signals failure |
| Exchange → request queue | Requester | `mandatory` + `basic.return` | Exchange found no valid destination queue for the request |
| Request queue → responder | Responder | Consumer `basic.ack` / `basic.nack` | Responder acknowledged delivery processing to the broker per application logic |
| Responder → reply address | Responder | Separate publisher confirm/return **for the reply**, if configured | Broker handled the second publish; does not guarantee the requester received it |
| Broker → requester | Requester | Reply + correlation ID | The RPC caller actually received the matching response |

**Guarantee boundary:** confirms/returns on the **request** only describe the request publish. They do not replace transactions, retries, dead-lettering, consumer processing acknowledgements, or reply delivery guarantees.

## 2. Publisher Confirm: Did the Broker Accept the Publish?

When publisher confirms are enabled, the broker sends `basic.ack` or `basic.nack` for a publish on the channel. In Spring AMQP, `RabbitTemplate` receives the result via `ConfirmCallback` or `CorrelationData.getFuture()`:

- `ack=true`: the broker accepted the publish. For persistent messages routed to durable queues, RabbitMQ confirms only after meeting the corresponding storage conditions; for quorum queues, a quorum of replicas must accept the message.
- `ack=false`: the publish failed at the broker/client infrastructure level; `cause`/`reason` may contain details, though not every broker `nack` provides a reason.
- **No confirm before deadline**: the state is **unknown**, especially when the connection drops after the broker received the publish but before the requester received the confirm.

Publisher confirm **does not say** that a `@RabbitListener` ran, that a database committed, or that a reply was emitted. Treating `ack=true` as RPC business success causes business-logic bugs.

Moreover, `ack=true` can still arrive when an exchange **did not route to any queue**. That is where publisher returns fill the gap.

## 3. Publisher Return: The Request Found No Destination Queue

With `mandatory=true` on the publish, when a valid exchange cannot route a message to any queue, RabbitMQ sends `basic.return` with a code and text such as `NO_ROUTE`. Afterward, the broker **can still** send a publisher confirm `ack=true`: the exchange handled the publish successfully, yet no queue received it.

For Spring AMQP to surface this signal to the requester, two conditions are required:

- The connection factory has `publisher-returns=true`.
- `RabbitTemplate` sends requests with `mandatory=true` (or a matching `mandatory-expression`).

**RPC-specific behavior:** when calling `RabbitTemplate.sendAndReceive(...)` or `convertSendAndReceive(...)`, if the request is unroutable and publisher returns are enabled, the template can **immediately throw `AmqpMessageReturnedException`**. This exception contains the returned message, `replyCode`, `replyText`, exchange, and routing key.

**Do not register a separate `ReturnsCallback` on the same `RabbitTemplate` used for RPC** if you want the template to detect returns and throw `AmqpMessageReturnedException` via this mechanism. A template supports only one returns callback; a custom callback can hijack the return handling that RPC relies on. If your application also publishes one-way events and wants to track returns via `setReturnsCallback(...)`, use **a separate `RabbitTemplate`** for that publishing path.

| Result | Accurate Interpretation |
| --- | --- |
| `basic.return: NO_ROUTE` then `confirm: ack=true` | Broker accepted the publish, but **the request reached no queue**; RPC reports a routing error |
| No return and `confirm: ack=true` | Basis to confirm the request was routed/accepted by the broker; **no conclusion yet on processing or reply** |
| `confirm: ack=false` | Publish failed or hit an error; check `cause` and connection health |
| Publish to a **non-existent** exchange | Channel closes with an error; **not** a normal `NO_ROUTE` case and no `basic.return` is emitted |
| No confirm, connection dropped | **Ambiguous state**; retrying can create duplicate requests |

If the exchange has an alternate exchange (AE), seeing no return may mean the message was routed by the AE. When verifying whether a request reached the intended business queue, inspect the full topology and bindings rather than relying on a single flag.

## 4. Reply: The Application-Level Signal

Request–reply relies on two key message properties:

- `replyTo`: address where the responder sends the result; `RabbitTemplate` typically fills this automatically when using `sendAndReceive`/`convertSendAndReceive`.
- `correlationId`: identifier pairing a **reply** with the exact waiting request. `RabbitTemplate` manages correlation per its internal rules; when using a fixed reply queue, both sides must agree on the corresponding header.

Spring AMQP also has `CorrelationData` passed into send calls. **This object links a publisher confirm to a publish attempt**, which is distinct from `MessageProperties.correlationId` used to match replies.

| Identifier | Which Layer | What Is It Used For? |
| --- | --- | --- |
| `MessageProperties.correlationId` | AMQP message / RPC | Matches a reply to a request |
| `CorrelationData.id` | Spring AMQP publisher | Matches a publisher confirm/return to **one publish attempt** |
| `messageId` or `businessRequestId` | Business data | Deduplication, auditing, and outcome lookup |
| Trace ID | Distributed observability | Links logs across requester, broker, and responder |

Do not randomly generate a fresh correlation ID at every hop and treat them as the same identifier. A **business request ID preserved across retries** helps the responder prevent duplicate processing; a **per-attempt publish ID** helps analyze confirms for each send attempt.

### 4.1. Direct Reply-To and Fixed Reply Queues

When no fixed reply queue is configured, `RabbitTemplate` defaults to **RabbitMQ Direct Reply-To** if supported by the broker. This avoids creating temporary queues per request and works well for short RPCs:

```text
Requester -> pricing.rpc -> pricing.rpc.requests -> Responder
Requester <- amq.rabbitmq.reply-to.<opaque> <- Responder
```

However, Direct Reply-To provides **at-most-once delivery for replies** and does not durably persist them: if the requester disconnects or fails to receive in time, the reply can be lost. More importantly, in AMQP 0-9-1, a reply sent to `amq.rabbitmq.reply-to.*` may be considered **routed** even after the requester has left; the responder will not necessarily receive `basic.return` even with `mandatory` enabled. A publisher confirm on the **reply** also does not prove the requester read the reply.

When replies must survive brief client disconnections, consider a **fixed reply queue**, persisting processing state, or switching to an asynchronous request/result model. If using a fixed reply queue with multiple requester instances, each instance/template needs its own reply queue and listener so instances do not steal each other's replies.

## 5. Configuring Spring Boot and RabbitTemplate

This example uses Spring Boot with `spring-boot-starter-amqp`, a RabbitMQ broker supporting publisher confirms, and application permissions to declare topology. Configuration in `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
```

These two properties enable confirms/returns infrastructure on `CachingConnectionFactory`. Meanwhile, `mandatory` and the timeout are set on the `RabbitTemplate` used for RPC:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PricingRpcConfig {

    @Bean
    DirectExchange pricingRpcExchange() {
        return new DirectExchange("pricing.rpc", true, false);
    }

    @Bean
    Queue pricingRequestQueue() {
        return QueueBuilder.durable("pricing.rpc.requests").build();
    }

    @Bean
    Binding pricingRequestBinding(
            Queue pricingRequestQueue,
            DirectExchange pricingRpcExchange) {
        return BindingBuilder.bind(pricingRequestQueue)
                .to(pricingRpcExchange)
                .with("price.lookup");
    }

    @Bean("pricingRpcTemplate")
    RabbitTemplate pricingRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);
        template.setReplyTimeout(4_000L); // 4-second RPC timeout
        // Do not call setReturnsCallback on this RPC template.
        return template;
    }
}
```

`DirectExchange`, durable `Queue`, and `Binding` define the request path cleanly. `mandatory=true` detects requests that reach no queue; `publisher-confirm-type=correlated` correlates confirms per publish. `replyTimeout` only bounds how long the requester waits for a reply, not how long it waits for publisher confirms.

> In real systems, credentials should come from environment variables or a secret manager. The `guest/guest` account in this example is only suitable for a local RabbitMQ instance with default settings; never use it on public hosts.

## 6. Writing the Requester: Receiving Replies and Observing Confirms

The following example uses the `sendAndReceive(exchange, routingKey, Message, CorrelationData)` overload to retrieve the reply **and** track the request's publisher confirm. `businessRequestId` is supplied by the caller and **preserved** if the same business operation is retried; `CorrelationData.id` identifies the **current publish attempt**.

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.AmqpMessageReturnedException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class PricingRpcRequester {
    private static final Logger log =
            LoggerFactory.getLogger(PricingRpcRequester.class);

    private final RabbitTemplate rpcTemplate;

    public PricingRpcRequester(
            @Qualifier("pricingRpcTemplate") RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public String getPrice(String sku, String businessRequestId) {
        String publishAttemptId = UUID.randomUUID().toString();
        CorrelationData publishData = new CorrelationData(publishAttemptId);

        // This callback tracks broker confirm asynchronously.
        publishData.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                log.error("Publisher confirm did not complete: {}",
                        publishAttemptId, error);
                return;
            }
            if (confirm == null || !confirm.isAck()) {
                log.warn("Request publish NACK: {}, reason={}",
                        publishAttemptId,
                        confirm == null ? "unknown" : confirm.getReason());
                return;
            }
            if (publishData.getReturn() != null) {
                log.warn("Request publish ACKed but unroutable: {}",
                        publishAttemptId);
                return;
            }
            log.info("Request publish ACK: {}", publishAttemptId);
        });

        Message request = MessageBuilder
                .withBody(sku.getBytes(StandardCharsets.UTF_8))
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .build();
        request.getMessageProperties().setMessageId(businessRequestId);

        try {
            Message reply = rpcTemplate.sendAndReceive(
                    "pricing.rpc", "price.lookup", request, publishData);
            if (reply == null) {
                throw new IllegalStateException(
                        "Reply timeout; unknown whether business logic ran. "
                        + "businessRequestId=" + businessRequestId);
            }
            return new String(reply.getBody(), StandardCharsets.UTF_8);
        } catch (AmqpMessageReturnedException ex) {
            throw new IllegalStateException(
                    "Request was not routed: "
                    + ex.getReplyText() + ", businessRequestId="
                    + businessRequestId, ex);
        }
    }
}
```

**How to interpret the example's outcomes:**

- Receiving `Message reply`: the requester received an answer. This is the business signal; depending on protocol design, the listener may encode success, error, or status inside the body.
- `AmqpMessageReturnedException`: the request reached no queue, surfaced via `mandatory=true` and `publisher-returns=true`. You can fix the binding/routing key before retrying.
- `reply == null`: timeout expired; the request **may have already been processed**, only the reply did not arrive in time. Do not blindly conclude failure and re-execute the business action.
- `CorrelationData.getFuture()` callback: tracks the confirm **asynchronously**, and may fire before or after `sendAndReceive` completes. Never depend on callback ordering for reply-confirmation logic.
- `CorrelationData.getReturn()`: helps inspect returned requests when both publisher returns and confirms are enabled. In RPC, the primary failure signal for an unroutable request remains `AmqpMessageReturnedException`.

The code above illustrates the principle using `IllegalStateException`. Production applications should define specific error types (e.g., `RequestUnroutable`, `ReplyTimedOut`, `PublishOutcomeUnknown`), metrics, and retry workflows grounded in business idempotency.

### 6.1. Why Not Wait on the Confirm as If It Were the Reply?

These two signals complete at different times. If `getFuture()` completes with `ack=true` while `sendAndReceive` is still waiting, the request may be sitting in the queue or currently executing on the responder. Conversely, if the reply arrives before the confirm callback runs, that does not invalidate the reply.

Never call `getFuture().get()` without a bound on an HTTP request thread. If you need to audit publishes, bound confirm waits separately, observe via callbacks or async events, and explicitly model an **unknown publish outcome** state. The two timeouts do not replace each other.

## 7. Writing the Responder: Returning Results via @RabbitListener

With a `@RabbitListener` returning an object or `String`, Spring AMQP can automatically send the reply to the request's `replyTo` address. Minimal example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PricingRpcResponder {

    @RabbitListener(queues = "pricing.rpc.requests")
    public String lookupPrice(String sku) {
        // Fixed sample data; production would call a pricing service.
        return "sku=" + sku + ";priceVnd=120000";
    }
}
```

In this setup, the listener adapter uses `replyTo` and the associated correlation metadata when replying. `@SendTo` is unnecessary when requests already carry a valid reply address. If `replyTo` is absent, you can specify a fallback destination with `@SendTo`, while recognizing that this is a different routing mechanism.

**An often-overlooked pitfall:** having `@RabbitListener` finish and RabbitMQ acknowledge the request on the consumer side does not mean the requester received the reply. Publishing the reply is a separate leg; if strict verification of that leg is required, intentionally design the responder's publish, confirms, retries, and acks. A listener method that merely executes `return String` does not prove end-to-end delivery.

With Direct Reply-To in particular, the reply can be lost if the requester disconnects right after the responder processes the request. The standard mitigation is **status lookup by `businessRequestId`**, combined with idempotent handling so the requester can retry safely without creating duplicate business actions.

## 8. Failure Scenarios and Appropriate Actions

| Scenario | Request Confirm | Request Return | Reply | Recommended Action |
| --- | --- | --- | --- | --- |
| Request enters queue, responder replies in time | Usually `ack=true` | None | Received | Use result, log correlation |
| Wrong routing key, exchange exists without binding | May be `ack=true` | `NO_ROUTE` | None | Report topology error, fix route; do not treat ACK as success |
| Request exchange does not exist | Channel error / possible framework NACK | Not `NO_ROUTE` | None | Verify exchange declaration and exception; avoid infinite retries |
| Request enters queue, responder is slow | `ack=true` | None | Timeout | Query status; retry with stable business ID if safe |
| Responder commits DB, then requester disconnects | `ack=true` | None | May be lost | Treat business operation as **possibly completed**, enforce idempotency |
| Responder sends Direct Reply-To reply after requester left | Reply confirm may ACK | Reply return may **not** happen | Requester misses it | Do not treat reply confirm as proof of receipt |
| Requester connection drops before confirm | Missing or uncertain | Uncertain | Uncertain | Ambiguous publish state; query state, retry cautiously |
| Reply arrives after `replyTimeout` | Independent | Independent | Treated as late reply | Track late replies; never route into a subsequent RPC |

### 8.1. Difference Between Timeout and Routing Failure

Spring AMQP's `replyTimeout` defaults to roughly **5 seconds**; `sendAndReceive` returns `null` if no reply arrives within that window. With `mandatory=true` and publisher returns properly configured, an unroutable request can throw `AmqpMessageReturnedException` instead of waiting out the timeout. These two cases require different reporting and retry behavior:

- **Unroutable:** most likely a configuration error or wrong routing key; fix the topology.
- **Timeout:** the request may be queued, the responder may be slow or failing, the reply may have been lost, or the requester may have disconnected. Verify business state before re-issuing side-effecting operations.

For late replies, Spring AMQP rejects replies that no longer have a waiting request; you can configure dead-lettering on a **fixed reply queue** to capture them for investigation. With Direct Reply-To, there is no durable reply queue to collect them that way.

### 8.2. When Should You Use a Publisher Returns Callback?

For standard one-way publishing, a valid configuration looks like:

```java
// A separate RabbitTemplate for one-way publishing (not used for RPC).
eventTemplate.setMandatory(true);
eventTemplate.setReturnsCallback(returned -> {
    // Record metrics, log exchange / routing key / reply code.
    System.err.println("Unroutable: " + returned.getReplyText());
});
eventTemplate.setConfirmCallback((data, ack, cause) -> {
    // Record publish status; do not wait for a reply here.
});
```

This snippet illustrates callback registration on an `eventTemplate` variable initialized/configured elsewhere. In the RPC branch from Section 6, **do not set a custom returns callback** on `pricingRpcTemplate`: the template needs to keep its internal return handler to detect unroutable requests and throw the exception.

## 9. Hands-On Verification of Each Signal

Prepare a running RabbitMQ broker and an application with the `pricing.rpc` exchange, `pricing.rpc.requests` queue, `price.lookup` binding, publisher confirms/returns, and the two requester/responder classes above.

1. **Success path:** call `getPrice("P-100", "order-101")`. Observe both the reply `sku=P-100;priceVnd=120000` and publisher confirm `ack=true`; both signals are logged separately.
2. **Unroutable request:** in a test environment, temporarily remove the `price.lookup` binding and invoke the RPC. Expect `AmqpMessageReturnedException` with `NO_ROUTE`; you may also observe publisher confirm `ack=true`. Restore the binding afterward.
3. **Slow response:** make the responder take longer than `replyTimeout=4000` ms. The requester receives `null` (mapped to a timeout error in the example), while the responder can still complete later.
4. **Broker/network drop:** drop the connection while a request is being sent. Do not assume the request was definitely lost or received; record `businessRequestId` for lookup and safe retry.
5. **Responder stopped:** requests still enter the queue and get confirm ACK, yet no reply arrives before timeout. This demonstrates **broker ACK ≠ service processing**.
6. **Testing lost replies:** in an isolated environment, let the requester expire/exit before the responder replies via Direct Reply-To. Observe the timeout even though the responder completed the work.

For diagnostics, log at minimum `businessRequestId`, `CorrelationData.id`, message correlation ID (if present), exchange, routing key, send timestamp, broker ACK/NACK timestamp, `replyCode` on return, reply wait time, and responder processing duration. Do not log full payloads containing sensitive data.

Useful metrics include `request_publish_ack`/`request_publish_nack` rates, `request_return_no_route`, `rpc_reply_timeout`, `rpc_response_latency`, late reply count, request queue depth, prevented duplicate executions, and publisher confirm latency.

## 10. Principles for Designing Reliable Request–Reply

1. **Keep three states separate** in logs and metrics: `publishOutcome`, `routingOutcome`, and `businessReplyOutcome`. Do not collapse them into a single `success` boolean and guess.
2. **Use `mandatory=true` and publisher returns** to catch requests that find no queue; remember RPC requires the template to retain its internal returns callback.
3. **Keep idempotency keys stable across retries** because timeouts or missing confirms do not reveal whether the request was processed.
4. **Set timeouts and retries to match SLAs**, preventing request pile-ups when responders slow down. Backoff, retry caps, and circuit breakers help relieve pressure.
5. **Choose the reply mechanism matching required durability.** Direct Reply-To is lightweight but at-most-once; fixed reply queues or async submit-and-poll models fit better when recovery after disconnects is needed.
6. **Distinguish confirming a reply send from confirming requester receipt.** If you must know for certain that the requester received the outcome, add application-level acknowledgement/protocol or persisted result state; a responder-side publisher confirm is not enough.
7. **Coordinate database transactions and messaging intentionally.** Updating a database and sending a reply has no automatic cross-system atomicity. For critical work, use an outbox or durable processing state for safe retries.

A clear state representation looks like:

```text
Publish request: ACCEPTED | UNROUTABLE | NACKED | UNKNOWN
Business result: REPLIED_OK | REPLIED_ERROR | TIMED_OUT | UNKNOWN

ACCEPTED + TIMED_OUT  => Request may have been processed; check status before retrying.
UNROUTABLE + UNKNOWN => Check topology, do not wait for responder.
ACCEPTED + REPLIED_OK => Requester received result; business logic still needs idempotency.
```

## 11. Self-Check Questions

1. Why can a request have `publisher confirm ack=true` alongside `basic.return NO_ROUTE`?
2. When `RabbitTemplate.sendAndReceive` times out, can you conclude the responder has not updated the database? Why or why not?
3. How do `CorrelationData.id` and `MessageProperties.correlationId` differ in responsibility?
4. Why should you not register `setReturnsCallback` directly on the same RPC template that needs `AmqpMessageReturnedException`?
5. Does Direct Reply-To guarantee the reply reaches the requester if the responder gets a publisher confirm `ack=true`?
6. When resending a request after a network error, which ID should remain unchanged to avoid executing a business transaction twice?

## References

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `sendAndReceive`, `replyTimeout`, `AmqpMessageReturnedException`, and callback requirements in RPC.
- [Spring AMQP — AmqpTemplate: Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, `getFuture()`, `getReturn()`, and callback policies.
- [Spring AMQP — Reply Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): `@RabbitListener` returning replies via `replyTo`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): guarantee scope and ordering of `basic.return`/publisher confirms.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): at-most-once properties, lost replies, and `mandatory` limits on the pseudo-queue.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): message duplication risks and idempotency under retries.

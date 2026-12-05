# Configuring a Reply Listener and Distinguishing It from a Business Listener

In **Spring AMQP**, the same application may send commands with `RabbitTemplate`, receive events with `@RabbitListener`, and wait for results from another service over RabbitMQ. All of these flows involve a "listener," yet a **reply listener** and a **business listener** perform two different jobs. Confusing their roles easily leads to creating the wrong consumer on a reply queue, breaking `correlationId` matching, or causing request–reply calls to always time out.

This lesson belongs to the **Request and Reply** chapter of the **SPRING_AMQP** module, building on `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to design reliable asynchronous communication. The focus here is **configuring the reply receiver on the request-sending side**, examining the role of the business listener on the processing side, and knowing when a separate `MessageListenerContainer` is or is not needed.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Describe the request → business processing → reply flow and the roles of `replyTo` and `correlationId`.
2. Distinguish the **request listener** on the business-processing side from the **reply listener** on the result-waiting side.
3. Use `RabbitTemplate.convertSendAndReceive(...)` with **Direct Reply-To** without manually configuring a reply listener.
4. Configure a **fixed reply queue** using `RabbitTemplate.setReplyAddress(...)` and a `SimpleMessageListenerContainer` with `RabbitTemplate` as the listener.
5. Recognize timeouts, replies arriving at the wrong queue, missing correlation, and misconfigurations in multi-instance deployments.
6. Choose request–reply for appropriate tasks while understanding its guarantees around delivery, wait timeouts, and duplicate processing.

## 2. How Does a Reply Listener Differ from a Business Listener?

Suppose the Order service asks the Quote service: "What is the price of SKU-42?" The Quote service fetches the data and returns "125000". This is request–reply (also called RPC over a message broker).

```mermaid
sequenceDiagram
    participant C as QuoteClient (requester)
    participant T as RabbitTemplate
    participant B as RabbitMQ
    participant L as @RabbitListener (responder)
    C->>T: convertSendAndReceive("SKU-42")
    T->>B: Request to quotes.requests.q<br/>replyTo + correlationId
    B->>L: Deliver request
    L->>L: Calculate price / business query
    L->>B: Reply "125000"<br/>sent to replyTo
    B->>T: Deliver reply to reply listener
    T->>T: Match correlationId with waiting request
    T-->>C: Return result "125000"
```

| Criterion | Business Listener (request handler) | Reply Listener (response receiver) |
| --- | --- | --- |
| Which side? | **Responder**: the service asked to perform work. | **Requester**: the service that sent the request and is waiting for a reply. |
| What data does it receive? | Request messages on the **request queue**. | Result messages at the **reply address / reply queue**. |
| Primary responsibility | Run business logic, handle errors, and produce the result. | Route the reply back to the exact waiting call via **correlation ID**. |
| Typical implementation | `@RabbitListener` on a service method; may return a value. | Managed internally by Spring AMQP with Direct Reply-To; or `RabbitTemplate` as the `MessageListener` in a fixed queue's container. |
| State to manage | Idempotency, retries, ACK/NACK, and request DLQ. | In-flight requests, correlation, timeouts, and late/unknown replies. |
| Should quote pricing logic run here? | Yes. | No; this is infrastructure for matching responses to requests. |

**Further distinction:** a `@RabbitListener(queues = "orders.events.q")` consumer handling an `OrderCreated` event and returning `void` is also a **business listener**, but it follows a **one-way/event-driven** model: there is no `convertSendAndReceive` call waiting for a result. The same `@RabbitListener` annotation can create either a **request handler** or an **event handler**; what decides is the message contract and how the return value is used.

## 3. How `replyTo` and `correlationId` Work

In AMQP 0-9-1, each request can carry the following properties:

- `replyTo`: the destination address where the responder should send the reply. For a regular queue, this can be a queue name (routed via the default exchange) or an `exchange/routingKey` routing address; for Direct Reply-To, it is a virtual address provided by the broker.
- `correlationId`: an identifier helping the requester determine which request a reply belongs to. When multiple requests are in flight concurrently, looking only at the reply queue name is **not enough** to match results.
- `messageId`: a publisher-assigned message identifier; it does not replace `correlationId` in the template's reply-matching algorithm.

Conceptual example, omitting headers and bodies for readability:

```text
Request A: body="SKU-42", replyTo="quotes.replies.instance-a.q", correlationId="req-a"
Request B: body="SKU-43", replyTo="quotes.replies.instance-a.q", correlationId="req-b"

Reply B: body="130000", correlationId="req-b"  -> completes request B
Reply A: body="125000", correlationId="req-a"  -> completes request A
```

On the requester side, `RabbitTemplate` creates and manages correlation metadata automatically in standard `sendAndReceive` / `convertSendAndReceive` calls. A responder written with Spring `@RabbitListener` can **return the result directly** so the framework sends the reply to the request's `replyTo` while preserving the required correlation metadata.

When integrating with a responder written in another AMQP library, both sides must agree on the convention: use the request's `replyTo` as the target and return the exact `correlationId` from the request (unless intentionally using a channel-based correlation mode supported by Spring AMQP). Sending the reply to the right queue with the **wrong correlation** still prevents the requester from completing the call.

> Having `RabbitTemplate` manage request/reply **does not guarantee "the business task completed exactly once."** If the client times out, the responder may still be running or may have already finished; you still need appropriate timeouts and business-level idempotency.

## 4. The Default Path: Direct Reply-To Without a Manual Reply Listener

With modern RabbitMQ, the mechanism Spring AMQP typically chooses by default is **Direct Reply-To**. RabbitMQ provides the `amq.rabbitmq.reply-to` pseudo-queue so the requester can receive results without declaring a regular reply queue. Spring AMQP uses `DirectReplyToMessageListenerContainer` to receive responses and reuse consumers/channels according to the framework's design.

Key decision rules:

- **Do not create a real queue named** `amq.rabbitmq.reply-to` via `QueueBuilder` or `RabbitAdmin`.
- **Do not manually create** a `SimpleMessageListenerContainer`/`@RabbitListener` for this pseudo-queue; `RabbitTemplate` already configures the reply path automatically.
- **Do not call** `setReplyAddress("some.fixed.queue")` if you want the default path.
- When the broker supports Direct Reply-To and the template has no fixed reply queue assigned, the template automatically chooses the appropriate reply path. On brokers without support, Spring can fall back to a temporary reply queue.

### 4.1 Declaring the Request Topology

This example uses **Spring Boot + `spring-boot-starter-amqp`** with the default `MessageConverter` to exchange `String` payloads. The exchange and binding below set up the request queue for the quote service. The sample classes can live in one project or be split across two applications; the topology must be declared in the broker environment.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;

@Configuration
@EnableRabbit
public class QuoteTopology {
    public static final String EXCHANGE = "quotes.requests.x";
    public static final String QUEUE = "quotes.requests.q";
    public static final String ROUTING_KEY = "quotes.get";

    @Bean
    Queue quoteRequestQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    DirectExchange quoteRequestExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Binding quoteRequestBinding(@Qualifier("quoteRequestQueue") Queue quoteRequestQueue,
                                DirectExchange quoteRequestExchange) {
        return BindingBuilder.bind(quoteRequestQueue)
                .to(quoteRequestExchange)
                .with(ROUTING_KEY);
    }
}
```

In production, topology may be managed by infrastructure/provisioning tooling, yet both services must still agree on the **request exchange, routing key, and request queue**.

### 4.2 Request Listener: Running Business Logic and Returning the Result

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuoteRequestHandler {

    @RabbitListener(queues = QuoteTopology.QUEUE)
    public String getQuote(String sku) {
        // Demo logic: replace with SKU validation and real data lookup.
        if ("SKU-42".equals(sku)) {
            return "125000";
        }
        return "NOT_FOUND";
    }
}
```

This is a **business listener**. It consumes requests from `quotes.requests.q`, runs handler logic, and **returns a String**. When the request carries a `replyTo` property, the `@RabbitListener` infrastructure sends the result to that address. For this flow, **`@SendTo` is unnecessary**; `@SendTo` primarily provides a default reply destination when a request has no `replyTo`.

The method runs upon delivery from the request queue. Sending the reply and acknowledging the request are separate container steps; do not treat them as an automatic distributed transaction. If business processing throws an exception, typically **no successful reply is sent**; retry/requeue/DLQ behavior depends on the listener container and error handler.

### 4.3 Requester: Only `RabbitTemplate` Is Needed

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuoteRpcClientConfig {

    @Bean
    RabbitTemplate quoteRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(3_000); // 3 seconds, in milliseconds
        // Do not call setReplyAddress: use the default reply mechanism.
        return template;
    }
}
```

Using the template from a service on the requester side:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuoteClient {
    private final RabbitTemplate quoteRpcTemplate;

    public QuoteClient(RabbitTemplate quoteRpcTemplate) {
        this.quoteRpcTemplate = quoteRpcTemplate;
    }

    public String getQuote(String sku) {
        Object result = quoteRpcTemplate.convertSendAndReceive(
                QuoteTopology.EXCHANGE,
                QuoteTopology.ROUTING_KEY,
                sku
        );

        if (result == null) {
            throw new IllegalStateException(
                    "Did not receive quote reply within 3 seconds");
        }
        return (String) result;
    }
}
```

When `getQuote("SKU-42")` runs:

1. `RabbitTemplate` builds the request, populating the reply address and correlation metadata.
2. The broker routes the request to `quotes.requests.q` via the exchange and binding.
3. `QuoteRequestHandler` returns `"125000"`.
4. The framework publishes the reply to `replyTo`; the template's internal reply receiver receives the result.
5. `RabbitTemplate` matches the correlation and returns `"125000"` to `QuoteClient`.

By default, `sendAndReceive` / `convertSendAndReceive` **waits synchronously** until a result arrives or `replyTimeout` expires. The usual default is **5 seconds**; this example sets 3 seconds for illustration. If the wait expires, the method returns `null`; this **does not prove** that the request never reached the broker or that the responder never processed it.

> The `RabbitTemplate` bean configuration above is a standalone example. If Spring Boot already provides a template configured per shared policy, customize the existing bean rather than creating redundant templates.

## 5. When Do You Need an Explicit Reply Listener? Fixed Reply Queue

Some systems need a clearly named reply queue for consumer control, queue monitoring, or integration with existing topology. In that case, configure a **fixed reply queue** instead of Direct Reply-To.

Mandatory rule: **the `replyAddress` that `RabbitTemplate` attaches to requests must actually be listened to by the requester's listener container**.

### 5.1 Java Configuration for a Fixed Reply Queue

The snippet below is an **alternative** to `QuoteRpcClientConfig` in Section 4.3: do not declare both template beans at once in the same example. The request queue, request handler, and `QuoteClient` remain the same.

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
public class FixedReplyConfig {
    // Example name dedicated to ONE requester instance.
    public static final String REPLY_QUEUE = "quotes.replies.instance-a.q";

    @Bean
    Queue quoteReplyQueue() {
        return QueueBuilder.nonDurable(REPLY_QUEUE).build();
    }

    @Bean
    RabbitTemplate quoteRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(3_000);
        return template;
    }

    @Bean
    SimpleMessageListenerContainer quoteReplyListener(
            ConnectionFactory connectionFactory,
            @Qualifier("quoteReplyQueue") Queue replyQueue,
            @Qualifier("quoteRpcTemplate") RabbitTemplate template) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);

        container.setQueues(replyQueue);
        container.setMessageListener(template);
        return container;
    }
}
```

This configuration has **three distinct components**:

1. `quoteReplyQueue`: the real queue used as the reply address. In this example it is non-durable for easy experimentation; production data-durability requirements must be designed separately.
2. `quoteRpcTemplate`: sends requests, sets `replyTo=quotes.replies.instance-a.q`, and tracks the map of waiting requests.
3. `quoteReplyListener`: the container consuming replies from the queue; **`RabbitTemplate` itself** is the `MessageListener` invoked to match `correlationId` and complete the corresponding call.

**Routing path:** when `replyAddress` is just a queue name, the responder sends replies to the **default exchange** with the queue name as the routing key. Thus no extra reply exchange or binding is needed in this example; the queue simply needs to exist so the broker can route to it. If you use an `exchange/routingKey` style `replyAddress`, a matching exchange/binding must exist and the container must still listen on the **actual queue** receiving the replies.

Do not attach `@RabbitListener(queues = FixedReplyConfig.REPLY_QUEUE)` to invoke quote business logic again. Doing so creates a competing consumer against `quoteReplyListener` and causes lost replies or failed correlation. The reply listener here is **client-side infrastructure**.

### 5.2 Why Must `RabbitTemplate` Be Set as the `MessageListener`?

`RabbitTemplate` does more than send requests: it maintains in-memory state of pending requests awaiting replies on the requester. Each request has a correlation ID. When the container invokes `RabbitTemplate.onMessage(reply)`, the template uses that correlation metadata to unblock the matching waiting call.

If you only configure:

```java
template.setReplyAddress("quotes.replies.instance-a.q");
```

without configuring a `SimpleMessageListenerContainer` to hand messages back to the template, requests will never receive results. Modern Spring AMQP even detects a missing reply listener and may throw `IllegalStateException` when attempting request–reply over a fixed reply address. Do not write a separate custom consumer just to receive and `return` results yourself; use the framework's correlation path.

### 5.3 Running Multiple Instances: Each Requester Needs Its Own Reply Queue

A regular RabbitMQ reply queue distributes messages across **competing consumers**; it does not route messages to the right application instance based on `correlationId`.

Suppose there are two instances:

```text
Client A: sent request #a, waiting on correlationId=a
Client B: sent request #b, waiting on correlationId=b

BOTH consume from reply queue "quotes.replies.shared.q"
Reply for #a may be delivered by the broker to Client B.
Client B has no pending request #a -> #a cannot complete on Client A.
```

Therefore, when using a **fixed reply queue**, **each `RabbitTemplate` instance needs a unique reply queue** (or another intentionally designed reply-dispatching architecture). In production, you can derive the name from an instance ID while defining queue creation/cleanup policies and listener lifecycles. Do not copy the literal `instance-a` constant verbatim across multiple replicas.

Direct Reply-To avoids this exact per-instance queue management problem.

## 6. Comparing the Two Reply Approaches

| Characteristic | Direct Reply-To | Fixed Reply Queue |
| --- | --- | --- |
| Reply queue | Virtual address `amq.rabbitmq.reply-to`; broker creates no regular physical queue. | Real named queue; must exist and fit the topology. |
| Requester-side reply listener config | Managed automatically by `RabbitTemplate` and the framework; no manual container. | Create a container listening on the queue and call `setMessageListener(rabbitTemplate)`. |
| Where correlation lives | `RabbitTemplate`. | `RabbitTemplate`. |
| Multiple instances | No shared fixed reply queue across replicas needed. | Each template/instance needs its own queue to prevent misdelivery across consumers. |
| Reply buffering | No buffering; at-most-once for replies, may be lost if requester disappears. | Can buffer in the queue per broker config; still requires timeout and requester-state handling. |
| Best suited for | Short RPCs, many requesters, retries acceptable on lost replies. | Need queue visibility, consumer control, or an intentional reply topology. |
| Operational cost | Fewer queue resources and configurations. | Must manage queues, lifecycle, concurrency, and multi-replica configuration. |

**Do not equate "having a durable queue" with "RPC cannot lose results."** With a fixed reply queue, if the requester application restarts, the template's in-memory pending request map is gone. An old reply sitting in the queue still cannot complete a waiting call; an application-level durable protocol is required to resume work across restarts.

**Direct Reply-To** has **at-most-once** reply delivery semantics: the broker does not buffer replies and can discard a reply if the requester disconnects. If losing a reply is unacceptable, design a real reply queue backed by persisted state, progress tracking, and business recovery.

## 7. Distinguishing Three Types of Listeners by Example

### 7.1 Request Handler: a `@RabbitListener` Returning Data

```java
@RabbitListener(queues = "quotes.requests.q")
public String calculatePrice(String sku) {
    return pricingService.findPrice(sku);
}
```

This method consumes a **request message**. Its return value can become a reply thanks to the `replyTo` carried by the request. Its primary role remains business logic.

### 7.2 Event Handler: a `@RabbitListener` Consuming a One-Way Event

```java
@RabbitListener(queues = "orders.events.q")
public void onOrderCreated(String orderId) {
    auditService.recordOrderCreated(orderId);
}
```

This method processes an **event** and does not return a result via request–reply. If it fails, retry, reject, ACK/NACK, and DLQ policies for the event queue must be configured separately.

### 7.3 Reply Listener: Receiving Results for `RabbitTemplate`

```java
SimpleMessageListenerContainer container =
        new SimpleMessageListenerContainer(connectionFactory);
container.setQueueNames("quotes.replies.instance-a.q");
container.setMessageListener(rabbitTemplate);
```

This is the requester's **infrastructure listener** for a fixed reply queue. It does not call `pricingService` or `auditService`. Its sole job is passing replies to the template so the framework can look up correlation and complete `convertSendAndReceive`.

With Direct Reply-To, the manual configuration above **is not written** because Spring AMQP uses `DirectReplyToMessageListenerContainer` automatically. It is still a reply-receiving mechanism, just configured and operated differently.

## 8. Impact of Exceptions, Timeouts, ACKs, and Retries

Request–reply **looks like** a synchronous method call, but because it crosses a message broker, uncertainty remains:

| Scenario | Observable Symptom | How to Handle |
| --- | --- | --- |
| Responder processes fast and returns valid reply | Caller receives result before timeout. | Return result to the calling layer; log correlation and duration. |
| Responder finishes but reply arrives late | `RabbitTemplate` already returned `null`; old reply has no waiting request. | Track late replies; design status lookup or idempotent retries. |
| Responder throws an exception | Usually no successful reply; request may be requeued/retried/DLQ'd. | Classify business errors, define retry/DLQ rules; decide explicitly when to return structured error replies. |
| Request does not route to any queue | Caller may time out if unroutable publishes go undetected. | Enable publisher returns/mandatory as needed and monitor exchanges/bindings. |
| Reply sent to the wrong queue | Template's reply listener never sees the result. | Check `replyAddress`, destination queue, and bindings. |
| Reply missing/wrong `correlationId` | Template cannot match reply to pending request. | Ensure responder preserves correlation; verify cross-language/library interop. |
| Requester disconnects under Direct Reply-To | Reply may be lost because no queue buffers it. | Use timeouts, bounded retries, and idempotency; consider a fixed queue if buffering is needed. |

### 8.1 Timeouts Differ from Business Errors

Suppose the caller sets `replyTimeout=3000`. After 3 seconds with no reply, `convertSendAndReceive` returns `null`. There are at least four possibilities:

1. The broker never routed the request to the responder.
2. The request is sitting in the queue with no idle consumer.
3. The responder is still processing or has finished, but the reply has not arrived yet.
4. The responder replied, but the reply was lost or failed correlation matching.

Thus, **a timeout does not prove the business operation failed**. Especially for side-effecting actions (creating orders, charging payments, deducting inventory), if the caller resends a new request after a timeout, the responder must handle repeats safely via `requestId`/`idempotencyKey`. Correlation ID matches transport replies; it does not replace a business deduplication ID.

### 8.2 Request ACKs and Reply Delivery

ACK/NACK applies to **the message currently being consumed**:

- The business listener ACKs or NACKs the **request** depending on container mode and processing outcome.
- The reply listener consumes the **reply** according to the delivery semantics of the reply queue type. With Direct Reply-To, RabbitMQ uses no-ack and has no buffering to reprocess replies.
- Publisher confirms for request/reply messages (if enabled) only confirm the publish step at the broker; they do not mean the responder completed business logic, nor do they substitute for the caller actually receiving the reply.

In a **fixed reply queue** setup, the requester's listener container and the responder's consumer run on separate channels; request and reply are not automatically executed as **a single transaction**.

### 8.3 When Should You Avoid Synchronous RPC over a Broker?

If a task takes minutes or must persist reliably across restarts, holding a thread in `convertSendAndReceive` until completion is usually inappropriate. Consider **command/event + jobId**, persisting task state, and exposing a status query API or completion event instead. Request–reply fits short operations with clearly bounded timeouts.

## 9. Configuration Checklist and Common Pitfalls

When an RPC call only returns `null` or replies hit the wrong request, check in order:

1. **Request topology:** do the exchange, routing key, and binding deliver messages to the request queue? Does the queue have an active business consumer?
2. **Responder:** does the `@RabbitListener` method execute, return data, or throw an exception? Is the return value published to `replyTo`?
3. **Direct Reply-To:** is the template left on its default mechanism? Did you accidentally create a manual reply listener or declare `amq.rabbitmq.reply-to` as a normal queue?
4. **Fixed reply queue:** does `replyAddress` match the queue the container listens on? Is `container.setMessageListener(...)` wired to the **exact same `RabbitTemplate` instance** sending requests?
5. **Correlation:** are requests and replies properly correlated? If using a non-Spring responder, does it preserve `correlationId`?
6. **Multi-instance scaling:** is a fixed reply queue being consumed concurrently by another replica?
7. **Timing:** does `replyTimeout` accommodate network latency, processing time, and queue wait time?
8. **Errors and observability:** do logs include request ID, correlation ID, source queue, send/receive timestamps, and exceptions? Can you distinguish "unrouted request," "responder error," and "late reply"?

Common mistakes:

- **Attaching `@RabbitListener` to the reply queue to run business logic:** this listener competes with `RabbitTemplate`'s consumer, causing the caller to time out.
- **Setting a fixed `replyAddress` and forgetting the reply listener container:** the template receives no replies and may refuse to initialize the RPC path.
- **Sharing one reply queue across all replicas:** RabbitMQ dispatches to an arbitrary consumer; valid correlation cannot save a reply delivered to a different instance.
- **Assuming `@SendTo` is always mandatory:** when a request already carries `replyTo`, Spring can use that address to send the result.
- **Failing to check for `null` after `convertSendAndReceive`:** the caller misinterprets a timeout as a valid business outcome.
- **Increasing timeouts indefinitely:** piles up waiting calls and causes overload under traffic pressure.
- **Mutating `correlationId` manually or swapping converters without testing:** breaks reply matching or deserialization.
- **Using Direct Reply-To when every reply must be durably stored:** this mechanism can lose replies if the requester disappears.

## 10. Hands-On Lab: Verifying Which Listener Receives Which Message

You can run this lab using a single Spring Boot application connected to a test RabbitMQ broker. Use `String` initially to avoid JSON converter complexity.

### Step 1. Run with Direct Reply-To

- Declare `QuoteTopology`, `QuoteRequestHandler`, `QuoteRpcClientConfig`, and `QuoteClient` as in Section 4.
- Call `quoteClient.getQuote("SKU-42")`.
- Observe the value `"125000"`, wait duration, and logs on the request handler side.
- Check the RabbitMQ Management UI: `quotes.requests.q` exists, while there is **no** real queue named `amq.rabbitmq.reply-to`.

**Prediction:** the request handler receives the request; the template's internally managed reply listener receives the reply; the caller gets the result with no manual reply listener bean.

### Step 2. Switch to a Fixed Reply Queue

- Replace `QuoteRpcClientConfig` with `FixedReplyConfig` from Section 5, keeping the handler unchanged.
- Run **one requester instance** and send the request again.
- Verify `quotes.replies.instance-a.q` exists; verify `quoteReplyListener` is listening on that queue and its `messageListener` is `quoteRpcTemplate`.

**Prediction:** the reply goes to the real queue and is forwarded by the container into `RabbitTemplate` to complete the call; the request handler still uses the **same request queue**.

### Step 3. Intentionally Trigger Configuration Faults in a Test Environment

| Test Change | Expected Symptom | Explanation |
| --- | --- | --- |
| Set `replyAddress` different from `container.setQueueNames(...)` | Spring may detect the mismatch at startup or the caller receives no reply. | The reply address and the listened queue must match. |
| Remove the `quoteReplyListener` bean while keeping a fixed reply address | Spring AMQP may throw `IllegalStateException` when sending an RPC. | No consumer delivers replies back to the template. |
| Make the responder sleep longer than 3 seconds | Caller times out and receives `null` from the template. | Request processing is not automatically cancelled when the caller times out. |
| Run two requesters sharing one fixed reply queue | Some replies go to the wrong instance and callers time out. | Queues dispatch to competing consumers rather than routing by correlation. |

Perform these fault and timeout tests only on a dedicated test broker or virtual host; stop the tests once you observe the behavior to avoid generating uncontrolled retries.

### Step 4. Reconcile the Three Roles

Fill in the following table from your actual logs:

| Message | Who Consumes It? | Where the Code Lives | Expected Result |
| --- | --- | --- | --- |
| Request `SKU-42` | Responder | `QuoteRequestHandler.getQuote` | Returns price, publishes reply to `replyTo` |
| Reply `125000` via Direct Reply-To | Requester | `RabbitTemplate` / `DirectReplyToMessageListenerContainer` infrastructure | Completes the right `convertSendAndReceive` call |
| Reply `125000` via fixed queue | Requester | `SimpleMessageListenerContainer` → `RabbitTemplate` | Completes the right `convertSendAndReceive` call |
| Event `OrderCreated` | Event consumer | Business `@RabbitListener` returning `void` | Processes event and ACKs per policy |

## 11. Core Summary

- A **request listener** consumes from the **request queue**, typically written with `@RabbitListener` to run business logic and optionally return a reply.
- A **reply listener** is the **requester's** response receiver, enabling `RabbitTemplate` to find the waiting request by correlation ID; it does not run business logic.
- With **Direct Reply-To**, Spring AMQP sets up reply reception automatically; **you do not create a reply queue or reply listener container manually**.
- With a **fixed reply queue**, you must set `replyAddress`, declare the real queue, and configure a listener container consuming that queue with **`RabbitTemplate` as the `MessageListener`**.
- Each requester instance using a fixed reply queue needs its own reply address to avoid misdelivery from competing consumers.
- **A timeout does not prove business failure**. Design retries, correlation, idempotency, ACK/NACK, and reply reception to match the required reliability.

## References

- [Spring AMQP Reference — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): Direct Reply-To, fixed reply queues, reply listener containers, correlation, and timeouts.
- [Spring AMQP Reference — Reply Management with `@RabbitListener`](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): how Spring routes return values, `replyTo`, and `@SendTo`.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): pseudo-queue, usage conditions, and at-most-once reply semantics.

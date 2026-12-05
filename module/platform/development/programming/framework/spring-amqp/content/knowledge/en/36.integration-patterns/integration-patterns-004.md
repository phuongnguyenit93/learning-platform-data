# Request–Reply for Requests Requiring Time-Bounded Responses

> **Chapter:** Integration Patterns. **Scope:** Spring AMQP with RabbitMQ AMQP 0-9-1, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, retries, dead-lettering, and system observability. This lesson explains how to design **deadline-bounded request–reply**: a caller sends a request through RabbitMQ, waits for a reply within a bounded interval, and explicitly handles success, failure, timeout, late replies, and duplicates. Examples follow Spring AMQP 3.x/4.x APIs; Spring Boot properties are annotated by version.

## 1. What Is Request–Reply, and Why Must It Be Time-Bounded?

Suppose a sales API receives a credit-limit check request. The `Order API` component needs an **APPROVED / DECLINED** decision from `Credit Service` before returning a response to the HTTP client. However, `Credit Service` is connected over RabbitMQ rather than synchronous HTTP.

**Request–reply** (RPC over a message broker) is used when one service sends a **request message** and waits for a corresponding **reply message**. The broker exchange remains **asynchronous at the transport layer**, yet calling `RabbitTemplate.convertSendAndReceive(...)` can **block the thread** until a reply arrives or a timeout expires.

```mermaid
sequenceDiagram
    participant H as HTTP Client
    participant A as Order API / RabbitTemplate
    participant B as RabbitMQ Broker
    participant C as Credit Service / @RabbitListener
    H->>A: POST /credit-check
    A->>B: Request E42 (reply-to, correlation)
    B->>C: Deliver E42
    C->>C: Check credit
    C->>B: Reply APPROVED
    B-->>A: Correlated reply
    A-->>H: 200 APPROVED
```

Trouble begins when `Credit Service` slows down, the queue develops a backlog, the broker hits an issue, or a reply is lost. An HTTP request **cannot wait forever**, and an unbounded retry policy can trigger multiple duplicate transactions.

A **response time limit** must be defined as an **end-to-end deadline**, not just a `RabbitTemplate` timeout setting. For example, if the HTTP client only allows 2,000 ms, then the total time for input validation, publishing, queue wait, business execution, sending the reply, and returning HTTP **must fit inside that budget**.

### When Should—and Shouldn't—You Use Request–Reply Over RabbitMQ?

| Scenario | Does request–reply fit? | Considerations |
| --- | --- | --- |
| System already uses messaging and needs a short answer from a consumer | Possibly | Requires deadlines, correlation, concurrency limits |
| Need a business decision before returning the HTTP response | Possibly | End-to-end p95/p99 must stay below the HTTP SLA |
| Simply emitting an "order created" event | **Unnecessary** | One-way publish + subscribers is a better fit |
| Long-running work taking minutes/hours, possibly restartable | Usually **no** | Return `202 Accepted` + job ID, persist state, and poll/webhook/event |
| Need exactly-once execution | **Cannot rely on RPC alone** | Transactions, idempotency, outbox/inbox, and reconciliation |
| Can call the target service directly via HTTP/gRPC | Consider alternatives | Broker RPC adds hops, queue waits, and operational overhead |
| Target service frequently overloads | Only with admission control | Bounded requests, backpressure, circuit breakers |

> **Principle:** "Timed out waiting" means **the caller no longer knows the outcome**. It **does not** mean the consumer didn't receive it, didn't process it, rolled back, or that the broker will cancel the request.

## 2. Four Foundational Pieces: Exchange, Routing Key, Reply-To, Correlation

An AMQP 0-9-1 request–reply flow consists of two message streams:

1. **Request path:** producer publishes to an exchange/routing key; a binding delivers to the **request queue**.
2. **Reply path:** listener processes and publishes the reply to the address provided by the caller in the **`replyTo`** property.

**`correlationId`** (or Spring AMQP's channel-based correlation) matches the right reply to the right request when multiple calls are waiting concurrently.

| Property / entity | Meaning | Who owns it? |
| --- | --- | --- |
| `orders.rpc` (direct exchange) | Request entry point | Infrastructure or `RabbitAdmin` |
| `credit.check.request` (durable queue) | Request queue | Infrastructure or `RabbitAdmin` |
| Routing key `credit.check` | Request routing rule | Producer/consumer contract |
| `replyTo` | Reply destination address supplied by requester | Configured by `RabbitTemplate` during RPC |
| `correlationId` | Matches reply to a pending request | Managed by `RabbitTemplate` by default |
| `messageId` | Optional ID for tracing/dedup | Application-managed |
| `requestId` (custom header/payload) | Business ID invariant across retries | Application-managed |
| `deadlineEpochMs` (custom header/payload) | Processing expiration timestamp | Application contract design |

**Do not mix up three kinds of IDs:**

- **`requestId`**: represents the same business request, so **preserve it across retries**.
- **AMQP `correlationId`**: serves a single wait for a reply; the template typically **generates and manages it automatically**.
- **`CorrelationData`**: correlates **publisher confirms** for a publish call—it **does not replace** RPC reply correlation.

For a retried request after a client timeout, there can be **one `requestId` across multiple RPC attempts/correlation IDs**. This is not an error as long as the responder is idempotent and each attempt's reply is sent to the right `replyTo`.

### One Call Across Three Moments

```text
T0    Caller publishes request, starts waiting.
T1    RabbitMQ routes request into queue and may confirm publish.
T2    CreditService sends reply, RabbitTemplate correlates and completes wait.

T1 does not guarantee T2.
If T2 occurs after the caller's deadline: the reply may arrive late or be lost.
```

## 3. Proper Topology for Request–Reply

In typical Spring AMQP setups, **you only need to provision the request exchange, queue, and binding**. Spring `RabbitTemplate` uses **Direct Reply-To** by default when RabbitMQ supports it, so **you do not need to manually declare a reply queue** for the basic case.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CreditRpcTopology {
    @Bean
    DirectExchange creditRpcExchange() {
        return new DirectExchange("orders.rpc");
    }

    @Bean
    Queue creditCheckQueue() {
        return QueueBuilder.durable("credit.check.request").build();
    }

    @Bean
    Binding creditCheckBinding(Queue creditCheckQueue,
                               DirectExchange creditRpcExchange) {
        return BindingBuilder.bind(creditCheckQueue)
            .to(creditRpcExchange)
            .with("credit.check");
    }
}
```

Spring Boot can auto-register `RabbitAdmin` to declare `Queue`/`Exchange`/`Binding` beans once a suitable connection is established. If your organization manages topology via Terraform/Helm/operators, provision externally and keep configurations compatible; never let multiple apps concurrently declare the same resource name with conflicting arguments.

**Request durability:** a `durable queue` and `persistent` messages improve safety across broker restarts, depending on queue type and broker confirms. They **do not** make Direct Reply-To replies durable, nor do they guarantee the client is still waiting when the request executes.

### Bounding the RPC Queue Backlog

A durable queue can accumulate huge numbers of requests while the responder is down. Yet for an RPC with a 2-second deadline, a request waiting 30 minutes is usually worthless; you must set appropriate **queue wait limits, backlog caps, reject/TTL policies, and fail-fast rules**.

Queue length/TTL only provides **broker protection**. Once a message has been delivered to a consumer, queue TTL **does not cancel in-flight work**; the responder must still check `deadlineEpochMs` itself.

## 4. Configuring the Requester with `RabbitTemplate`

### 4.1. Using Default Direct Reply-To

Spring AMQP supports `amq.rabbitmq.reply-to` by default when RabbitMQ provides this feature. With `RabbitTemplate`, do not configure `replyAddress`, `replyQueue`, or a separate reply listener:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class CreditRpcClientConfiguration {

    @Bean("creditRpcTemplate")
    RabbitTemplate creditRpcTemplate(ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setReplyTimeout(1_500L); // milliseconds: 1.5 seconds
        template.setMandatory(true);
        // If RabbitMQ supports it, Spring uses direct reply-to automatically.
        return template;
    }
}
```

In `Spring Boot 3.x`, the equivalent configuration via properties is:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      reply-timeout: 1500ms
      mandatory: true
```

**These two configurations are alternatives:** if using Boot auto-configuration, do not create a duplicate `RabbitTemplate` bean just to change `replyTimeout`. For Spring Boot **4.x**, verify the starter/namespace for the RabbitMQ AMQP 0-9-1 stack before applying YAML; `spring.rabbitmq.*` here targets Boot 3.x.

**Official default:** `RabbitTemplate`'s `sendAndReceive`/`convertSendAndReceive` overloads **wait 5 seconds by default and return `null`** if no reply arrives. `setReplyTimeout(...)` takes **milliseconds**, not seconds.

### 4.2. Client Method with Explicit Timeout Mapping

A simple example uses String payloads to avoid configuring an extra JSON converter. The client sends `"REQ-42:customer-7:1000000"`; the listener returns `"APPROVED"`/`"DECLINED"`.

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class CreditRpcClient {
    private final RabbitTemplate template;

    CreditRpcClient(@Qualifier("creditRpcTemplate") RabbitTemplate template) {
        this.template = template;
    }

    String checkCredit(String requestText) {
        Object reply = template.convertSendAndReceive(
            "orders.rpc", "credit.check", requestText);

        if (reply == null) {
            throw new CreditReplyTimeoutException(
                "No reply within configured RPC timeout");
        }
        if (!(reply instanceof String text)) {
            throw new IllegalStateException(
                "Unexpected reply type: " + reply.getClass().getName());
        }
        return text;
    }
}

class CreditReplyTimeoutException extends RuntimeException {
    CreditReplyTimeoutException(String message) {
        super(message);
    }
}
```

Here `convertSendAndReceive(...)` is a **blocking call**; it does not return a future. Spring AMQP can throw `AmqpException` on connection/routing errors, such as `AmqpMessageReturnedException` when `mandatory` and publisher returns are properly enabled. **Do not lump every exception into "timeout":** an unroutable request means checking exchanges/bindings immediately, not waiting and hot-retrying.

**Note:** `mandatory=true` to receive `basic.return` on unroutable requests only works fully when `publisherReturns` is enabled on `CachingConnectionFactory` and no conflicting `ReturnCallback` interferes with the RPC path. Dedicated producer confirms can also be obtained via overloads accepting `CorrelationData`, though confirming **the request reached the broker** does not mean **a business reply exists**.

### 4.3. Responder with `@RabbitListener` Returning a Value

A `@RabbitListener` with a non-`void` return value is wrapped by the Spring adapter into a reply message and sent to the `replyTo` provided by the requester:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class CreditRpcResponder {
    private final CreditDecisionService decisionService;

    CreditRpcResponder(CreditDecisionService decisionService) {
        this.decisionService = decisionService;
    }

    @RabbitListener(
        id = "creditCheckResponder",
        queues = "credit.check.request")
    public String check(String requestText) {
        return decisionService.check(requestText);
    }
}
```

`CreditDecisionService` is an application-provided business service; for instance, returning `"APPROVED"` or `"DECLINED"`. The responder automatically reads `replyTo` from the request and dispatches the reply—no manual `RabbitTemplate.convertAndSend(...)` call is needed inside the method.

**For requests carrying `replyTo`, `@SendTo` must not be used to override that reply address.** `@SendTo` only provides a **default destination when the inbound message lacks `replyTo`**, so it is unnecessary for standard RPC. The Spring adapter also handles setting the matching correlation so the requester receives the right reply.

## 5. End-to-End Deadline: Client Timeout Alone Is Not Enough

A request with a 2-second SLA **cannot** give 2 seconds to every single hop. You must define a total budget:

```text
HTTP deadline:                         2,000 ms
  - input validation/parsing:            100 ms
  - RPC request publish + queue wait:    250 ms (target)
  - credit check execution:            1,000 ms (target)
  - reply and response serialization:    150 ms
  - jitter headroom:                     500 ms
                                       --------
  Total:                               2,000 ms
```

This is an **illustrative budget**, not a guarantee from RabbitMQ that every hop obeys it. `RabbitTemplate.replyTimeout` only bounds **the caller's wait for a reply**; it knows nothing about external HTTP deadlines, does not cancel in-flight work, and does not interrupt the responder thread.

### 5.1. Embedding an Absolute Deadline in the Request

One way services coordinate is placing a **deadline timestamp** in an application header, such as `x-rpc-deadline-epoch-ms`, alongside a `requestId` for deduplication:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class DeadlineAwareCreditRpcClient {
    private static final String EXCHANGE = "orders.rpc";
    private static final String ROUTING_KEY = "credit.check";

    private final RabbitTemplate template;
    private final Clock clock;

    DeadlineAwareCreditRpcClient(
            @Qualifier("creditRpcTemplate") RabbitTemplate template,
            Clock clock) {
        this.template = template;
        this.clock = clock;
    }

    String request(String customerId, String stableRequestId) {
        long requestTtlMs = 1_500L;
        long deadlineEpochMs =
            clock.millis() + requestTtlMs;

        Object reply = template.convertSendAndReceive(
            EXCHANGE,
            ROUTING_KEY,
            customerId,
            message -> {
                var p = message.getMessageProperties();
                p.setHeader("x-rpc-request-id", stableRequestId);
                p.setHeader("x-rpc-deadline-epoch-ms", deadlineEpochMs);
                // Only acts as TTL while the message sits waiting in the queue.
                p.setExpiration(Long.toString(requestTtlMs));
                return message;
            });

        if (reply == null) {
            throw new CreditReplyTimeoutException(
                "RPC timed out, requestId=" + stableRequestId);
        }
        return (String) reply;
    }
}
```

**Example prerequisites:** the `Clock` constructor parameter requires an appropriate Spring bean, for instance:

```java
@Bean
Clock rpcClock() {
    return Clock.systemUTC();
}
```

This `@Bean` method must reside in a `@Configuration` class importing `java.time.Clock` and `org.springframework.context.annotation.Bean`. `stableRequestId` is supplied upstream or generated **once** at the business boundary and kept identical across retries; never generate a new UUID on each RPC retry.

**Distinguishing the two deadlines:**

- `p.setExpiration("1500")` is **RabbitMQ per-message TTL (ms)**. It helps trim stale requests waiting in the queue, but does not guarantee immediate deletion/DLX routing at exact 1,500 ms across all queue types; brokers have different TTL semantics, and a message **already delivered to a consumer** is never cancelled mid-flight by TTL.
- `x-rpc-deadline-epoch-ms` is an **application-defined contract**. The responder checks it before starting, and re-checks at commit/side-effect boundaries where appropriate.

`Clock.millis()` relies on wall-clock time. Machines must synchronize via NTP and tolerate small clock skew; an absolute deadline header cannot stay accurate under severe clock drift. Within a single JVM, use monotonic time for **remaining duration**; across the network, agree on clear protocols for absolute deadlines, skew, and budgets.

### 5.2. Responder Rejects Expired Requests

```java
import java.time.Clock;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
class DeadlineAwareCreditResponder {
    private final Clock clock;
    private final CreditDecisionService decisions;

    DeadlineAwareCreditResponder(
            Clock clock, CreditDecisionService decisions) {
        this.clock = clock;
        this.decisions = decisions;
    }

    @RabbitListener(queues = "credit.check.request")
    public String check(
            String customerId,
            @Header("x-rpc-request-id") String requestId,
            @Header(name = "x-rpc-deadline-epoch-ms", required = false)
            Long deadlineEpochMs) {
        if (deadlineEpochMs == null || clock.millis() >= deadlineEpochMs) {
            return "EXPIRED:" + requestId;
        }

        // In a real service, DB reads/writes carry their own timeouts.
        return decisions.checkIdempotently(customerId, requestId);
    }
}
```

This code shows a **pre-execution guard**. If the check passes and a database query then runs for 10 seconds, the request can still blow past its deadline. Responders should configure dedicated timeouts on downstream JDBC/HTTP calls, re-check status before critical side effects, and provide a way to **query results by `requestId`**.

**Business note:** a credit-limit check may be read-only, whereas a **payment capture** request has side effects. For payments, expiration must never be treated as proof that "no money was charged." Persist results by idempotency key and reconcile even if the client received a 504.

### 5.3. Do Not Multiply Timeouts Across Retries

Suppose an HTTP client has 2,000 ms left, yet retries the RPC three times with `replyTimeout=1500ms` each—this can block the thread for **4,500 ms**, not counting delays and pre/post work. Total time breaches the SLA even though every individual RPC call has a timeout.

When retrying inside a synchronous request is unavoidable:

```text
remaining = absoluteDeadline - now
if remaining <= minimumUsefulWorkBudget: return timeout

attemptBudget = min(remaining - reservedResponseBudget, configuredMaxWait)
publish / wait with attemptBudget
if transient failure AND remaining sufficient AND retryBudget left:
    backoff + jitter within remaining
else:
    return outcome or unknown status
```

To vary `replyTimeout` per request, **never mutate a shared singleton `RabbitTemplate` bean across threads** by calling `setReplyTimeout(...)` before each send: concurrent requests will overwrite one another's settings. Instead, maintain separate templates per SLO tier, use framework deadline overloads where available, or switch to `AsyncRabbitTemplate` and enforce timeouts/deadlines at the orchestration layer while keeping the template immutable.

## 6. Correlation ID: Avoiding Mixing Up Replies for Request A and Request B

Suppose 100 concurrent requests are all awaiting replies via Direct Reply-To. Spring `RabbitTemplate` maintains a table of pending requests, sets correlation metadata automatically, and matches incoming replies accordingly.

```mermaid
flowchart LR
    A["Call A<br/>corr=A1"] --> T["RabbitTemplate<br/>pending replies"]
    B["Call B<br/>corr=B1"] --> T
    C["Call C<br/>corr=C1"] --> T
    T --> MQ[RabbitMQ]
    MQ --> RESP[Responders]
    RESP --> MQ
    MQ -->|"Reply B1 first"| T
    T --> B
    MQ -->|"Reply A1 later"| T
    T --> A
```

**Never assume replies arrive in request order.** Consumers run concurrently; one request may hit a cache in 5 ms while another hits a database for 500 ms.

### 6.1. Template Manages Correlation by Default

With `convertSendAndReceive(...)`, Spring automatically generates a unique `correlationId` and restores prior correlation state when applicable. **Never hardcode** the same `correlationId` value like `"credit-check"` across requests. If you must supply a custom correlation ID, configure `setUserCorrelationId(true)` and **guarantee uniqueness per request attempt yourself**.

Since Spring AMQP 2.3.7, `RabbitTemplate` offers `setUseChannelForCorrelation(true)` for Direct Reply-To. When enabled, Spring correlates using the channel that sent the request, reducing the requirement for the broker/responder to echo correlation IDs on replies. **This is an internal optimization**—it does not replace maintaining a business `requestId`.

### 6.2. Publisher Confirm Correlation Is Separate

`sendAndReceive` APIs provide overloads accepting `CorrelationData` to observe the **publish confirmation of the request**:

```java
// Illustrates both mechanisms' roles, not a complete service:
var confirmCorrelation =
    new org.springframework.amqp.rabbit.connection.CorrelationData("pub-42");

Object reply = rabbitTemplate.convertSendAndReceive(
    "orders.rpc", "credit.check", "customer-7", confirmCorrelation);

// reply uses RabbitTemplate's internal RPC correlation/reply-to.
// confirmCorrelation.getFuture() tracks publisher confirm for the request.
```

A publisher confirm shows the broker accepted responsibility for the publish; it **does not** show the target service processed it, sent a reply, or that the caller is still waiting. When `mandatory` and publisher returns are enabled, an unroutable request can throw `AmqpMessageReturnedException`; that is a **different** situation from a routed request where the consumer exceeds the deadline.

### 6.3. Defining Request ID and Correlation ID by Scope

| Field | Changes on retry? | Used for |
| --- | --- | --- |
| `requestId` | **No** | Idempotency, business status lookup, audit |
| RPC correlation ID | Usually **yes**, per attempt | Matching one reply to the exact waiting caller |
| `CorrelationData.id` | **Yes**, per publish attempt | Publisher confirms |
| Trace ID | Can stay within one distributed trace or link spans | Observability; do not use as default idempotency key |

Never use a queue name as a correlation ID. When a caller times out and resends with a new correlation ID, the responder must still inspect the original `requestId` to avoid executing business logic twice.

## 7. Direct Reply-To, Temporary Reply Queues, and Fixed Reply Queues

Spring AMQP offers three reply models. Choice depends on **RPC volume and tolerance for lost replies**, not merely queue counts visible in the Management UI.

| Option | How does the broker hold replies? | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Direct Reply-To** (default) | No durable queue; replies flow via a volatile pseudo-queue, **at-most-once** | Minimal queue create/delete overhead; fits short-lived RPC | Replies can drop on caller disconnect, overload, or abandoned waits |
| Temporary exclusive auto-delete reply queue | Temporary queue created per request (per config) | Traditional pattern with an actual temp queue | Queue create/delete overhead; not meant to survive crashes |
| Fixed reply queue (per requester) | Named managed queue, configurable with durable/TTL/DLX | Can buffer/observe replies and tune consumer | Must declare reply listener, isolate per-instance queues, and clean late replies |

### 7.1. What Is Direct Reply-To?

In RabbitMQ AMQP 0-9-1, `amq.rabbitmq.reply-to` is a **pseudo-queue**, not a regular classic queue. The requester consumes with no-ack, and the broker uses a temporary target name with an opaque suffix to route replies back to the right requester; it **does not appear in normal queue listings**.

RabbitMQ defines Direct Reply-To replies as **non-durable, zero-buffer, at-most-once**. If the requester disconnects, falls behind reading, or hits a transport error, the reply can be **dropped**. That is by design, not proof the service never answered.

Spring `RabbitTemplate` uses Direct Reply-To by default on supported brokers; since Spring AMQP 2.0, it manages a `DirectReplyToMessageListenerContainer` reusing consumers. **Do not declare `@RabbitListener(queues = "amq.rabbitmq.reply-to")` yourself.**

### 7.2. Where Does a Late Reply Go?

```mermaid
sequenceDiagram
    participant A as Requester
    participant MQ as Broker
    participant S as Responder
    A->>MQ: Request E42; replyTimeout=1.5s
    MQ->>S: Deliver E42
    Note over S: DB query 3s
    Note over A: 1.5s: RPC returns null (timeout)
    S->>MQ: Reply(E42, APPROVED)
    MQ--xA: Direct reply-to: requester may be gone
    Note over A,S: Side effect/answer may already exist
```

**Never conclude "timeout means no result."** If the responder updated its database, the outcome still exists. Expose `GET /requests/{requestId}` or a status confirmation event to reconcile after timeouts.

With a fixed reply queue, Spring handles expired replies and can reject/DLQ them per configuration; monitor late replies to prevent queue buildup. With Direct Reply-To, you cannot assume any standard DLQ is capturing lost replies.

### 7.3. When to Choose a Fixed Reply Queue

A system running longer RPCs that needs controlled reply buffering or late-message inspection can choose dedicated reply queues. For instance, each requester instance gets its own name:

```text
orders-api-pod-a -> rpc.replies.orders-a
orders-api-pod-b -> rpc.replies.orders-b
orders-api-pod-c -> rpc.replies.orders-c
```

**Crucial:** if multiple requester instances share **one** fixed reply queue, RabbitMQ distributes replies using competing-consumer semantics, meaning instance B can steal a reply meant for instance A and have no matching pending correlation. Every `RabbitTemplate` / requester instance needs its **own reply queue** (or a proven reply-routing scheme)—never assume the broker routes replies by correlation header alone.

### 7.4. Wiring a Fixed Reply Queue (Alternative Option)

The example illustrates **a single requester instance** with queue `rpc.replies.orders.instance-a`. In multi-replica deployments, generate a **unique queue name per instance**, provision it, and manage its lifecycle cleanly:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class FixedReplyQueueConfiguration {

    @Bean("fixedReplyQueue")
    Queue fixedReplyQueue() {
        return QueueBuilder
            .nonDurable("rpc.replies.orders.instance-a")
            .autoDelete()
            .build();
    }

    @Bean("fixedReplyTemplate")
    RabbitTemplate fixedReplyTemplate(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyQueue") Queue replyQueue) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(replyQueue.getName());
        template.setReplyTimeout(1_500L);
        // Do not use Direct Reply-To once a fixed reply queue is specified.
        return template;
    }

    @Bean
    SimpleMessageListenerContainer fixedReplyListenerContainer(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyTemplate") RabbitTemplate template,
            @Qualifier("fixedReplyQueue") Queue queue) {
        SimpleMessageListenerContainer container =
            new SimpleMessageListenerContainer(connectionFactory);
        container.setQueues(queue);
        container.setMessageListener(template);
        return container;
    }
}
```

**Pick only one reply mechanism per template.** Whenever `setReplyAddress(...)` is used, you must configure a listener container on **that exact queue** with `RabbitTemplate` as its message listener; otherwise RPC calls time out or Spring flags incomplete wiring. The Direct Reply-To setup in section 4 **does not** need this container.

**Do not misunderstand durability:** even if you make a fixed reply queue durable, a requester process crash **wipes the in-memory pending futures/correlation table**. A durable queue may retain the reply message, but cannot recreate the lost RPC call or HTTP connection. If results must survive **across restarts**, persist requests/results in a database and allow lookups by `requestId`; a **`202` + job/status** flow is usually simpler and clearer than keeping an RPC call blocked.

## 8. `AsyncRabbitTemplate`: Waiting for Replies Without Pinning HTTP Threads

Synchronous `RabbitTemplate.convertSendAndReceive(...)` is easy to call but **blocks a thread while waiting**. As traffic grows, even when the broker is healthy, blocked threads roughly follow:

```text
Concurrent waiting threads ≈ requests_per_second × average_wait_seconds

Example: 200 requests/sec × 0.5 sec = ~100 waiting threads.
```

This is a steady-state Little's Law estimate; if p99 latency spikes, threads and memory can surge sharply. Therefore, under heavy RPC loads, consider **`AsyncRabbitTemplate`** or convert the whole flow to an asynchronous job.

### 8.1. Creating an `AsyncRabbitTemplate`

```java
import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class AsyncCreditRpcConfiguration {
    @Bean
    AsyncRabbitTemplate asyncCreditRpcTemplate(
            @Qualifier("creditRpcTemplate") RabbitTemplate template) {
        AsyncRabbitTemplate async = new AsyncRabbitTemplate(template);
        async.setReceiveTimeout(1_500L);
        return async;
    }
}
```

`AsyncRabbitTemplate` is a **lifecycle-managed bean**; Spring starts and stops it alongside the application context. Stopping while replies are pending can cancel in-flight futures. It uses an appropriate reply listener/container (including Direct Reply-To when configured as above).

**Important timeout difference:** `AsyncRabbitTemplate` defaults `receiveTimeout` to **30 seconds**, **different** from `RabbitTemplate.replyTimeout`'s 5-second default. When an async reply times out, the future completes **exceptionally** with `AmqpReplyTimeoutException`, rather than returning `null` like the blocking method.

### 8.2. Returning `CompletableFuture` Without Blocking Callbacks

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class AsyncCreditClient {
    private final AsyncRabbitTemplate asyncTemplate;

    AsyncCreditClient(AsyncRabbitTemplate asyncTemplate) {
        this.asyncTemplate = asyncTemplate;
    }

    CompletableFuture<?> send(String customerId) {
        return asyncTemplate.convertSendAndReceive(
            "orders.rpc", "credit.check", customerId);
    }
}
```

For instance, a WebFlux or async MVC controller can return the `CompletableFuture` or map it to an async HTTP response per your HTTP stack; **never** call `future.get()` directly inside the controller if your goal is freeing HTTP threads.

```java
// Orchestration illustration, not a complete controller:
CompletableFuture<?> future = asyncCreditClient.send("customer-7");
future.whenComplete((reply, error) -> {
    if (error != null) {
        // Timeout, connection failure, unroutable... classify carefully.
        recordRpcFailure(error);
    } else {
        recordRpcSuccess(reply);
    }
});
```

`recordRpcFailure`/`recordRpcSuccess` are application-defined methods. Callbacks may run on the framework's message/reply listener thread, so **never perform long blocking JDBC/HTTP calls inside `whenComplete`**; if needed, offload to a **bounded-queue** executor and handle executor rejection.

**Async does not mean unbounded:** an HTTP server may avoid thread starvation yet still pile up 50,000 pending futures/correlation entries without admission limits. Enforce semaphores/bulkheads, timeouts, outstanding request/byte caps, and `429`/`503` responses or an outbox.

### 8.3. Publish Confirms on `AsyncRabbitTemplate`

`AsyncRabbitTemplate`'s `RabbitMessageFuture`/`RabbitConverterFuture` lets you track the reply; when confirms are properly configured, you can also observe the corresponding confirm. **These are two distinct milestones.** A valid reply proves the request reached a responder and returned, whereas a broker confirm ACK does not prove any reply will arrive.

Avoid designing as if a confirm ACK finishes the RPC. You need a **valid reply** and a **contract-compliant business outcome**; when confirms are uncertain, rely on event IDs and idempotency to prevent duplicate side effects.

## 9. Error Replies: Return a Business Envelope Instead of Throwing by Default

If a responder encounters data errors such as `INVALID_CUSTOMER` or `CREDIT_DECLINED`, that is a **business outcome**, not necessarily a broker failure. Do not let listeners throw exceptions for every case and force the requester to wait until timeout: the application loses the ability to distinguish "validly declined" from "never received a reply."

### 9.1. Response Contracts Should Have Explicit Statuses

With our simple String example:

```text
Request:
  requestId=REQ-42
  customerId=customer-7
  deadlineEpochMs=...

Reply:
  requestId=REQ-42
  status=APPROVED | DECLINED | INVALID_INPUT | EXPIRED | TEMPORARY_FAILURE
  reasonCode=... (never expose sensitive data)
  processedAt=...
```

In production systems, use a versioned JSON/Avro/Protobuf schema such as `CreditDecisionReply(requestId, status, reasonCode, processedAt)` with `JacksonJsonMessageConverter` (per Spring version). **Configure the converter on both requester and responder**; never assume a Java record becomes JSON automatically under `SimpleMessageConverter`.

Example responder returning a String envelope on **classified errors**:

```java
@RabbitListener(queues = "credit.check.request")
public String handle(String body) {
    try {
        String businessResult = creditService.evaluate(body);
        return "OK|" + businessResult;
    } catch (InvalidCreditRequestException ex) {
        return "INVALID_INPUT|" + ex.code();
    } catch (KnownTemporaryDependencyException ex) {
        return "TEMPORARY_FAILURE|DEPENDENCY_UNAVAILABLE";
    }
}
```

`creditService` and the exceptions above are **hypothetical application-defined types**. In production, never catch every `RuntimeException` and return `OK`; unexpected programming/DB errors with uncertain state should be logged and handled under real retry/recovery policies.

### 9.2. Unhandled Exceptions Do Not Automatically Produce Error Replies

When `@RabbitListener` throws, the container may reject/requeue or route to a DLX depending on retry interceptors, `defaultRequeueRejected`, and queue type. The requester usually **receives no business reply**, so it times out. That does not mean "RPC failed = message deleted"; the consumer might even run the same request multiple times due to redelivery.

Spring AMQP offers options to forward listener exceptions back to the client in certain configurations, yet **you should never deserialize arbitrary remote Java exceptions from untrusted sources**. For service-to-service contracts, prefer **response envelopes with stable codes**, and handle unexpected failures via logs, tracing, DLQs, and reconciliation.

### 9.3. Sensible HTTP Mapping After RPC

| RPC signal | Illustrative HTTP | Explanation |
| --- | --- | --- |
| `APPROVED`/`DECLINED` | `200` with decision or business code | Definitive outcome |
| `INVALID_INPUT` | `400`/`422` | Input explicitly rejected |
| Reply within deadline reporting `TEMPORARY_FAILURE` | `503` or temporary-status response | Classified failure reply received |
| Mandatory return / unroutable request | `503` | Routing/config error; fail fast |
| Caller deadline expired, outcome unknown | `504 Gateway Timeout` or `202` with `requestId` per contract | **Never claim the transaction rolled back** |
| Admission capacity exhausted before publish | `429` or `503` | Do not block indefinitely |

This mapping is an API contract choice—Spring AMQP imposes no HTTP codes. For operations with side effects, return `requestId` so callers can query status after a timeout or retry using the **same idempotency key**.

## 10. Retrying After Timeouts Must Be Paired with Idempotency

This is the biggest hazard in request–reply with side effects:

```mermaid
sequenceDiagram
    participant A as Client A
    participant MQ as RabbitMQ
    participant S as Credit/Payment Service
    participant DB as Database
    A->>MQ: Request R42 / corr=C1
    MQ->>S: Deliver R42
    S->>DB: Commit side effect R42
    Note over A: Reply timeout C1
    A->>MQ: Retry requestId=R42 / corr=C2
    S->>MQ: Reply R42/C1 (late, may drop)
    MQ->>S: Redeliver/deliver R42
    S->>DB: Check idempotency key R42
    DB-->>S: Already processed -> reuse stored result
    S->>MQ: Reply R42/C2 with same result
    MQ-->>A: Reply C2
```

If every timeout creates a new request with a fresh ID, the responder cannot tell it is the same business operation. For payments, order placement, or credit adjustments, the result can be **executing side effects twice**.

### 10.1. Designing the Inbox / Idempotency Store

A simple database table:

```sql
CREATE TABLE rpc_request_results (
    request_id       VARCHAR(120) PRIMARY KEY,
    operation        VARCHAR(80)  NOT NULL,
    result_status    VARCHAR(40)  NOT NULL,
    result_payload   TEXT,
    completed_at     TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX rpc_request_results_created_idx
    ON rpc_request_results(created_at);
```

A DB transaction can execute:

1. Claim `requestId` via `INSERT ... ON CONFLICT DO NOTHING` or an equivalent unique-key/row-lock mechanism.
2. If a `COMPLETED` result already exists, **return the stored result** without repeating side effects.
3. If the request is new, perform business work and store the **final result** inside the **same transaction** as the DB side effect.
4. Commit, then send the reply; if the network drops the reply, a retry receives the stored result.
5. If the request sits in `PROCESSING` due to an active transaction or long workflow, enforce explicit wait/lease/timeout/recovery rules—never treat `PROCESSING` as success.

```text
BEGIN TRANSACTION
  INSERT rpc_request_results(request_id, operation, result_status)
  VALUES (:requestId, 'CREDIT_CHECK', 'PROCESSING')
  ON CONFLICT DO NOTHING

  If row inserted:
    Execute DB side effects
    UPDATE rpc_request_results
      SET result_status='COMPLETED', result_payload=:reply
    WHERE request_id=:requestId
  If row already exists:
    Read committed result / wait or report IN_PROGRESS
COMMIT

Send reply for current attempt using that attempt's reply-to/correlation.
```

**Crucial guarantee:** a DB unique constraint prevents duplicate claims, but you must design transaction isolation/locking properly when two retries **arrive concurrently**. For example, PostgreSQL `ON CONFLICT` across two transactions on the same key blocks one until the other commits or rolls back. Never use a non-atomic check-then-insert.

When the side effect calls an external HTTP/payment gateway, a local DB transaction **does not automatically ensure exactly-once execution with the external system**. Pass an **idempotency key** to the gateway, use an outbox/saga with reconciliation, or design compensating states.

### 10.2. Timeouts Do Not Permit Unbounded Retries

Retries can amplify load right when the responder is overloaded:

```text
100 incoming requests/s
  x 3 attempts without backoff
  = up to 300 requests/s pushed into the broker
```

A sensible policy:

- **Do not retry** business outcomes like `DECLINED`/`INVALID_INPUT`.
- For **unroutable** requests due to missing bindings, fail fast and alert instead of retrying 100 times.
- For transient errors, retry only when **enough deadline remains**, attempt budget permits, and downstream has headroom.
- Use **exponential backoff + jitter** when retrying outside tight HTTP windows; inside short-deadline requests, **not retrying** is often the better choice.
- Always keep the same `requestId` across attempts and return it to callers for status queries.

**Do not confuse listener retries with caller retries:** RabbitMQ itself may redeliver the same request due to an ACK failure, while the HTTP caller may resend the RPC after a timeout. Idempotency must handle **both sources of duplicates**.

## 11. Backpressure: Do Not Spawn Thousands of Concurrent Pending RPCs

Blocking request–reply risks exhausting HTTP request threads; async variants still risk piling up too many pending futures and Direct Reply-To channels. You must **cap concurrent pending RPCs**, typically with a bulkhead/semaphore at the requester.

### 11.1. A Simple Bulkhead for Synchronous Callers

```java
import java.util.concurrent.Semaphore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class BoundedCreditRpcClient {
    private final RabbitTemplate template;
    private final Semaphore inflight = new Semaphore(64);

    BoundedCreditRpcClient(
            @Qualifier("creditRpcTemplate") RabbitTemplate template) {
        this.template = template;
    }

    String check(String request) {
        if (!inflight.tryAcquire()) {
            throw new RpcOverloadedException(
                "Too many pending credit checks");
        }
        try {
            Object reply = template.convertSendAndReceive(
                "orders.rpc", "credit.check", request);
            if (reply == null) {
                throw new CreditReplyTimeoutException(
                    "No RPC reply within deadline");
            }
            return (String) reply;
        } finally {
            inflight.release();
        }
    }
}

class RpcOverloadedException extends RuntimeException {
    RpcOverloadedException(String message) {
        super(message);
    }
}
```

**How it works:** at most 64 calls can execute `convertSendAndReceive` simultaneously. Once slots are full, new requests are rejected **before publishing**, allowing clear reporting as `NOT_ATTEMPTED` and HTTP `429`/`503` per contract.

**Example limitation:** a semaphore is **per process**. Ten replicas with 64 slots each still allow 640 concurrent RPCs. If a cluster-wide cap is needed, split budgets across replicas or add distributed admission control. Also, an RPC timeout releases the caller's slot while **the responder may still be working**, so a bulkhead does not cancel in-flight broker work.

### 11.2. Sizing Capacity from SLOs

By Little's Law:

```text
Concurrent RPCs ≈ requests_per_second × average_rpc_latency_seconds

Example:
  200 RPC/s × 0.4 s ≈ 80 concurrent waiting RPCs on average
  200 RPC/s × 1.5 s ≈ 300 concurrent waiting RPCs on average
```

When latency rises, in-flight requests climb even with steady ingress. **Never raise permit limits indefinitely** just to mask degrading p99 latency; inspect queue wait, credit service CPU/DB, broker connection/channel limits, and upstream rates.

For large messages, add a **byte budget**, not just a count cap. With `AsyncRabbitTemplate`, release permits inside `whenComplete` (on both normal and exceptional completion) and monitor expired futures. Callbacks must not block.

### 11.3. How Circuit Breakers, Rate Limiters, Bulkheads, and Timeouts Differ

| Mechanism | Answers the question | Does not solve |
| --- | --- | --- |
| **Timeout/deadline** | How long to wait on one request at most? | Does not cancel side effects already started |
| **Bulkhead/semaphore** | How many pending RPCs at most? | Does not automatically cap cluster-wide totals |
| **Rate limiter** | How many RPC/s and burst size allowed? | Does not bound concurrency when latency spikes |
| **Circuit breaker** | When downstream fails repeatedly, fail fast? | Does not tell if an earlier request committed |
| **Retry budget** | How many retries and when? | Does not replace idempotency |
| **Idempotency + status store** | Will the same `requestId` trigger duplicate side effects? | Does not make network replies durable |

A healthy pipeline follows **admission → publish → bounded wait → response validation → retry/reconciliation**. Never place an unbounded in-JVM queue in front of the broker "to avoid losing requests"; for durable work intake, use an outbox/DB and a dedicated worker pattern.

## 12. Consumer Concurrency, Prefetch, and Head-of-Line Blocking

Responders can share a durable queue across multiple listener instances. `@RabbitListener` processes messages using container concurrency and prefetch; if each request runs an 800 ms JDBC query with only one consumer, the queue backs up fast.

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class CreditRpcListenerConfiguration {

    @Bean("creditRpcListenerFactory")
    SimpleRabbitListenerContainerFactory creditRpcListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(4);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

Attach the factory to the responder:

```java
@RabbitListener(
    id = "creditCheckResponder",
    queues = "credit.check.request",
    containerFactory = "creditRpcListenerFactory")
public String check(String requestText) {
    return creditDecisionService.check(requestText);
}
```

**Note:** the method above **replaces**—rather than coexists with—the `@RabbitListener(id="creditCheckResponder")` defined in section 4.3 within the same application; keeping both creates duplicate endpoint IDs or queue contention.

Size concurrency and prefetch against **total replica count** and database capacity:

```text
5 replicas × 4 consumers/replica × prefetch 4
≈ 80 deliveries potentially unacked across the deployment.
```

If the database pool only has 10 connections and each job holds one for 800 ms, raising listener concurrency to 40 saturates the database and **worsens RPC p99**. Excessive prefetch also lets one consumer hoard expired requests while another consumer sits idle (head-of-line blocking/unfairness).

**Never treat `prefetch` as a producer rate limit**: it caps unacked deliveries at consumers, not client request rates. You need requester admission control, broker queue length/TTL protection, and responder capacity planning together.

### 12.1. Reply Publishing Can Fail After Business Work Succeeds

A responder may commit its transaction before the Spring adapter publishes the reply. If the broker is blocked, the requester disconnected, or Direct Reply-To vanished, the reply never arrives. For critical operations, treat the **business result store** as the source of truth and the reply merely as a **transient notification**.

If a listener returns `CompletableFuture`/`Mono` for async processing, configure acknowledgement properly so the container does not ACK early. Never simply submit a task to an executor and return `void`: the broker may receive the consumer ACK before the business task actually finishes.

### 12.2. Never Use Replies to Confirm an Exactly-Once Distributed Transaction

Request and reply traverse the broker in **two separate directions**, often on separate channels and transactions. Receiving a reply only proves the responder sent a response per contract; it does not create an **atomic commit between the caller's DB and the responder's DB**.

For multi-step workflows needing compensation and state tracking, a **saga/process manager** or **async command + result event** is usually much cleaner than chaining nested RPC hops over a broker (A calls B, B calls C, C calls D) under a tight deadline.

## 13. System Observability: Measure Deadlines and Outcomes, Not Just Queue Depth

When RPCs time out, you must distinguish **request never reached queue**, **waiting for a consumer**, **slow consumer execution**, **late or lost reply**, and **caller deadline already expired**.

| Location | Metric to watch | Diagnoses |
| --- | --- | --- |
| Requester | `rpc_calls_total{outcome}` | Success, timeout, unroutable, refused, error |
| Requester | `rpc_reply_latency_seconds` | Actual reply wait p50/p95/p99 |
| Requester | `rpc_inflight`, `rpc_admission_rejected_total` | Slot utilization and overload rejections |
| Requester | `rpc_unroutable_total` | Whether exchange/binding/queue routes requests |
| Responder | `rpc_handler_duration_seconds` | Whether credit logic/DB is slow |
| Responder | `rpc_deadline_expired_total` | How many requests arrive past deadline |
| Responder | `rpc_deduplicated_total` | Retries/redeliveries blocked from duplicating side effects |
| Broker | `messages_ready`, `messages_unacknowledged`, `consumers` on request queue | Backlog growth or dead consumers |
| Broker | Publish/deliver/ACK/redelivery rates, resource alarms | Broker full/blocked/requeue looping |
| Reply path | Late replies, missing correlations, and Direct Reply-To drops (if exposed) | Replies failing to reach requester after responder finishes |

The `rpc_*` names above are **application-defined metrics you instrument yourself**, not automatically emitted by Spring AMQP. With Micrometer, certain `RabbitTemplate`/listener observations exist when enabled; verify exact exported Prometheus metric names in your version.

### 13.1. Example Correlated Metrics and Logs

```text
INFO  rpc.request.accepted
      requestId=REQ-42 correlationId=... target=credit.check
      remainingDeadlineMs=1450

INFO  rpc.responder.complete
      requestId=REQ-42 result=APPROVED durationMs=580

WARN  rpc.reply.timeout
      requestId=REQ-99 elapsedMs=1500
      outcome=UNKNOWN

INFO  rpc.responder.duplicate
      requestId=REQ-99 action=REUSE_STORED_RESULT
```

Put `requestId` and `traceId` in structured **logs/traces**, never as Prometheus labels (unbounded cardinality). Logs must also exclude full credit payloads, card numbers, passwords, or sensitive PII.

### 13.2. Direct Reply-To Has No Normal Queue to Inspect

Direct Reply-To uses the `amq.rabbitmq.reply-to` pseudo-queue, and the broker does not store replies in a classic queue. Therefore, **not seeing a reply queue in the Management UI is not a topology bug**. Depending on the RabbitMQ version, the Prometheus plugin may expose metrics for `rabbit_volatile_queue`/direct replies delivered or dropped; check exact metric names and `protocol`/`queue_type` labels in your broker version before building dashboards.

If requester `replyTimeout` spikes while `credit.check.request` ready/unacked counts remain low, inspect **handler duration**, DB pools, external HTTP calls, reply routing, Direct Reply-To connection churn, and late-reply logs. Simply adding consumers will not fix replies dropped by requester disconnects.

### 13.3. Tracing Across Both Message Directions

An RPC spans at least two message hops:

```text
HTTP SERVER span
  └── AMQP request PUBLISH span
         └── AMQP request CONSUME/PROCESS span
                └── AMQP reply PUBLISH span
                       └── AMQP reply RECEIVE/completion span
```

With properly configured Spring AMQP/Micrometer Observation and trace propagation, spans link cleanly across message headers. Still, **AMQP correlation ID is not a trace ID**; use standard context propagation rather than overloading a single UUID for everything.

For application outcomes, record `SUCCESS`, `TIMED_OUT`, `UNROUTABLE`, and `UNKNOWN` consistently. An HTTP `504` may coincide with a late responder `COMPLETED` log; dashboards should allow correlating both events via `requestId`.

## 14. Testing Deadline-Bounded Request–Reply

To verify real networking, `replyTo`, exchanges, bindings, and correlation, use a **real RabbitMQ in tests** (such as Testcontainers) with JUnit 5/Spring Boot. `TestRabbitTemplate` can call listeners synchronously to test business logic, yet **does not prove** real timeouts, Direct Reply-To, broker routing, publisher confirms, or reply loss.

### 14.1. Mandatory Test Matrix

| Case | Setup | Expected outcome |
| --- | --- | --- |
| **T1. Success** | Request reaches right queue, handler returns in 100 ms | Caller receives matching reply and event ID |
| **T2. Unroutable request** | Routing key has no binding, mandatory returns enabled | Fails fast with routing error; not confused with reply timeout |
| **T3. Slow handler** | Handler takes 2 s, caller `replyTimeout` 300 ms | Caller times out; handler may still finish afterward |
| **T4. Lost Direct Reply-To** | Disconnect requester before reply | No durable reply; caller treats outcome as `UNKNOWN` |
| **T5. Out-of-order replies** | Request A takes 600 ms, B takes 50 ms | Both A and B get their own correlated replies |
| **T6. Concurrent requests** | 50–100 concurrent calls | No cross-talk between replies; in-flight stays capped |
| **T7. Retry with same `requestId`** | Timeout, client resends RPC with new correlation | Side effect happens only once |
| **T8. Redelivery** | Responder commits DB then loses ACK | Duplicate delivery does not duplicate side effects |
| **T9. Deadline expired in queue** | Consumer paused, request TTL/deadline elapses | Responder does not execute side effects for expired requests |
| **T10. Responder exceptions** | Validation vs. transient errors separated | Validation yields clear error reply; transient follows retry/DLQ without hot loops |
| **T11. Blocked broker** | Memory/disk alarm in isolated lab | Admission/retry budget protects threads and pending queues |
| **T12. Requester restart** | Crash requester while waiting, responder replies later | Reply may be lost; result remains queryable via `requestId` |

### 14.2. Happy-Path Test with a Broker

Assuming the project includes `CreditRpcTopology`, `CreditRpcResponder`, and a `CreditDecisionService` test fixture returning `"APPROVED"`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class CreditRpcIntegrationTest {
    @Autowired
    @Qualifier("creditRpcTemplate")
    RabbitTemplate template;

    @Test
    void receivesReplyWithinDeadline() {
        Object result = template.convertSendAndReceive(
            "orders.rpc",
            "credit.check",
            "REQ-42:customer-7:1000000");

        assertThat(result).isEqualTo("APPROVED");
    }
}
```

This example **depends on fixtures**: a broker must be running, exchange/queue/binding declared, and the test `CreditDecisionService` returning the expected value. To isolate tests from dev environments, use Testcontainers RabbitMQ with dynamic connection properties. Never run tests against production queues or credentials.

### 14.3. Deterministic Timeout Tests

A timeout test should use **controlled timing** rather than relying on random network slowness. You can declare a dedicated queue `rpc.tests.slow` and a test listener sleeping 400 ms against a 100 ms caller deadline:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class SlowRpcTestResponder {
    @RabbitListener(queues = "rpc.tests.slow")
    public String respond(String request) throws InterruptedException {
        Thread.sleep(400); // FOR TEST USE ONLY
        return "LATE:" + request;
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class SlowCreditRpcIntegrationTest {
    @Autowired ConnectionFactory connectionFactory;

    @Test
    void returnsNullWhenReplyTimeout() {
        RabbitTemplate testTemplate =
            new RabbitTemplate(connectionFactory);
        testTemplate.setReplyTimeout(100L);

        Object reply = testTemplate.convertSendAndReceive(
            "", "rpc.tests.slow", "REQ-SLOW");
        assertThat(reply).isNull();
    }
}
```

This timeout test requires a Spring context with `SlowRpcTestResponder`, queue `rpc.tests.slow` declared by `RabbitAdmin` or test setup, and a ready RabbitMQ test broker. If the queue or listener is missing, the test will still time out—yet **it would not prove the late-reply scenario**; verify the listener actually received the request and simply delayed before replying.

For an even more deterministic delay test, block inside the responder on a `CountDownLatch`, wait for the caller to time out, and then release the latch. Verify afterward that **the late reply cannot complete the expired caller call**, while business state may still exist.

### 14.4. Duplicate Tests Must Assert Side Effects, Not Just Replies

In payment/order tests:

```text
Send requestId=REQ-99, correlation=C1.
Let caller time out before responder sends reply.
Resend requestId=REQ-99, correlation=C2.

Assert:
  - DB records only one side effect for REQ-99;
  - C2's result matches the original result;
  - no duplicate debit/order;
  - do not assume C1's reply was received;
  - retries stay within total deadline/budget.
```

**Do not count `@RabbitListener` invocations as a measure of exactly-once execution.** The listener may run twice while side effects still happen once thanks to idempotency. Assert on **persisted business state**.

### 14.5. Test Isolation and Cleanup

- Give each integration test its own queue/exchange names or dedicated vhost; never let test consumers steal messages from real apps.
- If using fixed reply queues, each test process needs its own reply queue, cleaned up when the test ends.
- Verify broker readiness before publishing; flaky tests often stem from RabbitMQ still booting or `RabbitAdmin` not having declared topology yet.
- Always bound client and test threads with deadlines. Use Awaitility or latches for bounded waits instead of arbitrary `Thread.sleep` outside controlled delay fixtures.
- After a timeout test, never assume the broker/consumer stopped processing; clean up leftover requests or rely on idempotency fixtures.
- With `AsyncRabbitTemplate`, assert the future completes **exceptionally** on timeout rather than expecting `null` like the synchronous template.

## 15. Runbook: An RPC Request Receives No Reply

When production sees rising `TIMED_OUT` requests, do not immediately raise `replyTimeout`. First determine **which milestone failed to happen**.

| Symptom | What to inspect | Remediation |
| --- | --- | --- |
| Request throws `AmqpMessageReturnedException` | Exchange, binding, routing key, vhost, request queue | Fix topology or route; never hot-retry |
| Request queue `messages_ready` grows, `consumers=0` | Is `@RabbitListener` running? Credentials/permissions? | Restore consumers and enforce requester admission control |
| `ready` grows, `consumers>0`, low ACK/s | Handler CPU, DB pool, downstream timeouts, concurrency | Locate bottleneck, scale capacity from measurements |
| `unacked` grows, reply timeouts rise | Listener received message but processing/ACK/reply is stuck | Inspect thread dumps, transactions, reply publishing |
| Responder logs `COMPLETED` yet caller timed out | Reply path, Direct Reply-To, connection churn, deadline budget | Query by `requestId`; do not immediately repeat side effects |
| Caller gets wrong request's reply | Reused correlation ID or shared custom reply queue | Restore unique correlation IDs, isolate reply queues |
| Retries create duplicate side effects | Changing `requestId`, missing unique key/idempotency | Add transactional result store and deduplication |
| RPC p99 climbs under load | Exhausted bulkhead, many pending futures, broker flow control | Lower admission rate, measure queue wait, scale safely |
| Direct Reply-To pseudo-queue missing in UI | Expected behavior by design | Never create queue manually; check reply metrics |
| Fixed reply queue fills with late replies | Caller timed out, reply listener rejects, no DLX | Add TTL/DLQ, monitor correlation, clean queues carefully |
| Expired requests still execute | Only `replyTimeout` set, missing application deadline | Enforce deadline checks in responder before side effects |

### Practical Investigation Order

1. **Requester:** count `success`/`timeout`/`unroutable`, inspect p95/p99, and check in-flight RPC count.
2. **RabbitMQ:** check exchanges/bindings, `credit.check.request` ready/unacked/consumer counts, redeliveries, and resource alarms.
3. **Responder:** check DB/HTTP wait times, message expiry headers, transaction completion, and retries/DLQ.
4. **Reply:** inspect `replyTo`, correlation, Direct Reply-To connection stability, and replyErrorHandler/late-reply logs.
5. **Business:** look up outcome by `requestId`; **never** infer side-effect failure solely from an HTTP `504`.
6. **Controlled mitigation:** shed load or scale the actual bottleneck; never raise every timeout at once to mask an outage.

## 16. Common Anti-Patterns

| Anti-pattern | Risk | Alternative |
| --- | --- | --- |
| `RabbitTemplate.convertSendAndReceive` without tuned timeout | Pins HTTP threads too long, cascading request queuing | End-to-end deadline with `replyTimeout` smaller than HTTP budget |
| Retrying RPC three times with full timeout each | Breaches total SLA and multiplies load when slow | Remaining-budget retries, backoff, or no retry |
| Retrying with a new `requestId` | Side effects executed twice | Keep stable idempotency key across attempts |
| Treating `null` as "broker definitely didn't get it" | Retries cause duplicates | Treat as `UNKNOWN` and use status lookup |
| Adding `@RabbitListener` on `amq.rabbitmq.reply-to` | Breaks Direct Reply-To handling | Let `RabbitTemplate` manage its reply container |
| One **shared** fixed reply queue across requesters | Replies stolen by competing consumers | Dedicated reply queue per requester or strict reply routing |
| Same `correlationId` for every request | Replies matched to wrong callers | Let template manage correlation or generate unique IDs |
| Treating publisher confirm as business reply | Reports success prematurely | Wait for valid reply / query business status store |
| Setting request TTL expecting it to cancel active consumer work | Side effects still run after caller gives up | Enforce application deadline check before side effects |
| Listener throws exceptions for every business outcome | Client only sees timeouts, loses error classification | Return response envelope with explicit status/error code |
| Returning `void` right after `executor.submit` | Request ACKed while business work still runs | Use proper async return semantics or run synchronously |
| Increasing `concurrency` when DB pool is saturated | Slows service further, increases timeouts | Measure downstream bottleneck and cap concurrency |
| `AsyncRabbitTemplate` with unbounded pending futures | Memory/correlation map explosion | Bounded in-flight caps, timeouts, circuit breakers |
| Using Direct Reply-To for replies that must be durable | Replies lost on disconnect | Fixed reply queue/status store or async job pattern |
| Chaining multi-hop RPCs inside a 2-second deadline | Compounding timeouts, cascading failures | Use async workflows / process managers |

## 17. Deadline-Bounded Request–Reply Implementation Checklist

| Topic | Requirement to verify |
| --- | --- |
| **SLA** | End-to-end budget defined, with `replyTimeout` < HTTP deadline? |
| **Topology** | Request exchange/queue/binding correct, managed by `RabbitAdmin` or external IaC? |
| **Response transport** | Deliberate choice between Direct Reply-To and fixed reply queue? |
| **Correlation** | Template correlates replies properly; no shared correlation ID across attempts? |
| **Business identity** | `requestId` preserved across both caller retries and broker redeliveries? |
| **Idempotency** | Responder prevents duplicate side effects via DB unique key/transaction? |
| **Message lifetime** | Queue wait TTL appropriate; responder enforces application deadline? |
| **Error contract** | Response envelope distinguishes `APPROVED`, `DECLINED`, `INVALID`, `EXPIRED`, `TEMPORARY_FAILURE`? |
| **Publishing** | Publisher returns/confirms enabled where needed; confirms never mistaken for replies? |
| **Timeout handling** | `RabbitTemplate` `null` vs. `AsyncRabbitTemplate` exceptional timeout handled properly? |
| **Admission** | Rate limiter/bulkhead caps total concurrent RPCs? |
| **Consumer** | Concurrency/prefetch/DB pool balanced, bounded retries, DLQ for poison messages? |
| **Security** | TLS/vhost/permissions enforced, no sensitive data logged, no arbitrary exception deserialization? |
| **Observability** | Metrics for RPC outcomes, p99 reply latency, queue ready/unacked, handler duration, duplicates? |
| **Recovery** | Status lookup/reconciliation exists when calls time out after side effects commit? |
| **Testing** | Tested success, timeout, late reply, unroutable, redelivery, concurrency, and restarts? |

## 18. Review Questions

1. Why can RabbitMQ RPC use an asynchronous messaging protocol while `RabbitTemplate.convertSendAndReceive(...)` remains a blocking call?
2. How do `replyTo`, `correlationId`, `requestId`, and `CorrelationData.id` differ in purpose and lifecycle?
3. What unit does `RabbitTemplate.setReplyTimeout(1500)` take, and what does a timeout return by default?
4. Why does a publisher confirm ACK not prove a business outcome was received?
5. Does Direct Reply-To create a durable queue named `amq.rabbitmq.reply-to`? Under what conditions can replies be lost?
6. When should you use a fixed reply queue, and why must multiple independent requesters never share one?
7. Does setting a 1,500 ms per-message TTL stop a listener that already received the message and runs for 5 seconds?
8. If an HTTP client receives `504` yet the responder committed the transaction, how can the client discover the real outcome?
9. Why is retrying with the same `requestId` and a new correlation ID a normal, expected design?
10. At 200 RPC/s with 0.5 s average latency, roughly how many calls are waiting on average? What happens when p99 rises?
11. How do `RabbitTemplate` and `AsyncRabbitTemplate` differ when waiting for a reply times out?
12. How can you test a late reply deterministically without relying on random CI slowness?
13. Why must the cached result for `requestId` be committed in the same transaction as the DB side effect?
14. What signs indicate you should switch from RPC to `202 Accepted` + job ID and status polling?

## 19. Official References

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `convertSendAndReceive`, `replyTimeout`, direct reply-to, correlation, fixed reply queues, `AsyncRabbitTemplate`, and late replies.
- [Spring AMQP — Reply Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): `@RabbitListener` return replies, `@SendTo`, and reply post-processors.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): `CompletableFuture`/`Mono` and proper acknowledgement.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): listener container mechanics and queue routing.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms.html): request publish ACK/NACK and mandatory returns.
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to): zero-buffer, at-most-once properties of the pseudo-queue and options when durable replies are needed.
- [RabbitMQ — RPC Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java): `replyTo`, `correlationId`, callback queues, and duplicate handling.
- [RabbitMQ — Message TTL](https://www.rabbitmq.com/docs/ttl): per-message TTL in queues and queue-type caveats.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): confirms, consumer ACKs, redeliveries, and connection failures.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): handling unrecoverable requests/responses per queue policy.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): version-specific Spring Boot configuration, RabbitMQ connection factory, and `RabbitTemplate`.

**Takeaway:** Request–reply over Spring AMQP fits **short responses with explicit deadlines**. `RabbitTemplate`/`AsyncRabbitTemplate` manage `replyTo` and correlation automatically, while `@RabbitListener` returns responses to the requested address. **A timeout is not a cancellation and does not prove the transaction failed.** Therefore, enforce **propagated deadlines across hops, `requestId`-based idempotency, bounded in-flight calls, budgeted retries, explicit error envelopes, and status lookup**. When work is long-running or results must survive restarts, choose **async commands + job IDs** instead of holding RPC calls open.

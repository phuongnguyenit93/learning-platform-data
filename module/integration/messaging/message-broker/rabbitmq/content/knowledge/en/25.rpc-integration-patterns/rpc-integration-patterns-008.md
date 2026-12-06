# Scatter-gather and tracking replies for the same request

> **Chapter:** RPC and integration patterns  
> **Scope:** RabbitMQ with AMQP 0-9-1, Java/Spring Boot, Spring AMQP; sending one request to multiple services and aggregating multiple asynchronous replies.

## 1. The problem and learning objectives

A quoting system needs to return an aggregated result for an order. To calculate a quote, three independent services participate:

- **Shipping:** calculates shipping cost.
- **Tax:** calculates taxes.
- **Risk:** assesses transaction risk.

If these services are called sequentially, latency can approach the sum of their processing times. The **scatter-gather** pattern sends a single request to multiple processors in parallel (**scatter**) and collects the replies belonging to **the same request** to produce one combined result (**gather**).

For example: request `req-7` is sent to all three services. Shipping replies in 80 ms, Risk in 130 ms, and Tax in 500 ms. The aggregator must recognize that all three replies belong to `req-7`, wait for the required services or until a deadline expires, and emit **one aggregated result** to the caller.

After this lesson, you can:

1. Distinguish **scatter-gather** from one-request–one-reply RPC and standard publish/subscribe.
2. Design exchanges, queues, `replyTo`, `correlationId`, `responderId`, and completion policies for a reply group.
3. Implement an aggregator with `RabbitTemplate`, `@RabbitListener`, `ConcurrentHashMap`, `CompletableFuture`, and deadlines.
4. Handle missing, duplicate, late, or miscorrelated replies, plus races between timeouts and the final reply.
5. Evaluate the impact of retries, acknowledgements, publisher confirms, multi-replica scaling, and restart recovery.

## 2. How it works and its components

```mermaid
flowchart LR
    A["API / Quote orchestrator"] -->|"1 request, correlationId=req-7"| X{{"fanout: quote.requests"}}
    X --> Q1[("shipping.requests")]
    X --> Q2[("tax.requests")]
    X --> Q3[("risk.requests")]
    Q1 --> S["Shipping worker"]
    Q2 --> T["Tax worker"]
    Q3 --> R["Risk worker"]
    S -->|"replyTo + correlationId"| QR[("quote.replies.demo")]
    T -->|"replyTo + correlationId"| QR
    R -->|"replyTo + correlationId"| QR
    QR --> G["Reply collector / Aggregator"]
    G -->|"criteria met or deadline"| A
```

There are two data paths:

**Request path:** The publisher sends one message to a fanout exchange. RabbitMQ delivers one **copy** to each bound queue. Each service reads from its own queue; if three replicas consume Shipping's queue, normally only **one replica** processes each delivery rather than all three sending replies.

**Reply path:** Each service publishes an AMQP reply message to the request's `replyTo` address. The aggregator reads the reply queue, looks up `correlationId` to find the group to update, and uses `responderId` to track which service responded.

An illustrative timeline:

```mermaid
sequenceDiagram
    participant C as Client / Aggregator
    participant X as RabbitMQ
    participant S as Shipping
    participant T as Tax
    participant R as Risk
    C->>X: publish request (corr=req-7, replyTo=quote.replies.demo)
    par Three separate queues
        X->>S: request req-7
        X->>T: request req-7
        X->>R: request req-7
    end
    S-->>X: reply (corr=req-7, responder=shipping)
    X-->>C: shipping result
    R-->>X: reply (corr=req-7, responder=risk)
    X-->>C: risk result
    T-->>X: reply (corr=req-7, responder=tax)
    X-->>C: tax result
    Note over C: All three unique responders received → complete
```

**Core point:** The broker only routes messages via exchanges, bindings, and routing rules. RabbitMQ **does not know** which request expects three replies, does not count required services, and does not merge results. The aggregator or an integration framework manages that state.

## 3. How does scatter-gather differ from similar patterns?

| Pattern | Who receives the request? | What does the caller wait for? | How it is tracked |
| --- | --- | --- | --- |
| Standard RPC | One service handles one request | Usually one reply | One correlation ID → one reply |
| Competing consumers | Multiple replicas read **one queue** | One worker in the group handles each delivery | Does not produce N replies just because N replicas exist |
| Publish/subscribe | Multiple subscribers receive copies | Usually waits for no reply | Event ID supports independent processing |
| **Scatter-gather** | Multiple services/queues must participate | N replies, required set, quorum, or deadline | One correlation ID → a **reply group** |

In Spring AMQP, `RabbitTemplate.sendAndReceive(...)`, `convertSendAndReceive(...)`, and `AsyncRabbitTemplate` handle standard **one-request–one-correlated-reply** RPC. They do not automatically aggregate three replies into a list. If you send one request to multiple workers and wait via a single `convertSendAndReceive` call, the first reply completes the call; later replies do not form an aggregate.

Similarly, `amq.rabbitmq.reply-to` (Direct Reply-To) is optimized for fast single-reply RPCs and has different delivery properties than regular queues. For multiple replies with explicit timeouts and late-arrival policies, this example uses a **named reply queue** and a dedicated collector listener.

If using Spring Integration, you can combine `scatter-gather`, `Aggregator`, `CorrelationStrategy`, `ReleaseStrategy`, and `MessageGroupStore`. Whether using that framework or writing it yourself, you must clearly define the expected responder set/count and policies for missing or late replies.

## 4. Request/reply contract: more than just correlation ID

Simple contract structure for the experiment:

| Field | Location | Example | Meaning |
| --- | --- | --- | --- |
| `correlationId` | AMQP message property | `req-7` | Shared ID to **group replies belonging to one request** |
| `replyTo` | AMQP message property on request | `quote.replies.demo` | Queue where workers send results |
| `messageId` | AMQP message property | `req-7` / `reply-123` | Individual message ID for logging and layer-appropriate dedup |
| `responderId` | Header on reply | `shipping` | Identifies participating service; each service counts once |
| `deadlineEpochMs` | Header on request | `...` | Request expiration timestamp; workers may skip overdue work |
| Body | Payload | `order-42` / `shipping=45000` | Business data, requiring a consistent schema |

Two easily confused IDs:

- `correlationId` is the group key. **All three replies** for one request must keep **this exact same** value.
- `messageId` can differ per reply. It does not substitute for `responderId` and cannot count distinct services that replied.

In production systems, use a versioned body—such as JSON containing `requestId`, `responderId`, `status`, `amount`, `currency`, `errorCode`, and `completedAt`. Avoid delimiter-joined strings if data might contain the delimiter; the examples below use short strings to focus on AMQP mechanics.

**Security:** `replyTo` and headers supplied by senders/workers are not inherently authenticated. Accept only `responderId` values from the expected set, restrict write permissions on the reply queue, and verify origins across trust boundaries; if a worker receives requests from untrusted callers, restrict valid `replyTo` addresses to avoid data exfiltration.

## 5. Designing when a reply group completes

This is a **business decision**, not a built-in RabbitMQ feature:

| Policy | Release condition | When to use |
| --- | --- | --- |
| All | All **required responders** arrived | Quote is valid only when all three components are computed |
| Quorum | At least K **unique responders** received | Aggregate decision tolerates missing some sources |
| Mandatory + optional | All mandatory arrived; optional accepted before deadline | Risk is required; extra suggestions are optional |
| First successful | One valid successful reply suffices | Multiple interchangeable providers offering one capability |
| Deadline/partial | Deadline reached; return partial results + missing list | UX prioritizes bounded latency |
| Deadline/error | Deadline reached without required responders → fail | Missing results would corrupt the business decision |

**Do not check `replies.size() == 3` without deduplicating by `responderId`.** If Shipping sends the same reply three times due to redelivery, that is still **one responder**.

Every request needs a bounded deadline, e.g., 2.5 seconds; never retain entries in `ConcurrentHashMap` forever. Expiration must free state and prevent emitting two results if timeout races with the final reply.

## 6. Project setup and RabbitMQ topology

The example below runs inside **one Spring Boot application** for local testing; in real deployments, Shipping/Tax/Risk listeners can live in separate services. Requires Java 17+ and Spring AMQP (AMQP 0-9-1). With Spring Boot 3.x, use `org.springframework.boot:spring-boot-starter-amqp`; with Spring Boot 4.x, select the version-appropriate RabbitMQ starter (Boot 4.2+ uses `spring-boot-starter-rabbitmq`).

Start a practice broker:

```bash
docker run -d --name rabbit-scatter-demo \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

AMQP port is `5672` and Management UI is `http://localhost:15672`; `guest/guest` is for local use only. Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Declare one fanout exchange, three request queues, and one reply collector queue. Class `QuoteTopology.java`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QuoteTopology {
    public static final String REQUEST_EXCHANGE = "quote.requests";
    public static final String SHIPPING = "quote.req.shipping";
    public static final String TAX = "quote.req.tax";
    public static final String RISK = "quote.req.risk";
    public static final String REPLY_QUEUE = "quote.replies.demo";

    @Bean
    FanoutExchange quoteRequests() {
        return new FanoutExchange(REQUEST_EXCHANGE, true, false);
    }

    @Bean
    Queue shippingQueue() {
        return QueueBuilder.durable(SHIPPING).build();
    }

    @Bean
    Queue taxQueue() {
        return QueueBuilder.durable(TAX).build();
    }

    @Bean
    Queue riskQueue() {
        return QueueBuilder.durable(RISK).build();
    }

    @Bean
    Queue quoteReplyQueue() {
        return QueueBuilder.durable(REPLY_QUEUE).build();
    }

    @Bean
    Binding shippingBinding(
            @Qualifier("shippingQueue") Queue queue,
            FanoutExchange quoteRequests) {
        return BindingBuilder.bind(queue).to(quoteRequests);
    }

    @Bean
    Binding taxBinding(
            @Qualifier("taxQueue") Queue queue,
            FanoutExchange quoteRequests) {
        return BindingBuilder.bind(queue).to(quoteRequests);
    }

    @Bean
    Binding riskBinding(
            @Qualifier("riskQueue") Queue queue,
            FanoutExchange quoteRequests) {
        return BindingBuilder.bind(queue).to(quoteRequests);
    }
}
```

A fanout exchange ignores routing keys. One publish to `quote.requests` is copied to **every bound queue**, which does not guarantee each service finished processing. `quote.replies.demo` receives replies via the **default exchange** (`""`) with routing key equal to the queue name.

**Demo topology limitation:** `quote.replies.demo` is consumed by **a single aggregator instance** holding state in RAM. Running two aggregator instances on this same queue lets RabbitMQ send a reply to an instance without that correlation ID, which will drop it as "unknown." Section 11 presents safer multi-instance designs.

## 7. Workers sending replies while preserving correlation ID

Three responders receive requests on separate queues and reply to `replyTo`. Every reply must copy `correlationId` and provide `responderId`.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class QuoteResponders {
    private final RabbitTemplate rabbitTemplate;

    public QuoteResponders(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @RabbitListener(queues = QuoteTopology.SHIPPING)
    public void shipping(Message request) {
        reply(request, "shipping", "shipping=45000");
    }

    @RabbitListener(queues = QuoteTopology.TAX)
    public void tax(Message request) {
        reply(request, "tax", "tax=12000");
    }

    @RabbitListener(queues = QuoteTopology.RISK)
    public void risk(Message request) {
        reply(request, "risk", "risk=APPROVED");
    }

    private void reply(Message request, String responderId, String payload) {
        var props = request.getMessageProperties();
        String replyTo = props.getReplyTo();
        String correlationId = props.getCorrelationId();

        if (replyTo == null || correlationId == null) {
            throw new AmqpRejectAndDontRequeueException(
                    "Request lacks replyTo or correlationId");
        }

        // In real systems: verify replyTo belongs to allowed targets.
        rabbitTemplate.convertAndSend("", replyTo, payload, response -> {
            var p = response.getMessageProperties();
            p.setCorrelationId(correlationId);
            p.setHeader("responderId", responderId);
            return response;
        });
    }
}
```

These are **simulated** payloads; real services have separate logic, permissions, and runtimes. `@RabbitListener` in `AUTO` mode ACKs the request when the method finishes normally. Normal return of `convertAndSend` for the reply **does not prove the broker confirmed the reply**, because publisher confirms can arrive later. For high-value replies, await publisher confirms or use an outbox before treating the responder's job as done.

**Why don't workers use `@RabbitListener`'s `return "..."`?** Spring AMQP supports automatic replies via return values, which fits single-reply RPC. Here, explicitly sending with `RabbitTemplate` highlights `replyTo`, `correlationId`, and `responderId`, avoiding the misconception that Spring merges three replies automatically.

## 8. Aggregator managing multiple concurrent requests

### 8.1. State structure

An aggregator must not use a global counter like `int repliesReceived` across all requests. It needs a **dedicated state bucket** per correlation ID:

```text
pending:
  req-7:
    expected = [shipping, tax, risk]
    replies = {shipping: "...", risk: "..."}
    deadline = T + 2500 ms
    future = not yet completed

  req-8:
    expected = [shipping, tax, risk]
    replies = {tax: "..."}
    deadline = T + 2500 ms
    future = not yet completed
```

Rules for handling a reply:

1. Read `correlationId` from AMQP properties; if missing, record a metric and handle per malformed-reply policy.
2. Read `responderId`; accept only if it belongs to the expected set for **that request**.
3. Look up the pending bucket by `correlationId`; if already closed or absent, log late/unknown and ignore.
4. If this responder already replied, ignore the duplicate; do not increment the count.
5. If release criteria are met, close the bucket exactly once and complete the future.
6. If the deadline expires first, emit a partial or error result per contract and clean up state.

### 8.2. Deadline scheduler

In `QuoteGathererConfig.java`:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QuoteGathererConfig {
    @Bean(destroyMethod = "shutdown")
    ScheduledExecutorService quoteGatherScheduler() {
        return Executors.newScheduledThreadPool(2);
    }
}
```

The scheduler cleans up expired state. `CompletableFuture.orTimeout(...)` fails the future on timeout, but **does not remove the entry from the map**; explicit lifecycle cleanup is required.

### 8.3. Gather service using a correlation-ID map

`QuoteGatherer.java` — minimal runnable Spring Boot example with an **all-or-partial-after-timeout** policy:

```java
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuoteGatherer {
    private static final Set<String> EXPECTED =
            Set.of("shipping", "tax", "risk");
    private static final long WAIT_MS = 2_500L;

    public record GatherResult(
            String correlationId,
            Map<String, String> replies,
            Set<String> missing,
            boolean timedOut) {}

    private static final class Pending {
        final Map<String, String> responses = new HashMap<>();
        final CompletableFuture<GatherResult> future =
                new CompletableFuture<>();
        ScheduledFuture<?> timeoutTask;
        boolean closed;
    }

    private final RabbitTemplate rabbitTemplate;
    private final ScheduledExecutorService scheduler;
    private final ConcurrentMap<String, Pending> pending =
            new ConcurrentHashMap<>();

    public QuoteGatherer(
            RabbitTemplate rabbitTemplate,
            ScheduledExecutorService scheduler) {
        this.rabbitTemplate = rabbitTemplate;
        this.scheduler = scheduler;
    }

    public CompletableFuture<GatherResult> requestQuote(String orderId) {
        String id = UUID.randomUUID().toString();
        long deadline = System.currentTimeMillis() + WAIT_MS;
        Pending bucket = new Pending();

        // Register state BEFORE publishing to avoid missing fast replies.
        pending.put(id, bucket);
        try {
            bucket.timeoutTask = scheduler.schedule(
                    () -> expire(id, bucket), WAIT_MS, TimeUnit.MILLISECONDS);
            rabbitTemplate.convertAndSend(
                    QuoteTopology.REQUEST_EXCHANGE,
                    "",                  // fanout ignores routing key
                    orderId,             // String payload for demo
                    message -> {
                        var props = message.getMessageProperties();
                        props.setCorrelationId(id);
                        props.setReplyTo(QuoteTopology.REPLY_QUEUE);
                        props.setMessageId(id);
                        props.setHeader("deadlineEpochMs", deadline);
                        return message;
                    });
        } catch (RuntimeException ex) {
            failRequest(id, bucket, ex);
        }

        return bucket.future;
    }

    // Invoked by the reply queue listener.
    public void acceptReply(Message reply) {
        String id = reply.getMessageProperties().getCorrelationId();
        Object header = reply.getMessageProperties()
                .getHeaders().get("responderId");

        if (id == null || !(header instanceof String responder)
                || !EXPECTED.contains(responder)) {
            // Malformed / unauthorized reply: record metric and ACK or quarantine.
            return;
        }

        Pending bucket = pending.get(id);
        if (bucket == null) {
            // Late reply, unknown correlation, or expired request.
            return;
        }

        String payload = new String(reply.getBody(), StandardCharsets.UTF_8);
        GatherResult completed = null;

        synchronized (bucket) {
            if (bucket.closed) {
                return;
            }
            if (bucket.responses.putIfAbsent(responder, payload) != null) {
                return; // Same responder already counted.
            }

            if (bucket.responses.size() == EXPECTED.size()) {
                bucket.closed = true;
                pending.remove(id, bucket);
                bucket.timeoutTask.cancel(false);
                completed = snapshot(id, bucket, false);
            }
        }

        if (completed != null) {
            bucket.future.complete(completed);
        }
    }

    private void expire(String id, Pending bucket) {
        GatherResult partial;
        synchronized (bucket) {
            if (bucket.closed) {
                return;
            }
            bucket.closed = true;
            pending.remove(id, bucket);
            partial = snapshot(id, bucket, true);
        }
        bucket.future.complete(partial);
    }

    private void failRequest(
            String id, Pending bucket, RuntimeException cause) {
        synchronized (bucket) {
            if (bucket.closed) {
                return;
            }
            bucket.closed = true;
            pending.remove(id, bucket);
            if (bucket.timeoutTask != null) {
                bucket.timeoutTask.cancel(false);
            }
        }
        bucket.future.completeExceptionally(cause);
    }

    private GatherResult snapshot(
            String id, Pending bucket, boolean timedOut) {
        Set<String> missing = new HashSet<>(EXPECTED);
        missing.removeAll(bucket.responses.keySet());
        return new GatherResult(
                id, Map.copyOf(bucket.responses),
                Set.copyOf(missing), timedOut);
    }
}
```

**Why use both `ConcurrentHashMap` and `synchronized (bucket)`?** The outer map handles concurrent registration and lookup across requests, while the per-request lock ensures the final reply and the timeout timer **cannot both close the same bucket**. Without this atomic check, two threads could both observe the completion condition and emit two results. `Map.copyOf` produces an immutable snapshot so no later callback can mutate data already returned to the caller.

This example uses a relative deadline computed at the aggregator. The `deadlineEpochMs` header is advisory for workers; **queue TTL does not replace application deadlines**, because TTL mainly governs messages waiting inside the broker and does not stop a worker already processing a request. In production, account for clock skew across services, network latency, and the ingress API's time budget.

**Demo limitations:** state resides only in RAM; restarting the application loses in-flight requests. The code does not cap maximum pending entries, persist correlation state durably, await asynchronous publisher confirms/returns, or implement DLQs/metrics. Those capabilities are analyzed in subsequent sections.

### 8.4. Reply collector listener

`QuoteReplyListener.java`:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuoteReplyListener {
    private final QuoteGatherer gatherer;

    public QuoteReplyListener(QuoteGatherer gatherer) {
        this.gatherer = gatherer;
    }

    @RabbitListener(queues = QuoteTopology.REPLY_QUEUE)
    public void onReply(Message message) {
        gatherer.acceptReply(message);
    }
}
```

This listener receives **all replies** for all requests in the demo instance. When `acceptReply` returns normally, the container in `AcknowledgeMode.AUTO` ACKs the delivery. Ignoring unknown, expired, or duplicate replies is deliberate for the **demo**; production needs metrics, optional audit storage, or quarantine for malformed replies. Never throw and infinitely requeue expired replies.

### 8.5. Triggering via a runner

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ScatterGatherDemo {
    @Bean
    ApplicationRunner demoScatterGather(QuoteGatherer gatherer) {
        return args -> gatherer.requestQuote("order-42")
                .thenAccept(result -> System.out.println(result));
    }
}
```

When all three listeners are active and respond in time, you should see a `GatherResult` with keys `shipping`, `tax`, and `risk`; empty `missing`; and `timedOut=false`. Reply arrival order **is not guaranteed**, so map by responder rather than relying on receipt order.

Keep the example classes in the same package or add appropriate `package`/`import` declarations matching your project structure. No REST endpoint is required to run the experiment.

## 9. Interpreting failure scenarios

### 9.1. Missing replies and deadlines

If Shipping and Risk return in 100 ms while Tax stalls for 4 seconds, the aggregator cannot wait forever simply because three responders were expected. After 2.5 seconds, it returns:

```json
{
  "correlationId": "req-7",
  "replies": {
    "shipping": "shipping=45000",
    "risk": "risk=APPROVED"
  },
  "missing": ["tax"],
  "timedOut": true
}
```

This is an **illustrative JSON structure**; the actual `GatherResult` uses a generated UUID and an unordered `missing` set. The edge application must decide whether to return HTTP 206/202/504, apply a fallback, or report "quote unavailable" per contract. Receiving 2 of 3 replies does not make a result valid if Risk or Tax is mandatory.

### 9.2. One responder replies twice

```text
req-7:
  shipping replies 1st time -> add shipping
  shipping replies 2nd time -> responderId=shipping already present, ignore
  risk replies              -> add risk
  tax replies               -> add tax, complete

unique responder count = 3
raw reply message count = 4
```

Duplicates happen when a worker publishes a reply and crashes **before ACKing the request**, causing the broker to redeliver the request and the worker to reply again. Hence both responders and aggregators must be idempotent. Here, the aggregator keeps the first reply; if different versions of a responder's reply could occur, enforce an explicit version/sequence policy instead of always keeping the first arrival.

### 9.3. Late replies

Once the timer removes `pending[req-7]`, Tax replies. The collector finds no group, ignores it, and ACKs the message. This prevents resurrecting a closed group and emitting a second result. To record late history, log to an audit store or separate database; **never recreate a closed group just because a stray reply arrived**.

### 9.4. Mismatched correlation or responder IDs

A reply with `correlationId=req-8` must never count toward `req-7`, even if the payload shares the same `orderId`. A reply with `responderId=shipping` in the expected set `{shipping,tax,risk}` counts at most once. A reply claiming `unknown-service` must be quarantined or ignored per policy.

In multi-tenant systems, correlation ID alone may be insufficient: verify tenant/account context, reply destination, and sender permissions to avoid mixing data across trust boundaries.

### 9.5. Timer racing with the final reply

Two threads can arrive almost simultaneously:

```text
Thread A: acceptReply(tax)      Thread B: expire(req-7)
            \                  /
             synchronized(bucket)
                    |
             exactly one thread closes bucket
                    |
           one CompletableFuture completed
```

The race is resolved by the `closed` flag guarded under the lock. If the timeout wins, the late reply is treated as overdue; if the reply wins before the deadline, all three responders succeed. This boundary policy must be consistent and measurable.

## 10. Publisher confirms, acknowledgements, and reliability

Scatter-gather introduces **multiple hops** that can fail independently:

```mermaid
flowchart LR
    P["Request publisher"] -->|"publish"| X["Request exchange"]
    X -->|"3 copies"| Q["3 request queues"]
    Q --> W["3 workers"]
    W -->|"reply publish"| R["Reply queue"]
    R --> A["Reply collector"]
    A --> G["Aggregate result"]
```

| Signal | What does it confirm? | What does it **NOT** confirm? |
| --- | --- | --- |
| Request publisher confirm ACK | Broker processed publish per queue/exchange guarantees | That all workers processed and replied |
| Publisher return with `mandatory=true` | Request could not route to **any queue** | A missing queue among the three can still publish without returning |
| Worker consumer ACK | Worker's request delivery settled | That the reply reached or was aggregated by the caller |
| Reply publisher confirm ACK | Broker handled reply publish | That the aggregator merged the reply into the result |
| Collector consumer ACK | Reply delivery settled | That the caller received and durably saved the result |

**Especially with fanout:** If only two of the three queues are bound to the exchange, the request still routes to those two queues. `mandatory` publisher returns will not warn "third responder missing"; validate topology and detect omissions via the expected set, deadlines, and metrics.

Key failure modes:

- **Publisher loses confirm:** uncertain whether the request reached the broker. Republishing the same request can generate duplicates across all three queues.
- **Worker dies after processing but before ACK:** broker can redeliver the request, creating a duplicate reply. Worker business logic needs idempotency by request ID.
- **Worker ACKs request before the reply is safely sent/stored:** lost reply can make the aggregator time out even though business logic ran.
- **Collector ACKs reply then crashes before saving aggregate state:** in-memory state is lost; on restart, the partial group cannot resume.
- **Reply queue exists with no listener:** replies accumulate; application deadlines still expire, turning remaining replies into late replies.

When operations must survive restarts, a durable approach is **persisting the group state in a database** before publishing: `requestId`, expected responders, deadline, status, and received replies. The collector inserts each responder with a unique constraint like `(request_id, responder_id)`, updates group status in the transaction, and only then ACKs the delivery. After a restart, workers can resume unexpired groups and handle redeliveries. Add a compare-and-set state transition for single completion plus historical cleanup.

RabbitMQ provides no atomic distributed transaction spanning the broker and your database. The practical target is **at-least-once delivery + idempotency**, not claiming end-to-end exactly-once.

## 11. Scaling multiple instances without dropping replies

A classic mistake is running two aggregator replicas sharing `quote.replies.demo` while **each replica holds a separate in-memory `ConcurrentHashMap`**:

```text
replica A sends req-7; only A has pending[req-7]
reply for req-7 arrives in quote.replies.demo
RabbitMQ delivers reply to replica B (competing consumer)
B does not recognize req-7, ignores and ACKs
A waits until timeout even though the reply reached the broker
```

There are three architectural solutions:

| Approach | How it works | Trade-offs |
| --- | --- | --- |
| Dedicated reply queue **per replica** | Each instance has its own reply queue and `replyTo`, consuming only its own queue | Manage queue lifecycles and handle lost in-flight state if a replica dies |
| Shared reply queue + **shared durable store** | Any replica consumes replies and writes group results to Redis/DB keyed by correlation with atomic operations | Must prevent duplicate completion and design timeouts, TTLs, and recovery |
| Orchestrator/workflow service | A dedicated service persistently manages group state, deadlines, and outcomes | Extra operational component and integration overhead |

With per-replica queues, you can use temporary/exclusive/auto-delete queues scoped to instance lifetime or explicitly named queues depending on durability needs. Never give multiple replicas the same exclusive queue name. With dedicated queues and RAM-only state, replies arriving after an instance crashes cannot automatically merge into the old request.

**Do not use a bare request ID as the key in a distributed store if multiple tenants exist or IDs might collide.** Keys usually need tenant + request ID or a global UUID, backed by unique constraints and access controls.

## 12. Choosing deadlines, backpressure, and resources

Suppose the system receives 800 requests/second, each waiting up to 2.5 seconds. At steady state, roughly `800 × 2.5 = 2,000` pending groups exist concurrently; each holds a reply map, future, and timer. If large payloads are kept or timeouts are forgotten, RAM usage climbs rapidly.

Enforce controls at every layer:

| Component | What to cap/monitor |
| --- | --- |
| API/producer | Concurrent scatter-gather requests; reject/throttle on overload |
| Pending registry | Live group count, reply payload size, TTL, cleanup, timeout rate |
| RabbitMQ | Queue depth, unacked count, consumer count, routing/bindings, memory/disk alarms |
| Responders | Prefetch, concurrency, deadlines, idempotency, circuit breakers |
| Reply collector | Reply intake rate, duplicates, unknown/late replies, DLQ, exceptions |
| Database/state store | Unique constraints, reply write throughput, timeout eviction |
| Client | End-to-end deadline, partial/full rules, retry semantics |

Do not set a large arbitrary timeout just to reduce partial-result rates. Choose based on **each responder's** p95/p99, network/queue transit, and the API latency budget. One slow responder forces most groups to wait even when other services are fast. Test quorum or mandatory+optional policies before extending deadlines.

Workers receiving `deadlineEpochMs` can drop already-expired work to shed load, though this is only an **application hint**. Even if workers skip overdue requests, the aggregator must still manage timeouts itself. Never rely on message TTL to abort in-progress work.

## 13. Handling per-responder business errors

Not every reply represents success. Risk might reject, Shipping might not cover a region, or Tax might time out. Standardize replies with an **explicit status**:

```json
{
  "requestId": "req-7",
  "responderId": "risk",
  "status": "REJECTED",
  "result": null,
  "errorCode": "RISK_LIMIT",
  "retryable": false
}
```

Distinguish:

- **Responder returns an intentional failure result:** still a valid reply recorded for that responder; the aggregator decides whether to short-circuit early or surface the error to the client.
- **Responder fails to publish reply:** can retry publishing per policy, use an outbox, or allow request redelivery; requires idempotency.
- **Responder crashes without replying:** aggregator receives no response and applies its deadline/fallback.
- **Unparseable reply:** collector must not count it as a valid reply; increment metrics and move to DLQ or quarantine, avoiding infinite requeue.

An error from Tax should not automatically wipe out valid replies already received from Shipping and Risk. Transitioning the request from pending to completed/failed/partial is the aggregator's final decision and must execute atomically across concurrent consumers/instances.

## 14. Scatter-gather with Spring Integration

When an application already uses Spring Integration, the **scatter-gather** endpoint can fan out messages to recipients/channels and use an **aggregator** to combine results. Mapping of concepts:

| Concept | Manual implementation in this lesson | Spring Integration |
| --- | --- | --- |
| Grouping | `correlationId` keying `pending` | `CorrelationStrategy` / correlation header |
| Completion rule | Check expected responder IDs | `ReleaseStrategy` |
| Storing replies | In-memory `Map<requestId, Pending>` | `MessageGroupStore` (in-memory or persistent) |
| Expiration | `ScheduledExecutorService` | Group timeout/expiry, reaper |
| Partial results | `GatherResult.missing` + `timedOut` | `sendPartialResultOnExpiry` and release policy |
| Late replies | Do not reopen closed group | Completed group, discard channel, or store policy |

Spring Integration often uses `sequenceNumber` / `sequenceSize` headers and sequence-based release strategies. Across RabbitMQ and independent services, however, **never assume every responder supplies accurate sequence headers or will always reply**. In distributed systems, configure correlation, expected responders, and expiry policies explicitly from the start.

Note that an aggregator may keep metadata for completed groups to recognize late replies; retaining those forever can fill the store. Schedule cleanup aligned with retention and audit requirements.

## 15. Verification experiments

Experiments use the topology and code from sections 6–8 on a test broker. Verify each outcome by **correlation ID** and **responder ID**, not merely by counting log lines.

1. **All three replies:** start Shipping, Tax, and Risk. Send `order-42`. Verify three unique keys, `missing=[]`, `timedOut=false`, and exactly one aggregated output.
2. **One responder missing:** stop only the Tax listener and send a new request. After ~2.5 seconds, confirm `timedOut=true` and `missing` contains `tax`. Restart Tax; the late reply must not complete the old future a second time.
3. **Duplicate reply:** have Shipping send the same reply twice or simulate request redelivery. Verify raw reply count can increase while `replies` in the result has only one `shipping` entry.
4. **Two concurrent requests:** invoke `requestQuote("order-42")` and `requestQuote("order-43")` before replies return. Record both correlation IDs and confirm replies land in their respective groups regardless of interleaved arrival order.
5. **Wrong correlation:** publish a message to `quote.replies.demo` with a nonexistent `correlationId`. Confirm the collector does not add it to another group and handles metrics/audit appropriately.
6. **Deadline race:** make Tax respond right near the deadline. Repeat multiple times and confirm each request finalizes only once; results may be full or partial depending on thread timing, never mutated after finalization.
7. **Missing binding:** remove one binding in the test environment. Observe that publisher confirm can still ACK because other queues match, while the aggregator eventually reports that responder missing.
8. **Multiple replicas:** run two aggregators sharing one reply queue to reproduce the bug; then redesign with per-replica reply queues or a shared store and confirm no replies are lost.

**Completion criteria:** learners demonstrate that one request can produce N replies, accurately describe group and unique-responder identification, return partial results on deadline, ignore duplicate/late replies, and explain scaling risks across multiple aggregator instances.

## 16. Common issues and troubleshooting

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Only one reply seen despite three services | Used `convertSendAndReceive` for multi-reply, or services consume **the same queue** | RPC signature and topology/bindings |
| Occasional timeouts despite replies on RabbitMQ | Two replicas share a reply queue with separate RAM state; reply hits wrong instance | Reply queue consumers and pending state location |
| Finishes after three Shipping replies | Counting raw messages instead of unique responder IDs | Set/map keyed by `responderId` |
| Replies sit in queue too long | No reply listener, prefetch bottleneck, or workers publish faster than collector drains | Consumer count, ready, unacked |
| Request succeeds but Tax is missing | Tax queue unbound or worker errored; publisher confirm still ACKed | Bindings, queue depth, worker logs |
| Late reply mutates already-returned result | Missing `closed`/deadline cleanup | Atomic state transition, timeout task |
| RAM grows continuously | Pending entries not removed on timeout/cancel, or store retains groups forever | In-flight gauge, expiry/reaper |
| Fails only on broker restart | In-memory state lost, uncertain redeliveries and confirms | Durable group store, idempotency, outbox |
| Timeouts trigger cascading retry storms | Unbounded client retries; fanout amplifies load across three workers | Rate limits, backoff, requestId, deadlines |

## 17. Self-check questions

1. Why can a request sent via a fanout exchange to three queues produce 0, 1, 2, or more than 3 **reply messages**, yet at most 3 **unique responders** in the example?
2. Which two distinct questions do `correlationId` and `responderId` answer?
3. Why are three replicas consuming one Shipping queue not equivalent to Shipping/Tax/Risk all replying?
4. Does `RabbitTemplate.convertSendAndReceive` aggregate multiple replies automatically? If not, what design is needed?
5. If Risk's reply arrives right after the deadline, should a completed group be reopened? When should late data be recorded separately?
6. If the timeout thread and final-reply thread run simultaneously, what invariant must be guaranteed?
7. Why does a publisher confirm ACK not prove all three responders received or processed the request?
8. Why can a shared reply queue with two in-memory aggregators lose results even when the broker loses no messages?
9. Is a 2/3 quorum enough to issue a quote if Risk is a mandatory responder? Sketch an appropriate release strategy.
10. If a worker sends a reply and crashes before ACKing the request, what duplicate scenarios can arise?
11. What mechanism enables recovering in-progress scatter-gather groups after an aggregator restart?
12. Once the API caller receives a completed result, what metrics must be monitored to detect late replies, missing responders, and system overload?

## References

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — Reply Management for @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html)
- [RabbitMQ — AMQP 0-9-1 Exchanges (fanout)](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — RPC Tutorial (reply_to, correlation_id, duplicates)](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [Spring Integration — Aggregator, Correlation and Release Strategy](https://docs.spring.io/spring-integration/reference/aggregator.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)

# Selective routing with direct, topic, and headers exchanges in RabbitMQ

When an application sends requests for pricing, tax calculation, or publishes order events, not every consumer should receive every message. **Selective routing** is how RabbitMQ delivers messages to the right queues based on **routing keys**, **binding key patterns**, or **application headers**. The three exchange types best suited for this goal are `direct`, `topic`, and `headers`.

This lesson belongs to the **RPC and integration patterns** chapter of the RabbitMQ module. We will use the RabbitMQ Java Client (AMQP 0-9-1) to declare three topologies, publish illustrative messages, and inspect receiving queues. We then connect routing concepts to the **request/reply (RPC)** pattern in Java and Spring AMQP. This lesson is about **request/event routing**, not about guaranteeing exactly-once delivery or the full lifecycle of an RPC client.

## 1. Learning objectives

After this lesson, you can:

- Distinguish `direct` (exact match), `topic` (pattern match), and `headers` (attribute match).
- Choose the right exchange based on business routing criteria and desired flexibility.
- Write bindings using `routingKey`, `*`/`#` wildcards, or `x-match=all/any`.
- Declare, publish, and trace message paths using the RabbitMQ Java Client.
- Understand the relationship between request exchanges, request queues, `replyTo`, and `correlationId` in RPC.
- Detect unroutable messages and handle them with `mandatory`/publisher returns or alternate exchanges.
- Recognize limitations of header-based routing, routing-key versioning, and security.

## 2. Model: the exchange decides **which queue receives the message**

A publisher sends a message to an **exchange** along with a routing key and message properties. The exchange evaluates that information against **bindings** to deliver the message to **one or more queues**.

```mermaid
flowchart LR
    P["Producer / RPC client"] -->|"exchange + routing key<br/>headers + body"| X{{"Exchange"}}
    X -->|"binding rule A"| QA["Queue A"]
    X -->|"binding rule B"| QB["Queue B"]
    QA --> CA["Consumer A"]
    QB --> CB["Consumer B"]
```

Easily confused components:

| Component | Purpose | Example |
| --- | --- | --- |
| **Exchange** | Entry point that makes routing decisions | `rpc.requests`, `orders.events` |
| **Queue** | Holds deliveries for one or more consumers to read | `rpc.pricing`, `orders.audit` |
| **Binding** | Rule connecting an exchange to a queue | `pricing.quote`, `orders.*.paid` |
| **Routing key** | String passed by the publisher at publish time; used by direct/topic | `orders.vn.paid` |
| **Application headers** | Key/value pairs attached to the message by the publisher; used by headers exchanges | `region=VN`, `format=pdf` |
| **Message body** | Business payload, JSON/binary/text | `{"orderId":"O-101"}` |

**Note:** RabbitMQ does not automatically inspect `orderId` inside a JSON body to select a queue. If you want to route by `region` without using a headers exchange, the producer needs to place that information in the routing key or build an intermediate processor.

A message can match multiple queues and produce a copy in **each target queue**. If the same queue matches multiple bindings, RabbitMQ does not create a duplicate copy per binding on that same queue. Multiple consumers reading **one** queue compete for deliveries, unlike separate consumer groups each having their own queue.

## 3. `direct exchange` — exact routing key match

With a `direct` exchange, a message is routed to queues whose **binding key exactly equals the routing key** published. There are no wildcards or prefix matching.

**Scenario:** An RPC gateway receives requests:

- `pricing.quote` must go to queue `rpc.pricing` so the pricing service can return a quote.
- `tax.calculate` must go to queue `rpc.tax` so the tax service can compute taxes.

```mermaid
flowchart LR
    C["RPC client"] -->|"routingKey=pricing.quote"| X{{"rpc.requests<br/>direct"}}
    X -->|"binding=pricing.quote"| P["rpc.pricing"]
    X -->|"binding=tax.calculate"| T["rpc.tax"]
```

| Routing key at publish | Queue `rpc.pricing` | Queue `rpc.tax` |
| --- | :---: | :---: |
| `pricing.quote` | Yes | No |
| `tax.calculate` | No | Yes |
| `pricing.quote.v2` | No | No |
| `pricing.*` | No | No |

`pricing.*` **is not a wildcard** in a direct exchange; it is just a literal string. If you bind a queue with `pricing.quote` and the publisher sends `pricing.quote.v2`, no route matches unless another binding exists. Routing keys are **case-sensitive**: `Pricing.Quote` differs from `pricing.quote`.

### Java Client API

```java
channel.exchangeDeclare("rpc.requests", BuiltinExchangeType.DIRECT, true);
channel.queueDeclare("rpc.pricing", true, false, false, null);
channel.queueDeclare("rpc.tax", true, false, false, null);
channel.queueBind("rpc.pricing", "rpc.requests", "pricing.quote");
channel.queueBind("rpc.tax", "rpc.requests", "tax.calculate");
```

This is a good model for RPC with multiple command types having **stable operation names**, where each request should go to one processing group. If multiple replicas consume `rpc.pricing`, each message is delivered to one consumer at a time according to queue distribution; **a direct exchange does not target individual instances**.

## 4. `topic exchange` — word-based pattern matching

When routing by **event groups**, a topic exchange is more flexible than direct. Routing keys typically consist of dot-delimited words, such as `orders.vn.paid`.

Two wildcards are meaningful only in **binding keys**:

- `*` matches **exactly one word**, e.g., `orders.*.paid` matches `orders.vn.paid`.
- `#` matches **zero or more words**, e.g., `orders.#` matches `orders`, `orders.paid`, and `orders.vn.paid`.

**Scenario:** An event system:

- Billing cares about all `orders.<region>.paid` messages.
- Audit cares about all events in the `orders` domain.

```mermaid
flowchart LR
    P["Order service"] -->|"orders.vn.paid"| X{{"orders.events<br/>topic"}}
    X -->|"orders.*.paid"| BILL["billing.paid"]
    X -->|"orders.#"| AUDIT["audit.orders"]
```

| Routing key | `billing.paid` bound `orders.*.paid` | `audit.orders` bound `orders.#` |
| --- | :---: | :---: |
| `orders.vn.paid` | Yes | Yes |
| `orders.us.paid` | Yes | Yes |
| `orders.vn.failed` | No | Yes |
| `orders.paid` | No | Yes |
| `orders` | No | Yes |
| `payments.vn.paid` | No | No |

Because `*` replaces **only one segment**, `orders.*.paid` does not match `orders.vn.mobile.paid`. If you need to cover multiple levels, design clear patterns and write tests rather than carelessly broadening with `#` and accidentally receiving too many messages.

### Java Client API

```java
channel.exchangeDeclare("orders.events", BuiltinExchangeType.TOPIC, true);
channel.queueDeclare("billing.paid", true, false, false, null);
channel.queueDeclare("audit.orders", true, false, false, null);
channel.queueBind("billing.paid", "orders.events", "orders.*.paid");
channel.queueBind("audit.orders", "orders.events", "orders.#");
```

Binding `#` alone lets a queue receive every routing key, behaving similarly to fanout in usage; binding a topic without wildcards behaves similarly to direct. Still, topic is a **different exchange type**, and you cannot redeclare an existing direct exchange as topic under the same name.

### Designing a routing-key contract

Establish a stable convention, for example:

```text
<domain>.<region>.<event>

orders.vn.created
orders.vn.paid
orders.us.failed
```

Do not arbitrarily change the meaning of `region` or token positions across services. Adding a new segment like `orders.vn.mobile.paid` is a **routing contract** change: consumers bound to `orders.*.paid` will no longer receive those messages.

## 5. `headers exchange` — matching application headers

A headers exchange does not rely on routing keys. Instead, it matches **key/value pairs in message headers** against conditions declared in **binding arguments**.

This is suitable when routing criteria involve multiple attributes that are awkward to encode in a single routing key, such as:

- `region=VN` and `format=pdf`.
- `tier=premium` **or** `region=SG`.

Matching conditions are specified using `x-match`:

| Binding arguments | Meaning | Example |
| --- | --- | --- |
| `x-match=all` | **All** remaining conditions must match (AND) | `region=VN` **and** `format=pdf` |
| `x-match=any` | **At least one** condition matches (OR) | `tier=premium` **or** `region=SG` |

Example declaring two queues:

```java
channel.exchangeDeclare("reports.headers", BuiltinExchangeType.HEADERS, true);
channel.queueDeclare("reports.vn.pdf", true, false, false, null);
channel.queueDeclare("reports.special", true, false, false, null);

channel.queueBind(
        "reports.vn.pdf", "reports.headers", "",
        Map.of("x-match", "all", "region", "VN", "format", "pdf"));

channel.queueBind(
        "reports.special", "reports.headers", "",
        Map.of("x-match", "any", "tier", "premium", "region", "SG"));
```

The third parameter of `queueBind` is still a routing key string because the API signature requires it, but for a headers exchange it **plays no part in routing decisions**; we typically pass `""`.

### Sample matching

| Message application headers | `reports.vn.pdf` (all) | `reports.special` (any) |
| --- | :---: | :---: |
| `region=VN, format=pdf, tier=standard` | Yes | No |
| `region=VN, format=csv, tier=premium` | No | Yes |
| `region=SG, format=pdf, tier=standard` | No | Yes |
| `region=VN, format=pdf, tier=premium` | Yes | Yes |
| `region=TH, format=csv, tier=standard` | No | No |

Setting message properties in the Java Client:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .headers(Map.of("region", "VN", "format", "pdf", "tier", "standard"))
        .build();

channel.basicPublish(
        "reports.headers",
        "",                       // Routing key is ignored by headers exchanges.
        props,
        jsonBytes);
```

**Important technical notes:**

1. Headers exchanges match **`BasicProperties.headers`**, not `BasicProperties.contentType`, `deliveryMode`, `correlationId`, or fields inside a JSON body as application headers.
2. You must agree on **field names, types, and values**. The string `"1"` may not equal the integer `1`, and `"VN"` differs from `"vn"`.
3. In AMQP tables, field names and certain data types have specific encoding rules. Avoid complex types or implicit type conversions across different language libraries without testing.
4. `x-match` is a **binding argument**, not a required message header. Do not confuse binding condition configuration with data sent by the publisher.
5. Publisher-supplied headers can be spoofed. **Do not use header-based routing as an authentication or authorization mechanism**; verify identity and permissions at the security/business layer.

## 6. Comparing the three types to choose properly

| Criterion | Direct | Topic | Headers |
| --- | --- | --- | --- |
| Routing basis | Routing key **exact** match | Routing key **pattern** match | Application headers match binding arguments |
| Operators | No wildcards | `*` = one word; `#` = 0+ words | `x-match=all/any` |
| Binding readability | Very clear for fixed commands | Clear with stable naming conventions | Suits multi-attribute AND/OR logic |
| Example | `pricing.quote` → pricing handler | `orders.*.paid` → billing | `region=VN AND format=pdf` → PDF worker |
| Changing criteria | Must update binding key | Extensible via wildcards | Add/change header conditions |
| Caveats | No prefix or wildcard matching | Easy to over-broaden bindings; token changes break routes | Type mismatches, missing headers, complex conditions hard to trace |
| RPC requests | Fits fixed API commands | Fits domain/version dispatch | Fits capability or region/format routing |

**Fanout** is another choice when you want to send to *every* bound queue regardless of routing keys or headers. When you only want to select certain consumers based on conditions, direct/topic/headers are clearer.

## 7. Complete Java example: declaring and test-publishing all three exchanges

The example below runs with Maven dependency `com.rabbitmq:amqp-client` and Java 11+ (using `Map.of`). You need RabbitMQ AMQP 0-9-1 running on `localhost:5672` or set the `RABBITMQ_URI` environment variable to a **test vhost**.

`SelectiveRoutingDemo.java` creates exchanges/queues/bindings prefixed with `demo.*` to avoid colliding with real systems. The program only publishes and **runs no consumers**, making it easier to observe routing via the Management UI.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public final class SelectiveRoutingDemo {
    private static final String RPC_DIRECT = "demo.rpc.direct";
    private static final String ORDERS_TOPIC = "demo.orders.topic";
    private static final String REPORT_HEADERS = "demo.reports.headers";

    private static void queue(Channel channel, String name) throws IOException {
        channel.queueDeclare(name, true, false, false, null);
    }

    private static void publish(
            Channel channel,
            String exchange,
            String routingKey,
            Map<String, Object> headers,
            String json) throws IOException {

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .messageId(UUID.randomUUID().toString())
                .headers(headers)
                .build();

        channel.basicPublish(
                exchange, routingKey, properties,
                json.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv().getOrDefault(
                "RABBITMQ_URI", "amqp://guest:guest@localhost:5672/%2F");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // DIRECT: dispatch RPC requests by operation name.
            channel.exchangeDeclare(RPC_DIRECT, BuiltinExchangeType.DIRECT, true);
            queue(channel, "demo.rpc.pricing");
            queue(channel, "demo.rpc.tax");
            channel.queueBind("demo.rpc.pricing", RPC_DIRECT, "pricing.quote");
            channel.queueBind("demo.rpc.tax", RPC_DIRECT, "tax.calculate");

            // TOPIC: route events by domain / region / status.
            channel.exchangeDeclare(ORDERS_TOPIC, BuiltinExchangeType.TOPIC, true);
            queue(channel, "demo.orders.billing");
            queue(channel, "demo.orders.audit");
            channel.queueBind(
                    "demo.orders.billing", ORDERS_TOPIC, "orders.*.paid");
            channel.queueBind(
                    "demo.orders.audit", ORDERS_TOPIC, "orders.#");

            // HEADERS: filter by multiple attributes independent of routing key.
            channel.exchangeDeclare(
                    REPORT_HEADERS, BuiltinExchangeType.HEADERS, true);
            queue(channel, "demo.reports.vn.pdf");
            queue(channel, "demo.reports.special");
            channel.queueBind(
                    "demo.reports.vn.pdf", REPORT_HEADERS, "",
                    Map.of("x-match", "all", "region", "VN", "format", "pdf"));
            channel.queueBind(
                    "demo.reports.special", REPORT_HEADERS, "",
                    Map.of("x-match", "any", "tier", "premium", "region", "SG"));

            // Confirm broker processed publishes.
            channel.confirmSelect();

            publish(channel, RPC_DIRECT, "pricing.quote", Map.of(),
                    "{\"requestId\":\"r-001\",\"sku\":\"BOOK-1\"}");

            publish(channel, ORDERS_TOPIC, "orders.vn.paid", Map.of(),
                    "{\"eventId\":\"e-001\",\"orderId\":\"O-101\"}");

            publish(channel, REPORT_HEADERS, "",
                    Map.of("region", "VN", "format", "pdf", "tier", "standard"),
                    "{\"reportId\":\"rep-001\"}");

            publish(channel, REPORT_HEADERS, "",
                    Map.of("region", "TH", "format", "csv", "tier", "premium"),
                    "{\"reportId\":\"rep-002\"}");

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Declared topology and published 4 messages");
        }
    }
}
```

**Expected results** if no consumers are running:

| Queue | Expected new messages | Why |
| --- | ---: | --- |
| `demo.rpc.pricing` | 1 | `pricing.quote` matches direct binding |
| `demo.rpc.tax` | 0 | `tax.calculate` was not published |
| `demo.orders.billing` | 1 | `orders.vn.paid` matches `orders.*.paid` |
| `demo.orders.audit` | 1 | `orders.vn.paid` matches `orders.#` |
| `demo.reports.vn.pdf` | 1 | `rep-001` has `region=VN` and `format=pdf` |
| `demo.reports.special` | 1 | `rep-002` has `tier=premium` |

These counts reflect **new messages from one run in a clean test vhost**; rerunning the program accumulates messages if no consumer/TTL removes them, so totals in the Management UI may be higher. Receiving a publisher confirm does not by itself prove a message routed to the desired queue.

## 8. Connecting selective routing to RPC request/reply

In RPC over RabbitMQ, there are **two separate problems**:

1. Routing the **request** to the right processing service. For instance, the client sends `pricing.quote` to direct exchange `rpc.requests`, which routes it to queue `rpc.pricing`.
2. Routing the **response** back to the right client and request. The server does not deduce the reply address from a binding key; it relies on two properties: `replyTo` and `correlationId`.

```mermaid
sequenceDiagram
    participant C as Pricing RPC client
    participant X as rpc.requests (direct)
    participant Q as rpc.pricing
    participant W as Pricing worker
    participant R as Callback queue
    C->>R: Create reply queue / register consumer
    C->>X: routingKey=pricing.quote<br/>replyTo=callbackQueue<br/>correlationId=req-123
    X->>Q: Matches binding pricing.quote
    Q->>W: Deliver request
    W->>R: Publish reply via default exchange<br/>routingKey=replyTo<br/>correlationId=req-123
    R->>C: Response req-123
```

| RPC component | Purpose | Example |
| --- | --- | --- |
| Request exchange and key | Select the worker group executing the command | `rpc.requests` + `pricing.quote` |
| Request queue | Hold requests for workers with matching capabilities | `rpc.pricing` |
| `replyTo` | Queue/endpoint address receiving the response | `amq.gen-...` |
| `correlationId` | Match response back to the waiting request | `req-123` |
| Timeout/deadline | Prevent client from waiting forever if worker or reply fails | 3 seconds |
| Business Request ID | Enable idempotency if request is redelivered | Stable UUID |

### Java example sending a request

The following assumes `channel` is an open channel, and direct exchange `rpc.requests`/queue `rpc.pricing` are already declared. This illustrates request and reply addressing, not a production RPC client with pending futures and timeouts.

```java
String callbackQueue = channel.queueDeclare().getQueue();
String correlationId = UUID.randomUUID().toString();

// Register reply consumer before sending the request.
channel.basicConsume(
        callbackQueue,
        true,
        (tag, reply) -> {
            if (correlationId.equals(reply.getProperties().getCorrelationId())) {
                System.out.println("RPC response: " +
                        new String(reply.getBody(), StandardCharsets.UTF_8));
            }
        },
        tag -> { });

AMQP.BasicProperties requestProps = new AMQP.BasicProperties.Builder()
        .contentType("application/json")
        .replyTo(callbackQueue)
        .correlationId(correlationId)
        .messageId(correlationId)
        .build();

channel.basicPublish(
        "rpc.requests", "pricing.quote", requestProps,
        "{\"sku\":\"BOOK-1\"}".getBytes(StandardCharsets.UTF_8));
```

When the worker receives the request, it reads `replyTo` and `correlationId` from the message properties and sends the result:

```java
// Assume delivery is the request received at the pricing worker.
String replyQueue = delivery.getProperties().getReplyTo();
String requestCorrelation = delivery.getProperties().getCorrelationId();

if (replyQueue != null && !replyQueue.isBlank()) {
    AMQP.BasicProperties responseProps = new AMQP.BasicProperties.Builder()
            .contentType("application/json")
            .correlationId(requestCorrelation)
            .build();

    // Default exchange automatically routes by the queue name in replyTo.
    channel.basicPublish(
            "", replyQueue, responseProps,
            "{\"priceMinor\":129900}".getBytes(StandardCharsets.UTF_8));
}
```

Practical implementation notes:

- Using **one callback queue per RPC client** across many requests is generally better than creating a queue per request; use a `correlationId -> pending future` map to track responses.
- Clients need timeouts, cleanup of expired request state, and handling for late or duplicate responses.
- Workers must process requests **idempotently** because the broker can redeliver on failures before ACK. Decide how to send the reply prior to ACKing the request based on reliability requirements.
- The callback queue created by no-arg `queueDeclare()` is **exclusive, auto-delete, non-durable**; it disappears when the owning connection closes.
- **Direct Reply-To** is a RabbitMQ reply-path optimization (`amq.rabbitmq.reply-to`), **different** from the `direct exchange` type used to route requests.

RPC introduces temporal coupling: the client normally waits for the worker's answer. If results are not needed immediately, an asynchronous event pipeline may be preferable to keeping a request waiting long.

## 9. Equivalent configuration with Spring AMQP

With Spring Boot `spring-boot-starter-amqp`, you can declare all three exchange types, queues, and bindings as beans; `RabbitAdmin` handles auto-declaration when connected and configured accordingly.

```java
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.HeadersExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SelectiveRoutingTopology {
    @Bean
    DirectExchange rpcDirect() {
        return new DirectExchange("demo.rpc.direct", true, false);
    }

    @Bean
    Queue pricingQueue() {
        return QueueBuilder.durable("demo.rpc.pricing").build();
    }

    @Bean
    Binding pricingBinding() {
        return BindingBuilder.bind(pricingQueue())
                .to(rpcDirect()).with("pricing.quote");
    }

    @Bean
    TopicExchange ordersTopic() {
        return new TopicExchange("demo.orders.topic", true, false);
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable("demo.orders.audit").build();
    }

    @Bean
    Binding auditBinding() {
        return BindingBuilder.bind(auditQueue())
                .to(ordersTopic()).with("orders.#");
    }

    @Bean
    HeadersExchange reportsHeaders() {
        return new HeadersExchange("demo.reports.headers", true, false);
    }

    @Bean
    Queue vnPdfQueue() {
        return QueueBuilder.durable("demo.reports.vn.pdf").build();
    }

    @Bean
    Binding vnPdfBinding() {
        return new Binding(
                vnPdfQueue().getName(),
                Binding.DestinationType.QUEUE,
                reportsHeaders().getName(),
                "",
                Map.of("x-match", "all", "region", "VN", "format", "pdf"));
    }
}
```

This is a minimal set of bindings showing the syntax for each type, not the entire topology from the Java Client example in section 7. Internal calls to `@Bean` methods act as bean lookups when default `@Configuration` (`proxyBeanMethods=true`) is kept; if you disable proxying, use dependency injection to avoid creating extra instances.

Spring `RabbitTemplate` sends messages via exchange/key. For a headers exchange, use a message post-processor to attach headers:

```java
rabbitTemplate.convertAndSend(
        "demo.reports.headers",
        "",
        "{\"reportId\":\"rep-001\"}",
        message -> {
            message.getMessageProperties().setContentType("application/json");
            message.getMessageProperties().setHeader("region", "VN");
            message.getMessageProperties().setHeader("format", "pdf");
            return message;
        });
```

In real systems, use an agreed-upon JSON `MessageConverter`, validation, and proper schema versioning. For Spring AMQP RPC, `RabbitTemplate.convertSendAndReceive(...)` supports request/reply; configure timeouts, correlation, and reply paths as needed rather than manually managing every callback queue unnecessarily.

## 10. Detecting unroutable messages

Having no matching binding is a different situation from losing broker connectivity. If the exchange exists but cannot route a message to any queue:

- `mandatory=false` (default): the broker may drop the message; if an alternate exchange is configured, the message can be routed there.
- `mandatory=true`: the broker sends `basic.return` to the publisher when there is no matching destination queue; the application must register a returned-message callback.
- Publisher confirms acknowledge that the broker processed the publish, **not that the message routed to the expected queue**. An unroutable message can still be confirmed.

Java Client example with a returned-message listener:

```java
// Set up the callback before publishing. Channel is open.
channel.addReturnListener((
        int replyCode, String replyText,
        String exchange, String routingKey,
        AMQP.BasicProperties properties, byte[] body) -> {
    System.err.printf(
            "UNROUTABLE exchange=%s routingKey=%s code=%d reason=%s%n",
            exchange, routingKey, replyCode, replyText);
});

channel.confirmSelect();
channel.basicPublish(
        "demo.rpc.direct",
        "unknown.command",
        true, // mandatory
        new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .messageId(UUID.randomUUID().toString())
                .build(),
        "{\"requestId\":\"r-unroutable\"}"
                .getBytes(StandardCharsets.UTF_8));

channel.waitForConfirmsOrDie(5_000);
```

Register the listener before sending and use `messageId`/correlation ID to correlate outcomes. In production, route unroutable messages to an error-handling flow or controlled outbox/retry rather than just logging. In Spring Boot, enable `spring.rabbitmq.publisher-returns=true` and `spring.rabbitmq.template.mandatory=true`, and configure the callback on `RabbitTemplate`.

**Note:** Publishing to a **nonexistent exchange** triggers a channel-level AMQP error; that is not the `basic.return` case of an existing exchange with no route. After a channel error, fix the topology and open a new channel.

## 11. Safe design and operations

### The routing contract must be stable

Service teams should agree on exchange names, **exchange types**, routing key structure, header catalog, allowed values, data types, and queue/binding ownership. Changing `orders.vn.paid` to `orders.vn.mobile.paid` without updating the `orders.*.paid` binding will cause the billing consumer to miss those events.

### Routing is not authorization

Publishers can attach headers like `region=VN` or `tier=premium` themselves. A headers exchange only uses them for routing, **it does not prove** the client has permission to access a tenant or privileged operation. Enforce vhost/exchange permissions, TLS, identity, authorization, and consumer-side validation.

### Durability alone does not guarantee successful processing

`durable=true` preserves exchange/queue definitions across broker restarts, but message reliability also depends on message persistence, queue type, publisher confirms, acknowledgements, and retry policies. For critical events or RPC requests, combine:

1. Durable queues or quorum queues where replication and operational characteristics fit.
2. Persistent messages with publisher confirms.
3. `mandatory`/returns or alternate exchanges when silent drops are unacceptable.
4. Manual ACK or container ACK after successful processing.
5. Idempotency, bounded retries, and DLQs to isolate failures.

Direct is easy to manage for fixed operations; topic suits routing-key conventions; headers is handy for AND/OR conditions but prone to type mismatches. Never assume headers is always faster or slower than other types: benchmark based on binding count, data types, and actual load.

## 12. Diagnosing routing issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Direct does not route | Typo/case difference, assumed wildcard support | Compare routing key and binding character-by-character |
| Topic misses `orders.vn.mobile.paid` | `orders.*.paid` matches exactly one token | Count dot-delimited words |
| Topic receives too much | Overly broad `#` or `orders.#` binding | Inspect bindings in Management UI |
| Headers does not route | Missing header, wrong `x-match`, type/value mismatch | Compare `headers` and binding arguments |
| Publisher confirms, queue stays empty | Message unroutable or consumer drained it immediately | Check returns, bindings, queues, and consumers |
| RPC timeout | Unrouted request, worker error, wrong `replyTo`, or late reply | Check both request and response paths |
| Two groups need independent copies but miss messages | Sharing one queue causing competing consumers | Create separate queues per group |
| `406 PRECONDITION_FAILED` on declare | Exchange with same name exists with different type/properties | Align topology contract, perform controlled migration |
| `404 NOT_FOUND` and channel closes | Exchange/queue does not exist | Verify vhost, bootstrap, open a new channel |

Effective investigation order: **vhost → exchange name/type → bindings → actual routing key/headers → queue → consumer**.

## 13. Hands-on exercises

**Preparation:** A test RabbitMQ broker, Java 11+ with `com.rabbitmq:amqp-client` or Spring Boot `spring-boot-starter-amqp`, a dedicated vhost, and the Management UI if available.

### Practice A — Direct

1. Run `SelectiveRoutingDemo`; verify `demo.rpc.direct` has type direct.
2. Publish `pricing.quote`, `tax.calculate`, `pricing.quote.v2`.
3. Record which queue receives each message and why `pricing.quote.v2` does not automatically match `pricing.quote`.
4. Enable mandatory and a return listener for a nonexistent key, then inspect the returned message.

### Practice B — Topic

1. Publish `orders.vn.paid`, `orders.us.failed`, `orders.paid`, `orders.vn.mobile.paid`.
2. Predict and verify the results against `orders.*.paid` and `orders.#`.
3. Change one binding to `orders.#` in the test vhost and observe how the matched message scope changes.

### Practice C — Headers

1. Publish the cases from the matching table in section 5.
2. With `x-match=all`, confirm omitting `format` prevents routing.
3. With `x-match=any`, confirm `tier=premium` or `region=SG` is sufficient to route.
4. Change `region=VN` to `region=vn` or change a header's data type; verify the different result.
5. Keep the JSON body unchanged while altering headers to prove the broker routes by headers and **does not parse the body**.

### Practice D — Request/reply

1. Create a mock worker on `demo.rpc.pricing`.
2. Create a callback queue and send a request with `replyTo` and `correlationId`.
3. Have the worker publish the reply through the default exchange to the queue named in `replyTo`.
4. Have the client filter by correlation ID, add a timeout, and handle duplicate responses.
5. Simulate the worker stopping before replying and explain why the client needs a timeout.

**Passing criteria:** You accurately predict which queues are selected for each message, distinguish direct/topic/headers, and explain how request routing differs from reply routing.

## 14. Self-check questions

1. Why doesn't direct treat `pricing.*` as a wildcard?
2. Which keys match `orders.*.paid` differently from `orders.#`?
3. In a topic exchange, can `#` match **0 words**?
4. Does a headers exchange use `contentType` or fields inside a JSON body to match `format=pdf`?
5. How do `x-match=all` and `x-match=any` differ?
6. Why are `"VN"` and `"vn"` not considered equal?
7. If one queue has two bindings that both match a message, does it receive two copies?
8. Should two services wanting independent copies share a queue or create separate queues?
9. How do request routing key, `replyTo`, and `correlationId` differ in responsibility?
10. Why does a successful publisher confirm not prove a message reached the intended queue?
11. When should you use `mandatory=true` and a return handler?
12. Why is header-based routing not a tenant authorization mechanism?

## References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, bindings, and default exchange.
- [RabbitMQ — Routing tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-four-java): direct exchanges and exact-match routing.
- [RabbitMQ — Topics tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java): `*` and `#` wildcards.
- [AMQP 0-9-1 specification](https://www.rabbitmq.com/resources/specs/amqp0-9-1.pdf): headers exchanges, `x-match=all/any`, and ignoring routing keys.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `exchangeDeclare`, `queueBind`, `basicPublish`, and returns.
- [RabbitMQ — RPC tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java): request/reply, `replyTo`, and `correlationId`.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory returns, publisher confirms, and unroutable messages.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declaring topology with Java beans and `RabbitAdmin`.

**Remember:** **Direct** selects queues by exact routing key, **topic** uses `*`/`#` wildcards over dot-delimited words, and **headers** matches attributes via `x-match=all/any`. In RPC, exchanges select **which worker receives the request**, while `replyTo` and `correlationId` specify **the reply path and how results are correlated**. Selective routing must be paired with unroutable handling, confirms, acknowledgements, and idempotency to operate reliably.

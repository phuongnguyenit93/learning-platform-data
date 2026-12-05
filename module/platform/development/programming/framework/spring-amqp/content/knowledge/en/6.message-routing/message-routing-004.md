# HeadersExchange and the x-match Condition

In **Spring AMQP**, `DirectExchange` routes by exact routing key, `TopicExchange` uses routing key patterns, and **`HeadersExchange` selects queues based on AMQP message properties (headers)**. This is useful when a message must be classified simultaneously by multiple criteria, such as document format, country, priority level, or customer tier. The **`x-match`** binding argument determines whether conditions must match **all (`all`)** or **at least one (`any`)**.

This lesson belongs to the **Message Routing** chapter of the **SPRING_AMQP** module. You will declare the exchange, queues, and bindings, send messages via `RabbitTemplate`, receive them with `@RabbitListener`, predict the paths, and observe the results. The final sections connect routing with delivery confirmations, retries, dead-lettering, transactions, and monitoring to avoid misinterpreting the reliability guarantees of an asynchronous system.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain that `HeadersExchange` inspects **AMQP message headers** rather than the routing key or JSON body content.
- Distinguish the meaning of the binding arguments **`x-match: all`** and **`x-match: any`**.
- Declare both binding forms using `BindingBuilder` in Spring AMQP.
- Use `RabbitTemplate.convertAndSend` to send messages with headers and `@RabbitListener` to consume from queues.
- Determine when a message reaches zero queues, one queue, or multiple queues.
- Diagnose mismatched header names, missing headers, mismatched value types, wrong vhosts, and unroutable message errors.

## 2. Components involved in header-based routing

An AMQP message has a **body** (payload) and **properties**. Inside properties is a **headers** table consisting of key–value pairs attached by the producer when sending. For example:

~~~text
Body: "ORD-1001"
Message properties:
  headers:
    format       = "pdf"
    country      = "VN"
    priority     = "HIGH"
    customerTier = "VIP"
~~~

These headers are **not fields inside a JSON body**. If the body contains a JSON string with a `country` field, but the AMQP headers do not contain `country`, the broker will not parse the body to evaluate `HeadersExchange` conditions.

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"Body + AMQP headers"| E["HeadersExchange<br/>orders.by-header"]
    E -->|"x-match=all<br/>format=pdf AND country=VN"| Q1["orders.pdf-vn"]
    E -->|"x-match=any<br/>priority=HIGH OR customerTier=VIP"| Q2["orders.important"]
    Q1 --> L1["@RabbitListener PDF"]
    Q2 --> L2["@RabbitListener important"]
~~~

| Component | Role |
|---|---|
| **Producer** | Sends body and headers to an exchange via `RabbitTemplate` |
| **Headers exchange** | Matches message headers against bindings |
| **Binding** | Links an exchange to a queue with header conditions |
| **`x-match`** | Binding argument specifying `all` or `any` matching mode |
| **Queue** | Holds copies of messages routed to it |
| **Consumer** | Reads and processes messages from a queue, typically via `@RabbitListener` |

**Two critical points:** first, **`x-match` belongs in the binding**, not as a header the producer is forced to send. Second, **the routing key is ignored when routing with a headers exchange**; changing the routing key does not alter the result if headers and bindings stay the same.

## 3. How `x-match` works: `all` vs. `any`

### 3.1. `x-match: all` — every condition must be true

Suppose the binding for queue `orders.pdf-vn` is:

~~~yaml
x-match: all
format: pdf
country: VN
~~~

The equivalent expression is:

~~~text
match = (headers["format"] == "pdf")
    AND (headers["country"] == "VN")
~~~

| Message headers | Matches `all`? | Why |
|---|---|---|
| `format=pdf`, `country=VN` | Yes | Both are true |
| `format=pdf`, `country=SG` | No | Wrong `country` |
| `format=pdf`, missing `country` | No | Missing one condition |
| `format=png`, `country=VN` | No | Wrong `format` |
| `format=pdf`, `country=VN`, `source=web` | Yes | Extra headers do not affect the two matched conditions |

### 3.2. `x-match: any` — at least one condition is true

Suppose the binding for queue `orders.important` is:

~~~yaml
x-match: any
priority: HIGH
customerTier: VIP
~~~

The corresponding expression is:

~~~text
match = (headers["priority"] == "HIGH")
     OR (headers["customerTier"] == "VIP")
~~~

| Message headers | Matches `any`? | Why |
|---|---|---|
| `priority=HIGH`, `customerTier=STANDARD` | Yes | First condition is true |
| `priority=LOW`, `customerTier=VIP` | Yes | Second condition is true |
| `priority=HIGH`, `customerTier=VIP` | Yes | Both are true |
| `priority=LOW`, `customerTier=STANDARD` | No | Neither condition is true |
| Missing both headers | No | No condition is satisfied |

### 3.3. Matching values and existence

- **Header names must match:** `customerTier` and `customer_tier` are two different keys. Establish naming conventions upfront so producers and consumers stay aligned.
- **Values must be compatible in content and type:** the string `"10"` should not be assumed equal to the integer `10`; `"VIP"` and `"vip"` differ. When multiple languages publish, standardize AMQP field table types.
- **A missing header does not satisfy a value equality check.** Checking whether a header *exists* is a separate condition type; Spring AMQP also supports declarations such as `where("region").exists()`.
- **No comparison against body fields:** `HeadersExchange` does not read `order.country` inside JSON payloads.
- **No greater-than, regex, or complex JSON rules** can be expressed with `all`/`any`; place such rules in application code or choose a more suitable routing model.
- **Avoid the `x-` prefix for business headers** unless you understand the broker's conventions. `x-match` is a reserved control key for bindings.

For logic like `(A AND B) OR (C AND D)`, you can create two **`all` bindings** from the same exchange to the same queue. Bindings are evaluated independently; as long as one binding matches, the queue receives the message. If both match, a single publish still produces only **one copy for that queue**.

## 4. Spring AMQP example: classifying orders

This example uses a Spring Boot application connected to RabbitMQ. For a Maven project managing dependencies via Spring Boot, add the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Sample configuration in `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      simple:
        acknowledge-mode: auto
~~~

Replace credentials with those for your environment. RabbitMQ must be running, and the account needs permissions to declare, publish, and consume on the target vhost. This example does not require configuring a JSON converter because the body is a plain string.

### 4.1. Declaring exchange, queues, and bindings

Requirements:

- Queue **`orders.pdf-vn`** receives only orders with `format=pdf` **and** `country=VN`.
- Queue **`orders.important`** receives orders with `priority=HIGH` **or** `customerTier=VIP`.

~~~java
import java.util.Map;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.HeadersExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderHeadersConfig {

    @Bean
    HeadersExchange orderHeadersExchange() {
        return new HeadersExchange("orders.by-header", true, false);
    }

    @Bean
    Queue pdfVnQueue() {
        return QueueBuilder.durable("orders.pdf-vn").build();
    }

    @Bean
    Queue importantQueue() {
        return QueueBuilder.durable("orders.important").build();
    }

    @Bean
    Binding pdfVnBinding(Queue pdfVnQueue,
                         HeadersExchange orderHeadersExchange) {
        return BindingBuilder.bind(pdfVnQueue)
                .to(orderHeadersExchange)
                .whereAll(Map.of("format", "pdf", "country", "VN"))
                .match();
    }

    @Bean
    Binding importantBinding(Queue importantQueue,
                             HeadersExchange orderHeadersExchange) {
        return BindingBuilder.bind(importantQueue)
                .to(orderHeadersExchange)
                .whereAny(Map.of("priority", "HIGH", "customerTier", "VIP"))
                .match();
    }
}
~~~

The two calls `whereAll(...).match()` and `whereAny(...).match()` create bindings meaning:

~~~text
Exchange orders.by-header, type=headers
  -> orders.pdf-vn
     binding arguments: x-match=all, format=pdf, country=VN

  -> orders.important
     binding arguments: x-match=any, priority=HIGH, customerTier=VIP
~~~

`QueueBuilder.durable(...)` creates durable queues. `HeadersExchange(..., true, false)` creates a durable, non-auto-delete exchange. Spring AMQP can declare these beans on the broker via `RabbitAdmin` when the application connects. If the broker already has an exchange with the same name but a **different type** (for example, direct), declaration will fail; check infrastructure configuration first.

### 4.2. Producer sending headers with `RabbitTemplate`

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderHeadersPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderHeadersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId,
                        String format,
                        String country,
                        String priority,
                        String customerTier) {
        rabbitTemplate.convertAndSend(
                "orders.by-header",
                "", // Routing key is not used for headers exchange routing.
                orderId,
                message -> {
                    var props = message.getMessageProperties();
                    props.setHeader("format", format);
                    props.setHeader("country", country);
                    props.setHeader("priority", priority);
                    props.setHeader("customerTier", customerTier);
                    return message;
                });
    }
}
~~~

`convertAndSend(exchange, routingKey, body, messagePostProcessor)` converts the body into an AMQP message and then allows enriching headers before publishing. Here `""` is just an illustrative empty routing key. Replacing it with another string **does not change the headers exchange routing outcome**.

To publish four sample messages, you can use a `CommandLineRunner` **in a lab environment only**:

~~~java
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderHeadersDemoRunner {

    @Bean
    CommandLineRunner publishDemo(OrderHeadersPublisher publisher) {
        return args -> {
            publisher.publish("ORD-1001", "pdf",  "VN", "LOW",  "STANDARD");
            publisher.publish("ORD-1002", "json", "VN", "HIGH", "STANDARD");
            publisher.publish("ORD-1003", "pdf",  "VN", "HIGH", "VIP");
            publisher.publish("ORD-1004", "pdf",  "SG", "LOW",  "STANDARD");
        };
    }
}
~~~

Because the runner sends on application startup, every restart re-publishes those messages. Once you finish practicing, remove or disable the runner and replace it with publishing triggered by real business actions.

### 4.3. Consumers reading from the two queues

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderHeadersListeners {
    private static final Logger log =
            LoggerFactory.getLogger(OrderHeadersListeners.class);

    @RabbitListener(queues = "orders.pdf-vn")
    public void onPdfVn(String orderId,
                        @Header("format") String format,
                        @Header("country") String country) {
        log.info("PDF_VN order={} format={} country={}",
                orderId, format, country);
    }

    @RabbitListener(queues = "orders.important")
    public void onImportant(String orderId) {
        log.info("IMPORTANT order={}", orderId);
    }
}
~~~

The two listeners handle two independent workflows. In **Spring AMQP listener container's** `acknowledge-mode: auto`, messages are normally acknowledged after the listener method returns successfully. **This is not** the RabbitMQ broker's immediate auto-ack on delivery; if a listener throws an exception, check configuration for reject/requeue/retry behavior.

## 5. Routing result table

With the configured bindings:

| Message | format | country | priority | customerTier | `orders.pdf-vn` (`all`) | `orders.important` (`any`) |
|---|---|---|---|---|---|---|
| ORD-1001 | pdf | VN | LOW | STANDARD | **Yes** | No |
| ORD-1002 | json | VN | HIGH | STANDARD | No | **Yes** |
| ORD-1003 | pdf | VN | HIGH | VIP | **Yes** | **Yes** |
| ORD-1004 | pdf | SG | LOW | STANDARD | No | No |
| ORD-1005 | pdf | VN | LOW | VIP | **Yes** | **Yes** |
| ORD-1006 | pdf | vn | LOW | STANDARD | No | No |

Explanation:

1. **ORD-1001:** satisfies `format=pdf` **and** `country=VN`, so it goes to the PDF-VN queue.
2. **ORD-1002:** not a PDF, but has `priority=HIGH`, so it goes to the important queue.
3. **ORD-1003:** satisfies both `all` and `any`, so **each queue** receives a copy.
4. **ORD-1004:** fails the `country` condition and is neither HIGH nor VIP, so it goes to neither queue.
5. **ORD-1005:** `priority=LOW`, yet `customerTier=VIP` is enough for `any`.
6. **ORD-1006:** `"vn"` differs from `"VN"`; normalize values if business rules are case-insensitive.

**Distinguish two duplication cases:** when two **different queues** have matching bindings, each queue gets a copy. When two **consumers share one queue**, they typically split messages rather than each consumer getting every message. When two **bindings point to the same queue** and both match, the message is still not duplicated inside that queue.

## 6. Combining multiple complex conditions

Suppose you need a queue `orders.special` to receive orders matching:

~~~text
(format=pdf AND country=VN)
         OR
(priority=HIGH AND customerTier=VIP)
~~~

You cannot express that exact expression with a single `x-match=any` binding because `any` ORs **individual** conditions. Instead, create **two `all` bindings both pointing to `orders.special`**:

~~~java
@Bean
Binding specialForPdfVn(Queue specialQueue, HeadersExchange orderHeadersExchange) {
    return BindingBuilder.bind(specialQueue)
            .to(orderHeadersExchange)
            .whereAll(Map.of("format", "pdf", "country", "VN"))
            .match();
}

@Bean
Binding specialForHighVip(Queue specialQueue, HeadersExchange orderHeadersExchange) {
    return BindingBuilder.bind(specialQueue)
            .to(orderHeadersExchange)
            .whereAll(Map.of("priority", "HIGH", "customerTier", "VIP"))
            .match();
}
~~~

In this extended example, you also need to declare the corresponding `specialQueue` bean, such as `QueueBuilder.durable("orders.special").build()`. A message matching both bindings does not create two copies in the same queue.

If you need even more complex conditions (numeric comparisons, DB lookups, or deeply nested AND/OR groups), consider filtering at the application layer or redesigning the message contract rather than turning the exchange into a business rules engine.

## 7. Observing in RabbitMQ Management

With the RabbitMQ Management plugin enabled (usually accessible at `http://localhost:15672`), you can verify as follows:

1. Start RabbitMQ and Spring Boot; ensure the application declares the queues, exchange, and bindings cleanly.
2. Open **Exchanges → orders.by-header**; verify the exchange type is **headers**.
3. Under bindings, verify `orders.pdf-vn` has `x-match=all`, `format=pdf`, `country=VN`; and `orders.important` has `x-match=any`, `priority=HIGH`, `customerTier=VIP`.
4. Open **Queues and Streams** (or **Queues**) to inspect both queues. While consumers are active, messages may be processed and ACKed before the UI refreshes.
5. Read the logs of both listeners when the runner sends the four messages. Expected result: 1001 appears in PDF_VN; 1002 in IMPORTANT; 1003 in both; 1004 in neither listener.
6. If you want to observe queued message counts, stop the **consumers** while keeping the **producer and RabbitMQ** running, re-send messages, and watch the Ready counter on each queue. With a sample app sharing runner and listeners, split them into two apps or toggle listener containers separately; stopping the entire app also stops the producer.

| Metric | Meaning in a queue |
|---|---|
| **Ready** | Messages waiting to be delivered to a consumer |
| **Unacked** | Messages delivered but not yet acknowledged to the broker |
| **Total** | Sum of Ready and Unacked at the time of inspection |
| **Consumers** | Number of consumers currently registered on the queue |

Management does not retain history of every processed message; ACKed messages generally leave the queue. The **Get messages** action can alter message state or ACK them depending on options, so prefer metrics and logs when you only want to observe.

## 8. Common errors

| Symptom | Likely cause | How to resolve |
|---|---|---|
| No messages are routed | Message headers do not match bindings | Review all key/value pairs and `x-match` |
| `all` always fails even though one header matches | Another condition is wrong or missing | Check **every** required header |
| `any` lets too many messages through | A single matching condition suffices | Consider `all` or adjust the binding design |
| Changing routing key produces no change | HeadersExchange ignores the routing key | Change headers or switch to a suitable direct/topic exchange |
| JSON body has the target field, yet queue receives nothing | Missing corresponding AMQP header | Set headers via `MessagePostProcessor` or a suitable converter |
| Values look identical, yet still fail to match | Casing, numeric vs. string type, or encoding mismatch | Standardize header schema; log actual values and types |
| Exchange/queue is not declared | Missing permissions, wrong vhost, or name collision with different exchange type | Check startup logs and Management UI; verify resources on the right vhost |
| Queue has Ready messages, yet nothing is consumed | No consumers or listener throwing errors | Check Consumers, Connections, logs, and listener config |
| Message reaches both queues, yet one side's business logic fails | The two consumers process independently | Track processing state per branch; add retry/DLQ where needed |

### Unroutable messages

If no binding matches and no fallback routing is configured, the message may be dropped by the broker as **unroutable**. `RabbitTemplate.convertAndSend(...)` finishing without an error **does not prove** the message entered the target queue.

- **Publisher confirms**: confirm that the broker processed the publication under the confirm mechanism; they do not prove consumers completed business logic.
- **Mandatory + publisher returns**: notify the producer of unroutable messages when applicable.
- **Consumer ack**: confirms message delivery on the consumer side per configuration; cannot substitute for durable business state updates.

Do not conflate these three signals into a single end-to-end guarantee.

## 9. Routing and reliability in asynchronous processing

`HeadersExchange` **only solves destination selection**. A Spring AMQP system still needs to design:

- **Durability / persistence:** durable exchanges and queues, persistent message storage, and proper broker settings. A durable queue alone does not guarantee zero message loss.
- **Bounded retries:** handle transient consumer failures without creating infinite requeue loops.
- **Dead-lettering (DLX/DLQ):** route unprocessable messages to a dedicated investigation stream; this is a separate topology and does not appear automatically when declaring a headers exchange.
- **Idempotency:** consumers must tolerate message redelivery. Use `eventId` or a business key to prevent duplicate processing.
- **Transactions:** database writes and message publishing do not automatically form an atomic transaction; the **transactional outbox** pattern is often helpful.
- **Observability:** monitor publish confirms/returns, Ready/Unacked counts, consumer rates, DLQs, and logs carrying `eventId` and correlation IDs.

For example, suppose a message routes to both queues: the PDF consumer succeeds while the priority consumer fails. The exchange doing its job **does not mean the overall business workflow succeeded**. Final status must be tracked per branch with appropriate retry or compensation mechanisms.

## 10. Comparing exchange choices

| Exchange type | Routing condition | When to consider |
|---|---|---|
| **DirectExchange** | Exact routing key | One event or task type tied to an explicit key |
| **TopicExchange** | Routing key patterns with `*`, `#` | Hierarchical event naming such as `order.created.eu` |
| **FanoutExchange** | No filtering by routing key or headers | Broadcasting the same event to all bound queues |
| **HeadersExchange** | Matching AMQP headers with `all` or `any` | Classifying across multiple independent metadata attributes |

If a single simple key suffices, a direct or topic exchange is usually easier to trace. Choose a headers exchange when routing information **already exists as metadata**, follows consistent naming and typing conventions, and maps cleanly to simple AND/OR business rules.

## 11. Self-check

Given two bindings:

~~~text
orders.pdf-vn    : all(format=pdf, country=VN)
orders.important : any(priority=HIGH, customerTier=VIP)
~~~

**Question 1.** Where does a message with `format=pdf`, `country=VN`, `priority=LOW`, `customerTier=VIP` go?

**Answer:** both queues. The `all` binding matches because both format and country match; the `any` binding matches because of VIP.

**Question 2.** Where does a message with `format=pdf` and `priority=HIGH`, but **missing country**, go?

**Answer:** only `orders.important`. The `all` binding fails because `country=VN` is missing; the `any` binding succeeds because of HIGH.

**Question 3.** Does adding `country=VN` inside the JSON body without adding the AMQP header `country` make the `all` binding match?

**Answer:** no. HeadersExchange reads message headers, not fields inside the body.

**Question 4.** If a message matches both queues, does that mean both listeners completed business processing successfully?

**Answer:** no. Routing to a queue, consumer ACK, and business completion are separate milestones.

**Question 5.** Why does changing the routing key to `orders.pdf` not send a header-missing message into `orders.pdf-vn`?

**Answer:** a headers exchange ignores the routing key when choosing queues; the binding headers must match.

## 12. Takeaways

- **`HeadersExchange`** routes based on the **AMQP headers** table and binding arguments, without reading the JSON body or inspecting the routing key.
- **`x-match: all` = AND**, **`x-match: any` = OR** across header conditions. In Spring AMQP, these correspond to `whereAll(...).match()` and `whereAny(...).match()`.
- A single message can reach multiple queues if multiple bindings match; multiple consumers on the same queue generally share messages among themselves.
- Correct routing is only one step in a reliable system; you still need to design confirms/returns, ACKs, retries/DLQs, idempotency, transactions, and observability.

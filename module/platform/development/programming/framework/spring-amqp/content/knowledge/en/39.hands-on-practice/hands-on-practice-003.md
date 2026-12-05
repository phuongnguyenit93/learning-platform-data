# Sending Versioned JSON and Consuming from Another Application

In an asynchronous system, a Java service cannot assume that every consumer runs **the same code version, the same Java classes, or deploys at the same time**. The orders application may already emit `OrderPlaced` version 2 while the billing application is still reading version 1 messages sitting in RabbitMQ. If the producer renames a field, changes currency units, or relies on class names in the `__TypeId__` header, deserialization can fail even though the connection, exchange, queue, and binding are all configured properly.

This **hands-on practice** lesson belongs to the **SPRING_AMQP** module: build **two independent Spring Boot applications**, use `RabbitTemplate` to send **UTF-8 JSON with `schemaVersion`**, route via a RabbitMQ direct exchange, and have another application's `@RabbitListener` receive, validate, process, and record the outcome. We will observe the happy path, a compatible schema evolution, an unsupported message, inspect the dead-letter queue (DLQ), and add publisher confirms, idempotency, and contract tests.

**Demonstrable outcome:** two separate Spring Boot processes, sharing no runtime DTO classes, still exchange a shared JSON contract and the consumer knows precisely which version it processed.

## 1. Learning Outcomes and Acceptance Criteria

After this lab, you can:

1. Design a **schema-versioned event envelope** independent of Java package/class names.
2. Start local RabbitMQ and declare exchanges, queues, bindings, a dead-letter exchange, and a DLQ.
3. Build the **`orders-producer`** app sending JSON via `RabbitTemplate` with `contentType=application/json`, `messageId`, and publisher confirms.
4. Build the **`billing-consumer`** app receiving raw `Message` via `@RabbitListener`, parsing JSON, validating `eventType`/`schemaVersion`, and handling v1/v2.
5. Distinguish **valid JSON/contract**, **unsupported message**, **transient business error**, and **delivery failure**.
6. Verify a message routed from application A to application B rather than an in-JVM method call.
7. Explain how to prevent message loss or duplicate processing during retries, DLQ handling, consumer redelivery, or staggered producer/consumer rollouts.

| Criterion | Required Evidence |
| --- | --- |
| Independent producer and consumer | Two applications/processes, two HTTP ports, two separate packages/sources |
| Versioned JSON | Body contains `eventType`, `schemaVersion`, `eventId`, `occurredAt`, `payload` |
| Version 1 understood | Consumer records v1 payload and lookup result by `eventId` |
| Version 2 understood | Consumer also records `customerTier` without breaking v1 |
| Unsupported schema controlled | Message is rejected without hot requeue; routed to DLQ when properly configured |
| Clear routing | Exchange/binding/queue exist; producer confirms/returns work |
| End-to-end verification | Not just seeing `send()` return, but querying the outcome on the consumer |

## 2. Two-Application Architecture

```mermaid
flowchart LR
    U["HTTP client / curl"] --> P["orders-producer<br/>Spring Boot :8081"]
    P -->|"RabbitTemplate.send<br/>JSON + schemaVersion"| X["lab.orders.events<br/>direct exchange"]
    X -->|"order.placed"| Q["lab.billing.order-placed<br/>durable queue"]
    Q -->|"@RabbitListener"| C["billing-consumer<br/>Spring Boot :8082"]
    C --> S["BillingStore<br/>eventId → ProcessedOrder"]
    C -->|"Reject, requeue=false"| DLX["lab.billing.dlx"]
    DLX --> DLQ["lab.billing.order-placed.dlq"]
    U -->|"GET /billing/orders/{eventId}"| C
```

**Lab Topology Conventions:**

| Component | Name | Role |
| --- | --- | --- |
| Main exchange | `lab.orders.events` | Direct exchange, durable |
| Routing key | `order.placed` | Order placed event |
| Main queue | `lab.billing.order-placed` | Durable queue owned by Billing |
| Dead-letter exchange | `lab.billing.dlx` | Receives messages rejected with `requeue=false` |
| Dead-letter routing key | `order.placed.invalid` | Separates error route |
| Dead-letter queue | `lab.billing.order-placed.dlq` | Holds unprocessable messages |
| Producer API | `localhost:8081` | Sends test events |
| Consumer query API | `localhost:8082` | Observes business outcome |

**Scope:** AMQP **0-9-1** with `spring-boot-starter-amqp`, `RabbitTemplate`, and traditional `@RabbitListener` containers. Do not confuse with the RabbitMQ AMQP 1.0 `RabbitAmqpTemplate` branch or native Stream protocol.

The topology belongs to **Billing**, because it owns the receiving queue; Orders only knows the exchange and routing key per the contract. In production, topology declaration can be delegated to IaC/operators, provided ownership is agreed upon.

## 3. JSON Contract: Version Lives in the Body, Not the Class Name

The `OrderPlaced` event contract has two parts:

- **Envelope:** metadata sufficient for logical routing, tracing, identification, and version selection.
- **Payload:** business data for that version.

### 3.1. Version v1

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "b8a90f18-c38a-48e5-8570-82c3843f64f1",
  "occurredAt": "2026-11-26T02:00:00Z",
  "payload": {
    "orderId": "order-1042",
    "totalMinor": 259900,
    "currency": "VND"
  }
}
```

Here, `totalMinor` is an integer in the smallest currency unit per the agreed contract. **Do not use `double` for monetary amounts**: in Java, consider `long`, `BigDecimal`, and explicit scale/rounding rules defined by the contract. For VND, `259900` means 259,900 VND; for currencies with decimal subdivisions, both sides must agree on the minor-unit convention.

### 3.2. Version v2: Additive Change

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "eventId": "17f17990-89a3-4163-a676-e3d16726a0ce",
  "occurredAt": "2026-11-26T02:01:00Z",
  "payload": {
    "orderId": "order-1043",
    "totalMinor": 349900,
    "currency": "VND",
    "customerTier": "GOLD"
  }
}
```

**Preserved:** `eventType`, types of `orderId`, `totalMinor`, `currency`, meaning of `eventId`, and currency unit. **Added:** `customerTier`. The v2 consumer in this lesson supports both v1 (defaulting tier to `STANDARD`) and v2 (reading tier), allowing the consumer to deploy before the producer.

**Why not use `__TypeId__=com.shop.orders.dto.OrderPlaced` as the contract?** Billing does not necessarily have that class, might be written in Python/Go, and has a different deployment lifecycle. A Java class name is an internal implementation detail, **not a cross-service schema identifier**.

### 3.3. Per-Field Contract

| Field | JSON Type | Required | Rule |
| --- | --- | --- | --- |
| `eventType` | String | Yes | Equals `OrderPlaced` |
| `schemaVersion` | Integer | Yes | Only 1 or 2 in the current consumer version |
| `eventId` | String | Yes | Unique ID for **one business event**, unchanged on retry |
| `occurredAt` | String | Yes | ISO-8601 UTC, e.g. `2026-11-26T02:00:00Z` |
| `payload.orderId` | String | Yes | Non-blank order ID |
| `payload.totalMinor` | Integer | Yes | Positive integer following the currency unit rule |
| `payload.currency` | String | Yes | Three-letter uppercase currency code |
| `payload.customerTier` | String | Yes in V2; absent in V1 | Demo values `STANDARD`/`GOLD`; production needs enum/policy |

The version is **part of the body visible to every consumer**. A `schema-id` header can be added for tracing/schema registry if required, but avoid **two sources of truth**: if a header says v1 while the body says v2, the consumer must reject or follow an explicit error rule rather than guessing.

## 4. Environment and Structure of the Two Applications

**Illustrative baseline:** Java 21, Spring Boot **3.5.x** (Spring AMQP 3.x, Jackson 2), and RabbitMQ **4.1** in a container. Pick an **actively supported 3.5.x patch** from Spring Initializr/your project BOM; do not mix incompatible Spring AMQP/Jackson versions manually. If using Spring Boot 4.x, check the converter/Jackson 3 notes in Section 11.

Create **two separate Spring Boot projects**:

```text
json-schema-lab/                    # Learning directory only
  orders-producer/
    pom.xml
    src/main/java/dev/lab/orders/
      OrdersProducerApplication.java
      OrderEventsPublisher.java
      DemoOrdersController.java
    src/main/resources/application.yml

  billing-consumer/
    pom.xml
    src/main/java/dev/lab/billing/
      BillingConsumerApplication.java
      BillingTopology.java
      BillingOrderListener.java
      ProcessedOrder.java
      BillingStore.java
      BillingQueryController.java
    src/main/resources/application.yml
```

For **both projects** in Spring Initializr, choose `Spring for RabbitMQ`, `Spring Web`, and `Spring Boot Test`. Core dependencies managed by Initializr/BOM:

```xml
<!-- Both applications: place dependencies in each project's pom.xml. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

In Boot 3.x, `spring-boot-starter-web` provides Jackson 2 for `com.fasterxml.jackson.databind.ObjectMapper`. This lesson intentionally avoids a **shared Java DTO jar** between the two apps; what is shared is the **JSON schema contract** and compatibility rules, not code.

### 4.1. Running RabbitMQ Locally

Docker example (for local lab only; never use demo passwords in production):

```bash
docker run -d --name rabbit-schema-lab \
  -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=lab \
  -e RABBITMQ_DEFAULT_PASS=lab-dev-only \
  rabbitmq:4.1-management

# Watch broker startup. Uses the demo user/password above.
docker logs rabbit-schema-lab
```

Management UI: `http://localhost:15672`, credentials `lab` / `lab-dev-only`. Port `5672` is **plaintext** AMQP for the local lab; port `15672` is HTTP Management, **not** the port for `RabbitTemplate` publishing. Sample credentials are only for the test container. In staging/production, externalize secrets, enforce vhost permissions, and require TLS per organizational policy.

If RabbitMQ is already running on the machine or ports are occupied, change the port mappings and update both applications. On Docker Desktop, ensure the container finishes starting before the listener declares queues.

## 5. Application B: Billing Owns Exchange, Queue, Binding, and DLQ

We build the **consumer application first** so the topology is ready when Orders publishes.

### 5.1. Application Entry Point

```java
// billing-consumer/src/main/java/dev/lab/billing/BillingConsumerApplication.java
package dev.lab.billing;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BillingConsumerApplication {
    public static void main(String[] args) {
        SpringApplication.run(BillingConsumerApplication.class, args);
    }
}
```

### 5.2. Billing Connection Configuration

```yaml
# billing-consumer/src/main/resources/application.yml
server:
  port: 8082

spring:
  application:
    name: billing-consumer
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: ${LAB_RABBIT_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        prefetch: 5
        # In the lab, unprocessable errors go to DLQ instead of hot requeue.
        default-requeue-rejected: false
```

Before running, set `LAB_RABBIT_PASSWORD=lab-dev-only` in the terminal starting the app. In real deployments, never leave passwords in command history, repositories, or images; use a secret manager/volume and TLS.

**`acknowledge-mode=auto` in a Spring container does not mean broker "auto-ack"**: the container ACKs when the listener completes normally according to its semantics; errors trigger reject/nack per the error handler and `default-requeue-rejected`. Broker `autoAck=true`/`AcknowledgeMode.NONE` is a different mode and must not be used when reliable business completion is required.

### 5.3. Topology with Dead-Lettering

```java
// billing-consumer/src/main/java/dev/lab/billing/BillingTopology.java
package dev.lab.billing;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {
    public static final String EXCHANGE = "lab.orders.events";
    public static final String ROUTING_KEY = "order.placed";
    public static final String QUEUE = "lab.billing.order-placed";
    public static final String DLX = "lab.billing.dlx";
    public static final String DLQ = "lab.billing.order-placed.dlq";
    public static final String DLQ_KEY = "order.placed.invalid";

    @Bean("ordersEventsExchange")
    DirectExchange ordersEventsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean("billingDlx")
    DirectExchange billingDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean("billingQueue")
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DLQ_KEY)
                .build();
    }

    @Bean("billingDlq")
    Queue billingDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersToBilling(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("ordersEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }

    @Bean
    Binding billingDeadLetterBinding(
            @Qualifier("billingDlq") Queue queue,
            @Qualifier("billingDlx") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DLQ_KEY);
    }
}
```

Spring Boot normally auto-configures `RabbitAdmin` (when `spring.rabbitmq.dynamic=true`) and uses `Exchange`, `Queue`, and `Binding` beans to declare the topology when a suitable connection opens. If the broker already has a queue with the same name and different arguments, redeclaring can fail with `406 PRECONDITION_FAILED`; never delete a queue with backlog as a "quick fix".

**Why should only one app manage topology?** Two apps declaring the same exchange with different arguments can conflict. In production, IaC/operators can own topology while runtime service accounts receive only `write` on exchanges or `read` on queues per role.

## 6. Application B: Receiving JSON and Selecting a Parser by schemaVersion

Billing does not need the producer's `dev.lab.orders.OrderPlaced` class. It receives a **raw AMQP `Message`** and parses JSON with Jackson according to the contract.

### 6.1. Storing Results for the Lab

To inspect outcomes over HTTP, we use a thread-safe in-memory store. **This is illustrative only; it does not survive restarts and does not replace database-backed idempotency.**

```java
// billing-consumer/src/main/java/dev/lab/billing/ProcessedOrder.java
package dev.lab.billing;

public record ProcessedOrder(
        String eventId,
        String orderId,
        long totalMinor,
        String currency,
        String customerTier,
        int schemaVersion) {}
```

```java
// billing-consumer/src/main/java/dev/lab/billing/BillingStore.java
package dev.lab.billing;

import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class BillingStore {
    private final ConcurrentMap<String, ProcessedOrder> processed =
            new ConcurrentHashMap<>();

    public boolean applyOnce(ProcessedOrder order) {
        // putIfAbsent is atomic within this JVM; demos idempotency.
        return processed.putIfAbsent(order.eventId(), order) == null;
    }

    public Optional<ProcessedOrder> find(String eventId) {
        return Optional.ofNullable(processed.get(eventId));
    }
}
```

**In production**, replace `ConcurrentHashMap` with a `processed_events`/`inbox` table having a unique constraint on `(consumer_name, event_id)`, writing the marker and business side effect **inside the same transaction**. Across multiple pods, an in-memory store neither synchronizes across pods nor prevents duplicates after restarts.

### 6.2. Parser + Schema-Validating Listener

```java
// billing-consumer/src/main/java/dev/lab/billing/BillingOrderListener.java
package dev.lab.billing;

import java.io.IOException;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Locale;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    private final ObjectMapper mapper;
    private final BillingStore store;

    public BillingOrderListener(ObjectMapper mapper, BillingStore store) {
        this.mapper = mapper;
        this.store = store;
    }

    @RabbitListener(
        id = "billing-order-placed",
        queues = BillingTopology.QUEUE)
    public void onOrderPlaced(Message message) {
        try {
            ProcessedOrder order = parse(message);
            boolean first = store.applyOnce(order);

            System.out.printf(
                "eventId=%s schemaVersion=%d orderId=%s tier=%s outcome=%s%n",
                order.eventId(),
                order.schemaVersion(),
                order.orderId(),
                order.customerTier(),
                first ? "APPLIED" : "DUPLICATE_SKIPPED");
        }
        catch (IOException | IllegalArgumentException
               | DateTimeParseException ex) {
            // Payload/contract errors are permanent errors in this lab.
            // Container rejects/nacks with requeue=false; with DLX -> DLQ.
            throw new AmqpRejectAndDontRequeueException(
                "Unsupported or invalid OrderPlaced JSON", ex);
        }
    }

    private ProcessedOrder parse(Message message) throws IOException {
        String type = message.getMessageProperties().getContentType();
        if (type == null ||
                !type.split(";", 2)[0].trim()
                     .equalsIgnoreCase("application/json")) {
            throw new IllegalArgumentException("Expected application/json");
        }

        String encoding = message.getMessageProperties().getContentEncoding();
        if (encoding != null &&
                !encoding.toUpperCase(Locale.ROOT).equals("UTF-8")) {
            throw new IllegalArgumentException("Only UTF-8 supported");
        }

        JsonNode root = mapper.readTree(message.getBody());
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        String eventType = requiredText(root, "eventType");
        if (!eventType.equals("OrderPlaced")) {
            throw new IllegalArgumentException("Unexpected eventType");
        }

        JsonNode versionNode = root.path("schemaVersion");
        if (!versionNode.isIntegralNumber() ||
                !versionNode.canConvertToInt()) {
            throw new IllegalArgumentException("schemaVersion must be int");
        }
        int version = versionNode.intValue();
        if (version != 1 && version != 2) {
            throw new IllegalArgumentException(
                "Unsupported schemaVersion: " + version);
        }

        String eventId = requiredText(root, "eventId");
        String messageId =
                message.getMessageProperties().getMessageId();
        if (messageId != null && !messageId.equals(eventId)) {
            throw new IllegalArgumentException(
                "messageId and eventId disagree");
        }

        // Validate timestamp independent of host timezone.
        Instant.parse(requiredText(root, "occurredAt"));

        JsonNode payload = root.path("payload");
        if (!payload.isObject()) {
            throw new IllegalArgumentException("payload must be object");
        }
        String orderId = requiredText(payload, "orderId");
        String currency = requiredText(payload, "currency");
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }

        JsonNode total = payload.path("totalMinor");
        if (!total.isIntegralNumber() || !total.canConvertToLong()
                || total.longValue() <= 0) {
            throw new IllegalArgumentException(
                "totalMinor must be a positive integer");
        }

        // V1 lacks customerTier; V2 adds this field.
        String tier = version == 1
                ? "STANDARD"
                : requiredText(payload, "customerTier");

        return new ProcessedOrder(
                eventId, orderId, total.longValue(), currency,
                tier, version);
    }

    private static String requiredText(JsonNode node, String field) {
        JsonNode value = node.path(field);
        if (!value.isTextual() || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                "Required text field missing: " + field);
        }
        return value.asText();
    }
}
```

**Compilation note:** `Instant.parse(...)` can throw `DateTimeParseException` (a subclass of `DateTimeException`, **not** `IllegalArgumentException`), so it is listed explicitly in the multi-catch. `ObjectMapper.readTree(byte[])` can throw `IOException`; the sample classifies these parse/validation failures as invalid-schema messages in the lab.

**Error handling note:** `AmqpRejectAndDontRequeueException` requests no requeue for this message; with a proper DLX/DLQ, the broker moves it to the dead-letter route. Not every failure is an "invalid schema": database timeouts, unavailable downstreams, or expired credentials require **bounded retries with backoff** and separating transient from permanent failures. The lab intentionally uses an in-memory store to clarify the flow before adding DB/retry mechanics.

### 6.3. HTTP API to Query Consumer Results

```java
// billing-consumer/src/main/java/dev/lab/billing/BillingQueryController.java
package dev.lab.billing;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/billing/orders")
public class BillingQueryController {
    private final BillingStore store;

    public BillingQueryController(BillingStore store) {
        this.store = store;
    }

    @GetMapping("/{eventId}")
    public ResponseEntity<ProcessedOrder> find(
            @PathVariable String eventId) {
        return store.find(eventId)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

This API is solely to **verify the lab state**. In production, never expose endpoints returning event/order data without authentication and authorization. Once the consumer processes v1 or v2, querying by `eventId` should return the expected `schemaVersion`, `customerTier`, and amount.

## 7. Application A: Orders Publishes Contract-Compliant JSON

The producer application **does not import any Billing DTO class**, and Billing does not import any Orders class. Both sides share an explicitly versioned **JSON structure**.

### 7.1. Entry Point and Connection Configuration

```java
// orders-producer/src/main/java/dev/lab/orders/OrdersProducerApplication.java
package dev.lab.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersProducerApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersProducerApplication.class, args);
    }
}
```

```yaml
# orders-producer/src/main/resources/application.yml
server:
  port: 8081

spring:
  application:
    name: orders-producer
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: ${LAB_RABBIT_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Three signals to distinguish:**

- `RabbitTemplate.send(...)` does not throw: the client-side send call executed, **not proving** the consumer received it.
- Publisher confirm **ACK**: the broker handled the publish attempt under confirm semantics, **not proving** the message reached a target queue when unroutable.
- With `mandatory=true` and publisher returns, `basic.return` arrives if the message cannot route to any queue; check **both confirm and return**.

### 7.2. Building JSON with Jackson, Sending Raw AMQP Message

```java
// orders-producer/src/main/java/dev/lab/orders/OrderEventsPublisher.java
package dev.lab.orders;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventsPublisher {
    private static final String EXCHANGE = "lab.orders.events";
    private static final String ROUTING_KEY = "order.placed";

    private final RabbitTemplate template;
    private final ObjectMapper mapper;

    public OrderEventsPublisher(RabbitTemplate template,
                                ObjectMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public String publish(int version, String orderId,
                          long totalMinor, String currency)
            throws Exception {
        if (version != 1 && version != 2) {
            throw new IllegalArgumentException(
                "Producer only supports schema 1 and 2");
        }

        String eventId = UUID.randomUUID().toString();
        ObjectNode payload = mapper.createObjectNode();
        payload.put("orderId", orderId);
        payload.put("totalMinor", totalMinor);
        payload.put("currency", currency);
        if (version == 2) {
            payload.put("customerTier", "GOLD");
        }

        ObjectNode envelope = mapper.createObjectNode();
        envelope.put("eventType", "OrderPlaced");
        envelope.put("schemaVersion", version);
        envelope.put("eventId", eventId);
        envelope.put("occurredAt", Instant.now().toString());
        envelope.set("payload", payload);

        byte[] jsonBytes = mapper.writeValueAsBytes(envelope);
        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(eventId);

        Message message = new Message(jsonBytes, properties);
        CorrelationData correlation = new CorrelationData(eventId);

        // Send JSON bytes: no __TypeId__ coupling to a Java class.
        template.send(EXCHANGE, ROUTING_KEY, message, correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Message unroutable, eventId=" + eventId);
        }
        return eventId;
    }
}
```

**Points to note in the demo:**

1. `writeValueAsBytes` creates UTF-8 JSON; Spring does not send a Java-serialized object.
2. `contentType=application/json` declares how to interpret the body; `contentEncoding=UTF-8` avoids encoding assumptions.
3. `messageId=eventId` helps with tracing, while the business `eventId` in the body is the contract.
4. `PERSISTENT` + a durable queue provide broker-conditional durability, **not a substitute for publisher confirms**.
5. `CorrelationData` correlates confirm/return outcomes to the publish attempt without sending the producer's Java class name.
6. Calling `get(10, TimeUnit.SECONDS)` only simplifies the lab. In high-throughput systems, use async confirms/outbox instead of blocking an HTTP thread per event.

**On confirm timeout:** the outcome is **UNKNOWN**; the broker may already have received the message. Use a transactional outbox and retry with **the same eventId**, rather than generating a new eventId when re-sending the same event. For fully asynchronous handling, the API should return `202 Accepted` **after committing the outbox write**, while a dispatcher tracks confirms separately. The lab pattern only demonstrates direct publishing.

### 7.3. HTTP API for Testing Publishes from the Terminal

```java
// orders-producer/src/main/java/dev/lab/orders/DemoOrdersController.java
package dev.lab.orders;

import java.util.Map;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo")
public class DemoOrdersController {
    private final OrderEventsPublisher publisher;

    public DemoOrdersController(OrderEventsPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/orders")
    public ResponseEntity<Map<String, Object>> publish(
            @RequestParam(defaultValue = "1") int schemaVersion)
            throws Exception {
        String orderId = "order-" + UUID.randomUUID();
        String eventId = publisher.publish(
                schemaVersion, orderId, 259900L, "VND");

        return ResponseEntity.accepted().body(Map.of(
                "eventId", eventId,
                "orderId", orderId,
                "schemaVersion", schemaVersion,
                "publish", "BROKER_CONFIRMED_NOT_BUSINESS_COMPLETED"));
    }
}
```

HTTP `202 Accepted` here does **not** mean Billing created an invoice; it only signals that the producer received a confirm and saw no return for that publish. The client must query `/billing/orders/{eventId}` to observe the outcome in the **other application**.

## 8. Running End-to-End and Observing Two Processes

Keep RabbitMQ running; then open **two separate terminals**, each with the `LAB_RABBIT_PASSWORD` environment variable set for the local lab.

```bash
# Terminal 1: start the consumer first so it declares the topology.
cd billing-consumer
export LAB_RABBIT_PASSWORD='lab-dev-only'
./mvnw spring-boot:run
```

```bash
# Terminal 2: start the producer.
cd orders-producer
export LAB_RABBIT_PASSWORD='lab-dev-only'
./mvnw spring-boot:run
```

On Windows PowerShell, set `$env:LAB_RABBIT_PASSWORD = 'lab-dev-only'` and run `.\mvnw.cmd spring-boot:run` in each project. If you are not using Maven wrapper, use an installed Maven binary. These commands are **for learner practice**, not for operating on production resources.

### 8.1. Sending a v1 Event

```bash
curl -X POST "http://localhost:8081/demo/orders?schemaVersion=1"
```

Example response:

```json
{
  "eventId": "110b10ee-52db-4d92-8d32-acb8775fe28f",
  "orderId": "order-4c3a35d0-d1a4-4724-b477-b4f86c45b102",
  "schemaVersion": 1,
  "publish": "BROKER_CONFIRMED_NOT_BUSINESS_COMPLETED"
}
```

In Billing's logs you should see a line similar to (actual values vary):

```text
eventId=110b10ee-52db-4d92-8d32-acb8775fe28f schemaVersion=1 orderId=order-4c3a35d0-d1a4-4724-b477-b4f86c45b102 tier=STANDARD outcome=APPLIED
```

Then:

```bash
curl "http://localhost:8082/billing/orders/110b10ee-52db-4d92-8d32-acb8775fe28f"
```

The response includes `schemaVersion: 1` and `customerTier: "STANDARD"`. If querying Billing immediately after sending returns HTTP 404, the listener may **not have processed it yet**; retry the GET request with a bounded timeout instead of sleeping a fixed duration and assuming 404 means a lost message.

### 8.2. Sending a v2 Event

```bash
curl -X POST "http://localhost:8081/demo/orders?schemaVersion=2"
```

Grab the new `eventId` from the response and query Billing similarly. Expect `schemaVersion=2` and `customerTier="GOLD"`. Both v1 and v2 traverse **the same exchange, routing key, and queue**, while the consumer selects its logic based on **`schemaVersion`**.

| Scenario | Producer JSON | Consumer Result |
| --- | --- | --- |
| V1 | Omits `customerTier` | `tier=STANDARD` |
| V2 | Includes `customerTier=GOLD` | `tier=GOLD` |
| Producer called with version 3 | Demo API rejects before publish | No new message |
| Version 99 message published directly in a **test** | JSON body version 99 | Consumer rejects → DLQ per config |

### 8.3. Inspecting the Broker

In the Management UI, verify:

- Exchanges tab shows `lab.orders.events` and `lab.billing.dlx`.
- Queues tab shows `lab.billing.order-placed` and `lab.billing.order-placed.dlq`.
- Binding `order.placed` connects the main exchange to the main queue.
- Consumer count on the main queue is 1 (per lab configuration).
- When the consumer processes quickly, `messages_ready` may remain 0 whenever observed; **this is not an error**.

You can also inspect status from inside the container:

```bash
docker exec rabbit-schema-lab \
  rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

Do not treat `Get messages` on a production queue as a harmless read-only operation: it can affect delivery state. In this lab you may inspect dummy data, but still understand the tool's ACK/requeue modes.

## 9. Why Use Raw Message Instead of an Automatic JSON Converter?

Spring AMQP can convert Java objects to JSON and back via `MessageConverter`. However, when producer and consumer belong to **two independent codebases**, a converter using `__TypeId__` with the producer's **fully qualified class name** can cause the consumer not to find the class or couple it to implementation details.

In this lesson we use:

```text
Producer:
  ObjectMapper -> UTF-8 JSON bytes
  MessageProperties.contentType = application/json
  RabbitTemplate.send(exchange, key, Message, CorrelationData)

RabbitMQ:
  Routes/stores bytes and properties strictly per AMQP.

Consumer:
  @RabbitListener(Message)
  ObjectMapper.readTree(message.getBody())
  switch schemaVersion -> validation/handling.
```

Both sides do not need an identical `OrderPlacedEvent` Java class. This also makes it easy to migrate a consumer to Go, Python, or Node.js: they only need the shared JSON contract, not Spring class metadata.

### 9.1. When Should You Use JacksonJsonMessageConverter?

If both sides share a **clear contract model and controlled type mapping**, you can use:

- **Spring AMQP 3.x / Spring Boot 3.x:** `Jackson2JsonMessageConverter` (Jackson 2).
- **Spring AMQP 4.x / Spring Boot 4.x:** `JacksonJsonMessageConverter` (Jackson 3); Jackson 2 APIs are deprecated for removal.

Example **for Spring AMQP 3.x only**:

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
Jackson2JsonMessageConverter jsonMessageConverter() {
    return new Jackson2JsonMessageConverter();
}
```

Spring Boot can wire a `MessageConverter` bean into `RabbitTemplate`/listener containers by default depending on configuration. With `@RabbitListener` taking a **concrete DTO**, Spring AMQP can infer the type from the method parameter and prefer it over the type header. Still, **do not rely on this behavior as a cross-service contract** when abstract/interface types, type hierarchies, or untrusted inputs are involved.

**Deserialization security:** never enable unconditional "trust all packages" for external messages; restrict type mappings/trusted packages to your contract. Never send Java-serialized objects instead of JSON just for convenience. In this lesson, an explicit parser and an allowlist for `eventType`/`schemaVersion` avoid relying on class names from message headers.

## 10. Schema Evolution: Rollout Order Determines Compatibility

With independently deployed applications, "v2 adds a field" is not enough to call a migration safe. You must answer whether **new producer → old consumer** and **old producer → new consumer** both work.

| Version Pair | Works? | Condition |
| --- | --- | --- |
| Producer v1 → Consumer v1 | Yes | Same v1 contract |
| Producer v1 → Consumer v2 | **Yes in this lab** | Consumer v2 still parses v1 and assigns default tier |
| Producer v2 → Consumer v2 | Yes | Consumer understands `customerTier` |
| Producer v2 → Consumer v1 | **Depends** | Consumer v1 must ignore new JSON fields; strict `additionalProperties=false` may reject |
| Producer v3 changes money structure → Consumer v2 | **No** without support | Requires an adapter, new route/version, or rollout barrier |

### 10.1. Expand → Migrate → Contract Strategy

1. **Expand consumer:** deploy the new Billing capable of reading both schema 1 and 2 while the producer still sends v1.
2. **Migrate producer:** switch Orders to emit v2; monitor v1/v2 ratios, deserialization errors, backlog, and DLQ.
3. **Maintain a compatibility window:** v1 events remaining in queues, retry queues, DLQ, outbox, or undergoing replay must still be readable.
4. **Contract:** remove v1 support only after inventorying and proving no v1 emitters/replays remain, or an adapter/migration is in place.

**Do not delete v1 handling immediately when the producer defaults to v2.** A durable queue may still hold messages produced days earlier; future DLQ replays may also carry the old schema.

### 10.2. Usually Compatible vs. Breaking Changes

| Change | Potentially Compatible? | Caution |
| --- | --- | --- |
| Add optional field | Usually yes | Old consumers must ignore unknown fields |
| Add new field with a default | Conditionally yes | New consumers reading old messages must apply a valid business default |
| Add enum value | Conditionally yes | Old consumers may reject unknown values |
| Rename field | **Usually breaking** | Requires a dual-field/adapter period or new version |
| Change `totalMinor` to decimal `total` | **Breaking** | Differs in name, type, and currency unit |
| Change `eventType` | **Breaking** for old dispatchers | Use versioned routing/event type or run in parallel |
| Remove required field | **Breaking** for old consumers | Deploy supporting consumers first |
| Change `eventId` on every retry | Not a schema change, yet **breaks idempotency** | Keep a stable event ID |

Actual compatibility also depends on **JSON validators**, deserialization strictness, defaults, enum handling, and business rules. When using JSON Schema, explicitly define `required`, `additionalProperties`, `integer` vs. `number`, timestamp format, and semantic version.

## 11. Language-Independent JSON Schema Beyond Java DTOs

When multiple teams/languages participate, store **JSON Schema contracts** in a schema registry or contract repository managed, reviewed, and tested in CI. Condensed example using **JSON Schema Draft 2020-12**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://contracts.example.invalid/order-placed/1",
  "type": "object",
  "required": [
    "eventType", "schemaVersion", "eventId",
    "occurredAt", "payload"
  ],
  "properties": {
    "eventType": { "const": "OrderPlaced" },
    "schemaVersion": { "const": 1 },
    "eventId": { "type": "string", "minLength": 1 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "payload": {
      "type": "object",
      "required": ["orderId", "totalMinor", "currency"],
      "properties": {
        "orderId": { "type": "string", "minLength": 1 },
        "totalMinor": {
          "type": "integer",
          "minimum": 1
        },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

The `contracts.example.invalid` URL in `$id` is **an illustrative identifier only, not a reachable endpoint**. V1 permits extra payload fields so old consumers tolerate additive changes, though application code must still choose not to trust unrecognized fields.

Schema v2 can keep most of the definition, update `schemaVersion` to `const: 2`, and add `customerTier` to `payload.properties` and `required` **specifically for v2**. Do not just change `$id` and forget to bump the version `const`. When strict guarantees are needed, use a schema registry and cross-version CI tests rather than guessing runtime settings.

### 11.1. How Should Versions Be Defined?

The simple approach in this lab is an **incrementing integer**. There is no universal rule forcing `schemaVersion=2` for every additive field; organizations may choose semantic versioning `"1.1.0"`, schema registry IDs, or an equivalent mapping.

What matters is:

- The ID has stable semantics, is documented, and is tested.
- The consumer knows **which versions it supports**.
- The producer never emits a new structure under **the same version with changed semantics**.
- There is a handling and observability path for unsupported versions.

## 12. Handling Invalid Messages and the Dead-Letter Queue

In the lab, messages with invalid JSON/`contentType`, wrong `eventType`, or `schemaVersion=99` cause the listener to throw `AmqpRejectAndDontRequeueException`. When the queue has a properly configured DLX and binding, the broker routes messages rejected with `requeue=false` to `lab.billing.order-placed.dlq`.

```mermaid
flowchart TD
    Q["Primary queue"] --> L{"Billing listener<br/>parse + validate"}
    L -->|"Valid V1 / V2"| DB["Apply once<br/>billing store"]
    DB --> ACK["Container ACK"]
    L -->|"Invalid JSON / unsupported version"| R["Reject, requeue=false"]
    R --> DX["DLX + binding"]
    DX --> DLQ["Dead-letter queue"]
```

### 12.1. Manually Creating an Unsupported-Version Message

Only in the **local RabbitMQ Management UI**, open exchange `lab.orders.events` and publish a message:

- Routing key: `order.placed`.
- Content type: `application/json` (under properties).
- JSON payload:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 99,
  "eventId": "event-unsupported-lab-99",
  "occurredAt": "2026-11-26T02:02:00Z",
  "payload": {
    "orderId": "order-unsupported",
    "totalMinor": 100,
    "currency": "VND"
  }
}
```

Watch the message enter the main queue and **move to the DLQ** once the listener rejects it. If the Management UI fails to set `content_type` properly, the listener will reject due to content type as well; distinguish **content type errors** from **schema version errors** using categorized logs and property tests.

**Never test this on a production broker:** a bad test message can create DLQ noise, trigger alerts, or disrupt real pipelines. In production, use an isolated sandbox queue/test vhost.

### 12.2. A DLQ Is Not the End of Responsibility

A message landing in the DLQ does not mean the business action is complete. Establish a policy:

1. Record `eventId`, `schemaVersion`, failure reason, and `x-death` metadata (if present), **without logging full sensitive data**.
2. Separate **poison messages** (permanent schema/validation issues) from **transient failures** (DB/network).
3. Once a consumer is upgraded to support the version, replay messages in a controlled manner while preserving `eventId`.
4. Enforce idempotency during replay since an event might have already been processed via another path.
5. Monitor DLQ age, depth, and replay outcomes; never just leave messages sitting forever.

RabbitMQ dead-lettering has differing conditions and guarantees depending on queue type and configuration. Never treat a DLX as an "end-to-end zero-loss transaction"; for critical business flows, maintain an outbox/inbox and reconciliation.

## 13. When the New Producer Sends Before the Consumer Is Ready

In this lesson, the consumer starts **before the producer** to declare the topology. If Orders runs before exchange `lab.orders.events` exists, publishing to a missing exchange can cause a **channel exception `404 NOT_FOUND`**. When the exchange exists but **no matching binding exists yet**, the message is unroutable; publisher confirm **ACK** may still arrive while `mandatory=true` triggers a protocol return.

| Situation | Observable Signal | Appropriate Action |
| --- | --- | --- |
| RabbitMQ not started | Connection refused/timeout | Check broker, host/port/network; do not retry infinitely |
| Exchange missing | Channel `404 NOT_FOUND` | Provision topology before starting producer |
| Exchange exists, binding missing | `basic.return` when mandatory + confirm ACK | Fix binding/routing key; do not treat confirm as business success |
| Queue exists, consumer not running | Ready backlog grows | Start consumer; messages wait if queue is durable without TTL/overflow |
| Consumer running, schema unsupported | Reject/DLQ | Upgrade consumer/adapter; replay carefully |
| Consumer reads yet no outcome appears | Business exception, rollback, retry, or store failure | Check transactions/idempotency, not just queue depth |

**Deployment order takeaway:** provision topology and deploy consumers supporting **both old + new** schemas first; only then let producers emit the new schema. This **consumer-first evolution** rule is generally safe for non-breaking changes.

## 14. Automated Testing: Avoid Fixed Thread.sleep Calls

Testing two independent applications should cover multiple levels:

| Test Level | Goal | Needs Real RabbitMQ? |
| --- | --- | --- |
| Parser unit test | JSON v1/v2/invalid → parsed or rejected | No |
| Contract test | JSON Schema v1/v2, backward/forward compatibility | No, if validating schemas only |
| Consumer integration test | Message bytes through queue to `@RabbitListener` and output | Yes; test RabbitMQ/Testcontainers |
| Two-service end-to-end | Orders REST → RabbitMQ → Billing REST/DB | Yes, both services running independently |
| Reliability test | Missing binding, reconnect, redelivery, DLQ, idempotency | Yes, isolated environment |

### 14.1. Waiting Conditionally for Outcomes

In JUnit tests or a separate test harness, use Awaitility:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

// When the integration test has access to Billing's store or HTTP client:
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(150))
    .untilAsserted(() ->
        assertThat(billingClient.getOrder(eventId))
            .extracting(ProcessedOrderView::schemaVersion)
            .isEqualTo(2));
```

`billingClient` and `ProcessedOrderView` are **your own test adapters**, not framework classes. When writing cross-project integration tests, call HTTP `/billing/orders/{eventId}` and assert on the JSON response using a test HTTP client instead of importing `dev.lab.billing.ProcessedOrder`.

**Never use `Thread.sleep(2000)` and assert immediately**: CI may run slowly before the message is processed. Bounded timeouts + business outcome assertions finish early when fast and fail diagnostically when slow.

### 14.2. Minimum Contract Test Matrix

| Input | Expected | Failure Prevented |
| --- | --- | --- |
| Valid V1, missing `customerTier` | Processed, tier `STANDARD` | New consumer breaking old data |
| Valid V2, with `customerTier=GOLD` | Processed, tier `GOLD` | Ignoring new field |
| Version 99 | Reject → DLQ | Misinterpreting an unsupported version |
| Malformed JSON | Reject → DLQ | Infinite retries on parse errors |
| Invalid `eventType` | Reject → DLQ | Consumer handling wrong event type |
| `totalMinor` as string `"259900"` | Reject | Silent coercion altering contract |
| `totalMinor` negative or zero | Reject | Breaking business invariants |
| AMQP `messageId` differs from body `eventId` | Reject | Inconsistent tracing/idempotency |
| Same `eventId` twice | One side effect in the same store | Duplicates within one JVM |
| Producer publishes to exchange without binding | Return detected | Assuming "Publish ACK = reached queue" |
| Consumer restarts after commit before ACK | Redelivered yet business not duplicated | Gap between transaction and acknowledgement |

With the in-memory demo store, duplicate tests **only prove a single JVM instance**. Production requires a DB unique constraint and multi-instance/restart integration tests to verify durable idempotency.

## 15. Production: Outbox, Inbox, and Reliable Delivery

This lab publishes directly from REST for simplicity. Real systems face these risks:

1. Orders commits to DB then crashes **before** publishing the event.
2. Orders publishes, the broker receives it, **confirm is lost** → producer retries and creates a duplicate.
3. Billing commits to DB then crashes **before** ACK → RabbitMQ redelivers the same event.
4. Billing hits a permanent parsing error → message enters DLQ and needs contract-level handling.
5. Billing processes one `eventId` twice across two pods if idempotency is only in-memory.

```mermaid
sequenceDiagram
    participant O as Orders DB / Outbox
    participant P as Outbox dispatcher
    participant R as RabbitMQ
    participant B as Billing consumer
    participant D as Billing DB / Inbox
    O->>O: Commit order + outbox eventId=E1
    P->>R: Publish E1, JSON schemaVersion=2
    R-->>P: Publisher confirm ACK
    P->>O: Mark outbox dispatched
    R->>B: Deliver E1
    B->>D: Transaction: inbox E1 + invoice
    D-->>B: COMMIT
    B-->>R: Consumer ACK
    Note over B,R: If ACK is lost, E1 may be redelivered
    R->>B: Redeliver E1
    B->>D: Inbox E1 already present → skip side effect
    B-->>R: ACK
```

**Transactional outbox:** write the event to an outbox table **in the same transaction** as the order change. A dispatcher publishes to RabbitMQ and marks the row after an appropriate confirm outcome; on UNKNOWN, retry with the same `eventId`.

**Transactional inbox/idempotency:** within a single transaction, insert a marker keyed by `(consumerName, eventId)` with a unique constraint, then create the invoice or update state. On redelivery, if the marker already exists, skip the second side effect. Handle transaction concurrency properly (never an unlocked `SELECT` followed by `INSERT`).

**ACK:** with Spring listener `AcknowledgeMode.AUTO`, let exceptions propagate when a transaction fails. With `MANUAL`, ACK **after commit** on the matching channel/delivery tag; never ACK before confirming the business outcome. Neither producer confirms nor consumer ACKs **provide exactly-once processing by themselves** across DB and RabbitMQ.

### 15.1. Separating Retry Layers

| Failure | Appropriate Mitigation |
| --- | --- |
| Malformed JSON, unsupported version | No hot requeue; quarantine/DLQ, fix contract |
| Transient database timeout | Bounded retry with exponential backoff/jitter, then DLQ/quarantine |
| Unknown publisher confirm | Outbox retry with same `eventId`, consumer idempotency |
| Missing queue/exchange | Fix topology, permissions, and routing before replaying |
| Consumer crash after commit | Expected redelivery; inbox/unique business key protects side effect |
| DLQ replay after new consumer deploy | Preserve original `eventId` and `schemaVersion`, audit reprocessing |

**Warning:** setting `default-requeue-rejected=false` in the demo sends errors straight to the DLQ, which in production **does not mean every error should be dead-lettered on the first try**. Build intentional retry/backoff policies before declaring terminal errors.

## 16. Observability and Diagnostics Across Two Applications

An incident where "Orders sent it, Billing didn't receive it" needs at least these sources:

| Source | What to Collect | Limitations |
| --- | --- | --- |
| Orders logs/outbox | `eventId`, `schemaVersion`, routing key, confirm ACK/NACK/UNKNOWN, returns | Does not prove Billing committed |
| RabbitMQ | Exchange/bindings, queue ready/unacked, consumers, redeliveries, DLQ | Broker does not know Billing's DB result |
| Billing logs/DB | Listener ID, event ID, schema version, validation/commit/duplicate, exceptions | "Received" does not equal ACK |
| Metrics/tracing | Publish/ack rates, listener failures, latency, trace propagation | Sampling cannot prove an event is absent |

Example structured log pattern:

```text
orders-producer  event=PUBLISH_ATTEMPT eventId=E1 schemaVersion=2
orders-producer  event=PUBLISH_CONFIRMED eventId=E1 ack=true
billing-consumer event=DELIVERY_RECEIVED eventId=E1 schemaVersion=2
billing-consumer event=BUSINESS_APPLIED eventId=E1 orderId=O1
```

Never put `eventId`/`orderId` or JSON payloads into Prometheus labels; they have unbounded cardinality and may expose sensitive information. Keep event IDs in logs/traces per policy, and keep metric tags at `service`, `queue`, `schemaVersion`, `outcome` granularity.

**When the consumer is not receiving:** check whether the queue has consumers, whether the binding key matches, whether `spring.rabbitmq.host/port/virtual-host` point to the same broker, and whether `ACCESS_REFUSED` or `404 NOT_FOUND` occurred. Never raise concurrency, disable TLS, or purge queues before identifying the root cause.

## 17. Extension Exercises: From Lab to Operational Contract

### Exercise 1 — Consumer-First Deployment

Keep Orders emitting v1 only; deploy Billing supporting v1/v2; prove v1 still processes cleanly. Then enable Orders v2. Document the compatibility matrix and how to roll back the producer without losing in-flight messages.

### Exercise 2 — Adding an Optional Field

Add `salesChannel` to v2 without changing existing field types. Have the v2 consumer ignore it when absent and use it when present. Test both schemas. Evaluate whether a v1 consumer is configured to reject unknown fields.

### Exercise 3 — Breaking Change

Suppose v3 replaces `totalMinor` with `amount: { "value": "259900", "currency": "VND" }`. Do not blindly decode v3 as v2. Design a v3 parser/adapter or a versioned routing key/queue; assess the impact on existing v1/v2 messages in queues/DLQs.

### Exercise 4 — Consuming in Another Language

Write a small consumer in Python/Go/Node.js subscribing to the same queue **in a test environment**. Running alongside Billing makes them **competing consumers**, so each message goes to **one** consumer rather than fanning out to both. If each application needs every event, create **a separate queue per application** bound to the exchange/routing key.

Acceptance requires the new consumer to parse the JSON contract without depending on Java `__TypeId__`. Test ACKs, DLQ, content type, and schema versions just like Billing.

### Exercise 5 — Building a CI Test Pipeline

Use Testcontainers RabbitMQ to:

1. Boot a sandbox broker.
2. Provision topology and start the test consumer.
3. Publish v1 and v2 JSON fixtures.
4. Wait for business state using Awaitility instead of `Thread.sleep`.
5. Inject an invalid version and verify the DLQ holds the expected event ID.
6. Send a duplicate `eventId` and assert only one DB side effect occurs.
7. Drop the connection on the commit–ACK boundary to test redelivery.

**Never claim "tests pass" without running them.** When executing the lab, capture actual test output/CI logs and verify against the criteria in Section 1.

## 18. Checklist Before Exposing a Contract Across Services

| Question | Criterion |
| --- | --- |
| Does JSON have explicit ID/version? | `eventType`, `schemaVersion`, stable `eventId` |
| Can the consumer read older in-flight versions? | Fixture tests and a backward-compatibility window exist |
| Any cross-service reliance on Java `__TypeId__`? | No, or type mapping is strictly contract-controlled |
| Does the producer set `contentType`/encoding properly? | `application/json`, UTF-8 |
| Are amount/currency semantics stable? | No silent unit/type changes, no binary floating point |
| Is the contract tested independently? | JSON Schema/consumer-driven contract + integration tests |
| Who owns exchanges/queues/bindings? | Clear ownership; no conflicting redeclarations across versions |
| Are confirms/returns distinguished from business completion? | Yes; outbox/inbox used where high reliability is needed |
| Where do unsupported-version errors go? | DLQ/quarantine with an owner and replay policy |
| Are infinite poison-message requeues prevented? | Error classification and backoff are configured |
| Does the consumer have durable idempotency? | DB unique constraint + transaction, not just in-memory |
| Are v1/v2 ratios and DLQ depth monitored? | Valid logs/metrics without excessive label cardinality |
| Are rollout and rollback strategies defined? | Consumer-first, preserving support for older messages |
| Can a third consuming application be added? | Dedicated queue/binding when fan-out is needed |

**Conclusion:** cross-application messaging with RabbitMQ should rely on a **versioned JSON contract**, not Java class names or simultaneous deployment schedules. `RabbitTemplate` and `@RabbitListener` handle sending and receiving, while **`schemaVersion`, contract validation, publisher confirms/returns, ACKs, idempotency, DLQs, and rollout discipline** determine compatibility and end-to-end reliability. Once you can run two separate applications, send both v1 and v2, and verify outcomes by `eventId`, you have mastered the core of this lab.

## 19. Self-Check Questions

1. Why should two services not use a fully qualified Java class name in `__TypeId__` as a public event contract?
2. What are the distinct roles of `eventType`, `schemaVersion`, and `eventId` in the JSON envelope?
3. Why should `totalMinor` be an integer rather than a `double`? What must be agreed upon when changing currency?
4. When Billing v2 receives a v1 event missing `customerTier`, how does it assign a default without distorting business meaning?
5. When can adding a field to JSON still break an old consumer even if existing fields do not change?
6. Does `RabbitTemplate.send` returning normally and receiving a publisher confirm ACK prove Billing created an invoice?
7. If the exchange exists but the `order.placed` binding is missing, what does `mandatory=true` reveal?
8. Why does `@RabbitListener(Message)` with `ObjectMapper.readTree` avoid direct coupling to the producer's Java package?
9. Which identifiers must a v99 message in the DLQ retain so it can be replayed after the consumer is upgraded?
10. Why does sharing one queue across two consumer apps differ from creating two queues bound to the same exchange?
11. Should you deploy producer v2 or consumer v2 first for an additive schema change?
12. Why shouldn't v1 parsing logic be removed immediately once the producer defaults to v2?
13. When Billing commits to the DB then loses its connection before ACK, what can happen and why is idempotency needed?
14. Which duplicate scenarios does a `ConcurrentHashMap` store protect against? Which scenarios does it **not** protect against?
15. Contrast invalid JSON, unsupported schema, and database timeout errors with respect to retries and DLQs.
16. What minimum tests must pass before allowing a third system to consume the same contract?

## References

- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): `RabbitTemplate`, `RabbitAdmin`, and RabbitMQ configuration in Boot 3.5.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): JSON conversion, inferred types, `__TypeId__`, and Jackson 2/3 converter changes.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): how `@RabbitListener` selects target types and converts method arguments.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declaring exchanges, queues, and bindings with Spring `RabbitAdmin`.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): `CorrelationData`, `mandatory`, confirms, and returns.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): routing, direct exchanges, queue bindings, and unroutable messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm boundaries, ACKs, redelivery, and at-least-once delivery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, `requeue=false`, and reliability boundaries.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declarations, durability, and topology management.
- [JSON Schema — Specification](https://json-schema.org/specification): language-independent contract specification and compatibility testing.
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): real broker for integration tests.
- [Awaitility — Usage Guide](https://github.com/awaitility/awaitility/wiki/Usage): bounded conditional assertions for asynchronous workflows.

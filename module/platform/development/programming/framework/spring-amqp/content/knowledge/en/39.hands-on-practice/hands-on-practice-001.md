# Building a Producer/Consumer with Spring-Declared Topology

## 1. Objectives and Deliverables After the Lab

The lesson **"Building a Producer/Consumer with Spring-Declared Topology"** belongs to the **Hands-On Practice** chapter of the **`SPRING_AMQP`** module. We will build a small Spring Boot application simulating an order creation flow:

1. An HTTP client calls `POST /lab/orders` with `orderId` and the total amount.
2. The **Producer** converts the request into an `OrderCreated` JSON event, attaches `eventId`, and publishes it using `RabbitTemplate`.
3. **Spring** declares a direct exchange, a durable work queue, a dead-letter exchange, a DLQ, and two bindings through a `Declarables` bean.
4. RabbitMQ routes messages based on **exchange + routing key**.
5. The **Consumer** uses `@RabbitListener`, reads the JSON, validates the contract, and performs a simulated business side effect.
6. If the handler succeeds, the listener container ACKs; if the handler fails, the broker dead-letters the message according to configuration.
7. Run tests covering the normal flow, wrong routing key, poison message, duplicates, and connection failures.

The expected outcome is **a lab that can be bootstrapped from a new project**, containing producer/consumer code, Spring-owned topology configuration, and verification steps in the RabbitMQ Management UI.

> **Version Scope:** Examples use **Java 17, Spring Boot 3.5.x, and Spring AMQP 3.x**, on the **AMQP 0-9-1** protocol. For Spring Boot 4.x/Spring AMQP 4.x, some dependencies and converter APIs change; consult the documentation for your exact version before applying the templates as-is. The following examples run in a **lab environment**, not a production configuration.

### Lab Architecture

```mermaid
flowchart LR
    HTTP["POST /lab/orders"] --> PROD["OrderPublisher<br/>RabbitTemplate"]
    PROD -->|"routing key: order.created"| X["lab.orders.events.x<br/>direct exchange"]
    X -->|"binding: order.created"| Q["lab.orders.created.q<br/>durable work queue"]
    Q --> CONS["@RabbitListener<br/>OrderConsumer"]
    CONS --> PROCESS["LabOrderProcessor<br/>idempotency in memory"]
    CONS -->|"reject, no requeue"| DLX["lab.orders.dead.x"]
    DLX -->|"order.created.failed"| DLQ["lab.orders.created.dlq"]
```

**Deliverables to verify:**

| Item | When Successful |
| --- | --- |
| HTTP | Valid request returns `202 Accepted` and `eventId` after broker publisher confirm |
| Producer | Message has UTF-8 JSON body, `contentType=application/json`, `messageId=eventId` |
| Exchange | Direct exchange `lab.orders.events.x`, durable |
| Work queue | `lab.orders.created.q`, durable, with DLX and exact binding |
| Consumer | Event processing log appears and data shows up in `GET /lab/processed` |
| DLQ | Events whose `orderId` starts with `FAIL-` appear in `lab.orders.created.dlq` |
| Negative routing | Publishing with a routing key different from the binding is detected via **publisher return** |
| Duplicate | The same `eventId` is delivered twice, but the lab processor counts only **one** side effect |

## 2. Concepts to Understand Before Running

| Concept | Role in the Lab | Misconception to Avoid |
| --- | --- | --- |
| **Producer** | Creates messages and publishes to an exchange using `RabbitTemplate` | The producer does not publish directly to every consumer |
| **Direct exchange** | Matches the routing key exactly against the binding key | An exchange does not store messages like a queue |
| **Queue** | Holds deliveries for consumers; a durable queue recovers metadata across restarts | `durable=true` does not by itself guarantee every message reached the queue |
| **Binding** | Connects an exchange to a queue with a routing key | Creating a queue does not automatically route all keys into it |
| **Consumer** | Pulls deliveries from a queue via `@RabbitListener` | Two consumers on the same queue **compete** for deliveries rather than receiving two copies |
| **Consumer ACK** | Confirms a message has been processed so the broker removes it from the queue | Publisher confirm is not consumer ACK |
| **Publisher confirm** | Broker confirms the publish has been handled | Confirm ACK does not prove a database side effect has committed |
| **Publisher return** | Reports an unroutable message when `mandatory=true` | An unroutable message can still receive a broker confirm ACK |
| **DLX/DLQ** | Routes rejected/expired messages to a place for investigation | Having a DLX without a target binding can still lose messages |
| **`eventId`** | Identity of a logical event for duplicate checking | `deliveryTag` is not a substitute for an idempotency key |

With a **direct exchange**, routing key `order.created` only reaches a queue whose binding key is **exactly equal to** `order.created`; key `order.cancelled` **does not** pass through that binding.

## 3. Preparing the Lab Environment

Requirements:

- JDK 17+ and a Gradle wrapper compatible with the chosen Spring Boot version.
- Docker Desktop/Engine with permission to run containers (or an equivalent test RabbitMQ instance).
- Curl or Postman to call the HTTP API.
- Ports **5672** for AMQP, **15672** for the RabbitMQ Management UI, and **8080** for Spring Boot must be free.

### 3.1. Running RabbitMQ

In a terminal with Docker:

```bash
docker run -d \
  --name spring-amqp-lab \
  -p 5672:5672 \
  -p 15672:15672 \
  rabbitmq:4-management
```

Open the Management UI:

```text
URL:      http://localhost:15672
Username: guest
Password: guest
Virtual host: /
```

This is the default account for **localhost connections in the lab**. RabbitMQ restricts the `guest` user from remote access by default. **Do not** expose these test ports/credentials to the Internet or use them in production.

Check the container:

```bash
docker ps --filter name=spring-amqp-lab
docker logs spring-amqp-lab
```

**Do not manually create exchanges/queues before the Spring declaration step.** The goal of this lab is to let `RabbitAdmin` read Spring beans and declare the topology.

### 3.2. Initializing Spring Boot

You can use [Spring Initializr](https://start.spring.io/), choosing:

```text
Project:       Gradle - Groovy
Language:      Java
Spring Boot:   3.5.x (a patch release supported by your project)
Java:          17
Group:         com.example
Artifact:      spring-amqp-lab
Dependencies:  Spring for RabbitMQ, Spring Web
```

If generating from Spring Initializr, keep the plugin/BOM versions provided by Initializr. Required dependencies:

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
    testImplementation 'org.awaitility:awaitility'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}
```

Dependencies **omit explicit versions** so the Spring Boot BOM manages them. The Testcontainers example below uses **Testcontainers 1.x** with the `org.testcontainers.containers.RabbitMQContainer` package; if your project selects Testcontainers 2.x, check the new artifact/package names in its documentation before copying the tests.

### 3.3. Project Structure

```text
spring-amqp-lab/
  build.gradle
  src/
    main/
      java/com/example/lab/
        AmqpLabApplication.java
        LabTopology.java
        OrderCreated.java
        OrderPublisher.java
        OrderConsumer.java
        LabOrderProcessor.java
        OrderApi.java
      resources/
        application.yml
    test/
      java/com/example/lab/
        OrderMessagingTest.java
```

All Java files below share the `com.example.lab` package and should be placed in the exact paths shown above.

## 4. Configuring the Application and Connection

In `src/main/resources/application.yml`:

```yaml
server:
  port: 8080

spring:
  application:
    name: spring-amqp-lab
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBIT_USER:guest}
    password: ${RABBIT_PASSWORD:guest}
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 1
        prefetch: 5
        default-requeue-rejected: false

logging:
  level:
    com.example.lab: INFO
```

Meaning of commonly confused settings:

- `spring.rabbitmq.*` creates/configures connections to **RabbitMQ AMQP 0-9-1**. Do not use the same property names for a different AMQP 1.0 client.
- `publisher-confirm-type=correlated` allows waiting on `CorrelationData.getFuture()` per publish.
- `publisher-returns=true` and `template.mandatory=true` are required to detect **unroutable** publishes.
- `acknowledge-mode=auto` means **Spring automatically ACKs after the listener method succeeds**; this differs from RabbitMQ `autoAck=true` or `AcknowledgeMode.NONE`.
- `default-requeue-rejected=false` in the lab causes listener exceptions to result in **reject without requeue**, allowing the broker to route the message to the DLX. This is **not a retry policy for transient errors**; we will add retry later.
- `prefetch=5` allows up to a few outstanding deliveries on a consumer; it does not mean each message runs on its own thread.

**Note:** Spring Boot auto-configures `ConnectionFactory`, `RabbitTemplate`, and `AmqpAdmin` when the AMQP starter and matching auto-configuration conditions are present. If you define multiple `ConnectionFactory`/`RabbitAdmin` instances manually or disable auto-declaration, you must explicitly configure which beans are allowed to declare topology; the lab snippets assume **one** broker and **one** primary configuration.

## 5. Starting the Spring Boot Application

`AmqpLabApplication.java`:

```java
package com.example.lab;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@EnableRabbit
public class AmqpLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(AmqpLabApplication.class, args);
    }
}
```

`@SpringBootApplication` scans beans in package `com.example.lab` and its subpackages; `@EnableRabbit` explicitly enables listener endpoint registration. In modern Spring Boot applications, listener support may already be activated by auto-configuration, but keeping the annotation visible is helpful in a hands-on lab.

## 6. Declaring Exchange, Queue, and Binding **with Spring**

This is the core step. Do not declare resources manually in the Management UI: create a Spring `Declarables` bean containing `DirectExchange`, `Queue`, and `Binding` objects.

`LabTopology.java`:

```java
package com.example.lab;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabTopology {

    public static final String EVENTS_EXCHANGE = "lab.orders.events.x";
    public static final String WORK_QUEUE = "lab.orders.created.q";
    public static final String WORK_ROUTING_KEY = "order.created";
    public static final String DEAD_EXCHANGE = "lab.orders.dead.x";
    public static final String DEAD_QUEUE = "lab.orders.created.dlq";
    public static final String DEAD_ROUTING_KEY = "order.created.failed";

    @Bean
    public Declarables orderTopology() {
        DirectExchange events = new DirectExchange(
                EVENTS_EXCHANGE, true, false);
        DirectExchange dead = new DirectExchange(
                DEAD_EXCHANGE, true, false);

        Queue work = QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_ROUTING_KEY)
                .build();
        Queue parking = QueueBuilder.durable(DEAD_QUEUE).build();

        return new Declarables(
                events,
                dead,
                work,
                parking,
                BindingBuilder.bind(work)
                        .to(events).with(WORK_ROUTING_KEY),
                BindingBuilder.bind(parking)
                        .to(dead).with(DEAD_ROUTING_KEY)
        );
    }
}
```

### 6.1. What Happens When the Application Connects to the Broker?

`RabbitAdmin` discovers the `Declarable` objects inside the `Declarables` bean. When the RabbitMQ connection is established and auto-declaration is enabled, it sends AMQP commands to:

1. Declare direct exchange `lab.orders.events.x` with `durable=true`.
2. Declare direct exchange `lab.orders.dead.x`.
3. Declare queue `lab.orders.created.q`, durable, with two arguments: `x-dead-letter-exchange` and `x-dead-letter-routing-key`.
4. Declare queue `lab.orders.created.dlq`, durable.
5. Bind the work queue to the main exchange with key `order.created`.
6. Bind the DLQ to the dead exchange with key `order.created.failed`.

```mermaid
sequenceDiagram
    participant S as Spring application context
    participant A as RabbitAdmin
    participant R as RabbitMQ
    S->>A: Discover Declarables bean
    A->>R: exchange.declare events + dead
    A->>R: queue.declare work + DLQ
    A->>R: queue.bind routing keys
    R-->>A: Declarations accepted
    Note over S,R: Topology already exists before<br/>sending/receiving messages begins
```

**Idempotency of declarations:** Declaring the same name with **equivalent properties** is normally safe across application restarts. However, if an existing queue is `classic` and the app redeclares it as `quorum`, or changes a DLX argument in the queue bean, RabbitMQ may return `406 PRECONDITION_FAILED - inequivalent arg` and close the channel. **Do not delete a queue containing data** to hide a configuration error; plan topology changes properly.

### 6.2. How to Verify the Topology in the Management UI

After the application starts:

- Go to **Exchanges**: both `lab.orders.events.x` and `lab.orders.dead.x` have type `direct`.
- Go to **Queues and Streams**: `lab.orders.created.q` and `lab.orders.created.dlq` exist.
- Open the work queue to verify arguments `x-dead-letter-exchange=lab.orders.dead.x` and `x-dead-letter-routing-key=order.created.failed`.
- Open the **Bindings** section: `order.created` connects the events exchange → work queue, and `order.created.failed` connects the dead exchange → DLQ.

If resources do not appear, check the RabbitMQ connection, vhost, `configure` permissions, `RabbitAdmin` startup/auto-declare settings, and declaration error logs. Simply seeing the queue is **not enough** to prove the binding is correct; you must test an actual publish.

## 7. Defining a Transport-Independent Message Contract

We use UTF-8 JSON with a stable ID so both Spring AMQP and consumers in other languages can read it.

`OrderCreated.java`:

```java
package com.example.lab;

public record OrderCreated(
        String eventId,
        String orderId,
        long totalMinorUnits,
        int schemaVersion,
        String occurredAt
) {}
```

Example message:

```json
{
  "eventId": "evt-703ba7b1",
  "orderId": "ORD-42",
  "totalMinorUnits": 150000,
  "schemaVersion": 1,
  "occurredAt": "2026-11-26T10:30:00Z"
}
```

`totalMinorUnits` is the **smallest currency unit** per the lab contract, not a floating-point `double`; when using VND, clarify how the application models currency units. `occurredAt` is ISO-8601 UTC. Each logical event has one `eventId`; if republishing the same event after a timeout, **do not generate a new eventId**.

We use `ObjectMapper.writeValueAsBytes` to build the JSON body instead of relying on Java serialization or the `__TypeId__` header. `contentType`, encoding, and `messageId` metadata are set explicitly via `MessageProperties`.

## 8. Writing a Producer with RabbitTemplate and Publisher Confirms

`OrderPublisher.java`:

```java
package com.example.lab;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public String publish(String orderId, long totalMinorUnits)
            throws Exception {
        String eventId = UUID.randomUUID().toString();
        OrderCreated event = new OrderCreated(
                eventId,
                orderId,
                totalMinorUnits,
                1,
                Instant.now().toString()
        );

        byte[] body = objectMapper.writeValueAsBytes(event);
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("UTF-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(eventId);
        props.setCorrelationId(orderId);
        props.setHeader("x-event-type", "OrderCreated");

        Message message = new Message(body, props);
        CorrelationData attempt =
                new CorrelationData("publish-" + eventId);

        rabbitTemplate.send(
                LabTopology.EVENTS_EXCHANGE,
                LabTopology.WORK_ROUTING_KEY,
                message,
                attempt
        );

        // Lab waits synchronously for confirm to demonstrate the broker acceptance boundary.
        // Production should handle async confirms/bounded in-flight publishes.
        CorrelationData.Confirm confirm =
                attempt.getFuture().get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK: " + confirm.getReason());
        }
        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                    "Message unroutable: "
                    + attempt.getReturned().getReplyText());
        }
        return eventId;
    }
}
```

### Why Not Just Call `rabbitTemplate.convertAndSend(...)`?

`convertAndSend(...)` is very convenient when using a `MessageConverter`, such as a Jackson JSON converter. In the lab, however, we intentionally make the pipeline explicit:

```text
business event
    ↓ ObjectMapper.writeValueAsBytes
byte[] body + MessageProperties
    ↓ RabbitTemplate.send(exchange, routingKey, message, correlationData)
RabbitMQ exchange → queue via binding
```

This lets learners directly inspect the body, charset, delivery mode, `messageId`, and correlation for publisher confirms. `CorrelationData.id` **identifies the publish attempt**, not AMQP `MessageProperties.correlationId`.

**Important Note:** `RabbitTemplate.send(...)` can return before the publisher confirm arrives. The producer above explicitly waits on `CorrelationData.getFuture()` and checks `getReturned()`. `confirm.isAck()` means the broker handled the publish according to publisher confirm semantics—it does **not** mean the consumer committed the business logic. A timeout is an **indeterminate outcome**, because the broker may have received the event while the response was lost.

### An Intentional Limitation of the Example

Each HTTP call to `publish(...)` generates a new `eventId`. This is easy to follow for a **lab**, but **not safe for HTTP retries**: a user might resubmit the same order after a timeout and create a new event. Production should use a stable client `requestId`/idempotency key, a database transaction writing **order + outbox event**, and a relay republishing **the same eventId** until the confirm is reconciled.

## 9. Adding an HTTP API to Trigger the Producer

`OrderApi.java`:

```java
package com.example.lab;

import java.util.Map;
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/lab")
public class OrderApi {
    private final OrderPublisher publisher;
    private final LabOrderProcessor processor;

    public OrderApi(
            OrderPublisher publisher,
            LabOrderProcessor processor) {
        this.publisher = publisher;
        this.processor = processor;
    }

    public record NewOrderRequest(
            String orderId,
            long totalMinorUnits) {}

    @PostMapping("/orders")
    public ResponseEntity<Map<String, String>> create(
            @RequestBody NewOrderRequest request) {
        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.totalMinorUnits() < 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid order input");
        }

        try {
            String eventId = publisher.publish(
                    request.orderId(), request.totalMinorUnits());
            return ResponseEntity.accepted().body(
                    Map.of(
                        "eventId", eventId,
                        "publishStatus", "broker-confirmed"
                    )
            );
        } catch (Exception failure) {
            // Publish outcome may be indeterminate on timeout.
            // Do not auto-retry with a different eventId in this handler.
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Publish not confirmed; investigate event outcome",
                    failure);
        }
    }

    @GetMapping("/processed")
    public Set<String> processedIds() {
        return processor.processedIds();
    }
}
```

`202 Accepted` here only means the producer **received a publisher confirm and saw no unroutable return** within the timeout. It does **not** mean fulfillment has finished processing. The `/lab/processed` API is solely for lab observability; a real system uses a database, metrics, an audit trail, and authorization.

If the API returns `503`, do not assume the broker did not receive the message. That is why production needs a **client-supplied idempotency key** and a transactional outbox rather than generating a new event on every HTTP retry.

## 10. Creating a Consumer to Process Messages from the Queue

We separate **AMQP message reception** from **business side effects**. The processor uses in-memory storage so learners can inspect it quickly; production would use a database.

### 10.1. Processor Simulating Idempotency

`LabOrderProcessor.java`:

```java
package com.example.lab;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class LabOrderProcessor {
    private static final Logger log =
            LoggerFactory.getLogger(LabOrderProcessor.class);

    private final Set<String> processed =
            ConcurrentHashMap.newKeySet();

    public void process(OrderCreated event) {
        if (event.orderId().startsWith("FAIL-")) {
            throw new IllegalStateException(
                    "Simulated permanent failure for lab");
        }

        boolean firstTime = processed.add(event.eventId());
        if (!firstTime) {
            log.warn("Duplicate ignored eventId={}", event.eventId());
            return;
        }

        // Simulated business side effect is only a log entry.
        log.info("Order processed eventId={} orderId={} amount={}",
                event.eventId(),
                event.orderId(),
                event.totalMinorUnits());
    }

    public Set<String> processedIds() {
        return Set.copyOf(processed);
    }
}
```

This is **not a production exactly-once mechanism**: `processed` is in-RAM state that disappears on restart; multiple replicas do not share the set; and if a database side effect is added after `processed.add(...)` and fails, the event would be falsely marked as processed. It merely demonstrates that **the same `eventId` does not produce two log effects** within a single process.

### 10.2. `@RabbitListener` Receiving Messages and Validating the Contract

`OrderConsumer.java`:

```java
package com.example.lab;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(OrderConsumer.class);

    private final ObjectMapper mapper;
    private final LabOrderProcessor processor;

    public OrderConsumer(
            ObjectMapper mapper,
            LabOrderProcessor processor) {
        this.mapper = mapper;
        this.processor = processor;
    }

    @RabbitListener(queues = LabTopology.WORK_QUEUE)
    public void receive(Message incoming) throws Exception {
        if (!"application/json".equalsIgnoreCase(
                incoming.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException(
                    "Message must be application/json");
        }

        OrderCreated event = mapper.readValue(
                incoming.getBody(), OrderCreated.class);
        if (event.eventId() == null
                || event.eventId().isBlank()
                || event.orderId() == null
                || event.orderId().isBlank()
                || event.schemaVersion() != 1
                || event.totalMinorUnits() < 0) {
            throw new IllegalArgumentException(
                    "Invalid OrderCreated schema");
        }

        String propertyId =
                incoming.getMessageProperties().getMessageId();
        if (!event.eventId().equals(propertyId)) {
            throw new IllegalArgumentException(
                    "messageId must match eventId");
        }

        log.info("Received eventId={} redelivered={}",
                event.eventId(),
                incoming.getMessageProperties().isRedelivered());

        processor.process(event);
        // On normal return: container sends AUTO ACK.
        // On exception: container rejects without requeue per YAML.
    }
}
```

We accept `org.springframework.amqp.core.Message` and parse JSON manually. This makes **body bytes + properties** explicit and avoids relying on the Java `__TypeId__` header. In a real application, you can configure `Jackson2JsonMessageConverter` (Spring AMQP 3.x) so `@RabbitListener` receives DTOs directly; you still need to test the body, content type, and trusted packages.

### 10.3. Why `AUTO ACK` Does Not Mean ACKing Before Processing

With `spring.rabbitmq.listener.simple.acknowledge-mode=auto`:

```text
Broker deliver
   ↓
Spring invokes OrderConsumer.receive(message)
   ↓
ObjectMapper deserialize + validate
   ↓
LabOrderProcessor.process(...)
   ├─ returns normally  → container basicAck
   └─ throws exception  → container basicReject/basicNack
                          according to error configuration
```

The lab sets `default-requeue-rejected=false`; failed messages are rejected without requeue and routed by the broker to the DLQ if the DLX binding is correct. If there is no DLX or the binding is wrong, the message may be **dropped**.

Some deserialization errors can occur **before** the handler is invoked if an automatic converter is used; `ConditionalRejectingErrorHandler` can treat such errors differently from business errors. Therefore, unit-testing the method alone is not enough—you need **integration tests against a real broker**.

## 11. Running the Application and Verifying the Happy Path

In a terminal inside the created project:

```bash
./gradlew bootRun
```

On Windows PowerShell/cmd, use the appropriate wrapper:

```powershell
.\gradlew.bat bootRun
```

Once the app reports it has started and the RabbitMQ connection is active, try:

```bash
curl -i -X POST http://localhost:8080/lab/orders \
  -H 'Content-Type: application/json' \
  -d '{"orderId":"ORD-42","totalMinorUnits":150000}'
```

**Expected** (`eventId` is generated dynamically and differs on each call):

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"eventId":"<generated uuid>","publishStatus":"broker-confirmed"}
```

In the application logs:

```text
Received eventId=<uuid> redelivered=false
Order processed eventId=<uuid> orderId=ORD-42 amount=150000
```

Fetch the list of processed events:

```bash
curl http://localhost:8080/lab/processed
```

Example output:

```json
["<generated uuid>"]
```

**If the HTTP response is `202` but `/lab/processed` is immediately empty**: the system is asynchronous; the consumer may not have processed it yet. Poll again with a **deadline** instead of treating it as an immediate failure. If no result ever appears, check the connection, binding, consumer count, application exceptions, and DLQ.

### 11.1. Inspecting the Queue in the Management UI

Open `http://localhost:15672` and select `lab.orders.created.q`:

- `Consumers` should show **1** while the app is running.
- `Ready` normally returns to **0** after the listener ACKs successfully.
- `Unacked` may spike briefly while the listener is processing.
- DLQ remains **0** if there are no errors.

If there are no consumers, Spring may have failed to create the listener due to a queue declaration error, missing permissions, or wrong vhost. If `Ready` keeps growing, check whether the handler is running and inspect the consumer connection.

## 12. Testing an Intentional Failure: Message Routed to DLQ

In `LabOrderProcessor`, an `orderId` starting with `FAIL-` causes the handler to throw an exception.

```bash
curl -i -X POST http://localhost:8080/lab/orders \
  -H 'Content-Type: application/json' \
  -d '{"orderId":"FAIL-42","totalMinorUnits":150000}'
```

HTTP can still return **`202 Accepted`** because the publisher only waits for the broker confirm, **not for consumer commit**.

Because `default-requeue-rejected=false`, the failed message is rejected **without requeue**. RabbitMQ uses the configured DLX and routing key to move it to `lab.orders.created.dlq`:

```mermaid
sequenceDiagram
    participant API as HTTP client
    participant P as RabbitTemplate
    participant R as RabbitMQ work queue
    participant C as OrderConsumer
    participant D as RabbitMQ DLQ
    API->>P: POST FAIL-42
    P->>R: Publish OrderCreated
    R-->>P: Publisher confirm ACK
    P-->>API: HTTP 202
    R->>C: Delivery FAIL-42
    C->>C: Exception
    C-->>R: Reject, requeue=false
    R->>D: Dead-letter message
```

Open queue `lab.orders.created.dlq` in the Management UI and use the lab environment's **Get messages** feature to inspect the body/properties and `x-death` metadata. Choose the appropriate retrieval mode (e.g., requeue to keep the message in the DLQ) if you want to continue investigating; fetching with `ack` will **remove the message from the DLQ**.

**Self-check:** Why can HTTP return 202 even though the message ends up in the DLQ? Because publisher confirm and consumer ACK are **two independent processes**, and the business error occurs after the broker has already accepted the message.

## 13. Testing Negative Routing and Publisher Returns

A direct exchange only routes routing keys that have a matching binding. In the lab, key `order.created` is valid while `order.unknown` **does not** match.

A simple test snippet inside the Spring context:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

String attemptId = UUID.randomUUID().toString();
MessageProperties props = new MessageProperties();
props.setContentType("application/json");

Message message = new Message(
        "{}".getBytes(StandardCharsets.UTF_8), props);
CorrelationData correlation = new CorrelationData(attemptId);

rabbitTemplate.send(
        LabTopology.EVENTS_EXCHANGE,
        "order.unknown",
        message,
        correlation);

var confirm = correlation.getFuture().get(10, TimeUnit.SECONDS);
System.out.println("Publisher ACK? " + confirm.isAck());
System.out.println("Returned? " + (correlation.getReturned() != null));
```

**Expected:** Publishing to an **existing exchange** can receive a broker confirm ACK even when no queue receives the message. Because `mandatory=true` and `publisher-returns=true` are enabled, `correlation.getReturned()` will contain `NO_ROUTE` details for this message. `CorrelationData.getReturned()` is populated before the confirm future completes (with the configured confirms/returns combination).

Do not confuse this with publishing to a **non-existent exchange**: in that case the broker may close the channel due to a protocol error without necessarily sending a return. If an important event cannot be routed, the producer must treat it as a publish failure rather than silently marking it "delivered".

## 14. Automated Integration Tests with Real RabbitMQ

To prove **exchanges, queues, and bindings actually work**, use RabbitMQ Testcontainers. Mocking `RabbitTemplate` or using `TestRabbitTemplate` only tests Java/listener logic and **does not prove RabbitMQ routed according to the bindings**.

> **Example Assumptions:** Spring Boot 3.5.x and Testcontainers 1.x, Docker running, each test suite gets its own broker container. Do not run test suites against production queues; tests use distinct `eventId` values to avoid confusion.

`OrderMessagingTest.java`:

```java
package com.example.lab;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class OrderMessagingTest {

    @Container
    static RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4-management"));

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Autowired OrderPublisher publisher;
    @Autowired LabOrderProcessor processor;
    @Autowired RabbitTemplate template;
    @Autowired AmqpAdmin admin;

    @Test
    void springDeclaresTopologyAndConsumerProcessesEvent()
            throws Exception {
        assertNotNull(admin.getQueueProperties(
                LabTopology.WORK_QUEUE));
        assertNotNull(admin.getQueueProperties(
                LabTopology.DEAD_QUEUE));

        String eventId = publisher.publish(
                "ORD-" + UUID.randomUUID(), 150000L);

        await().atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> assertTrue(
                        processor.processedIds().contains(eventId)));
    }

    @Test
    void unroutableKeyMustBeReturned() throws Exception {
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        Message message = new Message("{}".getBytes(), props);
        CorrelationData result = new CorrelationData(
                UUID.randomUUID().toString());

        template.send(LabTopology.EVENTS_EXCHANGE,
                "order.not-bound", message, result);

        var confirm = result.getFuture().get(10, TimeUnit.SECONDS);
        assertTrue(confirm.isAck());
        assertNotNull(result.getReturned(),
                "mandatory return must reveal NO_ROUTE");
    }

    @Test
    void failedBusinessEventMustArriveInDlq()
            throws Exception {
        String eventId = publisher.publish(
                "FAIL-" + UUID.randomUUID(), 150000L);

        Message dead = template.receive(
                LabTopology.DEAD_QUEUE, 10_000L);
        assertNotNull(dead);
        assertEquals(eventId,
                dead.getMessageProperties().getMessageId());
        assertTrue(dead.getMessageProperties().getHeaders()
                .containsKey("x-death"));
    }
}
```

Run integration tests in your created lab project:

```bash
./gradlew test --tests com.example.lab.OrderMessagingTest
```

Using the `OrderMessagingTest` name ensures JUnit Platform/Gradle discovers the test under default naming conventions. If you want an `IT` suffix and a separate `integrationTest` task, configure the test task and discovery filters accordingly.

### 14.1. Why Does This Test Suite Need a Real Broker?

- `AmqpAdmin.getQueueProperties(...)` verifies the work queue and DLQ exist; it **does not compare all queue arguments**. To verify DLX, queue type, or binding details, add Management API checks or behavioral assertions.
- `publisher.publish(...)` uses `CorrelationData` to observe confirms and returns from a real broker.
- `processor.processedIds()` proves the listener ran inside the application context, not just that the publisher sent a message.
- `template.receive(DLQ, timeout)` pulls a message from the DLQ to confirm the dead-letter path works. This is a **consumer polling test**, not a production monitoring tool.
- Tests must **not run in parallel** if they share the same queues and singleton processor. When CI runs parallel tests, isolate containers, vhosts, or queue names per suite.

Note that `RabbitMQContainer` in Testcontainers 2.x may change module/package names; the example intentionally targets **Testcontainers 1.x**. For Spring Boot 4.x, adjust imports and dependencies accordingly. **This lesson does not require running Gradle in the documentation repository**; the commands guide learners practicing in their own project.

### 14.2. Testing Duplicates with the Same `eventId`

Do not call `OrderPublisher.publish` twice because that method **generates two different IDs**. To test idempotency, construct **one** JSON event and publish it **twice** keeping the same `eventId`/`messageId`:

```java
String eventId = "dup-" + UUID.randomUUID();
OrderCreated event = new OrderCreated(
        eventId, "ORD-DUP", 150000L, 1,
        "2026-11-26T10:30:00Z");

byte[] bytes = objectMapper.writeValueAsBytes(event);
MessageProperties props = new MessageProperties();
props.setContentType("application/json");
props.setMessageId(eventId);

template.send(LabTopology.EVENTS_EXCHANGE,
        LabTopology.WORK_ROUTING_KEY,
        new Message(bytes, props));
template.send(LabTopology.EVENTS_EXCHANGE,
        LabTopology.WORK_ROUTING_KEY,
        new Message(bytes, props));
```

Assuming this snippet runs in a test with injected `ObjectMapper`/`RabbitTemplate` and the same broker context, `LabOrderProcessor` logs `Order processed` once for the event ID and `Duplicate ignored` on the second delivery. This still **does not** test multi-instance database idempotency; production upgrades must validate against a real inbox table.

## 15. Upgrading the Lab from In-Memory to Reliable Async Processing

The lab currently demonstrates producer, consumer, topology, and success/failure paths. A real application handling `OrderPaid`, `ShipmentRequested`, or financial side effects needs the following safeguards.

### 15.1. Consumer Inbox in a Database Transaction

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Inside **a single database transaction**:

```text
BEGIN
  inserted = INSERT processed_events(event_id)
               VALUES (:eventId)
               ON CONFLICT DO NOTHING
  IF inserted:
      validate aggregateVersion
      apply business update
COMMIT
Spring listener returns -> container sends ACK
```

If the database commits but the RabbitMQ connection drops before ACK, the broker may **redeliver** the same event. The unique constraint + transaction prevent a second side effect. Do not use `if(!exists(eventId)) insert` as two non-atomic steps: two consumers can both see the event as absent.

### 15.2. Producer Transactional Outbox

In an HTTP/database application:

```text
BEGIN
  INSERT orders(...)
  INSERT outbox_events(eventId, exchange, routingKey, payload, status='NEW')
COMMIT

Relay:
  read unsent events
  publish with same eventId
  await broker confirm, inspect returned
  mark PUBLISHED
```

A confirm timeout may happen **after the broker has already received** the message; the relay retries using the same `eventId`, and the consumer inbox blocks duplicates. Wrapping `repository.save` and `RabbitTemplate.send` in `@Transactional` **does not create an atomic XA transaction** between the database and RabbitMQ.

### 15.3. Bounded Retry, Then DLQ

In the initial lab, every exception goes straight to the DLQ. To test transient errors, Spring Boot 3.x can enable Spring Retry on the **simple listener container**:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 1s
          multiplier: 2
          max-interval: 5s
        default-requeue-rejected: false
```

When retry is enabled on the listener container, attempts can happen **within the same broker delivery** before finally rejecting/dead-lettering. Do not assume `max-attempts=3` means RabbitMQ redelivered the message three times; `x-delivery-count` does not necessarily increment for internal in-memory retries.

For permanent schema errors, pointless retries should be avoided; production needs error classification and an appropriate recoverer. For prolonged downstream outages, avoid holding threads/connections during long backoffs; use TTL/DLX retry queues, delayed retries, or a separate schedule.

### 15.4. Observability

Monitor:

| Layer | Key Signals |
| --- | --- |
| Producer | `eventId`, publisher ACK/NACK, returned unroutable, confirm timeout |
| Broker | Exchange/binding, queue `ready`, `unacked`, consumer count, disk/memory alarms |
| Consumer | Listener success/failure, validation errors, retry attempts, DB latency |
| DLQ | Queue depth, `x-death.reason`, event age, and replay count |
| Business | Committed event IDs, duplicates prevented, order state |
| Trace/log | `traceId`, `correlationId`, `messageId`, queue, event type (do not log PII) |

When scaling up, you can enable Micrometer Observation on `RabbitTemplate` and listener containers to propagate trace context. `traceId` is for observability, while `eventId`/`messageId` are for lookup and deduplication; **do not use trace ID as a business key**.

## 16. Common Errors and Troubleshooting Table

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `Connection refused` to `localhost:5672` | RabbitMQ not running, Docker port not mapped, app in a different container | `docker ps`, broker logs, host/container network |
| `ACCESS_REFUSED - Login was refused` | Wrong username/password, `guest` user restricted to localhost | Credentials, vhost, and broker auth logs |
| `NOT_FOUND - no exchange` | Exchange not created by `RabbitAdmin`, wrong vhost/name | Management UI, `RabbitAdmin` startup |
| `PRECONDITION_FAILED - inequivalent arg` | Queue/exchange with same name has different type/arguments | Compare durable, DLX, queue type, policies |
| HTTP 202 but no consumer logs | Producer ACK is not consumer ACK; wrong binding or consumer not started | Queue Ready/Consumers/Unacked, publisher returns |
| `messageId` null/mismatch | Producer did not set property ID or body `eventId` differs | Inspect message properties and payload |
| DLQ does not receive failed messages | DLX/route not configured, listener requeuing, wrong work queue | Queue arguments, DLX bindings, exception logs |
| DLQ growing continuously | Schema error, handler crash, inappropriate retry configuration | `x-death`, event ID, stack trace logs |
| Message processed twice | Consumer crashed after commit before ACK, or producer retried | Inbox/idempotency and correlation logs |
| JSON decode error | `contentType`, charset, DTO/schema mismatch | Raw bytes, `ObjectMapper`, version contract |
| Consumer running but queue not draining | Slow DB, blocked handler, rising `unacked` | DB metrics, prefetch, listener logs |
| `guest` only works locally | RabbitMQ restricts remote `guest` by default | Create a user/vhost with appropriate permissions for test environments |

**Never fix errors by deleting a production queue.** When a queue contains data, preserve the backlog and plan a migration/restore.

## 17. Extension Exercises with Grading Criteria

### Exercise A — Controlled Routing Changes

Create an additional queue `lab.orders.audit.q` and bind it to `lab.orders.events.x` with the same `order.created` key. Send one event and prove **both queues** receive a copy of the same publish, whereas two consumers reading **one** queue only compete for deliveries.

**Pass:** Topology has two bindings; the event appears in both queues when no competing consumer removes the measurement trace.

### Exercise B — Quorum Queue

Switch the lab to **a new queue name** using:

```java
Queue quorum = QueueBuilder.durable("lab.orders.created.qq")
        .quorum()
        .build();
```

Do not redeclare the existing classic `lab.orders.created.q` as quorum under the same name. Measure publisher confirm latency and compare with classic on the same payload, understanding that a 1-member quorum queue on a single-node Docker broker **does not prove 3-node HA/replication**.

**Pass:** New queue has type `quorum`, producer/consumer route properly, with notes on storage/replication differences and benchmark limitations.

### Exercise C — Manual ACK

Create a `SimpleRabbitListenerContainerFactory` with `AcknowledgeMode.MANUAL` and a listener method accepting `Channel` + `Message`:

```java
@RabbitListener(
        queues = "lab.orders.created.manual.q",
        containerFactory = "manualListenerFactory")
public void receive(Message message,
                    com.rabbitmq.client.Channel channel)
        throws java.io.IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    // Commit DB before calling basicAck...
    channel.basicAck(tag, false);
}
```

This is an **illustrative skeleton** without the factory, queue, or error handling; learners must add them. **Do not** manually ACK on an `AUTO` factory and let the container ACK again: the broker will report `unknown delivery tag` and close the channel.

**Pass:** Handler success → ACK, exception → proper nack/reject/requeue, no double ACK, stopping the app with unacked messages → redelivery handled idempotently.

### Exercise D — Detecting Unroutable Events

Change the producer's routing key to `order.missing` in a **separate test**, keeping the exchange. Assert `getReturned()` is non-null. Restore the correct key and verify `getReturned()==null`.

**Pass:** Clearly distinguishes publisher confirm ACK from publisher return `NO_ROUTE`.

### Exercise E — Retry and DLQ

Enable retry in the lab only, send `FAIL-42`, count the maximum handler invocations, and observe the event reaching the DLQ. Compare an `IllegalStateException` failure with an unparseable JSON failure.

**Pass:** No infinite hot loop, DLQ preserves `messageId`, and the learner explains how internal retries differ from broker redelivery.

### Exercise F — Running Two Consumers on the Same Queue

Start two application instances on **different HTTP ports** sharing the same work queue, then send multiple events. Observe the consumer count increasing and messages being distributed across the two instances.

**Pass:** Does not assume every instance receives every message; proves in-memory idempotency **does not share state across instances**, requiring a database inbox.

## 18. Acceptance Checklist

| Criterion | Completed |
| --- | --- |
| RabbitMQ container runs and Management UI is accessible | [ ] |
| Spring Boot project uses AMQP and Web dependencies with matching versions | [ ] |
| `@SpringBootApplication` and listener activation work | [ ] |
| Spring `Declarables` declares two exchanges, two queues, and two bindings | [ ] |
| Direct exchange routes key `order.created` accurately | [ ] |
| `OrderCreated` has `eventId`, schema version, and UTF-8 JSON | [ ] |
| Producer sets `messageId`, content type, and persistent delivery mode | [ ] |
| Publisher confirms and mandatory returns are handled distinctly | [ ] |
| Consumer reads body, validates schema, and ACKs only after successful processing | [ ] |
| `POST /lab/orders` → event appears in `/lab/processed` | [ ] |
| `FAIL-` events are dead-lettered to the DLQ | [ ] |
| Wrong routing key is detected via returned/unroutable handling | [ ] |
| Testcontainers integration tests use a real broker | [ ] |
| Duplicate logical event does not cause two side effects in the lab | [ ] |
| Limitations of in-memory idempotency and HTTP retries are documented | [ ] |
| Outbox/inbox, retry/backoff, and monitoring are proposed for production | [ ] |

## 19. Self-Check Questions

1. Why is declaring a durable queue alone insufficient for a producer to publish events to the right place? Which additional Spring objects are needed?
2. How do the roles of `Declarables` and `RabbitAdmin` differ?
3. In a direct exchange, do `order.created` and `order.cancelled` route through the same binding? Why or why not?
4. When the producer sets `contentType=application/json`, what else should the consumer validate before running business logic?
5. How do `MessageProperties.messageId`, `MessageProperties.correlationId`, and `CorrelationData.id` differ?
6. Why does HTTP `202 Accepted` in the lab not prove the order has been fulfilled?
7. Does `RabbitTemplate.send(...)` returning mean a publisher confirm arrived? If confirm times out, is the event guaranteed to have failed?
8. How does `default-requeue-rejected=false` affect listener exceptions when a queue has a DLX?
9. If you change the work queue from classic to quorum while keeping the existing queue name, how may the broker respond?
10. Why do two `@RabbitListener` instances subscribing to the same work queue not receive two copies of an event?
11. Write an integration test proving that publishing to an unbound key produces a publisher return while the broker can still ACK the publish.
12. Why is the `Set<String>` in the lab not a production idempotency solution?
13. If the database commits but the consumer loses connection before ACK, what can happen after restart?
14. When long retries are needed, why are backoff and a DLQ required instead of a tight `basicNack(requeue=true)` loop?
15. Compare testing with a mocked `RabbitTemplate`, `TestRabbitTemplate`, and Testcontainers RabbitMQ.

**Key Takeaway:** In Spring AMQP, **producers publish to an exchange with a routing key**, RabbitMQ routes via **bindings into queues**, and `@RabbitListener` consumes deliveries from a queue. `Declarables` + `RabbitAdmin` let Spring own the topology explicitly so it can be verified directly on the broker. Publisher confirms/returns, consumer ACKs, retries, and DLQs are **distinct** mechanisms and both success and failure paths must be tested. The lab demonstrates message flow; reliable asynchronous applications additionally require **transactional outbox, idempotent inbox, schema contracts, retry/backoff, observability, and recovery plans**.

### Official References

- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `AmqpAdmin`, `RabbitAdmin`, `Declarables`, auto-declaration of exchanges/queues/bindings.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData`, confirms/returns, and unroutable messages.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `Message`, `MessageProperties`, and conversion.
- [Spring AMQP — Annotation-driven Listener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, containers, and binding annotations.
- [Spring AMQP — Resilience and Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener exceptions, requeue, reject/recoverers.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): Boot 3.5 auto-configuration, listeners, and `RabbitTemplate`.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): RabbitMQ connection, publisher confirms, listener retries, and ACK mode.
- [Testcontainers — RabbitMQ](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ container for integration tests.
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts): exchanges, queues, bindings, and routing.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between publisher confirms/returns and consumer ACKs.

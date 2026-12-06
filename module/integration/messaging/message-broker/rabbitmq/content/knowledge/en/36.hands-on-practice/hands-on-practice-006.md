# Integrating Spring Boot with Versioned JSON Contracts

## 1. Practice Objective and Business Story

An e-commerce system has an `Order Service` that records orders and emits `OrderCreated` events. The `Inventory Service` consumes these events from RabbitMQ to maintain an order projection for inventory operations. Both services deploy independently: during a rollout window, the producer may emit JSON version 2 while an older consumer instance is still running code supporting only JSON version 1.

An unannounced API update can render messages unreadable—for instance, if the producer renames `totalMinor` to `totalAmount` or changes currency units silently. Likewise, a consumer accepting strictly one version will fail on older v1 messages still sitting in queues after an upgrade.

**Practice requirement:** design a **versioned JSON contract**, publish events via Spring Boot/RabbitMQ, confirm broker acceptance, enforce routing, normalize versions at the consumer, and persist outcomes **exactly once at the business layer** even under redeliveries.

This lesson belongs to the **Comprehensive Hands-On Practice** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module focuses on asynchronous messaging with exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-letter queues (DLQ), quorum queues, load bounds, security, and cluster operations.

### Deliverables

1. Run a lab stack with RabbitMQ, PostgreSQL, and a Spring Boot application.
2. Read/write `OrderCreated` messages under **v1 and v2 JSON contracts** carrying an envelope version.
3. Preserve required fields and add optional fields per backward-compatibility rules; process remaining v1 messages after upgrading consumers.
4. Declare topology with exchange, routing key, quorum main queue, DLX, and DLQ.
5. Publish JSON bytes with `contentType=application/json`; enable correlated publisher confirms and `mandatory` returns.
6. Have the consumer validate version/schema, normalize into one internal domain model, commit the DB, and let the container ACK after success.
7. Use a PostgreSQL unique constraint to prevent duplicate processing of the same logical event across retries/redeliveries.
8. Reproduce unsupported schemas, wrong routing keys, DB failures, duplicate deliveries, and DLQ routing, then investigate using logs and metrics.
9. Write compatibility tests, deadline-bounded integration tests, and a producer/consumer rollout checklist.

> **Scope:** this is an isolated lab. The Docker Compose example uses one RabbitMQ node for ease of learning; declaring a quorum queue does not create high availability when the broker has only one node. Never use this lab as a production HA blueprint or claim exactly-once delivery.

## 2. Target Architecture: Version Lives in the Contract, Not the Java Class Name

```mermaid
flowchart LR
    H["HTTP POST /lab/orders"] --> P["Spring Boot publisher"]
    P --> R["RabbitTemplate + CorrelationData"]
    R --> X["topic exchange: demo.orders.events"]
    X -->|"order.created"| Q["quorum queue: demo.inventory.order-created"]
    Q --> C["Spring @RabbitListener"]
    C --> V["EventCodec: validate v1/v2, normalize"]
    V --> DB["PostgreSQL: processed_event + inventory_order"]
    Q -->|"reject without requeue"| DX["DLX: demo.orders.dlx"]
    DX --> DQ["DLQ: demo.inventory.failed"]
    R -. "ACK/NACK/RETURN" .-> L["App logs + metrics"]
    C -. "received/committed/failed" .-> L
```

**Be careful to distinguish six milestones:**

| Milestone | Evidence | Do NOT claim |
| --- | --- | --- |
| HTTP returns `202 Accepted` | Application accepted the request/attempt per code | Broker or consumer completed business work |
| `RabbitTemplate.send` returns | Client send API completed without synchronous exception | Confirm ACK arrived |
| Publisher confirm ACK | Broker acknowledged publish per queue/exchange semantics | Message reached **the right business queue** or DB committed |
| `basic.return` with `mandatory=true` | Could not route to any matching queue in current topology | Broker necessarily sent confirm NACK; ACK can accompany return |
| Consumer `@RabbitListener` receives | Broker dispatched the delivery | DB committed or ACK reached broker |
| PostgreSQL transaction commits | Business projection durably persisted | Broker received consumer ACK; redelivery can still occur |

### 2.1. One Logical Event May Have Multiple Publish Attempts

`eventId` is the stable identity of the event, whereas `attemptId` identifies **a single publish attempt**. If the connection drops before confirm arrives, the outcome is `UNKNOWN`: the broker may or may not have stored the message. A retry must keep the same `eventId` with a new `attemptId`; the consumer uses a database unique key to skip duplicate side effects.

Example:

```text
eventId=80bc60e5-bab4-46c4-886c-af28147efac7
  attemptId=a1 -> confirm lost before client (UNKNOWN)
  attemptId=a2 -> confirm ACK

Queue may deliver that eventId once or twice.
Processed-event ledger holds only one row for (inventory, eventId).
```

## 3. JSON Contract: Stable Envelope, Versioned Payload

Structure messages in two layers:

- **Envelope:** `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `payload`. These field names never change within the same event family.
- **Payload:** domain fields that may evolve across versions while respecting compatibility rules.

Never use a Java package or fully qualified class name like `com.company.orders.OrderCreatedV2` as a cross-service public contract. Producers and consumers may be written in different languages; JSON schemas/event definitions must stand independent of any object mapper.

### 3.1. Contract v1

```json
{
  "eventId": "80bc60e5-bab4-46c4-886c-af28147efac7",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T09:00:00Z",
  "payload": {
    "orderId": "ORD-1001",
    "totalMinor": 129900,
    "currency": "VND"
  }
}
```

`totalMinor` is an **integer in the smallest unit agreed by contract**. The lesson uses the generic name `totalMinor` with `VND` as an example; never use `double`/`float` for monetary amounts. VND typically has no decimal subunits; for other currencies, agree on decimal precision via your currency and accounting contract rather than arbitrarily dividing every `totalMinor` by 100.

### 3.2. Contract v2: Adding an Optional Field

```json
{
  "eventId": "8095da98-d3be-4dc1-9f8b-74b7f4e97e15",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-28T09:01:00Z",
  "payload": {
    "orderId": "ORD-1002",
    "totalMinor": 189000,
    "currency": "VND",
    "salesChannel": "MOBILE"
  }
}
```

v2 **preserves** `orderId`/`totalMinor`/`currency`, adding only an optional `salesChannel`. When older producers omit this field, the new consumer normalizes it to `UNKNOWN`. "Optional" must be semantically valid: downstream consumers must not rely on `salesChannel` to charge fees or deduct stock unless missing values are defined safely.

### 3.3. Contract Field Table

| JSON path | Type | Required in v1 | Required in v2 | Rules |
| --- | --- | --- | --- | --- |
| `eventId` | UUID string | Yes | Yes | Generated once per logical event, kept across retries |
| `eventType` | string | Yes | Yes | Constant value `OrderCreated` |
| `schemaVersion` | integer | Yes | Yes | Lab consumer accepts 1 or 2 |
| `occurredAt` | RFC 3339/ISO-8601 UTC timestamp | Yes | Yes | Creation time of business event, not consumer ACK time |
| `payload.orderId` | nonblank string | Yes | Yes | Order identifier, length bounded |
| `payload.totalMinor` | nonnegative 64-bit integer | Yes | Yes | Agreed currency unit; semantics unchanged |
| `payload.currency` | 3 uppercase letters | Yes | Yes | Currency code (ISO 4217 per business contract) |
| `payload.salesChannel` | string | Absent | No | If missing: `UNKNOWN`; demo allows `WEB`, `MOBILE`, or `UNKNOWN` |

### 3.4. What Is Compatible vs. What Is Breaking?

| Change | Compatibility level | Handling |
| --- | --- | --- |
| Adding **optional** `salesChannel` with a default while old readers ignore unknown fields | Potentially backward-compatible **at payload structure level** | Must still check whether old consumers allow `schemaVersion=2`; strict v1 readers reject v2 |
| Adding a required field unknown to old consumers | Potentially breaks old consumers | Must coordinate rollout/new contract; never introduce silently |
| Changing `totalMinor` from integer to string `"189000"` | Breaking for typed consumers | Use a new version and explicit migration/upcaster |
| Changing units from minor to major while keeping the same field name | **Semantic** breaking change even though JSON type is unchanged | Never do this; introduce a new field or event contract with distinct semantics |
| Renaming `OrderCreated` to `CreatedOrder` | Breaking routing/dispatch | Manage separate event types/versions and consumer contract tests |
| Removing `currency` from payload | Breaking because required | Only after planned deprecation, or emit a new event type/version |
| Changing `occurredAt` from UTC string to epoch seconds | Breaking type/semantics | Document and version explicitly; test both format and timezone |

Never assume every JSON deserializer ignores unknown fields by default. With typed Jackson DTOs, `FAIL_ON_UNKNOWN_PROPERTIES` must be configured intentionally. Here, the consumer inspects required fields via `JsonNode`, letting it tolerate unknown fields while **refusing unsupported versions**.

**Distinguish two compatibility aspects:** v2 may be a safe additive JSON extension structurally, yet **old consumers accepting only `schemaVersion=1` will not automatically accept `schemaVersion=2`**. Therefore the safe rollout here is to **upgrade all consumers to support v1+v2 first, then enable producer v2**—never rely on `additionalProperties:true` to mask version gating.

## 4. JSON Schema for Code Review and CI

JSON Schema serves as a Java-independent contract; the schemas below use draft 2020-12 to illustrate validation and compatibility testing. In real pipelines, store versioned schemas in an appropriate contract repository or schema registry with breaking-change checks.

### 4.1. Schema v1

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/events/OrderCreated/v1.json",
  "type": "object",
  "required": ["eventId", "eventType", "schemaVersion", "occurredAt", "payload"],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "OrderCreated" },
    "schemaVersion": { "const": 1 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "payload": {
      "type": "object",
      "required": ["orderId", "totalMinor", "currency"],
      "properties": {
        "orderId": { "type": "string", "minLength": 1, "maxLength": 120 },
        "totalMinor": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "pattern": "^[A-Z]{3}$" }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

### 4.2. Schema v2

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/events/OrderCreated/v2.json",
  "type": "object",
  "required": ["eventId", "eventType", "schemaVersion", "occurredAt", "payload"],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "OrderCreated" },
    "schemaVersion": { "const": 2 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "payload": {
      "type": "object",
      "required": ["orderId", "totalMinor", "currency"],
      "properties": {
        "orderId": { "type": "string", "minLength": 1, "maxLength": 120 },
        "totalMinor": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "pattern": "^[A-Z]{3}$" },
        "salesChannel": { "type": "string", "enum": ["WEB", "MOBILE", "UNKNOWN"] }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

**Important detail:** `format: "uuid"`/`"date-time"` may be treated as non-validating annotations unless **format assertion** is enabled in your JSON Schema validator. The consumer code below still parses `UUID`/`Instant` and validates types explicitly rather than relying solely on `format`. `https://schemas.example.test` is a placeholder ID, not a live schema service.

### 4.3. Registry/Versioning Convention

Recommended governance:

```text
event family: OrderCreated
logical event type: OrderCreated
subject / contract key: orders.OrderCreated
schema versions:
  1 -> immutable v1 JSON Schema
  2 -> immutable v2 JSON Schema
compatibility policy:
  additive optional fields only for a compatible evolution
  breaking semantic change requires explicit migration/new contract
retention:
  support v1 until all old queues/backlogs/replay windows expire safely
owner:
  order domain team, consumer owners jointly approve
```

RabbitMQ AMQP 0-9-1 has no mandatory built-in schema registry. If using Confluent/Apicurio/custom registries, specify transport, auth, schema IDs, and caching/version compatibility; never assume RabbitMQ validates JSON on the application's behalf.

## 5. Environment Setup: Dedicated RabbitMQ and PostgreSQL in the Lab

**Requirements:** JDK 17+, Maven 3.9+, Docker/Compose, `curl`, and an editor. Examples target Spring Boot 3.5.x/Spring AMQP 3.x; select **an organization-approved patch release**. The illustrative `pom.xml` pins `3.5.0` for reproducibility, which does not mean it is the newest patch or a production recommendation.

### 5.1. `compose.yaml`

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-contract-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbit-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "check_running"]
      interval: 10s
      timeout: 5s
      retries: 12

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: rabbitdemo
      POSTGRES_USER: ${PG_USER:?required}
      POSTGRES_PASSWORD: ${PG_PASSWORD:?required}
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - pg-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 5s
      retries: 15

volumes:
  rabbit-data:
  pg-data:
```

All port bindings here target Docker host loopback only. Never expose `15672` publicly for debugging convenience. Image `rabbitmq:4-management` is a practice example, not a security-scanned or pinned production digest. RabbitMQ runs on **one node**, so quorum queues have no standby replicas.

Create a lab-only env file, **never committed** to Git:

```dotenv
RABBITMQ_USER=lab_operator
RABBITMQ_PASSWORD=replace-with-a-unique-local-secret
PG_USER=lab_user
PG_PASSWORD=replace-with-another-local-secret
```

Keep `.env` in `.gitignore`. The passwords above are placeholders **that must be replaced**, not shared credentials. When a Docker volume already exists, changing `RABBITMQ_DEFAULT_*` or `POSTGRES_*` in Compose does not alter already-bootstrapped accounts/passwords/databases.

### 5.2. Starting and Checking

```bash
docker compose up -d
docker compose ps

# Read-only diagnostics inside the lab container.
docker compose exec rabbitmq rabbitmq-diagnostics -q check_running
docker compose exec rabbitmq rabbitmqctl list_vhosts

# Use the same env vars from your terminal, or enter password securely.
# Local Management UI: http://127.0.0.1:15672
```

When running the Spring Boot app directly on the host, AMQP is `localhost:5672` and PostgreSQL is `localhost:5432`. If running the app inside the **same Compose network**, use hostnames `rabbitmq` and `postgres`, never `localhost`, to reach sibling containers.

**Never run** `docker compose down -v` in shared environments: `-v` deletes volumes and RabbitMQ/PostgreSQL data. When resetting the lab, remove only volumes you own and have confirmed hold no needed data.

## 6. Creating the Spring Boot Project

A single Spring Boot app acts as both publisher and consumer in this lab to minimize setup; production should separate ownership, deployments, and credentials per service.

### 6.1. Illustrative Directory Structure

```text
rabbit-contract-lab/
  pom.xml
  compose.yaml
  .env                    # local only, gitignored
  src/main/resources/
    application.yml
    schema.sql
  src/main/java/com/example/rabbitcontract/
    RabbitContractApplication.java
    MessagingTopology.java
    OrderContract.java
    OrderEventCodec.java
    OrderPublisher.java
    OrderController.java
    InventoryProjectionService.java
    InventoryListener.java
  src/test/java/com/example/rabbitcontract/
    OrderEventCodecTest.java
    RabbitContractIntegrationTest.java
```

### 6.2. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>rabbit-contract-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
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
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-jdbc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>rabbitmq</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>postgresql</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

With Gradle, learning requirements stay identical; declare the corresponding Spring AMQP, Jackson, JDBC, PostgreSQL, test, and metrics dependencies. Do not hardcode a Jackson version overriding the Spring Boot BOM unless compatibility has been verified.

### 6.3. `RabbitContractApplication.java`

```java
package com.example.rabbitcontract;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RabbitContractApplication {
    public static void main(String[] args) {
        SpringApplication.run(RabbitContractApplication.class, args);
    }
}
```

### 6.4. `application.yml`

```yaml
server:
  port: 8080
spring:
  application:
    name: rabbit-contract-lab
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
  datasource:
    url: jdbc:postgresql://${PG_HOST:localhost}:${PG_PORT:5432}/rabbitdemo
    username: ${PG_USER}
    password: ${PG_PASSWORD}
  sql:
    init:
      mode: always
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

**Reliability settings explained:** `publisher-confirm-type: correlated` and `mandatory: true`/`publisher-returns: true` separate broker ACK from unroutable messages. Spring `acknowledge-mode: auto` is ACK **managed by the listener container after handler success**, **not** AMQP `autoAck=true`; `default-requeue-rejected: false` prevents infinite requeues on handler exceptions, dead-lettering via a configured DLX. The basic lab **omits retry backoff**; a later section shows how to add bounded retries.

Provide secrets via environment variables or a secrets manager; `/actuator/prometheus` and `/actuator/health` need dedicated security policies in production. When running Spring on the host alongside Compose `.env`, Docker Compose **does not auto-export those variables into the shell running `mvn`**; supply env vars to the Spring process securely via your shell/IDE.

## 7. Declaring RabbitMQ Topology with Exchange, Quorum Queue, and DLQ

File `MessagingTopology.java`:

```java
package com.example.rabbitcontract;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessagingTopology {
    public static final String EXCHANGE = "demo.orders.events";
    public static final String ROUTING_KEY = "order.created";
    public static final String MAIN_QUEUE = "demo.inventory.order-created";
    public static final String DLX = "demo.orders.dlx";
    public static final String DLQ = "demo.inventory.failed";
    public static final String DLQ_KEY = "order.created.failed";

    @Bean
    TopicExchange orderEvents() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue mainQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
                .quorum()
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DLQ_KEY)
                .build();
    }

    @Bean
    Queue failedQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding mainBinding(
            @Qualifier("mainQueue") Queue queue,
            @Qualifier("orderEvents") TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }

    @Bean
    Binding failedBinding(
            @Qualifier("failedQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DLQ_KEY);
    }
}
```

Spring AMQP `RabbitAdmin` declares `@Bean`s when the app connects with sufficient permissions. **In production**, a topology owner/IaC/Operator should manage definitions; producers need no `configure` permission and runtime accounts should avoid auto-declaring. Converting a queue from classic to quorum **cannot** be done by redeclaring the same name with new arguments; that raises `PRECONDITION_FAILED` and requires a controlled migration.

### 7.1. What Quorum Queues Mean in the Lab

- `.quorum()` selects `quorum` queue type, distinct from durable classic queues.
- One RabbitMQ node in Compose forms **a single quorum voting member**, with no node-failure tolerance.
- Quorum replicated majority only applies with enough cluster nodes and proper replica placement; never infer production HA from `QueueBuilder.quorum()`.
- A dead-letter exchange does not guarantee messages always reach the DLQ if the target fails. Quorum queues support at-least-once dead-lettering under **specific version/policy/overflow conditions**, not enabled automatically by `deadLetterExchange(...)` alone.
- `x-dead-letter-exchange` in queue arguments keeps the lab self-contained. Production should consider RabbitMQ policies/operator policies for flexible management without hardcoded arguments.

### 7.2. Read-Only Topology Inspection

```bash
docker compose exec rabbitmq rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_exchanges -p orders name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings -p orders
```

Run these after the app initializes topology. On `ACCESS_REFUSED`, check account/vhost/permissions. If a queue/exchange exists with mismatched type/arguments, **never delete the resource as a "quick fix"** because messages can be lost.

## 8. Building Models and a Codec Supporting JSON v1/v2

### 8.1. `OrderContract.java`

```java
package com.example.rabbitcontract;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.PositiveOrZero;
import java.time.Instant;

public final class OrderContract {
    private OrderContract() {}

    public record NewOrderRequest(
            @NotBlank String orderId,
            @PositiveOrZero long totalMinor,
            @Pattern(regexp = "[A-Z]{3}") String currency,
            @Min(1) @Max(2) int schemaVersion,
            String salesChannel) {}

    public record PayloadV1(String orderId, long totalMinor, String currency) {}

    public record PayloadV2(
            String orderId, long totalMinor,
            String currency, String salesChannel) {}

    public record Envelope(
            String eventId,
            String eventType,
            int schemaVersion,
            Instant occurredAt,
            JsonNode payload) {}

    public record NormalizedOrder(
            String eventId,
            String orderId,
            long totalMinor,
            String currency,
            String salesChannel,
            Instant occurredAt,
            int sourceSchemaVersion) {}
}
```

This cleanly separates **wire contract models** from the **normalized internal model**. Downstream consumer logic relies solely on `NormalizedOrder` after parsing/validation, avoiding two separate business pipelines for v1 and v2. Bean Validation at the HTTP boundary is only the first line of defense; **the consumer must still validate JSON**, because messages can arrive from other producers, DLQ replays, or non-HTTP paths.

### 8.2. `OrderEventCodec.java`: Encoding, Validating, and Normalizing JSON

```java
package com.example.rabbitcontract;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class OrderEventCodec {
    private static final int MAX_BYTES = 64 * 1024;
    private static final Set<String> CHANNELS =
            Set.of("WEB", "MOBILE", "UNKNOWN");

    private final ObjectMapper mapper;

    public OrderEventCodec(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public OrderContract.Envelope create(
            OrderContract.NewOrderRequest request,
            String eventId, Instant occurredAt) {
        if (request.orderId() == null || request.orderId().isBlank()
                || request.orderId().length() > 120
                || request.totalMinor() < 0
                || request.currency() == null
                || !request.currency().matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid order contract");
        }

        JsonNode payload;
        if (request.schemaVersion() == 1) {
            if (request.salesChannel() != null) {
                throw new IllegalArgumentException(
                        "salesChannel is not defined in v1");
            }
            payload = mapper.valueToTree(new OrderContract.PayloadV1(
                    request.orderId(), request.totalMinor(), request.currency()));
        } else if (request.schemaVersion() == 2) {
            String channel = request.salesChannel() == null
                    ? "UNKNOWN" : request.salesChannel();
            if (!CHANNELS.contains(channel)) {
                throw new IllegalArgumentException("Invalid salesChannel");
            }
            payload = mapper.valueToTree(new OrderContract.PayloadV2(
                    request.orderId(), request.totalMinor(),
                    request.currency(), channel));
        } else {
            throw new IllegalArgumentException("Unsupported schemaVersion");
        }

        return new OrderContract.Envelope(
                eventId, "OrderCreated", request.schemaVersion(),
                occurredAt, payload);
    }

    public byte[] encode(OrderContract.Envelope envelope) {
        try {
            byte[] bytes = mapper.writeValueAsBytes(envelope);
            if (bytes.length > MAX_BYTES) {
                throw new IllegalArgumentException("Event exceeds size limit");
            }
            return bytes;
        } catch (JsonProcessingException error) {
            throw new IllegalArgumentException("Cannot encode event", error);
        }
    }

    public OrderContract.NormalizedOrder decode(byte[] body) {
        if (body == null || body.length == 0 || body.length > MAX_BYTES) {
            throw new InvalidContractException("Empty or oversized JSON event");
        }

        try {
            JsonNode root = mapper.readTree(body);
            if (root == null || !root.isObject()) {
                throw new InvalidContractException("JSON root must be object");
            }

            String eventId = text(root, "eventId", 36);
            UUID.fromString(eventId);
            String eventType = text(root, "eventType", 64);
            if (!"OrderCreated".equals(eventType)) {
                throw new InvalidContractException("Unsupported eventType");
            }

            JsonNode versionNode = root.get("schemaVersion");
            if (versionNode == null || !versionNode.isInt()) {
                throw new InvalidContractException("schemaVersion must be integer");
            }
            int version = versionNode.intValue();
            if (version != 1 && version != 2) {
                throw new InvalidContractException("Unsupported schemaVersion");
            }

            String timestamp = text(root, "occurredAt", 64);
            if (!timestamp.endsWith("Z")) {
                throw new InvalidContractException("occurredAt must use UTC Z");
            }
            Instant occurredAt = Instant.parse(timestamp);

            JsonNode payload = root.get("payload");
            if (payload == null || !payload.isObject()) {
                throw new InvalidContractException("payload must be object");
            }
            String orderId = text(payload, "orderId", 120);
            String currency = text(payload, "currency", 3);
            if (!currency.matches("[A-Z]{3}")) {
                throw new InvalidContractException("Invalid currency");
            }
            JsonNode amount = payload.get("totalMinor");
            if (amount == null || !amount.isIntegralNumber()
                    || !amount.canConvertToLong() || amount.longValue() < 0) {
                throw new InvalidContractException("Invalid totalMinor");
            }

            // Upcast v1 -> one normalized model.
            String channel = "UNKNOWN";
            if (version == 2 && payload.has("salesChannel")) {
                channel = text(payload, "salesChannel", 32);
                if (!CHANNELS.contains(channel)) {
                    throw new InvalidContractException("Invalid salesChannel");
                }
            }

            return new OrderContract.NormalizedOrder(
                    eventId, orderId, amount.longValue(), currency,
                    channel, occurredAt, version);
        } catch (InvalidContractException error) {
            throw error;
        } catch (Exception error) {
            // Never copy raw JSON/PII into logs or exception messages.
            throw new InvalidContractException("Malformed event contract", error);
        }
    }

    private static String text(JsonNode parent, String field, int maxLength) {
        JsonNode value = parent.get(field);
        if (value == null || !value.isTextual()) {
            throw new InvalidContractException("Missing/invalid " + field);
        }
        String result = value.textValue();
        if (result.isBlank() || result.length() > maxLength) {
            throw new InvalidContractException("Invalid length: " + field);
        }
        return result;
    }

    public static class InvalidContractException extends RuntimeException {
        public InvalidContractException(String message) {
            super(message);
        }

        public InvalidContractException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

**Why use a codec instead of deserializing straight into a v2 DTO?**

- v1 messages may sit in backlogs, retry queues, or DLQs, or be replayed days after rollout; newer consumers must keep understanding v1.
- Unknown `schemaVersion=3` must **not** be silently parsed as v2 or ignored; route it to a terminal DLQ/quarantine and alert on contract mismatch.
- Typed Java v2 records can change fields/constructors; direct deserialization makes conversion failures happen before the listener can inspect/log `eventId`. Raw `Message` + codec lets you log validation reasons safely.
- Explicit checks on types, lengths, integer amounts, UTC timestamps, and payload size stop malformed semantics from entering the database.
- `JsonNode` can tolerate **additional fields** intentionally; whenever the business needs a new field, plan versioning/migration rather than mutating existing field meanings.

### 8.3. An Important Nuance When Versioned Schemas Allow Extra Fields

The schemas in Section 4 permit `additionalProperties` so older readers can ignore new fields. Conversely, if a producer typos `totalMniro`, the validator must report **missing required `totalMinor`** rather than defaulting to 0. In the codec, `payload.get("totalMinor")` verifies both presence and type, preventing silent semantic corruption.

For v2's `salesChannel`, if absent: normalize to `UNKNOWN`; if present with a wrong type or invalid enum value: reject. The distinction between **missing optional** and **invalid supplied value** must be tested.

### 8.4. Keeping Source Version for Observability and Deprecation

`NormalizedOrder.sourceSchemaVersion` does not drive core business logic, yet it informs metrics and v1 retirement planning:

```text
consumed(OrderCreated, schemaVersion=1) -> normalized.salesChannel=UNKNOWN
consumed(OrderCreated, schemaVersion=2) -> normalized.salesChannel=MOBILE/WEB/UNKNOWN
consumed(OrderCreated, schemaVersion=3) -> contract error, terminal DLQ
```

Use only the low-cardinality `schemaVersion` as a metric label; never attach `eventId` to Prometheus labels because cardinality grows without bound.

## 9. Publisher: Sending JSON Bytes and Tracking Broker Confirms

We send a `Message` containing **codec-produced JSON bytes** instead of stamping Java DTO class names into RabbitMQ type headers. This keeps consumer payload parsing decoupled from producer class names and avoids `Jackson2JsonMessageConverter` type-mapping coupling. Other apps may use a JSON converter, provided content type, schema version, and trusted type mappings are explicitly coordinated.

### 9.1. `OrderPublisher.java`

```java
package com.example.rabbitcontract;

import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private static final Logger log = LoggerFactory.getLogger(OrderPublisher.class);

    private final RabbitTemplate rabbitTemplate;
    private final OrderEventCodec codec;

    public OrderPublisher(RabbitTemplate rabbitTemplate, OrderEventCodec codec) {
        this.rabbitTemplate = rabbitTemplate;
        this.codec = codec;
    }

    public record PublishReceipt(String eventId, String attemptId) {}

    public PublishReceipt publish(OrderContract.NewOrderRequest request) {
        String eventId = UUID.randomUUID().toString();
        OrderContract.Envelope envelope =
                codec.create(request, eventId, Instant.now());
        return publishEnvelope(envelope, MessagingTopology.ROUTING_KEY);
    }

    // Public for test fixtures/replay: one eventId may have multiple attempts.
    public PublishReceipt publishEnvelope(
            OrderContract.Envelope envelope, String routingKey) {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);

        // Register callback before send: confirms can arrive very quickly.
        correlation.getFuture().whenComplete((confirm, failure) -> {
            String outcome;
            if (failure != null || confirm == null) {
                outcome = "UNKNOWN";
            } else if (!confirm.isAck()) {
                outcome = "NACK";
            } else if (correlation.getReturned() != null) {
                outcome = "RETURNED";
            } else {
                outcome = "ACK_NO_RETURN";
            }
            log.info("rabbit.publish.outcome eventId={} attemptId={} outcome={}",
                    envelope.eventId(), attemptId, outcome);
        });

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("UTF-8");
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(envelope.eventId());
        properties.setCorrelationId(envelope.eventId());
        properties.setHeader("eventType", envelope.eventType());
        properties.setHeader("schemaVersion", envelope.schemaVersion());

        Message message = new Message(codec.encode(envelope), properties);
        log.info("rabbit.publish.attempt eventId={} attemptId={} version={} " +
                        "exchange={} routingKey={}",
                envelope.eventId(), attemptId, envelope.schemaVersion(),
                MessagingTopology.EXCHANGE, routingKey);

        try {
            rabbitTemplate.send(
                    MessagingTopology.EXCHANGE, routingKey,
                    message, correlation);
        } catch (AmqpException error) {
            // Do not assume the broker did not receive the message.
            log.warn("rabbit.publish.send_error eventId={} attemptId={} type={}",
                    envelope.eventId(), attemptId,
                    error.getClass().getSimpleName());
            throw error;
        }

        // This is 'submitted attempt', NOT confirmed/delivered.
        return new PublishReceipt(envelope.eventId(), attemptId);
    }
}
```

**Why track both `eventId` and `attemptId`?** When a publish misses its confirm due to a dropped connection, the publisher can resend **the same logical event** with a new attempt ID. The consumer deduplicates by `eventId`; never use `CorrelationData.id` as an idempotency key.

**Four outcomes to observe:**

| Outcome | Safe conclusion | Next action |
| --- | --- | --- |
| `ACK_NO_RETURN` | Broker confirmed ACK and no return occurred under mandatory/returns config | Do not conclude consumer committed; keep observing consumer/DB |
| `RETURNED` | Publish did not route to any matching queue along the routing chain | Check exchange/key/binding/vhost/alternate exchange |
| `NACK` | Broker did not confirm successful publish | Keep outbox pending, investigate broker, retry under control |
| `UNKNOWN` | Confirm missed client or synchronous error left outcome uncertain | Never mark failed permanently; reconcile and retry idempotently |

The `whenComplete` callback here illustrates reading confirms; the lab **does not yet implement pending-confirm timeouts or a durable outbox**. Production requires persisting attempt states, timeouts, bounded outstanding confirms, and a retry workflow; callbacks should not run heavy DB/network I/O on the confirm thread.

### 9.2. Lab HTTP Endpoint Without Business DB Outbox

File `OrderController.java`:

```java
package com.example.rabbitcontract;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/orders")
public class OrderController {
    private final OrderPublisher publisher;

    public OrderController(OrderPublisher publisher) {
        this.publisher = publisher;
    }

    public record AcceptedResponse(
            String eventId, String attemptId, String status) {}

    @PostMapping
    public ResponseEntity<AcceptedResponse> submit(
            @Valid @RequestBody OrderContract.NewOrderRequest request) {
        var receipt = publisher.publish(request);
        return ResponseEntity.accepted().body(
                new AcceptedResponse(receipt.eventId(),
                        receipt.attemptId(), "PUBLISH_ATTEMPT_SUBMITTED"));
    }
}
```

**HTTP 202 is not a broker confirm.** This controller is only a lab trigger to emit events; it does not persist orders to a source DB or solve crashes between HTTP 202 and broker confirmation. In real systems, persist the business transaction + **transactional outbox**, run a background publisher handling confirms/returns, and expose a way for clients to query order/event status.

### 9.3. Why Not Automatically Claim "Success" When `send` Returns?

A routing bug can produce:

```text
HTTP POST      -> 202 PUBLISH_ATTEMPT_SUBMITTED
publish.send   -> method returns normally
basic.return   -> NO_ROUTE (routing key mismatch)
publisher ACK  -> ACK (broker processed the publish)
consumer DB    -> no event
```

Observing only HTTP 202 or publisher ACK falsely reports delivery success. With `publisher-returns: true` + `mandatory: true`, check returned messages; for **end-to-end success**, also verify the business consumer commit/ledger.

### 9.4. Preserving Message Metadata

Set:

- `content_type=application/json` so consumers know the body is JSON.
- `content_encoding=UTF-8` with UTF-8 encoded body bytes.
- `delivery_mode=PERSISTENT`; durable/quorum queues paired with publisher confirms per contract.
- `message_id=eventId` for logging/dedup; the broker **does not automatically deduplicate** by message ID.
- `headers.eventType/schemaVersion` for routing/metrics; the body envelope is the source of truth here, and the consumer checks headers match when present.

Never allow header and body to declare conflicting `schemaVersion` values and arbitrarily pick one; treat that as a contract mismatch to reject. If a producer uses a `RabbitTemplate` JSON converter, align `contentType`, Java type mappings, and schema/version headers across services.

## 10. Consumer Persisting a PostgreSQL Transaction and Preventing Duplicates

### 10.1. `schema.sql`

```sql
CREATE TABLE IF NOT EXISTS processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS inventory_order (
    order_id VARCHAR(120) PRIMARY KEY,
    event_id UUID NOT NULL,
    total_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    sales_channel VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

In the lab, `spring.sql.init.mode=always` executes SQL at startup; `IF NOT EXISTS` avoids errors on restarts. Production should use **versioned Flyway/Liquibase migrations**, least-privilege DB users, and reviewed data models rather than letting runtime services mutate schemas arbitrarily.

### 10.2. `InventoryProjectionService.java`

```java
package com.example.rabbitcontract;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryProjectionService {
    private static final String CONSUMER = "inventory";
    private final JdbcTemplate jdbc;

    public InventoryProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(OrderContract.NormalizedOrder order) {
        UUID eventId = UUID.fromString(order.eventId());

        // PostgreSQL: atomic insert-if-absent, avoiding check-then-insert races.
        int inserted = jdbc.update(
                "INSERT INTO processed_event(consumer_name, event_id) " +
                        "VALUES (?, ?) ON CONFLICT DO NOTHING",
                CONSUMER, eventId);
        if (inserted == 0) {
            return false; // Event committed earlier; skip side effect.
        }

        int projected = jdbc.update(
                "INSERT INTO inventory_order(" +
                        "order_id, event_id, total_minor, currency, sales_channel) " +
                        "VALUES (?, ?, ?, ?, ?) ON CONFLICT (order_id) DO NOTHING",
                order.orderId(), eventId, order.totalMinor(),
                order.currency(), order.salesChannel());
        if (projected != 1) {
            // Same orderId with a different eventId is a business conflict.
            // Throwing rolls back the ENTIRE transaction, including processed_event.
            throw new IllegalStateException("Conflicting orderId projection");
        }

        return true; // Spring transaction commits before proxy returns.
    }
}
```

**Guarantee point:** `processed_event` and `inventory_order` are written inside **a single PostgreSQL transaction**. If the projection fails, both roll back; the consumer never reports success and ACKs. If the event ID was already processed, the method returns `false` so the listener can ACK the duplicate delivery without inserting another projection.

**No built-in distributed exactly-once transaction** spans RabbitMQ ACK and PostgreSQL commit. If the DB commits and the connection closes before the broker receives ACK, the message can **redeliver**. The unique key `(consumer_name,event_id)` stops duplicate side effects. If the consumer calls an external payment/HTTP API outside the DB transaction, that external system needs its own idempotency key or an outbox/saga; a local DB unique key does not wrap remote calls.

### 10.3. `InventoryListener.java`

```java
package com.example.rabbitcontract;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryListener {
    private static final Logger log = LoggerFactory.getLogger(InventoryListener.class);

    private final OrderEventCodec codec;
    private final InventoryProjectionService projection;

    public InventoryListener(
            OrderEventCodec codec, InventoryProjectionService projection) {
        this.codec = codec;
        this.projection = projection;
    }

    @RabbitListener(queues = MessagingTopology.MAIN_QUEUE)
    public void onEvent(Message message) {
        MessageProperties properties = message.getMessageProperties();

        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                properties.getContentType())) {
            throw new OrderEventCodec.InvalidContractException(
                    "Unexpected contentType");
        }

        OrderContract.NormalizedOrder event = codec.decode(message.getBody());

        if (properties.getMessageId() != null &&
                !properties.getMessageId().equals(event.eventId())) {
            throw new OrderEventCodec.InvalidContractException(
                    "messageId disagrees with JSON body");
        }
        Object headerVersion = properties.getHeaders().get("schemaVersion");
        if (headerVersion != null && (
                !(headerVersion instanceof Number) ||
                ((Number) headerVersion).intValue() != event.sourceSchemaVersion())) {
            throw new OrderEventCodec.InvalidContractException(
                    "schemaVersion header/body mismatch");
        }

        log.info("rabbit.consume.received eventId={} version={} " +
                        "redelivered={}",
                event.eventId(), event.sourceSchemaVersion(),
                properties.isRedelivered());

        try {
            boolean newlyProcessed = projection.applyOnce(event);
            log.info("inventory.business.committed eventId={} version={} " +
                            "newlyProcessed={} channel={}",
                    event.eventId(), event.sourceSchemaVersion(),
                    newlyProcessed, event.salesChannel());
            // Spring AUTO container ACKs when method returns normally.
        } catch (RuntimeException error) {
            log.error("inventory.business.failed eventId={} errorType={}",
                    event.eventId(), error.getClass().getSimpleName());
            throw error; // Never swallow; let container reject/DLQ per config.
        }
    }
}
```

**Explanation:**

1. Validate content type, version, field types, and required fields **before** mutating the DB.
2. On unsupported versions or malformed payloads, throw an exception; with `default-requeue-rejected=false`, the container rejects and the broker attempts dead-lettering to the DLQ if routing is valid.
3. For valid events, the service transaction commits and the listener returns; Spring `AcknowledgeMode.AUTO` sends ACK after the method completes normally.
4. If the DB transaction fails, the exception propagates instead of ACKing as success. The basic demo lacks immediate transient retry, so those errors enter the DLQ—Section 14/15 covers improvements.
5. If the event was already processed, the unique key makes `applyOnce` return `false`; the listener still returns normally so the duplicate delivery is ACKed.

**Trap to avoid:** never catch a PostgreSQL exception, log it, and return normally. Spring AUTO would treat the handler as successful and ACK despite missing DB commits. Conversely, switching to `AcknowledgeMode.MANUAL` without calling `basicAck/basicNack` leaves deliveries unacked indefinitely; manual mode only works when you explicitly settle on the matching channel and `deliveryTag`.

### 10.4. Why Use a Projection Row Instead of Actual Stock Deduction?

This lab inserts into `inventory_order` solely to illustrate event-driven projections and idempotency; it **does not** hold real inventory balances or decrement stock. Real inventory management requires reservation/quantity semantics, concurrency control, cancellation/compensation, idempotent external calls, and careful transaction boundaries. Do not take this demo as a complete stock-depletion or payment implementation.

## 11. Running End-to-End: Publishing v1, v2, and Verifying the Database

### 11.1. Starting the Application

Once RabbitMQ and PostgreSQL are healthy, export env vars from `.env` using a method suitable for your shell/IDE. On Bash **in a trusted lab environment** with your own env file:

```bash
set -a
. ./.env
set +a
mvn spring-boot:run
```

In Windows PowerShell, `source .env` syntax does not apply; configure Environment Variables in your IDE/terminal or an approved secret injector. Never `echo` password variables or put real credentials into shell history. If running the app in a separate Docker Compose service, align env vars and container network hostnames.

When the app starts:

1. Spring Boot connects to PostgreSQL and executes `schema.sql`.
2. `RabbitAdmin` declares the exchange, queues, and bindings in vhost `orders` using lab credentials.
3. `@RabbitListener` subscribes a consumer to queue `demo.inventory.order-created`.
4. Endpoint `POST /lab/orders` becomes ready.

If startup fails with `PRECONDITION_FAILED inequivalent arg 'x-queue-type'`, a queue with that name already exists under another type. Never purge/delete a queue holding real data just to move past the error. In a fresh lab, use an isolated clean volume/schema or a new queue name.

### 11.2. Publishing Version 1

```bash
curl --fail-with-body --silent --show-error \
  -X POST http://127.0.0.1:8080/lab/orders \
  -H 'Content-Type: application/json' \
  -d '{
    "orderId": "ORD-LAB-1001",
    "totalMinor": 129900,
    "currency": "VND",
    "schemaVersion": 1
  }'
```

Sample HTTP response:

```json
{
  "eventId": "9d455ebf-a1ec-488f-8a55-856aecc8492e",
  "attemptId": "e4e95dd9-3820-43db-a8cb-7f96d9ea4f51",
  "status": "PUBLISH_ATTEMPT_SUBMITTED"
}
```

UUIDs are illustrative; every POST creates new UUIDs. **Do not look at HTTP status=202 and conclude the message committed.** Verify `rabbit.publish.outcome`, `rabbit.consume.received`, and `inventory.business.committed` logs for the same event ID.

### 11.3. Publishing Version 2

```bash
curl --fail-with-body --silent --show-error \
  -X POST http://127.0.0.1:8080/lab/orders \
  -H 'Content-Type: application/json' \
  -d '{
    "orderId": "ORD-LAB-1002",
    "totalMinor": 189000,
    "currency": "VND",
    "schemaVersion": 2,
    "salesChannel": "MOBILE"
  }'
```

The updated consumer understands both versions:

```text
OrderCreated v1 -> NormalizedOrder.salesChannel="UNKNOWN"
OrderCreated v2 -> NormalizedOrder.salesChannel="MOBILE"
```

### 11.4. Inspecting Committed Data

If your terminal has `PG_USER` set from the lab env:

```bash
docker compose exec postgres psql \
  -U "$PG_USER" -d rabbitdemo \
  -c 'SELECT order_id, total_minor, currency, sales_channel
      FROM inventory_order ORDER BY order_id;'

docker compose exec postgres psql \
  -U "$PG_USER" -d rabbitdemo \
  -c 'SELECT consumer_name, event_id, processed_at
      FROM processed_event ORDER BY processed_at;'
```

Semantic projection outcome:

| order_id | total_minor | currency | sales_channel |
| --- | ---: | --- | --- |
| `ORD-LAB-1001` | 129900 | VND | UNKNOWN |
| `ORD-LAB-1002` | 189000 | VND | MOBILE |

If you query too quickly, the consumer may not have committed yet: poll with a bounded timeout instead of declaring failure from one empty SELECT. If old rows exist from a retained Docker volume, filter by the current test's `order_id`.

### 11.5. Inspecting Queues and DLQ

```bash
docker compose exec rabbitmq rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_bindings -p orders
```

When consumers keep up, `messages_ready=0` and `messages_unacknowledged=0` is normal; only database rows and consumer logs prove those two events finished processing. If `consumers=0`, inspect listener registration, Spring startup errors, user/vhost permissions, and queue names.

### 11.6. Tracing One Event's Path

```text
08:00:00.000  HTTP POST /lab/orders
08:00:00.010  rabbit.publish.attempt eventId=E attemptId=A version=2
08:00:00.020  rabbit.publish.outcome eventId=E attemptId=A ACK_NO_RETURN
08:00:00.024  rabbit.consume.received eventId=E version=2
08:00:00.035  inventory.business.committed eventId=E newlyProcessed=true
08:00:00.036  Spring AUTO container requests consumer ACK
```

These timestamps are **illustrative**, not benchmark numbers. Publisher confirm and consumer processing may happen concurrently or log callbacks out of order due to thread scheduling; never enforce an absolute ordering not guaranteed by the protocol. Consumer ACK has no publisher-confirm-style acknowledgment; logging `business.committed` does not mean a broker ACK was separately confirmed.

## 12. Testing Compatibility and Intentionally Invalid Data

Cases that directly alter messages in this section **must run only on an isolated lab vhost**. Any invalid-schema test can generate terminal DLQ messages; never inject malformed messages into queues served by production consumers.

### 12.1. Case A: v1 Producer, Consumer Already Upgraded to v2

Send a v1 request per Section 11.2. The consumer must decode `schemaVersion=1` and normalize:

```text
eventType       = OrderCreated
schemaVersion   = 1
salesChannel    = UNKNOWN
business commit = 1 row
```

**This is a mandatory backward-compatibility check**: updated consumers must still read older events sitting in the main queue, retry/DLQ, or replays.

### 12.2. Case B: v2 Producer, New Consumer

Send a v2 request per Section 11.3. Verify `MOBILE` is stored in the DB. If a v2 request omits `salesChannel`, the consumer defaults to `UNKNOWN` per contract. If `salesChannel: null` or `"TABLET"` (unsupported) is sent, the codec must **reject** rather than silently converting it to `UNKNOWN`.

### 12.3. Case C: Event Declaring Unsupported Version 3

In a **Java test**, construct an `Envelope` with `schemaVersion=3` and a valid payload, then call `publisher.publishEnvelope(...)` to the lab exchange. `OrderEventCodec.encode` serializes the envelope, while consumer `decode` throws `InvalidContractException` because v3 is unsupported.

Expected:

- The publisher may receive a broker confirm ACK (the broker does not inspect business JSON schemas).
- The consumer receives the delivery but does not commit `inventory_order`.
- The Spring listener exception causes rejection (under `default-requeue-rejected=false`); RabbitMQ attempts to dead-letter into the DLQ.
- Monitor the DLQ; never assume every dead-letter transfer is unconditionally guaranteed if the destination fails.

This shows why **schema version enforcement is an application/contract responsibility**, not RabbitMQ's built-in job.

### 12.4. Case D: Renaming a Required Field

Create a v1 test JSON containing `"totalAmount":129900` instead of `"totalMinor":129900`. `decode` must throw; never treat a missing field as default 0. Another test sending `"totalMinor":"129900"` as a string must also reject because the contract requires an integer.

### 12.5. Case E: Wrong Exchange/Binding/Routing

In the lab, call `publishEnvelope(envelope, "order.created.v2")` while only `order.created` is bound. Topic exchange `demo.orders.events` matches only its bound keys; without another matching binding or alternate exchange, the message is **returned** under `mandatory=true`.

**Note:** the broker can still send a publisher confirm ACK for an unroutable publish. Always check `CorrelationData.getReturned()` in the callback rather than equating ACK with queue delivery.

### 12.6. Case F: Re-Sending the Same Logical Event

In a test fixture, reuse an `Envelope` with the same `eventId` and call:

```java
var envelope = codec.create(
        new OrderContract.NewOrderRequest(
                "ORD-LAB-RETRY-1", 10000, "VND", 2, "WEB"),
        "8ce60c5d-f220-40a9-b0b5-bfa4aa065fa1",
        java.time.Instant.now());

publisher.publishEnvelope(envelope, MessagingTopology.ROUTING_KEY);
publisher.publishEnvelope(envelope, MessagingTopology.ROUTING_KEY);
```

This snippet assumes `codec` and `publisher` are injected. The broker may deliver two copies with the same event ID; `processed_event` and `inventory_order` still produce **a single business projection**. Never rely on RabbitMQ to deduplicate `messageId` automatically.

### 12.7. Case G: Enabling New Producer Before Old Consumers Upgrade

Suppose an old consumer strictly allows `schemaVersion=1`. Even if v2 only adds optional `salesChannel`, the old consumer will **reject** all v2 messages because `schemaVersion=2`.

Therefore, while any v1-only consumer instances remain on the same main queue, **do not turn on producer v2**. Under competing consumers, the broker can dispatch v2 to any instance, sending part of traffic to the DLQ even though upgraded v2 instances are ready. Roll out all consumers supporting v1+v2 first, or plan cohort-specific queues/routing if simultaneous rollout is impossible.

## 13. Unit Tests for Contract Validation (No Broker Needed)

Contract validation should run quickly in plain Java without waiting on Docker. Example `OrderEventCodecTest.java`:

```java
package com.example.rabbitcontract;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderEventCodecTest {
    private OrderEventCodec codec;

    @BeforeEach
    void setUp() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        codec = new OrderEventCodec(mapper);
    }

    @Test
    void versionOneNormalizesMissingChannel() {
        var envelope = codec.create(
                new OrderContract.NewOrderRequest(
                        "ORD-UT-V1", 12500, "VND", 1, null),
                UUID.randomUUID().toString(), Instant.now());

        var decoded = codec.decode(codec.encode(envelope));
        assertThat(decoded.sourceSchemaVersion()).isEqualTo(1);
        assertThat(decoded.salesChannel()).isEqualTo("UNKNOWN");
        assertThat(decoded.totalMinor()).isEqualTo(12500);
    }

    @Test
    void versionTwoPreservesSalesChannel() {
        var envelope = codec.create(
                new OrderContract.NewOrderRequest(
                        "ORD-UT-V2", 189000, "VND", 2, "MOBILE"),
                UUID.randomUUID().toString(), Instant.now());

        var decoded = codec.decode(codec.encode(envelope));
        assertThat(decoded.sourceSchemaVersion()).isEqualTo(2);
        assertThat(decoded.salesChannel()).isEqualTo("MOBILE");
    }

    @Test
    void rejectsUnsupportedVersion() {
        byte[] bad = """
            {
              "eventId":"80bc60e5-bab4-46c4-886c-af28147efac7",
              "eventType":"OrderCreated",
              "schemaVersion":3,
              "occurredAt":"2026-11-28T09:00:00Z",
              "payload":{"orderId":"ORD-1","totalMinor":100,"currency":"VND"}
            }
            """.getBytes(StandardCharsets.UTF_8);

        assertThatThrownBy(() -> codec.decode(bad))
                .isInstanceOf(OrderEventCodec.InvalidContractException.class)
                .hasMessageContaining("Unsupported schemaVersion");
    }

    @Test
    void rejectsStringInsteadOfIntegerMoney() {
        byte[] bad = """
            {
              "eventId":"80bc60e5-bab4-46c4-886c-af28147efac7",
              "eventType":"OrderCreated",
              "schemaVersion":1,
              "occurredAt":"2026-11-28T09:00:00Z",
              "payload":{"orderId":"ORD-1","totalMinor":"100","currency":"VND"}
            }
            """.getBytes(StandardCharsets.UTF_8);

        assertThatThrownBy(() -> codec.decode(bad))
                .isInstanceOf(OrderEventCodec.InvalidContractException.class)
                .hasMessageContaining("Invalid totalMinor");
    }

    @Test
    void rejectsNullOptionalValueWhenExplicitlyProvided() {
        byte[] bad = """
            {
              "eventId":"80bc60e5-bab4-46c4-886c-af28147efac7",
              "eventType":"OrderCreated",
              "schemaVersion":2,
              "occurredAt":"2026-11-28T09:00:00Z",
              "payload":{
                "orderId":"ORD-1","totalMinor":100,
                "currency":"VND","salesChannel":null
              }
            }
            """.getBytes(StandardCharsets.UTF_8);

        assertThatThrownBy(() -> codec.decode(bad))
                .isInstanceOf(OrderEventCodec.InvalidContractException.class);
    }
}
```

These tests do not use RabbitMQ; they verify **wire format and business validation**. You still need integration tests to prove Spring `RabbitTemplate`, confirms/returns, topology, ACK/DLQ, and DB transactions work together. When JSON Schemas live outside Java, add contract validation tests against **each version's schema file** and check breaking changes in CI.

## 14. Integration Tests with Real RabbitMQ and PostgreSQL

Integration tests prove the **closed-loop system**, beyond mere JSON serialization. Testcontainers spins up isolated broker and database containers via Docker without touching shared team RabbitMQ instances.

### 14.1. `RabbitContractIntegrationTest.java`

```java
package com.example.rabbitcontract;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RabbitContractIntegrationTest {
    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4-management"))
            .withEnv("RABBITMQ_DEFAULT_USER", "test_user")
            .withEnv("RABBITMQ_DEFAULT_PASS", "test_password")
            .withEnv("RABBITMQ_DEFAULT_VHOST", "orders");

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("rabbitdemo")
                    .withUsername("test_user")
                    .withPassword("test_password");

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "test_user");
        registry.add("spring.rabbitmq.password", () -> "test_password");
        registry.add("spring.rabbitmq.virtual-host", () -> "orders");

        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.sql.init.mode", () -> "always");
    }

    @Autowired
    OrderPublisher publisher;

    @Autowired
    InventoryProjectionService projection;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void consumerAcceptsV1AndV2() {
        String id1 = "ORD-IT-V1-" + UUID.randomUUID();
        String id2 = "ORD-IT-V2-" + UUID.randomUUID();

        publisher.publish(new OrderContract.NewOrderRequest(
                id1, 1000, "VND", 1, null));
        publisher.publish(new OrderContract.NewOrderRequest(
                id2, 2000, "VND", 2, "MOBILE"));

        await().atMost(Duration.ofSeconds(20))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> {
                    Integer count = jdbc.queryForObject(
                            "SELECT COUNT(*) FROM inventory_order " +
                                    "WHERE order_id IN (?, ?)",
                            Integer.class, id1, id2);
                    assertThat(count).isEqualTo(2);
                });

        String channel1 = jdbc.queryForObject(
                "SELECT sales_channel FROM inventory_order WHERE order_id=?",
                String.class, id1);
        String channel2 = jdbc.queryForObject(
                "SELECT sales_channel FROM inventory_order WHERE order_id=?",
                String.class, id2);
        assertThat(channel1).isEqualTo("UNKNOWN");
        assertThat(channel2).isEqualTo("MOBILE");
    }

    @Test
    void applicationLedgerIsIdempotent() {
        String eventId = UUID.randomUUID().toString();
        String orderId = "ORD-IT-IDEMP-" + UUID.randomUUID();
        var normalized = new OrderContract.NormalizedOrder(
                eventId, orderId, 5000, "VND",
                "WEB", Instant.now(), 2);

        // Test DB deterministically: same logical event processed twice.
        assertThat(projection.applyOnce(normalized)).isTrue();
        assertThat(projection.applyOnce(normalized)).isFalse();

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM inventory_order WHERE order_id=?",
                Integer.class, orderId);
        assertThat(count).isEqualTo(1);
    }
}
```

Run from the project:

```bash
mvn test
```

**Practical note:** A Docker daemon must be running for Testcontainers; `rabbitmq:4-management` and `postgres:16-alpine` here are illustrative images, whereas CI/production should pin digests/versions and follow registry policies. `@DynamicPropertySource` binds dynamically assigned Docker ports rather than relying on host ports `5672/5432` from a running Compose stack.

These tests cover the **v1/v2 happy path** and **database idempotency**. `applicationLedgerIsIdempotent` calls the service directly; it is **not** proof that RabbitMQ delivered the message twice and the consumer ACKed both. To prove broker redelivery, write a dedicated fault-injection/duplicate-publish integration test asserting message IDs, broker state, and bounded waits.

### 14.2. Essential Assertions to Add

A production-grade integration test suite should cover:

1. **Publisher confirm:** await future with timeout, assert ACK; check returned message separately.
2. **Wrong routing key:** mandatory return arrives; broker may still confirm ACK.
3. **Missing `schemaVersion`:** consumer rejects and DB inserts no row.
4. **Unsupported v3:** message routes to DLQ per lab config and main queue does not get stuck in a redelivery loop.
5. **Duplicate publish:** two attempts with same event ID produce one projection/processed-ledger row.
6. **DB failure:** transaction rolls back, never ACKs business success; retries/DLQs per strategy.
7. **Restart/reconnect:** unknown confirms and redeliveries create zero duplicate side effects.
8. **v1 backlog post-rollout:** v2 consumer still processes v1 even when producer already emits v2.

In asynchronous tests, use Awaitility or deadline-bounded polling instead of a fixed `Thread.sleep(5000)`. Polling should not hammer the Management API or consume messages from real queues solely for assertions.

## 15. Retries, DLQ, and Error Classification

### 15.1. Basic Lab Behavior: Reject Without Requeue

In Section 6 config, `spring.rabbitmq.listener.simple.default-requeue-rejected=false` combined with a DLX on the main queue behaves as:

```text
JSON invalid / unsupported schemaVersion
  -> onEvent throws
  -> Spring container rejects without requeue
  -> RabbitMQ attempts dead-letter to demo.orders.dlx
  -> routing key order.created.failed
  -> demo.inventory.failed (DLQ)
```

This path is transparent and avoids hot requeue loops, yet **is unsuitable for handling transient DB/network errors**: a momentary DB blip would immediately push messages into the DLQ. Production should classify **permanent vs. transient** failures and configure bounded/delayed retries.

### 15.2. Optional Lab Extension: Bounded Listener Retry

To test a three-attempt retry **for retryable failures** in a separate lab, add the dependency (if not already present):

```xml
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
```

A customized `SimpleRabbitListenerContainerFactory`:

```java
package com.example.rabbitcontract;

import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabRetryConfiguration {
    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 2000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }
}
```

**Do not drop this optional class into the baseline without adjusting test expectations.** With this interceptor, even permanent JSON errors will retry three times before rejecting. Production designs should **never retry** `InvalidContractException`/schema mismatches/authorization errors; retry only transient errors (DB timeouts/network glitches) with a retry budget, backoff/jitter, DLQ, monitoring, and operator replay. Use a `RetryTemplate` with an exception classifier/custom recoverer, or an approved delayed-retry queue architecture; check exact APIs/behavior against your Spring AMQP version.

### 15.3. Dead-Lettering Is Not a Guaranteed Backup

Dead-lettering works through exchanges, bindings, and queue types/versions. If the DLX/target queue does not exist, routing fails, or the broker/target fails, never assume every message safely lands in the DLQ. Quorum queues offer at-least-once dead-lettering options under specific conditions, differing from the at-most-once default; achieving high RPO guarantees requires testing on your exact RabbitMQ version. For events that must never be lost, transactional outbox + consumer idempotency + reconciliation remain essential.

### 15.4. Triaging DLQ by Contract Version

| DLQ reason / context | Example | Resolution |
| --- | --- | --- |
| `InvalidContractException` | Unknown v3, wrong field type, missing `orderId` | Quarantine and notify contract owner; never auto-replay before fixing producer/consumer |
| DB outage | PostgreSQL timeout or connection refused | Restore DB; perform bounded/idempotent replay after transaction check |
| Domain conflict | Same `orderId` with different `eventId` | Investigate duplicate source/semantic conflict; never delete rows just to "rerun" |
| Wrong binding / unroutable | Mandatory message returned before entering queue | Fix exchange/key/binding; replay from source/outbox since DLQ likely lacks it |
| Quorum unavailable | Queue lost majority in cluster | Restore voting members/leader per playbook; never force-reset |
| Expired / overflow | TTL too short, queue hit max-length | Review retention/capacity/policy and verify data is still valid to replay |

**Never design an infinite TTL/DLX retry loop.** For poison messages, repeated deliveries only add load and hide the root cause. When replaying from the DLQ, keep `eventId`, preserve the original `schemaVersion`, and record a new `attemptId` per replay attempt.

## 16. Rolling Out v1 → v2 Without Breaking Consumers

### 16.1. Rollout Phase Diagram

```mermaid
flowchart TD
    A["Phase 0: v1 producer, v1 consumers"] --> B["Phase 1: deploy v1+v2 capable consumers"]
    B --> C["Verify v1 backlog and synthetic v2 event"]
    C --> D["Phase 2: enable v2 producer via feature flag/canary"]
    D --> E["Monitor versions, DLQ, errors, business commits"]
    E --> F["Phase 3: v2 stable, stop emitting v1"]
    F --> G["Phase 4: after retention + replay window, consider removing v1 parser"]
```

### 16.2. Phase 0 — Inventory Existing Contracts

Document:

- Which services produce/consume `OrderCreated` v1, with their frameworks and versions.
- Which queues hold v1 backlogs, TTL/retention/DLQ policies, and replay sources.
- Whether Java consumers enforce strict `schemaVersion==1`, custom converters, unknown-field policies, or enum assumptions.
- Existing contract tests and schema approval owners.
- Whether `occurredAt`, `totalMinor`, and `currency` have stable semantics.

Do not search only for `@RabbitListener` in a single repository; consumers in other languages or downstream Shovel/Federation bridges may exist.

### 16.3. Phase 1 — Upgrade Consumers First

Deploy consumers with `decode v1+v2` as in Section 8. Verify:

1. Remaining v1 messages still commit to the DB with channel `UNKNOWN`.
2. A synthetic v2 message routes properly, commits, and avoids the DLQ.
3. Missing optional v2 fields apply defaults; invalid types reject visibly.
4. ACK callbacks, transactions, and idempotency remain intact across restarts/redeliveries.

**Do not enable producer v2** while any single consumer instance on the shared queue still accepts only v1; RabbitMQ competing consumers can route v2 to that older instance, failing part of traffic.

### 16.4. Phase 2 — Gradually Enable Producer v2

Use an **application-level** feature flag/canary, not RabbitMQ cluster feature flags. Shift a small percentage to v2 and ramp up while watching:

- Valid publisher confirm/return/NACK/unknown rates.
- Consumer decode success broken down by `schemaVersion`.
- DLQ/poison/retry rates and v1/v2 event counts.
- Business projection/currency/`totalMinor` correctness and idempotency.
- Oldest message age and backlog while mixed versions run during deployment.

Never use a new optional field as an excuse to drop `schemaVersion` or remove older required fields.

### 16.5. Phases 3–4 — Safely Deprecating v1

Remove the v1 parser only once evidenced by:

- v1 producers have stopped emitting and all connectors/replay jobs are updated.
- Main queues, retry queues, DLQs, and long-term archives hold zero remaining v1 messages **or have a dedicated migration/replay path**.
- Audit retention and business recovery windows have elapsed.
- Consumer owners confirm no rollback to v1 producer is possible.
- Contract registry/schema docs and consumer tests lock in the deprecation.

Seeing `ready=0` at one instant **does not** prove no v1 events remain in the DLQ or pending outbox replays.

### 16.6. When a Change Is Truly Breaking

If changing currency units, removing a required field, renaming an event type, or splitting events, do not abuse "v2 optional additions" to hide semantic shifts. Options include:

- A new event type (`OrderCreatedVNext` or a clearer semantic name) with explicit routing/queue ownership.
- Supporting both old and new contracts in parallel during a transition window with canonical boundary translation.
- Version-aware bridges/upcasters tested against historical and NULL/missing cases.
- Blue-green/cohort cutover when consumer groups cannot upgrade simultaneously.

**Dual-publishing** the same logical event in two formats can trigger duplicate business side effects if both queues feed one processor. Maintain stable IDs, isolate routes/consumers, and reconcile rather than emitting both and assuming RabbitMQ deduplicates.

## 17. Version-Aware Logging, Tracing, and Metrics

### 17.1. Minimum Structured Logs

| Source | Log event | Required fields |
| --- | --- | --- |
| HTTP/producer | `order.event.accepted` | `eventId`, `schemaVersion`, synthetic/anonymized order ID, `occurredAt` |
| Publisher | `rabbit.publish.attempt` | `eventId`, `attemptId`, exchange, routingKey, vhost, version |
| Publisher | `rabbit.publish.outcome` | `eventId`, `attemptId`, ACK/RETURN/NACK/UNKNOWN, latency |
| Consumer | `rabbit.consume.received` | `eventId`, version, queue, redelivered, `traceId` if present |
| Consumer | `inventory.business.committed` | `eventId`, `newlyProcessed`/duplicate, version, duration |
| Consumer | `inventory.business.failed` | `eventId`, errorType/category, version |
| DLQ/quarantine | `contract.dlq.observed` | `eventId` if readable, original queue, death reason, `schemaVersion` |

Log UTC timestamps, service identity, and environment. Never log full JSON payloads containing PII or customer data; use correlation IDs and redacted fields. If `decode` fails before extracting `eventId`, log message size, queue, `contentType`, failure reason, and trusted AMQP header IDs without dumping raw payloads into logs.

### 17.2. Bounded-Cardinality Micrometer Counters

Example incrementing a counter in the consumer after successful decoding:

```java
// Illustrative snippet with an injected MeterRegistry.
metrics.counter(
        "app.rabbit.contract.received",
        "eventType", "OrderCreated",
        "schemaVersion", Integer.toString(event.sourceSchemaVersion()))
    .increment();
```

In the lab you can report series such as:

```text
contract_received_total{eventType="OrderCreated",schemaVersion="1"}
contract_received_total{eventType="OrderCreated",schemaVersion="2"}
contract_rejected_total{reason="unsupported_version"}
publish_outcome_total{outcome="returned"}
consumer_commit_total{result="duplicate"}
dlq_messages_ready
outbox_oldest_pending_seconds
```

These names are **suggested custom metrics**, not all emitted automatically by RabbitMQ/Micrometer. Spring Actuator/Prometheus export may transform series names per naming conventions; inspect the live endpoint. **Never attach `eventId` or `attemptId` as metric labels** because cardinality grows with message volume.

### 17.3. Mandatory Signals Before Expanding v2

- Decode success rate for versions 1 and 2, plus rejection counts for v3/unknown.
- Publisher confirm ACK paired with **returned** must alert as a routing failure.
- Oldest pending publisher confirm and `UNKNOWN` attempt count; a success p99 histogram can hide hung attempts.
- Queue `messages_ready`/`messages_unacknowledged`, consumer count, delivery/ACK/redelivery rates.
- DLQ ready/oldest age and `x-death` reasons; broker dead-letters differ across rejected/expired/overflow.
- PostgreSQL commits/s, duplicate detections, latency, and DB pool saturation.
- Business projection correctness, not just queue depth.
- Quorum member availability and disk/memory alarms under rising load.

### 17.4. Distributed Tracing Across AMQP

You can propagate `traceparent` via AMQP headers using compatible Micrometer Observation/OpenTelemetry instrumentation. However, a trace ID **never replaces** an event ID:

- Traces can be sampled out or expire after retention.
- An event can be replayed under a new trace.
- A workflow can span multiple events sharing one correlation ID.
- Logged IDs and the database processed ledger remain necessary for long-term reconciliation.

Standardize on UTC timestamps; measure single-process durations with monotonic clocks. Never subtract two wall-clock timestamps from skewed VMs to report precise latency.

## 18. Security and JSON Payload Constraints

### 18.1. Validate Before Deserializing or Committing

The lab codec caps bodies at `64 KiB` and validates data types, UUIDs, ISO timestamps, currency codes, non-negative amounts, enums, and schema versions. In production, add:

- JSON nesting depth limits and array item caps if v3 introduces item lists.
- Protection against oversized payloads, decompression bombs, and malicious JSON (if compression is accepted).
- Clock-skew bounds checking `occurredAt` isn't too far in the future or overly stale per business policy.
- Versioned JSON Schema validation in CI or at runtime when needed.
- Allowlisted event types/versions; never enable polymorphic default typing on untrusted payloads.
- Scoped consumer access per vhost/queue: producers need publish permissions only, consumers need consume/ACK permissions only.

### 18.2. Never Trust Headers When They Contradict the Body

RabbitMQ's `headers.schemaVersion` is sender-supplied metadata. Consumers must cross-check it against `payload.schemaVersion` when both exist. Never assume "the `schemaVersion` header always wins" when the body disagrees; that is a contract violation.

In the lab, `InventoryListener` validates `messageId` and `schemaVersion` if those headers are present. Production may mandate those headers by contract; if adopting that policy, account for historical messages that may lack them.

### 18.3. Credentials and Transport

| Layer | Lab | Production requirement |
| --- | --- | --- |
| RabbitMQ AMQP | Plaintext `5672` on Docker loopback | TLS/AMQPS, certificate validation, network inbound controls |
| Management API | Local-only `15672` in Compose | Private network/VPN, TLS, RBAC, least privilege; never public |
| RabbitMQ user | Single lab account with declare rights | Separate topology admin, producer, and consumer accounts |
| PostgreSQL | Local user/password from env | Secrets manager, TLS, minimal schema/query privileges, backups, migrations |
| Logs/metrics | Local stdout/Actuator | Redaction, retention, scoped access, no high-cardinality labels |
| Erlang cookie | Container-managed in lab | Protect as cluster admin secret; never expose in repos/CI logs |

When running on Kubernetes, inject secrets via an approved Secrets Manager/External Secrets integration, enforce `NetworkPolicy` on AMQP/Management/DB ports, and never expose broker admin endpoints through unauthenticated ingress.

### 18.4. JSON Versioning and Sensitive Data

Adding a v2 field is a **data classification** change that can affect privacy. `salesChannel` here is benign, whereas adding email, street address, or tokens in v3 requires evaluating which consumers see the field, whether logs redact it, DLQ retention, and replay permissions. Fanout bindings can copy payloads to multiple teams—versioning cannot substitute for access control.

## 19. Diagnostic Table When Lab or Production Misbehaves

| Symptom | Hypothesis | How to check | Remediation |
| --- | --- | --- | --- |
| Spring app fails startup with `Connection refused` | RabbitMQ/PostgreSQL not healthy yet or wrong host | `docker compose ps`; host vs. Compose network | Start services and fix addresses; don't alter schemas |
| `ACCESS_REFUSED` declaring queue | Wrong vhost or permissions | `rabbitmqctl list_vhosts/list_permissions`; effective app env | Grant minimal lab topology rights or use IaC admin |
| `PRECONDITION_FAILED inequivalent arg` | Existing resource has different queue type/arguments | `list_queues`/UI definitions | Don't delete data; run migration or new lab queue |
| HTTP POST returns `202` yet DB lacks row | Broker confirm/consumer unfinished | Publish outcome, queue ready/unacked, listener logs, PostgreSQL | Separate layers; never conclude from HTTP 202 |
| Publisher outcome `RETURNED` | Wrong exchange/key/binding/vhost | `list_exchanges/list_bindings` and routingKey; mandatory | Fix routing contract; replay idempotently from source |
| Publisher timeout/UNKNOWN | Connection lost or slow broker/alarms | Pending confirms, node/queue health, network, logs | Never mark permanently failed; bounded outbox retry |
| Queue ready rises, `consumers=0` | Listener unregistered, auth/config bug | `list_queues consumers`, Spring listener startup logs | Fix listener/credentials and drain backlog |
| Ready low, unacked high | Slow prefetch/DB, pending ACKs | Processing p99, DB pool, listener concurrency, ACK mode | Tune capacity/DB; never purge |
| Version 3 enters DLQ | Consumer does not support version yet | Contract exception, DLQ/`x-death` | Upgrade consumer/bridge per plan; don't ignore version |
| v2 `salesChannel=null` fails | Contract requires string if field is present | Codec tests, JSON Schema, DLQ reason | Fix producer or amend contract via review |
| Backlogged v1 fails after release | Updated consumer accidentally handles only v2 | Decode logs, DLQ versions, contract tests | Restore v1 parser and replay idempotently |
| Duplicate event doubles projection | Missing unique key/idempotency | `processed_event` ledger, `eventId`/`attemptId`, DB | Add durable unique key; deduplicate before side effect |
| DLQ stays empty despite rejections | Missing DLX binding, target down, or dead-letter settings | `list_bindings`/policy/queue state | Fix topology; never assume DLX is guaranteed storage |
| String `totalMinor` rejected | JSON type drift vs. contract | JSON Schema + decode exception | Fix serializer/producer; never coerce silently |
| Quorum queue loses majority | Node/replica offline; single-node lab stopped | Queue status/cluster status | Restore voting members; never force reset |
| Spring consumer logs committed yet redelivers | Connection closed after DB commit before broker ACK | DB ledger, reconnect logs, redelivered flag | Keep consumer idempotent; don't try to prevent every duplicate |
| DB error occurs yet queue is empty | Handler swallowed exception or noAck active | Effective ACK mode, transactional code, DB | Throw/reject properly; never ACK before commit |
| v2 works only after upgrading all consumers | Strict old readers reject `schemaVersion=2` | Version inventory, per-instance DLQ logs | Consumer-first rollout, producer feature flag |

**Never run** `rabbitmqctl reset`, `force_reset`, `forget_cluster_node`, `purge_queue`, or delete the DLQ just because the lab fails; those commands destroy data and forensic evidence in real environments.

## 20. Test Matrix Before Approving Contract v2 Rollout

Each test records `eventId`, `schemaVersion`, producer outcome, queue/consumer observations, DB transaction result, DLQ state if applicable, and finite timeouts. Fault-injection cases run only in isolated lab/staging brokers and DBs.

| ID | Test condition | Proof required |
| --- | --- | --- |
| **T01** | v1 producer → v1-capable consumer | Valid JSON, projection row committed |
| **T02** | v2 producer → v2-capable consumer | `salesChannel=MOBILE` persisted, older fields unchanged |
| **T03** | v2 consumer reads backlogged v1 message | Upcasts to `salesChannel=UNKNOWN` |
| **T04** | v2 omits `salesChannel` | Defaults to `UNKNOWN` per contract without throwing |
| **T05** | v2 sets `salesChannel=null` | Rejects because supplied value is not a string |
| **T06** | v2 sets `salesChannel=TABLET` | Rejects enum value outside contract |
| **T07** | Unsupported `schemaVersion=3` | Consumer rejects, DB does not commit, DLQ monitored |
| **T08** | Missing `schemaVersion` | Does not silently default to 1 or 2 |
| **T09** | `schemaVersion` as string `"2"` | Rejects because field must be JSON integer |
| **T10** | `eventType` other than `OrderCreated` | Rejects wrong event family instead of deserializing blindly |
| **T11** | Non-UUID `eventId` | Rejects; never writes bad ID to processed ledger |
| **T12** | `occurredAt` without UTC `Z` | Rejects per lesson contract |
| **T13** | Missing or blank `payload.orderId` | Rejects, inserts no projection |
| **T14** | `totalMinor` as JSON string | Rejects type drift, no silent conversion |
| **T15** | `totalMinor=-1` or overflows signed 64-bit | Rejects without overflowing to wrong values |
| **T16** | Currency not 3 uppercase letters | Rejects; never assumes another currency |
| **T17** | JSON event larger than 64 KiB | Codec rejects early without unbounded heap allocation |
| **T18** | Header `schemaVersion` contradicts body | Consumer rejects inconsistent contract |
| **T19** | `messageId` header differs from body event ID | Consumer rejects rather than deduping on wrong key |
| **T20** | Wrong routing key | Mandatory return; confirm ACK never called delivered success |
| **T21** | Correct routing key/binding | Confirm ACK/no return, queue receipt, DB commit |
| **T22** | Publisher loses connection while confirm pending | `UNKNOWN`, keeps event ID, controlled retry |
| **T23** | Publish same event ID twice | Two attempts may deliver twice, yet one projection row |
| **T24** | DB rolls back before commit | Not marked business success; rejects/retries/DLQs per policy |
| **T25** | DB commits then connection closes before ACK | Redelivery produces zero duplicate side effects |
| **T26** | Zero registered consumers | Queue ready rises; producer may still confirm ACK |
| **T27** | High prefetch with slow DB | Unacked rises; never infer `ready=0` means processed |
| **T28** | Missing DLX/binding | Alert on dead-letter failure/retention gap; never promise guaranteed DLQ |
| **T29** | Strict v1 consumer still running when v2 enabled | Rollout gate blocks or tests detect DLQ/schema mismatch |
| **T30** | App restarts after DB wrote processed ledger | Duplicate delivery creates no new projection |
| **T31** | Same `orderId` with different `eventId` | Domain conflict rolls back; not treated as same-event duplicate |
| **T32** | Fanout/alternate exchange topology change | Consumer gets expected queue per contract; broker ACK ≠ business routing |
| **T33** | Broker quorum node unavailable | Distinguish queue majority from TCP listener/process alive |
| **T34** | Observability missing a metric series | Never interpret `no data` as healthy zero |
| **T35** | Canary v2 in staging followed by v1 replay | Both versions commit cleanly with no abnormal DLQ spike |

### 20.1. Tests Required in Fast CI

At minimum:

```text
Contract unit tests:
  v1 -> normalized v2 model
  v2 -> normalized model
  null/invalid optional field -> reject
  unsupported schemaVersion -> reject
  missing/typed-wrong required fields -> reject
  timestamp UUID/ISO-8601 constraints -> reject

Integration tests:
  RabbitTemplate -> exchange -> quorum queue -> @RabbitListener -> Postgres
  publisher ACK and mandatory return outcomes
  v1/v2 producer-consumer compatibility
  DB transaction rollback and duplicate-event idempotency
  dead-letter path for unsupported schema
  bounded asynchronous assertions with deadline
```

If CI runtime is constrained, run contract tests on every commit and integration/fault tests in pipeline stages. **Never skip integration tests before changing a producer's `schemaVersion`**, as Jackson unit tests do not verify exchanges, bindings, ACKs, or DB transactions.

### 20.2. Defining PASS/FAIL at the Proper Layer

- **PASS encode/decode:** codec parses JSON accurately, broker untested.
- **PASS routing:** message reaches expected queue without return, DB untested.
- **PASS consumer:** listener ran, yet DB transaction might roll back.
- **PASS business:** processed ledger and projection committed cleanly with zero duplicate side effects.
- **PASS reliability:** across retries/failover, every logical event reaches a business outcome or clear terminal/quarantine state; never demand RabbitMQ "never redeliver."

Never collapse all of these into one boolean `messageSentSuccessfully`.

## 21. Extension Exercises

### Exercise A — Write a v1/v2 Consumer and Explain Defaults

Given JSON:

```json
{
  "eventId": "95a4f57d-34b1-4a85-aa63-84dc88585440",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T09:00:00Z",
  "payload": {
    "orderId": "ORD-EXP-A",
    "totalMinor": 32000,
    "currency": "VND"
  }
}
```

Write the resulting `NormalizedOrder` and explain why `salesChannel=UNKNOWN` does not mean the v1 producer explicitly sent `"UNKNOWN"`. State the risk if business logic treats a synthesized default as a verified customer input.

### Exercise B — Breaking Change Despite Valid JSON Types

A v3 producer keeps `totalMinor` as an integer yet silently switches units from minor currency units to major currency units. JSON Schema **cannot** catch that semantic shift. Design a new contract/version, migration rule, and test alerting on monetary mismatch before the consumer computes totals.

### Exercise C — Replaying the Same Event ID After `UNKNOWN` Confirm

A producer publishes `eventId=E`, the broker persists it, and the connection drops before confirm arrives. The producer retries with a new attempt ID. Design the outbox state table and tests:

- How must the `UNKNOWN` outcome be recorded?
- Which unique key blocks duplicates at the consumer?
- If a payment API was already invoked on the first attempt, what must the external API's idempotency key be?
- When may the logical event be marked complete?

### Exercise D — Schema v2 Adding List Items

Propose `schemaVersion=3` adding `payload.items` containing line items. Design a JSON Schema bounding `minItems`/`maxItems`, SKU, non-negative quantities, and unit prices; specify the invariant tying `totalMinor` to the sum of items. If v3 requires `items`, can v1/v2 be upcast into valid data, or is a new contract/event type required?

### Exercise E — Prioritizing Consumer-First Rollout

A system runs 20 consumers on the same queue: 15 have the v1+v2 parser while 5 still support only v1. Should you enable producer v2 at 5%? Explain using competing-consumer mechanics and compare two options: finishing the reader rollout first vs. splitting cohort queues/routing under control.

### Exercise F — DLQ Schema Mismatch Incident

Post-rollout, the DLQ accumulates 3,000 messages with `schemaVersion=3` unsupported by Inventory. Write a runbook:

1. Isolate the affected message group and count impacted event IDs.
2. Halt/roll back the feature flag emitting v3.
3. Inspect payload semantics and version compatibility.
4. Patch parser/schemas/tests and validate in staging.
5. Perform bounded/idempotent replay while checking the processed ledger and backlog.
6. When must replay halt to prevent duplicate business side effects?

### Exercise G — Evaluating What `202` and `ACK` Actually Prove

HTTP returns `202`, `RabbitTemplate` sends without throwing, publisher receives confirm ACK, yet the consumer database has zero rows. List **at least four** distinct root-cause paths (misrouting, TTL, DLX, offline listener, early ACK, DB failure, etc.) and how to observe each.

### Exercise H — Adding an Optional Field with Sensitive Data

Product wants to add `customerEmail` in v3 for reporting convenience. Analyze access across all queue bindings, DLQ retention, log redaction, encryption, and data minimization. Why can "merely adding an optional field" still require a security review?

## 22. Pre-Production Checklist

### 22.1. Contract and Data Design

- [ ] `OrderCreated` event family owner assigned; v1/v2 schemas immutable.
- [ ] Envelope fields and `eventId`/`occurredAt` semantics standardized.
- [ ] `totalMinor` is integer with standardized currency/unit rules.
- [ ] v2 adds only optional fields with business-owner-approved defaults.
- [ ] Consumer validates types/lengths/enums/size and rejects unsupported versions.
- [ ] JSON Schema/contract tests (including semantic compatibility) and format assertions if needed.
- [ ] No reliance on Java FQCNs or automatic polymorphic deserialization as a public contract.
- [ ] Plan in place to retain the v1 parser throughout backlog/DLQ/replay retention windows.

### 22.2. RabbitMQ Topology and Reliability

- [ ] Exchanges/types/routing keys/bindings/queues/vhost declared and tested.
- [ ] Queue type and replication/majority sized to production SLO (never inferred from 1-node lab).
- [ ] Publisher correlated confirms and mandatory returns enabled and measured.
- [ ] HTTP 202 / send returned / confirm ACK / business commit clearly separated in metrics.
- [ ] Pending confirms and `UNKNOWN` outcomes have deadlines, bounded retries, and durable outbox per RPO.
- [ ] Consumer ACKs after business commit; exceptions never swallowed.
- [ ] Transient retries use backoff, retry budget, and terminal DLQ; poison schemas never retry forever.
- [ ] DLX/DLQ/permissions/dead-letter guarantees tested for your exact queue type and broker version.
- [ ] Never delete/redeclare queues on argument mismatch; follow migration plans.

### 22.3. Database and Idempotency

- [ ] Unique key `(consumer_name,event_id)` exists and is transactionally enforced.
- [ ] Projection write and processed-event marker commit/roll back together.
- [ ] Duplicate events never produce double inventory/payment side effects.
- [ ] Same `orderId` with distinct `eventId` classified as a domain conflict.
- [ ] External API side effects carry idempotency keys or saga/outbox protection.
- [ ] DB schema managed by a migration tool, never ad-hoc `schema.sql` auto-init in production.

### 22.4. v2 Rollout and Observability

- [ ] **All** consumers support v1+v2 before turning on v2 on shared queues.
- [ ] Canary v2 producer passed contract + E2E tests with rollback/feature flag ready.
- [ ] v1 backlog, retry queues, DLQs, and long-term replays inventoried.
- [ ] Metrics broken down by `schemaVersion`, decode success/reject, DLQ, ACK/return/unknown, and business commits.
- [ ] Logs include `eventId`/`attemptId` and UTC timestamps without sensitive payloads.
- [ ] Missing dashboard data (`no data`) clearly distinguished from genuine zero.
- [ ] Alerts have owners/runbooks and a hard STOP if unknown schemas or data corruption rise.
- [ ] Do not remove v1 parser solely because `ready=0` at one instant.

### 22.5. Security

- [ ] TLS, certificate hostname verification, network restrictions, and least-privilege user permissions.
- [ ] Zero secrets in Git, Docker images, logs, or shell history.
- [ ] Management API/Actuator/Prometheus not exposed publicly without controls.
- [ ] JSON validation/size limits and trusted schema/version dispatch enforced.
- [ ] PII/data classification, DLQ retention, and replay access reviewed.

## 23. Self-Check Questions

1. Why must a JSON contract remain independent of the producer's Java class name?
2. How does envelope `eventId` differ from `attemptId`?
3. Why does publisher confirm ACK not equal consumer DB commit?
4. Why can an unroutable publish still receive a confirm ACK?
5. What problems do `mandatory` and publisher returns solve?
6. Where should `schemaVersion` live, and why must header and body never disagree?
7. In v2, `salesChannel` is optional; do missing vs. `null` mean the same thing?
8. Why isn't adding an optional JSON field enough to guarantee strict older consumers can read it?
9. Why must v1+v2-capable consumers roll out before v2 producers?
10. How does `JsonNode`/version dispatch differ from deserializing straight into a v2 DTO?
11. Why must unknown versions never be deserialized as v2?
12. How can format assertion settings in JSON Schema affect UUID/`date-time` validation?
13. Why use integer `totalMinor` instead of `double`?
14. If you change currency units while keeping JSON integer type, is that a breaking change?
15. What is `MessageProperties.CONTENT_TYPE_JSON`, and can content type conflict with payload bytes?
16. Why does `.quorum()` on a single-node broker lack HA?
17. Does a DLX guarantee 100% DLQ delivery across every failure mode?
18. Is Spring `acknowledge-mode: auto` equal to RabbitMQ Java Client `autoAck=true`?
19. If the DB commits yet ACK never reaches the broker, can the message redeliver?
20. Why must the unique constraint live in a durable database rather than an in-memory `Set`?
21. How do the roles of `ON CONFLICT DO NOTHING` differ across the two lab tables?
22. When the same `orderId` arrives with a different `eventId`, why signal a domain conflict?
23. What is wrong with treating HTTP 202 from the controller as a processed event?
24. Why don't codec unit tests prove exchanges, bindings, and consumers work?
25. How does Testcontainers' dynamic host/port binding reduce dev-machine coupling?
26. Why does blindly retrying every error slow queues and bloat DLQs?
27. When replaying a v1 event from the DLQ after a v2 deployment, what must be preserved and verified?
28. Why shouldn't `eventId` be used as a Prometheus label?
29. When should you introduce a new event type instead of extending `OrderCreated`?
30. What criteria prove a v2 rollout succeeded at the **business layer**?

## 24. Version-Specific Reference Documentation

- RabbitMQ **Exchanges**: https://www.rabbitmq.com/docs/exchanges
- RabbitMQ **Publishers, Routing and Mandatory**: https://www.rabbitmq.com/docs/publishers
- RabbitMQ **Consumer Acknowledgements and Publisher Confirms**: https://www.rabbitmq.com/docs/confirms
- RabbitMQ **Quorum Queues**: https://www.rabbitmq.com/docs/quorum-queues
- RabbitMQ **Dead Letter Exchanges**: https://www.rabbitmq.com/docs/dlx
- RabbitMQ **Monitoring**: https://www.rabbitmq.com/docs/monitoring
- Spring AMQP **Reference Documentation**: https://docs.spring.io/spring-amqp/reference/
- Spring Boot **Reference Documentation**: https://docs.spring.io/spring-boot/reference/
- JSON Schema **Draft 2020-12**: https://json-schema.org/draft/2020-12
- Testcontainers **RabbitMQ Module**: https://java.testcontainers.org/modules/rabbitmq/

RabbitMQ, Spring Boot, Spring AMQP, Jackson, Java, and Testcontainers vary across releases in APIs and behavior. Before production use, consult documentation and release notes for the **exact versions deployed**, particularly publisher callbacks, retry interceptors, quorum dead-lettering, Operator behavior, JSON Schema format assertions, and security configuration. All hostnames, URLs, and data in this lesson are illustrative.

**Completion criteria:** learners stand up the RabbitMQ + PostgreSQL lab and Spring Boot publisher/consumer; define `OrderCreated` v1/v2 JSON contracts with envelope/`schemaVersion`; publish v1/v2 over AMQP with content type, correlated publisher confirms, and mandatory returns; decode/validate/upcast v1 into a normalized model; commit PostgreSQL atomically with a unique event ledger preventing duplicates; observe rejection/DLQ on invalid schemas; test routing, unknown confirms, redelivery, and bounded retries; roll out dual-version consumers **before** v2 producers; and verify acceptance via publisher outcomes, queue state, **and business DB commits**—never merely HTTP 202 or `ready=0`.

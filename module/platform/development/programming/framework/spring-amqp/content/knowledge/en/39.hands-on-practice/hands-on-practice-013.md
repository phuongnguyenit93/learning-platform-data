# Completing integration testing, tracing, and operations dashboards

## 1. Objectives of the capstone hands-on lab

In the **Hands-on Practice** chapter of the **SPRING_AMQP** module, the goal is no longer writing a standalone `RabbitTemplate` or `@RabbitListener`, but **proving that the asynchronous system works and observing it when failures occur**.

This lab builds a small flow:

1. An HTTP API receives an order creation request and publishes `OrderCreated` via `RabbitTemplate`.
2. RabbitMQ routes using a **direct exchange → binding → durable queue**.
3. The `@RabbitListener` consumer reads JSON, validates it, writes a PostgreSQL projection using an **idempotency key**, and then lets the container ACK.
4. Invalid payloads go through **reject without requeue → dead-letter exchange (DLX) → DLQ**.
5. The producer enables **correlated publisher confirms** and **mandatory returns** to distinguish broker publish receipt from unroutable messages.
6. Testcontainers starts **real RabbitMQ + PostgreSQL** for integration tests; JUnit 5 and Awaitility verify asynchronous outcomes.
7. Micrometer Observation creates traces across publisher/listener; Zipkin displays traces; Prometheus scrapes application and broker metrics; Grafana presents dashboards and alerts.

**Expected deliverables from this lab:**

- A test suite proving **happy path, idempotency, invalid payload → DLQ, unroutable publish, and behavior under transient errors**.
- Ability to trace a single message across HTTP → RabbitTemplate → RabbitMQ → @RabbitListener → PostgreSQL via a **trace**, while distinguishing trace IDs from event IDs.
- A dashboard answering: does the queue have a backlog, are consumers attached, what is the throughput, are processing failures/duplicates rising, is the DLQ growing, and what do latency/confirms look like.
- A **runbook** and **example alert thresholds** so action is taken based on evidence rather than a single chart.

**Scope limits:** implementation targets **Spring Boot 3.5.x + Spring AMQP 3.2.x, Java 17+, and RabbitMQ AMQP 0.9.1**. This is a guided lab, **not pre-built code running in the current repository**. When using Spring Boot 4.x/Spring AMQP 4.x or RabbitMQ AMQP 1.0 (`RabbitAmqpTemplate`), verify property names, dependencies, and observability APIs against your target version before migrating the blueprint.

## 2. Verifiable completion criteria

| ID | Criterion | Required evidence |
| --- | --- | --- |
| AC-01 | Exchange/queue/binding/DLX work | Publish JSON → message enters main queue; invalid JSON → DLQ |
| AC-02 | Producer knows publish ACK, NACK, return | `CorrelationData.getFuture()` + `getReturned()` and wrong routing key test |
| AC-03 | Consumer persists data durably | Query PostgreSQL from a separate transaction for the exact `orderId` |
| AC-04 | Duplicate handling is safe | Send the same event twice or two events with the same business key; projection does not double |
| AC-05 | Timeouts are not masked | Tests use bounded polling; wait failures print diagnostics |
| AC-06 | Tracing across AMQP | An exported trace contains linked publisher and listener spans |
| AC-07 | Application metrics exist | `/actuator/prometheus` exposes custom metrics and Spring Rabbit Observation |
| AC-08 | Broker metrics exist | RabbitMQ `/metrics/detailed` exposes ready, unacked, consumers, delivery/ack |
| AC-09 | Dashboard has actionable panels | Backlog, throughput, redelivery, duplicates, DLQ, consumer count, latency |
| AC-10 | Alerts and runbook exist | Example alerts for backlog + consumer=0, growing DLQ, publisher NACK/return |
| AC-11 | Tests are repeatable in CI | Isolated containers, no `Thread.sleep` for business assertions |
| AC-12 | Business outcome is not confused with broker state | ACK/confirm, DB commit, and business success are measured separately |

**Do not treat "tests green" as sufficient** if a test only verifies that a method was called. What must be proven is that state was **committed** in the DB and actually occurred in RabbitMQ.

## 3. Architecture and observability boundaries

```mermaid
flowchart LR
    HTTP["HTTP POST /lab/orders"] --> PUB["LabOrderPublisher<br/>RabbitTemplate"]
    PUB --> X["lab.orders.x<br/>direct exchange"]
    X -->|orders.created| Q["lab.orders.q"]
    Q --> L["@RabbitListener<br/>labOrders"]
    L --> DB[("PostgreSQL<br/>inbox + order_projection")]
    Q -->|reject, requeue=false| DX["lab.orders.dlx"]
    DX --> DLQ["lab.orders.dlq"]
    PUB -.-> CF["Publisher confirm / return"]
    PUB -.-> OBS["Micrometer Observation"]
    L -.-> OBS
    OBS --> Z["Zipkin traces"]
    OBS --> PM["Spring Actuator /prometheus"]
    Q -.-> RM["RabbitMQ /metrics/detailed"]
    DLQ -.-> RM
    PM --> P["Prometheus"]
    RM --> P
    P --> G["Grafana dashboard / alert rules"]
```

### 3.1. Four signal types that must not be equated

| Signal | What it answers | What it does **not** prove |
| --- | --- | --- |
| **Publisher confirm** | Did the broker ACK/NACK the publish? | Consumer wrote to the DB |
| **Consumer ACK** | Was the delivery handled per acknowledgment policy? | All external side effects outside the DB succeeded |
| **Trace** | Timing and span relationships across services | All messages were sampled or zero messages were lost |
| **Metric/dashboard** | Trends in backlog, errors, latency, throughput | Root cause without correlating logs/traces/DB |

With RabbitMQ, a **lost confirm** can cause the producer to resend even though the message already reached the broker; a **lost consumer ACK** can cause RabbitMQ to redeliver even though the DB already committed. Therefore, a DB **unique constraint** and idempotency are the first requirement, even before dashboards.

## 4. Environment preparation and project structure

### 4.1. Prerequisites

- JDK 17 or higher; Gradle wrapper compatible with the chosen Spring Boot version.
- Docker Engine and Docker Compose; Testcontainers requires access to the Docker daemon.
- RabbitMQ AMQP 0.9.1; PostgreSQL to verify transactions/unique constraints.
- A trace backend (the lab uses **Zipkin**) and Prometheus/Grafana.
- Spring Boot **3.5.x** so the `spring.rabbitmq.*` properties and Jackson 2 APIs in the examples remain consistent.

### 4.2. Sample project layout

```text
spring-amqp-observability-lab/
├── build.gradle
├── settings.gradle
├── compose.yaml
├── ops/
│   ├── enabled_plugins
│   └── prometheus.yml
└── src/
    ├── main/
    │   ├── java/com/example/lab/
    │   │   ├── LabApplication.java
    │   │   ├── LabTopology.java
    │   │   ├── LabOrderCreated.java
    │   │   ├── LabOrderPublisher.java
    │   │   ├── LabOrderProcessor.java
    │   │   ├── LabOrderListener.java
    │   │   └── LabOrdersController.java
    │   └── resources/
    │       ├── application.yml
    │       └── schema.sql
    └── test/
        └── java/com/example/lab/
            └── LabFlowIT.java
```

The paths in this layout are **illustrative file names for learners to create in their lab project**, not a requirement for this lesson to generate separate files inside the content repository.

### 4.3. Gradle dependencies

Use the Spring Boot BOM to avoid mixing incompatible Spring AMQP, Jackson, and Micrometer versions:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.7'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Spring Boot 3.5: Micrometer Trace -> Zipkin/Brave.
    implementation 'io.micrometer:micrometer-tracing-bridge-brave'
    runtimeOnly 'io.zipkin.reporter2:zipkin-reporter-brave'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
    testImplementation 'org.testcontainers:postgresql'
    testImplementation 'org.awaitility:awaitility'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

**Version note:** on Spring Boot 3.5, the modules `org.testcontainers:junit-jupiter`/`rabbitmq`/`postgresql` correspond to **Testcontainers 1.x** managed by the BOM. With **Testcontainers 2.x**, artifact names become `testcontainers-rabbitmq`, `testcontainers-postgresql`, `testcontainers-junit-jupiter` and Java packages become `org.testcontainers.rabbitmq`, `org.testcontainers.postgresql`; upgrade **all** modules consistently rather than mixing 1.x and 2.x.

If using **Spring Boot 4.x**, tracing starters and OTLP/Zipkin properties change; do not copy Boot 3.5 tracing dependencies/configs without consulting the version 4 documentation.

## 5. Docker Compose for broker, DB, traces, and metrics

### 5.1. Local stack

```yaml
# compose.yaml
services:
  rabbitmq:
    image: rabbitmq:4.1-management
    ports:
      - "5672:5672"    # AMQP 0.9.1
      - "15672:15672"  # Management UI
      - "15692:15692"  # Prometheus plugin
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - ./ops/enabled_plugins:/etc/rabbitmq/enabled_plugins:ro

  postgres:
    image: postgres:16-alpine
    ports:
      - "5432:5432"
    environment:
      POSTGRES_DB: lab
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: labpass
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U lab -d lab"]
      interval: 5s
      timeout: 3s
      retries: 20

  zipkin:
    image: openzipkin/zipkin:3
    ports:
      - "9411:9411"

  prometheus:
    image: prom/prometheus:v3.5.0
    ports:
      - "9090:9090"
    volumes:
      - ./ops/prometheus.yml:/etc/prometheus/prometheus.yml:ro
    extra_hosts:
      - "host.docker.internal:host-gateway"
    depends_on:
      - rabbitmq

  grafana:
    image: grafana/grafana:12.0.2
    ports:
      - "3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: admin
    depends_on:
      - prometheus
```

The `ops/enabled_plugins` file contains **exactly one Erlang term line** (the trailing period is mandatory):

```text
[rabbitmq_management,rabbitmq_prometheus].
```

Notes:

- This is a **local learning environment** using sample credentials; never expose sample passwords or these admin ports to the internet.
- On Docker Desktop, `host.docker.internal` is usually available out of the box. On Linux, `extra_hosts: ["host.docker.internal:host-gateway"]` requires Docker Engine support for `host-gateway`; otherwise run the app inside the Compose network or use an appropriate host address.
- Do not try to start another RabbitMQ broker **on the same host port 5672** if one is already running.
- When running integration tests, **Testcontainers creates a separate broker/DB with dynamic ports**; do not point tests at your development Compose database.
- Image version pins are for learning examples; production must apply image/security patches per policy, mount persistent volumes, and enforce network restrictions and appropriate storage/retention.
- Zipkin in this demo stack has no persistent storage configured: do not assume traces survive restarts.

### 5.2. Starting the infrastructure

```bash
docker compose up -d
docker compose ps
```

Verify:

```bash
curl http://localhost:15692/metrics
curl "http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count"
curl http://localhost:9090/-/ready
```

Once the app starts, also check `/actuator/health` and `/actuator/prometheus` on port 8080.

RabbitMQ Management: `http://localhost:15672`, user `lab`/`labpass`. Zipkin: `http://localhost:9411`. Prometheus: `http://localhost:9090`. Grafana: `http://localhost:3000`.

**Common pitfall:** RabbitMQ's `/metrics/detailed` endpoint **exports no families by default** when no `family` query parameters are supplied. If you only scrape `/metrics` and wonder "why are there no per-queue metrics?", check aggregation/per-object/detailed mode settings.

## 6. Spring Boot configuration: ACK, confirm, tracing, metrics

### 6.1. application.yml

```yaml
spring:
  application:
    name: lab-spring-amqp
  datasource:
    url: jdbc:postgresql://localhost:5432/lab
    username: lab
    password: labpass
  sql:
    init:
      mode: always
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: labpass

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
      observation-enabled: true

    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 5
        acknowledge-mode: auto
        observation-enabled: true

        # Demo policy: short retries then DLQ if still unprocessable.
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 200ms
          multiplier: 2.0
          max-interval: 1s
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  tracing:
    sampling:
      probability: 1.0   # Lab only; use a lower rate in production.
  zipkin:
    tracing:
      endpoint: http://localhost:9411/api/v2/spans

logging:
  pattern:
    level: "%5p [traceId=%X{traceId:-},spanId=%X{spanId:-}]"
```

**Notes on this configuration:**

1. `template.observation-enabled=true` enables Micrometer Observation on the **Boot-auto-configured** publisher; `listener.simple.observation-enabled=true` enables it on the default listener factory. If you declare custom `RabbitTemplate`/`SimpleRabbitListenerContainerFactory` beans manually, verify and call `setObservationEnabled(true)` directly or apply the appropriate Boot configurers.
2. When `observationEnabled` is enabled, Spring AMQP **does not use legacy Micrometer timers the same way as when Observation is disabled**. Build dashboards against actual Observation metrics (`spring.rabbit.listener`/`spring.rabbit.template`) and verify exported names rather than copying `spring.rabbitmq.listener` timer queries from older articles.
3. `AcknowledgeMode.AUTO` means **the container sends ACK after the synchronous listener returns normally**; it is not RabbitMQ broker auto-ack.
4. `default-requeue-rejected=false` with bounded retries makes sense **in the lab**: persistent errors eventually get rejected/dead-lettered. Production needs a clearer policy separating **transient DB outages** from **poison messages**, with delayed retries, backoff, and a DLQ replay procedure.
5. `spring.sql.init.mode=always` lets the demo create tables via `schema.sql`. In production, use Flyway/Liquibase with idempotent migrations; **never** run ad-hoc `schema.sql` scripts that mutate data on deploy.
6. Sampling `1.0` is only for verifying trace linkage; production typically uses a lower sampling rate paired with appropriate error/slow-trace capture.

### 6.2. Direct Observation API in Spring AMQP 3.x

When not using Boot-auto-configured factories, these methods can be called directly:

```java
template.setObservationEnabled(true);
listenerFactory.setObservationEnabled(true);
```

Concrete container classes also expose `setObservationEnabled(true)`. If both an **OpenTelemetry Java agent and Micrometer Observation** are enabled without coordination, you may get **duplicate spans**; pick one instrumentation mechanism as the primary source.

## 7. Creating the topology: exchange, queue, DLX, and DLQ

```java
package com.example.lab;

import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class LabTopology {
    public static final String EXCHANGE = "lab.orders.x";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "lab.orders.q";
    public static final String DLX = "lab.orders.dlx";
    public static final String DLQ = "lab.orders.dlq";

    @Bean
    DirectExchange labOrdersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange labDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue labOrdersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("orders.invalid")
                .build();
    }

    @Bean
    Queue labDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersBinding(Queue labOrdersQueue,
                          DirectExchange labOrdersExchange) {
        return BindingBuilder.bind(labOrdersQueue)
                .to(labOrdersExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    Binding deadLettersBinding(Queue labDeadLetterQueue,
                               DirectExchange labDeadLetterExchange) {
        return BindingBuilder.bind(labDeadLetterQueue)
                .to(labDeadLetterExchange)
                .with("orders.invalid");
    }
}
```

**Clarifying boundaries:** a durable queue is not automatically a quorum queue; persistent published messages do not automatically enable publisher confirms; a consumer ACK is not an atomic cross-broker DB commit. For testing a small flow, we use a single RabbitMQ node. In a production cluster, explicitly choose classic/quorum, replication, and dead-letter strategies.

### 7.1. DLX/DLQ mechanism in this lab

```text
lab.orders.x --orders.created--> lab.orders.q
                                       |
                           reject (requeue=false)
                                       |
                                       v
                              lab.orders.dlx
                                       |
                               orders.invalid
                                       |
                                       v
                                lab.orders.dlq
```

Without configuring `deadLetterExchange`, `deadLetterRoutingKey`, and the DLQ binding, a message rejected without requeue may simply be dropped. Tests must verify that **the message actually arrived in the DLQ**, not merely assert that the listener threw an exception.

## 8. PostgreSQL schema: exactly one business effect

```sql
-- src/main/resources/schema.sql
CREATE TABLE IF NOT EXISTS lab_consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS lab_order_projection (
    order_id TEXT PRIMARY KEY,
    event_id UUID NOT NULL,
    total_cents BIGINT NOT NULL CHECK (total_cents > 0),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_lab_projection_recorded_at
    ON lab_order_projection (recorded_at);
```

**Why are both keys needed?**

- `lab_consumer_inbox` prevents the same `eventId` from being applied twice on redelivery.
- `lab_order_projection.order_id` prevents **two events with different IDs but the same order** from multiplying the business effect.
- The inbox marker and projection must be **committed in the same DB transaction**; if the projection write fails, the inbox insert rolls back too.

The projection in this lab serves dashboards/reads; real systems may write a ledger, reservation, or payment. Keep the unique constraint in the database instead of trusting an in-JVM `ConcurrentHashMap`: when multiple replicas consume concurrently, JVM heap memory is not shared across Pods.

## 9. DTO and Spring Boot main class

```java
package com.example.lab;

import java.util.UUID;

public record LabOrderCreated(
        UUID eventId,
        String orderId,
        long totalCents
) {}
```

```java
package com.example.lab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LabApplication {
    public static void main(String[] args) {
        SpringApplication.run(LabApplication.class, args);
    }
}
```

**JSON contract**:

```json
{
  "eventId": "2541d997-e65a-4205-94e8-2ef2f7892944",
  "orderId": "ORD-100",
  "totalCents": 150000
}
```

Do not pass a Java class name in an inbound header to select the DTO. This lab **parses bytes into a fixed class** and validates the input.

## 10. Publisher: correlated confirms, mandatory returns, and metrics

### 10.1. Sending JSON via RabbitTemplate

```java
package com.example.lab;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class LabOrderPublisher {
    private final RabbitTemplate rabbit;
    private final ObjectMapper json;
    private final MeterRegistry meters;

    public LabOrderPublisher(RabbitTemplate rabbit,
                             ObjectMapper json,
                             MeterRegistry meters) {
        this.rabbit = rabbit;
        this.json = json;
        this.meters = meters;
    }

    public void publish(LabOrderCreated event) {
        final String payload;
        try {
            payload = json.writeValueAsString(event);
        }
        catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                    "Cannot serialize LabOrderCreated", ex);
        }

        // Publish attempt ID differs from the business messageId.
        var correlation = new CorrelationData(
                UUID.randomUUID().toString());

        Timer.Sample waitTimer = Timer.start(meters);
        String outcome = "error";

        try {
            rabbit.convertAndSend(
                    LabTopology.EXCHANGE,
                    LabTopology.ROUTING_KEY,
                    payload,
                    message -> {
                        MessageProperties props =
                                message.getMessageProperties();
                        props.setContentType(
                                MessageProperties.CONTENT_TYPE_JSON);
                        props.setMessageId(event.eventId().toString());
                        props.setDeliveryMode(
                                MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation);

            var confirm = correlation.getFuture()
                    .get(10, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                outcome = "nack";
                throw new IllegalStateException(
                        "Broker NACK: " + confirm.getReason());
            }

            if (correlation.getReturned() != null) {
                outcome = "returned";
                throw new IllegalStateException(
                        "Message was unroutable");
            }

            outcome = "ack";
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while awaiting confirm", ex);
        }
        catch (Exception ex) {
            throw new IllegalStateException(
                    "Publish not confirmed or not routed", ex);
        }
        finally {
            meters.counter("lab.orders.publisher.confirm",
                    "outcome", outcome).increment();
            waitTimer.stop(meters.timer(
                    "lab.orders.publisher.confirm.wait"));
        }
    }
}
```

**Pattern in this example:** the publish method waits for the confirm directly inside the HTTP request so results are easy to observe. High-throughput production systems should use an async pipeline/outbox relay instead of tying up HTTP threads waiting on the broker.

**Important:**

- Returning from `convertAndSend(...)` does **not** prove the broker confirmed; correlation lives in `CorrelationData.getFuture()`.
- A confirm **ACK** can still accompany a **returned message** if the exchange accepted the publish but could not route it. Only when ACK is true **and** `getReturned() == null` is the publish considered received by the broker and not reported unroutable — and it still does **not** prove the consumer wrote to the DB.
- If the future times out or the connection drops, the outcome is **ambiguous**: the broker may have received the message while the confirm was lost. This lab throws an exception; critical business flows need a **transactional outbox + stable eventId** for safe retries.
- `MessageProperties.messageId` is one way to carry the logical event ID. `CorrelationData.id` in this example is the **publish attempt** ID, which may change on each retry.
- Metrics `lab.orders.publisher.confirm` and `lab.orders.publisher.confirm.wait` are **custom metrics**, not default Spring AMQP names.

## 11. Consumer: JSON validation, transactions, and idempotency

### 11.1. Service that persists data durably

```java
package com.example.lab;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LabOrderProcessor {
    private final JdbcTemplate jdbc;

    public LabOrderProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public enum Result { APPLIED, DUPLICATE }

    @Transactional
    public Result applyOnce(LabOrderCreated event) {
        int accepted = jdbc.update("""
            INSERT INTO lab_consumer_inbox
              (consumer_name, event_id)
            VALUES ('lab-orders', ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """, event.eventId());

        if (accepted == 0) {
            return Result.DUPLICATE;
        }

        int inserted = jdbc.update("""
            INSERT INTO lab_order_projection
              (order_id, event_id, total_cents)
            VALUES (?, ?, ?)
            ON CONFLICT (order_id) DO NOTHING
            """,
            event.orderId(), event.eventId(), event.totalCents());

        if (inserted == 0) {
            Long amount = jdbc.queryForObject("""
                SELECT total_cents FROM lab_order_projection
                WHERE order_id = ?
                """, Long.class, event.orderId());

            if (amount == null || amount != event.totalCents()) {
                // Different payload despite duplicate business key.
                // Exception -> rolls back the newly inserted inbox marker as well.
                throw new IllegalStateException(
                        "Conflicting duplicate order");
            }
            return Result.DUPLICATE;
        }

        return Result.APPLIED;
    }
}
```

**Real-world design note:** if an `orderId` can legitimately update its total amount multiple times, do not enforce uniqueness solely on `orderId` as above; use `orderId + version`, an operation ID, or state-transition contracts. The lab schema assumes **one create effect per order**.

### 11.2. Listener ACKs only after the service transaction commits

```java
package com.example.lab;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.Locale;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class LabOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(LabOrderListener.class);

    private final ObjectMapper json;
    private final LabOrderProcessor processor;
    private final MeterRegistry meters;
    private final ObservationRegistry observations;

    public LabOrderListener(ObjectMapper json,
                            LabOrderProcessor processor,
                            MeterRegistry meters,
                            ObservationRegistry observations) {
        this.json = json;
        this.processor = processor;
        this.meters = meters;
        this.observations = observations;
    }

    @RabbitListener(id = "labOrders", queues = LabTopology.QUEUE)
    public void onMessage(Message message) {
        String contentType =
                message.getMessageProperties().getContentType();

        if (contentType == null
                || !contentType.split(";", 2)[0].trim()
                        .equalsIgnoreCase("application/json")) {
            reject("content_type", "Unsupported content type");
        }

        final LabOrderCreated event;
        try {
            event = json.readValue(
                    message.getBody(), LabOrderCreated.class);
        }
        catch (JsonProcessingException ex) {
            meters.counter("lab.orders.rejected",
                    "reason", "invalid_json").increment();
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid JSON", ex);
        }

        if (event == null || event.eventId() == null
                || event.orderId() == null || event.orderId().isBlank()
                || event.totalCents() <= 0) {
            reject("business_contract", "Invalid order contract");
        }

        // Record business span nested inside the listener observation.
        var result = Observation.createNotStarted(
                "lab.order.project", observations)
                .lowCardinalityKeyValue("operation", "project-order")
                .observe(() -> processor.applyOnce(event));

        String outcome = result == LabOrderProcessor.Result.APPLIED
                ? "applied" : "duplicate";
        meters.counter("lab.orders.consumed",
                "outcome", outcome).increment();

        log.info("Order event handled eventId={} orderId={} outcome={}",
                event.eventId(), event.orderId(), outcome);
        // AUTO ack: container ACKs when the method returns normally.
    }

    private void reject(String reason, String message) {
        meters.counter("lab.orders.rejected",
                "reason", reason).increment();
        throw new AmqpRejectAndDontRequeueException(message);
    }
}
```

**Verification points:**

- Because the listener takes `Message`, the code does **not** use a publisher-supplied `__TypeId__` header to select a Java class. `ObjectMapper` parses bytes strictly into `LabOrderCreated.class`.
- `LabOrderProcessor.applyOnce` lives on a **separate** Spring bean so the `@Transactional` proxy runs and commits before the listener returns. If the DB commits and the ACK is lost, the delivery can repeat, while the unique keys block duplicate writes.
- With `AcknowledgeMode.AUTO`, do not call `Channel.basicAck(...)` inside the listener method.
- `Observation.createNotStarted(...).observe(...)` adds a span/timer for business processing. It **does not replace** the listener observation: it measures business logic time, while queue wait time and consumer scheduling may sit outside it.
- Counter `lab.orders.consumed{outcome=...}` increments only after the DB service **returns successfully**. Because failures can still occur after DB commit, treat DB queries as the source of truth rather than treating a metric counter as a transaction log.
- This example validates the contract and content type; production services should also bound body size/parser depth and protect publish endpoints.

**Metric labels:** keep `outcome` and `reason` within a small fixed set; never put `orderId`, `eventId`, `messageId`, or trace IDs into Prometheus labels. Those are high-cardinality; put them in logs/traces with appropriate retention and access control.

## 12. HTTP endpoint to generate traffic and inspect status

```java
package com.example.lab;

import java.net.URI;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/lab/orders")
class LabOrdersController {
    private final LabOrderPublisher publisher;
    private final JdbcTemplate jdbc;

    LabOrdersController(LabOrderPublisher publisher, JdbcTemplate jdbc) {
        this.publisher = publisher;
        this.jdbc = jdbc;
    }

    record NewOrder(String orderId, long totalCents) {}

    @PostMapping
    ResponseEntity<Map<String, String>> submit(
            @RequestBody NewOrder request) {
        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.totalCents() <= 0) {
            return ResponseEntity.badRequest()
                    .body(Map.of("error", "invalid request"));
        }

        UUID eventId = UUID.randomUUID();
        publisher.publish(new LabOrderCreated(
                eventId, request.orderId(), request.totalCents()));

        return ResponseEntity.accepted()
                .location(URI.create("/lab/orders/" + request.orderId()))
                .body(Map.of(
                        "eventId", eventId.toString(),
                        "status", "PENDING"));
    }

    @GetMapping("/{orderId}")
    ResponseEntity<?> status(@PathVariable String orderId) {
        var rows = jdbc.query("""
            SELECT order_id, total_cents
            FROM lab_order_projection WHERE order_id = ?
            """, (rs, row) -> Map.of(
                    "orderId", rs.getString("order_id"),
                    "totalCents", rs.getLong("total_cents"),
                    "status", "RECORDED"), orderId);

        return rows.isEmpty()
                ? ResponseEntity.notFound().build()
                : ResponseEntity.ok(rows.get(0));
    }
}
```

`POST` returns **202 Accepted**, not `201 Created`/`COMPLETED`, solely because the broker ACKed the publish. Then call `GET` to verify the DB projection was written by the consumer.

**Demo caveats:** the `orderId` path is not URL-encoded and the endpoint is unauthenticated; this is not a production-ready public API. An HTTP client retrying the same `orderId` triggers a new `eventId` here; the consumer enforces uniqueness via **business key**, preventing duplicate projections, but a real API needs an **idempotency key** and conflicting-duplicate checks before publishing.

### 12.1. Running the application and creating events

```bash
./gradlew bootRun
```

From another terminal:

```bash
curl -i -X POST http://localhost:8080/lab/orders \
  -H "Content-Type: application/json" \
  -d '{"orderId":"ORD-100","totalCents":150000}'

curl http://localhost:8080/lab/orders/ORD-100
curl http://localhost:8080/actuator/health
curl http://localhost:8080/actuator/prometheus
```

On PowerShell, `curl` may be aliased to `Invoke-WebRequest` in some environments; use `curl.exe` for standard curl syntax.

**Expected:** HTTP 202, and shortly afterward GET returns `RECORDED`. RabbitMQ queue `lab.orders.q` returns to ready=0/unacked=0 after ACK; metric `lab_orders_consumed_total{outcome="applied"}` increments. Always verify exact Prometheus metric names in `/actuator/prometheus` for your active Micrometer version.

## 13. Test layers and their specific purposes

| Layer | Tools | What it proves | What not to conclude |
| --- | --- | --- | --- |
| Unit | JUnit 5/Mockito | Validation rules, idempotency key, branching | Broker delivery/requeue/confirm behavior |
| Listener harness | `spring-rabbit-test`, `@RabbitListenerTest`, `TestRabbitTemplate` | Listener invocation/arguments/reply | Broker routing, queue durability, network/ACK |
| Database integration | PostgreSQL Testcontainers | Commit/rollback/unique constraint | Publish confirms, DLQ |
| Messaging integration | RabbitMQ Testcontainers | Exchange/binding, container, ACK/DLQ, returns | Business DB commit if DB is mocked |
| Full integration | RabbitMQ + PostgreSQL Testcontainers | End-to-end broker → DB and idempotency | That one happy-path test covers all crash windows |
| Chaos/smoke | Pod/broker restarts, network cut, trace exporter | Recovery/timeouts/observability | That production has zero failure modes left |

Per the Spring AMQP reference, `TestRabbitTemplate` can invoke listeners directly **without a broker**. Therefore, never use such a test as proof that messages are durable or that RabbitMQ will redeliver after channel loss.

### 13.1. Do not put @Transactional on the entire end-to-end test

`@Transactional` on a test method rolls back at test completion by default; consumers running on another thread will generally not see uncommitted data. To prove durable state, let the **service open and commit its own transaction**, then query in the test outside that transaction.

## 14. Real integration tests with Testcontainers

### 14.1. Baseline test suite

Below is a **Testcontainers 1.x** skeleton managed by the Spring Boot 3.5 BOM:

```java
package com.example.lab;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(properties = {
        "spring.sql.init.mode=always",
        "management.tracing.enabled=false"
})
@Execution(ExecutionMode.SAME_THREAD)
class LabFlowIT {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("lab")
                    .withUsername("lab")
                    .withPassword("labpass");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                rabbit::getAdminPassword);

        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
    }

    @Autowired LabOrderPublisher publisher;
    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired JdbcTemplate jdbc;

    private long countFor(String orderId) {
        Long count = jdbc.queryForObject("""
            SELECT count(*) FROM lab_order_projection
            WHERE order_id = ?
            """, Long.class, orderId);
        return count == null ? 0 : count;
    }

    @Test
    void validEventIsCommitted() {
        String orderId = "ORD-" + UUID.randomUUID();
        var event = new LabOrderCreated(
                UUID.randomUUID(), orderId, 150_000);

        publisher.publish(event);

        await().atMost(Duration.ofSeconds(15))
                .untilAsserted(() -> {
                    assertEquals(1, countFor(orderId));
                    Long amount = jdbc.queryForObject("""
                        SELECT total_cents
                        FROM lab_order_projection
                        WHERE order_id = ?
                        """, Long.class, orderId);
                    assertEquals(150_000L, amount);
                });
    }

    @Test
    void sameEventTwiceHasOneBusinessEffect() {
        String orderId = "ORD-" + UUID.randomUUID();
        var event = new LabOrderCreated(
                UUID.randomUUID(), orderId, 10_000);

        publisher.publish(event);
        publisher.publish(event);

        await().atMost(Duration.ofSeconds(15))
                .untilAsserted(() ->
                    assertEquals(1, countFor(orderId)));

        // Extended test: wait for both deliveries to be ACKed,
        // or assert that the "duplicate" counter increased, then re-check DB.
    }
}
```

**This is an example-level complete test class**, assuming the preceding classes/`application.yml`/`schema.sql` have been created in your **separate lab project**. This lesson does not claim to have executed Testcontainers inside the content repository workspace.

### 14.2. Why use @DynamicPropertySource?

Testcontainers maps container ports 5672/5432 to **ephemeral host ports**, not the fixed Compose ports. `@DynamicPropertySource` injects the actual addresses into the Spring context **before connection beans** initialize.

Spring Boot also supports `@ServiceConnection` for several Testcontainers types to reduce boilerplate, while `@DynamicPropertySource` makes the wiring explicit and works consistently on Boot 3.x.

### 14.3. Testing malformed JSON → DLQ

Add this method to `LabFlowIT`:

```java
@Test
void invalidJsonIsDeadLettered() {
    String marker = "bad-" + UUID.randomUUID();

    var props = new MessageProperties();
    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
    props.setMessageId(marker);

    var invalid = new Message(
            "{broken".getBytes(
                    java.nio.charset.StandardCharsets.UTF_8),
            props);

    rabbitTemplate.send(
            LabTopology.EXCHANGE,
            LabTopology.ROUTING_KEY,
            invalid);

    var received =
            new java.util.concurrent.atomic.AtomicReference<Message>();

    await().atMost(Duration.ofSeconds(15))
            .until(() -> {
                Message next = rabbitTemplate.receive(
                        LabTopology.DLQ, 200);
                if (next != null) {
                    received.set(next);
                    return true;
                }
                return false;
            });

    assertNotNull(received.get());
    assertEquals(marker,
            received.get().getMessageProperties().getMessageId());
}
```

`AtomicReference` holds the message polled from the DLQ so assertions run after `Awaitility` completes. If you import it separately, you can write `import java.util.concurrent.atomic.AtomicReference;` and `new AtomicReference<Message>()`.

**Verification note:** `RabbitTemplate.receive(queue, timeout)` executes `basic.get` semantics and **removes the message from the DLQ**. Thus, asserting DLQ delivery consumes the test message. Never run such a test against a production DLQ.

Isolate tests per vhost/container or drain the DLQ cleanly; if parallel tests share queues, a failed message from another test can break assertions. Here the test class runs sequentially and uses a unique marker.

### 14.4. Testing mandatory return on wrong routing key

```java
@Test
void unroutablePublishIsReturned() throws Exception {
    var correlation = new CorrelationData(
            UUID.randomUUID().toString());

    rabbitTemplate.convertAndSend(
            LabTopology.EXCHANGE,
            "no.binding.for.this.key",
            "{}",
            message -> {
                message.getMessageProperties()
                        .setContentType(
                                MessageProperties.CONTENT_TYPE_JSON);
                return message;
            },
            correlation);

    var confirm = correlation.getFuture()
            .get(10, java.util.concurrent.TimeUnit.SECONDS);

    assertTrue(confirm.isAck(),
            "Exchange can ACK even when no queue is matched");
    assertNotNull(correlation.getReturned(),
            "mandatory return must expose unroutable message");
}
```

This test separates two facts: **the publish was ACKed by the broker** yet **not routed to any queue**. It requires `publisher-returns=true` and `template.mandatory=true` on the active template. With a non-existent exchange, the broker may close the channel instead of issuing a `NO_ROUTE` return; that is a different scenario.

### 14.5. Testing duplicate by business key (two different eventIds)

```java
@Test
void differentEventIdsSameOrderStillHaveOneProjection() {
    String orderId = "ORD-" + UUID.randomUUID();

    publisher.publish(new LabOrderCreated(
            UUID.randomUUID(), orderId, 40_000));
    publisher.publish(new LabOrderCreated(
            UUID.randomUUID(), orderId, 40_000));

    await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() ->
                    assertEquals(1, countFor(orderId)));
}
```

This test proves a **DB invariant**, though observing `count=1` alone does not confirm both deliveries finished processing. Better: track attempt/reply custom metrics or use a latch hook, wait for both messages to be ACKed/drained, and query the DB again. A system that drops every event would also have "no duplicates"; always assert **at least one successful effect** and **all expected deliveries processed**.

## 15. Fault injection: failure windows you cannot skip

### 15.1. Matrix

| Scenario | How to induce | Evidence to collect |
| --- | --- | --- |
| Broker unavailable before publish | Stop RabbitMQ container in a dedicated chaos suite | Publisher does not return a fake ACK; retry/outbox handles it |
| Wrong routing key | Publish to valid exchange with unbound key | Correlated confirm ACK **and** returned message |
| Bad JSON | Send unparseable bytes | No DB write; message lands in DLQ |
| Transient DB failure | Stop PostgreSQL/drop connection in separate suite | Bounded retry/backoff; no fake success ACK |
| Two messages with same event ID | Send duplicate | Unique inbox, single projection |
| Two events with different IDs, same order | Send duplicate business key | Single projection |
| DB commit succeeds but ACK is lost | One-shot listener fault or close channel post-commit | Redelivery occurs, projection is not written twice |
| Slow worker | Test-only latch/timeout in service | Unacked rises, processing latency rises, alerts fire |
| Consumer=0 | Stop listener container via registry in test profile | Queue ready rises, dashboard shows missing consumer |
| Trace exporter down | Stop Zipkin in lab | Business flow still succeeds; telemetry warns/drops per policy |
| Pod shutdown | SIGTERM and wait for drain | Unacked returns to 0 or safe redelivery occurs |
| DLQ replay | Inspect and republish fixed contract | Idempotency holds |

### 15.2. Post-commit, pre-ACK: building the test properly

With a synchronous `@RabbitListener` and `AUTO` ack, you can add a **test-only one-shot hook**:

```text
listener receives message
  -> processor.applyOnce(event)
       -> DB transaction COMMIT
  -> faultHook.failAfterCommitOnce(eventId)
       -> throw ImmediateRequeueAmqpException exactly once
  -> broker redelivers (depending on container/retry chain)
  -> processor.applyOnce(event) -> DUPLICATE
  -> listener returns -> ACK
```

Never leave unconditional `throw new RuntimeException(...)` in production; that causes requeue storms or unwanted DLQ traffic. Under a test profile, use an `AtomicBoolean.compareAndSet`/`ConcurrentHashMap.newKeySet` so each test event fails **exactly once**. Note that a retry interceptor may retry within the same delivery before broker redelivery occurs; if the goal is to test **broker redelivery**, observe `MessageProperties.redelivered`/delivery counters and tune test configuration rather than merely counting method calls.

**Key invariant:** after attempts settle, `lab_order_projection` and `lab_consumer_inbox` hold exactly one record, with no duplicate side effects. Run this test separately from the default retry policy to keep the scenario controlled.

### 15.3. Why not abuse Testcontainers restarts across every test?

Stopping a **static `@Container`** broker/PostgreSQL inside one test method can cause flaky failures in other methods sharing the same Spring context. Keep a **dedicated chaos suite**, scope containers per test/class, or use a network proxy like Toxiproxy. Fast integration tests should stay deterministic, while chaos suites maintain their own timeouts and cleanup.

### 15.4. Distinctions to make in incident reports

- **Infrastructure recovery**: broker/connection outage triggers client reconnect; not all deliveries are lost.
- **Application retry**: Spring retry interceptor re-invokes the listener; different from broker redelivery.
- **Business idempotency**: DB unique constraints block duplicate side effects; not the same as single listener invocation.
- **Publisher confirmation**: reports broker outcome; does not report consumer completion.
- **Telemetry exporter health**: exporter failures must never corrupt business transactions or produce fake ACKs.

## 16. Micrometer Observation: tracing through RabbitMQ

### 16.1. Where does observation originate?

Spring AMQP 3.0+ provides Micrometer Observation for `RabbitTemplate` and listener containers. When enabled on both, the system can emit:

- Producer observation/span when sending via `RabbitTemplate`.
- Receiver/listener observation/span when receiving and processing a message.
- Tracing context injected/extracted via **AMQP headers** by the tracer/propagator, linking traces across services or threads.
- For HTTP-triggered Spring Boot services, an HTTP server span starts the trace and connects to the publish span.

```mermaid
sequenceDiagram
    participant H as HTTP Client
    participant API as Spring MVC
    participant R as RabbitTemplate
    participant B as RabbitMQ
    participant L as @RabbitListener
    participant DB as PostgreSQL
    participant Z as Zipkin
    H->>API: POST /lab/orders
    Note over API: HTTP server observation
    API->>R: convertAndSend
    Note over R: inject trace context into headers
    R->>B: Publish
    B->>L: Deliver
    Note over L: extract parent/linked context
    L->>DB: applyOnce transaction
    L-->>B: ACK
    API-.->Z: exporter spans
    L-.->Z: exporter spans
```

**Do not expect identical parent-child span trees across all versions and transports.** Messaging trace conventions may use span links or different hierarchies, and sampling may drop spans. Valid acceptance means: trace ID and metadata correlate publish and consume (or related spans per active conventions), without hardcoding rigid span names or order.

### 16.2. Verification steps in Zipkin

1. Run `Zipkin` on `localhost:9411` and the app with `sampling.probability=1.0`.
2. Send a valid `POST /lab/orders`.
3. Wait for the order in the DB projection and the `@RabbitListener` log entry.
4. Open Zipkin → select service `lab-spring-amqp` → run query.
5. Open the latest trace: locate HTTP POST, RabbitTemplate publish, listener receive, and span `lab.order.project`. Exact span names may vary by version/convention.
6. Check durations; the RabbitTemplate publish span **does not necessarily** cover time spent awaiting `CorrelationData` confirms because that happens separately. Custom timer `lab.orders.publisher.confirm.wait` fills that gap.

If spans are missing, check **all three conditions**: Observation enabled on the active template/listener beans, tracing bridge/exporter dependencies present at runtime, and Zipkin endpoint reachable without sampling dropping them. Also verify gateways or message post-processors are not stripping tracing headers.

### 16.3. Trace ID is not event ID

| Identifier | Lifecycle | Purpose |
| --- | --- | --- |
| `traceId` | One trace/sample; may change when an outbox relay runs later | Correlate latency and call graphs |
| `spanId` | One operation segment inside a trace | Pinpoint slow or failing steps |
| `eventId` | One logical business event across publish/retry | Deduplication and reconciliation |
| `orderId` | Business aggregate key | Enforce one projection/operation per contract |
| `CorrelationData.id` | One publish attempt | Match publisher confirm/return to attempt |
| `deliveryTag` | One AMQP channel delivery | Channel ACK/NACK, never store as business ID |

**Never use `traceId` as a deduplication key.** When a message is redelivered or relayed, tracing may start new spans while the business event keeps the same ID. If an outbox relay runs asynchronously later, the original HTTP context may be gone; logical tracing across long async workflows should explicitly store a **business correlation ID and (where policy permits) sanitized trace context**.

### 16.4. Async, batch, and manual instrumentation

- If spawning custom executors and processing on another thread, MDC/trace context is **not always propagated automatically**; use context propagation / supported task decorators and test it.
- For batch `@RabbitListener`, Spring AMQP notes that **observations are not created for batch listener containers** because trace parent relationships across batches are ambiguous. Design batch-level and item-level spans/metrics separately when batching.
- If a library already creates listener observations, do not wrap `@RabbitListener` in a duplicate instrumentation layer with the same name just to "see a trace," or you risk duplicate metrics/spans.
- Never place secrets, access tokens, raw JSON containing PII, or full headers in span attributes. Use low-cardinality dimensions for metrics; keep high-cardinality IDs in traces/logs with proper retention.

## 17. Spring metrics vs. RabbitMQ broker metrics

### 17.1. Application metrics

Defined metrics:

| Custom metric | Type | Bounded labels | Meaning |
| --- | --- | --- | --- |
| `lab.orders.publisher.confirm` | Counter | `outcome=ack/nack/returned/error` | Outcome observed by publisher |
| `lab.orders.publisher.confirm.wait` | Timer | No `eventId` label | Wait time for publisher confirm |
| `lab.orders.consumed` | Counter | `outcome=applied/duplicate` | Business service completed successfully |
| `lab.orders.rejected` | Counter | `reason=...` | Message disallowed from processing |
| `lab.order.project` | Observation/timer/span | `operation=project-order` | Business method execution time |
| `spring.rabbit.listener` | Observation timer | Per Spring convention | Listener callback duration |
| `spring.rabbit.template` | Observation timer | Per Spring convention | Spring AMQP publish duration |

`spring.rabbit.listener`/`spring.rabbit.template` correspond to **Observation mode**. Under **legacy Micrometer timer mode**, metrics may be named `spring.rabbitmq.listener` with tags `listenerId`, `queue`, `result`, `exception`. Never reuse an old panel assuming it stays populated once `observationEnabled=true` is enabled.

### 17.2. Broker metrics from the RabbitMQ Prometheus plugin

Queue metrics endpoint:

```text
GET /metrics/detailed?family=queue_coarse_metrics
                     &family=queue_consumer_count
                     &family=queue_delivery_metrics
```

Key series:

| Broker series | How to read it |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages waiting to be delivered |
| `rabbitmq_detailed_queue_messages_unacked` | Delivered but not yet ACKed |
| `rabbitmq_detailed_queue_messages` | Total ready + unacked |
| `rabbitmq_detailed_queue_consumers` | Currently subscribed consumers |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter of consumer ACKs |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter of redeliveries |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Deliveries using manual ACK semantics |
| `rabbitmq_detailed_queue_messages_delivered_total` | Deliveries using auto-ack semantics |
| `rabbitmq_detailed_queue_messages_ready` for `lab.orders.dlq` | DLQ backlog requiring inspection |

**Ready = 0 does not mean business processing succeeded:** messages may still be unacked or already dead-lettered. **Unacked = 0 does not prove there is no backlog:** `ready` may be high while `consumer_count = 0`.

### 17.3. Business metrics must have a source of truth

Micrometer counters reset whenever a Pod restarts. Database projection counts are the **durable state** in this lab. In production, if business-event SLOs are required, maintain audit/outbox/inbox tables and reconcile:

```sql
SELECT count(*) FROM lab_order_projection;
SELECT count(*) FROM lab_consumer_inbox;
```

Never write PromQL to estimate successful payments/reservations **as a substitute for the accounting database**. Metrics show trends; the DB/ledger is the reconciliation source of truth.

## 18. Prometheus scrape configuration

### 18.1. ops/prometheus.yml

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: "spring-amqp-lab"
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["host.docker.internal:8080"]

  - job_name: "rabbitmq-overview"
    metrics_path: /metrics
    static_configs:
      - targets: ["rabbitmq:15692"]

  - job_name: "rabbitmq-queues"
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_consumer_count
        - queue_delivery_metrics
    static_configs:
      - targets: ["rabbitmq:15692"]
```

**Configuration note:** in Compose, hostname `rabbitmq` is the **Docker network service name**, not `localhost` inside the Prometheus container. Because the Spring app runs on the host, Prometheus scrapes `host.docker.internal:8080`. If the Spring app also runs inside Compose, update the target to `spring-app:8080` matching its service name.

If `rabbitmq-queues` has `instance="rabbitmq:15692"` and `rabbitmq-overview` scrapes the same instance, their metric families **do not overlap** when queried properly; avoid exporting the exact same metric from two overlapping jobs and inadvertently double-counting in `sum(...)`.

### 18.2. Verifying targets before building dashboards

1. Prometheus UI → **Status → Targets** (or the corresponding API).
2. Confirm all three jobs are `UP`: app, broker overview, and queue metrics.
3. Run `up` in the Prometheus expression browser; check if any target equals `0`.
4. Query `rabbitmq_detailed_queue_messages_ready` and `rabbitmq_detailed_queue_consumers`.
5. If series are absent, check plugins, `family` params, firewalls, permissions, and scrape paths.
6. For application metrics, send at least one event before looking for **lazy-created** metrics like `lab_orders_consumed_total`.

**Never implicitly treat a missing series as zero.** "Metric does not exist" could mean the exporter is down, scraping failed, or the series was never initialized. Grafana should include an `up` panel/alert to monitor the monitoring stack itself.

## 19. Grafana dashboard: which panels and which queries?

In Grafana, add a Prometheus data source:

```text
Name: Prometheus
URL:  http://prometheus:9090
Access: Server / proxy
```

When Grafana runs inside this Docker Compose stack, use `http://prometheus:9090`, **not** `http://localhost:9090` (`localhost` inside the Grafana container is not host `localhost`).

Create dashboard `Spring AMQP – End-to-end Reliability` with the following rows:

### 19.1. Row A — Broker and queue health

| Panel | Illustrative PromQL | Type |
| --- | --- | --- |
| Main queue ready | `sum(rabbitmq_detailed_queue_messages_ready{queue="lab.orders.q"})` | Stat/Time series |
| Main queue unacked | `sum(rabbitmq_detailed_queue_messages_unacked{queue="lab.orders.q"})` | Stat/Time series |
| Main queue consumers | `sum(rabbitmq_detailed_queue_consumers{queue="lab.orders.q"})` | Stat |
| DLQ ready | `sum(rabbitmq_detailed_queue_messages_ready{queue="lab.orders.dlq"})` | Stat |
| Prometheus targets | `up{job=~"spring-amqp-lab\|rabbitmq.*"}` | Status |

**Context:** if queue ready climbs while `consumers = 0`, inspect listener startup, connections/vhosts, credentials, and rollouts. If `unacked` climbs, workers may be stalled on DB/APIs or `prefetch` is too high. Do not blindly scale replicas when the DB is already saturated.

### 19.2. Row B — Throughput and delivery quality

```promql
# ACKs per second on the main queue:
sum(rate(
  rabbitmq_detailed_queue_messages_acked_total{
    queue="lab.orders.q"
  }[5m]
))
```

```promql
# Redeliveries per second:
sum(rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    queue="lab.orders.q"
  }[5m]
))
```

```promql
# Redelivery / delivery ratio (exploratory example):
sum(rate(rabbitmq_detailed_queue_messages_redelivered_total{
    queue="lab.orders.q"}[5m]))
/
clamp_min(
  sum(rate(rabbitmq_detailed_queue_messages_delivered_ack_total{
      queue="lab.orders.q"}[5m])),
  0.001
)
```

This ratio is an **approximation** dependent on delivery/ACK mechanics and exported families; use it to spot spikes, not as a formal definition of "business error rate." During idle traffic the denominator becomes tiny; hide the ratio or mark "no traffic" instead of reporting 100% errors.

### 19.3. Row C — Business outcomes and publisher

```promql
# Applied business effects per second:
sum(rate(lab_orders_consumed_total{outcome="applied"}[5m]))
```

```promql
# Skipped duplicates:
sum(increase(lab_orders_consumed_total{outcome="duplicate"}[15m]))
```

```promql
# Invalid messages in 10 minutes:
sum(increase(lab_orders_rejected_total[10m]))
```

```promql
# Publishes not safely confirmed:
sum(increase(lab_orders_publisher_confirm_total{
    outcome=~"nack|returned|error"}[10m]))
```

**Custom series names:** Micrometer converts counter `lab.orders.consumed` into a Prometheus name like `lab_orders_consumed_total`. However, binder/registry versions and naming conventions can vary; **always verify against `/actuator/prometheus`** before creating panels. These examples are illustrative PromQL based on common defaults, not guarantees for an unverified deployment.

### 19.4. Row D — Latency

```promql
# Mean publisher-confirm wait (Timer):
sum(rate(lab_orders_publisher_confirm_wait_seconds_sum[5m]))
/
clamp_min(
  sum(rate(lab_orders_publisher_confirm_wait_seconds_count[5m])),
  0.001
)
```

To compute P95 of `spring.rabbit.listener` in **Observation mode**, enable histogram buckets via Boot/Micrometer metrics properties, e.g. in `application.properties`:

```properties
management.metrics.distribution.percentiles-histogram.spring.rabbit.listener=true
management.metrics.distribution.percentiles-histogram.lab.order.project=true
```

Once enabled and `*_bucket` series are confirmed present:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(spring_rabbit_listener_seconds_bucket[5m])
  )
)
```

That measures P95 **listener processing duration**, which does not include full **queue wait** prior to delivery. Measuring end-to-end latency from HTTP/order creation to DB commit requires a standard business timestamp in the payload or database while accounting for clock skew. Do not use listener processing P95 to claim publish-to-consumer SLAs are met.

### 19.5. A dashboard should tell a story

A good dashboard flows from **symptoms** to **root causes**:

```text
Row 1: Queue ready / unacked / consumers / DLQ
Row 2: Publish rate / ACK rate / redelivery
Row 3: Consumer applied / duplicate / invalid / publisher returns
Row 4: Listener p95 / confirm wait / DB pool / GC
Row 5: Target UP / app pod restarts / broker alarms
```

When `ready` grows, investigation usually follows: consumers → processing rate → unacked → DB/API → redeliveries → DLQ. A single panel is never enough.

## 20. Grafana alert rules: conditions and noise reduction

### 20.1. High-value alerts

| Alert | Reference condition | What the responder should do |
| --- | --- | --- |
| No consumer with backlog | Ready > 0, consumer count = 0 for 2 consecutive minutes | Check listener startup, connection/vhost, deployment |
| Queue backlog rising | Ready > X and rising for 10 minutes | Compare publish vs. ack rates; check DB/API saturation |
| DLQ growing | DLQ ready rises or rejected count rises | Inspect poison payload/schema; quarantine/replay carefully |
| High redelivery | Redelivery rate exceeds baseline | Retry storm, dropped connections, consumer crashes |
| Unroutable publish | Publisher returns > 0 | Check exchange/binding/routing key |
| Confirm NACK/timeout | Publisher errors rising | Broker health, network, outbox/retry |
| Listener latency P95 high | P95 breaches SLO continuously | DB/API latency, threads/concurrency |
| Scrape target DOWN | `up == 0` | Fix exporter/network; never assume metric = 0 |
| DB pool saturated | Active/pending near max | Reduce concurrency/replicas, inspect SQL and DB |
| Consumer count below expected | Consumers below replicas × concurrency | Startup/recovery issues, Pod rollout, channel limits |

Thresholds `X`, 2 minutes, and 10 minutes are **examples** and must fit real traffic. A queue receiving one event per hour should not page when consumers sit idle for a few minutes.

### 20.2. PromQL alert examples

```promql
(
  sum(rabbitmq_detailed_queue_messages_ready{
      queue="lab.orders.q"}) > 0
)
and
(
  sum(rabbitmq_detailed_queue_consumers{
      queue="lab.orders.q"}) == 0
)
```

In Grafana/Prometheus Alerting, add `for: 2m` or an appropriate pending duration. If the consumer count metric **is missing** due to a scrape failure, the expression may not fire; pair it with an `up == 0` alert and configure missing-data handling explicitly.

```promql
sum(increase(lab_orders_publisher_confirm_total{
    outcome=~"nack|returned|error"}[10m])) > 0
```

A publisher return during negative testing is **expected behavior**; production alerts must filter environments/test traffic so test suites do not page on-call engineers.

### 20.3. Deduplication, severity, and avoiding alert storms

- A RabbitMQ broker outage can trigger errors across many Pods: group alerts by `service/cluster/queue`, never page per individual event ID.
- A `consumer_count = 0` alert must account for whether the queue runs continuously; legitimate scale-to-zero behaves differently.
- Only page on-call when a **concrete action** exists; idle periods alone are not incidents.
- When DLQs grow, enforce retention/ownership/replay policies; never auto-replay poison messages infinitely.
- Alerting must monitor its **own health**: Prometheus target down or Zipkin exporter down must remain visible.

## 21. Guided incident observation exercises

### 21.1. Exercise A — Happy path and tracing

1. Start Docker Compose and the app; open Zipkin/Prometheus/Grafana.
2. Submit `ORD-A` via HTTP POST.
3. Verify `GET /lab/orders/ORD-A` transitions from not found to `RECORDED`.
4. Verify `lab_orders_consumed_total{outcome="applied"}` increments.
5. Verify broker ready/unacked return to 0.
6. Open Zipkin: locate HTTP, producer, listener, and business observation spans.
7. Record the **trace ID** and **eventId**, and explain why their roles differ.

**Pass:** DB row present, publisher confirm ACK, listener handled, and corresponding traces/metrics observed.

### 21.2. Exercise B — Malformed JSON

1. Send raw invalid JSON body to `lab.orders.x`.
2. Consumer rejects it without writing a projection.
3. DLQ ready increments or the message appears in `lab.orders.dlq`.
4. `lab_orders_rejected_total{reason="invalid_json"}` increments.
5. Inspect `x-death`/headers in the DLQ if provided by the broker, verifying source queue and rejection reason.
6. Propose a payload fix followed by controlled replay, **without turning the DLQ consumer into a trust-all deserializer**.

**Pass:** malformed message is quarantined with zero DB side effects.

### 21.3. Exercise C — Wrong routing key

1. Publish to `lab.orders.x` with key `orders.unknown`.
2. Observe publisher confirm and mandatory return.
3. Verify the main queue **did not receive** the message.
4. Verify custom publisher outcome `returned` increments (if invoking publisher code supporting custom keys; direct `RabbitTemplate` calls only update broker metrics).
5. Fix the binding/routing key and republish with the same business key where appropriate.

**Pass:** clearly distinguishes **exchange ACK** from **message not routed to any queue**.

### 21.4. Exercise D — Duplicate delivery

1. Send the same `eventId` twice.
2. Observe `@RabbitListener` may run twice.
3. DB inbox/projection remains a single record, while the `duplicate` counter increments.
4. Send a **different `eventId`** with the same `orderId`; projection remains one row without changing the amount.
5. Send the same `orderId` with a different amount; it must be classified as a conflicting duplicate rather than silently overwriting.

**Pass:** idempotency holds for both message ID and business key.

### 21.5. Exercise E — Lost consumers

1. In the lab, stop the listener container via `RabbitListenerEndpointRegistry` or stop the app.
2. Keep publishing events; watch `ready` grow and `consumers` drop.
3. Restart the listener/app and wait for the queue to drain and DB projections to appear.
4. Cross-check dashboard `ready`, `consumers`, `ack rate`, and traces.
5. If a process is killed mid-processing, prove redelivery does not duplicate projections.

**Pass:** dashboard provides clear signals to diagnose unavailable consumers without mistaking idle periods for errors.

### 21.6. Exercise F — Slow database/API

1. Use a **test-only delay/latch** before transaction commit in the consumer, never `Thread.sleep` in production.
2. Send a burst of events and observe unacked/ready and listener duration.
3. Verify P95 increases and completion rate may drop.
4. Try raising concurrency from 2 → 4; measure DB connection pool/locks and real throughput.
5. Identify when bulkheads, backoff, and backlog-based autoscaling are needed instead of simply scaling CPU.

**Pass:** distinguishes ready backlog, unacked in-flight work, and business processing latency.

## 22. Runbook from alert to root cause

### 22.1. Ready rising, consumer count = 0

Check in order:

1. Are app Pods/JVMs alive? Check `/actuator/health` and broker connections.
2. Is the listener registered under the expected ID? `RabbitListenerEndpointRegistry`.
3. Are queue name, vhost, credentials, and permissions correct?
4. Is the app using the right listener factory or set to `autoStartup=false`?
5. Did the container emit `ListenerContainerConsumerFailedEvent` or `MissingQueueEvent`?
6. After recovery, does the queue drain and do DB effects resume?

**Do not:** delete the queue or move all messages to the DLQ merely because consumers temporarily disconnected.

### 22.2. Ready low but unacked high

Possible causes:

- Consumers prefetched many messages due to `prefetch` while processing slowly.
- DB pool exhausted; external API timing out; deadlocks or GC pauses.
- Listener holds long-running transactions, delaying return and ACK.
- Some deliveries finished business work while ACKs are failing.

Actions: inspect thread dumps, DB pool metrics, tracing P95, retry strategy, prefetch/concurrency settings, and broker channel state. **Ready=0 does not mean completion.**

### 22.3. Publisher confirm ACK but zero DB effect

Investigate:

1. Is `getReturned()` non-null? Message may be unroutable.
2. Does the broker queue hold messages or have active consumers?
3. Did the listener receive the message and hit a conversion or validation error?
4. Did the DLQ grow?
5. Was it filtered as a duplicate by the inbox?
6. Did the DB transaction commit or roll back due to an exception?
7. Was the message sent to a different vhost or queue?

**Do not:** conclude a message was lost solely from seeing confirm ACK and no app log.

### 22.4. Broken traces

- Are tracing bridge/exporter dependencies present?
- Is the app on Boot 3.5 or 4.x? Do properties match the version?
- Are `spring.rabbitmq.template.observation-enabled` and `listener.simple.observation-enabled` enabled on the **actual beans**?
- Was a custom template/container skipped by Boot auto-configuration?
- Did a message post-processor strip tracing headers?
- Is sampling dropping traces or is the Zipkin endpoint failing?
- Does an async outbox relay start a new root trace after the HTTP context ends?
- Is a batch listener (no built-in observation) or custom executor missing context propagation?

A missing span does not prove business message loss. Cross-check DB, metrics, logs, and broker in parallel.

## 23. Putting the lab into CI without flaky tests

A minimal CI pipeline:

```text
checkout source
  -> setup JDK 17
  -> start Docker daemon / runner supporting Testcontainers
  -> ./gradlew test
  -> publish JUnit XML reports, redacted logs
  -> optional: separate integration/chaos suite
  -> fail if assertions on DB/DLQ/returns/consumer outcomes fail
```

Example commands:

```bash
./gradlew clean test
./gradlew test --tests '*LabFlowIT'
```

**Do not require full Grafana/Zipkin in every unit test:** fast unit/integration runs focus on business correctness. To verify end-to-end tracing, add a dedicated **environment smoke test** spinning up Zipkin and querying spans via API with timeouts/retries, without making the tracing backend a hard dependency of business transactions.

### 23.1. Anti-flakiness rules

- Generate **fresh `eventId`/`orderId` values per test**; never share static names like `ORD-1` across parallel tests.
- Tests sharing a queue/DLQ can steal each other's messages; limit parallelism or isolate by vhost/queue/container.
- Avoid `Thread.sleep(1000)` as an assertion. Use Awaitility for DB state; when testing duplicates, wait for attempts/requeues to complete before asserting.
- Static Testcontainers `@Container` fields live for the test class; never stop RabbitMQ/PostgreSQL inside one method if subsequent methods share the Spring context.
- Never annotate asynchronous end-to-end test methods with `@Transactional` if you need consumer threads to observe commits.
- Set **realistic timeouts** for slow CI runners; on timeout, print diagnostics: ready/unacked/consumers/DLQ, logs, and latest DB state.
- If external Redis/APIs are out of scope, mock at the boundary; keep RabbitMQ and PostgreSQL **real** for integration guarantees.
- Never purge production queues or use production credentials in CI.
- Enable bounded `DEBUG` logging on CI failures while avoiding logging sensitive payloads verbatim.

## 24. Resource tuning for metrics and trace pipelines

Good observability must **not overload the broker or app**:

| Area | Recommendation |
| --- | --- |
| RabbitMQ Prometheus | Request `/metrics/detailed` only for needed families; avoid full `per-object` when queue counts are large |
| Scrape interval | 15–30s for labs/small services; measure exporter CPU/latency as cluster size grows |
| Tracing sampling | 100% in labs only; tune production rates by traffic, error rate, and retention |
| Metric labels | Restrict to bounded labels: queue, service, outcome, environment, listener ID |
| Log fields | Searchable `eventId`/`orderId`/`traceId`, with redacted secrets and minimized PII |
| Trace attributes | Never attach raw bodies, cards/tokens, or sensitive request headers |
| Dashboards | Use bounded template variables; avoid unnecessary scans across all instances/queues |
| Exporter failure | Telemetry must never block consumer transactions or produce fake ACKs |
| Retention | Configure independent retention for logs, metrics, traces, and DLQs per compliance/SLO |
| Alert grouping | Group by queue/service/cluster so one broker outage doesn't page dozens of Pods |

Across multi-node RabbitMQ clusters, Prometheus must scrape **every broker node** per RabbitMQ guidance; when aggregating per-queue metrics, understand per-node semantics and avoid double-counting across jobs. A single-node Compose setup does not fully mirror a production quorum cluster.

## 25. Extending the lab after meeting minimum criteria

This lab covers a simplified publish–consume–DB pipeline. You can iterate incrementally:

1. **Transactional outbox on the producer:** commit Order state + outbox record in one DB transaction, with a claim/lease relay tracking confirms/returns.
2. **Delayed retry queues:** distinguish transient errors from poison messages using TTL+DLX or RabbitMQ delayed-retry patterns to avoid requeue storms.
3. **Multi-replica publishers/consumers:** size total concurrency, prefetch, and Hikari pools; measure redelivery during rolling updates.
4. **Cross-service distributed tracing:** split API and Consumer into separate apps pointing at Zipkin; verify trace propagation across AMQP.
5. **End-to-end SLOs:** measure elapsed time from producer event commit to consumer business effect (distinct from listener processing duration).
6. **Quorum queues and DLQ safety:** test RabbitMQ node outages and dead-letter strategies.
7. **Chaos testing with Toxiproxy:** independently inject dropped publish confirms, lost consumer ACKs, down trace exporters, and DB timeouts.
8. **Alert automation:** configure Grafana/Alertmanager team routing, attach runbook URLs, and prevent alert storms.

With each extension, keep a baseline test so you know whether a change truly improved reliability or only altered metrics emission.

## 26. Lab completion checklist

- [ ] Selected the Spring Boot 3.5/Spring AMQP 3.2 baseline without mixing incompatible Jackson/Retry/AMQP 1.0 APIs?
- [ ] Verified RabbitMQ exchange/queue/binding and DLX/DLQ on a real broker?
- [ ] Enabled correlated confirms + mandatory returns on the producer and distinguished ACK from unroutable?
- [ ] Built the consumer with fixed DTO parsing, validation, and payload bounds instead of trusting arbitrary type headers?
- [ ] Protected inbox and projection with unique constraints committed in the same local DB transaction?
- [ ] Tested duplicate `eventId` and different `eventId` sharing the same `orderId`?
- [ ] Tested invalid JSON landing in the DLQ with zero side effects?
- [ ] Tested wrong routing key receiving a mandatory return?
- [ ] Tested post-DB-commit/pre-ACK fault injection and verified redelivery does not equal exactly-once without idempotency?
- [ ] Used dynamic Testcontainers ports for RabbitMQ/PostgreSQL without depending on a developer's local broker/DB?
- [ ] Used Awaitility for state assertions rather than fixed sleeps or `@Transactional` tests hiding async bugs?
- [ ] Enabled Observation on the **actual** `RabbitTemplate` and listener container beans?
- [ ] Inspected HTTP/publish/consume/business spans in Zipkin under lab sampling?
- [ ] Verified `/actuator/prometheus` and `/metrics/detailed` expose required series?
- [ ] Built Grafana panels for ready, unacked, consumers, DLQ, ACK/redelivery rate, duplicates, publisher outcomes, and latency?
- [ ] Configured alerts for target down, consumer=0+backlog, growing DLQ, and unroutable publishes?
- [ ] Prepared a runbook tracing from alert to DB/broker/traces using business/event IDs?
- [ ] Clearly separated **metrics** (trends), **traces** (relationships/timing), **logs** (context), and **database** (business truth)?
- [ ] Ensured traces/logs/metrics never leak secrets or introduce unbounded cardinality?
- [ ] Separated CI/CD negative testing and chaos suites from production alerting and operations?

**Conclusion:** a Spring AMQP lab is only truly complete when **it not only sends and receives messages, but also proves correct outcomes under retries/duplicates, verifies routing and dead-lettering, traces messages from producer to consumer, and operates via actionable dashboards and alerts**. Testcontainers proves the broker and database actually work together; Micrometer Observation/Zipkin reveals causal relationships across steps; Prometheus/Grafana surfaces queue health and latency. Combining these evidence sources lets you troubleshoot incidents without confusing publisher confirms, consumer ACKs, telemetry, and business commits.

## Official references

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest`, `TestRabbitTemplate`, and limitations of brokerless tests.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): enabling `observationEnabled` on `RabbitTemplate`/listeners, conventions, and batch limitations.
- [Spring AMQP 3.2 — Micrometer Observation Metrics/Spans](https://docs.spring.io/spring-amqp/reference/3.2/appendix/micrometer.html): `spring.rabbit.listener`, `spring.rabbit.template`, tags/metric conventions.
- [Spring AMQP — Micrometer Timers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): `spring.rabbitmq.listener` name when using legacy timer mode.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer tracing bridge, Zipkin, sampling, and Spring Boot auto-configuration.
- [Spring Boot 3.5 — Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.*.observation-enabled`, publisher confirms/returns, listener retry, and tracing properties.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html): dynamic properties/service connections in integration tests.
- [Testcontainers — RabbitMQ](https://java.testcontainers.org/modules/rabbitmq/): broker container and dependencies by Testcontainers version.
- [Testcontainers — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): real database for transaction/unique constraint tests.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, port 15692, `/metrics/detailed`, and per-queue series.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): management vs. Prometheus plugin, metric limits, and health.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): confirm/ACK as two distinct boundaries, redelivery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/DLX/DLQ, dead-letter policies, and routing loss caveats.


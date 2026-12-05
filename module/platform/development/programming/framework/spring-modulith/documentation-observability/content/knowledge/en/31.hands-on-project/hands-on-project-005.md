# Observing an Asynchronous Domain Event

In a Spring Boot application organized with Spring Modulith, **domain events** allow a module to broadcast a business occurrence without directly invoking the implementation of a receiving module. When a listener runs **asynchronously**, the HTTP request may return before the event has finished processing. Consequently, "publish succeeded", "business outcome committed", and "telemetry appeared on the dashboard" are three distinct facts.

This lesson belongs to the **Hands-on Project** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to document application module boundaries and observe interactions inside a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. You will build an `orders → notifications` lab with an `OrderPlaced` event, produce a queryable processing outcome, measure attempts/latency, observe traces across threads, and diagnose a listener failure.

> The example uses a Spring Boot setup based on Jakarta Persistence and a Spring Modulith version compatible with `@ApplicationModuleListener`. Check the BOM/dependencies for your project's version. The lab simulates notifications with an H2 record instead of sending real emails. The code is presented for you to create in a sample project; the illustrative commands and tests were not executed inside this article.

## 1. Objectives and Acceptance Criteria

After completing this lesson, you will be able to:

1. Define a public domain event at a module boundary and verify dependencies with `ApplicationModules.verify()`.
2. Publish an event inside a transaction and understand how an after-commit listener runs on an asynchronous executor.
3. Distinguish *publish call*, *handling attempt*, method-level success, and committed outcome.
4. Use Micrometer Counter, Timer, and Observation to track outcomes and latency without cardinality explosion.
5. Inspect the module graph, Actuator, event metrics, tracing, and context propagation on a real flow.
6. Reproduce a failure, separate missing listeners from telemetry failures, and test async behavior with deadline-based conditions.

**Expected deliverables:** one order creation request, one `NotificationReceipt` appearing after listener processing, passing module boundary verification, metrics showing at least one success attempt, and a failure experiment with clear evidence. Traces can be verified in a backend once an appropriate bridge/exporter is enabled.

## 2. Business Flow and Measurement Checkpoints

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant O as orders
    participant DB as Database
    participant P as ApplicationEventPublisher
    participant X as Async Executor
    participant N as notifications
    participant T as Metrics / Tracer

    C->>O: POST /orders
    O->>DB: save PurchaseOrder
    O->>P: publish OrderPlaced
    O->>DB: COMMIT transaction
    P-->>X: dispatch after commit
    O-->>C: HTTP 201 + orderId
    X->>N: on(OrderPlaced) on another thread
    N->>T: record attempt and observation
    N->>DB: save NotificationReceipt
    N->>T: record outcome / duration
```

This is a logical diagram. The listener can start very quickly after commit, sometimes before the client finishes receiving the HTTP response; do not rely on response timing to infer exact ordering between the two threads.

| Checkpoint | What it proves | What it does not prove |
|---|---|---|
| `publishEvent()` returns | The publisher call completed | That the transaction committed |
| Order transaction commits | The order was persisted | That the listener ran |
| Listener starts | A *handling attempt* occurred | That processing succeeded |
| Listener body returns | The attempt did not throw inside the body | That the listener transaction committed if commit happens after the body |
| Receipt exists in DB | The lab outcome was durably written | That a real email reached the user |
| Meter increments in JVM | Instrumentation executed | That the backend stored it or a panel displays it |
| Trace appears in backend | One execution path was observed | That every event was traced (sampling may drop some) |

A single event can have multiple consumers; during retries, a single consumer has multiple attempts. Do not use attempt counts to report unique domain events.

## 3. Package Structure and Module Graph

```text
com.example.shop
├── ShopApplication.java
├── AsyncConfiguration.java
├── orders/
│   ├── OrderPlaced.java
│   └── internal/
│       ├── PurchaseOrder.java
│       ├── PurchaseOrders.java
│       ├── OrderService.java
│       └── OrderHttpController.java
├── notifications/
│   └── internal/
│       ├── NotificationReceipt.java
│       ├── NotificationReceipts.java
│       ├── LabNotificationSender.java
│       ├── NotificationListener.java
│       └── NotificationHttpController.java
└── telemetry/
    └── EventMeasurements.java
```

Under default detection, Spring Modulith treats direct sub-packages under `ShopApplication`'s package as application modules. `orders.OrderPlaced` in the base package is public API; `orders.internal` holds the implementation. `notifications` references the public type from `orders` and does not import `orders.internal`. The executor configuration is placed at the root so it does not accidentally create a separate `config` module.

```mermaid
flowchart LR
    N["notifications"] -->|"Uses OrderPlaced"| O["orders"]
    N --> T["telemetry"]
    O --> T
```

The source dependency graph points from `notifications` to `orders` because the consumer imports the event type; the **runtime event flow** moves from the publisher in `orders` to the listener in `notifications`. The two arrows describe two different concepts.

## 4. Preparing the Environment and Dependencies

Create a Spring Boot application with Web, Spring Data JPA, Actuator, Spring Modulith core, and test support. Use H2 for real transactions without an external database. Illustrative Maven dependencies section:

```xml
<!-- Choose a Spring Modulith BOM compatible with your project's Spring Boot version.
     The snippet below shows only the dependencies section, not a complete pom.xml. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
  </dependency>
  <dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Extensions to select according to the Spring Modulith version in use:

| Need | Component |
|---|---|
| Module graph and canvas | Spring Modulith docs/`Documenter` |
| Runtime module metadata | Spring Modulith Actuator/Insight + Spring Boot Actuator |
| Durable Event Publication Registry | JDBC/JPA starter or store supported by current version |
| Prometheus metrics | Micrometer Prometheus registry, scrape target |
| OpenTelemetry tracing | Micrometer Tracing bridge, OTLP exporter, and collector/backend |
| Propagating context across executor | Spring Framework `ContextPropagatingTaskDecorator` and compatible Micrometer Context Propagation |
| Waiting in async tests | JUnit, Spring Boot Test, and Awaitility (if not already present) |

Having `@ApplicationModuleListener` alone does not mean you have a durable event queue and automatic post-crash retries; you need the Event Publication Registry along with persistence/recovery configuration if your use case requires it.

Lab configuration in `application-lab.yml`:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:modulith-lab;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password: ""
  jpa:
    hibernate:
      ddl-auto: create-drop

lab:
  notification:
    fail: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith,prometheus
  tracing:
    sampling:
      probability: 1.0
```

`create-drop`, H2, and 100% sampling are for lab use only. The `modulith`/`prometheus` endpoints require the proper dependencies and access control; configuring exposure does not create an endpoint that isn't on the classpath. In production, use schema migrations, protect secrets, and tune sampling to your budget/retention.

Start when the Maven wrapper is present:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=lab
```

On Windows, you can use `mvnw.cmd`.

## 5. Creating the Event and the `orders` Module

### 5.1. Startup Class and Public Event

```java
// File: com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

```java
// File: com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {}
```

The event carries minimal, immutable data. `orderId` is used for lookup/idempotency; never use it as a metric tag. When multiple consumers share an event, manage schema or package changes for compatibility.

### 5.2. Entity and Repository

```java
// File: com/example/shop/orders/internal/PurchaseOrder.java
package com.example.shop.orders.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private UUID id;

    protected PurchaseOrder() {}

    public PurchaseOrder(UUID id) {
        this.id = id;
    }

    public UUID getId() {
        return id;
    }
}
```

```java
// File: com/example/shop/orders/internal/PurchaseOrders.java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface PurchaseOrders extends JpaRepository<PurchaseOrder, UUID> {}
```

The entity only contains an ID for demonstration and does not replace a full business aggregate.

### 5.3. Saving the Order and Publishing the Event in a Transaction

```java
// File: com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.telemetry.EventMeasurements;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {
    private final PurchaseOrders orders;
    private final ApplicationEventPublisher publisher;
    private final EventMeasurements metrics;

    OrderService(PurchaseOrders orders,
                 ApplicationEventPublisher publisher,
                 EventMeasurements metrics) {
        this.orders = orders;
        this.publisher = publisher;
        this.metrics = metrics;
    }

    @Transactional
    public UUID place() {
        UUID id = UUID.randomUUID();
        orders.save(new PurchaseOrder(id));
        publisher.publishEvent(new OrderPlaced(id, Instant.now()));
        metrics.publishCall("orders", "order_placed");
        return id;
    }
}
```

`@Transactional` is essential: transactional event listeners normally execute after commit. Publishing an event outside a transaction can prevent `@TransactionalEventListener`-style listeners from running under default settings. Here, the `publishCall` counter only counts calls, not committed orders; a transaction can still roll back after the counter increments.

### 5.4. HTTP Endpoint for Reproducing Requests

```java
// File: com/example/shop/orders/internal/OrderHttpController.java
package com.example.shop.orders.internal;

import java.net.URI;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderHttpController {
    private final OrderService service;

    OrderHttpController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<Map<String, String>> place() {
        UUID id = service.place();
        return ResponseEntity.created(URI.create("/orders/" + id))
                .body(Map.of("orderId", id.toString()));
    }
}
```

HTTP 201 confirms the order creation service returned successfully; it does **not** mean the listener has finished processing. This endpoint is for lab use only; real applications need authentication, authorization, and validation.

## 6. Persisting a Receipt in the `notifications` Module

To verify business evidence, the consumer saves a `NotificationReceipt` record instead of sending a real email.

```java
// File: com/example/shop/notifications/internal/NotificationReceipt.java
package com.example.shop.notifications.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "notification_receipts")
public class NotificationReceipt {
    @Id
    @Column(name = "order_id", nullable = false)
    private UUID orderId;

    @Column(name = "processed_at", nullable = false)
    private Instant processedAt;

    protected NotificationReceipt() {}

    public NotificationReceipt(UUID orderId, Instant processedAt) {
        this.orderId = orderId;
        this.processedAt = processedAt;
    }

    public UUID getOrderId() { return orderId; }
    public Instant getProcessedAt() { return processedAt; }
}
```

```java
// File: com/example/shop/notifications/internal/NotificationReceipts.java
package com.example.shop.notifications.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface NotificationReceipts
        extends JpaRepository<NotificationReceipt, UUID> {}
```

Using `orderId` as the primary key helps prevent duplicate receipts for the same order. However, `existsById()` followed by `save()` is not atomic when two listeners run concurrently; production needs unique-constraint/race handling and idempotent side effects.

The test sender reads a property through `Environment`, avoiding coupling to a specific configuration binding syntax in the example:

```java
// File: com/example/shop/notifications/internal/LabNotificationSender.java
package com.example.shop.notifications.internal;

import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
@Profile("lab")
class LabNotificationSender {
    private final Environment environment;

    LabNotificationSender(Environment environment) {
        this.environment = environment;
    }

    void send(UUID orderId) {
        boolean fail = environment.getProperty(
                "lab.notification.fail", Boolean.class, false);

        if (fail) {
            throw new IllegalStateException(
                    "Simulated notification failure");
        }
        // Does not call an external mail API or external system.
    }
}
```

The `lab.notification.fail` flag is solely for testing. The bean carries `@Profile("lab")` so an application without a production adapter won't start outside the `lab` profile — an intentional safeguard of this sample.

### 6.1. Event Listener

```java
// File: com/example/shop/notifications/internal/NotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.telemetry.EventMeasurements;
import java.time.Instant;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationListener {
    private final NotificationReceipts receipts;
    private final LabNotificationSender sender;
    private final EventMeasurements metrics;

    NotificationListener(NotificationReceipts receipts,
                         LabNotificationSender sender,
                         EventMeasurements metrics) {
        this.receipts = receipts;
        this.sender = sender;
        this.metrics = metrics;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        metrics.handlingAttempt("notifications", "order_placed", () -> {
            if (receipts.existsById(event.orderId())) {
                return;
            }

            sender.send(event.orderId());
            receipts.save(new NotificationReceipt(
                    event.orderId(), Instant.now()));
        });
    }
}
```

`@ApplicationModuleListener` combines transactional event listener semantics with asynchronous execution in Spring Modulith. The listener is typically invoked after the publishing transaction commits and runs in its own transaction. If the body throws, the wrapper below rethrows the exception so event/error handling knows the attempt failed.

**Measurement limitation:** the success counter increments when the body returns, whereas a commit failure in the listener transaction could still occur afterwards. A committed receipt is stronger durable evidence. If an event is retried, the attempt metric increments again; that is the intended meaning of this metric.

### 6.2. HTTP Endpoint to Inspect Results

```java
// File: com/example/shop/notifications/internal/NotificationHttpController.java
package com.example.shop.notifications.internal;

import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/notifications")
public class NotificationHttpController {
    private final NotificationReceipts receipts;

    NotificationHttpController(NotificationReceipts receipts) {
        this.receipts = receipts;
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<Map<String, String>> status(
            @PathVariable UUID orderId) {
        return receipts.findById(orderId)
                .map(receipt -> ResponseEntity.ok(Map.of(
                        "orderId", orderId.toString(),
                        "status", "PROCESSED",
                        "processedAt",
                        receipt.getProcessedAt().toString())))
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

In the lab, 404 means no receipt exists yet. It does not distinguish a pending event from a failed one; in production, expose distinct states backed by the publication registry or business state.

## 7. Instrumenting an Attempt with Micrometer

This class is the public API of the `telemetry` module, called by other modules to record **each processing attempt**. These lab metric names are managed by the project; we do not claim Spring Modulith creates them out of the box.

```java
// File: com/example/shop/telemetry/EventMeasurements.java
package com.example.shop.telemetry;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class EventMeasurements {
    private final MeterRegistry registry;
    private final ObservationRegistry observations;

    public EventMeasurements(
            MeterRegistry registry, ObservationRegistry observations) {
        this.registry = registry;
        this.observations = observations;
    }

    public void publishCall(String sourceModule, String eventType) {
        Counter.builder("lab.domain.event.publish.calls")
                .description("Publisher calls, not committed events")
                .tag("source_module", sourceModule)
                .tag("event_type", eventType)
                .register(registry).increment();
    }

    public void handlingAttempt(
            String consumerModule, String eventType, Runnable body) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        Observation observation = Observation
                .createNotStarted("lab.domain.event.handle", observations)
                .lowCardinalityKeyValue("consumer.module", consumerModule)
                .lowCardinalityKeyValue("event.type", eventType);

        try {
            observation.observe(body);
        } catch (RuntimeException | Error error) {
            outcome = "failure";
            throw error;
        } finally {
            Counter.builder("lab.domain.event.handler.attempts")
                    .description("Event handler execution attempts")
                    .tag("consumer_module", consumerModule)
                    .tag("event_type", eventType)
                    .tag("outcome", outcome)
                    .register(registry).increment();

            sample.stop(Timer
                    .builder("lab.domain.event.handler.duration")
                    .description("Duration of one handler attempt")
                    .tag("consumer_module", consumerModule)
                    .tag("event_type", eventType)
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
```

The instrumentation captures three distinct semantics:

| Signal | Recording point | How to interpret |
|---|---|---|
| `publish.calls` Counter | After calling `publishEvent` without throwing | Call count; does not prove commit |
| `handler.attempts` Counter | After each callback succeeds or fails | One event can have multiple attempts when retried |
| `handler.duration` Timer | Around callback body | Execution time of one attempt; excludes queue wait time |
| `lab.domain.event.handle` Observation | Around the same body | Can produce spans and timers via observation handlers |

When Spring Modulith instrumentation is enabled, built-in metrics/spans may also be produced. **Do not double-count** two counters or two timers with identical semantics. Only use bounded tags such as module, event type, and outcome; never attach order IDs, event IDs, emails, trace IDs, or exception messages to metrics.

## 8. Configuring the Executor and Context Propagation

When a listener executes via `@Async` on another thread, thread-bound context from Micrometer Tracing may not carry over. You must verify **which executor the annotation actually uses** and decorate it with a compatible context propagation mechanism.

Example configuration placed in the root package:

```java
// File: com/example/shop/AsyncConfiguration.java
package com.example.shop;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean(name = "taskExecutor")
    public ThreadPoolTaskExecutor taskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(6);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

In typical Spring `@Async` setups, the `taskExecutor` bean serves as the default executor when no other name is specified. However, if multiple `TaskExecutor` beans exist, or if a custom `AsyncConfigurer`, custom event multicaster, or Spring Modulith dispatch override is present, check **which executor actually ran the callback**. Do not conclude propagation works merely because a `TaskDecorator` bean exists in the context.

```mermaid
flowchart LR
    H["HTTP trace context"] --> O["orders.publish"]
    O --> X["Async executor<br/>ContextPropagatingTaskDecorator"]
    X --> N["notifications.on"]
    N --> M["Micrometer Observation"]
    M --> B["Exporter → Tracing backend"]
```

For spans to actually arrive at the backend, you need a compatible tracing bridge, exporter, collector, sampling, and credentials. When events cross a broker or process boundary, an in-JVM `TaskDecorator` cannot carry context over the network; configure propagation via message headers respecting trust boundaries.

With async processing, traces may show either parent-child relationships or span links depending on instrumentation. The goal is **correlating and explaining the execution flow**, not forcing every listener to become a direct child of the HTTP span in every case.

## 9. Verifying Architecture with Spring Modulith

Write a boundary verification test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void verifiesApplicationModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test detects circular dependencies or illegal implementation access, such as a class in `notifications` importing `orders.internal.PurchaseOrders`. It does not run real events or check the telemetry pipeline.

When compatible docs dependencies are present, generate the module graph and canvases:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateArchitectureDocs() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);
        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

The module graph describes **static dependency relationships**, not how many events actually fire per second. To inspect the model at runtime, if Spring Modulith Actuator is present and the endpoint is exposed in an authorized environment:

```bash
curl --fail --silent http://localhost:8080/actuator/modulith
```

The output should describe the expected modules and dependencies. A missing endpoint can be due to dependencies, exposure, security, or management path; it does not prove no modules exist. Do not expose architectural metadata or sensitive Actuator endpoints openly on the Internet.

## 10. Running the Happy Path

Start the app with the `lab` profile and `lab.notification.fail=false`. Place an order:

```bash
curl -i -X POST http://localhost:8080/orders
```

Illustrative response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"orderId":"a1cf8232-30ca-4e4f-b084-22caa8f94e19"}
```

Use the **actual ID** from the response to check the result:

```bash
curl -i \
  http://localhost:8080/notifications/a1cf8232-30ca-4e4f-b084-22caa8f94e19
```

Once the listener completes and the receipt commits, the response looks like:

```json
{
  "orderId": "a1cf8232-30ca-4e4f-b084-22caa8f94e19",
  "status": "PROCESSED",
  "processedAt": "2026-11-27T04:00:00Z"
}
```

The ID and timestamp are illustrative samples. The first GET may return 404 because the listener has not finished yet; that is not yet proof of failure. Poll within a bounded window, then inspect listener logs and the DB if the receipt still does not appear.

**Success indicators** include: POST 201, order committed, receipt matching the ID present, and `outcome=success` counter recorded. When tracing/exporter are enabled, inspect spans to verify linkage back to the original request.

## 11. Reading Metrics via Actuator and Dashboards

After real traffic, inspect the logical meters:

```bash
curl --fail --silent http://localhost:8080/actuator/metrics

curl --fail --silent \
  http://localhost:8080/actuator/metrics/lab.domain.event.handler.attempts
```

If a Prometheus registry is present and the endpoint is exposed:

```bash
curl --fail --silent \
  http://localhost:8080/actuator/prometheus
```

Dot-separated Micrometer names may be normalized when exported to Prometheus, for example:

| Logical meter | Possible Prometheus name |
|---|---|
| `lab.domain.event.publish.calls` Counter | `lab_domain_event_publish_calls_total` |
| `lab.domain.event.handler.attempts` Counter | `lab_domain_event_handler_attempts_total` |
| `lab.domain.event.handler.duration` Timer | `lab_domain_event_handler_duration_seconds_count` and `_sum` |

These are common illustrative names, **not a guarantee for every registry**. Inspect actual output to confirm series names and labels; having a meter in the JVM does not prove the collector/backend stored it.

Assuming a Prometheus-compatible backend actually contains those series names, try these queries:

**Handling attempts by outcome:**

```promql
sum by (consumer_module, event_type, outcome) (
  increase(lab_domain_event_handler_attempts_total[15m])
)
```

**Attempt rate per second:**

```promql
sum by (consumer_module, outcome) (
  rate(lab_domain_event_handler_attempts_total[5m])
)
```

**Average attempt duration (seconds):**

```promql
sum by (consumer_module, event_type) (
  rate(lab_domain_event_handler_duration_seconds_sum[5m])
)
/
on (consumer_module, event_type)
sum by (consumer_module, event_type) (
  rate(lab_domain_event_handler_duration_seconds_count[5m])
)
```

**Attempt failure percentage:**

```promql
100 *
sum by (consumer_module, event_type) (
  rate(lab_domain_event_handler_attempts_total{
    outcome="failure"
  }[5m])
)
/
on (consumer_module, event_type)
sum by (consumer_module, event_type) (
  rate(lab_domain_event_handler_attempts_total[5m])
)
```

These ratios are **not** the percentage of undelivered orders: an event may fail on the first attempt and succeed on retry. With no traffic, the denominator is 0 / series absent; dashboards should show "No traffic" or "Insufficient data" rather than inferring 100% success. Sparse counters, long scrape intervals, or single samples can make `rate()` empty.

### 11.1. Reading Module Metadata and Metrics Together

| Source | Question answered |
|---|---|
| `ApplicationModules.verify()` | Are boundary rules respected? |
| Documenter/module graph | Which module depends on which? |
| `/actuator/modulith` | Which modules are recognized at runtime? |
| `/actuator/metrics` | Which meters exist in the JVM, and what are their values? |
| Exporter/scrape/collector | Is telemetry leaving the JVM? |
| Backend query | Is data actually stored and queryable? |
| Dashboard | Does the panel use the right metric, labels, tenant, and time range? |

A **"backend receives telemetry but dashboard shows No data"** issue can simply be caused by a panel filtering `service.name` by module name or selecting the wrong data source/tenant. A valid Spring Modulith module graph does not guarantee correct dashboard queries.

## 12. Observing Traces Across Asynchronous Events

Some Spring Boot 3.x versions allow OTLP tracing configuration like:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

This is an illustrative collector endpoint; you still need a compatible Micrometer tracing bridge and exporter. `localhost` inside a Java container is not the collector container; in Docker, use the service name or appropriate network IP.

After creating an order, inspect the trace:

1. Trace ID or correlation of the `POST /orders` HTTP request.
2. Processing span in `orders` if instrumentation is enabled.
3. Span/observation `lab.domain.event.handle` in `notifications`.
4. Resource attributes such as `service.name` and module/event-type attributes actually stored by the backend.
5. Whether the trace ID or span links continue across the asynchronous thread.
6. Receipt outcome and processing timestamp match the trace timing as expected.

A Modulith application hosts multiple modules in the **same JVM**, so `orders` and `notifications` are not by default two microservices with two different `service.name` values. You typically filter by the application's service resource first, then by module attributes on the spans.

If the listener span is missing, check whether the listener actually ran (receipt), instrumentation/`ObservationRegistry`, sampling, `TaskDecorator`, exporter/collector, and query/tenant/time range. Do not alter module dependencies when the root cause is missing trace context.

## 13. Reproducing Failures and Observing Failure Behavior

Flip the lab flag:

```yaml
lab:
  notification:
    fail: true
```

Restart the lab app, then place a **new order**. `LabNotificationSender` will throw an exception. Expected evidence:

| Signal | Behavior |
|---|---|
| POST /orders | May still return 201 because event handling is async |
| `purchase_orders` row | Committed order exists |
| `NotificationReceipt` | Does not appear for the failed event |
| Handler attempts | Counter with `outcome=failure` increments |
| Handler duration | Timer still records duration of the failed attempt |
| Trace/Observation | May record an error if the Observation/Tracing pipeline is active |
| Event Publication Registry | Can retain an incomplete publication **if** an appropriate store is enabled |

**Note on recovery:** `@ApplicationModuleListener` does not by itself guarantee infinite retries or crash persistence of events. To verify recovery capabilities, you need a configured Event Publication Registry/broker or equivalent mechanism, along with version-appropriate resubmission policies. Never infer "auto-retried" from attempt counters without verifying.

After setting `fail=false` back and restarting, create a **new order** to verify the success branch. That **does not prove the previously failed order recovered**. To prove recovery, trigger resubmission of the old publication via the supported mechanism, wait for a receipt for the **exact old orderId**, and confirm completion status in the registry store.

### 13.1. Diagnostic Flowchart When Receipt Is Missing

```mermaid
flowchart TD
    A["POST 201 but no receipt yet"] --> B{"Order committed successfully?"}
    B -- "No" --> C["Check DB and transaction; after-commit did not run"]
    B -- "Yes" --> D{"Was listener invoked?"}
    D -- "No" --> E["Check bean scan, annotation, async, dispatch"]
    D -- "Yes" --> F{"Did handler throw?"}
    F -- "Yes" --> G["Check exception, attempt metric, retry/recovery"]
    F -- "No" --> H{"Did receipt commit succeed?"}
    H -- "No" --> I["Check transaction, DB constraints, and commit"]
    H -- "Yes" --> J["Check status API then telemetry/dashboard"]
```

**Distinguishing business failures from observability failures:** an existing receipt with a missing trace points to the telemetry pipeline; a missing receipt with a throwing listener points to handler/recovery logic.

## 14. Testing Async Flows with Polling Instead of Fixed Sleeps

Never write `Thread.sleep(1000)` and assume the listener must have finished. On CI, thread scheduling and database latency vary. Use Awaitility or bounded polling against a real state condition.

### 14.1. HTTP → Event → Receipt Integration Test

Example using compatible Spring Boot Test, MockMvc, JdbcTemplate, and Awaitility:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = "lab.notification.fail=false")
@AutoConfigureMockMvc
@ActiveProfiles("lab")
class AsyncEventIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate jdbc;

    @Test
    void eventuallyCreatesReceipt() throws Exception {
        String response = mvc.perform(post("/orders"))
                .andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString();

        UUID id = UUID.fromString(
                json.readTree(response).path("orderId").asText());

        await().atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> {
                    Integer rows = jdbc.queryForObject(
                            "select count(*) from notification_receipts " +
                            "where order_id = ?",
                            Integer.class, id);
                    assertThat(rows).isEqualTo(1);
                });
    }
}
```

This test verifies that the HTTP request and event listener eventually create the right receipt. It does not prove events survive crashes or that traces reached the collector. Those guarantees require dedicated tests with an event publication store and observability backend.

### 14.2. Testing Metric Wrapper Semantics

Use `SimpleMeterRegistry` and `ObservationRegistry.create()` to exercise one success and one failure call:

```java
var registry =
        new io.micrometer.core.instrument.simple.SimpleMeterRegistry();
var observations =
        io.micrometer.observation.ObservationRegistry.create();
var telemetry =
        new com.example.shop.telemetry.EventMeasurements(
                registry, observations);

telemetry.handlingAttempt(
        "notifications", "order_placed", () -> {});

try {
    telemetry.handlingAttempt(
            "notifications", "order_placed",
            () -> { throw new IllegalStateException("simulated"); });
} catch (IllegalStateException expected) {
    // Exception must continue propagating outward.
}

double success = registry
        .get("lab.domain.event.handler.attempts")
        .tags("consumer_module", "notifications",
              "event_type", "order_placed",
              "outcome", "success")
        .counter().count();

double failure = registry
        .get("lab.domain.event.handler.attempts")
        .tags("consumer_module", "notifications",
              "event_type", "order_placed",
              "outcome", "failure")
        .counter().count();

// Both must equal 1 in an isolated test.
```

When turning this snippet into a JUnit test, add assertions and close the registry. This test only checks the measurement wrapper; it does not replace integration tests with real transactions and events.

### 14.3. Testing Durability and Context Propagation

If the Event Publication Registry is enabled, also test the sequence: listener fails → publication remains pending → fix error/resubmit → receipt appears for the **same old ID** → publication completes. Registry APIs and re-publication mechanisms vary by Spring Modulith line, so consult your version's docs.

If tracing is enabled, verify spans/correlation for a test request when the handler runs on the executor, rather than relying only on thread names. You can use a test backend or a suitable in-memory span exporter.

## 15. Common Pitfalls

| Symptom | Where to check |
|---|---|
| POST 201, listener does not run | Transaction, `@ApplicationModuleListener`, bean scanning, executor |
| Missing sender bean | `lab` profile and bean conditions |
| Listener runs on HTTP thread | Async proxy/executor in use |
| Publish counter increments, success does not | Listener did not run or attempt failed |
| No receipt yet, but success counter increments | Counter recorded before listener transaction committed |
| Duplicate receipts written | Idempotency and transaction/concurrency handling |
| HTTP trace exists but listener span missing | Observation instrumentation, sampling, context, exporter |
| Listener creates separate trace | Context propagation or span links semantics |
| Metric exists in JVM, dashboard shows No data | Registry, scrape/OTLP, backend, labels, tenant, time range |
| `/actuator/modulith` returns 404 | Missing dependency/exposure or management security |
| Flaky PASS/FAIL test | Fixed sleep instead of await condition |
| No retry after failure | Missing registry persistence/resubmission policy |

## 16. Acceptance Checklist

- [ ] `OrderPlaced` sits in the public API of the publishing module.
- [ ] Dependency graph is valid and consumers do not access `orders.internal`.
- [ ] Order is saved inside a transaction before the after-commit listener runs.
- [ ] Listener executes asynchronously and creates a queryable receipt.
- [ ] Event type and module tags use stable, low-cardinality labels.
- [ ] Counters separate publish calls from handler attempts by outcome.
- [ ] Timer measures attempt duration and is not misinterpreted as end-to-end latency.
- [ ] Observation/tracing and executor context propagation are verified when enabled.
- [ ] Module graph/Actuator stay consistent with the running codebase.
- [ ] Both success and failure cases are tested, with clear understanding of retry limits and publication state.
- [ ] Integration tests poll state with a deadline rather than fixed sleeps.
- [ ] Metrics/traces are checked at JVM, pipeline, and backend layers before blaming dashboards.
- [ ] Secrets, sensitive payloads, and transaction IDs are kept out of metric tags.

## 17. Extensions After Completing the Lab

**Add a second consumer:** for example, `inventory` also listens to `OrderPlaced`; one publish now triggers two consumers, each with its own attempts. Never sum attempts as unique events.

**Add Event Publication Registry:** persist publications in a supported store and measure outstanding/oldest pending directly from durable state rather than subtracting counters.

**Add end-to-end latency:** distinguish when the event occurred, when the transaction committed, and when each consumer started and finished. The handler Timer only measures execution time.

**Add dashboards/alerts:** track failure-attempt ratios, handler duration, backlog, and exporter errors. Enable histograms before computing P95/P99; check cardinality before enabling wide bucket sets.

**Plug in real notifications:** replace the lab sender with a port/adapter enforcing timeouts, authentication, and idempotency. Distinguish provider acceptance from actual delivery to the recipient.

## References

- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and the Event Publication Registry.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module boundaries and public APIs.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`.
- [Spring Modulith — Documentation](https://docs.spring.io/spring-modulith/reference/documentation.html): module graph/canvases.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator and observability.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing, sampling, and exporters.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): observation handlers and points of instrumentation.

**Remember:** for an asynchronous domain event, you must answer three separate questions: **was it published, was it processed, and was it observed?** Spring Modulith verifies module boundaries and orchestrates post-transaction listeners; the receipt proves the business outcome; and metrics, Actuator, and tracing prove the runtime path. Only by combining deadline-based tests with evidence at each layer can you make reliable claims about an asynchronous event.

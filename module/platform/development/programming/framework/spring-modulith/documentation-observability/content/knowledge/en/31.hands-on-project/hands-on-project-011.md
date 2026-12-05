# Writing Tests for Endpoints and Telemetry

## 1. Capstone Lab: What Are We Testing?

In a Spring Boot application structured with **Spring Modulith**, an HTTP endpoint may return `202 Accepted` right after recording an order, while a listener in another application module continues processing the event asynchronously. If you only assert the HTTP status, the team cannot tell whether the transaction committed, the event was received, or the observability system recorded the execution.

The lesson **Writing Tests for Endpoints and Telemetry** belongs to the **Hands-on Project** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The goal is to combine application module boundary documentation, the **module graph**, Spring Boot **Actuator**, **event metrics**, **tracing**, and **context propagation** into a repeatable test suite.

After this lesson, you will be able to:

1. Write HTTP endpoint tests with MockMvc verifying status codes, JSON contracts, and invalid input handling.
2. Write boundary verification tests with `ApplicationModules.verify()` and verify published events with `PublishedEvents`.
3. Test post-commit, asynchronous listeners with durable side effects.
4. Verify custom `Observation`s produce properly named metrics with **low-cardinality** tags and never leak event IDs as metric labels.
5. Test Actuator/Prometheus, traces, and context propagation within the exact scope each test type can prove.
6. Combine smoke tests against real backends and define acceptance gates in CI/CD.

> Examples use **Java 17+, Spring Boot 3.x, and a compatible Spring Modulith 1.x release** to illustrate test imports. For Spring Boot 4.x / Spring Modulith 2.x, check starter versions, test support packages, and release notes. Never pin arbitrary versions for dependencies managed by the Boot/Modulith BOMs. Hypothetical domain snippets are clearly marked; complete the repositories and test fixtures before running.

## 2. Illustrative System and Evidence to Collect

Assume an e-commerce application with two application modules:

- **orders:** accepts `POST /api/orders`, validates the request, persists the order in a transaction, and publishes `OrderPlaced`.
- **shipping:** handles `OrderPlaced` via `@ApplicationModuleListener` to create a shipment request in a separate transaction.

We want to observe the entire chain:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client
    participant O as orders module
    participant D as Database
    participant P as Event infrastructure/registry
    participant S as shipping listener
    participant T as Telemetry pipeline

    C->>O: POST /api/orders
    O->>D: Save Order in transaction
    O->>P: publishEvent(OrderPlaced)
    O->>T: Observation order submission / event publish
    O->>D: Commit source transaction
    O-->>C: 202 Accepted + orderId, eventId
    P-->>S: Dispatch listener after commit
    S->>D: Create shipment (separate transaction)
    S->>T: Observation, metric, log, trace
    S-->>P: Mark publication completed if registry enabled
~~~

The diagram depicts **logical behavior**. Exact ordering of the HTTP response, dispatch, and publication tracking depends on the transaction, listener, and executor. In particular, a very fast listener can run almost concurrently with the HTTP response; never write tests requiring the listener *not* to have started at response time.

Checkpoints requiring evidence:

| Signal | What it proves | What it does not prove |
| --- | --- | --- |
| HTTP 202 and JSON response | Endpoint accepted the request per contract | That the listener finished processing |
| Order record in database | Order was written and visible after commit | That shipping succeeded |
| `PublishedEvents` contains `OrderPlaced` | Application service published the event | That the listener committed |
| Single shipment record exists | Business postcondition was persisted | That the tracing backend received the span |
| `shop.order.submit` metric increments | Operation observation was recorded in registry | That the trace was exported |
| Span exists in in-memory exporter | Tracing instrumentation created the span | That the staging Collector received the span |
| Trace in Jaeger/Tempo | Trace traversed the export pipeline | That the publication registry marked completed |
| Publication completed | Registry recorded listener completion per implementation semantics | That no duplicate side effects occurred on prior attempts |

Guiding principle: **each assertion must map to a specific behavior**. Never treat a single indicator as proof of the entire pipeline.

## 3. Organizing Test Layers Sensibly

| Test layer | Tools | Goal | Relative cost |
| --- | --- | --- | --- |
| Controller slice | `@WebMvcTest`, MockMvc, Mockito | HTTP status, JSON request/response, validation mapping | Low |
| Module architecture | `ApplicationModules.verify()` | Package boundaries and declared dependencies | Low |
| Module event | `@ApplicationModuleTest`, `PublishedEvents` | `orders` module publishes the right event | Medium |
| Metric/Observation unit | `SimpleMeterRegistry` + `ObservationRegistry` | Meter names, tags, counts, low/high cardinality | Low |
| Integration | `@SpringBootTest`, Testcontainers, Awaitility | Controller → transaction → async listener → persisted side effect | Higher |
| Actuator contract | HTTP client or MockMvc | Health/metrics/module endpoints and access controls | Medium |
| Tracing integration | Test exporter / OTLP test collector | Span attributes, trace linkage, export | Medium to high |
| Staging smoke | HTTP to deployed app + real backend | End-to-end infrastructure, network, database, and telemetry | High |

You do not need Docker, a Collector, or the full application for **every** test. Metric tag assertions can run against an in-memory registry; live OTLP export is verified at the appropriate layer.

## 4. Test Dependencies and Configuration

Gradle Groovy DSL example for a compatible Spring Boot 3.x and Spring Modulith application. Assumes the matching Spring Boot BOM and Spring Modulith BOM are already imported:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    implementation("org.springframework.modulith:spring-modulith-starter-core")

    runtimeOnly("org.postgresql:postgresql")

    // Application tracing when running live:
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Durable publication registry if choosing JDBC:
    implementation("org.springframework.modulith:spring-modulith-starter-jdbc")

    // Test:
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-docs")
    testImplementation("io.micrometer:micrometer-observation-test")

    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}
~~~

Depending on the Spring Modulith version, the core starter and JDBC starter pull in different components; inspect the dependency tree to check the runtime classpath. If the project already uses the JPA registry, do not add the JDBC registry alongside it. Projects also need schema migrations for domain tables and publication registry tables when persisting publications.

In tests, avoid letting the default OTLP exporter send spans to a production backend. Disable the exporter for local tests or configure a dummy endpoint; only route to a real staging Collector during staging smoke tests.

Illustrative `src/test/resources/application-test.yml`:

~~~yaml
spring:
  application:
    name: shop-modulith-test

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
  tracing:
    sampling:
      probability: 1.0
~~~

The config above omits external telemetry exporters so unit/integration tests do not depend on a live backend. How you disable exporters or plug in an in-memory exporter depends on the starter/version. In Spring Boot tests, **full observability is often not auto-configured by default** unless explicitly enabled with the appropriate test annotation/config; keep this in mind when testing automatic metrics/traces.

## 5. Preparing Contracts and Business Code Used Across Tests

A self-contained test suite needs clear API and domain event contracts. API example:

~~~http
POST /api/orders
Content-Type: application/json

{"clientReference":"IT-ORDER-001"}
~~~

Success response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "orderId": "c1cc62d1-9e60-4795-a0a0-6b6222672091",
  "eventId": "9ad998cc-75c6-4cf3-a281-dc7a739975e8"
}
~~~

`202 Accepted` here means the order was accepted for asynchronous continuation; clients **must not assume** shipment is complete.

### 5.1. Request, Response, and Event

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record CreateOrderRequest(String clientReference) {}
public record OrderAccepted(UUID orderId, UUID eventId) {}
public record OrderPlaced(UUID eventId, UUID orderId) {}
~~~

In real Java code, these public top-level records belong in **their own corresponding source files**. They are grouped in one block here to focus on the interface contracts.

`OrderPlaced` sits in the public API of the `orders` module so `shipping` can receive the event without depending on internal classes. A stable `eventId` supports log/trace correlation and idempotency when reprocessing is needed.

### 5.2. Simple Controller for Practice

~~~java
package com.example.shop.orders;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@RestController
@RequestMapping("/api/orders")
public class OrdersController {

    private final OrderApplicationService service;

    public OrdersController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<OrderAccepted> create(
            @RequestBody CreateOrderRequest request) {

        if (request == null ||
            request.clientReference() == null ||
            request.clientReference().isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "clientReference is required");
        }

        return ResponseEntity.accepted()
            .body(service.submit(request.clientReference()));
    }
}
~~~

The example manually validates `clientReference` to demonstrate basic validation testing. Real applications should use Jakarta Bean Validation with `@Valid`, `@NotBlank`, and consistent error mapping when the validation starter is present.

### 5.3. Publisher Inside a Transaction

~~~java
package com.example.shop.orders;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrdersRepository repository;
    private final ApplicationEventPublisher publisher;
    private final OrderTelemetry telemetry;

    public OrderApplicationService(
            OrdersRepository repository,
            ApplicationEventPublisher publisher,
            OrderTelemetry telemetry) {
        this.repository = repository;
        this.publisher = publisher;
        this.telemetry = telemetry;
    }

    @Transactional
    public OrderAccepted submit(String clientReference) {
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        telemetry.observeSubmit(eventId, () -> {
            repository.insert(orderId, clientReference);
            publisher.publishEvent(new OrderPlaced(eventId, orderId));
        });

        return new OrderAccepted(orderId, eventId);
    }
}
~~~

`OrdersRepository.insert` is a hypothetical repository method to implement with real JPA/JDBC. `OrderTelemetry` will be defined in the metrics section. Note that the wrapped `Observation` inside the method **ends before the transaction commits at method exit**, so it is neither a "listener completed" metric nor "database commit latency".

### 5.4. Post-Commit Listener

~~~java
package com.example.shop.shipping;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;
import com.example.shop.orders.OrderPlaced;

@Component
public class OrderPlacedListener {

    private final ShippingService shipping;

    public OrderPlacedListener(ShippingService shipping) {
        this.shipping = shipping;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        shipping.createShipmentOnce(
            event.orderId(), event.eventId());
    }
}
~~~

`ShippingService` is assumed to be **idempotent**, for instance via a unique constraint on `eventId` or `orderId`. In standard Spring Modulith lines, `@ApplicationModuleListener` provides a post-commit, asynchronous listener running in its own transaction; verify exact annotation semantics for your version.

## 6. Testing the Endpoint at the Controller Layer

First, write a fast test verifying only the **HTTP contract**. Boot 3.5 / Spring Framework 6.2 example using `@MockitoBean`:

~~~java
package com.example.shop.orders;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.springframework.http.MediaType;

@WebMvcTest(OrdersController.class)
class OrdersControllerWebTest {

    @Autowired MockMvc mvc;
    @MockitoBean OrderApplicationService service;

    @Test
    void acceptsValidRequestAndReturnsIds() throws Exception {
        var orderId = UUID.randomUUID();
        var eventId = UUID.randomUUID();

        when(service.submit("WEB-1"))
            .thenReturn(new OrderAccepted(orderId, eventId));

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"clientReference\":\"WEB-1\"}"))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.orderId").value(orderId.toString()))
            .andExpect(jsonPath("$.eventId").value(eventId.toString()));

        verify(service).submit("WEB-1");
    }

    @Test
    void rejectsBlankReferenceBeforeCallingService() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"clientReference\":\"\"}"))
            .andExpect(status().isBadRequest());
    }
}
~~~

Here `OrderApplicationService` is mocked, so the test **does not prove** an event was published or the database persisted data. That is intentional at the controller slice layer.

If Spring Security is enabled on the API, MockMvc may receive 401/403 before reaching the controller. Configure test authentication (`@WithMockUser`, request post-processors, or test security filters) matching your application's policy instead of unconditionally disabling security.

### Endpoint Assertions to Include

| Case | Request | Expected result |
| --- | --- | --- |
| Valid | `clientReference="WEB-1"` | HTTP 202, UUID-formatted `orderId`/`eventId` |
| Blank | `clientReference=""` | HTTP 400 |
| Missing field | `{}` | HTTP 400 |
| Malformed JSON | `{"clientReference":` | HTTP 400 before calling service |
| Wrong content type | `text/plain` | HTTP 415 if endpoint accepts JSON only |
| Unauthorized | Unauthorized token/user | 401/403 per security contract |
| Duplicate request | Same business idempotency key | Response matching documented policy |

Do not cram every state into a single test method. Each test should have a name describing **one behavior** and assertions sufficient to catch a specific regression.

## 7. Testing Module Contracts and Architecture Documentation

Run boundary verification independently of HTTP:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithStructureTests {

    @Test
    void applicationModuleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ShopApplication` is the hypothetical Spring Boot entrypoint. If `shipping` directly calls an unexposed `orders.internal` class or introduces a forbidden dependency cycle, `verify()` catches it according to module structure and declared rules.

To generate the module graph during build:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModulithDocumentationTests {

    @Test
    void generatesDocumentationForCurrentSource() {
        var modules = ApplicationModules.of(ShopApplication.class);
        new Documenter(modules).writeDocumentation();
    }
}
~~~

`Documenter` requires the docs dependency and writes artifacts to the configured library/build path. Never rely on a previously generated graph file as proof of newly changed code; CI should verify the graph against the **exact commit** being deployed.

**Distinguishing evidence:** a valid graph does not prove a request flowed through `shipping`; runtime traces are what show the execution path of an actual invocation.

## 8. Testing Application Events with `PublishedEvents`

Spring Modulith provides `PublishedEvents` to verify **published events** inside a module test.

~~~java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersModuleEventTests {

    @Autowired OrderApplicationService service;

    @Test
    void publishesEventWithMatchingOrderId(PublishedEvents events) {
        var accepted = service.submit("MODULE-TEST-1");

        assertThat(events.ofType(OrderPlaced.class))
            .anyMatch(event ->
                event.orderId().equals(accepted.orderId()) &&
                event.eventId().equals(accepted.eventId()));
    }
}
~~~

**Test boundary:** `PublishedEvents` proves publication occurred according to test instrumentation. It **does not prove** the `shipping` listener received it, side effects committed, or traces reached a backend.

The module test needs repositories, a transaction manager, test fixtures, and beans used by `orders`. When the module bootstrap isolates `shipping`, not initializing the `shipping` listener is normal.

### Avoiding Transaction Pitfalls in Tests

An `AFTER_COMMIT` listener only fires when the source transaction commits. If a test method is annotated with `@Transactional` and the test framework rolls back at the end, post-commit listeners will not run even though `PublishedEvents` saw the event. Therefore:

- Publication tests can assert events independently of listeners.
- End-to-end listener tests should allow `OrderApplicationService.submit`'s transaction to **actually commit** before awaiting results.
- Do not annotate end-to-end test classes with `@Transactional` unless explicitly managing commits inside the test.

## 9. Integration Testing Endpoint → Event → Listener Against a Real Database

To verify side effects, use PostgreSQL via Testcontainers instead of assuming a unit test or mock validates transactions.

Skeleton integration test with `MockMvc`, Testcontainers, and Awaitility:

~~~java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import com.jayway.jsonpath.JsonPath;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class OrderFlowIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired ShippingQueries shippingQueries;

    @Test
    void acceptedOrderEventuallyCreatesOneShipment() throws Exception {
        var reference = "IT-" + UUID.randomUUID();

        String response = mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"clientReference\":\"" + reference + "\"}"))
            .andExpect(status().isAccepted())
            .andReturn()
            .getResponse()
            .getContentAsString();

        UUID orderId = UUID.fromString(
            JsonPath.read(response, "$.orderId"));

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() ->
                assertThat(shippingQueries.countByOrderId(orderId))
                    .isEqualTo(1L));
    }
}
~~~

`ShippingQueries` is a postcondition query interface provided by your project. Database/schema migrations, repository implementations, and the listener module must exist; this is an **integration skeleton**, not a complete runnable app. To verify durable registry behavior, add the matching Spring Modulith publication registry schema and config.

Why use `Awaitility`?

- Asynchronous listeners can finish after `MockMvc` receives the response.
- `Thread.sleep(1000)` is both slow and prone to flakiness under CI load.
- `untilAsserted` retries the assertion until it passes or times out, providing clear failure diagnostics.

**Do not only assert single-run shipment count:** to test duplicate prevention on retries, write a separate test reprocessing the same event and asserting unique constraints/idempotency.

### Testing Transaction Rollbacks

Add a service operation that intentionally publishes an event and then throws an exception before transaction commit. Verify neither the order is saved nor does `shipping` create a shipment for that event. For "event did not occur" assertions, wait for a **bounded design window** and verify no side effect exists; never use an instantaneous check to claim a listener won't fire slightly later.

## 10. Instrumentation for Telemetry Tests

To produce purposeful, testable metrics, build a Micrometer Observation helper recording execution inside the `orders` module:

~~~java
package com.example.shop.orders;

import java.util.UUID;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderTelemetry {

    private final ObservationRegistry registry;

    public OrderTelemetry(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void observeSubmit(UUID eventId, Runnable operation) {
        Observation.createNotStarted("shop.order.submit", registry)
            .lowCardinalityKeyValue("module.identifier", "orders")
            .lowCardinalityKeyValue("operation", "submit")
            .highCardinalityKeyValue("event.id", eventId.toString())
            .observe(operation);
    }
}
~~~

Tag semantics:

| Key | Example value | Cardinality | Purpose |
| --- | --- | --- | --- |
| `module.identifier` | `orders` | Low: bounded module set | Group metrics/spans by module |
| `operation` | `submit` | Low: operation enum | Read throughput and latency |
| `event.id` | Per-event UUID | High | Correlate a specific event in traces/logs |

Micrometer Observation distinguishes `lowCardinalityKeyValue` from `highCardinalityKeyValue`: with standard handlers, low-cardinality key-values become metric labels, while high-cardinality values can go to tracing and **must not become metric labels**.

**Never attach** `orderId`, `eventId`, raw URLs, or emails as low-cardinality tags. With thousands of values, time-series counts in your metrics backend will explode.

## 11. Testing Observations with an In-Memory Registry

A fast unit test can instantiate `ObservationRegistry` and `SimpleMeterRegistry` directly without Spring Boot or a Collector:

~~~java
import java.util.UUID;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderTelemetryMetricsTest {

    @Test
    void metricUsesOnlyBoundedModuleTags() {
        try (var meters = new SimpleMeterRegistry()) {
            var observations = ObservationRegistry.create();

            observations.observationConfig()
                .observationHandler(
                    new DefaultMeterObservationHandler(meters));

            var telemetry = new OrderTelemetry(observations);

            for (int i = 0; i < 20; i++) {
                telemetry.observeSubmit(UUID.randomUUID(), () -> {});
            }

            Timer timer = meters.get("shop.order.submit")
                .tag("module.identifier", "orders")
                .tag("operation", "submit")
                .timer();

            assertThat(timer.count()).isEqualTo(20);

            // Distinct event IDs do not create metric labels.
            assertThat(timer.getId().getTag("event.id")).isNull();

            long matchingTimers = meters.getMeters().stream()
                .filter(m -> m.getId().getName()
                    .equals("shop.order.submit"))
                .count();

            assertThat(matchingTimers).isEqualTo(1);
        }
    }
}
~~~

What this test verifies accurately:

- `Observation` is wired to a handler producing a `Timer`.
- Twenty distinct `eventId`s still produce **one** stable set of metric labels.
- The metric has the expected name, module/operation tags, and a count of 20.

This is an **in-memory** metrics test; it does not prove Prometheus scraped it or an OTLP exporter sent spans. When multiple Observation handlers are registered, extra names and tags may differ; keep this helper test isolated from app auto-instrumentation.

### Testing the Observation Failure Path

If `operation` throws an exception, tests should verify the exception is not swallowed and the Observation closes cleanly:

~~~java
assertThatThrownBy(() ->
    telemetry.observeSubmit(UUID.randomUUID(), () -> {
        throw new IllegalStateException("test failure");
    }))
    .isInstanceOf(IllegalStateException.class);
~~~

This snippet uses static import `org.assertj.core.api.Assertions.assertThatThrownBy` inside a test fixture where `telemetry` is initialized. With the default Micrometer handler, errors may map to a bounded `error` tag by **exception class**. Never put `exception.getMessage()` or SQL text into metric tags.

## 12. Testing Event Listener Metrics

In the `shipping` module, measure **attempts** by event type and outcome rather than mistaking publication counts for completed events:

~~~java
package com.example.shop.shipping;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ShippingAttemptMetrics {

    private final Counter succeeded;
    private final Counter failed;

    public ShippingAttemptMetrics(MeterRegistry registry) {
        succeeded = Counter.builder("shop.shipping.attempts")
            .tag("module.identifier", "shipping")
            .tag("event.type", "OrderPlaced")
            .tag("outcome", "success")
            .register(registry);

        failed = Counter.builder("shop.shipping.attempts")
            .tag("module.identifier", "shipping")
            .tag("event.type", "OrderPlaced")
            .tag("outcome", "failure")
            .register(registry);
    }

    public void success() { succeeded.increment(); }
    public void failure() { failed.increment(); }
}
~~~

Wire it into the listener:

~~~java
@ApplicationModuleListener
public void on(OrderPlaced event) {
    try {
        shipping.createShipmentOnce(
            event.orderId(), event.eventId());

        metrics.success();
    } catch (RuntimeException exception) {
        metrics.failure();
        throw exception;
    }
}
~~~

This version **replaces the listener method body** from section 5 after injecting `ShippingAttemptMetrics` into the constructor; do not register a second listener for the same event just to record metrics.

Important: `success()` at the end of the method records that the **handler returned normally**, which does not necessarily prove the outer transaction and publication-completion update committed. Naming it `attempts` keeps the contract honest; to measure durable completion, query the registry or postcondition state.

Unit test for the Counter:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class ShippingAttemptMetricsTest {

    @Test
    void countsOutcomesWithoutPerEventLabels() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new ShippingAttemptMetrics(registry);

            metrics.success();
            metrics.success();
            metrics.failure();

            var success = registry.get("shop.shipping.attempts")
                .tag("module.identifier", "shipping")
                .tag("event.type", "OrderPlaced")
                .tag("outcome", "success")
                .counter();

            var failure = registry.get("shop.shipping.attempts")
                .tag("outcome", "failure")
                .counter();

            assertThat(success.count()).isEqualTo(2);
            assertThat(failure.count()).isEqualTo(1);

            assertThat(registry.getMeters())
                .allSatisfy(m ->
                    assertThat(m.getId().getTag("event.id"))
                        .isNull());
        }
    }
}
~~~

Because the test does not put UUIDs into Counter labels, meter count depends solely on bounded tags. When retrying the same `eventId`, `attempts` can exceed unique event counts — which is accurate per the metric's name and definition.

## 13. Testing Actuator Endpoints and Metrics Data

Actuator exposes the **HTTP contract** of observability. Conditions for useful tests:

- `spring-boot-starter-actuator` is present.
- `health` and `metrics` are exposed in the test profile.
- Test security config reflects intended access permissions.
- A meter is actually populated before asserting a specific metric name.

Random-port HTTP test example (Boot 3.x):

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class ActuatorEndpointTest {

    @Autowired TestRestTemplate http;

    @Test
    void healthEndpointResponds() {
        var response = http.getForEntity(
            "/actuator/health", String.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(response.getBody())
            .contains("status");
    }
}
~~~

This example assumes the health endpoint is accessible to the test client and configured health indicators report `UP`. If Spring Security is active, test with valid credentials; if the management server runs on a **separate port**, `TestRestTemplate` pointing at the application port may not reach Actuator. In that case, target the actual management port or use appropriate test utilities.

Testing the metrics endpoint similarly:

~~~java
var response = http.getForEntity(
    "/actuator/metrics", String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.OK);
assertThat(response.getBody()).contains("names");
~~~

This snippet assumes the `http` field and AssertJ import from above. **Do not just check HTTP 200** and declare metrics accurate: generate traffic, query `shop.order.submit`, and assert expected tags/counts. That test is only reliable when observability is genuinely enabled in the test context; in many Spring Boot versions, use `@AutoConfigureObservability` or matching config so `ObservationRegistry` is not replaced with a no-op.

### Testing Modulith Actuator

If Modulith Actuator/Insight is installed and the module endpoint is exposed, test `/actuator/modulith` with an authorized role. Assertions should verify the actual `orders` and `shipping` identifiers and confirm no unexposed internals leak.

`/actuator/modulith` belongs to supported extensions/versions; without the matching extension installed, **do not expect** the endpoint to appear just because Spring Modulith core is present.

### Testing Actuator Access Controls

Add security tests:

- Are unauthenticated clients allowed on `/actuator/health` per policy?
- Are unauthorized clients rejected on `/actuator/metrics` and `/actuator/modulith`?
- Can monitoring roles access the right endpoints without gaining access to unrelated business APIs?
- Do endpoints avoid leaking secrets, access tokens, JDBC URLs with passwords, or sensitive data?

Write assertions matching **your project's security contract**. A test suite that opens all of Actuator with `permitAll()` just to pass does not verify production security posture.

## 14. Testing Tracing and Context Propagation

Tracing captures execution relationships: request spans, module interaction spans, event publisher spans, listener spans, and instrumented database/HTTP operations. Unlike metrics, **spans** can carry high-cardinality attributes such as `event.id` when permitted by data policies.

There are three test levels:

1. **Observation unit test:** invoke helpers, check names and low/high tags; no exporter required.
2. **Tracing integration test:** use an in-memory span exporter or test collector to verify spans are generated and received by the exporter.
3. **Staging smoke test:** query Jaeger/Tempo/real trace backend to confirm traces traverse the pipeline.

Do not conflate these levels. Asserting that an `ObservationRegistry` updated a timer does not prove spans or OTLP export work.

### 14.1. Context Propagation on Executors

If an async listener runs on a thread pool, active trace context can be lost. Example `ContextPropagatingTaskDecorator` setup on a supported Spring Framework version:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncTelemetryConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("events-");
        executor.setTaskDecorator(
            new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

Tests must verify the listener actually executes on the decorated executor; if the app defines an `AsyncConfigurer` or multiple executors, a bean named `taskExecutor` might not be the one chosen.

**Limits of propagation:** the decorator captures context that is active **at task submission time**. In `AFTER_COMMIT` flows, the publisher's span may end before the listener is scheduled. Thus you cannot unconditionally assert **every** listener span shares the exact same `traceId` as the HTTP request. Keep a stable `eventId`/`correlationId` to connect separate traces, especially during post-restart retries.

### 14.2. Propagation Test Scenarios

| Scenario | Appropriate assertion | What not to assert |
| --- | --- | --- |
| Same thread, active span | Observed work sees trace context | That span ID equals a fixed constant |
| Worker thread, decorator enabled | Active context at submit time is restored inside task | That all `AFTER_COMMIT` listeners share HTTP trace |
| Worker thread, decorator disabled | Postcondition still completes; correlate by `eventId` | That missing `traceId` means listener didn't run |
| Retry after restart | `eventId` preserved, attempts distinguished | That `traceId` stays identical across restarts |
| Low sampling | Events still process normally | That every request appears in trace backend |

For exporter integration tests, enable 100% sampling **only in the test environment** and use a local test exporter. In real pipelines, beyond span names, verify service name, timestamps, controlled attributes, and observed linkage. Because export is often asynchronous, poll with a timeout rather than using fixed `Thread.sleep`.

### 14.3. When to Use Micrometer Observation Test Utilities?

The `micrometer-observation-test` dependency provides convenient unit/integration assertions for Observations. You can use the test utilities for your Micrometer version, or register a custom handler on `ObservationRegistry` to collect started/stopped Observations.

However, those assertions do not replace **exporter integration**: API tests only reflect what occurred in-process. A test checking "an Observation named `shop.order.submit` ran" and a test checking "a `shop.order.submit` span reached Tempo" should remain two distinct verifications.

## 15. Testing with the Event Publication Registry: Completion and Retries

If the application uses Spring Modulith's persistent event publication registry, publications targeting transactional listeners are recorded and marked completed after the listener succeeds.

Write at least three business tests:

### 15.1. Success

1. Call the endpoint with a valid request.
2. Wait for the shipment record to be created and committed.
3. Verify the publication is marked completed per the **API/semantics of your implementation**.
4. Correlate `eventId` and target listener if registry data is queryable in tests.

### 15.2. Listener Failure

1. Make the shipping service throw a controlled exception.
2. Verify no shipment was committed.
3. Verify failure logs/metrics were recorded.
4. Verify the publication is **not completed**; depending on version, it may sit in an outstanding/failed/abandoned state.
5. Never catch and swallow the exception if you expect the registry to detect failure.

### 15.3. Retry / Idempotency

1. Restore the service and trigger resubmission using your version's API.
2. Wait for the shipping postcondition to appear.
3. Verify `shipment count = 1` even when the same event was processed multiple times.
4. Check the corresponding completion state and reasonable attempt count.

Never write assertions against registry table/column names copied from another version. Schema/transaction semantics and recovery mechanisms can change across release trains; consult the documentation for your exact version.

**Correctness warning:** a persistent registry helps recover publications, yet does not by itself guarantee *exactly-once* execution. A crash can happen between committing business work and marking completion; therefore, idempotency and unique constraints in the target module remain mandatory.

## 16. Staging Smoke Tests with a Real Telemetry Backend

Local tests cannot prove staging networks, certificates, Collector pipelines, and trace backends work together. Add a smoke test after deploying **the exact artifact/image digest** to staging.

~~~mermaid
flowchart TD
    A[Deploy artifact to staging] --> B[Health/readiness checks]
    B --> C[POST test order]
    C --> D[Read committed order and shipment]
    D --> E[Correlate eventId, publication status]
    E --> F[Query Actuator/Prometheus]
    F --> G[Query tracing backend by service/time/eventId]
    G --> H{All evidence satisfied?}
    H -- Yes --> I[Pass release gate]
    H -- No --> J[Fail and archive diagnostics]
~~~

### Sample Test Call

~~~bash
curl -i -X POST "https://shop.staging.example.test/api/orders" \
    -H "Content-Type: application/json" \
    -H "X-Test-Run: modulith-smoke-001" \
    --data '{"clientReference":"STG-SMOKE-001"}'
~~~

Capture `orderId` and `eventId` from the response to correlate results; avoid reusing a `clientReference` that could conflict across runs. Never assume `X-Test-Run` is persisted automatically by the app: it only matters if a controller/filter/client explicitly handles it.

After calling:

- Verify the staging API and database actually persisted the order.
- Poll for the shipment or final business state with a timeout.
- Check publication completion/outstanding state if the registry is enabled.
- Query the metrics endpoint and check meters/tags per module.
- Search traces/spans in the staging backend by service and time range. If the listener ran in a separate trace, correlate via `eventId`/logs.
- Check Actuator security and internal access paths.
- Record build version, run timestamp, environment, and test ID for troubleshooting.

100% sampling may be used for a controlled smoke run; never leave it as the default for production traffic. On busy staging environments, filter clearly by service and test run so you do not inspect traces from another run.

## 17. Complete Test Matrix

| Group | Test case | Expected |
| --- | --- | --- |
| HTTP | Valid request | HTTP 202, response contains `orderId`/`eventId` |
| HTTP | Invalid JSON/missing field | HTTP 400, service not invoked |
| HTTP/Security | Unauthorized access | 401/403 per policy |
| Module | `ApplicationModules.verify()` | Zero boundary violations |
| Docs | `Documenter.writeDocumentation()` | Graph generated from current commit |
| Publication | `PublishedEvents` | `OrderPlaced` present with matching IDs |
| Transaction | Publisher rollback | No post-commit side effect |
| Async listener | Valid processing | Shipment committed, exact count |
| Failure | Listener throws | Exception recorded; publication not completed |
| Recovery | Retry old event | No duplicate shipment |
| Metric unit | 20 distinct event IDs | Count = 20, series count does not grow per ID |
| Metric unit | Low-cardinality tags | Bounded module/operation/outcome tags |
| Metric integration | Actuator metrics | Endpoint/meter accurate and secured |
| Tracing unit | Observation start/stop | Valid metadata, no secret leaks |
| Tracing integration | In-memory exporter | Expected spans produced when tracing enabled |
| Context | Async executor | Propagated at submit time, correlated via `eventId` |
| Staging | OTLP Collector + backend | Spans actually reach trace backend |
| Staging | Prometheus scrape | Metrics and labels appear in backend |
| Staging | Database/migrations | Durable state and registry active |

Several tests cannot run standalone until the domain is implemented; this table serves as a **verification blueprint** for a real project. Never turn every row into a mocked unit test, as that defeats integration verification.

## 18. Common Mistakes When Testing Endpoints and Telemetry

### 18.1. HTTP 202 Treated by the Test as Complete Business Success

Wrong because an async listener can fail after the response is sent. Separate HTTP contract assertions from committed postcondition assertions; use Awaitility or equivalent polling.

### 18.2. `PublishedEvents` Shows the Event, So the Listener Is Assumed Successful

Wrong because `PublishedEvents` focuses on publication. Query shipping data and the registry to prove completion.

### 18.3. Test Method Has `@Transactional` Yet Expects `AFTER_COMMIT` Listeners to Run

The test transaction typically rolls back and never triggers post-commit listeners. Keep transactions in the service and let it actually commit before awaiting the listener, or use `TransactionTemplate`/explicit commit management in tests.

### 18.4. Creating an Empty `ObservationRegistry` and Expecting Metrics

Observations do not automatically produce Timers without a `MeterObservationHandler`. In unit tests, register `DefaultMeterObservationHandler`; in Boot integration tests, verify observability auto-configuration.

### 18.5. Using `eventId` or `orderId` as Metric Tags

Every new ID creates a new meter/time series. Check meter counts across multiple distinct IDs and assert high-cardinality fields are **absent** from meter IDs.

### 18.6. Testing Tracing Only via MDC `traceId`

MDC is only local context data and may be blank when sampling or propagation is absent. To prove the exporter works, read spans from a test exporter/collector or real backend.

### 18.7. Asserting Exact Timings, Trace IDs, or Async Ordering

Timings and thread scheduling depend on environment load; trace IDs change every run. Assert ranges, structure, tag sets, and business postconditions; never hard-code span IDs or require an async listener to run before the HTTP response.

### 18.8. Testing `/actuator/metrics` When the Endpoint Is Not Enabled

404/401 does not mean a meter is broken. Distinguish unexposed endpoints, missing registries, missing auth, and zero traffic. Check test config and runtime classpath.

### 18.9. Running Smoke Tests Against the Production Backend

Staging smoke tests must use staging infrastructure and synthetic data with separate secrets and networks. Never write test data or disable TLS verification in production to "test quickly".

### 18.10. Comparing Module Graphs from Old Code Against New Runtimes

Graphs reflect source structure at one commit; telemetry reflects the running artifact. In CI, tie docs, binary/image digests, and test reports to the exact same revision.

## 19. Testing Workflow in CI/CD

A practical pipeline:

1. **Compile + unit tests:** domain rules, controller slices, Observation/meter tests.
2. **Architecture tests:** `ApplicationModules.verify()` and documentation generation.
3. **Integration tests:** Testcontainers PostgreSQL, transactions, published events, async listeners, failure/retries.
4. **Telemetry integration:** in-memory/test collector exporter, Actuator endpoints, and security.
5. **Build immutable artifact:** tag with source commit and image digest.
6. **Deploy to staging:** inject staging profiles and secrets.
7. **Smoke tests:** HTTP, side effects, registry, metrics, and traces on real backends.
8. **Release decision:** pass/fail based on defined evidence gates.

Archive test reports with artifact version, test run ID, timestamp, `orderId`/`eventId`, and shareable trace URLs. If the final step fails, save diagnostics rather than assuming the backend works just because unit tests passed.

## 20. Hands-on Exercises and Acceptance Criteria

**Exercise A — HTTP testing.** Create `OrdersControllerWebTest` covering valid/invalid JSON, 202/400 status codes, and application security. Explain why mocking the service does not prove the event listener completed.

**Exercise B — Module boundary testing.** Run `ApplicationModules.verify()` and generate the module graph. Intentionally make `shipping` depend on an `orders.internal` class, confirm the architecture test catches the violation, then fix it using the exposed API/event.

**Exercise C — Asynchronous testing.** Using Testcontainers, publish an event and await the shipment record. Add rollback, exception, and retry cases and verify idempotency.

**Exercise D — Metrics testing.** Create `OrderTelemetryMetricsTest` with 100 distinct event IDs; assert a single stable low-cardinality tag set and confirm `event.id` is absent from meter IDs. Add a listener failure metric with bounded outcomes.

**Exercise E — Tracing testing.** Enable tracing in integration tests using a test exporter or staging Collector to prove spans appear. Inspect the listener on a separate thread and explain why `traceId` can change; use `eventId` to link runs.

**Exercise F — Actuator and staging testing.** Call health/metrics/module endpoints under granted permissions, send requests against a real staging backend, and query exported traces/metrics in your monitoring UI.

### End-of-Lesson Acceptance Checklist

- [ ] Endpoint tests thoroughly verify HTTP statuses, request/response contracts, and invalid inputs.
- [ ] Module verification and documentation run from the exact target commit.
- [ ] `PublishedEvents` test covers events published by `orders`.
- [ ] Integration test awaits committed `shipping` postconditions without fixed sleeps.
- [ ] Rollback, failure, and retry/idempotency cases are tested.
- [ ] Custom metrics use bounded module/operation/event-type tags, never `orderId`/`eventId`/`traceId`.
- [ ] Metric tests configure proper handlers/registries and assert exact names/tags/counts.
- [ ] Actuator/metrics endpoints are tested alongside security configuration.
- [ ] Tracing integration or smoke tests confirm spans reach the exporter/backend.
- [ ] Limits of async context propagation and `eventId` correlation are clearly explained.
- [ ] CI archives version, test run, `eventId`, and trace/metric evidence for investigations.

**Expected outcome:** the test suite does not stop at an HTTP 202 response, but verifies Spring Modulith architectural boundaries, publications, listeners, and durable postconditions; simultaneously, it proves telemetry carries stable metric tags, informative traces, and reaches the right destinations to support Spring Boot operations.

# Distinguishing Component Integration from Cross-System Integration

> **Chapter:** Scope and Objectives  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Context:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so the test suite remains stable in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the **boundary of the system under test** (SUT) to distinguish component integration testing from cross-system integration testing.
2. Choose environment setup, real vs. simulated dependencies, and observation points appropriate for each scope.
3. Write test scenarios backed by evidence of data and interaction, rather than merely confirming a function returns the expected value.
4. Explain why transactions, asynchronous messaging, and data isolation affect test reliability in CI.

## 1. Where Do the Two Integration Scopes Differ?

**Component integration testing** verifies how components inside a single system collaborate across their boundaries. Example: an HTTP controller calls an application service, the service checks business rules, and the repository writes to PostgreSQL. The goal is to find defects in how components are wired together: data mapping, dependency injection configuration, queries, transactions, or error handling.

**Cross-system integration testing** (*system integration testing*) verifies how **two or more systems with separate operational boundaries or communication contracts** exchange and process data. Example: the Order system publishes `order.created` over Kafka; the Inventory system consumes the event and creates a stock reservation record. The goal is to catch defects at inter-system contracts and interactions: message formats, authentication, version compatibility, delivery, retries, duplicates, eventual consistency, and behavior when one side is unavailable.

The deciding factor is **the test boundary and which components/systems actually participate**, not tool names. Using Testcontainers to run real PostgreSQL does not automatically make a test a cross-system test. Likewise, making a REST call is not inherently cross-system testing: a REST controller and service may still belong to the same application.

```mermaid
flowchart LR
    subgraph A[Order System]
        C[Order API] --> S[Order Service]
        S --> R[Order Repository]
        R --> D[(Order DB)]
        S --> P[Event Publisher]
    end
    P --> K[(Kafka)]
    K --> I[Inventory Consumer]
    subgraph B[Inventory System]
        I --> V[Inventory Service]
        V --> ID[(Inventory DB)]
    end
```

In the diagram, the flow `Order API → Order Service → Order Repository → Order DB` is a classic example of **component integration** within the Order System. The flow `Order Service → Kafka → Inventory Consumer → Inventory DB` becomes **cross-system integration** when the test runs both the real Order System and real Inventory System in the test environment, triggers a transaction, and verifies the outcome on the Inventory side.

### Comparison table

| Criterion | Component integration | Cross-system integration |
|---|---|---|
| **Subject** | Two or more layers, modules, adapters, or components within one SUT | Two or more SUTs with separate operational responsibilities/contracts |
| **Boundary** | Controller–service, service–repository, service–broker adapter, etc. | System A API–System B API, producer A–consumer B, app–real payment gateway in sandbox, etc. |
| **Dependencies needing real execution** | Internal components and infrastructure required to prove behavior, such as DB or broker | Participating systems along with real infrastructure and transport per chosen scope |
| **Verification point** | HTTP status, DB data, published event, transaction rules | Responses/data at the **receiving system**, cross-system business state, retry and transport-error handling |
| **Common bugs** | Wrong JPA mapping, bean config, missing rollback, faulty SQL | Schema or version mismatch, 401/403, timeout, duplicate events, state drift between sides |
| **Execution cost** | Usually lower; easy to run frequently on pull requests | Usually higher due to multiple processes, dependencies, and data setup steps |
| **Stability** | Easier to control when data and infrastructure are isolated | Requires controlling network, convergence time, and multi-system state |

> **Terminology note:** "Component test" in some test-pyramid conventions may mean testing a single service with outbound ports stubbed. This lesson uses **"component integration testing"** to mean testing interactions **among real components within a single system**. Always document the boundary and which dependencies are running for real to avoid debates based solely on labels.

## 2. Classifying via a Concrete Business Flow

Suppose an e-commerce platform has two independent systems:

- **Order System** receives order-creation requests, stores `orders`, and emits `order.created`.
- **Inventory System** consumes the event, checks stock, and writes `reservations`.

The following scenarios represent different levels of integration:

| Scenario | What actually runs? | Classification and reason |
|---|---|---|
| Call `OrderService` with a fake repository, verify `save()` is called | One class and a mock | **Unit test**; does not prove interaction with real repository/DB. |
| Send `POST /api/orders` through Spring MVC; service and JPA write to real PostgreSQL | Order System components + real DB | **Component integration**; tests the processing chain inside the Order System. |
| Order System publishes an event to real Kafka, without starting Inventory System | Order System + real broker | **Producer-side component/infrastructure integration**; confirms publishing, but receiver is unverified. |
| Order System calls a WireMock simulating the Inventory API | Order System + HTTP simulator | **Caller-side adapter/contract test**; useful, yet does not prove the real Inventory System interacts properly. |
| Run Order System, Kafka, and Inventory System; create an order and observe a `reservation` in Inventory DB | Two real systems + broker + DBs | **Cross-system integration**; verifies behavior across system boundaries. |
| User browses UI, pays, ships, and receives email across multiple systems | Full user journey | **End-to-end test**; may encompass cross-system integration, but with a broader scope. |

One test can exercise **multiple interaction types**. Naming should follow the **primary objective and boundary**: a test checking that the Order System emits the right message differs from a test confirming the Inventory System processes that message successfully.

## 3. Designing Objectives, Inputs, and Assertions

### 3.1. For component integration

Before writing the test, define: the entry point (controller or application service), which components must run for real, which dependencies can be substituted, and the business outcome to observe. Examples of valuable checks:

- Send a valid request → receive `201 Created` **and** a matching `orders` record exists in PostgreSQL.
- Send a duplicate `externalRef` → receive `409 Conflict`, no second record created.
- A write step fails → verify the transaction leaves no partial data behind.
- Publisher connects to a real broker → message has the right key, headers, and payload; if the other system's consumer is not running, conclusions apply only to the producer side.

Checking only status `201` without observing the DB can miss storage failures. Conversely, asking only whether the repository called `save()` proves interaction with a mock, not ORM mapping or the real database.

### 3.2. For cross-system integration

Contracts and outcomes must be defined at **both sides of the boundary**:

1. **Source:** System A creates an order, records a unique reference code, and sends a request or event.
2. **Communication channel:** HTTP, Kafka, or the active protocol; verify required schema, version, keys, headers, auth, and routing.
3. **Target:** System B receives it, applies business logic, and records an observable outcome.
4. **Abnormal cases:** timeouts, transient errors, retries, duplicate events, incompatible messages, System B starting late.
5. **Completion criteria:** e.g., "within 15 seconds of order creation, Inventory System holds exactly one reservation with that order reference in status `RESERVED`."

Placing assertions on the state received by System B catches bugs that checking "Kafka received the message" cannot: the consumer deserializes the wrong schema, gets unauthorized errors, processes without committing, or turns a duplicate event into two reservations.

## 4. JUnit Example: Component Integration with Spring and Real PostgreSQL

Assume the Order System is a Spring Boot application with `POST /api/orders` accepting JSON `externalRef`, `sku`, `quantity`, returning `201` upon creation; Flyway/Liquibase or the application's schema initializer creates table `orders` with column `external_ref`. The test fixture must prepare valid SKU `SKU-001`. The snippet below is a **template whose endpoint names, schema, and fixtures must be tailored to your project**, not standalone runnable code without the Order System application.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderComponentIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private final String ref = "it-" + UUID.randomUUID();

    @Test
    void createOrderPersistsThroughHttpServiceAndJpa() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"externalRef":"%s","sku":"SKU-001","quantity":2}
                    """.formatted(ref)))
            .andExpect(status().isCreated());

        Integer rows = jdbc.queryForObject(
                "select count(*) from orders where external_ref = ?",
                Integer.class, ref);
        assertEquals(1, rows);
    }

    @AfterEach
    void cleanOrder() {
        jdbc.update("delete from orders where external_ref = ?", ref);
    }
}
```

This is **component integration** because `MockMvc` passes through Spring MVC, the service, and the data-access layer inside **one application**; PostgreSQL started by Testcontainers is real infrastructure. `MockMvc` simulates requests at the servlet layer without opening a server HTTP port; the test does **not** verify network connectivity or communication with the Inventory System.

Fixture `SKU-001` must be created deterministically, for example via a test data script. In applications with multiple related tables, cleanup must delete in dependency order or use an isolated database/schema per test. UUIDs reduce key collisions during parallel runs, but by themselves do not replace data cleanup or state isolation.

Do not assume putting `@Transactional` on every test solves cleanup. Transaction rollback managed by Spring TestContext applies to synchronous processing on the test's transaction thread, but **does not cover** work on other processes, HTTP requests to a separate server, or messages committed by another consumer. Always verify the application's actual transaction boundaries.

## 5. JUnit Example: Order System ↔ Inventory System Integration Test

The test environment runs **both applications**, Kafka, the Order database, and the Inventory database. The test creates an order via the Order System API and then queries the Inventory System API. Environment variables `ORDER_SERVICE_URL` and `INVENTORY_SERVICE_URL` point to internal endpoints in the test environment. Example contract: `POST /api/orders` accepts `externalRef`; Inventory exposes `GET /api/reservations?orderRef=...` returning JSON with `orderRef` and `status`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderInventorySystemIntegrationTest {
    private final HttpClient http = HttpClient.newHttpClient();
    private final ObjectMapper json = new ObjectMapper();
    private final String orderUrl = System.getenv("ORDER_SERVICE_URL");
    private final String inventoryUrl = System.getenv("INVENTORY_SERVICE_URL");

    @Test
    void newOrderEventuallyCreatesOneInventoryReservation() throws Exception {
        String ref = "it-" + UUID.randomUUID();
        HttpRequest createOrder = HttpRequest.newBuilder()
                .uri(URI.create(orderUrl + "/api/orders"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"externalRef\":\"" + ref
                        + "\",\"sku\":\"SKU-001\",\"quantity\":2}"))
                .build();

        HttpResponse<String> created =
                http.send(createOrder, HttpResponse.BodyHandlers.ofString());
        assertEquals(201, created.statusCode());

        await().atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(250))
                .untilAsserted(() -> {
                    HttpRequest getReservation = HttpRequest.newBuilder()
                            .uri(URI.create(inventoryUrl
                                    + "/api/reservations?orderRef=" + ref))
                            .GET().build();
                    HttpResponse<String> response = http.send(
                            getReservation, HttpResponse.BodyHandlers.ofString());

                    assertEquals(200, response.statusCode());
                    JsonNode reservation = json.readTree(response.body());
                    assertEquals(ref, reservation.path("orderRef").asText());
                    assertEquals("RESERVED", reservation.path("status").asText());
                });
    }
}
```

The key difference is that the final assertion is performed **against the Inventory System API**, proving Order → Kafka → Inventory worked through to the target business state. The test uses `Awaitility` because the consumer processes asynchronously; `Thread.sleep(5000)` does not prove convergence and usually makes CI slow and flaky. The 15-second limit is an example: tune it to SLOs and environment characteristics rather than inflating it arbitrarily to hide bugs.

The example verifies a reservation exists in `RESERVED` status; to verify **"exactly one,"** the real API/contract must allow counting or listing reservations by `orderRef` and asserting count equals one. Add tests re-sending the same event to verify idempotency. For environments with authentication, service discovery, or different endpoints, set up the proper configuration and adjust requests; the endpoints above are solely an assumed contract for the lesson.

## 6. Technical Factors Determining Reliability

### 6.1. Real dependencies, simulations, and contracts

Organize tests by the question to answer. If you need to verify JPA mappings or SQL, run the corresponding real database (commonly via Testcontainers). If you need to test serializing/publishing events over Kafka, use a real broker in tests. If you need to test **real integration with the Inventory System**, you must have an environment running an appropriate version of the Inventory System; WireMock simulating expected answers only proves the Order System behaves properly against the **simulated contract**.

Mocks/stubs remain valuable for inducing rare error conditions or avoiding calls to costly services. Note explicitly in test names and documentation that the test checks only the caller-side adapter or contract, then complement it with cross-system tests against the real provider at the right tier. Never use a configured mock to conclude the real provider is compatible.

### 6.2. Transactions, outbox, and where data lives

Within one system, bugs often lie at transaction scope: the service saves two records, and if the second fails, does the first roll back? Across two systems, **do not assume a single ACID transaction** spans HTTP/Kafka and two databases. Processing may need outbox, idempotency, retries, dead-letter topics, or sagas/compensation depending on the architecture.

For example, test a case where order creation succeeds while Inventory is temporarily down; when Inventory recovers, the event must be processed and the reservation appear without creating duplicate records. Choose verifications based on system guarantees (at-least-once, idempotent consumer, etc.), and do not infer "exactly once" merely because the broker has a delivery option configured.

### 6.3. Fixtures and data isolation

Good fixtures clearly define initial conditions and can run repeatedly: stocked products, unique reference codes, initial order and reservation states. In component integration tests, you can reset DBs/containers or use transactional cleanup. In cross-system tests, you must clean **both sides** or create dedicated tenants/namespaces/test-ids and ensure eventual processing from a prior run does not affect the next.

Do not let CI tests depend on execution order, mutate a shared fixed row concurrently, or rely on pre-existing data in a shared staging environment. When running in parallel, scope namespaces, topics/groups, schemas, or resources per run if the architecture permits. Handle failure paths too so pending messages and dangling reservations are not left behind.

### 6.4. Observing asynchronous failures

Cross-system tests often fail around convergence timing. Optimize for evidence: bounded-timeout polling, clear assertion messages, correlation IDs in logs, producer/consumer statuses, trace info, offsets, or event keys. Never wait a fixed interval and hope data is ready. Distinguish timeouts caused by slow system processing from network misconfiguration, schema errors, or crashed consumers.

## 7. Choosing Scope by Testing Objective

| What needs to be proven? | Starting scope | Minimum evidence |
|---|---|---|
| Request flows through controller/service and persists properly in PostgreSQL | Component integration | HTTP status + real DB record |
| Service error causes transaction to roll back cleanly | Component integration | DB state before/after failed operation |
| Application emits event matching schema on Kafka | Producer-side component integration | Real event with correct key, headers, schema, payload |
| Inventory consumer receives and processes event from Order | Cross-system integration | Data or business state inside Inventory |
| Order calls Inventory with compatible auth and schema | Cross-system integration | Request to real provider + provider-side outcome/effect |
| A user-UI workflow completes across multiple systems | End-to-end | End state of the user journey |

In CI, you can run many component integration tests on every pull request because their scope is tight and easy to isolate; reserve a critical **cross-system smoke suite** for integration/deploy pipelines and full failure/retry suites for deeper runs. This is a cost-and-risk allocation rather than a rigid rule: critical cross-system flows may still need frequent runs if the environment is stable enough.

## 8. Self-Practice Exercise

Consider a **refund** feature: `Payment API` writes a request to PostgreSQL and publishes `refund.requested` to Kafka; `Billing System` processes it and updates the refund status. Classify the test type for each verification:

1. `PaymentService` writes status `PENDING` properly to the real database.
2. Event `refund.requested` is published to the real topic, while Billing System is not running.
3. Billing System receives the event, processes it, and returns status `REFUNDED` when queried by reference code.
4. Billing System receives the same event twice yet produces only one refund transaction.

**Suggested answer:** (1) component integration; (2) producer-side and messaging-infrastructure component integration; (3) and (4) cross-system integration **if** both real Payment System and real Billing System participate. If (4) injects the event directly into a standalone Billing System to test its consumer with its DB, that is integration of components **within Billing System** at the constructed boundary and does not prove the Payment → Billing flow.

## 9. Pre-CI Checklist

- [ ] SUT, component/system boundaries, and real running dependencies are clearly documented.
- [ ] Assertions observe the effect to be proven, not stopping at mock invocations or intermediate responses.
- [ ] Requests, events, schemas, auth, and cross-system identifiers are defined by concrete contracts.
- [ ] Fixtures are independent and data is reproducible; cleanup or isolation works even on test failure.
- [ ] Tests do not rely on test-managed rollback to clean data in other processes/systems.
- [ ] For asynchronous processing, polling uses timeouts and clear diagnostic info.
- [ ] Failure and replay/idempotency test paths exist at critical boundaries.
- [ ] Tests run repeatably and in parallel in CI without requiring order or pre-seeded data.

**Key takeaway:** To distinguish the two test types, ask: *"Am I proving that components inside **one system** collaborate properly, or proving that **multiple real systems** collaborate across a contract and operational boundary?"* The answer determines the environment to build, the observations to make, and the confidence of your conclusions.

# Distinguishing Container Tests from Mock Tests

## 1. Two Different Kinds of Evidence, Not Two Ways to Write the Same Test

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, the goal is not merely turning JUnit green. We need to verify **architectural boundaries** with `ApplicationModules` and module dependency rules, **module behavior** with `@ApplicationModuleTest`, and integration contracts across events, databases, and message brokers before admitting changes into the CI quality gate.

The topic **"Distinguishing Container Tests from Mock Tests"** answers the question:

> When a test uses Mockito versus when a test uses PostgreSQL/Kafka/RabbitMQ Testcontainers, **what does each test actually prove, and what does it fail to prove?**

**A mock test** replaces a collaborator with a test-controlled object: the test dictates return values, throws errors, and records invocations. It excels at verifying **the decisions of the component under test** given predetermined collaborator behavior.

**A container test** runs a real dependency inside a container (such as PostgreSQL) to exercise the JDBC protocol, SQL, constraints, or transactions. Testcontainers primarily provides **real infrastructure with a test lifecycle**; it neither generates right assertions automatically nor guarantees the full external production ecosystem is modeled.

| Question | Mock Test | Container Test |
| --- | --- | --- |
| When the carrier returns `STANDARD`, does the service build the right shipment? | **Ideal fit** | Can verify, yet a container is usually unnecessary |
| Did the service call the repository once with the right arguments? | **Directly** via `verify(...)` | Observing DB effects is usually more valuable than counting calls |
| Does `INSERT ... ON CONFLICT` execute on PostgreSQL? | **No** | **Yes**, if using real PostgreSQL |
| Are primary keys and `CHECK` constraints enforced? | Only simulates errors if manually stubbed | **Yes**, by writing to the DB and asserting exceptions |
| Does a transaction roll back data after a SQL exception? | Does not prove a real transaction manager/DB | **Yes**, when operating through Spring transactions and a real DB |
| Does a message actually reach the Kafka topic/consumer? | Mocking the producer **does not prove this** | Yes, when a broker container and real consumer probe are used |
| Does an HTTP request traverse real TCP/TLS? | Mock clients or `MockMvc` do not necessarily prove this | Only when the test hits an actual HTTP endpoint over the network |
| Did a module illegally import another module's internal package? | Not a mock's job | Containers also **do not** replace `ApplicationModules.verify()` |

**Common mistake:** writing an `@ApplicationModuleTest` with `@MockitoBean ShipmentStore` and calling it a "PostgreSQL integration test." Without a real `DataSource` and real SQL executed, that test only verifies logic/invocations at a mocked boundary.

Conversely, **using Testcontainers does not mean every collaborator must be real**. A test can combine **real PostgreSQL + a mocked carrier API** to verify the module's SQL cleanly without hitting external shipping partners.

## 2. Pick Tools by the Risk You Need to Catch, Not by "Sophistication"

A test is only trustworthy when its **oracle** (the pass/fail condition) matches the **contract being proven**.

```mermaid
flowchart TD
    A["Contract to prove?"] --> B{"Rules/branches of a single class?"}
    B -->|"Yes"| C["JUnit + Mockito: verify return values, arguments, exceptions"]
    B -->|"No"| D{"Real DB SQL/constraints/commits?"}
    D -->|"Yes"| E["@ApplicationModuleTest + PostgreSQL Testcontainer"]
    D -->|"No"| F{"Broker routing/serialization/consumers?"}
    F -->|"Yes"| G["Kafka/RabbitMQ container + observable consumer"]
    F -->|"No"| H["Module boundaries / allowed dependencies?"]
    H -->|"Yes"| I["ApplicationModules.verify(): no Docker"]
    H -->|"No"| J["Redefine the contract and dependency under test"]
    E --> K["Can mock external gateways to keep scope tight"]
    G --> K
```

### Overrated Tests

| Test Written | What It Proves | What It **Does Not** Prove |
| --- | --- | --- |
| `verify(repo).save(shipment)` | The service called the mock with expected args | Table exists; INSERT succeeded; DB committed |
| `when(carrier.choose(...)).thenReturn("STANDARD")` | The service reacts properly to the programmed value | Production carrier provider returns that value |
| `@MockitoBean KafkaTemplate` and `verify(send(...))` | The adapter called the producer method | Kafka stored the record, or topic/serializer/consumer work |
| `@ApplicationModuleTest` + PostgreSQL `SELECT 1` | The datasource can query PostgreSQL | Listener processed events; business schema is right |
| `Scenario.andWaitForEventOfType(...)` | Expected Spring event was published | Event reached an external broker or DB committed |
| `Scenario.andWaitForStateChange(...)` reading `READY` row | The module brought the DB to an observable state | Every external system finished every side effect |

**Criterion for stepping up from mocks to containers:** whenever a defect could live in *protocol, dialect, transaction, schema, routing, or serialization* that mocks skip, you need a real infrastructure check at that exact boundary. You do not have to replace every mock with real services in one test.

### Levels of Isolation

- **Unit/mock:** instantiate the class directly; Mockito mocks ports; no Spring context or Docker started.
- **Module test with mocks:** use `@ApplicationModuleTest` to verify bean wiring/behavior inside the module, mocking out-of-boundary collaborators.
- **Module test with containers:** keep the real module and real infrastructure for the target risk (PostgreSQL/Kafka...), mocking *other* integrations to keep scope well defined.
- **Cross-system/e2e:** include more systems in real flows; cost and nondeterminism rise, though some end-to-end contracts need them.

**Mocks do not mean low-quality testing; containers do not automatically make tests better.** They measure different things.

## 3. One Business Model Used Across Both Test Types

Suppose the `shipping` module receives a command to prepare shipping for a paid order. The system:

1. Asks `CarrierQuoteGateway` to select a carrier code.
2. Builds `Shipment(orderId, carrierCode, READY)`.
3. Persists it via `ShipmentStore`.
4. In production, `ShipmentStore` has a JDBC/PostgreSQL implementation.

We will **not alter the business service** between the two test suites: only how collaborators are supplied and how outcomes are observed.

### 3.1. Domain and Ports

Example in package `com.acme.shipping`:

```java
package com.acme.shipping;

import java.util.UUID;

public record Shipment(
        UUID orderId,
        String carrierCode,
        String status) {}
```

`src/main/java/com/acme/shipping/ShipmentStore.java`:

```java
package com.acme.shipping;

import java.util.Optional;
import java.util.UUID;

public interface ShipmentStore {

    void save(Shipment shipment);

    Optional<Shipment> find(UUID orderId);

    void delete(UUID orderId);
}
```

`src/main/java/com/acme/shipping/CarrierQuoteGateway.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public interface CarrierQuoteGateway {
    String selectCarrier(UUID orderId);
}
```

`CarrierQuoteGateway` is a **port** required by the `shipping` module; the implementation calling the external carrier belongs to a production adapter/integration supplied by the application. In unit/module tests, we can mock this port to avoid unrelated network calls for the contract under test.

### 3.2. Transactional Service When Run Through Spring

`src/main/java/com/acme/shipping/ShippingService.java`:

```java
package com.acme.shipping;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ShippingService {

    private final ShipmentStore store;
    private final CarrierQuoteGateway carrierGateway;

    public ShippingService(
            ShipmentStore store,
            CarrierQuoteGateway carrierGateway) {
        this.store = store;
        this.carrierGateway = carrierGateway;
    }

    @Transactional
    public Shipment prepare(UUID orderId) {
        if (orderId == null) {
            throw new IllegalArgumentException("orderId is required");
        }

        String carrier = carrierGateway.selectCarrier(orderId);

        if (carrier == null || carrier.isBlank()) {
            throw new IllegalStateException("Carrier is unavailable");
        }

        Shipment shipment =
                new Shipment(orderId, carrier, "READY");

        store.save(shipment);
        return shipment;
    }
}
```

**What mocks should prove:** picking the right carrier, building the right `Shipment`, never calling `save` when input or carrier is invalid, propagating appropriate exceptions.

**What containers should prove:** Spring actually opens a transaction, the JDBC implementation runs on PostgreSQL, tables/constraints hold, and data commits and reads back.

When you instantiate `new ShippingService(mockStore, mockCarrier)` directly in a unit test, `@Transactional` **does not activate a Spring AOP proxy**. Hence a unit test must never claim to verify real commits/rollbacks.

## 4. Mock Tests: Fast and Exact Branch Control

JUnit 5 + Mockito run **without Docker and without a Spring context**. Use `MockitoExtension` to create mocks and inject collaborators.

`src/test/java/com/acme/shipping/ShippingServiceUnitTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingServiceUnitTests {

    @Mock ShipmentStore store;
    @Mock CarrierQuoteGateway carrierGateway;

    @InjectMocks ShippingService service;

    @Test
    void createsReadyShipmentUsingChosenCarrier() {
        UUID id = UUID.randomUUID();
        given(carrierGateway.selectCarrier(id))
                .willReturn("STANDARD");

        Shipment result = service.prepare(id);

        assertThat(result.orderId()).isEqualTo(id);
        assertThat(result.carrierCode()).isEqualTo("STANDARD");
        assertThat(result.status()).isEqualTo("READY");

        ArgumentCaptor<Shipment> saved =
                ArgumentCaptor.forClass(Shipment.class);

        verify(store).save(saved.capture());
        assertThat(saved.getValue()).isEqualTo(result);
        verify(carrierGateway).selectCarrier(id);
    }

    @Test
    void rejectsUnavailableCarrierWithoutWriting() {
        UUID id = UUID.randomUUID();
        given(carrierGateway.selectCarrier(id))
                .willReturn("");

        assertThatThrownBy(() -> service.prepare(id))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Carrier is unavailable");

        verify(carrierGateway).selectCarrier(id);
        verifyNoInteractions(store);
    }

    @Test
    void rejectsNullOrderBeforeCallingCollaborators() {
        assertThatThrownBy(() -> service.prepare(null))
                .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(carrierGateway, store);
    }
}
```

### What Exactly Does This Test Prove?

- The business service constructs the right `Shipment` with the gateway-supplied carrier.
- When the carrier is unavailable, the service never calls `store`.
- When `orderId == null`, no collaborator is called.
- If someone flips an `if` branch or saves despite an empty carrier, the unit test fails.

**It executes zero SQL.** By default Mockito opens no `DataSource`, checks no constraints, and commits no transactions. `verify(store).save(...)` confirms a **mock interaction**, not a **durable effect**.

### Avoiding Over-Specification

Do not call `verifyNoMoreInteractions(...)` on every collaborator when the contract only cares about return values and persisted data. Over-constraining internal calls makes tests brittle during behavior-preserving refactors. Use `ArgumentCaptor` when saved arguments are **part of the contract**, such as `orderId`, `status`, and carrier.

**Mock reliability depends on stubs matching real contracts.** If the production gateway occasionally returns `null`, unit tests should simulate that branch; if mocks always return happy values, tests fail to prove resilience against real carriers.

## 5. Container Tests: Real PostgreSQL, Never Mock the Store Under Test

Now keep `ShippingService` unchanged while plugging in the **real JDBC implementation** of `ShipmentStore` and a PostgreSQL Testcontainer.

### 5.1. Schema/Migration

Illustrative Flyway migration (use a version that does not collide with your project's existing migrations):

```sql
CREATE TABLE shipping_shipments (
    order_id UUID PRIMARY KEY,
    carrier_code VARCHAR(32) NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('READY', 'FAILED'))
);
```

If production uses Flyway/Liquibase, the test must run real migrations against the container's `DataSource`. `@ApplicationModuleTest` scopes Spring beans by module; it **does not automatically split migrations by Java package**.

### 5.2. JDBC Implementation

`src/main/java/com/acme/shipping/JdbcShipmentStore.java`:

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class JdbcShipmentStore implements ShipmentStore {

    private final JdbcTemplate jdbc;

    JdbcShipmentStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Shipment shipment) {
        jdbc.update("""
                INSERT INTO shipping_shipments
                        (order_id, carrier_code, status)
                VALUES (?, ?, ?)
                """,
                shipment.orderId(),
                shipment.carrierCode(),
                shipment.status());
    }

    @Override
    public Optional<Shipment> find(UUID orderId) {
        List<Shipment> values = jdbc.query("""
                SELECT order_id, carrier_code, status
                FROM shipping_shipments
                WHERE order_id = ?
                """,
                (rs, rowNum) -> new Shipment(
                        rs.getObject("order_id", UUID.class),
                        rs.getString("carrier_code"),
                        rs.getString("status")),
                orderId);

        return values.stream().findFirst();
    }

    @Override
    public void delete(UUID orderId) {
        jdbc.update(
                "DELETE FROM shipping_shipments WHERE order_id = ?",
                orderId);
    }
}
```

In unit tests, `ShipmentStore` is a mock. In module tests, `JdbcShipmentStore` is a real `@Repository` bean generating SQL for PostgreSQL; **do not register both under the same contract simultaneously without a specific reason**.

### 5.3. PostgreSQL Container as a Test Bean

Example using Spring Boot `@ServiceConnection` and **Testcontainers Java 2.x**:

`src/test/java/com/acme/shipping/ShippingPostgresTestConfig.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingPostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }
}
```

**Required infrastructure:** Spring Boot JDBC starter, PostgreSQL JDBC driver, `spring-boot-starter-test`, `spring-modulith-starter-test`, `spring-boot-testcontainers`, and `testcontainers-postgresql`, with compatible BOM/versions. If using Flyway/Liquibase, add the matching versioned migration dependency.

- `@Bean @ServiceConnection`: Spring Boot extracts connection details from the typed container; never hardcode `localhost:5432`.
- The container lives alongside the Spring `ApplicationContext` and can be reused on context cache hits.
- Do not attach `@Testcontainers` / `@Container` to this bean and never call `start()/stop()` manually.
- Reusing the container **does not reset data** between tests.

### 5.4. `@ApplicationModuleTest` Using Real Store, Mocking Only the Outer-Boundary Gateway

`src/test/java/com/acme/shipping/ShippingPostgresModuleTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;

import java.util.UUID;
import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
class ShippingPostgresModuleTests {

    // Outer boundary replaced with Mockito.
    @MockitoBean CarrierQuoteGateway carrierGateway;

    // Real beans of the module and infrastructure.
    @Autowired ShippingService shipping;
    @Autowired ShipmentStore store;
    @Autowired DataSource dataSource;
    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate transactions;

    @Test
    void commitsShipmentToRealPostgres() throws Exception {
        UUID id = UUID.randomUUID();
        given(carrierGateway.selectCarrier(id))
                .willReturn("STANDARD");

        try {
            Shipment result = shipping.prepare(id);

            assertThat(result)
                    .isEqualTo(new Shipment(id, "STANDARD", "READY"));
            assertThat(store.find(id)).contains(result);
            verify(carrierGateway).selectCarrier(id);

            try (var connection = dataSource.getConnection()) {
                assertThat(connection.getMetaData()
                        .getDatabaseProductName())
                        .isEqualTo("PostgreSQL");
            }

            Integer count = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM shipping_shipments
                    WHERE order_id = ?
                    """, Integer.class, id);

            assertThat(count).isEqualTo(1);
        } finally {
            // Avoid leaking committed data to the next test.
            transactions.executeWithoutResult(tx ->
                    store.delete(id));
        }

        assertThat(store.find(id)).isEmpty();
    }
}
```

**Which layers are real?**

| Component | In This Test | Consequence |
| --- | --- | --- |
| `ShippingService` | **Real Spring bean** | Runs bean wiring and `@Transactional` proxy |
| `JdbcShipmentStore` / `ShipmentStore` | **Real repository** | Executes `INSERT/SELECT/DELETE` |
| `DataSource` | **Real PostgreSQL connection** | Tests driver, SQL dialect, connections |
| `shipping_shipments` | **Real schema/constraints** | Verifies migrations against the real DB |
| `CarrierQuoteGateway` | **Mockito bean** | Makes no provider/carrier network calls |
| `@ApplicationModuleTest` | **Real module-scoped Spring context** | Bootstraps only beans within module scope |
| Docker/PostgreSQL process | **Real database engine in container** | Requires a Docker-compatible runtime |

**Key point:** Spring Modulith's `@ApplicationModuleTest` defaults to `STANDALONE` bootstrap mode—only the module containing the test class. `@MockitoBean` on the external gateway clarifies the boundary we choose not to integrate for real here. Do not widen to `ALL_DEPENDENCIES` or boot every module when the target is simply `shipping` + PostgreSQL.

### Note on `@MockitoBean`

Spring Framework 6.2+'s `@MockitoBean` lives at:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
```

By default, the annotation uses **replace or create**: when no matching bean exists in the context, it creates a new mock bean. Here that is intentional, because an external-system `CarrierQuoteGateway` implementation isn't bootstrapped inside a `STANDALONE` module.

If a test's goal is to **mandate replacing an existing real bean**, consider `@MockitoBean(enforceOverride = true)` so the test fails if that bean isn't found; **do not use** `enforceOverride = true` for a port with no bean in this isolated context.

Older Spring Boot / Spring Framework projects may use `@MockBean` instead of `@MockitoBean`; match your project's actual version and note that `@MockBean` was deprecated in Spring Boot 3.4.

## 6. Injecting Real Faults into Tests: Constraints and Rollbacks

You need checks where **a mock test can stay green while a container test turns red** if infrastructure breaks.

### 6.1. Unique Key: Does the Database Truly Reject Duplicates?

Add to the module test class injecting `JdbcTemplate jdbc`, `ShipmentStore store`, and `TransactionTemplate transactions`:

```java
@Test
void postgresEnforcesPrimaryKey() {
    UUID id = UUID.randomUUID();

    try {
        jdbc.update("""
                INSERT INTO shipping_shipments
                        (order_id, carrier_code, status)
                VALUES (?, ?, ?)
                """, id, "STANDARD", "READY");

        assertThatThrownBy(() -> jdbc.update("""
                INSERT INTO shipping_shipments
                        (order_id, carrier_code, status)
                VALUES (?, ?, ?)
                """, id, "EXPRESS", "READY"))
                .isInstanceOf(DuplicateKeyException.class);

        assertThat(store.find(id))
                .contains(new Shipment(id, "STANDARD", "READY"));
    } finally {
        transactions.executeWithoutResult(tx ->
                store.delete(id));
    }
}
```

Additional imports:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.dao.DuplicateKeyException;
```

**This check catches defects mocks miss**: if a migration accidentally omits the primary key, the second insert succeeds and the test fails. A Mockito mock of `ShipmentStore.save(...)` enforces no unique constraint unless you **explicitly program** the mock to throw—which only tests how the service reacts to an exception, **not** the schema itself.

### 6.2. Real Rollback: Insert Then Throw an Exception

To verify a Spring transaction rolls back against PostgreSQL, you can use `TransactionTemplate`:

```java
@Test
void databaseRollbackReallyRemovesUncommittedRow() {
    UUID id = UUID.randomUUID();

    assertThatThrownBy(() ->
            transactions.executeWithoutResult(tx -> {
                jdbc.update("""
                        INSERT INTO shipping_shipments
                                (order_id, carrier_code, status)
                        VALUES (?, ?, ?)
                        """, id, "STANDARD", "READY");

                throw new IllegalStateException("force rollback");
            }))
            .isInstanceOf(IllegalStateException.class);

    assertThat(store.find(id)).isEmpty();
}
```

**What is proven:** the Spring transaction manager and PostgreSQL roll back the row created by this transaction. **What is not yet proven:** that every path through `ShippingService` rolls back as intended; to verify that, trigger a failure **after a SQL write** through the actual service method/proxy or an appropriate test-specific component.

Never wrap the test method in an outer `@Transactional` without understanding propagation: default `TransactionTemplate` can **join the outer transaction**, shifting commit/rollback boundaries unexpectedly.

### Two Extra Checks Often Worth Adding

- **Schema constraints:** try inserting `status = 'UNKNOWN'`, assert the database rejects it via the `CHECK` constraint, then roll back/clean up properly.
- **Migration from an empty database:** use a fresh container/schema, run Flyway/Liquibase, and query `information_schema` or execute domain queries. Container reuse can let a test pass on tables left from an earlier run.

**Never stop at proving "container started."** A `SELECT 1` test verifies connectivity, not repository behavior, unique constraints, commits, or business migrations.

## 7. Mixing Mocks and Containers Makes a Sound Test—When Boundaries Are Explicit

Three combinations often cause confusion:

| Configuration | Appropriate Check | Honest Reporting |
| --- | --- | --- |
| `@Mock ShipmentStore` + `@Mock CarrierQuoteGateway`, no Spring | Business decisions inside service | **Unit test with mocks**, not DB integration |
| `@ApplicationModuleTest` + `@MockitoBean CarrierQuoteGateway` + **real `JdbcShipmentStore`/PostgreSQL** | Module wiring, real JDBC/transactions, simulated carrier response | **Module integration test with real DB + mocked external port** |
| `@ApplicationModuleTest` + `@MockitoBean ShipmentStore` + running `PostgreSQLContainer` **unused** | Mostly tests mock logic/calls; container is wasted overhead | Never claim SQL was verified |

### When a Hybrid Test Shines

The `shipping` module faces two kinds of risk:

1. **Carrier provider** is an external HTTP API outside the module, unnecessary to hit in DB tests.
2. **Shipment persistence** relies on PostgreSQL SQL and transactions, which must be real.

Solution: mock `CarrierQuoteGateway`, keep `JdbcShipmentStore` and PostgreSQL real. This eliminates external carrier flakiness while catching SQL/migration bugs.

### When Mock Tests Create False Confidence

Example:

```java
given(store.find(id))
        .willReturn(Optional.of(
                new Shipment(id, "STANDARD", "READY")));

assertThat(store.find(id)).isPresent();
```

This test merely echoes **the exact value just stubbed**, exercising no business logic and virtually zero production code.

Another test:

```java
verify(kafkaTemplate).send("shipping.requests", id, payload);
```

This can be fine for checking the adapter's **argument mapping**. Yet a missing Kafka topic, wrong value serializer, or broken production consumer can all go **completely undetected** by the Mockito verification.

**Self-check question:** if you delete the `shipping_shipments` migration or change the Kafka topic to a wrong name, will this test fail? If not, never claim it verified that part.

### Mocked Boundaries Must Still Respect Architecture

`@MockitoBean` helps bootstrap a module with out-of-boundary dependencies; it does **not** permit importing `com.acme.order.internal.*` directly. You still need an independent `ApplicationModules.verify()` test to catch illegal dependencies.

## 8. Async Events: Do Not Confuse Mock Verification with Post-Commit State

In Spring Modulith, event flows can combine Spring application events, `@ApplicationModuleListener`, and persistence. A mock assertion immediately after publishing **does not prove the async listener finished**.

Suppose `order` publishes the public event:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

And `shipping` has a listener:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPaidListener {

    private final ShippingService shipping;

    OrderPaidListener(ShippingService shipping) {
        this.shipping = shipping;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        shipping.prepare(event.orderId());
    }
}
```

`@ApplicationModuleListener` is designed for **after-commit**, asynchronous event handling in its own transaction. Therefore:

```java
// WEAK or RACY: the listener may not have finished yet.
events.publishEvent(new OrderPaid(id));
verify(store).save(any());
```

Furthermore, if `store` here is a mock, the assertion only proves a method was invoked at the moment of inspection, with zero DB commit.

### Better: Use `Scenario` to Wait for State from the Real Repository

Add a dedicated test in `shipping` with the same `@ApplicationModuleTest`, `@Import(ShippingPostgresTestConfig.class)`, and `@MockitoBean CarrierQuoteGateway`:

```java
@Test
void paidEventEventuallyPersistsReadyShipment(
        Scenario scenario) {

    UUID id = UUID.randomUUID();
    given(carrierGateway.selectCarrier(id))
            .willReturn("STANDARD");

    scenario.publish(new OrderPaid(id))
            .andCleanup(() ->
                    transactions.executeWithoutResult(tx ->
                            store.delete(id)))
            .andWaitAtMost(Duration.ofSeconds(8))
            .forStateChange(
                    () -> store.find(id),
                    found -> found.filter(
                            shipment -> "READY".equals(
                                    shipment.status()))
                            .isPresent())
            .andVerify(found ->
                    assertThat(found).contains(
                            new Shipment(id, "STANDARD", "READY")));
}
```

`carrierGateway`, `transactions`, and `store` are the injected fields in the module test class from Section 5. Import `org.springframework.modulith.test.Scenario`, `com.acme.order.OrderPaid`, and `java.time.Duration` in the real test class.

**This differs fundamentally from a pure unit mock:**

- The stimulus is a Spring event inside an appropriate transaction.
- The `shipping` module's listener is genuinely bootstrapped.
- The carrier gateway is mocked so the test controls carrier selection.
- `store.find(id)` queries **real PostgreSQL**, polling until `READY` appears for **that exact `orderId`**.
- `andCleanup(...)` deletes the committed row in an independent transaction.

**Why not just `andWaitForEventOfType(OrderPaid.class)`?** That is the **input event published by the test itself**, not shipping's result. When the contract is a successful DB write, wait for DB state. If the module also emits an output event, you can wait for `ShipmentPrepared(id)` with an ID matcher, though that event alone does not prove commit unless your application's protocol/transaction rules guarantee it.

### Late Arrivals and Retries

Even `Scenario` with a finite timeout can exit while a listener fails or a task runs slowly. When publication registry/resubmission is enabled, late side effects can land **after** the cleanup callback. For recovery/idempotency tests, use stronger isolation (separate database/schema, planned retry handling, and explicit state observation) rather than merely increasing timeouts.

## 9. CI Design: Both Mocks and Containers Have Distinct Roles

The cost and speed differences are real:

| Criterion | Unit/Mock Test | Module + PostgreSQL Testcontainer |
| --- | --- | --- |
| Bootstrap time | Very low; no Spring/Docker | Pays Docker start, readiness, Spring bootstrap, migrations |
| Environmental stability | Minimal external dependencies | Depends on Docker runtime, images, CPU/RAM, networking |
| Controlling boundary errors | Stubbing returns/exceptions is trivial | Requires creating real conditions or configuring dependencies |
| Catching SQL/dialect/schema bugs | No | Yes, when real repository and migrations execute |
| Fault localization | Usually narrow, single-class logic | Must diagnose container/schema/transaction/module layers |
| Architectural `verify()` value | Not included | Also not included |

### Layering the Quality Gate

```mermaid
flowchart LR
    A["Commit / PR"] --> B["Unit tests: Mockito"]
    B --> C["ApplicationModules.verify"]
    C --> D["@ApplicationModuleTest: mock external ports"]
    D --> E["@ApplicationModuleTest + real PostgreSQL"]
    E --> F["Broker tests if events are externalized"]
    F --> G["Merge / release gate"]
```

Minimal architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Replace `Application.class` with your real Spring Boot application class. This check **requires no Docker**.

### CI Must Actually Run Tests, Not Merely Discover Them

- Unit/mock and architecture tests can run in a fast Docker-free stage.
- Database/broker tests form an integration stage requiring a Docker-compatible runtime and pinned image tags.
- For `@ApplicationModuleTest` with real PostgreSQL, the runner must start containers; if a mandatory stage lacks Docker, the result must be **FAILED**, never turned into `SKIPPED`.
- Monitor **executed / passed / failed / skipped** counts in test reports to catch integration suites being filtered out entirely.
- Never put `@Testcontainers(disabledWithoutDocker = true)` on a mandatory integration gate: that belongs to optional local tests.
- Use Spring-managed container beans and Spring context caching when multiple module tests share a DB; every fixture still cleans up by business ID.
- On flaky CI failures, distinguish Docker/image/readiness, migrations, transactions, event/consumer, and assertion predicates—never mask them with `Thread.sleep(...)`.

### Tags for Grouping (JUnit Example)

```java
@Tag("unit")
class ShippingServiceUnitTests { /* Mockito only */ }

@Tag("integration-db")
@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
class ShippingPostgresModuleTests { /* Real PostgreSQL */ }
```

In the complete code, add `import org.junit.jupiter.api.Tag;`. Wire tags into Maven Surefire/Gradle test tasks per your build setup. **A tag does not automatically start or skip Docker**; it only tells test discovery which group to run.

**Avoid creating one "mega test" running PostgreSQL, Kafka, HTTP carriers, and all modules on every change.** Such heavy tests make fault localization hard. Split contracts so each test exercises only the exact infrastructure it needs to verify.

## 10. Diagnosing Outcomes, Checklist, and Practice Exercises

### Diagnostic Table: Green Tests That Still Miss Bugs

| Symptom | Possible Reason | Test to Add |
| --- | --- | --- |
| Mockito `verify(store).save` passes yet production throws `relation not found` | SQL and migrations never ran | PostgreSQL container + real JDBC insert/query |
| Mock returns `STANDARD` yet production carrier fails | Mock completely replaced provider | HTTP contract test/WireMock or provider integration test |
| Unit test passes yet duplicate `order_id` fails | Mock enforces no unique constraint | PostgreSQL duplicate-key test |
| Test runs `SELECT 1` yet service never saves shipment | Only checked connectivity, never called service | Module test with real `ShippingService` + real `JdbcShipmentStore` |
| `@MockitoBean ShipmentStore` + container started yet SQL bugs slip through | Real store bean replaced by mock | Remove repository mock; verify `DataSource` and DB rows |
| Mockito producer verify passes yet Kafka lacks records | Mock never hit the broker | Kafka container + real producer/consumer probe |
| `Scenario` sees event yet DB lacks row | Event arrived before commit or wrong assertion layer | Poll PostgreSQL for `READY` state by ID |
| Unit mock test handles SQL exception yet transaction never rolls back | Mock throw never exercises transaction manager | Spring transaction test against PostgreSQL |
| Container test passes yet module imports `order.internal` | Runtime behavior does not check package rules | `ApplicationModules.verify()` |
| Passes alone yet fails in full suite | Shared DB/registry/consumer state | UUIDs/correlation IDs, cleanup, context lifecycle |

### Test Selection Checklist

- [ ] Clearly stated the **contract**: business decision, method interaction, schema/transaction, broker delivery, or architectural boundary.
- [ ] Unit tests actually **invoke production services** rather than echoing stubbed mocks.
- [ ] Mockito checks outputs and critical arguments without locking down excessive implementation details.
- [ ] When SQL/transactions are under test, `JdbcShipmentStore` is **not mocked**.
- [ ] Container tests use the production DB engine, verify JDBC metadata, and run real migrations.
- [ ] `@MockitoBean` replaces only intentional **external ports**, never hiding core collaborators under verification.
- [ ] `@ApplicationModuleTest` sits in the right module package; bootstrap modes widened only with justification.
- [ ] Verified primary keys/constraints and rollbacks when those are target risks.
- [ ] Async event tests wait for the right **business outcome** by correlation ID.
- [ ] Committed data is cleaned up by ID, never `DELETE ALL` when tests may run in parallel.
- [ ] `ApplicationModules.verify()` exists as an independent test.
- [ ] CI mandates running both fast and integration tests; never treats skipped as passed.
- [ ] When a test fails, you can isolate whether it belongs to Mockito expectations, Spring wiring, JDBC/migrations, or Docker readiness.

### Practice Exercises

1. **Classification:** A test calls `verify(repo).save(...)` with no DB. What does it prove, and what does it not prove?
2. **Same business code:** Using `ShippingService` from Section 3, write a unit test where `CarrierQuoteGateway` returns `null`. Verify no shipment is saved.
3. **Avoid over-mocking:** Why does putting `@MockitoBean ShipmentStore` inside a PostgreSQL test defeat catching SQL syntax errors?
4. **Real DB:** Write a test calling `shipping.prepare(id)`, then query `shipping_shipments` with `JdbcTemplate`, asserting `carrier_code` and `status`.
5. **Primary key:** Intentionally insert two rows with the same `order_id`; how do mocks and PostgreSQL differ? Which exception should be asserted?
6. **Rollback:** Start a transaction, insert a row, and throw `IllegalStateException`; what must a post-transaction query return?
7. **@MockitoBean:** Distinguish `REPLACE_OR_CREATE` from `enforceOverride = true` when mocking an external module gateway.
8. **Async events:** Why can calling `verify(store).save(any())` right after `publishEvent(...)` race? With a real DB store, what condition should you wait for?
9. **Broker:** Mocking `KafkaTemplate.send` passes even with a misconfigured Kafka topic. What test catches that defect?
10. **Architecture:** `Shipping` imports `com.acme.order.internal.*`, yet all mock and container tests pass. Which check is required?
11. **CI:** Propose two test stages: fast (Mockito + architecture) and integration (real PostgreSQL). How do you prove integration tests actually ran?
12. **Boundary design:** Pick one dependency to mock and one dependency to back with a container in `shipping`, justifying each by the risk to verify.

**Hints:** (1) method interaction only; (2) null branch and `verifyNoInteractions(store)`; (3) repository SQL never executes; (4) real JDBC row; (5) `DuplicateKeyException`; (6) row absent; (7) creating a new mock vs. requiring an existing target bean; (8) `Scenario.forStateChange(...)` by `orderId` and `READY`; (9) consumer probe through a real broker; (10) `ApplicationModules.verify()`; (11) inspect executed/skipped counts; (12) mock carrier HTTP, real PostgreSQL store when testing DB.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, module bootstrap scope, mocking dependencies, and `Scenario`.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module dependency rules.
- [Spring Modulith — Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transactions, and event publication registry.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean replacement and `enforceOverride`.
- [Mockito — JUnit Jupiter integration](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/index.html): `MockitoExtension`, `@Mock`, `@InjectMocks`, `verify(...)`.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): typed containers, `@ServiceConnection`, container bean lifecycle.
- [Testcontainers Java — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): real PostgreSQL, JDBC endpoints, and images.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): Spring context reuse and cache keys.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): declarative transactions, proxies, and rollbacks.

# Selecting Real Dependencies Based on the Evidence to Collect

## 1. Start from the Claim to Prove, Not from Docker

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we use `ApplicationModules` and dependency rules to verify Spring Modulith architectural boundaries; and use `@ApplicationModuleTest`, event, database, and integration tests alongside CI quality gates to prevent regressions. In the **Testcontainers** chapter, a key decision is **which dependencies must be real in each test**.

Asking "should we use a PostgreSQL/Kafka Testcontainer?" is not rigorous enough. Ask a falsifiable question:

> **When the dependency actually violates the contract under test, which assertion fails, and where does the observed data come from?**

For example:

- "`ShippingService` calls the repository once" is a claim about **interaction**. Mockito may suffice.
- "PostgreSQL rejects two shipments with the same `order_id`" is a claim about a **database constraint**. Real PostgreSQL/schema is required.
- "Event `ShipmentRequested` is written to the Kafka topic with the right key" is a claim about a **broker record**. Real Kafka and an independent consumer/probe are required.
- "The external carrier always succeeds" is a claim about a **third-party service**, which an HTTP stub cannot prove.

**Evidence** in this lesson consists of five components:

| Component | Question to Answer | Example |
| --- | --- | --- |
| **Claim** | What are we asserting? | "`shipments.order_id` is unique." |
| **Failure mode** | Which defect must be caught? | Migration omitted `PRIMARY KEY`. |
| **System under observation** | Which real component decides the claim? | PostgreSQL engine + schema. |
| **Stimulus** | What triggers the behavior? | INSERT two rows with the same `order_id`. |
| **Oracle** | What independent observation decides pass/fail? | Second INSERT is rejected by the DB. |

If you cannot pinpoint the failure mode and oracle, adding containers may only increase CI time without adding confidence.

**Scope of this lesson:** we do not advocate booting every dependency everywhere; we focus on choosing **the fewest real dependencies still strong enough to falsify false claims**. Introductory Mockito and Testcontainers are assumed; examples explain only the APIs needed.

## 2. Evidence Matrix: Minimal Real Dependency per Risk

Rather than stopping at two labels—"unit" and "integration"—map each risk to the **component that determines truth**.

| Claim to Prove | Target Failure Mode | How Real Must It Be? | Strong Enough Oracle |
| --- | --- | --- | --- |
| Rule selects `STANDARD` for domestic orders | Wrong `if` branch | Real class/domain logic; gateway can be mocked | Return value and key arguments |
| Shipping calls carrier only once | Extra calls / wrong ID | Real service; mock carrier | `verify(carrier).choose(orderId)` |
| JDBC `ON CONFLICT` runs on PostgreSQL | Bad SQL dialect | **Real PostgreSQL + JDBC repository** | Row after SQL, no exception |
| `order_id` cannot duplicate | Missing unique/primary key | **Real PostgreSQL + migrations** | Duplicate insert rejected by DB |
| After `OrderPaid`, shipment commits `READY` | Listener didn't run / rolled back | **Real Spring module listener + DB + transaction manager** | Query `READY` row by ID from another transaction |
| Kafka producer sends right topic/key/value | Wrong topic, key, or serializer | **Real Kafka broker + producer + independent consumer** | Consumer reads matching record by correlation ID |
| Consumer processes message and commits DB | Wrong deserializer/handler | **Kafka + production consumer + DB** | Query downstream state and offsets/acks per contract |
| Client builds right HTTP method/path/headers | Bad URL mapping | Real HTTP client + local stub server suffice | Server receives expected request on socket |
| TLS, proxies, and certificate chains are compatible | Broken handshake/proxy | Matching real endpoint/proxy/TLS | TLS handshake, status, certificate validation |
| External provider adheres to signed contract | Provider implementation drift | Provider sandbox / contract verification within allowed scope | Real responses from controlled provider environment |
| Shipping module illegally imports `order.internal` | Bad package dependency | **No container needed** | `ApplicationModules.verify()` fails |

**Important:** "real" is a per-**boundary** property. A test with **real PostgreSQL and a mocked carrier port** suffices to prove primary keys/SQL, yet **does not** prove the carrier API. Likewise, booting a Kafka container while only asserting `verify(kafkaTemplate).send(...)` on a mock adds zero delivery evidence from Kafka.

### Choosing Scope with a Decision Flow

```mermaid
flowchart TD
    A["Write claim + failure mode"] --> B{"What determines pass/fail?"}
    B -->|"Branches/interactions"| C["Unit + Mockito; no Docker"]
    B -->|"Package/API dependencies"| D["ApplicationModules.verify()"]
    B -->|"JDBC/schema/commit"| E["Real PostgreSQL + JDBC + migrations"]
    B -->|"Broker record/consumer"| F["Real Kafka/RabbitMQ + probe"]
    B -->|"HTTP request mapping"| G["Real HTTP client + local stub server"]
    B -->|"External provider"| H["Controlled sandbox / contract test"]
    E --> I["Mock unrelated boundaries"]
    F --> I
    G --> I
    I --> J["Assert at the exact boundary + negative check"]
```

Never confuse container count with proven claim count. **One assertion inspecting a real business outcome is usually worth far more than several containers that merely started successfully.**

## 3. Designing an "Evidence Sheet" Before Writing Test Code

Suppose the application has `order` and `shipping` modules. `order` publishes `OrderPaid(UUID orderId)`; `shipping` selects a carrier, persists a shipment, and may publish a message to a broker.

We separate the claims:

| ID | Specific Claim | Dependencies That Must Be Real | Can Be Mocked/Stubbed | Trace to Assert |
| --- | --- | --- | --- | --- |
| **E1** | On `OrderPaid(A)`, shipping picks `STANDARD` when port returns `STANDARD` | Spring listener/service | Carrier port | Row or invocation with `orderId=A` |
| **E2** | Shipping persists `READY` to PostgreSQL, retained after transaction ends | PostgreSQL, JDBC, transaction manager, listener | Carrier port | Query `SELECT ... WHERE order_id=A` |
| **E3** | DB rejects `status='GARBAGE'` and duplicate keys | PostgreSQL with schema/migrations | Nothing at constraint layer | `DataIntegrityViolationException`/`DuplicateKeyException` |
| **E4** | A `ShipmentRequested(A)` record actually traverses Kafka | Kafka, serializer, producer, consumer probe | Downstream carrier HTTP | Consumer record topic/key/payload containing `A` |
| **E5** | Production consumer persists receipt to DB | Kafka + production consumer + DB | Provider HTTP if outside claim | Committed DB receipt by `eventId` |
| **E6** | Shipping module never accesses `order.internal.*` | Spring Modulith structure | Every external dependency | `ApplicationModules.verify()` |

**Never cram E1–E6 into one giant test.** When a check fails, it must reveal **which claim broke**. E2 and E3 can share a PostgreSQL test context; E4 deserves its own Kafka test before building end-to-end E5; E6 runs without Docker.

### Three Rules for Choosing Dependencies

1. **Keep real whatever component implements the behavior the oracle evaluates.** To prove SQL, repository, datasource, migrations, and database must be real.
2. **Fake boundaries that do not affect the claim**, and document clearly that they are faked. To verify the DB, you do not need to call an external HTTP provider.
3. **Raise integration fidelity to close evidence gaps.** Only when the claim moves from "producer called send" to "independent consumer reads record" do you need a real broker; only when it moves to "consumer writes DB" do you add the downstream consumer and DB.

### Negative Counterexample

Suppose `ShipmentRepository` is replaced with a mock:

```java
@MockitoBean ShipmentRepository repository;
```

If the test still "passes" after dropping the `shipments` table, you just proved **it does not measure the schema**. Adding a PostgreSQL container to the context while the repository remains mocked does not alter that conclusion.

## 4. E2 + E3: Choosing Real PostgreSQL Because the Evidence Lives in the DB

We implement a minimal shipping module to verify **committed persistence** and **DB constraints**. Carrier selection is intentionally mocked; listener, repository, transaction manager, and PostgreSQL are all real.

### 4.1. Schema Managed by Flyway/Liquibase

Illustrative migration SQL (pick an unused version in your project):

```sql
CREATE TABLE shipping_requests (
    order_id UUID PRIMARY KEY,
    carrier_code VARCHAR(32) NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('READY', 'FAILED'))
);
```

If a test only runs `SELECT 1`, it **does not** prove the table or constraints above exist. Test E3 must deliberately exercise those constraints.

### 4.2. Public Event Contract and Carrier Port

`src/main/java/com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

`src/main/java/com/acme/shipping/CarrierSelector.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public interface CarrierSelector {
    String select(UUID orderId);
}
```

`CarrierSelector` is a port; the adapter calling an external carrier provider sits outside claim E2/E3. So we mock that exact port in the module test instead of booting an unrelated HTTP service.

### 4.3. Real JDBC Repository Querying the Right Business Key

`src/main/java/com/acme/shipping/ShippingState.java`:

```java
package com.acme.shipping;

import java.util.UUID;

public record ShippingState(
        UUID orderId, String carrierCode, String status) {}
```

`src/main/java/com/acme/shipping/ShippingProjection.java`:

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ShippingProjection {

    private final JdbcTemplate jdbc;

    ShippingProjection(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void markReady(UUID orderId, String carrier) {
        jdbc.update("""
                INSERT INTO shipping_requests
                        (order_id, carrier_code, status)
                VALUES (?, ?, 'READY')
                ON CONFLICT (order_id)
                DO UPDATE SET
                    carrier_code = EXCLUDED.carrier_code,
                    status = EXCLUDED.status
                """, orderId, carrier);
    }

    Optional<ShippingState> find(UUID orderId) {
        List<ShippingState> rows = jdbc.query("""
                SELECT order_id, carrier_code, status
                  FROM shipping_requests
                 WHERE order_id = ?
                """, (rs, rowNum) -> new ShippingState(
                        rs.getObject("order_id", UUID.class),
                        rs.getString("carrier_code"),
                        rs.getString("status")),
                orderId);

        return rows.stream().findFirst();
    }

    void delete(UUID orderId) {
        jdbc.update(
                "DELETE FROM shipping_requests WHERE order_id = ?",
                orderId);
    }
}
```

**Target evidence:** `find(orderId)` reads via real `JdbcTemplate` from a separate observing transaction; `markReady(...)` executes PostgreSQL's `INSERT ... ON CONFLICT`. If the test mocks `ShippingProjection`, all SQL claims lose validity.

### 4.4. After-Commit Listener

`src/main/java/com/acme/shipping/ShippingReaction.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingReaction {

    private final ShippingProjection projection;
    private final CarrierSelector carrier;

    ShippingReaction(
            ShippingProjection projection,
            CarrierSelector carrier) {
        this.projection = projection;
        this.carrier = carrier;
    }

    @ApplicationModuleListener
    public void on(OrderPaid paid) {
        String selected = carrier.select(paid.orderId());
        projection.markReady(paid.orderId(), selected);
    }
}
```

`@ApplicationModuleListener` handles events **after commit**, asynchronously, and in its own transaction. It needs proper transaction infrastructure; a standalone Kafka container cannot satisfy this requirement. That is why E2 uses real PostgreSQL while asserting **committed DB state** rather than merely checking an emitted event.

### 4.5. Spring-Managed PostgreSQL Testcontainer

Example using Spring Boot with Testcontainers Java **2.x**.

`src/test/java/com/acme/shipping/ShippingDbTestConfig.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingDbTestConfig {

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

In this configuration, Spring Boot supplies `ConnectionDetails` for `DataSource`; the container lives alongside the Spring `ApplicationContext` and can be cached across test classes sharing an equivalent setup. **Do not** add `@Testcontainers`/`@Container` or manual `start()/stop()` on this bean.

Required dependencies: `spring-modulith-starter-test`, `spring-boot-starter-test`, `spring-boot-starter-jdbc`, PostgreSQL JDBC driver, `spring-boot-testcontainers`, and `org.testcontainers:testcontainers-postgresql`, plus Flyway/Liquibase if the project uses migrations. Spring Boot/Spring Modulith/Testcontainers versions must align via BOM. Projects still on Testcontainers 1.x must adjust the artifact and `PostgreSQLContainer` import accordingly.

### 4.6. `@ApplicationModuleTest`: Waiting for the Committed Row

`src/test/java/com/acme/shipping/ShippingDbEvidenceTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

import java.time.Duration;
import java.util.UUID;

import javax.sql.DataSource;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(ShippingDbTestConfig.class)
class ShippingDbEvidenceTests {

    @MockitoBean CarrierSelector carrier;

    @Autowired ShippingProjection projection;
    @Autowired DataSource dataSource;
    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate transactions;

    @Test
    void eventCreatesCommittedReadyRow(Scenario scenario) {
        UUID id = UUID.randomUUID();
        given(carrier.select(id)).willReturn("STANDARD");

        scenario.publish(new OrderPaid(id))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                projection.delete(id)))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> projection.find(id),
                        state -> state.filter(
                                row -> "READY".equals(row.status()))
                                .isPresent())
                .andVerify(state ->
                        assertThat(state).contains(
                                new ShippingState(id, "STANDARD", "READY")));

        assertThat(projection.find(id)).isEmpty();
    }

    @Test
    void invalidStatusIsRejectedByActualDatabase()
            throws Exception {
        UUID id = UUID.randomUUID();

        try (var connection = dataSource.getConnection()) {
            assertThat(connection.getMetaData()
                    .getDatabaseProductName()).isEqualTo("PostgreSQL");
        }

        try {
            assertThatThrownBy(() ->
                    jdbc.update("""
                            INSERT INTO shipping_requests
                                    (order_id, carrier_code, status)
                            VALUES (?, ?, ?)
                            """, id, "STANDARD", "GARBAGE"))
                    .isInstanceOf(DataIntegrityViolationException.class);

            assertThat(projection.find(id)).isEmpty();
        } finally {
            transactions.executeWithoutResult(tx ->
                    projection.delete(id));
        }
    }
}
```

**This is an evidence-first check:**

- **E2:** `Scenario.publish` triggers the event in an appropriate transaction; the listener writes the row in its own transaction; the supplier polls `projection.find(id)` until `READY` is **read from real PostgreSQL**. Matchers and cleanup use **that exact `id`**.
- **E3:** deliberately inserts `status='GARBAGE'`; PostgreSQL's `CHECK` constraint must reject it; `JdbcTemplate` translates the error into `DataIntegrityViolationException`. If the constraint is missing from migrations, the test fails because no exception is thrown.
- `@MockitoBean CarrierSelector` is **intentional** to avoid carrier HTTP dependency in a test targeting only E2/E3. `ShippingProjection` is never mocked.
- `DataSource` metadata confirms the right DB engine. `SELECT 1` alone does not prove constraints; hence assertion E3.
- Committed data is cleaned up in a separate transaction. On `Scenario`'s failure path, the cleanup callback is registered before the terminal operation; nonetheless, late async tasks/retries still need dedicated isolation strategies.

**What this test does not yet prove:** that a Kafka record was sent, that an HTTP provider works, that no later retries fire from the publication registry, or that all module boundary rules hold. Those claims require separate tests.

## 5. E4: Choosing Real Kafka When Evidence Is a Consumer-Observed Record

If the claim is merely "the adapter calls `KafkaTemplate.send(topic, key, payload)`," Mockito can check arguments. If the claim steps up to "the record **traversed the broker** with the right topic, key, and value," real Kafka and an **independent consumer** are required. Checking that the producer method succeeded or that `PublishedEvents` saw an internal event is insufficient.

### 5.1. A Transport Check Independent of Spring

The example below is a JUnit 5 **Kafka transport smoke/contract test**. It does **not** verify Spring Modulith externalization on its own; that is the next layer.

`src/test/java/com/acme/integration/KafkaTransportEvidenceTests.java`:

```java
package com.acme.integration;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;

@Testcontainers
class KafkaTransportEvidenceTests {

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer("apache/kafka-native:3.8.0");

    @Test
    void independentConsumerSeesExpectedRecord()
            throws Exception {
        String suffix = UUID.randomUUID().toString().replace("-", "");
        String topic = "shipping-evidence-" + suffix;
        String id = UUID.randomUUID().toString();
        String payload = "SHIPMENT_REQUESTED|" + id;

        Properties producerProps = new Properties();
        producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers());
        producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class);
        producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class);
        producerProps.put(ProducerConfig.ACKS_CONFIG, "all");

        Properties consumerProps = new Properties();
        consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers());
        consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG,
                "probe-" + suffix);
        consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        consumerProps.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
                "earliest");
        consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

        try (AdminClient admin = AdminClient.create(Map.of(
                    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                    kafka.getBootstrapServers()));
             KafkaProducer<String, String> producer =
                    new KafkaProducer<>(producerProps);
             KafkaConsumer<String, String> consumer =
                    new KafkaConsumer<>(consumerProps)) {

            admin.createTopics(List.of(
                    new NewTopic(topic, 1, (short) 1)))
                    .all().get(15, TimeUnit.SECONDS);

            consumer.subscribe(List.of(topic));

            var ack = producer.send(new ProducerRecord<>(
                    topic, id, payload))
                    .get(15, TimeUnit.SECONDS);

            assertThat(ack.topic()).isEqualTo(topic);

            ConsumerRecord<String, String> observed = null;
            long deadline = System.nanoTime()
                    + Duration.ofSeconds(12).toNanos();

            while (System.nanoTime() < deadline && observed == null) {
                for (ConsumerRecord<String, String> record
                        : consumer.poll(Duration.ofMillis(200))) {
                    if (id.equals(record.key())) {
                        observed = record;
                        break;
                    }
                }
            }

            assertThat(observed).isNotNull();
            assertThat(observed.topic()).isEqualTo(topic);
            assertThat(observed.key()).isEqualTo(id);
            assertThat(observed.value()).isEqualTo(payload);
        }
    }
}
```

Dependencies: Kafka client via `spring-kafka` or `org.apache.kafka:kafka-clients`, `org.testcontainers:testcontainers-kafka` and `testcontainers-junit-jupiter` (Testcontainers Java 2.x), JUnit/AssertJ. The image uses `org.testcontainers.kafka.KafkaContainer` matching `apache/kafka-native`; do not mix with `ConfluentKafkaContainer` intended for Confluent images.

### 5.2. Evidence Provided by This Check

1. Real Kafka container started by the JUnit extension.
2. `AdminClient` creates a **test-specific topic**, independent of stale topics.
3. Producer uses String serializers and reads bootstrap servers from the container.
4. `send(...).get(...)` waits for producer acknowledgment within timeout.
5. Consumer with its own group and `auto.offset.reset=earliest` reads the record via Kafka, even if the record arrived before initial assignment.
6. Assertions verify **topic, key, and payload matching the same ID**, rejecting leftover records from earlier tests.

**No `Thread.sleep(...)`:** `poll(Duration.ofMillis(200))` is a real Kafka consumer operation looped up to a finite deadline. Observing a broker record differs fundamentally from mocking `KafkaTemplate` or merely checking producer logs.

**Limitation:** this is a transport test with a fixed string payload; it **does not invoke the shipping module**, prove `@Externalized` configuration, production JSON/Avro serializers, production consumers, or downstream DB commits. To prove *the shipping module really externalizes the event*:

- Boot the right module/adapter (or `spring-modulith-events-kafka` with `@Externalized` if the app uses it);
- Wire the Kafka client to the container via `@ServiceConnection`;
- Publish the production-defined event in an appropriate transaction;
- Use an independent consumer probe reading **records sent by the application**, rather than calling the producer directly in the test like the smoke example;
- Assert topic/key/headers/payload/schema and correlation ID.

Only then does claim E4 truly cover the **production publication path**. To reach E5, run the real production consumer and real DB, then query committed state.

## 6. HTTP: Needs Real Requests, Not Necessarily a Real Container

"The carrier adapter uses the right HTTP method, path, and headers" is a **different** problem from "the production carrier provider is always up."

If you only want to prove **client code** builds the right request, a local HTTP server stub suffices. It exercises **real HTTP client code, serialization, and sockets** without spinning up a Docker container or calling an uncontrolled internet service.

### 6.1. JUnit with an In-JVM HTTP Server

Standalone example using JDK 17+'s `jdk.httpserver` (some module-path environments must declare module `jdk.httpserver`):

```java
package com.acme.integration;

import static org.assertj.core.api.Assertions.assertThat;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;

class CarrierHttpEvidenceTests {

    @Test
    void sendsCorrectMethodAndPathOverHttp() throws Exception {
        AtomicReference<String> observed =
                new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/quotes", exchange -> {
            observed.set(exchange.getRequestMethod()
                    + " " + exchange.getRequestURI().getPath());

            byte[] body = "{\"carrier\":\"STANDARD\"}"
                    .getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, body.length);

            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        server.start();

        try {
            String url = "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/quotes";

            var request = HttpRequest.newBuilder(
                    URI.create(url)).GET().build();

            var response = HttpClient.newHttpClient().send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertThat(response.statusCode()).isEqualTo(200);
            assertThat(observed.get()).isEqualTo("GET /quotes");
            assertThat(response.body())
                    .contains("\"carrier\":\"STANDARD\"");
        } finally {
            server.stop(0);
        }
    }
}
```

**This check proves** Java's `HttpClient` sent an HTTP request over a loopback socket with the right method/path and handled the stub server's response. **It does not call the `shipping` module's real carrier adapter**, because the example constructs `HttpRequest` directly. To prove the production adapter, inject the stub's base URL into the **real adapter**, invoke the adapter method, and inspect the request on the stub server.

**It also does not prove** the real carrier provider returns compatible JSON, meets SLAs, or handles errors per contract. That is why contract tests (OpenAPI / consumer-driven contracts where fitting) and controlled provider sandbox checks are needed.

### 6.2. When to Choose an HTTP Container

Pick an HTTP server/Testcontainer or corresponding proxy when **the runtime environment's own behavior** is the risk:

- Reverse proxy routing, HTTP/2, TLS/certificates, or container networking;
- Production server framework behavior needing verification beyond client mapping;
- DNS/port exposure across multiple containers;
- The built image/deployment itself is the artifact under test.

**Note:** putting a stub server inside a container makes HTTP transport more realistic, yet **responses remain simulated**. Never report "provider tested end-to-end" merely because a stub ran inside Docker.

## 7. Raising Confidence with Targeted Negative Controls

A strong test **must be unable to pass** when the exact defect it was built to catch is injected. Instead of asking "is the test green?", ask "if I break one component, which test turns red?".

| Hypothetical Mutation in Code/Schema/Config | Test That Must Fail | If It Still Passes, Suspect |
| --- | --- | --- |
| Change `status='READY'` to `'PENDING'` in handler | E2 — waiting for DB `READY` | Predicate only checks row existence; stale state from another test |
| Remove `CHECK (status IN (...))` | E3 — insert `'GARBAGE'` | Not running real migrations/schema or overly weak assertion |
| Remove `PRIMARY KEY(order_id)` | Dedicated duplicate-key test | DB constraints never exercised |
| Swap PostgreSQL for H2 | DB engine metadata check must fail | Test never verified which DB it uses |
| Change production Kafka topic to wrong name | E4 integration with real producer + consumer probe | Only mocked producer or reading all topics |
| Change Kafka key to a different UUID | Kafka E4 by correlation ID | Asserting only that "some message" arrived |
| Replace real carrier adapter with mock | HTTP adapter integration must fail / lose call path | Test only called fake client/stub directly |
| Shipping imports `order.internal.*` | Architecture verification | Only ran runtime integration, skipped `ApplicationModules.verify()` |

### Example Duplicate-Key Constraint Check

On the same `shipping_requests` table, using real `JdbcTemplate` inside the PostgreSQL module test:

```java
@Test
void duplicateOrderIdIsRejectedByPostgres() {
    UUID id = UUID.randomUUID();

    try {
        jdbc.update("""
                INSERT INTO shipping_requests
                        (order_id, carrier_code, status)
                VALUES (?, ?, 'READY')
                """, id, "STANDARD");

        assertThatThrownBy(() -> jdbc.update("""
                INSERT INTO shipping_requests
                        (order_id, carrier_code, status)
                VALUES (?, ?, 'READY')
                """, id, "EXPRESS"))
                .isInstanceOf(
                        org.springframework.dao.DuplicateKeyException.class);
    } finally {
        transactions.executeWithoutResult(tx ->
                projection.delete(id));
    }
}
```

This snippet is an **additional method** in `ShippingDbEvidenceTests` from Section 4, using the existing injected fields and static imports. Never wrap this test in an outer rollback transaction if you want to prove the database committed the first record and enforced the constraint on the second operation.

### Safe Negative Verification

- Test hypothetical mutations on a **scratch branch** or isolated exercise; always revert afterward.
- Never drop constraints on a production database or break Kafka topics shared by teammates.
- A failure caused by **Docker unavailable** does not prove a business mutation was caught. When testing mutations, first confirm the dependency **actually ran**.
- For async events, a timeout can also stem from an unbootstrapped listener, uncommitted transaction, or wrong predicate; use logs/traces to confirm the **true cause**.

**Independent oracle:** asserting a response echoed by a mock you just stubbed does not prove the production adapter works; asserting a row exists in PostgreSQL after executing the production method is stronger evidence of persistence.

## 8. Combining Multiple Real Dependencies Along the Evidence Chain, Not Out of Habit

A real flow may look like:

```mermaid
sequenceDiagram
    participant T as Module Test
    participant O as OrderPaid event
    participant S as Shipping Listener
    participant D as PostgreSQL
    participant K as Kafka
    participant C as Downstream Consumer

    T->>O: publish OrderPaid(id)
    O->>S: Spring event after commit
    S->>D: UPSERT shipping_requests(id, READY)
    D-->>S: Transaction COMMIT
    S->>K: Publish ShipmentRequested(id)
    K-->>S: Producer acknowledgment
    K->>C: Deliver record
    C-->>T: Receipt/state by eventId
```

**Never treat the diagram as an automatic guarantee.** In particular, if Kafka publishing occurs in another listener or transaction, any of these can happen:

- DB commit succeeds yet Kafka send fails;
- Kafka receives the record yet the consumer hasn't read it;
- Consumer reads yet downstream DB update rolls back;
- Retries/resubmissions emit duplicate records;
- Event publication registry marks completed per listener semantics, **not equivalent to all downstream systems finishing**.

### Evidence Ladder for the Same Flow

| Tier | Narrow Claim | Real Dependencies Needed | What Remains Unproven |
| --- | --- | --- | --- |
| **S1** | Shipping picks carrier and builds right payload | Service, mocked ports | DB/broker |
| **S2** | Shipping row `READY` commits | Spring module + PostgreSQL | Kafka record |
| **S3** | Record sent by production producer reaches Kafka | Spring module + Kafka + producer + probe | Downstream consumer processing |
| **S4** | Production consumer persists receipt after message | Kafka + consumer + downstream DB | External carrier API success |
| **S5** | Retries/recovery maintain idempotency after failure | Registry/outbox DB + Kafka + consumer | Every system-wide failure mode |
| **S6** | Module dependency rules are valid | `ApplicationModules.verify()` | Runtime integration |

**Step up to S4/S5 only when the claim requires it.** A PR touching only SQL mapping is well protected by E2/E3 + the architecture gate; you do not need Kafka and provider HTTP in **every** test. Conversely, a PR editing event externalization, serializers, or consumer handlers must include S3/S4 accordingly.

### Rules When a Test Needs Both DB and Broker

1. Identify the **commit boundary**: which DB transaction commits before publishing? Is there an outbox/registry?
2. Identify the **final signal**: producer ack, consumer record, or downstream DB state?
3. Provision real containers for **every component between the stimulus and that final signal** whose behavior needs verification.
4. Mock boundaries outside the claim, without mocking away the producer/consumer/repository inside the claim.
5. Share the same `orderId` or `eventId` across events, Kafka keys, DB rows, and cleanup.
6. Add dedicated duplicate/retry tests when **at-least-once** delivery could cause repeated side effects.

**Example:** to prove "consumer saves `APPLIED` receipt," a consumer probe reading the record is insufficient; run the real production consumer and repository, then query the committed receipt. Conversely, to prove producer key/topic/serialization, spinning up a downstream database may only add runtime without adding evidence for that claim.

## 9. CI Quality Gate: Optimizing Evidence per Unit Cost

In CI, some test classes are instant while others pay image pulls, container startup, migrations, or broker assignments. Instead of choosing **all real** or **all mock**, build an **evidence portfolio**.

| Stage / Test Group | Core Claim | Runtime | PASS Condition |
| --- | --- | --- | --- |
| **Architecture** | Module APIs / allowed dependencies | JVM, no Docker | `ApplicationModules.verify()` succeeds |
| **Fast module/unit** | Domain rules, internal events, input validation | JVM/Spring, mock ports as appropriate | Assertions on expected outputs/side effects |
| **DB integration** | SQL dialects, migrations, constraints, transactions | PostgreSQL Testcontainer | Real SQL, rows/constraints/commits valid |
| **Broker integration** | Topics/keys/payloads/consumers | Kafka/RabbitMQ Testcontainer | Consumer/probe observes expected records |
| **Cross-resource recovery** | Outbox/registry/retries/idempotency | DB + broker + real handlers | Final state right after failure/retry |
| **Provider contract** | External service API | Controlled contract stub/sandbox | Request/response matches contract version |

### Selecting Suites Based on Change Risk

- Pure domain logic changes: **fast tests and architecture** must run; DB/broker suites can run in shared policy stages.
- SQL/migration/transaction changes: **DB integration** is mandatory evidence.
- Kafka routing/serializer/externalization changes: **broker integration** is mandatory evidence.
- Retry/outbox and idempotency changes: **cross-resource recovery** is mandatory evidence.
- HTTP adapter changes: **client contract** is mandatory evidence; add provider sandbox checks if provider behavior itself is at risk.

**Never auto-skip a mandatory stage** merely because Docker is absent. CI must fail when it cannot produce the evidence a change requires. Locally, you may run the Docker-free fast suite and leave optional integration skipped/unselected, provided reporting clearly states **integration evidence was not collected**.

### Cost and Stability

- Spring-managed `@Bean @ServiceConnection` can reuse containers via `ApplicationContext` caching; still clean up data by test ID.
- Never place PostgreSQL/Kafka Testcontainers into a base class shared by all unit tests.
- Pin container image tags; runners need a Docker-compatible runtime with sufficient CPU/RAM.
- Never enable experimental `withReuse(true)` across CI jobs to "save time" at the cost of unreproducible state.
- For async events/brokers, wait with bounded predicates instead of arbitrary `Thread.sleep`.
- Measure container starts, p50/p95 job duration, and flaky/retry rates **alongside** claim coverage rather than chasing raw speed alone.

### Independent Architecture Test

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void moduleDependenciesRemainValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the real Spring Boot application class. This test does not prove databases/brokers work, and database/broker tests do not replace module structural verification.

## 10. Review Workflow, Practice Exercises, and References

### Checklist: "Does the Real Dependency Add Evidence?"

- [ ] The test states a **falsifiable claim**, not merely "runs integration."
- [ ] Identified the exact failure mode and an oracle that fails when the defect occurs.
- [ ] Real dependencies **sit directly on the execution path** from stimulus to observation.
- [ ] For SQL/schema/transaction claims, repository, datasource, and database are **real**.
- [ ] For Kafka delivery claims, a **record actually traversed the broker** with specific key/topic/payload.
- [ ] For downstream consumer claims, the production consumer ran and final state was checked.
- [ ] For HTTP mapping claims, the production adapter/client sent requests to an observable server.
- [ ] Stubbed external providers are **never reported as real provider verification**.
- [ ] `@MockitoBean` replaces only ports outside the claim, never hiding beans under evaluation.
- [ ] `@ApplicationModuleTest` sits in the right module package with the right bootstrap mode.
- [ ] Assertions filter by unique `orderId`/`eventId`, avoiding reading other tests' state.
- [ ] For async events, tests wait on committed DB / consumer state rather than the input event.
- [ ] Committed data cleanup and late-retry handling are in place.
- [ ] Architecture test `ApplicationModules.verify()` stays Docker-independent.
- [ ] CI reports confirm **required integration tests actually executed**, not merely discovered/skipped.
- [ ] Performed at least one safe **negative control** check on key claims.

### Practice Exercises

1. **Writing an evidence sheet:** For the claim "`shipping_requests.order_id` is unique," list the failure mode, stimulus, real dependencies, and assertion.
2. **Choosing mocks:** A test selects a carrier from input without touching SQL. Do you need PostgreSQL? Identify the fastest oracle.
3. **Missing evidence:** A `verify(repository).save(any())` test passes. Why doesn't it prove migrations?
4. **Real database:** Alter `ShippingProjection.find(id)` to drop the ID filter. How could E2 falsely pass? How do you catch it?
5. **CHECK constraint:** Remove `CHECK(status ...)` from the migration **on a scratch branch**. Which test in Section 4 must turn red?
6. **Kafka transport:** Why do `send(...).get(...)` and `consumer.poll(...)` provide stronger evidence than `verify(kafkaTemplate).send(...)`?
7. **Kafka module path:** Section 5's test constructs the producer record directly. What is still missing to prove Spring Modulith `@Externalized` works?
8. **HTTP:** Does a local `HttpServer` prove the production carrier provider returns valid JSON? What test tier comes next?
9. **Async listeners:** Once `Scenario` sees `OrderPaid`, is the shipping DB commit guaranteed? Which predicate should you wait on?
10. **Cross-resource:** DB commits successfully yet the Kafka producer fails. Which S2/S3/S5 tests detect and verify recovery?
11. **Isolation:** Two tests share a PostgreSQL container; one runs full-table `DELETE FROM shipping_requests`. Why can the other test time out?
12. **Quality gate:** A PR changes only the Kafka serializer, yet CI runs only Mockito and PostgreSQL tests. Which claim is unprotected?
13. **Negative control:** Change the Kafka key to another UUID and run the consumer probe. Which oracle must turn red and why?
14. **Architecture:** `Shipping` imports `order.internal.*`, yet all DB/Kafka tests pass. Which check is missing?

**Guidance:** (1) duplicate INSERT / `PRIMARY KEY`; (2) domain/mock; (3) no SQL executed; (4) correlation ID; (5) insert `GARBAGE`; (6) producer ack + broker consumer; (7) trigger production adapter/externalizer; (8) provider sandbox/contract; (9) `forStateChange` with `READY`; (10) layered DB/broker/recovery tests; (11) out-of-scope cleanup; (12) S3; (13) key/event ID match; (14) `ApplicationModules.verify()`.

### Official References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): module bootstrap scope, `@ApplicationModuleTest`, `Scenario`, and mocking out-of-module dependencies.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, event publication registry, and externalization.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, Spring-managed PostgreSQL/Kafka containers, and lifecycles.
- [Testcontainers Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL container/JDBC and compatible dependencies.
- [Testcontainers Java — Kafka Module](https://java.testcontainers.org/modules/kafka/): Kafka container, bootstrap servers, and `testcontainers-kafka` artifact.
- [Testcontainers Java — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `@Container`, and lifecycle.
- [Spring Framework — @MockitoBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): replacing/providing mock beans per test scope.
- [Spring Framework — TestContext Cache](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context reuse and effects on container lifecycles.
- [Spring Kafka — Serialization](https://docs.spring.io/spring-kafka/reference/kafka/serdes.html): record serializers/deserializers.
- [Apache Kafka — Producer and Consumer APIs](https://kafka.apache.org/documentation/#producerapi): producer acknowledgments, consumer groups, and offsets.

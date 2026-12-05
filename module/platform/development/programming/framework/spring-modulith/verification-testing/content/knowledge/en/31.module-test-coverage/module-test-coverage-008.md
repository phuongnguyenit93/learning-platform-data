# External Event Contract Coverage in Spring Modulith

## 1. Defining Coverage at the **System Boundary**, Not Confusing It with Internal Events

In the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the goal is not achieving an arbitrary percentage of executed lines of code, but verifying contracts between **business modules** and **external systems**. Following the module's direction, we still use `ApplicationModules` to guard dependencies, `@ApplicationModuleTest` to verify behavior, plus event/DB/integration testing and CI quality gates. This lesson specifically focuses on **external event contract coverage**: do partners receive the right message, on the right route, in the right version, and handle duplicate or failed deliveries safely?

Three milestones are commonly conflated:

```mermaid
flowchart LR
    A[OrderService: publish Spring event] --> B[Spring Modulith externalization]
    B --> C[Kafka / AMQP / JMS]
    C --> D[External consumer]
    A -. PublishedEvents observes .-> E[Module test]
    B -. Selection / mapping / routing test .-> F[Contract test]
    C -. Broker integration test .-> G[Integration test]
    D -. Consumer compatibility / idempotency .-> H[Consumer contract test]
```

| Test Evidence | Permitted Conclusion | **Cannot** Be Concluded Yet |
| --- | --- | --- |
| `PublishedEvents` contains `OrderPaid` | The module **published an internal Spring event** | Whether a Kafka record exists, JSON is right, or consumer processed it |
| `EventExternalizationConfiguration.supports/map/determineTarget` passes | **Selection – mapping – routing** rules work on the JVM | Whether the broker actually received the record |
| Jackson serializes payload to schema-compliant JSON | DTO and serializer **configured in the test** produce the wire shape | Whether the broker adapter's real serializer and headers match |
| Kafka/AMQP integration test reads a real record | Message appeared on the right topic/queue in the test environment | Whether downstream business logic committed successfully |
| Consumer contract test with matching fixture | Consumer parses/validates properly and reacts per contract | Idempotency across restarts if using only in-memory state |
| Publication registry/outbox recovery test | System has proof of persistence, completion/resubmission per config | *Exactly-once end-to-end* when providers have side effects |

**Design rule:** **Event published ≠ event externalized ≠ broker acknowledged ≠ consumer applied.** Each false equality requires its own test type. The lesson's `SPECIAL_NOTE` is empty; additional academic constraints must not be inferred.

## 2. Build a Contract Coverage Matrix Before Writing Assertions

Suppose the internal `OrderPaid` event of module `order` must be externalized as contract **`orders.paid.v1`**. Partners need an immutable event ID, `orderId` as the partition key so events for the same order hit the same Kafka partition, amount in **minor units** (never `double`), currency code, UTC timestamp, and schema version.

| Contract Branch | Positive Test | Negative / Contract-Breaking Test |
| --- | --- | --- |
| **Selection** | `OrderPaid` is selected for externalization | Internal `OrderPreviewed` is not selected |
| **Mapping** | Internal event maps to DTO `OrderPaidV1` | Corrupt `amountMinor`, drop `eventId`, or leak sensitive fields |
| **Routing** | Target `orders.paid.v1`, key = `orderId` | Wrong topic target, key is random event ID |
| **Headers** | `eventType`, `schemaVersion` consistent | Missing header or mismatching payload |
| **Schema/wire** | Stable JSON field names, integer types, ISO instant | Missing required field, unsupported version, number turned into string |
| **Producer publication** | One business command → one event with matching ID/payload | Validation/DB failure still emits or duplicates payload |
| **Transaction** | Commit triggers externalizer; rollback pushes no broker record | Confusing `PublishedEvents` with broker delivery |
| **Delivery/retry** | Broker unavailable → proper tracking/retry mechanism | Message lost, duplicate delivery mishandled |
| **Consumer compatibility** | Accepts v1 fixture, tolerates additive fields without semantic drift | Rejects wrong version or payload missing required data |
| **Idempotency** | Re-delivering same `eventId` creates no new side effect | Replay after restart double-charges |

For outbound events, **the contract is effectively the system's public API**: changing event type names, field names, or keys can break downstream consumers even while internal Java modules stay green. Coverage must be tracked *per event version*, not solely by JUnit method names.

### Concrete Contract Used in This Lesson

```json
{
  "schemaVersion": 1,
  "eventId": "1555ac1a-8f8c-4589-ab63-e21f0dd948cb",
  "orderId": "2f8cfe02-7542-42e1-a408-99501dffec90",
  "amountMinor": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

The contract assumes **Kafka topic = `orders.paid.v1`**, message key = `orderId`, headers `schemaVersion=1` and `eventType=order.paid`. This is a **design convention for this lesson**, not a default convention Spring Modulith generates automatically for every event.

## 3. Separate Domain Events from External DTOs and Declare Routing

Examples use **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, JUnit Jupiter 5** and compatible BOMs. Real Kafka requires Spring Kafka, broker configuration, and adapters; initial unit/contract tests do not boot Kafka.

```text
src/main/java/com/example/shop/
  ShopApplication.java
  order/
    OrderPaid.java                   # internal domain event
    OrderPaidV1.java                 # public wire payload
    OrderExternalizationConfig.java # selection, mapping, headers, key
    OrderService.java               # business logic publishing event
src/test/java/com/example/shop/
  order/
    OrderExternalizationContractTests.java
    OrderEventModuleTests.java
    OrderPaidWireContractTests.java
  ModuleArchitectureTests.java
```

In a Maven project already configured with Spring Boot and Modulith dependency management, core dependencies are:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-api</artifactId>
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
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

Add the matching adapter **when running broker integration**: `spring-modulith-events-kafka` (Kafka), `spring-modulith-events-amqp` (AMQP), `spring-modulith-events-jms`, or `spring-modulith-events-messaging`. Merely declaring API annotations/configurations **does not connect a broker automatically**; each adapter carries its own dependencies and semantics. In Spring Modulith 1.4, Kafka uses the logical routing target as the **topic** and the key as the **record key**; AMQP uses the logical key as the **routing key**, not a Kafka partition key.

`src/main/java/com/example/shop/ShopApplication.java`:

```java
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

### Domain event: public annotation marking externalization

`src/main/java/com/example/shop/order/OrderPaid.java`:

```java
package com.example.shop.order;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.paid.v1")
public record OrderPaid(
        UUID eventId,
        UUID orderId,
        long amountMinor,
        String currency,
        Instant occurredAt) {
}
```

`@Externalized` marks types eligible for externalization; here we pick a **fixed logical topic**. The original record carries Java domain types `Instant`/`UUID`, while the wire DTO uses stable wire types/fields. **Never assume** that because a domain event carries the annotation, emitted JSON automatically matches the expected schema.

### Wire payload: intentionally versioned DTO

`src/main/java/com/example/shop/order/OrderPaidV1.java`:

```java
package com.example.shop.order;

public record OrderPaidV1(
        int schemaVersion,
        String eventId,
        String orderId,
        long amountMinor,
        String currency,
        String occurredAt) {

    public static OrderPaidV1 from(OrderPaid event) {
        return new OrderPaidV1(
                1,
                event.eventId().toString(),
                event.orderId().toString(),
                event.amountMinor(),
                event.currency(),
                event.occurredAt().toString());
    }
}
```

Do not put addresses, tokens, or sensitive payment credentials into the payload simply because the domain object holds them. If PII is needed, enforce minimal contracts, access controls, retention policies, and compliance appropriate to the data class.

### Externalization config: select, map, attach headers, route key

`src/main/java/com/example/shop/order/OrderExternalizationConfig.java`:

```java
package com.example.shop.order;

import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;

@Configuration(proxyBeanMethods = false)
public class OrderExternalizationConfig {

    @Bean
    EventExternalizationConfiguration externalizationConfiguration() {
        return config();
    }

    public static EventExternalizationConfiguration config() {
        return EventExternalizationConfiguration.externalizing()
                .select(EventExternalizationConfiguration
                        .annotatedAsExternalized())
                .mapping(OrderPaid.class, OrderPaidV1::from)
                .headers(OrderPaid.class, event ->
                        Map.of("eventType", "order.paid",
                               "schemaVersion", "1"))
                .routeKey(OrderPaid.class,
                        event -> event.orderId().toString())
                .build();
    }
}
```

The 1.4 API above distinguishes: `select(...)` checks annotations, `mapping(...)` builds the wire payload, `headers(...)` supplies metadata, and `routeKey(...)` resolves dynamic keys. **Routing still uses the original event** when mapping is configured, unless `routeMapped()` is explicitly enabled. With custom selection, actively guard scope: for instance, `select(annotatedAsExternalized())` **does not automatically keep default base-package filtering**. Test both selected and excluded types.

## 4. Contract Unit Tests: **Selection, Mapping, Topic, Key, and Headers**

At this layer, **no Spring context, Kafka, database, or Mockito is needed**. We verify the externalization configuration directly as a **pure contract**. Benefit: a refactor altering topic/key/payload fails in milliseconds before reaching expensive integration tests.

`src/test/java/com/example/shop/order/OrderExternalizationContractTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.events.EventExternalizationConfiguration;
import org.springframework.modulith.events.RoutingTarget;

@Tag("contract")
@Tag("external-event")
@DisplayName("OrderPaid outbound externalization contract")
class OrderExternalizationContractTests {

    private final EventExternalizationConfiguration config =
            OrderExternalizationConfig.config();

    private final UUID orderId =
            UUID.fromString("2f8cfe02-7542-42e1-a408-99501dffec90");

    private final UUID eventId =
            UUID.fromString("1555ac1a-8f8c-4589-ab63-e21f0dd948cb");

    private final OrderPaid sample = new OrderPaid(
            eventId,
            orderId,
            125_000L,
            "VND",
            Instant.parse("2026-11-26T02:00:00Z"));

    @Test
    void onlyExplicitlyExternalizedEventsAreSelected() {
        assertThat(config.supports(sample)).isTrue();
        assertThat(config.supports(
                new InternalOrderPreview(orderId))).isFalse();
    }

    @Test
    void mapsDomainEventToStablePublicV1Payload() {
        assertThat(config.map(sample))
                .isEqualTo(new OrderPaidV1(
                        1,
                        eventId.toString(),
                        orderId.toString(),
                        125_000L,
                        "VND",
                        "2026-11-26T02:00:00Z"));
    }

    @Test
    void routesByOrderIdToVersionedTopic() {
        RoutingTarget routing = config.determineTarget(sample);

        assertThat(routing.getTarget()).isEqualTo("orders.paid.v1");
        assertThat(routing.getKey()).isEqualTo(orderId.toString());
        assertThat(routing.getKey()).isNotEqualTo(eventId.toString());
    }

    @Test
    void exposesContractHeaders() {
        assertThat(config.getHeadersFor(sample))
                .containsEntry("eventType", "order.paid")
                .containsEntry("schemaVersion", "1");
    }

    // Internal type, not annotated with @Externalized.
    record InternalOrderPreview(UUID orderId) {}
}
```

**What to observe when intentionally breaking things?**

- Remove `@Externalized` from `OrderPaid` → selection testcase must turn **red**.
- Change `OrderPaidV1.from(...)` to `amountMinor / 100` → mapper test must turn **red**.
- Replace `orders.paid.v1` with `orders.paid.v2` before contract migration → topic test turns **red**.
- Use `eventId` instead of `orderId` as routing key → key test turns **red**.
- Remove version header → headers test turns **red**.

The test does not pretend “Kafka delivered successfully”; it only proves what values will be **handed to the externalization adapter** when an event is selected and dispatch fires. Verifying real Kafka records is section 7's responsibility.

### Two Common Pitfalls in Custom Configuration

**Pitfall 1 — selecting too broadly:** `.select(annotatedAsExternalized())` can pick up annotated events in packages outside default application-base boundaries if they fall within observed scope. If a strict allowlist is needed, add a predicate/package filter or enumerate explicit event types, backed by unit tests confirming **no internal/sensitive events are externalized**.

**Pitfall 2 — unintentionally routing by mapped object:** Spring Modulith resolves routing from the **original event** by default even when mapping is configured. If `routeMapped()` is enabled, routing tests must reflect the new mapped object type. Never change mapping and assume topic/key stay unchanged.

## 5. Wire Schema: JSON, Versioning, Compatibility, and Safe Payloads

Java-level contracts are insufficient: a non-JVM consumer sees **bytes and headers**, not a Java `record`. JSON tests must lock down field names, numeric types, date formats, schema versions, and compatibility rules.

### Golden-shape test with Jackson

`src/test/java/com/example/shop/order/OrderPaidWireContractTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("contract")
@Tag("external-event")
class OrderPaidWireContractTests {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void v1HasRequiredFieldsAndWireTypes() throws Exception {
        var original = new OrderPaid(
                UUID.fromString("1555ac1a-8f8c-4589-ab63-e21f0dd948cb"),
                UUID.fromString("2f8cfe02-7542-42e1-a408-99501dffec90"),
                125_000L, "VND",
                Instant.parse("2026-11-26T02:00:00Z"));

        OrderPaidV1 payload = OrderPaidV1.from(original);
        JsonNode json = mapper.readTree(
                mapper.writeValueAsBytes(payload));

        assertThat(json.size()).isEqualTo(6);
        assertThat(json.get("schemaVersion").intValue()).isEqualTo(1);
        assertThat(json.get("eventId").asText())
                .isEqualTo(original.eventId().toString());
        assertThat(json.get("orderId").asText())
                .isEqualTo(original.orderId().toString());
        assertThat(json.get("amountMinor").isIntegralNumber()).isTrue();
        assertThat(json.get("amountMinor").longValue())
                .isEqualTo(125_000L);
        assertThat(json.get("currency").asText()).isEqualTo("VND");
        assertThat(json.get("occurredAt").asText())
                .isEqualTo("2026-11-26T02:00:00Z");
        assertThat(json.has("creditCardNumber")).isFalse();
        assertThat(json.has("password")).isFalse();
    }

    @Test
    void malformedJsonDoesNotSilentlyPassVerification() {
        assertThatThrownBy(() -> mapper.readTree("{broken"))
                .isInstanceOf(
                        com.fasterxml.jackson.core.JsonProcessingException.class);
    }
}
```

The Jackson test above deliberately uses a DTO with `String occurredAt` and `String UUID`, avoiding extra serialization module config for `Instant`. It proves **wire shape using the `ObjectMapper` declared in the test**, without guaranteeing the Kafka adapter uses the same serializer or header/byte encoding settings. Broker testing must **read actual payload bytes from the broker** and check the schema.

### Evolution rules for v1

| Proposed Change | Compatible? | Mandatory Test |
| --- | --- | --- |
| Add optional field that v1 consumers can ignore | Can be **backward compatible**, depending on reader policy | Consumer reads fixture with extra field |
| Change `amountMinor` from integer to decimal/string | Potentially breaking | Golden JSON type and consumer parse test |
| Change Kafka key from `orderId` to `eventId` | Breaking for partition/order semantics | Route-key test and broker record test |
| Remove `currency` | Breaking if consumers require it | Missing-required-field rejection |
| Change topic `orders.paid.v1` to `orders.paid.v2` | New contract/channel, requires migration | Both contract versions during transition |
| Change `occurredAt` to unstable timezone | Can break time parsing/comparison | ISO-8601/UTC parse assertion |

**Jackson warning:** Java records can deserialize **missing fields** as `null` or primitive defaults depending on configuration. Never treat `readValue(...)` returning without exception as proof of a valid payload. Consumers must **validate required fields and `schemaVersion` after deserialization**. Likewise, allowing unknown fields must be chosen explicitly according to each version's compatibility policy.

**Do not assume exactly-once:** `eventId` is an **idempotency identifier**, not a guarantee the broker delivers events once. Tests must simulate duplicate delivery with the same ID as well as distinct IDs for the same order, matching agreed semantic contracts.

## 6. Producer `@ApplicationModuleTest`: Verifying **Event Origin** and Transactions

Contract tests in sections 4–5 guard transformation and routing, yet cannot tell if business logic actually emits `OrderPaid`. Here we use **real JDBC/H2** to verify a state change and domain event sharing the same ID; this still does not replace Kafka record verification.

### Service publishing event inside a transaction

`src/test/resources/schema.sql`:

```sql
CREATE TABLE paid_orders (
    order_id UUID PRIMARY KEY,
    amount_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL
);
```

In this test example, embedded H2 initializes from `schema.sql` via Spring Boot SQL initialization. If the project uses Flyway/Liquibase, **do not run a duplicate table creation mechanism**. This file is for tests only; production needs proper migrations.

`src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public OrderService(JdbcTemplate jdbc,
                        ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @Transactional
    public OrderPaid recordPayment(
            UUID orderId, long amountMinor, String currency) {

        if (orderId == null || amountMinor <= 0
                || currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }

        jdbc.update("""
                INSERT INTO paid_orders(order_id, amount_minor, currency)
                VALUES (?, ?, ?)
                """, orderId, amountMinor, currency);

        OrderPaid domainEvent = new OrderPaid(
                UUID.randomUUID(),
                orderId,
                amountMinor,
                currency,
                Instant.now());
        publisher.publishEvent(domainEvent);
        return domainEvent;
    }
}
```

This is an illustrative use case: `eventId` is generated **once for a specific payment acceptance** and kept on the domain event. When re-publishing the same publication from the registry, reuse the **same `eventId`** instead of generating a new one per attempt. If an entire command is re-sent, unique `order_id` constraints and command idempotency policy must be designed explicitly (e.g., returning persisted state), rather than relying on a random `eventId` on the first call.

### JUnit module test: commit, rollback, validation

`src/test/java/com/example/shop/order/OrderEventModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.junit.jupiter.api.Assertions.assertAll;

import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Tag("module")
@Tag("external-event")
@ApplicationModuleTest
@TestPropertySource(properties =
        "spring.modulith.events.externalization.enabled=false")
class OrderEventModuleTests {

    @Autowired OrderService orders;
    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactions;

    @Test
    void successfulPaymentPublishesOneEventWithConsistentPayload(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();

        try {
            OrderPaid actual = orders.recordPayment(
                    orderId, 125_000L, "VND");

            Long stored = jdbc.queryForObject(
                    "SELECT amount_minor FROM paid_orders WHERE order_id = ?",
                    Long.class, orderId);

            assertAll("DB and domain event for the same payment",
                () -> assertThat(stored).isEqualTo(125_000L),
                () -> assertThat(events.ofType(OrderPaid.class)
                        .matching(OrderPaid::orderId, orderId))
                        .singleElement()
                        .satisfies(event -> assertAll(
                            () -> assertThat(event.eventId())
                                    .isEqualTo(actual.eventId()),
                            () -> assertThat(event.amountMinor())
                                    .isEqualTo(125_000L),
                            () -> assertThat(event.currency())
                                    .isEqualTo("VND")
                        ))
            );
        } finally {
            clean(orderId);
        }
    }

    @Test
    void invalidPaymentDoesNotWriteOrPublish(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.recordPayment(orderId, 0, "VND"))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_PAYMENT");

        assertThat(countRows(orderId)).isZero();
        assertThat(events.ofType(OrderPaid.class)
                .matching(OrderPaid::orderId, orderId)).isEmpty();
    }

    @Test
    void outerRollbackRemovesRow_evenIfEventWasPublished(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        var tx = new TransactionTemplate(transactions);

        try {
            tx.executeWithoutResult(status -> {
                orders.recordPayment(orderId, 125_000L, "VND");
                status.setRollbackOnly();
            });

            assertThat(countRows(orderId)).isZero();

            // PublishedEvents verifies the source Spring event,
            // does NOT assert the broker received the record.
            assertThat(events.ofType(OrderPaid.class)
                    .matching(OrderPaid::orderId, orderId))
                    .hasSize(1);
        } finally {
            clean(orderId);
        }
    }

    private int countRows(UUID id) {
        Integer result = jdbc.queryForObject(
                "SELECT COUNT(*) FROM paid_orders WHERE order_id = ?",
                Integer.class, id);
        return result.intValue();
    }

    private void clean(UUID id) {
        jdbc.update("DELETE FROM paid_orders WHERE order_id = ?", id);
    }
}
```

**Reading results accurately:** `recordPayment(...)` runs in a real transaction (managed by Spring proxy), while the test method **does not** open `@Transactional` itself, so subsequent queries observe state **after the service/outer transaction finishes**. In the rollback case, `PublishedEvents` still sees the source event published prior to rollback; the real externalizer operates **after commit** via event listeners, and this test deliberately **disables externalization**. Thus you **must not** infer “Kafka has no record” from this module test alone—verify at the broker layer.

### Changes That Must Turn the Test Red

| Experimental Mutation | Assertion Expected to Fail |
| --- | --- |
| Remove `publisher.publishEvent(...)` | Domain event cardinality |
| Publish `amountMinor + 1` | Event payload amount |
| Remove `jdbc.update(INSERT...)` | Database row assertion |
| Remove `@Transactional` from service | Outer template rollback still protects DB via outer tx; **insufficient alone to prove the annotation** |
| Remove `status.setRollbackOnly()` | Rollback testcase turns red because row remains in DB |

To prove the service's own `@Transactional` annotation is necessary, add a testcase that **inserts then throws an unchecked exception inside the service** and verifies rollback **without an outer transaction**. The outer rollback test here proves *transaction participation and rollback per contract*, not annotation placement on its own.

## 7. Broker Integration: Verifying **Real Records** Instead of Trusting `PublishedEvents`

When running Kafka, Spring Modulith 1.4 needs `spring-modulith-events-kafka`, `spring-kafka` (if not already present transitively), and `spring-kafka-test` in test scope. The broker can use `@EmbeddedKafka` or Kafka Testcontainers. The goal is verifying **topic, key, payload bytes, headers, and post-commit timing** on the broker record itself.

Add to a POM with a compatible BOM:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-kafka</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka-test</artifactId>
    <scope>test</scope>
</dependency>
```

Minimal integration test example for **Spring Kafka 3.3**, run separately from section 6 module tests:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import com.example.shop.order.OrderPaid;
import com.example.shop.order.OrderService;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.DefaultKafkaConsumerFactory;
import org.springframework.kafka.test.EmbeddedKafkaBroker;
import org.springframework.kafka.test.context.EmbeddedKafka;
import org.springframework.kafka.test.utils.KafkaTestUtils;

@Tag("integration")
@Tag("external-event")
@SpringBootTest(properties = {
    "spring.modulith.events.externalization.enabled=true",
    "spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer",
    "spring.kafka.producer.value-serializer=org.springframework.kafka.support.serializer.JsonSerializer",
    "spring.kafka.producer.properties.spring.json.add.type.headers=false"
})
@EmbeddedKafka(
    partitions = 1,
    topics = "orders.paid.v1",
    bootstrapServersProperty = "spring.kafka.bootstrap-servers"
)
class OrderPaidKafkaIT {

    @Autowired OrderService orders;
    @Autowired JdbcTemplate jdbc;
    @Autowired EmbeddedKafkaBroker broker;

    @Test
    void commitProducesCorrectWireMessage() throws Exception {
        UUID orderId = UUID.randomUUID();
        var consumerProps = KafkaTestUtils.consumerProps(
                "contract-" + UUID.randomUUID(), "false", broker);
        consumerProps.put(
                ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

        var factory = new DefaultKafkaConsumerFactory<>(
                consumerProps,
                new StringDeserializer(),
                new StringDeserializer());

        try (Consumer<String, String> consumer =
                factory.createConsumer()) {

            broker.consumeFromAnEmbeddedTopic(
                    consumer, "orders.paid.v1");

            OrderPaid domain = orders.recordPayment(
                    orderId, 125_000L, "VND");

            var record = KafkaTestUtils.getSingleRecord(
                    consumer, "orders.paid.v1",
                    Duration.ofSeconds(10));
            var json = new ObjectMapper().readTree(record.value());

            assertThat(record.topic()).isEqualTo("orders.paid.v1");
            assertThat(record.key()).isEqualTo(orderId.toString());
            assertThat(json.get("eventId").asText())
                    .isEqualTo(domain.eventId().toString());
            assertThat(json.get("schemaVersion").intValue())
                    .isEqualTo(1);
            assertThat(json.get("amountMinor").longValue())
                    .isEqualTo(125_000L);
            assertThat(json.get("currency").asText()).isEqualTo("VND");

            var versionHeader =
                    record.headers().lastHeader("schemaVersion");
            assertThat(versionHeader).isNotNull();
            assertThat(new String(versionHeader.value(),
                    StandardCharsets.UTF_8)).isEqualTo("1");
        } finally {
            jdbc.update(
                    "DELETE FROM paid_orders WHERE order_id = ?", orderId);
        }
    }
}
```

**Conditions for integrating into a real project:** Compatible Spring Boot 3.4/3.5 and Spring Kafka 3.3, proper producer JSON serializer, section 3 annotations/config beans inside component scan, `spring-kafka-test` available, H2 schema initialized, and no competing broker overriding bootstrap properties. Verifying real headers may require adjusting converters/serializers if the system customizes header mapping. The example above **was not executed while authoring this lesson** and must be verified via build/CI at implementation time, not treated as pre-verified broker proof.

For suites sharing topics/brokers or running in parallel, `getSingleRecord(...)` can pick up records from other testcases. **Isolate brokers/topics or group offsets**, or consume and filter records by **eventId**; never use `Thread.sleep(...)` and grab an arbitrary record. When asserting **no record appears on rollback**, use a bounded observation window filtering by ID rather than claiming “never appears” from a brief poll.

**This broker layer still does not verify downstream business consumers.** It only proves a producer record can be read from Kafka under the tested configuration. Consumer contracts and idempotency belong to section 8.

## 8. Inbound Contract: Validation, Compatibility, and **Duplicate Event** Handling

External event contract coverage does not stop at **outbound producers**. If the application also receives events from other systems, the receiving module must prove it **reads v1**, rejects corrupted/unsupported data, and avoids repeating business side effects when the broker redelivers the same event.

Suppose the shop consumes topic `payments.captured.v1` to reconcile captured payments. This is a **different inbound contract** from `orders.paid.v1` earlier:

`src/main/java/com/example/shop/order/inbound/PaymentCapturedV1.java`:

```java
package com.example.shop.order.inbound;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

// v1 convention: consumer allows new fields from upstream,
// yet always validates required fields in the handler.
@JsonIgnoreProperties(ignoreUnknown = true)
public record PaymentCapturedV1(
        int schemaVersion,
        String eventId,
        String orderId,
        long amountMinor,
        String currency) {
}
```

**Contract protection:** Unknown fields are ignored to support additive changes under v1 conventions. That does not mean Jackson rejects missing required fields: primitives default to `0` and references to `null`. Validation must execute at the ingestion boundary before creating side effects.

### Core handler unit-testable without a broker

`src/main/java/com/example/shop/order/inbound/PaymentCapturedHandler.java`:

```java
package com.example.shop.order.inbound;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class PaymentCapturedHandler {

    private final Set<UUID> processed = ConcurrentHashMap.newKeySet();
    private final ConcurrentMap<UUID, Long> receivedMinor =
            new ConcurrentHashMap<>();

    public boolean handle(PaymentCapturedV1 event) {
        if (event == null || event.schemaVersion() != 1
                || event.eventId() == null
                || event.orderId() == null
                || event.amountMinor() <= 0
                || !"VND".equals(event.currency())) {
            throw new IllegalArgumentException(
                    "INVALID_PAYMENT_EVENT_CONTRACT");
        }

        UUID eventId = UUID.fromString(event.eventId());
        UUID orderId = UUID.fromString(event.orderId());

        // Demo: atomic Set.add() blocks duplicates within one JVM.
        if (!processed.add(eventId)) {
            return false;
        }

        receivedMinor.merge(orderId, event.amountMinor(), Long::sum);
        return true;
    }

    public long receivedMinor(UUID orderId) {
        return receivedMinor.getOrDefault(orderId, 0L);
    }
}
```

**Intentional limitation of this fake:** `ConcurrentHashMap` and `Set` **do not survive restarts**. Furthermore, adding the ID to the set and updating the amount is **not an atomic DB transaction**; if updating the amount fails after recording the ID, retries could swallow the event. Production requires a durable deduplication store and updating business state **in the same transaction**, backed by a unique constraint on event ID. This demo only proves duplicate classification logic within a single process.

### JUnit consumer contract test

`src/test/java/com/example/shop/order/inbound/PaymentCapturedContractTests.java`:

```java
package com.example.shop.order.inbound;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("contract")
@Tag("external-event")
class PaymentCapturedContractTests {

    private final ObjectMapper mapper = new ObjectMapper();
    private final PaymentCapturedHandler handler =
            new PaymentCapturedHandler();

    private final String eventId =
            "45f0b811-d35f-454a-adbe-266ce641ac7f";
    private final String orderId =
            "6a155d87-725d-436f-a802-559a013e6e50";

    @Test
    void acceptsV1WithAdditiveOptionalField() throws Exception {
        String raw = """
                {
                  "schemaVersion": 1,
                  "eventId": "45f0b811-d35f-454a-adbe-266ce641ac7f",
                  "orderId": "6a155d87-725d-436f-a802-559a013e6e50",
                  "amountMinor": 120000,
                  "currency": "VND",
                  "traceHint": "optional-new-field"
                }
                """;

        PaymentCapturedV1 decoded =
                mapper.readValue(raw, PaymentCapturedV1.class);

        assertThat(handler.handle(decoded)).isTrue();
        assertThat(handler.receivedMinor(UUID.fromString(orderId)))
                .isEqualTo(120_000L);
    }

    @Test
    void redeliveryOfSameEventDoesNotApplyAmountTwice() {
        var event = new PaymentCapturedV1(
                1, eventId, orderId, 120_000L, "VND");

        assertThat(handler.handle(event)).isTrue();
        assertThat(handler.handle(event)).isFalse();
        assertThat(handler.receivedMinor(UUID.fromString(orderId)))
                .isEqualTo(120_000L);
    }

    @Test
    void missingRequiredFieldAndUnsupportedVersionFail() {
        var missingCurrency = new PaymentCapturedV1(
                1, eventId, orderId, 1_000L, null);
        var version2 = new PaymentCapturedV1(
                2, eventId, orderId, 1_000L, "VND");

        assertThatThrownBy(() -> handler.handle(missingCurrency))
                .isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> handler.handle(version2))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
```

These tests instantiate a **fresh handler per test instance** (JUnit's default `PER_METHOD` lifecycle for plain classes here), avoiding leaking seen IDs across methods. Do not generalize this to `@ApplicationModuleTest`: Spring Modulith 1.4 uses its own test-instance lifecycle and the Spring context caches singleton beans, so module/integration tests must isolate fixtures and clean up explicitly.

### Inbound Kafka adapter

At the transport layer, an adapter can delegate parsed JSON to the handler:

```java
package com.example.shop.order.inbound;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentCapturedKafkaAdapter {

    private final ObjectMapper mapper;
    private final PaymentCapturedHandler handler;

    public PaymentCapturedKafkaAdapter(
            ObjectMapper mapper, PaymentCapturedHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "payments.captured.v1",
        groupId = "shop-order-payments"
    )
    public void receive(String json) throws JsonProcessingException {
        handler.handle(
                mapper.readValue(json, PaymentCapturedV1.class));
    }
}
```

**This is an optional adapter when a Kafka consumer configuration exists**, not a component needed in all unit/module tests. Broker tests should send raw messages containing v1 payloads to `payments.captured.v1` and observe side effects plus malformed payload handling via `DefaultErrorHandler`/DLQ per project policy. Never catch exceptions, `log.warn(...)`, and return normally: if a listener returns normally, the container may commit offsets even though the event was ignored.

**Boundary of responsibility:** Producer contract tests guard **messages the system emits**; consumer contract tests guard **messages the system accepts**. These two contracts may have different topics, owners, versions, and release schedules; never use a producer's internal DTO to replace fixtures owned by upstream.

## 9. Coverage for Broker Failures, Rollback, Publication Registry, and Replay

One passing Kafka integration test is not enough to declare reliable event delivery. Intentionally inject **failures at the exact right moments** and verify both transactions and completion records.

### Failure injection matrix at the externalization boundary

| Failure Point | What Must Be Observed | False Conclusion to Avoid |
| --- | --- | --- |
| Before creating domain event | No Spring event, no DB business record | “No Kafka record seen” solely due to missing producer |
| Transaction rollback **after publishing domain event** | DB business record rolls back, `AFTER_COMMIT` externalizer emits no record | `PublishedEvents` is empty (source event may actually have fired) |
| Kafka broker unavailable after commit | Incomplete publication saved/marked in **configured registry**, not silently lost | “Producer called KafkaTemplate so broker ACKed” |
| Broker stores record yet ACK to producer is lost | Retry **can** produce a duplicate with the same event ID | “At-least-once = exactly-once” |
| JSON fails to serialize | Externalization fails; incomplete publication/recovery policy explicit | Throwing, swallowing, and marking complete |
| Consumer receives same `eventId` again | Does not increment business side effects a second time | “Kafka offset committed so duplicates cannot happen” |
| Consumer encounters unsupported version | NACK/retry or DLQ as permanent error, with observability | Catching exception and returning success |
| Crash after business commit, before externalization | Registry/outbox holds recoverable record per active implementation | “Having `@Transactional` automatically re-sends after restart” |

### Spring Modulith 1.4 Event Publication Registry

With Spring Modulith 1.4, one way to enable a **persistent publication log** is adding the starter for your persistence technology, e.g., JDBC:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
```

This starter adds the JDBC event publication registry alongside Jackson serialization. It differs from `spring-boot-starter-jdbc` used for `JdbcTemplate` in section 6: **having a datasource does not enable the persistent event registry**. If you prefer the starter not to initialize the schema, manage the table via Flyway/Liquibase.

Sample test/production properties to verify per environment:

```properties
spring.modulith.events.externalization.enabled=true
spring.modulith.events.jdbc.schema-initialization.enabled=true
spring.modulith.events.republish-outstanding-events-on-restart=false
```

These properties belong to Spring Modulith **1.4**. With the JDBC registry, `schema-initialization.enabled=true` is only suitable when the framework should prepare the schema; production normally requires controlled migrations. `republish-outstanding-events-on-restart=false` expresses an explicit choice **not to auto-resubmit on startup**; in multi-instance systems, enabling auto-resubmission requires evaluating cross-instance contention and duplicate risk.

Spring Modulith 1.4 provides the `IncompleteEventPublications` bean to orchestrate **resubmitting** incomplete publications. Valid API call example:

```java
import java.time.Duration;
import org.springframework.modulith.events.IncompleteEventPublications;

// Used in an operational component/test harness with the bean injected.
void retryOldPublications(IncompleteEventPublications publications) {
    publications.resubmitIncompletePublicationsOlderThan(
            Duration.ofMinutes(1));
}
```

This is **not** a recovery verification test by itself, nor advice to call resubmit unconditionally on every request. For a trustworthy integration test, actively:

1. Initialize the JDBC registry and test broker using a **dedicated `eventId`**.
2. Inject a controlled broker failure **after the business transaction commits**; observe the matching publication remains **incomplete** in the persistence registry.
3. Restore the broker and trigger resubmission via the 1.4 API or configured operator mechanism.
4. Wait for the record to appear on the topic with the **same `eventId`, `orderId`, and schema version**; verify the publication is marked completed per completion mode (`UPDATE`, `DELETE`, or `ARCHIVE`).
5. Replay the existing record / simulate a lost ACK to confirm the consumer **never applies side effects twice**.
6. Clean up registry and business data by ID in test infrastructure; do not wipe entire tables shared across parallel suites.

**Version distinction:** Spring Modulith **2.x** documentation defines a detailed publication status lifecycle (`PUBLISHED`, `PROCESSING`, `FAILED`, `RESUBMITTED`). Never copy 2.x status names or `ResubmissionOptions` verbatim into 1.4 test code. For 1.4, consult the `IncompleteEventPublications` Javadoc and the pinned schema/registry version in your project.

### Testing rollback with a real broker

The test in section 6 **already proved DB rollback**. To prove the externalizer sends no record on rollback, write a **dedicated Kafka integration test**, creating an independent consumer prior to stimulus:

```text
GIVEN: consumer subscribed to topic, fresh eventId/orderId
WHEN : TransactionTemplate calls OrderService.recordPayment(...)
       then status.setRollbackOnly()
THEN : paid_orders has no row for orderId
       within a bounded wait window, no Kafka record
       carries that eventId/orderId
```

In this negative scenario, read from the broker and **filter by correlation ID**; unrelated records on the same topic must not fail the test. The test succeeds when the bounded observation window expires **without a matching message**, though it cannot prove a distributed system will “never” emit a message in the far future. That is the realistic testable boundary for rollback contracts.

### Ordering and keys

Kafka preserves ordering **within a single partition in the order written by the broker**. Setting the key to `orderId` routes events for the same order to the same partition when the producer uses an appropriate partitioner and topic setup, yet does **not** guarantee business ordering across async/retried listeners or multiple producers. If downstream relies on `OrderCreated → OrderPaid → OrderShipped` ordering, add `sequence`/version numbers or expected-state checks plus race integration tests; never assume matching keys guarantee end-to-end ordering.

## 10. CI Quality Gate, Red-Control, and External Contract Coverage Checklist

Boundary contract verification should be split into three targeted execution groups plus an **independent architecture gate**:

| Stage | Sample Tests | When Should It Fail? |
| --- | --- | --- |
| **Fast contract** | `OrderExternalizationContractTests`, `OrderPaidWireContractTests`, `PaymentCapturedContractTests` | Wrong topic/key/headers/shape/required fields, duplicate v1 applied twice |
| **Module behavior** | `OrderEventModuleTests` | Missing/wrong business event payload, wrong DB row, broken rollback |
| **Broker integration** | `OrderPaidKafkaIT` + recovery/inbound tests | Wrong Kafka bytes/route, lost record, unhandled error, unsafe replay |
| **Architecture** | `ApplicationModules.verify()` | Cycles, internal API coupling, `allowedDependencies` violations |

### Mandatory architecture test

`src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {
    @Test
    void publicModuleBoundariesAreRespected() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Spring Modulith verifies **module dependencies**; it **does not automatically know** consumer schemas, Kafka routing, or external contract versioning policies. Hence the architecture gate complements, **never replaces**, the contract gate.

### Gradle Kotlin DSL: running both fast and broker tests

In a Java build with JUnit Platform and the `test` source set:

```kotlin
import org.gradle.api.tasks.testing.Test

val externalContractTest by tasks.registering(Test::class) {
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform {
        includeTags("external-event & !integration")
    }
}

val externalBrokerTest by tasks.registering(Test::class) {
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform {
        includeTags("external-event & integration")
    }
}

val architectureTest by tasks.registering(Test::class) {
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform {
        includeTags("architecture")
    }
}

tasks.named("check") {
    dependsOn(externalContractTest, externalBrokerTest, architectureTest)
}
```

This is an **additive configuration snippet**, not a complete `build.gradle.kts`. The Java plugin's default `test` task still needs configuration per project policy to avoid re-running broker tests in fast jobs. For Maven Surefire/Failsafe, align both **tags and naming conventions**: `*Tests` typically runs under Surefire, `*IT` under Failsafe by default.

**Zero-test guard:** A green stage with **0 tests executed** proves zero coverage. CI must inspect JUnit XML/test counts and fail if an expected architecture/contract/broker stage runs zero tests. Retain logs on broker timeouts to distinguish **test unselected**, **event not externalized**, and **broker unavailable**.

### Contract-driven red-control

| Deliberate Mutation, Reverted Afterward | Assertion/CI That Must Turn Red |
| --- | --- |
| Remove `@Externalized` | Selection test |
| Change topic `orders.paid.v1` | Routing test, broker record test |
| Map `amountMinor / 100` | Payload mapper + wire + Kafka JSON |
| Use `eventId` as routing key | Routing test + Kafka key |
| Remove `publisher.publishEvent(...)` | Module event cardinality, Kafka record |
| Remove `TransactionTemplate.setRollbackOnly()` | Rollback DB/broker negative test |
| Bump `schemaVersion` to 2 when consumer supports v1 only | Consumer rejection test |
| Remove dedup check `processed.add(eventId)` | Duplicate-redelivery test |
| Mock broker always succeeding, skip recovery path | Recovery integration test must expose untested failures |

To prove these checks are **meaningful**, they must **turn red at the relevant assertion**, not merely fail context startup due to a missing dependency. Automated mutation testing can assist mapping/validation logic alongside broker fault injection, yet mutation scores or line coverage never replace the contract matrix.

### Verification Exercises

1. Create an internal event without `@Externalized` and confirm `supports(...)` returns `false`. Enable a broad package filter and analyze data-leak risk.
2. Bump the DTO to `schemaVersion=2` while keeping topic v1; write tests catching both header and payload mismatches.
3. Feed a v1 consumer a fixture with a new field, then one missing `currency`; prove additive fields can be accepted **while missing required fields are rejected**.
4. Remove `publishEvent(...)`, alter the mapper to emit the wrong amount, and change the routing key; test all three mutations to see **which test layer** catches each fault first.
5. Run a Kafka test with `@EmbeddedKafka`; read raw JSON/headers, verify required fields and key—never just `verify(kafkaTemplate).send(...)`.
6. Intentionally roll back after publishing the source event; verify empty DB and no matching record on the broker within the observation window, rather than inferring from `PublishedEvents`.
7. Using the JDBC registry, stop the broker to create an incomplete publication, restore, and resubmit; verify `eventId` stays unchanged.
8. Replay the same `eventId` to the consumer; upgrade the check from the in-memory fake to a dedup table with a unique constraint and real transaction, confirming safety across restarts.
9. Tag the dedicated architecture gate `@Tag("architecture")` and test importing `order.internal` from an external module. Why might the Kafka contract test still pass?

### Pre-Merge Checklist

| Question | Passing Criterion |
| --- | --- |
| Does the contract have an owner and version? | Topic/schema version named, fixtures saved in tests |
| Is producer externalization selected accurately? | Positive and negative selection tests |
| Is mapping safe? | Right fields/types, no sensitive data leaked |
| Are route/key/headers asserted? | Config tests and matching broker record checks |
| Does the wire schema have compatibility tests? | Unknown/additive acceptance and missing-required/version rejection |
| Is domain publication tested? | One business action → one event with right correlation ID |
| Is a real broker observed? | Bytes/topic/key read in integration test |
| Does rollback avoid outbound side effects? | Negative broker test scoped by transaction ID |
| Are retries/registry tested under real failures? | Failure, incomplete, recovery, completed per version |
| Is duplicate delivery safe? | Durable dedup/atomic business update in production |
| Are evidence tiers kept distinct? | Internal publish ≠ broker ACK ≠ consumer commit |
| Are architecture and contract gates mandatory? | Positive test count, failures block merge |

**Remember:** *External event contract coverage* measures protection at the system boundary: **which events are externalized, what wire bytes are sent, where they go, what consumers understand, and what happens under duplicate or failed deliveries**. `PublishedEvents` is a fast starting point, `EventExternalizationConfiguration` and JSON fixtures stabilize the contract, broker integration proves transport, and registry/idempotency/rollback tests prove reliability. A complete CI quality gate combines these layers with `ApplicationModules.verify()`; never collapse them into “event published, therefore external contract covered.”

### References

- [Spring Modulith 1.4 — Externalizing Events, Registry and PublishedEvents](https://docs.spring.io/spring-modulith/reference/1.4/events.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Module Structure Verification](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
- [Spring Modulith 1.4 API — EventExternalizationConfiguration](https://docs.spring.io/spring-modulith/docs/1.4.5/api/org/springframework/modulith/events/EventExternalizationConfiguration.html)
- [Spring Modulith 1.4 API — RoutingTarget](https://docs.spring.io/spring-modulith/docs/1.4.5/api/org/springframework/modulith/events/RoutingTarget.html)
- [Spring Modulith 1.4 API — @Externalized](https://docs.spring.io/spring-modulith/docs/1.4.5/api/org/springframework/modulith/events/Externalized.html)
- [Spring Modulith 1.4 API — IncompleteEventPublications](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/events/IncompleteEventPublications.html)
- [Spring Kafka 3.3 — Testing Applications, @EmbeddedKafka, KafkaTestUtils](https://docs.spring.io/spring-kafka/reference/3.3/testing.html)
- [Spring Boot — Kafka Integration Testing](https://docs.spring.io/spring-boot/reference/messaging/kafka.html)
- [Spring Framework — Transaction-Bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Jackson Databind — ObjectMapper](https://github.com/FasterXML/jackson-databind)

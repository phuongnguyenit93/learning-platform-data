# Testing the Contract of an Externalized Event

> **Practice Project — SPRING_MODULITH_VERIFICATION_TESTING.** Build a contract test suite for the `OrderPaid` event externalized by Spring Modulith to Apache Kafka. This exercise combines module boundary verification via `ApplicationModules`, module testing via `@ApplicationModuleTest`, transaction/DB testing with a real broker, and CI quality gates. The focus is **what external consumers actually observe**, rather than merely whether internal events were published.

A Spring Modulith application can save an order successfully, emit `OrderPaid`, and still send to the wrong Kafka topic, use the wrong message key, leak internal properties, or break JSON structure so downstream services cannot parse it. `PublishedEvents` sees only Spring application events, whereas an externalization contract covers at least **selection, mapping, routing, serialization, transactions, and resilience**. The project uses Java 17+, JUnit Jupiter, Spring Modulith, Spring Data JDBC/JdbcTemplate, and Kafka. The broker/serializer snippets below target **Spring Boot 3.x + Spring Kafka 3.x + Spring Modulith 1.4.x** using a compatible BOM. If choosing Spring Boot 4 / Spring Kafka 4, adapt configuration to the corresponding `JacksonJsonSerializer` API for that version.

## 1. Locking Down the Problem Statement and Acceptance Criteria Table

The `shop` system contains the `orders` module (managing payments), the `integration` module (defining how events are externalized), and an external consumer application `analytics`. When an order is paid, `orders` emits a domain event inside the DB write transaction; only when the commit succeeds does the system send the external message. The `analytics` service expects a stable contract:

| Contract Property | Committed Value | Verification Check |
| --- | --- | --- |
| Selected event | Only `OrderPaid` annotated with `@Externalized`; other internal events excluded | `EventExternalizationConfiguration.supports()` |
| Kafka topic | `orders.paid.v1` | `ConsumerRecord.topic()` |
| Kafka message key | `orderId` as a UUID string | `ConsumerRecord.key()` |
| Payload | JSON, `schemaVersion = 1`, `eventId`, `orderId`, `occurredAt`, `amount`, `currency` | Read JSON from Kafka, verify all fields/types |
| Forbidden field | `internalNote` absent from wire payload | Assert JSON does not contain this key |
| Transaction | Sent on commit, not sent on rollback | Test DB + broker on both branches |
| Retry | Failed publications are tracked and retried; consumers handle duplicates | Inspect registry and idempotency |

**Deliverables to submit:** producer/config/DTO source code, broker-independent selection–mapping–routing test suite, Kafka integration consumption test, rollback test, module boundary verification, and CI configuration. The exercise passes when mutating topic, key, fields, or the `AFTER_COMMIT` phase makes at least one test fail. Never treat a green `PublishedEvents` assertion as completing the contract.

## 2. Setting Up Module Structure and Test Infrastructure

A proposed layout (these paths are **implementation targets for the learner's project**, not files created by this document):

```text
src/main/java/com/acme/shop/
  ShopApplication.java                  # @SpringBootApplication + @EnableAsync
  orders/
    OrderPaid.java                       # public domain event
    PaymentService.java                  # @Transactional: persist + publish
  integration/
    OrderPaidV1.java                     # public JSON contract
    EventOutboundConfiguration.java      # selection, mapping, routing
src/main/resources/
  schema.sql                             # paid_orders table for demo
src/test/java/com/acme/shop/
  ModulithArchitectureTest.java
  orders/PaymentEventTest.java
  integration/OrderPaidContractTest.java
  integration/OrderPaidKafkaIT.java
```

So that the externalizer and `@Async` module listeners execute with true asynchronous semantics, enable async support in the application:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Declare dependencies via the Spring Modulith BOM and Spring Boot dependency management; never pin mismatched individual versions against the BOM:

```xml
<!-- Runtime -->
<dependency>
  <groupId>org.springframework.modulith</groupId>
  <artifactId>spring-modulith-events-api</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.modulith</groupId>
  <artifactId>spring-modulith-events-kafka</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.modulith</groupId>
  <artifactId>spring-modulith-starter-jdbc</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<!-- Test -->
<dependency>
  <groupId>org.springframework.modulith</groupId>
  <artifactId>spring-modulith-starter-test</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.springframework.kafka</groupId>
  <artifactId>spring-kafka-test</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>com.h2database</groupId>
  <artifactId>h2</artifactId>
  <scope>test</scope>
</dependency>
```

Place the demo table in `src/main/resources/schema.sql` (or the application's Flyway/Liquibase migrations):

```sql
CREATE TABLE IF NOT EXISTS paid_orders (
    order_id VARCHAR(36) PRIMARY KEY,
    event_id VARCHAR(36) NOT NULL UNIQUE
);
```

In test environments, allow Spring Modulith to create Event Publication Registry tables, e.g., `spring.modulith.events.jdbc.schema-initialization.enabled=true`. Production should manage schemas via explicit migrations. When using PostgreSQL outside CI, adjust DDL syntax and test data accordingly. Kafka topics should be pre-created rather than relying on the broker auto-creating misspelled topics.

## 3. Designing Separate Domain Events and Wire DTOs

The event in `orders`' public API carries the annotation marking it for externalization; the `internalNote` field is internal to the application and must never be sent outside:

```java
// src/main/java/com/acme/shop/orders/OrderPaid.java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.paid.v1")
public record OrderPaid(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal amount,
        String currency,
        String internalNote) {}
```

Define the **exposed schema** in a separate record, decoupled from entity/domain refactors:

```java
// src/main/java/com/acme/shop/integration/OrderPaidV1.java
package com.acme.shop.integration;

import java.math.BigDecimal;

public record OrderPaidV1(
        int schemaVersion,
        String eventId,
        String orderId,
        String occurredAt,
        BigDecimal amount,
        String currency) {}
```

Conventions: `eventId` uniquely identifies an event for consumer deduplication; `orderId` identifies the entity and serves as partition key; `occurredAt` uses ISO-8601 UTC; `amount` is a JSON number representing `BigDecimal`; `currency` is an ISO 4217 code. Clearly document for consumers what `amount` means (major currency unit, not minor subunits). Bump `schemaVersion` and define a new topic/version whenever breaking existing consumers' parsing.

## 4. Configuring Selection → Mapping → Routing Testably

Use the official `EventExternalizationConfiguration`. The annotation only selects the event and fixes the topic; `routeKey` computes the Kafka key from the original event; `mapping` builds the wire DTO. Routing defaults to inspecting the **pre-mapped event**, so the key is still extracted from `OrderPaid`.

```java
// src/main/java/com/acme/shop/integration/EventOutboundConfiguration.java
package com.acme.shop.integration;

import com.acme.shop.orders.OrderPaid;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;

@Configuration
public class EventOutboundConfiguration {

    @Bean
    EventExternalizationConfiguration eventExternalizationConfiguration() {
        return EventExternalizationConfiguration.defaults("com.acme.shop")
            .mapping(OrderPaid.class, event -> new OrderPaidV1(
                1,
                event.eventId().toString(),
                event.orderId().toString(),
                event.occurredAt().toString(),
                event.amount(),
                event.currency()
            ))
            .routeKey(OrderPaid.class, event -> event.orderId().toString())
            .build();
    }
}
```

`defaults("com.acme.shop")` preserves the rule of selecting only events annotated with `@Externalized` inside the base package. If using custom `externalizing().select(...)`, verify the predicate does not accidentally select every event. If you prefer routing by the mapped DTO, `routeMapped()` exists; do not enable it if key logic still depends on domain event fields.

Besides Kafka, Modulith provides AMQP, JMS, and Spring Messaging adapters. **Routing key semantics depend on the broker:** in Kafka it is the message key; in AMQP it is the routing key. This exercise fixes on Kafka for a concrete contract.

## 5. Writing Unit Tests to Verify Selector, Topic, Key, and Mapping

The test class below uses the exact production config bean, so it runs fast without a Spring context or Kafka. For every routing/mapping regression, the check must fail on a specific value.

```java
// src/test/java/com/acme/shop/integration/OrderPaidContractTest.java
package com.acme.shop.integration;

import static org.assertj.core.api.Assertions.assertThat;
import com.acme.shop.orders.OrderPaid;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.events.EventExternalizationConfiguration;
import org.springframework.modulith.events.RoutingTarget;

class OrderPaidContractTest {

    private final EventExternalizationConfiguration contract =
        new EventOutboundConfiguration().eventExternalizationConfiguration();

    private final ObjectMapper json = new ObjectMapper();

    private OrderPaid event() {
        return new OrderPaid(
            UUID.fromString("00000000-0000-0000-0000-000000000001"),
            UUID.fromString("00000000-0000-0000-0000-000000000002"),
            Instant.parse("2026-01-10T11:30:00Z"),
            new BigDecimal("125.50"), "VND", "never-externalize");
    }

    @Test
    void selectsOnlyMarkedEvents() {
        assertThat(contract.supports(event())).isTrue();
        assertThat(contract.supports(new InternalEvent("audit"))).isFalse();
    }

    @Test
    void routesToPublicTopicAndStablePartitionKey() {
        RoutingTarget route = contract.determineTarget(event());
        assertThat(route.getTarget()).isEqualTo("orders.paid.v1");
        assertThat(route.getKey()).isEqualTo(event().orderId().toString());
    }

    @Test
    void mapsOnlyPublicFieldsWithStableTypes() {
        assertThat(contract.map(event())).isInstanceOf(OrderPaidV1.class);
        JsonNode node = json.valueToTree(contract.map(event()));
        assertThat(node.size()).isEqualTo(6);
        assertThat(node.path("schemaVersion").asInt()).isEqualTo(1);
        assertThat(node.path("eventId").asText()).isEqualTo(event().eventId().toString());
        assertThat(node.path("orderId").asText()).isEqualTo(event().orderId().toString());
        assertThat(node.path("occurredAt").asText()).isEqualTo("2026-01-10T11:30:00Z");
        assertThat(node.path("amount").decimalValue())
            .isEqualByComparingTo(new BigDecimal("125.50"));
        assertThat(node.path("currency").asText()).isEqualTo("VND");
        assertThat(node.has("internalNote")).isFalse();
    }

    // Record without @Externalized: must not pass the selector.
    record InternalEvent(String kind) {}
}
```

This unit test measures configuration rules, **not wire bytes on Kafka**: the real serializer may use different converters, inject metadata, or fail wiring. Therefore, broker-level tests in section 8 are required. For long-lived messages, maintain a consumer-approved "golden" JSON fixture and run intentional compatibility checks, avoiding brittle snapshots sensitive to property ordering or equivalent numeric representations.

## 6. Binding Publication to the DB Write Transaction to Prevent Uncommitted Sends

The demo producer writes to `paid_orders` and publishes the event inside **the same transaction**. Do not annotate the JUnit test method itself with `@Transactional` with auto-rollback, because `AFTER_COMMIT` transactional listeners will not fire. Service methods must be invoked through the Spring proxy.

```java
// src/main/java/com/acme/shop/orders/PaymentService.java
package com.acme.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher publisher;

    public PaymentService(JdbcTemplate jdbc, ApplicationEventPublisher publisher) {
        this.jdbc = jdbc;
        this.publisher = publisher;
    }

    @Transactional
    public void markPaid(OrderPaid event) {
        persistAndPublish(event);
    }

    @Transactional
    public void markPaidThenRollback(OrderPaid event) {
        persistAndPublish(event);
        throw new IllegalStateException("simulate business rollback");
    }

    private void persistAndPublish(OrderPaid event) {
        jdbc.update("INSERT INTO paid_orders (order_id, event_id) VALUES (?, ?)",
            event.orderId().toString(), event.eventId().toString());
        publisher.publishEvent(event);
    }
}
```

`spring-modulith-events-kafka` registers an externalizer receiving selected events. In the default module-listener mode, it reacts when the source transaction commits and sends to the broker; the Event Publication Registry tracks progress if a storage starter (e.g., JDBC) is configured. A committed transaction does not mean Kafka has already finished sending, and a Kafka send failure after commit cannot roll back the `paid_orders` row.

## 7. Separating Internal Event Emission Tests from Externalization Tests

The `orders` module test must confirm the producer publishes **the right domain event**. It supplies supporting evidence, yet cannot be taken as sufficient proof of broker topic/key/JSON:

```java
// src/test/java/com/acme/shop/orders/PaymentEventTest.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PaymentEventTest {

    @Autowired PaymentService payments;

    @Test
    void publishesEventWithBusinessIdentity(PublishedEvents published) {
        OrderPaid event = new OrderPaid(
            UUID.randomUUID(), UUID.randomUUID(), Instant.now(),
            new BigDecimal("125.50"), "VND", "internal");

        payments.markPaid(event);

        assertThat(published.ofType(OrderPaid.class)
            .matching(OrderPaid::eventId, event.eventId()))
            .hasSize(1);
    }
}
```

`@ApplicationModuleTest` scopes to the test's module; default `STANDALONE` mode may not boot the `integration` module. That is intentional: producer tests verify internal events. Later broker tests use `@SpringBootTest` to boot the full externalizer, producer, transaction manager, and Kafka infrastructure. To enforce structural dependencies in code, add:

```java
// src/test/java/com/acme/shop/ModulithArchitectureTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {
    @Test
    void modulesObeyDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Note that `verify()` only validates architectural rules; it cannot catch changing the topic from `orders.paid.v1` to `orders.paid.v2`. Both test groups must run in CI.

## 8. Verifying Actual Messages Received from Kafka via JUnit

This is the **centerpiece**: booting the Spring Boot context, the embedded broker from `spring-kafka-test`, transaction manager, and JDBC registry. Create the Kafka topic with **one partition** to simplify the example; the serializer configuration below deliberately omits Java type headers so the contract is not coupled to internal class names.

```java
// src/test/java/com/acme/shop/integration/OrderPaidKafkaIT.java
package com.acme.shop.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import com.acme.shop.orders.OrderPaid;
import com.acme.shop.orders.PaymentService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.test.EmbeddedKafkaBroker;
import org.springframework.kafka.test.context.EmbeddedKafka;
import org.springframework.kafka.test.utils.KafkaTestUtils;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

@SpringBootTest(properties = {
    "spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer",
    "spring.kafka.producer.value-serializer=org.springframework.kafka.support.serializer.JsonSerializer",
    "spring.kafka.producer.properties[spring.json.add.type.headers]=false",
    "spring.modulith.events.jdbc.schema-initialization.enabled=true"
})
@EmbeddedKafka(
    partitions = 1, topics = "orders.paid.v1",
    bootstrapServersProperty = "spring.kafka.bootstrap-servers")
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderPaidKafkaIT {

    private static final String TOPIC = "orders.paid.v1";

    @Autowired PaymentService payments;
    @Autowired EmbeddedKafkaBroker broker;
    @Autowired JdbcTemplate jdbc;
    private final ObjectMapper json = new ObjectMapper();

    private OrderPaid event() {
        return new OrderPaid(UUID.randomUUID(), UUID.randomUUID(),
            Instant.parse("2026-01-10T11:30:00Z"),
            new BigDecimal("125.50"), "VND", "private-note");
    }

    private Consumer<String, String> observerAtTopicEnd() {
        Map<String, Object> props = KafkaTestUtils.consumerProps(
            "contract-" + UUID.randomUUID(), "false", broker);
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        var consumer = new KafkaConsumer<String, String>(
            props, new StringDeserializer(), new StringDeserializer());

        TopicPartition partition = new TopicPartition(TOPIC, 0);
        consumer.assign(List.of(partition));
        consumer.seekToEnd(List.of(partition));
        consumer.position(partition); // lock offset before triggering business logic
        return consumer;
    }

    @Test
    void exposesOnlyThePublicWireContractAfterCommit() throws Exception {
        OrderPaid paid = event();
        try (Consumer<String, String> consumer = observerAtTopicEnd()) {
            payments.markPaid(paid); // producer transaction commits when method returns

            ConsumerRecord<String, String> record =
                KafkaTestUtils.getSingleRecord(
                    consumer, TOPIC, Duration.ofSeconds(15));
            JsonNode payload = json.readTree(record.value());

            assertThat(record.topic()).isEqualTo(TOPIC);
            assertThat(record.key()).isEqualTo(paid.orderId().toString());
            assertThat(payload.size()).isEqualTo(6);
            assertThat(payload.path("schemaVersion").asInt()).isEqualTo(1);
            assertThat(payload.path("eventId").asText())
                .isEqualTo(paid.eventId().toString());
            assertThat(payload.path("orderId").asText())
                .isEqualTo(paid.orderId().toString());
            assertThat(payload.path("occurredAt").asText())
                .isEqualTo("2026-01-10T11:30:00Z");
            assertThat(payload.path("amount").decimalValue())
                .isEqualByComparingTo(new BigDecimal("125.50"));
            assertThat(payload.path("currency").asText()).isEqualTo("VND");
            assertThat(payload.has("internalNote")).isFalse();
            assertThat(record.headers().lastHeader("__TypeId__")).isNull();
            assertThat(jdbc.queryForObject(
                "SELECT COUNT(*) FROM paid_orders WHERE order_id = ?",
                Integer.class, paid.orderId().toString())).isEqualTo(1);
        }
    }

    @Test
    void neverExternalizesARolledBackBusinessOperation() {
        OrderPaid paid = event();
        try (Consumer<String, String> consumer = observerAtTopicEnd()) {
            assertThatThrownBy(() -> payments.markPaidThenRollback(paid))
                .isInstanceOf(IllegalStateException.class);

            var observed = consumer.poll(Duration.ofSeconds(3));
            assertThat(observed.records(TOPIC))
                .noneMatch(record ->
                    record.value().contains(paid.eventId().toString()));
            assertThat(jdbc.queryForObject(
                "SELECT COUNT(*) FROM paid_orders WHERE order_id = ?",
                Integer.class, paid.orderId().toString())).isZero();
        }
    }
}
```

**Observation mechanics explained:** the observer locks its offset at the end of the topic **before** calling the producer, preventing the test from reading events from prior tests. The positive test waits with a deadline rather than `Thread.sleep`. The rollback test confirms neither its own event appears in the observation window **nor** does `orderId` exist in `paid_orders` after rollback. A negative-observation window is not an absolute mathematical proof; combine it with the transactional registry and the `AFTER_COMMIT` phase checks in section 9.

When running multiple Kafka tests in parallel, use separate topics or separate brokers to avoid interference; `getSingleRecord` assumes exactly one new record during that window. On Spring Boot 4 projects, `spring-boot-starter-kafka-test` may be used per the BOM; on Spring Boot 3, `spring-kafka-test` is the standard choice. Always verify the starter matching your actual project version.

## 9. Testing Rollback, Broker Outage, and the Publication Registry

The transactional contract of externalization does not stop at the happy-path message. Exercise at least three controlled fault-injection scenarios:

| Fault Injection | Expected DB/Registry State | Expected Broker/Consumer State |
| --- | --- | --- |
| `markPaidThenRollback` throws exception | No new `paid_orders`; source publication not committed | No message with that `eventId` |
| DB commits yet Kafka is temporarily down | `paid_orders` exists; publication may remain incomplete | No send confirmation; once broker recovers, retry delivers event to topic |
| Broker receives event yet process crashes before marking publication complete | Source DB committed; publication may be redelivered | Consumer may see duplicates; processing by `eventId` must be idempotent |

With the JDBC/JPA Event Publication Registry starter, each transactional listener/externalizer gets a tracked publication entry; upon successful send, the registry marks it completed per completion mode. Failure tests must **wait for the publication to reach an observable state** before asserting, as sending can be asynchronous. Match by `eventId` and target listener rather than total publication count across the suite. Automatic startup replay or scheduled resubmission must be **explicitly configured**; never assume every broker failure retries infinitely by default.

An additional verification suite (running a Testcontainers broker at the fault-test layer when stopping/restarting the broker) should simulate:

```text
1. Broker available; send event A -> consumer receives exactly once.
2. Broker unavailable; commit event B -> DB has B, registry has B uncompleted.
3. Broker recovers; proactively resubmit B using version-appropriate API.
4. Consumer receives B; B's registry entry eventually completes.
5. Resubmit/redeliver B again; consumer produces no second side effect.
```

Example consumer inbox table: `processed_events(event_id PRIMARY KEY, processed_at)`; inserting into the inbox and updating the read model must share one consumer transaction. Use `INSERT ... ON CONFLICT DO NOTHING` (PostgreSQL) or your database's equivalent; the unique key protects against concurrent redelivery. Spring Modulith manages publications on the producer side, yet **never guarantees cross-system exactly-once side effects**.

## 10. Preventing Schema Changes That Break Consumers

A contract is not merely valid JSON; older consumers must be able to read newer versions under published compatibility policy. For `orders.paid.v1`, preserve the types and meanings of all six required fields; adding optional fields can be compatible if consumers ignore unknown fields. However, a consumer enforcing a strict JSON schema may reject new fields: compatibility criteria must be agreed upon in the repository or schema registry.

Add a consumer contract test with an `order-paid-v1.json` fixture maintained by API consumers, checking:

```java
// Consumer compatibility test (describes a broker-independent check).
// mapper is an ObjectMapper configured like the real consumer.
JsonNode json = mapper.readTree(wirePayload);
assertThat(json.path("schemaVersion").asInt()).isEqualTo(1);
assertThat(json.path("eventId").isTextual()).isTrue();
assertThat(json.path("orderId").isTextual()).isTrue();
assertThat(json.path("occurredAt").isTextual()).isTrue();
assertThat(json.path("amount").isNumber()).isTrue();
assertThat(json.path("currency").isTextual()).isTrue();
```

In this snippet, `mapper` and `wirePayload` are consumer fixtures that must be defined in the real consumer test. Place consumer-side tests to catch changes such as `amount` shifting from number to string or `orderId` turning into an object. Try three intentional mutations to watch gates fire: change topic to `orders.paid.v2` (route test fails), switch key to `eventId` (key test fails), add `internalNote` to the DTO (wire test fails). Add a mutation removing `@Externalized` so the selector test fails.

For events within the same aggregate, using `orderId` as the key helps Kafka preserve ordering **within the same partition** of the topic, provided producer/broker settings and retries do not reorder messages. Do not assume total ordering across multiple orders. If ordering is a strict contract, include `aggregateVersion` or a sequence number and test discarding stale messages.

## 11. Creating the CI Quality Gate and Handover Checklist

Layer tests to pinpoint failures rapidly:

| Gate | Tool | Fails When |
| --- | --- | --- |
| Architecture | `ApplicationModules.of(...).verify()` | Java dependencies cross module boundaries |
| Selector/map/route | `OrderPaidContractTest`, JUnit + AssertJ | Wrong event selected; changed topic/key; leaked fields; wrong data types |
| Domain producer | `@ApplicationModuleTest` + `PublishedEvents` | Producer fails to emit event with accurate business identity |
| Kafka integration | `OrderPaidKafkaIT` + `@EmbeddedKafka` + JDBC transaction | Post-commit JSON/topic/key wrong, or rollback still sends |
| Recovery & consumer | Fault injection tests + registry + unique inbox | Send failure loses track, retry broken, duplicate causes second side effect |

In Maven, configure Surefire for `*Test` and Failsafe for `*IT`; `mvn -B verify` executes both suites when the plugins are declared. With Spring Boot parent managing plugin versions, add under `build/plugins`:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

In GitHub Actions/Jenkins/GitLab CI, run the gate on pull requests before allowing merges. Sample GitHub Actions workflow (adjust Java version to your project's BOM):

```yaml
name: externalized-event-contract
on: [pull_request]
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - run: ./mvnw -B verify
```

Do not let `OrderPaidKafkaIT` get silently excluded from CI because its name ends in `IT` without Failsafe configured. If fault injection uses Testcontainers, the runner must have Docker and matching container setup.

```bash
# After configuring Maven Surefire/Failsafe and the real project:
./mvnw -B verify
```

**Acceptance Checklist**

- [ ] `@Externalized` applies only to approved events; selector has negative tests.
- [ ] Wire DTO contains only the six exposed fields; `internalNote` is absent from JSON.
- [ ] Kafka topic and message key are stable and asserted from `ConsumerRecord`.
- [ ] Producer updates the DB and publishes within the same real transaction.
- [ ] Commit produces a valid record; rollback produces neither broker nor DB records.
- [ ] Consumer test receives messages via a test broker, not just a mocked `KafkaTemplate`.
- [ ] Send failures are observed through the publication registry; recovery has been tested.
- [ ] Consumer deduplicates by `eventId`, never relying on an exactly-once assumption.
- [ ] Module boundary verification and consumer schema compatibility run together in CI.
- [ ] Mutations changing topic, key, and DTO each fail the corresponding gate.

**Completion criteria:** present both contrasting test outcomes (commit sends accurately, rollback sends nothing), CI report screenshots/logs showing all gates executed, and a description of post-broker-failure behavior. Authoring this documentation does not mean the snippets were compiled or run in this repository; when integrating into a real project, align with your chosen BOM, Kafka/JDBC setup, and test lifecycle isolation.

### Technical References

- [Spring Modulith — Externalizing Events, configuration, Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html).
- [Spring Modulith — `EventExternalizationConfiguration` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventExternalizationConfiguration.html).
- [Spring Kafka — Testing Applications](https://docs.spring.io/spring-kafka/reference/testing.html).
- [Spring Boot — Testing with Embedded Kafka](https://docs.spring.io/spring-boot/reference/messaging/kafka.html).

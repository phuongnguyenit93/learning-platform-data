# Testing producers with external events

A successful producer test does more than verify `ApplicationEventPublisher.publishEvent(...)` was called. With Spring Modulith, you must prove **the module emits the right business event**, **the externalization adapter selects and sends the right event after a valid transaction**, and **the broker actually receives the right public contract**. These three conclusions are distinct and require different observation tests.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module: building skills in verifying architectural boundaries with `ApplicationModules` and dependency rules; practicing `@ApplicationModuleTest`, event, database, integration testing, and CI quality gates. The focus here is **designing test suites for producers emitting external events**; recovery, consumer idempotency, and schema migration are mentioned only where they directly affect producer test outcomes.

## 1. Identifying the exact targets under test

Suppose the shop application has an `orders` module. When an order transitions from `DRAFT` to `ACCEPTED`, the service publishes `OrderAcceptedV1`; Spring Modulith selects this event to externalize to Kafka.

```mermaid
flowchart LR
    S["OrderAcceptanceService"] -->|"persist order"| DB["orders database"]
    S -->|"publishEvent"| EV["OrderAcceptedV1"]
    EV --> M["Spring Modulith<br/>externalization adapter"]
    M --> K["Kafka topic<br/>orders.accepted.v1"]
    K --> C["Downstream consumer"]
```

Three core assertion groups:

| Test layer | Required evidence | What cannot yet be concluded |
| --- | --- | --- |
| **Producer module** | Order transitions state properly; emits `OrderAcceptedV1`; emits nothing when rejected | Broker received the message |
| **Transaction boundary** | Only commits create external publications per contract; rollbacks emit no false business facts | Consumer processed it |
| **Broker integration** | Right topic/route, wire payload, key/headers; event actually received | End-to-end exactly-once |

Add **architecture tests** to guard `orders` against depending on Kafka implementations or crossing module boundaries improperly. They do not replace any delivery assertion in the table.

## 2. A sample project small enough to trace one flow

```text
com.example.shop
├── ShopApplication.java
└── orders
    ├── OrderAcceptedV1.java
    └── internal
        └── OrderAcceptanceService.java

src/test/java/com/example/shop
├── ModularityTests.java
└── orders/internal
    ├── OrderProducerModuleTests.java
    └── OrderExternalizationKafkaIT.java
```

Examples use **Spring Boot + Spring JDBC**, a database with an `orders` table, Spring Modulith, and a configured Kafka adapter in the project. Code snippets below illustrate only the units directly tied to the producer; running integration tests requires the actual stack's dependencies/connections/serializers/topics.

Schema fixture:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);
```

Apply this schema in the test database via migrations or an appropriate `schema.sql`. `UUID` is supported by PostgreSQL/H2; adjust column types for other RDBMSs. Never use a JPA entity carrying all customer info as an external message.

## 3. Integration contract and externalization marker

```java
// orders/OrderAcceptedV1.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.accepted.v1")
public record OrderAcceptedV1(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

In this example:

- `eventId` identifies **one specific event**, supporting correlation and retries/replays.
- `orderId` identifies the order.
- `occurredAt` denotes when the business fact occurred, never overwritten when the producer resends.
- `@Externalized` marks the event for externalization when properly configured.

The string `orders.accepted.v1` is the example's intended target. **Do not assume the annotation creates Kafka topics, serializers, message keys, or broker connections automatically**; matching adapter modules and configuration for your Spring Modulith version are required.

We test the **Java contract** first and the **real wire message** afterwards. A serializer change can alter the wire representation relative to the Java record, so the two tests do not duplicate responsibility.

## 4. Producer service: publish only on valid state transitions

```java
// orders/internal/OrderAcceptanceService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderAcceptedV1;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderAcceptanceService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    OrderAcceptanceService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    OrderAcceptedV1 accept(UUID orderId) {
        int updated = jdbc.update("""
                UPDATE orders SET status = 'ACCEPTED'
                WHERE id = ? AND status = 'DRAFT'
                """, orderId);

        if (updated != 1) {
            throw new IllegalStateException(
                    "Order is not eligible for acceptance");
        }

        var event = new OrderAcceptedV1(
                UUID.randomUUID(), orderId, Instant.now());
        events.publishEvent(event);
        return event;
    }
}
```

Key design points for testing:

1. **Business precondition**: `UPDATE ... WHERE status='DRAFT'` succeeds only when the order is in a valid state.
2. **No event on update failure**: the throw branch happens **before `publishEvent`**.
3. **Transaction**: `@Transactional` covers the database update and Spring event emission; how registry/externalizer behaves after commit must be tested separately.
4. **No direct Kafka calls**: the service neither imports `KafkaTemplate` nor knows topics/serializers.

This code is deliberately concise to focus on the producer. Production needs command idempotency, authentication, a business state machine, and concurrency policies. `UUID.randomUUID()` creates a new event only for **a successful state transition**, not as a way to regenerate event IDs when resubmitting an existing publication.

## 5. Module test: emitting exactly one application event

Spring Modulith Test offers `@ApplicationModuleTest` and `PublishedEvents`. Place the test in `orders.internal` to inject the package-private service:

```java
// orders/internal/OrderProducerModuleTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.orders.OrderAcceptedV1;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderProducerModuleTests {

    @Autowired OrderAcceptanceService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void acceptingDraftOrderPublishesOneEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        jdbc.update(
                "INSERT INTO orders(id, status) VALUES (?, 'DRAFT')",
                orderId);

        OrderAcceptedV1 produced = service.accept(orderId);

        assertThat(produced.eventId()).isNotNull();
        assertThat(produced.orderId()).isEqualTo(orderId);
        assertThat(produced.occurredAt()).isNotNull();
        assertThat(events.ofType(OrderAcceptedV1.class)).hasSize(1);

        String persisted = jdbc.queryForObject(
                "SELECT status FROM orders WHERE id = ?",
                String.class, orderId);
        assertThat(persisted).isEqualTo("ACCEPTED");
    }

    @Test
    void rejectedTransitionDoesNotPublishEvent(PublishedEvents events) {
        UUID missingOrderId = UUID.randomUUID();

        assertThatThrownBy(() -> service.accept(missingOrderId))
                .isInstanceOf(IllegalStateException.class);

        assertThat(events.ofType(OrderAcceptedV1.class)).isEmpty();
    }
}
```

The test needs an initialized test database schema and `JdbcTemplate`/transaction manager within module scope. Generating a fresh UUID per case reduces fixture contention; real projects still need controlled lifecycle/cleanup.

**What this test concludes**: the service publishes exactly one **Spring application event** on the accept branch; invalid state transitions emit no event. `PublishedEvents` **does not prove** Kafka received the message or the adapter completed publication. That is why subsequent tests are necessary.

## 6. Content tests: do more than count events

Asserting only `hasSize(1)` can miss emitting the wrong `orderId` or creating an event mismatched with business state. Add data-filtering assertions:

```java
assertThat(
        events.ofType(OrderAcceptedV1.class)
                .matching(e -> e.orderId().equals(orderId))
).hasSize(1);
```

Combined with `produced.eventId()`, `occurredAt()`, and re-read database state, the test binds the event source to the accepted order. In complex workflows, also test that no event is emitted when:

- The order is already `ACCEPTED` and repeating the same command causes no new transition.
- The order is `CANCELLED` or missing.
- The business transaction fails due to constraints or exceptions.

On branches where the service must be idempotent, deciding whether to return the prior event, skip republishing, or emit another event is a **product rule** to specify clearly before writing assertions.

## 7. Do not use `PublishedEvents` to conclude "after commit"

An event may already be Spring-published **before the transaction ends**. For example:

```text
BEGIN transaction
  UPDATE order -> ACCEPTED
  publishEvent(OrderAcceptedV1)
  PublishedEvents can already observe the event
  ROLLBACK
```

Therefore, `PublishedEvents` seeing an event proves neither a commit nor successful externalization. A plain Spring listener may handle the event immediately, while a transaction-bound listener waits for the right phase.

Specifically, **`@Transactional` on a test** normally creates a test-managed transaction that **rolls back by default**. When a service with default propagation joins that test transaction, `service.accept(...)` returning is **not** when the outer transaction commits. This is a common reason tests complain "no Kafka message arrived" even though production code works fine.

Design rule:

- Test `PublishedEvents` to verify **producer logic**.
- Test real transaction completion to verify **commit/rollback**.
- Test a real broker to verify **externalization outcomes**.

Never collapse all three types of evidence into one assertion.

## 8. Transaction tests: separating commit and rollback

To observe both points accurately, Spring Test provides `TestTransaction`:

```java
// Inside a @SpringBootTest + @Transactional test with
// a real database, broker, and externalization adapter:
UUID orderId = UUID.randomUUID();
jdbc.update(
        "INSERT INTO orders(id, status) VALUES (?, 'DRAFT')",
        orderId);

OrderAcceptedV1 event = service.accept(orderId);

// Test transaction is still open:
// under the after-commit contract, no success message may exist yet.
assertBrokerDoesNotContainYet(event.eventId());

TestTransaction.flagForCommit();
TestTransaction.end(); // Truly COMMITs the test transaction

assertBrokerEventuallyContains(event.eventId());
```

`assertBrokerDoesNotContainYet` and `assertBrokerEventuallyContains` here are **test helpers describing broker observation**, not Spring Modulith APIs. Implement them using an isolated Kafka/AMQP test consumer with finite deadlines as in section 10. This snippet is a **test body template**, not a standalone Java class.

Corresponding rollback branch:

```java
UUID otherOrderId = UUID.randomUUID();
jdbc.update(
        "INSERT INTO orders(id, status) VALUES (?, 'DRAFT')",
        otherOrderId);
OrderAcceptedV1 rolledBack = service.accept(otherOrderId);

TestTransaction.flagForRollback();
TestTransaction.end();

assertBrokerDoesNotContainAfterObservationWindow(
        rolledBack.eventId());
```

For rollbacks, re-read the database **via a new transaction/connection** to ensure `ACCEPTED` did not commit. Without test-managed transactions, create an orchestration service that opens a transaction and intentionally throws an exception after `accept(...)`.

**Limitation of negative tests:** seeing no message within a finite window does not prove with absolute certainty that a message will never arrive later. Combine broker observation with transaction phase/configuration and publication persistence verification per your actual architecture.

## 9. Broker tests require explicit preconditions

To test **producer externalization** instead of mocking a send method, run:

1. A Spring Boot context with the **real Spring Modulith externalization adapter** for your chosen transport.
2. A test database and matching transaction manager with the `orders` schema created.
3. A Kafka/RabbitMQ test broker with provisioned destinations.
4. Real serializers/message converters (e.g., JSON if the contract requires JSON).
5. A test consumer reading from an isolated offset/queue with timeouts and `eventId` filtering.
6. External event selection/routing configured like production policy.

With Testcontainers Kafka, preconditions can be wired via:

```java
@Testcontainers
@SpringBootTest
class OrderExternalizationKafkaIT {

    @Container
    static final ConfluentKafkaContainer kafka =
            new ConfluentKafkaContainer(
                    DockerImageName.parse(
                            "confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry properties) {
        properties.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }
}
```

The corresponding imports belong to **JUnit 5/Testcontainers**, `org.testcontainers.kafka.ConfluentKafkaContainer`, `org.testcontainers.utility.DockerImageName`, Spring Boot Test, and Spring Test. The container/version here is a **technical example**, not a rigid requirement; confirm compatibility with current dependencies.

This snippet only starts the broker and configures bootstrap servers. It **cannot run as a complete test yet** without the Spring Modulith adapter, JSON serializer, `orders.accepted.v1` topic, database/schema, and assertions. The next section illustrates the main assertions.

## 10. Testing real messages on Kafka: filtering by `eventId`

Example test consuming a **raw JSON string** from the provisioned topic:

```java
// @Test method body inside OrderExternalizationKafkaIT.
// Assumes @Autowired:
//   OrderAcceptanceService service;
//   JdbcTemplate jdbc;
//   ObjectMapper objectMapper;

UUID orderId = UUID.randomUUID();
jdbc.update("INSERT INTO orders(id, status) VALUES (?, 'DRAFT')",
        orderId);

OrderAcceptedV1 produced = service.accept(orderId);

var consumerProperties = Map.<String, Object>of(
        ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers(),
        ConsumerConfig.GROUP_ID_CONFIG,
                "producer-it-" + UUID.randomUUID(),
        ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest",
        ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false,
        ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class,
        ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);

boolean found = false;
try (var consumer =
        new KafkaConsumer<String, String>(consumerProperties)) {

    consumer.subscribe(List.of("orders.accepted.v1"));
    long deadline = System.nanoTime()
            + Duration.ofSeconds(15).toNanos();

    while (!found && System.nanoTime() < deadline) {
        for (ConsumerRecord<String, String> record :
                consumer.poll(Duration.ofMillis(250))) {

            JsonNode json = objectMapper.readTree(record.value());
            if (!produced.eventId().toString()
                    .equals(json.path("eventId").asText())) {
                continue;
            }

            assertThat(record.topic())
                    .isEqualTo("orders.accepted.v1");
            assertThat(json.path("orderId").asText())
                    .isEqualTo(orderId.toString());
            assertThat(json.path("occurredAt").asText())
                    .isNotBlank();

            found = true;
            break;
        }
    }
}
assertThat(found).isTrue();
```

Additional imports: `java.util.Map`, `java.util.List`, `java.util.UUID`, `java.time.Duration`, `org.apache.kafka.clients.consumer.ConsumerConfig`, `KafkaConsumer`, `ConsumerRecord`, `org.apache.kafka.common.serialization.StringDeserializer`, `com.fasterxml.jackson.databind.JsonNode`, and AssertJ. In real projects, extract the polling loop into a shared helper returning `ConsumerRecord` to assert keys/headers as well.

**Important code assumption:** the Kafka adapter serializes payloads as **UTF-8 JSON text**. If using Avro/Protobuf/CloudEvents wrappers or other converters, parse the actual wire representation instead of forcing `StringDeserializer`/`readTree(record.value())`.

**Why filter by `eventId`?** Test topics can hold stale messages or messages from other tests. Reading only "the first record" easily causes false positives. With a fresh consumer group and `auto.offset.reset=earliest`, historical records may be read; a unique event ID pinpoints the exact message for the current case.

### Do not overlook provisioning and ACK semantics

The Kafka topic must be explicitly created (e.g., via a `NewTopic` bean/Spring Kafka Admin or test setup). This test confirms the message **reached the broker and the test consumer read it**; it does not confirm business consumer processing and **does not prove exactly-once**.

If the adapter emits asynchronously, it is normal for the producer method to return before the consumer reads; use bounded polling rather than `Thread.sleep(10)` followed by asserting an empty topic.

## 11. Verifying *allowed* payloads, not just `eventId`

A strong producer test freezes the **wire contract**:

```json
{
  "eventId": "0573bcf9-8393-4de0-a4fe-1aa0d9e2cbe3",
  "orderId": "974b92db-6cfd-4f34-9517-d7465f3994a9",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

For an envelope-free JSON contract, inside the `found` branch of section 10 add:

```java
Set<String> fields = new HashSet<>();
json.fieldNames().forEachRemaining(fields::add);

assertThat(fields).containsExactlyInAnyOrder(
        "eventId", "orderId", "occurredAt");

assertThat(json.toString())
        .doesNotContain("customerEmail",
                        "internalNote",
                        "paymentToken");
```

`HashSet`/`Set` require importing `java.util`. An **exact field allowlist** is stronger than blacklisting one field name: when a developer accidentally adds a new field, the test fails and forces a contract review.

To avoid false confidence, also inspect **message keys and headers** on the broker, not just the JSON body. For example, Kafka serializers may attach type metadata/headers; those also belong to the data visible to consumers and brokers.

### Separate schema compatibility from data exposure

A new field may be JSON backward-compatible yet forbidden from publication due to sensitivity. Run **schema/contract tests** and **data-minimization reviews** as distinct checks rather than treating "schema valid" as security proof.

## 12. Topics, routing keys, and message keys must be asserted per policy

For external events, know:

| Attribute | Example to assert | Must NOT assume |
| --- | --- | --- |
| Destination | Kafka topic `orders.accepted.v1` | `@Externalized` provisions the topic |
| Key | `orderId` if using per-aggregate ordering | `@Externalized("...")` uses `orderId` as key automatically |
| Value | Contract-compliant JSON `OrderAcceptedV1` | Java record equals wire payload |
| Headers | `eventType`/`schemaVersion` per configuration | No type metadata or PII |
| Record count | One publication normally on happy path | Zero duplicates during recovery |

If configuration requires the Kafka key to equal `orderId`, assert on `ConsumerRecord`:

```java
assertThat(record.key()).isEqualTo(orderId.toString());
```

**Add this assertion only when Kafka key mapping is actually configured** in the adapter/version in use. By default it may be `null` or a different key. Tests verify a **designed policy**, rather than inventing a policy from annotation names.

With AMQP, substitute assertions on exchanges/routing keys/queues, message properties, and actual bodies; do not use Kafka key terminology as if every broker worked like Kafka.

## 13. Negative tests: internal events must never be externalized

A producer may emit many Spring events, yet only a subset may leave the JVM. For example:

```java
// orders/internal/OrderRiskReviewed.java
package com.example.shop.orders.internal;

import java.util.UUID;

record OrderRiskReviewed(
        UUID orderId,
        String internalAnalystNote
) {}
```

This internal event **carries no `@Externalized`**. If project policy selects only annotated types, it must not go to Kafka. However, a **programmatic selector** picking every event in a package can alter behavior; therefore checking annotations alone is insufficient.

A negative integration test can emit the internal event **inside a real transaction**:

```java
// Integration test body template.
UUID orderId = UUID.randomUUID();
transactionTemplate.executeWithoutResult(tx ->
        applicationEventPublisher.publishEvent(
                new OrderRiskReviewed(
                        orderId, "INTERNAL-RISK-SENTINEL")));

// Observe configured outbound destinations.
// No message may carry internal types or sentinels.
assertNoExternalMessageForInternalRiskEvent(
        orderId, "INTERNAL-RISK-SENTINEL");
```

`transactionTemplate` and `applicationEventPublisher` are Spring beans injected into the test; `assertNoExternalMessageForInternalRiskEvent` is a **test-written helper**. It must observe **actual outbound destinations**, not merely an unrelated empty topic.

To avoid false negatives:

- Ensure the externalization adapter is enabled with a **positive control**: `OrderAcceptedV1` genuinely reaches the broker.
- Observe all destinations where the selector could route internal content, not just `orders.accepted.v1`.
- Use an isolated test broker/consumer, finite deadline, and production-matching transaction semantics.
- Inspect payloads **and headers**, since sentinels can leak in metadata despite a clean body.

**Goal:** prove the producer publishes **the exact set of event types**, not just one happy-path event.

## 14. Rollback tests must check both database and broker

A meaningful rollback test runs the publisher inside a transaction that ultimately rolls back:

```text
BEGIN test-managed transaction
    INSERT order DRAFT
    service.accept(orderId)
        -> UPDATE order ACCEPTED
        -> publishEvent(OrderAcceptedV1(eventId=E))
    TestTransaction.flagForRollback()
    TestTransaction.end()
ROLLBACK

Assert from a fresh transaction/connection:
    Order does NOT have committed ACCEPTED status.
    Broker did NOT receive successful OrderAcceptedV1(E).
```

If you assert only `events.ofType(OrderAcceptedV1.class).isNotEmpty()`, it can pass **even when the transaction ultimately rolls back**. Conversely, if a test forgets to commit while expecting Kafka to receive messages from an after-commit listener, the test fails **because the test transaction itself never committed**.

Pick one of two clear approaches:

1. **Happy-path integration tests without `@Transactional` on the test**: the service opens and closes its own transaction. Once the method returns, await the broker.
2. **Boundary tests annotated `@Transactional`, using `TestTransaction`**: assert before commit, explicitly commit or roll back, then verify consequences.

If the event belongs to a larger orchestration transaction, also test the case where `accept(...)` returns yet the outer transaction is marked rollback-only. **An inner method returning normally does not mean final business state committed.**

## 15. Failure tests: database commits yet broker temporarily fails

This is critical if the producer promises **zero lost publications during broker outages**:

| Step | Action | Producer-side assertion |
| --- | --- | --- |
| 1 | Run database and persistent publication storage like production | Store/migrations working |
| 2 | Stop test broker before calling service | Adapter cannot complete send |
| 3 | Call `service.accept(orderId)` and commit transaction | Order `ACCEPTED` committed |
| 4 | Read publication via version-appropriate API/storage | Publication to external target **incomplete**, recoverable per promise |
| 5 | Restore broker and trigger configured recovery | Broker eventually receives **the same `eventId`** |
| 6 | Check publication status | Complete per adapter semantics, no new business event created |

**Never assume** an app with `@Externalized` automatically has a **persistent registry, startup resubmission, or scheduled retries**. Verify the persistence module and recovery mechanism in the real version. A test that simply takes the broker down and back up a few seconds later without triggering resubmission is **insufficient** to assess durability.

Set assertions accurately: an **incomplete** publication does not guarantee the broker never received the message; the broker may have received it while the producer lost the acknowledgement before updating completion. On resubmission, **duplicate delivery is a valid possibility**. Producer tests only need to guarantee identity and policy semantics; consumer idempotency tests belong to the receiving app.

## 16. Two anti-patterns in producer tests

### Mocking the adapter and concluding the broker received it

```java
verify(kafkaTemplate).send(any());
```

This assertion proves only that code invoked a method on a mock. It tests neither Kafka connectivity, destinations, serialization, publisher acknowledgements, nor transaction phases. It may suit a **custom-written adapter unit test**, yet must never be named `KafkaExternalizationIT` or replace broker integration tests.

### Testing only the happy path with no negative controls

A test reading `OrderAcceptedV1` from the right topic without checking:

- Was `OrderRiskReviewed` accidentally externalized?
- Does rollback emit a false "order accepted"?
- Do headers add private data?
- Does the event carry the wrong `orderId` despite the right type?

proves only **part** of the pipeline. Negative tests catch regressions in selection policies, transactions, and contracts.

### A subtle test configuration bug

If integration tests run under a profile differing from production that **disables the externalization adapter**, `PublishedEvents` module tests can still pass. Ensure tests receive real messages via a **broker positive control**; never cite "no sensitive messages seen" as evidence when the entire adapter was disabled.

## 17. Verifying module boundaries independently of delivery

In this design, `orders` depends solely on `ApplicationEventPublisher` and JDBC. It **does not import** `KafkaTemplate`, `integration.internal.KafkaOrderProducer`, or downstream module handlers. To protect that, add:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces applicable Spring Modulith architectural rules, such as no dependency cycles, no illegal access to other modules' internals, and compliance with `allowedDependencies` if declared.

**It does not check** Kafka routes, wire payloads, transaction commits, or retries. Likewise, passing broker tests do not prove another module isn't illegally importing internals. Therefore keep **architecture tests and externalization integration tests** as two separate quality gates.

## 18. Minimum test matrix a producer should have

| Test | Layer | Expected evidence |
| --- | --- | --- |
| Accept `DRAFT` | `@ApplicationModuleTest` | Exactly one `OrderAcceptedV1`, right IDs and order state |
| Reject invalid transition | `@ApplicationModuleTest` | No event emitted |
| Commit transaction | Broker integration | Event appears on right topic with contract payload |
| Rollback transaction | DB + broker integration | No "ACCEPTED" event for uncommitted state |
| Internal event | Broker negative test | `OrderRiskReviewed` is not externalized |
| Wire allowlist | Serializer/broker contract | Only approved fields; headers/key match policy |
| Broker outage | Registry + broker integration, if durability promised | Publication recoverable, resubmits same `eventId` |
| Module dependencies | `ApplicationModules.verify()` | No cycles/invalid internal API/allowed dependency violations |

These cases focus on the **producer**: business fact origin, event selection, transaction boundaries, transport outcomes, and publication intent. Checks for consumer business effects belong in a separate suite so producer tests do not balloon into brittle, hard-to-diagnose end-to-end monoliths.

## 19. CI quality gates and test naming conventions

A clean, layered pipeline:

```text
Pull request
  |
  v
Unit tests: event payload/mapper and state transitions
  |
  v
ApplicationModules.verify()
  |
  v
@ApplicationModuleTest + PublishedEvents
  |
  v
Contract tests: schema and allowlist
  |
  v
Broker integration: commit / rollback / route / headers
  |
  v
Registry outage/recovery (if producer promises this)
  |
  v
Merge when all required gates PASS
```

With Maven, you can run unit/module tests via Surefire and `*IT` integration tests via Failsafe; typical pipeline command:

```bash
./mvnw -B verify
```

**This is a test-organization suggestion**, not a claim that every project already has Failsafe enabled. Inspect actual `pom.xml`/Gradle tasks to confirm `OrderExternalizationKafkaIT` executes rather than being filtered out or skipped by `skipTests`. With Gradle, configure the corresponding integration test suite/task and enforce it before merge/release.

CI containers need broker images, databases, topic provisioning, reasonable timeouts, and isolation between tests. On failures, logs should distinguish **module logic**, **contracts**, **transaction boundaries**, and **broker connectivity** rather than one generic "event test failed."

## 20. Checklist for reviewing a producer external event test

| Question | If evidence is missing |
| --- | --- |
| Does the producer emit events only when business transitions succeed? | Add negative module tests |
| Do event ID/order ID/timestamp preserve identity? | Add content assertions |
| Is `PublishedEvents` used within its true scope? | Do not claim broker receipt |
| Does the test **truly commit**? | Avoid default `@Transactional` rollback |
| Are rollbacks tested with real transactions? | Check DB and broker together |
| Does the real adapter run in the integration context? | Add a broker positive control |
| Are destination and wire payload accurate? | Read raw records from the broker |
| Do headers/keys follow policy without leaking data? | Test actual metadata |
| Could internal events be externalized by mistake? | Add negative selector tests |
| If the broker fails, can publications recover? | Test persistent registry/recovery |
| Do module boundaries violate dependency rules? | Run `ApplicationModules.verify()` |
| Does CI run `*IT` tests too? | Inspect build/test reports and pipeline |

**Priority order:** if you only have one hour to add tests for a new flow, secure **the right business event, one real broker happy path, and a rollback negative path** before adding rarer edge tests. If the flow requires durability across broker outages, recovery tests are a mandatory completion criterion.

## 21. Practice exercises

**Exercise 1.** An `@ApplicationModuleTest` shows `PublishedEvents.ofType(OrderAcceptedV1.class)` has one element, yet the broker integration test sees no message. Name two possible causes.

**Answer:** The service may be running inside an **uncommitted test-managed transaction** so the after-commit externalizer never ran; or the **adapter/selector/connection/destination** is not properly enabled/configured. `PublishedEvents` confirms only in-JVM publication.

**Exercise 2.** A test mocks `KafkaTemplate.send(...)` called once and labels it "externalization passed." What evidence is missing?

**Answer:** Missing real broker, serializer, route/key/headers, acknowledgements, and transaction phase. It proves only an interaction with a mock.

**Exercise 3.** A service transitions an order from `DRAFT` to `ACCEPTED`, then the outer transaction rolls back. `PublishedEvents` still sees `OrderAcceptedV1`. Is there a contradiction?

**Answer:** **No.** Spring events can be published before transaction completion. To test externalization properly, verify the broker **receives no false success notification** and the DB rolled back.

**Exercise 4.** A Kafka test consumer reads a record with the right `orderId`, yet a different `eventId` than the producer returned. Can the test pass?

**Answer:** **No.** It may be reading a message from another test or the producer wrongly generated a new identity; filter and assert against the exact `eventId` from this invocation.

**Exercise 5.** `OrderAcceptedV1` goes to the right topic yet includes a Kafka header `customerEmail`. The JSON assertion checking three fields still passes. Is test quality sufficient?

**Answer:** **Not yet.** Wire contracts include payloads **and metadata**. Assert headers/keys against an allowlist and check broker messages for sensitive data.

**Exercise 6.** The broker goes down temporarily, the order commits, yet after restart the event is never resent. What should be checked on the producer?

**Answer:** Check whether a persistent Event Publication Registry is configured, whether publication intent was durably saved, and whether **resubmission/recovery is actually triggered**. `@Externalized` alone does not prove recovery capability.

**Exercise 7.** `ApplicationModules.verify()` passes, yet the producer emits `OrderRiskReviewed` containing internal notes. Why?

**Answer:** `verify()` enforces **Java module dependency rules**, not selection policies or broker message contents. Negative event-selection tests and contract/data-exposure tests are required.

## 22. Summary

**Testing producers with external events** requires three consecutive pieces of evidence: **the service publishes the right Spring event when business logic is valid**, **the event is externalized only per the matching transaction outcome**, and **the real transport receives the right route/payload/headers**. `@ApplicationModuleTest` with `PublishedEvents` verifies the first layer; `TestTransaction` and database/broker tests verify commit boundaries; Testcontainers or an equivalent test broker verifies the final layer.

Add **negative cases**—no event on invalid state, no externalization of internal events, and no emission of rolled-back business facts—to catch regressions a happy path never exposes. If the producer promises durable delivery, test **broker outages and publication recovery** too, without turning producer tests into consumer business-logic tests.

In `SPRING_MODULITH_VERIFICATION_TESTING`, run both `ApplicationModules.verify()` for dependency rules and producer/module/broker/transaction tests in **CI quality gates**. Call an externalization flow "verified" only when assertions reflect **the exact guarantees the system actually delivers**.

## References

- [Spring Modulith — Application Events and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Testcontainers — Kafka Module](https://java.testcontainers.org/modules/kafka/)

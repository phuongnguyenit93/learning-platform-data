# Verifying Message Acknowledgments or Transactions in Spring Modulith

## 1. Why Does Receiving a Message Not Mean Processing Succeeded?

In a Spring Modulith application, the `ordering` module confirms an order and emits `OrderPlaced`. An adapter publishes the event to Kafka, and the `payment` module's listener receives the message and writes `PaymentRequest`. A test that merely sees the listener invoked can still miss a critical bug: **consumption progress was acknowledged while the business effect never committed**.

Consider two scenarios:

- The consumer acknowledges progress first, and the database fails afterward: the message may **never be reprocessed** even though no payment request was created.
- The database commits first, and the process crashes before consumption progress is acknowledged: the message may **be redelivered**, so the consumer must handle duplicates safely.

Therefore, **“verifying message acknowledgments or transactions”** is not merely calling an `acknowledge()` method. You must specify **whose ack**, **which transaction**, **which completion milestone is observed**, and **what happens on a crash between two milestones**.

This lesson belongs to the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. The course scope covers verifying architectural boundaries via `ApplicationModules.verify()` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, combined with CI quality gates to prevent invalid dependencies and regressions.

By the end of this lesson, you will be able to:

1. Distinguish **producer acknowledgments**, **consumer offset commits/acks**, **business transactions**, and **Kafka transactions**.
2. Read Spring Kafka ack mode configurations without mistaking `MANUAL_IMMEDIATE` for an exactly-once guarantee.
3. Verify consumers acknowledge only after a transactional use case completes.
4. Test rollbacks, retries, redeliveries, crash windows, and idempotency.
5. Observe producer results, database state, and committed consumer-group offsets in integration tests.
6. Compare Kafka offset commits with RabbitMQ `basicAck`, `basicNack`, and `basicReject`.
7. Combine runtime tests with Spring Modulith boundaries and CI.

## 2. Four Milestones Often Lumped Together as “Ack”

The single word *acknowledgment* can refer to very different mechanisms.

| Milestone | Who Acknowledges? | Meaning | What It Does **Not** Prove |
| --- | --- | --- | --- |
| **Kafka producer ack** | Broker responds to produce request per `acks` config | Producer receives confirmation that the record was accepted under configured conditions | Consumer processed it, database committed |
| **Kafka consumer offset commit** | Consumer group records progress in Kafka | Group records the next position to read for a topic-partition | Business effect committed, no redelivery can ever occur |
| **Database transaction commit** | Database transaction manager / RDBMS | Data changes within the transaction have committed | Kafka offset committed, new outbound messages externalized |
| **Kafka transaction commit** | Transactional Kafka producer/coordinator | Kafka operations inside the transaction reached committed state per Kafka mechanics | An RDBMS transaction or non-Kafka external API committed atomically |

RabbitMQ has its own **consumer delivery acknowledgment**, such as `basicAck`: the broker is told it may treat that delivery as handled at the queue level and need not redeliver it. It is neither a Kafka offset commit nor automatically bound to a database transaction.

**Test-reading rule:** every assertion must state clearly **which milestone** it verifies. For instance, `kafka.send(...).get(...)` only verifies the producer-to-broker path per send configuration; it does not wait for the consumer to finish.

## 3. Timeline: Why the Order of DB Commit and Ack Matters

```mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Payment consumer
    participant DB as Database
    K->>C: OrderPlaced(eventId=A)
    C->>DB: BEGIN; insert PaymentRequest; COMMIT
    DB-->>C: Commit succeeded
    C->>K: Acknowledge / commit offset
    Note over C,K: If crash occurs before ack, Kafka may redeliver
    K->>C: May redeliver eventId=A
    C->>DB: Check if eventId was processed
    DB-->>C: Duplicate: create no new side effect
    C->>K: Ack per policy
```

This is the **desired sequence** for a consumer that persists to a database and then acknowledges progress. Even when following this order, a **crash window remains between DB commit and Kafka offset commit**. Because Kafka and databases typically do not share an XA transaction, placing two calls next to each other in code does not make them atomic.

Contrasting orderings:

| Ordering | Where Failure Happens | Possible Consequence |
| --- | --- | --- |
| **Ack → DB commit** | Process/DB fails after ack | Progress advanced without business effect: risk of lost processing |
| **DB commit → Ack** | Process fails before ack | Business effect exists, record may redeliver: requires idempotency |
| **DB rollback → No ack** | Processing fails | Error handler decides retry, seek, recover, or DLT |
| **DB commit → Ack succeeds** | No error along path | Expected final outcome; still account for failover/recovery cases |

**Note:** “not acking” inside a listener method **is not enough to claim offsets will never commit**. Spring Kafka error handlers may handle exceptions, recover records to a DLT, or advance progress depending on ack mode and policy. Tests must observe real container behavior.

## 4. Delivery Semantics: At-Most-Once, At-Least-Once, and Exactly-Once Scope

| Guarantee Type | Practical Meaning | What Must Be Tested |
| --- | --- | --- |
| **At-most-once** | Processing may be lost; prioritizes avoiding reprocessing | Does early offset/ack drop records on failure? |
| **At-least-once** | Redelivery may occur; aims not to drop on failure | Do duplicates cause repeated business effects? |
| **Kafka-scoped exactly-once** | Kafka offers transactions/producer idempotence for supported operations | Do transactions commit/abort properly, and do consumers use matching isolation? |
| **Exactly-once business effect** | One business intent takes effective action only once | Database constraints, idempotency keys, transactions, external APIs |

Never claim “Kafka guarantees exactly-once” if the consumer also calls a payment API or updates an RDBMS **outside a Kafka transaction**. Those effects require their own idempotency contracts or consistency mechanisms.

For critical business flows, **at-least-once delivery + idempotent consumer + durable business invariants** is usually far easier to reason about and test than assuming duplicates can never happen.

## 5. Three-Module Example and Message Contract

Expected structure:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   └── OrderPlaced.java
├── messaging
│   └── OrderPlacedMessage.java
└── payment
    └── internal
        ├── OrderPlacedConsumer.java
        ├── PaymentService.java
        └── PaymentKafkaConfiguration.java
```

`ordering` owns the domain event, `messaging` owns the transport contract, and `payment` contains the listener and processing use case. Under default detection, top-level packages under `com.example.shop` are application modules.

Transport contract:

```java
// src/main/java/com/example/shop/messaging/OrderPlacedMessage.java
package com.example.shop.messaging;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlacedMessage(
        UUID eventId,
        UUID orderId,
        BigDecimal amount
) {
}
```

Here:

- `eventId`: identifier of **one unique event**, preserved across retries/redeliveries of the same event.
- `orderId`: business key, usable as the Kafka record key to group by order.
- `amount`: monetary value using `BigDecimal`, never converting through `double` in calculations.

This contract is purely an educational example. Production requires validation, currency, schema versions, retention, and minimal data. Never use JPA objects or `ordering.internal` classes as wire contracts merely for test convenience.

```mermaid
flowchart LR
    O["ordering: OrderPlaced"] --> E["Event externalization"]
    E --> K[("Kafka topic: orders.placed.v1")]
    K --> L["payment.internal.OrderPlacedConsumer"]
    L --> S["payment.internal.PaymentService"]
    S --> DB[("PostgreSQL")]
    L -.->|"Ack offset after processing"| K
```

The message path through Kafka is a runtime boundary; the Java edge `payment → messaging` is the type dependency visible to `ApplicationModules.verify()`.

## 6. Consumer with Manual Acknowledgment

Example listener receiving `Acknowledgment` supplied by Spring Kafka, calling the service first and acknowledging afterward:

```java
// src/main/java/com/example/shop/payment/internal/OrderPlacedConsumer.java
package com.example.shop.payment.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedConsumer {

    private final PaymentService payments;

    OrderPlacedConsumer(PaymentService payments) {
        this.payments = payments;
    }

    @KafkaListener(
        id = "payment-order-listener",
        topics = "${app.messaging.order-topic}",
        groupId = "${app.messaging.payment-group}",
        containerFactory = "manualAckKafkaListenerFactory"
    )
    public void on(OrderPlacedMessage message, Acknowledgment ack) {
        payments.handle(message);  // Returns after service transaction.
        ack.acknowledge();          // Requests progress acknowledgment.
    }
}
```

**Prerequisite for the example:** `payments.handle(...)` must genuinely complete the business transaction or throw an exception; the listener must never acknowledge before the underlying transaction commits. If `handle` merely enqueues an async task and returns, acking here is **too early**.

`Acknowledgment.acknowledge()` is a Spring Kafka API, absent from plain Spring application events. For this method to receive the proper `Acknowledgment` object, the listener container must use **manual ack mode**; never just add the parameter to the method while skipping configuration.

In subsequent examples, assume `PaymentService.handle(...)` is a synchronous method on a **different Spring bean** from the listener, transaction-managed by Spring. This is a critical boundary for commit timing.

## 7. Spring Kafka Ack Mode Configuration and Commit Behavior

Example listener container factory declaration:

```java
// src/main/java/com/example/shop/payment/internal/
// PaymentKafkaConfiguration.java
package com.example.shop.payment.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.kafka.listener.ContainerProperties;

@Configuration
class PaymentKafkaConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, OrderPlacedMessage>
            manualAckKafkaListenerFactory(
                ConsumerFactory<String, OrderPlacedMessage> consumers) {

        var factory =
                new ConcurrentKafkaListenerContainerFactory<
                        String, OrderPlacedMessage>();
        factory.setConsumerFactory(consumers);

        factory.getContainerProperties().setAckMode(
                ContainerProperties.AckMode.MANUAL_IMMEDIATE
        );
        factory.getContainerProperties().setSyncCommits(true);

        return factory;
    }
}
```

And consumer configuration (JSON example with Spring Kafka):

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      auto-offset-reset: earliest
      properties:
        spring.json.use.type.headers: false
        spring.json.value.default.type: com.example.shop.messaging.OrderPlacedMessage
        spring.json.trusted.packages: com.example.shop.messaging
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        spring.json.add.type.headers: false
app:
  messaging:
    order-topic: orders.placed.v1
    payment-group: shop-payment
```

In this example:

- `enable-auto-commit=false` stops the Kafka client from auto-committing offsets on a timer independent of the listener.
- `MANUAL_IMMEDIATE` processes manual acks immediately under Spring Kafka semantics **when called from the appropriate consumer thread**; do not assume every call guarantees committed success across all failures or rebalances.
- `setSyncCommits(true)` requests synchronous commits per container configuration; commit failures can still happen.
- `ConsumerFactory` must use the right deserializer and properties above.
- If the system has multiple factories, `@KafkaListener(containerFactory=...)` must reference the exact configured factory.

**Never combine `enable-auto-commit=true` with expecting manual acks to guard progress**; having two committers breaks test assumptions.

### A Note on Transactional Containers

When configuring a **Kafka transaction manager** on a listener container, how the container sends offsets into the transaction and interacts with ack modes can differ. Do not treat the pure manual ack example above as a drop-in recipe for every Kafka transaction setup. Test the exact mode and container factory in use.

## 8. Major Ack Modes and Limits of Assertions

| Ack Mode | Concept | What to Check |
| --- | --- | --- |
| `RECORD` | Container acknowledges progress after each record processed by listener per mode rules | Normal listener return, error handler, and commit behavior |
| `BATCH` | Container acknowledges per batch of processed records | Mid-batch failures, record counts, and replay impact |
| `MANUAL` | Listener calls `acknowledge()`; commits are typically batched per container semantics | Do not assume immediate commit |
| `MANUAL_IMMEDIATE` | Manual ack processed immediately when thread/container conditions hold | Sync/async commits, exceptions, and error policy |
| Kafka client auto commit | Client commits on a background schedule | Unsuitable when strict post-business-transaction ack is needed |

This table is conceptual; exact commit timing depends on Spring Kafka version, container properties, poll cycles, transaction managers, error handlers, and how listeners call ack.

Some tests **do not need manual ack**. With `AckMode.RECORD`, if a synchronous listener calls a `@Transactional` service and returns only after the service commits, the container can acknowledge progress after return per configuration. Manual ack is useful when the app needs explicit control over acknowledgment decisions, yet **is not mandatory for at-least-once delivery**.

## 9. Happy-Path Unit Test: Handle First, Ack Second

A plain Java unit test verifies **invocation order** without starting a broker:

```java
// src/test/java/com/example/shop/payment/internal/
// OrderPlacedConsumerTests.java
package com.example.shop.payment.internal;

import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;

import com.example.shop.messaging.OrderPlacedMessage;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.springframework.kafka.support.Acknowledgment;

class OrderPlacedConsumerTests {

    @Test
    void callsBusinessServiceBeforeAcknowledging() {
        PaymentService payments = mock(PaymentService.class);
        Acknowledgment acknowledgment = mock(Acknowledgment.class);
        var consumer = new OrderPlacedConsumer(payments);
        var message = new OrderPlacedMessage(
                UUID.randomUUID(), UUID.randomUUID(),
                new BigDecimal("125000")
        );

        consumer.on(message, acknowledgment);

        InOrder order = inOrder(payments, acknowledgment);
        order.verify(payments).handle(message);
        order.verify(acknowledgment).acknowledge();
        order.verifyNoMoreInteractions();
    }
}
```

**What the test proves:** on a successful call, the listener method invokes `payments.handle` before `ack.acknowledge`.

**What the test does not prove:** that `handle` ran inside a transaction, the DB committed, the Kafka group offset committed, or the consumer group subscribed properly. Mockito only verifies **Java call order**, not broker or database state.

Unit tests should sit in the same `payment.internal` package to access non-public classes. There is no need to expose implementation classes as public module APIs just for testing.

## 10. Failure-Path Unit Test: Business Failures Must Not Ack Early

When the service throws an exception, the listener in section 6 must **never call ack**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

@Test
void doesNotAcknowledgeWhenBusinessServiceFails() {
    PaymentService payments = mock(PaymentService.class);
    Acknowledgment acknowledgment = mock(Acknowledgment.class);

    var consumer = new OrderPlacedConsumer(payments);
    var message = new OrderPlacedMessage(
            UUID.randomUUID(), UUID.randomUUID(),
            new BigDecimal("125000")
    );

    doThrow(new IllegalStateException("database unavailable"))
            .when(payments).handle(message);

    assertThrows(IllegalStateException.class,
            () -> consumer.on(message, acknowledgment));

    verify(payments).handle(message);
    verify(acknowledgment, never()).acknowledge();
}
```

**What the test proves:** the listener's code path does not ack when the collaborator throws an exception before returning.

**What it does not prove:** that Kafka will redeliver the record, offsets stay unchanged, or the DLT skips the record. Spring Kafka's error handler may handle errors via retries/recoverers and advance progress per policy. Those questions can only be answered by integration tests using a **real container and error handler**.

A helpful sanity check: move `ack.acknowledge()` to the top of the method. The `InOrder` unit test must turn red. Still, that covers only **one layer** of verification.

## 11. Why Misplaced `@Transactional` Can Cause Premature Acks

Consider a misleading design:

```java
@Transactional
@KafkaListener(...)
void on(OrderPlacedMessage message, Acknowledgment ack) {
    jdbc.update("INSERT INTO payment_request (...) VALUES (...)");
    ack.acknowledge();
} // Transaction interceptor may commit after the method body returns.
```

This is **risk-illustrating pseudocode**, not a complete listener. If a transaction wraps the entire listener method, `ack.acknowledge()` is called **inside the method body**, meaning potentially **before the transaction interceptor performs the commit**. If the DB commit subsequently fails, the “ack then commit” order is dangerous.

A cleaner, clearer structure:

```text
Kafka listener (no DB transaction wrapping its own body)
    |
    +---> PaymentService.handle(message)  [@Transactional]
              | INSERT / UPDATE
              | DB COMMIT by Spring transaction interceptor
              +---> returns successfully
    |
    +---> acknowledgment.acknowledge()
```

When `PaymentService` is a **separate Spring bean** invoked through a transaction proxy, returning cleanly indicates the service transaction finished. If using self-invocation, bypassing the Spring proxy, or dispatching async inside the service, this assumption **breaks**.

Furthermore, never assume every exception type rolls back by default; Spring transactions have rollback rules and applications can customize them. Tests must verify real commits/rollbacks against a database.

## 12. Implementing an Idempotent Use Case in One DB Transaction

An example using **PostgreSQL + Spring JDBC** to express a durable invariant.

Illustrative DDL:

```sql
CREATE TABLE processed_event (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL
);

CREATE TABLE payment_request (
    order_id UUID PRIMARY KEY,
    amount NUMERIC(19, 2) NOT NULL
);
```

Service:

```java
// src/main/java/com/example/shop/payment/internal/PaymentService.java
package com.example.shop.payment.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentService {

    private final JdbcTemplate jdbc;

    PaymentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void handle(OrderPlacedMessage message) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_event(event_id, order_id)
                VALUES (?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """,
                message.eventId(), message.orderId()
        );

        if (inserted == 0) {
            return;  // EventId already applied: safe redelivery.
        }

        jdbc.update(
                """
                INSERT INTO payment_request(order_id, amount)
                VALUES (?, ?)
                ON CONFLICT (order_id) DO NOTHING
                """,
                message.orderId(), message.amount()
        );
    }
}
```

This snippet is **illustrative for PostgreSQL**, not a production payment implementation. `ON CONFLICT` and `NUMERIC(19,2)` are RDBMS-specific choices; real systems also need validation, currency, business idempotency keys, concurrency control, and payment state management.

Both SQL operations run inside the **same transaction managed by `@Transactional`**. If the second operation fails and rolls back, the `processed_event` marker also rolls back. If the listener receives the same `eventId` again after commit, `INSERT ... ON CONFLICT DO NOTHING` prevents creating another effective change.

**This is the foundation of ack testing:** after `payments.handle` returns cleanly, the database must hold the committed result; only then does the consumer acknowledge per policy. A test merely asserting `verify(service, times(1))` cannot verify this invariant.

## 13. Integration Testing: Using a Real Broker and Real Database

A broker + DB test must observe both the **committed business effect** and the **committed group offset**. Kafka and PostgreSQL Testcontainers can be used.

Example `@SpringBootTest` skeleton using a per-class topic and group:

```java
// src/test/java/com/example/shop/payment/internal/
// PaymentAckKafkaIT.java
package com.example.shop.payment.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import java.util.UUID;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
@Import(PaymentAckKafkaIT.TestTopics.class)
class PaymentAckKafkaIT {

    static final String TOPIC =
            "orders.placed.it." + UUID.randomUUID();
    static final String GROUP =
            "payment-ack-it-" + UUID.randomUUID();

    @Container
    static final KafkaContainer KAFKA = new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
    );

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry properties) {
        properties.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
        properties.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        properties.add("spring.datasource.username", POSTGRES::getUsername);
        properties.add("spring.datasource.password", POSTGRES::getPassword);
        properties.add("app.messaging.order-topic", () -> TOPIC);
        properties.add("app.messaging.payment-group", () -> GROUP);
    }

    @TestConfiguration
    static class TestTopics {
        @Bean
        NewTopic testTopic() {
            return TopicBuilder.name(TOPIC)
                    .partitions(1).replicas(1).build();
        }
    }

    @Autowired
    KafkaTemplate<String, OrderPlacedMessage> kafka;

    @Autowired
    JdbcTemplate jdbc;

    // @Test method in the next section.
}
```

**This is an illustrative skeleton, not a complete project.** It needs Spring Kafka/JDBC/PostgreSQL driver dependencies, Spring Boot Test, Testcontainers JUnit/Kafka/PostgreSQL, Awaitility, and the JSON serde settings from section 7. The test must initialize SQL schemas (e.g., Flyway/Liquibase or fixture setup) before running, and the application context must be configured so the listener uses the exact topic/group/factory.

Do not use `@MockitoBean PaymentService` here: verifying commits requires running the **real service** against a real DB. Listener-only tests may use mocks, yet cannot replace DB integration.

## 14. Verifying Committed Offsets Alongside Database State

Kafka stores a consumer group's **committed offset**. For a record at offset `N`, the next offset is typically `N + 1` once the record is acknowledged and committed per policy.

Test method outline inside `PaymentAckKafkaIT` from section 13 (imports explained below):

```java
@Test
void commitsBusinessEffectAndConsumerOffset() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    var amount = new BigDecimal("125000");

    var message = new OrderPlacedMessage(eventId, orderId, amount);
    var sent = kafka.send(TOPIC, orderId.toString(), message)
            .get(10, TimeUnit.SECONDS);

    var metadata = sent.getRecordMetadata();
    TopicPartition partition = new TopicPartition(
            metadata.topic(), metadata.partition()
    );
    long expectedNextOffset = metadata.offset() + 1L;

    try (AdminClient admin = AdminClient.create(
            Map.of(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                   KAFKA.getBootstrapServers()))) {

        await()
                .atMost(Duration.ofSeconds(20))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> {
                    Integer persisted = jdbc.queryForObject(
                            "SELECT COUNT(*) FROM payment_request WHERE order_id = ?",
                            Integer.class, orderId
                    );
                    assertThat(persisted).isEqualTo(1);

                    var offsets = admin
                            .listConsumerGroupOffsets(GROUP)
                            .partitionsToOffsetAndMetadata()
                            .get(5, TimeUnit.SECONDS);

                    assertThat(offsets).containsKey(partition);
                    assertThat(offsets.get(partition).offset())
                            .isGreaterThanOrEqualTo(expectedNextOffset);
                });
    }
}
```

Additional imports include:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.common.TopicPartition;
import org.junit.jupiter.api.Test;
```

### What Has the Test Proven?

When run for real, it proves:

- The producer sent the record to the test topic and received broker metadata.
- The application's consumer group advanced **past the offset** of the sent record.
- The `PaymentRequest` matching `orderId` exists in the committed database per the test query.
- The listener, serializer, transaction, and offset commit are configured enough to yield the **expected final outcome**.

### What Has the Test **Not** Proven?

One passing run **cannot prove an ack before DB commit can never happen** under rare faults. Nor does it prove an atomic commit between RDBMS and Kafka. Fault injection, unit order checks, and crash/restart cases are still needed.

`offset >= N+1` holds once the consumer processed at least that record in the **observed partition**, though if another consumer or record shares that group/partition the offset may advance further. Hence tests need **isolated topics and groups**, never relying on a shared group with old progress.

Also verify `AdminClient`/client dependencies match the Kafka version in use and that the test actually executes in CI.

## 15. Why Observe Real Offsets Instead of Only Calling a Mock Ack?

Compare two tests:

**Test A — Mockito:**

```java
verify(acknowledgment).acknowledge();
```

**Test B — Broker integration:**

```text
1. Publish a record with a unique eventId to the test topic.
2. Wait for committed business state.
3. Read committed offset for the exact consumer group/topic/partition.
4. Verify progress moved past the sent record.
```

Test A protects **control logic inside the listener method**. Test B observes **actual behavior in Kafka**. Both are valuable, yet answer different questions.

If the Spring listener container is not wired to the `MANUAL_IMMEDIATE` factory, the unit test stays green while the integration test fails or behaves differently. If broker commits fail or rebalance, mocks never catch it.

A solid test suite verifies **configuration**, **method behavior**, and **observable state** matching requirements.

## 16. Failure Matrix: Verifying “Crash Windows”

| Scenario | Expected DB State | Expected Kafka Offset | Test Design |
| --- | --- | --- | --- |
| Happy path | Payment request committed | Group advances past record | Broker + DB integration |
| Service throws before DB commit | No payment request | No ack in listener; offset depends on error handler | Mockito + DB rollback + error-handler integration |
| DB commits, process dies before ack | Payment request exists | May not have advanced past record | Restart/redelivery + idempotency integration |
| Ack/offset commits before DB commit | Risk of missing payment request | May already have advanced | Test detecting wrong order, forbidding early ack |
| Duplicate after restart | One effective change | Offset eventually advances after redelivery | Resend/replay same `eventId`, DB invariant |
| Error handler recovers to DLT | May have no payment request | Offset may advance after successful recovery | DLT + offset + payload/header test |
| Kafka transaction aborts | No committed record visible under `read_committed` | Not directly applicable to DB | Transactional producer + broker observer |

**Never apply one blanket “offset does not increase” assertion to every listener error.** In a system with `DefaultErrorHandler` and a DLT recoverer, the framework may treat a record as **recovered** after routing to the DLT and commit progress per policy. Tests must state the exact error type and where the record should go.

A valuable fault test is **forcing DB commit failure** or **crashing the process between commit and ack**, then inspecting state/offsets after restart. Do not try to stage crashes using `Thread.sleep(...)` alone.

## 17. How to Verify DB Rollbacks and Ack Ordering on Failures

To test the rollback path, use a controlled failure seam or data that violates a constraint.

Workflow:

1. Prepare record `OrderPlaced(eventId=A)`.
2. Configure `PaymentService` or DB so the transaction **fails before commit**.
3. Observe neither `processed_event(A)` nor `payment_request(orderId)` exists after rollback.
4. Verify the listener method never called manual ack before completion (unit test).
5. At the integration layer, verify the **real error policy**: retry, pause, DLT, or seek/commit per config.
6. After fixing the error and replaying the record, the final business effect must be right with no duplicates.

Simply checking that `@Transactional` appears in source code is not enough: observe a real transaction rollback. With JPA services, note that flush/commit can throw exceptions **after the method body finishes** yet before the proxy returns; that is why ack must happen **after the service proxy returns cleanly**.

To test “DB committed but ack did not happen”, create a **test seam** blocking right before the ack call or stop the consumer immediately after commit, then start a new consumer in that group. Never try to hit a crash window purely via random scheduling; use failpoints/latches designed for integration tests.

## 18. Producer Ack: What Does `acks=all` Guarantee?

On the producer side, Kafka provides the `acks` setting. A common durability setup:

```yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
```

Goals:

- `acks=all` requires the broker to acknowledge per in-sync replicas under topic/cluster settings.
- `enable.idempotence=true` helps the Kafka producer curb duplicate appends from certain retries per producer protocol mechanics.
- Producers can await the send future to know whether sending succeeded or failed per producer/broker rules.

Example checking the send result:

```java
var result = kafka.send(
        "orders.placed.v1",
        orderId.toString(),
        message
).get(10, TimeUnit.SECONDS);

assertThat(result.getRecordMetadata().topic())
        .isEqualTo("orders.placed.v1");
```

**What this test does not prove:** that the consumer received it, processing committed, or a payment request was created.

### `acks=all` Is Not a Standalone SLA

Durability depends on **replication factor**, `min.insync.replicas`, ISR state, producer retries/timeouts, broker version, and cluster behavior. A single-broker Kafka Testcontainer with replication factor 1 **cannot fully simulate node loss or failover of a multi-replica cluster**.

To test resilience under broker faults, use suitable environments/fault tests rather than a single success-returning unit test.

## 19. Kafka Producer Transactions: Commit/Abort Must Be Tested Separately

Kafka supports transactional producers when `ProducerFactory` configures a transaction ID prefix and compatible settings.

Code idea:

```java
// KafkaTemplate configured with a transactional ProducerFactory.
kafkaTemplate.executeInTransaction(operations -> {
    operations.send("orders.placed.v1",
            orderId.toString(), message);
    return null;
});
// Callback succeeds => Kafka transaction commits per API.
```

If code inside the callback throws an exception, the transaction may abort and uncommitted records will not be visible as committed to a consumer configured with `isolation.level=read_committed`.

Observer consumer config:

```yaml
spring:
  kafka:
    consumer:
      properties:
        isolation.level: read_committed
```

**Important:**

- Transactional producers need `transaction-id-prefix` / a matching producer factory; `executeInTransaction` cannot be used with a non-transactional `KafkaTemplate`.
- `send(...)` completing inside a transaction **does not mean the transaction committed**.
- `read_committed` governs visibility of Kafka transactional records, **not** committed DB state.
- A Kafka transaction never atomically commits an RDBMS or payment gateway.

### Testing Transaction Aborts Properly

A broker test can:

1. Use the transactional producer to send a record tagged `eventId=A` and intentionally **abort**.
2. Use a fresh consumer group with `read_committed`.
3. Send a subsequent **committed marker** record via a succeeding transaction as an observation boundary.
4. Read up to the marker and verify **no `eventId=A`** appeared among committed records before the marker.
5. Also verify a normal record's transaction commit is visible to the consumer.

Do not simply wait 100 ms and conclude “abort worked because nothing appeared”: **absence over a short window does not prove the record will never appear**.

## 20. Kafka Consume–Process–Produce in One Transaction: Limits to Understand

Flows that consume from Kafka and produce new Kafka records can use a transaction encompassing:

- Output Kafka records.
- Consumer offset progress sent into the Kafka transaction by a matching container/transaction manager.

```mermaid
flowchart LR
    IN[("Kafka input topic")] --> CON["Consumer / processor"]
    CON --> TX["Kafka transaction"]
    TX --> OUT[("Kafka output topic")]
    TX --> OFFSET["Input offsets in transaction"]
    TX --> COMMIT{"Commit / abort"}
    COMMIT -->|"Commit"| VISIBLE["read_committed consumer sees output"]
    COMMIT -->|"Abort"| HIDDEN["Uncommitted output not read as committed"]
```

When properly configured, this pattern manages consistency **within Kafka's boundary**. However, when the processor also writes:

```text
Kafka input → PostgreSQL payment_request → Kafka output
```

the Kafka transaction and PostgreSQL transaction **do not automatically merge into one atomic distributed transaction**. If one commits while the other fails, you need idempotency, outbox, compensation, or recovery per requirements.

**Never blindly combine** `@Transactional` with Kafka/JPA transaction managers assuming both systems always commit in lockstep. Managers can nest or synchronize per specific configuration; transaction synchronization is not XA, and failure windows still exist.

Suitable tests cover both Kafka-to-Kafka commit/abort and DB failure injection. Explicitly state the **exactly-once scope** the test is designed to protect.

## 21. Spring Modulith Event Publication and Transactions

Not every message in Spring Modulith begins with Kafka. A module may publish a **Spring application event**:

```java
events.publishEvent(new OrderPlaced(eventId, orderId, amount));
```

When listeners execute inside the same process, **there is no Kafka offset to ack**. The relevant milestones are:

- Event is published into the Spring context.
- Synchronous or asynchronous listeners execute.
- Business transaction commits/rolls back.
- If using Spring Modulith's **event publication registry/externalization**, publication/recovery state per chosen mechanism and configuration.
- If the event is externalized to Kafka, producer acknowledgments and consumer offsets/acks apply on the receiving side.

`@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` can defer a listener until after the associated commit:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
)
void on(OrderPlaced event) {
    // Trigger processing after the event-publishing transaction commits.
}
```

However, **AFTER_COMMIT does not make DB and broker commit atomically**. The process can crash after DB commit before externalization completes. Strategies like a transactional outbox or event publication registry/recovery (when properly configured) help close the gap per chosen mechanism; you still must test resends and consumer idempotency.

**Layer your tests:**

1. `@ApplicationModuleTest`/`Scenario`: verify event behavior inside the Spring context.
2. Transaction tests: commits yield publications; rollbacks do not externalize against policy.
3. Broker integration: records are actually published/deserialized?
4. Consumer ack/DB tests: are business effects and consumer progress right?
5. Recovery/fault tests: do crashes/retries lose or duplicate side effects?

## 22. RabbitMQ Consumer Acknowledgments: Different from Kafka Offset Commits

RabbitMQ provides **per-delivery ack/nack**. With manual acks, a listener can control:

- `basicAck(deliveryTag, false)`: acknowledges the delivery after processing.
- `basicNack(deliveryTag, false, true)`: rejects and requests requeue, if policy allows.
- `basicReject(deliveryTag, false)`: rejects without requeue; can route to DLX/DLQ **if the queue is configured accordingly**.

Example with Spring AMQP:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(
    queues = "${app.messaging.payment-queue}",
    ackMode = "MANUAL"
)
public void on(
        OrderPlacedMessage message,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag
) throws IOException {
    try {
        payments.handle(message); // Finish DB transaction before ack.
        channel.basicAck(tag, false);
    } catch (PermanentMessageException ex) {
        channel.basicReject(tag, false); // No requeue; DLX per config.
    } catch (RuntimeException ex) {
        channel.basicNack(tag, false, true); // Requeue: needs limits.
    }
}
```

**This is an illustrative method example**, assuming `payments` and `PermanentMessageException` exist in the application and queue/JSON converter/ack mode are compatibly configured.

Watch out:

- `multiple=false` acknowledges only one delivery, not multiple delivery tags in bulk.
- `requeue=true` can cause a **hot redelivery loop** if the error never resolves; enforce bounded retries/backoff/DLQ policies.
- `basicAck` is a delivery acknowledgment, not a PostgreSQL transaction commit.
- If a message is processed yet the connection drops before ack, RabbitMQ can redeliver once the channel/consumer closes.
- Never both call `basicNack` and rethrow an exception without understanding the container/error handler, as overlapping error handling can occur.
- Exceptions from `basicAck`/`basicNack` themselves must be governed by infrastructure policy, never silently swallowed.

Both Kafka and RabbitMQ must **prove durable business effects and safe redelivery handling**, though their ack APIs and progress semantics are completely different.

## 23. RabbitMQ Testing: Verifying Delivery Acks and Redelivery

An integration test plan with `RabbitMQContainer`:

1. Create a per-class test broker, exchange, queue, and DLX/DLQ.
2. Enable manual ack for the receiving listener.
3. Send a message with `eventId=A` and await DB commit.
4. Verify queue/consumer outcome after ack, not merely mocking `Channel.basicAck`.
5. Intentionally fail the business service before commit; verify actual requeue or DLQ policy.
6. Fix the fault and verify redelivery does not increment business effects more than once.
7. For permanent failures, verify the real message in the DLQ and metadata per policy.

A unit test can use Mockito `InOrder` to verify `payments.handle` before `channel.basicAck`. Yet that only checks **method call order**. Real RabbitMQ tests must observe queues/redeliveries/DLQs and DBs; broker state cannot be inferred from a mocked `Channel`.

Do not blindly apply Kafka's `AckMode.MANUAL_IMMEDIATE` to RabbitMQ: Spring AMQP uses RabbitMQ's own listener container and acknowledgment semantics.

## 24. How Do Error Handlers, Retries, and DLTs Affect Acks?

Suppose a Kafka listener throws an exception due to bad data. Two common policy choices:

**A. Retry until success:** the same record is reprocessed; only once the service succeeds is the business effect complete.

**B. Recover to a dead-letter topic:** after retry exhaustion or on non-retryable exceptions, `DeadLetterPublishingRecoverer` sends the failing record to the DLT. If recovery succeeds, the error handler/container **may commit offsets** to avoid getting stuck forever on the poison record per configuration.

```mermaid
flowchart TD
    K[("Input Kafka topic")] --> L["Listener processes"]
    L --> OK{"Succeeded?"}
    OK -->|"Yes"| DB["Commit DB"]
    DB --> ACK["Ack/commit consumer progress"]
    OK -->|"No"| POLICY{"Error handler policy"}
    POLICY -->|"Retryable"| RETRY["Retry with backoff and limit"]
    RETRY --> L
    POLICY -->|"Recovered"| DLT[("DLT")]
    DLT --> OFFSET["May commit offset after recovery per config"]
```

Points to check:

- Did the exception reach the error handler, or did the listener catch it and return as if succeeded?
- Does the error handler use `DefaultErrorHandler`, retry topics, or another strategy?
- When the recoverer fails to write to the DLT, is the record falsely treated as recovered?
- Are `ackAfterHandle`, `commitRecovered`, and ack mode aligned with the active policy?
- Are raw bytes from deserialization errors handled properly by the recoverer/serializer?
- After recovery, where should committed offsets sit, and does the record still need replay?

**Do not use a “listener never called ack” test to conclude Kafka offsets never advance.** The error handler can be the **component advancing progress** when the listener method does not exit normally.

## 25. Negative Tests: Avoid Concluding from “No Record Seen Yet”

These assertions are insufficient to prove transaction/ack correctness:

```java
// Insufficient: consumer may not have run yet.
Thread.sleep(200);
assertThat(paymentQuery.existsByOrderId(orderId)).isFalse();
```

Or:

```java
// Insufficient: offset commit might just not have been observed yet.
assertThat(consumerOffset == oldOffset).isTrue();
```

To verify **no ack on DB rollback**, combine:

1. Failure-branch unit test: `verify(ack, never()).acknowledge()`.
2. DB test proving transaction rollback leaves no deduplication marker behind.
3. Integration test with an error handler **configured not to recover/commit** in the chosen scenario, or observing DLT behavior if that is policy.
4. Controlled completion/failure signals proving the system crossed the **checkpoint under test**.
5. After controlled restart/rebalance, verify redelivery matches real progress.

**Observing no outcome over 200 ms is only a finite observation**, not proof an outcome will never happen. For fault injection, use failpoints/latches or concurrency test tools, never open-ended `Thread.sleep`.

## 26. Isolation for Ack/Transaction Tests

Offset tests depend heavily on isolation.

| Resource | How to Isolate | Why Needed |
| --- | --- | --- |
| Kafka topic | Dedicated topic per class/run | No foreign test records push offsets ahead unexpectedly |
| Consumer group | Dedicated group | Committed offsets never collide across suites |
| Topic partition | Track record's actual partition | Offsets only have meaning within one partition |
| Database | Dedicated container/schema or unique IDs | Preexisting state does not cause false greens |
| Event identity | Unique `eventId`, `orderId` UUIDs | Observe exact business effects |
| Error/DLT | Dedicated destination | Never confuse error records from other tests |
| Listener context | Control bootstrapped beans/properties | No extra consumers sharing the group |
| CI workers | Dedicated broker/namespace | Parallel jobs do not reset each other's offsets |

`@DirtiesContext` alone does not erase Kafka topics or consumer-group offsets; rolling back the JUnit thread's transaction does not roll back DB transactions committed on the listener thread.

In integration tests, wait conditionally for topic and consumer assignment (e.g., `ContainerTestUtils.waitForAssignment(...)` where applicable) before tests needing ready subscriptions. Never use `Thread.sleep` as readiness proof.

## 27. Module Architecture Verification Remains a Separate Gate

In the example, `payment.internal.OrderPlacedConsumer` references `messaging.OrderPlacedMessage`: this is the Java edge **`payment → messaging`**, with the message type in `messaging`'s public API.

Architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` detects module cycles, external access to implementation details, and dependencies violating `allowedDependencies` under the configured detection model.

However, `verify()` **does not run Kafka**, cannot tell whether consumers ack before DB commit, or whether databases apply duplicates twice. Conversely, a passing broker integration test does not prove modules avoid illegal internal package references.

`@ApplicationModuleTest` and `Scenario` test event behavior **inside the module's Spring context**. A `Scenario.publish(new OrderPlaced(...))` test has no Kafka `Acknowledgment`, so it **cannot replace** consumer-offset commit integration tests.

## 28. Putting Ack/Transaction Tests into CI Quality Gates

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check red"]
    ARCH -->|"Pass"| UNIT["Unit: ack call order and failures"]
    UNIT -->|"Fail"| BLOCK
    UNIT -->|"Pass"| TX["DB transactions + idempotency"]
    TX -->|"Fail"| BLOCK
    TX -->|"Pass"| BROKER["Kafka/RabbitMQ broker integration"]
    BROKER -->|"Fail"| BLOCK
    BROKER -->|"Pass"| FAULT["Retry, DLT, redelivery, crash tests"]
    FAULT -->|"Fail"| BLOCK
    FAULT -->|"Pass"| READY["Required checks passed"]
```

Common commands:

```bash
# Maven unit/module/architecture tests
./mvnw test

# Maven verification, potentially including Failsafe if configured
./mvnw verify

# Gradle with declared verification tasks
./gradlew test
./gradlew check
```

For ack/transaction tests to hold value:

- Ensure Kafka/PostgreSQL/RabbitMQ Testcontainers **genuinely run** on runners with suitable Docker.
- If tests use `*IT`, verify Maven Failsafe or Gradle `integrationTest` tasks are declared and run in CI.
- Use isolated topics, groups, schemas, and IDs, never touching production environments.
- Never `@Disabled` or skip critical tests due to flakiness; fix isolation/readiness/fault setups.
- Never use `continue-on-error: true` or swallow exceptions to turn failing jobs green.
- Collect listener, consumer group, offset, transaction, broker, and DLT logs on failure.
- Configure mandatory jobs as **required checks**, genuinely blocking merges on failure/timeout.

**A green build step without broker/DB test reports** does not prove acks and transactions were verified.

## 29. Diagnosing Lost Records or Double Processing

When business state is missing or duplicated, investigate sequentially:

```mermaid
flowchart TD
    ISSUE["Lost message / double business effect"] --> PRODUCER{"Did producer send/transaction commit?"}
    PRODUCER -->|"No"| P["Check acks, send future, Kafka transaction/outbox"]
    PRODUCER -->|"Yes"| LISTENER{"Did consumer receive right record?"}
    LISTENER -->|"No"| G["Topic, group, offset, serde, assignment"]
    LISTENER -->|"Yes"| DB{"Did DB business transaction commit?"}
    DB -->|"No"| E["Rollback, exception, error handler/DLT"]
    DB -->|"Yes"| ACK{"Offset/ack after commit?"}
    ACK -->|"No"| REDO["Redelivery, check idempotency/eventId"]
    ACK -->|"Yes"| INV["Check business uniqueness and non-DB side effects"]
```

Detailed checklist:

1. Does the message carry the right `eventId`, `orderId`, amount, and schema?
2. Did the producer await send results or fire-and-forget `send` without checking futures?
3. Does the Kafka producer have uncommitted/aborted transactions?
4. Which topic/partition is the consumer group reading, and what is the committed offset?
5. Does the listener use the exact configured container factory and ack mode?
6. Is `payments.handle` called through a Spring transaction proxy and **committed before returning**?
7. Are exceptions handled, retried, recovered to DLT, or wrongly swallowed by the error handler?
8. Do the database `processed_event` marker and payment record commit in the same transaction?
9. Do any external side effects execute between retries?
10. Do tests isolate groups/topics, IDs, and DB state, and wait conditionally long enough?
11. After restart/rebalance, can a duplicate mutate business effects a second time?
12. Does CI run real tests and turn checks red if ack ordering is inverted?

Increasing timeouts does not fix **ack-before-commit** bugs or missing unique constraints. Fix transaction boundaries and recovery policies at the right layer.

## 30. Exercises and Answers

**Question 1.** `KafkaTemplate.send(...).get(...)` returns success. Does it prove the consumer committed the payment?

**Answer:** No. That is the producer send result, not consumer offset commit or DB transaction commit.

**Question 2.** A listener calls `ack.acknowledge()` before `payments.handle(...)`. What is the risk?

**Answer:** If the offset commits and the DB fails afterward, the record may never be reprocessed: risk of lost business effect. Finish the use case/commit before acking.

**Question 3.** The service has `@Transactional` and the listener calls the service then acks. Why are database integration tests still needed?

**Answer:** Annotations do not prove the transaction proxy applied, rollback rules are right, or data committed. Inspect real DB state under success and failure.

**Question 4.** DB commit succeeds, and the process crashes before Kafka offset commit. What can happen?

**Answer:** Kafka may redeliver the record. Consumers need durable idempotency keyed by event/business key to avoid duplicating effects.

**Question 5.** A unit test confirms `ack.acknowledge()` is never called when the service throws. Are offsets guaranteed not to advance?

**Answer:** No. The error handler may recover to a DLT and commit per policy. A broker integration test with the real container/error handler is needed.

**Question 6.** With `MANUAL_IMMEDIATE`, can you conclude calling `acknowledge()` always equals a successful DB commit?

**Answer:** No. Ack modes only control how Spring Kafka commits consumer progress; the DB is an independent transaction.

**Question 7.** Is `enable-auto-commit=true` suitable when you must ensure DB commits happen before offset commits?

**Answer:** Usually not. Kafka client auto-commit updates progress on a timer uncoupled from business completion. Configure appropriate container-managed commits.

**Question 8.** A test reads committed offsets for a topic without filtering by partition. Why can the assertion fail?

**Answer:** Offsets are defined per **topic-partition**; there is no single global offset for an entire topic. Read the exact partition to which the test record was sent.

**Question 9.** A Kafka transactional producer sends a record inside its callback, then the transaction aborts. Should a `read_committed` consumer see that record as committed?

**Answer:** No. Tests should use a committed marker boundary and confirm the aborted record was never observed as committed.

**Question 10.** Does a Kafka transaction atomically commit a payment gateway or PostgreSQL?

**Answer:** Not automatically. You need idempotency/outbox/recovery or an explicitly designed distributed pattern; never infer exactly-once business effects from Kafka transactions alone.

**Question 11.** A RabbitMQ consumer calls `basicNack(tag, false, true)` on a permanently invalid message. What is the risk?

**Answer:** The message can requeue forever and create a hot failure loop. Classify errors, bound retries, and use DLX/DLQ when appropriate.

**Question 12.** Why not use `@ApplicationModuleTest` alone to verify Kafka offset commits?

**Answer:** Module tests with `Scenario` test application events/runtime logic inside the Spring context, without creating Kafka group offsets or acks. Broker integration is required.

**Question 13.** After sending a duplicate, a test sees payment count equal to 1 and exits immediately. Has idempotency been proven?

**Answer:** Not necessarily; the consumer may not have processed the duplicate yet. Require a completion/replay signal or verify durable invariants after both deliveries are processed.

**Question 14.** A test named `PaymentAckKafkaIT` is absent from `mvn test` reports. Can the quality gate count as passed?

**Answer:** No. Check test discovery/Failsafe and CI jobs; an unexecuted test proves nothing.

## 31. Pre-Merge Checklist

- **Clear ack type:** producer ack, consumer offset commit, RabbitMQ delivery ack, or Kafka transaction.
- **Business transaction:** synchronous use case finishes committing before the listener acknowledges progress, or an alternative policy is explicitly verified.
- **Kafka config:** `enable-auto-commit=false` when using container-managed/manual acks; right factory and ack mode.
- **Ack unit tests:** cover success and failure cases, verifying order and no early acks.
- **Database:** commits/rollbacks/unique constraints/idempotency tested against a real DB.
- **Offsets:** broker integration observes committed group offsets on the exact topic-partition.
- **Retries/DLT:** understand error handlers can advance progress after recovery; never assume every error leaves offsets frozen.
- **Crash/restart:** redelivery after DB commit causes no repeated side effects.
- **Producer:** `acks`, send results, and transactional producers tested in the right scope.
- **Kafka transactions:** commit/abort and `read_committed` tested without confusing them with DB transactions.
- **RabbitMQ:** manual ack/nack, DLX, and requeue policies verified when used.
- **Spring Modulith:** `@ApplicationModuleTest`/`Scenario` for internal events, `ApplicationModules.verify()` for module dependencies.
- **Isolation:** separate topics, groups, databases, DLTs, and `eventId`s across tests.
- **CI:** tests genuinely execute, failures/timeouts turn required checks red; never skipped or swallowed.

**Key takeaway:** An ack is **progress confirmation for one layer**, not proof every layer committed. In Spring Modulith, distinguish producer acknowledgments, Kafka consumer offsets, database transactions, Kafka transactions, and RabbitMQ delivery acknowledgments. Verify the **business commit → consumer ack** sequence with unit tests; verify real DB state and offsets with integration tests; add fault/restart and idempotency tests to cover crash windows. Maintain `ApplicationModules.verify()`, `@ApplicationModuleTest`, and CI quality gates to protect both architecture and messaging behavior under failure.

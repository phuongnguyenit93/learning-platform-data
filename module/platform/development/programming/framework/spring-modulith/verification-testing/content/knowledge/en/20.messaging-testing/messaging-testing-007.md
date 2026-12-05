# Testing Retries, Error Channels, and Dead Letters in Spring Modulith

## 1. Goal: Verify Both the Happy Path and Error Paths of Messaging

In the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course, a module may publish a domain event, an adapter translates it to Kafka or RabbitMQ, and another module's consumer processes the message. The normal flow may work cleanly while the system still loses data, processes duplicates, or gets stuck when encountering a bad message.

For example: the `ordering` module publishes an inventory reservation request; the `inventory` module receives the message and calls `ReservationService`. When the database is temporarily unavailable, the consumer must retry per policy. If the message carries an invalid quantity, retrying forever does no good; the message should be rejected and routed where it can be investigated. In a system using Spring Integration, errors may also be routed as an `ErrorMessage` onto an **error channel**.

**Questions tests must answer are not just “did the consumer receive the message?”, but also:**

- When processing fails transiently, does it genuinely **retry** the right number of times with the right backoff?
- When an error is permanent, does it avoid pointless retries?
- When unprocessable, does the message reach the **dead-letter destination** with enough payload and error metadata to investigate?
- When a step uses an **error channel**, are errors routed to the declared channel instead of merely logged?
- After retries or redelivery, is the business effect executed **twice**?
- Do error tests run in CI and fail required checks when behavior is wrong?

This lesson combines static boundary verification via `ApplicationModules.verify()`, module testing via `@ApplicationModuleTest`, event testing, database testing, and broker integration testing. **`verify()` protects architecture; retry/error/dead-letter tests protect runtime error behavior.**

## 2. Three Concepts to Distinguish

| Mechanism | Purpose | When Used | What to Assert |
| --- | --- | --- | --- |
| **Retry** | Re-attempt processing after recoverable errors | Database timeout, temporary external outage, lock contention | Attempt count, backoff, final outcome, no duplicate side effects |
| **Error channel** | Route an error as a message onto an integration flow's error-handling channel | Spring Integration or messaging framework with configured error channel | `ErrorMessage` reaches the right channel/handler with cause and context preserved |
| **Dead letter (DLT/DLQ)** | Isolate unprocessable records for investigation or controlled replay | Contract-violating data, retries exhausted, poison messages | Record arrives at dead-letter destination with right payload/headers/correlation |

In Spring Kafka, the common mechanism for consumer errors is `DefaultErrorHandler` and `DeadLetterPublishingRecoverer`. **That does not automatically create a Spring Integration `errorChannel`**. Conversely, a `MessageChannel` receiving errors **does not automatically publish Kafka records to a DLT**.

A **dead-letter topic** (Kafka) and **dead-letter queue** (RabbitMQ) share the goal of isolating errors, yet have different semantics, routing, and acknowledgment mechanisms. Never lump them all together as an “error channel”.

## 3. Designing Error Flows by Boundary

Suppose the application has these modules:

```text
com.acme.shop
├── ShopApplication.java
├── ordering
│   └── OrderConfirmed.java
├── messaging
│   └── InventoryReservationRequested.java
└── inventory
    └── internal
        ├── ReservationMessageConsumer.java
        ├── ReservationService.java
        ├── InvalidReservationMessageException.java
        └── ReservationKafkaErrorConfiguration.java
```

A message flows from Kafka into the `inventory` module:

```mermaid
flowchart TD
    PRODUCER["Producer sends InventoryReservationRequested"] --> BROKER[("Kafka: inventory.reserve.v1")]
    BROKER --> LISTENER["inventory Kafka listener"]
    LISTENER --> PROCESS{"Processing succeeded?"}
    PROCESS -->|"Yes"| DONE["Business effect completed"]
    PROCESS -->|"No"| CLASSIFY{"Should error be retried?"}
    CLASSIFY -->|"Transient"| RETRY["Retry with backoff and limit"]
    RETRY --> LISTENER
    CLASSIFY -->|"Non-retryable / exhausted"| RECOVER["DeadLetterPublishingRecoverer"]
    RECOVER --> DLT[("Kafka: inventory.reserve.v1.DLT")]
    DLT --> OPERATE["Investigate, fix, controlled replay"]
```

This is a **sample policy**, not an immutable default for every Spring Kafka application. Some setups use dedicated retry topics, container retries, use-case retries, or a combination across layers. Explicitly define **who retries, what gets retried, and when a record counts as processed or recovered**.

### Distinguishing Internal Event Paths from Broker Paths

`ordering` can use `ApplicationEventPublisher` to emit `OrderConfirmed`. An externalization adapter pushes a transport message onto Kafka. `@ApplicationModuleTest` and `Scenario` can test internal events, but **do not prove the Kafka consumer retried or wrote to the DLT**. Those behaviors require testing the real error handler/broker.

## 4. Defining Message Contracts and Business Errors

Example public transport contract in `messaging`:

```java
// messaging/InventoryReservationRequested.java
package com.acme.shop.messaging;

import java.util.UUID;

public record InventoryReservationRequested(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity
) {
}
```

Each event carries a distinct `eventId` to support tracing and idempotency. `orderId` links the message to the order; `sku` and `quantity` describe inventory reservation.

An input error that **cannot be fixed by retrying**:

```java
// inventory/internal/InvalidReservationMessageException.java
package com.acme.shop.inventory.internal;

class InvalidReservationMessageException
        extends RuntimeException {

    InvalidReservationMessageException(String message) {
        super(message);
    }
}
```

Transient failures, such as an interrupted database connection, should be represented by exceptions with clear semantics or classified from driver/framework exceptions. In the test example, `IllegalStateException` simulates a transient error **only because the error handler will retry this group of exceptions**. Real systems should use an intentional exception taxonomy instead of treating every `IllegalStateException` as transient.

### What Should the Contract Specify?

- Payloads contain no unnecessary secrets.
- `quantity` must be positive and `sku` must not be blank.
- `eventId` must remain stable when **the same event is retried/redelivered**.
- Retries must never generate a new unmatched payment or reservation.
- Dead-letter records must contain enough context to identify **the original message and error cause**, not merely a log line.

## 5. Consumer Distinguishing Bad Messages from Transient Processing Errors

Listener inside the `inventory` module:

```java
// inventory/internal/ReservationMessageConsumer.java
package com.acme.shop.inventory.internal;

import com.acme.shop.messaging.InventoryReservationRequested;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class ReservationMessageConsumer {

    private final ReservationService reservations;

    ReservationMessageConsumer(ReservationService reservations) {
        this.reservations = reservations;
    }

    @KafkaListener(
        topics = "inventory.reserve.v1",
        groupId = "shop-inventory"
    )
    void on(InventoryReservationRequested message) {
        if (message.eventId() == null
                || message.orderId() == null
                || message.sku() == null
                || message.sku().isBlank()
                || message.quantity() <= 0) {
            throw new InvalidReservationMessageException(
                    "Reservation request is invalid"
            );
        }

        reservations.reserve(
                message.eventId(),
                message.orderId(),
                message.sku(),
                message.quantity()
        );
    }
}
```

Use case in the same module:

```java
// inventory/internal/ReservationService.java
package com.acme.shop.inventory.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class ReservationService {

    void reserve(UUID eventId, UUID orderId,
                 String sku, int quantity) {
        // Simplified example: check duplicate eventId,
        // update inventory, and commit transaction.
    }
}
```

**Note:** `ReservationService` above is an illustrative skeleton. It does not yet persist to a database or deduplicate. Mockito tests with a mocked service only prove the listener invokes the right use case, not that reservations are durably saved.

`@KafkaListener` receives messages **after deserialization**. If JSON/Avro is corrupted before an `InventoryReservationRequested` can be constructed, the error occurs at the deserializer layer; configure appropriate error handling rather than expecting `on(...)` to be called with a malformed object.

## 6. Configuring Retries and DLT with Spring Kafka

Example policy: errors not marked permanent receive **an initial attempt and up to two retries**, spaced 200 ms apart via fixed backoff. `InvalidReservationMessageException` is not retried and goes straight to the recoverer.

```java
// inventory/internal/ReservationKafkaErrorConfiguration.java
package com.acme.shop.inventory.internal;

import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.CommonErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class ReservationKafkaErrorConfiguration {

    @Bean
    CommonErrorHandler reservationErrorHandler(
            KafkaTemplate<Object, Object> kafkaTemplate) {

        var recoverer = new DeadLetterPublishingRecoverer(
                kafkaTemplate,
                (record, error) -> new TopicPartition(
                        record.topic() + ".DLT",
                        record.partition()
                )
        );

        var handler = new DefaultErrorHandler(
                recoverer,
                new FixedBackOff(200L, 2L)
        );

        handler.addNotRetryableExceptions(
                InvalidReservationMessageException.class
        );

        return handler;
    }
}
```

In common Spring Boot/Spring Kafka setups, a `CommonErrorHandler` bean can be wired into the listener container factory by auto-configuration. **Verify which factory `@KafkaListener` actually uses**: if the project defines multiple `ConcurrentKafkaListenerContainerFactory` beans, attach the error handler to **the exact factory**. Having the bean exist without being attached to the factory causes tests not to reflect the desired policy.

### Meaning of `FixedBackOff(200L, 2L)`

- `200L`: delay between retries (ms) per backoff config.
- `2L`: **two retries after the first attempt** for retry-eligible records.
- Up to three listener invocations when no other mechanism alters the flow.
- If all attempts still fail, the recoverer attempts to send the record to the DLT.

Do not describe “2L means running twice in total”. Nor assume calling the recoverer guarantees the DLT write always succeeded: the DLT producer itself can fail, and post-recovery retry/seek/ack behavior depends on configuration, version, and container.

### Preparing the Dead-Letter Topic

With the naming above, the source topic is `inventory.reserve.v1`, and the DLT is `inventory.reserve.v1.DLT`. The recoverer preserves the source partition, so the DLT must have enough matching partitions. To keep the example easy to verify, both topics can have **one partition** in integration tests.

```java
@Bean
NewTopic reservationTopic() {
    return TopicBuilder.name("inventory.reserve.v1")
            .partitions(1).replicas(1).build();
}

@Bean
NewTopic reservationDltTopic() {
    return TopicBuilder.name("inventory.reserve.v1.DLT")
            .partitions(1).replicas(1).build();
}
```

The snippet above requires imports `org.apache.kafka.clients.admin.NewTopic`, `org.springframework.kafka.config.TopicBuilder`, and `org.springframework.context.annotation.Bean`; place them in an appropriate `@Configuration` or `@TestConfiguration`.

**Spring Kafka does not automatically guarantee DLT topic creation.** Topic/queue provisioning must be explicitly handled by the application, infrastructure, or test environment.

## 7. Retries Differ from Redelivery, and Neither Guarantees Business Safety Alone

Two situations can cause the same event to be processed multiple times:

1. **Retries inside the consumer error handler:** the same record is retried after an exception per backoff.
2. **Redelivery after restart/rebalance/incomplete ack:** the broker redelivers a record even though the business effect may already have committed.

From a business perspective, both create the risk of **executing side effects multiple times**. For inventory reservation or payments, merely checking how many times a method was called is not enough.

| Check Level | Suitable Assertion | Limitation |
| --- | --- | --- |
| Listener unit test | Input validated, right arguments passed to use case | Does not test error handler |
| Retry integration | Transient errors lead to retries and eventual success | Can mock persistence |
| Idempotency integration | Same `eventId` arrives multiple times with only one durable effect | Requires real service/database |
| Recovery integration | Failing record reaches DLT with right format and context | Does not prove safe replay |
| Operation/replay test | Fix root cause and re-inject record into flow successfully | Needs runbook and correlation ID |

A consumer that “retries successfully” can still corrupt the system if the first attempt performed half an external side effect before throwing an exception. Therefore, inspect transaction boundaries and idempotency, not just retry counts.

## 8. Consumer Unit Test: Verifying Input Classification

Unit tests do not run a Kafka container or error handler. They focus on **validation rules** inside the listener:

```java
// src/test/java/com/acme/shop/inventory/internal/
// ReservationMessageConsumerUnitTests.java
package com.acme.shop.inventory.internal;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.acme.shop.messaging.InventoryReservationRequested;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ReservationMessageConsumerUnitTests {

    @Test
    void validMessageCallsUseCase() {
        ReservationService service = mock(ReservationService.class);
        var consumer = new ReservationMessageConsumer(service);
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        consumer.on(new InventoryReservationRequested(
                eventId, orderId, "SKU-01", 2
        ));

        verify(service).reserve(eventId, orderId, "SKU-01", 2);
    }

    @Test
    void invalidQuantityFailsBeforeSideEffect() {
        ReservationService service = mock(ReservationService.class);
        var consumer = new ReservationMessageConsumer(service);

        assertThrows(InvalidReservationMessageException.class, () ->
                consumer.on(new InventoryReservationRequested(
                        UUID.randomUUID(),
                        UUID.randomUUID(),
                        "SKU-01",
                        0
                ))
        );

        verifyNoInteractions(service);
    }
}
```

The test proves **invalid messages are rejected at the boundary and the use case is not called**. It **does not** prove Spring Kafka will skip retrying this exception or publish to the DLT. That is the job of integration tests using the real error handler.

Do not write a unit test calling `consumer.on(...)` three times and claim you tested Kafka retries: that is just three manual method calls, checking neither backoff, acknowledgments, nor the recoverer.

## 9. Retry Integration Test: Transient Failure Followed by Recovery

The goal is verifying the **real listener container + error handler**. Use Kafka Testcontainers for transport, while mocking `ReservationService` to deterministically control failure counts.

Assume the test configures:

- Spring Boot/JUnit Jupiter with `@SpringBootTest`.
- Kafka Testcontainers, source topic, and DLT.
- `KafkaTemplate<Object, Object>` with JSON serializer, consumer with compatible JSON deserializer.
- `ReservationKafkaErrorConfiguration` loaded and wired as `CommonErrorHandler`.
- A `@MockitoBean ReservationService` to script invocations.
- Broker/consumer readiness suited to the test environment.

The test focuses on the processing path:

```java
@Test
void transientFailureIsRetriedThenSucceeds() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    doThrow(new IllegalStateException("temporary unavailable"))
            .doThrow(new IllegalStateException("temporary unavailable"))
            .doNothing()
            .when(reservations)
            .reserve(eventId, orderId, "SKU-01", 2);

    var request = new InventoryReservationRequested(
            eventId, orderId, "SKU-01", 2
    );

    kafka.send("inventory.reserve.v1",
            orderId.toString(), request)
            .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() ->
                    verify(reservations, times(3))
                            .reserve(eventId, orderId, "SKU-01", 2));
}
```

Relevant test imports:

```java
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
```

With `FixedBackOff(200L, 2L)` and a retried exception, we expect **initial attempt + two retries**, succeeding on the third attempt. Ensure the test does not have another retry layer inside the service altering call counts.

**Important limitation:** `verify(..., times(3))` observes invocations, but does not check database commits or idempotency. A test with the real service/database must confirm the final business effect occurred only once, especially when exceptions can be thrown **after** partial effects.

### Why Is Awaitility Needed?

The Kafka consumer runs on a listener thread, not the JUnit thread. `kafka.send(...).get(...)` waits for the producer result, **not for the consumer to finish processing**. Awaitility waits for an observable condition with a deadline instead of arbitrary `Thread.sleep(...)` calls.

## 10. Dead-Letter Integration Test: Contract-Violating Records

With `InvalidReservationMessageException` classified as non-retryable, a message with `quantity = 0` should be routed to the DLT rather than retried twice.

Reliable verification steps:

1. Start Kafka with both **source topic and DLT topic**.
2. Use a test producer to send an invalid message that is **still deserializable**.
3. Use a dedicated observer consumer subscribed to `inventory.reserve.v1.DLT`.
4. Wait for the record with matching `eventId`/`orderId`.
5. Assert payload/headers and confirm the business service was never invoked.
6. Ensure DLT messages are not consumed by another test before the observer reads them.

Example test body, assuming a helper `dltProbe` is subscribed to the DLT and provides `awaitRecordFor(eventId)`:

```java
@Test
void permanentValidationFailureIsDeadLettered() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    var invalid = new InventoryReservationRequested(
            eventId, orderId, "SKU-01", 0
    );

    kafka.send("inventory.reserve.v1",
            orderId.toString(), invalid)
            .get(10, TimeUnit.SECONDS);

    var record = dltProbe.awaitRecordFor(eventId);

    assertThat(record.topic())
            .isEqualTo("inventory.reserve.v1.DLT");
    assertThat(record.value()).isEqualTo(invalid);
    verifyNoInteractions(reservations);
}
```

**`dltProbe.awaitRecordFor` is an illustrative test helper, not a Spring Kafka API.** It can be implemented with `KafkaConsumer.poll(Duration)` or an equivalent test utility, using a dedicated group, timeout, and partition assignment wait mechanism. Never copy the snippet expecting the helper to exist automatically.

This test is strong enough to prove **the broker genuinely holds the DLT record**, stronger than verifying a mocked `DeadLetterPublishingRecoverer.accept(...)` call.

### Checking DLT Metadata

Beyond payload, verify relevant headers written by the recoverer, such as:

- Source topic and partition.
- Original offset if present.
- Exception type and error message.
- Correlation/event ID in payload or business headers.
- Timestamp, trace ID, tenant if used by the system.

Spring Kafka header names and formats may depend on version/configuration. Constants like `KafkaHeaders.DLT_ORIGINAL_TOPIC` and `KafkaHeaders.DLT_EXCEPTION_FQCN` are helpful when provided by the framework; tests should read headers via the actual version's API rather than asserting an exact fixed exception message string.

## 11. A Reusable Kafka Integration Test Skeleton

Example skeleton class wiring retry and DLT tests to infrastructure:

```java
// src/test/java/com/acme/shop/inventory/internal/
// ReservationFailureKafkaIT.java
package com.acme.shop.inventory.internal;

import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class ReservationFailureKafkaIT {

    @Container
    static final KafkaContainer KAFKA = new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
    );

    @DynamicPropertySource
    static void kafkaProps(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
    }

    @Autowired
    KafkaTemplate<Object, Object> kafka;

    @MockitoBean
    ReservationService reservations;

    @TestConfiguration
    static class Topics {

        @Bean
        NewTopic input() {
            return TopicBuilder.name("inventory.reserve.v1")
                    .partitions(1).replicas(1).build();
        }

        @Bean
        NewTopic dlt() {
            return TopicBuilder.name("inventory.reserve.v1.DLT")
                    .partitions(1).replicas(1).build();
        }
    }

    // Place @Test methods here.
}
```

**Skeleton limitations:**

- Requires configured Spring Kafka, Testcontainers, JUnit Jupiter, and Kafka serializer/deserializer; this snippet does not supply dependencies or JSON serde on its own.
- `@MockitoBean` fits Spring Framework 6.2+; on older versions, use the matching bean-replacement mechanism.
- `KafkaContainer` in `org.testcontainers.kafka` belongs to newer Testcontainers releases; align versions/images with your project's BOM.
- If the test uses the `IT` suffix, Maven Surefire may **not** run it automatically; configure Failsafe or the appropriate test runner.
- The DLT probe must still be declared separately; merely creating the DLT topic is **not enough** to observe records.
- In standalone tests, ensure `@TestConfiguration` is actually imported/loaded; you may use `@Import(ReservationFailureKafkaIT.Topics.class)` per project structure.

When reviewers see an integration test, verify **it actually runs in CI**, not just that it compiles or sits in `src/test/java`.

## 12. Deserialization Errors Occur Before the Listener

A malformed JSON message may fail to construct an `InventoryReservationRequested` object. Because the error happens before the listener method receives a payload, a unit test calling `on(...)` with an invalid object **is not enough**.

In Spring Kafka, `ErrorHandlingDeserializer` can wrap the real deserializer to surface error metadata through container mechanisms:

```yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.value.default.type: com.acme.shop.messaging.InventoryReservationRequested
        spring.json.trusted.packages: com.acme.shop.messaging
```

This is an illustrative JSON consumer config; type headers, trusted packages, and other serializer options must match the real producer.

**Do not automatically assume malformed message bytes will reach the DLT through the same JSON-serializing `KafkaTemplate<Object,Object>`.** The recoverer may require a Kafka producer supporting **raw `byte[]`** for deserialization-failed records, or a branched serializer configuration. Integration tests must **send actual malformed bytes** and assert the DLT has the expected payload/headers.

### Tests Should Cover Both Error Groups Separately

| Error Group | Example | Error Location | Observation Point |
| --- | --- | --- | --- |
| Valid JSON payload, invalid business input | `quantity = 0` | Inside `ReservationMessageConsumer.on` | `InvalidReservationMessageException` → DLT, no retry |
| Corrupted JSON/Avro | Bytes unreadable into contract | Deserializer layer | Error handler/recoverer handles via `ErrorHandlingDeserializer` and matching DLT serializer |

Never use a passing “quantity 0 goes to DLT” test to claim “any malformed JSON goes to DLT”. Those two branches execute at different layers.

## 13. Error Channels in Spring Integration Are a Different Concept

An **error channel** commonly seen in Spring Integration is a `MessageChannel` receiving `ErrorMessage`. When an integration flow/gateway/endpoint is configured to route errors to that channel, a handler receives exception details and failed message context.

Example channel and handler:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.annotation.ServiceActivator;
import org.springframework.integration.channel.PublishSubscribeChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.ErrorMessage;
import org.springframework.stereotype.Component;

@Configuration
class IntegrationErrorChannels {

    @Bean(name = "reservationErrors")
    MessageChannel reservationErrors() {
        return new PublishSubscribeChannel();
    }
}

@Component
class ReservationErrorObserver {

    @ServiceActivator(inputChannel = "reservationErrors")
    public void observe(ErrorMessage error) {
        Throwable cause = error.getPayload();
        // Example: forward to an observability/recovery service.
        // Do not merely log and assume error handling succeeded.
    }
}
```

**Important warning:** declaring a bean named `reservationErrors` **does not automatically route errors from `@KafkaListener` there**. You must configure an **integration flow/gateway/endpoint** or matching adapter that sends errors to this channel. Plain `@KafkaListener` typically uses Spring Kafka's `CommonErrorHandler` and recoverer mechanisms.

### Testing Error Channels at Two Levels

**Level 1 — handler receives `ErrorMessage`:** send a sample `ErrorMessage` to the configured channel and verify `ReservationErrorObserver`'s side effect. This level proves **handler wiring/logic**, not that real errors from an inbound adapter are routed there.

**Level 2 — integration flow routes real errors:** trigger an intentionally failing processing step and verify:

1. The error is represented as an `ErrorMessage` on the **right channel**.
2. The cause and original message/correlation details are preserved.
3. The channel consumer/handler applies the observability or recovery policy.
4. Errors are not “handled” by silently swallowing them when the contract requires the caller/broker to know about the failure.

Spring Cloud Stream or other binders have their own error channel mechanisms depending on version and configuration. Do not equate framework semantics merely because both use the name `errorChannel`.

## 14. Unit Testing Error Channels: Do Not Confuse “Sent Error” with “Handled Error”

An error handler may delegate to a monitoring port:

```java
package com.acme.shop.messaging.internal;

import org.springframework.integration.annotation.ServiceActivator;
import org.springframework.messaging.support.ErrorMessage;
import org.springframework.stereotype.Component;

@Component
class IntegrationErrorHandler {

    private final ErrorNoticeSink notices;

    IntegrationErrorHandler(ErrorNoticeSink notices) {
        this.notices = notices;
    }

    @ServiceActivator(inputChannel = "reservationErrors")
    public void onError(ErrorMessage message) {
        notices.record(message.getPayload());
    }
}

interface ErrorNoticeSink {
    void record(Throwable cause);
}
```

Plain Java unit test:

```java
@Test
void errorHandlerReportsCause() {
    ErrorNoticeSink notices = mock(ErrorNoticeSink.class);
    var handler = new IntegrationErrorHandler(notices);
    var cause = new IllegalStateException("integration failed");

    handler.onError(new ErrorMessage(cause));

    verify(notices).record(cause);
}
```

**This test only proves method logic**, not channel routing or Kafka recovery. A Spring Integration test must include the `reservationErrors` channel, configure the endpoint sending errors to that channel, and observe invocations generated by the **real flow**.

Also clarify whether sending error details to an error channel is the final action, or whether a **DLQ**, alert, or another retry is required. Logging/capturing an error does not by itself constitute a recovery policy.

## 15. Consumer Retries Differ from Producer Retries

Both sides can have independent retries:

| Where Failure Occurs | Relevant Mechanism | What Tests Must Clarify |
| --- | --- | --- |
| Producer fails to send because broker is unavailable | Producer send future/callback, publication registry, outbox, or producer retries | Message is eventually sent or failure is properly recorded/recovered |
| Broker holds record, listener throws exception | `DefaultErrorHandler`/container retry, retry topics, or recoverer | Listener attempt count, backoff, DLT |
| Consumer calls HTTP/DB and times out | Use-case retries, circuit breaker, or listener retries | Never accidentally **multiply retries** across layers |
| Listener returns before side effects commit | Transaction/ack boundary | Offsets/acks never mark incomplete work as done |
| Consumer cannot deserialize | `ErrorHandlingDeserializer`/error handler | DLT or malformed-bytes recovery branch |

A common trap is having **three retries in the HTTP client** and **three retries in the Kafka error handler**. The result can be far more external infrastructure calls than intended, causing overload or unwanted cost. In tests, verify the **retry owner** and total actual side-effect invocations.

`DefaultErrorHandler` handles Kafka listener failures, **not an earlier failed producer send future**. Do not try to prove producer recovery with a consumer retry test.

## 16. Dead Letters Are Not Trash Bins: Define a Reprocessing Workflow

Moving a failing record to a DLT/DLQ only finishes the **isolation** stage, without fixing the root cause.

An operational workflow should define:

1. **Identification:** which record is in the DLT, from which topic/partition/offset, and with what error.
2. **Triage:** bad schema, invalid business data, dependency outage, or code bug.
3. **Remediation:** fix data, fix consumer, update contract, or restore service.
4. **Controlled replay:** re-inject only after the cause is resolved; preserve `eventId` and proper correlation.
5. **Idempotency:** did the record already cause partial side effects? Could replay duplicate outcomes?
6. **Observability:** metrics/alerts for DLT backlog, retries exhausted, and recovery failures.
7. **Security:** retention, read permissions, and sensitive data inside payloads/error headers.

```mermaid
flowchart LR
    DLT[("Dead-letter topic / queue")] --> TRIAGE["Triage error"]
    TRIAGE --> FIX["Fix data, contract, or consumer"]
    FIX --> REPLAY{"Eligible for replay?"}
    REPLAY -->|"Yes"| INPUT[("Main processing topic/queue")]
    REPLAY -->|"Not yet"| HOLD["Hold and alert"]
    INPUT --> IDEMP["Consumer checks idempotency"]
```

**Never infinitely auto-replay** every record from DLT back to the main topic: an invalid message will form an overload loop. Replay tests should confirm **only fixed messages** are reprocessed and do not duplicate effects.

## 17. Idempotency and Transaction Boundaries During Retries

Suppose the consumer executes:

1. Decrement inventory.
2. Call an external service.
3. Throw a timeout exception before acknowledgment.

When Kafka retries, the consumer may re-run all three steps. **How many times the listener was called does not tell you how many final effects occurred.**

A common protective pattern:

```text
BEGIN TRANSACTION
  INSERT INTO processed_event(event_id) VALUES (...)  -- UNIQUE(event_id)
  UPDATE stock_reservation ...                        -- business effect
COMMIT
```

This is **pseudocode**, not verbatim SQL for every database. Recording the `processed_event` marker and executing the business effect should share the same transaction where appropriate. For effects **outside the transaction** such as a payment gateway, use idempotency keys/contracts with the partner and compensation policies if needed.

Tests to include:

- **Retry failing before commit:** final outcome is accurate.
- **Redelivery after commit:** same `eventId` does not create another reservation.
- **Two competing consumers:** unique constraint/transaction prevents parallel duplicate processing.
- **Failure right after external side effect:** retry does not trigger another unauthorized effect.
- **DLT then replay:** after fixing the cause, the record is processed idempotently.

`@ApplicationModuleTest` and `Scenario` are helpful for behavior inside the Spring context, while these database/broker guarantees require integration tests against real infrastructure.

## 18. RabbitMQ: Dead-Letter Queues and Nack Semantics Differ from Kafka

In RabbitMQ, messages can be routed from a main queue to a **dead-letter exchange (DLX)** and then to a **DLQ**, depending on queue arguments, policies, and bindings. Consumers can ack/nack/reject, choose whether to requeue, and use separate retry mechanisms.

| Aspect | Kafka | RabbitMQ |
| --- | --- | --- |
| Primary destination | Topic/partition | Exchange → queue/binding |
| Progress tracking | Offset/consumer group | Ack/nack/reject, queue delivery |
| Dead-letter branch | Usually DLT via configured recoverer | DLX/DLQ via policy or queue arguments |
| Retries | Error handler/backoff, retry topics, or other strategies | Requeue, retry queue/TTL, or advice/error handler |
| What to test | Topic, partition, DLT headers, offset, and side effects | Routing key/binding, ack/nack, DLX, side effects |
| Warning | DLT producer can fail | Continuous requeue can create a hot loop |

Do not blindly apply Spring Kafka's `DefaultErrorHandler` to `@RabbitListener`. To test RabbitMQ, use appropriate Spring AMQP configuration and broker integration tests (such as Testcontainers RabbitMQ), with a test observer for the DLQ and assertions after consumer processing.

**A message appearing in the DLQ does not mean the problem is solved**; establish a triage/replay policy similar to DLT.

## 19. Test Matrix for the Entire Error Path

| Scenario | Unit Test | Module/Contract Test | Broker/DB Integration | Expected Outcome |
| --- | --- | --- | --- | --- |
| Valid message | Listener mapping | Event/wire contract | Consumer + DB | Processed once per business rules |
| Permanently invalid input | Validation | Schema test | DLT/DLQ | No pointless retries; record isolated |
| Single DB timeout | Service fault simulation | Can test collaborator | Error handler retry | Retried and eventually succeeds |
| Prolonged DB timeout | Service fault simulation | — | Retries exhausted → DLT | Does not retry indefinitely |
| Undeserializable JSON | — | Serializer/fixture test | Raw bytes + error handler | Proper recovery, container stays healthy |
| Error in Spring Integration flow | Handler unit | Error channel integration | Add broker test if flow connects to broker | `ErrorMessage` reaches right channel |
| DLT publish fails | Recoverer/error policy unit | — | Broker fault test | Does not silently drop record |
| Redelivered message | Idempotency unit | — | DB + consumer duplicate test | One effective business change |
| DLT replay | — | Post-fix contract | End-to-end replay | No loops or duplicates |
| Module boundary change | `ApplicationModules.verify()` | `@ApplicationModuleTest` | Regression tests | No internal dependencies/cycles |

Every test must clearly specify its **trigger point**, **fault layer**, **observable**, and **termination condition**. If a test only observes an exception in a mock without observing a DLT record, it only tests part of the recovery path.

## 20. Diagnosing When Retries or DLT Fail to Work

When a failing message does not reach the DLT, check in order:

1. **Did the message reach the Kafka listener?** Topic, group, partition assignment, serializer, and container startup.
2. **Where did the exception happen?** Before listener (deserialization), inside listener, inside service, or in producer?
3. **Is the right error handler wired?** Is `CommonErrorHandler` attached to the exact listener container factory?
4. **Was the exception swallowed?** If the listener catches, logs, and returns, the container treats the record as succeeded.
5. **Is classification right?** Are permanent exceptions listed in `notRetryable`? Are transient errors misclassified as permanent?
6. **Is backoff right?** Do retry counts compound with retries inside the use case/HTTP client?
7. **Does the DLT exist?** Topic/partitions and producer write permissions.
8. **Is the DLT serializer right?** Valid payload objects differ from raw bytes that failed deserialization.
9. **Is there a real record in the DLT?** Is the test observer using a dedicated group, waiting for assignment, and filtering by correlation ID?
10. **Did recovery complete?** The DLT producer itself can fail; offset/ack handling depends on policy.
11. **Is there test interference?** Two tests sharing a topic/group can split partitions and steal records.
12. **Is error metadata sufficient?** Headers, trace ID, original topic, exception, and metrics.

```mermaid
flowchart TD
    START["Failing message not appearing in DLT"] --> ERR{"Did error happen before listener?"}
    ERR -->|"Yes"| DESER["Check ErrorHandlingDeserializer / raw-byte serde"]
    ERR -->|"No"| HANDLER{"Did exception reach Kafka error handler?"}
    HANDLER -->|"No"| CATCH["Check catch/log/return and factory"]
    HANDLER -->|"Yes"| POLICY{"Retry/classification right?"}
    POLICY -->|"No"| FIXPOLICY["Fix backoff and not-retryable rules"]
    POLICY -->|"Yes"| TOPIC{"Are DLT and producer working?"}
    TOPIC -->|"No"| INFRA["Topic, partition, ACL, serializer"]
    TOPIC -->|"Yes"| PROBE["Check test observer, group, correlation"]
```

**Do not fix failures merely by raising timeouts or retry counts.** An unprovisioned DLT topic or misconfigured deserializer will not start working just because you wait longer.

## 21. Combining with Spring Modulith Architecture Verification

In the example, `inventory`'s internal consumer uses `messaging.InventoryReservationRequested`. Under the default package model, that is the static edge **`inventory → messaging`**.

A JUnit architecture test:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` detects usage of another module's internal packages, cycles, and dependencies violating `allowedDependencies`. It **does not** execute listeners to prove retry counts, DLT, error channels, or idempotency. That is why these tests belong side by side:

- `ApplicationModules.verify()`: dependency structure.
- `@ApplicationModuleTest` and `Scenario`: in-module events/logic.
- Listener/error policy unit tests: validation, mapping, and error classification.
- Broker integration tests: error handlers, DLT/DLQ, serializers, retries.
- Database integration tests: transactions, duplicates, business effects.
- CI required checks: verification tests execute and block regressions.

A green module test does not prove the real DLT contains records; a green DLT integration test does not prove inter-module dependency directions are valid.

## 22. CI Quality: Do Not Leave Error Paths Tested Only Locally

Example CI pipeline:

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| STOP["Required check red"]
    ARCH -->|"Pass"| UNIT["Unit tests: listener and error policy"]
    UNIT -->|"Fail"| STOP
    UNIT -->|"Pass"| CONTRACT["Contract/serialization tests"]
    CONTRACT -->|"Fail"| STOP
    CONTRACT -->|"Pass"| BROKER["Kafka/RabbitMQ retry + DLT integration"]
    BROKER -->|"Fail"| STOP
    BROKER -->|"Pass"| DB["DB + idempotency/replay tests"]
    DB -->|"Fail"| STOP
    DB -->|"Pass"| PASS["Required checks passed"]
```

Build commands depend on project configuration:

```bash
# Common unit/module tests
./mvnw test
./gradlew test

# Maven lifecycle can run integration tests if Failsafe is configured
./mvnw verify

# Gradle check runs verification tasks declared by the project
./gradlew check
```

**Never assume** `ReservationFailureKafkaIT` runs during `mvn test`: `*IT` names typically belong to Maven Failsafe config, not Surefire's default pattern. If the team uses a separate Gradle `integrationTest` task, confirm it is wired into CI.

Testcontainers infrastructure requires runners with Docker and accessible images. Isolate test topics/groups, use dedicated `eventId` values, wait conditionally with deadlines, and collect logs/error handler output on timeout.

**Never turn errors into a green build via `@Disabled`, `-DskipTests`, `-x test`, `continue-on-error: true`, or `catch`-and-log.** Critical test jobs must be listed as required checks in rulesets/branch protection.

## 23. Self-Check Exercises

**Question 1.** A listener receives a bad message and throws `InvalidReservationMessageException`. A unit test asserts the exception. Has it proven the record reaches the DLT?

**Answer:** No. Unit tests do not run the Kafka error handler/recoverer. A broker integration test observing a real record in the DLT is required.

**Question 2.** `FixedBackOff(200L, 2L)` typically allows how many total processing attempts before recovery?

**Answer:** One initial attempt and two retries, i.e., at most **three listener invocations** for retryable errors under the illustrative policy.

**Question 3.** Why does an `ErrorMessage` appearing on a Spring Integration error channel not mean a Kafka record was sent to the DLT?

**Answer:** They are two mechanisms from different configuration flows. An error channel is a `MessageChannel` in an integration flow; a Kafka DLT requires a matching recoverer/producer and topic.

**Question 4.** A consumer catches all exceptions, logs them, and returns. Will the error handler know to retry?

**Answer:** Usually not. If the listener returns normally, the container treats processing as succeeded. Let appropriate exceptions propagate to the error handler, or implement an explicit error protocol.

**Question 5.** Malformed JSON fails before the listener receives an object. Does testing `quantity = 0` cover this branch?

**Answer:** No. You need raw-bytes/deserialization tests and matching `ErrorHandlingDeserializer`/DLT serializer configurations.

**Question 6.** When retrying after a timeout, `ReservationService` is called three times. Have you proven inventory only decreased once?

**Answer:** No. You need an integration test with the real service/database and an idempotency mechanism, especially when exceptions can occur after partial side effects.

**Question 7.** The DLT topic has the right name but lacks matching partitions. Will increasing the Awaitility timeout help?

**Answer:** No. You must provision the DLT and matching destination resolver/partitions; timeouts do not create partitions.

**Question 8.** A message already in the DLT is automatically replayed forever while its schema is still invalid. What is the risk?

**Answer:** Creates an error-processing loop, overloads the system, and hinders observability. Triage, fix the root cause, and replay under control.

**Question 9.** `ApplicationModules.verify()` passes, yet a deserializer bug stops the Kafka consumer from receiving messages. Is there a contradiction?

**Answer:** No. `verify()` checks static type relationships; transport/runtime errors must be caught by contract and broker integration tests.

**Question 10.** An `*IT` test is absent from CI reports even though `mvn test` passes. What should you do?

**Answer:** Inspect Maven Failsafe/Surefire or test runner configuration, ensure integration tests run in a mandatory job, and verify failures are surfaced.

## 24. Checklist Before Merging Retry/DLT Changes

- **Error classification:** transient vs. permanent errors are defined by business semantics, not arbitrarily across all exceptions.
- **Retry owner:** clear which layer retries; no accidental stacking across Kafka, HTTP, and services.
- **Bounded backoff:** limited attempt counts/duration, never stuck forever.
- **Error channels:** if using Spring Integration, flows genuinely route `ErrorMessage` to configured channels.
- **DLT/DLQ:** destinations are provisioned, publishable/consumable, storing required payloads and metadata.
- **Deserialization errors:** pre-listener malformed-bytes tests and matching DLT serializers exist.
- **Idempotency:** retries, restarts, and replays produce no unauthorized side effects.
- **Transactions:** commit/ack and publication/recovery reflect the right unit of work.
- **Test isolation:** dedicated correlation/event IDs, dedicated groups, and deadline-bounded polling.
- **Architecture:** `ApplicationModules.verify()` still protects public APIs, dependency directions, and acyclicity.
- **Module/integration:** `@ApplicationModuleTest`, event, database, and broker tests each fulfill their distinct roles.
- **CI:** error tests genuinely run, failures are never swallowed, and critical jobs are required checks.

**Key takeaway:** Retries handle recoverable errors, error channels route error information inside a configured integration flow, and dead letters isolate unprocessable messages. Merely asserting a listener throws an exception or logs **is not enough**: explicitly test **retry paths, error routing, DLT/DLQ records, and post-recovery business effects**. Combine those tests with `ApplicationModules.verify()`, `@ApplicationModuleTest`, database/integration tests, and CI quality gates to keep Spring Modulith architecture sound and messaging safe under failure.

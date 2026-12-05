# Verifying Events Do Not Leak Sensitive Data

## 1. Leakage boundary: an event can travel further than where it was published

In Spring Modulith, `ApplicationEventPublisher.publishEvent(...)` usually starts as a Java object inside the same application. However, an event can be observed by multiple listeners, recorded by the publication management mechanism, forwarded to a broker, routed to a dead-letter topic, or appear in logs and traces. Consequently, a sensitive field placed in an event risks **spreading to many places outside the original use case's scope**.

The lesson **"Verifying Events Do Not Leak Sensitive Data"** belongs to the **Security testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. In this module, `ApplicationModules.verify()` protects inter-module dependency rules, `@ApplicationModuleTest` tests module behavior, and event, database, integration, and CI quality-gate tests protect runtime boundaries. This lesson specifically proves that **sensitive input data does not enter published events or messages**.

Key distinctions to make:

| Leakage surface | Example | Why tests must check it |
| --- | --- | --- |
| **Application event** | `OrderPlaced` contains email or access token | Listeners/modules without a need-to-know still receive the data |
| **Serialized payload** | JSON sent to Kafka includes `deliveryAddress` | Payload may be stored and replicated multiple times |
| **Key and headers** | Kafka key is email, header contains `Authorization` | Inspecting only the body misses it |
| **Publication registry / outbox** | Publication record stores serialized event | Data can remain according to database retention |
| **Retry, DLT/DLQ** | Failed message is forwarded verbatim to another topic | Data crosses additional destinations and access permissions |
| **Logs, exceptions, tracing** | Logging full `event.toString()` or baggage containing PII | Data enters observability systems |
| **Fixtures and CI artifacts** | Test report prints raw JSON with a real token | Secrets can end up in logs/artifacts even when requests fail |

**Lesson invariant:** the input command *may* contain an email, address, and payment token; **the public event `OrderPlaced` and wire message `OrderPlacedWireV1` contain only `eventId` and `orderId`** (the wire message adds `schemaVersion`). This is an allow-list contract: any new field must be intentionally reviewed and accompanied by a test update.

**Do not equate "ID" with "harmless":** `orderId` or `eventId` can still be linkable to a person if the recipient has lookup access. Emit only necessary IDs, restrict topic read permissions, define retention, and enforce access control at consumers. These tests focus on preventing dissemination of **direct PII/credentials** and out-of-contract fields; they do not by themselves prove compliance with every privacy requirement.

## 2. Define permitted published data before writing code

Suppose the system receives an order placement operation with the following values:

| Input field | Sensitive? | Appears in `OrderPlaced`? | Notes |
| --- | --- | --- | --- |
| `orderId` | Linkable to a user | **Yes, required** | Business reference key; consumers must be authorized to read |
| `eventId` | Event identification metadata | **Yes, required** | Correlation/dedup; not derived from PII |
| `customerEmail` | PII | **No** | Store/look up only where authorized and needed |
| `deliveryAddress` | PII | **No** | Do not broadcast to every subscriber |
| `paymentToken` | Sensitive credential/reference, even if short-lived | **No** | Goes only to the authorized payment port, never logged |
| `schemaVersion` | Contract metadata | Only in **wire DTO** | Carries no customer data |

**Design rules:**

1. Use a field **allow-list** for events instead of serializing an entire request/entity and trying to strip a few fields.
2. Separate **commands containing input data** from **minimal domain events** and **transport DTOs**.
3. Never put `paymentToken`, bearer JWTs, passwords, private keys, or card data into events, headers, keys, or audit logs.
4. Do not use `customerEmail` as a Kafka key just to partition by buyer; keys can be visible in operational tooling.
5. If a consumer genuinely needs a delivery address, design a **separate contract/stream with explicit access control, retention, and purpose limitation**; do not turn a general event into a copy of all PII.
6. Never derive `eventId` from PII—for example, unsalted email hashes or embedding customer IDs. Hashed values can still be linked or guessed.

### Do not put real secrets into tests

This lesson uses recognizable synthetic markers to detect leaks:

```text
customerEmail   = synthetic.person@example.invalid
deliveryAddress = SENTINEL-PRIVATE-ADDRESS-712
paymentToken    = synthetic-not-a-live-payment-token-712
```

The `example.invalid` domain and the token above **have no authentication value**. They are not real personal data or active sandbox credentials. In CI, never inject production or sandbox keys just to test event privacy.

## 3. Design an end-to-end flow with minimal events

Example with two application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── PlaceOrderInput.java
│   ├── OrderPlacement.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── OrderPlacementService.java
│       ├── OrderStore.java
│       └── PaymentAuthorizationPort.java
└── messaging
    ├── OrderPlacedWireV1.java
    └── internal
        └── OrderPlacedKafkaPublisher.java
```

`orders` receives sensitive data in the command and calls narrowly scoped internal ports. The `OrderPlaced` event resides in the module API so permitted consumers can reference it, yet it **does not** carry email, address, or payment token. `messaging` translates the event into a broker-ready payload.

```mermaid
flowchart LR
    IN["PlaceOrderInput<br/>email / address / token"] --> SVC["orders.internal.OrderPlacementService"]
    SVC --> STORE["OrderStore<br/>email + address"]
    SVC --> PAY["PaymentAuthorizationPort<br/>payment token"]
    SVC --> EVT["OrderPlaced<br/>eventId + orderId"]
    EVT --> ADAPTER["messaging.internal publisher"]
    ADAPTER --> WIRE["OrderPlacedWireV1<br/>schema + IDs"]
    WIRE --> KAFKA[("Kafka topic")]
    TEST["Security tests"] -.->|"Allow-list & negative assertions"| EVT
    TEST -.->|"Read raw bytes, key, headers"| KAFKA
```

### Input command: do not auto-generate a `toString()` that exposes tokens

A Java `record` auto-generates `toString()` with all components. For inputs containing tokens, **never log the whole record**. This example uses a regular class and explicitly redacts sensitive fields:

```java
// src/main/java/com/example/shop/orders/PlaceOrderInput.java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;

public final class PlaceOrderInput {

    private final UUID orderId;
    private final String customerEmail;
    private final String deliveryAddress;
    private final String paymentToken;

    public PlaceOrderInput(
            UUID orderId,
            String customerEmail,
            String deliveryAddress,
            String paymentToken) {
        this.orderId = Objects.requireNonNull(orderId);
        this.customerEmail = Objects.requireNonNull(customerEmail);
        this.deliveryAddress = Objects.requireNonNull(deliveryAddress);
        this.paymentToken = Objects.requireNonNull(paymentToken);
    }

    public UUID orderId() { return orderId; }
    public String customerEmail() { return customerEmail; }
    public String deliveryAddress() { return deliveryAddress; }
    public String paymentToken() { return paymentToken; }

    @Override
    public String toString() {
        return "PlaceOrderInput[orderId=" + orderId
                + ", sensitiveFields=REDACTED]";
    }
}
```

`toString()` redaction is one defensive layer, **not a guarantee that the token cannot leak by another path**. Never log raw request bodies, serialize input into events, or include `paymentToken` in exceptions.

### Public API and domain event

```java
// src/main/java/com/example/shop/orders/OrderPlacement.java
package com.example.shop.orders;

public interface OrderPlacement {
    void place(PlaceOrderInput input);
}
```

```java
// src/main/java/com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId
) {
}
```

This is an **event allow-list**: only two IDs. There are no `customerEmail`/`deliveryAddress`/`paymentToken` fields, and it never embeds `PlaceOrderInput` or internal entities.

### Service publishing the event after completing the example's steps

```java
// src/main/java/com/example/shop/orders/internal/
// OrderPlacementService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.OrderPlacement;
import com.example.shop.orders.PlaceOrderInput;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderPlacementService implements OrderPlacement {

    private final OrderStore store;
    private final PaymentAuthorizationPort payments;
    private final ApplicationEventPublisher events;

    OrderPlacementService(
            OrderStore store,
            PaymentAuthorizationPort payments,
            ApplicationEventPublisher events) {
        this.store = store;
        this.payments = payments;
        this.events = events;
    }

    @Override
    public void place(PlaceOrderInput input) {
        store.save(
                input.orderId(),
                input.customerEmail(),
                input.deliveryAddress()
        );
        payments.authorize(input.orderId(), input.paymentToken());

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), input.orderId()
        ));
    }
}
```

Two internal ports:

```java
// src/main/java/com/example/shop/orders/internal/OrderStore.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface OrderStore {
    void save(UUID orderId, String email, String deliveryAddress);
}
```

```java
// src/main/java/com/example/shop/orders/internal/
// PaymentAuthorizationPort.java
package com.example.shop.orders.internal;

import java.util.UUID;

interface PaymentAuthorizationPort {
    void authorize(UUID orderId, String paymentToken);
}
```

**Intentional scope limit of this example:** the code focuses on **event data minimization**, not a full production payment workflow. In a real system, calling a payment provider and writing to a database require transactions, idempotency, error recovery, and dedicated PII storage policies; do not treat these sequential calls as an atomic guarantee. Tests will replace both ports with Mockito to avoid sending PII to a database or real provider.

## 4. Transport DTO and publisher: preserve the allow-list down to bytes

Wire contract of the `messaging` module:

```java
// src/main/java/com/example/shop/messaging/
// OrderPlacedWireV1.java
package com.example.shop.messaging;

import java.util.Objects;
import java.util.UUID;

public record OrderPlacedWireV1(
        int schemaVersion,
        UUID eventId,
        UUID orderId
) {
    public OrderPlacedWireV1 {
        if (schemaVersion != 1) {
            throw new IllegalArgumentException(
                    "Only wire schema V1 is supported"
            );
        }
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
    }
}
```

Adapter receiving the Spring event and sending to Kafka:

```java
// src/main/java/com/example/shop/messaging/internal/
// OrderPlacedKafkaPublisher.java
package com.example.shop.messaging.internal;

import com.example.shop.messaging.OrderPlacedWireV1;
import com.example.shop.orders.OrderPlaced;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.event.EventListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedKafkaPublisher {

    private final KafkaTemplate<String, OrderPlacedWireV1> kafka;
    private final String topic;

    OrderPlacedKafkaPublisher(
            KafkaTemplate<String, OrderPlacedWireV1> kafka,
            @Value("${app.messaging.order-topic}") String topic) {
        this.kafka = kafka;
        this.topic = topic;
    }

    @EventListener
    void on(OrderPlaced event) {
        var message = new OrderPlacedWireV1(
                1, event.eventId(), event.orderId()
        );

        kafka.send(topic, event.orderId().toString(), message);
    }
}
```

What is and is not sent:

- Kafka **value**: JSON of `OrderPlacedWireV1`, containing only `schemaVersion`, `eventId`, `orderId`.
- Kafka **key**: `orderId`, never email or token.
- Kafka **headers**: does not deliberately add `Authorization` or PII.
- Java package/class type headers: disabled in the configuration below to avoid coupling the wire contract to Java class names.

Illustrative producer configuration:

```yaml
app:
  messaging:
    order-topic: orders.placed.v1

spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        spring.json.add.type.headers: false
```

`KafkaTemplate.send(...)` runs asynchronously; calling it **does not prove** the broker received the message or a consumer processed it. The end-to-end test in the next section will **poll raw bytes from a real broker**, rather than relying solely on Mockito `verify(kafka).send(...)`.

**Subtle point:** disabling Java type headers does not eliminate every header added by other framework or custom interceptors. Security tests must **inspect actual Kafka record headers**, not rely only on YAML.

## 5. End-to-end example: command with markers → Kafka record without markers

This test exercises the path:

**`OrderPlacement.place(...)` → Spring `OrderPlaced` → `@EventListener` publisher → Kafka `JsonSerializer` → Kafka broker → test consumer reading bytes**.

Ports that persist PII or authorize payments are mocked. Thus, the test uses **synthetic markers** to prove input data reaches the right collaborators without **entering the payload, key, or headers**.

### Kafka Testcontainers and Spring context

```java
// src/test/java/com/example/shop/orders/internal/
// OrderEventNoLeakIT.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlacement;
import com.example.shop.orders.PlaceOrderInput;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
@Import(OrderEventNoLeakIT.TestTopics.class)
class OrderEventNoLeakIT {

    static final String TOPIC =
            "orders.placed.it." + UUID.randomUUID()
                    .toString().replace("-", "");

    @Container
    static final KafkaContainer KAFKA =
            new KafkaContainer(
                    DockerImageName.parse("apache/kafka:3.8.0")
            );

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers
        );
        registry.add("app.messaging.order-topic", () -> TOPIC);
    }

    @TestConfiguration
    static class TestTopics {
        @Bean
        NewTopic ordersTopic() {
            return TopicBuilder.name(TOPIC)
                    .partitions(1).replicas(1).build();
        }
    }

    @Autowired
    OrderPlacement orders;

    @MockitoBean
    OrderStore store;

    @MockitoBean
    PaymentAuthorizationPort payments;

    private final ObjectMapper json = new ObjectMapper();

    // @Test method in the same class is shown below.
}
```

**Execution prerequisites:** Spring Boot/Spring Kafka, Jackson 2, JUnit Jupiter, Testcontainers Kafka/JUnit, and Docker; `@MockitoBean` belongs to Spring Framework 6.2+; the `KafkaContainer` path illustrates a compatible Testcontainers generation. If your project uses different versions, align dependencies/BOM and APIs accordingly. `NewTopic` requires Spring Kafka admin to be configured for topic creation. The real application needs implementations for the ports in production; in tests they are replaced by Mockito.

Do not use any **real payment token or email** anywhere in the example.

### Test body: reading raw value, key, and headers

Place this method **inside `OrderEventNoLeakIT`**, alongside the test setup above:

```java
@Test
void sensitiveInputDoesNotAppearInPublishedRecord()
        throws Exception {

    String email = "synthetic.person@example.invalid";
    String address = "SENTINEL-PRIVATE-ADDRESS-712";
    String paymentToken =
            "synthetic-not-a-live-payment-token-712";
    UUID orderId = UUID.randomUUID();

    Properties settings = new Properties();
    settings.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            KAFKA.getBootstrapServers());
    settings.put(ConsumerConfig.GROUP_ID_CONFIG,
            "privacy-probe-" + UUID.randomUUID());
    settings.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    settings.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);
    settings.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            ByteArrayDeserializer.class);

    try (var probe = new KafkaConsumer<String, byte[]>(settings)) {
        probe.subscribe(List.of(TOPIC));

        long assignmentDeadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(10);
        while (probe.assignment().isEmpty()
                && System.nanoTime() < assignmentDeadline) {
            probe.poll(Duration.ofMillis(100));
        }
        assertThat(probe.assignment()).isNotEmpty();

        orders.place(new PlaceOrderInput(
                orderId, email, address, paymentToken
        ));

        ConsumerRecord<String, byte[]> found = null;
        long messageDeadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(20);

        while (found == null
                && System.nanoTime() < messageDeadline) {
            for (var candidate :
                    probe.poll(Duration.ofMillis(200))) {
                if (orderId.toString().equals(candidate.key())) {
                    found = candidate;
                    break;
                }
            }
        }

        assertThat(found)
                .as("A message for this test's orderId")
                .isNotNull();

        String raw = new String(
                found.value(), StandardCharsets.UTF_8
        );
        var payload = json.readTree(raw);

        Set<String> fields = new HashSet<>();
        payload.fieldNames().forEachRemaining(fields::add);

        // Positive allow-list: unknown fields must fail this test.
        assertThat(fields).containsExactlyInAnyOrder(
                "schemaVersion", "eventId", "orderId"
        );
        assertThat(payload.path("schemaVersion").asInt())
                .isEqualTo(1);
        assertThat(payload.path("orderId").asText())
                .isEqualTo(orderId.toString());
        assertThat(UUID.fromString(
                payload.path("eventId").asText()))
                .isNotNull();

        assertThat(found.topic()).isEqualTo(TOPIC);
        assertThat(found.key()).isEqualTo(orderId.toString());

        // Negative assertions on the real serialized JSON.
        assertThat(raw).doesNotContain(
                email, address, paymentToken
        );
        assertThat(found.key()).doesNotContain(
                email, address, paymentToken
        );

        for (var header : found.headers()) {
            assertThat(header.key()).doesNotContain(
                    email, address, paymentToken
            );
            if (header.value() != null) {
                String value = new String(
                        header.value(),
                        StandardCharsets.UTF_8
                );
                assertThat(value).doesNotContain(
                        email, address, paymentToken
                );
            }
        }
    }

    // Proves the data reached the right internal ports,
    // rather than the test skipping command processing altogether.
    verify(store).save(orderId, email, address);
    verify(payments).authorize(orderId, paymentToken);
}
```

Additional imports required in the class above:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Properties;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.Test;
```

### What the test actually proves

- The use case receives all synthetic inputs and calls internal ports with the right arguments.
- The use case creates the event and the real adapter sends a record to the test Kafka topic.
- **Actual bytes on the broker** carry only the three allow-listed fields.
- The message key is `orderId`, never email or token.
- Observed headers contain none of **this scenario's synthetic markers**.
- The test selects only the record with its own `orderId`, avoiding confusion with another test's messages.

This test does **not** prove no future plugin/handler can leak, nor does it automatically verify the database publication registry, DLT/DLQ, or other log levels. Those paths must be verified separately when enabled.

**Why use `ByteArrayDeserializer` instead of only a DTO round-trip?** A typed consumer using the current serializer might ignore/remap schema changes and still deserialize cleanly; reading raw bytes lets you catch both **unexpected extra fields** and sensitive markers.

**Why combine an allow-list and a deny-list?** The allow-list catches new fields even with innocent names containing sensitive data; the marker deny-list diagnoses which values leaked. Checking only `!json.contains("password")` cannot catch leaks inside a `details` field.

## 6. Focused module test: prove the domain event contains no PII

Not every check needs Kafka or Docker. A fast `@ApplicationModuleTest` can verify the **event object emitted by the command** and its field contract.

```java
// src/test/java/com/example/shop/orders/internal/
// OrderEventPrivacyModuleTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.OrderPlacement;
import com.example.shop.orders.PlaceOrderInput;
import java.lang.reflect.RecordComponent;
import java.util.Arrays;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderEventPrivacyModuleTests {

    @Autowired
    OrderPlacement orders;

    @MockitoBean
    OrderStore store;

    @MockitoBean
    PaymentAuthorizationPort payments;

    @Test
    void applicationEventHasOnlyApprovedFields(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        var input = new PlaceOrderInput(
                orderId,
                "synthetic.person@example.invalid",
                "SENTINEL-PRIVATE-ADDRESS-712",
                "synthetic-not-a-live-payment-token-712"
        );

        scenario.stimulate(() -> orders.place(input))
                .andWaitForEventOfType(OrderPlaced.class)
                .matching(event ->
                        event.orderId().equals(orderId))
                .toArrive();

        var fields = Arrays.stream(
                    OrderPlaced.class.getRecordComponents()
                )
                .map(RecordComponent::getName)
                .toList();

        assertThat(fields).containsExactlyInAnyOrder(
                "eventId", "orderId"
        );
    }
}
```

This test provides **two distinct pieces of evidence**:

1. `Scenario.stimulate(...)` calls the real use case and waits for the event **emitted by the use case**, rather than publishing an input event and re-observing it.
2. Reflection on `OrderPlaced` checks the allow-list of **record component names**. If anyone adds `customerEmail`, `deliveryAddress`, or `paymentToken` to the event, the test fails.

**Limitation:** this does not yet verify wire JSON bytes, Kafka headers, or whether another listener adds sensitive data when sending to a broker. Therefore, fast module tests **complement** rather than replace the end-to-end broker test in section 5.

If your Spring Modulith version or test context causes `Scenario` or bean mocks to behave differently, align APIs and bootstrapping with your project's version. Never expose `orders.internal` implementations as public module APIs just for testing.

## 7. Places easily overlooked: registry, retry/DLT, logs, and observability

### Publication registry, outbox, and database

When using Spring Modulith's event publication registry or a transactional outbox, publication/payload data may be persisted in a **database** depending on the specific adapter, configuration, and version. If a public event contains an email or token, **both the broker and the publication store may retain copies**.

Tests must determine:

- Which columns or documents store serialized events/payloads?
- Do stored records contain **only the two IDs of the published event**, or a serialized request/entity?
- Who has read access to the publication table/outbox?
- How long do failed/retrying publications retain payloads?
- When cleanup or retention runs, is data deleted according to policy?

**There is no single fixed table name or storage format across all versions** of Spring Modulith and all publication registry implementations. For your system, inspect the actual storage adapter and run test queries against a test DB instance; never assert against an assumed table name and conclude everything is safe.

### Dead-letter, retry topics, and error handlers

Even if the input Kafka record follows the contract, an error handler or recoverer might route a failed record to `orders.placed.v1.DLT`. Then you must verify:

- The DLT receives the **minimal original payload** rather than the full exception/request.
- Error headers contain no tokens, raw Authorization, or personal data.
- The DLT topic/queue has proper permissions, retention, and cleanup.
- Recovery logs do not print the entire Kafka record when a message is malformed.
- DLT observer tests use a **separate consumer group** and filter by `eventId`/`orderId`.

With RabbitMQ, similarly inspect DLX/DLQ, routing keys, message properties, and exception/retry mechanisms. **Do not assume a DLT/DLQ exists just because an error handler is configured**; configure and test the actual runtime path.

### Logs, exceptions, tracing, and metric tags

A common mistake:

```java
// Do not use on objects with sensitive fields:
logger.info("Processing place order: {}", input);
```

In the example, `PlaceOrderInput.toString()` redacts sensitive fields, yet this **is only local defense**; a filter or interceptor could still log the raw JSON body before constructing the object.

Places to audit:

- HTTP request/response logging (including Authorization headers).
- Kafka producer/consumer interceptors and exception stack traces.
- `MDC`, tracing baggage, span attributes, and metric labels.
- Event debug logs or auto-generated `toString()` on records containing PII.
- Test failure output, CI console logs, and artifacts.

**Rule:** never put email, address, or tokens into metric labels or span tags with broad read access. If traces need correlation, use minimal event/order IDs, recognizing that IDs can still link back to a user.

### Testing logs with a synthetic marker

If the project has logging/capture test infrastructure, use a fake marker to trigger the exact error path:

```java
String fakeToken = "synthetic-not-a-live-payment-token-712";

// Trigger the real code path, including the exception/retry under test.
// capturedOutput is the console/log output collected by the test harness:
assertThat(capturedOutput).doesNotContain(fakeToken);
```

`capturedOutput` is a variable provided by the test fixture (such as `OutputCaptureExtension` or a test appender), **not a built-in Spring Modulith API**. A test that merely confirms empty output lacks a token **has no value**: you must prove the relevant code path ran and log capture actually collected the expected output.

## 8. Negative tests, proof limits, and anti-patterns

### Intentional regression checks

On an experimental branch, modify the event:

```java
// Intentional regression, must fail the allow-list test.
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String customerEmail
) {
}
```

Then:

- `OrderEventPrivacyModuleTests` must fail because the event gained a field.
- If an adapter "copies the whole event" to JSON, the raw-byte test must also fail because the schema contains an unknown field.
- With the current adapter mapping only `eventId` and `orderId`, however, the raw-byte test **might still pass** even though the application event already carries PII. This is why **both tests** must be kept at the two boundaries.

Another check: alter the publisher to put `customerEmail` into a Kafka header or use email as the key. Then **the header/key check** must fail even though the JSON payload is unchanged.

**Do not immediately edit golden fixtures or allow-lists to make tests green** when a new field appears. First review its purpose, consumer permissions, retention, and privacy impact. If the business truly needs the field, make an intentional contract change alongside a data classification check.

### Common anti-patterns

| Anti-pattern | Risk | Test or fix |
| --- | --- | --- |
| Event contains the entire `PlaceOrderInput` | Email/address/token reaches all subscribers | Event record allow-list |
| Serializing JPA entities or internal DTOs | Leaks object graphs, PII, lazy proxies, and DB schema | Minimal wire DTO |
| Using email as the Kafka key | PII visible in broker tooling | Key by orderId/UUID when appropriate |
| Asserting only that JSON lacks a `password` key | PII may hide inside `details` | Exact field allow-list + sentinel |
| Inspecting only the JSON body | Headers/keys can still leak | Raw-byte broker test including metadata |
| DLT/retry copies the full exception | Exposes request/headers in errors | Recovery contract test + log sanitization |
| Logging `event.toString()` on records with PII | Data enters SIEM/CI logs | Data minimization, log capture |
| Storing raw payload in outbox/publication registry | Exposed via DB and backups | Check serialization/storage/retention |
| Using real API tokens as markers | Immediate leakage from tests | Only synthetic nonfunctional markers |
| Testing only that publisher was called | Does not prove bytes actually sent | Testcontainers raw observer |
| Using `Thread.sleep(100)` and concluding no leak | Consumer may not have processed yet | Wait for record/side effect with deadline and correlation |
| Treating IDs as absolute anonymity | Can still be linked back to users | Least privilege, retention, access control |

### State negative scope accurately

A test proves **there is no PII in the record it read**; it cannot prove **no future message** or **no other system** ever holds the data. To reach a reliable conclusion, combine:

1. Schema allow-lists for events and wire DTOs.
2. Broker tests inspecting data post-serialization plus all observed keys and headers.
3. Tests for error, retry, DLT, and storage branches when they actually exist.
4. Reviews of logging/tracing/metrics and permissions/retention.
5. CI constraints against adding fields or skipping tests.

Do not merely increase the wait time of a negative test. Confirm the producer/consumer path **completed a positive action**, and only then assert the absence of markers on the observed data.

## 9. Verifying module boundaries and CI quality

### Architecture gates differ from privacy gates

Java dependency paths in the example:

- `messaging.internal.OrderPlacedKafkaPublisher` depends on `orders.OrderPlaced` → the `messaging → orders` edge is valid if module rules permit it.
- `orders.internal.OrderPlacementService` calls only `OrderStore` and `PaymentAuthorizationPort` inside the module's implementation.
- Other consumer modules, if any, should depend only on the public API or published wire contract; never import `orders.internal` to fetch email or tokens.

Architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesStayValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` detects package violations, module cycles, and `allowedDependencies` violations when declared. It **does not** prove event payloads lack emails or secrets. A module that fully obeys dependency rules can still publish events containing PII.

Conversely, passing JSON payload tests does not guarantee modules are not importing each other's implementation details. **Both gates complement, rather than replace, each other.**

### Test matrix by data surface

| Risk | Test type | Primary assertion |
| --- | --- | --- |
| Sensitive field added to Java event | `@ApplicationModuleTest` + schema reflection | `OrderPlaced` has only `eventId`, `orderId` |
| Wire DTO mapping adds unexpected field | Jackson contract test | Exact JSON field allow-list |
| Key/header/value contains PII | Kafka Testcontainers raw observer | No markers; exact schema/key/headers |
| Data persisted in publication registry/outbox | DB integration if used | Stored payload matches allow-list; proper retention |
| DLT/retry message carries unwanted data | Broker failure test if used | DLT raw bytes/headers contain no markers |
| Exception/log leaks token | Output capture on error branch | No synthetic marker |
| Unauthorized caller reads data via event | Security/business integration | ACL/authorization and consumer access policy |
| Cross-module dependency violates rules | `ApplicationModules.verify()` | Zero static boundary violations |
| Tests skipped or CI lacks Docker | Pipeline validation | Reports show tests actually ran; failures turn check red |

### Quality gates by cost

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check fails"]
    ARCH -->|"Pass"| MOD["@ApplicationModuleTest: event allow-list"]
    MOD -->|"Fail"| BLOCK
    MOD -->|"Pass"| CONTRACT["JSON contract + synthetic marker"]
    CONTRACT -->|"Fail"| BLOCK
    CONTRACT -->|"Pass"| BROKER["Kafka Testcontainers raw bytes + metadata"]
    BROKER -->|"Fail"| BLOCK
    BROKER -->|"Pass"| EXTRA["Registry/DLT/log tests if used"]
    EXTRA -->|"Fail"| BLOCK
    EXTRA -->|"Pass"| OK["Required checks pass"]
```

Execution commands depend on build configuration:

```bash
# Maven unit/module/architecture tests discovered by Surefire
./mvnw test

# Maven verify if Failsafe/integration is configured
./mvnw verify

# Gradle test/check per linked verification tasks
./gradlew test
./gradlew check
```

**Note:** the example class `OrderEventNoLeakIT` may **not be executed by Maven Surefire during the `test` phase**; Maven Failsafe or a corresponding Gradle integrationTest task is needed, and you must inspect the JUnit report. Never treat a green job as proof a test ran if its name is absent from the report.

**CI must never inject real provider tokens** into these security-testing suites. Whenever event schemas or externalization adapters change, run both event allow-list tests and raw broker tests. Configure jobs as required checks, and never use `@Disabled` or `continue-on-error: true` for mandatory checks.

## 10. Checklist and self-check scenarios

Before merging a change involving application events, check:

- **Data inventory:** know which fields are PII, secrets, user-linkable, and their processing purpose.
- **Event allow-list:** `OrderPlaced` contains only `eventId`, `orderId`; never accepts full `PlaceOrderInput` or JPA entities.
- **Wire contract:** `OrderPlacedWireV1` carries a schema version and published fields only; never serializes full object graphs.
- **Metadata:** Kafka keys, headers, tracing, and metric labels contain no email, address, or payment token.
- **Test identity:** use synthetic sentinels, never real PII or credentials, including valid sandbox tokens.
- **Module tests:** `@ApplicationModuleTest`/`Scenario.stimulate` calls the real use case and checks the event object/schema; never re-observes a manually published event.
- **Broker tests:** Testcontainers reads raw bytes/headers/keys with a dedicated observer group; matches records by a fresh `orderId` with a bounded timeout.
- **Side channels:** if publication registry/outbox, retry/DLT, or log/tracing are enabled, corresponding storage/recovery/redaction tests exist.
- **Access control:** consumers, topics, and registries enforce least privilege; user-linkable IDs still require protection.
- **No secrets in outputs:** tokens never appear in exceptions, logs, JUnit assertion details, fixtures, or CI artifacts.
- **Architecture:** `ApplicationModules.verify()` and `allowedDependencies` enforce static boundaries, without replacing privacy tests.
- **CI:** verify test discovery, Docker/Testcontainers availability, branch required checks, and no-skip policies.

### Three self-check questions

**1.** The Java event lacks `paymentToken`, yet the Kafka test detects the token in a header. Does it pass?

**No.** The privacy contract covers **metadata as well**, not just the JSON body. Fix the producer/interceptor and test headers.

**2.** Broker JSON contains no PII, yet the publication registry stores the entire input command. Can you conclude it is safe?

**Not yet.** PII is still duplicated in the database, backups, and publication storage. Audit the registry/outbox implementation, access permissions, payload, and retention.

**3.** A counter-test adds `customerEmail` to `OrderPlaced`, yet Kafka bytes still contain only IDs. Why must it still be fixed?

**Because the application event is its own boundary.** Another listener or event publication store can observe the serialized or full Java event before the Kafka mapper filters it. The event allow-list test must block unapproved changes right at the source.

**Conclusion:** Verifying that events do not leak sensitive data means testing **the entire propagation path**, from public Spring events to broker bytes, keys/headers, publication registries, DLTs, and observability. Use **event/schema allow-lists + synthetic sentinels + raw broker tests**, confirming internal data sources still process properly while sensitive information never crosses the boundary. Combine `@ApplicationModuleTest`, `ApplicationModules.verify()`, appropriate database/integration tests, and CI required checks to protect both architecture and privacy as the system evolves.

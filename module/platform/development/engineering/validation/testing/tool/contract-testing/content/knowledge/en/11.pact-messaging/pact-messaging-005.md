# Verifying the Message Generation Function on the Producer Side

In an event-driven system, the **producer** does not wait for a consumer to send an HTTP request; instead, it proactively creates and emits messages, such as `PaymentCaptured` after payment succeeds. Event consumers typically depend on a specific set of fields: `paymentId`, `orderId`, `amount`, `currency`, event type, and payload format. A seemingly internal change to a DTO, serializer, or event-building logic can render the consumer unable to read the message even while publishing code to Kafka/RabbitMQ still runs without errors.

**Pact message provider verification** addresses the core of this problem: taking **message Pacts** created by consumers, asking the producer to generate **real messages from its own code**, and verifying contents (and metadata when specified/supported) against matching rules in the contract. In Pact JVM JUnit 5, a common implementation uses `MessageTestTarget` and a method annotated with `@PactVerifyProvider`.

This lesson belongs to the **Pact Messaging** chapter of the hands-on module on contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract. Its focus is **verifying the message generation function on the producer side**, without equating generating the right message with successful broker delivery.

> **Learning Objectives:** After this lesson, you will be able to link `expectsToReceive(...)` on the consumer with `@PactVerifyProvider(...)` on the producer; configure Pact JUnit 5 to invoke real message-generation functions; prepare `@State`; verify payloads and metadata within appropriate scope; distinguish contract tests from broker integration tests; and organize verification in CI/CD.

## 1. Running Example: Payment Captured Message

Suppose `payment-service` emits an event for `notification-service` to send a receipt email.

JSON payload expected by the consumer:

```json
{
  "paymentId": "PAY-42",
  "orderId": "ORD-42",
  "amount": 125000,
  "currency": "VND",
  "status": "CAPTURED"
}
```

Logical metadata:

```json
{
  "contentType": "application/json",
  "eventType": "PaymentCaptured",
  "schemaVersion": "1"
}
```

This is an **illustrative representation** of the two message parts, not a mandate that Kafka/RabbitMQ stores an identical envelope. In Kafka, the payload may be the record value while metadata maps to headers. In RabbitMQ, some values are message properties. Pact message contracts inspect fields defined at the **message layer**, whereas translation to broker protocol must be verified separately if the consumer depends on it.

`notification-service` needs to know:

- `paymentId` and `orderId` have structures the consumer can process.
- `amount` is an integer, not a JSON string.
- `currency` is strictly `VND` if the consumer only displays VND.
- `status` is `CAPTURED` when this message represents a completed payment.
- `contentType` indicates JSON, `eventType` assists routing, and `schemaVersion` guides schema deserialization.

### Two Distinct Testing Directions

**Consumer test:** the consumer receives a **sample message** from the Pact test framework, runs its own decoding/handling code, and generates a Pact.

**Producer verification:** the producer emits a **real message from its message-creation code**; Pact checks that output against the consumer-published contract.

A Kafka broker does not need to be running to test the *message generation function* in isolation, if broker components are outside that check's scope. However, that result does not yet prove publishing actually succeeds.

## 2. How Does Message Provider Verification Work?

```mermaid
sequenceDiagram
    participant C as Consumer message test
    participant B as Pact file / Broker
    participant V as Producer Pact verifier
    participant S as @State handler
    participant F as Real message factory
    C->>C: Define body, metadata, and matchers
    C->>B: Generate or publish message Pact
    V->>B: Fetch relevant Pacts
    B-->>V: Interaction and provider state
    V->>S: Prepare state if present
    V->>F: Invoke @PactVerifyProvider
    F-->>V: Payload bytes / message per API
    V->>V: Match against Pact
    V->>B: Publish result under provider version
```

Key components:

| Component | Owner | Role |
|---|---|---|
| `expectsToReceive(...)` | Consumer | Identifies the message interaction the consumer needs |
| `given(...)` | Consumer | Describes the condition the producer must prepare |
| Body + matching rules | Consumer | Data the consumer depends on |
| `@Provider(...)` | Producer | Identifies the pacticipant being verified |
| `MessageTestTarget` | Producer test | Directs verifier to the message-generation mechanism |
| `@State(...)` | Producer test | Sets up context prior to creating the message |
| `@PactVerifyProvider(...)` | Producer test | Supplies the real message for the matching interaction |
| `context.verifyInteraction()` | Producer test | Executes verification for a single invocation |
| Pact Broker | Pipelines | Manages contracts, versions, and verification results |

**Specifically:** `@PactVerifyProvider` marks a message-supplying method; it is not synonymous with a `@KafkaListener` or Spring listener annotation. On the standard verification path, the verifier invokes the producer method **to retrieve the message**, rather than asking the producer to publish and having a consumer read from a real broker.

## 3. Consumer Declares Message Pact Before Producer Verifies

To understand the producer side, you must see what it is proving. The consumer can define an interaction using `MessagePactBuilder`.

Illustrative Pact JVM DSL example:

```java
@Pact(
    consumer = "notification-service",
    provider = "payment-service"
)
MessagePact paymentCaptured(MessagePactBuilder builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("paymentId", "^PAY-[0-9]+$", "PAY-42")
        .stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
        .integerType("amount", 125000L)
        .stringValue("currency", "VND")
        .stringValue("status", "CAPTURED");

    return builder
        .given("payment PAY-42 has been captured")
        .expectsToReceive("a payment captured event")
        .withMetadata(Map.of(
            "contentType", "application/json",
            "eventType", "PaymentCaptured",
            "schemaVersion", "1"
        ))
        .withContent(body)
        .toPact();
}
```

Reading the parts:

- `@Pact` identifies `consumer` and `provider`.
- `given(...)` names the **provider state** to prepare on the producer side.
- `expectsToReceive("a payment captured event")` sets the **message interaction description**.
- `withMetadata(...)` puts **sample metadata values** into the Pact.
- `withContent(body)` describes the JSON content and matching rules.
- `toPact()` builds the message Pact for consumer tests to use and publish.

**The `expectsToReceive(...)` name is critical:** in the common Pact JVM `@PactVerifyProvider` integration, the producer annotation's value must **match the message interaction description**, not automatically the Java method name or the `given(...)` string.

### Difference Between Example and Matcher

`paymentId = "PAY-42"` is sample data. With matcher `^PAY-[0-9]+$`, other IDs matching the pattern are accepted. `currency = "VND"` and `status = "CAPTURED"` are declared via `stringValue` and thus are typically exact expectations.

`amount` uses `integerType`: Pact verifies integer type per the matching rule, without proving the amount was computed accurately from transaction data. Add business tests if the consumer depends on exact monetary calculations or line-item sums.

## 4. Consumer Message Tests Are Not Producer Verification

On the consumer side, the goal is running the message-receiving and handling code that `notification-service` genuinely uses.

Conceptual example:

```java
@Test
void consumerHandlesPaymentCapturedMessage() {
    byte[] sampleMessage = ...; // bytes supplied by Pact consumer test
    notificationHandler.handle(sampleMessage);

    assertThat(notificationRepository.wasSentFor("PAY-42"))
        .isTrue();
}
```

This is merely an **illustrative skeleton**, not a standalone Pact consumer test; how Pact JVM injects sample messages into tests depends on the API/version in use. The key idea: the consumer proves it can process a **sample message**.

The consumer **does not directly invoke** the producer message factory while running consumer tests. The message Pact is passed onward to provider verification afterward.

If `notification-service` invents an arbitrary sample JSON and passes assertions without emitting a Pact file containing the interaction, it has not yet joined the required consumer-driven contract workflow.

## 5. What Must the Producer Verify?

A message producer can span multiple layers:

```text
Payment domain model
        |
        v
PaymentCaptured event factory
        |
        v
JSON serializer / message converter
        |
        v
Broker publisher adapter
        |
        v
Kafka / RabbitMQ / messaging middleware
        |
        v
Consumer
```

This lesson focuses on testing the segment:

```text
Domain state -> message factory -> serialized message
```

Decide whether to include the **metadata envelope**. If the production factory only returns body bytes, a Pact test receiving body bytes may not protect headers attached by the publisher adapter. When metadata is a required contract, use a message-generation method returning both body and metadata supported by the Pact API, or add a dedicated test verifying the adapter.

### Requirements That Should Be Verified

1. All fields used by the consumer are present.
2. JSON field names are exact, e.g., `paymentId` rather than `payment_id` unless agreed.
3. Data types are right: `amount` is a JSON number; `currency` is a string.
4. Enums match: `status = CAPTURED`.
5. Serialization is right, not accidentally omitting fields via Jackson config.
6. Metadata is right if Pact interaction and verifier support checking it.
7. Message can be generated under the specific state with deterministic test data.

Whether the broker receives the message, routes to the right topic, preserves keys and headers, or retries properly are separate verifications.

## 6. Designing a Testable Production Message Generation Function

A clean design separates **message creation/serialization** from broker publishing.

Java/Spring example:

```java
package example.payment;

public record PaymentCaptured(
    String paymentId,
    String orderId,
    long amount,
    String currency,
    String status
) {}
```

A factory using the production `ObjectMapper`:

```java
package example.payment;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;

@Component
public final class PaymentMessageFactory {

    private final ObjectMapper objectMapper;

    public PaymentMessageFactory(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public byte[] paymentCapturedBytes(PaymentCaptured event)
            throws JsonProcessingException {
        return objectMapper.writeValueAsBytes(event);
    }
}
```

This factory **contains no JSON literals** in tests and does not depend on Kafka/RabbitMQ. It is **real production code**: using the exact DTO and serializer of the application. Tests calling the real factory catch, for example:

- DTO changing `amount` from `long` to `String`.
- Jackson naming strategy turning `paymentId` into `payment_id`.
- A serializer setting omitting the `currency` field.
- Factory code setting the wrong `status` enum or choosing a different DTO.

Of course, if the event is manually instantiated with status `CAPTURED`, the test does not yet prove all payment domain business rules compute that status correctly. Organize separate tests for payment domain logic.

### Why Not Put All Logic Inside `@PactVerifyProvider`?

This is an anti-pattern:

```java
@PactVerifyProvider("a payment captured event")
byte[] fakeMessage() {
    return """
      {"paymentId":"PAY-42","orderId":"ORD-42",
       "amount":125000,"currency":"VND","status":"CAPTURED"}
      """.getBytes(StandardCharsets.UTF_8);
}
```

It simply echoes back the data expected by the Pact; tests can pass even when **the production factory is broken**. This is not high-value producer verification.

Instead, the annotated method must **call real message-producing code**, with inputs established from test fixtures/state.

## 7. Configuring Producer Provider Verification with JUnit 5

With Pact JVM JUnit 5 integration supporting asynchronous messages under the `MessageTestTarget` model, a common skeleton looks like:

```java
import au.com.dius.pact.provider.junit5.MessageTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.PactVerifyProvider;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@Provider("payment-service")
@PactFolder("pacts")
@SpringBootTest
class PaymentProducerPactTest {

    @Autowired
    PaymentMessageFactory messageFactory;

    private PaymentCaptured preparedEvent;

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @State("payment PAY-42 has been captured")
    void paymentHasBeenCaptured() {
        preparedEvent = new PaymentCaptured(
            "PAY-42",
            "ORD-42",
            125000L,
            "VND",
            "CAPTURED"
        );
    }

    @PactVerifyProvider("a payment captured event")
    public byte[] producePaymentCaptured()
            throws JsonProcessingException {
        if (preparedEvent == null) {
            throw new IllegalStateException(
                "Provider state was not prepared"
            );
        }

        return messageFactory.paymentCapturedBytes(preparedEvent);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Sample scope:** This is an illustrative structure for **Pact JVM JUnit 5 message provider verification**; packages, method return types, message targets, and metadata-supply mechanisms may vary across Pact JVM/specification versions. The example requires Spring Boot/JUnit, appropriate Pact provider dependencies, a valid Pact file at `@PactFolder("pacts")`, the `PaymentMessageFactory` bean, and imports such as `JsonProcessingException`. Do not treat this as an independently buildable Java file by copying only a snippet.

**Strength:** `producePaymentCaptured()` does not hand-craft JSON. It calls the real `PaymentMessageFactory`, so verification checks **a payload serialized by production code**.

### Role of Each Annotation and Method

| Component | Meaning |
|---|---|
| `@Provider("payment-service")` | Provider name matching the consumer-published Pact |
| `@PactFolder("pacts")` | Loads local Pacts; can use Broker instead |
| `@SpringBootTest` | Loads Spring context/beans to use real factory |
| `MessageTestTarget` | Configures verifier for message interactions |
| `@State(...)` | Prepares input for the message factory |
| `@PactVerifyProvider(...)` | Supplies real message matching interaction description |
| `@TestTemplate` | Triggers each invocation from Pact |
| `context.verifyInteraction()` | Executes verification for the interaction |

When using Pact Broker, replace the local source with `@PactBroker` and configure appropriate selectors/tokens/versions. That does **not** change the meaning of `@PactVerifyProvider`.

## 8. Distinguishing Interaction Name from Provider State Name

These two strings serve different purposes:

```java
// Consumer side:
.given("payment PAY-42 has been captured")
.expectsToReceive("a payment captured event")
```

Producer side:

```java
@State("payment PAY-42 has been captured")
void paymentHasBeenCaptured() { ... }

@PactVerifyProvider("a payment captured event")
public byte[] producePaymentCaptured() { ... }
```

- `given` ↔ `@State`: **same precondition name**.
- `expectsToReceive` ↔ `@PactVerifyProvider`: **same message interaction description**.
- `provider = payment-service` ↔ `@Provider("payment-service")`: **same provider pacticipant name**.

These are three **different** bindings.

A very common mistake is writing:

```java
@PactVerifyProvider("payment PAY-42 has been captured")
```

when the real description is `a payment captured event`. The method will not be selected for the interaction; the verifier reports no message provider method found. **Do not fix it by changing `given` if the mismatch is in the description.**

### Name Diagnostic Table

| Consumer | Producer | Expected result |
|---|---|---|
| `@Pact(provider="payment-service")` | `@Provider("payment-service")` | Correctly identifies provider |
| `given("payment PAY-42 has been captured")` | `@State("payment PAY-42 has been captured")` | Setup runs |
| `expectsToReceive("a payment captured event")` | `@PactVerifyProvider("a payment captured event")` | Message-creation method selected |
| `expectsToReceive("payment captured")` | `@PactVerifyProvider("a payment captured event")` | Description mismatch |

Stable, business-meaningful names let multiple consumers share contracts without coupling to internal Java class/method names.

## 9. Why Do We Need `@State` When the Message Method Already Has Sample Data?

`@State` expresses the condition under which the producer can generate the message. For instance, `payment PAY-42 has been captured` may require:

- Transaction `PAY-42` exists.
- Status has transitioned to `CAPTURED`.
- Amount, currency, and order ID match.
- The domain event can be generated from the aggregate in that state.
- No side effects from previous interactions alter the output.

In simple examples, the state handler assigns a test record for the factory. In real applications, it can **prepare a repository/aggregate**, and the provider method calls the exact event-creation service that produces the message.

```java
@State("payment PAY-42 has been captured")
void capturedState() {
    fixture.prepareCapturedPayment(
        "PAY-42", "ORD-42", 125000L, "VND"
    );
}

@PactVerifyProvider("a payment captured event")
public byte[] produce() throws JsonProcessingException {
    PaymentAggregate aggregate =
        paymentRepository.findById("PAY-42").orElseThrow();

    PaymentCaptured event =
        paymentEventFactory.fromAggregate(aggregate);

    return messageFactory.paymentCapturedBytes(event);
}
```

`fixture`, `PaymentAggregate`, `paymentRepository`, and `paymentEventFactory` are illustrative application APIs, not classes provided by Pact. This pattern protects more producer layers than direct record assignment, but depends on database/transactions and therefore requires controlled setup and cleanup.

**`@State` is not a contract assertion.** It only prepares preconditions. The verifier still must call the method and compare output against the Pact. If the state handler succeeds yet the factory omits `currency`, verification must still fail.

## 10. What Return Type Should the Producer Method Have?

Depending on the Pact JVM version and provider verification API, the message-creation method can return:

- **`byte[]`**: serialized payload, well suited when the contract compares body as bytes/JSON.
- **`String`**: text payload that the runtime supports interpreting per content type.
- **A payload + metadata wrapper type** from Pact JVM, when metadata verification is needed and the version provides that API.
- Another structure supported by a **transport/message target plugin** in Pact V4 or another system.

**Not every return type is accepted by every Pact JVM version.** For example, `byte[]` is the classic illustrative choice with `MessageTestTarget`; before implementing, verify the method signatures supported by your active provider target.

### Choosing Between DTO and Bytes

If the product publishes JSON via `ObjectMapper`, verification should check the **serialized output** from that exact serializer. Returning a DTO and letting the test framework serialize with a different `ObjectMapper` can miss bugs:

- `paymentId` renamed due to Jackson naming strategy.
- Timestamp format differing across environments.
- Nullable field omitted due to serializer configuration.
- Enum serialized via `toString()` instead of canonical name.
- Monetary amount turned into a string.

This is why the `PaymentMessageFactory` example returns `byte[]`. It shows Pact the message close to the actual payload the producer intends to send.

## 11. Metadata: Right Body May Still Not Be Enough

Suppose the consumer dispatches messages based on:

```text
contentType = application/json
eventType = PaymentCaptured
schemaVersion = 1
```

If the factory only returns JSON bytes while the broker adapter attaches `eventType = PaymentFailed`, the consumer may process the wrong event or ignore the message. Pact message metadata can describe these expectations, yet **verification scope depends on the message target and API version in use**.

There are two valid strategies:

**Strategy A — Producer returns a message envelope:** The real message-generation function returns both payload and logical metadata; provider verification uses a supported wrapper type/method to pass both to Pact. Pact can then check returned metadata against the corresponding rules.

**Strategy B — Producer returns payload only:** The Pact provider method returns `byte[]` and focuses on JSON/body. A separate adapter test checks mapping from events to Kafka headers/RabbitMQ properties and routing details.

Do not declare `withMetadata(...)` on the consumer and assume **a provider test returning bytes verifies all metadata**. Check how your project's Pact provider target accepts metadata and whether matching rules apply.

### Illustrative Logical Envelope in Production

```java
public record OutgoingMessage(
    byte[] payload,
    Map<String, String> metadata
) {}

@Component
public final class PaymentMessageComposer {
    private final PaymentMessageFactory bodyFactory;

    public PaymentMessageComposer(PaymentMessageFactory bodyFactory) {
        this.bodyFactory = bodyFactory;
    }

    public OutgoingMessage compose(PaymentCaptured event)
            throws JsonProcessingException {
        return new OutgoingMessage(
            bodyFactory.paymentCapturedBytes(event),
            Map.of(
                "contentType", "application/json",
                "eventType", "PaymentCaptured",
                "schemaVersion", "1"
            )
        );
    }
}
```

`OutgoingMessage` here is an **application-defined type**. It is **not automatically** a return type understood by `@PactVerifyProvider`. Provider test adapters must convert it into the message + metadata shape supported by your **Pact JVM version**; Kafka/RabbitMQ adapters must convert it into the corresponding transport representation.

Crucial point: **never write fake metadata test logic differing from production metadata logic**. If a test constructs a contract-matching Map by hand while real publishing code builds different headers, Pact can give a false sense of security.

## 12. Evaluating Matching Rules in Message Bodies

Suppose the consumer Pact uses:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringMatcher("paymentId", "^PAY-[0-9]+$", "PAY-42")
    .stringValue("orderId", "ORD-42")
    .integerType("amount", 125000L)
    .stringValue("currency", "VND")
    .stringValue("status", "CAPTURED");
```

When the producer factory returns JSON:

```json
{
  "paymentId": "PAY-88",
  "orderId": "ORD-42",
  "amount": 240000,
  "currency": "VND",
  "status": "CAPTURED"
}
```

Individually, the `paymentId` regex and `amount` integer matcher pass, while **`orderId` exact** and other fields must also hold. This is the benefit: the producer can vary dynamic values that the consumer does not strictly depend on.

If the factory returns:

```json
{
  "paymentId": "PAY-88",
  "orderId": "ORD-42",
  "amount": "240000",
  "currency": "USD",
  "status": "CAPTURED"
}
```

then `amount` is a JSON string rather than an integer, and `currency` differs from the exact value. Verification must catch these violations.

**Matchers do not automatically verify business logic:** a negative amount is still an integer. A payment ID matching the regex may belong to the wrong transaction. When a specific relationship between `orderId` and `paymentId` is required, add suitable rules/states/business tests.

## 13. Isolating Data So Message Producer Verification Is Repeatable

State handlers and message factories must run reliably in test environments:

- Use payment fixtures with explicit IDs.
- Do not rely on payments that happened to exist in a shared staging database.
- Do not read the current wall-clock timestamp if the Pact locks an exact timestamp.
- Inject a fixed clock/instant or use compatible time matchers when appropriate.
- Do not generate uncontrolled random UUIDs if expectations require exactness.
- Do not let an earlier handler mutate aggregates for a later handler.
- If using a database, commit fixtures so the message factory/repository can observe them.
- Clean up caches, files, event stores, or auxiliary resources when needed.
- Never make the producer send real messages to a production broker inside `@State`.

### Tests Can Pass Once Yet Fail Under Parallel Execution

Suppose two interactions both write `PAY-42`:

```text
Interaction A: setup PAY-42 = CAPTURED
Interaction B: setup PAY-42 = REFUNDED
Interaction A: factory reads PAY-42 => REFUNDED (fail)
```

This is a **fixture race condition**, not a breaking change in producer code. Use dedicated databases/schemas, distinct IDs, state parameters, or prevent conflicting interactions from running in parallel. Never store the prepared event in a static mutable field shared across classes/workers.

In the simple test in section 7, the instance field `preparedEvent` is only suitable when the lifecycle guarantees invocations do not contend. If enabling parallel verification, switch to per-invocation fixtures or safer state isolation.

## 14. Provider State Parameters: Reusing Message Creation Methods

If consumers need the same event type for multiple payment IDs, Pact can describe parameterized states. Idea in Pact JSON:

```json
{
  "providerStates": [
    {
      "name": "a payment has been captured",
      "params": {
        "paymentId": "PAY-42",
        "orderId": "ORD-42",
        "amount": 125000
      }
    }
  ]
}
```

This is an **illustrative excerpt**, not a complete Pact file. On the provider side, a handler can accept a parameter map:

```java
@State("a payment has been captured")
void prepareCapturedPayment(Map<String, Object> params) {
    String paymentId = (String) params.get("paymentId");
    String orderId = (String) params.get("orderId");
    long amount =
        ((Number) params.get("amount")).longValue();

    fixture.prepareCapturedPayment(paymentId, orderId, amount);
}
```

Type conversion and method parameters depend on the Pact JVM version. Validate required keys and data types; never blindly cast `amount` to `Integer` because numbers parsed from JSON may belong to another `Number` class.

**Distinguish three kinds of names:**

1. Provider name: `payment-service`.
2. Provider state name: `a payment has been captured`.
3. Message interaction description: `a payment captured event`.

The `@PactVerifyProvider` method is still selected by **message description**, not by state parameters.

## 15. Provider State Generators and Dynamic Values

In some scenarios, the producer only generates a payment ID after state setup runs. Pact supports the concept of **provider state generators** in compatible versions/specs: the state handler supplies data to designated positions in the interaction.

Idea:

```text
Consumer Pact:
  given "a payment has been captured"
  example paymentId = PAY-42

Provider setup:
  creates new payment and gets id PAY-925

Provider generator:
  supplies id to configured location

Message factory:
  generates payload based on payment PAY-925
```

This mechanism is **distinct from matchers**. Matchers validate which values are allowed; generators supply values used during verification according to Pact runtime logic and support.

Do not assume returning a Map from `@State` suffices to substitute all message fields automatically. Declare generators properly per version and location, and inspect Pact output during verification. When dynamic IDs are unnecessary, using deterministic fixture IDs is simpler and more reliable.

## 16. Preparing Inputs with Real Factories, Not Hand-Built Expected Responses

Compare two producer tests:

### Approach 1: Return a JSON Literal Matching Pact

```java
@PactVerifyProvider("a payment captured event")
public byte[] message() {
    return "{\"paymentId\":\"PAY-42\", ...}"
        .getBytes(StandardCharsets.UTF_8);
}
```

This abbreviated sample does not represent a real message, and easily produces an invalid manual string if copied. Even when replaced with full JSON, it **does not protect the production factory**.

### Approach 2: Call the Production Factory

```java
@PactVerifyProvider("a payment captured event")
public byte[] message() throws JsonProcessingException {
    PaymentCaptured event = preparedPayment();
    return messageFactory.paymentCapturedBytes(event);
}
```

Approach 2 is much more meaningful if `preparedPayment()` builds **valid state** and `messageFactory` is the real production component.

Still, remain careful: if the test constructs `PaymentCaptured` directly with exact fields, the entire mapping step from domain aggregate to DTO may remain untested. When the fragile point is domain → message mapping, the test method should invoke that mapping service itself. Verification scope must match risk.

## 17. Choosing the Cut Point for Producer Verification

There are three common levels:

| Level | `@PactVerifyProvider` calls | Protects | Does not prove |
|---|---|---|---|
| Serializer-only | `ObjectMapper.writeValueAsBytes(testDTO)` | JSON fields/formats in DTO | Domain mapping, publishing |
| Message factory | `factory.fromAggregate(...).serialize()` | Domain → message mapping and serializer | Broker adapter, routing/delivery |
| Outbox/event composition | `eventService.createOutgoingMessage(...)` | Adds metadata/envelope and some business logic | Real publish, broker ack, consumer delivery |

**The widest level is not always best.** Wide levels expand scope, potentially requiring databases, clocks, external dependencies, and complex fixtures, slowing CI and hurting stability. Narrower levels are suitable when outer layers have dedicated tests and the team does not claim Pact verification covers unexecuted parts.

Specifically, `MessageTestTarget` in the message Pact model **does not open a broker connection** just because the test has "message" in its name. It verifies the output of the configured method.

## 18. Distinguishing Message Verification from Kafka Publish Testing

A Spring Kafka application may use:

```java
kafkaTemplate.send(
    "payments.captured",
    event.paymentId(),
    payload
);
```

A `@PactVerifyProvider` method returning `payload` and passing verification still **does not prove**:

- The actual topic is configured as `payments.captured`.
- The record key equals `paymentId`.
- The `eventType` header is written with the right name/charset.
- The Kafka serializer preserves bytes properly.
- The broker accepts the record and acknowledges publishing.
- Transactions/outbox guarantee consistency between database and event.
- The consumer group actually receives, acks, and processes the message.

That is why you should combine:

1. **Pact producer message verification:** checks body/metadata at the event interface.
2. **Adapter/component tests:** check mapping from event envelope to Kafka record (topic, key, headers).
3. **Broker integration tests:** run Kafka Testcontainers or an equivalent test environment to prove real publish/receive when needed.
4. **Business/outbox tests:** check atomicity, retries, idempotency, and error cases.

Additional tests have their own cost; choose based on real risk. Do not force Pact provider verification into an unfocused end-to-end broker test.

## 19. RabbitMQ and Spring Cloud Stream Also Need Adapter Checks

With RabbitMQ, the producer may set:

- Exchange and routing key.
- `contentType` property.
- `correlationId` property.
- AMQP headers table.
- Byte body serialized by message converter.

With Spring Cloud Stream, binding/channel destinations can be configured at the framework layer. As with Kafka, **metadata in Pact does not automatically equal broker properties**.

Logical example:

```text
OutgoingMessage:
  payload = JSON bytes
  metadata.eventType = PaymentCaptured

Rabbit publisher:
  exchange = payments
  routingKey = payment.captured
  properties.type = PaymentCaptured
```

If producer code accidentally sets `properties.type = PaymentFailed`, a Pact verification reading only `OutgoingMessage.payload` can still stay green. Check mapping in the publisher adapter and, if the consumer protocol actually depends on it, add contract/tests verifying that metadata.

## 20. How Does Message Pact Differ from HTTP Pact?

| Aspect | HTTP Pact provider | Asynchronous message Pact provider |
|---|---|---|
| Interaction | HTTP request/response | Message the consumer will receive |
| How verifier triggers | Sends HTTP request to provider target | Invokes appropriate message-creation method/target |
| Test target | `HttpTestTarget`, `HttpsTestTarget`, `MockMvcTestTarget` | `MessageTestTarget` or message/plugin target |
| State | `@State` prepares preconditions for HTTP request | `@State` prepares preconditions to create message |
| Compared output | Status, headers, response body | Message contents and supported metadata |
| Needs HTTP port? | Yes with HTTP target | Usually no with message factory approach |
| Needs real broker? | Not applicable | No for testing factory in isolation |
| Missed risks | Gateway/security/network outside scope | Topic, key, broker headers, and delivery outside scope |

Do not use `HttpTestTarget` to test a message factory just because the producer is a Spring Boot app. `@PactVerifyProvider` is not an HTTP controller; it belongs to the message verification flow.

## 21. Pact V3/V4 and Plugin Support: Do Not Mix APIs

Pact has multiple specification versions, and Pact JVM APIs have evolved over time. Some systems use **V3 message Pacts**, others use **V4 asynchronous messages** or plugin-specific interactions. Therefore:

- `MessagePactBuilder`/`MessageTestTarget` is a familiar pattern in many Pact JVM examples.
- V4 message interaction types may come with different builders or targets.
- `@PactVerifyProvider` and return types may need adjustment per artifact/version.
- How metadata, generators, or non-JSON payloads are passed can differ.
- Importing an annotation does not automatically mean the runtime supports verifying every message format.

**Do not mandate one library coordinate/version as universally right for every project.** Choose the Pact JVM JUnit 5 provider and Spring integration matching your Java/Spring versions; verify docs/APIs for the exact branch of the library in your build. Code snippets here explain the verification flow rather than substituting for matching packages/signatures against real dependencies.

### Test-Scope Dependency

Maven (excerpt):

```xml
<dependency>
    <groupId>au.com.dius.pact.provider</groupId>
    <artifactId>junit5spring</artifactId>
    <version>REPLACE_WITH_COMPATIBLE_PACT_VERSION</version>
    <scope>test</scope>
</dependency>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:REPLACE_WITH_COMPATIBLE_PACT_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

`REPLACE_WITH_COMPATIBLE_PACT_VERSION` is a placeholder that must be replaced with a real version. Spring Boot projects typically also need `spring-boot-starter-test` and dependencies required to run the message factory. If not using Spring integration, look up the matching Pact JUnit 5 provider artifact.

## 22. Checking for the Presence of Metadata Matchers

Suppose the consumer Pact has:

```json
{
  "metadata": {
    "contentType": "application/json",
    "eventType": "PaymentCaptured",
    "correlationId": "corr-7f92a6"
  }
}
```

If the producer generates a new correlation ID per message, matching `corr-7f92a6` exactly is too tight. However, **putting a value in `withMetadata(...)` alone does not prove a regex matcher was attached**.

The contract needs a **matching rule under the right metadata category** per the Pact spec/version, and producer verification must supply real metadata to compare. A conceptual representation might look like:

```json
{
  "matchingRules": {
    "metadata": {
      "$.correlationId": {
        "matchers": [
          {"match": "regex", "regex": "^corr-[a-z0-9-]+$"}
        ],
        "combine": "AND"
      }
    }
  }
}
```

This is merely an **illustrative JSON snippet omitting mandatory Pact structure**, not a complete publishable artifact. Exact syntax and APIs change across Pact versions.

**A producer test returning only `byte[]` cannot casually claim to have verified dynamic metadata.** If metadata is an important condition, verify the provider method/target returns a supported wrapper, inspect `matchingRules` in the Pact file, and test both valid and invalid messages.

## 23. Payload Variants: JSON, Avro, Protobuf, XML, and Binary

**JSON:** usually easiest to start with using Pact body matchers. Return bytes from the production serializer to verify exact field names/types.

**Avro:** payloads are schema-driven binary data. Check plugin/interaction support; message factory verification must validate payloads using the schema and serializer the consumer actually uses. Simply base64-encoding bytes in Pact JSON does not create a semantic Avro contract.

**Protobuf:** binary payloads carry field numbers, message types, and compatibility rules. Corresponding plugin/tool support or an additional test strategy is needed; do not assume JSON matching rules cover binary Protobuf.

**XML:** may have namespaces, attributes, and order/whitespace semantics; needs XML-aware matchers/tests depending on tooling. Exact strings alone tend to be too brittle or too loose.

**Raw binary:** may need checks on content type, size, signatures, hashes, or custom schemas.

Common thread: **the producer method must generate data using real code and the real serialization path**. Never put a fake JSON string into `@PactVerifyProvider` and claim a different binary format is verified.

## 24. Negative Testing: Confirming the Verifier Actually Catches Changes

Seeing provider verification turn green on one valid message is not enough to know matching rules protect consumer needs. When building tests, consider these scenarios:

| Producer change | Expected outcome if Pact protects it | Reason |
|---|---|---|
| `paymentId` differs from sample yet matches `^PAY-[0-9]+$` | Passes on ID field alone | ID is permitted to vary |
| `paymentId` changed to `PAY-ABC` | Fails | Regex mismatch |
| `amount` changed from JSON number to string | Fails | Wrong data type |
| `currency` changed from `VND` to `USD` | Fails if exact | Consumer only supports VND |
| `status` changed from `CAPTURED` to `CANCELLED` | Fails if exact | Wrong event semantics |
| `paymentId` dropped from payload | Fails if required field | Insufficient data for consumer |
| `eventType` header renamed while body stays intact | May go undetected if target only checks body | Needs metadata/adapter test |
| Kafka topic misconfigured | Not guaranteed to be caught by message factory Pact | Needs publisher/broker test |
| Message published twice | Not guaranteed by payload verification | Needs idempotency/delivery test |

Never change a Pact matcher to `stringType` or regex `.*` just to keep CI green if the change drops a real consumer dependency.

### A Very Common Test Distortion

If `@PactVerifyProvider` returns the exact same JSON literal as the Pact expectation, a production DTO change will **never turn the test red**. This is a valuable negative check: deliberately consider a structural change in the real factory—does Pact verification catch it? If not, the method is testing the wrong scope.

## 25. Common Errors When Setting Up `@PactVerifyProvider`

| Symptom | Possible cause | Resolution |
|---|---|---|
| Provider method not found | Description in `@PactVerifyProvider` differs from `expectsToReceive` | Synchronize interaction name exactly |
| State handler not found | `given` differs from `@State` | Check state name and method scanning |
| No message interactions run | Pact source/provider name/selector mismatch | Check invocation count and Pact file |
| `context.verifyInteraction()` not called | Missing `@TestTemplate`/JUnit 5 extension | Configure proper test runner and invocation provider |
| `MessageTestTarget` not found | Different artifact or Pact JVM version | Pick matching dependency and message target API |
| Method returns unsupported type | `@PactVerifyProvider` signature incompatible | Use return type supported by Pact version |
| JSON mismatch despite right DTO | Test `ObjectMapper` differs from production or naming strategy | Call production factory serializer |
| String/number mismatch | Factory serializes amount as string | Fix DTO/serializer if consumer needs number |
| Metadata mismatch | Missing key/value or not passed via supported wrapper | Inspect Pact metadata, target, and adapter |
| Provider state creates wrong ID | Fixture does not match request/expected message | Align state parameters and data setup |
| Flaky tests | Clock, UUID, shared data, parallel tests | Isolate fixtures; use appropriate matchers/generators |
| Broker publish still fails despite Pact pass | Target only verifies factory | Add broker integration tests |
| Passes after mocking factory | Test does not execute real producer code | Remove mocks from the component under verification |

### Distinguishing 3 Failure Categories

**Environment/test wiring error:** No Pact to run, wrong interaction name, missing message target, wrong method signature. Fix configuration before concluding a breaking change.

**Setup error:** Provider state not created, stale test data, factory receiving wrong input. Fix fixtures and setup lifecycle.

**Real contract failure:** Real message generator omits `currency`, turns `amount` into a string, or emits wrong event type. This is a compatibility signal that must be reviewed between consumer and producer.

## 26. Integrating Pact Message Verification into CI/CD

Illustrative workflow:

```mermaid
flowchart TD
    C["Consumer writes message Pact"] --> CT["Consumer test with sample message"]
    CT --> PUB["Publish Pact + consumer version"]
    PUB --> B["Pact Broker"]
    P["Build producer version"] --> PV["Provider JUnit 5 message verification"]
    B --> PV
    PV --> S["@State setup"]
    S --> F["@PactVerifyProvider calls real factory"]
    F --> M["Body/metadata matching"]
    M --> R["Publish verification + producer version"]
    R --> B
    B --> G["can-i-deploy / version compatibility"]
    P --> A["Test Kafka/RabbitMQ adapter"]
    A --> I["Broker integration if needed"]
```

**Consumer pipeline:**

- Run consumer message tests through real parser/handler code.
- Generate Pacts with appropriate body, metadata, and matching rules.
- Publish with a traceable consumer version (commit/build version).
- Never include tokens, real PII, or secrets in Pact samples.

**Producer pipeline:**

- Fetch Pacts for relevant consumer versions.
- Create provider states using isolated fixtures.
- Run `@PactVerifyProvider` on real producer code.
- Check executed interaction count, states, and detailed results.
- Publish verification with a specific **producer/provider version**.
- Run adapter/broker tests covering what the message factory does not verify.

**Pact Broker** links Pacts and verifications by version; it does not send messages through Kafka/RabbitMQ on your behalf and does not guarantee publishing. If producer verification results belong to an older build, never treat them as evidence for an untested new build.

## 27. Comparison with Spring Cloud Contract Messaging

Spring Cloud Contract (SCC) also has messaging contract testing mechanisms and generates provider tests/stubs suited to Spring systems. However, **DSL, dependencies, generator/verifier execution, and fixtures differ from Pact JVM**.

| Need | Pact messaging | Spring Cloud Contract messaging |
|---|---|---|
| Consumer describes message to receive | Message Pact/interaction | SCC DSL per team workflow |
| Producer generates message to verify | `@PactVerifyProvider` and matching message target | Generated/provider tests and SCC messaging mechanism |
| Body/metadata matchers | Pact matching rules/spec version | SCC DSL matchers |
| Consumer stubbing | Pact message test framework, samples | SCC stubs/Stub Runner per config |
| Versioned evidence management | Pact Broker + provider verification | Versioned contracts/stubs, CI/publish per workflow |
| Automatically verifies broker delivery? | No when verifying factory alone | Not by default across all SCC modes |

Do not use `@PactVerifyProvider` in SCC tests and expect SCC to recognize it. Both tools emphasize **contracts**, yet their execution and management mechanisms differ.

## 28. Exercise: Spot a Producer Method Testing the Wrong Thing

Given contract:

```text
Message description: "a payment captured event"
Given: "payment PAY-42 has been captured"
Required body:
  paymentId: string matching ^PAY-[0-9]+$
  orderId: "ORD-42"
  amount: integer
  currency: "VND"
  status: "CAPTURED"
```

### Initial Test Code

```java
@PactVerifyProvider("payment PAY-42 has been captured")
byte[] message() {
    return """
        {
          "paymentId": "PAY-42",
          "orderId": "ORD-42",
          "amount": 125000,
          "currency": "VND",
          "status": "CAPTURED"
        }
        """.getBytes(StandardCharsets.UTF_8);
}
```

**Identify two major design bugs:**

1. The annotation uses the **provider state name**, whereas it must match the **message description** `a payment captured event`.
2. The method returns a JSON literal instead of calling the **real production factory**, so it will not detect serializer/DTO bugs.

### How to Fix

```java
@PactVerifyProvider("a payment captured event")
public byte[] message() throws JsonProcessingException {
    PaymentCaptured event = preparedPayment();
    return paymentMessageFactory.paymentCapturedBytes(event);
}
```

And `@State("payment PAY-42 has been captured")` prepares the data for `preparedPayment()`. If the event contains metadata requiring verification, extend it using the message+metadata API of your Pact version rather than assuming `byte[]` carries all information.

### Self-Check Questions

1. **Why does consumer Pact have `expectsToReceive(...)` while provider uses `@PactVerifyProvider(...)`?** One side describes what message it expects to receive; the other supplies the real message for the verifier to compare.
2. **Must `@State` use the exact same string as `@PactVerifyProvider`?** No; one is the precondition name, and the other is the interaction description.
3. **If returning only JSON bytes, does Pact automatically check the Kafka routing key?** No. Check the adapter/broker when routing is a requirement.
4. **Why is using the production `ObjectMapper` important?** Because serialization settings determine field names, types, and JSON formatting the real consumer will receive.
5. **If a new payment ID still matches the regex, can verification pass?** Yes, for that field; other expectations must still hold.
6. **If Pact passes yet records fail to reach the consumer, which layer should you check?** Publisher adapter, broker, binding/topic, delivery/retry, and consumer subscription.
7. **Can you publish results to the Broker when 0 interactions were actually verified?** Never treat that as valid evidence; verify tests genuinely executed.
8. **Does a `@PactVerifyProvider` method returning a test-constructed DTO prove business mapping is correct?** No if production mapping code was bypassed.

## 29. Checklist Before Finishing Producer Message Verification

- [ ] Message Pacts are created from real consumer needs, with properly defined payloads and metadata.
- [ ] `@Provider` name matches the provider in the Pact.
- [ ] `@PactVerifyProvider` matches the **message description** from `expectsToReceive`.
- [ ] `@State` matches the **provider state** from `given`.
- [ ] `MessageTestTarget` or the Pact JVM version's message target is configured.
- [ ] JUnit 5 `@TestTemplate` and `verifyInteraction()` actually execute.
- [ ] Verified method calls the **real production factory/serializer**, not a JSON literal matching Pact.
- [ ] Return type matches the provider target API and the real format the consumer uses.
- [ ] JSON field names, types, enums, nullability, and matching rules protect consumer needs.
- [ ] If metadata is required, the verifier returns and checks the right metadata per Pact version; never infer from body bytes.
- [ ] Provider state prepares idempotent, isolated data with proper cleanup and transaction visibility.
- [ ] Avoid unintended non-deterministic IDs/clocks or data sources.
- [ ] Maintain separate tests for topics/keys/headers, transport serialization, and broker routing/delivery where those matter.
- [ ] When failures occur, distinguish test wiring errors, state setup errors, and contract mismatches.
- [ ] Verification results are published under the exact producer version and relevant consumer versions.
- [ ] CI/CD evaluates version compatibility evidence before deployment; never rely solely on a "BUILD SUCCESS" line.

**Remember:** In Pact messaging, **producer verification must invoke real message-generation code** and compare supported content/metadata against consumer contracts. `@PactVerifyProvider` links the **message description** to the message-generation function, while `@State` links **`given`** to data preparation. Using `MessageTestTarget` does not mean records were emitted to Kafka/RabbitMQ: to protect the full communication boundary, combine contract tests, adapter/broker integration tests, and versioned verification results on Pact Broker/CI/CD.

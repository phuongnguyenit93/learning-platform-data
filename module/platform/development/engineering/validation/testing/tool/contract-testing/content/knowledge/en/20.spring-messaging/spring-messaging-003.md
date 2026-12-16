# Verifying an Application That Receives Messages and Emits Replies

## 1. A Two-Way Message Flow That Needs Protection

In a Java/Spring application, a service can receive a command or event from a broker, execute business logic, and then emit a reply message to another destination. For instance, an inventory service receives a stock reservation request and emits either a succeeded or failed reservation result. The consumer sending the request does not call a Java method on the provider directly; the two applications exchange payloads, headers, destinations, and asynchronous transport mechanisms.

A test that only checks whether a handler returns a Java object does not prove that:

- The application receives the right message from the published binding/queue.
- The payload is deserialized with the right schema and content type.
- Routing or correlation headers are preserved.
- Business logic emits the right reply type to the right destination.
- The reply message has a payload/header structure that the downstream consumer understands.
- Processing errors do not produce bogus replies, duplicate emissions, or dropped messages.

**Contract testing for messaging must protect both the inbound messages an application consumes and the outbound messages it emits.** With Spring Cloud Contract (SCC), you can describe messages with a DSL and generate tests on the provider/consumer sides. With the Spring Cloud Stream Test Binder or Spring Integration test channels, you can verify the receive → process → emit reply flow directly inside the application context without a real broker.

This lesson belongs to the **Spring Messaging** chapter in module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The module practices automating contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract; the messaging content focuses on message boundaries, data isolation, contract versioning, and CI/CD.

Running example:

- `inventory-service` receives a `ReserveStock` command to reserve stock quantity.
- The message enters binding `reserveStock-in-0`.
- The service validates and reserves stock.
- The reply message exits via binding `reserveStock-out-0`.
- `checkout-service` uses `correlationId` to match the reply to the original request.

After this lesson, you will be able to:

1. Distinguish commands, events, and reply messages.
2. Design input/output message contracts with clear payloads and headers.
3. Write a Spring Cloud Stream function that receives a message and emits a reply message.
4. Test the flow with Test Binder and distinguish in-process tests from real broker checks.
5. Use SCC DSL to describe input/output messages and generate verification.
6. Test correlation, idempotency, errors, retries, and dead-letter behavior.
7. Keep contracts and verification results tied to application versions in CI/CD.

## 2. Distinguishing Command, Event, and Reply

The three message kinds carry different meanings:

| Kind | Meaning | Example | What does the receiver typically do? |
|---|---|---|---|
| Command | Requests an action | `ReserveStock` | Perform or reject the operation |
| Event | Announces something that happened | `StockReserved` | Update a projection or trigger a workflow |
| Reply | Returns the outcome for a specific request | `ReserveStockResult` | Match to the request via correlation ID and continue |

A reply may be an event sent to a dedicated destination. The key distinction is semantics: a command requests an action, an event announces an occurrence, and a reply returns the outcome of a specific request.

Example command payload:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "quantity": 2
}
```

Success reply:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "reserved": true,
  "reason": null
}
```

Insufficient-stock reply:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "reserved": false,
  "reason": "INSUFFICIENT_STOCK"
}
```

Consumers need to know whether `reserved` is a boolean, whether `reason` can be null or absent, and whether `requestId` is echoed verbatim. Do not leave these rules only in comments or Java DTOs.

## 3. Defining Message Contracts on Both Sides

A messaging interaction can be viewed from two roles:

- **Consumer contract for input:** which messages the inventory service consumes, and which payload/headers must be accepted.
- **Provider contract for output:** which reply message the inventory service emits after processing input.

These two contracts are related but do not have to live in a single file. The same service can act as both the consumer of a command channel and the producer of a reply channel. When changing the input schema, evaluate the command's producer. When changing the reply schema, evaluate the reply's consumer.

| Boundary | Participant under test | Commitment |
|---|---|---|
| Command into inventory | `inventory-service` as consumer | Destination, content type, payload, headers, and handling behavior |
| Reply out of inventory | `inventory-service` as producer | Destination, reply payload, headers, and correlation |
| Reply into checkout | `checkout-service` as consumer | Able to deserialize and handle success/failure outcomes |

Example headers to align on:

| Header | Purpose | Recommended rule |
|---|---|---|
| `contentType` | Specifies how to read the payload | `application/json` |
| `correlationId` | Links reply to request | Preserved across processing |
| `messageId` | Identifies a specific message | Unique per producer rules |
| `schemaVersion` | Selects schema/compatibility policy | Explicit version with upgrade rules |
| `replyTo` | Reply destination if using dynamic replies | Accept only allowed destinations |
| `traceparent` | Distributed tracing | Propagate per tracing policy |

Not every header needs to become a contract. Constrain only those headers that consumers, routers, brokers, or observability pipelines actually depend on. Do not exact-match a dynamic trace ID or timestamp if consumers do not require a specific value.

## 4. Designing a Stable Message Envelope

In real systems, business payload and transport metadata often need separation. For instance, a message has a `ReserveStock` payload and a `correlationId` header. Some systems put metadata inside a JSON envelope; others use broker headers. Pick one convention and document it clearly in the contract.

Example Java records for payloads:

```java
public record ReserveStock(
        String requestId,
        String orderId,
        String productId,
        int quantity
) {}

public record ReserveStockResult(
        String requestId,
        String orderId,
        String productId,
        boolean reserved,
        String reason
) {}
```

Input invariants:

- `requestId` is non-empty and identifies the request attempt.
- `orderId` and `productId` are non-empty.
- `quantity` must be greater than 0.
- `correlationId` in the message header must be copied to the reply if that is the system convention.

Output invariants:

- `requestId` matches the processed command.
- `reserved` reflects the business outcome.
- When `reserved=true`, `reason` can be null or omitted per the agreed schema.
- When `reserved=false`, `reason` holds a machine-readable error code if consumers branch on it.

Do not let one service use `reason=""`, another use `reason=null`, and a third omit the field without a schema decision. Missing, null, and empty string can carry different semantics.

## 5. Building a Spring Cloud Stream Function to Receive and Emit Messages

Spring Cloud Stream allows declaring a function that accepts a message and returns a message. The framework links input/output bindings to a broker or test binder. Example:

```java
package com.example.inventory;

import java.util.function.Function;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.util.MimeTypeUtils;

@Configuration
public class ReservationFunctions {

    @Bean
    Function<Message<ReserveStock>,
             Message<ReserveStockResult>> reserveStock(
            ReservationService service) {

        return input -> {
            ReserveStock command = input.getPayload();
            ReserveStockResult result = service.reserve(command);

            return MessageBuilder.withPayload(result)
                    .setHeader(
                            "correlationId",
                            input.getHeaders().get("correlationId"))
                    .setHeader(
                            "contentType",
                            MimeTypeUtils.APPLICATION_JSON)
                    .build();
        };
    }
}
```

With a function named `reserveStock`, Spring Cloud Stream typically creates binding names by convention:

- `reserveStock-in-0`: inbound message.
- `reserveStock-out-0`: outbound message.

Actual binding names can be customized in application configuration. Contracts and tests must use the exact configured binding names; do not assume the broker destination always matches the function name.

### Business Service

```java
@Service
public class ReservationService {

    public ReserveStockResult reserve(ReserveStock command) {
        if (command.quantity() <= 0) {
            return new ReserveStockResult(
                    command.requestId(),
                    command.orderId(),
                    command.productId(),
                    false,
                    "INVALID_QUANTITY");
        }

        boolean available = "sku-42".equals(command.productId())
                && command.quantity() <= 5;

        return new ReserveStockResult(
                command.requestId(),
                command.orderId(),
                command.productId(),
                available,
                available ? null : "INSUFFICIENT_STOCK");
    }
}
```

This logic uses fixed data for illustration. In a real application, the service checks inventory, persists the reservation, and guards the operation against duplicate processing. Keep database, broker, or HTTP access logic out of the function adapter when it can be separated into a service.

### Function Definition Configuration

Example configuration:

```yaml
spring:
  cloud:
    function:
      definition: reserveStock
    stream:
      bindings:
        reserveStock-in-0:
          destination: inventory.reserve
          content-type: application/json
        reserveStock-out-0:
          destination: inventory.reservation-results
          content-type: application/json
```

In production, the binder maps destinations to RabbitMQ, Kafka, or the corresponding platform. Destination and binding name are related but different concepts: the function binding is the connection point inside the application, while the destination is where the broker routes messages.

## 6. Testing the Receive → Process → Reply Flow with Test Binder

Spring Cloud Stream Test Binder lets you test the function inside the application context without starting a real broker. This is a fast way to verify:

1. The message is sent to the right input binding.
2. The payload is converted to the Java type the function accepts.
3. The service processes it and the function emits a reply message.
4. The reply has the expected payload/headers.

The test dependency must be compatible with the project's Spring Cloud Stream version. The test can import the binder configuration:

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.stream.binder.test.InputDestination;
import org.springframework.cloud.stream.binder.test.OutputDestination;
import org.springframework.cloud.stream.binder.test.TestChannelBinderConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageHeaders;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.util.MimeTypeUtils;

@SpringBootTest
@Import(TestChannelBinderConfiguration.class)
class ReservationFunctionTest {

    @Autowired
    InputDestination input;

    @Autowired
    OutputDestination output;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void receivesCommandAndEmitsCorrelatedReply() throws Exception {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        byte[] payload = objectMapper.writeValueAsBytes(command);
        Message<byte[]> message = MessageBuilder
                .withPayload(payload)
                .setHeader(
                        MessageHeaders.CONTENT_TYPE,
                        MimeTypeUtils.APPLICATION_JSON)
                .setHeader("correlationId", "corr-204")
                .build();

        input.send(message, "reserveStock-in-0");

        Message<byte[]> reply = output.receive(
                1000, "reserveStock-out-0");

        assertThat(reply).isNotNull();
        assertThat(reply.getHeaders().get("correlationId"))
                .isEqualTo("corr-204");

        ReserveStockResult result = objectMapper.readValue(
                reply.getPayload(), ReserveStockResult.class);

        assertThat(result.requestId()).isEqualTo("req-204");
        assertThat(result.reserved()).isTrue();
    }
}
```

This example illustrates the Test Binder API; imports, binding configuration, and payload types must match your Spring Cloud Stream version. If the test binder converts the payload directly to an object instead of a byte array, adjust assertions to match the actual payload type. What matters is that the test goes through the binding abstraction and checks the emitted message, rather than calling the function method directly and asserting the returned object.

### Testing the Rejection Branch

Add tests sending an excessive quantity or a non-existent product. The outcome must be a reply with `reserved=false` and the published reason code:

```java
assertThat(result.reserved()).isFalse();
assertThat(result.reason()).isEqualTo("INSUFFICIENT_STOCK");
```

Do not just assert "an output message exists." Consumers need to know what the output message means and be able to branch properly when reservation fails.

## 7. Using Spring Cloud Contract DSL to Protect Output Messages

For an SCC messaging contract on the producer side, the contract usually specifies a trigger action and the emitted message. Example file:

```text
src/test/resources/contracts/messaging/reservation_result.groovy
```

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "A reserve command produces a correlated reservation result"
    label "reservation_result"

    input {
        triggeredBy("sendReserveStockCommand()")
    }

    outputMessage {
        sentTo("reserveStock-out-0")
        headers {
            header("contentType", applicationJson())
            header("correlationId", "corr-204")
        }
        body(
            requestId: "req-204",
            orderId: "order-42",
            productId: "sku-42",
            reserved: true,
            reason: null
        )
    }
}
```

Meaning:

- `triggeredBy` invokes a method in the base class to send the command into the application.
- `sentTo` specifies the destination/binding where the verifier awaits the reply.
- `headers` protects the content type and correlation ID that consumers need.
- `body` describes the expected result payload.

The destination name must match how the binder/test verifier is configured. If the logical output channel name in the contract differs from the actual binding name, the test may fail to receive the message even though the function ran.

### Base Class Triggering the Input Message

Illustrative pattern for SCC message verification with the Spring Cloud Stream Test Binder:

```java
@SpringBootTest
@Import(TestChannelBinderConfiguration.class)
@AutoConfigureMessageVerifier
public abstract class MessagingContractBase {

    @Autowired
    InputDestination input;

    @Autowired
    ObjectMapper objectMapper;

    public void sendReserveStockCommand() throws Exception {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        Message<byte[]> message = MessageBuilder
                .withPayload(objectMapper.writeValueAsBytes(command))
                .setHeader(
                        MessageHeaders.CONTENT_TYPE,
                        MimeTypeUtils.APPLICATION_JSON)
                .setHeader("correlationId", "corr-204")
                .build();

        input.send(message, "reserveStock-in-0");
    }
}
```

This configuration sample explains the trigger's role: the generated test calls `sendReserveStockCommand()`; the message verifier observes output and compares it against the contract. Annotations and message verifier wiring depend on the SCC version, binder, and test framework. If the project uses Spring Integration or the Rabbit binder directly, the base class must provide the corresponding verifier.

Do not assume `@AutoConfigureMessageVerifier` automatically configures every binder. Follow the integration module/version in your project and confirm the generated test actually sends the message into the binding and receives the message from output before treating verification as evidence.

## 8. Contract for the Application's Inbound Message

When `inventory-service` acts as consumer of the command, you need to describe the message it must receive. An SCC consumer-side messaging contract can express the message source, payload, and headers:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Inventory accepts a reserve stock command"
    label "reserve_stock_command"

    input {
        messageFrom("reserveStock-in-0")
        messageBody([
            requestId: "req-204",
            orderId: "order-42",
            productId: "sku-42",
            quantity: 2
        ])
        messageHeaders {
            header("contentType", applicationJson())
            header("correlationId", "corr-204")
        }
    }
}
```

This contract protects the input shape accepted by the consumer. In consumer verification setups, test infrastructure must deliver the message to the input destination and observe the handler's effect. For an application that emits a reply, the output contract from the previous section protects the message the application emits.

**Do not confuse input contracts and output contracts:**

| Contract | Question answered | Dependent parties |
|---|---|---|
| `reserve_stock_command` | Which command does the application receive? | Command producer and inventory consumer |
| `reservation_result` | After processing, which reply does the application emit? | Inventory producer and checkout consumer |

When the consumer requests an added field, the command producer must coordinate updating the input contract. When the reply changes, the checkout consumer must review the output contract. A service holding both roles does not automatically make the two schemas compatible.

### Type Constraints and Dynamic Data

`requestId` or `correlationId` in production are typically dynamic values. Contracts can use matchers to require strings matching a pattern instead of exact-matching an example ID. However, tests must still prove the reply **preserves the exact correlation ID from the input**; merely checking "correlationId is a string" is insufficient.

You can check that relationship in an integration test:

```java
assertThat(reply.getHeaders().get("correlationId"))
        .isEqualTo(sentCorrelationId);
```

This is an invariant between two messages in the same flow. If the contract DSL cannot directly express that dynamic relationship in the way your project needs, keep the invariant in a clearly named integration test while maintaining separate input/output contracts.

## 9. Correlation ID: Pairing Replies with Requests

A message broker can process many requests concurrently. You cannot rely on receive and send order to tell which reply belongs to which command. A `correlationId` or stable request ID lets consumers pair them up.

Example:

```text
Command A: correlationId = corr-A
Command B: correlationId = corr-B

Reply B arrives first: correlationId = corr-B
Reply A arrives later: correlationId = corr-A
```

Consumers must look up the matching pending request by correlation ID rather than assigning the first reply to the first request sent.

Rules to publish:

1. Who generates the correlation ID: the upstream gateway or the service receiving the command.
2. Which header carries the correlation ID: broker header, payload field, or both.
3. Whether intermediate services must preserve the value unchanged.
4. Whether error replies preserve the correlation ID.
5. Retention duration for pending requests and behavior when no reply arrives.
6. How duplicate replies or late replies arriving after timeout are handled.

Do not put a fixed production correlation ID into a contract as a mandatory value for all messages. Use sample values to illustrate the schema, matchers to check type/pattern, and integration tests to verify the relationship between input and output.

## 10. Success Replies, Business Rejections, and Technical Errors

Not every situation should emit the same reply with `success=false` without clear semantics. Distinguish:

| Situation | Example reply | Recommended handling |
|---|---|---|
| Stock reserved successfully | `reserved=true` | Checkout continues the workflow |
| Insufficient stock | `reserved=false, reason=INSUFFICIENT_STOCK` | Stop or choose an alternative; usually do not retry immediately |
| Invalid command data | `reserved=false, reason=INVALID_QUANTITY` or reject per schema policy | Fix request; do not retry verbatim |
| Transient database error | May not emit a business reply immediately; broker retries per policy | Bounded retry, maintain idempotency |
| Un-deserializable message | Reject/quarantine/dead-letter | Investigate schema or buggy producer |
| Processing committed but ACK lost | Command may be redelivered | Deduplicate so stock is not reserved twice |

A business rejection reply is a valid outcome of a command. A technical exception should not necessarily be turned into a business reply; doing so can trick the consumer into thinking the operation reached a final business decision while the service failed to complete processing.

Contracts should describe the outcomes consumers act upon. Broker error handling (retries, nacks, dead-lettering) requires additional integration/operational tests because it depends on the binder and transport configuration.

## 11. Retries, Acknowledgements, and Idempotency

Message delivery is often at-least-once in many broker configurations. A consumer can receive the same command multiple times if processing finishes but the ACK fails or the connection drops before the broker records the ACK.

Therefore, do not write a contract with only one success message and assume the service will only ever receive it once.

### Idempotency Using Request ID

Example where the service stores outcomes by `requestId`:

```java
public ReserveStockResult reserve(ReserveStock command) {
    return reservationRepository
            .findResult(command.requestId())
            .orElseGet(() -> reserveAndStore(command));
}
```

This is pseudocode: the check-and-store operation must be protected by a transaction and suitable unique constraint so two identical messages arriving concurrently do not create two reservations.

Tests should verify:

- Sending the same command twice does not create two reservations.
- Repeated replies carry identical semantics or are deduplicated by the consumer.
- Same request ID with a different payload is handled per an explicit policy, not silently overwritten.
- Retries do not lose correlation.

### Acknowledgement Is Not a Reply

ACK is a transport/broker signal that the message was received or processed per binder semantics. A reply is a business message sent to a consumer. A message may be ACKed after a business commit while the reply is emitted to another destination.

Do not use receiving a reply as the sole assumption about ACK, or vice versa. If the application emits a reply and crashes before commit/ACK, the consumer may receive the reply while the command is reprocessed. Consider transaction/outbox/inbox patterns according to reliability requirements.

## 12. Data and Test Environment Isolation

Reliable messaging tests require isolating both payloads and business state:

- Use distinct IDs per test or reset repositories before interactions.
- Do not rely on messages left over from earlier runs in the broker.
- Use Test Binder / embedded brokers with clear test lifecycles.
- Do not share queues/destinations across parallel pipelines if cross-consumption can happen.
- Reset consumer offsets or queues when the test environment requires it.
- Use a fake clock for timestamps/expiries.
- Use fixed correlation IDs in test fixtures, never as production values.
- Never use production credentials or production brokers.

If one test picks up a reply meant for another test, assertions can pass falsely or fail flakily. Use separate destinations, separate test contexts, or correlation IDs to filter the right message.

### What Do Test Binder and Real Brokers Check?

| Test type | Tests well | Does not automatically prove |
|---|---|---|
| Service unit test | Reservation rules, validation, and outcomes | Serialization, binding, broker |
| Spring Cloud Stream Test Binder | Input/output bindings in app, conversion, function flow | Network, broker ACLs, partitions, real consumer groups |
| Spring Integration channel test | Routing and handlers in application context | Broker delivery/ack semantics |
| Embedded/Testcontainer broker | Serialization via binder, routing, ack/retry, real destinations | Exact production cluster behavior |
| Contract verification | Message shape and behavior described by contract | All broker failure modes and full business workflow |

A good strategy uses cheap tests for fast feedback and targeted integration tests with the corresponding broker to verify meaningful transport configuration. Do not claim Test Binder has tested RabbitMQ/Kafka when it only simulates bindings in-process.

## 13. Combining Generated Provider Tests with a Message Verifier

In SCC messaging verification, a provider contract can require a trigger and verify the emitted message. The base class supplies the trigger method; the message verifier is configured to receive messages from the destination declared by the contract.

Example output contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "A successful reservation emits a reply"
    label "reservation_reply"

    input {
        triggeredBy("sendReserveStockCommand()")
    }

    outputMessage {
        sentTo("reserveStock-out-0")
        headers {
            header("contentType", applicationJson())
            header("correlationId", "corr-204")
        }
        body(
            requestId: "req-204",
            orderId: "order-42",
            productId: "sku-42",
            reserved: true,
            reason: null
        )
    }
}
```

The base class can be configured following this pattern:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class ReservationMessageBase {

    @Autowired
    InputDestination input;

    @Autowired
    ObjectMapper objectMapper;

    public void sendReserveStockCommand() throws Exception {
        ReserveStock command = new ReserveStock(
                "req-204", "order-42", "sku-42", 2);

        Message<byte[]> message = MessageBuilder
                .withPayload(objectMapper.writeValueAsBytes(command))
                .setHeader(
                        MessageHeaders.CONTENT_TYPE,
                        MimeTypeUtils.APPLICATION_JSON)
                .setHeader("correlationId", "corr-204")
                .build();

        input.send(message, "reserveStock-in-0");
    }
}
```

The generated test calls the trigger method, and then the message verifier waits for a message on destination `reserveStock-out-0` and compares headers/body against the contract. The base class is responsible for feeding the input into the application; the DSL defines the output that must be observed.

This is an architectural pattern; the project must have an SCC messaging verifier integration compatible with the binder in use. `@AutoConfigureMessageVerifier` does not replace binding configuration or test dependencies. If test infrastructure does not connect the output destination, the generated test may time out or receive no message. Verify a message is actually received before interpreting mismatch results.

### How Does a Generated Output Test Differ from a Test Binder Integration Test?

- A Test Binder test explicitly sends input, receives output, and asserts directly in test code.
- An SCC generated test takes expectations from the DSL; the test method/trigger and message verifier perform verification per the contract.
- Both can share the in-process test binder.
- Only a separate broker integration test verifies routing/ack/network semantics of the real binder.

Keep Test Binder integration tests as technical checks of the function if needed; avoid duplicating every contract assertion into hand-written tests without reason.

## 14. Pact for Asynchronous Message Contracts

Pact also supports testing message-based interactions. With an asynchronous message contract, the consumer describes the message structure it needs to receive; the provider supplies sample messages via message provider verification. This suits events/replies emitted over a broker without mocking a synchronous HTTP request-response.

Example message needed by `checkout-service`:

```json
{
  "requestId": "req-204",
  "orderId": "order-42",
  "productId": "sku-42",
  "reserved": true,
  "reason": null
}
```

Consumer Pact message tests should verify that the consumer parser/handler handles that payload and required headers. Provider message tests must obtain messages from real producer logic or an adapter designed to construct messages, rather than hardcoding a payload in the test and claiming the service emits it properly.

When using Pact Broker:

1. The consumer publishes the message Pact with the consumer version.
2. Provider message verification verifies the payload produced by the provider.
3. The provider publishes verification results attached to the provider version.
4. The release pipeline selects relevant consumer/provider versions.
5. Apply an appropriate compatibility policy before deployment.

Pact asynchronous message contracts and the SCC messaging DSL can complement each other, but artifacts and verification records from the two tools do not automatically substitute for one another. A passing SCC generated test is not a Pact Broker verification result without Pact verification and publishing.

## 15. Correlation, Ordering, and Multiple Messages

One command can generate multiple outputs: for example, a reply to the caller and an event announcing stock changed. The contract should then indicate:

- Which destination receives the reply and which receives the event.
- Which payload links directly to the request.
- Which message may be emitted earlier/later.
- Whether ordering is guaranteed.
- How consumers handle duplicates or out-of-order/late events.

Example:

```text
reserveStock-in-0
      |
      v
inventory-service
      |
      +----> reserveStock-out-0
      |       ReservationResult (correlationId=corr-204)
      |
      +----> stockEvents-out-0
              StockReserved (eventId=evt-981)
```

Do not assume two outputs are sent atomically simply because they are emitted in the same function. If the reply succeeds while the event fails, the system may end up inconsistent. When publishing must align with the business transaction, consider transactional outbox and test event durability.

Contracts verify the schema and headers of each output; integration tests verify counts, ordering, or transactional behavior when those are genuine commitments.

### Correlation Does Not Replace Idempotency

Correlation ID pairs replies with requests. Idempotency keys/request IDs prevent duplicate processing. A message can carry both:

| Value | Role |
|---|---|
| `correlationId` | Links messages across a workflow |
| `requestId` / idempotency key | Identifies a logical request to prevent duplicate processing |
| `messageId` | Identifies a specific message emission |
| `eventId` | Identifies an event that occurred |

Do not reuse the same ID for every purpose when semantics differ. If a command retry creates a new message, `messageId` may change while `requestId` stays the same; contracts and tests must reflect that rule.

## 16. CI/CD: Checking Both Input and Output Contracts

A pipeline can include:

```text
Commit
  -> Unit tests for reservation rules
  -> Consumer/input message contract verification
  -> Provider/output message contract generation
  -> Test Binder message flow tests
  -> Broker integration tests where required
  -> Publish versioned contracts/stubs/evidence
  -> Compatibility checks for active consumer versions
  -> Deploy exact tested artifact
```

Gates should confirm:

| Gate | Evidence |
|---|---|
| Input contract discovery | Command schema/headers discovered |
| Output contract generation | Reply contract generates provider tests |
| Trigger execution | Generated test actually feeds command into the application |
| Output verification | Reply appears at the right destination with expected body/headers |
| Correlation | Reply preserves correlation ID per rules |
| Negative path | Business rejections have proper reply/error semantics |
| Retry/idempotency | Duplicates do not create unintended side effects |
| Broker integration | Binder, routing, ack/retry/DLQ configured properly where needed |
| Versioning | Contracts and verification tied to immutable application builds |
| Release gate | Block deployment if active consumer versions are incompatible |

If using Pact Broker, publish consumer Pacts and provider verification results under the exact participant/version. `can-i-deploy` checks the version/environment matrix; do not substitute SCC/Test Binder results for it. If using SCC stubs, publish explicitly versioned artifacts and pin tested versions on consumers.

Never mask missing-output failures by raising timeouts indefinitely. A timeout is evidence that the message did not arrive within the test window; investigate trigger, binding, handler, conversion, and destination.

## 17. Common Symptoms and Investigation

| Symptom | Possible cause | How to check |
|---|---|---|
| Input sent but no reply | Wrong function definition/binding name | Check `spring.cloud.function.definition` and input binding |
| Test receives message on old output | Binding/destination misrouted | Confirm output binding name and destination |
| Payload deserialized incorrectly | Content type or converter mismatch | Check `contentType` header and raw JSON |
| Reply has right body but correlation missing | Function does not propagate header | Assert correlation on output message |
| Test passes calling function directly but binder test fails | Binding/conversion untested | Send message through `InputDestination` |
| Test Binder green but Rabbit/Kafka misses message | Test Binder does not test a real broker | Run integration test with corresponding binder/broker |
| Two replies for one command | Retry/duplicate or non-idempotent side effect | Check delivery semantics and request ID |
| Replies out of send order | Broker/partition/concurrency does not guarantee ordering | Require ordering only with explicit key/partition policy |
| SCC generated test timeout | Trigger did not send input or verifier listens on wrong destination | Check trigger, binding, and message verifier setup |
| Contract not discovered | Wrong DSL directory or plugin configuration | Check contract discovery and generated test sources |
| Consumer cannot read new reply | Breaking schema/header change | Verify deployed/released consumer contracts |
| Error message retried indefinitely | Confusing business rejection with technical error | Separate business reply from retry/nack policy |

When debugging, log destination, message ID, correlation ID, content type, schema version, and processing state. Never log access tokens or sensitive personal data in message logs.

## 18. Practice Exercise: Verifying a Command and a Reply

Across two applications, `inventory-service` and `checkout-service`:

1. Create `ReserveStock` and `ReserveStockResult` with the payloads/schemas from the lesson.
2. Create Spring Cloud Stream function `reserveStock` accepting `Message<ReserveStock>` and emitting `Message<ReserveStockResult>`.
3. Configure input/output bindings and JSON content type.
4. Use Test Binder to send a command with a fixed `correlationId`.
5. Receive the reply from the output destination and verify payload, content type, and correlation ID.
6. Send a valid-quantity command and confirm `reserved=true`.
7. Send an insufficient-stock command and confirm `reserved=false` along with the reason code.
8. Write an SCC consumer-side input contract for `reserveStock-in-0`.
9. Write an SCC provider-side output contract with a trigger sending the command and `sentTo` pointing to the output binding.
10. Run generated message verification and confirm the test report shows the interaction executed.
11. Intentionally alter the correlation header or `reserved` field to prove tests catch mismatches.
12. Resend the same request ID to test idempotency.
13. If using RabbitMQ/Kafka, run an additional integration test with the matching binder/broker to verify routing and delivery semantics.
14. Tie contracts/stubs/verification to the application version before publishing.

### Outcome Matrix

| Scenario | Input | Expected reply | Test to run |
|---|---|---|---|
| Stock reserved successfully | `sku-42`, quantity 2 | `reserved=true` | Input/output contract + Test Binder |
| Insufficient stock | `sku-42`, excessive quantity | `reserved=false`, `INSUFFICIENT_STOCK` | Negative-path contract |
| Invalid quantity | quantity 0 | `reserved=false`, `INVALID_QUANTITY` | Validation test |
| Correlation | `corr-204` | Reply keeps `corr-204` | Header propagation test |
| Duplicate | Same `requestId` sent twice | Does not create two reservations | Idempotency integration test |
| Wrong output binding | Valid input | No reply at expected destination | Contract verification must FAIL/timeout |

Record PASS only after the test actually runs through the right function/binding. Calling a service method directly does not prove the message listener/binding received and emitted messages.

## 19. Checklist and Self-Assessment Questions

- [ ] Input message contract describes destination, payload, and required headers.
- [ ] Output/reply contract describes destination, payload, and headers needed by consumers.
- [ ] Content type and schema version have clear conventions.
- [ ] Correlation ID is preserved and verified between request and reply.
- [ ] Tests pass through the binding abstraction, not merely calling the function method.
- [ ] Both success and business rejection paths are tested.
- [ ] Fixtures are isolated and order-independent.
- [ ] Retries, ACKs, duplicates, and idempotency are distinguished.
- [ ] Test Binder is not mistaken for a broker integration test.
- [ ] SCC generated message tests actually execute and verify the right destination.
- [ ] Pact/SCC evidence is managed with the right workflow and versions.
- [ ] CI/CD checks relevant consumer versions before release.

Self-assessment questions:

1. What is the difference between a command, an event, and a reply?
2. Why does a service that receives a command and emits a reply need to protect two message boundaries?
3. What role does correlation ID play, and how does it differ from an idempotency key?
4. What can Test Binder verify, and what can it not verify about RabbitMQ/Kafka?
5. Why is ACK not synonymous with a business reply?
6. When should you emit a rejection reply versus retrying or dead-lettering?
7. How do you keep generated message tests tied to the SCC DSL rather than hand-written assertions?

**Core takeaway:** a message flow is verified only when the application receives the right command, processes it under reproducible state, and emits a reply to the right destination with the payload and headers consumers need. Combining message contracts, Spring Test Binder, provider verification, and broker integration tests protects both directions of communication while keeping correlation, idempotency, and versioning clear when services deploy independently.

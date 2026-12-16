# Generating Output Messages via Method Invocation

## 1. Context: Testing a Provider That Proactively Emits Messages

Not every interaction between services is an HTTP request/response. A service can receive a business command, update state, and then emit an event onto a message broker. For example:

1. `order-service` sends a request to confirm an order.
2. `inventory-service` checks and reserves stock.
3. When the reservation succeeds, `inventory-service` emits an `InventoryReserved` event.
4. `fulfillment-service` receives the event and prepares shipment.

In this flow, the provider `inventory-service` produces an output message as a consequence of a business action. The contract test must verify whether the emitted message has the destination, headers, and payload that consumers expect.

Spring Cloud Contract (SCC) supports describing message interactions with a DSL. In certain scenarios, the provider test needs to **invoke a method to trigger the message-producing behavior**, then capture and verify the sent message. This is the role of `triggeredBy('methodName()')` combined with `outputMessage`.

This lesson belongs to the **Spring Messaging** chapter in module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The module practices contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, data isolation, contract versioning, and CI/CD. The specific scope of this lesson is generating output messages via method invocation in provider-side contract tests.

After this lesson, you will be able to:

- Distinguish inbound message testing from outbound message testing.
- Use `input { triggeredBy('...()') }` to specify the test hook that triggers the producer.
- Describe the emitted message using `outputMessage`.
- Write trigger methods in the provider test base class.
- Wire the trigger to real Spring business/publisher code.
- Verify destination, headers, payload, and message emission timing.
- Diagnose errors when the trigger does not run or the message is not captured.

## 2. Meaning of triggeredBy

In a message contract, `triggeredBy` specifies **the method the test will invoke to trigger the message-producing behavior**. It is useful when the provider does not wait for an inbound message, but instead emits a message after an internal operation or business action is called.

A conceptual contract:

~~~groovy
Contract.make {
    description "Publishes an inventory event after reservation"

    label "inventory_reserved"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            eventType: 'InventoryReserved',
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

Meaning:

1. SCC generates a provider-side test from the contract.
2. The test calls the `publishInventoryReserved()` method provided by the test base class.
3. That method calls provider code to emit the message.
4. SCC's message verification mechanism captures the message at the declared destination.
5. The test compares the actual message against `outputMessage`: destination, headers, and body.

`triggeredBy` is not an event name, topic, or queue. It is the name of the Java method that the generated test invokes. `sentTo` is what describes where the message is sent.

## 3. Distinguishing triggeredBy from Message Input

SCC can describe both directions of a message boundary:

| Contract type | Meaning | Common DSL |
|---|---|---|
| Provider receives message | Test puts a message into an input destination to verify provider handling | `input { messageFrom(...); messageBody(...); ... }` |
| Provider emits message after action | Test calls a method triggering the producer and then verifies output | `input { triggeredBy('method()') }` and `outputMessage { ... }` |
| Provider emits message from internal flow | Test hook calls service/job/command; output is captured at destination | `triggeredBy(...)` combined with `outputMessage` |

Example:

~~~groovy
input {
    messageFrom('inventory-commands')
    messageBody([
        command: 'RESERVE',
        sku: 'SKU-42'
    ])
}
~~~

The snippet above describes a message sent **into the provider**. Meanwhile:

~~~groovy
input {
    triggeredBy('publishInventoryReserved()')
}
outputMessage {
    sentTo('inventory-events')
    body([eventType: 'InventoryReserved'])
}
~~~

The latter describes the test calling a method so the provider **emits a message outward**.

Do not place both `messageFrom` and `triggeredBy` in the same contract simply because both belong to the `input` block. Choose the exact interaction model to test. A complex workflow may require multiple contracts or dedicated tests.

## 4. Structure of a Message Contract with Output

An output message contract typically includes these components:

| Component | Role |
|---|---|
| `description` | Describes the business scenario |
| `label` | Identifies the interaction/message in certain workflows |
| `input { triggeredBy(...) }` | Triggers the message-emitting behavior via a method hook |
| `outputMessage` | Describes the message the provider must send |
| `sentTo(...)` | Logical destination/channel/topic/queue observed by the verifier |
| `body(...)` | Expected payload |
| `headers { ... }` | Message metadata such as content type and event metadata |

Minimal example:

~~~groovy
Contract.make {
    description "Emits a notification after an order is accepted"

    input {
        triggeredBy('emitOrderAccepted()')
    }

    outputMessage {
        sentTo('order-events')
        body([
            eventType: 'OrderAccepted',
            orderId: 'ORD-1042'
        ])
    }
}
~~~

This is a Groovy DSL example for provider message verification. Exact syntax and the message backend depend on the SCC version and the project's Spring Integration, Spring Cloud Stream, or broker adapter configuration.

## 5. Where Does the Trigger Method Live?

The method pointed to by `triggeredBy` must be available in the **provider test base class** that generated contract tests extend or use per SCC configuration. That method is typically a public test hook, not an HTTP endpoint.

Example:

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryMessagingBase {

    @Autowired
    private InventoryEventPublisher publisher;

    public void publishInventoryReserved() {
        InventoryReserved event = new InventoryReserved(
            "R-42",
            "SKU-42",
            2
        );

        publisher.publish(event);
    }
}
~~~

In the contract:

~~~groovy
input {
    triggeredBy('publishInventoryReserved()')
}
~~~

The method name must match the method provided by the base class. Keep the method simple, deterministic, and repeatable in tests.

### Design Requirements for Trigger Methods

- Accessible to generated tests per the base class mechanism of the SCC version in use.
- Has a signature compatible with how SCC invokes the method; a common pattern is a no-argument method.
- Triggers real provider behavior rather than constructing a fake message and sending it directly to the test verifier.
- Prepares required state/fixtures before emitting the message.
- Does not depend on production data or leftover state from previous tests.
- Performs no side effects outside test scope.

Do not use a `private` method or a method inside a bean that generated tests cannot call if SCC expects the hook on the base test class. If the signature takes parameters or returns a value, verify support in your specific version; do not assume every Java method is valid.

## 6. Wiring the Trigger to a Spring Publisher

Example provider using Spring Cloud Stream `StreamBridge` to send an event:

~~~java
public record InventoryReserved(
    String reservationId,
    String sku,
    int quantity
) {}

@Component
class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        streamBridge.send("inventoryEvents-out-0", event);
    }
}
~~~

The binding can map to a destination:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory-events
          content-type: application/json
~~~

The test hook method calls the publisher:

~~~java
public void publishInventoryReserved() {
    publisher.publish(new InventoryReserved(
        "R-42",
        "SKU-42",
        2
    ));
}
~~~

In the contract:

~~~groovy
Contract.make {
    description "Publishes an inventory reservation event"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

`inventoryEvents-out-0` is the Spring Cloud Stream binding name; `inventory-events` is the configured destination. `sentTo` must match the destination the message verifier is observing. The exact mapping depends on the binder, test configuration, and SCC messaging integration.

This is an architectural example, not a runnable configuration for every binder. The project must configure the appropriate message verifier, test binder, or test broker so messages are sent and captured in the right place.

## 7. Which Production Logic Should the Trigger Method Call?

You can design the trigger along one of two lines:

**Call an application service or publisher abstraction directly** when the contract goal is to verify an event emitted after an internal action:

~~~java
public void publishInventoryReserved() {
    reservationService.reserve("SKU-42", 2);
}
~~~

Here `reservationService.reserve(...)` runs business logic and emits the event through the real publisher.

**Call a public command/service method** if that is the primary business entry point the provider wants to protect:

~~~java
public void acceptOrder() {
    orderApplicationService.accept(
        new AcceptOrderCommand("ORD-1042")
    );
}
~~~

Avoid writing a trigger like this:

~~~java
public void publishInventoryReserved() {
    messageVerifier.send(
        "inventory-events",
        new InventoryReserved("R-42", "SKU-42", 2)
    );
}
~~~

If the test hook sends a message directly through the verifier, the test only proves that test code can send a payload. It bypasses the provider implementation and does not verify whether the actual producer emits the right event.

A good trigger **invokes application code**; the message verifier only observes and verifies the output.

## 8. outputMessage: Destination, Payload, and Headers

An output message is not just a JSON body. Consumers may depend on destination, event type, content type, or metadata.

Example:

~~~groovy
outputMessage {
    sentTo('inventory-events')
    body([
        eventType: 'InventoryReserved',
        reservationId: 'R-42',
        sku: 'SKU-42',
        quantity: 2
    ])
    headers {
        header('contentType', applicationJson())
        header('event-version', '1')
    }
}
~~~

Points to align on:

- The destination must match the name used by the consumer subscription.
- The payload schema must match consumer behavior.
- The content type must allow the consumer to deserialize the payload.
- Event version or schema version should be included only if it is published metadata.
- Correlation/trace headers must follow system conventions.

Do not put every broker-internal header into the contract. Describe only the headers at the integration boundary that consumers actually rely on.

## 9. Message Headers Differ from HTTP Headers

Message headers are metadata on the message envelope, not HTTP headers. Example:

~~~text
Message:
  payload:
    reservationId: R-42
    sku: SKU-42
  headers:
    contentType: application/json
    event-version: 1
    correlationId: corr-1009
~~~

Depending on the binder, some metadata may be added automatically or transformed during serialization. Contracts should verify headers meaningful to consumers and avoid locking onto technical headers that vary by broker.

If the consumer needs `correlationId`, the provider must attach that value to the message. If a correlation ID is only generated by a test binder, do not treat it as committed provider behavior.

## 10. Object Payloads and Text Payloads

For JSON events, payloads are typically described as objects:

~~~groovy
body([
    eventType: 'InventoryReserved',
    sku: 'SKU-42',
    quantity: 2
])
~~~

For text payloads:

~~~groovy
body('inventory-reserved:SKU-42')
~~~

Choose the representation matching the content type and serializer. If the producer sends an object that the binder serializes into JSON bytes, the verifier must deserialize according to the corresponding configuration before matching.

Do not compare raw JSON strings if the consumer depends only on JSON structure. Conversely, if the payload is raw text or binary where the consumer reads an exact byte sequence, the contract must reflect that exact data format.

## 11. Isolating State Before Each Trigger

A trigger may invoke a service that requires initial data:

~~~java
public void publishInventoryReserved() {
    reservationService.reserve("SKU-42", 2);
}
~~~

If the database lacks `SKU-42`, the service may reject the request and emit no message. Therefore, the test base class or setup method must prepare provider state:

~~~java
@BeforeEach
void resetFixture() {
    inventoryFixture.reset();
    inventoryFixture.createSku("SKU-42", 5);
}
~~~

Or, if the SCC workflow invokes the trigger without running lifecycle setup as expected, place fixture setup in a hook supported by the test framework and ensure it runs before the trigger.

Principles:

1. Create minimal data for the scenario.
2. Reset state before each generated test.
3. Do not depend on contract execution order.
4. Do not share mutable data across parallel tests.
5. Confirm the trigger produces the right business outcome before checking the message.

Provider state is not the output message. State is an input precondition of the provider test; the output message is the behavior under verification.

## 12. Asynchronous Messages and Waiting Time

A publisher may send messages asynchronously. The trigger method can return before the message reaches the destination:

~~~text
Generated test
  -> call publishInventoryReserved()
      -> application service
          -> async publisher
              -> broker/binder
                  -> output destination
  -> verifier waits for message
  -> compare payload and headers
~~~

If the verifier starts waiting before the message is sent, or waits too briefly, the test may time out even though the provider eventually emits the message.

Checkpoints:

- Was the trigger actually invoked?
- Did the publisher throw an exception or return a failed status?
- Is the binder/test broker ready?
- Is the verifier listening on the right destination?
- Is the polling timeout sufficient for the CI environment?
- Is there an old message in the queue causing a false match?

Do not increase timeouts indefinitely to mask a race condition. Check readiness, destination, fixtures, and ack/consume mechanics first.

## 13. Complete Example: Reservation Event

### 13.1. Event Model

~~~java
public record InventoryReserved(
    String reservationId,
    String sku,
    int quantity
) {}
~~~

### 13.2. Publisher

~~~java
@Component
public class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    public InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        boolean sent = streamBridge.send(
            "inventoryEvents-out-0",
            event
        );
        if (!sent) {
            throw new IllegalStateException(
                "Could not publish InventoryReserved"
            );
        }
    }
}
~~~

### 13.3. Application Service

~~~java
@Service
public class ReservationService {

    private final InventoryRepository inventoryRepository;
    private final InventoryEventPublisher eventPublisher;

    public ReservationService(
            InventoryRepository inventoryRepository,
            InventoryEventPublisher eventPublisher
    ) {
        this.inventoryRepository = inventoryRepository;
        this.eventPublisher = eventPublisher;
    }

    public void reserve(String sku, int quantity) {
        Inventory item = inventoryRepository.findBySku(sku)
            .orElseThrow();

        item.reserve(quantity);
        inventoryRepository.save(item);

        eventPublisher.publish(new InventoryReserved(
            "R-42",
            sku,
            quantity
        ));
    }
}
~~~

### 13.4. Provider Test Base Class

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class InventoryMessagingBase {

    @Autowired
    private ReservationService reservationService;

    @Autowired
    private InventoryFixture inventoryFixture;

    @BeforeEach
    void prepareInventory() {
        inventoryFixture.reset();
        inventoryFixture.createSku("SKU-42", 5);
    }

    public void publishInventoryReserved() {
        reservationService.reserve("SKU-42", 2);
    }
}
~~~

### 13.5. Contract

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Publishes InventoryReserved after reserving stock"

    label "inventory_reserved"

    input {
        triggeredBy('publishInventoryReserved()')
    }

    outputMessage {
        sentTo('inventory-events')
        body([
            reservationId: 'R-42',
            sku: 'SKU-42',
            quantity: 2
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

The classes above illustrate the relationship between the DSL, the test hook, and application code. A real project must configure the plugin, message verifier, binder/test broker, binding destinations, serialization, and base class per the SCC/Spring Cloud Stream versions in use.

## 14. What the Generated Provider Test Must Prove

A meaningful provider-side message contract test must verify:

1. The trigger method exists and is invoked.
2. The trigger actually runs the provider code under test.
3. Provider state for the scenario is prepared.
4. The producer sends the message to the right destination.
5. The message payload matches expectations.
6. Important headers match expectations.
7. The message is emitted within the verifier's allowed window.

A test that only invokes a trigger without verifying the output message is not complete contract verification.

Likewise, a test that sends a payload directly into a test channel does not prove the application producer works.

## 15. label and sentTo Have Different Roles

In some SCC messaging workflows, `label` is the identifier of the message interaction or is used in consumer-side message testing; `sentTo` describes the destination to which the provider sends the message.

Example:

~~~groovy
Contract.make {
    label 'inventory_reserved'
    input {
        triggeredBy('publishInventoryReserved()')
    }
    outputMessage {
        sentTo('inventory-events')
        body([
            eventType: 'InventoryReserved',
            sku: 'SKU-42'
        ])
    }
}
~~~

Do not set `label` to the method name and expect the verifier to automatically know the destination. A value might reuse the same string, but they are two distinct concepts.

## 16. Multiple Output Messages from One Action

A business operation may emit multiple events. For example, reserving stock might emit:

- `InventoryReserved`
- `ReservationAuditRecorded`

If consumers depend on both messages, describe each output per the DSL/version capabilities and specify ordering/delivery policy if ordering is significant.

Do not assume a single `outputMessage` proves all events were emitted. If a workflow requires multiple messages, check SCC syntax for multiple outputs or split contracts/test scenarios so each behavior has clear assertions.

When message ordering is not an API commitment, avoid writing contracts that depend on order simply because a test binder happened to return messages in send order.

## 17. Trigger Methods and Transaction Boundaries

A service method may send a message before or after transaction commit. This affects correctness:

~~~text
reserve stock
  -> update database
  -> commit transaction
  -> publish event
~~~

Or:

~~~text
reserve stock
  -> publish event
  -> transaction commit
~~~

If published before commit and the transaction later rolls back, consumers may receive an event for state that never existed. A contract test that only checks message shape does not automatically prove transaction/outbox semantics.

For critical events, consider the outbox pattern or transaction-aware publishing and write supplementary tests for failure/rollback. The trigger should pass through the proper application entry point so it does not bypass production transaction boundaries.

## 18. Do Not Put Business Logic Inside Test Hooks

A trigger like:

~~~java
public void publishInventoryReserved() {
    publisher.publish(new InventoryReserved("R-42", "SKU-42", 2));
}
~~~

can be useful when the contract only tests publisher serialization at a very narrow boundary. However, if the goal is to verify the reservation flow, the trigger must call the application service:

~~~java
public void publishInventoryReserved() {
    reservationService.reserve("SKU-42", 2);
}
~~~

Choose the entry point matching the behavior to protect:

| Goal | What the trigger should call |
|---|---|
| Verify publisher mapping/serialization | Publisher abstraction |
| Verify event after a business operation | Application service/use case |
| Verify event emitted by a scheduled job | Job method or an entry point safely callable in tests |
| Verify event after receiving a command | Corresponding command handler/service |

Do not duplicate business rules inside the trigger. The test hook only prepares the scenario and invokes the code under test.

## 19. Message Headers and Matching

Consumers usually do not need to match every header. Select meaningful headers:

~~~groovy
outputMessage {
    sentTo('inventory-events')
    body([
        eventType: 'InventoryReserved',
        sku: 'SKU-42',
        quantity: 2
    ])
    headers {
        header('contentType', applicationJson())
        header('event-version', '1')
    }
}
~~~

Headers may include:

- Content type/serialization format.
- Event type or schema version.
- Correlation ID.
- Tenant or routing key if part of the public contract.

Avoid matching timestamps, broker offsets, delivery tags, partitions, or broker-assigned metadata if consumers do not depend on them. Those values can vary between runs and make tests flaky.

## 20. How Do Provider State and Method Triggers Work Together?

`triggeredBy` answers **how to trigger the action**. Provider state/fixtures answer **what state the system must be in before the action**.

Example:

~~~text
Given:
  SKU-42 exists, stock = 5

Trigger:
  publishInventoryReserved()

Expected output:
  InventoryReserved(SKU-42, quantity = 2)
~~~

If stock is only 1, the application may reject the reservation and emit no message. That is a different scenario:

~~~text
Given:
  SKU-42 exists, stock = 1

Trigger:
  attemptReservationExceedsStock()

Expected:
  do not emit InventoryReserved
  or emit ReservationRejected if that is published behavior
~~~

Do not reuse the same trigger with indeterminate fixtures and expect stable output. Test input data must be sufficient to predict the message.

## 21. Verifying No Message Is Emitted When Conditions Are Not Met

Sometimes the important behavior is **not emitting an event** when a business operation fails. This is negative behavior and requires explicit testing.

| Provider state | Trigger | Expected behavior |
|---|---|---|
| Sufficient stock | Reserve 2 units | Emit `InventoryReserved` |
| Insufficient stock | Reserve 5 units | Do not emit `InventoryReserved` |
| SKU does not exist | Reserve SKU | Return error / do not emit event per policy |

Verifying "no message" depends on verifier capabilities and queue control. Ensure the queue is drained/reset before the test and the timeout is reasonable; otherwise, stale messages can cause negative tests to falsely fail.

Do not conclude a contract supports negative message assertions solely because `outputMessage` exists for positive cases. Check your SCC version's capabilities or use supplementary integration tests.

## 22. Configuring the Test Binder and Message Verifier

In test environments, a binder/test infrastructure can stand in for a real broker. The goal is to capture messages from the output destination without depending on external services.

Commonly needed components:

- SCC messaging test support and `@AutoConfigureMessageVerifier` when appropriate.
- Spring Cloud Stream test binder or message channel test configuration.
- Binding name mapped to the contract destination.
- Corresponding serialization/content type.
- Test queues/topics isolated per test context.

Do not assume adding an annotation automatically configures every destination. Different binders use different properties, binding names, and message-capture mechanisms. Read the application's own build and integration test configuration before drawing conclusions.

### Distinguishing Binding Name from Destination

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory-events
~~~

- `inventoryEvents-out-0`: binding name inside the application.
- `inventory-events`: logical destination on the messaging system.

Contracts usually need to describe the destination observed by the verifier. If a binding name is mistakenly put in `sentTo`, the test may fail to receive output even though the producer sent to the right destination.

## 23. Troubleshooting Common Errors

| Symptom | Possible cause | Where to check |
|---|---|---|
| Generated test reports trigger method not found | Wrong method name or base class not configured | Compare `triggeredBy` with public methods on the base class |
| Trigger runs but no message | Publisher not called, or fixture fails preconditions | Check logs/service flow and repository state |
| Message sent to wrong destination | Binding name/destination mapping mismatch | Check `sentTo` and Stream binding |
| Verifier timeout | Async publish, binder not ready, or wrong queue | Check readiness, destination, and timeout |
| Payload has extra/missing fields | DTO/serializer differs from contract | Check event model and JSON serialization |
| Number becomes string | Content conversion or serializer config | Check message payload type/content type |
| Missing header | Publisher did not set metadata | Check message builder/binding headers |
| Test receives old message | Shared queue, not reset | Isolate destination and drain fixtures |
| Test passes when calling publisher directly, but app fails to emit event | Test hook bypasses application service | Invoke production entry point at proper scope |
| Fails only on CI | Broker/test binder readiness or timing | Check startup health, parallelism, and logs |
| Event emitted before commit | Transaction/publishing order | Check transaction boundary/outbox behavior |
| Contract not generated | Wrong DSL/parser/plugin version or source path | Check plugin and contract discovery |

### Investigation Order

1. Confirm the SCC plugin picked up the contract.
2. Read the generated provider test to see where the trigger method is called.
3. Confirm the base test class and Spring context initialize.
4. Set breakpoints/logs at the trigger and application service.
5. Check whether the publisher is called and whether errors occur.
6. Check binding name, destination, and test binder.
7. Inspect the actual message along with its headers/payload.
8. Compare against the contract and identify the exact mismatch.

Do not edit the expected payload to make the test green before determining whether the actual message satisfies the business contract.

## 24. CI/CD Integration

A provider pipeline for message contracts can follow this flow:

~~~mermaid
flowchart TD
    A["Checkout provider + message contracts"] --> B["Generate provider verification tests"]
    B --> C["Start Spring context + test binder"]
    C --> D["Prepare provider state"]
    D --> E["Invoke triggeredBy method"]
    E --> F["Capture output message"]
    F --> G["Verify destination, headers, payload"]
    G --> H{"Contract verification PASS?"}
    H -->|No| I["Fail build and retain report"]
    H -->|Yes| J["Package/publish stub artifacts if workflow requires"]
    J --> K["Consumer CI uses pinned artifact version"]
~~~

The pipeline should record:

- Provider commit/build version.
- Contract source revision.
- SCC plugin/dependency versions.
- Test binder or broker configuration.
- Generated test reports.
- Verified destinations and interactions.
- Stub artifact publish outcome if applicable.

Do not publish stubs before mandatory provider verification passes. Consumer tests using stubs only confirm client compatibility with a simulated artifact; they do not prove the current provider implementation emits the right message.

## 25. Differences from Pact Message Verification

Pact also supports message contracts and has its own consumer/provider workflow. However, the `triggeredBy` syntax in the Spring Cloud Contract Groovy DSL is not Pact syntax.

| Aspect | Spring Cloud Contract | Pact |
|---|---|---|
| Describing provider output | `outputMessage` in SCC DSL | Message Pact via consumer SDK |
| Triggering provider output test | `triggeredBy('method()')` can call a method on the base class | Provider message verification uses provider message handler/verification setup from the Pact SDK |
| Test artifact | Generated tests and stub mappings/artifacts | Pact JSON and verification results |
| Registry/distribution | Maven/artifact repository and Stub Runner per SCC workflow | Pact Broker |
| Provider evidence | Generated provider test reports | Provider verification result published to Broker |

If a boundary uses Pact, do not copy `triggeredBy('...')` verbatim into a Pact test. Use the message verification API of the installed Pact SDK.

## 26. Anti-Patterns to Avoid

| Anti-pattern | Why it is dangerous | Better approach |
|---|---|---|
| Trigger sends message straight to verifier | Bypasses producer implementation | Invoke the real application service/publisher |
| Trigger method contains business rules | Test hook becomes a second implementation | Only prepare scenario and call production code |
| Trigger method relies on unreset database | Order-dependent tests | Isolated fixture per contract |
| `sentTo` uses binding name when verifier expects destination | Test listens in the wrong place | Verify binding-to-destination mapping |
| Matching all broker headers | Tests break easily on technical metadata | Only contract-test headers consumers need |
| Setting huge timeouts to fix races | Masks readiness or async design bugs | Check binder, queue, and polling |
| Ignoring transaction boundaries | Events may emit for rolled-back data | Test transaction/outbox behavior |
| Using test binder while production uses a different broker without integration coverage | Misses serializer/transport differences | Add appropriate broker integration tests |
| Treating consumer stub tests as provider verification | Does not test real implementation | Run generated provider tests |

## 27. Practice Exercise: Emitting OrderAccepted

**Context:** `order-service` is a Spring Boot provider. When an order is accepted, the application emits an `OrderAccepted` event to destination `order-events`.

Expected event:

~~~json
{
  "eventType": "OrderAccepted",
  "orderId": "ORD-1042",
  "customerId": "CUS-9",
  "totalAmount": 125000,
  "currency": "VND"
}
~~~

### Requirements

1. Write an SCC contract with `input { triggeredBy('acceptOrder()') }`.
2. Declare `outputMessage` sent to `order-events`.
3. Set headers `contentType` as JSON and event version per service convention.
4. Write a provider test base class containing an `acceptOrder()` method.
5. The method must call the application service processing the order, not send a message directly via the test verifier.
6. Prepare a fixture for order `ORD-1042` before the trigger.
7. Explain how the message verifier captures the output.
8. Explain how to distinguish binding name from destination.
9. If the generated test times out, list the investigation steps.
10. If order validation fails, describe a separate output contract or non-emission behavior.

### Reference Contract Skeleton

~~~groovy
Contract.make {
    description "Publishes OrderAccepted after accepting an order"

    input {
        triggeredBy('acceptOrder()')
    }

    outputMessage {
        sentTo('order-events')
        body([
            eventType: 'OrderAccepted',
            orderId: 'ORD-1042',
            customerId: 'CUS-9',
            totalAmount: 125000,
            currency: 'VND'
        ])
        headers {
            header('contentType', applicationJson())
        }
    }
}
~~~

This is a DSL skeleton. You must configure the base class, message verifier, and binder properly according to your project's SCC/Spring Cloud Stream version.

### Reference Provider Test Base Class Skeleton

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingBase {

    @Autowired
    OrderApplicationService orderApplicationService;

    @Autowired
    OrderFixture orderFixture;

    @BeforeEach
    void prepare() {
        orderFixture.reset();
        orderFixture.createAcceptedCandidate("ORD-1042");
    }

    public void acceptOrder() {
        orderApplicationService.accept("ORD-1042");
    }
}
~~~

This is an illustrative skeleton; add actual types, imports, beans, and test profiles. `acceptOrder()` is the hook; `orderApplicationService.accept(...)` is the provider behavior that needs verification.

## 28. Checklist Before Using Method Triggers

- [ ] Contract describes a provider output message, not confused with an inbound message.
- [ ] `triggeredBy('method()')` points to the exact hook method.
- [ ] Hook method lives in the base test class used by generated tests.
- [ ] Method signature matches the invocation mechanism of the SCC version.
- [ ] Hook calls the actual application service/publisher under test.
- [ ] Provider state/fixture is prepared before the trigger.
- [ ] Each test has isolated data and can be rerun.
- [ ] `sentTo` matches the destination observed by the verifier.
- [ ] Binding name is distinguished from destination.
- [ ] Payload, content type, and critical message headers are described.
- [ ] Async publishing has reasonable readiness/polling timeouts.
- [ ] Queues/destinations are isolated and do not receive stale messages.
- [ ] Transaction boundaries and outbox semantics are considered if needed.
- [ ] Generated provider tests run against the real implementation.
- [ ] Consumer stub tests are not mistaken for provider verification.
- [ ] CI stores reports and only publishes stubs after appropriate gates.
- [ ] No credentials or sensitive data are included in event contracts.

## 29. Summary

**Generating output messages via method invocation** is a way to test provider message behavior in Spring Cloud Contract when output is emitted after an internal or business action. The contract uses `input { triggeredBy('methodName()') }` to specify the test hook to call, while `outputMessage` describes the destination, payload, and headers the provider must emit.

The trigger method should reside in the provider test base class and invoke the real application service or publisher abstraction. The generated provider test must prepare fixtures, call the hook, capture the message from the destination, and verify its contents. Sending a message directly from the test hook bypasses provider behavior and strips the contract test of its value.

When implementing with Java/Spring, separate binding names from destinations, isolate state, handle async timing, ensure the message verifier/binder matches your SCC version, and check transaction boundaries when events are tied to committed data. Combining generated provider tests with stub-based consumer tests and CI/CD gates turns event contracts into traceable integration evidence.

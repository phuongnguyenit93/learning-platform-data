# Testing Order Creation Events with Message Contracts

In this project, you verify a Spring Boot provider that emits an `OrderCreated` event when an order is created. A consumer such as `shipping-service` relies on that event to start shipping fulfillment. The two services do not call one another directly over HTTP in this flow; they communicate through a message destination. Contract tests must prove that the provider emits the exact message agreed upon with the consumer.

This exercise uses **Spring Cloud Contract (SCC) messaging** to describe a message contract, generate provider tests, and verify messages emitted from the application flow. You will prepare a test base class with `@AutoConfigureMessageVerifier`, write a trigger method calling order-creation business logic, configure destinations, control fixtures and time, and inspect generated test results. Pact message contracts can be used as a complement on the consumer side; both contract types and their evidence must be managed separately.

This is a comprehensive hands-on lesson in the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module helps you automate contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, isolate data, manage contract versions, detect integration-breaking changes, and wire tests into CI/CD. This exercise focuses on one concrete slice: **the provider emits an order-created event and the message verifier validates that event**.

## 1. Objectives and Completion Criteria

After this lesson, you will be able to:

- Describe an output message contract using the SCC DSL.
- Specify the destination, payload, and headers needed by the consumer.
- Invoke the real publisher through a trigger method in the test base class.
- Configure an appropriate message verifier and messaging test adapter.
- Stabilize test data with deterministic IDs and clocks.
- Distinguish contract errors from broker/test infrastructure errors.
- Integrate generated provider message tests into CI and publish artifacts only after verification passes.

**Completion criteria:** the generated provider test must trigger order-creation behavior, observe an `OrderCreated` message at the designated destination, and validate its payload and headers against the contract. A test that merely instantiates a message object manually and compares it to JSON fails this goal, because it bypasses the provider's publisher.

## 2. Business Scenario

Suppose `order-service` provides an order-creation operation. When a valid request is processed:

1. The provider persists the order.
2. The provider creates an `OrderCreated` event.
3. The publisher sends the event to destination `orders.events`.
4. `shipping-service` receives the event and initiates shipping.

The consumer requires these fields:

| Field | Meaning to consumer |
|---|---|
| `eventId` | Event identifier for tracing and idempotent processing |
| `eventType` | Event classification |
| `orderId` | Order identifier |
| `customerId` | Identifies the associated customer |
| `occurredAt` | Business timestamp of order creation |

The consumer also needs to know that the message is JSON and belongs to a supported schema version. In this example, event type and schema version are placed in headers to illustrate metadata outside the payload.

### Contract Scope

The contract protects:

- Provider emits the message to the right logical destination.
- Body has the structure and data types the consumer needs.
- Content type, event type, and schema version headers are accurate.
- Valid triggers produce an observable message.

The contract does not by itself prove:

- The broker guarantees exactly-once delivery.
- Events always arrive in order across every partition.
- Downstream consumers process events idempotently.
- Outbox retries never drop events.
- Order totals match every accounting rule.

Those behaviors require dedicated provider, broker integration, or consumer tests. Keeping scope focused prevents the contract from turning into a sprawling integration test.

## 3. Architecture of the Exercise

```mermaid
flowchart TD
    A[OrderCreated contract DSL]
    B[SCC plugin generates provider test]
    C[Generated test extends OrderMessagingContractBase]
    D[Base class prepares deterministic fixture]
    E[Trigger calls OrderApplicationService]
    F[Provider saves order and publishes event]
    G[Messaging test adapter captures output]
    H[Message verifier compares destination/body/headers]
    I[Generated provider test PASS or FAIL]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

This flow splits two responsibilities:

- The contract DSL states **what the message must look like**.
- The base class states **how to trigger the provider and prepare the verification environment**.

The message verifier bridges generated tests and the messaging test adapter. It does not replace the application's publisher.

## 4. Suggested Source Layout

Example organization of relevant files:

```text
order-service/
├── src/main/java/com/acme/orders/
│   ├── OrderApplicationService.java
│   ├── OrderEventPublisher.java
│   └── OrderCreated.java
├── src/main/resources/
│   └── application.yml
├── src/test/java/com/acme/orders/contract/
│   ├── OrderMessagingContractBase.java
│   └── OrderContractFixture.java
├── src/test/resources/contracts/
│   └── order-created.groovy
└── build configuration
```

Actual contract paths and generated test source locations depend on Maven/Gradle plugin configuration. This structure merely separates application code, test base/fixtures, and source contracts. Never edit generated sources manually; edit contracts or generator settings and regenerate.

## 5. Locking Down the Event Schema Before Writing the Contract

Select a sample payload:

```json
{
  "eventId": "EV-700",
  "orderId": "O-700",
  "customerId": "C-18",
  "occurredAt": "2026-12-12T10:15:30Z"
}
```

Message headers:

```text
contentType: application/json
eventType: OrderCreated
schemaVersion: 1
```

Agree on where each piece of information lives. If the consumer reads `eventType` from a header, never move that field into the body and claim the contract did not change. If the consumer deserializes `schemaVersion` from the body, a header of the same name cannot substitute for that field.

### Exact Value or Matcher?

In the first exercise, deterministic fixtures let you check exact values. In real systems, event IDs and timestamps are usually dynamic. When the consumer needs only valid types/formats, use type/regex/date-time matchers rather than locking an arbitrary value. However, broad matchers should not hide business-meaningful values such as `orderId`.

## 6. Creating the Event Model in Java

Use a DTO/record representing the event:

```java
package com.acme.orders;

import java.time.Instant;

public record OrderCreated(
    String eventId,
    String orderId,
    String customerId,
    Instant occurredAt
) {
}
```

If the project uses a Java version without records, substitute an immutable class with constructor and getters. Choose serialization consistent with the contract; for instance, JSON uses camelCase like `eventId` and `orderId`. If Jackson uses a different naming strategy, the contract must reflect the actual JSON the consumer receives.

Never expose a JPA entity directly as an event payload. The event DTO is a communication schema managed independently of internal table layouts. That prevents database column changes from silently altering message contracts.

## 7. Implementing the Publisher for the Output Binding

Example using Spring Cloud Stream `StreamBridge` to send events over an output binding:

```java
package com.acme.orders;

import org.springframework.cloud.stream.function.StreamBridge;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Component;

@Component
public class OrderEventPublisher {
    private final StreamBridge streamBridge;

    public OrderEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(OrderCreated event) {
        var message = MessageBuilder.withPayload(event)
            .setHeader("eventType", "OrderCreated")
            .setHeader("schemaVersion", 1)
            .build();

        streamBridge.send("orderCreated-out-0", message);
    }
}
```

`orderCreated-out-0` is the logical binding name the application sends through `StreamBridge`. Physical destinations are configured separately. In real projects, verify your exact Spring Cloud Stream version and binder; message conversion and header mapping APIs can differ across serializers and binders.

If the project does not use Spring Cloud Stream, preserve the same application event/publisher abstraction while swapping the adapter to Spring Integration, Kafka, RabbitMQ, or your real transport. The contract destination must match the logical destination observable by the SCC message verifier.

## 8. Configuring Destinations in Tests and Application

Illustrative Spring Cloud Stream configuration:

```yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreated-out-0:
          destination: orders.events
          content-type: application/json
```

Here:

- The application sends to binding `orderCreated-out-0`.
- The binder maps that binding to destination `orders.events`.
- The test adapter must capture the exact destination/binding per your integration.

Do not assume binding names and topic names are always identical. If the verifier adapter identifies output channels by binding name instead of physical destination, `sentTo(...)` in the contract must use the name required by the adapter. Verify how SCC integration maps destinations in your project version.

### Using a Test Binder

With Spring Cloud Stream, a test binder / in-memory binder captures messages without requiring a running Kafka or RabbitMQ broker. Add the test binder dependency compatible with your Spring Cloud Stream BOM to the test runtime classpath and configure a test profile to select it.

A test binder works well for contract testing at the abstraction layer. When the goal is verifying real broker serialization, routing, or partitioning, add integration tests with a broker container or test broker environment. Never let generated tests publish messages to production or staging.

## 9. Writing the Groovy Message Contract

Create the source contract file, e.g., `order-created.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Provider publishes OrderCreated after creating an order"
    label "order-created"

    input {
        triggeredBy("triggerOrderCreated()")
    }

    outputMessage {
        sentTo("orders.events")
        headers {
            header("contentType", "application/json")
            header("eventType", "OrderCreated")
            header("schemaVersion", 1)
        }
        body([
            eventId: "EV-700",
            orderId: "O-700",
            customerId: "C-18",
            occurredAt: "2026-12-12T10:15:30Z"
        ])
    }
}
```

Parts:

- `label` identifies the message interaction.
- `triggeredBy` names the method invoked to trigger the provider.
- `sentTo` specifies the destination to observe.
- `headers` describes metadata the consumer depends on.
- `body` describes the JSON payload.

The destination name here is a logical contract destination. Adjust it to your test adapter/binder integration so contract, output binding, and verifier all point to the same message stream.

### When to Use Matchers?

If event IDs and timestamps are generated dynamically, replace exact matchers with type/format rules supported by your SCC DSL version. Keep exact matching for `orderId` when the consumer expects that scenario's exact order. Never apply an "any object" matcher across the entire body, because that fails to detect missing or re-typed critical fields.

## 10. Preparing the Test Base Class with Message Verifier

The base class supplies the Spring context and message verifier:

```java
package com.acme.orders.contract;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.verifier.messaging.boot.AutoConfigureMessageVerifier;

@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {
}
```

`@AutoConfigureMessageVerifier` instructs Spring Cloud Contract to configure a message verifier matching the messaging test integration on the classpath. It does not install a broker, create bindings, or invoke publishers by itself. A test binder/broker adapter and application configuration must still be present.

Generated provider tests extend this base class. Ensure the FQN/package is configured accurately in the plugin, the base class sits in the test source set, and generated tests compile cleanly.

## 11. Writing the Trigger Method Calling Order Creation Logic

The contract invokes `triggerOrderCreated()`, so the base class must provide that method:

```java
package com.acme.orders.contract;

import com.acme.orders.OrderApplicationService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.verifier.messaging.boot.AutoConfigureMessageVerifier;

@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {

    @Autowired
    private OrderApplicationService orderApplicationService;

    @Autowired
    private OrderContractFixture fixture;

    public void triggerOrderCreated() {
        fixture.prepareCreateOrder("O-700", "C-18");
        orderApplicationService.createOrder("O-700", "C-18");
    }
}
```

This is the complete example replacing the empty base class above; do not declare two classes with the same name in the same source set. The trigger must call the real application service so the test traverses order persistence and the publisher. Never invoke the verifier directly or forge a message inside the trigger.

The method must have visibility accessible to generated tests. Method names in the DSL and Java must match verbatim. If you rename the Java method, update the contract DSL in the same change.

## 12. Preparing Isolated Fixtures

The fixture creates input data for the scenario:

```java
package com.acme.orders.contract;

import com.acme.orders.CustomerRepository;
import org.springframework.stereotype.Component;

@Component
public class OrderContractFixture {
    private final CustomerRepository customers;

    public OrderContractFixture(CustomerRepository customers) {
        this.customers = customers;
    }

    public void prepareCreateOrder(String orderId, String customerId) {
        customers.ensureCustomerExists(customerId);
        // Reset only the order data owned by this scenario.
    }
}
```

This example assumes the repository provides a suitable helper; substitute your project's real fixture API. If `createOrder` requires the customer to exist, prepare the customer before triggering. Do not pre-insert the order in its final state when the goal is verifying that the service creates the order and emits the event itself.

Isolation principles:

- Use scenario-specific IDs, e.g., `O-700`.
- Clean up only data created by the test.
- Never truncate shared databases.
- Never share mutable fixtures across parallel generated tests.
- If tests execute across server threads or brokers, ensure data commits before publishers or workers read it.

## 13. Making IDs and Timestamps Reproducible

The sample event uses `EV-700` and a fixed timestamp for readability. Production should inject an ID generator and a clock:

```java
public class OrderApplicationService {
    private final Clock clock;
    private final EventIdGenerator eventIds;
    private final OrderEventPublisher publisher;

    public OrderApplicationService(
        Clock clock,
        EventIdGenerator eventIds,
        OrderEventPublisher publisher
    ) {
        this.clock = clock;
        this.eventIds = eventIds;
        this.publisher = publisher;
    }

    public void publishCreated(Order order) {
        var event = new OrderCreated(
            eventIds.nextId(),
            order.id(),
            order.customerId(),
            clock.instant()
        );
        publisher.publish(event);
    }
}
```

In the test profile, supply `Clock.fixed(...)` and a generator returning `EV-700`. That keeps provider code exercising the exact same dependency path while producing deterministic test inputs. When the test objective is validating ID/timestamp formats rather than exact values, use matching rules instead of fixing those values.

## 14. Generating Provider Tests and Inspecting Generated Code

When running the SCC plugin in the project build lifecycle, contract DSLs are read and generated provider tests are created. The plugin needs to know the base class:

```xml
<configuration>
    <testFramework>JUNIT5</testFramework>
    <baseClassForTests>
        com.acme.orders.contract.OrderMessagingContractBase
    </baseClassForTests>
</configuration>
```

This is an illustrative configuration excerpt; place it in the SCC Maven plugin configuration and pin versions compatible with Spring Boot/JUnit. With Gradle, use the corresponding plugin version's extension/task configuration.

After generating, open the generated test to confirm:

- A class was generated from contract `order-created`.
- The class extends `OrderMessagingContractBase`.
- The generated method invokes `triggerOrderCreated()`.
- The test uses the message verifier to receive the message.
- Assertions check destination, headers, and body per contract.

Generated output names and packages can vary across SCC versions. Never edit generated files; if inheritance or triggers are wrong, fix plugin configuration, contracts, or base classes and regenerate.

## 15. Running Tests Step by Step and Classifying Outcomes

Execution workflow:

1. Compile application and test sources.
2. Generate provider tests from contract DSL.
3. Run generated message provider tests.
4. Inspect test reports and message verifier logs.
5. On `PASS`, confirm the exact interaction executed rather than zero tests.
6. On `FAIL`, distinguish trigger/setup, destination, headers, payload, and timeout issues.

In a Maven project, build commands typically bind to SCC plugin lifecycles, such as:

```bash
mvn clean verify
```

Use only commands appropriate for the plugins/tasks configured in your real repository. This is guidance for learners; no build was executed while writing this lesson.

### Expected PASS Criteria

| Check | Expected outcome |
|---|---|
| Generated test discovery | Test exists for `order-created` |
| Base class | Extends `OrderMessagingContractBase` |
| Trigger | Invokes `triggerOrderCreated()` |
| Provider behavior | Saves order and invokes publisher |
| Message capture | Message observed at matching destination |
| Headers | Content type, event type, and schema version match |
| Body | Event ID, order ID, customer ID, and `occurredAt` match |
| Build report | Test executed and PASSED |

## 16. Testing Failures to Prove the Contract Works

A sound contract test must fail when the provider changes important behavior. Test each variation on a separate practice branch, then restore the implementation:

| Intentional change | Expected outcome | Reason |
|---|---|---|
| Send to `orders.cancelled` | FAIL | Wrong destination |
| Rename `orderId` to `order_id` | FAIL | Consumer cannot find agreed field |
| Send `schemaVersion` as string instead of integer | FAIL if contract enforces integer | Wrong header type |
| Drop `customerId` | FAIL | Missing field needed by consumer |
| Change `eventType` to `OrderPlaced` | FAIL | Wrong event type |
| Skip calling publisher | FAIL due to no message received | Provider did not emit event |
| Add internal header unused by contract | May PASS | Consumer does not depend on that header |

Never weaken contract matchers just to keep tests passing. The goal is verifying matchers distinguish meaningful breaks from changes that do not impact consumers.

## 17. Handling Invalid Order Creation Cases

An invalid order request must not emit `OrderCreated`. This is separate business behavior:

- Unit/integration tests verify the service rejects invalid inputs and does not save orders.
- Tests verify the publisher emits nothing when validation fails.
- Positive message contracts still describe events emitted on valid order creation.

Do not mix negative interactions into positive output contracts by loosening matchers. If consumers need to receive an `OrderCreationRejected` event, define a distinct message contract with its corresponding destination, event type, and body.

## 18. Handling Asynchrony, Transactions, and Outbox

If the publisher sends messages asynchronously, the trigger may return before the verifier receives the event. Use bounded receive/await support from the integration rather than fixed `Thread.sleep`. Timeouts must be long enough for the test binder/broker topology without hiding genuine publish failures.

If the service uses a transactional outbox:

1. Trigger calls the application service to create the order and write an outbox row.
2. Transaction commits.
3. Outbox publisher reads the row and emits the message.
4. Message verifier awaits the message at the destination.

Tests must respect transaction boundaries. A test method that rolls back its transaction while a worker runs on another thread can prevent the worker from seeing the outbox row. Conversely, real commits into a shared database require post-test data cleanup.

Contracts verify message shape and destination. Guarantees around atomicity, retries, duplicate delivery, and ordering require dedicated integration tests suited to the broker/outbox.

## 19. Consumer Tests Using the Same Message Schema

The provider contract test above verifies event emission. The consumer must also test that its handler reads payloads and headers properly:

```java
@Component
public class ShippingOrderCreatedHandler {
    public void handle(OrderCreated event) {
        // Start shipping workflow for event.orderId().
    }
}
```

In the consumer project, test the handler with event fixtures and verify the workflow starts cleanly. When using Pact message contracts, consumer tests can generate a message Pact describing expected messages; provider message verification then proves the provider emits compatible messages per the Pact message workflow.

SCC DSL/generated provider tests and Pact message contracts are distinct mechanisms. Never treat an SCC stub JAR as a Pact file, nor an SCC message verifier result as a Pact Broker verification result. Schemas and fixtures can be shared, yet publishing and evidence must follow each tool's model.

## 20. Diagnosing Common Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Generated tests not created | Contract path/DSL not read by plugin | Plugin config and contract source directory |
| Generated tests fail to compile | Wrong base class FQN or trigger method | Package, visibility, test classpath |
| No message captured | Trigger skipped publisher or binding unconfigured | Application service and output binding |
| Message appears at different destination | Contract/binding mapping mismatch | `sentTo`, binding name, and destination |
| Body mismatch | Serializer/naming strategy or fixture differs | Actual JSON and DTO |
| Header mismatch | Adapter alters header types or omits metadata | Raw message headers and binder config |
| Timeout | Async worker/broker not ready or failed to publish | Readiness, timeout, publisher logs |
| Flaky in parallel runs | Shared destination, fixture ID, or queue state | Namespace and cleanup |
| Passes yet production publisher never runs | Trigger fabricated fake message directly | Trigger must invoke real service/publisher |
| CI missing verifier bean | Missing SCC messaging integration/test dependency | Test classpath and `@AutoConfigureMessageVerifier` |

### Isolation Sequence

1. Was the contract read and the generated test created?
2. Does the generated test extend the right base class?
3. Was the trigger method invoked?
4. Did the application service invoke the publisher?
5. Did the test adapter capture the right destination?
6. Did the message arrive with body/header mismatches, or never arrive before timeout?
7. Do fixtures, transactions, or async workers depend on another test's state?

Do not loosen matchers before locating the failure. If no message arrived, changing a body regex will not fix the problem.

## 21. Integrating the Exercise into CI/CD

Provider pipelines should execute in sequence:

```mermaid
flowchart TD
    A[Commit application code and message contract]
    B[Compile and generate provider tests]
    C[Verify generated tests are discovered]
    D[Start isolated messaging test adapter]
    E[Run OrderCreated provider verification]
    F{Required interactions PASS?}
    G[Package provider and stub artifact]
    H[Publish versioned artifact]
    I[Fail build and keep diagnostics]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G --> H
    F -->|No| I
```

Critical conditions:

- Pin compatible SCC plugin, Spring Boot, Spring Cloud Stream/binder, and JUnit versions.
- Test profiles use test binders or broker containers, never production brokers.
- Generated tests actually execute; zero tests is never treated as `PASS`.
- Fixtures and destinations are isolated per job/test run.
- Asynchronous timeouts are bounded.
- Stub artifacts are generated from the same contract revision verified by the provider.
- Artifact versions tie to immutable commits/builds.

If provider verification fails, never publish the stub artifact as verified. When errors stem from broker/test-container infrastructure, retain diagnostics and classify accurately instead of loosening contracts.

## 22. Extension Exercises

Once the baseline scenario PASSES, try these changes:

1. Add a `shippingMethod` field to the event and evaluate whether the consumer needs it.
2. Add schema version `2` and choose a compatibility strategy while old consumers still do not read the new field.
3. Replace fixed IDs with dynamic IDs using appropriate regex/type matchers.
4. Add a correlation ID in headers and verify the consumer receives the metadata properly.
5. Run tests in parallel to uncover interfering shared fixtures/destinations.
6. Move the publisher from synchronous send to an outbox/async worker and adjust test synchronization.
7. Create a Pact message contract in the consumer project and compare evidence with the SCC provider test.

For each change, document whether the contract changed, whether the provider implementation changed, whether consumers needed updates, and which CI gate detects incompatibility.

## 23. Project Completion Checklist

- [ ] Event schema has clear name, payload, and headers.
- [ ] Provider uses a dedicated event DTO rather than serializing internal entities directly.
- [ ] Application service creates the order and invokes the real publisher.
- [ ] Output binding/destination are configured explicitly.
- [ ] Contract DSL specifies label, trigger, destination, body, and headers.
- [ ] `triggeredBy` matches a public method on the base class.
- [ ] Base class uses `@SpringBootTest` and `@AutoConfigureMessageVerifier` properly.
- [ ] Messaging test adapter/binder matches dependency versions.
- [ ] Fixtures create independent scenario inputs and clean up within scope.
- [ ] Clock/IDs are reproducible or validated via format matchers.
- [ ] Generated test extends the right base class and actually executes.
- [ ] Tests fail when critical destination/body/header values change.
- [ ] Tests do not rely on fixed `Thread.sleep`.
- [ ] Transactions, outbox, and async lifecycles are handled intentionally.
- [ ] Tests never send messages to production or staging.
- [ ] Consumer handler has dedicated tests for the message schema.
- [ ] Pact message workflow is kept distinct from SCC generated provider tests.
- [ ] CI catches zero-test runs and publishes artifacts only after verification.

**Remember:** this exercise is complete when tests start from the order-creation business trigger through the real publisher, the message verifier captures the event at the destination, and payload/headers match the contract. The SCC base class prepares the Spring context and trigger; the contract DSL describes the message; the test binder/broker adapter provides observation. Keep fixtures, IDs, clocks, transactions, and async timeouts deterministic so results are reproducible. When provider contracts change, generated tests and CI must pinpoint exactly which interactions remain compatible with consumers.

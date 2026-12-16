# Preparing the Message Verifier in the Base Class

In messaging contract testing, a provider may communicate with consumers via messages/events instead of direct HTTP responses. For example, `order-service` emits an `OrderCreated` event to destination `orders.events` after creating an order; a consumer like `shipping-service` receives that event to initiate shipping. The contract must protect the contents, headers, and destination that both sides agreed upon.

Spring Cloud Contract (SCC) supports generating provider tests for message contracts. The generated tests need to know how to start the Spring application, trigger the message-emitting behavior, and observe the actual message. **The base test class** is where those pieces are prepared. For messaging tests, the `@AutoConfigureMessageVerifier` annotation helps configure the message verifier that generated tests use to inspect emitted messages.

This lesson belongs to the **Spring Messaging** chapter of the hands-on module on contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract. It focuses on preparing the message verifier in the base class, connecting trigger methods to the contract DSL, configuring destination/body/headers, managing fixtures and asynchrony, and integrating generated message tests into CI/CD. The goal is for generated tests to run against the provider's real publishing flow rather than checking a manually constructed message object in the test.

## 1. What Problem Does the Message Verifier Solve?

In an HTTP contract test, the generated test can send an HTTP request to the application and read the response. With messaging, the provider typically publishes messages through an abstraction such as Spring Cloud Stream, Spring Integration, or a broker adapter. Tests need a mechanism to:

1. Trigger the business behavior that causes the provider to publish a message.
2. Receive the sent message through the messaging path configured for tests.
3. Wait for a bounded period if publishing is asynchronous.
4. Compare destination, headers, and payload against the contract.

SCC provides a message verification abstraction so generated tests do not have to write transport-specific logic themselves. `@AutoConfigureMessageVerifier` instructs the Spring test context to configure the message verifier matching the project's integration and dependencies.

### Components to Distinguish

| Component | Responsibility |
|---|---|
| Contract DSL | Describes input/output messages, destination, body, headers, and trigger |
| Generated provider test | Calls the trigger or feeds input into the provider, then checks the outcome |
| Base test class | Starts the Spring context, provides fixtures, trigger methods, and test configuration |
| Message verifier | Observes/receives messages via the configured messaging test mechanism |
| Broker/binder/test adapter | Transports or captures messages in the test environment |
| Provider application | The real business code and publisher under test |

The message verifier does not replace the publisher in the application and does not fabricate contract-compliant messages on its own. It observes messages actually emitted by the provider flow via the corresponding integration test adapter.

## 2. Flow of Generating and Running a Message Provider Test

An output message contract typically specifies a label, trigger, destination, and payload. The SCC plugin generates a test from that contract. The base class provides the application and trigger method; the message verifier observes the result:

```mermaid
flowchart TD
    A[Message contract DSL]
    B[SCC generates provider test]
    C[Generated test inherits base class]
    D[Base class starts Spring context]
    E[Generated test invokes trigger method]
    F[Provider business service publishes message]
    G[Message verifier captures message]
    H[Compare destination, headers and body]
    I[Verification PASS or FAIL]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

The crucial point is that the generated test must trigger the right business path. If the base class creates a `Message` itself and hands it straight to the verifier, the test only confirms a sample message rather than proving the production publisher emitted the right message.

## 3. Declaring a Message Contract with Trigger and Output

Example Groovy contract for provider `order-service` emitting an event:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Publish OrderCreated when an order is created"
    label "order-created"

    input {
        triggeredBy("triggerOrderCreated()")
    }

    outputMessage {
        sentTo("orders.events")
        body([
            eventType: "OrderCreated",
            orderId: "O-700",
            customerId: "C-18"
        ])
        headers {
            header("contentType", "application/json")
        }
    }
}
```

This is an illustrative DSL example for an output message contract. Exact syntax for headers, triggers, and destination mapping can vary in detail by SCC version and transport module; use the DSL/API matching your pinned plugin version. Component meanings:

- `label`: identifier name for the message contract, useful for generated tests and stub metadata.
- `triggeredBy`: method name the generated test calls to trigger provider behavior.
- `sentTo`: destination the provider must send the message to.
- `body`: JSON payload consumers rely on.
- `headers`: metadata that must be preserved, such as content type, event type, or correlation key if specified by the contract.

This contract states that when the trigger runs, the provider must emit a matching message to `orders.events`. It does not by itself describe the full order-saving flow, retries, transactions, or downstream consumers.

## 4. Minimal Base Class for Message Verification

The base class typically needs a Spring Boot test context and the `@AutoConfigureMessageVerifier` annotation. Example:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.verifier.messaging.boot.AutoConfigureMessageVerifier;

@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {
}
```

This annotation asks SCC to auto-configure a message verifier based on the messaging integration present on the test classpath and the application's configuration. An empty base class can suffice if the provider already exposes a trigger mechanism invokable by SCC and the test environment configures the destination.

In many projects, the base class also needs to:

- Inject services/application facades to trigger business behavior.
- Prepare database fixtures or fake dependencies.
- Configure deterministic clocks/ID generators.
- Configure the broker/binder/test channel.
- Declare helpers to reset state between generated tests.
- Expose public trigger methods for the contract DSL.

Do not mechanically add dependencies or annotations for Kafka, RabbitMQ, Spring Integration, or Spring Cloud Stream. Pick the integration matching the provider's actual transport and SCC version.

## 5. Providing the Trigger Method in the Base Class

Contract `triggeredBy("triggerOrderCreated()")` needs a method the generated test can call. Example base class:

```java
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
        fixture.prepareOrder("O-700", "C-18");
        orderApplicationService.publishOrderCreated("O-700");
    }
}
```

The example assumes the application has an `OrderApplicationService` facade and the publisher is called inside the business method. The method name in the contract must match a method accessible to the generated test. If the generated class sits in another package, use appropriate visibility (`public` or `protected` per actual invocation/inheritance); avoid package-private methods when the package prevents access.

### The Trigger Must Run Through Provider Code

If `publishOrderCreated` is a real application service, the test exercises the production publisher adapter. If the trigger only calls `messageVerifier.send(...)` to emit a sample message, it does not test whether the provider publishes messages. That pattern may be useful for a separate consumer-input test, but it does not prove the provider's output contract.

Name triggers after business actions like `triggerOrderCreated()` rather than transport names like `sendKafkaMessage()`. The contract describes business conditions; the base class decides how to trigger behavior in the test environment.

## 6. Fixtures and Provider State for Message Contracts

Triggers often need data so the publisher can build events. Fixtures should prepare exact scenario data without depending on other tests:

```java
@Component
public class OrderContractFixture {
    private final OrderRepository orders;

    public OrderContractFixture(OrderRepository orders) {
        this.orders = orders;
    }

    public void prepareOrder(String orderId, String customerId) {
        orders.deleteById(orderId);
        orders.save(new Order(orderId, customerId, OrderStatus.CREATED));
    }
}
```

This example only illustrates a fixture; entities and repositories must match the real application. If the trigger calls a service that creates a new order rather than publishing an existing one, the fixture should create the necessary inputs and let the service perform the transition. Avoid inserting the final state directly if the contract aims to verify that the business operation emits the event at the right time.

Principles:

- Use stable IDs or namespace per scenario.
- Clean up only data created by the test itself; do not truncate shared tables.
- If the message is published after transaction commit, fixtures must commit at the right time so the publisher sees the data.
- Do not share mutable state across generated tests running in parallel.
- If the message payload contains timestamps, inject a `Clock` so tests are reproducible.
- If events carry dynamic IDs, inject an ID generator or use format matchers when consumers do not need exact IDs.

Provider state in Pact and setup/triggers in SCC can share plain Java domain fixtures, though the invocation mechanisms and lifecycles of the two frameworks differ.

## 7. Configuring Destination and Message Transport

The message verifier must observe the exact place where the provider sends messages. In the contract, destination is typically described with `sentTo(...)`; in the application, destination is configured via the corresponding binding/channel/queue/topic.

Example:

```text
Contract destination: orders.events
Application output binding: orders.events
Test verifier output: orders.events
```

These three names must resolve to the same logical destination in test configuration. With Spring Cloud Stream, destination can be mapped through a binding name; with Spring Integration, it may be a channel; with other broker adapters, it may be a topic/queue. Do not assume binding names always equal physical topic names.

### Spring Cloud Stream and Test Binder

If the application uses Spring Cloud Stream, a test binder / in-memory binder can verify message flows without an external broker, provided your dependencies and SCC integration version support that configuration. The test binder typically supplies in-process bindings/channels for tests to capture messages.

Checkpoints:

- The application's output binding is bound to the name used by the contract/verifier.
- The test binder is on the test runtime classpath and active in the test profile.
- Generated tests do not accidentally target a production/staging broker.
- Messages are sent through the application's actual functional beans/producers.
- If using a real binder in integration tests, topics/queues and consumer groups are created in an isolated test namespace.

Not all Spring Cloud Stream or SCC versions share the same test binder APIs/properties. Lock dependencies via compatible BOMs and configure per the integration in use. `@AutoConfigureMessageVerifier` will not infer every binding if the application lacks messaging test support.

### Spring Integration

With Spring Integration, messages may flow through `MessageChannel`s, gateways, or integration flows. The base class must start the real integration flow, and the message verifier must capture the output channel/destination specified by the contract. If a test directly calls a standalone test channel bypassing the production flow, it only verifies a test fixture rather than protecting provider behavior.

### Kafka, RabbitMQ, and Real Brokers

With Kafka/RabbitMQ, you can use a broker test container or dedicated broker test environment when verifying serialization, partitioning/routing, acknowledgements, or broker-specific behavior. When verifying only message payloads and headers at the abstraction layer, an in-memory/test binder may suffice. Choose test infrastructure based on the risk the contract needs to protect.

## 8. Message Body and Headers

Message contracts are more than JSON bodies. Headers can carry metadata consumers need for classification, tracing, or deserialization:

| Header | Example | Meaning |
|---|---|---|
| `contentType` | `application/json` | How to interpret the payload |
| `eventType` | `OrderCreated` | Event kind |
| `correlationId` | `corr-700` | Links steps within a workflow |
| `messageId` | UUID | Message identifier |
| `schemaVersion` | `2` | Event/schema version |
| `partitionKey` | `customer-18` | Key-based routing/ordering, if used by transport |

Contracts should verify headers that consumers actually rely on. There is no need to lock every internal broker header if consumers do not see or depend on them.

### Example Body and Headers

```groovy
Contract.make {
    label "order-created"
    input {
        triggeredBy("triggerOrderCreated()")
    }
    outputMessage {
        sentTo("orders.events")
        headers {
            header("contentType", "application/json")
            header("eventType", "OrderCreated")
            header("schemaVersion", "2")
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

This is illustrative; header types may be strings, integers, or objects depending on the messaging transport. Ensure contract matchers match the actual data types transmitted by the adapter, as some brokers/clients convert headers to specific types.

### Do Not Confuse Transport Headers with Payload Fields

If `schemaVersion` is placed in a header, consumers read metadata from message headers. If the same value is placed in the body, it belongs to the JSON payload. Moving it between header and body can be a breaking change even if the value looks identical. Contracts must reflect the exact location consumer code reads.

## 9. Placing the Message Verifier in the Right Spring Test Context

The base class is where the message verifier is attached to the application context:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {
    // Spring Cloud Contract auto-configures the verifier
    // for the messaging test integration on the classpath.
}
```

Generated tests extending the base class use the verifier provided by SCC auto-configuration. If the test context contains multiple messaging integrations, explicitly configure which adapter/binder is used; do not register multiple transports and expect the framework to always pick the right channel.

### When Should Base Classes Be Split by Transport?

Split base classes if a group of contracts genuinely requires:

- A different transport (e.g., Spring Integration channels vs. Kafka topics).
- Different broker/test binder startup mechanisms.
- Different fixtures or application contexts.
- Different wait/capture mechanisms.
- Separate security/configuration profiles.

Do not split merely because destination names differ if all contracts share the same verifier and test setup. Specific destinations belong in contracts and transport configuration; the base class supplies shared infrastructure.

### Do Not Instantiate a Verifier Yourself Instead of Using Auto-Configuration

An anti-pattern is instantiating a verifier manually in the base class and assuming generated tests will automatically use that instance. Generated code expects the integration configured and injected by SCC following your version's conventions. If replacing a verifier implementation, use the official extension point of your SCC integration rather than creating an unused field.

## 10. Generated Tests Calling Triggers and Awaiting Messages

For an output message contract with `triggeredBy`, the generated test calls the trigger method before checking the output message. Logical flow:

```text
given provider test context is ready
when triggerOrderCreated() is invoked
then provider publishes an event
and verifier receives a message from orders.events
and body/headers match the contract
```

The base class must ensure the trigger does not return before publishing is initiated in a way that causes the test to drop the message. If publishing is synchronous, the method can return once sending completes. If publishing is asynchronous, the verifier must wait for the message within a configured timeout.

### Never Use Fixed Sleeps to Wait for Events

Avoid:

```java
triggerOrderCreated();
Thread.sleep(5000);
assertThat(messageWasPublished()).isTrue();
```

Fixed sleeps both slow tests down when messages arrive early and fall short when CI or the broker runs slower than expected. Use bounded receive/poll timeouts in the message verifier or await mechanisms supported by the integration. On timeout, tests should clearly report the destination and interaction to distinguish "no message" from "wrong message body."

### Timeouts Should Be Bounded

Too-short timeouts cause flaky tests in CI; too-long timeouts slow feedback when the provider fails to publish. Pick timeouts based on transport and test topology, keep consistent policies for similar groups, and document why if a specific interaction needs extra time.

## 11. Message Contracts for Input and Output

The SCC messaging DSL can describe both messages fed into the provider and messages emitted by the provider. Distinguish the directions:

| Direction | Goal | Required components |
|---|---|---|
| Input message | Trigger provider consumer/listener with an inbound message | Input destination, payload/headers, and mechanism to send the message into the app |
| Output message | Verify provider emits a message after an action | Trigger method, output destination, payload/headers, and verifier capture |

Output contract examples use `triggeredBy(...)` and `outputMessage`. For input contracts, the DSL and generated test require configuring a message source appropriate for the transport; do not copy an output base class and assume generated tests will automatically send input into a listener.

A provider can both receive messages from upstream and emit messages downstream. In that case:

1. Input-side tests verify the provider handles incoming messages per contract.
2. Output-side tests verify the provider action emits messages per contract.
3. If input leads to output, integration tests can verify end-to-end flow and side effects.

Not every test suite needs all three layers for every event. Choose based on risk and service ownership.

## 12. Base Class for Multiple Message Contracts

One base class can be shared across output events of the same provider:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderMessagingContractBase {

    @Autowired
    protected OrderApplicationService orderApplicationService;

    @Autowired
    protected OrderContractFixture fixture;

    protected void prepareOrder(String orderId, String customerId) {
        fixture.prepareOrder(orderId, customerId);
    }

    public void triggerOrderCreated() {
        prepareOrder("O-700", "C-18");
        orderApplicationService.publishOrderCreated("O-700");
    }

    public void triggerOrderCancelled() {
        prepareOrder("O-701", "C-19");
        orderApplicationService.cancelAndPublish("O-701");
    }
}
```

This is an illustrative example. If contracts require different provider states, avoid seeding every state in one shared `@BeforeEach`. Trigger methods should prepare or invoke scenario-specific fixtures so each generated test stays independent.

### When to Split the Base Class?

- Event groups use different destinations/binders.
- One group needs a different test profile/security context.
- One group needs distinct triggers or many specialized dependencies.
- Shared setup causes conflicts during parallel test execution.
- The base class turns into a monolithic class branching heavily on event names.

Shared helper classes can house common fixture helpers, while concrete base test classes clearly express each group's transport and application context.

## 13. Verifying Message Body and Headers in the Verifier

The message verifier must compare the actual message against the contract. Key parts typically checked:

- **Destination**: message was sent to the right logical topic/queue/channel.
- **Payload/body**: JSON structure, fields, types, and values used by consumers.
- **Headers**: content type, event type, schema version, or correlation metadata.
- **Count**: whether the interaction requires one message or a set of messages.
- **Timing**: message must be emitted within the specified wait window.

Example actual message:

```json
{
  "eventId": "EV-700",
  "eventType": "OrderCreated",
  "orderId": "O-700",
  "customerId": "C-18",
  "occurredAt": "2026-12-12T10:15:30Z"
}
```

If the consumer relies on `eventType` in a header and the provider moves it into the body, the payload may still be valid JSON while the contract is broken. Conversely, if the consumer only needs `orderId` and never reads internal headers, the contract does not need to lock every broker-added header.

### The Message Verifier Is Not a Business Rule Engine

The verifier confirms message structure and values according to matching rules. It does not by itself prove that:

- The order committed properly in a transaction before the event was emitted.
- The event total equals the sum of order lines.
- Each order emits exactly one event across all retry scenarios.
- Downstream consumers handle events idempotently.
- Messages arrive in order across every partition/broker topology.

Those invariants require dedicated provider unit/integration tests or consumer workflow tests. Contracts describe only the communication interface consumers depend on.

## 14. Handling Asynchronous Messages and Race Conditions

Many publishers emit messages asynchronously. A trigger can return before the broker or test binder receives the message. Generated tests must use receive/await mechanisms with timeouts instead of reading queues immediately.

A classic race condition:

```text
Test starts
  -> triggerOrderCreated() returns
  -> verifier checks destination immediately
  -> no message visible yet
  -> async publisher sends message
Test already failed
```

To reduce flakiness:

1. Use a message verifier/adapter with a receive timeout.
2. Wait conditionally for the message rather than sleeping an arbitrary duration.
3. Bound timeouts so publishing failures do not hang the suite.
4. Use isolated test destinations/consumer groups when the broker retains messages.
5. Clean up leftover messages after an interaction.
6. Never share one queue across parallel tests without correlation/namespacing.

### Choosing Timeouts Based on Test Topology

In-memory binders respond quickly; broker containers need startup and network time. Appropriate timeouts should reflect the running topology rather than picking one huge number everywhere. If CI runners are frequently slow, check resource contention and broker readiness rather than raising timeouts endlessly.

## 15. Correlation IDs and Avoiding Cross-Test Message Mix-Ups

If multiple generated tests publish to the same destination, the verifier can pick up a leftover message from a prior scenario. A correlation key or event ID helps distinguish them:

```text
Scenario A -> orderId O-700 -> eventId EV-700
Scenario B -> orderId O-701 -> eventId EV-701
```

Contracts can verify ID formats or example values; fixtures/triggers must produce matching data. If consumers require correlation IDs matching requests, tests must verify that link in appropriate logic. A matcher checking only that a single value has the right format does not prove it correlates to the request.

### Do Not Implicitly Assume a Clean Queue

Before each test:

- Use per-run or per-scenario topic/queue/group namespaces when the transport supports it.
- Confirm consumer/verifier subscriptions do not pick up stale events.
- Clean up only messages created by the test.
- Never purge a shared queue while other tests are running.
- If using an in-memory test binder, reset channels/collectors using the lifecycle supported by the integration.

## 16. Transaction Boundaries and Publishing Timing

A provider may publish events inside a transaction or after commit. This affects generated tests:

| Model | Behavior | What the test must ensure |
|---|---|---|
| Publish immediately in service method | Message may be sent before transaction commits | Verify appropriate semantics; do not assume DB already committed |
| Publish after-commit | Event is sent only when transaction commits | Trigger/test must complete the transaction properly |
| Transactional outbox | Service writes outbox row; worker emits message later | Wait for publisher worker and verifier with finite timeout |
| Async executor | Trigger enqueues task and returns | Await message and control executor lifecycle |

If the generated test method or base setup runs inside a rolled-back test transaction, an outbox worker may not see uncommitted rows. Conversely, if tests commit directly to a shared database, clean up afterward. Understand transaction boundaries before choosing fixtures or annotations.

### Outbox Contract Tests

With a transactional outbox, a base class can trigger the service to create an order, commit the transaction, and then wait for the outbox publisher to emit the event. Simply calling `repository.insert` directly and mocking a message fails to verify the production outbox flow.

Contracts can still protect only the event body/destination. Separate integration tests verify atomicity between the order row and outbox row as well as publisher retries.

## 17. Choosing Base Classes by Transport and Test Profile

A repository may contain multiple groups:

| Group | Transport/test adapter | Suggested base class |
|---|---|---|
| Order events | Spring Cloud Stream test binder | `OrderStreamContractBase` |
| Integration flow | Spring Integration channel | `OrderIntegrationContractBase` |
| Kafka-specific | Kafka test container | `OrderKafkaContractBase` |
| Rabbit-specific | Rabbit test container | `OrderRabbitContractBase` |

These class names are organizational examples, not built-in SCC classes. Each base class requires annotations and bean config compatible with its transport. If all event contracts share the same binder/test context, a single shared base class can reduce duplication.

### Avoiding Mix-Ups Between Test and Production Brokers

Test profiles must explicitly specify test endpoints/binders. Never let generated tests accidentally emit events to production or staging Kafka/RabbitMQ. Use test credentials, isolated topic/queue namespaces, and network access restrictions.

If using Testcontainers, the base class or shared test configuration can manage container lifecycles. Ensure containers are ready before the Spring context creates producer/consumer connections; never start a separate container inside each trigger method.

## 18. Base Classes and Generated Source Lifecycle

Generated provider tests are outputs of the SCC plugin. The base class must live in the test source set and test classpath so generated code compiles:

```text
src/test/java/
  com/acme/orders/contract/
    OrderMessagingContractBase.java

target/generated-test-sources/
  .../OrderCreatedTest.java

src/test/resources/contracts/
  order-created.groovy
```

Generated source locations vary by Maven/Gradle plugin configuration and version. Never hand-edit generated tests because the next generation overwrites them. If generated code cannot find the base class:

1. Check the base class FQN/package.
2. Confirm the class sits in the test source set.
3. Confirm the plugin generates tests after test sources are recognized.
4. Check the test compile classpath and the generated class's package.
5. Check trigger method names and visibility.

If generated tests compile but see no messages, the issue usually lies in the trigger, destination, verifier integration, fixture, or async lifecycle—not inheritance.

## 19. Diagnosing Message Verification Failures

| Symptom | Possible cause | Where to check |
|---|---|---|
| No message received | Trigger does not invoke publisher or wrong destination | Verify trigger and output binding |
| Timeout only in CI | Slow broker/binder, scarce resources, async worker unready | Readiness, finite timeouts, logs |
| Receives old message | Uncleaned queue/channel or shared consumer group | Namespace and correlation ID |
| Body mismatch | Wrong serializer/mapper or fixture | Compare actual payload with contract |
| Header mismatch | Different content type/schema version/event type | Check adapter header mapping |
| Test passes but production events are not sent | Trigger sends straight to verifier/test channel | Call production application service/publisher |
| Generated test fails to compile | Wrong base class FQN, trigger method, or test dependency | Generated source, test classpath |
| No message verifier bean | Missing annotation/dependency/integration config | `@AutoConfigureMessageVerifier` and messaging test module |
| Consumer group misses event | Wrong binding/group/topic config | Test profile and transport setup |
| Flaky when running in parallel | Shared destination/fixture/state | Namespaces, isolation, serialization |
| Message emitted before commit | Unclear transaction/outbox semantics | Transaction boundary and after-commit behavior |

### Triage Sequence

1. Does the SCC plugin pick up the contract and generate the test?
2. Does the generated test inherit the right base class?
3. Is the trigger method called and does it run real provider code?
4. Is the publisher adapter initialized with the test transport?
5. Does the destination in the contract match the binding/channel/topic?
6. Is the message verifier auto-configured and capturing the right destination?
7. Does a message arrive with wrong body/headers, or does nothing arrive before timeout?
8. Are fixtures, transactions, and async workers isolated from other tests?

Classify the root cause before altering matchers. If no message arrives, loosening body matchers will not fix it.

## 20. CI/CD for Generated Message Provider Tests

A provider pipeline can execute:

```mermaid
flowchart TD
    A[Commit provider code and message contracts]
    B[Compile and generate provider tests]
    C[Check generated tests and base inheritance]
    D[Start Spring test context and messaging test adapter]
    E[Run generated message verification]
    F{All required interactions pass?}
    G[Package provider and stub artifacts]
    H[Publish versioned artifacts]
    I[Fail build and retain diagnostics]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G --> H
    F -->|No| I
```

CI must:

- Pin SCC plugin, Spring Boot, messaging integration, and test framework versions.
- Include test dependencies required by `@AutoConfigureMessageVerifier`.
- Configure a test binder or broker container; never use a production broker.
- Verify generated message tests are actually discovered and executed, preventing zero-test passes.
- Keep fixtures, destinations, and consumer groups isolated per test run.
- Set bounded timeouts and preserve enough logs for debugging.
- Publish stub artifacts only from the same contract revision that passed provider verification.
- Tie provider/stub artifacts to immutable application versions.

If provider verification fails, do not publish artifacts as verified. If failures stem from broker container/network issues, classify them as infrastructure failures rather than automatically relaxing contracts.

## 21. Distinguishing Spring Cloud Contract from Pact Message Verification

Both Pact and SCC can protect message-based interactions, but their mechanisms differ:

| Aspect | Spring Cloud Contract | Pact |
|---|---|---|
| Contract source | SCC DSL (Groovy/YAML per config) | Pact files generated by consumer tests |
| Provider test setup | Generated tests and base class | Provider verifier + provider state handlers |
| Message trigger | SCC DSL can call trigger methods on the base class | Provider state/verification setup per Pact framework |
| Message verifier | SCC messaging verifier integration | Pact message provider verification API/handler per Pact implementation |
| Stub usage | SCC stub artifacts/Stub Runner | Pact mock server/message pact workflow per transport |
| Broker | Artifact repository for SCC stubs; Pact Broker if organization uses Pact separately | Pact Broker stores Pacts and verification/lifecycle metadata |

Do not treat `@AutoConfigureMessageVerifier` as a generic Pact annotation—it belongs to Spring Cloud Contract. Likewise, do not treat an SCC message stub artifact as a Pact message contract. Domain fixtures and publisher code can be reused, but framework-specific lifecycles must be configured separately.

## 22. Checklist for Preparing the Message Verifier in the Base Class

- [ ] Contract describes the right input/output direction, label, destination, body, and headers.
- [ ] Output contract uses a suitable trigger method that exists and is accessible to generated tests.
- [ ] Base class carries `@SpringBootTest` or a test context suitable for the provider.
- [ ] Base class carries `@AutoConfigureMessageVerifier` when using SCC messaging verification.
- [ ] SCC messaging integration/test dependencies match the transport and plugin version.
- [ ] Production provider publisher code is triggered; tests do not send sample messages directly to substitute for the publisher.
- [ ] Destination/binding/channel/topic in the contract matches test configuration.
- [ ] Test binder or test broker environment is explicitly selected; nothing sends to production.
- [ ] Body and headers constrain only what consumers actually need.
- [ ] Fixtures create isolated data and clean up within proper scope.
- [ ] Clocks, IDs, and correlation data are reproducible when required.
- [ ] Async messages are awaited via verifier/await with finite timeouts, not arbitrary sleeps.
- [ ] Transaction/outbox boundaries are understood and data commits when needed.
- [ ] Destinations/consumer groups do not interfere across parallel tests.
- [ ] Generated tests are generated, compiled, and actually run in CI.
- [ ] Provider/stub artifacts are published only after verification meets policy.
- [ ] SCC message verifiers are not confused with Pact message verification.

**Remember:** the Spring Cloud Contract message test base class provides the Spring test context, `@AutoConfigureMessageVerifier`, fixtures, and trigger methods; the contract DSL defines where messages must be emitted and what body/headers they carry. Generated tests invoke real provider behavior, while the verifier observes messages through the transport/test adapter. Keeping destinations, triggers, fixtures, transactions, and async timeouts clear makes message contract tests reliable and prevents mistaking a hand-crafted message for proof that the provider genuinely emits the right event.

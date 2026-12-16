# Input, Output, and Label Model in Message Contracts

In an event-driven system, an application often receives a message, executes business logic, and then emits another message. For example, **order-service** receives a create-order command from **orders.commands**, validates the data, persists the order, and emits an **OrderCreated** event to **orders.events**. Contract testing must describe the input that triggers processing, the output emitted, and the way the message interaction is identified so the provider can be verified and the consumer can test against a stub.

With **Spring Cloud Contract (SCC)**, the messaging DSL model typically expresses three key components:

- **input** describes the input condition or how the message-publishing logic is triggered.
- **outputMessage** describes the message the provider must emit, including destination, headers, and body.
- **label** assigns an identifier name to the message contract to identify that interaction in the testing workflow.

These three components are related but do not replace one another. Input is not the output channel; `sentTo` is the message destination, not the label; and the label is not a Kafka key, topic, or message header unless the application explicitly maps it to those concepts.

This lesson belongs to the **Spring Messaging** chapter in the Java/Spring contract testing hands-on path using **Pact, Pact Broker, and Spring Cloud Contract**. It focuses on SCC messaging contracts, how provider tests are triggered, how output messages are verified, how consumers use message stubs, and how to design stable labels so CI can rerun and trace contracts.

## 1. Why Do Message Contracts Need Input, Output, and Label?

HTTP contracts typically have one request and a corresponding response within a single exchange. Messaging can be asynchronous: an application receives a command, processes it, and later emits an event; a message can be retried; a consumer can receive the same event multiple times; and producer and consumer do not need to run simultaneously.

Business example:

~~~text
checkout-service
    |
    | command: CreateOrder
    v
orders.commands
    |
    v
order-service
    |
    | event: OrderCreated
    v
orders.events
    |
    v
inventory-service / notification-service
~~~

A contract for this flow must answer three questions:

1. **Input:** what makes the producer execute? A method invoked in the test or a message sent to an input channel?
2. **Output:** which message must the producer emit, to which destination, and with what headers and body?
3. **Label:** what name do tests or tools use to identify the specific message interaction?

In Spring Cloud Contract, these parts help generate provider-side tests and message stubs that consumers can use. A contract is not just a sample JSON; it is a verifiable specification of an interaction.

### 1.1. Input → Output Diagram

~~~mermaid
flowchart LR
  A["Input condition<br/>triggeredBy(...) or messageFrom(...)"] --> B["Provider application logic"]
  B --> C["Output message"]
  C --> D["Destination<br/>sentTo(...)"]
  E["label"] -. "identifies contract/message" .-> C
  F["Headers + body"] --> C
~~~

The diagram depicts the logical flow. The actual transport may be a Spring Integration channel, a Spring Cloud Stream binding, Kafka, RabbitMQ, or another adapter. The contract must identify the exact boundary under test.

## 2. Three Concepts Not to Confuse

| Component | Question it answers | Example |
|---|---|---|
| Input | What triggers the provider logic? | Calling `publishOrderCreated()` or sending a command to `orders.commands` |
| Output message | Which message must the provider emit? | Event JSON to `orders.events` |
| Label | Which identifier identifies the message contract? | `order-created-event` |
| `sentTo` | To which destination is the message sent? | `orders.events` |
| Message headers | Which metadata accompanies the message? | `contentType`, `eventType`, correlation ID |
| Message body | Which business payload is sent? | `orderId`, `status`, `items` |

Groovy DSL example:

~~~groovy
Contract.make {
    label 'order-created-event'

    input {
        triggeredBy('publishOrderCreated()')
    }

    outputMessage {
        sentTo('orders.events')
        headers {
            header('eventType', 'OrderCreated')
            header('contentType', 'application/json')
        }
        body([
            orderId: 'ORD-42',
            status: 'CREATED'
        ])
    }
}
~~~

This example illustrates a common structure. The exact API and how the converter maps headers/destinations may depend on the Spring Cloud Contract release and messaging integration used by the project.

The test invokes the method declared in `triggeredBy`; the verifier then observes the emitted message. That message must be sent to `orders.events` with the expected metadata and body. `order-created-event` is the label identifying the contract, not a topic name.

## 3. Input Model: Triggering the Producer by Method

A common approach in provider messaging tests is to declare a method to call to trigger the message-publishing logic:

~~~groovy
input {
    triggeredBy('publishOrderCreated()')
}
~~~

In the provider base test class, the corresponding method is provided:

~~~java
public abstract class OrderMessagingBase {

    @Autowired
    private OrderEventPublisher publisher;

    protected void publishOrderCreated() {
        publisher.publish(
            new OrderCreatedEvent(
                "ORD-42",
                "CREATED"
            )
        );
    }
}
~~~

The method name in the contract must match the method that the generated test can invoke according to SCC conventions. The method can be provided in the base class or a suitable test class depending on plugin configuration. Do not treat `triggeredBy` as an arbitrary method name invoked without verification; the generated test and plugin version determine how the method is referenced.

### 3.1. When to Use triggeredBy?

Use `triggeredBy` when:

- Provider logic is triggered by a service method or test hook.
- You want to test the message producer without spinning up a real broker.
- Business inputs can be prepared directly in the test.
- You need exact control over the conditions that emit the message.
- The contract focuses on the output message produced by the provider.

This approach is useful for producer contract tests. It can exercise the real service, publisher adapter, and message channel inside the test application, depending on the base class and test infrastructure.

### 3.2. Do Not Let the Trigger Method Merely Send a Fake Message

If the base class has a `publishOrderCreated` method that only calls a mock publisher configured to return a sample message, the test may fail to exercise the real producer logic. The trigger should invoke a meaningful execution path across the boundary being protected.

External dependencies outside scope may be mocked, but keep the real message-publishing component and serialization intact if the contract intends to verify them.

## 4. Input Model: Receiving a Message from a Destination

Another form of input is sending a message into the provider to trigger processing:

~~~groovy
input {
    messageFrom('orders.commands')
    messageBody([
        orderId: 'ORD-42',
        action: 'CANCEL'
    ])
}
~~~

This describes an input message from the destination/channel named `orders.commands`. The provider receives the message, executes processing, and may emit another output message.

~~~mermaid
sequenceDiagram
  participant T as Generated provider test
  participant I as Input destination
  participant P as Provider
  participant O as Output destination

  T->>I: Send command body
  I->>P: Deliver input message
  P->>P: Execute business logic
  P->>O: Publish output event
  T->>O: Observe output message
  T->>T: Assert headers and body
~~~

The specific send/receive mechanism is provided by the SCC messaging integration and base test configuration. If a contract uses `messageFrom`, ensure the destination in the test matches the input binding/channel that the provider actually listens on.

### 4.1. triggeredBy and messageFrom Are Two Different Trigger Mechanisms

| Criterion | `triggeredBy` | `messageFrom` |
|---|---|---|
| Trigger | Invoke a method in the test | Send a message to an input destination |
| Boundary tested | Method/service trigger through output publisher | Input messaging adapter through provider processing |
| Requires input message fixture | Not necessarily | Yes |
| Can verify input binding | Not directly | Yes, if test wiring passes through the binding |
| Commonly used when | Testing producer output via a test hook | Testing incoming message handling and resulting output |

Do not declare both just to "test thoroughly." A contract should describe one intentional trigger. If a business flow has multiple distinct ways to be triggered, split them into appropriate interactions or contracts, each with a clear label and expected output.

### 4.2. Input Body and Input Headers

For an incoming message, the body usually describes the command/event payload received by the provider. If processing depends on metadata such as content type, event type, correlation ID, or tenant, the contract should describe headers/metadata using the syntax supported by the release's messaging DSL.

An illustrative form:

~~~groovy
input {
    messageFrom('orders.commands')
    messageBody([
        orderId: 'ORD-42',
        action: 'CANCEL'
    ])
    messageHeaders {
        header('eventType', 'CancelOrder')
        header('contentType', 'application/json')
    }
}
~~~

The block names and header API for `input` must be checked against the SCC/messaging adapter version in use. Do not invent arbitrary properties and assume the converter will use them. Inspect the generated test and message verifier to confirm which headers are actually sent.

## 5. The outputMessage Model: The Message the Provider Must Emit

`outputMessage` describes the message observed after the trigger:

~~~groovy
outputMessage {
    sentTo('orders.events')
    headers {
        header('eventType', 'OrderCreated')
        header('contentType', 'application/json')
    }
    body([
        orderId: 'ORD-42',
        status: 'CREATED'
    ])
}
~~~

Main parts:

- `sentTo(...)` specifies the logical destination to which the message is sent.
- `headers { ... }` describes the metadata to verify.
- `body(...)` describes the message payload.
- Matching rules specify which fields require exact match and which match by type/format.

**Destination is a critical part of the contract** if consumers are configured to listen on a specific channel/topic. If the producer emits the right payload to the wrong destination, the consumer will not receive the event. However, the logical channel name in the contract must map accurately to the system's binding/topic/queue.

### 5.1. Output Body Can Be Object, JSON, XML, or Bytes

Example map body:

~~~groovy
body([
    orderId: 'ORD-42',
    status: 'CREATED',
    totalCents: 125000
])
~~~

Example text body:

~~~groovy
body('Order ORD-42 created')
~~~

For binary payloads or sample files, use the DSL mechanism supported by the release. Do not assume a string body is always serialized to the same byte sequence or content type. Message converters, serializers, and the `content-type` header determine how the consumer interprets the payload.

### 5.2. Output Headers Are Metadata, Not Body Fields

For example, a message with header `eventType=OrderCreated` and a body with an `eventType` field:

~~~text
Headers:
  eventType = OrderCreated

Body:
  {
    "orderId": "ORD-42",
    "status": "CREATED"
  }
~~~

These two locations are distinct. If the consumer reads the event type from the header to select a handler, the contract must verify the header. If the consumer reads the `eventType` field from JSON, it must verify the body. Do not move a field between header and body without considering how the consumer routes and deserializes messages.

## 6. Label Is the Identifier of the Message Contract

A messaging contract typically has a label:

~~~groovy
label 'order-created-event'
~~~

The label names the message interaction in the contract testing workflow. It helps readers recognize which message is being described and can be used by testing/stub tools to locate or trigger the corresponding message.

A label should be:

- Stable across runs of the same contract.
- Descriptive of the event/interaction, independent of random data.
- Unique within the scope where the suite/artifact needs to distinguish it.
- Meaningful to contract maintainers.
- Free of secrets, PII, or production values.

Good names:

~~~text
order-created-event
order-cancelled-event
payment-authorized-event
payment-declined-event
inventory-reservation-rejected
customer-address-updated
~~~

Poor names:

~~~text
test1
message-20261212-101500
random-uuid-7f8a...
topic-orders
ORD-42
~~~

`topic-orders` can cause readers to confuse the label with a destination; `ORD-42` ties the label to a specific fixture and makes it hard to reuse. The label should describe the interaction kind, while the order ID belongs in the body or provider state.

### 6.1. Label Is Not Destination

| Concept | Example | Meaning |
|---|---|---|
| Label | `order-created-event` | Message contract identifier |
| Destination | `orders.events` | Where the message is sent |
| Kafka key | `ORD-42` | Partitioning/ordering key per Kafka design |
| Event type header | `OrderCreated` | Message classification metadata |
| Correlation ID | `ct-run-1842` | Links steps within a flow |
| Message ID | `evt-7f31` | Identifies a single message instance |

An application may choose the same string for both label and event type by internal convention, yet the two concepts retain distinct roles. Do not rely on accidental equality to infer semantics.

### 6.2. Label and StubTrigger

On the consumer side, Spring Cloud Contract Stub Runner can allow triggering a message stub by label through the corresponding trigger API, commonly used as `StubTrigger`/`StubFinder` depending on the version. Idea:

~~~java
@Autowired
StubTrigger stubTrigger;

@Test
void handlesOrderCreatedEvent() {
    stubTrigger.trigger("order-created-event");

    // Assert the consumer handled the event and updated the expected state.
}
~~~

This example illustrates how labels are used in a messaging stub workflow. The API name, bean injection, and return value behavior depend on the Stub Runner version. The message destination is still defined by the stub's mapping/binding; triggering a label does not mean sending a message to a Kafka topic of the same name.

## 7. Combining input, outputMessage, and label in One Contract

Complete example: the provider receives a cancel-order command and emits a cancellation confirmation event.

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Cancel an order and publish a cancellation event'
    label 'order-cancelled-event'

    input {
        messageFrom('orders.commands')
        messageBody([
            orderId: 'ORD-42',
            action: 'CANCEL'
        ])
    }

    outputMessage {
        sentTo('orders.events')
        headers {
            header('eventType', 'OrderCancelled')
            header('contentType', 'application/json')
        }
        body([
            orderId: 'ORD-42',
            status: 'CANCELLED',
            reasonCode: 'CUSTOMER_REQUEST'
        ])
    }
}
~~~

Reading the contract in order:

1. The label identifies the `order-cancelled-event` message contract.
2. The provider receives an input message from `orders.commands`.
3. The input body requests cancelling order `ORD-42`.
4. The provider executes business logic.
5. The provider emits output to `orders.events`.
6. Output headers classify the event and content type.
7. Output body confirms status `CANCELLED` and reason code.

This is an example producer contract. The generated provider test must deliver the input to the proper test destination and then observe the output. For the test to be meaningful, provider state/fixture must ensure order `ORD-42` is cancellable; if the order is already shipped or does not exist, the test may fail due to setup data rather than the message contract.

### 7.1. Example Using triggeredBy Instead of messageFrom

If the test does not need to send a command through an input channel and wants to trigger a service method:

~~~groovy
Contract.make {
    description 'Publish an order-created event'
    label 'order-created-event'

    input {
        triggeredBy('publishOrderCreated()')
    }

    outputMessage {
        sentTo('orders.events')
        headers {
            header('eventType', 'OrderCreated')
        }
        body([
            orderId: 'ORD-42',
            status: 'CREATED'
        ])
    }
}
~~~

Do not combine both `triggeredBy` and `messageFrom` in a single `input` block unless your DSL version defines clear semantics for that case. If you need to test command ingress and a method trigger independently, create a separate contract for each boundary.

## 8. Must Labels Be Unique?

In practice, labels must be unique enough for tools and readers to select the right message. If multiple contracts share the same label, triggering a stub can become ambiguous, or one mapping may override or be chosen over another depending on the artifact/runtime.

A good convention can combine domain + event + scenario:

~~~text
orders.order-created
orders.order-cancelled
payments.payment-authorized
payments.payment-declined
inventory.reservation-rejected
~~~

If the same event has multiple significant variants:

~~~text
orders.order-created.with-discount
orders.order-created.without-discount
orders.order-created.with-backorder
~~~

Only create a separate label when the variant represents a distinct interaction to verify, not a new label per random ID. A label is a contract name, not an instance identifier.

### 8.1. Renaming a Label Can Impact Consumer Tests

If a consumer test calls `stubTrigger.trigger("order-created-event")` and the provider changes the label to `orders.created`, the consumer test may no longer find the stub even though the destination and body are unchanged. Therefore, the label can become part of the test-facing contract interface in the repository.

When renaming a label:

- Search where consumer tests/`StubTrigger` reference the label.
- Update test code and artifacts in sync.
- Maintain compatibility during a transition period if multiple consumers depend on it.
- Version the new stubs artifact.
- Do not rename a label solely to match a topic name if there is no benefit.

## 9. Headers and Metadata in Input/Output Messages

Message headers often carry routing or processing information:

| Header/metadata | Common role | Should it be exact-matched? |
|---|---|---|
| Content type | Identifies payload encoding/format | Exact if the consumer requires a specific decoder |
| Event type | Selects the event handler | Exact when the consumer dispatches by type |
| Correlation ID | Tracks a request/event chain | Type/format if the value is dynamic |
| Message ID | Identifies a message instance | Usually not exact if dynamically generated |
| Tenant ID | Identifies tenant context | Verify exact tenant if it is part of the boundary |
| Schema version | Selects parser/compatibility | Exact if the consumer depends on version |
| Kafka key | Partition/order semantics | Verify when the consumer depends on the key |
| Timestamp | Time the message was emitted | Format/type or range per semantics |

A contract should only verify metadata that the consumer/provider actually depends on. If the consumer uses event type to dispatch, a missing or wrong event type is a critical bug. If the correlation ID always changes, exact-matching a sample ID makes tests non-reproducible.

### 9.1. Headers and Transport Mapping

Header names in the Spring message abstraction may be mapped to native Kafka/RabbitMQ headers or transport metadata. A logical header in a contract does not necessarily have the exact same wire representation on every broker.

For example, Kafka has record key, topic, partition, and headers; RabbitMQ has exchange, routing key, and properties. If the contract boundary is a Spring Message channel, it tests the application-level abstraction. If the goal is native broker routing, separate transport integration tests are needed.

## 10. Body Matching: Types, Values, and Structure

An output message might use a body:

~~~json
{
  "eventId": "evt-7f31",
  "orderId": "ORD-42",
  "status": "CREATED",
  "totalCents": 125000,
  "createdAt": "2026-12-12T10:00:00Z"
}
~~~

Choose matching rules based on need:

- `eventId`: string/type or format matcher if dynamically generated.
- `orderId`: string/type if the ID varies; exact if provider state is fixed and semantics require it.
- `status`: exact enum if the consumer branches on it.
- `totalCents`: JSON number/integer, not a string.
- `createdAt`: ISO date-time format; do not lock to a specific timestamp if dynamic.

In the Groovy DSL, body matchers can be described using JSONPath/type/regex depending on the SCC release. Conceptual example:

~~~groovy
outputMessage {
    sentTo('orders.events')
    body([
        eventId: 'evt-7f31',
        orderId: 'ORD-42',
        status: 'CREATED',
        totalCents: 125000
    ])
    bodyMatchers {
        jsonPath('$.eventId', byRegex('[a-z0-9-]+'))
        jsonPath('$.totalCents', byType())
    }
}
~~~

Valid syntax and matchers depend on the version. Verify that the generated test/stub applies the right matchers in the right direction. Do not loosen matchers for every field; if `status` is a business value, keep an exact expectation.

### 10.1. Missing, Null, and Empty Are Not the Same

These bodies:

~~~json
{"reasonCode": null}
~~~

~~~json
{}
~~~

~~~json
{"reasonCode": ""}
~~~

are different. If the consumer distinguishes between no reason yet, no reason provided, and an empty reason, the contract must state this clearly. Similarly, `items` being `[]` differs from `items` being `null` and from a missing `items` field.

## 11. Consumer Message Tests with Stub Runner

Provider contracts can produce a stub artifact so consumers can test their handlers. Consumers generally do not need to start the real provider. Stub Runner loads stubs and provides message triggers by label.

An illustrative test:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderCreatedConsumerTest {

    @Autowired
    private StubTrigger stubTrigger;

    @Autowired
    private OrderProjectionRepository repository;

    @Test
    void projectsCreatedOrder() {
        stubTrigger.trigger("order-created-event");

        // Await/assert that the consumer received the message and updated the projection.
    }
}
~~~

This is an illustrative skeleton; annotations/imports and the trigger API must match the Stub Runner version. Consumers process asynchronously, so assertions typically need to await conditions with Awaitility, Reactor Test, or an appropriate test synchronization mechanism; do not use a fixed sleep for synchronization.

Consumer tests should verify:

- The message is triggered from the right label.
- The handler receives the right body and metadata.
- The JSON converter/serializer works.
- The consumer updates state or emits expected side effects.
- Duplicate/retry behavior if that is the consumer's responsibility.
- No dependency on a production broker.

### 11.1. Stub Runner Does Not Test the Producer Implementation

Stub Runner emits a message generated from the contract. If the consumer test passes, it shows the consumer handles the stub message; it does not prove the real provider emits the right message. Generated provider tests must run separately to verify the producer.

## 12. Provider Base Class and Message Verifier

SCC provider messaging tests need a mechanism to send input or trigger logic, and then capture output. The base class and message verifier connect the generated test to the test messaging infrastructure.

Depending on the integration, you can use:

- Spring Integration channels.
- Spring Cloud Stream test binder.
- The message channel/test binder of the corresponding framework.
- A custom adapter implemented by the organization.
- A trigger method in the base test class.

Do not mix APIs from different Spring Cloud Stream generations. Older patterns used `@EnableBinding`/`@StreamListener`; modern lines use the functional bean model and different binding configurations. Choose a test harness compatible with the application's Spring Cloud Stream version.

### 12.1. Trigger Method in the Base Class

An example:

~~~java
@SpringBootTest
public abstract class OrderMessagingBase {

    @Autowired
    private OrderCommandService commandService;

    protected void publishOrderCreated() {
        commandService.publishCreatedEvent("ORD-42");
    }
}
~~~

The contract `triggeredBy('publishOrderCreated()')` must invoke this exact hook per the generated test convention. The method must prepare conditions and call the production code path the test aims to protect.

### 12.2. Input Destination in Tests

For contracts using `messageFrom('orders.commands')`, the test infrastructure must bind the input destination and route the message to the right handler. If the application binding is named `orderCommands-in-0` while the contract uses `orders.commands`, an intentional mapping is needed in test config. Do not change the label to fix a binding issue; label and destination have different roles.

## 13. Asynchronous Timing and Message Observation

A message does not necessarily appear immediately after the trigger. A producer may use an executor, scheduler, transactional outbox, or async broker publish. The provider test must wait for output with a reasonable timeout.

Points to control:

- The test starts observing output before or right at the trigger.
- The timeout is long enough for the test environment without masking missing-message bugs.
- A correlation ID or message key helps identify the right output.
- No stale messages remain from previous interactions.
- Test queues/channels are reset or isolated in separate namespaces.
- If using transactions, message publish timing / after-commit behavior is handled properly.

Do not use `Thread.sleep(5000)` as a default solution. Conditional waiting with a bounded deadline and clear diagnostics is much more stable.

### 13.1. Duplicate Delivery

A broker may deliver a message multiple times. An output contract typically verifies the message emitted for a specific interaction; it does not by itself prove consumer idempotency. If duplicate handling is a requirement, create dedicated contracts/test cases covering the message ID, deduplication key, and repeated-processing outcome.

## 14. Provider State and Input Data

If the input is a `CANCEL` command for order `ORD-42`, the provider needs an order in a cancellable state. State can be prepared via fixtures or setup methods following test conventions.

Example:

~~~java
void prepareCancellableOrder() {
    repository.save(
        OrderEntity.cancellable("ORD-42")
    );
}
~~~

A good provider messaging test:

- Uses synthetic IDs.
- Prepares state independently for each interaction.
- Does not read staging/production databases.
- Is repeatable and safe for parallel execution.
- Commits fixtures before the message consumer thread reads them.
- Cleans up the proper namespace.
- Logs state/seed clearly when investigating failures.

Do not let a contract test depend on an earlier command having run. Each interaction must establish sufficient preconditions or use an immutable seed in an isolated test database.

## 15. Message Content Type and Serialization

A message body in code may be a Java object, but the contract usually describes **the serialized content crossing the messaging boundary**. Determine what the consumer receives:

- JSON bytes/string?
- Avro/Protobuf payload?
- CloudEvents envelope?
- A Spring Message with an object payload and headers?
- `text/plain`?
- A binary document?

Content type/schema metadata affects the converter. For example, JSON:

~~~text
contentType = application/json
payload = UTF-8 bytes representing JSON object
~~~

If the producer sends a Java object through a channel and a converter serializes it to JSON, the contract test must pass through the actual serializer/converter if the goal is to protect the wire format. If the test only observes the object before serialization, it does not prove the bytes/headers on the broker are right.

### 15.1. Schema Version

If an event carries `schemaVersion=2`, the consumer may select a parser or compatibility path. The contract should verify the version when the consumer depends on it. Do not exact-match the schema version if it is merely metadata that does not affect the consumer and may increment compatibly; decide based on semantics.

## 16. Labels and Event Versioning

Labels should generally remain stable by interaction type. Event schema versions should be described in the body or a separate header if the application needs them. Example:

~~~groovy
label 'order-created-event'

outputMessage {
    sentTo('orders.events')
    headers {
        header('eventType', 'OrderCreated')
        header('schemaVersion', '2')
    }
    body([
        orderId: 'ORD-42',
        status: 'CREATED'
    ])
}
~~~

Here:

- The label `order-created-event` identifies the interaction in the test workflow.
- The `eventType` header classifies the event.
- The `schemaVersion` header indicates the schema version.
- `sentTo` specifies the destination.

Do not rename the label to `order-created-v2` simply because the schema version increments if the label still represents the same interaction and the workflow tooling can keep it stable. Conversely, if two event contracts are genuinely different interactions, separate labels help trigger the right stub. Agree on a convention with consumer test owners.

## 17. One Output or Multiple Outputs?

One input can produce one or multiple events. However, a message contract usually needs a clear way to identify which output is being verified. If a business operation emits `OrderCreated` and `InventoryReservationRequested`, consider separate contracts or a structure supported by your SCC version to describe each output.

~~~mermaid
flowchart TD
  I["CreateOrder input"] --> P["order-service"]
  P --> O1["OrderCreated"]
  P --> O2["InventoryReservationRequested"]
  O1 --> C1["checkout projection"]
  O2 --> C2["inventory-service"]
~~~

Do not assume a single `outputMessage` block automatically verifies all side effects of a service. Specify each destination, message body, and label; generated tests must observe the right message. If event emission ordering is a business requirement, verify ordering with an appropriate test; having two separate output contracts does not guarantee ordering on its own.

## 18. Comparing Spring Cloud Contract and Pact Messaging

Pact also supports asynchronous message contracts, but its model and tooling differ from the SCC DSL.

| Aspect | Spring Cloud Contract messaging | Pact messaging |
|---|---|---|
| Contract source | Groovy/YAML DSL | Consumer tests generate the message pact |
| Input/trigger | `triggeredBy` or `messageFrom` in SCC DSL | Consumer/provider message interaction and provider states per Pact implementation |
| Output | `outputMessage` with destination, headers, body | Message contents and metadata |
| Label | SCC message contract identifier/trigger label | Does not use the same SCC label concept |
| Provider verification | Generated tests + messaging verifier | Pact message provider verification |
| Consumer stub | Stub Runner and message trigger | Pact message consumer test/mock message |
| Artifact store | Maven stubs artifact/repository per workflow | Pact Broker |
| Version compatibility | CI governance for artifacts | Broker verification matrix and `can-i-deploy` per Pact workflow |

Do not take SCC's `input`/`outputMessage`/`label` syntax and use it in a Pact DSL. Nor should you assume Pact Broker understands SCC labels or WireMock mappings. If an organization uses both, manage sources, artifacts, versions, and verification results separately.

### 18.1. When to Choose Each Tool

- Choose SCC when the Spring ecosystem already manages contract DSLs, generated tests, and stubs JARs via Maven/Gradle.
- Choose Pact when consumer-driven interactions and the Broker matrix/branch/deployment workflow are central.
- Both can be used if there is an architectural reason, but avoid creating two conflicting contract sources for the same message boundary.

## 19. Troubleshooting Input/Output/Label

| Symptom | Possible cause | How to check |
|---|---|---|
| Generated test does not call trigger method | Wrong `triggeredBy` name or base class lacks the method | Generated source, package, method visibility |
| Input message does not reach handler | Wrong `messageFrom` destination or test binding unwired | Binding name, test binder, message verifier |
| Output not received | Wrong `sentTo` or listener observing wrong channel | Destination mapping and verifier config |
| Label trigger cannot find stub | Label in test differs from contract label | Stub artifact/version and label string |
| Output body right but headers wrong | Header mapping/converter drops metadata | Raw message headers and native broker mapping |
| JSON object turns into string | Incorrect content type/converter | Serializer, `contentType`, and payload bytes |
| Provider test passes but consumer does not receive | Stub/consumer binding uses different destination | Consumer binding and stub message setup |
| Consumer stub test passes but provider test fails | Stub describes expectation, implementation does not satisfy it yet | Provider generated test report |
| Flaky test | Async timeout, stale messages, shared channel | Unique correlation ID, namespace, cleanup |
| Message appears twice | Retry/redelivery or listener side effect | Delivery count, idempotency key |
| Input and output confused | Contract DSL block/destination placed incorrectly | Read contract as trigger → output |
| Label used as topic | Identifier confused with transport destination | Separate `label` and `sentTo` |
| CI does not generate messaging tests | Wrong plugin/config/test dependency | Contract discovery, generated source, test count |
| Some headers lost when running broker | Native header mapper or content type conversion | Integration-specific header mapping |

### 19.1. Diagnostic Procedure

1. Identify the contract label and the exact artifact/version.
2. Read `input`: is it a method trigger or a message destination?
3. Confirm the trigger actually executes or the input message is sent.
4. Confirm provider state/fixture sets up the right preconditions.
5. Read `outputMessage.sentTo`: which destination must receive the message?
6. Observe output with the verifier on the right channel.
7. Compare headers/metadata separately from the body.
8. Check JSON token types, content type, and serializer.
9. Check timeouts, duplicate delivery, and stale messages.
10. Rerun the exact test/version; do not loosen the contract just to mask a binding error.

## 20. Designing Labels, Inputs, and Outputs for Stable CI

A good contract has these characteristics:

- Label describes the event/interaction, and is stable and unique within the required scope.
- Input trigger reflects the exact boundary to test.
- Output destination maps to a real binding/channel.
- Headers are verified when the consumer depends on them.
- Body contains synthetic data and proper wire types.
- Dynamic IDs/timestamps use appropriate matchers.
- Provider state prepares its own fixtures.
- Async output has a timeout and correlation ID.
- No production broker is used in contract tests.
- Artifacts/versions are traceable back to commits.
- Consumer and provider tests run independently, without ordering assumptions.
- Reports record label, destination, provider version, and mismatches.

### 20.1. Suggested Naming Convention

~~~text
label:
  <domain>-<event>-<scenario>

destination:
  <domain>.<message-kind>

eventType header:
  <PascalCaseEventName>

schemaVersion header:
  <integer or version string>

correlationId:
  <unique test-run identifier>
~~~

Example:

~~~text
label: orders-order-created
destination: orders.events
eventType: OrderCreated
schemaVersion: 2
correlationId: ct-run-1842
~~~

This convention is only a suggestion; the organization must align on naming and avoid overloading a single field with multiple semantics.

## 21. Practice Exercises

### Exercise A — Command Input and Event Output

An `order-service` receives a cancel-order command and emits a confirmation event.

Requirements:

1. Set the label to `order-cancelled-event`.
2. Describe input from `orders.commands`.
3. Input body contains `orderId` and `action`.
4. Output is sent to `orders.events`.
5. Output headers contain event type and content type.
6. Output body contains order ID, status, and reason code.
7. Write a provider fixture for a cancellable order.
8. Identify how the generated test will send the input and observe the output.

Explain why a label is not a destination and why checking only the body is insufficient if the consumer routes by header.

### Exercise B — Method Trigger

A service has a `publishOrderCreated()` method that emits an event after order creation.

Requirements:

1. Use `triggeredBy` in `input`.
2. Set a stable label.
3. Declare output destination and body.
4. Place the method in the provider base class per SCC conventions.
5. Ensure the method invokes the test application's real publisher.
6. Verify the output via the messaging verifier.
7. Distinguish this test from a test receiving a command through an input channel.

### Exercise C — Consumer Stub Runner

A consumer `inventory-service` processes `OrderCreated`.

Requirements:

1. Resolve the stubs artifact at the exact version.
2. Trigger the message by label.
3. Verify the consumer handler updates the reservation/projection.
4. Use a synthetic order ID.
5. Await the async result conditionally, without a fixed sleep.
6. Verify `eventType`/`contentType` and body.
7. Run the test without connecting to production Kafka.

### Exercise D — Diagnosing Missing Messages

The provider test reports an output timeout. Check in order:

- Was the trigger method invoked?
- Did the input message reach the right destination?
- Did provider state allow the event-publishing logic to run?
- Did the publisher send to a destination matching `sentTo`?
- Is the test verifier observing the right channel?
- Did the async executor finish before the timeout?
- Was the message consumed by another listener or cleaned up prematurely?
- Did headers/content type cause the message converter to reject the payload?

Do not increase the timeout before knowing at which step the message was lost.

## 22. Messaging Contract Review Checklist

### Input
- [ ] Clearly choose `triggeredBy` or `messageFrom`.
- [ ] Trigger method exists and is called properly by the generated test.
- [ ] Input destination matches the provider's binding/channel.
- [ ] Input body has valid JSON types and schema.
- [ ] Input headers/metadata are declared when business logic needs them.
- [ ] Fixtures/provider state are isolated and synthetic.

### Output
- [ ] `outputMessage` accurately describes the message the producer emits.
- [ ] `sentTo` is the right logical destination, not confused with `label`.
- [ ] Headers and body are verified separately.
- [ ] Content type/serialization matches the wire format.
- [ ] Body matchers protect the types, enums, and fields the consumer uses.
- [ ] Async output has clear timeout and correlation strategies.

### Label and Lifecycle
- [ ] Label is stable, meaningful, and not tied to random IDs.
- [ ] Label contains no secrets/PII.
- [ ] Consumer Stub Runner triggers the right label and artifact version.
- [ ] Label renames include a plan to update consumer tests.
- [ ] Provider generated tests actually execute.
- [ ] Consumer tests are not mistaken for provider verification.
- [ ] CI stores reports, contract revisions, artifact versions, and mismatches.
- [ ] No production brokers/topics or production data are used.
- [ ] Pact workflow and SCC workflow are properly separated if both coexist.

## 23. Version-Specific References

- [Spring Cloud Contract — Messaging](https://docs.spring.io/spring-cloud-contract/reference/project-features-messaging.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Spring Cloud Stream — Testing](https://docs.spring.io/spring-cloud-stream/reference/spring-cloud-stream/spring_integration_test_binder.html)
- [Spring Integration — Message channels](https://docs.spring.io/spring-integration/reference/channel.html)
- [Pact — Message testing](https://docs.pact.io/getting_started/how_pact_works)
- [Pact JVM — Message provider](https://docs.pact.io/implementation_guides/jvm/provider)

DSL method names, message verifier APIs, Stub Runner trigger APIs, and binding configurations depend on **Spring Cloud Contract, Spring Cloud Stream, Spring Integration, Stub Runner, and Pact versions**. Consult the documentation for your exact release and your project's generated test sources before applying examples.

---

**Conclusion:** In the Spring Cloud Contract messaging DSL, `input` describes how the provider is triggered, `outputMessage` describes the message the provider must emit, and `label` identifies the interaction for tests and stubs to reference. `sentTo` specifies the destination; `headers` and `body` specify metadata and payload. By keeping these roles distinct, creating isolated fixtures, verifying serialization and asynchronous delivery, and running both provider verification and consumer Stub Runner tests against immutable versions, Java/Spring teams can protect event contracts clearly and traceably in CI/CD.

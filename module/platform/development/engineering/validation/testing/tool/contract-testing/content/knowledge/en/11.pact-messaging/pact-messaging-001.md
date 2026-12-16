# Producer and Consumer Roles in Event Contracts

When discussing contract testing, many people are accustomed to a simple HTTP model: **the consumer sends a request, and the provider returns a response**. However, in systems using Kafka, RabbitMQ, or another message broker, interactions often flow in the opposite direction of HTTP intuition: **the producer proactively emits events, and the consumer receives and processes them later**. So in Pact, who is the *provider*, who is the *consumer*, who defines the contract, and who must prove they satisfy it?

The core answer is: **with consumer-driven message/event contracts, the service that *receives and uses the message* is the Pact consumer; the service that *creates the message* is the Pact provider, and is usually also the message producer**. The message broker transports the data, but does not automatically become the provider of the message content contract.

This lesson uses Java/Spring, Pact JVM, Pact Broker, and Spring Cloud Contract to clarify role assignment across **each communication boundary**, methods for creating and verifying event contracts, two-sided responsibilities, version management, and what additional testing is needed beyond the payload.

## 1. From HTTP to Events: Keep or Swap Roles?

### 1.1. With Synchronous HTTP

For example, `order-service` needs to call `catalog-service` to read a product's price:

```mermaid
sequenceDiagram
    participant O as order-service
    participant C as catalog-service
    O->>C: GET /api/products/KB-42
    C-->>O: 200 + priceMinor, currency
    Note over O,C: order = Pact consumer; catalog = Pact provider
```

- **HTTP consumer / Pact consumer:** `order-service`, because it calls the API and depends on the response.
- **HTTP provider / Pact provider:** `catalog-service`, because it implements the API and supplies the response.
- Consumer tests describe the requests it sends and the responses it needs.
- Provider verification checks that the real catalog endpoint can satisfy that contract.

### 1.2. With Asynchronous Events

After receiving an order, `order-service` emits `OrderPlaced`. `inventory-service` reads the event to reserve stock:

```mermaid
sequenceDiagram
    participant O as order-service
    participant K as Kafka
    participant I as inventory-service
    O->>K: Publish OrderPlaced
    K-->>O: Broker acknowledgment
    K->>I: Deliver OrderPlaced
    I->>I: Decode + reserve inventory
    Note over O,I: order = message producer/Pact provider
    Note over O,I: inventory = message consumer/Pact consumer
```

- **Message producer:** `order-service`, where `OrderPlaced` is created and emitted.
- **Message consumer:** `inventory-service`, where `OrderPlaced` is read and its fields are relied upon.
- **Pact provider:** `order-service`, because it must prove it is capable of generating messages that satisfy the published expectations.
- **Pact consumer:** `inventory-service`, because it defines the information it genuinely needs to process the event.
- **Kafka/broker:** the infrastructure that accepts, stores, and delivers messages; usually not the Pact provider for the *payload contract* between two services.

**There is no rule that "service A is always the consumer, and service B is always the provider" across the entire system.** Roles are decided **per interaction**.

## 2. A Service Can Be a Consumer in One Place and a Producer in Another

In our running example:

```mermaid
flowchart LR
    C["catalog-service"]
    O["order-service"]
    B1[("Kafka: orders.events")]
    I["inventory-service"]
    B2[("Kafka: inventory.events")]
    N["notification-service"]

    O -->|"GET /api/products/{sku}"| C
    O -->|"publish OrderPlaced"| B1
    B1 -->|"consume OrderPlaced"| I
    I -->|"publish InventoryReserved"| B2
    B2 -->|"consume InventoryReserved"| N
```

Role table per boundary:

| Boundary | Data user | Data supplier | Pact consumer | Pact provider |
|---|---|---|---|---|
| HTTP fetch product | `order-service` | `catalog-service` | order | catalog |
| Event `OrderPlaced` | `inventory-service` | `order-service` | inventory | order |
| Event `InventoryReserved` | `notification-service` | `inventory-service` | notification | inventory |

`inventory-service` is both the consumer of `OrderPlaced` and the producer/provider of `InventoryReserved`. These two roles do not conflict because they belong to **two different contracts**.

If `order-service` also listens to `InventoryReserved` to update the order status, it becomes a **Pact consumer of InventoryReserved**. Do not infer roles from service names, source code directories, or who is "more important" in the business workflow.

### A Short Rule of Thumb

> Identify **who breaks when the message shape changes**: that is the consumer that needs to state its expectations. Identify **who is capable of creating the real message**: that is the producer/provider that needs to verify.

This rule is especially helpful when Kafka/RabbitMQ "producer/consumer" and Pact "provider/consumer" appear in the same discussion.

## 3. Why Do We Need Event Contracts?

Consider an initial `OrderPlaced` payload:

```json
{
  "eventId": "ad132c62-04db-4387-87c5-12234a631839",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-12-10T09:15:00Z",
  "orderId": "ORD-201",
  "lines": [
    {
      "sku": "KB-42",
      "quantity": 2
    }
  ]
}
```

Inventory needs `eventId` to limit duplicate processing, `eventType` to select the handler, `schemaVersion` to choose the decoder, and `lines` to know the SKU/quantity to reserve. If the producer changes this to:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-201",
  "lines": [
    {
      "productCode": "KB-42",
      "quantity": "2"
    }
  ]
}
```

The JSON is still valid, and the producer can still call `KafkaTemplate.send(...)` without error, yet inventory may fail to read `sku`, `quantity` has become a string, and `eventId` has disappeared. This is an **integration-breaking change** even though unit tests in both services might stay green when using their own mock data.

Event contracts bridge the consumer's actual needs and the data the producer actually generates. They help detect discrepancies before independent versions are deployed.

### Notable Changes

- Removing or renaming a field the consumer reads.
- Changing data types: integer → string, object → array, boolean → string.
- Changing *optional*, *required*, *absent*, or *explicit null* status.
- Changing `eventType`, `schemaVersion`, or the ID/timestamp format that the consumer uses for processing routing.
- Changing the meaning of a field without changing its type, e.g., `quantity` from "number of units" to "number of boxes".
- Changing the schema/envelope or serializer so that data on the wire differs from expectations.
- Changing the publish destination (topic/exchange), routing key, or message headers so the consumer does not receive the event even when the payload is still correct.

Not every failure in this list is detected by the **same Pact message matcher**. Content contracts, metadata contracts, and transport testing must be separated.

## 4. Three Layers of a Message Agreement

An event sent through a broker has multiple parts that affect the consumer differently.

| Layer | Examples | Who depends on it? | Common verification approach |
|---|---|---|---|
| **Payload/body** | `orderId`, `lines[].sku`, `quantity` | Deserializer and business handler | Pact message content matching; schema test |
| **Message metadata/envelope** | `eventType`, `contentType`, `schemaVersion`, `correlationId` | Router, decoder, tracing | Pact metadata matching if configured; serializer test |
| **Transport/delivery** | Kafka topic, partition key, consumer group, retries, DLQ | Connection configuration and runtime processing | Integration test with broker, resilience testing |

Example of a publishing convention:

```text
Topic:        orders.events
Message key:  ORD-201
Headers:
  content-type: application/json
  event-type: OrderPlaced
Body:
  eventId, schemaVersion, occurredAt, orderId, lines[]
```

If `eventType` is placed in a header and the consumer uses that header for routing, checking only an `eventType` field inside the JSON body is not enough. You must agree on exactly where each part lives.

**Pact message contracts primarily verify the content and representable metadata of a message.** They do not automatically start Kafka, confirm the producer publishes to the right topic, guarantee the consumer group receives the event, or check delivery ordering. These aspects require additional integration testing.

## 5. Producers and Consumers Have Different Responsibilities

### 5.1. Responsibilities of the Message Consumer

The consumer owns the logic for **reading and using** the event. For example, inventory-service:

- Knows which event types it subscribes to.
- Deserializes the payload and reads the required fields.
- Defines constraints on presence, types, formats, and values that drive handler decisions.
- Tests the branches it actually handles: valid events, unsupported versions, missing fields, duplicate messages if needed.
- Publishes a contract describing **what the consumer depends on**, rather than snapshotting all of the producer's data.
- Handles unknown fields according to the agreed compatibility policy.
- Designs idempotency, retry, and error handling, since delivery can repeat or fail.

The consumer **cannot** prove that the producer emits the right message merely by constructing sample JSON in its own tests. Consumer tests prove the consumer code **can process a sample message matching the contract**; provider verification is separate evidence.

### 5.2. Responsibilities of the Message Producer

The producer owns the code that **creates and publishes** the event. For example, order-service:

- Emits the event at a business-accurate point in time.
- Maintains schema, semantics, event type, and version compatible with supported consumers.
- Uses the same serializer/message factory as the production path during contract verification.
- Provides stable provider states or triggers to produce the corresponding message in tests.
- Runs provider verification against relevant consumer Pacts.
- Publishes results with the exact provider version when using a Pact Broker.
- Tests topic configuration, headers, keys, outbox, and retries at the integration layer where appropriate.

The producer **must not** edit consumer-published Pacts just to make tests pass; any breaking contract change must be coordinated with the consumer.

### 5.3. The Broker Does Not Replace Either Side's Responsibilities

Kafka will accept data regardless of whether `quantity` is an integer or a string, unless schema validation or another component blocks it upfront. A broker acknowledgment means **the broker received the record according to its mechanics**, not that inventory successfully deserialized it or reserved stock.

Similarly, a schema registry checking format compatibility does not by itself prove the consumer correctly understands the meaning of `quantity`, `orderId`, or `eventType`. Contract testing adds a perspective centered on **specific consumer needs**.

## 6. Consumer-Driven Contracts: Who Writes the Pact, Who Verifies It?

In consumer-driven Pact:

1. **Inventory-service** describes an `OrderPlaced` message that its handler requires.
2. Consumer tests take the sample message from Pact and pass it into inventory's **real processing code**.
3. The Pact file is generated and can be published to the Pact Broker under **inventory-service**'s version.
4. **Order-service** fetches that Pact and generates the message using real producer code under a controlled provider state.
5. Pact provider verification compares the message generated by the producer against the body/metadata described by the Pact.
6. Results are published to the Broker under **order-service**'s version.
7. The pipeline evaluates which producer and consumer versions are compatible before deployment.

```mermaid
flowchart TD
    A["inventory-service: write message consumer test"]
    B["Generate Pact for OrderPlaced"]
    C[("Pact Broker")]
    D["order-service: provider verification"]
    E["Use producer serializer/message factory"]
    F["Match content and metadata"]
    G["Publish result + producer version"]
    H{"can-i-deploy?"}
    I["Deploy compatible version"]
    J["Fix breaking change or add evidence"]
    A --> B --> C --> D --> E --> F --> G --> C
    C --> H
    H -->|"Sufficient evidence"| I
    H -->|"Incompatible / missing result"| J
```

Terminology note: for this event, **the Pact provider name must be `order-service`**, even though order-service is a **consumer of the HTTP catalog-service** at another boundary. Pacticipant names are chosen per application, while consumer/provider relationships are determined per specific contract.

## 7. Writing Contracts on the Message Consumer Side with Pact JVM

Suppose `inventory-service` only reads `eventId`, `eventType`, `schemaVersion`, `orderId`, and each line item containing `sku` and `quantity`.

An illustrative interaction using the Pact JVM message DSL:

```java
@Pact(consumer = "inventory-service", provider = "order-service")
public MessagePact orderPlacedPact(MessagePactBuilder builder) {
    return builder
        .given("order ORD-201 has been placed")
        .expectsToReceive("an OrderPlaced event")
        .withContent(new PactDslJsonBody()
            .uuid("eventId")
            .stringValue("eventType", "OrderPlaced")
            .integerType("schemaVersion", 1)
            .stringValue("orderId", "ORD-201")
            .minArrayLike("lines", 1)
                .stringType("sku", "KB-42")
                .integerType("quantity", 2)
            .closeObject()
            .closeArray())
        .toPact();
}
```

This is a **DSL illustration**; imports and consumer test configuration must be added according to the Pact JVM version in use. Method names for JSON matchers/array builders, annotations, and how `MessagePact` is created may vary across Pact specification and Pact JVM versions. The main idea is describing the **message shape** the consumer needs, not calling a real broker.

There are three key points when designing matchers:

- `eventType = "OrderPlaced"` should match the exact event type the handler processes. Using an overly broad `stringType` could allow the wrong event type to be treated as valid by type.
- `schemaVersion = 1` may need an **exact value** match if the consumer only supports version 1; plain `integerType` can permit other integers. Using `integerType` in the example mainly illustrates type; tighten version constraints using the actual DSL.
- `quantity` should have constraints suited to the business domain; checking integer type alone does not prove positivity. Add an appropriate matcher or business test.
- `eventId` can use a UUID format matcher; do not lock every message to a single sample eventId.
- The length of `lines`, field presence, and optional data must reflect actual consumer needs, without copying the entire producer DTO.

A Pact with just a pretty example is not necessarily a good contract. It must state **which parts the consumer needs** and **which variations are acceptable**.

### Consumer Tests Must Invoke Real Consuming Code

A consumer test should not just do:

```java
String payload = "{\"orderId\":\"ORD-201\"}";
assertTrue(payload.contains("orderId"));
```

This test only confirms that a hand-written fixture contains the expected string; it will not catch a Java handler having the wrong DTO, wrong enum, or failing to read `quantity`.

Instead, the test structure should actually pass **the bytes/body and metadata provided by Pact** through inventory-service's processing logic:

```java
// Pseudocode for consumer test: how messages are obtained from Pact
// depends on the Pact JVM version and test harness configuration.
byte[] pactMessage = messageFromPactFixture;
Map<String, String> metadata = metadataFromPactFixture;

inventoryEventHandler.handle(pactMessage, metadata);

// Verify the outcome or collaborator that the handler actually uses:
verify(reservationService).reserveOnce(
    anyString(),
    eq("ORD-201"),
    eq("KB-42"),
    eq(2)
);
```

`messageFromPactFixture` and `metadataFromPactFixture` are illustrative placeholders, **not runnable Pact API**. A real test must use the Pact message consumer test API matching the chosen library version. The goal is verifying the real handler/decoder/mapper, not just manually constructed JSON.

In systems using `@KafkaListener`, you can extract the payload-handling logic into a component invoked by the listener and reuse it in consumer tests. Tests with real Kafka then verify the remaining adapter/subscription/serializer layers.

## 8. Java/Spring Consumer Code: Who Owns Reading the Message?

Example of an adapter in inventory-service:

```java
@Component
public class InventoryOrderListener {

    private final InventoryEventHandler handler;

    public InventoryOrderListener(InventoryEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "inventory-service"
    )
    public void onMessage(
            ConsumerRecord<String, String> record) {
        handler.handle(
            record.value().getBytes(StandardCharsets.UTF_8),
            record.headers());
    }
}
```

This is an example of wiring a Kafka adapter to a handler, assuming the handler accepts Kafka headers. Production code needs proper exception handling, offset acknowledgment, retry, dead-letter routing, and validation. Topic names and group IDs belong to **transport configuration**; a consumer contract on the JSON body alone is not enough to prove the subscription is configured properly.

The handler might use Jackson:

```java
public void handle(byte[] body, Headers headers) {
    OrderPlacedEvent event = objectMapper.readValue(
        body,
        OrderPlacedEvent.class
    );

    if (!"OrderPlaced".equals(event.eventType())) {
        return;
    }
    if (event.schemaVersion() != 1) {
        throw new UnsupportedEventVersionException();
    }

    for (OrderLine line : event.lines()) {
        reservationService.reserveOnce(
            event.eventId(),
            event.orderId(),
            line.sku(),
            line.quantity()
        );
    }
}
```

Types like `OrderPlacedEvent`, `OrderLine`, `UnsupportedEventVersionException`, and the idempotency strategy of `reserveOnce` are illustrative pieces to implement per application. In real code, `ObjectMapper.readValue` throws a checked exception, which must be handled or declared appropriately.

A consumer test should prove the handler processes the Pact message as expected. Another integration test should prove the Kafka listener reads the right topic/key/headers, passes bytes to the handler, and performs retries/idempotency as required.

### Pitfall When Only Testing Deserialization into a DTO

Jackson may map both an absent field and a JSON `null` field to the same Java `null` in some DTOs. If business logic distinguishes between "no information" and "information present but null", contracts and tests should inspect the wire shape using `JsonNode` or an appropriate field-presence tracking mechanism. Do not let successful deserialization hide a distinction the consumer actually relies on.

## 9. Provider Verification: The Producer Must Prove It Emits the Right Data

Once the Pact file exists, `order-service` becomes the **provider** of the message contract. This role does not mean order-service must implement an HTTP endpoint returning the event. Pact message verification can invoke a **message generation function** or **business trigger** to capture the content/metadata the producer actually produces.

An illustrative configuration in Pact JVM provider JUnit 5 versions that support message targets:

```java
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderMessageProviderPactTest {

    @Autowired
    OrderEventFactory eventFactory;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ORD-201 has been placed")
    void orderExists() {
        fixture.insertPlacedOrder("ORD-201");
    }

    @PactVerifyProvider("an OrderPlaced event")
    public byte[] generateMessage() throws Exception {
        return objectMapper.writeValueAsBytes(
            eventFactory.forPlacedOrder("ORD-201"));
    }
}
```

**This is an illustrative configuration skeleton**, not a complete file: you must provide dependencies, imports, `fixture`, `objectMapper`, Spring test context, and `OrderEventFactory` methods. In Pact JVM, how the message provider target, `@PactVerifyProvider` method, returning bytes/string/message objects, and metadata are declared may differ by specification and library version. When implementing, use the API of the exact Pact JVM version pinned by the project.

The business point more important than annotation syntax: `eventFactory.forPlacedOrder(...)` must use **the same mapping and serializer logic** used by production publishing code. If the provider test simply hardcodes sample JSON matching the Pact, the test will stay green even if the real application emits different JSON.

### Why Verify the Producer Near the Wire Boundary?

Suppose production code uses Jackson with `@JsonProperty("productCode")`, while a test calls the Java getter `sku()` directly. Unit tests may see `sku = "KB-42"`, but the actual wire JSON has key `productCode`. Producer verification should inspect the **actually serialized message**, not just the Java object prior to serialization.

If the message also has important headers like `event-type` or `content-type`, provider verification should verify metadata using the mechanism suited to your Pact version. Do not put headers into the body just to make the test pass if the consumer reads real headers.

### How Does Message Provider State Differ from HTTP Provider State?

The principle is the same: prepare necessary preconditions, repeatable and isolated. But with messages, preconditions usually describe a business event that has occurred:

- `order ORD-201 has been placed`;
- `payment for ORD-201 has completed`;
- `inventory reservation for ORD-201 failed`.

State setup should not depend on a previous Pact interaction having emitted `OrderCreated`, nor assume the broker will automatically deliver messages during Pact content verification.

## 10. When One Service Both Consumes and Produces in the Same Flow

Consider the chain:

1. `order-service` emits `OrderPlaced`.
2. `inventory-service` consumes `OrderPlaced` and reserves stock.
3. `inventory-service` emits `InventoryReserved`.
4. `notification-service` consumes `InventoryReserved`.

**Two** independent contracts are needed:

**Contract A — OrderPlaced**

```text
Pact consumer: inventory-service
Pact provider: order-service
Message:       OrderPlaced
```

**Contract B — InventoryReserved**

```text
Pact consumer: notification-service
Pact provider: inventory-service
Message:       InventoryReserved
```

The fact that inventory-service holds two roles does not create a "circular" contract. Each interaction is defined by a **specific recipient**, with its own producer verification.

Correctness of the **end-to-end chain** "order created → stock reserved → notification sent" is a separate workflow/integration test. Two passing contracts only prove that data exchanged between each respective pair conforms to the contracts; they do not prove events always arrive in order or without loss.

## 11. Multiple Consumers Listening to One Event: Who Decides the Contract?

Suppose besides inventory-service there are also:

- `billing-service` using `orderId`, `currency`, and `totalMinor`;
- `analytics-service` using `eventId`, `occurredAt`, and `lines[]`;
- `notification-service` using `orderId` and `customerId`.

All of them read `OrderPlaced` from order-service, yet **each consumer has different needs**.

```mermaid
flowchart TD
    O["order-service: producer"]
    K[("orders.events")]
    I["inventory-service: lines, sku, quantity"]
    B["billing-service: orderId, currency, totalMinor"]
    A["analytics-service: eventId, occurredAt, lines"]
    O -->|"OrderPlaced"| K
    K --> I
    K --> B
    K --> A
```

With consumer-driven Pact, there can be **multiple separate Pacts**: inventory → order, billing → order, and analytics → order. The producer should verify all supported Pacts to avoid breaking one consumer when changing the payload.

Sample table:

| Producer change | Inventory | Billing | Analytics |
|---|---|---|---|
| Rename `lines[].sku` to `productCode` | Risk of breaking | Likely unaffected | Depends on fields in use |
| Remove `totalMinor` | Likely unaffected | Breaking | Likely unaffected |
| Add `promotionCode` | Usually compatible if consumer ignores unknown fields | Usually compatible | Usually compatible |
| Change `eventType` | Potentially breaking | Potentially breaking | Potentially breaking |

**Do not bundle every existing producer field into a rigid contract for each consumer.** A consumer only needs to declare the data it depends on, so the supplier can evolve events without forcing all consumers to update for unrelated fields.

However, shared conventions such as `eventType`, `schemaVersion`, or envelope format must be agreed upon and thoroughly tested, even if a given consumer currently uses only part of the body.

## 12. Data Contracts and Business Semantics Are Two Different Layers

A message with `quantity: 2` and `currency: "VND"` may match data types, yet still not match the meaning the consumer assumes.

For example, the producer emits:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-201",
  "quantity": 5
}
```

If `quantity` previously meant "5 items" and now means "5 boxes", the schema has not changed and type matchers can still pass. Inventory could end up reserving the wrong amount of stock.

Separate these layers:

- **Syntax/shape:** fields, types, JSON/Avro/Protobuf structure.
- **Semantics:** meaning, units of measure, event emission conditions, business state.
- **Transport:** destination, partition/key, ordering within guaranteed bounds, retries.
- **Effects:** side effects the consumer performs after processing the event.

Contract testing controls shape well along with semantic constraints that can be encoded as expectations. Business logic tests, integration tests, schema tests, and runtime observability cover the rest.

A convention that should be explicitly documented for `OrderPlaced`:

```text
Event type: OrderPlaced
Meaning: Order is confirmed according to defined business state;
         not merely a user opening the checkout page.
orderId:  Unique ID of the order.
quantity: Number of product units in each line, must be a positive integer.
occurredAt: Timestamp when the event was created, UTC ISO-8601.
eventId:  Unique ID of the event, used to identify redelivered messages.
```

If an event is emitted before the database transaction saving the order commits, the consumer may process an event for a non-existent order. This is not a shape error that a Pact message contract can prove on its own. You need reliable publishing design (such as a transactional outbox) and appropriate business flow testing.

## 13. Schema Ownership Does Not Change Pact Roles

Some organizations have the **producer own the schema** in a schema registry and decide schema evolution. This does not contradict **consumers owning Pacts** in consumer-driven contract testing:

- The producer is responsible for the quality and stability of published events.
- Consumers publish how they depend on events in the form of Pacts.
- The schema registry manages format/compatibility under Avro, Protobuf, or JSON Schema rules.
- The Pact Broker manages contracts and verification results across applications, versions, and environments.

The two tools verify different things:

| Aspect | Schema registry / schema validation | Pact message contract |
|---|---|---|
| Focus | Schema format and schema compatibility rules | Specific data consumers need and producer can emit |
| Typically managed by | Schema owner or platform | Consumer and provider participating in Pact workflow |
| Detects | Types/fields violating schema rules | Mismatches against fields/matchers consumers depend on |
| Does not guarantee alone | Business handlers interpret all values correctly | Routing, broker delivery, ordering, retries, and all other schema rules |

If a system uses both, include both schema compatibility tests and Pact provider verification in the same pipeline, rather than treating one check as a complete replacement for the other.

## 14. Spring Cloud Contract: A Different Ownership Model

Spring Cloud Contract also supports message contracts in the Spring ecosystem, though the workflow is typically **provider-driven**: the producer/provider manages the contract DSL, generates tests to verify the provider, and produces stubs for consumers.

Illustrative Groovy DSL example:

```groovy
Contract.make {
    description "order-service publishes OrderPlaced"
    label "orderPlacedV1"

    input {
        triggeredBy("emitOrderPlaced()")
    }

    outputMessage {
        sentTo("orders.events")
        headers {
            messagingContentType(applicationJson())
        }
        body(
            eventType: "OrderPlaced",
            schemaVersion: 1,
            orderId: "ORD-201",
            lines: [[sku: "KB-42", quantity: 2]]
        )
    }
}
```

Here:

- `triggeredBy(...)` expresses how to trigger the producer in tests.
- `outputMessage` describes the expected content/channel/metadata of the contract.
- The provider build can generate tests and produce corresponding stubs for consumer tests.

To run for real, the project must configure the Spring Cloud Contract plugin, messaging framework, trigger methods, stubs/matchers for dynamic data, and corresponding dependencies. This illustrative DSL snippet does not make Kafka publish messages on its own and does not create a retry system.

Comparison:

| Question | Consumer-driven Pact | Typical Spring Cloud Contract |
|---|---|---|
| Who initiates requirements? | Consumer defines what it uses | Provider maintains the contract DSL |
| Who must verify? | Message producer is the Pact provider | Producer/provider runs tests generated from the contract |
| What do consumer tests use? | Messages from Pact consumer tests | Generated stubs / stub runner |
| Version-based result management | Pact Broker with Pacts and verification results | Artifact/stub versions alongside CI policy |
| Actual producer/consumer roles | Unchanged | Unchanged |

The tool dictates **the workflow for storing and checking contracts**, not the reality that order-service emits events and inventory-service processes them. Generating a Spring Cloud Contract stub also does not equate to publishing a Pact verification result to a Pact Broker.

## 15. Versioning and Detecting Integration-Breaking Changes

In event-driven systems, consumers may run multiple versions simultaneously; old messages may remain in the broker or be replayed days later. Therefore an event evolution policy is needed:

1. Version events/schemas explicitly and define where the version is stored (body or metadata).
2. Define required fields, optional fields, how `null` is interpreted, and unknown field handling.
3. Do not change a field's meaning while keeping its type just to avoid bumping the version.
4. When a breaking change is needed, provide a consumer upgrade path or support parallel event versions during a transition period.
5. Verify the producer against Pacts of active consumer versions.
6. Do not remove decoders for older versions while old events can still be replayed.
7. Attach provider verification results to the exact producer build version.

Example:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "ORD-201",
  "lines": [
    {"productCode": "KB-42", "units": 2}
  ]
}
```

If inventory v1 only reads `sku` and `quantity`, switching to `productCode` and `units` risks breaking it. Simply changing `schemaVersion` to 2 does not help inventory v1 understand the new message. You need a compatibility plan: keep emitting v1 during a transition period, deploy the v2 decoder first, or design a dedicated versioning/routing mechanism and test the consumer versions actually running.

### Illustrative Compatibility Matrix

| Consumer version | Producer v1 | Producer v2 |
|---|---|---|
| inventory v1 (needs `sku`/`quantity`) | PASS | FAIL if producer v2 only emits new fields |
| inventory v2 (understands both v1 and v2) | PASS if v1 decoder exists | PASS |

The entries in this table are **illustrative assumptions**; real PASS/FAIL statuses must come from actual interactions and provider verification, never inferred solely from version names.

## 16. How Does Pact Broker Connect Releases on Both Sides?

With Pact Broker, `inventory-service` publishes a Pact under its consumer version; `order-service` verifies it and publishes results under its provider version. A release gate such as `can-i-deploy` then evaluates which version combinations can be deployed based on matching records.

```mermaid
sequenceDiagram
    participant I as inventory-service CI
    participant P as Pact Broker
    participant O as order-service CI
    participant R as Release pipeline
    I->>P: Publish Pact, inventory version
    O->>P: Fetch selected Pact(s)
    P-->>O: OrderPlaced expectations
    O->>O: Verify actual producer output
    O->>P: Publish result + order version
    R->>P: can-i-deploy target version/environment
    P-->>R: Compatible / incompatible / unknown
    R->>R: Deploy only when policy permits
```

Points to control:

- The `provider` name in the Pact must accurately be `order-service`, and `consumer` must be `inventory-service` for the `OrderPlaced` event.
- Consumers publish Pacts from a **specific version**, not unversioned files of unclear origin.
- Provider verification runs against a **specific build** and publishes results with an immutable provider version.
- Broker selectors must pick the Pacts that need support, including consumer versions currently deployed or slated for release under policy.
- The release gate distinguishes PASS, FAIL, and UNKNOWN, never treating UNKNOWN as PASS.
- After a successful deployment, the pipeline records the deployed version so subsequent checks have accurate data.

This evidence helps reduce payload-change errors. It does not prove the producer publishes to the right production topic if tests bypass Kafka, nor guarantee the broker will not drop connections or redeliver messages.

## 17. What Pact Message Contracts Do Not Guarantee on Their Own

Contract tests excel at matching **the data the recipient depends on**. However, an asynchronous system also needs checks for:

### 17.1. Routing, Topics, and Message Keys

A valid payload published to `orders.archive` instead of `orders.events` will not reach a consumer on the right subscription. If a Kafka key is used to ensure events for the same aggregate land in the same partition, changing the key can also break processing assumptions.

**Additional testing:** integration tests using a Kafka/RabbitMQ test environment, publishing through the real adapter, reading with the consumer on the right topic/queue, and asserting keys/headers.

### 17.2. Retries and Dead-Letter Queues

A consumer may fail when connecting to its database. Message brokers and Spring listeners have retry, backoff, commit/ack, and dead-letter policies. That policy cannot be proven with a single Pact payload example.

**Additional testing:** deliberately fail the handler and verify retry/ack/DLQ behavior per operational rules.

### 17.3. Duplicates and Idempotency

Under at-least-once delivery, a consumer may receive the same `eventId` more than once. A contract can require `eventId` to be present, yet **does not by itself prove** the consumer reserves stock only once.

**Additional testing:** deliver the same event twice and verify persistence/side effects are idempotent. You can use a unique constraint, a processed-event table, or an equivalent design mechanism.

### 17.4. Ordering and Eventual Consistency

Kafka guarantees ordering within **a single partition**, not a global order across all topics/partitions. If the application needs to process `OrderPlaced` before `OrderCancelled`, you must check key/partitioning, version logic, state machines, or late-arriving event handling.

**Additional testing:** sequence/integration tests with multiple events, duplicates, out-of-order arrivals, and timeouts.

### 17.5. Atomicity of DB Writes and Event Publishing

If order-service writes an order to the database and crashes before publishing `OrderPlaced`, inventory never receives the event even though the schema/contract is completely valid. An outbox design or reliable publishing mechanism must be tested separately.

**Conclusion:** message contracts are one layer of a testing strategy, not the entire quality strategy for asynchronous systems.

## 18. Common Misconceptions

| Statement | True or false? | Explanation |
|---|---|---|
| "A Kafka producer is always the Pact consumer because it creates the event" | **False** | In consumer-driven message contracts, the side **reading and using** the event is the Pact consumer; the side **creating the event** is the Pact provider |
| "The Kafka broker is the Pact provider" | **Usually false** | The broker transports messages; the provider of the payload contract is usually the service creating the message |
| "A service has one fixed Pact role for all integrations" | **False** | Roles change per interaction |
| "If the consumer Pact test is green, the producer definitely emits valid JSON" | **False** | Provider verification on the real message producer is required |
| "If producer verification is green, Kafka routing is definitely right" | **False** | Tests against a broker/real config are needed for topic, key, group, and retries |
| "Adding a new field always breaks the contract" | **Not necessarily** | Usually compatible if consumers can ignore unknown fields and semantics remain unchanged |
| "Schema registry already checks this, so Pact isn't needed" | **Not completely** | Schema validation and consumer-specific contracts catch different classes of bugs |
| "Event v2 has a new version, so consumer v1 can automatically read it" | **False** | Explicit decoders/compatibility or parallel rollout strategies are required |
| "Passing Pact proves the end-to-end business workflow is correct" | **False** | Pact protects specific interactions; workflows require integration/E2E tests |
| "Spring Cloud Contract swaps producer and consumer roles" | **False** | Tooling changes the contract management workflow, not the direction of data |

## 19. Checklist for Assigning Roles Before Writing a Message Pact

For each event, answer:

- [ ] Does this event express a **fact that already happened** or a **command requesting an action**? Is its meaning clearly documented?
- [ ] Which service **actually creates and publishes** the message? That is the producer and usually the Pact provider of the message contract.
- [ ] Which service **actually reads and uses** the message? That is the message consumer and the Pact consumer in consumer-driven Pact.
- [ ] Are there multiple consumers? Which fields does each consumer depend on?
- [ ] Do the Pact provider/consumer names accurately reflect the two sides of **this interaction**?
- [ ] Are payload, headers, and envelope clearly separated? Which fields live where?
- [ ] Does the consumer test feed the Pact message into the real decoder/handler, rather than only asserting on a hand-written JSON fixture?
- [ ] Does producer verification generate messages using the production factory/serializer, rather than returning hardcoded JSON?
- [ ] Are provider states/triggers repeatable without depending on prior interactions?
- [ ] Are there rules for versioning, required/optional/null, defaults, and unknown fields?
- [ ] Are Pacts and verification results tagged with the proper consumer/provider versions in the Broker?
- [ ] Are topic, key, retries, idempotency, ordering, and outbox covered by additional integration tests?
- [ ] Does CI/CD use compatibility results to catch breaking changes before deployment?

## 20. Scenario Exercises

### Scenario A — Confusing Roles Because of Service Names

`payment-service` makes an HTTP call to `order-service` to check an order, and then emits a `PaymentCompleted` event read by `order-service`.

**Question:** Who is the Pact consumer and provider on each boundary?

**Answer:** On the HTTP boundary "payment calls order", `payment-service` is the Pact consumer and `order-service` is the provider. On the `PaymentCompleted` event, `order-service` is the Pact consumer because it reads the event; `payment-service` is the Pact provider because it creates the message. The two roles reverse depending on the boundary.

### Scenario B — Producer Only Checks KafkaTemplate

The producer has a unit test:

```java
verify(kafkaTemplate).send(anyString(), anyString());
```

The consumer Pact requires `quantity` to be an integer, but the producer emits the string `"2"`.

**Question:** Will that test catch the bug?

**Answer:** No. It only checks a very generic call to `KafkaTemplate` and does not prove the message content satisfies the contract. Provider verification must obtain the actually serialized body and match it against the consumer's Pact.

### Scenario C — Right Message Body, Wrong Topic

Order-service emits a valid `OrderPlaced` to `orders.old`; inventory only subscribes to `orders.events`. Pact message provider verification PASSES.

**Question:** Is this a contradiction?

**Answer:** No. Pact message content verification may not interact with a broker and does not check actual topics/subscriptions. Integration tests are needed to prove the producer publishes and the consumer receives on the right destination/key/headers.

### Scenario D — Two Consumers with Different Needs

Inventory only needs `lines[].sku` and `lines[].quantity`. Billing needs `totalMinor` and `currency`. The producer proposes removing `currency`.

**Question:** Can it be removed because inventory does not use it?

**Answer:** You cannot conclude that from inventory's contract alone. Billing depends on `currency`, so the producer must verify all relevant Pacts; removing the field can break billing even though inventory is completely unaffected.

### Scenario E — Consumer Upgraded, Old Events Still Remain

Inventory v2 only reads `OrderPlaced` v2. Kafka still contains v1 events that will be replayed after an incident.

**Question:** Is a passing v2 Pact safe enough?

**Answer:** Not yet. You need a decoder/compatibility policy for v1 events, replay and retention testing, or a clear migration plan. A new-version contract does not automatically guarantee the consumer can still process historical data.

### Scenario F — Event Created Before Transaction Commit

Order-service creates a schema-valid `OrderPlaced` and publishes it; afterward, the transaction saving the order rolls back. Inventory reserves stock for a non-existent order.

**Question:** Will Pact catch this bug?

**Answer:** Not automatically. Contracts prove message shape under a described state; atomicity between DB and publish as well as workflow consistency require testing outbox/transaction design and separate integration tests.

## Conclusion

**In consumer-driven Pact event contracts, the side receiving and processing the message is the Pact consumer; the side creating the message is the Pact provider, usually the message producer itself.** One service can hold different roles across different communication boundaries. Kafka or RabbitMQ acts as delivery infrastructure, not automatically as the provider of the data contract.

A reliable workflow is: consumers describe the exact fields/metadata they depend on and test their real handlers → producers verify message contents generated by real code → Pact Broker stores contracts and results by version → CI/CD evaluates compatibility before deployment. Tests for topics, keys, delivery, retries, ordering, idempotency, and consistency still must be performed at the integration or workflow level. Accurate role assignment lets each team know **who publishes expectations, who must prove compliance, and which changes can break integration**.

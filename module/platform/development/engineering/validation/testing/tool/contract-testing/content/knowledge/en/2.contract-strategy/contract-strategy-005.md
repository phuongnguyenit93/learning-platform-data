# Contracts for Synchronous HTTP and Asynchronous Messaging

In a Java/Spring microservices system, not every integration is a REST call. Some services call an API and wait for an immediate response; others publish events to Kafka or a message broker for other services to process later. **Both have contracts**, but the target under test, direction of dependency, and possible failure modes differ.

Suppose an e-commerce system has three services:

- `order-service` manages orders, and is also a **consumer** when making HTTP calls to `catalog-service`.
- `catalog-service` is an HTTP **provider**, returning product information.
- After confirming an order, `order-service` emits an `OrderPlaced` event; `inventory-service` receives that event to reserve stock. In this interaction, `order-service` is the **message producer/provider**, and `inventory-service` is the **message consumer**.

If we only test that catalog's API succeeds and order's publish method runs, we still do not know whether order understands catalog's response or whether inventory reads the emitted event properly. Contract testing turns expectations on both sides into automated verifications. For Java/Spring, Pact, Pact Broker, and Spring Cloud Contract are common tools for this work.

The objective of this lesson is to identify which contracts are needed for each communication style, learn how to build representative test interactions, manage changes safely, and place verifications into CI/CD. This is a lesson on **contract selection and design strategy**; short code snippets illustrate concepts, while exact configuration details depend on your project's library versions and infrastructure.

## 1. Two integration styles, two contract units

### Synchronous HTTP: request leads to response

The client initiates a request to an endpoint and observes the response in the same exchange. The contract must describe what the consumer sends **and** what the consumer expects to receive back.

```mermaid
sequenceDiagram
    participant O as order-service (HTTP consumer)
    participant C as catalog-service (HTTP provider)
    O->>C: GET /api/products/KB-42
    C-->>O: 200 + product JSON
    Note over O,C: Contract binds request and response
```

An HTTP contract typically includes:

1. HTTP method and endpoint path; required query parameters.
2. Request headers and request body, if any.
3. Response status, relevant headers, and the response body fields the consumer relies on.
4. Data preconditions (`provider state`) so the provider produces repeatable results.
5. Matching rules: whether values must be exact, match a type, match a format, or satisfy a pattern expression.

For example, order needs SKU, price, and currency. It likely does not care which database table the provider stores products in, which ORM it uses, or whether extra SEO metadata is returned in JSON. Details that do not affect the consumer generally should not be locked down as mandatory contract conditions.

### Asynchronous: producer emits message, consumer receives later

The producer publishes a message or event without waiting for the consumer to finish processing within the same request cycle. The contract typically describes the **content and metadata of the message the consumer can receive**, and must also clarify relevant delivery rules such as destination, routing key, and schema version.

```mermaid
sequenceDiagram
    participant O as order-service (message producer)
    participant B as Message broker
    participant I as inventory-service (message consumer)
    O->>B: Publish OrderPlaced
    B-->>O: Broker acknowledges message receipt
    B-->>I: Deliver OrderPlaced
    I->>I: Validate, reserve inventory
    Note over O,I: Producer does not directly receive consumer business outcome
```

For messaging, roles are easy to confuse:

- The **provider of a message contract** is the component capable of **producing** the actual message, typically the producer.
- The **consumer of a message contract** is the component that **reads and uses** the message, such as `inventory-service`.
- The consumer can express expectations based on the fields it uses; the producer must verify it can generate a message satisfying those expectations.
- If the consumer later emits a different event, it becomes the producer/provider of a **separate** contract.

A message with valid JSON is not guaranteed to be received properly: publishing to the wrong topic, using the wrong message key, or changing headers can prevent the consumer from seeing it. The payload is the core of a message contract; transport details must be tested using mechanisms appropriate to the broker and contract type.

### Comparison table

| Aspect | Synchronous HTTP | Asynchronous message/event |
|---|---|---|
| Who initiates? | HTTP consumer sends request | Producer creates and publishes message |
| Communication unit | Request + response in a single interaction | A message/event; may be part of an independent event sequence |
| What does the receiver need? | Expected status, headers, and response body | Expected message body, headers, key, version, and event semantics |
| Error representation | Usually HTTP status codes and error responses | NACK/retry/DLQ, consumer errors, or separate reply events |
| Temporal coupling | Consumer typically waits for response/timeout | Producer typically does not wait for consumer business processing |
| Versioning | Endpoint, request/response schema, behavior | Event type, payload schema, envelope, routing, schema version |
| Well-covered by contract tests | Specific API calls and responses | Shape and data of messages produced / consumed |
| Requires supplemental testing | Network, real auth, timeouts, load, business chains | Real broker, partitions, ordering, duplicates, retries, DLQ, eventual consistency |

Core distinction: **an HTTP contract asks "when I call like this, do you answer as I need?"; a message contract asks "when this event occurs, do you emit data I can process?"**.

## 2. An end-to-end scenario

The system has two communication boundaries:

```mermaid
flowchart LR
    O["order-service"]
    C["catalog-service"]
    B[("Kafka: orders.events")]
    I["inventory-service"]
    O -->|"HTTP GET /api/products/{sku}"| C
    O -->|"Publish OrderPlaced"| B
    B -->|"Consume OrderPlaced"| I
```

When a customer orders keyboard SKU `KB-42`, `order-service` fetches the price from `catalog-service` to compute the total. Once the order is accepted, `order-service` emits `OrderPlaced` so `inventory-service` reserves stock. We will design **two separate contracts**:

- An HTTP contract between **order-service ↔ catalog-service**.
- An event contract between **inventory-service ↔ order-service**, where inventory is the receiver ensuring it can read the message.

A single contract generally should not bundle an HTTP call chain and a Kafka emission into one assertion. Splitting by boundary pinpoints which service broke which expectation. Ordering and end-to-end consistency across the whole flow are tested at the integration or end-to-end layers.

## 3. Designing HTTP contracts from consumer needs

### 3.1. Start from the code consuming the response

Suppose `order-service` needs the following data:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

Contract-compliant response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND",
  "available": true
}
```

In this example, `priceMinor` is the **monetary amount in the system's agreed smallest unit**, while `currency` identifies the currency. Specifying units explicitly reduces price-misinterpretation bugs. Because the consumer uses `sku`, `priceMinor`, `currency`, and `available`, all four belong in the contract. Other fields from `catalog-service` do not necessarily need constraints.

Representative expectations:

| Component | `order-service` expectation | Reason |
|---|---|---|
| Request method | `GET` | Read product data |
| Path | `/api/products/KB-42` | Identify exact resource |
| Accept | `application/json` | Format supported by consumer |
| Response status | `200` when SKU exists | Distinguish success branch |
| Response `sku` | String matching requested SKU | Protect against mapping wrong product |
| Response `priceMinor` | Non-negative integer, per domain convention | Used by consumer for pricing calculations |
| Response `currency` | Supported currency code | Avoid mixing currency units |
| Response `available` | Boolean | Consumer decides whether to accept order |

Syntactic contracts can verify integer types; rules like `priceMinor >= 0`, currency validity, or pricing logic often require additional business tests. Never assume type matchers prove all domain constraints.

### 3.2. Consumer side: Pact verifies the client and publishes the contract

In Pact, the consumer defines request/response expectations against a Pact-managed mock server. Tests **must invoke the real HTTP client used by the application**, not just assert handwritten JSON inside tests. When the client sends the wrong method/path/header/body, the mock server detects the mismatch.

Pact JVM sketch using the request-response DSL:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact productLookup(PactDslWithProvider builder) {
    return builder
        .given("product KB-42 exists")
        .uponReceiving("order-service reads KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "KB-42")
            .integerType("priceMinor", 129000)
            .stringValue("currency", "VND")
            .booleanType("available", true))
        .toPact();
}
```

This is the interaction definition; a complete test also requires the Pact JUnit extension, mock server, and calling the application's client against the mock server URL. Exact DSL APIs and annotations may vary across Pact JVM versions.

Pay attention to matcher selection:

- `sku` is an identifier tied to the example request, so it can be constrained exactly.
- `priceMinor` must have the right type and business meaning; if the consumer only needs a valid integer, use a type matcher instead of hardcoding one price for all products.
- `currency` may need checking against supported currencies; checking only `stringType` is too weak if the consumer only supports VND.
- `available` is boolean; another test may need the out-of-stock case.
- Do not lock down infrastructure headers (such as `Date`, `Server`) if the consumer does not use them.

Beyond `200` responses, if `order-service` distinguishes "product not found", define a `404` interaction with its corresponding error format. Writing only the happy path leaves untested the exact branches the consumer must handle.

### 3.3. Provider side: verifying the real implementation

Provider verification sends requests from the contract into the real `catalog-service` API in a test environment, then compares responses against expectations. For stability:

1. Set up `provider state` `"product KB-42 exists"` using controlled test data or fake repositories.
2. Start the Spring application with the HTTP layer/serialization used by consumers.
3. Run Pact provider verification against the contracts to be supported.
4. Publish verification results tagged with the provider version when using Pact Broker.

Provider state is a data-preparation precondition for verification, **not** an HTTP header or query parameter in business requests. Isolate state between interactions so tests do not depend on previously run data.

Testing an internal controller returning a Java object is insufficient to verify wire format. HTTP contract tests should traverse Spring's actual serialization path to catch renamed fields, enum serialization changes, or `null` handling.

## 4. Designing contracts for asynchronous events

### 4.1. Choosing the right event and expressing semantics

After an order is accepted by `order-service`, the producer emits `OrderPlaced`. Event names should express **a fact that has already happened**. An event emitted before the order-persistence transaction actually commits easily causes state divergence. Reliable publishing mechanisms (such as transactional outbox) are system design concerns requiring extra testing beyond contract shape.

Illustrative payload:

```json
{
  "eventId": "99a91e30-5215-4ae0-ae7e-8493d0cd731d",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-12-10T08:30:00Z",
  "aggregateId": "ORD-201",
  "data": {
    "orderId": "ORD-201",
    "lines": [
      { "sku": "KB-42", "quantity": 2 }
    ]
  }
}
```

For `inventory-service`, points to clarify include:

- Does `eventType` match the event type handled by the listener?
- Which payload decoding format does `schemaVersion` indicate? What does the handler do upon receiving an unknown version?
- Does `eventId` have an appropriate format to support duplicate message detection?
- Are `aggregateId` and `data.orderId` consistent with the referenced order?
- Do `lines[].sku` and `lines[].quantity` have valid types and domain rules?
- Is `occurredAt` UTC, ISO-8601 formatted, and clearly defined in meaning?

Conditions such as "quantity must be greater than 0", "aggregateId matches orderId", or "eventId is deduplicated per processing" must be encoded via matchers or corresponding business tests. A JSON example alone does not prove them.

### 4.2. Distinguishing three layers of agreement

When talking about a "Kafka contract", separate:

**Data layer (payload/schema).** Field names, types, structure, optionality, enums, versioning. This is the layer most clearly expressed in Pact message contracts or schema contracts.

**Message envelope/metadata layer.** Event type, timestamp, trace ID, correlation ID, content type, and application headers. Some systems embed these in the body; others place them in broker headers. The contract must specify the exact location the consumer actually reads.

**Transport layer.** Topic/queue/exchange, key/partition, routing, delivery semantics, retries, dead-letter queues, and consumer group configuration. Not all contract testing tools verify this layer fully without a broker; integration tests with real Kafka/RabbitMQ or an equivalent test environment are needed.

An example convention:

| Element | Example | Who needs to agree? |
|---|---|---|
| Topic | `orders.events` | Publishing side and subscription config |
| Key | `ORD-201` (order ID) | Producer and consumer needing key-based processing |
| Event type | `OrderPlaced` | Router or handler |
| Content type | `application/json` | Serializer/deserializer |
| Schema version | `1` | Decoder and upgrade rules |
| Body | `eventId`, `data.orderId`, `data.lines[]` | Consumers depending on content |
| Delivery | Already-processed messages may be redelivered | Consumer and operational runbooks |

**A valid body contract does not prove the broker routed the message to the consumer.** Therefore, when your strategy requires confirming topics/keys, add dedicated transport tests.

### 4.3. Message consumer side: reading the expected event properly

In Spring, a Kafka consumer can receive messages via `@KafkaListener`:

```java
@Component
public class OrderPlacedListener {
    private final ObjectMapper objectMapper;
    private final InventoryReservationService reservations;

    public OrderPlacedListener(ObjectMapper objectMapper,
                               InventoryReservationService reservations) {
        this.objectMapper = objectMapper;
        this.reservations = reservations;
    }

    @KafkaListener(topics = "orders.events", groupId = "inventory-service")
    public void onMessage(ConsumerRecord<String, String> record)
            throws JsonProcessingException {

        OrderPlacedEvent event =
            objectMapper.readValue(record.value(), OrderPlacedEvent.class);

        if (!"OrderPlaced".equals(event.eventType())) {
            return;
        }

        reservations.reserveOnce(
            event.eventId(),
            event.data().orderId(),
            event.data().lines()
        );
    }
}
```

This illustrative code assumes `OrderPlacedEvent`/`OrderPlacedData` records and the `reserveOnce` service already exist. In a real system, `reserveOnce` must enforce idempotency using reliable storage and appropriate transactions; a method name alone does not confer that property.

A consumer contract test should feed **controlled sample message bodies and metadata** into `inventory-service`'s actual decoder/handler code and verify the handler processes them as expected. Do not merely assert that JSON is valid: JSON can be valid yet lack a field the reservation logic depends on.

Examples of independent test branches:

- `OrderPlaced` v1 with two line items → handler reads the right SKUs and quantities.
- Same `eventId` redelivered → idempotency mechanism does not reserve stock twice (business/integration test).
- Unsupported `schemaVersion` → intentional rejection/quarantine behavior, without misinterpreting data.
- New optional field appears → older consumer version still deserializes if compatibility is the goal.

### 4.4. Message contracts with Pact

In a consumer-driven approach, `inventory-service` publishes the sample message it needs. Pact supports message interactions; exact APIs depend on the Pact specification and Pact JVM version. The flow spans two sides:

1. **Consumer test:** describe `OrderPlaced` with suitable matchers, then feed the Pact-provided message into consumer code; this generates a pact file.
2. **Producer/provider verification:** invoke a trigger/function in `order-service` capable of producing a representative message, capture the emitted content/metadata, and compare against the pact.
3. **Broker/CI:** publish the pact and verification results with versions, then evaluate consumer/producer combinations before deploying.

Conceptual Pact JVM message DSL declaration:

```java
@Pact(consumer = "inventory-service", provider = "order-service")
public MessagePact orderPlacedContract(MessagePactBuilder builder) {
    return builder
        .expectsToReceive("OrderPlaced version 1")
        .withContent(new PactDslJsonBody()
            .uuid("eventId")
            .stringValue("eventType", "OrderPlaced")
            .integerType("schemaVersion", 1)
            .stringType("aggregateId", "ORD-201"))
        .toPact();
}
```

This is a shortened example covering part of the envelope; a real test must also declare `data.lines` and the fields `inventory-service` uses, and configure testing and provider verification according to the **installed Pact JVM version**. Matching only on integer type for `schemaVersion` is insufficient if the consumer only decodes version 1: in that case, require the value **1** explicitly.

Message contracts in Pact generally verify the **content of messages produced by the producer**; they do not start Kafka themselves to prove messages arrive at the right consumer group. Correctness of topics, partition keys, and retries must be protected by appropriate transport/integration tests.

### 4.5. Message contracts with Spring Cloud Contract

Spring Cloud Contract can manage contracts on the provider side, using them to generate tests verifying output messages and generate stubs for consumers. For messages, a contract typically specifies a `triggeredBy` to invoke the producer and an expected `outputMessage`.

Illustrative Groovy DSL example:

```groovy
Contract.make {
    description "order-service emits OrderPlaced v1"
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
            aggregateId: "ORD-201",
            data: [
                orderId: "ORD-201",
                lines: [[sku: "KB-42", quantity: 2]]
            ]
        )
    }
}
```

In a real project, running the generated tests requires configuring messaging integration, trigger methods, transformers/converters, and appropriate matchers for dynamic values like `eventId` and `occurredAt`. Writing the DSL file alone does not make a broker automatically emit messages.

Workflow differences compared to Pact are notable:

- With **Pact**, the consumer defines expectations; the producer verifies it can produce a matching message.
- With **Spring Cloud Contract**, contracts are typically maintained by the producer/provider; tests for the provider and stubs for consumers are generated from the contract.
- Both require tying contracts/stubs to versions and testing the real implementation. Unverified stubs are not proof of compatibility.

## 5. Choosing constraint strictness for each contract type

An effective contract must be strong enough to catch breaking integration changes while avoiding locking down implementation details that do not affect receivers.

### 5.1. Exact where behavior is decided

For HTTP, values that usually need exact matching include method, path, status per scenario, and fields whose concrete value the consumer interprets. For instance, `currency = VND` must be locked if the consumer only calculates in VND.

For messages, `eventType = OrderPlaced` and `schemaVersion = 1` may need exact matching because they dictate which handler or decoder the consumer picks. Topic names and keys also need checking at an appropriate level if they determine where messages are received.

### 5.2. Flexible where data inherently varies

Identifiers, timestamps, and environment-generated values should generally use type, regex, or format matchers. Never require every message to share the exact same `eventId`, timestamp, or `orderId` just because a fixture was created once.

However, flexible matchers must not erase business logic. If the consumer requires a positive integer `quantity`, checking only integer type and letting 0 or negative numbers pass is too weak. If cross-field consistency is part of business semantics, add appropriate tests outside single-field matchers.

### 5.3. Avoid turning contracts into copies of full DTOs

Suppose the producer adds `customerLoyaltyTier` to `OrderPlaced` while inventory does not read this field. If inventory's deserializer ignores unknown fields, the change can be compatible without editing the consumer contract. If every field is enforced via full-object equality, harmless changes break pipelines.

Conversely, removing `data.lines[].quantity` or changing it from integer to string can break inventory and must be caught.

## 6. Managing versions and compatible changes

### 6.1. HTTP: evolving requests and responses

Changes risking contract breakage:

- Moving `GET /api/products/{sku}` to another path without keeping the old path supported.
- Changing `priceMinor` from integer to object or changing units from VND to an undocumented unit.
- Requiring a new header/request field that deployed consumers do not send.
- Changing status `404` to `200` with an error body, breaking consumer error branches.
- Changing the semantics of `available` without changing the schema.

A safe evolution pattern is usually **keeping old behavior during a transition period**, adding new APIs/fields, letting consumers migrate, verifying old consumers are no longer running, and only then removing old paths/fields. Actual compatibility depends on each consumer's deserialization behavior and logic, not just JSON shape.

### 6.2. Messaging: schema version and event version

With asynchronous events, multiple consumer versions may run concurrently or process events retained in the broker longer than one deploy cycle. Thus a clear versioning policy is needed:

- Increment the version when semantics/shape change in a way old consumers cannot understand; do not bump version numbers without providing decoders.
- Maintain old reading paths for a duration matching retention and un-upgraded consumers.
- When adding fields, determine whether they are required or optional, whether defaults exist, and whether consumers ignore unknown fields.
- Never reuse an old event name for a different business meaning. Changing meaning is a breaking change even when the schema is unchanged.
- With Avro, Protobuf, or JSON Schema, schema registry compatibility rules are helpful but do not by themselves prove business handlers accept new events.

Example change matrix:

| Change | HTTP | Message |
|---|---|---|
| Add unused response/event field | Usually compatible if consumer tolerates unknown fields | Usually compatible if decoder tolerates unknown fields |
| Remove field read by consumer | Usually breaking | Usually breaking |
| Change integer type to string | Breaking risk | Breaking risk |
| Change field meaning while keeping type | Potentially very dangerous | Potentially very dangerous |
| Change endpoint or topic | Consumer may fail to reach API | Message may fail to reach consumer |
| Change enum/event type | Depends on unknown-value handling | Depends on routing and versioned decoders |

### 6.3. Contract versions differ from schema versions

A consumer's contract contains only the interactions that consumer uses. A schema registry can manage one shared schema across all producers/consumers, yet a "backward compatible" schema still does not guarantee consumers handle new enum values, quantities, or metadata properly.

When using Pact Broker alongside, record:

- Build/commit version of the consumer publishing the pact.
- Build/commit version of the HTTP provider or message producer that verified the pact.
- Corresponding verification results.
- Actual deployed environments/versions for `can-i-deploy` evaluation.

A green provider verification result on a development branch does not by itself prove production runs a compatible combination if version and deployment state data are inaccurate.

## 7. Testing properties outside contracts

Contract testing should not be used to claim things it has not verified.

### 7.1. HTTP: timeouts, retries, and availability

Pact HTTP can prove the consumer sends valid requests and the provider returns body/status per contract. It usually does not reproduce DNS failures, real TLS, network loss, multi-hop timeouts, or retry policies. Those failures require integration/resilience tests.

If a POST with side effects is retried, idempotency keys and duplicate-request impact must be considered. Contract tests can check agreed headers and responses, but ensuring no duplicate transactions are created usually requires business tests or integration tests with persistence.

### 7.2. Messaging: delivery, ordering, and idempotency

Brokers can redeliver messages. Events can arrive late or be processed out of global order. Payload contracts do not automatically verify:

- At-least-once delivery mechanics and consumer duplicate tolerance.
- Partition keys routing events of the same aggregate through the same partition.
- Ordering boundaries: Kafka only guarantees order within a single partition, depending on configuration and sending flow.
- Retry, backoff, and dead-letter queue strategies when consumers fail.
- Committing offsets/acks after persisting data to avoid lost or duplicated work.
- Atomicity between DB updates and event publishing.

Therefore, for `inventory-service`, include at least one test for duplicate `eventId` handling, one transient-failure test with proper retries, and a flow test with a real broker verifying topics, serializers, keys, and subscriptions. These are supplemental tests; do not cram all of them into one Pact message interaction.

### 7.3. Events can be schema-valid yet emitted at the wrong time

For instance, `order-service` emits `OrderPlaced` before committing the order. Inventory reserves stock successfully, but `order-service` rolls back, leaving stock reserved for a non-existent order. Both message contract and schema remain completely valid.

To prevent such bugs, test post-commit emission policies or transactional outbox alongside consistency integration tests. This is why contract tests and end-to-end tests answer different questions.

## 8. Placing HTTP and message contracts in CI/CD

A viable workflow for the example above:

```mermaid
flowchart TD
    A["order-service HTTP consumer test"]
    B["Publish HTTP pact"]
    C["catalog-service provider verification"]
    D["inventory-service message consumer test"]
    E["Publish message pact"]
    F["order-service message provider verification"]
    G["Pact Broker: versions + verification results"]
    H{"can-i-deploy for target env?"}
    I["Allow deploying compatible version"]
    J["Block and fix contract/implementation"]
    A --> B --> C --> G
    D --> E --> F --> G
    G --> H
    H -->|"Compatible evidence"| I
    H -->|"Missing or failed"| J
```

With Pact Broker, pacts and verification results must attach to the **real** versions of each side. `can-i-deploy` checks deployable compatibility based on results and deployment records; once deployed, record the deployment/release so future checks have accurate data.

If using Spring Cloud Contract instead of Pact, the equivalent pipeline usually includes:

1. Provider builds and runs tests generated from contracts.
2. Generate, version, and publish stub artifacts with the provider build.
3. Consumers fetch the exact stub version to run boundary integration tests.
4. Gate releases on provider/consumer results and corresponding versions.

Both approaches do not necessarily need to be combined simultaneously on the same boundary. What matters is choosing **one clear contract source**, verifying the implementation, and linking artifacts to versions. Avoid updating contracts in one place while consumers still use stale stubs or the provider has not verified.

### Recommended release control policy

| Check gate | Purpose |
|---|---|
| Consumer contract tests | Confirm client/handler uses the declared interactions properly |
| Provider/producer verification | Confirm API/message actually satisfies the contract |
| Contract and artifact versioning | Avoid testing the wrong version |
| Pre-deploy compatibility check | Prevent unverified combinations from entering target environments |
| Integration tests with real HTTP/broker | Catch network config, auth, serialization, topic, key, and consumer group issues |
| Failure and recovery tests | Catch timeouts, duplicates, retries, ordering, and desynchronization |

Never block or allow releases solely on the existence of a contract file. **Only tests executed successfully against the relevant implementations and versions produce useful evidence.**

## 9. Decision template when choosing a strategy

When preparing to create a new contract, answer in order:

1. **Who emits and who receives?** For HTTP: caller is consumer, endpoint is provider. For events: emitter is message provider, reader is message consumer.
2. **Which data does the receiver actually use?** Put fields, statuses, headers, and behavior-determining values into the contract.
3. **Which parts require exact constraints?** Lock meaningful event types, protocol statuses, and schema versions; use suitable matchers for IDs, timestamps, and dynamic data.
4. **Which state data is needed for verification?** Create provider states or triggers that produce stable messages with isolated data.
5. **What lies outside the contract?** Plan integration, resilience, and business tests for topics, retries, idempotency, and consistency.
6. **How are breaking changes caught before deploy?** Publish contracts, verify provider/producer, attach versions, and use compatibility results in the pipeline.
7. **How long do old consumers survive?** Review overlapping deployment windows, broker event retention, and versioning/retention policies.

## 10. Reasoning exercise

Scenario: `order-service` was just modified to emit the event:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "data": {
    "orderId": "ORD-201",
    "lines": [
      { "sku": "KB-42", "quantity": "2" }
    ]
  }
}
```

Meanwhile, `inventory-service` only supports `quantity` as an integer and requires `eventId` to prevent duplicate processing.

**Question 1.** If `order-service`'s test only checks "publish throws no exception" and inventory's test uses a hand-crafted event with `quantity: 2`, can both test suites be green?

Yes. Each suite runs under its own assumption. Neither test verifies that the event produced by the producer is compatible with the consumer's handler.

**Question 2.** What message contract would catch the bug?

The contract defined by inventory must require `eventId` and `data.lines[].quantity` as an integer (along with needed value conditions). Producer verification against the actual message must fail when `eventId` is missing or `quantity` is emitted as a string.

**Question 3.** If the message contract is green, can all Kafka integration tests be dropped?

No. Contract tests do not themselves verify that the producer publishes to the right topic, keys are generated properly, the consumer group receives messages, or retry/idempotency mechanisms work against a real broker.

**Question 4.** If changing `quantity` to a string is desired to support a new format, what must be done?

Identify this as a change that can break older consumers. Either keep the old field and introduce a new field/version, or deploy consumers supporting both formats during a transition period. Write contracts for active consumer versions and verify the producer before removing the old format.

## Conclusion

**HTTP contracts** protect request/response agreements at the moment a client calls an API. **Message contracts** protect the content and metadata of events that consumers will process decoupled in time; delivery rules need supplemental testing at the transport layer. In both, the overarching principle is: start from what the receiver actually depends on, test the provider's implementation, manage contracts by version, and use verification results as signals for CI/CD.

Pact and Pact Broker fit consumer-driven workflows and cross-version compatibility evaluation. Spring Cloud Contract fits provider-managed contract workflows and generating tests/stubs for the Spring ecosystem. Regardless of tool choice, an effective testing strategy still requires combining contract tests, integration tests, and business behavior tests.

# Defining Payload, Metadata, and Matching Rules

In an asynchronous messaging system, `orders-service` may emit an `order.confirmed` event after an order is confirmed; `shipping-service` receives that event to create a shipment request. The two services do not make direct HTTP calls to each other, yet they still share an **integration contract**: the consumer must understand the message content, and the producer must actually be able to emit messages satisfying those expectations.

*Message contract testing* with Pact checks three groups of information that are often conflated: **payload** (business content), **metadata** (accompanying message attributes), and **matching rules** (rules defining what counts as compatible). Comparing an entire sample JSON strictly by equality makes tests brittle because timestamps/UUIDs change. Replacing every field with an "any string" matcher lets tests pass even if the producer sends the wrong event type or order status.

This lesson is part of the **Pact Messaging** chapter of the Java/Spring contract testing module. We will define a message contract, explain matchers by business intent, illustrate Pact JVM/JUnit and provider verification, manage test data, detect breaking changes, and integrate Pact Broker/CI/CD. The scope is primarily **the contents of a single message**; do not confuse payload verification with full testing of delivery, ordering, retries, or Kafka/RabbitMQ operations.

## 1. What Does a Message Contract Protect?

In HTTP communication, an interaction typically has a request and a response. In event-based communication, an interaction typically describes **one message** that a producer emits and a consumer can process. A contract can include:

- Message type or interaction name: `an order was confirmed`.
- Payload bytes and the format to decode, such as JSON.
- Required fields, data types, and values inside the payload.
- Metadata attached to the message such as content type, event type, or schema version.
- Provider state, e.g., "order `ord-42` is in CONFIRMED status", so provider verification generates appropriate content.
- Matching rules for the payload and—when supported by the Pact specification, DSL, and verifier—for metadata.

```mermaid
flowchart LR
    A["Producer: orders-service"] -->|"Emit order.confirmed"| B["Message broker: Kafka/RabbitMQ"]
    B -->|"Delivery"| C["Consumer: shipping-service"]
    C --> D["Decode metadata + payload"]
    D --> E["Create shipment request"]

    F["Consumer Pact message test"] --> G["Consumer Pact artifact"]
    G --> H["Pact Broker"]
    I["Producer message verification"] --> H
```

The diagram shows **two distinct flows**. The top flow is the production data path. The bottom flow is the contract verification path. Consumer Pact tests and producer message verification can run **without spinning up a real Kafka/RabbitMQ broker**, since they typically inspect message contents in memory. This brings speed and isolation benefits, as well as an important limitation: a PASSing message Pact **does not by itself prove messages are published to the right topic, partition, retried, or processed exactly once**.

## 2. Running Example: shipping-service Needs the order.confirmed Event

Suppose `orders-service` owns order information. When payment succeeds, it emits an event for `shipping-service`. The consumer needs to know which order, what status, the shipping address, and the quantity of each line item.

**Illustrative JSON payload:**

```json
{
  "eventId": "evt-8f2d",
  "eventType": "order.confirmed",
  "occurredAt": "2026-10-01T10:15:30Z",
  "order": {
    "id": "ord-42",
    "status": "CONFIRMED",
    "shipping": {
      "recipient": "Example Receiver",
      "city": "Da Nang"
    },
    "items": [
      {
        "sku": "SKU-RED-1",
        "quantity": 2
      }
    ]
  }
}
```

**Illustrative contract-level metadata:**

```json
{
  "contentType": "application/json",
  "eventType": "order.confirmed",
  "schemaVersion": "1"
}
```

These two objects are **shown separately** for clarity; this does not mean production necessarily sends two independent JSON objects. In Kafka, the body may be a byte array while metadata corresponds to certain record headers; in RabbitMQ, the body and properties/headers are mapped by convention; in CloudEvents, metadata can reside in event attributes or be encoded with the body depending on structured/binary mode.

In this example, the consumer needs:

| Field | Usage meaning | Contract condition |
|---|---|---|
| `eventType` | Identify the right event type | Exact `order.confirmed` |
| `eventId` | Idempotency/deduplication key | Non-empty string or published format |
| `occurredAt` | Timestamp when the business event occurred | Timestamp string in agreed format |
| `order.id` | Identifier of the order to ship | String, optionally with ID format |
| `order.status` | Do not create shipment for unconfirmed orders | Exact value `CONFIRMED` |
| `order.shipping.city` | Data for creating shipment label | String; separate business validation |
| `order.items` | Items to ship | Array of objects with appropriate cardinality |
| `items[].quantity` | Item quantity | Integer; positivity is an additional business constraint |
| Metadata `contentType` | Select JSON decoder | Exact agreed media type |
| Metadata `schemaVersion` | Control contract format | Version per compatibility policy |

Do not include every field the producer might emit in the Pact if the consumer does not use it. A consumer-driven contract should express **actual dependencies**, not a complete copy of a database entity.

## 3. How Do Payload, Metadata, and Transport Properties Differ?

### 3.1. Payload: The Content the Consumer Decodes

The payload can be JSON, text, binary, Avro, or Protobuf. With Pact message interactions, how content and matching rules are described depends on the Pact specification and plugins; JSON is the easiest starting example.

For JSON, you usually check:

- **Presence:** is the field required to appear?
- **Nullability:** is the field allowed to be `null`?
- **JSON type:** object, array, string, number, boolean, or null?
- **Value:** when must it equal `CONFIRMED` or `order.confirmed` exactly?
- **Format:** IDs, timestamps, currency codes, or enum values.
- **Nested structure:** `order.shipping.city` must be at the right path.
- **Collection semantics:** item count, element types, whether order matters?

A payload mismatch is not the same as a Kafka delivery failure. A producer can publish to a topic without issue, yet a changed JSON structure prevents the consumer from reading it.

### 3.2. Metadata: Context to Identify and Decode the Message

Pact message metadata consists of attributes accompanying the message content in the **contract model**. For example:

- `contentType=application/json`.
- `eventType=order.confirmed`.
- `schemaVersion=1`.
- `tenantId` when the consumer actually needs tenant-based routing and data protection is established.
- `traceId` when the contract only requires a valid type/format, not a fixed trace ID.

Do not assume every key is universally standardized. `contentType`, `content-type`, Kafka header `content_type`, and AMQP basic property `contentType` are **not automatically equivalent** unless mapping code converts them. Teams need a clear convention: which fields are Pact properties, which are in broker records, and how Java/Spring adapters convert between them.

### 3.3. Transport Properties: Broker and Consumer Group Behavior

A Kafka record has `topic`, `partition`, `offset`, `key`, timestamp, and headers. RabbitMQ has exchanges, routing keys, queue bindings, acknowledgments, and redelivery. These concepts are **not automatically verified just because a Pact message payload passes**.

For instance, shipping may require all events with the same `order.id` to land in the same partition via Kafka key to preserve order. That is a **routing/ordering** contract/property requiring dedicated adapter or broker integration tests. Pact can express metadata useful to the consumer, but does not replace checking partitioners, topic configurations, and consumer group semantics.

| Question | Suitable for Pact message contract? | Additional testing usually needed |
|---|---|---|
| Is `order.id` in the payload a string? | Yes | Not strictly needed if producer/consumer tests are good |
| Can the consumer read JSON per schema? | Yes, via consumer test | Dedicated mapper tests when configuration is complex |
| Does `eventType` metadata have the right value? | Yes when adapter/specification supports it | Tests mapping between headers/attributes and contract metadata |
| Does the producer send to topic `orders.events.v1`? | Not automatically by default | Producer adapter/Kafka integration test |
| Are messages retried and sent to DLQ? | No | Broker/consumer integration test |
| Is the event processed exactly once? | No | Idempotency, transaction, delivery semantics tests |
| Do events for the same order keep ordering? | No | Partition/key/ordering tests |
| Is the consumer compatible with a new payload version? | Yes, within contract scope | End-to-end or compatibility migration tests |

## 4. Designing Payloads: Strong Enough Constraints Without Brittleness

### 4.1. Required, Optional, and Null Fields

Three illustrative response bodies:

```json
{"order": {"shipping": {"city": "Da Nang"}}}
```

```json
{"order": {"shipping": {"city": null}}}
```

```json
{"order": {"shipping": {}}}
```

The first case has a city string; the second has the key with a null value; the last omits the key. If shipping-service uses `city` directly to create a shipment, the latter two cases may be unacceptable. A string matcher in Pact message content should not be loosely relaxed so that "null also passes".

Conversely, if `shipping.apartment` is optional and the consumer handles its absence, do not mark it required in every interaction. You can create tests for both cases if both belong to the contract the consumer actually uses. Support for complex optional/null fields depends on the Pact DSL/specification; do not invent a `nullable` syntax unavailable in the chosen version.

### 4.2. JSON Number vs String

Two different payloads:

```json
{"quantity": 2}
```

```json
{"quantity": "2"}
```

If shipping's DTO has `int quantity` or performs math on quantity, the contract should require a JSON integer. A producer changing it to a numeric string can be a breaking change even if a human sees "2" in both.

Similarly, `amount: 199.50` and `amount: "199.50"` have different JSON types. Test rules should rely on the agreed type and actual serializer, not on a permissive mapper happening to coerce types successfully.

### 4.3. Timestamps, UUIDs, and Dynamic Examples

`eventId` and `occurredAt` typically vary with every emitted message. Do not use equality against a specific UUID/timestamp if the consumer only needs an ID/format. Yet `stringType` can be too broad: it accepts any string, even values breaking the agreed format.

If a contract needs a simplified ISO 8601 UTC format, an illustrative regex:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$
```

This regex only guards **shape**, not whether the month/day/hour is a valid calendar date; the consumer should still parse datetimes with a time library. If business logic compares expiration or ordering times, write separate business behavior tests.

### 4.4. Enums and Business Values

For example, `order.confirmed` must contain `order.status = CONFIRMED`. Using a generic string matcher for `status` could accidentally accept `CANCELLED` or `PENDING`, causing shipping to create shipments erroneously.

Conversely, if `order.id` is dynamically generated and the consumer does not care about the exact ID, equality on `ord-42` creates false failures.

**Short rule:** lock **business-meaningful values**, relax **varying sample data**, while retaining **type and format constraints the consumer requires**.

## 5. Metadata: Which Ones Should Enter the Contract?

Metadata should focus on attributes determining how the consumer **identifies, decodes, or processes** the message.

### 5.1. Fields to Consider

| Metadata | When to include in contract | Suggested matcher | Notes |
|---|---|---|---|
| `contentType` | Consumer selects JSON/Avro decoder | Standardized value, e.g., `application/json` | Distinguish representation vs broker header |
| `eventType` | One topic carries multiple event types | Exact value `order.confirmed` | May repeat in payload if system uses an envelope |
| `schemaVersion` | Consumer picks schema/parser by version | Value/format per policy | Must agree on SemVer vs integer |
| `correlationId` | Consumer links workflows | Valid type/format matcher | Do not lock a random correlation ID |
| `tenantId` | Consumer processes per tenant | Type/format, or value when strictly needed | Never put real tenant/customer IDs in Pacts |
| `traceId` | Tracing/observability | Contract only if consumer depends on it | Avoid turning tracing into unnecessary coupling |
| `messageKey` | Key-based business routing inside adapter | Needs separate scope definition | Do not infer Kafka key was verified by Pact |

Do not include every Kafka header in a Pact just because it exists. Adding volatile headers like `traceparent`, retry count, delivery attempt, or broker timestamp can make contracts brittle and force providers to satisfy things consumers do not genuinely need.

### 5.2. Pact Metadata Is Not Payload Envelope

Some systems place `eventType` in the payload; others place it in broker headers; others use both. If both payload and metadata contain `eventType`, clarify:

- Which field is the **source of truth**?
- Must both values be equal?
- Where does the consumer read the event type from?
- Is an adapter moving the field's location a breaking change?

Pact does not automatically enforce "metadata.eventType must equal payload.eventType" just because the field names match. If that relationship matters, test the adapter/handler or design the message generator to guarantee consistency.

### 5.3. Metadata and CloudEvents

CloudEvents defines attributes like `id`, `source`, `type`, `specversion`, `time`, and `datacontenttype`. In **structured mode**, these attributes appear alongside `data` in a CloudEvents-formatted body. In **binary mode**, event context maps to transport metadata/headers while the data payload sits separately.

If a system uses CloudEvents, clearly decide whether the Pact contract describes the **complete CloudEvent**, the **inner data value**, or the **message after a Spring adapter converts it**. Do not take a custom `contentType` metadata example and assume it automatically equates to CloudEvents `datacontenttype`.

## 6. Matching Rules: Not Every Field Is Equality

A message Pact usually carries **sample values** so consumer tests have data to process, and **matching rules** so the verifier knows what may validly vary.

| Purpose | Conceptual form | Example |
|---|---|---|
| Equality | Value must match sample | `eventType = order.confirmed` |
| Type | Data type must match | `order.id` is a string |
| Number/integer | Must be a JSON number/integer | `quantity` is an integer |
| Regex | String must follow agreed format | `eventId` with `evt-` prefix |
| Each-like | Every array element matches shape | `items[].sku` is a string |
| Cardinality | Array must have min/max items per DSL support | Confirmed event has at least 1 item |
| Metadata matching | Metadata values checked per tool-supported rules | Exact `contentType` or type/format for correlation ID |

The distinction between **body matching** and **metadata matching** is crucial. Some classic message Pact DSL APIs supply metadata as a map of fixed values; metadata matcher/generator capabilities may depend on the Pact specification (such as Pact V4) and implementation version. Do not assume a body DSL method automatically applies to every metadata key.

### 6.1. Equality: Preserving Semantics

For `eventType`, equality prevents the producer from arbitrarily renaming the event:

```java
.stringValue("eventType", "order.confirmed")
```

For `order.status`, equality prevents confusing confirmed with cancelled:

```java
.stringValue("status", "CONFIRMED")
```

Do not swap these two matchers to `stringType` just to make provider verification pass when the producer has changed the values.

### 6.2. Type: Avoiding Coupling to Example Data

For `order.id`, if only a string is needed:

```java
.stringType("id", "ord-42")
```

The value `ord-42` is an example; the rule governs acceptance. If a format is required, use a format/regex matcher. For `quantity`:

```java
.integerType("quantity", 2)
```

If the consumer truly requires a positive integer, a standalone type matcher **does not prove quantity is greater than 0**. Add tool-appropriate constraints or business/producer logic tests.

### 6.3. Regex: Bounded Formats

For example, `eventId` has prefix `evt-` and an alphanumeric/hyphen suffix:

```java
.stringMatcher("eventId", "^evt-[A-Za-z0-9-]+$", "evt-8f2d")
```

If the producer uses standard UUIDs without a prefix, the regex must reflect the actual agreement. Do not copy an overly tight regex from sample data that causes the contract to fail on valid IDs.

### 6.4. Array Matchers: Shape, Cardinality, and Ordering

`items` needs multiple line items, each with a `sku` string and `quantity` integer. Pact JVM supports DSLs like `eachLike` or `minArrayLike` in appropriate versions. Illustrative **intent**, not a snippet to paste blindly into every Pact DSL:

```text
items: array with >= 1 element
  each element:
    sku: string
    quantity: integer
```

If the consumer requires items to always be sorted or the element count to equal `itemCount`, write additional business/fixture tests; an "each item has the right shape" matcher does not prove cross-field count relationships or domain ordering rules.

## 7. Writing Message Pacts in Java: Payload and Metadata

In Pact JVM, there are message contract APIs using `MessagePactBuilder` and `MessagePact` in supported version lines. The following illustrates a consumer-driven message contract flow in Pact message DSL style; imports/adapters and JUnit 5 APIs must be pinned to the project's version.

```java
@Pact(consumer = "shipping-service")
MessagePact orderConfirmedMessage(MessagePactBuilder builder) {
    return builder
        .given("order ord-42 is confirmed")
        .expectsToReceive("an order confirmed event")
        .withMetadata(Map.of(
            "contentType", "application/json",
            "eventType", "order.confirmed",
            "schemaVersion", "1"
        ))
        .withContent(new PactDslJsonBody()
            .stringMatcher("eventId", "^evt-[A-Za-z0-9-]+$", "evt-8f2d")
            .stringValue("eventType", "order.confirmed")
            .stringType("occurredAt", "2026-10-01T10:15:30Z")
            .object("order")
                .stringType("id", "ord-42")
                .stringValue("status", "CONFIRMED")
                .object("shipping")
                    .stringType("city", "Da Nang")
                .closeObject()
            .closeObject())
        .toPact();
}
```

The snippet above focuses on **content and matching rules**; it omits `items` from the DSL to keep the example brief. The real contract for `shipping-service` must add the fields used by the handler, especially `items` and `quantity`, with an appropriate array matcher. Do not omit genuinely needed fields from a Pact just to make example code shorter.

### 7.1. Reading Each Component

- `@Pact(consumer = "shipping-service")` identifies the **consumer logic**. The provider name is supplied by `@PactTestFor` configuration or the test's metadata source.
- `.given(...)` describes the provider state that provider verification must prepare. It does **not** run order-confirmation logic in the consumer test.
- `.expectsToReceive(...)` names the interaction, typically corresponding to the handler/message type.
- `.withMetadata(...)` describes metadata the consumer depends on.
- `.withContent(...)` sets the example payload with matching rules.
- `.toPact()` builds the contract object from the DSL; the consumer test still needs to execute to produce consumer behavior evidence.

The Message Pact API in Pact JVM has evolved across version lines, notably between earlier message contracts and **asynchronous/synchronous message interactions in Pact V4**. Some methods/annotations/targets may not apply verbatim if the project uses V4 builders. Confirm the DSL supported by your dependency, and do not mix V3-style `MessagePact` with V4 asynchronous message builders in an unconverted example.

### 7.2. How Is a Message Interaction Tested on the Consumer Side?

Consumer tests should genuinely feed the **Pact-generated message** into the application's decoding/handler code. A typical flow:

```text
Pact message interaction is built
  -> test receives sample message content and metadata
  -> test adapter invokes OrderConfirmedHandler.handle(payload, metadata)
  -> handler deserializes OrderConfirmedEvent
  -> assert order ord-42 entered the shipping workflow
  -> Pact file is written when the test/interaction passes
```

Example consumer message-handling code:

```java
final class OrderConfirmedHandler {
    private final ObjectMapper mapper;
    private final ShippingApplicationService shipping;

    OrderConfirmedHandler(
            ObjectMapper mapper,
            ShippingApplicationService shipping) {
        this.mapper = mapper;
        this.shipping = shipping;
    }

    void handle(byte[] payload, Map<String, String> metadata)
            throws IOException {

        if (!"application/json".equals(metadata.get("contentType"))) {
            throw new IllegalArgumentException("Unsupported content type");
        }

        if (!"order.confirmed".equals(metadata.get("eventType"))) {
            return; // Policy of ignoring other event types in this example.
        }

        OrderConfirmedEvent event =
            mapper.readValue(payload, OrderConfirmedEvent.class);

        shipping.createShipmentIfAbsent(
            event.eventId(), event.order().id(),
            event.order().shipping().city()
        );
    }
}
```

This is **illustrative domain code**; record DTOs and `ShippingApplicationService` are defined by the project. In real applications, deciding whether to ignore wrong event types, send to a DLQ, or throw errors must follow agreed policy. Do not place all production routing logic in the Pact DSL; the contract expresses the fields the handler needs, and consumer tests verify the handler can use them.

A valid Pact messaging test should obtain payload/metadata from **that version's Pact message test harness**, then invoke the real handler or adapter, rather than hand-coding JSON completely independent of the contract. How JUnit 5 injects `Message` objects into test methods differs across integrations/versions; check the specific API and never assume an HTTP mock server directly replaces the message test harness.

## 8. How Are Pact JSON Message Contracts and Matching Rules Stored?

A Pact artifact for messaging typically records participant names, message descriptions, contents, metadata, matching rules, and Pact specification metadata. **Conceptual, abbreviated** example:

```json
{
  "consumer": {"name": "shipping-service"},
  "provider": {"name": "orders-service"},
  "messages": [
    {
      "description": "an order confirmed event",
      "providerStates": [
        {"name": "order ord-42 is confirmed"}
      ],
      "contents": {
        "eventId": "evt-8f2d",
        "eventType": "order.confirmed",
        "order": {
          "id": "ord-42",
          "status": "CONFIRMED"
        }
      },
      "metadata": {
        "contentType": "application/json",
        "eventType": "order.confirmed",
        "schemaVersion": "1"
      }
    }
  ]
}
```

This is **not** guaranteed to be valid Pact JSON for every Pact specification. Pact V3/V4 messages have different shapes for interactions/contents/metadata/matchingRules; V4 may use an `interactions` array with asynchronous/synchronous types. When inspecting a real file, read the **specification version metadata** and corresponding `matchingRules`. Sample body JSON **does not fully represent** type/regex matchers if omitted from the illustration.

Importantly, example `eventId=evt-8f2d` may just be sample data while a regex matcher allows other IDs. Do not look at sample contents and assume every producer message must share the same ID. Conversely, `eventType=order.confirmed` and `status=CONFIRMED` may be exact-locked values.

### 8.1. Defining Metadata Matching Intentionally

Depending on Pact JVM and Pact specification, metadata may be declared as a map of concrete values; other integrations/versions support richer metadata matching rules. If code uses map equality, the producer adding a dynamic correlation ID **should not lead to putting a fixed correlation ID into the contract** just to make tests easy to write.

When advanced metadata matchers are needed, verify toolchain support and that provider verification actually compares metadata. If the adapter only returns payload bytes without feeding metadata to the target, the metadata contract may lack verification evidence. That is a **verification adapter** issue, not a reason to drop important metadata from the contract.

## 9. Provider Message Verification: Verifying the Producer Emits the Right Payload and Metadata

On the `orders-service` producer side, the crucial test is not "Did the consumer Pact test generate JSON?" but:

> Given the state "order ord-42 is confirmed", can orders-service's logic generate a message whose content/metadata satisfies the published message Pact?

A Pact JVM provider message verification workflow may use:

- `@Provider("orders-service")` to match the participant name.
- `@PactBroker` to download Pacts from relevant consumer versions.
- `@State("order ord-42 is confirmed")` to prepare fixture/test state.
- `MessageTestTarget` (or the version-supported message target) to verify message content instead of calling an HTTP endpoint.
- `@PactVerifyProvider("an order confirmed event")` to link the message description to the real factory method/creation behavior.
- `@TestTemplate` + `PactVerificationInvocationContextProvider` to execute verification invocations.

Illustrative Java skeleton:

```java
@SpringBootTest
@Provider("orders-service")
@PactBroker
class OrderEventProviderPactTest {

    @Autowired
    OrderRepository orders;

    @Autowired
    OrderEventFactory factory;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @State("order ord-42 is confirmed")
    void confirmedOrder() {
        // Only work with an isolated test database.
        orders.deleteAll();
        orders.save(orderFixture("ord-42", "CONFIRMED"));
    }

    @PactVerifyProvider("an order confirmed event")
    byte[] confirmedOrderMessage() throws Exception {
        // Return bytes created by the application's serializer.
        return factory.confirmedOrderPayload("ord-42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a **skeleton**; it requires imports, helpers, Pact broker config, and version-appropriate dependencies. In particular, if the contract specifies **metadata**, a method returning only `byte[]` does not supply metadata for the verifier to match. Use a mechanism returning **message content along with metadata** or an appropriate provider adapter supported by your Pact JVM version, and verify results actually check the needed keys. Never report "metadata verified" just because payload checks passed.

### 9.1. Why Is Starting Kafka Not Strictly Necessary to Verify Message Contracts?

Pact message provider verification primarily checks the provider's **ability to generate messages** conforming to the contract. Tests can call the factory/serializer the application actually uses and compare the generated content. Broker transport is not required to participate.

Advantages: fast, less flaky, easy to isolate fixtures. Limitation: if test code invokes the factory properly, yet the Kafka producer adapter maps topics/keys/headers wrongly, Pact content tests can still PASS. Hence, add integration tests proving the factory is actually used by the adapter and transport attributes are attached correctly.

### 9.2. Provider State and Deterministic Data

Provider state `order ord-42 is confirmed` should ensure:

1. Order `ord-42` exists in the test database.
2. Its status is `CONFIRMED`.
3. Shipping/items data are suitable for generating the event.
4. Clocks and event ID generators are fixed, or matchers do not lock random data.
5. Each verification can run independently without relying on execution order.
6. No production database, customer PII, or real external messaging credentials are used.

If the producer emits `status=PENDING` because the fixture wasn't updated, that may be a state bug rather than a matcher issue. Fix fixtures/logic before "relaxing" the contract.

## 10. When Metadata Lives in Spring Kafka Headers

In a Spring Kafka application, a listener often receives the body alongside headers/record metadata. Illustrative adapter example:

```java
@KafkaListener(topics = "orders.events.v1")
void onMessage(
        String json,
        @Header(name = "eventType", required = false) String eventType) {

    if (!"order.confirmed".equals(eventType)) {
        return;
    }

    shippingHandler.handleJson(json);
}
```

This snippet intentionally omits operational fields such as consumer group, exception handler, retry, DLQ, and acknowledgment. Header name `eventType` is an **example convention**, not a built-in standard Kafka header. If Pact metadata uses `eventType`, the publisher adapter must map that property to the appropriate Kafka header/representation.

Contract tests and adapter tests operate at different levels:

| Check | Part to test | Appropriate tool/framework |
|---|---|---|
| Consumer reads JSON into DTO | Payload shape/field values | Pact message consumer test |
| Consumer handles `eventType` properly | Metadata + handler behavior | Pact test with metadata adapter, plus unit tests |
| Producer generates valid JSON | Serialization/business event | Pact provider message verification |
| Publisher attaches right Kafka headers | Mapping contract metadata → broker headers | Spring Kafka adapter integration test |
| Topic, key, and partition are right | Routing/ordering semantics | Embedded Kafka/Testcontainers or broker integration |
| Retries and DLQ work | Delivery/operations | Broker integration/end-to-end test |

Some teams use `order.id` as the Kafka key so messages for the same order go to the same partition. This is an important operational policy, yet **is not protected solely by an `order.id` matcher inside JSON**. Test Kafka key generation and partitioner configuration separately.

## 11. Breaking Changes in Payload and Metadata

### 11.1. Usually Non-Breaking Changes

The provider adds a `promotionCode` field to the `order` object that shipping-service does not use. With standard Pact response/message matching, extra keys usually do not fail when fields the consumer needs remain present with the right types; however, shipping's JSON decoder must tolerate new fields if configured strictly.

Example:

```json
{
  "order": {
    "id": "ord-42",
    "status": "CONFIRMED",
    "shipping": {"city": "Da Nang"},
    "promotionCode": "PROMO-A"
  }
}
```

There is no need to add `promotionCode` to the consumer Pact just because the producer added it. If the consumer later uses this field, add the expectation via a new Pact interaction/version.

### 11.2. Potentially Breaking Changes

| Change | Why it can break | Reasonable response |
|---|---|---|
| Delete `order.shipping.city` | Consumer needs city to create shipment | Keep field or migrate consumers via versioned rollout |
| Change `quantity` number to string | Parser/quantity logic depends on integer | Keep old type; if change needed, design new contract |
| Change `order.status=CONFIRMED` to `PAID` in same event | Changes business meaning | Re-examine event semantics; do not blindly relax matcher |
| Change metadata `eventType` to `order.paid` | Consumer may fail to route event properly | Keep alias or coordinated transition |
| Drop `schemaVersion` when consumer uses it to select parser | Loses schema discrimination info | Keep header/attribute or plan versioning change |
| Switch `contentType` JSON to Avro | Consumer decoder no longer fits | Consider topic/event version and consumer migration |
| Change `items` array to object | Shape mismatch | Keep structure or create new message contract |
| Tighten field requirements old consumer doesn't provide | Especially when consumer is also a producer in message flows | Coordinate compatibility in proper producer/consumer direction |

Compatibility depends on more than payload; a metadata change can prevent consumers from recognizing an event even when the body remains identical.

### 11.3. Example Changes Without Contract Changes

Changing `eventId=evt-8f2d` to `evt-901a` in sample Pact data is not necessarily an API behavior change when the matcher only requires a valid format. Avoid generating spurious contract diffs/versions merely due to random event IDs or unstable test timestamps. Use stable fixtures and appropriate matchers.

## 12. Schema Version Management and Safe Rollout Workflow

A producer may emit multiple formats concurrently or evolve a topic via a versioning strategy. What matters is coordinating contract versions with **deployed applications**.

Example migrating from `schemaVersion=1` to `schemaVersion=2`:

1. Identify consumer versions currently using V1, including shipping, analytics, or billing.
2. Design V2 to preserve compatibility or separate events/topics if breaking.
3. Write consumer tests for V2 and publish corresponding Pacts.
4. Producer updates factories/serializers/metadata and verifies relevant Pacts.
5. If V1 is still running in production, continue emitting V1 or use compatible translation during transition.
6. Only stop V1 once deployment data shows no consumers still need V1 and old backlogs/replays have drained.

**Backlogs make messaging different from HTTP.** Even after a new consumer version deploys, the broker may still hold V1 messages. The new consumer must handle remaining old messages or follow explicit migration/retention procedures. Pact Broker tracking application versions aids contract evaluation, yet **does not inherently know all old messages still sitting in a topic**. This is a strategic testing requirement outside Pact content matching.

## 13. Reading Message Match Failures: Knowing Where to Fix

An illustrative report:

```text
Interaction: an order confirmed event
Provider state: order ord-42 is confirmed
Mismatch at: $.contents.order.items[0].quantity
Expected: integer
Actual: "2" (string)
```

Diagnostic steps:

1. Identify **which message interaction** and which provider version are being verified.
2. Locate the exact path: body `order.items[0].quantity`, without confusing it with metadata or Kafka headers.
3. Identify the matcher: integer type or equality?
4. Inspect the real payload created by the producer factory/serializer.
5. Check whether the handler DTO requires an integer.
6. If the API commits to integer, fix the serializer/producer; do not relax the matcher to string.
7. Re-run relevant consumer tests and provider verification, and publish evidence under the right versions.

Classification table:

| Mismatch | Possible cause | Check before fixing |
|---|---|---|
| Missing `order.shipping.city` | Producer omitted field, fixture lacks shipping | Consumer dependency and provider state |
| `quantity` string instead of integer | Serializer changed type | DTO contract, producer serialization |
| Wrong `eventType` value | Producer emitted wrong event or adapter mis-mapped header | Routing and event semantics |
| `contentType` mismatch | Content metadata mapped non-standardly | Header representation and decoder |
| `eventId` differs from sample | Equality matcher too strict or wrong state | Should the ID be dynamic? |
| Empty `items` | Fixture lacks items or wrong cardinality rule | Is empty allowed on confirmed events? |
| Extra field in body | Provider added data | Client decoder and matching mode |
| Provider result missing metadata | Target only returned body bytes | Adapter/message-and-metadata mechanism |
| Pact not found on Broker | Wrong publish/participant/version/selectors | CI metadata, not JSON matchers |

A well-founded fix choice must answer **what the consumer actually depends on**. Do not turn every mismatch into a string/anything matcher, or the contract ceases to detect integration bugs.

## 14. CI/CD: From Pact Message Tests to Broker Evidence

Like HTTP Pact, messaging needs two types of verification:

- **Consumer test:** consumer code receives/decodes/processes the sample contract message.
- **Provider verification:** producer code creates a real message conforming to the content/metadata contract.

Illustrative pipeline:

```mermaid
sequenceDiagram
    participant S as Shipping CI
    participant B as Pact Broker
    participant O as Orders CI
    participant D as Deploy CI
    S->>S: Consumer Pact message tests
    S->>B: Publish Pact + shipping version/branch
    O->>B: Fetch Pacts for relevant versions
    O->>O: Setup @State, generate message, verify payload/metadata
    O->>B: Publish verification + orders version
    D->>B: can-i-deploy for target environment
    B-->>D: Compatibility evidence or missing evidence
```

To make deployment decisions, ensure:

1. Pacts are published by `shipping-service` with an **immutable consumer application version**.
2. Provider `orders-service` uses **the right Pact message interactions** matching consumer versions needing protection.
3. Message provider verification runs on the candidate build to deploy and checks **payload and metadata within contract scope**.
4. Verification results are published under the **immutable provider version**; local test PASSes do not automatically create Broker evidence.
5. `can-i-deploy` is invoked with the participant, version, and target environment; only conclude when data is complete.
6. After successful deployment, record the deployment status so the Broker knows which version is running.

Illustrative command for the provider release gate:

```bash
pact-broker can-i-deploy --pacticipant orders-service --version "$ORDERS_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

This is an example, not a command executed in the lesson. `PACT_BROKER_TOKEN` is a CI secret; never place it in source code, payloads, or logs. Also, for message brokers with retention/backlogs, Pact deployability must be paired with replay/rolling-upgrade tests if multiple schema versions still exist in queues.

## 15. How Do Spring Cloud Contract Message Contracts Differ from Pact?

Spring Cloud Contract (SCC) can write contract DSLs and generate provider tests/stubs; certain integrations support messaging. However, **Pact message contracts** and **SCC messaging DSL** are not the same format or evidence mechanism.

| Aspect | Pact messaging | Spring Cloud Contract messaging |
|---|---|---|
| Common expectation source | Consumer Pact message test | SCC Contract DSL |
| Payload/metadata | Message content and metadata per Pact specification | Contract DSL describing message body, headers, and source/destination per integration |
| Consumer validation | Consumer processes message content supplied by Pact test | Consumer can use generated stubs/message testing workflow as appropriate |
| Provider validation | Message target/producer factory verification with Pact | Generated provider verification tests from DSL |
| Artifacts/versions | Pact JSON and Pact Broker relationships | DSL, generated tests/stubs, and artifact repository |
| Release compatibility matrix | Pact Broker with results/deployment records | Does not automatically populate Pact Broker matrix just because SCC tests PASS |
| Broker delivery semantics | Not covered automatically | Also needs independent transport/integration tests |

An SCC DSL for an output message may describe `body` and `headers`, yet you cannot copy that DSL directly into `MessagePactBuilder` and expect Pact to understand it. When an organization uses both tools, align on the source of truth and metadata/topic/schema mappings to avoid two independent contracts diverging.

## 16. Practical Exercise: Spot Which Contract Is Too Loose

**Scenario A — Unconstrained Metadata:**

The producer can emit `order.confirmed` or `order.cancelled`. The consumer only wants to create a shipment upon receiving `order.confirmed`. Yet the contract states:

```text
metadata.eventType: any string
```

Problem: the producer returning `order.cancelled` still matches type string, so the consumer could process the wrong business event. Decision: **lock `eventType` to exact value `order.confirmed`**, and test that the handler does not create a shipment when receiving other types.

**Scenario B — Overly Tight Timestamp:**

The contract requires `occurredAt = 2026-10-01T10:15:30Z` on every message. The producer generates a real timestamp `2026-10-01T10:15:31Z`, so verification fails. If the consumer only needs a valid timestamp, use a format/regex matcher and parser test. If the event must carry a specific timestamp dictated by a fixed provider state, equality may be right; decide based on semantics.

**Scenario C — Changing Payload Without Changing Metadata Compatibility:**

The producer changes `schemaVersion=1` to `2` while keeping JSON content type; the body renames `order.shipping.city` to `order.deliveryCity`. An older consumer version still reads the old path. This is a breaking change; the new `schemaVersion` metadata **does not automatically make old consumers compatible**. You need a rollout strategy keeping V1, upgrading mappers, or topic/event versioning.

**Scenario D — Pact Passes, Kafka Test Fails:**

The producer factory returns JSON+metadata matching the contract, yet the Kafka adapter publishes to the wrong topic and omits the `eventType` header. Pact provider verification fed from the factory still PASSES. This is an adapter/transport bug. Add producer integration tests checking topic, key, headers, and serialized bytes, without editing payload matchers.

## 17. Checklist for Defining Payload, Metadata, and Matching Rules

- [ ] Correctly identified message **producer** and **consumer**, without reversing them based on HTTP request/response intuition.
- [ ] Interaction descriptions reflect business meaning: `an order confirmed event`, not vague names.
- [ ] Sample data in Pacts are synthetic fixtures, free of tokens or real customer data.
- [ ] Payload contracts describe all fields the consumer actually reads.
- [ ] Objects and arrays have the right shape; distinguish missing, null, and empty.
- [ ] Numbers/integers/strings are locked to the types the consumer relies on, without relying on accidental mapper coercion.
- [ ] Critical business enums/event types use exact value matchers.
- [ ] Timestamps and dynamic IDs use appropriate format/type matchers or justified fixed fixtures.
- [ ] Array matchers express proper cardinality; supplement with tests for ordering/aggregate semantics.
- [ ] Metadata contracts include only attributes the consumer needs for identification/decoding.
- [ ] Metadata names and locations have clear mapping conventions to Kafka/RabbitMQ/CloudEvents.
- [ ] Confirmed that the Pact JVM/specification version supports the intended metadata matchers.
- [ ] Consumer tests actually invoke handlers/deserializers with Pact messages, not just compare hardcoded JSON.
- [ ] Provider verification uses a message target/factory, prepares isolated state, and returns full metadata if contracted.
- [ ] Do not equate provider message PASS with broker publish, delivery, retries, DLQ, or ordering.
- [ ] Breaking payload and metadata changes have rollouts aligned with consumer versions and backlog retention.
- [ ] CI publishes Pacts + verifications under immutable participant versions and manages environments.
- [ ] If using SCC, distinguish SCC headers/body contracts from Pact metadata/payloads.
- [ ] Test suites separately guard broker routing, topic/key/partition, security, and delivery semantics.

## Conclusion

**Payload** specifies what data the consumer receives; **metadata** specifies what kind of message it is and how it is interpreted; **matching rules** define what must stay fixed and what can validly vary. A trustworthy Pact message contract is neither a full JSON snapshot nor a vague schema accepting everything: it accurately describes the consumer's dependencies, pairs matchers with semantics, and is verified on both consumer and producer sides.

In Java/Spring, Pact JVM helps build message interactions and compare producer-generated content; Pact Broker stores results by participant/version to support CI/CD. Tests for Kafka/RabbitMQ routing, ordering, retries, idempotency, and message backlogs retain their own distinct roles. Separating these layers properly catches breaking payload or metadata changes early without creating false confidence about delivery in event-driven systems.

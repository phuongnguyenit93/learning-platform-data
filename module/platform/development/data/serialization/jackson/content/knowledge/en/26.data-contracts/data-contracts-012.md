# Designing Sample Data and Testing Contracts Between Senders and Receivers

In a JSON-based system, senders and receivers are often developed in different modules, services, or timeframes. A sender may serialize a DTO to JSON and send it over HTTP, a message broker, or a file; the receiver parses that JSON into a different DTO for processing. Both sides coordinate correctly only when they share the same data contract.

A test that merely serializes an object and deserializes it back using the same ObjectMapper is not enough to prove contract compatibility. The serializer and deserializer can share the same mistaken assumption and still round-trip cleanly. You need independent sample data representing realistic payloads, and separate tests for both the sender's and receiver's behavior.

In Jackson, you can use ObjectWriter to test the JSON a producer emits, ObjectReader/ObjectMapper to test the JSON a consumer accepts, and JsonNode to compare JSON structures semantically rather than depending on whitespace or property order.

The goal is to build an intentional sample data suite specifying fields, types, nullability, formats, and semantics, then use it to verify both sides: **the sender emits according to contract; the receiver interprets according to contract; changes on one side do not silently break the other.**

## 1. What Is the Data Contract Between Sender and Receiver?

A data contract describes how two components exchange data. For JSON, a contract typically specifies:

- Property names and exact spelling.
- JSON type of each property: object, array, string, number, boolean, or null.
- Required vs. optional fields.
- Meanings of missing fields, explicit null fields, and empty values.
- Date-time formats, timezones, enums, and identifiers.
- Numeric ranges, precision, and scale.
- Subtype/discriminator structure if payloads are polymorphic.
- Policy for unrecognized properties or unsupported values.
- Versioning and backward-compatibility rules.

For example, a service emits order details:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "order-created",
  "occurredAt": "2026-11-12T08:30:00Z",
  "order": {
    "orderId": "ORD-9001",
    "total": 125000.50,
    "currency": "VND",
    "items": [
      {
        "sku": "SKU-01",
        "quantity": 2
      }
    ]
  }
}
~~~

The sender may use an OrderCreatedEvent record to generate JSON. The receiver may use a different DTO, such as IncomingOrderEvent, to read the payload. The two classes do not need to be identical, yet their JSON representation and field semantics must align.

~~~text
Producer DTO
     |
     v
ObjectWriter / ObjectMapper
     |
     v
JSON payload  <---- CONTRACT ---->
     |
     v
ObjectReader / ObjectMapper
     |
     v
Consumer DTO
     |
     v
Validation and business processing
~~~

The contract lives in the exchanged payload and semantics, not in whether two services share the same Java class.

## 2. Why Are Independent Fixtures Necessary?

Sample data (contract fixtures) are JSON payloads stored or constructed deliberately to represent specific exchange scenarios. A fixture can be a file in test resources or a JSON constant in tests.

Example:

~~~text
src/test/resources/contracts/
    order-created-v1.json
    order-created-without-note-v1.json
    order-created-null-customer-v1.json
    order-cancelled-v1.json
    order-created-unknown-field-v1.json
~~~

Independent fixtures help:

- Producers verify their JSON output has the expected shape.
- Consumers verify they can read payloads without depending on producer implementations.
- Services written in different languages share the same example set.
- Regression tests catch unintended schema changes.
- Contract changes are easy to review via diffs on JSON files.
- Payloads representing older API/message versions can be preserved.

If a test builds a payload using the producer DTO and feeds it directly into the consumer DTO, it can miss bugs because both sides get updated together by a change. Fixed JSON fixtures serve as an independent expression of the contract.

### 2.1. Fixtures are not arbitrary production dumps

Never copy real payloads containing personal info, tokens, addresses, or secrets into a repository. Create synthetic data matching real shapes and boundary values without identifying actual users.

Fixtures should be:

- Small, focused on a single behavior.
- Named descriptively after the scenario.
- Easy to read and understand.
- Free of sensitive data.
- Versioned or annotated with metadata when useful.
- Updated alongside intentional contract changes.

Do not stuff every scenario into one giant JSON file. Multiple small fixtures tell you precisely which rule each test guards.

## 3. Designing Sample Data by Scenario

A solid fixture suite covers normal, boundary, and failure cases. You do not need every combination of fields; pick representative examples for every meaningful rule.

| Group | Sample Data | Purpose |
|---|---|---|
| Happy path | Complete, valid payload | Verifies baseline flow |
| Optional field | Optional field omitted | Checks defaults and missing semantics |
| Explicit null | Field set to null | Distinguishes null from missing |
| Empty value | "", [], {} | Checks empty values |
| Boundary | Min/max, large numbers, max valid string lengths | Guards value domains |
| Format | Timestamps, enums, decimals | Guards representations |
| Nested data | Multi-level objects/arrays | Checks nested binding |
| Polymorphism | Multiple subtypes | Checks discriminators |
| Unknown field | Unrecognized new property | Checks schema evolution policy |
| Invalid shape | String instead of number, object instead of array | Checks input error handling |
| Truncated/malformed | Unclosed JSON braces or syntax errors | Checks parser errors |

### 3.1. Each fixture should have one clear purpose

Examples:

- order-created-v1.json: full valid payload.
- order-created-no-note-v1.json: note omitted.
- order-created-null-note-v1.json: note present as null.
- order-created-empty-items-v1.json: items is an empty array.
- order-created-max-total-v1.json: total at the business boundary.
- order-created-unknown-field-v1.json: includes a new field to test tolerant consumers.
- order-created-invalid-quantity-v1.json: quantity has wrong type or invalid value.

Filenames should describe the scenario, not just sample1.json or test-data-final.json.

### 3.2. Not every fixture has to be a happy path

Negative fixtures are valuable because they define contract boundaries. If a consumer must reject string quantities, keep a fixture for that case and test that it errors. If an optional field may be null, keep a dedicated fixture for explicit null.

A good fixture suite does not just show "what valid data looks like"; it also defines "what data must be rejected or interpreted differently".

## 4. Creating Two-Sided DTOs and Protecting Contract Boundaries

In the example, producer and consumer can use different classes.

Sender-side DTOs:

~~~java
public record OutgoingOrderCreated(
    String eventId,
    String eventType,
    Instant occurredAt,
    OutgoingOrder order
) {}

public record OutgoingOrder(
    String orderId,
    BigDecimal total,
    String currency,
    List<OutgoingOrderItem> items
) {}

public record OutgoingOrderItem(
    String sku,
    int quantity
) {}
~~~

Receiver-side DTOs:

~~~java
public record IncomingOrderCreated(
    String eventId,
    String eventType,
    Instant occurredAt,
    IncomingOrder order
) {}

public record IncomingOrder(
    String orderId,
    BigDecimal total,
    String currency,
    List<IncomingOrderItem> items
) {}

public record IncomingOrderItem(
    String sku,
    Integer quantity
) {}
~~~

Differences like int vs. Integer can be internal choices. What matters is ensuring the sender never emits null quantity if the contract mandates an integer, and the receiver does not accidentally convert null into 0.

Even if both sides share a DTO library, contract fixtures and JSON tests are still necessary. Sharing classes does not guarantee matching mapper configs, modules, naming strategies, or dependency versions.

### 4.1. Internal DTOs are not necessarily the public schema

Do not let domain model structural changes alter the JSON contract automatically. Use dedicated DTOs at service boundaries:

~~~text
Domain model
     |
     v
Mapper / assembler
     |
     v
Contract DTO
     |
     v
Jackson ObjectWriter
     |
     v
JSON
~~~

This lets you refactor the domain while keeping payloads stable. It also lets two services use different languages and internal models.

## 5. Configuring Jackson Like Production

Contract tests must use the Jackson configuration the application actually runs. If production configures JavaTimeModule, naming strategies, custom serializers, mix-ins, or coercion policies, a test creating a default ObjectMapper can behave differently.

Example shared setup:

~~~java
public final class ContractJackson {

    private ContractJackson() {}

    public static ObjectMapper createMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
            .build();
    }
}
~~~

This setup is illustrative; projects may need additional modules or features. What matters is obtaining the test mapper from the production configuration, or reusing a shared factory called by both production and tests.

Never spin up a custom mapper inside each test with arbitrary features. Doing so makes tests unrepresentative of the real application.

### 5.1. Using ObjectWriter and ObjectReader

After configuring the mapper, create typed writers and readers per contract:

~~~java
ObjectWriter orderWriter =
    mapper.writerFor(OutgoingOrderCreated.class);

ObjectReader orderReader =
    mapper.readerFor(IncomingOrderCreated.class);
~~~

ObjectWriter and ObjectReader are immutable, reusable configuration objects. They make explicit which source or target type the contract test verifies.

If production uses distinct writers/readers per message type, use those exact instances in contract tests.

## 6. Testing the Sender: JSON Output Must Match the Contract

Sender tests verify that Java objects serialize into JSON with the published properties, types, and semantics.

Example:

~~~java
@Test
void senderProducesOrderCreatedContract() throws Exception {
    OutgoingOrderCreated event = new OutgoingOrderCreated(
        "evt-1001",
        "order-created",
        Instant.parse("2026-11-12T08:30:00Z"),
        new OutgoingOrder(
            "ORD-9001",
            new BigDecimal("125000.50"),
            "VND",
            List.of(new OutgoingOrderItem("SKU-01", 2))
        )
    );

    String json = orderWriter.writeValueAsString(event);
    JsonNode actual = mapper.readTree(json);

    assertEquals("evt-1001", actual.path("event_id").asText());
    assertEquals("order-created", actual.path("event_type").asText());
    assertEquals(
        "2026-11-12T08:30:00Z",
        actual.path("occurred_at").asText()
    );
    assertEquals("ORD-9001", actual.path("order").path("order_id").asText());
    assertEquals(
        new BigDecimal("125000.50"),
        actual.path("order").path("total").decimalValue()
    );
    assertEquals("VND", actual.path("order").path("currency").asText());
    assertEquals(
        2,
        actual.path("order").path("items").get(0).path("quantity").intValue()
    );
}
~~~

This test verifies property names after the naming strategy, timestamp formatting, and decimal value. If the contract forbids a field from appearing, assert its absence.

### 6.1. Comparing JsonNode instead of literal JSON strings

Avoid always writing:

~~~java
assertEquals(expectedJson, actualJson);
~~~

JSON objects are insensitive to property order and whitespace. Two strings can differ textually yet share identical structure and values.

A better approach is parsing both expected and actual into JsonNode:

~~~java
JsonNode expected = mapper.readTree(expectedJson);
JsonNode actual = mapper.readTree(actualJson);

assertEquals(expected, actual);
~~~

JsonNode equality checks structure and values under Jackson's model. For JSON objects, key order does not have to match; for arrays, element order remains significant.

String comparison fits only when byte-level representation is part of the contract—for instance, digital signatures over raw JSON, canonical JSON, or payloads required to match an exact published formatting.

### 6.2. Asserting required fields and forbidden fields

Beyond comparing the whole tree, assert directly:

~~~java
assertTrue(actual.has("event_id"));
assertFalse(actual.has("internal_note"));
assertTrue(actual.path("order").path("items").isArray());
~~~

This makes security or schema rules explicit in tests. Do not assert just one or two fields and ignore the rest of the structure if the payload has many critical fields.

## 7. Testing the Receiver: Independent Fixtures Must Deserialize Correctly

Consumer tests should read independent JSON fixtures rather than generating JSON from sender DTOs inside the same test.

Example fixture file:

~~~json
{
  "event_id": "evt-1001",
  "event_type": "order-created",
  "occurred_at": "2026-11-12T08:30:00Z",
  "order": {
    "order_id": "ORD-9001",
    "total": 125000.50,
    "currency": "VND",
    "items": [
      {
        "sku": "SKU-01",
        "quantity": 2
      }
    ]
  }
}
~~~

Test:

~~~java
@Test
void receiverReadsPublishedOrderCreatedFixture() throws Exception {
    String json = readFixture("contracts/order-created-v1.json");

    IncomingOrderCreated event = orderReader.readValue(json);

    assertEquals("evt-1001", event.eventId());
    assertEquals("order-created", event.eventType());
    assertEquals(
        Instant.parse("2026-11-12T08:30:00Z"),
        event.occurredAt()
    );
    assertEquals("ORD-9001", event.order().orderId());
    assertEquals(new BigDecimal("125000.50"), event.order().total());
    assertEquals(2, event.order().items().get(0).quantity());
}
~~~

Fixtures can come from contract specifications or previously published producer samples and be kept fixed in the consumer repository. Thus, tests do not depend on the sender's Java classes or serializer implementation.

### 7.1. Fixtures should reflect payloads on the wire

If a message broker adds envelopes, headers, or metadata outside the JSON body, decide whether the test covers the body or the full message. Do not mix transport metadata into body fixtures if the receiver never sees those fields.

Similarly, if HTTP carries content-type or version headers, verify them in separate integration/contract tests. JSON fixtures verify only the body.

## 8. Round-Trip Tests Are Useful but Insufficient

A round-trip test usually looks like:

~~~java
OutgoingOrderCreated source = sampleEvent();

String json = mapper.writeValueAsString(source);

IncomingOrderCreated restored =
    mapper.readValue(json, IncomingOrderCreated.class);

assertEquals(expected, restored);
~~~

While useful, this test has blind spots:

- Sender and receiver can share the same wrong naming strategy.
- Serializer and deserializer can share the same misunderstanding of a field.
- Both sides can change together to a new schema incompatible with older consumers.
- A field might be dropped on output and never checked on input.
- Real JSON sent by another service can differ from test-generated payloads.

Therefore, use three test layers:

1. Sender test: sender DTO → JSON → assert contract.
2. Receiver test: independent JSON fixture → receiver DTO → assert semantics.
3. Compatibility test: JSON produced by released producer versions → current consumer reads it.

Round-trips can supplement two-way mapping checks, yet never replace independent fixtures and tests.

## 9. Designing Fixtures for Missing, Null, and Empty

A common source of bugs is confusing absent fields with null or empty values.

Suppose a payload has an optional note field:

~~~json
{
  "order_id": "ORD-9001",
  "note": null,
  "tags": []
}
~~~

Different states:

| JSON | Possible Meaning |
|---|---|
| No note | Producer did not supply note |
| "note": null | Producer supplied explicit null |
| "note": "" | Note is an empty string |
| "tags": [] | Tag list exists with zero elements |
| "metadata": {} | Empty metadata object exists |

Depending on the contract, missing and null can carry distinct semantics, especially in PATCH requests or update events.

Create separate fixtures:

~~~text
order-no-note-v1.json
order-null-note-v1.json
order-empty-note-v1.json
order-empty-tags-v1.json
~~~

Receiver test:

~~~java
@Test
void distinguishesMissingAndExplicitNull() throws Exception {
    JsonNode missing = mapper.readTree(
        readFixture("contracts/order-no-note-v1.json")
    );

    JsonNode explicitNull = mapper.readTree(
        readFixture("contracts/order-null-note-v1.json")
    );

    assertFalse(missing.has("note"));
    assertTrue(explicitNull.has("note"));
    assertTrue(explicitNull.path("note").isNull());
}
~~~

If the Java DTO cannot preserve this distinction, use JsonNode, a presence wrapper, or a custom deserializer as required. Tests must verify the semantics the service actually uses, not just that deserialization succeeds.

## 10. Sample Data for Numbers and Precision

Numeric fields need boundary fixtures rather than only simple round numbers.

Example amount:

~~~json
{
  "amount": 0.10,
  "quantity": 2147483647
}
~~~

Cases to test:

- Integers at target type min/max.
- Values just outside range.
- Decimals with trailing zeros such as 0.10.
- Decimals exceeding allowed scale.
- Exponent notation if allowed by contract.
- Integers larger than 2^53 - 1 if JavaScript clients participate.
- Negative numbers if allowed by domain.
- Zero and negative zero if meaningful to the system.

Use BigDecimal in DTOs when exact decimal preservation is required:

~~~java
public record PaymentAmount(BigDecimal amount) {}
~~~

Do not use double for money just because JSON numbers can bind to double. Fixtures should assert decimal value and scale if scale is part of the contract.

For integer fields, test both JSON numbers and numeric strings if policy requires rejecting string coercion. A test with only valid numbers does not prove the consumer rejects mistyped payloads.

## 11. Sample Data for Dates, Times, and Timezones

Dates and times frequently drift due to formats and timezones. Contracts must specify:

- Whether the field is a date or timestamp.
- Whether timestamps carry offsets/timezones.
- Whether timestamps normalize to UTC or retain original offsets.
- Precision to seconds, milliseconds, or nanoseconds.
- Whether numeric timestamps are accepted.
- Whether timezone-less local date-times are accepted.

Example:

~~~json
{
  "created_at": "2026-11-12T08:30:00Z",
  "business_date": "2026-11-12"
}
~~~

Fixtures should include at least:

- A UTC timestamp.
- A timestamp with a non-UTC offset if permitted by contract.
- Month/year boundary dates.
- A leap day if the field is a date.
- Malformed formats.
- A timestamp lacking timezone if the contract requires offsets.

Test:

~~~java
assertEquals(
    Instant.parse("2026-11-12T08:30:00Z"),
    event.createdAt()
);
~~~

Use Instant for absolute points in time, OffsetDateTime when offsets must be preserved, and LocalDate for calendar dates without times. Never convert a local date into an Instant without a contract-defined timezone.

## 12. Enums and Unknown Values

Java enums usually represent a finite value list:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

Valid fixture:

~~~json
{
  "status": "PAID"
}
~~~

When a producer adds REFUNDED, an older consumer may fail deserialization if enums are strict. Choose a policy:

- Reject unknown enums.
- Map to UNKNOWN if the domain defines a fallback value.
- Retain the raw string for forwarding or controlled logging.
- Use a custom deserializer when aliases or legacy codes exist.

If using @JsonValue so enums emit custom codes, fixtures must contain the actual JSON wire code, not necessarily the Java constant name.

Tests should cover both known and unknown values:

~~~java
@Test
void rejectsUnknownStatusWhenContractIsStrict() {
    assertThrows(JsonProcessingException.class, () ->
        mapper.readValue(
            "{\"status\":\"REFUNDED\"}",
            OrderStatusRequest.class
        )
    );
}
~~~

If the contract permits UNKNOWN, tests must verify proper fallback and ensure the service performs no risky actions on an unrecognized status.

## 13. Polymorphism and Discriminators in Fixtures

If one field can hold multiple subtypes, fixtures must include a sample payload for each variant.

~~~json
{
  "event_type": "order-created",
  "event_id": "evt-1",
  "order_id": "ORD-1"
}
~~~

~~~json
{
  "event_type": "order-cancelled",
  "event_id": "evt-2",
  "order_id": "ORD-2",
  "reason": "CUSTOMER_REQUEST"
}
~~~

Receiver test:

~~~java
OrderEvent event = mapper.readValue(json, OrderEvent.class);

assertInstanceOf(OrderCreatedEvent.class, event);
~~~

Test each subtype individually. Add fixtures for:

- Missing discriminator.
- Null discriminator.
- Unknown discriminator.
- Discriminator with wrong type.
- Payload missing a subtype-required field.
- Subtype-specific field with wrong type.

Use stable logical type IDs like order-created rather than Java package/class names. Fixtures protect those type IDs as part of the public contract.

## 14. Unknown Properties and Schema Evolution

When producers add new fields, older consumers may encounter unrecognized properties. Policy depends on Jackson configuration and integration needs.

If consumers should tolerate extra fields, configure:

~~~java
ObjectMapper tolerantMapper = JsonMapper.builder()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

If consumers must be strict to catch producer schema errors, keep failure enabled or run dedicated schema validation.

No single policy fits every service:

| Scenario | Suitable Policy |
|---|---|
| Forward-compatible events where new fields have no effect | Tolerant of unknown fields |
| Financial commands or workflow actions | Stricter to avoid ignoring semantics |
| Consumers storing and forwarding payloads | Preserve unknown fields via JsonNode/extension map |
| Internal DTOs with fixed schemas | Strict to catch drift |
| Explicitly versioned public APIs | Per version and compatibility rules |

Unknown-field fixtures should assert desired behavior. If consumers ignore new fields, tests must prove known fields still read cleanly. If consumers preserve extension data, tests must assert no data is lost.

Do not disable FAIL_ON_UNKNOWN_PROPERTIES globally just to make one fixture pass. Configure it according to contract boundaries and compatibility rationale.

## 15. Checking Structure with JsonNode

JsonNode works well for asserting JSON contracts without coupling to DTO implementations.

Example fixture helper:

~~~java
static JsonNode readJson(ObjectMapper mapper, String json)
        throws JsonProcessingException {
    return mapper.readTree(json);
}
~~~

Full structural comparison:

~~~java
JsonNode expected = mapper.readTree(expectedJson);
JsonNode actual = mapper.readTree(actualJson);

assertEquals(expected, actual);
~~~

Field checks:

~~~java
assertTrue(actual.path("order").isObject());
assertTrue(actual.path("order").path("items").isArray());
assertTrue(actual.path("order").path("total").isNumber());
~~~

Checking forbidden fields:

~~~java
assertFalse(actual.has("password"));
assertFalse(actual.path("order").has("internal_cost"));
~~~

Checking missing and null:

~~~java
assertFalse(actual.has("note"));
assertTrue(actual.has("optional_code"));
assertTrue(actual.path("optional_code").isNull());
~~~

JsonNode assertions focus tests on the JSON contract, while DTO assertions test the semantics the receiver relies on. Both complement each other.

## 16. Testing Errors with Invalid Fixtures

Negative fixtures establish which payloads must be rejected. Store them separately:

~~~text
contracts/invalid/
    quantity-as-string.json
    amount-overflow.json
    timestamp-without-offset.json
    unknown-event-type.json
    malformed-json.json
~~~

Example type-mismatch test:

~~~java
@Test
void rejectsStringQuantityWhenIntegerTokenIsRequired() {
    String json = """
        {
          "quantity": "two"
        }
        """;

    assertThrows(JsonProcessingException.class, () ->
        strictMapper.readValue(json, IncomingItem.class)
    );
}
~~~

Overflow test:

~~~java
@Test
void rejectsQuantityOutsideIntegerRange() {
    String json = """
        {
          "quantity": 2147483648
        }
        """;

    assertThrows(JsonProcessingException.class, () ->
        strictMapper.readValue(json, IncomingItem.class)
    );
}
~~~

Malformed JSON test:

~~~java
@Test
void rejectsTruncatedPayload() {
    String json = """
        {
          "event_id": "evt-1",
          "order": {
            "order_id": "ORD-1"
        """;

    assertThrows(JsonProcessingException.class, () ->
        mapper.readValue(json, IncomingOrderCreated.class)
    );
}
~~~

Do not assert Jackson's exact error message strings if wording can change across versions. Assert the exception category or map errors into stable application errors.

## 17. Directory Layout for Fixtures and Tests

One way to organize:

~~~text
src/test/
  java/
    com/example/contracts/
      SenderContractTest.java
      ReceiverContractTest.java
      ContractFixtureSupport.java
      OrderContractTest.java
  resources/
    contracts/
      order/
        v1/
          order-created.json
          order-created-no-note.json
          order-created-null-note.json
          order-created-empty-items.json
          order-cancelled.json
        invalid/
          quantity-as-string.json
          quantity-overflow.json
          unknown-event-type.json
~~~

In repositories with multiple producers/consumers, fixtures can live in a shared contracts directory or a dedicated contract artifact module. Even then, consumer tests should load fixtures as independent artifacts rather than generating fixtures at test time from the producer DTO under test.

### 17.1. Fixture-reading helper

~~~java
static String readFixture(String resourcePath) throws IOException {
    try (InputStream input =
             ContractFixtureSupport.class.getResourceAsStream(
                 "/" + resourcePath
             )) {

        if (input == null) {
            throw new FileNotFoundException(resourcePath);
        }

        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
~~~

On Java versions lacking InputStream.readAllBytes(), use ByteArrayOutputStream or a suitable utility. Helpers should report the exact fixture name when not found.

### 17.2. Avoid helpers that obscure test intent

Helpers reduce boilerplate, yet test names must still make clear which contract is protected. Avoid building an overly complex test framework where readers cannot tell which fixture is being deserialized or what assertions are performed.

## 18. Consumer-Driven Contracts and Provider Verification

In multi-service architectures, consumer-driven contract testing can complement Jackson fixture tests.

Concept:

1. Consumers describe the requests/responses or messages they require.
2. Providers verify that their actual implementation meets those expectations.
3. Contracts are versioned and run in CI before deployment.

Tools like Pact manage contracts between consumers and providers over HTTP or message interactions. Jackson fixture tests remain valuable for verifying JSON-level serialization/deserialization; service-level contract testing also verifies endpoints, status codes, headers, routing, or message envelopes.

The two layers do not replace each other:

| Test Type | What It Verifies |
|---|---|
| Jackson serialization test | Sender DTO produces exact JSON |
| Jackson deserialization test | Receiver DTO reads exact JSON |
| Fixture compatibility test | Previous-version payloads remain understood |
| JSON Schema validation | Payloads conform to published schema |
| Consumer-driven contract | Provider satisfies actual consumer expectations |
| End-to-end integration test | Components interact over real or near-real infrastructure |

You do not need Pact in every module. For a single service with a small contract, fixture tests may suffice. When multiple teams release independently, contract verification catches breaking changes earlier.

## 19. JSON Schema and Contract Testing

JSON Schema can describe JSON structure independently of Java:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["event_id", "event_type", "occurred_at", "order"],
  "properties": {
    "event_id": {
      "type": "string"
    },
    "event_type": {
      "const": "order-created"
    },
    "occurred_at": {
      "type": "string",
      "format": "date-time"
    },
    "order": {
      "type": "object",
      "required": ["order_id", "total", "currency", "items"],
      "properties": {
        "order_id": {"type": "string"},
        "total": {"type": "number", "minimum": 0},
        "currency": {"type": "string", "minLength": 3, "maxLength": 3},
        "items": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["sku", "quantity"],
            "properties": {
              "sku": {"type": "string"},
              "quantity": {"type": "integer", "minimum": 1}
            }
          }
        }
      }
    }
  }
}
~~~

Schemas can validate both sender output and input fixtures. However, JSON Schema format/date-time validation depends on the validator and its configuration; not every validator checks formats automatically unless format assertions are enabled.

Schemas also do not replace Java semantics tests. For instance, a schema confirms total is a number, yet cannot tell whether a service uses BigDecimal instead of double to preserve precision.

When using schemas:

- Store schemas by version.
- Validate fixtures and producer outputs.
- Specify additionalProperties true/false.
- Define required, nullable, and defaults explicitly.
- Test business constraints that schemas cannot express.
- Keep schemas synchronized with DTOs/mappers via tests rather than assuming they match.

## 20. Compatibility Matrix Across Producer and Consumer Versions

When services release independently, track which versions must remain compatible with one another.

Example:

| Producer Payload | Consumer v1 | Consumer v2 |
|---|---|---|
| Producer v1 | Must read | Must read if history is supported |
| Producer v2 | Depends on backward-compatibility policy | Must read |
| Producer v3 | May require a new version | Per support policy |

Changes can be categorized:

| JSON Change | Common Risk |
|---|---|
| Adding optional field | Usually compatible if consumers ignore unknown fields |
| Adding required field | Can break older producers/consumers |
| Renaming field | Breaking change unless aliases are kept |
| Changing number to string | Changes JSON type, usually breaking |
| Changing enum code | Older consumers may reject |
| Changing timestamp format/timezone semantics | Can shift interpreted instant |
| Removing field | Consumers relying on it will fail |
| Changing discriminator | Consumers may fail to resolve subtype |
| Replacing null with missing | Can change PATCH/event semantics |

Do not judge compatibility solely by whether DTOs compile. Test old-version fixture payloads with new consumers and new producer payloads with supported consumers.

### 20.1. Retaining old fixtures as regression contracts

When v2 is released, do not delete v1 fixtures if consumers still need to read old messages from queues or archives.

Example:

~~~text
contracts/
  order/
    v1/
      order-created.json
    v2/
      order-created.json
~~~

Consumers can test against both fixtures. When discontinuing v1 support, delete them as an explicit versioning decision and update the supported versions list.

## 21. Property Aliases and Migration

When renaming a property, you may need to accept the old name during transition.

Example receiver:

~~~java
public record IncomingOrder(
    @JsonAlias("orderNumber")
    String orderId
) {}
~~~

JsonAlias accepts the old name during deserialization; serialized names still follow the primary property—e.g. orderId or the naming-strategy result.

You can test both fixtures:

~~~java
@Test
void acceptsLegacyPropertyName() throws Exception {
    IncomingOrder order = mapper.readValue(
        "{\"orderNumber\":\"ORD-1\"}",
        IncomingOrder.class
    );

    assertEquals("ORD-1", order.orderId());
}
~~~

Aliases are a migration tool. Do not retain unused aliases indefinitely; they clutter schemas and can hide un-upgraded producers.

If both old and new names must be sent during a transition phase, define explicitly which side emits which name and when aliases will be removed.

## 22. Testing at HTTP or Message Broker Boundaries

Jackson unit tests verify body mapping. When payloads travel over HTTP or brokers, transport metadata also exists:

- Content-Type and charset.
- HTTP status codes.
- Version headers or correlation IDs.
- Message keys and partitions.
- Content encoding.
- Retry/dead-letter behavior.
- Envelopes and routing keys.

For example, with Spring MVC, use MockMvc to submit JSON fixtures to endpoints and assert status/body. With WebClient or message listeners, test adapters at the integration level.

Do not cram transport concerns into Jackson unit tests. Layer your tests:

~~~text
Jackson unit test
    - JSON shape
    - type binding
    - null/coercion
          |
          v
Adapter contract test
    - HTTP headers/status
    - message envelope
    - routing
          |
          v
Integration test
    - broker/server
    - retry
    - end-to-end flow
~~~

If a receiver uses @RequestBody, test with the actual ObjectMapper/HttpMessageConverter configured by Spring. Testing a raw mapper when production converters use different settings can miss discrepancies.

## 23. Testing Producers and Consumers Across Two Repositories

When producer and consumer reside in separate repositories, share contract fixtures via one of these approaches:

- A dedicated contract repository holding JSON fixtures and schemas.
- An internally published versioned package/module.
- A Git submodule or controlled synchronization mechanism.
- Copying fixtures with explicit source/version tracking into the consumer repository.

Never let consumers auto-generate fixtures from the producer library during test execution when the goal is independent verification. If the producer library changes, fixtures change with it and can hide breaking changes.

A sound workflow:

1. Producer updates DTO/serializer.
2. Sender contract test generates JSON output and compares against fixtures/schemas.
3. New fixtures are reviewed as contract changes.
4. Consumers run tests against both new fixtures and still-supported legacy fixtures.
5. CI checks compatibility before release.
6. After deployment, monitor deserialization errors and actual payload versions.

When multiple consumers exist, clarify who approves schema changes and who signs off on backward compatibility.

## 24. Naming and Managing Sample Data

A fixture should have a clear enough name and context for anyone to see why it exists.

Example:

| Fixture Name | Meaning |
|---|---|
| order-created-v1.json | Standard valid v1 payload |
| order-created-no-note-v1.json | Optional note omitted |
| order-created-null-note-v1.json | Note explicit null |
| order-created-empty-items-v1.json | Empty items list |
| order-created-large-total-v1.json | Decimal at large boundary |
| order-created-unknown-field-v1.json | Consumer receives a new field |
| order-cancelled-v1.json | Cancelled subtype |
| invalid-quantity-string.json | Wrong JSON type |
| invalid-quantity-overflow.json | Exceeds int range |
| invalid-timestamp.json | Invalid date-time format |

You can add a short README inside the contracts directory explaining versions, owners, and fixture provenance. However, JSON fixtures should be self-contained and require no external files to parse.

Do not name fixtures after implementations such as mapper-test-3.json. Names should describe contract behavior.

## 25. Comprehensive Example Test Suite

A test class can cleanly separate sender and receiver:

~~~java
class OrderContractTest {

    private final ObjectMapper mapper = ContractJackson.createMapper();

    @Test
    void senderOutputMatchesPublishedFixture() throws Exception {
        OutgoingOrderCreated event = sampleOutgoingEvent();

        String actualJson = mapper
            .writerFor(OutgoingOrderCreated.class)
            .writeValueAsString(event);

        JsonNode expected = mapper.readTree(
            readFixture("contracts/order/v1/order-created.json")
        );

        JsonNode actual = mapper.readTree(actualJson);

        assertEquals(expected, actual);
    }

    @Test
    void receiverReadsPublishedFixture() throws Exception {
        String json = readFixture(
            "contracts/order/v1/order-created.json"
        );

        IncomingOrderCreated event = mapper.readValue(
            json,
            IncomingOrderCreated.class
        );

        assertEquals("evt-1001", event.eventId());
        assertEquals("ORD-9001", event.order().orderId());
        assertEquals(
            new BigDecimal("125000.50"),
            event.order().total()
        );
    }

    @Test
    void receiverRejectsInvalidQuantityType() {
        String json = """
            {
              "order_id": "ORD-9001",
              "quantity": "two"
            }
            """;

        assertThrows(JsonProcessingException.class, () ->
            mapper.readValue(json, IncomingItem.class)
        );
    }
}
~~~

In real projects, sender and receiver often live in separate modules so both tests do not need to sit in the same class. The example merely illustrates the logical structure.

### 25.1. Preventing accidental overwrites of test fixtures

If a test generates expected JSON from the same object it is serializing, it is no longer an independent fixture. Keep expected payloads as reviewed files or literals and update them only when the contract changes intentionally.

Never automatically overwrite expected fixtures when tests fail. Read the diff, determine whether the change is breaking, and only then update them.

## 26. Testing with Production Mapper Configuration

A common pitfall is creating a fresh ObjectMapper in tests:

~~~java
ObjectMapper mapper = new ObjectMapper();
~~~

while production uses a mapper with JavaTimeModule, custom serializers, naming strategies, or coercion policies registered.

When that happens:

- Tests may fail even though production works.
- Tests may pass while production fails.
- Timestamps and enum representations may differ.
- Unknown property and null handling may differ.
- Custom modules are never activated in tests.

Use the same factory/configuration method or inject the ObjectMapper/ObjectReader/ObjectWriter configured by the application.

If sender and receiver have different mapper policies, that is completely normal; each side must test with its own real configuration. Do not force both mappers to be identical when the contract only requires compatible JSON.

## 27. Separating Schema Tests from Business Validation Tests

A payload can be valid JSON schema yet fail business rules.

Example:

~~~json
{
  "quantity": 2,
  "unit_price": 100,
  "total": 999999
}
~~~

Every field has the right type and lies within range, yet total does not equal quantity times unit_price.

Separate:

- Serialization contract: sender emits right names/types/shape.
- Deserialization contract: receiver binds fields accurately.
- Structural validation: requiredness, types, formats, ranges.
- Business validation: totals, state transitions, ownership.
- Integration behavior: transactions, retries, persistence.

Lumping everything into one large test makes it hard to see whether a failure came from JSON mapping or business logic.

## 28. Common Pitfalls When Designing Contract Tests

| Pitfall | Consequence | Fix |
|---|---|---|
| Testing only round-trips with one mapper | Both serializer and deserializer can share bugs and still pass | Test sender and receiver independently |
| Generating fixtures from producer DTO per test | Fixtures shift alongside implementation | Keep fixed, reviewed JSON fixtures |
| Comparing raw JSON strings verbatim | Fails on whitespace/key ordering differences | Parse to JsonNode and compare |
| Using only one happy-path fixture | Misses null, missing, boundary, and invalid shapes | Create fixtures per semantic case |
| Using default mapper in tests | Diverges from production configuration | Reuse the production mapper factory |
| Sharing Java DTOs across every service | Internal refactors drag contracts along | Separate contract DTOs or verify wire JSON |
| Ignoring unknown-property policies | Producers adding fields can break consumers | Test tolerant/strict policies intentionally |
| Dropping old fixtures | Loses backward-compatibility checks | Retain payloads for supported versions |
| Asserting only a few fields | Sensitive fields or structural defects slip through | Compare whole trees and assert forbidden fields |
| Putting production data in fixtures | Leaks PII or secrets | Use synthetic data |
| Skipping numeric and date-time tests | Precision loss or timezone drift | Include boundary and format fixtures |
| Skipping subtype tests | New discriminators break consumers | Include fixtures per subtype and unknown types |
| Blindly updating expected files on failures | Legitimizes breaking changes | Review diffs and decide versioning |
| Testing only mappers, not adapters | Header/envelope/routing bugs go undetected | Add adapter contract tests |

## 29. Workflow for Building and Maintaining Contract Tests

1. Identify the producer, consumer, transport, and which JSON bodies belong to the contract.
2. List fields, JSON types, required/optional status, nullability, formats, and ranges.
3. Create dedicated contract DTOs if the domain model evolves independently of the wire schema.
4. Create synthetic fixtures for happy path, optional/null/empty, boundaries, subtypes, and errors.
5. Save fixtures with descriptive, versioned names.
6. Use the sender's actual ObjectMapper/ObjectWriter to test JSON output.
7. Compare output against fixtures/schemas using JsonNode or an appropriate validator.
8. Run independent fixtures through the receiver's ObjectReader/mapper.
9. Assert both DTO semantics and critical JSON fields.
10. Test coercion, unknown properties, enums, date/time, numeric precision, and polymorphism.
11. Keep older-version fixtures as long as consumers still support them.
12. Run compatibility tests in CI whenever DTOs, annotations, mapper configs, or schemas change.
13. Review every fixture diff like an API/message contract change.
14. Add adapter/integration tests for HTTP headers, broker envelopes, and routing as needed.
15. Never update fixtures merely to make tests green; confirm whether the change is approved.

## 30. Principles to Maintain

- The contract lives in JSON payloads and semantics, not necessarily in shared Java classes.
- Sample data must be independent of the implementation under test.
- Each fixture should guard one concrete scenario.
- Use synthetic data; never commit PII or secrets to repositories.
- Test sender output and receiver input separately.
- Round-trips are supplementary tests, not substitutes for independent fixtures.
- Compare JsonNode trees to avoid depending on whitespace and object key order.
- Use production-equivalent mapper configurations on each side.
- Test missing, explicit null, empty, boundaries, and invalid shapes.
- Keep versioned fixtures to protect backward compatibility.
- Define clear rules for unknown properties, enums, and new subtypes.
- Distinguish JSON binding from schema validation and business validation.
- Verify transport metadata when it forms part of the contract.
- Review fixture diffs just like API reviews.
- Never auto-update expected payloads when tests fail.

Designing sample data and contract tests keeps senders and receivers working reliably together even when they use different DTOs, mappers, or languages. Independent JSON fixtures define what payloads should actually look like; sender tests verify output; receiver tests verify input; compatibility tests guard supported versions. When sample data covers happy paths, missing/null cases, boundaries, formats, and errors, changes in Jackson configuration or DTOs are caught before reaching integration environments.

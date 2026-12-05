# Data types in payloads

The payload is the data consumers receive when an application event is serialized across an application boundary. When an event only runs within a single Java process, the producer and listener can see the exact same object. When an event is stored, sent through a broker, or read by an application written in another language, both sides share only a serialized data contract.

Therefore, data types in the payload must be chosen based on business meaning, wire format representability, and contract lifespan. A Java type convenient in the domain model is not necessarily suitable for publishing externally. A good payload must be readable, independent of the producer's internal structure, preserve precision, and be able to evolve without causing existing consumers to misprocess it.

In Spring Modulith, events marked for externalization go through the application's integration and data conversion mechanisms. The target identifier determines routing; the serializer and transport configuration decide how the payload is represented on the wire. Do not assume every adapter or receiving system uses the same serialization defaults.

## 1. Choose types by contract, not by internal entity

An event contract describes a business event that occurred. The payload should contain only the data consumers need to understand the event and fulfill their responsibilities.

For example, when an order is paid, consumers may need the event ID, order ID, amount, currency, and payment timestamp. Consumers do not need the entire Order entity, JPA relationships, lazy proxies, persistence state, or fields meant only for internal UI rendering.

| Data need | Usually suitable wire type | Example |
|---|---|---|
| Unique identifier | String with published format | UUID |
| Countable quantity | Integer with explicit bounds | itemCount |
| Money or exact decimal value | Conventional decimal string or format-supported decimal | total = "125000.50" |
| Absolute point in time | ISO-8601/RFC 3339 string with timezone or UTC | occurredAt |
| Business calendar date | Date string YYYY-MM-DD | deliveryDate |
| Categorical value | Stable string code | paymentMethod |
| Ordered list | Array | items |
| Small binary data | Base64 or agreed binary format | documentDigest |
| Fixed-schema attribute set | Object with explicit field names | address |

Field names, data types, units of measurement, value ranges, and meanings of each field must be documented in the contract. Merely stating that total is a number is insufficient: consumers also need to know which currency unit the amount uses, whether tax is included, and which rounding rules apply.

An example payload:

~~~json
{
  "eventId": "7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120",
  "eventType": "orders.order-paid",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T10:15:30Z",
  "payload": {
    "orderId": "ORD-2026-00421",
    "total": "125000.50",
    "currency": "VND",
    "paymentMethod": "BANK_TRANSFER",
    "itemCount": 2
  }
}
~~~

This is an illustrative JSON convention. An organization may use a different envelope, metadata, and serializer, as long as it is published clearly so every consumer interprets it the same way.

## 2. Integers and decimal numbers

Integers fit counts, quantities, sequence numbers, or bounded counters. Determine the value range before choosing a type such as int32 or int64. JavaScript consumers typically represent numbers as IEEE-754 doubles and only guarantee exact precision for integers up to 2^53 - 1. A long larger than that limit can be rounded when passing through a JavaScript consumer.

If a value can exceed consumer safe bounds, serialize it as an integer string with documented parsing rules, or use a format with explicit 64-bit integer support. Do not convert every number into a string arbitrarily, as that sacrifices schema validation and natural arithmetic on the consumer side.

### Money and decimals

In Java, BigDecimal is usually the right choice for monetary calculations because it preserves decimal values at the declared precision. However, JSON has no guaranteed exact decimal type across all languages. A JSON number like 125000.50 can be parsed by a consumer into a binary floating-point number.

If financial accuracy is mandatory and consumers may use different languages or libraries, representing decimals as strings is generally safer:

~~~json
{
  "total": "125000.50",
  "currency": "VND"
}
~~~

The contract should specify that decimal strings use a period as the decimal separator, no thousands separators, how negative numbers are represented, allowed scale, and how trailing zeros are handled. Consumers parse the string into a decimal or equivalent exact money type before calculating.

If an organization chooses JSON numbers, clearly specify precision and scale limits and require consumer libraries not to convert values into imprecise floating-point numbers. Never use float or double for monetary amounts simply because they serialize conveniently.

Also distinguish monetary amounts from quantities. Unit prices, taxes, exchange rates, and totals may have different scales. Do not assume every decimal has two decimal places.

## 3. Dates, times, and timezones

Time is a common source of bugs when events cross multiple systems and geographic regions. Payloads must distinguish absolute instants from local dates or times.

| Meaning | Suggested Java type | Example representation |
|---|---|---|
| Instant when an event actually occurred | Instant | 2026-11-25T10:15:30Z |
| Birth date, delivery date, accounting date | LocalDate | 2026-11-25 |
| Local time without attached timezone | LocalDateTime | 2026-11-25T17:15:30 |
| Instant with a specific offset | OffsetDateTime | 2026-11-25T17:15:30+07:00 |
| Schedule by geographic region | LocalDateTime with ZoneId | 2026-11-25T17:15:30 and Asia/Ho_Chi_Minh |

For an event describing something that happened, Instant is usually suitable because it represents an absolute point in time. Serialize it as an ISO-8601 string in UTC with the Z suffix. Consumers can convert it to their own display timezone.

LocalDate fits when business logic only cares about a calendar date, such as a due date or delivery date. Do not convert a calendar date into an Instant at midnight UTC, as that can shift the date when a consumer displays it in another timezone.

LocalDateTime carries no offset or zone. If you use it for an appointment or future scheduled execution time, send a ZoneId such as Asia/Ho_Chi_Minh alongside it. Sending only 2026-11-25T17:15:30 leaves consumers elsewhere unable to tell which region's time it is.

Do not use numeric timestamps unless the contract specifies the unit. The value 1795601730 could be epoch seconds, whereas 1795601730000 could be epoch milliseconds. ISO-8601 strings are easier for humans and validation tools to read, though producers and consumers must still agree on precision, timezone, and leap-second handling according to the chosen system standard.

## 4. UUIDs, business codes, and identifier types

UUIDs should be serialized as standard strings, such as 7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120. Do not send internal UUID objects or depend on how a particular Java library serializes that object.

Business codes like order numbers, invoice numbers, or customer codes should be strings if they can contain letters, leading zeros, separators, or formatting rules. Do not turn the code ORD-00042 into the number 42 and lose leading zeros.

Do not confuse identifiers with measurements. orderId is an identifier; itemCount is a quantity. Identifiers should not be added, subtracted, or compared numerically just because they currently look like numbers.

An event typically needs two kinds of identifiers:

- An Event ID identifying a single occurrence in the business domain, preserved across replays.
- A Business ID identifying the related entity, such as orderId or paymentId.

Consumers can use the event ID to prevent duplicate processing and the business ID to look up or update corresponding data. Do not generate a new event ID on every retry, as doing so prevents consumers from recognizing duplicate deliveries.

## 5. Enums and categorical values

Java enums are convenient for domain models, but you should not serialize ordinals. Ordinals depend on declaration order. Inserting a value in the middle of an enum can cause old consumers to misinterpret the received integer.

Example of what not to send:

~~~json
{
  "paymentMethod": 2
}
~~~

Send meaningful and stable string codes instead:

~~~json
{
  "paymentMethod": "BANK_TRANSFER"
}
~~~

Enum names are also part of the contract when sent directly. Renaming BANK_TRANSFER to BANK can break consumers. If different display names are needed, decouple stable contract codes from UI labels.

When a consumer encounters an unknown enum code, the handling must be defined. For purely descriptive fields, the consumer may store the unknown value or fall back to an UNKNOWN branch. For fields driving business logic, the consumer should reject cleanly and route the message into error handling rather than silently picking a dangerous default behavior.

If multiple systems share a code catalog, document valid codes, meanings, deprecation/sunset dates, and compatibility rules.

## 6. Booleans, nulls, and absent fields

Booleans should represent a question with exactly two clear states. If business logic has three states such as approved, rejected, and undecided, do not compress them into a boolean and let each consumer interpret null in its own way.

Distinguish between:

| Representation | Possible meaning | What must be specified |
|---|---|---|
| Field with value false | Explicitly determined to be false | Must not be interpreted as missing data |
| Field with value null | Value absent or unknown | Specify whether null is valid |
| Omitted field | Producer did not send the field | Whether consumer uses default or keeps old state |
| Empty field | String or collection present with zero elements | Distinguish from null and absent |

In an immutable event like OrderPaid, an omitted field is usually a contract error if that field is required. In a partial update event, an omitted field may mean no change. The two cases require separate schemas and semantics.

Java Optional is useful in some internal APIs, but it is rarely a wire type to publish. Explicitly model nullable fields, optional fields, or discriminated structures. Do not let each serializer decide independently whether Optional.empty() becomes null, an empty array, or an omitted field.

For update payloads, consider explicit operations such as SET, CLEAR, or UNCHANGED if consumers must distinguish those three behaviors. Do not overload null with multiple meanings.

## 7. Collections, maps, and nested objects

Lists serialize to arrays and preserve order. Use Lists when element order matters, such as line items or workflow steps. Sets usually do not guarantee order; if consumers need deterministic ordering, convert to a List and define sorting criteria before serialization.

Maps suit dynamic sets of string-keyed attributes, but avoid using Map<String, Object> as the primary payload of business events. The Object type weakens the schema, forcing consumers to guess types at runtime and surfacing errors only when real data arrives.

For fixed field sets, use an object or DTO with an explicit schema:

~~~json
{
  "shippingAddress": {
    "recipient": "Nguyen Van A",
    "provinceCode": "79",
    "districtCode": "001",
    "addressLine": "12 Example Street"
  }
}
~~~

Nested objects should have bounded depth and clear responsibility. Do not serialize entire entity object graphs because they may contain circular references, lazy proxies, unnecessary relationships, or private data.

For large collections, re-evaluate event boundaries. An event should generally announce an occurrence and carry just enough data for consumers to process it. If a payload contains hundreds of thousands of records or large files, consider splitting into batched events or storing documents in object storage and sending an access-controlled reference.

## 8. Binary types and specialized data

JSON has no native byte array type. A byte[] is commonly represented as Base64. This is convenient for small binary data, though it increases payload size and reduces readability.

Do not embed large files, images, PDFs, or bulky binary content into events if the broker imposes message size limits. Instead, store the content in object storage and send the object key, checksum, media type, size, and necessary reference details. Consumers should verify access permissions and reference expiration.

For specialized data such as addresses, units of measurement, coordinates, or exchange rates, publish both values and semantics:

- Measurements require units, such as milliseconds, kilograms, or meters.
- Exchange rates require conversion direction and effective timestamp.
- Coordinates require longitude/latitude order and coordinate reference system conventions.
- Languages require explicit locale tags such as vi-VN or en-US.
- Percentages must clarify whether 0.15 or 15 is used.

Do not rely on field names alone for consumers to guess units.

## 9. DTOs and how to serialize in Java

Event payloads should use immutable DTOs, often Java records. A DTO is the contract for consumers; domain entities remain owned by the publishing module.

Example:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaidPayload(
    UUID eventId,
    String orderNumber,
    BigDecimal total,
    String currency,
    Instant occurredAt,
    PaymentMethodCode paymentMethod
) {}

public enum PaymentMethodCode {
    BANK_TRANSFER,
    CARD,
    CASH
}
~~~

If JSON is the wire format, publish serialization rules for BigDecimal and enums as described above. For cross-language financial precision requirements, the DTO can use String for total and validate the decimal string at producer/consumer boundaries. For example:

~~~java
public record OrderPaidPayload(
    UUID eventId,
    String orderNumber,
    String total,
    String currency,
    Instant occurredAt,
    String paymentMethod
) {}
~~~

The producer should map the domain model to an explicit DTO:

~~~java
OrderPaidPayload toPayload(Order order, Payment payment) {
    return new OrderPaidPayload(
        payment.eventId(),
        order.getOrderNumber(),
        payment.amount().toPlainString(),
        payment.currency(),
        payment.confirmedAt(),
        payment.method().externalCode()
    );
}
~~~

This mapping creates a control point to strip internal fields and normalize timestamps, currency, and enum codes. Never serialize entities directly just because Jackson can invoke their getters.

When using Jackson, standardize Java Time modules, date formatting, naming strategies, null handling, enums, and unknown fields. Spring Boot can provide a managed ObjectMapper configuration; inspect the actual mapper used by the externalization adapter. An ObjectMapper constructed ad hoc in tests may behave differently from the runtime mapper.

Do not rely on property order in JSON. Consumers must read by field name. If using Avro, Protobuf, or another schema-based format, publish the schema and corresponding version management workflow rather than applying JSON-specific assumptions.

## 10. Avoiding Java native serialization and class metadata

Java native serialization ties payloads to Java's object representation mechanism and often creates tight coupling between producer and consumer class versions. It is also unsuitable for consumers written in other languages and poses security risks when deserializing untrusted data.

Do not send Java class names or type metadata for consumers to instantiate arbitrary classes. For polymorphic payloads, use a contract-defined discriminator:

~~~json
{
  "notificationType": "EMAIL",
  "recipient": "user@example.test",
  "templateCode": "ORDER_PAID"
}
~~~

Consumers validate notificationType against an allowlist of supported types and explicitly handle unknown types. Do not enable broad polymorphic deserialization for broker data without proper allowlists and controls.

Serialization should enforce size limits, depth limits, and input validation. Never treat a deserialized payload as trustworthy simply because the message arrived from an internal broker. Consumers still need to validate required fields, value domains, formats, authorization, and business invariants.

## 11. Schema evolution and consumer compatibility

Events can live in brokers, dead-letter queues, backups, or replay systems longer than the lifespan of a single application version. Thus, schemas must be designed for reading historical data.

Helpful principles:

- Add new fields as optional or with published defaults so old consumers can ignore them.
- Never change the data type or meaning of an existing field within the same schema version if doing so breaks compatibility.
- Never reuse an old field name for a new meaning.
- When removing a field, announce a deprecation period and verify whether any consumers still rely on it.
- Keep event type and event ID stable across retries.
- Provide transformation rules or support reading old schemas when replaying backlogged messages.

For example, the initial version has only order ID and total:

~~~json
{
  "schemaVersion": 1,
  "orderId": "ORD-42",
  "total": "125000.50"
}
~~~

A later version can add currency if old consumers can ignore the new field:

~~~json
{
  "schemaVersion": 2,
  "orderId": "ORD-42",
  "total": "125000.50",
  "currency": "VND"
}
~~~

If old consumers need currency to interpret total accurately, currency is effectively required from a business standpoint. In that case, you cannot rely merely on the parser ignoring unknown fields; deploy compatible consumers first before emitting the new schema, or publish a new event type/version.

A schema registry or contract tests can verify compatibility before deployment. However, tools do not replace business decisions regarding field meaning and support windows for historical data.

## 12. Testing serialization at the boundary

Unit tests for mappers verify domain-to-DTO mapping. However, you need actual serialization tests using the exact serializer, configuration, and wire format that the integration uses at runtime.

Scenarios to test:

- UUIDs are written and read back in the right format.
- Instants preserve exact timestamps and agreed timezones.
- LocalDates do not shift dates when crossing timezones.
- Decimals preserve precision and scale per contract.
- Enums are written as stable codes, not ordinals.
- Nulls, omitted fields, and empty collections have clear semantics.
- Consumers tolerate new fields they can ignore.
- Old payloads remain readable throughout the schema support window.
- Missing or malformed data is rejected in a controlled manner.
- Oversized or overly deep payloads are blocked by configured limits.

A Jackson JSON test example verifying DTO round-trip:

~~~java
@Test
void serializesEventPayloadWithStableValues() throws Exception {
    var payload = new OrderPaidPayload(
        UUID.fromString("7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120"),
        "ORD-42",
        new BigDecimal("125000.50"),
        "VND",
        Instant.parse("2026-11-25T10:15:30Z"),
        PaymentMethodCode.BANK_TRANSFER
    );

    String json = objectMapper.writeValueAsString(payload);
    OrderPaidPayload restored =
        objectMapper.readValue(json, OrderPaidPayload.class);

    assertThat(restored.eventId()).isEqualTo(payload.eventId());
    assertThat(restored.total()).isEqualByComparingTo(payload.total());
    assertThat(restored.occurredAt()).isEqualTo(payload.occurredAt());
}
~~~

This test verifies round-trip behavior in a Java configuration. It does not prove consumers in other languages read the same payload accurately. For shared contracts, store sample payloads and test them with each consumer's parser or contract tests.

## 13. Common mistakes when choosing payload types

**Serializing JPA entities directly.** Payloads may include unnecessary relationships, proxies, circular references, and persistence details. Map to a dedicated DTO instead.

**Using double for money.** Some decimals cannot be represented accurately in binary floating point. Choose exact decimals or conventional decimal strings.

**Sending timestamps without units or timezone.** Consumers may confuse seconds with milliseconds or interpret times in another timezone. Use ISO-8601 Instants or specify unit and timezone explicitly.

**Sending enum ordinals.** Adding or reordering enum constants alters the meaning of transmitted numbers. Use stable string codes.

**Using Map<String, Object> for every event.** The contract becomes ambiguous and type errors surface only at runtime. Define DTOs and schemas with explicit fields.

**Equating null with omitted fields.** Consumers may confuse unknown, cleared value, and unchanged. Specify each state separately.

**Renaming or reusing fields without versioning.** Old consumers may parse successfully yet misunderstand the business logic. Manage schemas and transition periods.

**Allowing arbitrary class deserialization.** This introduces security risks and couples payloads to Java. Use wire formats and discriminators defined in the contract.

## Conclusion

Data types in payloads are part of the integration contract. UUIDs, business codes, timestamps, decimals, enums, collections, and nullable values need stable representations, published units, and documented semantics. Immutable DTOs separate the contract from internal entities; serializers and transport configurations must be verified directly at the application boundary.

When data types are chosen according to business needs and consumer capabilities, events can be read accurately across languages, versions, and messaging systems. Managing schemas, idempotency, and sample payloads ensures consumers continue processing safely when events are retained long-term or replayed later.

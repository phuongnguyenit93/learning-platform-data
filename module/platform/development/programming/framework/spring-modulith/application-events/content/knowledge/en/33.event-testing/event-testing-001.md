# Testing Event Payloads

An event payload is the data published through an application event or serialized to be sent to another module, broker, or application. The payload is part of the integration contract: the producer decides what data is sent, the data types, and the meaning of each field; the consumer relies on that contract to deserialize it and perform business logic.

A good payload test needs to verify multiple layers. Mapping must transfer domain data accurately to the published DTO; the serializer must produce a stable wire format; the consumer must be able to read the payload according to the agreed schema; missing or invalid data must be handled in a controlled manner; and schema changes must remain compatible with active consumers.

In Spring Modulith, application events enable modules to communicate through business contracts, and the Event Publication Registry tracks publications to listeners. Testing event payloads must verify the content that actually crosses that boundary. Checking only that a publisher was called or a listener ran is not enough to prove the payload is correct.

## 1. What does payload testing protect?

An event can be published successfully and still cause failures on the consumer side if the payload has the wrong type, wrong semantics, or missing required fields. For example, the producer sends the total amount as a floating-point number while the consumer requires an exact decimal; the producer renames an enum; a timestamp loses its timezone; or an internal entity is accidentally serialized along with relationships that should not be published.

Key testing objectives:

| Objective | Question to answer |
|---|---|
| Mapping | Are domain values transferred accurately to the event DTO? |
| Serialization | Does the payload match the published wire format and data types? |
| Deserialization | Can the consumer read sample payloads and preserve the values? |
| Validation | Are required fields, value ranges, and invariants validated? |
| Contract compatibility | Can old consumers continue reading new payloads? Are old payloads still supported? |
| Metadata | Are event ID, type, version, occurredAt, and correlation ID accurate? |
| Error handling | Are invalid payloads rejected, quarantined, or dead-lettered according to policy? |
| Data minimization | Does the payload exclude internal fields or out-of-scope sensitive data? |

You should test across multiple boundaries rather than bundling everything into one large test. Unit tests for mapping run fast and make failures easy to pinpoint; serialization tests check the wire format; contract tests protect the producer-consumer relationship; and integration tests verify the actual Spring configuration and transport.

## 2. Separating domain events from published payloads

The domain model and the published payload have different lifecycles. Entities may change alongside database structure, whereas an event contract needs to stay stable so independent consumers can read both new messages and messages still sitting in the broker.

Example of a domain event and a published DTO:

~~~java
public record OrderPaid(
    UUID eventId,
    UUID orderId,
    BigDecimal total,
    String currency,
    Instant occurredAt
) {}

public record OrderPaidPayload(
    String eventId,
    String orderNumber,
    String total,
    String currency,
    Instant occurredAt,
    int schemaVersion
) {}
~~~

In this example, the payload uses a string for total to preserve exact decimal precision when consumers in other languages read JSON. The event ID is converted to a UUID string; timestamps use Instant so they serialize with an explicit timezone format.

Mapper that converts the domain event to the payload:

~~~java
@Component
class OrderPaidPayloadMapper {

    OrderPaidPayload map(OrderPaid event, String orderNumber) {
        return new OrderPaidPayload(
            event.eventId().toString(),
            orderNumber,
            event.total().toPlainString(),
            event.currency(),
            event.occurredAt(),
            1
        );
    }
}
~~~

The mapper should be an intentional place to normalize values, filter fields, and set the version. Do not serialize a JPA entity directly just because Jackson can read its getters. Entities can pull in lazy relationships, circular references, internal fields, or persistence schema changes that do not belong to the integration contract.

## 3. Unit tests for mapping

Mapping tests verify that each field is transferred accurately without altering business semantics. Tests should use data capable of catching bugs such as leading zeros in order codes, decimals with multiple digits, UTC timestamps, and stable enum codes.

Example:

~~~java
class OrderPaidPayloadMapperTest {

    private final OrderPaidPayloadMapper mapper =
        new OrderPaidPayloadMapper();

    @Test
    void mapsDomainEventToPublishedPayload() {
        var event = new OrderPaid(
            UUID.fromString("7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120"),
            UUID.fromString("8a4d3e2f-5b6c-4d7e-9f10-123456789abc"),
            new BigDecimal("125000.50"),
            "VND",
            Instant.parse("2026-11-25T10:15:30Z")
        );

        var payload = mapper.map(event, "ORD-00042");

        assertThat(payload.eventId())
            .isEqualTo("7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120");
        assertThat(payload.orderNumber()).isEqualTo("ORD-00042");
        assertThat(payload.total()).isEqualTo("125000.50");
        assertThat(payload.currency()).isEqualTo("VND");
        assertThat(payload.occurredAt()).isEqualTo(event.occurredAt());
        assertThat(payload.schemaVersion()).isEqualTo(1);
    }
}
~~~

Tests check both values and representation. For money, compare decimal strings if the contract requires preserving scale; if the domain only cares about numeric value, you can compare using BigDecimal according to business rules. For identifiers, verify that the string is preserved intact, including leading zeros and separator characters.

There should be tests proving the payload does not contain unpublished fields. However, checking the exact list of fields should be updated intentionally when the schema changes. The goal is to prevent leaking internal data, not to lock down every compatible contract extension.

## 4. Testing JSON serialization

Correct mapping does not guarantee the serializer produces a valid payload. Serialization tests must use the same ObjectMapper or actual serializer configuration that the application uses at runtime, including the Java Time module, naming strategy, enum policy, null handling, and custom serializers.

Spring Boot supports slice tests with @JsonTest and JacksonTester. Example:

~~~java
@JsonTest
class OrderPaidPayloadJsonTest {

    @Autowired
    JacksonTester<OrderPaidPayload> json;

    @Test
    void writesStableWireValues() throws Exception {
        var payload = new OrderPaidPayload(
            "7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120",
            "ORD-00042",
            "125000.50",
            "VND",
            Instant.parse("2026-11-25T10:15:30Z"),
            1
        );

        var content = json.write(payload);

        assertThat(content)
            .extractingJsonPathStringValue("$.eventId")
            .isEqualTo("7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120");

        assertThat(content)
            .extractingJsonPathStringValue("$.total")
            .isEqualTo("125000.50");

        assertThat(content)
            .extractingJsonPathStringValue("$.occurredAt")
            .isEqualTo("2026-11-25T10:15:30Z");
    }
}
~~~

The assertions above check JSON values by path without depending on property order or whitespace. This is usually what needs to be protected in a contract. Avoid comparing the entire JSON as a raw string if field order, escaping, or whitespace formatting is not part of the contract.

If the contract requires ISO-8601 timestamps in UTC, verify the exact Z suffix and time precision. If the contract allows offsets, verify that the parsed value represents the equivalent instant and follows the published convention.

## 5. Testing deserialization and round-trip

The consumer must be able to read the payload according to the contract. Deserialization tests should use sample JSON independent of the object serialized in the same test. If you only serialize and then deserialize the same object, both producer and consumer could share the same bug while the test still passes.

Example of reading a sample payload:

~~~java
@JsonTest
class OrderPaidPayloadReadTest {

    @Autowired
    JacksonTester<OrderPaidPayload> json;

    @Test
    void readsPublishedPayloadSample() throws Exception {
        String sample = """
            {
              "eventId": "7d6b0d85-8a2e-4d2c-9c2d-2c4b7b1a9120",
              "orderNumber": "ORD-00042",
              "total": "125000.50",
              "currency": "VND",
              "occurredAt": "2026-11-25T10:15:30Z",
              "schemaVersion": 1
            }
            """;

        OrderPaidPayload payload = json.parseObject(sample);

        assertThat(payload.orderNumber()).isEqualTo("ORD-00042");
        assertThat(payload.total()).isEqualTo("125000.50");
        assertThat(payload.currency()).isEqualTo("VND");
        assertThat(payload.occurredAt())
            .isEqualTo(Instant.parse("2026-11-25T10:15:30Z"));
        assertThat(payload.schemaVersion()).isEqualTo(1);
    }
}
~~~

Round-trip tests are useful for verifying the serializer and deserializer of the same application, but they do not replace tests that read published fixtures. You should keep representative sample payloads for each schema version and verify that the consumer can read them.

For consumers written in other languages, run the contract fixtures through that consumer's parser or contract tests. A Java round-trip only proves that the Java configuration understands the data it produces itself.

## 6. Testing risky data types

A payload can parse successfully and still be wrong from a business perspective. Focus on types that easily lose information when crossing the wire format.

| Data type | Test cases to include | Bugs to catch |
|---|---|---|
| UUID | Standard UUID and malformed strings | Lost identifier or misparsing |
| Business code | Strings with leading zeros, letters, and delimiters | Accidental conversion to number |
| Decimal/money | Different scales, large numbers, negative numbers per rules | Precision loss or rounding errors |
| Instant | UTC, offsets, timestamp precision | Lost timezone or shifted point in time |
| LocalDate | Dates across different timezones | Unintended date shift |
| Enum | Known codes and new unknown codes | Ordinal dependency or uncontrolled failure |
| Boolean/null | false, null, missing field | Confusing unknown state with false |
| Collection | Empty, single element, multiple elements | Lost ordering or lost elements |
| Large integers | Values near consumer limits | Overflow or precision loss |

For example, with decimals, tests must verify that the string "125000.50" retains two decimal places if scale is part of the contract. With enums, tests must prove the serializer sends a stable code such as BANK_TRANSFER rather than ordinal 0 or 1.

With timestamps, distinguish between an absolute point in time and a calendar date. Instant fits a moment that occurred; LocalDate fits a business date. Do not convert LocalDate to Instant at midnight UTC if the consumer needs to preserve the calendar date.

## 7. Testing payload validation

Successful deserialization does not mean the payload is valid. The consumer must check required fields, value ranges, and business invariants before performing side effects.

Example DTO with validation constraints:

~~~java
public record OrderPaidPayload(
    @NotBlank String eventId,
    @NotBlank String orderNumber,
    @NotBlank String total,
    @Pattern(regexp = "[A-Z]{3}") String currency,
    @NotNull Instant occurredAt,
    @Positive int schemaVersion
) {}
~~~

Jakarta Bean Validation can be used to verify this:

~~~java
class OrderPaidPayloadValidationTest {

    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void rejectsPayloadWithMissingRequiredValues() {
        var payload = new OrderPaidPayload(
            "",
            "",
            "not-a-decimal",
            "vnd",
            null,
            0
        );

        var violations = validator.validate(payload);

        assertThat(violations)
            .extracting(v -> v.getPropertyPath().toString())
            .contains(
                "eventId",
                "orderNumber",
                "currency",
                "occurredAt",
                "schemaVersion"
            );
    }
}
~~~

The example above illustrates basic constraints; the total string still needs decimal validation via a parser or custom constraint because NotBlank does not verify numeric syntax. After parsing, check scale, value range, currency, and cross-field relationships according to business rules.

Do not assume Jackson automatically invokes Bean Validation during deserialization. Invoke Validator explicitly at the message-receiving boundary or use an integration component whose behavior has been tested. If a payload is invalid, the consumer must reject or quarantine it according to policy rather than continuing with default values.

## 8. Testing missing, extra, and incompatible payloads

Schemas evolve over time. Consumers need defined behavior when encountering new fields, missing fields, or unknown enum values.

Scenarios to test:

- Required field is missing.
- Optional field is absent.
- Field has a null value.
- Payload contains a new field unknown to an older consumer.
- Enum has a new code.
- schemaVersion is unsupported.
- Field changes data type or changes semantics.
- Malformed JSON payload or wrong content type.

Do not ignore every unknown field by default. For backward-compatible extension fields, ignoring may be the right policy; for discriminators or business-control fields, unknown values may need quarantine. Configure Jackson and validation according to the specific contract, then test that behavior.

A compatibility test can use a v2 payload with an added optional field to verify that a v1 consumer still reads the existing fields. Conversely, if a v2 payload changes total from a decimal string to an object or changes the meaning of currency, tests should verify that old consumers reject it or the producer emits a new event version according to the migration plan.

## 9. Golden payloads and contract fixtures

Golden payloads are representative JSON samples of the contract stored alongside tests or in a versioned contract repository. They help verify producers and consumers across releases.

A fixture suite may include:

- Valid payloads for the current schema.
- Valid payloads for older schemas still within the support window.
- Payloads with newly added optional fields.
- Payloads with boundary values for decimals, timestamps, and collections.
- Invalid payloads to verify validation and dead-letter policies.

Tests should parse fixtures and assert important fields by JSON path or deserialized DTO. Avoid overly brittle snapshots tied to property order, whitespace, or serializer details outside the contract.

When a fixture changes, review it like an API change: which fields were added, removed, or reinterpreted; which consumers are affected; whether the schema version must be bumped; and how long old payloads remain supported.

Do not update golden files automatically just to make tests pass. A fixture change must reflect an intentional contract decision, not an accidental consequence of a new serializer.

## 10. Testing schema evolution and backward compatibility

Events often remain in brokers, dead-letter queues, backups, or replay systems longer than a single application release lifecycle. New consumers may need to read old payloads; new producers may send payloads containing fields unknown to old consumers.

Common compatibility rules:

| Change | Impact | Testing |
|---|---|---|
| Add optional field | Usually compatible if consumers ignore unknown fields | Old consumer reads new payload |
| Add required field | Can break old consumers or old payloads | Check defaults/migration |
| Remove field | Can break consumers using that field | New consumer reads old payload |
| Change field type | Usually a breaking change | Check parser and schema version |
| Change field semantics | Dangerous even if parsing still succeeds | Semantic tests and new version |
| Add enum code | May cause old consumers to reject | Test unknown enum policy |
| Rename event type | May prevent routing or handlers from matching | Contract and routing tests |

If using JSON Schema, Avro, or Protobuf, validate schemas with the corresponding tooling and configure compatibility modes. With JSON without a schema registry, manage schemas using versioned files and contract tests. Either way, tests must verify both syntax and data semantics.

Do not bump schemaVersion for every field addition if the organization has chosen a non-version-bumping compatibility policy. Conversely, do not keep the same version when semantics or structure change in a breaking way. Versioning rules should be documented in the contract.

## 11. Testing event metadata and headers

The payload body is not the only component consumers rely on. Messages may carry metadata in an envelope or broker headers.

Values typically needing verification:

- Event ID remains stable across retries and replays.
- Event type matches the contract name.
- Schema version is correct.
- occurredAt uses UTC or the specified format.
- Correlation ID is propagated across related steps.
- Content type is correct, for example application/json.
- Producer identity or source if required by the contract.
- Routing key or destination matches the event type.

If the same metadata appears in both headers and body, there must be a single source-of-truth rule. Do not let a header report event type OrderPaid while the body says OrderCancelled.

In broker integration tests, receive the message from a test queue and verify both body and headers. A test that only checks whether a publish method was called does not prove the broker received the actual payload bytes or headers.

## 12. Testing at the Spring Modulith boundary

Spring Modulith organizes modules and application events around module boundaries. You can test mappers and serializers independently, then test listener integration or externalization in the application context.

Testing levels:

1. **Mapper unit test:** domain event is converted accurately to the payload.
2. **Serialization test:** DTO is written into the correct JSON or wire format.
3. **Deserialization test:** consumer reads sample payloads and validates them properly.
4. **Module integration test:** modules publish and receive application events through the real application configuration.
5. **Broker integration test:** externalization adapter sends the right message body, headers, and destination.
6. **Contract test:** independent consumer reads sample payloads published by the producer.

Spring Modulith provides module testing tools, yet a passing module test alone does not prove JSON payloads are compatible with external consumers. Test the exact boundary each test is meant to protect.

For externalized events, use a test broker or compatible environment to publish events and read the messages back. Verify the serializer, content type, target mapping, and actual headers. If the adapter sends asynchronously, wait for the message condition using a synchronization mechanism with a timeout rather than arbitrary sleeps.

## 13. Testing invalid payloads and failure paths

Invalid payloads can originate from an old producer version, external sources, tampered messages, or serialization bugs. Consumers need deterministic behavior instead of throwing uncontrolled exceptions or silently skipping them.

Cases to test:

- Malformed JSON.
- Missing event ID or event type.
- Unsupported schemaVersion.
- Unparseable decimal or out-of-range value.
- Incorrectly formatted timestamp.
- Unknown enum code.
- Payload exceeding size limits.
- Disallowed sensitive fields appearing.
- Mapping failure before sending to the broker.
- Consumer validation failure after receiving the message.

Tests must verify that messages are rejected, retried, or dead-lettered according to policy. Unrecoverable data errors generally should not be retried infinitely. If sent to quarantine, verify that the quarantined record includes the event ID, failure reason, and investigation/replay capability.

Do not catch an exception and return normally when the payload has not been processed and no durable quarantine decision has been made. That behavior can cause the publication or message to be marked complete while data is lost.

## 14. Testing payload minimization and security

A payload is data leaving a module or process, so tests should enforce the principle of publishing only the fields consumers actually need.

Checks to include:

- Do not serialize passwords, access tokens, or credentials.
- Do not send entities containing entire customer profiles.
- Do not include internal fields such as database keys or audit metadata outside the contract.
- Do not log full payloads if they contain sensitive information.
- Fields requiring pseudonymization or masking are properly processed.
- Consumers do not receive fields beyond their authorized scope.

A test can serialize the DTO and verify that forbidden fields do not appear anywhere in the JSON tree. Check both nested objects and metadata/headers, as sensitive data can leak in either location.

If one consumer needs additional data, consider a separate event contract or an approved projection. Do not add sensitive data to a shared payload just to make one consumer more convenient.

## 15. Minimum test suite for an event

For the OrderPaid event, the following test suite can serve as a starting point:

| Group | Test case | Expectation |
|---|---|---|
| Mapping | Domain event to DTO | ID, order number, amount, currency, timestamp are accurate |
| Serialization | DTO to JSON | Fields and wire types match the contract |
| Deserialization | JSON fixture to DTO | Consumer can read the payload |
| Decimal | Value 125000.50 | No loss of scale/precision per convention |
| Time | UTC Instant | Preserves exact point in time |
| Enum | Payment method code | Uses stable code, not ordinal |
| Validation | Missing event ID | Rejected |
| Compatibility | Old and new payloads | Read according to versioning policy |
| Metadata | Headers and envelope | Event type, content type, correlation are accurate |
| Security | Secret fields | Do not appear |
| Error path | Malformed JSON | Retry/quarantine/DLQ per policy |
| Broker | Publish then consume | Body, headers, destination are exact |

You do not need a single test covering everything. Splitting tests by responsibility makes it easier to pinpoint whether the mapper, serializer, schema, consumer, or broker adapter caused a failure.

## 16. Common mistakes when testing event payloads

**Only checking that the publisher was called.** That does not prove the payload is correct. Assert the DTO, serialized body, and metadata.

**Only testing round-trip with the same ObjectMapper.** Producer and consumer may share the same wrong representation. Use independent fixtures and contract tests.

**Comparing JSON by literal string.** Tests become brittle due to whitespace or field order. Assert by JSON path or parse into a tree unless canonical JSON is part of the contract.

**Directly serializing JPA entities.** Tests can accidentally lock the contract to persistence structures. Use dedicated published DTOs.

**Neglecting decimals and timestamps.** Payloads may still parse while corrupting monetary amounts or points in time. Use boundary data and assert exact representations.

**Not testing missing fields or new enums.** Consumers may crash when receiving valid messages from newer producer versions. Define unknown-field and unknown-enum policies.

**Automatically updating golden fixtures when tests fail.** This can hide breaking contract changes. Every fixture change must be reviewed.

**Testing only within the module and skipping the broker.** Module tests do not prove the adapter sends the right wire format. Include integration tests at the externalization boundary when the application uses a broker.

**Ignoring sensitive data.** Payloads may be functionally correct while exposing unnecessary fields. Check field allowlists and metadata.

## Conclusion

Testing event payloads must protect mapping, serialization, deserialization, validation, and schema compatibility. Unit tests verify that domain events convert accurately to DTOs; serialization tests confirm the wire format; fixtures and contract tests protect consumers across versions; and integration tests verify payloads along with actual headers crossing Spring Modulith and broker boundaries.

When tests use boundary data, independent fixtures, unique contract versions, and also verify error paths, producers can evolve internally without causing consumers to misinterpret events. This forms the foundation for modules and integrated systems to communicate reliably through application events.

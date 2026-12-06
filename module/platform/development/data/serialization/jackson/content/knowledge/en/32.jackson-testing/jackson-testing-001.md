# Designing Test Fixtures for Independent Read and Write Testing

Testing Jackson requires test fixtures to verify two separate contracts: how external data is read into Java objects, and how Java objects are written to an external format. These two directions are related, but they should not depend on the same round-trip execution.

A test that only serializes an object and deserializes it back using the same `ObjectMapper` can pass even when both directions are wrong. For example, the mapper might write a property name as `user_name` while the contract requires `userName`; because the same mapper also reads `user_name`, the round-trip still passes. Independent tests require input and output fixtures defined from the contract or an external reference source.

Good fixture design helps catch renamed properties, wrong numeric types, missing fields, null handling issues, collection ordering bugs, polymorphism defects, custom serializer issues, and mapper configuration changes. This lesson covers how to organize separate fixtures for deserialization and serialization, how to select representative values, how to compare output by format semantics, and how to maintain fixtures across versions.

## 1. Two Test Directions Require Two Expected Data Sources

Jackson typically performs two conversion directions:

~~~text
Read / Deserialize
Wire data  ---------------------->  Java object
             ObjectMapper.readValue(...)

Write / Serialize
Java object --------------------->  Wire data
             ObjectMapper.writeValue(...)
~~~

For independent testing:

~~~text
Known input fixture
          |
          v
      ObjectMapper
          |
          v
     Java object
          |
          v
      Assertions

Independently constructed Java object
          |
          v
      ObjectMapper
          |
          v
    Actual wire output
          |
          v
Compare against canonical output fixture
~~~

**Read tests** start from a pre-prepared JSON/XML/binary document. The test verifies whether the Java object has the expected values, types, null states, and nested structure.

**Write tests** start from an independently constructed Java object. The test verifies whether the output has the expected field names, wire types, structure, null policy, date/time format, and serialization rules.

Do not generate expected fixtures by calling the same mapper under test within the test itself. Using the mapper to produce expected output only proves that the mapper is consistent with itself.

## 2. Why Round-Trip Testing Alone Is Not Enough

A basic round-trip test:

~~~java
String json = mapper.writeValueAsString(user);
User restored = mapper.readValue(json, User.class);
assertEquals(user, restored);
~~~

This test is useful for checking certain internal properties, but it can miss contract bugs.

Consider this class:

~~~java
public class User {
    @JsonProperty("user_name")
    private String name;
}
~~~

If the actual contract requires `userName`, the mapper still writes `user_name` and reads `user_name` back successfully. The round-trip does not detect the wrong field name.

Other bugs can also be masked:

- The serializer and deserializer both use the same wrong naming strategy.
- The serializer writes an enum by ordinal and the deserializer reads that ordinal back, while the contract requires the enum name.
- The serializer rounds a `BigDecimal` and the deserializer reads back the rounded value.
- Both directions ignore an important property.
- The date serializer and deserializer both use an incorrect timezone, while the test only compares objects after a round-trip.
- The serializer and deserializer both apply an incorrect subtype discriminator.

Round-trip testing should serve as a supplementary test layer. It does not replace independent fixtures for each direction.

## 3. Fixtures Must Represent the External Contract

A fixture is sample data with a clear name, location, and purpose. It can be:

- JSON text.
- An XML document.
- Smile or CBOR binary data.
- A BSON document.
- An Avro payload accompanied by a writer schema.
- A Protobuf payload accompanied by a message descriptor.
- A data file issued by a partner or legacy system.

A good fixture must answer:

1. Which contract version does it represent?
2. Is it used to test deserialization or serialization?
3. Which values are significant to the test?
4. Where does the expected source come from?
5. Are any fields intentionally missing, null, unknown, or at boundary values?
6. Does the fixture depend on ordering, encoding, schema, or timezone?

Do not place a single `sample.json` file for all tests without specifying which scenario it represents. Fixture names should convey their purpose, such as `user-v1-minimal.json`, `user-v2-with-extensions.json`, or `payment-decimal-boundary.json`.

## 4. Organizing Fixtures in the Source Tree

In a typical Maven/Gradle project, test data can reside under `src/test/resources`:

~~~text
src/
  main/
    java/
      ...
  test/
    java/
      com/example/serialization/
        UserReadTest.java
        UserWriteTest.java
        UserRoundTripTest.java
  test/
    resources/
      jackson/
        user/
          read/
            v1-minimal.json
            v1-all-fields.json
            v1-missing-optional.json
            v1-null-fields.json
            v1-unknown-property.json
          write/
            expected-minimal.json
            expected-all-fields.json
            expected-null-policy.json
          invalid/
            malformed.json
            wrong-number-shape.json
        payment/
          read/
          write/
        xml/
          read/
          write/
        binary/
          smile/
          cbor/
          bson/
          avro/
          protobuf/
~~~

Separating `read` and `write` helps readers know which fixtures are external inputs and which are expected outputs. Do not share a single file for both purposes just to save a few lines of test code.

For large projects, fixtures can be grouped by bounded context, message type, or schema version. What matters is that locations remain stable and independent of test execution order.

## 5. Naming Fixtures by Purpose and Version

Fixture names should indicate:

- Data type or message: `user`, `payment`, `order-created`.
- Test direction: `read`, `write`, `invalid`, or `roundtrip`.
- Contract version if applicable: `v1`, `v2`.
- Specific scenario: `minimal`, `complete`, `unknown-field`, `decimal-boundary`.

Examples:

~~~text
user/read/v1-minimal.json
user/read/v1-with-unknown-field.json
user/read/v1-null-email.json
user/write/v1-expected-defaults.json
user/write/v1-expected-omitted-null.json
~~~

Avoid generic names like `test1.json`, `new.json`, `final.json`, or `sample-latest.json`. Generic names make fixtures hard to find and easy to overwrite as contracts evolve.

## 6. Read Fixtures: Pre-Prepared Wire Data

A read fixture must be treated as an actual message that the application could receive:

~~~json
{
  "id": 42,
  "userName": "Mai Nguyen",
  "active": true,
  "roles": ["ADMIN", "EDITOR"]
}
~~~

Deserialization test:

~~~java
@Test
void readsUserDocument() throws Exception {
    String json = readFixture("jackson/user/read/v1-all-fields.json");

    User user = mapper.readValue(json, User.class);

    assertEquals(42L, user.getId());
    assertEquals("Mai Nguyen", user.getUserName());
    assertTrue(user.isActive());
    assertEquals(List.of("ADMIN", "EDITOR"), user.getRoles());
}
~~~

The fixture is stored as an independent input. Assertions verify the Java object after Jackson binds it.

Do not generate JSON input from `mapper.writeValueAsString(new User(...))` in a read test. Doing so turns the read test into half of a round-trip and can reuse serializer bugs.

## 7. Write Fixtures: Independently Defined Expected Wire Data

A write test starts with a Java object constructed via constructor, builder, or test factory:

~~~java
@Test
void writesUserDocument() throws Exception {
    User user = new User(
        42L,
        "Mai Nguyen",
        true,
        List.of("ADMIN", "EDITOR")
    );

    String actual = mapper.writeValueAsString(user);
    String expected = readFixture(
        "jackson/user/write/v1-expected-all-fields.json"
    );

    assertJsonEquals(expected, actual);
}
~~~

The expected fixture must be authored from the JSON contract, such as API documentation, partner-supplied samples, or an approved wire example. Do not generate it with the same `ObjectMapper` and copy it over without independent verification.

Write tests should check both required properties that must appear and properties that must not appear. Merely checking that `actual` is non-empty or deserializes back into an object is insufficient to verify the wire contract.

## 8. Reading Fixtures from the Classpath

Fixtures in `src/test/resources` should be loaded via the classpath so tests run reliably from the IDE, Gradle, Maven, and CI:

~~~java
static String readFixture(String resourceName) throws IOException {
    ClassLoader classLoader =
        Thread.currentThread().getContextClassLoader();

    try (InputStream input =
             classLoader.getResourceAsStream(resourceName)) {
        if (input == null) {
            throw new FileNotFoundException(
                "Missing test fixture: " + resourceName
            );
        }
        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
~~~

Do not use absolute paths on a personal machine such as `C:\Users\... ` or `/home/... `. Absolute paths make tests environment-dependent and prone to breaking in CI.

If the fixture is binary, read bytes directly:

~~~java
static byte[] readBinaryFixture(String resourceName) throws IOException {
    try (InputStream input = resource(resourceName)) {
        return input.readAllBytes();
    }
}
~~~

In the example above, `resource(...)` is a helper that returns an `InputStream` and throws a clear error if the file is not found. Do not convert binary bytes into a `String` for reading, as that can corrupt the data.

## 9. Resource Reading Helpers Should Report Clear Errors

A shared helper:

~~~java
static InputStream resource(String name) throws IOException {
    InputStream input = Thread.currentThread()
        .getContextClassLoader()
        .getResourceAsStream(name);

    if (input == null) {
        throw new FileNotFoundException(
            "Test resource not found: " + name
        );
    }
    return input;
}
~~~

Then:

~~~java
static String readUtf8(String name) throws IOException {
    try (InputStream input = resource(name)) {
        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
~~~

Resource names should use `/` separators and omit the `src/test/resources` prefix, because the resources directory is already on the classpath.

## 10. Checking JSON Structurally Instead of by Raw String

The following two JSON objects are equivalent in data structure:

~~~json
{"id":42,"name":"Mai"}
~~~

~~~json
{
  "name": "Mai",
  "id": 42
}
~~~

Property order in an object should not be treated as part of a standard JSON contract. If a test compares raw strings verbatim, changes in indentation or key order can break the test even though the data is equivalent.

You can parse both expected and actual into `JsonNode`:

~~~java
static void assertJsonEquals(
        ObjectMapper mapper,
        String expected,
        String actual) throws JsonProcessingException {

    JsonNode expectedNode = mapper.readTree(expected);
    JsonNode actualNode = mapper.readTree(actual);

    assertEquals(expectedNode, actualNode);
}
~~~

`JsonNode` equality compares object and array structures. Object field order does not matter; array order still matters. Node types can also matter: integers and decimals should not be treated as identical if the contract distinguishes them.

If a test must verify an exact lexical representation such as `1.00` versus `1.0`, add an explicit assertion or compare raw output specifically for that goal.

## 11. When Is Raw Byte Comparison Needed?

Raw byte comparison is appropriate when the byte sequence itself is part of the contract:

- Digital signatures computed over canonical bytes.
- Byte-dependent hashes or checksums.
- A protocol requiring a specific encoding or canonicalization.
- Golden binary fixtures that must remain byte-exact.
- Tests verifying headers, magic bytes, or framing.

Do not compare raw bytes just because the output is binary. Some formats permit multiple equivalent encodings; a serializer may change to another valid encoding across versions without changing the data.

For binary formats, you may need to check:

- Exact bytes when byte-stability is required.
- Wire tokens/type markers when type verification is needed.
- Decoded values using an independent parser.

Choose the assertion level based on the actual contract.

## 12. Fixtures for the Minimal Case

A minimal fixture contains only required fields:

~~~json
{
  "id": 1
}
~~~

Read tests should verify:

- Jackson can instantiate the object.
- Required fields are populated correctly.
- Optional fields have defaults or null as designed.
- Values are not accidentally populated from prior state.

Minimal write tests should verify:

- Whether default fields are written or not.
- Whether null fields are omitted.
- Whether empty collections are written.
- Whether default values are emitted according to the contract.

Minimal fixtures are especially useful when a DTO has many optional properties. They help detect accidentally turning a new field into a required one.

## 13. Fixtures for the Complete Case

A complete fixture should include all important fields:

~~~json
{
  "id": 42,
  "userName": "Mai Nguyen",
  "email": "mai@example.test",
  "active": true,
  "roles": ["ADMIN", "EDITOR"],
  "profile": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

This helps test simultaneous mapping across properties, nested objects, collections, and scalars.

Do not rely solely on one complete fixture for every test. A large fixture can make it harder to pinpoint the root cause when a failure occurs. Keep several small, targeted fixtures and add a complete fixture as an integration check.

## 14. Fixtures for Missing, Null, and Empty

Three states are frequently confused:

**Missing:**

~~~json
{
  "name": "Mai"
}
~~~

**Explicit null:**

~~~json
{
  "name": "Mai",
  "email": null
}
~~~

**Empty string:**

~~~json
{
  "name": "Mai",
  "email": ""
}
~~~

Collections have similar states:

~~~json
{"roles": []}
~~~

~~~json
{"roles": null}
~~~

~~~json
{}
~~~

Each state can produce different results in Java:

- Missing may preserve an initializer or default constructor value.
- Null may invoke the setter with `null`.
- Empty string is a `String` value of length 0.
- Empty array typically produces an empty collection.
- Null collection may produce a `null` reference.
- Missing collection may preserve a default or `null` depending on how the object is constructed.

Create separate fixtures if the contract distinguishes these states.

## 15. Fixtures for Numeric Boundary Values

Do not use only small numbers like 1, 2, or 100. Create fixtures that test:

- `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.
- `Long.MIN_VALUE` and `Long.MAX_VALUE`.
- Integers exceeding 64 bits if the target is `BigInteger`.
- Decimals with many digits.
- Decimals with trailing zeros.
- Decimals with positive/negative exponents.
- Floats/doubles with near-boundary values.

Example:

~~~json
{
  "small": -2147483648,
  "large": 9223372036854775807,
  "amount": 12345678901234567890.123400
}
~~~

Note that JSON numbers can be handled by the parser as different `Number` types depending on target type and features. If a fixture has high `BigDecimal` precision, ensure the parser does not go through `double`.

For `BigDecimal`, test both numeric value and scale if scale is part of the requirement:

~~~java
assertEquals(4, result.getAmount().scale());
assertEquals(
    0,
    new BigDecimal("123.4500").compareTo(result.getAmount())
);
~~~

## 16. Fixtures for Date/Time and Timezone

Date and time values are a common source of read/write bugs. Fixtures need to make clear:

- `Instant` or `LocalDateTime`?
- Is there a timezone/offset?
- Precision to seconds, milliseconds, or nanoseconds?
- ISO-8601 format or a custom format?
- Is `null` allowed?

Example:

~~~json
{
  "createdAt": "2026-11-12T10:15:30Z",
  "scheduledAt": "2026-11-12T17:15:30+07:00",
  "businessDate": "2026-11-12"
}
~~~

Do not use `new Date()` or `Instant.now()` in expected test values. Values that change with execution time make tests flaky.

Objects for write tests should be constructed with fixed timestamps:

~~~java
Instant createdAt = Instant.parse("2026-11-12T10:15:30Z");
~~~

Expected fixtures must be written according to the contract format and must not be generated by the serializer under test.

## 17. Fixtures for Enums

If the contract uses enum names:

~~~json
{
  "status": "PAID"
}
~~~

If `@JsonValue` or a custom serializer is used, the wire value may differ from the Java name:

~~~json
{
  "status": "paid"
}
~~~

Read tests must verify that wire values map to the correct enum. Write tests must verify that Java enums serialize to the expected contract string.

Add fixtures for:

- Every important valid value.
- Unknown values.
- Uppercase/lowercase if specified by the contract.
- Null and missing.

Do not build expected values with `status.name()` in write tests if the goal is to verify the wire name; write the expected string in the fixture or an independently reviewed constant.

## 18. Fixtures for Polymorphic Types

If `@JsonTypeInfo` is used, fixtures must verify the discriminator:

~~~json
{
  "kind": "card",
  "amount": 250000,
  "lastFour": "1234"
}
~~~

Another fixture:

~~~json
{
  "kind": "bank-transfer",
  "amount": 500000,
  "bankCode": "ABC"
}
~~~

Read tests must assert the actual subtype:

~~~java
Payment payment = mapper.readValue(json, Payment.class);
assertInstanceOf(CardPayment.class, payment);
~~~

Write tests must verify the discriminator and subtype fields:

~~~java
String actual = mapper.writeValueAsString(cardPayment);
assertJsonEquals(mapper, expectedFixture, actual);
~~~

Do not check only the object after a round-trip, because the serializer and deserializer could both use the wrong discriminator.

## 19. Fixtures for Unknown Properties

A fixture with an unknown field:

~~~json
{
  "id": 42,
  "name": "Mai",
  "futureField": {
    "enabled": true
  }
}
~~~

Tests must reflect the policy:

- Strict mapper: expect `UnrecognizedPropertyException`.
- Tolerant mapper: known fields are read successfully.
- DTO with `@JsonAnySetter`: unknown fields are preserved.

Do not expect the same behavior across all mappers. Unknown-field policy is part of the contract.

## 20. Fixtures for Syntax Errors and Type Errors

Separate malformed-syntax fixtures from syntactically valid JSON fixtures with the wrong type.

Malformed:

~~~json
{
  "id": 42,
  "name": "Mai",
~~~

Wrong shape but valid syntax:

~~~json
{
  "id": {
    "value": 42
  },
  "name": "Mai"
}
~~~

The first test checks parser exceptions. The second checks mapping exceptions. Merging both cases into a single `invalid` fixture makes it hard for tests to verify the exact error-handling layer.

## 21. Fixtures for Custom Serializers/Deserializers

Custom serializers typically exist to preserve special wire formats:

- `Money` as an object `{ "amount": ..., "currency": ... }`.
- Identifiers as strings.
- Dates using a custom format.
- Enums using short codes.
- A domain type flattened into a scalar.

For each custom serializer/deserializer, maintain independent fixtures:

~~~json
{
  "money": {
    "amount": "123.4500",
    "currency": "VND"
  }
}
~~~

Read tests verify that the `Money` object has the right amount/currency. Write tests verify that the `Money` object produces the exact JSON above. Do not let a custom serializer and deserializer only validate each other's output.

If a serializer has multiple branches for null, subtypes, or precision, maintain dedicated fixtures for each important branch.

## 22. XML Fixtures Must Reflect XML Structure

With `XmlMapper`, fixtures must accurately reflect root elements, attributes, child elements, namespaces, and wrappers:

~~~xml
<user id="42" xmlns="urn:people">
    <name>Mai</name>
    <roles>
        <role>ADMIN</role>
        <role>EDITOR</role>
    </roles>
</user>
~~~

Read tests must verify:

- The root has the right local name and namespace URI.
- `id` is bound from an attribute.
- `name` is bound from a child element.
- `roles` is read from the wrapper and items.

Write tests start from a Java object and compare XML structurally without depending on whitespace or prefixes unless required by the contract.

## 23. Comparing XML Structurally

XML has ordered child elements, whereas attribute order is not significant. Namespace prefixes can also change while the URI stays the same.

Therefore, expected XML should be parsed and compared structurally or verified with XPath:

~~~java
String id = xpath.evaluate("/p:user/@id", document);
String name = xpath.evaluate(
    "/p:user/p:name/text()",
    document
);
~~~

Namespace prefix `p` in XPath must be mapped to the correct URI via a `NamespaceContext`. Do not use raw prefixes from the document as identifiers.

If child element ordering is part of an XSD sequence, tests must assert that order. Checking only that nodes exist without verifying order can miss schema errors.

## 24. Binary Fixtures Must Be Stored as Bytes

For Smile, CBOR, or BSON, fixtures are binary files:

~~~text
binary/
  smile/
    user-v1.bin
  cbor/
    user-v1.cbor
  bson/
    user-v1.bson
~~~

Do not open binary fixtures as UTF-8 text and do not edit them in a text editor. Store the exact byte sequence.

Read test:

~~~java
byte[] payload = readBinaryFixture(
    "jackson/binary/cbor/user-v1.cbor"
);

User user = cborMapper.readValue(payload, User.class);
~~~

Write test:

~~~java
byte[] actual = cborMapper.writeValueAsBytes(user);
~~~

If the encoding may vary while semantics remain unchanged, decode `actual` with an appropriate parser and compare structure/values. If byte stability is required, use golden bytes generated by an independent reference source and reviewed explicitly.

## 25. Avro Fixtures Must Be Paired with Schemas

Avro binary typically requires a writer schema to decode. Storing only a `.avro` file or raw payload without its corresponding schema makes fixtures hard to understand and reproduce.

You can organize them as:

~~~text
avro/
  payment/
    v1/
      writer-schema.avsc
      reader-schema.avsc
      payment.bin
      expected.json
~~~

Tests must use the exact writer schema of the payload. When testing schema evolution, keep the writer schema and reader schema separate to verify resolution.

Do not use the latest schema to read an old fixture if the goal is to test the behavior of the old schema version.

## 26. Protobuf Fixtures Must Be Paired with Message Definitions

Protobuf binary payloads require a descriptor/message definition to know field numbers and data types. Keep the corresponding `.proto` file or generated descriptor version in the repository.

Example:

~~~text
protobuf/
  user/
    v1/
      user.proto
      user.bin
      expected.json
~~~

When testing schema evolution, use the generated message or `DynamicMessage` according to the specific descriptor. Do not modify an old `.proto` in place and assume the old fixture still represents the old version.

## 27. Fixtures Must Have Provenance

Provenance records where a fixture came from and why it is considered canonical.

Sources can include:

- Examples in an approved API contract.
- Payloads provided by a partner system.
- Anonymized messages from a staging environment.
- Schema documentation or specifications.
- Golden output produced by an independent implementation.
- A versioned payload released in production.

Do not label something "expected output" when nobody knows who verified it. When a fixture changes, reviewers need to know whether the change comes from a new schema, a bug fix, or an accidental snapshot update.

Provenance can be stored in Markdown comments, a README alongside the fixtures, or separate test metadata. Do not embed non-contract metadata inside a JSON payload if consumers will read it as real data.

## 28. Do Not Generate Expected Fixtures with the Code Under Test

Anti-pattern:

~~~java
String expected = mapper.writeValueAsString(user);
String actual = mapper.writeValueAsString(user);
assertEquals(expected, actual);
~~~

This test always compares the exact same result against itself.

A subtler form:

~~~java
Files.writeString(expectedPath, mapper.writeValueAsString(user));
~~~

If run inside a test, the expected fixture updates itself on every run and is no longer an independent oracle.

You may use a separate tool to generate initial fixtures, provided that:

- It uses an independent tool/implementation or an authoritative contract source.
- Expected output is reviewed before committing.
- Provenance and version are documented.
- Golden fixtures are never automatically overwritten in regular test runs.

## 29. Construct Test Objects Independently of Expected Fixtures

The input object for a write test can be constructed by a factory:

~~~java
static User aCompleteUser() {
    return new User(
        42L,
        "Mai Nguyen",
        "mai@example.test",
        true,
        List.of("ADMIN", "EDITOR")
    );
}
~~~

Expected JSON lives in a resource file:

~~~json
{
  "id": 42,
  "userName": "Mai Nguyen",
  "email": "mai@example.test",
  "active": true,
  "roles": ["ADMIN", "EDITOR"]
}
~~~

The factory creates the Java object according to domain semantics. The fixture describes the wire contract. Neither source is derived from the same serialization step.

If the factory and fixture repeat values, that is not a problem. Intentional repetition keeps tests independent and readable.

## 30. Avoid Builders That Duplicate Serializer Logic

A test builder can accidentally duplicate production logic:

~~~java
User user = User.builder()
    .name("Mai")
    .wireName("userName")
    .build();
~~~

If the builder normalizes field names or wire values itself, the test may no longer be independent of the serializer.

Builders should create domain state or DTO state. Wire-format mapping rules belong in the Jackson annotations/modules/custom serializers under test, not duplicated in test factories.

## 31. Assert Property Presence, Not Just Values

In write tests, verify whether fields are present or absent:

~~~java
JsonNode actual = mapper.readTree(
    mapper.writeValueAsString(user)
);

assertTrue(actual.has("id"));
assertFalse(actual.has("internalNote"));
assertTrue(actual.has("email"));
~~~

If `email` is allowed to be null but must still appear:

~~~java
assertTrue(actual.has("email"));
assertTrue(actual.get("email").isNull());
~~~

If null must be omitted:

~~~java
assertFalse(actual.has("email"));
~~~

`has()` and `hasNonNull()` have different meanings. `has()` returns `true` when the property is present even if its value is `null`; `hasNonNull()` is only `true` when the node exists and is not `null`.

## 32. Check for Unexpected Fields

A serializer can accidentally emit internal fields:

~~~json
{
  "id": 42,
  "name": "Mai",
  "passwordHash": "..."
}
~~~

If the contract prohibits `passwordHash` from appearing, the write test must assert that the field is absent:

~~~java
assertFalse(actual.has("passwordHash"));
~~~

A complete expected fixture catches extra fields during `JsonNode` comparison. Explicit assertions make failure messages clearer for sensitive or security-relevant properties.

Do not put real data or secrets in fixtures. Use fake values with a representative shape.

## 33. Verify Array and Collection Ordering

JSON arrays are ordered. If a Java `List` has business ordering, the fixture must preserve that exact order:

~~~json
{
  "steps": ["VALIDATE", "AUTHORIZE", "CAPTURE"]
}
~~~

Write tests must assert the exact order. If someone replaces a `List` with a `Set` or a serializer unintentionally reorders elements, the test should catch it.

For collections without business ordering, determine whether the contract requires a canonical order. Do not compare collections as a `Set` if wire order still matters to consumers.

## 34. Verify Maps and Property Order

A JSON object is an unordered set of properties. Unless the contract mandates canonical JSON, key order should generally not be the primary assertion.

A `Map` implementation may or may not preserve insertion order. If digital signatures, hashes, or canonicalization depend on bytes, use a dedicated canonical JSON rule instead of relying on `HashMap` or incidental ordering.

Example:

~~~java
Map<String, Object> values = new LinkedHashMap<>();
values.put("first", 1);
values.put("second", 2);
~~~

If order does not matter, compare `JsonNode`. If order is part of a published canonical wire contract, test bytes/strings against that canonical specification.

## 35. Verify Naming Strategies and Field Names

A write fixture should contain exact wire names:

~~~json
{
  "first_name": "Mai",
  "postal_code": "550000"
}
~~~

If the mapper uses `SNAKE_CASE`, tests must verify both properties. If a property has a `@JsonProperty` override, the expected fixture must reflect that override.

Read tests should use fixtures with the exact external names. Do not build fixtures by serializing an object first, because the serializer might be applying the same wrong naming strategy.

## 36. Verify Constructors, Records, and Immutable Types

With a record:

~~~java
public record User(
    long id,
    String name,
    boolean active
) {
}
~~~

Read fixtures verify that Jackson invokes the creator with the right property names and types:

~~~json
{
  "id": 42,
  "name": "Mai",
  "active": true
}
~~~

Write fixtures verify that the record serializes according to the published wire contract. In particular, test missing constructor properties, null, and default logic if the record has a compact constructor.

Do not rely solely on record round-trip tests, because property name inference can cause both directions to agree on an unintended name.

## 37. Test Mix-Ins and Per-Profile Mapper Configurations

A class may be mapped differently on different mappers:

- Public API mapper.
- Partner payload reader mapper.
- Event writer mapper.
- Internal snapshot mapper.

Each profile should have its own fixtures if its wire contract differs:

~~~text
user/
  public-api/
    read/
    write/
  partner/
    read/
    write/
  event/
    read/
    write/
~~~

Do not reuse a single expected fixture if mix-ins, naming strategies, visibility rules, or custom modules differ. Tests must obtain the exact mapper factory/bean used by the production flow.

## 38. Do Not Mutate Shared ObjectMappers in Tests

`ObjectMapper` is typically configured once and reused. Tests should not mutate a shared mapper between tests:

~~~java
mapper.enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
~~~

If other tests share the same instance, results may become dependent on execution order.

Create separate mappers for each profile:

~~~java
ObjectMapper strictMapper = createStrictMapper();
ObjectMapper tolerantMapper = createTolerantMapper();
~~~

Or use `ObjectReader`/`ObjectWriter` with per-operation configuration when appropriate:

~~~java
ObjectReader reader = mapper.readerFor(User.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter writer = mapper.writer()
    .with(SerializationFeature.INDENT_OUTPUT);
~~~

`ObjectReader` and `ObjectWriter` are immutable configuration views; they let you test specific options without altering the base configuration.

## 39. Use Production Mapper Configuration in Tests

A test that calls `new ObjectMapper()` may not reflect production if the application registers:

- `JavaTimeModule`.
- `ParameterNamesModule`.
- Kotlin module.
- Custom serializers/deserializers.
- Mix-ins.
- Naming strategies.
- Visibility rules.
- Deserialization/serialization features.
- Custom modules.

Maintain a single factory/configuration that constructs the production mapper and call it in tests. If using Spring Boot, you can inject the auto-configured `ObjectMapper` in a test context or use `@JsonTest` to test the Jackson slice with Spring's configuration.

Do not copy a list of features into tests and hope it stays in sync with production. Mapper configuration needs a single, clear source of truth.

## 40. Read and Write Test Examples with JUnit 5

Read test:

~~~java
class UserReadTest {

    private final ObjectMapper mapper = TestMappers.userReader();

    @Test
    void readsV1CompleteFixture() throws Exception {
        String json = Fixtures.readUtf8(
            "jackson/user/read/v1-all-fields.json"
        );

        User user = mapper.readValue(json, User.class);

        assertEquals(42L, user.getId());
        assertEquals("Mai Nguyen", user.getUserName());
        assertEquals("mai@example.test", user.getEmail());
        assertTrue(user.isActive());
        assertEquals(List.of("ADMIN", "EDITOR"), user.getRoles());
    }

    @Test
    void readsV1MinimalFixtureWithDefaults() throws Exception {
        String json = Fixtures.readUtf8(
            "jackson/user/read/v1-minimal.json"
        );

        User user = mapper.readValue(json, User.class);

        assertEquals(1L, user.getId());
        assertEquals("vi-VN", user.getLocale());
    }
}
~~~

Write test:

~~~java
class UserWriteTest {

    private final ObjectMapper mapper = TestMappers.userWriter();

    @Test
    void writesV1CompleteFixture() throws Exception {
        User user = UserFixtures.completeUser();

        String actual = mapper.writeValueAsString(user);
        String expected = Fixtures.readUtf8(
            "jackson/user/write/v1-expected-all-fields.json"
        );

        JsonNode expectedNode = mapper.readTree(expected);
        JsonNode actualNode = mapper.readTree(actual);

        assertEquals(expectedNode, actualNode);
    }

    @Test
    void omitsSensitiveProperty() throws Exception {
        User user = UserFixtures.userWithInternalSecret();

        JsonNode actual = mapper.readTree(
            mapper.writeValueAsString(user)
        );

        assertFalse(actual.has("passwordHash"));
    }
}
~~~

The two test classes use two separate fixture corpora. The read test does not depend on the serializer; the write test does not depend on the deserializer.

## 41. Read Test Example with TypeReference

When reading collections or generic types, fixtures should still remain independent:

~~~json
[
  {"id": 1, "name": "Mai"},
  {"id": 2, "name": "An"}
]
~~~

Test:

~~~java
List<User> users = mapper.readValue(
    json,
    new TypeReference<List<User>>() {}
);

assertEquals(2, users.size());
assertEquals("Mai", users.get(0).getName());
~~~

Do not use raw `List.class` if the test needs to verify element types. Type erasure prevents Jackson from knowing the generic element type when only `List.class` is passed.

## 42. Serialization Verification Example Using JsonNode

A helper:

~~~java
static JsonNode toTree(
        ObjectMapper mapper,
        Object value) throws JsonProcessingException {
    return mapper.readTree(mapper.writeValueAsBytes(value));
}
~~~

Test:

~~~java
JsonNode actual = toTree(mapper, user);
JsonNode expected = mapper.readTree(
    Fixtures.readUtf8("jackson/user/write/v1-expected.json")
);

assertEquals(expected, actual);
~~~

The helper only parses actual output into a tree for comparison. Expected output is still loaded from an independent fixture.

## 43. Parameterized Tests for Multiple Fixtures

JUnit 5 can run the same test across multiple fixtures:

~~~java
static Stream<Arguments> userReadCases() {
    return Stream.of(
        Arguments.of(
            "jackson/user/read/v1-minimal.json",
            1L,
            "Unknown"
        ),
        Arguments.of(
            "jackson/user/read/v1-all-fields.json",
            42L,
            "Mai Nguyen"
        )
    );
}

@ParameterizedTest
@MethodSource("userReadCases")
void readsUserFixtures(
        String fixture,
        long expectedId,
        String expectedName) throws Exception {

    User user = mapper.readValue(
        Fixtures.readUtf8(fixture),
        User.class
    );

    assertEquals(expectedId, user.getId());
    assertEquals(expectedName, user.getName());
}
~~~

If each fixture requires different assertions, separate test methods can be clearer. Parameterized tests work best when cases share the same verification structure.

## 44. Using Spring Boot @JsonTest for Jackson Slice Testing

In Spring Boot applications, `@JsonTest` creates a test slice focused on JSON serialization/deserialization and can provide `JacksonTester`.

Example:

~~~java
@JsonTest
class UserJsonTest {

    @Autowired
    private JacksonTester<User> json;

    @Test
    void readsFixture() throws Exception {
        User user = json.parseObject(
            Fixtures.readUtf8("jackson/user/read/v1-all-fields.json")
        );

        assertThat(user.getId()).isEqualTo(42L);
    }

    @Test
    void writesExpectedJson() throws Exception {
        User user = UserFixtures.completeUser();

        assertThat(json.write(user))
            .isEqualToJson(
                Fixtures.readUtf8(
                    "jackson/user/write/v1-expected-all-fields.json"
                )
            );
    }
}
~~~

The exact APIs of `JacksonTester` and AssertJ JSON assertions depend on the Spring Boot version and test dependencies. The goal remains keeping input fixtures and expected outputs independent.

If tests require XML or another binary format, `@JsonTest` does not automatically replace tests for all mappers. Configure `XmlMapper`/Smile/CBOR mappers separately per module.

## 45. Independent XML Write Fixtures

Java object:

~~~java
User user = new User(42L, "Mai");
~~~

Expected XML:

~~~xml
<user id="42">
    <name>Mai</name>
</user>
~~~

Write test:

1. Serialize the object with `XmlMapper`.
2. Parse both expected XML and actual XML.
3. Compare root name, namespace, attributes, and child elements.
4. Check child element ordering if required by XSD.
5. Do not depend on whitespace or prefixes if they are not part of the contract.

Read tests use an independent XML fixture provided by the schema/partner and verify the Java object. Do not feed XML serialized by the write test as input into the read test.

## 46. Binary Fixtures and Reference Sources

Binary fixtures are hard to review visually. Therefore, store accompanying metadata to make them understandable:

- Schema file or message definition if required by the format.
- Equivalent text rendering if possible.
- Format/module version used to create the fixture.
- Description of each numeric value/field.
- Fixture provenance.
- Hash to detect unintended byte changes if needed.

Example:

~~~text
cbor/
  user-v1.cbor
  user-v1.expected.json
  README.md
~~~

`expected.json` helps reviewers understand the data. However, it does not replace the binary fixture and does not prove the byte sequence is valid; the test must actually decode the binary payload.

## 47. Do Not Generate Binary Golden Files from the Mapper Under Test

If a binary write test needs expected bytes, do not generate expected bytes in setup using the exact `SmileFactory` or `CBORFactory` under test.

Golden bytes should come from:

- An independent implementation following the specification.
- A released and verified version.
- A partner-supplied fixture.
- A dedicated, reviewed tool.

If there is no byte-stability requirement, it is better to test wire semantics with an independent parser/consumer rather than pinning all bytes. This prevents tests from failing simply because the serializer switched to another valid encoding.

## 48. Fixtures for Old and New Schema Versions

As schemas evolve, keep fixtures organized by version:

~~~text
order/
  v1/
    read/
    write/
  v2/
    read/
    write/
~~~

Tests can verify:

- The new reader can read `v1` payloads.
- The old reader handles `v2` payloads according to policy.
- The `v2` writer emits the `v2` schema correctly.
- The `v1` writer continues to preserve the old wire contract if needed.

Do not edit `v1` fixtures to add `v2` fields. Create new fixtures and retain old payloads to protect backward compatibility.

## 49. Invalid Fixtures Should Have Clear Intent

Instead of a single `bad` folder, group by failure category:

~~~text
invalid/
  syntax/
    missing-closing-brace.json
    invalid-escape.json
  mapping/
    object-for-integer.json
    unknown-enum.json
    unknown-subtype.json
  validation/
    negative-quantity.json
    missing-required-business-field.json
~~~

These groups help test the right layer:

- Syntax: the parser cannot read the JSON.
- Mapping: the parser can read it, but cannot instantiate the target type.
- Validation: Jackson builds the object, but the data violates business rules.

Do not use Jackson exceptions to test every business error. Validation should have separate tests after deserialization succeeds.

## 50. Fixtures for Defaults and Constructor Behavior

If a DTO has a field initializer:

~~~java
public class User {
    private String locale = "vi-VN";
}
~~~

A fixture missing `locale` should verify that the default remains intact:

~~~json
{
  "id": 42
}
~~~

A fixture with null:

~~~json
{
  "id": 42,
  "locale": null
}
~~~

These two tests can produce different results. Name fixtures clearly, such as `missing-locale.json` and `null-locale.json`.

For constructor-based DTOs, also test:

- Missing properties.
- Explicit null properties.
- Properties with wrong types.
- Required creator properties.
- Defaults applied by the constructor itself.

## 51. Fixtures for Custom Date/Time Formats

If a serializer formats `LocalDate` as `dd/MM/yyyy`, the expected fixture should contain the exact wire string:

~~~json
{
  "date": "12/11/2026"
}
~~~

Write test:

~~~java
record DatePayload(LocalDate date) {}

DatePayload payload =
    new DatePayload(LocalDate.of(2026, 11, 12));

String actual = mapper.writeValueAsString(payload);
assertJsonEquals(
    mapper,
    Fixtures.readUtf8("jackson/date/write/expected.json"),
    actual
);
~~~

Read tests use a separate fixture with the same contract. Do not take `actual` from the write test and feed it into the read test.

If the format depends on locale, timezone, or zone database, pin the configuration and values in the test. Do not rely on system defaults.

## 52. Fixtures for Binary Numbers and Decimals

If a binary format supports large integers or decimals, prepare independently created fixtures with boundary values:

- Integers larger than 64 bits.
- High-precision decimals.
- Decimals with different scales.
- Special float/double values.
- Unsigned integers exceeding signed ranges.

Read fixtures verify that the parser returns the expected Java type/value. Write fixtures verify that the writer emits the right wire representation or that an independent consumer reads it accurately.

For BSON `Decimal128`, fixtures must reflect `Decimal128` precision limits. For Avro decimals, fixtures need schema precision/scale. For Protobuf, fixtures need the `.proto` file and any decimal message conventions.

## 53. Creating Reusable Boundary Test Data

You can define test factories for Java values:

~~~java
final class NumericCases {
    static BigInteger hugeInteger() {
        return new BigInteger(
            "1234567890123456789012345678901234567890"
        );
    }

    static BigDecimal scaledAmount() {
        return new BigDecimal("123.4500");
    }

    static double negativeZero() {
        return -0.0d;
    }

    private NumericCases() {
    }
}
~~~

This factory serves write tests. For read tests, corresponding wire fixtures must still be stored as independent files. Do not use the factory to auto-serialize expected fixtures during every test run.

## 54. Property-Based Tests Complement Fixtures

Fixed fixtures verify examples that are meaningful to the contract. Property-based testing complements them by generating many values across the domain:

- Integers within target ranges.
- Unicode strings.
- Collections of random lengths.
- Decimals with bounded precision/scale.
- Nested objects with optional fields.

A property test can verify round-trips or general invariants. However, it does not replace golden fixtures because auto-generated data does not prove that specific property names, discriminators, or wire formats match the contract.

Combine:

- Fixture tests: protect published wire examples.
- Property tests: uncover bugs across diverse data combinations.
- Round-trip tests: check internal consistency.
- Interoperability tests: verify independent consumers.

## 55. Do Not Use Unseeded Random Values in Fixture Tests

Random test data can be helpful, but it must use a fixed seed if reproducibility is required:

~~~java
Random random = new Random(12345L);
~~~

For fixture and expected-output tests, deterministic data is best. Avoid:

- `UUID.randomUUID()` in expected JSON.
- `Instant.now()`.
- Unseeded random numbers.
- Values fetched from a database or network.
- OS locale/timezone settings.

Tests must produce the same results on developer machines and in CI.

## 56. Keep Fixtures Small and Focused

A fixture with hundreds of fields may test many things at once but makes pinpointing failures difficult. Split by behavior:

- Minimal.
- Complete.
- Missing optional.
- Explicit null.
- Unknown field.
- Nested collection.
- Numeric boundary.
- Polymorphic subtype.

A complete fixture remains useful as an overall contract sample. However, each important edge case should have a small fixture and a focused test.

You do not need a separate file for every possible Cartesian combination. Choose representative cases based on risk and contract requirements.

## 57. Avoid Execution-Order-Dependent Fixtures

Fixture tests must be isolated:

- Do not modify resource files during execution.
- Do not write outputs to the same path as expected fixtures.
- Do not use a static mutable `ObjectMapper` that changes between tests.
- Do not share a stateful static DTO across tests.
- Do not use a shared temporary directory with a fixed name if tests run in parallel.

If a test must write temporary files, create a dedicated temporary directory per test and clean it up using JUnit `@TempDir`.

## 58. Fixtures and Sensitive Data

Do not commit raw production payloads to the repository if they contain personal data or secrets:

- Real names, emails, or phone numbers.
- Tokens, passwords, or API keys.
- Addresses or account details.
- Payment data.
- Internal IDs traceable to real users.

Create synthetic data with a similar shape or perform verified anonymization. Do not replace just the top-level name while leaving tokens, IDs, or sensitive metadata inside nested objects.

Fixtures committed to a repository tend to stay around for a long time and get copied to many environments. Treat them like source code.

## 59. Updating Fixtures When the Contract Changes

When a contract changes:

1. Determine whether the change is backward/forward compatible.
2. Create a new versioned fixture if the wire contract is new.
3. Keep old fixtures if historical payloads must still be supported.
4. Update expected outputs based on approved documentation/schemas.
5. Add tests reading old fixtures with the new reader.
6. Add tests verifying the new writer emits the new output.
7. If needed, add tests verifying how old consumers handle new payloads.
8. Document why the fixture changed in the commit/PR.

Do not bulk-update snapshots just to make tests pass. Every change to an expected fixture must have a contract justification.

## 60. Review Fixture Changes Like Code Changes

When a fixture changes, reviewers should know:

- Which fields were added, removed, or renamed.
- Whether wire types changed.
- Whether null/missing behavior changed.
- Whether decimal/date formats changed.
- Whether array/element ordering changed.
- Whether the schema version changed.
- Whether the new fixture comes from a trusted reference source.

For binary fixtures, text diffs may be unhelpful. Include a human-readable description or reproducible decoded view, along with a hash if byte identity matters.

## 61. Test Mapper Profiles Independently

If the application has a public JSON mapper and an internal JSON mapper:

~~~java
ObjectMapper publicMapper = MapperConfiguration.publicApiMapper();
ObjectMapper internalMapper = MapperConfiguration.internalMapper();
~~~

Do not use a public API fixture to verify the internal mapper if their contracts differ.

Organize tests by profile:

~~~text
serialization/
  public-api/
    read/
    write/
  internal-event/
    read/
    write/
  partner-xml/
    read/
    write/
~~~

Each test uses the corresponding mapper factory and fixtures. This helps catch modules or mix-ins accidentally registered on the wrong mapper.

## 62. Read and Write Tests Can Share DTOs but Not Expected Data

The same Java class can participate in both directions:

~~~java
User userFromReadFixture =
    mapper.readValue(readFixture, User.class);

String outputFromWriteObject =
    mapper.writeValueAsString(writeFixtureObject);
~~~

However, the two tests have independent source data:

- The read fixture describes incoming wire data.
- The write object describes the Java state to emit.
- The write expected fixture describes the wire data that must be emitted.

The two inputs do not need identical content if their test goals differ. You may use the same business example, but you must still prepare independent expected sources.

## 63. Verify Serializers Do Not Drop Data

For DTOs with extension fields:

~~~java
public class Event {
    private String type;
    private Map<String, JsonNode> extensions;
}
~~~

Expected fixtures should verify that extension fields are emitted in the right place and not nested incorrectly:

~~~json
{
  "type": "user-created",
  "source": "mobile",
  "trace": {
    "id": "trace-42"
  }
}
~~~

If the contract expects extension fields at the root, tests must verify flattening behavior. If the serializer produces:

~~~json
{
  "type": "user-created",
  "extensions": {
    "source": "mobile"
  }
}
~~~

then that is a different structure.

## 64. Verify Serialization of Nulls and Defaults

An object constructed as:

~~~java
new User(42L, "Mai", null, List.of())
~~~

can be serialized into multiple shapes depending on configuration:

~~~json
{
  "id": 42,
  "name": "Mai",
  "email": null,
  "roles": []
}
~~~

or:

~~~json
{
  "id": 42,
  "name": "Mai",
  "roles": []
}
~~~

Expected fixtures must reflect the published inclusion policy. Do not check only the object after deserialization, because the reader might apply defaults and mask writer bugs.

## 65. Verify Custom Naming and Root Wrapping

For JSON root objects, the class name does not appear as a wrapper by default. For XML or certain binary/message schemas, the root/container may be part of the wire contract.

Write fixtures should verify:

- Root type/record name if used by the format.
- Field names and field numbers if schema-based.
- Collection wrappers.
- Type discriminators.
- Namespaces or tags.

Do not check only field values. A payload with correct values but the wrong root/container can still be rejected by consumers.

## 66. Use Schemas as Reference Sources for Fixtures

If the contract is described with OpenAPI, JSON Schema, XSD, Avro schema, or `.proto`, fixtures should align with the corresponding schema version.

Schemas help verify:

- Required/optional fields.
- Data types.
- Cardinality.
- Decimal precision/scale.
- Enum values.
- Namespaces and sequences.
- Field numbers or logical types.

However, schemas do not replace fixtures. A schema describes the set of valid payloads; fixtures provide concrete examples and test real mapping behavior.

## 67. Separate Serialization Tests from Business Validation

Read tests verify that Jackson constructs the DTO properly. Business validation is a subsequent step:

~~~java
Request request = mapper.readValue(json, Request.class);
validator.validate(request);
~~~

A JSON fixture may be valid in syntax and mapping while containing a negative amount. Jackson tests should confirm the amount is bound accurately; validation tests confirm the non-negative amount rule.

Do not make invalid fixtures ambiguous by mixing malformed JSON, mapping mismatches, and business validation errors into one bucket.

## 68. Ensure Fixtures Are Locale- and Environment-Independent

Pin the following:

- UTF-8 charset for text fixtures.
- Timezone/`ZoneId`.
- Locale if formatting depends on locale.
- Jackson version and module versions.
- Schema version.
- Numeric rounding mode if applicable.

Do not rely on `Locale.getDefault()` or `ZoneId.systemDefault()` in serializer tests if the contract requires a fixed format.

## 69. A Minimal Fixture Set per Message Type

For a moderately structured message, you can start with:

| Fixture | Direction | Purpose |
|---|---|---|
| `minimal` | Read | Required fields and defaults |
| `complete` | Read | All important fields |
| `missing-optional` | Read | Absent fields |
| `explicit-null` | Read | Null handling |
| `unknown-property` | Read | Strict/tolerant policy |
| `nested-collection` | Read | Nested objects and Lists |
| `numeric-boundary` | Read | Overflow and precision |
| `expected-minimal` | Write | Minimal output |
| `expected-complete` | Write | Full wire contract |
| `expected-null-policy` | Write | Null inclusion |

Not every message needs all fixtures. Choose based on the data types and contract risks.

## 70. Complete Test Structure Example

~~~text
src/test/java/com/example/serialization/
  Fixtures.java
  TestMappers.java
  UserFixtures.java
  UserReadTest.java
  UserWriteTest.java
  UserRoundTripTest.java

src/test/resources/jackson/user/
  read/
    v1-minimal.json
    v1-all-fields.json
    v1-null-email.json
    v1-unknown-field.json
  write/
    v1-expected-minimal.json
    v1-expected-all-fields.json
    v1-expected-null-policy.json
~~~

Responsibilities:

- `Fixtures`: reads classpath resources.
- `TestMappers`: provides mapper profiles configured like production.
- `UserFixtures`: constructs Java objects for write tests.
- `UserReadTest`: wire fixture → object.
- `UserWriteTest`: object → expected wire fixture.
- `UserRoundTripTest`: checks additional internal consistency.

Do not place all expected-output construction logic inside `UserFixtures`. The factory only constructs Java objects.

## 71. Keep Round-Trip Tests in a Supplementary Role

Round-trip testing remains useful for:

- Complex data types.
- Nested collections.
- Custom serializers/deserializers with symmetry requirements.
- Binary formats.
- Objects with extension fields.

However, understand its limitations:

- It does not independently verify wire property names.
- It does not verify compatibility with other consumers.
- It does not detect precision loss if both directions convert the value identically.
- It does not replace old-version fixtures.

Keep round-trip tests, but never treat a green round-trip test as sole proof of the contract.

## 72. Common Pitfalls When Designing Fixtures

| Practice | Problem | Better Approach |
|---|---|---|
| Using serializer output as read test input | Both directions depend on the same mapper | Store independent read fixtures |
| Generating expected output with the mapper under test | Expected output is not independent | Author from contract or reference implementation |
| Comparing raw JSON strings only | Brittle to whitespace and key order | Compare `JsonNode` where appropriate |
| Testing only one complete JSON | Misses missing/null/edge cases | Create targeted fixtures |
| Using `new ObjectMapper()` in production tests | Configuration differs from reality | Use production mapper factory/config |
| Using absolute file paths | Breaks in CI | Read classpath resources |
| Reading binary fixtures as text | Corrupts bytes | Use `byte[]` |
| Omitting Avro schema/Protobuf definition | Cannot interpret payload | Version schemas alongside fixtures |
| Overwriting snapshots automatically | Hides contract changes | Review expected fixture updates deliberately |
| Using real production data | Data leakage | Synthetic or anonymized fixtures |
| Testing only round-trip | Both directions may fail identically | Read, write, and interoperability tests |

## 73. Process for Creating and Maintaining Fixtures

A practical workflow:

1. Identify the message type and schema version.
2. Identify behaviors to test separately for read and write.
3. Obtain input fixtures from the contract, partners, or anonymized reference payloads.
4. Create expected outputs from the contract or an independent implementation.
5. Store fixtures in the right format, encoding, and directory.
6. Write read tests from fixtures into Java types.
7. Write write tests from independent Java objects to expected fixtures.
8. Add fixtures for missing/null/unknown/boundary cases if covered by the contract.
9. Verify using mapper profiles matching production.
10. For binary/schema-based formats, store schemas and verify wire types.
11. Review every fixture change like a contract change.
12. Retain old-version fixtures when historical data needs protection.

Diagram:

~~~text
Contract / schema / reference payload
                 |
                 v
       Independent read fixture
                 |
                 v
             Read tests

Independently constructed Java object
                 |
                 v
            Write tests
                 |
                 v
      Canonical expected fixture
                 |
                 v
      Review and version control
~~~

## 74. Practical Guidelines

- Design read tests and write tests as two independent directions.
- Never use output from the mapper under test as input fixtures or expected outputs.
- Use read fixtures that reflect real contract payloads.
- Use Java factories to construct objects for write tests.
- Store expected wire output separately and review its provenance.
- Organize fixtures by message type, test direction, and schema version.
- Name files to convey purpose and edge cases.
- Read text fixtures from the classpath as UTF-8.
- Read binary fixtures as byte arrays.
- Compare JSON structurally when byte/string identity is not part of the contract.
- Compare XML by namespace and node structure; verify child order if required by schema.
- Store Avro schemas and Protobuf definitions alongside fixtures.
- Test missing, null, empty, unknown properties, and boundary values.
- Test enums, polymorphism, custom serializers, and naming strategies with independent wire examples.
- Use the exact production mapper configuration.
- Do not mutate shared mappers between tests.
- Do not automatically overwrite golden fixtures in tests.
- Do not commit sensitive data to the repository.
- Retain old-version fixtures to test schema evolution.
- Supplement with round-trip and interoperability tests, but do not use them to replace independent fixtures.

Independent read and write fixtures turn Jackson testing into verification of two observable contracts. Read fixtures show how the application interprets external payloads; write fixtures show what payloads the application emits. When both expected sources are prepared independently, clearly named, versioned, and verified with the exact production mapper, tests catch bugs that a single round-trip with the same mapper would hide.

# Testing Output Structure, Types, and Readability

When writing a custom serializer for Jackson, merely asserting that `writeValueAsString(...)` does not throw an exception is not enough. A serializer can emit syntactically valid JSON with the wrong structure, wrong value types, missing fields, accidental `null` values, or property names that violate the contract. A serializer and deserializer written with the same mistake can even read each other's data back successfully, masking contract bugs.

A solid test suite should verify three aspects independently:

1. **JSON structure:** whether the root is an object or array, which fields appear, and whether nested objects/arrays have the right shape.
2. **JSON types and values:** whether strings, numbers, booleans, nulls, and numeric/date-time values have the right types and content.
3. **Readability back into Java:** whether the JSON deserializes using the target type and mapper configuration that consumers actually use, producing accurate Java data.

In Jackson, `JsonNode` is very helpful for asserting structure and types without depending on whitespace or formatting order. `ObjectReader` and `ObjectMapper.readValue(...)` test deserialization into target types. For custom serializers, combine independent JSON assertions with round-trip tests.

## 1. Why test more than whether JSON parses?

Suppose an application has a DTO:

```java
public record InvoiceDto(
        String invoiceNumber,
        BigDecimal total,
        boolean paid
) {
}
```

The contract requires:

```json
{
  "invoiceNumber": "INV-2026-001",
  "total": 1250.75,
  "paid": true
}
```

A serializer might accidentally write `total` as a string:

```json
{
  "invoiceNumber": "INV-2026-001",
  "total": "1250.75",
  "paid": true
}
```

The second JSON is still syntactically valid. However, consumers expecting a JSON number may reject it or behave differently. A test that only calls `readTree(json)` without checking types will still pass.

Similarly, all of these errors still produce parseable JSON:

- Writing `"items": { ... }` when the contract requires an array.
- Writing `"enabled": "true"` instead of boolean `true`.
- Omitting a required field or writing the wrong field name.
- Writing `null` instead of omitting a field, or vice versa.
- Writing monetary amounts as `double`, losing precision.
- Writing timestamps without an offset when consumers expect an unambiguous instant.
- Nesting an object at the wrong level while remaining valid JSON grammar.

Therefore, tests must assert both the shape and types of every important data element.

## 2. Using JsonNode to verify output structure

After serializing, parse the JSON into a `JsonNode`:

```java
String json = mapper.writeValueAsString(value);
JsonNode root = mapper.readTree(json);
```

The tree model lets you inspect fields by name, traverse objects/arrays, and check node types. For example:

```java
assertTrue(root.isObject());
assertEquals("INV-2026-001", root.get("invoiceNumber").asText());
assertTrue(root.get("total").isNumber());
assertTrue(root.get("paid").isBoolean());
```

These assertions verify JSON semantics rather than literal string equality. If a pretty printer adds newlines or changes whitespace, tests continue to pass as long as structure and values remain unchanged.

### 2.1. Checking root object and required fields

```java
assertNotNull(root);
assertTrue(root.isObject());
assertTrue(root.has("invoiceNumber"));
assertTrue(root.has("total"));
assertTrue(root.has("paid"));
```

`has(name)` returns `true` when the field exists, even if the field's value is JSON `null`. This matters when the contract distinguishes a present field from an absent field.

To verify a field exists and is not null, use:

```java
assertTrue(root.hasNonNull("invoiceNumber"));
```

Do not blindly rely on `asText()` or `asInt()` to verify types. Convenience conversion methods can return default values or coerce other node types, letting a test miss that the serializer wrote the wrong token type. Check `isTextual()`, `isIntegralNumber()`, `isNumber()`, or `isBoolean()` first.

### 2.2. Checking disallowed fields

If the serializer must hide internal fields:

```java
assertFalse(root.has("internalNote"));
assertFalse(root.has("databaseId"));
```

Verifying omitted fields is just as important as verifying required fields. A serializer can accidentally expose internal data due to changes in getters, annotations, or mapper configuration.

## 3. Distinguishing missing fields, JSON null, and default values

These three cases are not equivalent:

```json
{}
```

```json
{"middleName":null}
```

```json
{"middleName":""}
```

In `JsonNode`:

- Missing field: `root.has("middleName")` is `false`; `root.get(...)` returns `null`.
- Field with JSON null: `root.has(...)` is `true`; node has `isNull()`.
- Field with empty string: node has `isTextual()` and `asText()` is an empty string.

Test example:

```java
assertFalse(root.has("omittedField"));

assertTrue(root.has("nullableField"));
assertTrue(root.get("nullableField").isNull());

assertTrue(root.has("emptyText"));
assertTrue(root.get("emptyText").isTextual());
assertEquals("", root.get("emptyText").textValue());
```

If the contract requires null to be written explicitly, assert `isNull()`. If the contract requires omitting null fields, assert `has(...)` is `false`. Do not rely only on `path(...).isMissingNode()` if you need to distinguish null from missing.

## 4. Checking exact JSON types

Jackson provides node type-checking methods. Commonly used methods include:

| JSON type | Check in JsonNode | Example |
|---|---|---|
| Object | `isObject()` | `{ "id": 1 }` |
| Array | `isArray()` | `[1, 2]` |
| String | `isTextual()` | `"hello"` |
| Integral number | `isIntegralNumber()` | `42` |
| Floating-point/decimal number | `isFloatingPointNumber()` or `isNumber()` | `12.50` |
| Boolean | `isBoolean()` | `true` |
| Null | `isNull()` | `null` |

When a contract only specifies "number", `isNumber()` is usually appropriate. If the contract mandates an integer, use `isIntegralNumber()`. If the contract requires decimal numbers, verify via typed deserialization or the corresponding node APIs while keeping tree model configuration in mind.

Example:

```java
JsonNode quantity = root.get("quantity");
assertNotNull(quantity);
assertTrue(quantity.isIntegralNumber());
assertEquals(3, quantity.intValue());

JsonNode price = root.get("price");
assertNotNull(price);
assertTrue(price.isNumber());
assertEquals(1250.75, price.doubleValue(), 0.000001);
```

For monetary amounts or values needing decimal precision, do not rely solely on `doubleValue()` to verify values. You can read the JSON into `BigDecimal` or use `decimalValue()` and compare with `compareTo(...)`:

```java
BigDecimal actual = root.get("price").decimalValue();
assertEquals(0, new BigDecimal("1250.75").compareTo(actual));
```

The tree model may select specific numeric node types depending on mapper configuration and input tokens. If a test must confirm the exact Java type is `BigDecimal`, deserialize the field into a `BigDecimal` DTO/target type and assert that value directly.

## 5. Checking arrays and nested objects

When a serializer writes a collection, assert that the node is an array, check its element count, order, and each element's shape:

```java
JsonNode items = root.get("items");

assertNotNull(items);
assertTrue(items.isArray());
assertEquals(2, items.size());

JsonNode first = items.get(0);
assertTrue(first.isObject());
assertEquals("P-100", first.get("productCode").asText());
assertTrue(first.get("quantity").isIntegralNumber());
```

If the array has a business-defined order, assert exact element order. If the contract treats the data as an unordered set, avoid tests that depend on the arbitrary iteration order of a `HashSet`; check membership or normalize order before serializing.

For nested objects:

```java
JsonNode shipping = root.get("shippingAddress");
assertTrue(shipping.isObject());
assertEquals("Ho Chi Minh City", shipping.get("city").asText());
assertEquals("VN", shipping.get("countryCode").asText());
```

Checking exact nesting level is important. A `city` field at the root and a `city` field inside `shippingAddress` are two different structures even when values match.

## 6. Example custom serializer for Money

Suppose the domain has a money type:

```java
public record Money(
        String currency,
        BigDecimal amount
) {
}

public record Invoice(
        String invoiceNumber,
        Money total
) {
}
```

The custom serializer writes `Money` as an object with `currency` and `amount`:

```java
public final class MoneySerializer extends StdSerializer<Money> {
    public MoneySerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator gen,
            SerializerProvider provider
    ) throws IOException {
        gen.writeStartObject();
        gen.writeStringField("currency", value.currency());
        gen.writeNumberField("amount", value.amount());
        gen.writeEndObject();
    }
}
```

Register the serializer:

```java
SimpleModule module = new SimpleModule("money-module");
module.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

When serializing:

```java
Invoice invoice = new Invoice(
        "INV-2026-001",
        new Money("USD", new BigDecimal("1250.75"))
);

String json = mapper.writeValueAsString(invoice);
```

Expected JSON:

```json
{
  "invoiceNumber": "INV-2026-001",
  "total": {
    "currency": "USD",
    "amount": 1250.75
  }
}
```

Tests should not merely compare literal strings. Check shape and types:

```java
JsonNode root = mapper.readTree(json);
JsonNode total = root.get("total");

assertTrue(root.isObject());
assertEquals("INV-2026-001", root.get("invoiceNumber").textValue());
assertTrue(total.isObject());
assertEquals("USD", total.get("currency").textValue());
assertTrue(total.get("amount").isNumber());
assertEquals(
        0,
        new BigDecimal("1250.75").compareTo(total.get("amount").decimalValue())
);
```

These assertions confirm the custom serializer writes `Money` as an object, `currency` as a string, and `amount` as a JSON number. If the serializer accidentally uses `writeStringField("amount", ...)`, the `isNumber()` test will fail.

## 7. Verifying readability with the actual target type

After checking the JSON independently, deserialize back into the Java type consumers use:

```java
Invoice restored = mapper.readValue(json, Invoice.class);

assertEquals("INV-2026-001", restored.invoiceNumber());
assertEquals("USD", restored.total().currency());
assertEquals(
        0,
        new BigDecimal("1250.75").compareTo(restored.total().amount())
);
```

In this example, `Money` is a record, so Jackson can deserialize an object containing `currency` and `amount` via its default record/creator mechanism. If the custom serializer produces a shape different from what the deserializer expects, the readback test will catch the mismatch.

If the serializer writes a string or array instead of an object, a matching custom deserializer is needed. Tests should use the same `ObjectMapper`, `ObjectReader`, modules, and features as production. A differently configured test mapper may produce results that do not reflect the application.

## 8. Round-trip tests cannot replace contract tests

A round-trip test typically looks like:

```java
String json = mapper.writeValueAsString(original);
Invoice restored = mapper.readValue(json, Invoice.class);
assertEquals(original, restored);
```

This is a useful check, but it has an important limitation: a serializer and deserializer can both adhere to the same wrong format relative to the external contract.

For example, the contract requires:

```json
{"amount":1250.75}
```

Yet both serializer and deserializer use strings:

```json
{"amount":"1250.75"}
```

Internal round-tripping can still succeed. Another consumer expecting a JSON number will fail.

Therefore, combine:

- **Contract assertions:** verify output JSON against the independent schema/shape.
- **Type assertions:** verify exact token types and values.
- **Readback assertions:** deserialize with the target type and verify the object.
- **Negative assertions:** verify malformed inputs or invalid types are rejected.

Never treat a round-trip test as sole proof that a serializer is correct.

## 9. Using ObjectReader and ObjectWriter to lock test configuration

`ObjectWriter` and `ObjectReader` ensure tests use the exact target type and specialized configuration the application intends:

```java
ObjectWriter writer = mapper.writerFor(Invoice.class);
ObjectReader reader = mapper.readerFor(Invoice.class);

String json = writer.writeValueAsString(invoice);
Invoice restored = reader.readValue(json);
```

This is especially helpful when:

- Root values are serialized through a base type or interface.
- The mapper uses mix-ins, views, or filters.
- Date/time or coercion settings differ per reader/writer.
- The application has multiple output contracts for the same class.

Tests must use the exact reader/writer employed by the endpoint or message consumer. If production calls `writerFor(BaseType.class)` while a test calls `writeValueAsString(value)` directly, the two serialization paths may apply different metadata.

## 10. Verifying the serializer is registered and actually invoked

A common mistake is writing a custom serializer correctly while forgetting to register its module, or testing with a mapper other than the application's mapper. JSON still serializes successfully using the default serializer, so tests fail to detect that the custom serializer never ran.

Module registration example:

```java
SimpleModule module = new SimpleModule("money-module");
module.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = JsonMapper.builder()
        .addModule(module)
        .build();
```

Tests should verify a characteristic produced only by the custom serializer, such as the `{currency, amount}` object shape. If the default serializer produces a different shape, the assertion will fail whenever the module is not registered.

For serializers declared via annotations:

```java
public record InvoiceView(
        String invoiceNumber,
        @JsonSerialize(using = MoneySerializer.class)
        Money total
) {
}
```

Tests must serialize that DTO/property using a mapper with annotations enabled. If `MapperFeature.USE_ANNOTATIONS` is disabled, annotations will not be processed normally.

Avoid merely mocking `JsonGenerator` to verify a few method calls. Mocks can be useful for narrow branches, but testing with a real generator and parsing the output verifies the actual final JSON structure.

## 11. Testing strings, escaping, and field names

A custom serializer may receive data containing quotes, backslashes, newlines, or Unicode. Test with inputs containing special characters:

```java
String input = "He said: \"Hello\"\\next line\nXin chào";
String json = mapper.writeValueAsString(new Message(input));

JsonNode root = mapper.readTree(json);
assertEquals(input, root.get("text").textValue());
```

This test verifies that after serializing and parsing back, the string preserves its original content. Do not assert literal escaped text unless necessary, since Jackson can produce different valid escaping depending on configuration.

If a custom serializer constructs dynamic field names, also test keys containing quotes or special characters. Use `writeFieldName(...)`; never concatenate field names into raw JSON.

## 12. Testing numbers and precision

Numeric serializers should be tested at data-type boundaries:

- Negative integers, zero, and large integers.
- Decimals with trailing scale such as `1.00`.
- Very small or very large values.
- `BigDecimal` values with many digits.
- `float`/`double` near rounding boundaries.
- Non-finite values such as `NaN` and `Infinity` if the model can hold them.

Example testing `BigDecimal`:

```java
BigDecimal amount = new BigDecimal("12345678901234567890.1200");
String json = mapper.writeValueAsString(amount);

BigDecimal restored = mapper.readValue(json, BigDecimal.class);
assertEquals(0, amount.compareTo(restored));
```

If scale is part of the contract, `compareTo(...)` is not enough because `1.0` and `1.00` are numerically equal while having different scales. In that case, also check `scale()` or `equals(...)` depending on what meaning must be preserved.

Do not check numbers by extracting text and comparing strings unless the lexical form is part of the contract. JSON numbers `1`, `1.0`, and `1e0` represent the same numeric value in many contexts while differing lexically.

## 13. Testing dates, times, and timezones

If a custom serializer formats `Instant`, `OffsetDateTime`, or `ZonedDateTime`, check both the JSON type and the temporal details that must be preserved.

For example, when the contract requires a UTC ISO string:

```java
JsonNode timestamp = root.get("occurredAt");
assertTrue(timestamp.isTextual());
assertEquals("2026-11-12T09:30:00Z", timestamp.textValue());
```

When the contract requires preserving the source offset:

```java
OffsetDateTime restored = mapper.readValue(
        "\"2026-11-12T16:30:00+07:00\"",
        OffsetDateTime.class
);

assertEquals(ZoneOffset.ofHours(7), restored.getOffset());
```

If the contract requires preserving `ZoneId`, check `getZone()` after deserializing and verify the Java Time module configuration. Comparing only instants can miss that an offset or `ZoneId` was altered.

Date/time tests should cover UTC, positive/negative offsets, nanoseconds if relevant, and daylight saving time transitions if the application uses regional `ZonedDateTime` values.

## 14. Testing serializers with null and property inclusion

A regular custom serializer for `Money` is not necessarily invoked when a property is null; Jackson may handle null via a separate null serializer. If the contract requires null to be written as JSON null, verify the output:

```java
Invoice invoice = new Invoice("INV-EMPTY", null);
JsonNode root = mapper.readTree(mapper.writeValueAsString(invoice));

assertTrue(root.has("total"));
assertTrue(root.get("total").isNull());
```

If the contract requires omitting null fields:

```java
assertFalse(root.has("total"));
```

These two policies must be configured consistently via `@JsonInclude`, mapper inclusion, or an appropriate custom null serializer. Do not assume a custom serializer automatically determines all null cases.

If a custom serializer overrides `getNullValue(...)` or the application registers a custom null serializer, test that branch independently. Null handling can be a critical part of the API contract.

## 15. Testing collections, maps, and ordering

If a custom serializer writes an array, verify:

- The root or field is indeed an array.
- The element count is right.
- Every element has the right type.
- Element order is right when order matters.
- Empty collections are written as `[]`, `null`, or omitted per the contract.

For maps:

```java
JsonNode attributes = root.get("attributes");
assertTrue(attributes.isObject());
assertEquals("blue", attributes.get("color").textValue());
assertEquals(3, attributes.get("priority").intValue());
```

If map keys are non-String types with a custom key serializer, verify field names are encoded accurately and can be restored by the corresponding key deserializer. Also test that two distinct keys do not encode to the same field name.

Do not assert object property ordering in tests unless the contract truly requires stable bytes/ordering. A JSON object in the data model is an unordered set of members; structural tests should access fields by name. Arrays are ordered, so check order when it carries meaning.

## 16. Testing tokens directly with JsonParser

`JsonNode` is great for structural checks. If a custom serializer must guarantee exact token ordering, produce no extra tokens, or write exactly one root value, you can inspect tokens with `JsonParser`:

```java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    assertEquals(JsonToken.START_OBJECT, parser.nextToken());

    assertEquals(JsonToken.FIELD_NAME, parser.nextToken());
    assertEquals("invoiceNumber", parser.currentName());
    assertEquals(JsonToken.VALUE_STRING, parser.nextToken());

    assertEquals(JsonToken.FIELD_NAME, parser.nextToken());
    assertEquals("total", parser.currentName());
    assertEquals(JsonToken.START_OBJECT, parser.nextToken());

    // Continue checking tokens of the total object.
}
```

Token-level checks are helpful when write order is part of a protocol or a serializer emits complex streaming structures. For most JSON APIs, `JsonNode` assertions are easier to maintain because they do not depend on object field order.

To ensure only one root value exists, enable `DeserializationFeature.FAIL_ON_TRAILING_TOKENS` on the mapper/reader when reading back. If output unintentionally contains multiple root values, the test will catch it.

## 17. Detecting duplicate field names

A serializer might emit the same field name multiple times. Some consumers keep the first value, some keep the last value, and others throw an error. Do not only parse with the default mapper and check `JsonNode`, because when loading into a tree, duplicate entries may have been overwritten.

You can create a parser factory with strict duplicate detection:

```java
JsonFactory strictFactory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper strictMapper = new ObjectMapper(strictFactory);

assertThrows(
        JsonParseException.class,
        () -> strictMapper.readTree(json)
);
```

This test can verify that serializer output has no duplicate member names. If a contract allows duplicate fields (generally discouraged), define clearly how consumers handle them; in most APIs, duplicate fields should be rejected.

## 18. Testing readability with valid and invalid inputs

Readback tests should cover normal data and edge cases:

- Missing required fields.
- Fields containing JSON null.
- Fields with the wrong token type, such as a string instead of a number.
- Unknown enums or discriminators.
- Numbers exceeding Java type range.
- Malformed dates/times or missing offsets.
- Incorrectly nested object/array structures.
- Trailing root tokens.

Example testing wrong numeric type:

```java
String invalid = """
        {
          "invoiceNumber": "INV-1",
          "total": "1250.75",
          "paid": true
        }
        """;

assertThrows(
        JsonProcessingException.class,
        () -> mapper.readerFor(Invoice.class).readValue(invalid)
);
```

This snippet is only accurate if the mapper is strictly configured not to coerce strings to numbers and the DTO/serializer contract expects `total` to be a `Money` object as in the earlier example. Adjust target types and coercion rules to match your real contract; do not copy exception assertions without verifying mapper configuration.

With custom deserializers, verify the appropriate exception type/message when data is invalid. Avoid catching every error and returning a default object, as that causes invalid input to be accepted silently.

## 19. Using JUnit 5 for a complete test suite

The following example combines structure, type, value, and readback checks for the custom `MoneySerializer`:

```java
class MoneySerializerTest {
    private final ObjectMapper mapper = JsonMapper.builder()
            .addModule(moneyModule())
            .build();

    private static SimpleModule moneyModule() {
        SimpleModule module = new SimpleModule("money-module");
        module.addSerializer(Money.class, new MoneySerializer());
        return module;
    }

    @Test
    void writesExpectedStructureAndTypes() throws Exception {
        Invoice invoice = new Invoice(
                "INV-2026-001",
                new Money("USD", new BigDecimal("1250.75"))
        );

        String json = mapper.writeValueAsString(invoice);
        JsonNode root = mapper.readTree(json);

        assertTrue(root.isObject());
        assertEquals("INV-2026-001", root.get("invoiceNumber").textValue());

        JsonNode total = root.get("total");
        assertTrue(total.isObject());
        assertEquals("USD", total.get("currency").textValue());
        assertTrue(total.get("amount").isNumber());
        assertEquals(
                0,
                new BigDecimal("1250.75").compareTo(total.get("amount").decimalValue())
        );
    }

    @Test
    void canReadSerializedValueBack() throws Exception {
        Invoice invoice = new Invoice(
                "INV-2026-001",
                new Money("USD", new BigDecimal("1250.75"))
        );

        String json = mapper.writeValueAsString(invoice);
        Invoice restored = mapper.readerFor(Invoice.class).readValue(json);

        assertEquals(invoice.invoiceNumber(), restored.invoiceNumber());
        assertEquals(invoice.total().currency(), restored.total().currency());
        assertEquals(0, invoice.total().amount().compareTo(restored.total().amount()));
    }
}
```

The two tests serve different purposes. The first checks the JSON contract directly. The second confirms Jackson can read the output back into Java types. Keeping only the second test risks overlooking a wrong format understood by both serializer and deserializer.

## 20. Using parameterized tests for multiple cases

When a serializer has many boundary values, JUnit 5 parameterized tests help verify the same contract across many inputs:

```java
@ParameterizedTest
@CsvSource({
        "USD, 0.00",
        "USD, 1.25",
        "EUR, 999999.99",
        "JPY, 1000"
})
void writesMoneyAsObject(String currency, String amountText) throws Exception {
    Money money = new Money(currency, new BigDecimal(amountText));

    String json = mapper.writeValueAsString(money);
    JsonNode root = mapper.readTree(json);

    assertTrue(root.isObject());
    assertEquals(currency, root.get("currency").textValue());
    assertTrue(root.get("amount").isNumber());
    assertEquals(
            0,
            new BigDecimal(amountText).compareTo(root.get("amount").decimalValue())
    );
}
```

If inputs contain commas, quotes, or Unicode, use `@MethodSource` to supply objects instead of trying to encode them into CSV. Parameterized tests are especially effective for formatting, enum, date/time, and key-encoding serializers.

## 21. Validating against JSON Schema or contract fixtures

For APIs with an independent schema, you can validate output with a JSON Schema validator. A schema describes root type, required fields, property types, array item shapes, enums, and constraints.

Example simplified schema for an invoice:

```json
{
  "type": "object",
  "required": ["invoiceNumber", "total", "paid"],
  "properties": {
    "invoiceNumber": {"type": "string"},
    "total": {
      "type": "object",
      "required": ["currency", "amount"],
      "properties": {
        "currency": {"type": "string"},
        "amount": {"type": "number"}
      }
    },
    "paid": {"type": "boolean"}
  }
}
```

Schema tests complement `JsonNode` assertions, particularly when contracts are shared across consumers or teams. Schemas do not replace testing custom serializer logic, and validators must use the exact dialect/format published by the contract.

Golden fixtures are also useful when output must match an approved sample payload. Parse fixtures and compare structures unless whitespace or field order is part of the contract. Only compare literal bytes/strings when lexical formatting is truly required.

## 22. Do not depend on property ordering unless required by the contract

JSON objects should not be treated as ordered field lists in most API contracts. A test like this is usually overly brittle:

```java
assertEquals(
        "{\"invoiceNumber\":\"INV-1\",\"paid\":true}",
        json
);
```

A mere pretty-printer change or property-ordering change breaks the test even though data has not changed.

Usually, assert instead:

```java
JsonNode root = mapper.readTree(json);
assertEquals("INV-1", root.get("invoiceNumber").textValue());
assertTrue(root.get("paid").booleanValue());
```

If output is used for canonical bytes, signatures, or hashes where ordering is part of the algorithm, test canonical bytes according to that specification. Do not use an arbitrary string test as a substitute for canonicalization verification.

## 23. Testing serializers with context or dynamic attributes

Some serializers use `SerializerProvider`, `BeanProperty`, annotations, or context attributes to alter writing behavior. For example, a serializer might need a default currency or per-property formatting.

In those cases, tests must set up the exact `ObjectWriter`/mapper context used in production:

```java
ObjectWriter writer = mapper.writer()
        .withAttribute("defaultCurrency", "USD");

String json = writer.writeValueAsString(value);
```

If a serializer requires `ContextualSerializer`, tests should serialize through the real DTO property rather than invoking the serializer directly. This ensures Jackson calls `createContextual(...)` with the corresponding property metadata.

Do not rely on shared mutable state in a singleton serializer to pass data across requests. Concurrent tests or multi-property tests can expose state leakage. Serializers should generally be stateless; per-call context should be passed via provider/writer attributes or the contextual mechanism.

## 24. Testing module effects and registration order

An application may register multiple modules, mix-ins, and custom serializers. The final configuration can affect which serializer is chosen. Build the mapper in tests along the same factory/configuration path as production.

An integration test should verify:

- Custom modules are registered.
- Annotations or mix-ins are enabled.
- The custom serializer is selected for the right types/properties.
- Default serializers do not override unexpectedly.
- The mapper is not reconfigured after being put into use.
- `ObjectWriter`/`ObjectReader` are used with the right types by endpoints.

If the project has an `ObjectMapper` factory class or Spring configuration, use that exact bean/configuration in integration tests instead of creating a new mapper with `new ObjectMapper()` and manually registering only some modules.

## 25. Testing errors and messages from custom serializers

A custom serializer may detect invalid data before writing:

```java
if (value.amount().signum() < 0) {
    throw JsonMappingException.from(
            gen,
            "Money amount must not be negative"
    );
}
```

Tests should verify that invalid input is rejected:

```java
Money invalid = new Money("USD", new BigDecimal("-1.00"));

assertThrows(
        JsonMappingException.class,
        () -> mapper.writeValueAsString(invalid)
);
```

If the contract permits negative amounts, remove this rule and verify the value is written properly. Tests must reflect real business rules rather than adding artificial restrictions just to make a serializer easier to write.

If exceptions are wrapped in `JsonMappingException` or `JsonProcessingException`, inspect the cause when distinguishing serializer errors from I/O errors. Avoid relying on long full messages that can vary across Jackson versions; prefer exception types and stable message fragments controlled by the application.

## 26. Common testing mistakes

| Poor test | Issue | Improvement |
|---|---|---|
| Only asserting JSON is non-null | Does not verify structure | Parse into `JsonNode` and check root/fields |
| Only calling `readTree` | Parseable JSON with wrong types still passes | Assert `isTextual`, `isNumber`, `isBoolean`, `isArray`, etc. |
| Only round-tripping and comparing objects | Serializer and deserializer may both be wrong | Add independent contract assertions |
| Comparing the entire JSON string | Brittle to whitespace/property order | Compare trees unless byte order is the contract |
| Using `asInt()` to verify numbers | Can mask string coercion or defaults | Check `isIntegralNumber()` first |
| Only testing normal values | Misses null, empty, precision, and Unicode | Use boundary/parameterized tests |
| Testing with a custom mapper unlike production | Misses real modules/features | Use the production mapper bean or factory |
| Parsing tree without strict duplicate detection | Duplicate fields may have been overwritten | Use a parser with `STRICT_DUPLICATE_DETECTION` |
| Ignoring trailing tokens | Can accept multiple root values | Enable `FAIL_ON_TRAILING_TOKENS` where appropriate |
| Mocking `JsonGenerator` for the entire test | Does not check the final JSON | Use a real generator and parse output |

## 27. Checklist for testing custom serializers

For each custom serializer, follow this sequence:

1. Write a representative input and define the expected JSON contract with clear examples.
2. Serialize using the real production mapper/writer.
3. Parse the output into a `JsonNode`.
4. Verify root type, required fields, omitted fields, and nesting levels.
5. Verify token types for strings, numbers, booleans, nulls, arrays, and objects.
6. Verify values, precision, null policy, escaping, and array ordering if meaningful.
7. Deserialize using `ObjectReader` and the real target type.
8. Compare the restored object with source data per domain rules.
9. Test boundary inputs and invalid inputs; verify errors are reported properly.
10. Where required by the contract, check duplicate fields, trailing tokens, or JSON Schema.
11. Only compare literal bytes/strings when lexical representation is genuinely part of the contract.

Not every serializer needs dozens of identical tests. Focus on the decisions the serializer itself makes: changing shapes, renaming fields, formatting scalars, filtering fields, writing nulls, converting keys, or handling subtypes.

## 28. Key takeaways

Testing a custom serializer must confirm that JSON output has the right structure, the right token types, and can be read back by consumers. `JsonNode` verifies objects/arrays, fields, null/missing, and value types without depending on whitespace. `ObjectReader` or `readValue(...)` verifies deserialization into target Java types.

Round-tripping is necessary but insufficient because serializer and deserializer can share a mistaken format. Add independent contract assertions, verify numbers/`BigDecimal` and dates/times with exact types, test nulls/escaping/collections/unknown values, and use strict duplicate detection where needed. Use mappers/modules/writers matching production, and only compare literal JSON strings when ordering, whitespace, or byte encoding genuinely belongs to the contract.

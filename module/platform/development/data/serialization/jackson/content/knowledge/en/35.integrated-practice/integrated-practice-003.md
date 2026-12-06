# Preserving Monetary Amounts, Timestamps, and Identifiers Across Round-Trips

In a Java application, Jackson frequently converts DTOs to JSON for storage or exchange, then reads the JSON back into objects. A seemingly simple round-trip can still corrupt data if the application does not clearly specify how monetary amounts, timestamps, and identifiers are represented. Common bugs include using `double` for money, losing precision when JavaScript clients read large integers, turning codes with leading zeros into numbers, or shifting timestamps due to timezone and sub-second precision differences.

To ensure data preserves its meaning across round-trips, you must design a JSON contract for each value group, choose appropriate Java types, configure Jackson consistently, and test with boundary data. **Successful serialization does not mean data was preserved.** Values must be compared according to their true semantics: money by arithmetic value and specified scale, timestamps by instant/offset/precision, and identifiers by exact character string.

This lesson focuses on three data groups that frequently cause bugs in business systems: money, timestamps, and identifiers. The examples use Jackson Databind with JSON, though the contract principles also apply when data is stored in databases, sent over message brokers, or consumed by non-Java clients.

## 1. What Must a Round-Trip Preserve?

A basic round-trip:

```text
Java object
    │
    ▼
ObjectMapper.writeValueAsString(...)
    │
    ▼
JSON payload
    │
    ▼
ObjectMapper.readValue(...)
    │
    ▼
New Java object
```

Expressed in code:

```java
String json = mapper.writeValueAsString(original);
Payment restored = mapper.readValue(json, Payment.class);
```

For a simple object, we often check `equals`. However, this comparison is only meaningful if the model's `equals` accurately reflects its semantics. For example, `BigDecimal.equals` distinguishes scale; byte arrays inside records are compared by identity; `LocalDateTime` lacks a timezone; and a numeric ID may have already lost leading zeros before the object was constructed.

Therefore, preservation conditions must be defined per field:

| Data Group | What Must Be Preserved |
| --- | --- |
| Monetary amount | Exact value, currency, scale/rounding rules, and unit |
| Timestamp | Instant, contracted offset/timezone, and precision |
| Identifier | All characters, including leading zeros, casing, and separators |
| Large integer | Full value, not rounded by consumers |
| Optional value | Distinguish missing, null, zero, and empty if required by business rules |

Do not assume JSON number, JSON string, and Java types are interchangeable representations. Wire types are part of the API contract.

## 2. Choose the Right Java Types Before Configuring Jackson

Jackson can only preserve data that the Java type still retains. If data has already been rounded or truncated before `writeValue` is called, the serializer cannot recover it.

Money example:

```java
double amount = 0.1 + 0.2;
System.out.println(amount); // May print 0.30000000000000004
```

The precision error occurred in binary floating-point arithmetic. Converting that value to JSON does not turn it into an exact decimal.

Use `BigDecimal` for money and decimals requiring exact precision:

```java
BigDecimal amount = new BigDecimal("0.30");
```

Never construct a `BigDecimal` from a `double` expression if you want the expected decimal value:

```java
// Do not use for money:
BigDecimal wrong = new BigDecimal(0.1);

// Use a decimal string or an accurately parsed value:
BigDecimal correct = new BigDecimal("0.1");
```

For timestamps, choose the type by meaning:

- **Instant**: a single point on the UTC timeline, suitable for event timestamps and record creation times.
- **OffsetDateTime**: a point in time paired with a specific UTC offset, such as `+07:00`.
- **ZonedDateTime**: a point in time tied to a timezone region with historical rules, such as `Asia/Ho_Chi_Minh`.
- **LocalDate**: a calendar date without a time of day.
- **LocalDateTime**: a local date and time without an offset/timezone.

For identifiers, prefer `String` or a value object wrapping a `String` when the ID is a code rather than an arithmetic quantity. For instance, `"0001042"` and `"1042"` can be two distinct codes despite having the same numeric value.

## 3. Preserving Monetary Amounts with `BigDecimal`

### 3.1. Why Not Use `float` or `double`?

`float` and `double` store numbers in binary floating-point representation. Many finite decimal fractions cannot be represented exactly in binary. This can cause cumulative errors during addition, subtraction, multiplication, or division.

Example:

```java
double total = 0.1 + 0.2;
System.out.println(total); // 0.30000000000000004
```

If this value is serialized, the JSON may contain a longer number than intended by business rules. If the client parses it into binary floating point, the error persists.

For money, use:

```java
BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = unitPrice.multiply(quantity);
```

Decimal arithmetic results are exact according to the operands' values and scales.

### 3.2. Do Not Construct `BigDecimal` from `double`

These two constructions are not equivalent:

```java
BigDecimal fromText = new BigDecimal("0.1");
BigDecimal fromDouble = new BigDecimal(0.1);
```

`fromText` preserves the exact decimal `0.1`. `fromDouble` receives a binary floating-point value already rounded before constructing `BigDecimal` and may contain unexpected trailing digits.

If the input source is a JSON decimal, deserialize directly into a `BigDecimal` field:

```java
public record InvoiceLine(
    String sku,
    BigDecimal unitPrice,
    int quantity
) {}
```

```java
InvoiceLine line = mapper.readValue(json, InvoiceLine.class);
```

Do not read the value as a `double` and then convert it to `BigDecimal`.

### 3.3. `BigDecimal` Has Both Value and Scale

`BigDecimal` represents a value using an unscaled integer and a scale. Thus, two values can be numerically equal while failing `equals`:

```java
BigDecimal a = new BigDecimal("19.9");
BigDecimal b = new BigDecimal("19.90");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));         // false
System.out.println(a.scale());           // 1
System.out.println(b.scale());           // 2
```

Decide whether scale belongs to the contract:

- If only arithmetic value matters, use `compareTo` in assertions.
- If money must always have two decimal places, validate scale or normalize at the business boundary.
- If scale represents measurement precision, do not arbitrarily strip trailing zeros.
- If the system keeps the original scale for auditing, retain lexical/scale representation per policy.

Do not call `stripTrailingZeros` unconditionally if scale is information that must be preserved. That method alters scale and can sometimes produce exponential notation.

### 3.4. Choosing JSON Number or JSON String for Money

There are two common representations.

JSON number:

```json
{
  "amount": 19.95,
  "currency": "USD"
}
```

JSON string:

```json
{
  "amount": "19.95",
  "currency": "USD"
}
```

JSON number works well when the contract specifies decimal semantics and consumers have precision-preserving parsers. JavaScript `Number` uses binary floating point, so consumers can lose precision with decimals or large numbers. JSON string fits well when preserving lexical decimals across multiple systems, provided consumers parse it with a decimal type and the schema declares the field as a string.

Do not switch between number and string arbitrarily, as that changes the wire type. Pick one based on consumers and version it if a change is required.

### 3.5. `Money` Must Contain Both Amount and Currency

A bare number like `19.95` is insufficient to describe money without knowing the currency. `19.95 USD`, `19.95 EUR`, and `19.95 VND` have different meanings.

A value object can be used:

```java
public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
```

Response DTO:

```java
public record MoneyResponse(
    BigDecimal amount,
    String currency
) {}
```

Mapping:

```java
MoneyResponse toResponse(Money money) {
    return new MoneyResponse(
        money.amount(),
        money.currency().getCurrencyCode()
    );
}
```

JSON:

```json
{
  "amount": 1250.00,
  "currency": "VND"
}
```

If the application needs a scale rule per currency, define it in the domain layer or money policy. Never assume every currency has two decimal digits. Also never use locale display formats like `1.250,00 ₫` as machine-readable exchange data.

### 3.6. Rounding Is a Business Decision

Division operations can produce non-terminating decimals. Specify scale and rounding mode at the right business step:

```java
BigDecimal taxRate = new BigDecimal("0.10");
BigDecimal tax = new BigDecimal("19.95")
    .multiply(taxRate)
    .setScale(2, RoundingMode.HALF_UP);
```

Do not let the serializer round monetary amounts itself. Serialization should reflect the value already decided by the domain. If rounding occurs in a custom serializer, other output paths like databases, messages, or exports can produce different results.

### 3.7. Configuring Jackson for `BigDecimal`

For fields typed as `BigDecimal`, Jackson Databind can serialize to a JSON number and deserialize directly back into `BigDecimal`:

```java
ObjectMapper mapper = JsonMapper.builder()
    .build();

public record Payment(
    String paymentId,
    BigDecimal amount,
    String currency
) {}

Payment payment = mapper.readValue(
    """
    {
      "paymentId": "pay-1001",
      "amount": 19.9500,
      "currency": "USD"
    }
    """,
    Payment.class
);
```

For untyped data like `Object` or `Map<String, Object>`, JSON floating numbers may map to `Double` by default. If `BigDecimal` is needed for floating values in untyped binding, consider `USE_BIG_DECIMAL_FOR_FLOATS`:

```java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
    .build();
```

This setting affects untyped number handling; it does not replace declaring business fields as `BigDecimal`. Check the actual runtime types when reading into a `Map` or `Object`.

### 3.8. Testing Monetary Amounts

Fixtures should include cases for:

- Small values like `0.01`.
- Values with trailing zeros like `19.9500`.
- Large values.
- Negative values if permitted by business rules.
- Zero.
- Different scales.
- Numbers with exponent notation if producers might emit them.
- Out-of-bounds or mistyped values.

Example:

```java
@Test
void preservesMoneyValueAndScaleThroughJson() throws Exception {
    Payment original = new Payment(
        "pay-1001",
        new BigDecimal("19.9500"),
        "USD"
    );

    String json = mapper.writeValueAsString(original);
    Payment restored = mapper.readValue(json, Payment.class);

    assertEquals(original.paymentId(), restored.paymentId());
    assertEquals(0, original.amount().compareTo(restored.amount()));
    assertEquals(original.amount().scale(), restored.amount().scale());
    assertEquals(original.currency(), restored.currency());
}
```

If scale is not part of the contract, remove the scale assertion and use `compareTo`. If scale is meaningful, keep the separate assertion as shown.

## 4. Preserving Timestamps and Timezones

### 4.1. Distinguishing `Instant`, `OffsetDateTime`, and `LocalDateTime`

Three frequently confused types:

```java
Instant instant = Instant.parse("2026-11-12T03:30:00Z");

OffsetDateTime offset = OffsetDateTime.parse(
    "2026-11-12T10:30:00+07:00"
);

LocalDateTime local = LocalDateTime.parse(
    "2026-11-12T10:30:00"
);
```

- `Instant` identifies a unique point on the UTC timeline.
- `OffsetDateTime` identifies a point in time together with an offset.
- `LocalDateTime` is only a date/time on a local wall clock; it does not uniquely identify an instant.

`2026-11-12T03:30:00Z` and `2026-11-12T10:30:00+07:00` represent the exact same instant. However, if the contract must retain the original offset, comparing only instants is insufficient.

`LocalDateTime` should not be used for system-wide event timestamps when consumers need to know the exact occurrence time. It fits local appointments or calendar times not yet bound to a timezone, though a separate timezone rule is needed when converting to an instant.

### 4.2. Choosing JSON Representations for Timestamps

Readable ISO-8601 string form:

```json
{
  "occurredAt": "2026-11-12T03:30:00Z"
}
```

Numeric timestamp form:

```json
{
  "occurredAt": 1794454200
}
```

Numeric timestamps must clearly specify epoch and units:

- Epoch seconds.
- Epoch milliseconds.
- Whether fractional seconds exist.
- Whether the value is UTC.

If consumers do not know the unit, the same number can be misinterpreted by a factor of a thousand. For public APIs, ISO-8601 UTC strings are usually clearer and avoid epoch unit ambiguity.

### 4.3. Registering `JavaTimeModule`

Jackson uses the `jackson-datatype-jsr310` module to support `java.time` types.

Maven dependency when using the Jackson BOM:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
```

Mapper configuration:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

With this setup, Java Time types are typically written as ISO strings instead of numeric/array timestamps. Exact shapes depend on the data type and version/module; keep fixtures for each type used.

With Spring Boot, the mapper may be auto-configured and the module auto-registered via dependencies. Avoid creating separate mappers outside the application configuration if you want consistent behavior.

### 4.4. `Instant` Is a Good Choice for Event Timestamps

DTO example:

```java
public record AuditEvent(
    String eventId,
    Instant occurredAt
) {}
```

JSON:

```json
{
  "eventId": "evt-2001",
  "occurredAt": "2026-11-12T03:30:00Z"
}
```

`Instant` does not store a region timezone or original offset; it stores a point on the timeline. If business rules need to know which region the user entered the time in, store the zone ID or offset as a separate field.

Appointment example:

```java
public record Appointment(
    LocalDateTime localStart,
    String zoneId
) {}
```

JSON:

```json
{
  "localStart": "2026-11-12T10:30:00",
  "zoneId": "Asia/Ho_Chi_Minh"
}
```

When converting to `Instant`, use the corresponding `ZoneId` and define a policy for ambiguous or nonexistent times caused by daylight saving time in regions with DST. Do not assume `LocalDateTime` inherently carries a timezone.

### 4.5. Offsets Are Not Timezone Regions

An offset like `+07:00` is only the difference from UTC at a specific instant. A Zone ID like `Asia/Ho_Chi_Minh` represents a region's set of time rules, which can include historical changes or future policies.

If you only need the instant, store `Instant`. If you need to preserve the client-sent offset, store `OffsetDateTime`. If you need to reconstruct local schedules under regional rules, store the zone ID alongside local date/time or an appropriate time model.

Do not store just `+07:00` if business logic requires regional rules. Also never use the server's local timezone as an implicit default across payloads.

### 4.6. Sub-Second Precision

Java `Instant` supports nanosecond precision. Other systems may retain only milliseconds or microseconds. When serializing and deserializing with Jackson, define the contract precision and test it.

Example:

```java
Instant original = Instant.parse("2026-11-12T03:30:00.123456789Z");
```

If a database column retains only milliseconds, data can be truncated before Jackson reads it back. If a client parses timestamps into a millisecond-only type, precision can also be lost on the client.

Do not use string comparison if the contract only requires the same instant after rounding to the published precision. However, if the API must retain nanoseconds, check both fractional digits and parsed values.

### 4.7. `@JsonFormat` and Explicit Formats

`@JsonFormat` can be used when the contract requires a specific pattern:

```java
public record LegacyEvent(
    @JsonFormat(
        shape = JsonFormat.Shape.STRING,
        pattern = "yyyy-MM-dd'T'HH:mm:ssXXX"
    )
    OffsetDateTime occurredAt
) {}
```

Be careful with patterns lacking an offset/timezone. A date-time-only timestamp cannot uniquely determine an instant. If a custom pattern is used, document the timezone/offset policy and test two-way parsing/serialization.

Do not mix multiple formats on the same field without a migration policy. If reading both old numeric timestamps and new ISO strings is needed, use versioned DTOs or a controlled custom deserializer.

### 4.8. Testing Timestamps

A test for `Instant`:

```java
@Test
void preservesInstantThroughJson() throws Exception {
    AuditEvent original = new AuditEvent(
        "evt-2001",
        Instant.parse("2026-11-12T03:30:00.123456789Z")
    );

    String json = mapper.writeValueAsString(original);
    AuditEvent restored = mapper.readValue(json, AuditEvent.class);

    assertEquals(original.eventId(), restored.eventId());
    assertEquals(original.occurredAt(), restored.occurredAt());
}
```

For `OffsetDateTime`, if retaining the original offset is required, check the offset as well:

```java
assertEquals(
    original.occurredAt().getOffset(),
    restored.occurredAt().getOffset()
);
```

If only the same instant is required, compare `toInstant`. If the same local wall time and zone ID are needed, check those components individually. Assertions must reflect the contract rather than choosing the most convenient comparison.

## 5. Preserving Identifiers

### 5.1. IDs Are Codes, Not Arithmetic Numbers

Values such as:

- Customer code `"0001042"`.
- Account number `"001234567890"`.
- Postal code `"700000"`.
- Product SKU `"000-A12"`.
- UUID `"8f14e45f-ea4a-4f2b-9a3b-8c0e2f4d6a10"`.

are typically identifiers. You do not add, subtract, or multiply them. Using `String` preserves leading zeros, hyphens, and letters.

If `"0001042"` is read into integer `1042`, the original information is lost. When serializing back, Jackson cannot know how many zeros to prepend.

### 5.2. Large Integers and JavaScript `Number`

Java `long` can hold integers larger than JavaScript `Number`'s safe integer range. JavaScript `Number` accurately represents every integer only within:

```text
-(2^53 - 1) to +(2^53 - 1)
```

If an API sends IDs as JSON numbers beyond this limit, JavaScript clients can round them when parsing JSON. For example:

```json
{
  "id": 9007199254740993
}
```

A Java backend can deserialize this accurately into `long`, but a browser or Node.js using `JSON.parse` may fail to preserve that exact integer.

For large IDs exchanged across multiple languages, JSON strings are usually safer:

```json
{
  "id": "9007199254740993"
}
```

This is a wire contract decision. If the current field is a number, changing it to a string is a breaking change requiring client migration/versioning.

### 5.3. Serializing `Long` as String When Required by the Contract

If the domain uses `Long` but the JSON contract requires string IDs, a `String` DTO can be used:

```java
public record CustomerResponse(
    String id,
    String displayName
) {}
```

Mapping:

```java
new CustomerResponse(
    Long.toString(customer.getId()),
    customer.getDisplayName()
);
```

Or use `ToStringSerializer` on the field:

```java
public record CustomerResponse(
    @JsonSerialize(using = ToStringSerializer.class)
    Long id,
    String displayName
) {}
```

The `String` DTO approach usually makes the wire type clearer. When reading back, use `Long.parseLong` at the boundary if the domain genuinely requires `Long`; validate range and format before converting.

### 5.4. UUIDs and Fixed-Format Codes

UUIDs should be exchanged as canonical strings:

```java
UUID id = UUID.fromString(
    "8f14e45f-ea4a-4f2b-9a3b-8c0e2f4d6a10"
);
```

Jackson can serialize `UUID` into a string. If the application requires lowercase, hyphenated form, or a specific representation, specify it in the contract and test the output.

Do not normalize IDs by trimming, uppercasing/lowercasing, or stripping separators if the source system considers those characters significant. Some identifier types are case-insensitive, but that must be a rule of the identifier itself rather than a general assumption.

### 5.5. Value Objects for IDs

Dedicated types can be created to prevent passing the wrong kind of ID:

```java
public record CustomerId(String value) {
    public CustomerId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("CustomerId is blank");
        }
    }
}
```

One way to map a scalar JSON string is with `@JsonValue` and `@JsonCreator`:

```java
public record CustomerId(String value) {

    @JsonValue
    public String value() {
        return value;
    }

    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static CustomerId fromJson(String value) {
        return new CustomerId(value);
    }
}
```

JSON:

```json
{
  "customerId": "0001042"
}
```

The Java field can use `CustomerId`, while the wire representation stays a string. Test both deserialization and serialization, especially with null, empty, whitespace, and invalid codes.

### 5.6. Do Not Use Numeric Keys for IDs If Lexical Form Matters

JSON object property names are always strings. However, if code parses `Map` keys into `Integer` or `Long`, the lexical form can be lost.

Example:

```json
{
  "accounts": {
    "0012": "active",
    "12": "closed"
  }
}
```

If keys are converted to integers, both keys can collapse to the numeric value `12`. Use `Map<String, ...>` if keys are codes. If a custom key type is needed, write a key deserializer that preserves the original string and validates format.

## 6. Putting Money, Timestamps, and IDs Together in One DTO

A payment model can be defined as:

```java
public record PaymentEvent(
    String paymentId,
    String customerId,
    BigDecimal amount,
    String currency,
    Instant occurredAt
) {}
```

JSON contract:

```json
{
  "paymentId": "pay-0001042",
  "customerId": "cus-9007199254740993",
  "amount": 1250.00,
  "currency": "VND",
  "occurredAt": "2026-11-12T03:30:00Z"
}
```

Intentional choices:

- IDs are strings to preserve formatting and avoid client safe-integer limits.
- Amount is decimal, bypassing `double`.
- Currency is an ISO 4217 code.
- Timestamp is an ISO-8601 UTC string to avoid epoch unit ambiguity.

DTOs should not contain locale display formatting. For instance, `1.250,00 ₫` fits UI display but not wire values if consumers must compute with them.

## 7. Consistent `ObjectMapper` Configuration

A mapper for the model above:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

In a Spring Boot application, use the mapper managed by the application context and register modules through shared configuration mechanisms. Do not create a custom mapper for one controller if it has features differing from the mapper used elsewhere.

Once the mapper is in use, avoid mutating its configuration. Build the mapper, register modules, and configure features at startup; then reuse the thread-safe mapper.

You can create typed `ObjectReader`/`ObjectWriter` instances or per-feature variants if an endpoint has a different contract:

```java
ObjectWriter paymentWriter =
    mapper.writerFor(PaymentEvent.class);

ObjectReader paymentReader =
    mapper.readerFor(PaymentEvent.class);
```

Readers/writers encapsulate the target type and certain configurations for a specific boundary. They do not substitute for defining the schema.

## 8. Custom Serializers/Deserializers Only When Required by the Contract

If `Money` has a special wire format, a custom serializer/deserializer can be written. However, avoid writing custom code when `BigDecimal` and a simple DTO already satisfy the contract.

Example serializing `Money` into an object with `amount` and `currency`:

```java
public final class MoneySerializer
        extends JsonSerializer<Money> {

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeNumberField("amount", value.amount());
        generator.writeStringField(
            "currency",
            value.currency().getCurrencyCode()
        );
        generator.writeEndObject();
    }
}
```

The deserializer must read the proper decimal type, without converting via `double`:

```java
public final class MoneyDeserializer
        extends JsonDeserializer<Money> {

    @Override
    public Money deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        JsonNode node = parser.getCodec().readTree(parser);

        BigDecimal amount = node.get("amount").decimalValue();
        Currency currency = Currency.getInstance(
            node.get("currency").textValue()
        );

        return new Money(amount, currency);
    }
}
```

This example illustrates basic mapping; production code must check missing/null fields, wrong node types, precision, valid currencies, and exception messages. If legacy schemas must be supported, the deserializer must have an explicit policy instead of silently guessing.

For custom timestamps, avoid using the JVM default timezone. For custom IDs, preserve the original string and validate instead of parsing as numbers when codes lack numeric semantics.

## 9. Round-Trip Test for the Entire DTO

A combined test:

```java
class PaymentEventSerializationTest {

    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

    @Test
    void preservesMoneyTimeAndIdentifiers() throws Exception {
        PaymentEvent original = new PaymentEvent(
            "pay-0001042",
            "cus-9007199254740993",
            new BigDecimal("1250.00"),
            "VND",
            Instant.parse("2026-11-12T03:30:00.123456789Z")
        );

        String json = mapper.writeValueAsString(original);
        PaymentEvent restored =
            mapper.readValue(json, PaymentEvent.class);

        assertEquals(original.paymentId(), restored.paymentId());
        assertEquals(original.customerId(), restored.customerId());
        assertEquals(0, original.amount().compareTo(restored.amount()));
        assertEquals(original.amount().scale(), restored.amount().scale());
        assertEquals(original.currency(), restored.currency());
        assertEquals(original.occurredAt(), restored.occurredAt());
    }
}
```

This test verifies:

- IDs with leading zeros remain intact.
- IDs exceeding JavaScript's safe integer range remain strings.
- `BigDecimal` retains value and scale per the contract.
- Currency is not dropped.
- `Instant` preserves full nanosecond precision.

If the contract only requires preserving monetary value without requiring scale, you can omit the scale assertion. If timestamps only retain milliseconds, normalize expected values to milliseconds before comparing and document that limit.

## 10. Testing Lexical JSON vs. Semantic Values

There are two distinct kinds of tests.

**Lexical/contract tests** verify the JSON has the published types and shape:

- `paymentId` is a string.
- `amount` is a number or string per the contract.
- `currency` is a string.
- `occurredAt` is an ISO string or numeric timestamp per the contract.
- No unexpected fields appear.

**Semantic round-trip tests** read the JSON back into objects and compare meaning:

- Decimal has exact value/scale.
- Instant has exact point in time/precision.
- IDs retain exact characters.
- Currency retains exact code.

Example tree verification:

```java
JsonNode tree = mapper.readTree(json);

assertTrue(tree.get("paymentId").isTextual());
assertTrue(tree.get("customerId").isTextual());
assertTrue(tree.get("amount").isNumber());
assertTrue(tree.get("currency").isTextual());
assertTrue(tree.get("occurredAt").isTextual());
```

Tree tests verify wire types. They do not replace deserialization tests. A field can be a string of the right type yet hold an improperly normalized ID; semantic assertions catch that.

## 11. Testing Boundary Data and Error Cases

Do not test only one sample payment. Maintain fixtures for:

| Group | Data to Test |
| --- | --- |
| Money | zero, negative, large numbers, scale 0/2/4, trailing zeros, decimal exponents |
| Currency | valid codes, unsupported codes, missing currency |
| Instant | UTC, offsets, fractional seconds, pre-epoch timestamps |
| LocalDate | month-end, leap year, invalid dates |
| LocalDateTime | missing zone, invalid zone ID, ambiguous times during DST transitions |
| ID | leading zeros, uppercase/lowercase, hyphens, Unicode if permitted by contract |
| Long ID | values near and beyond ±(2^53−1) |
| Missing/null | absent field, explicit null, empty string |
| Invalid | wrong number type, malformed timestamp, empty ID |

Example testing that IDs are not trimmed:

```java
@Test
void preservesIdentifierCharacters() throws Exception {
    IdentifierDto original = new IdentifierDto(" 000-A12 ");

    String json = mapper.writeValueAsString(original);
    IdentifierDto restored =
        mapper.readValue(json, IdentifierDto.class);

    assertEquals(original.id(), restored.id());
}
```

If the contract forbids leading/trailing whitespace, the proper test should verify the input is rejected or normalized according to published rules. Never let the serializer alter IDs implicitly.

## 12. Do Not Confuse Null, Zero, and Missing

For money, the following states can differ:

```json
{}
```

```json
{
  "amount": null
}
```

```json
{
  "amount": 0
}
```

```json
{
  "amount": 0.00
}
```

- Missing may mean the field was not provided.
- Null may mean undefined or not applicable.
- Zero is a monetary value of zero.
- `0.00` may carry scale 2 per the contract.

For timestamps, missing differs from null and from epoch zero. For IDs, an empty string is not equivalent to null or a missing field.

Do not use primitive `long` or `double` if you need to distinguish missing/null from zero. Use wrapper types or DTOs with suitable presence semantics, then validate at the boundary.

## 13. Verifying Data Across Multiple Systems

A Java-to-Java round-trip is insufficient if the JSON is consumed by JavaScript, Python, Go, database JSON columns, or message brokers.

Consumers may differ in:

- Number precision.
- Integer/decimal types.
- Timezone and timestamp parsers.
- Handling of fractional seconds.
- UUID normalization.
- Unicode strings.
- Missing/null/default handling.
- Map key types.

Therefore, if an API has multiple consumers, maintain shared contract fixtures or write contract tests in each client. With JavaScript, specifically test large IDs and decimals. If using a client-side decimal library, ensure the parser does not go through `Number` before constructing the decimal object.

With databases, check column types and precision/scale. Store `BigDecimal` in an appropriate `decimal` column; if the column is a floating type, data can lose precision before Jackson reads it again.

With database timestamps, verify whether the column type includes a timezone and whether the driver/JPA mapping converts using session timezones. With IDs, keep columns as string/varchar if codes have lexical formats or leading zeros.

## 14. Migrating When Current Contracts Are Broken

If an API previously emitted money as `double`, timestamps without timezones, or IDs as large numbers, changing directly can break existing clients.

Safe process:

1. Document the old wire format and existing bugs.
2. Identify what data is already stored or which consumers are active.
3. Define the new schema with clear decimal, timestamp, and ID semantics.
4. Create new DTOs/versions or a new endpoint version if wire types change.
5. Support reading old payloads during the transition period.
6. Write migration tests using historical fixtures.
7. Update clients and contract documentation.
8. Monitor old consumers before retiring the old format.

Never switch JSON number to string, milliseconds to ISO string, or `Long` to `String` without treating it as a contract change. `@JsonAlias` only handles property names; it does not handle type or semantic changes.

## 15. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Total becomes `0.30000000000000004` | Used `double` for decimal | Use `BigDecimal` from string or JSON decimal |
| `BigDecimal` round-trip fails `equals` | Different scales | Define scale contract; use `compareTo` if only numeric equality is needed |
| Money loses currency | Serialized only amount | Use `Money` containing amount and currency |
| Decimal rounded on client | Client parsed JSON number into binary `Number` | Use decimal parser or versioned string contract |
| Timestamp shifted by hours | `LocalDateTime` or default timezone | Use `Instant`/offset and explicit timezone contract |
| Timestamp loses sub-second fraction | Database/client/parser precision limit | Lock down precision and test end-to-end |
| Numeric timestamp misinterpreted | Unspecified seconds vs. milliseconds | Publish epoch unit or use ISO string |
| ID loses leading zeros | Parsed ID as number | Use `String`/value object |
| Large ID altered in JavaScript | Number exceeded safe integer range | Send ID as JSON string |
| UUID changes format | Uncontracted normalization | Lock down canonical representation and test |
| Map key `"0012"` merged with `"12"` | Parsed key as integer | Keep key as `String` |
| Missing and null conflated | Unclear DTO/default/coercion | Test presence semantics and validate |
| Round-trip passes but client fails | Tested only Java mapper | Contract test with wire types and actual consumers |

## 16. Design and Testing Workflow

When designing JSON DTOs containing money, timestamps, and IDs:

1. Identify the business semantics of each field.
2. Choose exact Java types: `BigDecimal`, `Instant`/`OffsetDateTime`, and `String`/value objects for IDs.
3. Lock down the JSON type for each field: number or string.
4. Lock down currency, scale, rounding, and decimal precision.
5. Lock down timestamp format, timezone/offset, epoch unit, and fractional precision.
6. Lock down the lexical form of IDs, including leading zeros and casing.
7. Configure `ObjectMapper` with `JavaTimeModule` and date features at startup.
8. Use DTOs/value objects rather than locale display formats.
9. Write round-trip tests for semantic values.
10. Write contract tests for JSON token types and property names.
11. Save fixtures for boundary values, missing/null, and invalid inputs.
12. Test with non-Java consumers if the API is shared.
13. Verify database column precision/scale, timezones, and identifier types.
14. Version the API if wire types or semantics must change.
15. Keep contracts and fixtures to catch regressions on the next Jackson upgrade.

## 17. Comprehensive Practice Exercise

Create the DTO:

```java
public record TransferEvent(
    String transferId,
    String sourceAccountId,
    String destinationAccountId,
    BigDecimal amount,
    String currency,
    Instant requestedAt
) {}
```

Use the data:

```java
TransferEvent original = new TransferEvent(
    "trf-000042",
    "000012345678",
    "9007199254740993",
    new BigDecimal("1250.0000"),
    "VND",
    Instant.parse("2026-11-12T03:30:00.123456789Z")
);
```

Steps:

1. Configure `ObjectMapper` with `JavaTimeModule`.
2. Disable `WRITE_DATES_AS_TIMESTAMPS` if the contract uses ISO strings.
3. Serialize `TransferEvent` to JSON.
4. Verify all three IDs are JSON strings.
5. Verify `amount` is a JSON number if the contract chooses decimal numbers.
6. Verify `currency` is an ISO code.
7. Verify `requestedAt` is an ISO UTC string with precision matching the contract.
8. Deserialize the JSON back into `TransferEvent`.
9. Compare IDs using exact string equality.
10. Compare `BigDecimal` using `compareTo` and check scale separately.
11. Compare `Instant` accurately to nanoseconds.
12. Test replacing `amount` with very large numbers and numbers with many decimal digits.
13. Test `amount` as null, missing, zero, and `0.00`.
14. Test IDs with leading zeros, spaces, and separators.
15. Test IDs larger than `2^53−1` through a JavaScript client.
16. Test timestamps with offset `+07:00` and verify the same instant.
17. Test `LocalDateTime` without a zone and define the policy.
18. Test mistyped payloads and confirm errors are reported clearly.
19. Save the JSON fixture as a contract sample.
20. Re-run tests after changing Jackson versions or DTOs.

The practice is complete when data after a round-trip preserves exact amount/currency/scale, exact instant/precision, and every single character of IDs, while the emitted JSON matches the wire types agreed upon with consumers.

## 18. Key Takeaways

- Jackson cannot recover precision or characters lost prior to serialization.
- Use `BigDecimal` for money; construct from strings or deserialize directly, avoiding `double`.
- `BigDecimal` has both value and scale; choose `compareTo` or `equals` per the contract.
- Money requires currency alongside amount; rounding is a business decision, not the serializer's job.
- JSON number and string are two different wire types; choose according to consumer capabilities.
- Use `Instant` for absolute points in time; `OffsetDateTime` when offsets must be preserved; `LocalDateTime` does not independently specify an instant.
- Publish timezone, epoch unit, and sub-second precision.
- Use `JavaTimeModule` and consistent date serialization settings.
- IDs are codes, typically best as `String`/value objects; preserve leading zeros, casing, and separators.
- IDs exceeding JavaScript's safe integer range should be transmitted as strings.
- Do not parse code-based `Map` keys into numbers if lexical form is meaningful.
- Distinguish missing, null, zero, and empty.
- Verify both semantic round-trips and JSON contracts/token types.
- Test with non-Java consumers and real databases when data crosses multiple systems.
- Changing wire types requires versioning/migration, not just annotation tweaks.
- Keep boundary fixtures to catch regressions when upgrading Jackson or changing DTOs.

Preserving data across round-trips begins with choosing the right types and defining the right contract. When money retains exact decimals with currency, timestamps retain exact instants and precision, and IDs preserve exact character strings, Jackson can perform its role consistently: converting data between Java and JSON without altering business meaning.

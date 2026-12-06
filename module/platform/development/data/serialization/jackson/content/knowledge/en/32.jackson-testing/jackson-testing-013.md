# Testing Preservation Properties Across Write-Then-Read Round-Trips

In serialization testing, a key question is: after writing a Java object to JSON and reading that JSON back, what information must remain intact? This is **round-trip testing**. Rather than checking only a single sample JSON string, we test a general property: for every valid object produced, serializing and then deserializing must restore an equivalent object according to the application's contract.

With Jackson, the fundamental property can be written:

~~~text
decode(encode(value)) ≈ value
~~~

where `encode` is serialization via `ObjectMapper`, `decode` is deserialization back into the Java type, and the equivalence symbol (`≈`) depends on data semantics. For a record with straightforward equality, `equals` may suffice. For `BigDecimal`, unordered maps, timezone-normalized timestamps, or DTOs with fields omitted during serialization, compare against business invariants instead of demanding identical bit-for-bit objects.

Property-based testing generates diverse inputs from a generator, runs the same invariant across hundreds or thousands of cases, and shrinks inputs when a failure is discovered. Combining JUnit with jqwik lets teams uncover edge cases such as empty strings, quotes, newlines, Unicode, empty collections, negative numbers, near-boundary values, and nested structures.

## 1. What Does Round-Trip Testing Verify?

A typical JSON round-trip consists of two steps:

~~~text
Java object
    |
    | ObjectMapper.writeValueAsString()
    v
JSON text
    |
    | ObjectMapper.readValue()
    v
Restored Java object
~~~

Example:

~~~java
public record User(
    long id,
    String name,
    boolean active
) {}

ObjectMapper mapper = new ObjectMapper();

User original = new User(17L, "Linh", true);

String json = mapper.writeValueAsString(original);

User restored = mapper.readValue(json, User.class);

assertEquals(original, restored);
~~~

This test verifies one concrete example. A single example, however, may miss quoted strings, Unicode, nulls, boundary numbers, or nested objects.

A property-based test expresses the same rule across a large set of generated data:

~~~java
@Property
void userSurvivesRoundTrip(@ForAll("users") User original)
        throws JsonProcessingException {

    String json = mapper.writeValueAsString(original);
    User restored = mapper.readValue(json, User.class);

    assertEquals(original, restored);
}
~~~

On each run, the framework generates many distinct `User` instances. If a case fails, the framework can shrink the input to find a simpler example that still reproduces the failure.

Round-tripping does not mean every JSON byte must remain identical upon re-writing. JSON can vary in whitespace, property order, or number formatting while carrying the exact same value. What must be preserved is the semantic information required by the contract.

## 2. Define Invariants Before Writing Tests

A good round-trip test starts with the question: what must be preserved?

Common invariants include:

- IDs, business codes, and statuses must remain intact.
- Strings must retain exact characters, including quotes, commas, newlines, and Unicode.
- Collections must preserve element count, order when order matters, and element values.
- Maps must preserve key/value pairs; key order is usually not an invariant unless required by the contract.
- `BigDecimal` must preserve numeric value and, if required by business logic, scale.
- Dates/times must preserve the exact instant or local date/time per contract.
- Enums must preserve exact states.
- Concrete subtypes in polymorphic models must be restored accurately.
- Required fields must never turn into `null` or unintended defaults.

Not every property is expected to round-trip identically. A DTO with `@JsonIgnore`, write-only fields, transient fields, or computed properties may intentionally be omitted when writing JSON. Requiring full-object `equals` on such DTOs causes tests to fail even when serialization honors the contract.

State one of these invariant forms explicitly:

| Form | Meaning |
|---|---|
| Equality | Restored object equals original object under `equals` |
| Semantic equivalence | Important business values match |
| Invariant preservation | Specific conditions hold after restoration |
| Canonicalization | Input JSON transforms into a canonical form |
| Idempotence | Repeated canonicalization does not alter data further |

Defining invariants upfront avoids writing tests that are either too brittle or too loose.

## 3. Equality and Semantic Equivalence Are Different

If a DTO is a Java record and all components belong to the wire contract, generated `equals()` is usually appropriate:

~~~java
public record Address(
    String city,
    String country
) {}

public record Customer(
    long id,
    String name,
    Address address
) {}
~~~

With that model:

~~~java
assertEquals(original, restored);
~~~

checks the entire nested structure because record equality compares every component.

For `Map`, however, iteration order is usually not data semantics. Do not compare JSON strings to determine whether two maps are equivalent:

~~~json
{"a":1,"b":2}
~~~

and:

~~~json
{"b":2,"a":1}
~~~

Two JSON objects carry the exact same property pairs regardless of order. Deserialize and compare `Map`s via `equals`, or compare `JsonNode` structurally.

For types with custom rules, write a helper:

~~~java
void assertMoneyEquivalent(Money expected, Money actual) {
    assertEquals(expected.currency(), actual.currency());
    assertEquals(0, expected.amount().compareTo(actual.amount()));
}
~~~

Here `BigDecimal` scale is not treated as a business difference. If scale represents precision or significant decimal places, use `equals` or assert scale explicitly.

## 4. Setting Up Property-Based Testing with jqwik

jqwik integrates with JUnit Platform and provides annotations such as `@Property`, `@ForAll`, `@Provide`, along with the `Arbitrary` generator API.

With Gradle, add jqwik to test dependencies using your project-managed version:

~~~groovy
dependencies {
    testImplementation("net.jqwik:jqwik:<managed-version>")
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>net.jqwik</groupId>
    <artifactId>jqwik</artifactId>
    <scope>test</scope>
</dependency>
~~~

If the project does not use dependency management for jqwik, specify a version compatible with your JUnit Platform version. Never include jqwik in the application's runtime dependencies.

A basic test class:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class UserRoundTripProperties {

    private final ObjectMapper mapper = new ObjectMapper();

    record User(long id, String name, boolean active) {}

    @Provide
    Arbitrary<User> users() {
        return Combinators.combine(
            Arbitraries.longs().between(1, 1_000_000),
            Arbitraries.strings().alpha()
                .ofMinLength(1)
                .ofMaxLength(40),
            Arbitraries.of(true, false)
        ).as(User::new);
    }

    @Property(tries = 500)
    void userRoundTrip(@ForAll("users") User original)
            throws JsonProcessingException {

        String json = mapper.writeValueAsString(original);
        User restored = mapper.readValue(json, User.class);

        assertEquals(original, restored);
    }
}
~~~

This example uses a record so `equals` has clear semantics. In a real project, also import `Combinators`, `JsonProcessingException`, `ObjectMapper`, and JUnit assertions. Tune `tries` to match test suite budgets and generator complexity.

## 5. Generators Must Reflect the Valid Data Domain

Property-based testing does not mean generating completely arbitrary values. Generators should produce data within the domain permitted by the application.

Example positive IDs:

~~~java
Arbitraries.longs().between(1, 1_000_000)
~~~

Non-empty names with bounded length:

~~~java
Arbitraries.strings().alpha()
    .ofMinLength(1)
    .ofMaxLength(40)
~~~

Enum states:

~~~java
Arbitraries.of(OrderStatus.values())
~~~

If a generator creates negative IDs when the constructor or domain model forbids negative IDs, the property will fail during data generation rather than testing Jackson. That does not mean Jackson is broken.

Split into two groups:
- Valid generators to verify round-trip properties.
- Invalid generators to verify parsers/validation reject bad inputs.

Do not make generators overly narrow. Generating only ASCII letters skips escaping, Unicode, and newlines. Combine domain-valid generators with curated edge cases.

## 6. Generating Strings with Special Characters

Strings are one of the most frequent sources of serialization bugs. Test at least:
- Empty strings.
- Double and single quotes.
- Backslashes.
- Commas, colons, and brackets.
- Tabs, carriage returns, and newlines.
- Vietnamese diacritics.
- Non-ASCII Unicode characters.
- Emoji or supplementary characters.
- Leading/trailing whitespace.

You can build an `Arbitrary` from representative examples:

~~~java
@Provide
Arbitrary<String> interestingStrings() {
    return Arbitraries.of(
        "",
        "Linh",
        "Xin chào",
        "He said \"ready\"",
        "path\\\\to\\\\file",
        "first line\nsecond line",
        "a,b,c",
        " leading and trailing ",
        "東京",
        "🙂"
    );
}
~~~

Use this generator in a property:

~~~java
@Property
void textSurvivesRoundTrip(
        @ForAll("interestingStrings") String value)
        throws JsonProcessingException {

    TextPayload original = new TextPayload(value);

    String json = mapper.writeValueAsString(original);
    TextPayload restored = mapper.readValue(json, TextPayload.class);

    assertEquals(original, restored);
}
~~~

A fixed set of examples guarantees critical edge cases run every time. Supplement with an `Arbitrary` generating longer/random strings to broaden coverage.

Do not assume JSON output preserves a particular escape spelling. One writer may emit literal Unicode characters while another escapes them; once parsed, the `String` value must match.

## 7. Generators for Nested Objects

DTOs containing nested objects and collections should be generated matching real structures:

~~~java
record Item(String sku, int quantity) {}

record Order(
    String orderId,
    String customerName,
    List<Item> items
) {}
~~~

Build a generator for items and combine it into orders:

~~~java
@Provide
Arbitrary<Item> items() {
    return Combinators.combine(
        Arbitraries.strings().alpha()
            .ofMinLength(1)
            .ofMaxLength(12),
        Arbitraries.integers().between(1, 100)
    ).as(Item::new);
}

@Provide
Arbitrary<Order> orders() {
    return Combinators.combine(
        Arbitraries.strings().alpha()
            .ofMinLength(1)
            .ofMaxLength(20),
        Arbitraries.strings().alpha()
            .ofMinLength(1)
            .ofMaxLength(40),
        items().list().ofMaxSize(20)
    ).as(Order::new);
}
~~~

Property:

~~~java
@Property(tries = 300)
void nestedOrderRoundTrip(@ForAll("orders") Order original)
        throws JsonProcessingException {

    String json = mapper.writeValueAsString(original);
    Order restored = mapper.readValue(json, Order.class);

    assertEquals(original, restored);
}
~~~

This generator produces both empty lists and populated lists with valid quantities. If empty lists violate the contract, use `ofMinSize(1)` or create a separate generator.

For recursive structures such as tree nodes, cap generator depth so tests do not build oversized trees or trigger stack overflows. Generated depths should still cover values near contract limits.

## 8. Testing Maps and Collections Without Unnecessary Order Dependence

JSON maps are typically represented as objects with string keys. When testing round-trips:

~~~java
record Settings(Map<String, String> values) {}

@Property
void mapRoundTrip(@ForAll("settings") Settings original)
        throws JsonProcessingException {

    String json = mapper.writeValueAsString(original);
    Settings restored = mapper.readValue(json, Settings.class);

    assertEquals(original.values(), restored.values());
}
~~~

`Map.equals()` compares key/value pairs without requiring identical iteration order. That is usually right when key order is not part of the contract.

For `List`, order normally matters, so `List.equals()` is appropriate. For `Set`, order normally does not matter, so compare set equality.

When using custom key serializers/deserializers for non-String `Map` keys, generate both normal and boundary keys. JSON object keys are always text property names on the wire; custom key deserializers must restore the exact Java key type.

## 9. Testing Null, Empty, and Missing

These three states are distinct:
- Property absent from JSON (missing).
- Property present with JSON `null`.
- Property present with an empty value, such as `""`, `[]`, or `{}`.

A mutable DTO may retain defaults when properties are missing. `@JsonInclude(NON_NULL)` may omit null properties during serialization. Upon reading back, a missing field may still bind as `null`, whereas primitives or constructor defaults can yield different outcomes.

Example:

~~~java
public record Profile(
    String nickname,
    List<String> tags
) {}
~~~

Property tests can generate both null and empty values:

~~~java
@Provide
Arbitrary<Profile> profiles() {
    Arbitrary<String> nickname =
        Arbitraries.of(null, "", "Linh", "Minh");

    Arbitrary<List<String>> tags =
        Arbitraries.of(
            null,
            List.of(),
            List.of("java"),
            List.of("jackson", "json")
        );

    return Combinators.combine(nickname, tags).as(Profile::new);
}
~~~

If the mapper omits nulls on write, equality checks may still pass if the target type restores `null`. However, for primitives or default values, check carefully. Do not conflate null and empty under the same expectation if the API distinguishes them.

When missing fields must be tested separately, build JSON fixtures omitting the property and test deserialization directly. Round-tripping an object with a `null` field may not produce the same wire state as an explicit `null` property.

## 10. BigDecimal: Value and Scale Can Be Two Separate Invariants

`BigDecimal` carries both numeric value and scale. Example:

~~~java
new BigDecimal("1.0")
new BigDecimal("1.00")
~~~

Comparing with `compareTo()` shows them equivalent, whereas `equals()` returns `false` due to differing scales.

If the contract cares only about monetary value, assert:

~~~java
assertEquals(0, expected.amount().compareTo(actual.amount()));
~~~

If scale represents published decimal places, assert scale too:

~~~java
assertEquals(expected.amount().scale(), actual.amount().scale());
~~~

Property example:

~~~java
record Price(BigDecimal amount, String currency) {}

@Property
void priceRoundTrip(@ForAll("prices") Price original)
        throws JsonProcessingException {

    String json = mapper.writeValueAsString(original);
    Price restored = mapper.readValue(json, Price.class);

    assertEquals(original.currency(), restored.currency());
    assertEquals(0, original.amount().compareTo(restored.amount()));
}
~~~

Generators should produce numbers within permitted business bounds and scales. Do not generate only integers if production sees decimals, exponents, or tiny values.

If the application enables `WRITE_BIGDECIMAL_AS_PLAIN` or uses a custom serializer, test with the production mapper. Never compare raw JSON strings to check numbers, because `1E+3` and `1000` can represent the same value.

## 11. Date/Time and Timezones

Temporal types have distinct semantics:

| Type | What must be preserved |
|---|---|
| `LocalDate` | Calendar date |
| `LocalTime` | Local clock time |
| `LocalDateTime` | Date and time without timezone |
| `OffsetDateTime` | Date and time with offset |
| `Instant` | Absolute point on the timeline |
| `ZonedDateTime` | Instant and zone ID if required by contract |

With Java Time, register `JavaTimeModule` and configure formats consistently:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

An `Instant` property test checks the exact instant:

~~~java
record Event(Instant occurredAt) {}

@Property
void instantRoundTrip(@ForAll("instants") Instant original)
        throws JsonProcessingException {

    String json = mapper.writeValueAsString(new Event(original));
    Event restored = mapper.readValue(json, Event.class);

    assertEquals(original, restored.occurredAt());
}
~~~

For `ZonedDateTime`, decide whether regional `ZoneId`s such as `Asia/Ho_Chi_Minh` must be preserved or only instant/offset. An offset-only format cannot recover the original zone name. If `ZoneId` carries business meaning, serialize it explicitly or use a DTO with a dedicated zone field.

## 12. Enums and Wire Names

If enums serialize via default `name()`, round-tripping preserves enum constants. Annotations such as `@JsonValue`, `@JsonCreator`, or custom deserializers alter representation.

Example:

~~~java
public enum Status {
    NEW,
    PAID,
    CANCELLED
}
~~~

A property test can generate every enum constant:

~~~java
@Provide
Arbitrary<Status> statuses() {
    return Arbitraries.of(Status.values());
}
~~~

When an enum uses custom wire values:

~~~java
public enum Status {
    NEW("new"),
    PAID("paid"),
    CANCELLED("cancelled");

    private final String wireValue;

    Status(String wireValue) {
        this.wireValue = wireValue;
    }

    @JsonValue
    public String wireValue() {
        return wireValue;
    }

    @JsonCreator
    public static Status fromWire(String value) {
        return Arrays.stream(values())
            .filter(status -> status.wireValue.equals(value))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException("Unknown status"));
    }
}
~~~

Test all enum constants plus legacy/alias inputs if supported by the API. Round-trip properties for valid enums do not replace dedicated negative tests for unsupported values.

## 13. Polymorphic Types Must Preserve Concrete Subtypes

When a property is declared as a base class or interface, JSON must contain enough metadata for Jackson to restore the exact subtype.

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "type"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank")
})
sealed interface Payment permits CardPayment, BankTransfer {}

record CardPayment(String lastFour) implements Payment {}
record BankTransfer(String accountReference) implements Payment {}

record Checkout(Payment payment) {}
~~~

Property tests should generate multiple subtypes:

~~~java
@Provide
Arbitrary<Payment> payments() {
    Arbitrary<Payment> cards =
        Arbitraries.strings().numeric()
            .ofLength(4)
            .map(CardPayment::new);

    Arbitrary<Payment> transfers =
        Arbitraries.strings().alpha()
            .ofMinLength(1)
            .ofMaxLength(20)
            .map(BankTransfer::new);

    return Arbitraries.oneOf(cards, transfers);
}
~~~

After round-tripping, check the subtype:

~~~java
assertEquals(original.payment().getClass(), restored.payment().getClass());
assertEquals(original, restored);
~~~

If type discriminators are omitted or misconfigured, Jackson cannot determine which subtype to construct. Do not test only one subtype, because bugs often show up only when another branch is serialized.

Enable polymorphic typing only with controlled type metadata and an explicit allowlist of permitted subtypes. Never enable unrestricted default typing for untrusted data.

## 14. Ignored, Write-Only, and Read-Only Fields

Not every property is expected to survive a round-trip.

Example:

~~~java
public class UserDto {
    public String username;

    @JsonIgnore
    public String internalNote;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    public String password;
}
~~~

`internalNote` is ignored for both reading and writing per annotation. `password` is accepted on deserialization yet omitted on serialization. After serializing and reading back, the restored object will not retain `password` from the original object.

Tests for such types must define equivalence strictly over properties belonging to the wire contract:

~~~java
void assertPublicFieldsEqual(UserDto expected, UserDto actual) {
    assertEquals(expected.username, actual.username);
    assertNull(actual.internalNote);
    assertNull(actual.password);
}
~~~

Do not weaken tests by ignoring every hard-to-compare field. List explicitly which fields are allowed to be lost and why.

## 15. Custom Serializers/Deserializers Need Round-Trip Pairs

If a type has a custom serializer whose output the deserializer cannot parse, round-tripping fails.

Example monetary type:

~~~java
public record Money(BigDecimal amount, String currency) {}
~~~

Suppose the serializer emits:

~~~json
{
  "value": "1250.50",
  "unit": "VND"
}
~~~

The deserializer must read that exact wire structure. Property tests should generate diverse valid amounts and currencies, then verify `Money` restores per invariant.

Custom serializers/deserializers must be registered on the exact `ObjectMapper` used in tests and production. If tests use a fresh mapper missing the module, the test does not represent reality.

Also check:
- Negative and positive values.
- Zero and scale.
- Valid and invalid currencies.
- Missing or null fields.
- Legacy inputs if the custom deserializer supports aliases.
- Invalid data rejected rather than converted to defaults.

## 16. Round-Tripping with JsonNode and Semantic JSON

Sometimes you want to inspect JSON output of an object without depending on whitespace or property order. Parse JSON into `JsonNode` and compare structures:

~~~java
String firstJson = mapper.writeValueAsString(original);

T restored = mapper.readValue(firstJson, targetType);

String secondJson = mapper.writeValueAsString(restored);

JsonNode firstTree = mapper.readTree(firstJson);
JsonNode secondTree = mapper.readTree(secondJson);

assertEquals(firstTree, secondTree);
~~~

This test verifies that JSON from the first write and the post-restoration write are structurally equivalent. It works well when property order and whitespace are not part of the contract.

If serializers normalize numbers, dates, or omit nulls, the two trees may differ while the DTO remains domain-equivalent. In that case, assert domain invariants and write dedicated canonicalization tests.

`JsonNode` equality does not replace schema validation or business validation. It only compares tree structures according to node-type semantics.

## 17. Testing Canonicalization and Idempotence

Some systems accept multiple input representations yet always emit one canonical form. For example, legacy aliases are read, while serialization emits only the new property name.

We can define:

~~~text
canonicalize(json) = serialize(deserialize(json))
~~~

A valuable property is canonicalization idempotence:

~~~text
canonicalize(canonicalize(json)) = canonicalize(json)
~~~

Example:

~~~java
String canonicalize(String json) throws JsonProcessingException {
    UserDto value = mapper.readValue(json, UserDto.class);
    return mapper.writeValueAsString(value);
}

@Property
void canonicalizationIsIdempotent(@ForAll("validJsonInputs") String json)
        throws JsonProcessingException {

    String once = canonicalize(json);
    String twice = canonicalize(once);

    assertEquals(
        mapper.readTree(once),
        mapper.readTree(twice)
    );
}
~~~

The `validJsonInputs` generator must produce JSON valid under `UserDto`'s contract—for instance, by serializing generated DTOs or using fixtures with supported aliases. Generating arbitrary raw strings mostly tests that the parser rejects bad input.

Idempotence is especially helpful with aliases, default values, normalization, date formats, or custom serializers. If repeated write/read cycles keep altering values, there may be rounding bugs, timezone shifts, or unstable normalization.

## 18. Round-Trip Tests Do Not Test Rejecting Invalid Inputs

Round-trip properties typically rely on valid generators. They answer: does valid data survive serialization intact?

A separate suite must verify invalid inputs are rejected:
- Non-existent enum values.
- Out-of-range numbers.
- Malformed dates.
- Wrong root shapes.
- Missing required properties.
- Unknown properties under strict policies.
- Strings or nesting exceeding limits.
- Unsupported type discriminators.

Example:

~~~java
@Example
void rejectsUnknownStatus() {
    String json = """
        {"status":"ARCHIVED"}
        """;

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(json, OrderRequest.class)
    );
}
~~~

Exact exceptions depend on DTOs, deserializers, and configuration. Assert appropriate error types or application error codes without coupling tightly to verbatim error messages.

Separating valid round-trip tests from invalid-input rejection tests clarifies exactly which property was violated.

## 19. Shrinking Helps Isolate Minimal Reproducing Examples

When a property fails, jqwik attempts to shrink the failing input according to `Arbitrary` rules. For example, if an `Order` with 20 items fails, the framework reduces item count, shortens strings, or lowers numbers until finding a minimal failing case.

A failure report typically includes:
- Seed or sample to reproduce the failure.
- Shrunk input value.
- Failing property name.
- Exception or assertion failure.
- Number of tries executed.

Shrinking is valuable because round-trip bugs often surface only under small specific combinations, such as:
- A string with a quote immediately before a backslash.
- An empty list whose property is omitted on serialization.
- A `BigDecimal` with negative scale or scientific notation.
- A date straddling a timezone boundary.
- A map key containing special characters.

Never ignore minimized failing samples. Turn them into explicit regression examples or add them to edge-case generators so the bug cannot recur.

## 20. Seeds and Test Reproducibility

Property-based tests generate data from a seed. When a test fails, preserve the seed and sample in CI output so the failure can be reproduced.

Do not roll custom random generators with uncontrolled entropy that only log a generic failure message. Frameworks like jqwik manage seeds and support replaying reported seeds directly.

When fixing a failure:
1. Capture the seed/sample from the failure report.
2. Reproduce locally.
3. Identify the violated invariant.
4. Fix the serializer, deserializer, or model.
5. Add a regression example if the case is significant.
6. Re-run the property with the old seed and fresh samples.

Property tests do not replace deterministic tests. Cases that previously failed should be preserved as permanent regression tests even if generators or seeds change later.

## 21. Combining Property-Based Tests with Example-Based Tests

A solid strategy uses two layers:

**Example-based tests**
- A contract-compliant JSON sample.
- A JSON payload with nulls.
- A JSON payload missing properties.
- A JSON payload with Unicode/quotes/newlines.
- A JSON payload with special dates and decimals.
- Invalid JSON payloads that must be rejected.

**Property-based tests**
- Hundreds of generated valid objects.
- Diverse combinations of nested collections.
- Boundary and random values within domain bounds.
- Round-trip invariants.
- Canonicalization idempotence.
- Domain invariants after deserialization.

Example tests are readable and lock down specific cases. Property tests explore the broader input space and catch combinations test authors might overlook.

Not every test needs thousands of tries. Start with try counts fast enough for CI, and run higher-try profiles on schedules or nightly pipelines if execution time warrants it.

## 22. Verifying Production Mapper Configuration

Round-trip tests are trustworthy only when using the same configuration as the application:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

If production uses naming strategies, mix-ins, custom modules, `@JsonView`, filter providers, polymorphic type settings, coercion policies, `StreamReadConstraints`, inclusion policies, or custom serializers/deserializers, tests must build the mapper from the shared factory/configuration or inject the shared bean.

Do not instantiate a bare default `ObjectMapper` in tests when production registers extra modules. Tests could pass while production fails on `LocalDate`, `Optional`, aliases, or polymorphic types.

Also ensure Jackson versions match between test runtime and production runtime. Behavior and APIs can differ across releases.

## 23. Property-Based Testing for JSON Views and Filters

`@JsonView` and property filters make output context-dependent. When using these mechanisms, round-trip tests must specify which view or filter applies.

An object serialized under `PublicView` may omit internal fields. Deserializing that JSON back into a full DTO cannot recover fields that were never written.

Express the property accurately:
- Public view preserves only public fields.
- Admin view preserves a wider field set.
- Filtered output preserves only selected properties.
- Deserialization must not assume omitted data can be restored.

If a property test uses a viewless writer while production applies a view, the test is unrepresentative. Use `writerWithView()` or the configured `ObjectWriter` and compare according to the view's contract.

## 24. Testing Collections, Order, and Large Payloads

Generators should span collection sizes from empty up to permitted limits. For example, if an API allows up to 100 items, generate:
- 0 items if valid.
- 1 item.
- Moderate counts.
- 99 and 100 items.
- 101 items in a separate rejection test.

Do not generate only tiny fixed-size lists. Bugs can appear only on empty lists, on the last element, or when collections cross internal buffer sizes.

For ordered lists, assert list equality. For `Set`s, assert set equality. For sorted collections, verify comparators/ordering if that is an invariant. For queues or custom collections, specify what order the serializer emits and how the deserializer restores it.

For very large payloads, keep property tests moderately sized for speed; leave extreme sizes and memory checks to dedicated performance/load tests.

## 25. Round-Tripping Across Multiple Formats

Jackson provides modules for XML, YAML, CSV, and other formats. Define invariants according to each format's capabilities.

JSON and YAML represent nested objects/arrays naturally. CSV is a flat table and cannot preserve arbitrary nested structures without custom mapping. XML involves attributes, elements, namespaces, and wrapper semantics; two distinct XML shapes can bind to the same DTO.

When testing multiple mappers:

~~~java
String json = jsonMapper.writeValueAsString(value);
T fromJson = jsonMapper.readValue(json, type);

String yaml = yamlMapper.writeValueAsString(value);
T fromYaml = yamlMapper.readValue(yaml, type);

String xml = xmlMapper.writeValueAsString(value);
T fromXml = xmlMapper.readValue(xml, type);
~~~

Check each result against that format's contract. Do not assume one DTO preserves every detail identically across JSON -> XML -> JSON. CSV may require dedicated row DTOs or flattening adapters.

Cross-format testing is helpful when applications support multiple integration formats, yet avoid collapsing them into one assertion without accounting for format differences.

## 26. Testing Depth and String Limits Alongside Round-Trips

When `ObjectMapper` enforces `StreamReadConstraints`, valid generators must stay within those limits. Property tests can:
- Generate depths within the allowed limit.
- Verify maximum allowed depth parses successfully.
- Craft a payload exceeding the limit and verify the parser rejects it.
- Generate strings near `maxStringLength`.
- Craft number tokens exceeding `maxNumberLength` in rejection tests.

Round-tripping Java objects does not always generate limit-exceeding inputs cleanly because serializers may normalize or cap output. For rejection tests, construct JSON fixtures directly or write controlled JSON generators.

Distinguish:
- Preservation properties for valid data.
- Rejection properties for policy-violating data.
- Performance tests for large payloads and concurrency.

Do not repurpose property round-trips as performance benchmarks. Their goals and tools differ.

## 27. A More Complete Test Class Example

Example combining nested DTOs, Java Time, generators, and invariants:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import java.util.List;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class OrderRoundTripProperties {

    record Item(String sku, int quantity) {}

    record Order(
        String id,
        LocalDate orderedOn,
        List<Item> items
    ) {}

    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

    @Provide
    Arbitrary<Item> items() {
        return Combinators.combine(
            Arbitraries.strings().alpha()
                .ofMinLength(1)
                .ofMaxLength(12),
            Arbitraries.integers().between(1, 100)
        ).as(Item::new);
    }

    @Provide
    Arbitrary<Order> orders() {
        return Combinators.combine(
            Arbitraries.strings().alpha()
                .ofMinLength(1)
                .ofMaxLength(20),
            Arbitraries.dates().between(
                LocalDate.of(2000, 1, 1),
                LocalDate.of(2040, 12, 31)
            ),
            items().list().ofMaxSize(20)
        ).as(Order::new);
    }

    @Property(tries = 500)
    void orderRoundTrip(@ForAll("orders") Order original)
            throws JsonProcessingException {

        String json = mapper.writeValueAsString(original);
        Order restored = mapper.readValue(json, Order.class);

        assertEquals(original, restored);
    }
}
~~~

This example uses `Arbitraries.dates()` to generate `LocalDate` values within a defined range. Adjust generators to fit your domain. For full test classes, ensure the jqwik engine is discovered by JUnit Platform and Jackson dependencies share the same version.

## 28. Avoiding Assertions Prone to False Positives or False Negatives

Common test-writing pitfalls:

| Test practice | Problem |
|---|---|
| Comparing raw JSON strings | Sensitive to whitespace and property order |
| Checking only that JSON is non-null | Fails to prove data was preserved |
| Checking only the ID | Misses nested fields, lists, and nulls |
| Comparing all fields despite `@JsonIgnore` | Tests the wrong contract |
| Using ASCII-only generators | Skips Unicode and escaping |
| Generating only single-item collections | Misses empty/multi-item/limit cases |
| Testing only a default mapper | Fails to reflect production config |
| Generating out-of-domain data in round-trip properties | Fails before testing serialization |
| Ignoring failure samples | Bugs can resurface |

Good assertions verify exact invariants with clear failure messages pinpointing which field changed.

## 29. Workflow for Investigating Round-Trip Property Failures

When a property test discovers a failing sample:

1. Record the seed and shrunk sample.
2. Identify whether failure occurred in serialization, parsing, creators, or assertions.
3. Inspect the intermediate JSON.
4. Compare `original` and `restored` field by field.
5. Determine whether the difference is data loss, intentional normalization, or a bug.
6. Check annotations, modules, naming strategies, and features.
7. Add a regression example for the minimal case.
8. Re-run the property with the old seed and fresh samples.

Examples:
- If a null field is dropped on write, inspect `@JsonInclude`.
- If `LocalDate` fails to parse, inspect `JavaTimeModule` and format configuration.
- If a subtype turns into the base class, inspect type metadata.
- If `BigDecimal` changes scale, confirm whether scale belongs to the invariant.
- If a `Map` changes order, use semantic equality instead of raw JSON.
- If strings change newlines, inspect custom serializers/deserializers and encodings.

Never weaken a test to ignore differences before verifying the contract. A failing property test may expose a serializer bug, or reveal a flawed assumption about model semantics.

## 30. Combining Regression Fixtures and Property Tests in CI

A test pipeline can look like:

~~~text
Unit tests
  - concrete JSON examples
  - null/missing/unknown fields
  - custom serializers/deserializers
       |
       v
Property-based tests
  - round-trip invariants
  - nested structures
  - boundary values
  - canonicalization
       |
       v
Integration tests
  - production mapper configuration
  - API message converters
  - module/version compatibility
       |
       v
Performance tests
  - large payloads
  - allocation/GC
  - throughput and tail latency
~~~

In CI:
- Run enough tries to keep feedback fast.
- Log seeds on failures.
- Keep regression samples in source control.
- Schedule higher-try profiles if needed.
- Avoid test-order dependence or mutable shared state.
- Use the exact same mapper factory/configuration as the application.

Property tests must be deterministic in configuration and easy to reproduce on failure. Never let tests depend on current wall-clock time, host default timezone, or host default locale unless those factors are explicitly pinned.

## Conclusion

Testing preservation properties across write-then-read round-trips ensures valid data is not silently lost or altered when Jackson serializes and deserializes. The core invariant is that `decode(encode(value))` is equivalent to `value` under the application's contract. Structural `equals` can suffice for simple records; `BigDecimal`, `Map`, dates/times, polymorphic models, and ignored fields require comparisons aligned with their semantics.

Use jqwik to generate valid DTOs, pair it with targeted generators for nested collections and edge cases, and verify round-trips, canonicalization, and domain invariants. Retain example-based tests for key cases, save seeds/shrunk samples when failures appear, and construct mappers matching production configuration. Round-trip properties do not replace invalid-input rejection tests, schema validation, or performance tests; together they verify both the fidelity and reliability of the serialization pipeline.

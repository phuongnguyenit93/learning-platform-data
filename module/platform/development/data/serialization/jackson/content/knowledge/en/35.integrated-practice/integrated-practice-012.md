# Testing Malformed Data, Resource Limits, and Version Compatibility

## 1. Goals of the Testing Strategy

A basic Jackson test usually constructs a POJO, serializes it to JSON, and deserializes it back. That round-trip is useful yet insufficient to prove a system is safe in production. Real data can arrive from older clients, message brokers, file imports, integration partners, or untrusted sources. Those sources can send syntactically invalid JSON, syntactically valid JSON with wrong types, oversized payloads, or data produced by different schema/Jackson versions.

A testing strategy must answer three questions:

1. **Correctness:** is valid data read and written faithfully according to the contract?
2. **Resilience:** are invalid or over-limit payloads rejected in a controlled manner?
3. **Compatibility:** can supported producers, consumers, and library versions interoperate?

Primary risk areas include:

- Malformed JSON, truncated payloads, or unexpected tokens.
- Valid JSON that cannot map to Java types.
- Mappable values that violate business rules.
- Missing properties, explicit nulls, empty strings, or defaults.
- Numbers exceeding type bounds, losing precision, or violating scale contracts.
- Duplicate property names, unknown enums, or unknown subtypes.
- Excessive nesting, strings, numbers, arrays, files, or requests.
- Legacy payloads that must remain readable after upgrading DTOs or Jackson.
- Parse failures causing partial side effects or leaving incomplete output.

Do not merely assert that an exception is thrown. Verify the error category, system state after failure, recoverability, and absence of unintended side effects.

## 2. Distinguishing Syntax, Mapping, and Domain Validation

Input can fail at three distinct layers:

| Layer | Example | Responsible Component |
|---|---|---|
| Syntax | Missing brace, invalid escape, unexpected token | Jackson Core parser |
| Mapping | Object sent for integer field, unknown enum, invalid creator property | Jackson Databind |
| Domain | Negative quantity, end date before start date | Validator/business logic |

Keeping these three groups separate lets the API return accurate errors and helps operations pinpoint root causes. Never collapse every failure into one generic `RuntimeException`.

For example, the following JSON is syntactically valid yet mismatches the DTO shape:

~~~json
{
  "id": {"value": 10},
  "quantity": "many",
  "active": ["yes"]
}
~~~

If the DTO expects `String`, `int`, and `boolean`, Databind rejects one or more fields depending on coercion settings. Another payload might deserialize cleanly yet have `quantity = -5`; that is a domain error, not a parser error.

## 3. Testing Malformed JSON Syntax

Parsers must reject inputs violating JSON grammar:

~~~text
{"id": 1
{"id": 1,}
{'id': 1}
{"id": "unterminated}
{"id": NaN}
{"id": 01}
~~~

These cases illustrate unclosed objects, trailing commas, single quotes, unterminated strings, non-standard `NaN` tokens, and invalid leading zeros on numbers.

JUnit example:

~~~java
class JsonSyntaxTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @ParameterizedTest
    @ValueSource(strings = {
        "{\"id\": 1",
        "{\"id\": 1,}",
        "{'id': 1}",
        "{\"id\": \"unterminated}",
        "{\"id\": NaN}",
        "{\"id\": 01}"
    })
    void rejectsMalformedJson(String input) {
        assertThrows(
            JsonProcessingException.class,
            () -> mapper.readTree(input)
        );
    }
}
~~~

If production enables extensions like comments, single quotes, trailing commas, or non-numeric numbers, tests must use the exact production configuration. An input accepted under permissive mode is not standard JSON.

For public APIs, enable extensions only when required by the contract. Avoid relaxing the parser just to accept broken payloads from one producer without a transition plan.

## 4. Testing Mapping Errors and Coercion

JSON can be valid yet mismatch Java types. Test different token shapes per field:

- String instead of number.
- Object instead of scalar.
- Array instead of object.
- Boolean instead of string.
- Decimal sent to integer.
- Empty or whitespace string sent to number.
- `null` sent to primitive.

Example:

~~~java
class ProductRequest {
    public String id;
    public int quantity;
    public boolean active;
}

@Test
void rejectsWrongJsonShape() {
    String json = """
        {
          "id": {"value": 10},
          "quantity": "many",
          "active": ["yes"]
        }
        """;

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(json, ProductRequest.class)
    );
}
~~~

Text blocks require Java 15 or higher. For older JDKs, use normal Java strings.

Not every JSON/Java mismatch is rejected by default. Jackson applies coercion rules in certain cases. For example, floating-point values can be coerced to integers if `ACCEPT_FLOAT_AS_INT` is enabled.

If the contract demands an integer token, disable this feature and test it:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();

assertThrows(
    JsonProcessingException.class,
    () -> strictMapper.readValue("12.5", Integer.class)
);
~~~

Starting in Jackson Databind 2.12, coercion can be configured per logical type and input shape:

~~~java
strictMapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
~~~

Test both default behavior and per-property overrides if the application uses `@JsonFormat`, custom deserializers, or custom coercion configurations.

## 5. Testing Missing, Null, Empty, and Defaults

The following states are not necessarily equivalent:

~~~json
{}
~~~

~~~json
{"name": null}
~~~

~~~json
{"name": ""}
~~~

~~~json
{"name": " "}
~~~

~~~json
{"name": "Lan"}
~~~

With mutable beans, missing properties usually retain initializers or Java default values if left unassigned. Explicit `null` generally follows null policies. With constructors or records, missing creator parameters may behave differently and can be rejected when corresponding features are enabled.

Tests should verify:

- Are missing fields allowed?
- Is `null` allowed?
- Is an empty string valid?
- Is whitespace-only trimmed or rejected?
- Are defaults applied at the Jackson or domain layer?
- Do primitives accidentally turn missing/null into `0` or `false`?

Never rely on primitive defaults to distinguish "client omitted field" from "client sent `0`/`false`". Use wrappers, presence flags, or dedicated patch DTOs when the two states carry different meanings.

Example enabling primitive null rejection:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();

assertThrows(
    JsonProcessingException.class,
    () -> mapper.readValue("{\"quantity\":null}", ProductRequest.class)
);
~~~

For creator properties, test `FAIL_ON_MISSING_CREATOR_PROPERTIES` and `FAIL_ON_NULL_CREATOR_PROPERTIES` per schema. Do not blindly enable features if the API intentionally uses defaults for missing fields.

## 6. Testing Large Numbers, Value Ranges, and Precision

Numeric tests must hit both boundaries and values just outside bounds:

~~~java
@Test
void checksIntegerBoundaries() throws Exception {
    assertEquals(
        Integer.MIN_VALUE,
        mapper.readValue("-2147483648", Integer.class)
    );
    assertEquals(
        Integer.MAX_VALUE,
        mapper.readValue("2147483647", Integer.class)
    );

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue("-2147483649", Integer.class)
    );
    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue("2147483648", Integer.class)
    );
}
~~~

For large integers, read into `BigInteger` rather than coercing to `long`:

~~~java
BigInteger original =
    new BigInteger("123456789012345678901234567890");

String json = mapper.writeValueAsString(original);
BigInteger restored = mapper.readValue(json, BigInteger.class);

assertEquals(original, restored);
~~~

For decimals requiring precision, use `BigDecimal`:

~~~java
BigDecimal original = new BigDecimal("1234567890.12000");
String json = mapper.writeValueAsString(original);
BigDecimal restored = mapper.readValue(json, BigDecimal.class);

assertEquals(original, restored);
~~~

`BigDecimal.equals()` compares scale as well; `compareTo()` compares numeric value. Choose the comparison matching the contract. Never go through `double` when decimal accuracy matters.

Beyond Java type bounds, verify business limits: negative numbers, maximum precision, scale, rounding modes, and maximum permitted values.

When deserializing untyped data into `Object` or `Map`, features like `USE_BIG_INTEGER_FOR_INTS` and `USE_BIG_DECIMAL_FOR_FLOATS` affect runtime types. Test both typed DTOs and untyped data if the application uses both.

## 7. Testing Unknown Enums and Subtypes

When producers add new enum values, older consumers may throw `InvalidFormatException`. You can choose strict rejection or an intentional fallback:

~~~java
enum Status {
    NEW,
    PAID,
    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

~~~java
ObjectMapper tolerantEnumMapper = JsonMapper.builder()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
    )
    .build();
~~~

Tests must confirm unknown enums are either rejected or mapped to `UNKNOWN` per policy. Never map unknown values onto meaningful states like `PAID` without an explicit business rule.

If DTOs use polymorphic deserialization, test:

- Valid type IDs.
- Unknown type IDs.
- Missing type IDs.
- Type IDs with wrong JSON type.
- Subtypes outside the allowlist.
- Payloads with invalid subtype fields.

Never enable unrestricted default typing for untrusted data. When polymorphism is needed, use explicit subtype registration or an appropriate `PolymorphicTypeValidator`, then test both permitted and rejected subtypes.

## 8. Testing Duplicate Properties

Duplicate member names can cause parsers or intermediaries to interpret payloads differently. Jackson Core supports strict duplicate detection:

~~~java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper strictMapper = new ObjectMapper(factory);
~~~

Test:

~~~java
@Test
void rejectsDuplicateMemberNames() {
    String json = """
        {
          "role": "reader",
          "role": "administrator"
        }
        """;

    assertThrows(
        JsonProcessingException.class,
        () -> strictMapper.readTree(json)
    );
}
~~~

Check duplicates inside nested objects and names containing decoded escapes. Strict parser detection handles duplicate member names at the JSON layer. It does not necessarily catch two different names mapping to the same Java property via `@JsonAlias`, case-insensitive matching, or naming strategies. If DTOs use aliases, add semantic collision tests at the schema/DTO layer.

## 9. Parser Resource Limits

A payload can be syntactically valid yet too large to process safely. Pressure vectors include:

- Very deep nesting.
- Strings with millions of characters.
- Number tokens with excessive digits.
- Objects with excessive properties.
- Arrays with huge element counts.
- Many small records making a massive total file.
- A single record occupying most of the heap.

Jackson Core provides `StreamReadConstraints` in supported versions. Limits can be set on depth, string length, and number length:

~~~java
JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(100)
            .maxStringLength(1_000_000)
            .maxNumberLength(1_000)
            .build()
    )
    .build();

ObjectMapper constrainedMapper = new ObjectMapper(factory);
~~~

These numbers are examples. Pick values based on actual schemas and workloads. Specific `StreamReadConstraints` APIs and defaults depend on the Jackson Core version; confirm against your project's dependency.

Parser constraints do not substitute for transport or business limits. Add maximum request/file size, maximum record size, maximum array item count, read/processing timeouts, batch/queue caps, and total import record limits.

## 10. Testing Nesting Depth, Strings, and Numbers at Boundaries

Construct nested inputs to verify limits:

~~~java
static String nestedArray(int depth) {
    return "[".repeat(depth) + "0" + "]".repeat(depth);
}

@Test
void rejectsNestingBeyondConfiguredLimit() {
    String input = nestedArray(150);

    assertThrows(
        JsonProcessingException.class,
        () -> constrainedMapper.readTree(input)
    );
}
~~~

This example uses `String.repeat()`, available in Java 11 and above. Tests should check depths just below, at, and above the limit. Boundary tests catch off-by-one differences in how parsers count containers.

Oversized strings and numbers:

~~~java
String oversizedString =
    "{\"value\":\"" + "x".repeat(1_000_001) + "\"}";

assertThrows(
    JsonProcessingException.class,
    () -> constrainedMapper.readTree(oversizedString)
);

String longNumber = "9".repeat(1_001);

assertThrows(
    JsonProcessingException.class,
    () -> constrainedMapper.readTree(longNumber)
);
~~~

This snippet matches a 1,000-character limit. Keep test setup and inputs aligned. Beyond asserting exceptions, measure time and memory on near-limit payloads. A parser might reject properly yet still consume substantial data before spotting the threshold breach.

## 11. Layered Request, File, and Record Limits

A single parser limit only guards the token currently being parsed. It does not bound total file size or record count. Layer protections:

| Layer | Example Limit | Purpose |
|---|---|---|
| HTTP/server | Request body bytes | Reject oversized bodies early |
| File ingestion | File bytes, decompressed bytes | Block huge files or gzip bombs |
| Framing | NDJSON line bytes / record bytes | Bound a single record |
| Jackson Core | Nesting, string, number | Bound token complexity |
| Databind/domain | Array count, field count, range | Bound structure and business rules |
| Pipeline | Batch, queue, concurrency | Bound in-flight data |

For compressed data, limiting decompressed size is equally critical. A small gzip file can expand into massive data. Enforce both compressed-size limits and decompressed-byte limits.

## 12. Testing That Failures Produce No Side Effects

An invalid payload must never partially mutate system state unexpectedly.

Example request with multiple commands:

~~~json
{
  "commands": [
    {"accountId": "A-1", "amount": 10},
    {"accountId": "A-2", "amount": "invalid"}
  ]
}
~~~

If the application processes the first element before noticing the second is invalid, account `A-1` may already be updated while the overall request fails.

Depending on business rules, choose one of:

- Parse and validate the entire request before executing side effects.
- Use a transaction to commit or roll back atomically.
- Process records independently and explicitly report partial success.
- Quarantine bad records and continue if permitted by contract.

Tests must verify database state, output files, or downstream messages after failure. Merely asserting an exception was thrown is insufficient.

## 13. Testing Duplicates, Coercion, and Parser Extensions Together

Production mappers often enable multiple features. Testing features individually is necessary, yet integration tests for the combined configuration are also needed:

- Duplicate keys rejected across POJOs, `Map`s, and `JsonNode`.
- Numeric strings rejected if numeric policy requires it.
- Floating-point tokens not coerced into integers unintentionally.
- Comments or trailing commas accepted only if permitted by contract.
- Unknown properties follow strict/tolerant policy.
- Nesting, string, and number limits still apply inside custom deserializers.

Never parse with a permissive mapper and then convert using a strict mapper afterward. Data may have already been normalized or lost information in the first pass.

## 14. Property-Based Testing

Fixed boundary tests are crucial yet cannot cover every combination. Property-based testing generates varied inputs and checks general invariants.

Useful properties:

- Serializing then deserializing valid POJOs preserves values per contract.
- `BigInteger` round-trips without losing digits.
- `BigDecimal` round-trips preserving value and scale if scale belongs to the contract.
- Valid Unicode strings remain unaltered outside published normalization rules.
- Payloads violating parser constraints are rejected.
- Unknown enums/subtypes obey configured policies.
- Collections preserve order if order is part of the contract.

Tools like jqwik or QuickTheories can be used if already in the project. Do not add a framework just to test a few static values; JUnit parameterized tests usually suffice for simple boundaries.

The round-trip property is typically expressed as:

~~~text
deserialize(serialize(value)) = value
~~~

For objects with timestamps, decimals, or unordered collections, define equality by domain semantics rather than JSON string equality. For instance, timezones may normalize to UTC; decimals may retain numeric value without retaining scale if allowed by contract.

## 15. Fuzz Testing Parsers and Deserializers

Fuzz testing feeds unusual strings/bytes into parsers to uncover handling bugs, crashes, or excessive resource usage.

High-value fuzz areas:

- Braces, commas, quotes, and escape sequences.
- Unicode surrogate pairs and control characters.
- Number tokens, exponents, and minus signs.
- Deeply nested objects/arrays.
- Duplicate property names.
- Long strings and truncated payloads at arbitrary byte offsets.
- Polymorphic type IDs.
- Payloads near parser constraints.

Expected outcomes:

- Valid inputs parse cleanly.
- Invalid inputs fail with controlled exceptions.
- No infinite hangs.
- Process does not exhaust heap or CPU within test bounds.
- No side effects occur before validation completes.

Run fuzz tests inside CPU- and memory-bounded processes/containers. Never run unbounded extreme payloads in developer or production environments. Whenever an input triggers a bug, save it as a regression fixture so the bug never returns.

## 16. Testing Producer and Consumer Compatibility

Compatibility has two directions:

- **Backward compatibility:** newer readers can read payloads created by older writers.
- **Forward compatibility:** older readers can process payloads created by newer writers within the defined contract scope.

Between two schema versions, test all four paths:

~~~text
Writer V1 ---> Reader V1
Writer V1 ---> Reader V2
Writer V2 ---> Reader V1
Writer V2 ---> Reader V2
~~~

Matrix:

| Writer | Reader | What to Verify |
|---|---|---|
| V1 | V1 | Baseline behavior |
| V1 | V2 | Defaults for new fields, aliases for old names, type conversions |
| V2 | V1 | Unknown fields, new enums, changed JSON types |
| V2 | V2 | Current contract |

Never assume adding fields is always compatible. If old readers enable `FAIL_ON_UNKNOWN_PROPERTIES`, new fields can break them. If new readers add required fields, old payloads may fail to read. Compatibility depends on both mapper configuration and how consumers use data.

## 17. Golden Fixtures for Legacy Versions

Keep representative payloads produced by previous releases in test resources:

~~~text
src/test/resources/contracts/
    event-v1.json
    event-v2.json
    order-v1.json
    order-v2.json
    legacy-null-values.json
    legacy-enum-values.json
~~~

Each fixture should include metadata noting producer/schema version, message type, relevant configuration if needed, and expected domain results.

Test current readers against every supported fixture. When changing DTOs or mapper configs, fixtures catch regressions against historical data, messages still sitting in brokers, or backups being restored.

Never update old fixtures just to make new tests pass unless an intentional contract change was approved. When behavior must change, add a new version fixture and document the migration.

## 18. Schema Evolution and Dual-Read, Single-Write

Changes requiring compatibility tests:

- Adding optional fields and defaults.
- Renaming fields while still reading old names.
- Stopping writing old fields while continuing to read them during transition.
- Changing `int` to `long` or number to string.
- Adding enum constants.
- Changing nested object structures.
- Replacing arrays with objects or vice versa.
- Changing null/missing semantics.

Example using `@JsonAlias` to read both old and new names while writing only the canonical name:

~~~java
class Customer {
    @JsonProperty("displayName")
    @JsonAlias("name")
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }
}
~~~

~~~java
@Test
void readsLegacyNameAndWritesCanonicalName() throws Exception {
    Customer customer = mapper.readValue(
        "{\"name\":\"Lan\"}",
        Customer.class
    );

    assertEquals("Lan", customer.getDisplayName());

    JsonNode output = mapper.readTree(
        mapper.writeValueAsString(customer)
    );

    assertEquals("Lan", output.path("displayName").asText());
    assertFalse(output.has("name"));
}
~~~

Retain legacy fixtures as long as old data may still be replayed or restored. Remove aliases/adapters only after confirming no producers or stored data still rely on them.

## 19. Jackson Artifact Compatibility

Jackson consists of multiple artifacts: `jackson-core`, `jackson-annotations`, `jackson-databind`, `jackson-dataformat-*` modules, and datatype modules like `jsr310`/`jdk8`.

Artifacts must be aligned according to Jackson's compatibility matrix. Never mix Core 2.x, Databind 2.y, and a dataformat module 2.z haphazardly just because the project compiles.

Use the Jackson BOM in Maven:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.fasterxml.jackson</groupId>
      <artifactId>jackson-bom</artifactId>
      <version>YOUR_JACKSON_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Then declare Jackson dependencies without repeating versions on each artifact. In Gradle, use the corresponding platform/BOM.

The version name in the snippet is a placeholder. Pick a project-approved version and inspect the effective dependency tree after building. Frameworks or transitive dependencies can pull mismatched versions if not centrally managed.

## 20. Testing Jackson Upgrades

An upgrade can change APIs, default features, coercion/null behavior, serializers/deserializers, parser constraints, error messages, module registration, or format-specific behavior.

Upgrade testing workflow:

1. Record Core, Annotations, Databind, and dataformat module versions before upgrading.
2. Identify affected DTOs, mappers, producers, and consumers.
3. Preserve golden fixtures of all supported versions.
4. Upgrade dependencies via BOM to align artifacts.
5. Run syntax, mapping, null, numeric, and resource-limit tests.
6. Run cross-version contract tests.
7. Run round-trips for critical types.
8. Run malformed/adversarial payload tests.
9. Run integration tests with stored fixtures or real producers/consumers.
10. Run load tests for large payloads and parser constraints.
11. Compare outputs, error categories, latency, allocations, and memory.
12. Canary or roll out by consumer group if changes affect production messages.

Do not rely solely on compilation or simple unit tests. Default behavior changes can leave an application compiling cleanly while reading historical data differently.

## 21. Testing Module and Format Compatibility

If the system uses multiple formats, test each factory individually:

| Format | Factory/Mapper | What to Verify |
|---|---|---|
| JSON | `JsonFactory`/`ObjectMapper` | Syntax, coercion, duplicates, constraints |
| XML | `XmlFactory`/`XmlMapper` | Root, namespaces, DTD/entity policy, attributes, collections |
| YAML | `YAMLFactory`/`YAMLMapper` | Scalar typing, aliases/anchors, nesting, duplicates |
| Smile | `SmileFactory` | Headers, format detection, round-trips, fixtures |
| CBOR | `CBORFactory` | Numeric types, byte strings, tags, cross-implementation |
| CSV | `CsvFactory`/`CsvMapper` | Headers, column order, quoting, nulls, schemas |

A DTO round-tripping cleanly in JSON does not prove it round-trips cleanly in XML or CBOR. Annotations, type representations, and format-specific features can differ.

When storing binary payloads long-term, store format identifiers, schema version, and producer version in message metadata. Never guess formats from leading bytes unless the protocol explicitly defines that.

## 22. Testing XML and YAML Security

When supporting non-JSON formats, untrusted inputs need format-specific tests:

- XML: DTD and external entity policies, entity expansion, document size, and nesting.
- YAML: alias/anchor expansion, nesting, duplicate keys, and scalar coercion.
- CSV: column counts, cell lengths, quoting, delimiters, and row counts.

Never assume JSON parser constraints automatically apply identically to XML/YAML/CSV. Every factory/module has its own configuration and risk profile. Check exact version docs and test against the production mapper.

Specifically, XML external entities and YAML alias expansion introduce risks beyond JSON's scope. Disable or cap those features per module capabilities if the application does not need them.

## 23. Testing API Boundaries and Error Messages

Request parser/mapping errors typically map to HTTP 400. Business validation errors may be 400 or 422 depending on contract. I/O or internal errors must not be misclassified as client data errors.

Controller/service tests should verify:

- Appropriate status code.
- Stable error code.
- No stack traces or raw payloads returned.
- No side effects on parse/validation failure.
- Correlation ID present for log lookup.
- Metrics counting errors by category.

Example response:

~~~json
{
  "errorCode": "INVALID_JSON",
  "message": "Request body is not valid JSON",
  "correlationId": "C-123"
}
~~~

Client messages should be helpful without leaking classpaths, file paths, SQL, secrets, or sensitive content. Internal logs can store sanitized error locations and correlation IDs; never log full payloads by default.

## 24. Testing Streaming and Memory

Streaming parsers avoid materializing entire files, yet applications can still hold unbounded data in `List`s, caches, queues, or futures. Load tests should verify:

- Record counts increase without heap growing linearly with total records once steady state is reached.
- Queues are bounded and producers experience backpressure when consumers lag.
- Batches clear after persistence.
- Failed records are not retained unboundedly in quarantine buffers.
- Single oversized records are rejected per limits.
- Output is not published if generators fail mid-way.

Never call `System.gc()` in tests as proof memory was freed. GC is the JVM's decision. Observe heap, allocations, and retained references via JFR or heap dumps.

For JSON arrays, mid-document syntax errors usually prevent safely continuing. If per-record syntax fault isolation is needed, NDJSON provides independent line boundaries, provided producers emit one JSON value per line.

## 25. Fuzz, Timeout, and Resource Exhaustion Tests

Tests on large inputs should run under controlled timeouts and memory budgets. JUnit timeouts work as a basic guard:

~~~java
@Test
@Timeout(value = 2, unit = TimeUnit.SECONDS)
void rejectsExcessiveNestingPromptly() {
    assertThrows(
        JsonProcessingException.class,
        () -> constrainedMapper.readTree(nestedArray(10_000))
    );
}
~~~

Unit test timeouts depend on CI machines; do not pick overly tight thresholds that make tests flaky. For memory tests, use forked processes/containers with isolated heap and resource limits.

Separate fuzz/load tests from fast unit suites. Save every bug-triggering input as a regression fixture. Re-run those fixtures during Jackson upgrades to catch regressions.

## 26. Metrics for Tracking Post-Deploy Regressions

After an upgrade or configuration change, monitor:

- Parse and mapping error rates.
- Unknown property/enum rates.
- Constraint-exceeding payload rates.
- Message counts by schema version.
- Message counts routed through aliases or legacy adapters.
- Average and p95/p99 payload sizes.
- Parse/deserialization latency p50/p95/p99.
- Allocation rate, heap usage, and GC pauses.
- Retry and quarantine counts.

Metric labels should have low cardinality, such as format, schema version, producer type, and error category. Never put message IDs or user IDs in metric labels; keep those identifiers in controlled logs/traces.

An upgrade may pass all tests yet shift unknown-field or coercion rates in production. Metrics catch configuration drift early.

## 27. Comprehensive Testing Matrix

| Group | Representative Tests | Test Type |
|---|---|---|
| Syntax | Missing brace, invalid escape, trailing comma | Unit |
| Mapping | Wrong token shape, unknown property | Unit/contract |
| Null/missing | Missing creator field, explicit null, empty string | Unit |
| Numeric | Integer boundaries, `BigInteger`, `BigDecimal` scale | Unit/property |
| Enum/subtype | Unknown enum, unknown subtype | Unit/security |
| Duplicate | Root, nested, and escaped duplicates | Unit |
| Resource | Depth, string, number, request-size limits | Unit/load |
| Large file | Streaming, bounded queue, memory stability | Integration/load |
| Side effect | Invalid records do not commit | Integration |
| Version | V1 writer with V2 reader and vice versa | Contract |
| Jackson upgrade | Historical fixtures against new dependencies | Compatibility |
| Data format | JSON/XML/YAML/Smile/CBOR/CSV | Integration |
| Fuzz | Unicode, nesting, malformed tokens | Fuzz |
| Operations | Metrics, error responses, quarantine | Integration |

Not every project uses every format or needs every test type. Pick tests matching actual mappers and data sources, yet never skip malformed-data and resource-limit tests at untrusted boundaries.

## 28. Safe Upgrade and Release Workflow

A practical workflow:

1. Record current Jackson Core, Annotations, Databind, and dataformat module versions.
2. Identify affected DTOs, mappers, producers, and consumers.
3. Preserve golden fixtures for all supported versions.
4. Upgrade dependencies via BOM.
5. Run syntax, mapping, null, numeric, and resource-limit tests.
6. Run cross-version contract tests.
7. Run tests for every data format in use.
8. Run fuzz/load tests inside bounded environments.
9. Compare error rates, outputs, latency, allocations, and heap.
10. Canary or roll out by consumer group.
11. Monitor schema versions and legacy errors after deployment.
12. Remove legacy adapters/aliases only when historical data no longer needs support.

When producers and consumers deploy independently, never change default formats or schemas before required consumers understand the new contract. Use versioned topics/endpoints or content negotiation when transitions are needed.

## 29. Common Mistakes

### Testing Only Valid Payloads

Fails to catch parser bugs, mapping mismatches, unintended coercion, or oversized payloads. Add negative and boundary tests.

### Asserting Only Exceptions

Misses whether the system performed partial side effects prior to failing. Check database, output, and queue state as well.

### Using Default Parsers in Tests When Production Uses Custom Configs

Tests fail to reflect real behavior. Inject the actual production mapper/factory.

### Not Limiting Strings, Numbers, and Nesting

Syntactically valid payloads can still exhaust heap or CPU. Use `StreamReadConstraints` alongside transport and domain limits.

### Enabling Permissive Coercion Without a Contract

Clients sending strings, decimals, or wrong token shapes may silently convert. Configure strict/tolerant policies explicitly.

### Enabling Broad Polymorphic Default Typing

Can allow instantiating unintended subtypes from untrusted data. Use allowlists and negative tests.

### Testing New Jackson Versions Only with New Data

Misses breaking historical data after upgrades. Use golden fixtures from prior releases.

### Aligning Only Databind While Forgetting Dataformat Modules

Mismatched dependency versions cause runtime errors or incompatible behavior. Use a BOM and verify the dependency tree.

### Treating JSON, XML, and CBOR as Identical

Each module has distinct representations and parser policies. Test every format used.

### Updating Old Fixtures to Turn Tests Green Without Reviewing Contracts

Can mask breaking changes. Keep historical fixtures and add new versioned fixtures when contracts intentionally evolve.

## 30. Pre-Release Checklist

- [ ] Tests cover valid and malformed JSON syntax.
- [ ] Tests cover wrong shape mapping, unknown fields, and coercion.
- [ ] Tests cover missing, null, empty, and defaults.
- [ ] Tests cover `Integer`/`Long` boundaries, `BigInteger`, and `BigDecimal`.
- [ ] Tests cover unknown enums/subtypes and allowlists.
- [ ] Tests cover duplicate member names and alias collisions.
- [ ] Parser constraints bound nesting, strings, and numbers.
- [ ] Request/file/record size limits exist at boundaries.
- [ ] Tests confirm zero side effects when parse/validation fails.
- [ ] Streaming and memory tests run on large datasets.
- [ ] Bounded queues, batches, and backpressure exist for parallel processing.
- [ ] Golden fixtures exist for older schema/producer versions.
- [ ] Bidirectional writer-reader compatibility matrix exists.
- [ ] Jackson artifacts are aligned via BOM/dependency management.
- [ ] Tests cover each data format in use.
- [ ] Fuzz/load tests run in resource-bounded environments.
- [ ] Metrics track errors, versions, latency, sizes, and memory.
- [ ] Error responses/logs never leak payloads or secrets.

## 31. Conclusion

Jackson data testing must cover malformed syntax, mistyped shapes, null/missing states, out-of-bounds numbers, duplicates, unknown enums/subtypes, and payloads with unusual sizes or nesting depths. `StreamReadConstraints`, strict duplicate detection, and coercion policies place guards at the parser layer, yet request/record limits and business validation remain necessary. For untrusted data, polymorphic typing must use allowlists. Version compatibility must be verified with golden fixtures and old/new writer-reader matrices; Jackson artifacts and dataformat modules must be version-aligned. After upgrades, run contract, security, load, and integration tests, then monitor error rates, schema versions, latency, allocations, and heap. A reliable mapper reads valid data accurately, rejects malformed data predictably, and keeps supporting legacy payloads still within contract lifecycles.

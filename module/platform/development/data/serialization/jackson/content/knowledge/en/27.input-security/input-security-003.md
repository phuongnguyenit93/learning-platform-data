# Limiting String, Property Name, and Number Lengths

Input JSON can contain a very long string, an unusually long property name, a number with millions of digits, or an overly deep nested structure. Even when the JSON is syntactically valid, such values can consume significant memory and CPU while the parser decodes tokens or Databind instantiates Java objects.

Jackson Core provides **`StreamReadConstraints`** to limit certain data characteristics right as tokens are read. Key limits include string value length, property name length, numeric token length, and nesting depth. Applications can configure them on the `JsonFactory` used by `ObjectMapper`.

Parser limits are one layer of input protection. They do not replace HTTP request size limits, business validation, or JSON Schema. Each layer mitigates a different risk: the parser bounds resource-intensive structures during reading; transport bounds total received bytes; schemas and Bean Validation check what the data means to the application.

## 1. Why Must JSON Input Be Limited?

A request can have few properties yet contain an enormous value:

```json
{
  "comment": "...a string tens of millions of characters long..."
}
```

Or contain an unusually long property name:

```json
{
  "a-very-long-property-name-that-is-not-part-of-the-contract": "value"
}
```

Or a very long numeric token:

```json
{
  "accountNumber": 12345678901234567890123456789012345678901234567890
}
```

These inputs can force the parser to allocate large buffers, increase decoding and type-conversion overhead, or cause the application to retain more data than expected. A sender does not need to craft a syntactically invalid JSON document; a valid document containing oversized tokens can alone create resource pressure.

Primary risks:

- **Long strings:** the parser needs buffers to decode content; Databind may allocate additional `String` instances and dependent objects.
- **Long property names:** field names are retained and matched against property metadata or map keys; oversized names increase memory and processing overhead.
- **Long numbers:** the parser must recognize the numeric token; `BigInteger`/`BigDecimal` may require additional resources to convert the value.
- **Deep nesting:** the parser and downstream processing code can exhaust stack/memory when traversing many nested objects/arrays.
- **Too many tokens:** a document may contain huge numbers of properties or small elements even if every individual token is short.

Reasonable limits help the parser reject abnormal inputs early, before all data is bound into domain objects.

## 2. What Is StreamReadConstraints?

`StreamReadConstraints` belongs to Jackson Core. It is a limit configuration attached to a `JsonFactory` (or corresponding token stream factory). Parsers created by the factory enforce these limits while reading data.

Limits directly relevant to this lesson:

| API | Limited Target | Meaning |
|---|---|---|
| `maxStringLength(int)` | String value | Limits the length of JSON string values |
| `maxNameLength(int)` | Object property name | Limits the length of property names in JSON objects |
| `maxNumberLength(int)` | Numeric token | Limits the representation length of integers/decimals in JSON |
| `maxNestingDepth(int)` | Nested objects/arrays | Limits the structural depth of JSON |
| `maxDocumentLength(long)` | Entire document | Limits input length for a single document, if supported by the version |
| `maxTokenCount(long)` | Total token count | Limits the number of tokens read, if supported by the version |

`StreamReadConstraints` was introduced in Jackson Core 2.15. `maxNameLength` and document length limits were added in the 2.16 line. `maxTokenCount` was added in the 2.18 line. When using an older version, inspect the exact version's API rather than copying every builder option from newer releases.

### 2.1. Configuring on JsonFactory

Example with Jackson 2.16 or later:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(100)
    .maxStringLength(1_000_000)
    .maxNameLength(256)
    .maxNumberLength(128)
    .maxDocumentLength(5_000_000L)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

The numbers above are only examples to illustrate configuration syntax. Appropriate values depend on valid request sizes, data types, infrastructure limits, and real workloads. Do not copy them into production without measuring your application's valid payloads.

`ObjectMapper` uses the configured factory, so parsers created via the mapper inherit those limits. If another part of the application creates an independent `JsonFactory` or uses a different mapper, that part may follow a different policy.

### 2.2. Creating a Mapper with JsonMapper Builder

You can use the builder:

```java
JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();
```

Or for simple setups, `new ObjectMapper(factory)` suffices. The key point is that `StreamReadConstraints` must be attached to the factory actually used to create parsers.

## 3. Limiting String Value Length

`maxStringLength()` limits the length of JSON string values. For example:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxStringLength(64 * 1024)
    .build();
```

With this configuration, the parser rejects string values exceeding the set limit. Example JSON:

```json
{
  "description": "a very long text content..."
}
```

If the content exceeds the threshold, an error is raised during token parsing, before Jackson finishes binding the DTO.

### 3.1. This Limit Applies Per String Value

`maxStringLength` limits a single string token. It is not the total size of all strings in a document and does not cap the overall request body.

For example, a document with 10,000 strings of 100 characters each can still exceed your desired total size even though no single string exceeds `maxStringLength`. To bound total data, enforce document/request limits at the appropriate layer and consider token count limits.

### 3.2. String Values Differ from Property Names

In JSON:

```json
{
  "description": "description text"
}
```

- `description` is a property name.
- `description text` is a string value.

`maxStringLength` applies to string values. Property names have their own separate limit via `maxNameLength()` in supporting versions.

Do not assume lowering `maxStringLength` automatically limits field names. Configure both when the application needs separate controls.

### 3.3. Units and Precision of Limits

Jackson expresses length limits in the input units of the read source, which may be bytes or characters depending on parser/source. With `InputStream`, the parser reads bytes; with `Reader` or `String`, the parser reads characters.

String/name limits are enforced when the parser needs to expand internal buffers, so they act as practical protective bounds rather than exact single-character measurements. A value slightly over the threshold might still pass depending on buffer growth timing; significantly larger values will be rejected. Do not use them in place of an exact byte counter at the HTTP layer.

### 3.4. Do Not Set String Limits Too Low

Limits must fit valid data. For example, if the application accepts product descriptions, rich text content, or a base64 field, a 1 KB limit can break legitimate requests.

Classify your fields:

- Names, identifiers, statuses: usually need short limits.
- Comments, descriptions, notes: may need larger limits.
- Embedded/base64 content: may need separate limits or delivery via a dedicated endpoint/file flow.

Parser constraints apply at the token level and do not know which field is `description` versus `avatar`. If fields have different limits, add JSON Schema or Bean Validation after the parser; if you must reject before materializing a specific field, consider a custom streaming parser or dedicated endpoint.

## 4. Limiting Property Names with maxNameLength

Property names are also input data. A JSON object can contain very long keys:

```json
{
  "customer_metadata_extension_name_with_unexpected_length": "value"
}
```

`maxNameLength()` limits the length of property names read by the parser:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNameLength(256)
    .build();
```

This limit is useful both for standard DTOs and dynamic structures like `Map<String, Object>` or `@JsonAnySetter`, where key names may not be restricted by a fixed property list.

### 4.1. Supported Versions

`StreamReadConstraints` arrived in Jackson Core 2.15, while `maxNameLength()` was added in 2.16. If a project uses Jackson 2.15, you can configure string, number, and nesting depth limits, but the `maxNameLength()` builder method does not exist.

With 2.15, if key lengths must be constrained specifically, consider upgrading Jackson Core to a compatible version supporting `maxNameLength`, or check name lengths after the parser reads fields in a dedicated streaming layer. Do not call an API that does not exist and assume dependency management will automatically pick a newer version.

### 4.2. maxNameLength Does Not Limit Property Count

The property name limit only controls the length of each key. It places no cap on how many keys appear in an object.

For instance, a document can have hundreds of thousands of short keys:

```json
{
  "k1": 1,
  "k2": 2,
  "k3": 3
}
```

Each key is short, yet total tokens and total document size remain large. To control element/property counts, consider:

- `maxTokenCount()` in Jackson Core 2.18 and later.
- `maxProperties` in JSON Schema.
- Request/document size limits at transport or the parser.
- Streaming logic counting fields if a per-object policy is needed.

### 4.3. Name Length Limits Do Not Replace Property Allowlists

A 20-character key can still be an unauthorized key such as `adminOverride`. `maxNameLength` only caps size; it does not determine which names are valid.

To control the set of allowed fields:

- Keep `FAIL_ON_UNKNOWN_PROPERTIES` if the DTO must reject unknown fields.
- Use JSON Schema `additionalProperties: false` for JSON contracts.
- Use an allowlist inside a custom `@JsonAnySetter` if certain dynamic keys are permitted.
- Never bind a request Map directly into a sensitive entity without field control.

## 5. Limiting Numeric Token Length

`maxNumberLength()` limits the representation length of a JSON numeric token:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNumberLength(128)
    .build();
```

For example, a number with thousands of digits or a very long exponent can be rejected while the parser reads the token.

JSON numbers can use integer, decimal, or exponent forms:

```json
{
  "integerValue": 123456789,
  "decimalValue": 125.50,
  "scientificValue": 1.25e6
}
```

`maxNumberLength` limits the token representation length, not the maximum business numeric value.

### 5.1. Token Length Differs from Numeric Range

Two checks must be separated:

- **Token length:** the number of characters/bytes making up the numeric literal in JSON; controlled by parser constraints.
- **Numeric range/precision:** whether the parsed value falls within business bounds and fits the target type; controlled by schema, Bean Validation, or domain logic.

For example, `999999999999999999999999` is a relatively short token yet exceeds the bounds of an `int` field. Conversely, `1e100000` has a short representation yet huge magnitude. Setting `maxNumberLength` alone does not guarantee numbers lie within business bounds.

### 5.2. Validating Ranges After Deserialization

For integer Java types:

```java
public class TransferRequest {
    @NotNull
    @Positive
    @Max(1_000_000)
    private Long amount;
}
```

For decimal numbers:

```java
public class PriceRequest {
    @NotNull
    @DecimalMin("0.00")
    @DecimalMax("1000000.00")
    @Digits(integer = 10, fraction = 2)
    private BigDecimal price;
}
```

These constraints check Java values after deserialization. JSON Schema also offers `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `multipleOf`, and related keywords to validate documents.

### 5.3. Be Careful with BigInteger and BigDecimal

`BigInteger` and `BigDecimal` support larger values than primitive types, but large representational capacity should not be a reason to accept arbitrary numeric input.

- Limit token length to reject overly long literals.
- Limit range/precision per domain rules.
- Decide whether exponent notation is permitted.
- Avoid converting to `double` when financial decimal precision is required.
- Do not allow arbitrary ordinals or numeric coercion on fields with strict contracts.

If a field only accepts small integers, use an appropriate target type and range constraints. If a field represents money, typically use `BigDecimal` with explicit precision/scale.

## 6. Limiting Nesting Depth

JSON can nest objects/arrays very deeply:

```json
{
  "a": {
    "b": {
      "c": {
        "d": {
          "value": 1
        }
      }
    }
  }
}
```

`maxNestingDepth()` limits the number of nested structural levels:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(100)
    .build();
```

This limit protects the parser and downstream processing from documents with abnormal nesting. Appropriate values depend on the real schema; typical API requests rarely require hundreds or thousands of nested levels.

Nesting depth is not element count. A flat array can contain vast numbers of elements with low depth; a deeply nested object can have few tokens yet high depth. Control both patterns if risks warrant it.

## 7. Limiting the Whole Document and Token Count

Newer Jackson Core versions provide additional limits on total document length and total token count.

### 7.1. maxDocumentLength

In versions providing this API (from the 2.16 line), you can cap document length:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxDocumentLength(5_000_000L)
    .build();
```

Document limits help prevent a document from carrying excessive content even when every individual string, name, and number is within its own limit. Units depend on the input source (bytes or characters). Consult the documentation of the Jackson version you use for exact semantics.

### 7.2. maxTokenCount

Starting in Jackson Core 2.18, the builder supports limiting total tokens:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxTokenCount(100_000L)
    .build();
```

A token is a parser unit such as object start/end, array start/end, field name, string, number, boolean, or null. Token count limits can help control documents with too many small properties or elements.

A value of `0` or negative means unlimited for the token count API in supporting versions. Use this limit only when your Jackson Core version provides the corresponding method.

### 7.3. Do Not Confuse the Limits

| Limit | Protects Against | Does Not Directly Protect Against |
|---|---|---|
| `maxStringLength` | An overly long single string value | Excessively large total body or too many short strings |
| `maxNameLength` | An overly long single property name | Too many properties or disallowed keys |
| `maxNumberLength` | An overly long numeric literal | Numeric values outside range despite short tokens |
| `maxNestingDepth` | Overly deeply nested objects/arrays | Flat arrays with too many elements |
| `maxDocumentLength` | Overly long documents | Business rules of individual fields |
| `maxTokenCount` | Too many small tokens | Range/format of individual values |

Combining multiple limits creates stronger defense than any single limit alone.

## 8. Choosing Limits Appropriate to the Contract

No single set of numbers fits every API. Choose limits based on valid data sizes and how clients use each endpoint.

For example, a profile-creation endpoint might use:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(64)
    .maxStringLength(128 * 1024)
    .maxNameLength(128)
    .maxNumberLength(64)
    .maxDocumentLength(2 * 1024 * 1024L)
    .build();
```

These are only illustrative values. A metadata upload endpoint may need different limits from an endpoint accepting long comments or batch records.

Selection workflow:

1. Collect typical valid payloads and the largest payload permitted by the contract.
2. Classify endpoints by data category, such as metadata, forms, batches, rich text, or file metadata.
3. Set thresholds with a reasonable headroom above the maximum valid values.
4. Configure parser limits on the factory used by the endpoint.
5. Add overall request limits and per-field validation.
6. Monitor constraint errors and adjust based on real data.

Do not set limits tightly around the average size. Clients may send Unicode, escape sequences, extended field names, or valid data near contract boundaries.

## 9. Combining Parser Constraints with JSON Schema and Bean Validation

These layers typically cooperate as follows:

| Layer | Examples | Timing |
|---|---|---|
| Transport/request limit | 2 MB body limit after handling transfer/content encoding per server policy | When receiving the request |
| Jackson `StreamReadConstraints` | Max string, max property name, max number token, nesting depth | While parsing tokens |
| JSON Schema | `maxLength`, `maxProperties`, `maximum`, `maxItems`, `additionalProperties` | After creating a JSON representation to validate |
| Bean Validation | `@Size`, `@Digits`, `@DecimalMax`, custom constraints | After deserializing into Java objects |
| Domain/service | Whether values are valid for the account/state | During business processing |

DTO example:

```java
public class ProfileRequest {
    @NotBlank
    @Size(max = 80)
    private String displayName;

    @Size(max = 500)
    private String biography;

    @NotNull
    @DecimalMin("0.00")
    @DecimalMax("1000000.00")
    @Digits(integer = 7, fraction = 2)
    private BigDecimal monthlyBudget;
}
```

Parser constraints cap the largest string token and unusually long numeric tokens across the mapper/factory. Bean Validation constrains `displayName`, `biography`, and `monthlyBudget` individually according to the DTO contract.

### 9.1. Why Does @Size Not Replace maxStringLength?

`@Size(max = 500)` only executes after Jackson has read the string and constructed the Java value. If a request sends a massive string, the parser still has to read and decode it before Bean Validation gets a chance to reject it.

Therefore:

- `maxStringLength` protects the parser against oversized string tokens.
- `@Size` enforces the contract of a specific property after binding.

The two limits can differ. For instance, the parser might allow strings up to 128 KB because an upload metadata field can be long, while `biography` is only allowed 500 characters.

### 9.2. Why Does JSON Schema maxLength Not Replace Parser Constraints?

A JSON Schema validator typically needs a `JsonNode` or parsed representation. If a string is already huge, memory has been allocated to build the node before the schema can enforce `maxLength`.

Schemas are very useful for checking per-field limits and shared contracts, but they should not be treated as the sole defense against oversized tokens. Use parser constraints and transport limits to control resources earlier.

## 10. Limiting Total Requests at the HTTP Layer

`StreamReadConstraints` constrains tokens/documents at the parser level. It does not replace body limits on the HTTP server, reverse proxy, API gateway, or framework.

A request may contain multiple JSON documents or non-JSON data depending on protocol. In addition, `Content-Length` can be absent in streaming/chunked requests. Therefore, limit the actual data read rather than relying solely on headers.

Configuration points:

- Reverse proxy/API gateway: limit request body per route.
- HTTP server/framework: limit bytes read from the request stream.
- If using gzip or content encoding: consider limiting both compressed bytes and decompressed bytes to prevent decompression bombs.
- Jackson: limit document/token/string/name/number/depth.
- Application: limit record counts, dynamic field counts, and business content sizes.

Do not read the entire body into `byte[]` or `String` first and check size afterward if the goal is memory protection. Use byte-limited streams or the framework's body-limiting mechanisms.

## 11. Applying Constraints to Every Parser in the Application

`StreamReadConstraints` is bound to `JsonFactory`. If an application has multiple mappers/factories, verify that every reading path uses a configured factory:

```java
JsonFactory apiFactory = JsonFactory.builder()
    .streamReadConstraints(apiConstraints)
    .build();

ObjectMapper apiMapper = new ObjectMapper(apiFactory);

JsonFactory importFactory = JsonFactory.builder()
    .streamReadConstraints(importConstraints)
    .build();

ObjectMapper importMapper = new ObjectMapper(importFactory);
```

This example lets APIs and batch imports use different limits. APIs can accept small strings and short bodies; internal imports can accept larger batches while still enforcing clear limits.

### 11.1. Do Not Mutate Shared Mapper Configuration Per Request

Create factories/mappers with fixed constraints at initialization time. Do not mutate the configuration of a singleton mapper on each request because concurrent requests may share it, yielding unpredictable behavior.

If an endpoint needs a distinct policy, create a pre-configured mapper/reader/factory and inject it per endpoint or service. Only create additional mappers when a genuinely different parser configuration is needed; mappers should be reused, not created per request.

### 11.2. Parsers Created Outside a Mapper

If code calls directly:

```java
JsonParser parser = anotherFactory.createParser(input);
```

the parser uses the constraints of `anotherFactory`, and does not inherit configuration from a different `ObjectMapper`. Inspect every JSON reading path: controllers, message consumers, file imports, scheduled jobs, test helpers, and integration adapters.

## 12. Handling Errors When Limits Are Exceeded

When input exceeds `StreamReadConstraints`, Jackson throws a constraint error while reading. In Jackson 2.x, you may encounter `StreamConstraintsException` in package `com.fasterxml.jackson.core.exc`.

Example handling at the request-ingestion layer:

```java
try {
    CreateRequest request = mapper.readValue(input, CreateRequest.class);
    process(request);
} catch (StreamConstraintsException ex) {
    throw new InvalidRequestException(
        "JSON input exceeds an allowed size or structure limit",
        ex
    );
} catch (JsonProcessingException ex) {
    throw new InvalidRequestException("Invalid JSON request", ex);
}
```

Specific exception types and package imports may change across major versions. Jackson 3 moves Core to package `tools.jackson.core...`; use the exception types matching your actual dependencies.

### 12.1. Do Not Return Internal Details to Clients

Exception messages can contain limit values, token types, or parser positions. Details may be recorded in controlled internal logs, while public responses should use stable error codes such as `REQUEST_TOO_LARGE` or `JSON_CONSTRAINT_EXCEEDED`.

Do not log the entire string or property name that exceeded a limit if the data could be sensitive or huge. Logging the constraint type, endpoint, approximate size, and correlation id is generally more useful.

### 12.2. Distinguish Constraint Errors from Schema Validation Errors

If the parser rejects an oversized string, the JSON Schema validator never ran. If the parser accepts it but the schema's `maxLength` fails, that is a schema violation. If the schema passes but the DTO's `@Size` fails, that is a Bean Validation violation.

Categorizing errors helps operations know which defense layer triggered and avoids labeling every failure a "JSON syntax error."

## 13. Testing Parser Limits

Create a dedicated factory with small limits in tests to verify behavior without generating massive payloads:

```java
class StreamReadConstraintsTest {
    private ObjectMapper mapperWithLimits() {
        StreamReadConstraints constraints = StreamReadConstraints.builder()
            .maxNestingDepth(4)
            .maxStringLength(16)
            .maxNameLength(12)
            .maxNumberLength(8)
            .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(constraints)
            .build();

        return new ObjectMapper(factory);
    }

    @Test
    void rejectsStringAboveConfiguredLimit() {
        ObjectMapper mapper = mapperWithLimits();

        assertThrows(StreamConstraintsException.class,
            () -> mapper.readTree("{\"value\":\"0123456789abcdef0123\"}"));
    }

    @Test
    void rejectsPropertyNameAboveConfiguredLimit() {
        ObjectMapper mapper = mapperWithLimits();

        assertThrows(StreamConstraintsException.class,
            () -> mapper.readTree("{\"propertyNameTooLong\":1}"));
    }

    @Test
    void rejectsNumberAboveConfiguredLimit() {
        ObjectMapper mapper = mapperWithLimits();

        assertThrows(StreamConstraintsException.class,
            () -> mapper.readTree("{\"value\":1234567890123}"));
    }
}
```

The example above uses `maxNameLength()`, so it requires Jackson Core 2.16 or later. For nesting depth tests, construct JSON nested deeper than allowed and verify the parser rejects it.

String/name limits are enforced upon buffer growth, so tests should use values sufficiently beyond the threshold rather than testing off by a single unit. Do not write tests assuming every single boundary value will be rejected with exact precision.

### 13.1. Test the Actual Execution Path

Testing `ObjectMapper.readTree()` directly confirms the factory has constraints. However, production applications may use a different mapper in the framework. Write integration tests for controllers/message consumers using the truly injected mapper.

Verify:

- Request bodies exceeding transport limits.
- Overly long string values.
- Overly long property names.
- Overly long numeric tokens.
- Overly deep JSON nesting.
- Documents with too many properties/tokens if configured.
- Valid requests near limits are still accepted.
- Error handlers translate constraint exceptions into appropriate responses.

## 14. Notes on Jackson Versions

Limits were added across versions:

| Feature | Jackson Core Version |
|---|---|
| `StreamReadConstraints` and `maxStringLength`, `maxNumberLength`, `maxNestingDepth` | 2.15 and later |
| `maxNameLength` | 2.16 and later |
| `maxDocumentLength` | 2.16 and later |
| `maxTokenCount` | 2.18 and later |

Default values also changed across release lines. For example, Jackson 2.15 initially used a lower default string limit; common 2.16/2.17 releases have defaults such as:

| Constraint | Typical Default in Jackson Core 2.16/2.17 |
|---|---:|
| Maximum number token length | 1,000 |
| Maximum string value length | 20,000,000 |
| Maximum property name length | 50,000 |
| Maximum nesting depth | 1,000 |

These are defaults of the stated versions, not recommendations for every application. Check the Javadoc for your exact version and configure explicitly per your contract. Jackson 3.x changes some defaults and package namespaces; do not copy the 2.x version table directly to major version 3.

## 15. Common Misconceptions

**`maxStringLength` limits the total body.** Incorrect. It limits individual string values; total body size must be bounded at the HTTP/parser document layer.

**`maxStringLength` also limits property names.** Incorrect. Property names have `maxNameLength()` starting in Jackson Core 2.16.

**`maxNameLength` limits the number of fields.** Incorrect. It limits the length of each name; field counts must be bounded via token count, JSON Schema `maxProperties`, or custom logic.

**`maxNumberLength` guarantees numbers stay in business range.** Incorrect. It limits literal length; range/precision requires schema, Bean Validation, or domain logic.

**`@Size` protects the parser against large strings.** Incorrect. Bean Validation runs after objects have been created. Use `maxStringLength` and body limits for early protection.

**JSON Schema `maxLength` is enough to stop huge string payloads.** Validators usually must parse JSON first; use parser constraints and transport limits as an earlier resource shield.

**A single limit solves every input DoS.** Incorrect. You must account for body size, token size, depth, token count, record count, timeouts, decompression, and processing logic.

**Jackson defaults are identical across all versions.** Incorrect. Limits were added across releases and several defaults changed. Check your exact runtime `jackson-core`.

**Configuring a mapper means every parser shares the same limits.** Only parsers created from the configured factory receive those limits. Audit independent mappers/factories across the application.

## 16. Process for Hardening JSON Input

1. Determine the valid maximum request size per endpoint.
2. Set body limits at the gateway, HTTP server, or framework; also control decompressed data.
3. Configure `StreamReadConstraints` on the `JsonFactory` used by the actual mapper.
4. Set `maxStringLength` to match the largest valid string value.
5. Set `maxNameLength` if supported by your Jackson Core version, especially with Maps or dynamic fields.
6. Set `maxNumberLength` to reject abnormal numeric tokens.
7. Set `maxNestingDepth` to bound deep nesting.
8. Consider `maxDocumentLength` and `maxTokenCount` in supporting versions.
9. Use JSON Schema/Bean Validation to check per-field limits, numeric ranges, property counts, and element counts.
10. Control unknown properties and dynamic keys with allowlists or bounded `@JsonAnySetter`.
11. Translate constraint exceptions into stable error responses without leaking sensitive payloads.
12. Test both the largest valid payloads and out-of-bounds payloads on the real production mapper.
13. Monitor rejection errors and adjust thresholds when contracts evolve.

## Conclusion

`StreamReadConstraints` lets Jackson Core constrain input tokens and structures right during parsing. `maxStringLength` bounds string values, `maxNameLength` bounds property names (from 2.16), `maxNumberLength` bounds numeric token length, and `maxNestingDepth` bounds nested structures. Newer releases also add document length and token count limits. These limits protect parser resources but do not replace request body limits, JSON Schema, or Bean Validation: the parser controls token dimensions, schemas check the JSON contract, Bean Validation checks Java objects, and the service/domain layer checks business rules. Configure the factory actually used in the application, choose thresholds based on valid data, and test boundary cases.

## References

- [Jackson Core 2.16 StreamReadConstraints](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-core/2.16.2/com/fasterxml/jackson/core/StreamReadConstraints.html) — limits and when `maxNameLength` is supported.
- [Jackson Core 2.16 StreamReadConstraints.Builder](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-core/2.16.2/com/fasterxml/jackson/core/StreamReadConstraints.Builder.html) — configuring `maxStringLength`, `maxNameLength`, `maxNumberLength`, and document length.
- [Jackson Core 2.17 StreamReadConstraints](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-core/2.17.3/com/fasterxml/jackson/core/StreamReadConstraints.html) — default constraints of the 2.17 line.
- [Jackson Core processing limits](https://github.com/FasterXML/jackson-core) — processing limits section, input units, and buffer-growth limit enforcement.

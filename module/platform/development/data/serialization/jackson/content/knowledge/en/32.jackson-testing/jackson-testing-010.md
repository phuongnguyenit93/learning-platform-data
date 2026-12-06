# Testing Trailing Data, Duplicate Keys, and Extended Syntax

JSON has a relatively strict syntax: property names and strings must use double quotes, objects cannot have trailing commas, and a JSON document contains a single root value. In real-world systems, however, data sometimes contains extra content after the root, repeated field names, or non-standard syntax emitted by another tool.

When testing Jackson, distinguish three categories of issues:

- **Trailing tokens (extra data after root):** another value or token follows a complete JSON value in the same input.
- **Duplicate object keys:** the same object contains a property name more than once.
- **Non-standard JSON syntax:** such as single quotes, unquoted field names, comments, or trailing commas.

There are also **unknown properties**: a JSON object contains a key not declared on the Java DTO. That is distinct from trailing tokens and duplicate keys. Jackson has dedicated features for each case; enabling one feature does not automatically handle the others.

In APIs receiving JSON from clients or external systems, keep the parser strict to standard JSON and explicitly enable required checks. If you must read legacy data using extended syntax, isolate lenient mode at the boundary instead of relaxing every mapper in the application.

## 1. Distinguishing Four Types of Unexpected Data

Suppose we have a DTO:

```java
public class UserRequest {
    private String name;
    private int age;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
```

The following inputs are not the same kind of error:

| Category | Example | Relevant Jackson mechanism |
|---|---|---|
| Unknown property | `{"name":"An","age":20,"role":"ADMIN"}` | `FAIL_ON_UNKNOWN_PROPERTIES`, `@JsonIgnoreProperties`, `@JsonAnySetter` |
| Duplicate property | `{"name":"An","name":"Binh"}` | `StreamReadFeature.STRICT_DUPLICATE_DETECTION` |
| Trailing root value | `{"name":"An","age":20} {"name":"Binh","age":21}` | `FAIL_ON_TRAILING_TOKENS` |
| Non-standard syntax | `{'name':'An','age':20}` | `JsonReadFeature` and parser configuration |

A single request can exhibit multiple issues simultaneously, such as an object with duplicate keys followed by a second root value. When testing, write separate tests for each condition so it is clear which feature is responsible.

## 2. Strict JSON Is the Starting Point

Standard JSON requires property names and strings to be enclosed in double quotes. Valid example:

```json
{
  "name": "An",
  "age": 20
}
```

The following forms are not standard JSON syntax:

```text
{'name': 'An'}       // single quotes
{name: "An"}         // unquoted field name
{"age": 020}         // leading zero
{"age": 20,}         // trailing comma
{/* comment */ "age": 20}
```

By default, Jackson parses JSON in strict mode. Non-standard syntax extensions are accepted only when the application explicitly enables the corresponding parser feature. This is intentional: if every parser enabled extensions by default, non-standard data would spread and create discrepancies across parsers in the system.

A strict configuration can be declared explicitly:

```java
JsonFactory factory = JsonFactory.builder().build();
ObjectMapper mapper = new ObjectMapper(factory)
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

The factory keeps the parser strict by default; `FAIL_ON_TRAILING_TOKENS` adds verification that input contains only one root value. Duplicate detection is a separate feature that can be enabled whenever required by the contract.

## 3. Checking Extra Data After Root with FAIL_ON_TRAILING_TOKENS

A JSON document has one root value. Yet an input stream might contain extra data after the root:

```json
{"name":"An","age":20} {"name":"Binh","age":21}
```

If an application expects a single `UserRequest`, the first object could bind successfully while the remainder goes unnoticed contrary to API intent. The same issue occurs with garbage trailing valid JSON:

```text
{"name":"An","age":20} unexpected-data
```

To require that no tokens remain after the root value, enable:

```java
ObjectMapper mapper = new ObjectMapper()
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

When enabled, Jackson inspects the remainder of the input after deserializing the root value. If another token appears, reading fails with a mapping/parsing error.

### 3.1. Why Enable This for Single-Document APIs?

If an endpoint expects one JSON object, trailing data usually indicates:

- The client accidentally sent two documents in a single body.
- A producer concatenated payloads incorrectly.
- A component read only the start of the stream.
- Extra out-of-contract data was injected into the input.
- A validation layer inspected a different portion of the body than the binding layer processed.

Failing early prevents gateways, signature verification layers, and application code from interpreting the same body differently.

### 3.2. Testing Trailing Tokens

```java
class TrailingTokenTest {
    private final ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    @Test
    void rejectsSecondRootValue() {
        String input = """
            {"name":"An","age":20}
            {"name":"Binh","age":21}
            """;

        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue(input, UserRequest.class));
    }

    @Test
    void rejectsGarbageAfterRootValue() {
        String input = "{\"name\":\"An\",\"age\":20} trailing";

        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue(input, UserRequest.class));
    }
}
```

Test both a valid second root value and invalid trailing characters after the root. Together they prove both forms of trailing data are rejected.

### 3.3. When Should FAIL_ON_TRAILING_TOKENS Not Be Enabled?

Some protocols intentionally stream multiple root values sequentially in a single stream. For example, a file may contain a sequence of JSON objects rather than a JSON array. In that case, each root value is a valid record according to the protocol framing.

Do not call `readValue()` once and ignore the rest. Use sequence-reading APIs such as `MappingIterator`/`ObjectReader.readValues()` or loop over the parser to process each root value:

```java
try (MappingIterator<UserRequest> iterator = mapper
        .readerFor(UserRequest.class)
        .readValues(inputStream)) {
    while (iterator.hasNextValue()) {
        UserRequest request = iterator.nextValue();
        process(request);
    }
}
```

In sequence mode, define record boundaries and error handling for malformed records. Never enable `FAIL_ON_TRAILING_TOKENS` on a reader dedicated to reading multiple root values, because that feature will reject the second value.

## 4. Unknown Properties Are Not Trailing Tokens

An unknown property is a key inside an object that is not recognized by the DTO:

```json
{
  "name": "An",
  "age": 20,
  "department": "Engineering"
}
```

If `UserRequest` has no `department` property, Jackson behaves according to `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` (enabled by default in typical Databind configurations unless annotations or handlers override it).

Disabling the feature:

```java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

allows unknown properties to be ignored. This setting does not check for trailing data after the root and does not detect duplicate keys.

If open-ended data must be retained, use `@JsonAnySetter`; if unknown keys should be ignored on one DTO, use `@JsonIgnoreProperties(ignoreUnknown = true)`. For strict APIs, keep failure enabled to catch misspelled fields and schema drift.

## 5. Duplicate Field Names Within the Same Object

JSON objects should not contain duplicate member names. RFC 8259 states that names should be unique; when names repeat, receiver behavior varies across implementations. Some keep the first value, some keep the last value, and some reject the payload.

Example:

```json
{
  "role": "USER",
  "role": "ADMIN"
}
```

If a producer, gateway, signature verifier, and consumer resolve duplicates differently, the same message can mean different things at different layers. That is why duplicate detection matters for requests carrying permissions, configurations, or financial data.

### 5.1. Behavior Without Duplicate Detection

If the parser does not check for duplicate keys, Jackson normally continues reading both fields. In standard data binding, the property is assigned multiple times and the last value typically overwrites earlier ones. In a `Map` or tree, duplicate entries can similarly overwrite prior entries.

Do not rely on last-wins behavior as part of a contract. Another consumer may apply first-wins or reject. If keys must be unique, configure the parser to detect duplicates.

### 5.2. Enabling STRICT_DUPLICATE_DETECTION

In modern Jackson Core, enable `StreamReadFeature.STRICT_DUPLICATE_DETECTION` when constructing `JsonFactory`:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

When the parser encounters the same property name a second time within the same object, it throws an error instead of silently continuing.

Because this feature operates at the parser level, it covers multiple target types including POJOs, `Map`s, and the tree model. The parser tracks seen field names for the object currently being read, incurring modest memory and CPU overhead. Enable it when contract correctness or security outweighs that overhead, and benchmark on realistic workloads.

In older APIs, you may see equivalent configuration via `JsonParser.Feature.STRICT_DUPLICATE_DETECTION`. That is a legacy API/alias; in new code, prefer `StreamReadFeature` and check the Javadoc for your project's Jackson version.

### 5.3. Duplicate Keys in Nested Objects

Duplicate detection applies per object, including nested objects:

```json
{
  "user": {
    "name": "An",
    "name": "Binh"
  }
}
```

In this example, the duplicate lies inside the `user` object. A strict parser rejects it upon reading the second occurrence of `name` inside that object.

Two distinct objects can validly use the same key:

```json
{
  "billing": {"city": "Hanoi"},
  "shipping": {"city": "HCMC"}
}
```

The name `city` appears in two different objects, so it is not a duplicate within any single object.

## 6. Duplicate Detection When Reading JsonNode

Jackson also provides `DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY`, specifically for reading the tree model:

```java
ObjectMapper treeMapper = new ObjectMapper()
    .enable(DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY);

JsonNode node = treeMapper.readTree(
    "{\"role\":\"USER\",\"role\":\"ADMIN\"}"
);
```

This feature instructs the tree deserializer to fail upon encountering duplicate keys inside a tree object. It does not replace parser-level `STRICT_DUPLICATE_DETECTION` across all data-binding targets.

Distinction:

| Feature | Scope |
|---|---|
| `StreamReadFeature.STRICT_DUPLICATE_DETECTION` | Parser-level; catches duplicates while reading tokens for POJOs, Maps, trees, and other targets |
| `DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY` | Tree model; catches duplicates while building `JsonNode` |

If an application binds JSON directly into POJOs, enabling `FAIL_ON_READING_DUP_TREE_KEY` alone does not protect against duplicate keys generally. Use parser-level strict duplicate detection.

### 6.1. Testing Duplicate Keys with POJOs

```java
class DuplicateKeyTest {
    private final ObjectMapper mapper = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build()
    );

    @Test
    void rejectsDuplicatePropertyDuringPojoBinding() {
        String input = """
            {
              "name": "An",
              "name": "Binh",
              "age": 20
            }
            """;

        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue(input, UserRequest.class));
    }
}
```

### 6.2. Testing Duplicate Keys with Trees

```java
@Test
void rejectsDuplicateKeyWhenReadingTree() {
    ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY);

    String input = "{\"role\":\"USER\",\"role\":\"ADMIN\"}";

    assertThrows(JsonProcessingException.class,
        () -> mapper.readTree(input));
}
```

These two tests verify two distinct mechanisms. In applications requiring duplicate rejection across all target types, configure the parser-level feature on the shared factory.

## 7. Extended Syntax: Single Quotes

Some configuration files or payloads produced by internal tools use single quotes:

```text
{'name': 'An', 'age': 20}
```

This is not standard JSON. Jackson can accept it if `JsonReadFeature.ALLOW_SINGLE_QUOTES` is enabled:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
    .build();

ObjectMapper lenientMapper = new ObjectMapper(factory);
```

Enable this only when the input contract genuinely permits the extension. If a public endpoint advertises standard JSON, keep strict mode and require producers to send double quotes.

## 8. Extended Syntax: Unquoted Field Names

Some configurations write keys without quotes:

```text
{name: "An", age: 20}
```

Enable `JsonReadFeature.ALLOW_UNQUOTED_FIELD_NAMES` to accept it:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_UNQUOTED_FIELD_NAMES)
    .build();
```

Unquoted field names are not standard JSON. This syntax can introduce incompatibilities when forwarded to other parsers or through API gateways. Enable only for controlled legacy sources.

## 9. Extended Syntax: Comments

Standard JSON forbids comments. Jackson can enable Java-style comments:

```text
{
  // User profile
  "name": "An",
  /* age supplied by client */
  "age": 20
}
```

Enable:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
    .build();
```

Jackson also provides `ALLOW_YAML_COMMENTS` for `#`-prefixed comments in supported input styles:

```text
{
  "name": "An" # imported from legacy config
}
```

Do not confuse a comment-accepting parser with a standard JSON contract. If data passes through other tools, comments may be rejected by downstream layers.

## 10. Extended Syntax: Trailing Commas

Standard JSON forbids a comma after the last element:

```text
{
  "name": "An",
  "age": 20,
}
```

Jackson can permit this via `JsonReadFeature.ALLOW_TRAILING_COMMA`:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_TRAILING_COMMA)
    .build();
```

This feature permits trailing commas in objects or arrays. It differs from `ALLOW_MISSING_VALUES`: a trailing comma at the end is not the same as an omitted array element in the middle.

## 11. Extended Syntax: Numbers with Leading Zeros or Non-Standard Forms

Standard JSON numbers forbid arbitrary leading zeros:

```text
{"age": 020}
```

You can enable `JsonReadFeature.ALLOW_LEADING_ZEROS_FOR_NUMBERS` when reading legacy data. However, allowing leading zeros can diverge from other parsers and blur decimal numbers, identifier codes, or zero-padded values.

Other numeric extensions available depending on Jackson version:

| Feature | Example | Note |
|---|---|---|
| `ALLOW_NON_NUMERIC_NUMBERS` | `NaN`, `Infinity`, `-Infinity` | Not standard JSON numbers; not all languages share semantics |
| `ALLOW_LEADING_PLUS_SIGN_FOR_NUMBERS` | `+12` | Leading plus sign is outside JSON number grammar |
| `ALLOW_LEADING_DECIMAL_POINT_FOR_NUMBERS` | `.5` | Missing integer part |
| `ALLOW_TRAILING_DECIMAL_POINT_FOR_NUMBERS` | `12.` | Missing digits after decimal point |
| `ALLOW_MISSING_VALUES` | `[1,,3]` | Parser may represent missing positions as null in arrays |

Numeric extension features were introduced across different releases. Check `JsonReadFeature` in your exact Jackson Core version before configuring. Never enable all extensions just to "parse easily"; each extension widens the contract and can cause cross-language discrepancies.

### 11.1. Leading Zeros Are Not Numeric Precision

`020` may be treated as `20` by one system, as the code string `"020"` by another, or rejected. If a value is a zero-padded identifier, declare the field as a string rather than relying on permissive numeric parsing.

### 11.2. NaN and Infinity

`NaN` and `Infinity` are outside the JSON number grammar. If enabling `ALLOW_NON_NUMERIC_NUMBERS`, define the target Java types and how other consumers represent them. Some languages have floating-point `NaN`/`Infinity`, yet their JSON serializers reject them or emit `null`.

For cross-language APIs, prefer `null` or an explicit status/representation rather than extended-JSON `NaN`/`Infinity`.

## 12. Extended Syntax: Unescaped Control Characters and Permissive Escapes

JSON strings must escape control characters per JSON rules. For example, a newline inside a string must be written as `\n`, not as a raw line break:

```json
{"comment":"first line\nsecond line"}
```

Jackson has permissive features such as `ALLOW_UNESCAPED_CONTROL_CHARS` or `ALLOW_BACKSLASH_ESCAPING_ANY_CHARACTER` in supporting versions. They can help ingest legacy files, yet allow inputs that strict consumers reject.

If required, restrict them to file imports or migration configurations. Do not enable them on public APIs without an explicit compatibility requirement.

## 13. Grouping Extensions into a Dedicated Lenient Mapper

When reading a legacy source that uses multiple extensions, create a dedicated mapper:

```java
JsonFactory legacyFactory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
    .enable(JsonReadFeature.ALLOW_UNQUOTED_FIELD_NAMES)
    .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
    .enable(JsonReadFeature.ALLOW_TRAILING_COMMA)
    .build();

ObjectMapper legacyMapper = new ObjectMapper(legacyFactory)
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

This mapper accepts specific syntax extensions while still enforcing a single root value. This is a critical point: **lenient syntax does not mean accepting trailing data**.

Keep a strict mapper for APIs and a lenient mapper for legacy/import files. Never mutate a singleton mapper per request.

### 13.1. Strict and Lenient Mappers Can Share DTOs

Both mappers can bind to the same DTO:

```java
UserRequest strictValue = strictMapper.readValue(strictJson, UserRequest.class);
UserRequest legacyValue = legacyMapper.readValue(legacyJson, UserRequest.class);
```

The DTO does not need to know whether inputs used single quotes or comments. Syntax belongs to the parser; object validation is the next step.

### 13.2. Do Not Emit Extended Syntax in Output

`JsonReadFeature` controls parser input handling. Jackson serializers still emit standard JSON representations. Never treat a reader's acceptance of syntax extensions as justification for producers to emit non-standard JSON.

## 14. Strict Configuration for Testing API Contracts

A strict mapper for an endpoint accepting a single JSON document can enable both trailing-token checks and duplicate detection:

```java
JsonFactory strictFactory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper strictMapper = new ObjectMapper(strictFactory)
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Here:

- The default parser rejects extended JSON syntax.
- `STRICT_DUPLICATE_DETECTION` rejects duplicate keys in the same object.
- `FAIL_ON_TRAILING_TOKENS` rejects extra root values or tokens after the document.
- `FAIL_ON_UNKNOWN_PROPERTIES` rejects properties absent from the DTO.

These Databind/parser features address separate concerns. If a DTO carries `@JsonIgnoreProperties(ignoreUnknown = true)` or `@JsonAnySetter`, unknown-property handling may differ for that type.

## 15. Testing That Extended Syntax Is Rejected by Strict Mappers

Include tests verifying that the strict mapper rejects extensions prohibited by the contract:

```java
class StrictJsonSyntaxTest {
    private final ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    @Test
    void rejectsSingleQuotedStrings() {
        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue("{'name':'An','age':20}", UserRequest.class));
    }

    @Test
    void rejectsUnquotedFieldNames() {
        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue("{name:'An'}", UserRequest.class));
    }

    @Test
    void rejectsTrailingComma() {
        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue("{\"name\":\"An\",}", UserRequest.class));
    }

    @Test
    void rejectsComments() {
        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue("{/*comment*/\"name\":\"An\"}", UserRequest.class));
    }
}
```

These tests confirm parser strictness. If the project uses another mapper created by a framework, test the actual mapper injected into controllers or integration tests rather than only an isolated `new ObjectMapper()`.

## 16. Testing a Lenient Mapper While Still Guarding Trailing Data

```java
class LegacyJsonSyntaxTest {
    private final ObjectMapper mapper = new ObjectMapper(
        JsonFactory.builder()
            .enable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
            .enable(JsonReadFeature.ALLOW_UNQUOTED_FIELD_NAMES)
            .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
            .enable(JsonReadFeature.ALLOW_TRAILING_COMMA)
            .build()
    ).enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    @Test
    void acceptsConfiguredExtensions() throws Exception {
        UserRequest user = mapper.readValue(
            "{name:'An', age:20, /* old export */}",
            UserRequest.class
        );

        assertEquals("An", user.getName());
        assertEquals(20, user.getAge());
    }

    @Test
    void stillRejectsSecondRootValue() {
        String input = "{name:'An'} {name:'Binh'}";

        assertThrows(JsonProcessingException.class,
            () -> mapper.readValue(input, UserRequest.class));
    }
}
```

The lenient mapper accepts only enabled extensions. It still rejects duplicate keys when parser-level duplicate detection is enabled and still rejects trailing root values when `FAIL_ON_TRAILING_TOKENS` is enabled.

## 17. Testing by Matrix Instead of a Single Example

A test suite should verify each condition independently:

| Input case | Strict mapper | Legacy mapper with matching feature enabled |
|---|---|---|
| Standard JSON | Accept | Accept |
| Single quotes | Reject | Accept if `ALLOW_SINGLE_QUOTES` enabled |
| Unquoted field name | Reject | Accept if `ALLOW_UNQUOTED_FIELD_NAMES` enabled |
| Java comment | Reject | Accept if `ALLOW_JAVA_COMMENTS` enabled |
| Trailing comma | Reject | Accept if `ALLOW_TRAILING_COMMA` enabled |
| Duplicate key | Reject when strict duplicate detection enabled | Still reject if feature enabled |
| Second root value | Reject when `FAIL_ON_TRAILING_TOKENS` enabled | Still reject if feature enabled |
| Unknown property | Per `FAIL_ON_UNKNOWN_PROPERTIES`/annotations | Per separate Databind configuration |
| Leading zero | Reject by default | Accept if corresponding feature enabled |

Do not enable every extension in one test. Isolated tests pinpoint which behavior changed when a configuration changes.

## 18. Risks of Accepting Extended Syntax

Permissive parsing can be useful for legacy data, yet introduces risks:

- **Parser discrepancies:** a gateway may parse strictly while the backend parses leniently, or vice versa.
- **Signature/canonicalization mismatches:** layers may normalize duplicate keys, whitespace, or numbers differently prior to signing/verification.
- **Schema drift:** producers gradually rely on extensions unsupported by other consumers.
- **Input ambiguity:** duplicate keys cause inconsistent first-wins/last-wins outcomes.
- **Harder debugging:** payloads are no longer standard JSON, breaking formatters and validators.
- **Expanded input surface:** parsers accept more encodings, complicating contracts and tests.

For payloads involving authentication, authorization, payments, or signed requests, prefer strict syntax and duplicate detection. If a system must ingest legacy syntax, normalize at a controlled boundary into a standard representation before passing to downstream layers.

## 19. Normalizing Legacy Data

A pipeline can ingest legacy input at the first step and convert it into an object or standard canonical JSON:

```text
Legacy input
    |
    v
Lenient parser (only needed extensions)
    |
    v
JsonNode / DTO
    |
    v
Validation + normalization
    |
    v
Strict JSON output / internal model
```

Example:

```java
JsonNode tree = legacyMapper.readTree(legacyInput);
validateLegacyTree(tree);

String canonicalJson = strictMapper.writeValueAsString(tree);
```

This is normalization through Jackson's tree model, not canonical JSON for digital signatures. If signing payloads is required, use an agreed canonicalization standard; `writeValueAsString()` does not guarantee canonical field ordering or byte representations under all configurations.

## 20. Key Features to Remember

| Feature | Purpose | Scope |
|---|---|---|
| `DeserializationFeature.FAIL_ON_TRAILING_TOKENS` | Rejects tokens/root values after the bound root | After reading root value |
| `StreamReadFeature.STRICT_DUPLICATE_DETECTION` | Rejects duplicate keys within an object | Parser level, all targets |
| `DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY` | Rejects duplicate keys when building trees | Tree model |
| `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` | Rejects keys unmapped to the DTO | Databind property resolution |
| `JsonReadFeature.ALLOW_SINGLE_QUOTES` | Allows single quotes | Parser syntax |
| `JsonReadFeature.ALLOW_UNQUOTED_FIELD_NAMES` | Allows unquoted field names | Parser syntax |
| `JsonReadFeature.ALLOW_JAVA_COMMENTS` | Allows `//` and `/* ... */` | Parser syntax |
| `JsonReadFeature.ALLOW_YAML_COMMENTS` | Allows `#`-style comments | Parser syntax |
| `JsonReadFeature.ALLOW_TRAILING_COMMA` | Allows trailing commas | Parser syntax |
| `JsonReadFeature.ALLOW_LEADING_ZEROS_FOR_NUMBERS` | Allows numbers with leading zeros | Parser number grammar |
| `JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS` | Allows `NaN`/`Infinity` | Parser number grammar |
| `JsonReadFeature.ALLOW_MISSING_VALUES` | Allows omitted array slots | Parser array syntax |

`JsonReadFeature` flags were added across various Jackson Core versions. Check the Javadoc for your exact version; never assume every constant exists in older dependencies. None of these extensions are enabled by default in standard strict parsers.

## 21. Version and API Notes

`JsonReadFeature` is the modern parser API for JSON extensions. Older codebases may reference `JsonParser.Feature.ALLOW_*`; many older flags were superseded/deprecated in favor of `JsonReadFeature`.

For duplicate detection, new code should prefer `StreamReadFeature.STRICT_DUPLICATE_DETECTION`. Older APIs via `JsonParser.Feature.STRICT_DUPLICATE_DETECTION` may exist as compatibility aliases depending on version.

Always align `jackson-core`, `jackson-databind`, and dataformat modules using a BOM or matching versions. If the compiler rejects a feature constant, check the actual compile/runtime versions rather than substituting a similarly named flag.

## 22. Common Mistakes

**Confusing trailing root values with unknown properties.** `FAIL_ON_TRAILING_TOKENS` checks data after the root; `FAIL_ON_UNKNOWN_PROPERTIES` checks keys inside an object.

**Assuming Jackson always rejects duplicate keys.** By default, the parser can accept them and binding may overwrite earlier values. Enable `STRICT_DUPLICATE_DETECTION` if keys must be unique.

**Enabling only `FAIL_ON_READING_DUP_TREE_KEY` and thinking POJOs are protected.** That feature applies only to the tree model. Use parser-level duplicate detection for all targets.

**Enabling `FAIL_ON_TRAILING_TOKENS` when reading valid sequences.** If inputs intentionally hold multiple root values, use `MappingIterator`/stream readers and define explicit framing.

**Assuming enabling single quotes enables all other extensions.** Each `JsonReadFeature` is independent; enable only the needed extensions.

**Treating JSON with comments or trailing commas as standard JSON.** These are extensions. Document them in the contract so consumers are aware.

**Using a lenient mapper for every endpoint.** Permissive mode increases ambiguity. Dedicate a separate mapper to legacy data.

**Relying on first-wins or last-wins order for duplicate keys.** Behavior differs across implementations. Reject duplicates instead of picking a value.

**Concatenating multiple JSON root values without defining framing.** Use a JSON array or a sequence protocol with explicit boundaries.

**Assuming re-serializing with Jackson produces canonical JSON.** Default output is not a canonicalization standard for signatures or hashes. Use dedicated canonicalization rules if byte identity matters.

## 23. Jackson Input Testing Workflow

1. Determine whether an endpoint accepts a single JSON document or a sequence of multiple root values.
2. Enable `FAIL_ON_TRAILING_TOKENS` wherever only a single document is permitted.
3. Decide whether duplicate keys must be rejected; enable `STRICT_DUPLICATE_DETECTION` if required.
4. If reading `JsonNode`, consider `FAIL_ON_READING_DUP_TREE_KEY` for tree-specific protection or rely on the shared parser-level feature.
5. Define the unknown-property policy independently from trailing tokens and duplicate keys.
6. Keep parsers strict for standard JSON contracts.
7. If legacy syntax must be read, enable only the required `JsonReadFeature` flags on a dedicated factory/mapper.
8. Never enable extensions solely to mask producer bugs; fix the producer whenever possible.
9. Write tests for standard JSON, trailing root values, garbage after root, duplicate keys in root/nested objects, unknown properties, and each permitted/rejected extension.
10. Run tests against the actual mapper injected into the application/framework.
11. For signed or security-sensitive inputs, verify consistent duplicate handling and normalization across all layers.
12. Document parser policies in the API contract and keep test fixtures in CI.

## Conclusion

Testing trailing data, duplicate keys, and extended syntax requires applying the right feature at each layer. `FAIL_ON_TRAILING_TOKENS` ensures a single read consumes only one root document; `StreamReadFeature.STRICT_DUPLICATE_DETECTION` rejects duplicate keys inside objects at the parser level; `FAIL_ON_READING_DUP_TREE_KEY` adds protection specifically for the tree model; and `FAIL_ON_UNKNOWN_PROPERTIES` handles keys absent from DTOs. Extensions such as single quotes, unquoted names, comments, trailing commas, and leading zeros should be enabled via `JsonReadFeature` only for specific legacy requirements. Keep strict mappers for standard APIs, isolate lenient mappers to special sources, and test each condition separately to prevent ambiguity across producers, gateways, and consumers.

## References

- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) — JSON grammar and the recommendation that object member names should be unique.
- [Jackson Core JsonReadFeature](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/json/JsonReadFeature.html) — parser features for extended syntax.
- [Jackson Core StreamReadFeature](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadFeature.html) — parser-level strict duplicate detection.
- [Jackson Databind DeserializationFeature](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html) — trailing token, unknown property, and duplicate tree key features.

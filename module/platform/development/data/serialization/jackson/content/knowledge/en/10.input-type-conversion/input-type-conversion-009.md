# Distinguishing Strict Configuration from Relaxed Syntax Features

Jackson can read JSON according to standard syntax rules or accept additional relaxed notation forms for compatibility with legacy data and non-standard JSON producers. Beyond syntax, Jackson Databind also provides options determining whether input type conversions are allowed, such as numeric strings to integers, single values to one-element lists, or numbers to enum ordinals.

These two configuration groups solve two different problems:

- **Parser configuration** decides whether input text is acceptable JSON syntax.
- **Databind configuration** decides the rules by which valid JSON tokens map to target Java types.

Understanding these two layers helps design predictable data boundaries: invalid data is rejected at the right stage, while compatibility exceptions are enabled intentionally with clear scope.

## 1. Standard JSON and Relaxed Syntax

Standard JSON requires property names and strings to use double quotes, with no comments, no trailing commas, and no leading plus signs or leading zeros on numbers. Standard literals are true, false, and null. A JSON document represents a single root value.

Standard JSON example:

```json
{
  "username": "an",
  "age": 21,
  "active": true,
  "roles": ["READER", "EDITOR"]
}
```

Some data sources produce convenient notation that violates standard JSON syntax:

```text
{
  // User information
  username: 'an',
  age: 021,
  active: true,
}
```

This snippet has comments, unquoted property names, single-quoted strings, a number with a leading zero, and a trailing comma. A standard JSON parser will reject it.

Jackson has extension features to read several such forms. They do not turn that data into standard JSON; they simply make the parser accept extra non-standard syntax.

## 2. Two Configuration Layers to Distinguish

The processing flow can be visualized as:

```text
Input text
      │
      ▼
Jackson Core: tokenizer/parser
      │
      │  Is syntax valid per parser configuration?
      ▼
JSON tokens
      │
      ▼
Jackson Databind
      │
      │  Do tokens match Java types?
      │  Is coercion permitted?
      ▼
DTO / record / Map / List / scalar
      │
      ▼
Business validation
```

For example:

- JSON with unquoted field names or single-quoted strings may be rejected at the parser.
- JSON with property age as string "21" is valid JSON, but Databind must decide whether to allow converting it to Java int.
- JSON with age equal to -5 may parse and bind successfully yet still be invalid under business rules if age must be non-negative.

Do not use a parser option to fix type conversion errors, or use coercion to legitimize syntactically invalid JSON.

## 3. Strict Parser Configuration

Jackson disables common syntax extensions by default. You can build a strict JsonFactory and pass it to ObjectMapper:

```java
JsonFactory strictFactory = JsonFactory.builder()
    .build();

ObjectMapper strictMapper = new ObjectMapper(strictFactory);
```

In modern configuration, relaxed reading features are represented by JsonReadFeature in package com.fasterxml.jackson.core.json.

By default, these extension features are disabled. You can explicitly build a strict mapper to document the application's policy:

```java
JsonFactory strictFactory = JsonFactory.builder()
    .disable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
    .disable(JsonReadFeature.ALLOW_YAML_COMMENTS)
    .disable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
    .disable(JsonReadFeature.ALLOW_UNQUOTED_FIELD_NAMES)
    .disable(JsonReadFeature.ALLOW_TRAILING_COMMA)
    .disable(JsonReadFeature.ALLOW_MISSING_VALUES)
    .build();

ObjectMapper strictMapper = new ObjectMapper(strictFactory);
```

These disable calls make the policy explicit during code review. On a fresh mapper, this is also the default state of the corresponding relaxed reading features.

### 3.1. When the parser rejects non-standard syntax

For example:

```java
String json = "{ username: 'an' }";

UserInput input = strictMapper.readValue(json, UserInput.class);
```

The parser throws an error because username is not a double-quoted property name per standard JSON. Having a username property on the DTO does not make that syntax valid.

Parser errors typically belong to JsonParseException or subclasses of JsonProcessingException. Exception details usually include line/column or byte/character offsets to locate the offending text.

### 3.2. Enabling duplicate key detection

A JSON object should not contain multiple properties with the same name. For example:

```json
{
  "role": "USER",
  "role": "ADMIN"
}
```

Without validation, some data representations may keep the last value, rendering the payload's meaning ambiguous. Duplicate key detection can be enabled at the parser layer:

```java
JsonFactory strictFactory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper strictMapper = new ObjectMapper(strictFactory);
```

When detecting repeated property names within the same object, the parser reports an error rather than letting the application proceed with an ambiguous value.

Duplicate detection adds overhead to track field names during parsing. For external payloads, this configuration is useful when clarity and consistency matter. Measure performance if processing very large data volumes.

FAIL_ON_READING_DUP_TREE_KEY is a separate Databind option for duplicate keys when reading tree models. If duplicate detection is needed at the parser level across multiple read styles, STRICT_DUPLICATE_DETECTION expresses the policy at a more appropriate layer.

## 4. Relaxed Syntax Features in JsonReadFeature

The following features let the parser accept convenient notation outside standard JSON. Enable only features the data source truly requires.

| Feature | Accepted input form | Notes |
| --- | --- | --- |
| ALLOW_JAVA_COMMENTS | // and /* ... */ comments | Comments are not part of standard JSON |
| ALLOW_YAML_COMMENTS | Comments starting with # | This syntax is common in configuration files |
| ALLOW_SINGLE_QUOTES | Single-quoted strings | Standard JSON requires double quotes |
| ALLOW_UNQUOTED_FIELD_NAMES | Unquoted property names | Not standard JSON field names |
| ALLOW_TRAILING_COMMA | Comma before closing object or array brace | Disallowed by standard JSON |
| ALLOW_MISSING_VALUES | Omitted array elements between two commas | Parser may represent missing elements as null |
| ALLOW_LEADING_ZEROS_FOR_NUMBERS | Numbers like 0012 | Standard JSON disallows leading zeros |
| ALLOW_LEADING_PLUS_SIGN_FOR_NUMBERS | Numbers like +12 | Standard JSON does not use leading plus signs |
| ALLOW_LEADING_DECIMAL_POINT_FOR_NUMBERS | Numbers like .5 | Standard JSON requires a digit before the decimal point |
| ALLOW_TRAILING_DECIMAL_POINT_FOR_NUMBERS | Numbers like 5. | Standard JSON requires a digit after the decimal point |
| ALLOW_NON_NUMERIC_NUMBERS | Values like NaN, Infinity | Not standard JSON numbers |
| ALLOW_BACKSLASH_ESCAPING_ANY_CHARACTER | Escaping characters outside the standard escape set | May mask improperly generated data |
| ALLOW_UNESCAPED_CONTROL_CHARS | Literal control characters inside strings | Standard JSON requires escaping control characters |

Feature names and support levels may depend on the Jackson Core version. Check the Javadoc for the exact release line used by the project.

### 4.1. Comments and single quotes

Example input:

```text
{
  // Account
  'username': 'an',
  /* state */
  'active': true
}
```

Parser configuration:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
    .enable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

This configuration permits Java-style comments and single-quoted strings. It still does not enable other extensions like unquoted field names or trailing commas.

### 4.2. Unquoted field names

Input:

```text
{
  username: "an",
  active: true
}
```

Enable the specific feature:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_UNQUOTED_FIELD_NAMES)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Use only when a legacy data source genuinely emits unquoted field names. Field names with spaces, hyphens, or special characters may not match identifier rules allowed by the parser.

### 4.3. Trailing commas and missing elements

Trailing comma:

```text
{
  "username": "an",
  "active": true,
}
```

Permitted by:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_TRAILING_COMMA)
    .build();
```

Omitted array element:

```text
[1, , 3]
```

Can be accepted with ALLOW_MISSING_VALUES; missing positions are treated as null values while reading. This extension easily makes data ambiguous, so it should generally be avoided for API payloads.

### 4.4. Non-standard numbers

The following examples are not standard JSON numbers:

```text
+12
0012
.5
5.
NaN
Infinity
```

Jackson has separate features for each form. Do not enable all of them just because a single data source has one unusual number format. In particular, NaN and Infinity do not belong to standard JSON's number set, and many other JSON systems cannot parse them.

### 4.5. Combining specific extensions intentionally

If a legacy configuration file needs comments, single quotes, and trailing commas, configure exactly those three features:

```java
JsonFactory legacyFactory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
    .enable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
    .enable(JsonReadFeature.ALLOW_TRAILING_COMMA)
    .build();

ObjectMapper legacyMapper = new ObjectMapper(legacyFactory);
```

This configuration still rejects unenabled extensions. That offers better control than enabling every relaxed syntax feature.

## 5. Distinguishing Relaxed Syntax from Databind Coercion

A payload can be standard JSON yet still require type conversion when mapping into Java.

Valid JSON example:

```json
{
  "age": "21",
  "active": "true",
  "score": 9.5
}
```

Target DTO:

```java
public record UserInput(
    int age,
    boolean active,
    int score
) {}
```

The parser reads this JSON because all properties use standard syntax. Databind must then decide:

- Should string "21" convert to int?
- Should string "true" convert to boolean?
- Should decimal number 9.5 convert to int, and if so, should it round, truncate, or reject?

This is **coercion** — converting between JSON input shapes and target Java types. It differs from JsonReadFeature.

### 5.1. Common coercion types

| Input JSON | Target Java type | Decision to control |
| --- | --- | --- |
| String "21" | int | Allow parsing numeric strings or reject? |
| Number 21.5 | int | Allow losing the fractional part? |
| String "true" | boolean | Allow converting strings to boolean? |
| Scalar 21 | List<Integer> | Wrap into a single-element list? |
| Array [21] | int | Unwrap a single-element array to a scalar? |
| Number 1 | Enum | Treat as enum ordinal? |
| Empty string "" | Object/number | Convert to null or an empty value? |

Do not assume all conversions are enabled or disabled alike. Default behavior can depend on target type, features, Jackson version, and framework configuration.

## 6. Strict Databind Configuration

Several features help reject inputs incompatible with Java types.

```java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS)
    .disable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
    .disable(DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS)
    .build();
```

Meaning:

- FAIL_ON_UNKNOWN_PROPERTIES: rejects JSON properties absent from the target Java type. This feature is enabled by default on a plain Jackson ObjectMapper, though framework configurations like Spring Boot may alter defaults.
- FAIL_ON_NULL_FOR_PRIMITIVES: rejects JSON null for Java primitives instead of silently using defaults like 0 or false.
- FAIL_ON_NUMBERS_FOR_ENUMS: rejects mapping numbers to enum ordinals.
- ACCEPT_SINGLE_VALUE_AS_ARRAY: when disabled, does not wrap scalars into single-element collections.
- UNWRAP_SINGLE_VALUE_ARRAYS: when disabled, does not extract the sole element of an array for a scalar.

These features do not make the parser accept or reject comments, single quotes, or trailing commas. They take effect after the parser has produced tokens.

### 6.1. Unknown properties

DTO:

```java
public record UserInput(
    String username,
    int age
) {}
```

JSON:

```json
{
  "username": "an",
  "age": 21,
  "admin": true
}
```

With FAIL_ON_UNKNOWN_PROPERTIES enabled, Jackson reports an error because the DTO has no admin property. This helps detect misspelled fields, extra client data, or out-of-sync schemas.

If a consumer needs compatibility with producers that may add fields, use JsonIgnoreProperties(ignoreUnknown = true) on the specific DTO or configure appropriately. Decide based on the contract rather than disabling strictness globally without understanding the consequences.

### 6.2. Null for primitives

With DTO:

```java
public record AccountInput(
    long id,
    boolean active
) {}
```

Payload:

```json
{
  "id": null,
  "active": null
}
```

Java primitives cannot hold null. If FAIL_ON_NULL_FOR_PRIMITIVES is disabled, Jackson may use primitive defaults depending on context. That can cause malformed payloads to be interpreted as id = 0 or active = false.

Enabling the feature rejects null explicitly. If business logic needs to distinguish omitted fields, sent null, and sent values, consider wrapper types (Long, Boolean), creator configuration, or presence-aware models.

### 6.3. Numbers to enums

Suppose:

```java
public enum AccountStatus {
    NEW,
    ACTIVE,
    SUSPENDED
}
```

If receiving JSON:

```json
{"status": 1}
```

Some Jackson configurations can map 1 to the enum at the corresponding ordinal. Ordinals depend on enum declaration order; adding or reordering enum constants can change meanings.

Enable FAIL_ON_NUMBERS_FOR_ENUMS to require clients to send the enum name or explicitly defined representation:

```json
{"status": "ACTIVE"}
```

If the API uses custom codes like "A" or "S", define an explicit mapping rather than relying on ordinals.

## 7. Granular Coercion Control with CoercionConfig

Starting in Jackson 2.12, Databind provides finer coercion configuration via CoercionConfig. You can specify behavior for a Java type group and a particular input shape.

Commonly used actions:

| CoercionAction | Meaning |
| --- | --- |
| Fail | Reject conversion |
| TryConvert | Attempt conversion per Jackson's rules |
| AsNull | Map input to null |
| AsEmpty | Map to an empty/default value appropriate for the type |

Configurable input shapes include string, integer, float, boolean, array, object, and corresponding empty shapes.

### 7.1. Rejecting strings for integer types

Example requiring integer properties to be JSON numbers, rejecting the string "21":

```java
ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
```

With this configuration:

```json
{"age": 21}
```

is accepted, whereas:

```json
{"age": "21"}
```

is rejected when binding to an integer type.

Import the configuration types:

```java
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.type.LogicalType;
```

### 7.2. Rejecting decimals for integers

If fractional truncation is unwanted:

```java
mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.Float,
        CoercionAction.Fail
    );
```

JSON number 21.5 will then not silently convert to an integer. If the contract needs an integer, the client must send 21.

### 7.3. Rejecting strings for booleans

```java
mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(
        CoercionInputShape.String,
        CoercionAction.Fail
    );
```

This configuration requires booleans to be sent using JSON literals true or false, not strings "true" or "false".

### 7.4. Configuring by specific type or logical type

coercionConfigFor(LogicalType) applies to logical type groups such as integer, float, boolean, enum, or textual. When a policy is needed for a specific class, Jackson also has APIs targeting specific Java types in supported versions.

Do not set overly broad coercion rules if only a single field needs special handling. Consider separate DTOs, wrapper types, or narrow-scoped configuration to avoid affecting unrelated properties.

## 8. Scalar/Array Acceptance Features

Two easily confused features:

- ACCEPT_SINGLE_VALUE_AS_ARRAY: allows a scalar to become a single-element collection.
- UNWRAP_SINGLE_VALUE_ARRAYS: allows an array with strictly one element to become a scalar.

Example DTO:

```java
public record SearchRequest(List<String> tags) {}
```

Standard JSON array:

```json
{"tags": ["java", "jackson"]}
```

Scalar input:

```json
{"tags": "java"}
```

If ACCEPT_SINGLE_VALUE_AS_ARRAY is enabled, Jackson can map "java" to List.of("java"). If disabled, the input type mismatch with the collection is rejected.

In the opposite direction, with a String Java property:

```java
public record LabelRequest(String label) {}
```

Payload:

```json
{"label": ["primary"]}
```

UNWRAP_SINGLE_VALUE_ARRAYS allows extracting "primary" from the single-element array. If the array has multiple elements, mapping still fails for the scalar target.

These are compatibility utilities for inconsistent data sources. For new APIs, require clients to send a single consistent shape to reduce ambiguity.

## 9. Relaxed Syntax and Coercion Should Not Be Conflated

You can create a mapper that accepts legacy syntax while keeping coercion strict:

```java
JsonFactory legacyFactory = JsonFactory.builder()
    .enable(JsonReadFeature.ALLOW_JAVA_COMMENTS)
    .enable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
    .enable(JsonReadFeature.ALLOW_TRAILING_COMMA)
    .build();

ObjectMapper legacySyntaxStrictBinding = new ObjectMapper(legacyFactory)
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .enable(DeserializationFeature.FAIL_ON_NUMBERS_FOR_ENUMS)
    .disable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
    .disable(DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS);

legacySyntaxStrictBinding.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

This mapper accepts several syntax extensions while still rejecting unknown properties, nulls for primitives, enum ordinals, and string-to-integer conversions per the configured rules.

Conversely, a mapper can read standard JSON while permitting coercion. These are two independent axes, so describe your application's policy along each axis rather than labeling it generically as strict or lenient.

## 10. Choosing Policies by Data Source

| Data source | Parser | Databind | Reason |
| --- | --- | --- | --- |
| New public REST API | Standard JSON | Strict on unknown fields and critical coercions | Contract must be clear, errors caught early |
| Legacy config file | Enable only extensions actually present | Bind to schema and validate types | Supports legacy format within that file's scope |
| Partner webhook | Prefer standard JSON | May ignore unknown fields if contract allows evolution | Producer may add new fields |
| Internal versioned-schema message | Standard JSON | Enforce by version/schema | Schema errors must be surfaced, not hidden |
| Free-form user input | Standard parser | Selective coercion, explicit validation | Avoid interpreting input in multiple ways |
| Legacy data import | Dedicated compatibility mapper | Documented conversion rules | May need conversion then normalization to new schema |

A helpful principle is **scoping mappers by data boundary**. Legacy config files can use a dedicated factory; public APIs use a strict mapper; versioned-schema messages use matching configurations. Do not enable extensions on a global mapper just to read one legacy file.

## 11. Testing Strict and Relaxed Configurations

Test both directions: valid inputs must be readable, and out-of-policy inputs must be rejected.

### 11.1. Testing standard syntax and relaxed syntax

```java
@Test
void strictParserRejectsSingleQuotedString() {
    ObjectMapper mapper = new ObjectMapper();

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readTree("{'name': 'An'}")
    );
}

@Test
void relaxedParserAcceptsSingleQuotedString() throws Exception {
    JsonFactory factory = JsonFactory.builder()
        .enable(JsonReadFeature.ALLOW_SINGLE_QUOTES)
        .build();

    ObjectMapper mapper = new ObjectMapper(factory);

    JsonNode node = mapper.readTree("{'name': 'An'}");

    assertEquals("An", node.path("name").asText());
}
```

### 11.2. Testing unknown properties

```java
@Test
void strictBindingRejectsUnknownProperty() {
    ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .build();

    String json = """
        {"username": "an", "unexpected": true}
        """;

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(json, UserInput.class)
    );
}
```

### 11.3. Testing string-to-integer coercion

```java
@Test
void rejectsStringForIntegerProperty() {
    ObjectMapper mapper = new ObjectMapper();

    mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(
            CoercionInputShape.String,
            CoercionAction.Fail
        );

    String json = """
        {"age": "21"}
        """;

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(json, UserInput.class)
    );
}
```

### 11.4. Testing duplicate keys

```java
@Test
void rejectsDuplicateObjectKeys() {
    JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

    ObjectMapper mapper = new ObjectMapper(factory);

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readTree("""
            {"role": "USER", "role": "ADMIN"}
            """)
    );
}
```

### 11.5. Input matrix testing

For each important DTO, write tests for:

- Properly typed properties.
- Mistyped properties.
- Omitted properties.
- Properties with explicit null.
- Unrecognized properties.
- Numeric strings and decimal numbers when target is integer.
- Scalars when target is List.
- Single-element arrays when target is scalar.
- JSON with comments, single quotes, or trailing commas.
- Objects with duplicate keys.

These tests document policies through actual behavior rather than relying on defaults of a specific library version.

## 12. Notes on Spring Boot Integration

Spring Boot may configure ObjectMapper through auto-configuration, builder customizers, classpath modules, and its own properties. Consequently, a mapper created via new ObjectMapper() in a unit test may not match the mapper handling actual HTTP requests.

When configuring strictness in Spring Boot:

1. Check the Jackson version selected by Spring Boot dependency management.
2. Identify which ObjectMapper bean is used by the HTTP message converter.
3. Set parser features on the corresponding mapper/builder's JsonFactory.
4. Set Databind features and coercion policies on the right mapper.
5. Check whether the configuration affects other endpoints.
6. Write integration tests sending real HTTP bodies to verify status codes, error responses, and Content-Type.

Do not alter the global mapper bean if only one endpoint or file source needs relaxed syntax. Use a dedicated reader/mapper at the service boundary to limit compatibility scope.

If a project has multiple ObjectMappers, give them clear names and purposes—for example, a mapper for public APIs, a mapper for legacy files, or a mapper for specific event versions.

## 13. Common Errors and Pinpointing Causes

| Symptom | Processing layer | Possible cause | What to check |
| --- | --- | --- | --- |
| Parser fails on single quotes | Jackson Core | ALLOW_SINGLE_QUOTES is disabled | Check JsonFactory and read features |
| Parser rejects comments | Jackson Core | Comments are not standard JSON | Verify whether source truly requires comments |
| Error on comma before closing brace/bracket | Jackson Core | Trailing comma is not enabled | Check ALLOW_TRAILING_COMMA |
| String "21" fails to bind to int | Databind | String-to-integer coercion is rejected | Check CoercionConfig and target type |
| 21.5 fails to bind to int | Databind | Float-to-integer coercion or related feature disabled | Check CoercionConfig |
| Unknown property causes error | Databind | FAIL_ON_UNKNOWN_PROPERTIES enabled | Check schema and unknown-field policy |
| Null fails to bind to primitive | Databind | FAIL_ON_NULL_FOR_PRIMITIVES enabled | Use wrapper if null is meaningful |
| Number fails to bind to enum | Databind | FAIL_ON_NUMBERS_FOR_ENUMS enabled | Send enum name/code per contract |
| Scalar fails to bind to List | Databind | ACCEPT_SINGLE_VALUE_AS_ARRAY disabled | Send standard array or enable specifically for compatibility |
| Duplicate key causes error | Parser | STRICT_DUPLICATE_DETECTION enabled | Identify producer generating duplicate keys |

When debugging, read the exception type and error location. If the error occurs before a DTO/property path exists, it is typically the parser. If target type and offending property details are present, it is typically Databind. If Jackson mapping succeeds yet data is rejected, check business validation.

## 14. Process for Building the Right Configuration

When integrating a new data source:

### Step 1 — Identify the source format

Inspect actual payloads. Is it standard JSON? Are there comments, single quotes, unquoted fields, trailing commas, or non-standard numbers?

### Step 2 — Start with the standard parser

Use the default JsonFactory. Enable individual JsonReadFeature options only if real input examples require them.

### Step 3 — Define the target Java schema

Choose DTOs/records, Map/List, or JsonNode. Declare full generic types so Jackson knows nested collection structures.

### Step 4 — Decide coercion policies

For each property, decide whether to accept numeric strings, floats to integers, null for primitives, enum ordinals, or scalars to arrays.

### Step 5 — Decide unknown fields and duplicate keys

Determine whether the producer can evolve the schema. For payloads requiring strictness, enable unknown-property failure and duplicate detection. For extensible webhooks, unknown fields may be ignored on specific DTOs.

### Step 6 — Write boundary tests

Test valid payloads, malformed syntax, mistyped values, nulls, missing fields, unknown fields, and duplicate keys. Test against the exact mapper used by the application.

### Step 7 — Isolate compatibility configurations

If a legacy source requires relaxed syntax, use a dedicated mapper/factory for that source. After reading, normalize into DTOs or standard JSON so the remaining layers process uniformly.

## 15. Comprehensive Hands-On Exercise

Create the DTO:

```java
public record UserInput(
    String username,
    int age,
    boolean active,
    AccountStatus status
) {}

public enum AccountStatus {
    NEW,
    ACTIVE,
    SUSPENDED
}
```

Perform the following cases:

1. Read standard JSON with quoted properties and double-quoted strings.
2. Try JSON with comments and confirm the standard mapper rejects it.
3. Enable ALLOW_JAVA_COMMENTS and confirm the parser reads it.
4. Test single quotes, unquoted field names, and trailing commas individually.
5. Test age as string "21" and number 21.5.
6. Configure CoercionConfig to reject string/float for integers.
7. Test active as string "true", then switch to a boolean literal.
8. Test status as an ordinal number and enable FAIL_ON_NUMBERS_FOR_ENUMS.
9. Add an admin field absent from the DTO and check the unknown-property policy.
10. Add a duplicate status key and enable strict duplicate detection.
11. Compare results with the mapper used for HTTP in Spring Boot.
12. Write a policy table documenting which sources may use relaxed syntax and which coercions are permitted.

The exercise is complete when you can pinpoint whether an error originates in the parser, Databind, or validation, and explain what behavior each feature changes.

## 16. Key Principles to Remember

- Standard JSON has no comments, single quotes, unquoted field names, trailing commas, or arbitrary leading plus signs/zeros.
- JsonReadFeature belongs to Jackson Core and controls input syntax.
- DeserializationFeature and CoercionConfig belong to Databind, controlling mapping and type conversion.
- A JSON document can parse successfully yet still fail to bind to the target Java type.
- FAIL_ON_UNKNOWN_PROPERTIES, FAIL_ON_NULL_FOR_PRIMITIVES, and FAIL_ON_NUMBERS_FOR_ENUMS help constrain inputs to the schema.
- ACCEPT_SINGLE_VALUE_AS_ARRAY and UNWRAP_SINGLE_VALUE_ARRAYS are coercion utilities, not relaxed JSON syntax.
- STRICT_DUPLICATE_DETECTION helps reject objects with duplicate keys.
- Enable only extensions the data source genuinely needs; avoid enabling everything on a global mapper.
- Test on the application's actual ObjectMapper/JsonFactory, especially when Spring Boot auto-configuration is present.
- Parser, Databind, and validation are three distinct steps; handle errors at the right layer.

When distinguishing strict configuration from relaxed syntax, start with standard JSON, decide parser features and coercion policies separately, and verify the policy with tests right at the data boundary.

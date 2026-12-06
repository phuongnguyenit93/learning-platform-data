# Handling Missing Fields, Extra Fields, and Changing Field Order

When reading JSON as a stream, data arrives as a sequence of tokens in the exact byte order of the document. A JSON object can contain properties in various orders; a producer might send new fields that an older consumer does not yet recognize; and a field expected by the application might not appear at all. If stream-reading code assumes a fixed order or aborts immediately upon seeing an unfamiliar field name, the system easily breaks as schemas evolve.

Jackson provides two levels of handling. Databinding uses ObjectMapper to map JSON into POJOs/records and offers features to control unknown fields or missing creator properties. The Streaming API uses JsonParser to read token by token; application code decides which fields are accepted, which are skipped, which are required, and in what order they are processed.

The core principle is that a JSON object assigns no business meaning to property order. Therefore, streaming code must identify properties by name, handle the corresponding value token, and continue to the end of the object. For missing or extra fields, choose an explicit policy aligned with your data contract: accept, skip, preserve, default, or fail.

## 1. Three Scenarios to Distinguish

Suppose a client sends an object:

```json
{
  "id": "u-17",
  "name": "An",
  "active": true
}
```

The server expects id, name, and active. There are three independent scenarios:

| Scenario | Example | Question to Address |
|---|---|---|
| Missing field | active is absent | Use a default value, treat as null, or reject? |
| Extra/unknown field | nickname is added | Skip, retain in an extension map, or reject? |
| Changed order | active appears before id | Does the parser match fields by name or assume order? |

A single payload can exhibit all three scenarios at once. A new producer might add nickname, omit active because it became optional, and sort properties alphabetically. An older consumer needs a well-defined compatibility policy instead of relying on field order.

### 1.1. Missing Is Not the Same as Null

The following JSON snippets represent different states:

```json
{}
```

```json
{ "name": null }
```

```json
{ "name": "" }
```

- Missing: the property does not appear in the object.
- Explicit null: the property is present and its value token is JSON null.
- Empty string: the property is present and its value is an empty string.

With a standard mutable POJO, if a property is missing, Jackson normally does not call the setter for that property; the field keeps its initialized value or Java default. If the property appears with null, Jackson handles null based on the target type and the property's null configuration. For String, the default usually assigns null; for primitives, behavior also depends on features and types.

If business logic must distinguish all three states, looking only at the field's final value is insufficient. Use a seen flag, a wrapper/presence type, JsonNode.has(...), or a DTO specifically designed to represent update presence.

## 2. Property Order in a JSON Object

A JSON object is a collection of name/value pairs. According to the JSON data model, member order carries no semantic meaning. The two payloads below are equivalent in content:

```json
{
  "id": "u-17",
  "name": "An",
  "active": true
}
```

```json
{
  "active": true,
  "id": "u-17",
  "name": "An"
}
```

Jackson's streaming parser still emits tokens in the exact physical order they appear in the input. That means manual code sees different sequences even though the object's meaning has not changed.

### 2.1. Standard Databinding Does Not Depend on Property Order

For a POJO with setters or fields assignable by Jackson, databinding maps by property name:

```java
public class UserRequest {
    private String id;
    private String name;
    private boolean active;

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public boolean isActive() { return active; }
    public void setActive(boolean active) { this.active = active; }
}

UserRequest first = mapper.readValue(jsonInOneOrder, UserRequest.class);
UserRequest second = mapper.readValue(jsonInAnotherOrder, UserRequest.class);
```

Both objects have identical data after deserialization if both JSON inputs contain the same property/value pairs and setters have no order-dependent logic.

### 2.2. When Can Order Still Matter?

Certain designs can introduce unintended order dependencies:

- One property's setter reads another property that was set earlier.
- A custom deserializer processes fields sequentially and uses a value that has not been read yet.
- A constructor/factory needs multiple creator properties and custom code assumes a specific token order.
- Streaming code stops after reading one field instead of reading the entire object.
- The parser is reading an ordered structure like an array, where position actually carries meaning.

If logic depends on multiple properties, collect all values first before constructing or validating the object. Avoid setters with side effects that depend on which property appears first.

### 2.3. JsonPropertyOrder Only Controls Serialization

The JsonPropertyOrder annotation can specify property ordering during serialization:

```java
@JsonPropertyOrder({ "id", "name", "active" })
public class UserResponse {
    public String id;
    public String name;
    public boolean active;
}
```

This annotation is useful for deterministic output, snapshot tests, or readable output. It does not require input parsers to receive properties in that order. Do not use JsonPropertyOrder as a fix for stream-reading code that breaks when field order changes.

## 3. Missing Fields When Using ObjectMapper

When deserializing into a POJO, missing-field handling depends on the target type and how the object is constructed.

### 3.1. Mutable Fields Retain Initialized Values

```java
public class SearchRequest {
    private String query = "all";
    private List<String> tags = new ArrayList<>();
    private int page = 1;

    // getter/setter
}
```

With JSON {}, if Jackson instantiates the object via constructor and receives no matching properties, the initialized values can remain: query is "all", tags is an empty collection, and page is 1.

If the JSON has {"query": null}, query may be assigned null according to the null policy. Missing and null can therefore lead to two different states.

### 3.2. Primitives and Wrappers

```java
public class CounterRequest {
    private int count;
    private Integer optionalCount;
}
```

If both properties are absent, their Java defaults are 0 and null, respectively. If JSON contains an explicit null for count, Jackson by default may convert it to the primitive default value; enable DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES if you want to reject it.

If business logic must distinguish "client did not send count" from "client sent count = 0", a primitive cannot represent presence state. Use Integer, a wrapper type with a presence flag, or a dedicated patch DTO.

### 3.3. Missing Creator Properties

For constructors or records, Jackson must instantiate the object from creator parameters. A missing parameter may receive a default/null depending on type and configuration. You can enable these features:

```java
ObjectMapper strictMapper = new ObjectMapper()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES);
```

- FAIL_ON_MISSING_CREATOR_PROPERTIES: fails when a required creator property is missing.
- FAIL_ON_NULL_CREATOR_PROPERTIES: fails when a creator property receives null.

These two features are distinct. A property may be present with a value of null; that is not missing. If you enable both, ensure every creator property on the DTO is genuinely required.

JsonProperty(required = true) primarily provides required metadata for creator properties; do not assume that annotation automatically makes every mutable setter-backed field required across all databinding paths. For mutable POJOs, use validation or post-deserialization checks.

### 3.4. Using JsonNode to Distinguish Missing and Null

When explicit presence checks are needed, read JSON into a tree:

```java
JsonNode root = mapper.readTree(json);

boolean hasName = root.has("name");
boolean nameIsNonNull = root.hasNonNull("name");

if (!hasName) {
    // Property did not appear.
} else if (!nameIsNonNull) {
    // Property appeared with JSON null.
} else {
    // Property has a non-null value.
}
```

has("name") returns true even when the property has an explicit null. hasNonNull("name") returns true only when the property exists and is non-null. For patch payloads, these two checks determine whether to keep, clear, or update a value.

## 4. Extra/Unknown Fields When Using ObjectMapper

A property is considered unknown when Jackson finds no matching property on the target type and no other handler such as an any-setter or ignore rule applies.

For example, a new client sends:

```json
{
  "id": "u-17",
  "name": "An",
  "nickname": "annie"
}
```

The older server model does not have nickname.

### 4.1. FAIL_ON_UNKNOWN_PROPERTIES

DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES controls whether Jackson fails when encountering an unrecognized property after trying other handling mechanisms. This feature is enabled by default in standard Jackson databind, though frameworks or application configs may disable it.

Enable strict mode:

```java
ObjectMapper strictMapper = new ObjectMapper()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Upon encountering nickname, deserialization fails if there is no matching property, any-setter, or ignore rule.

Disable to skip new fields:

```java
ObjectMapper tolerantMapper = new ObjectMapper()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Unknown fields are then skipped. This supports forward compatibility for consumers that only need the fields they understand.

Avoid disabling strict mode globally everywhere by default. For sensitive commands or requests, an unknown field might indicate a client sent a misspelled property name, wrong version, or wrong schema. Ignoring it could cause the request to be processed with missing data unnoticed.

### 4.2. JsonIgnoreProperties(ignoreUnknown = true)

You can set an ignore-unknown policy for a specific DTO:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class UserRequest {
    private String id;
    private String name;
    // getter/setter
}
```

This scopes tolerance to that type without altering the whole mapper. It fits response DTOs read from a producer that may add fields the consumer does not need.

The ignoreUnknown annotation does not suppress other parse errors. Malformed JSON, unconvertible value types, or violated creator constraints can still cause errors.

### 4.3. JsonAnySetter to Retain Extension Fields

If a consumer needs to retain unknown fields for forwarding or metadata storage, use an any-setter:

```java
public class ExtensibleUser {
    private String id;
    private final Map<String, JsonNode> extra = new LinkedHashMap<>();

    @JsonAnySetter
    public void addExtra(String name, JsonNode value) {
        extra.put(name, value);
    }

    public Map<String, JsonNode> getExtra() {
        return extra;
    }
}
```

JSON example:

```json
{
  "id": "u-17",
  "nickname": "annie",
  "preferences": {
    "theme": "dark"
  }
}
```

id is mapped to the known property; nickname and preferences are placed into the extra map. Using JsonNode preserves arbitrary JSON shapes, including objects, arrays, numbers, booleans, and null.

JsonAnySetter suits intentional extension points. Using it on every DTO can cause typos like userNmae to be stored as metadata instead of caught. Define a namespace or prefix for extension fields if the contract needs to separate core fields from extensions.

### 4.4. JsonAlias Handles Legacy Names, Not Arbitrary Fields

When property names change across versions, JsonAlias can allow reading multiple input names:

```java
public class AccountRequest {
    @JsonAlias({ "user_id", "legacyId" })
    private String id;

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
}
```

The names user_id, legacyId, and the primary name id can all map to the same property during deserialization. During serialization, the primary property name is still used; aliases do not produce multiple output fields.

If a client sends multiple aliases of the same property simultaneously, the result can depend on token order and how the property is assigned. Do not use aliases as a multi-value merge mechanism. Reject or define explicit rules when two names appear together with conflicting values.

## 5. Handling Unknown Fields at the Streaming Layer

With JsonParser, there is no automatic databinding deciding which fields are known. Code must read each field name and handle the corresponding token.

An object typically has tokens in the form:

```text
START_OBJECT
  FIELD_NAME("id")
  VALUE_STRING("u-17")
  FIELD_NAME("newField")
  START_OBJECT
    FIELD_NAME("enabled")
    VALUE_TRUE
  END_OBJECT
  FIELD_NAME("name")
  VALUE_STRING("An")
END_OBJECT
```

When encountering an unknown field, you must consume that field's entire value before reading the next field. The value can be a scalar, nested object, or array; calling nextToken() only once is not enough if the value is a nested structure.

### 5.1. Using skipChildren() to Skip Nested Values

JsonParser.skipChildren() skips the entire current object or array, moving the parser to the matching structure-closing token. For scalars, no extra tokens need to be skipped.

Example where an unknown field is an object:

```json
{
  "id": "u-17",
  "futureMetadata": {
    "flags": ["a", "b"],
    "details": { "level": 3 }
  },
  "name": "An"
}
```

If the parser only called nextToken() to skip futureMetadata, it would land on START_OBJECT; the outer loop could mistake flags or details for direct fields of user. skipChildren() ensures the parser bypasses the entire nested value and returns to the parent object's boundary.

### 5.2. Pattern for Reading an Object by Field Name

The following example shows manual reading of UserRequest with arbitrary property order. Unknown fields are skipped via skipChildren():

```java
public UserRequest readUser(JsonParser parser) throws IOException {
    if (parser.currentToken() != JsonToken.START_OBJECT) {
        throw new JsonParseException(parser, "Expected a JSON object");
    }

    String id = null;
    String name = null;
    Boolean active = null;
    boolean idSeen = false;

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
        if (token == null) {
            throw new JsonParseException(parser, "Unexpected end of input");
        }
        if (token != JsonToken.FIELD_NAME) {
            throw new JsonParseException(parser, "Expected a field name");
        }

        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();
        if (valueToken == null) {
            throw new JsonParseException(parser, "Missing field value");
        }

        switch (fieldName) {
            case "id" -> {
                idSeen = true;
                if (valueToken == JsonToken.VALUE_NULL) {
                    id = null;
                } else if (valueToken == JsonToken.VALUE_STRING) {
                    id = parser.getText();
                } else {
                    throw new JsonParseException(parser, "id must be a string");
                }
            }
            case "name" -> {
                if (valueToken == JsonToken.VALUE_NULL) {
                    name = null;
                } else if (valueToken == JsonToken.VALUE_STRING) {
                    name = parser.getText();
                } else {
                    throw new JsonParseException(parser, "name must be a string");
                }
            }
            case "active" -> {
                if (valueToken == JsonToken.VALUE_NULL) {
                    active = null;
                } else if (valueToken == JsonToken.VALUE_TRUE) {
                    active = true;
                } else if (valueToken == JsonToken.VALUE_FALSE) {
                    active = false;
                } else {
                    throw new JsonParseException(parser, "active must be boolean");
                }
            }
            default -> parser.skipChildren();
        }
    }

    if (!idSeen || id == null) {
        throw new JsonParseException(parser, "Required field 'id' is missing or null");
    }

    UserRequest result = new UserRequest();
    result.setId(id);
    result.setName(name);
    if (active != null) {
        result.setActive(active);
    }
    return result;
}
```

This example targets Java 17 or higher because it uses switch arrows. For older Java versions, replace with a traditional switch statement. The example assumes the parser is already positioned at START_OBJECT; if called from a custom deserializer, verify the current token according to the deserializer's contract.

Key steps in the loop:

1. Read FIELD_NAME.
2. Get the field name via currentName().
3. Call nextToken() to reach the value.
4. Process based on name and token type.
5. For unknown fields, call skipChildren() to skip the whole value if it is an object/array.
6. Continue until END_OBJECT.

No branch assumes id must appear before name or active.

### 5.3. Keeping Unknown Fields Instead of Skipping

If you want to store unknown fields, you can read them as JsonNode via the codec:

```java
JsonNode extraValue = parser.getCodec().readTree(parser);
extraFields.put(fieldName, extraValue);
```

When calling readTree(parser), the parser consumes the entire current value, including nested objects/arrays. This is convenient when preserving arbitrary JSON structures. However, it allocates a tree for that value; for very large payloads, skipping with skipChildren() or custom streaming saves more memory.

## 6. Missing Fields in Streaming Code

In manual streaming code, the application decides which fields are required. A simple technique is maintaining a seen flag per field:

```java
boolean idSeen = false;
boolean nameSeen = false;

// Inside switch:
case "id" -> {
    idSeen = true;
    // Read id value.
}
case "name" -> {
    nameSeen = true;
    // Read name value.
}

// After END_OBJECT:
if (!idSeen) {
    throw new IllegalArgumentException("Missing id");
}
```

The seen flag distinguishes:

- Field absent: seen == false.
- Field present with null: seen == true, Java value may be null.
- Field present with a value: seen == true, non-null value.

Checking only id == null conflates the first two cases. For PATCH operations, that distinction often determines whether to leave data untouched or clear it.

### 6.1. Default Values and Required Fields

Every field needs a clearly documented policy:

| Field | Missing | Explicit Null | Valid Value |
|---|---|---|---|
| Required id | Fail | Fail | Assign value |
| Optional description | Keep default | Assign null or ignore per contract | Assign value |
| active defaulting to true | Keep true | Fail or handle specially | Assign true/false |
| tags collection | Keep empty list | Null, empty, or skip per contract | Assign collection |

Do not use a single shared default across all types. 0, false, null, and an empty collection can all represent distinct valid data.

### 6.2. Creators and Field Order

A custom parser can accept fields in any order by collecting values into temporary variables and instantiating the object after finishing the read:

```java
String id = null;
String name = null;
Integer priority = null;

// Read fields in any order, storing into temporary variables.
// After END_OBJECT, validate required/null/range.

return new Task(id, name, priority);
```

This is a safe pattern for immutable constructors requiring multiple properties. Do not instantiate the object on the first field if the constructor needs fields that may appear later.

## 7. Nested Objects and Arrays in Streaming

When a known field holds a nested object, you can delegate the parser to databinding:

```java
case "address" -> {
    if (valueToken == JsonToken.VALUE_NULL) {
        address = null;
    } else if (valueToken == JsonToken.START_OBJECT) {
        address = parser.readValueAs(Address.class);
    } else {
        throw new JsonParseException(parser, "address must be an object");
    }
}
```

For an array:

```java
case "roles" -> {
    if (valueToken == JsonToken.START_ARRAY) {
        roles = parser.readValueAs(
            mapper.getTypeFactory()
                .constructCollectionType(List.class, String.class)
        );
    } else if (valueToken == JsonToken.VALUE_NULL) {
        roles = null;
    } else {
        throw new JsonParseException(parser, "roles must be an array");
    }
}
```

readValueAs uses the codec attached to the parser to read the current value into the target type. Once finished, the parser is positioned after the structure just read, allowing the parent object's loop to continue on the exact boundary.

If no codec is attached to the parser, use ObjectMapper.readValue(parser, type) or traverse tokens manually. Inside a custom deserializer, parser.getCodec() is typically the mapper/codec of the active read.

## 8. Duplicate Fields Are a Separate Scenario

A JSON object can contain the same property name multiple times in the input:

```json
{
  "role": "user",
  "role": "admin"
}
```

Duplicate fields are different from unknown fields or field ordering. If the consumer defines no policy, repeated assignments can cause later values to overwrite earlier ones in some mapping paths. This can create discrepancies across parsers, proxies, validators, and downstream applications.

You can enable strict duplicate detection on JsonFactory:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

In Jackson 2.x, builder/feature APIs vary slightly across versions; JsonParser.Feature.STRICT_DUPLICATE_DETECTION is the corresponding setting in older APIs. Use the API supported by your dependency and test against the actual version.

If duplicate fields are not rejected, specify last-value-wins, first-value-wins, or merge semantics explicitly. For security, authorization, or signature data, rejecting duplicates is generally the safer choice.

## 9. Schema Compatibility Policies

No single policy suits every system. Consumers should choose strictness based on data type and role.

| Policy | On Extra Field | On Missing Optional Field | Pros | Risks |
|---|---|---|---|---|
| Strict | Fail | Accept with default | Detects schema drift early | Producer adding a field can break older consumers. |
| Ignore unknown | Skip | Accept with default | Supports producers adding fields | Can mask typos or renamed required fields. |
| Capture unknown | Store in extension map | Accept with default | Preserves new info to forward/store | Increases memory and needs clear namespacing. |
| Version-specific DTO | Follow version schema | Follow version contract | Clear contract, easy deprecation | Must maintain multiple DTOs/mappings. |

### 9.1. Producer Adds a Field

If a producer adds an optional field and an older consumer does not need it, ignoring unknown or capturing unknown keeps the consumer running. If the new field alters the semantics of an existing field, simply ignoring the new field may not be enough to maintain compatibility.

### 9.2. Producer Removes a Field

If a consumer still relies on a removed field, the missing field must be caught by required checks or validation. Do not silently assign a default that causes incorrect behavior, such as isAdmin = false when a permission field is missing due to a producer bug.

### 9.3. Renaming a Field

You can use JsonAlias during a transition window to read both old and new names. Output should use the canonical name of the current version. After old clients migrate, remove the alias in a controlled change.

### 9.4. Changing a Field's Type

Changing count from number to string, or object to scalar, is usually a breaking change. Do not rely on implicit coercion to support all payloads. Use a new field/version or a custom deserializer with explicit rules and a deprecation deadline.

## 10. DeserializationProblemHandler for Shared Policies

When multiple DTOs need to handle unknown properties with a shared rule, Jackson provides DeserializationProblemHandler. A handler can be registered on the mapper to intercept unknown properties.

Example:

```java
public class UnknownFieldHandler extends DeserializationProblemHandler {
    @Override
    public boolean handleUnknownProperty(
            DeserializationContext context,
            JsonParser parser,
            JsonDeserializer<?> deserializer,
            Object beanOrClass,
            String propertyName) throws IOException {

        parser.skipChildren();
        // Metrics for field name and DTO type can be recorded here.
        return true;
    }
}
```

Registration:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.addHandler(new UnknownFieldHandler());
```

The handler returns true when it has handled the property. If it returns false, subsequent handling may fail on the unknown property as configured. Shared handlers should avoid logging full values because they can contain sensitive data or large payloads. Log only necessary metadata such as field name, DTO type, and version.

If only a single DTO needs to ignore or capture fields, JsonIgnoreProperties/JsonAnySetter annotations are usually easier to read than a mapper-wide handler.

## 11. Reading Multiple Consecutive Objects in a Stream

Some sources stream multiple JSON documents or consecutive records instead of an enclosing array. When streaming, each record must be handled independently and the parser must consume the entire current object.

Example reading a large JSON array:

```java
try (JsonParser parser = factory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new JsonParseException(parser, "Expected an array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        UserRequest user = parser.readValueAs(UserRequest.class);
        process(user);
    }
}
```

Per-element databinding still matches properties by name and respects the configured unknown/missing policies. If replaced by a manual parser, every object—including nested values—must be completely read before advancing to the next record.

For JSON Lines sources (one JSON document per line), reading typically splits by line and creates a parser per record, or uses an appropriate sequence-reading API. Do not assume newlines inside arbitrary JSON strings represent record boundaries if the source format is not JSON Lines.

## 12. Testing Missing, Extra, and Ordering Cases

Split tests by individual behavior so you know which policy is in effect.

### 12.1. Testing That Property Order Does Not Affect Results

```java
@Test
void acceptsPropertiesInDifferentOrders() throws Exception {
    String first = """
        {"id":"u-17","name":"An","active":true}
        """;
    String second = """
        {"active":true,"name":"An","id":"u-17"}
        """;

    UserRequest a = mapper.readValue(first, UserRequest.class);
    UserRequest b = mapper.readValue(second, UserRequest.class);

    assertEquals(a.getId(), b.getId());
    assertEquals(a.getName(), b.getName());
    assertEquals(a.isActive(), b.isActive());
}
```

### 12.2. Testing Strict and Lenient Unknown Properties

```java
@Test
void strictMapperRejectsUnknownProperty() {
    ObjectMapper strict = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    assertThrows(UnrecognizedPropertyException.class, () ->
        strict.readValue(
            "{\"id\":\"u-17\",\"nickname\":\"annie\"}",
            UserRequest.class
        )
    );
}

@Test
void lenientMapperIgnoresUnknownProperty() throws Exception {
    ObjectMapper lenient = new ObjectMapper()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    UserRequest user = lenient.readValue(
        "{\"id\":\"u-17\",\"nickname\":\"annie\"}",
        UserRequest.class
    );

    assertEquals("u-17", user.getId());
}
```

If a DTO uses JsonAnySetter or JsonIgnoreProperties, test them explicitly because they can process unknown fields before the mapper-wide feature takes effect.

### 12.3. Testing Missing vs. Explicit Null

```java
@Test
void distinguishesMissingAndExplicitNullWithTreeModel() throws Exception {
    JsonNode missing = mapper.readTree("{}");
    JsonNode explicitNull = mapper.readTree("{\"name\":null}");

    assertFalse(missing.has("name"));
    assertFalse(missing.hasNonNull("name"));

    assertTrue(explicitNull.has("name"));
    assertFalse(explicitNull.hasNonNull("name"));
}
```

### 12.4. Testing That Unknown Nested Values Are Completely Skipped

For manual streaming parsers, construct an unknown field containing deeply nested objects and arrays, and place a known field after it. The test must verify the trailing field is still read properly. This catches forgotten skipChildren() calls.

### 12.5. Testing Duplicate Properties

If strict duplicate detection is enabled, verify that an object with two same-named properties is rejected. Also test duplicates inside nested objects if the contract requires whole-document detection.

## 13. Common Mistakes

| Mistake | Cause | How to Fix |
|---|---|---|
| Fields misassigned when producer changes order | Streaming code reads by token position | Dispatch by currentName() and read the whole object. |
| Unknown nested object throws parser out of sync | Calling nextToken() only once to skip field | Call skipChildren() or read the whole value via codec. |
| Old consumer breaks when producer adds a field | FAIL_ON_UNKNOWN_PROPERTIES is enabled | Choose ignore/capture/versioning per contract. |
| Wrong data when a field is missing | Using primitives/defaults without presence validation | Use wrappers/seen flags or required creator features. |
| Failing to distinguish null and missing | Checking only the final Java value | Use seen flags, JsonNode.has/hasNonNull, or presence wrappers. |
| Renamed field leaves property null | Consumer lacks alias or version mapping | Use time-bounded JsonAlias or new versioned DTO. |
| Typo in unknown field silently ignored | Disabling strict unknown-property mode globally | Scope ignore to suitable DTOs or keep strict for commands. |
| Duplicate properties produce ambiguous results | No duplicate detection | Enable strict duplicate detection or define explicit semantics. |
| Setter produces order-dependent results | Setter depends on another field's state | Collect values first, then validate/map after reading the object. |

## 14. Choosing a Policy by Consumer Type

| Consumer | Missing Field | Extra Field | Field Order |
|---|---|---|---|
| Public API command | Validate required; intentional defaults | Usually strict, or ignore only at extension points | Always by property name |
| Public API response client | Per schema/version | Client should skip unknown fields if contract supports forward compatibility | Order-independent |
| Event consumer needing to forward metadata | Presence-aware | Capture unknown fields if forwarding is required | Order-independent |
| User-supplied import file | Validate required and data types | Can reject to catch schema-invalid files | Independent of object property order |
| High-throughput streaming | Minimal presence flags, appropriate validation | skipChildren() for unneeded fields | Dispatch by field name, avoid unnecessary trees |

Do not apply ignore-unknown across every consumer just to suppress errors. For user-supplied input or state-mutating commands, failing fast may be far better than accepting malformed payloads. For responses/events produced independently, skipping new fields can be sensible when existing fields retain their semantics.

## 15. Implementation Principles

1. Distinguish missing, explicit null, empty values, and defaults.
2. Never assume properties inside a JSON object appear in a fixed order.
3. In streaming code, read FIELD_NAME, extract the name, and dispatch the value by that name.
4. When skipping an unknown field containing nested objects/arrays, use skipChildren() to consume the whole value.
5. Ignore unknown fields only when the contract permits it; consider strict mode for commands and sensitive inputs.
6. Use JsonAnySetter when extension fields must be kept; use JsonAlias for known legacy names.
7. For required fields, check presence separately; do not infer missing solely from a final null value.
8. Use creator features for constructors/records when all creator properties must be enforced.
9. Treat duplicate fields as a distinct concern and enable strict duplicate detection if required.
10. Avoid setters with side effects dependent on property order.
11. Keep versioned DTOs when schemas or semantics change incompatibly.
12. Test payloads with missing fields, extra fields, nested unknown values, varying orders, and duplicate fields.

When reading JSON as a stream, token order follows the document's byte order; property names are the keys for interpreting objects. Jackson's databinding handles most order differences automatically, while manual streaming code must maintain that discipline itself. Missing and unknown policies should be chosen per API contract and tested explicitly so schemas can evolve while consumers continue processing data accurately.

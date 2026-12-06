# Distinguishing In-Memory Value Conversion from Reading a JSON Document

Jackson has two groups of operations that are easy to confuse: **converting an existing in-memory Java value to another Java type** and **reading a JSON document from a string, bytes, or stream**. `ObjectMapper.convertValue(...)` serves the first group; `readValue(...)` serves the second group.

Both operations can produce the same result in simple examples, but they start from two different kinds of input and go through two different processing paths. If the input is a Java object, use the in-memory conversion API. If the input is JSON text or bytes, parse the document with `readValue(...)`. Passing a JSON string into `convertValue(...)` does not mean Jackson will parse that string into an object.

## 1. Two different problems

Suppose the application has a target type:

```java
public record UserDto(Long id, String name, boolean active) {
}
```

The application may receive data in two ways:

**Case A — already have a Java object:**

```java
Map<String, Object> source = Map.of(
        "id", 101,
        "name", "An",
        "active", true
);

UserDto user = mapper.convertValue(source, UserDto.class);
```

Jackson converts the `Map` value residing on the heap into `UserDto`.

**Case B — have a JSON document:**

```java
String json = """
        {
          "id": 101,
          "name": "An",
          "active": true
        }
        """;

UserDto user = mapper.readValue(json, UserDto.class);
```

Jackson parses the JSON content, produces tokens, and deserializes them into `UserDto`.

| Question | Appropriate API |
|---|---|
| I already have a `Map`, POJO, record, or Java object and want to convert to another type | `convertValue(...)` |
| I have a JSON string that needs to be parsed into an object | `readValue(String, ...)` |
| I have JSON bytes from HTTP/file/message | `readValue(byte[], ...)` or read from stream |
| I have a `JsonNode` and want to convert to a DTO | `treeToValue(...)` or `convertValue(...)` |
| I have a POJO and want to create an in-memory JSON tree | `valueToTree(...)` |

## 2. convertValue converts an in-memory value

`ObjectMapper.convertValue(fromValue, targetType)` takes a Java object as source and a target type. Jackson uses its internal serialization/deserialization mechanism to pass data through an in-memory token representation, typically backed by `TokenBuffer`, and then deserializes those tokens into the target type.

Conceptual flow:

```text
Source Java object
       |
       v
Jackson Serializer
       |
       v
In-memory TokenBuffer
       |
       v
Jackson Deserializer
       |
       v
Target Java object
```

There is no need to produce a full JSON string and parse it back. Therefore, `convertValue` is useful when the application already has Java data and wants to reuse Jackson's mapping rules.

Example POJO to DTO:

```java
public record CustomerEntityView(
        Long id,
        String fullName,
        String email
) {
}

public record CustomerResponse(
        Long id,
        String name,
        String email
) {
}

CustomerEntityView source = new CustomerEntityView(
        42L,
        "Nguyen An",
        "an@example.test"
);

CustomerResponse response = mapper.convertValue(
        source,
        CustomerResponse.class
);
```

This example only converts successfully if the properties Jackson serializes from the source can be bound into the target type. `convertValue` is not a general-purpose property copier like some bean-mapping libraries. It still obeys the mapper's serializers, deserializers, annotations, modules, and features.

## 3. readValue reads an actual JSON document

`readValue(...)` accepts JSON data from many kinds of sources:

```java
UserDto fromText = mapper.readValue(json, UserDto.class);
UserDto fromBytes = mapper.readValue(jsonBytes, UserDto.class);
UserDto fromFile = mapper.readValue(jsonFile.toFile(), UserDto.class);
UserDto fromStream = mapper.readValue(inputStream, UserDto.class);
```

Jackson creates a parser for the input source, reads JSON tokens, checks syntax according to the parser configuration, and deserializes into the target type.

Conceptual flow:

```text
String / byte[] / InputStream / Reader / File
                    |
                    v
               JsonParser
                    |
                    v
              JSON tokens
                    |
                    v
         Jackson Deserializer
                    |
                    v
              Java Object
```

`readValue` is the right API when data comes from a request body, JSON file, message broker, object storage, or another system. It validates the data as a JSON document rather than treating the input as an existing Java object.

## 4. A common mistake: passing a JSON string to convertValue

The following code does not parse a JSON object:

```java
String json = "{\"id\":101,\"name\":\"An\",\"active\":true}";

UserDto user = mapper.convertValue(json, UserDto.class);
```

The source of `convertValue` is a Java `String`. Jackson treats it as a string value, equivalent to a JSON string token:

```json
"{\"id\":101,\"name\":\"An\",\"active\":true}"
```

This is not a JSON object with three fields. When deserializing a string token into `UserDto`, Jackson usually reports a mapping error because the target type is an object.

Use:

```java
UserDto user = mapper.readValue(json, UserDto.class);
```

Rule to remember: `convertValue` accepts a Java value; `readValue` accepts JSON content. If a variable is of type `String`, determine whether it is plain text or a JSON document encoded as text.

Conversely, if a JSON property genuinely contains a text string with `{` and `}` characters, for example:

```json
{
  "rawText": "{\"id\":101}"
}
```

then `rawText` is still a string. Only parse its content into a second JSON document if the contract explicitly requires it.

## 5. Converting a Map to a POJO or record

A common use case is receiving data already converted into `Map<String, Object>` by another layer and mapping it to a DTO:

```java
Map<String, Object> payload = new HashMap<>();
payload.put("id", 101L);
payload.put("name", "An");
payload.put("active", true);

UserDto user = mapper.convertValue(payload, UserDto.class);
```

Map keys are treated as property names. Values are converted through the deserializer for the corresponding property type.

Conversion can be affected by:

- Property names and annotations like `@JsonProperty`.
- The constructor/record creator used by Jackson.
- `@JsonIgnoreProperties` and unknown property configuration.
- Scalar coercion, such as converting certain compatible number types.
- Registered custom deserializers or modules.
- Differences in null handling and inclusion between serialization and deserialization.

If a key in the map does not match a target property, behavior depends on the unknown property configuration. With a default mapper, `FAIL_ON_UNKNOWN_PROPERTIES` is typically enabled for POJOs in many vanilla Jackson setups; frameworks may configure it differently. Use the exact production mapper and do not rely on an unverified default.

## 6. Converting a POJO to a Map or general Java type

`convertValue` can also convert an object to a map:

```java
UserDto user = new UserDto(101L, "An", true);

Map<String, Object> map = mapper.convertValue(
        user,
        new TypeReference<Map<String, Object>>() { }
);
```

The map is created based on the properties that Jackson serializes. Therefore, annotations such as `@JsonProperty`, `@JsonIgnore`, views, filters, or custom serializers can alter which entries appear in the map.

This means `convertValue` does not necessarily copy every internal field of the object. It converts from Jackson's serialization perspective. If a field is annotated with `@JsonIgnore`, that field is typically absent from the intermediate tokens and will not appear in the resulting map.

## 7. Using TypeReference or JavaType for generic targets

When the target type has generics, do not use raw classes because Java type erasure drops parameter information.

Example converting a map list to a DTO list:

```java
List<Map<String, Object>> rows = loadRows();

List<UserDto> users = mapper.convertValue(
        rows,
        new TypeReference<List<UserDto>>() { }
);
```

With `readValue`, generic types must also be supplied:

```java
List<UserDto> users = mapper.readValue(
        json,
        new TypeReference<List<UserDto>>() { }
);
```

If the type is determined at runtime, construct a `JavaType`:

```java
JavaType listType = mapper.getTypeFactory()
        .constructCollectionType(List.class, UserDto.class);

List<UserDto> converted = mapper.convertValue(rows, listType);
List<UserDto> parsed = mapper.readValue(json, listType);
```

With a generic wrapper:

```java
JavaType responseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, UserDto.class);

ApiResponse<UserDto> response = mapper.readValue(json, responseType);
```

Full generic information helps Jackson select the right deserializer for each element or nested property.

## 8. Converting JsonNode with treeToValue and convertValue

If the source is already a `JsonNode`, two APIs are commonly used:

```java
JsonNode tree = mapper.readTree(json);

UserDto first = mapper.treeToValue(tree, UserDto.class);
UserDto second = mapper.convertValue(tree, UserDto.class);
```

`treeToValue(...)` clearly expresses intent: converting a JSON tree into a Java type. `convertValue(...)` is more general and can also take a `JsonNode` as source.

In the reverse direction, `valueToTree(...)` converts a Java object into an in-memory JSON tree:

```java
UserDto user = new UserDto(101L, "An", true);
JsonNode tree = mapper.valueToTree(user);
```

Tree APIs are useful when you need to inspect or modify JSON in memory:

```java
ObjectNode tree = (ObjectNode) mapper.valueToTree(user);
tree.put("source", "admin-console");

UserDto converted = mapper.treeToValue(tree, UserDto.class);
```

Note that `treeToValue` does not read a JSON string. It takes an existing `JsonNode`. If the source is a string, parse it with `readTree(...)` first.

## 9. convertValue is not a cast or simple object copy

Do not think of `convertValue` as a Java cast:

```java
UserDto dto = (UserDto) source; // This is a cast, not mapping.
```

A cast is only valid if the runtime object is already a `UserDto`. `convertValue` creates the target object through Jackson's serialize/deserialize pipeline.

It is also not equivalent to a general-purpose deep clone. The result depends on the JSON-like structure produced by the serializer. Java characteristics not represented via JSON tokens may not be preserved, for example:

- Object identity or shared relationships pointing to the same instance.
- Concrete types if there is no type metadata.
- Ignored fields or fields without serialization accessors.
- Internal state not emitted by the serializer.
- Certain resource types, streams, proxies, or objects with reference cycles.

If the object graph has reference cycles, Jackson may report a self-reference error or handle it according to annotations/identity configuration. `convertValue` does not automatically copy arbitrary graphs without rules.

## 10. Custom serializers and deserializers affect convertValue

Because `convertValue` uses the mapper's serialization and deserialization mechanisms, custom modules can affect both directions.

Example custom serializer writing `Money` as a string:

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
        gen.writeString(value.currency() + " " + value.amount().toPlainString());
    }
}
```

If converting an object containing `Money` to a target type that also contains `Money`, the intermediate token may be a string. `Money`'s deserializer must understand that string. If the default deserializer expects an object `{currency, amount}`, the conversion can fail.

This shows that `convertValue` is influenced by the internal JSON contract generated by the serializer. If you need to verify the exact way data goes over the wire, serialize to JSON bytes and read back with `readValue`, while testing the output contract independently.

## 11. convertValue is not guaranteed to be identical to serialize then readValue

Jackson's Javadoc describes `convertValue` as functionally similar to serializing then deserializing, but conversion is not guaranteed to be strictly identical to generating JSON text and parsing it back. Some serializers/deserializers may rely on parser details or specific token formats; conversion via `TokenBuffer` can differ from the path through JSON bytes/text.

Conceptual example:

```java
Target converted = mapper.convertValue(source, Target.class);

byte[] jsonBytes = mapper.writeValueAsBytes(source);
Target parsed = mapper.readValue(jsonBytes, Target.class);
```

The two results are usually the same for common data types and matching configurations. However, if the application has custom serializers, custom deserializers, polymorphic type handling, raw output, or parser-dependent formats, test both paths instead of assuming they are always equivalent.

Some features handling root wrapping/unwrapping or specialized formats may also not share identical semantics between convert and JSON text operations. If the contract depends on these features, use `writeValue`/`readValue` on the actual wire representation and test it in practice.

## 12. readValue checks JSON syntax; convertValue does not parse JSON documents

With `readValue`, Jackson must read tokens from the JSON source. Malformed syntax can cause `JsonParseException` or a corresponding `JsonProcessingException`.

Example invalid JSON:

```java
String invalidJson = "{\"id\":101,\"name\":\"An\""; // missing }

assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(invalidJson, UserDto.class)
);
```

`convertValue` does not treat that string as a JSON document. It treats it as a Java string; thus, the error (if any) is an error converting a string value to `UserDto`, not a parser error detecting a missing `}`.

When reading JSON from input that may contain multiple root values or trailing content, consider `DeserializationFeature.FAIL_ON_TRAILING_TOKENS`:

```java
ObjectReader strictReader = mapper.readerFor(UserDto.class)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

UserDto user = strictReader.readValue(json);
```

This feature helps reject trailing content after the root value per contract. Do not assume every `readValue` call automatically checks trailing tokens if the feature is not enabled.

## 13. Coercion and mismatched data types

In both conversion and deserialization, Jackson may apply scalar coercion depending on configuration. For example, a source with the number `101` and target `String`, or a source with the string `"101"` and target `Integer`, may be converted depending on logical type, version, and coercion config.

```java
Map<String, Object> source = Map.of("id", "101");

UserIdView converted = mapper.convertValue(source, UserIdView.class);
```

Do not rely on implicit coercion if the contract requires exact types. For JSON wire formats, check token types in output and configure `CoercionConfig` if certain input forms must be rejected. For in-memory conversion, still verify what types the Java source provides and whether the mapper is allowed to convert them.

If conversion fails, `convertValue` typically throws `IllegalArgumentException` wrapping the mapping cause. `readValue` typically throws `JsonProcessingException` or a subclass. When handling errors, log the appropriate cause and do not silently replace invalid values with defaults.

## 14. Modules, annotations, and mapper configuration must be consistent

`convertValue`, `readValue`, `treeToValue`, and `valueToTree` all rely on the Jackson configuration used for that operation. Configuration may include:

- Modules such as `JavaTimeModule` or domain modules.
- Custom serializers/deserializers.
- Mix-ins and annotation introspectors.
- Property naming strategies.
- Visibility and inclusion.
- Coercion, null handling, and unknown property behavior.
- Polymorphic type configuration.

If conversion runs using a newly created mapper that differs from the API's mapper, results can diverge. In framework applications, use the configured mapper bean or a central factory. Do not arbitrarily create `new ObjectMapper()` for each conversion if the application relies on consistent modules/features.

## 15. Choosing an API by data source type

| Existing Source | Target | API |
|---|---|---|
| POJO/record | To DTO or another Java type | `convertValue` |
| `Map<String, Object>` | To POJO/record | `convertValue` |
| POJO/record | To generic `Map` or `List` | `convertValue` with `TypeReference`/`JavaType` |
| JSON string | To POJO/record | `readValue(String, ...)` |
| JSON bytes | To POJO/record | `readValue(byte[], ...)` |
| File/InputStream/Reader | To POJO/record | `readValue(source, ...)` |
| JSON already parsed to `JsonNode` | To POJO/record | `treeToValue` or `convertValue` |
| POJO/record | To JSON tree | `valueToTree` |
| JSON tree | To JSON text | `writeValueAsString(tree)` or `writeValueAsBytes(tree)` |

If the application needs to parse a JSON string located inside a string property, that is two separate steps: extract the string property, then call `readValue` on that string itself. Only do this when the schema defines nested JSON text; otherwise, keep it as a string.

## 16. Combined example: receiving JSON, converting DTO, and preparing response

Suppose a service receives a JSON payload from a partner, deserializes it into a request DTO, converts it to an internal command, and then creates a response DTO:

```java
public record PartnerUserPayload(
        String externalId,
        String displayName,
        String enabled
) {
}

public record CreateUserCommand(
        String externalId,
        String name,
        boolean active
) {
}

public record UserResponse(
        Long id,
        String name,
        boolean active
) {
}
```

Reading JSON from partner:

```java
PartnerUserPayload payload = mapper.readValue(
        requestBody,
        PartnerUserPayload.class
);
```

Converting the in-memory value to a command:

```java
CreateUserCommand command = new CreateUserCommand(
        payload.externalId(),
        payload.displayName(),
        Boolean.parseBoolean(payload.enabled())
);
```

If two types have identical property names and compatible types, `convertValue` can be used for mapping, but the example above has different field names and types so explicit conversion logic is needed. After the service creates the user, the response can be serialized to JSON:

```java
String responseJson = mapper.writeValueAsString(userResponse);
```

Overall flow:

```text
HTTP JSON body
     |
     v
readValue(...)
     |
     v
PartnerUserPayload
     |
     v
Domain mapping / validation
     |
     v
CreateUserCommand
     |
     v
Business logic service
     |
     v
UserResponse
     |
     v
writeValueAsString / writeValueAsBytes
     |
     v
HTTP JSON response
```

In this flow, only steps dealing with JSON text/bytes need a parser or generator. Mapping between Java objects can use explicit code or `convertValue` if the two structures are genuinely compatible.

## 17. When should explicit mapping code be used instead of convertValue?

`convertValue` is convenient when two data structures are closely aligned and property-based mapping is enough. However, it is not always the best choice.

Consider explicit mapping when:

- Property names differ or multiple fields need to be combined.
- Calculation, normalization, or business validation is required.
- Sensitive fields or fields not controlled by the client must be excluded.
- Null/missing values need custom policies.
- ORM entities have lazy proxies or associations that should not be serialized.
- Type identity, object graphs, or resource lifecycles do not fit JSON-like conversion.
- Compile-time safety and easy-to-review mapping are desired.

For example:

```java
UserResponse toResponse(User entity) {
    return new UserResponse(
            entity.getId(),
            entity.getDisplayName(),
            entity.isEnabled()
    );
}
```

Explicit mapping shows exactly which fields are exposed by the API. `convertValue` may be shorter, but it relies on serialization metadata and can accidentally expose extra properties if the model changes.

## 18. Do not use convertValue as a substitute for validation

A successful conversion only proves Jackson can construct the target type per configuration. It does not prove the data is valid according to business rules.

For example, the string `"-3"` can convert to `Integer` successfully, but an order quantity cannot be negative. Similarly, a `Map` can convert to a DTO even if values lie outside business bounds.

After `readValue` or `convertValue`, validation is still needed:

```java
CreateOrderRequest request = mapper.readValue(json, CreateOrderRequest.class);
Set<ConstraintViolation<CreateOrderRequest>> violations = validator.validate(request);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(violations);
}
```

For in-memory data, validate after `convertValue` using the same rules. When possible, validate the source beforehand or use domain constructors/factories to enforce invariants at object creation time.

## 19. Performance and memory

`convertValue` avoids producing a full JSON string and re-parsing it, so it generally reduces work compared to `writeValueAsString` followed by `readValue`. However, it still serializes and deserializes through intermediate tokens, which can allocate objects and buffers. Do not treat it as a zero-cost conversion.

General comparison:

| Approach | Main work | When appropriate |
|---|---|---|
| `convertValue` | Serializes source to token buffer then deserializes target | In-memory object conversion |
| `writeValueAsBytes` + `readValue` | Serializes to JSON bytes, then parses and deserializes | Verifying wire format or needing actual JSON bytes |
| Manual mapping | Reads properties and constructs target directly | Clear business mapping, high performance/control |
| MapStruct or dedicated mapper | Generated/explicitly defined mapping code | Many DTO mappings with stable structure |

If converting large volumes of objects on a hot path, benchmark with realistic data before choosing. If verifying inter-system contracts, prefer checking actual JSON bytes rather than using `convertValue`'s performance as a reason to skip wire serialization tests.

## 20. Tests distinguishing convertValue and readValue

A test suite should verify both APIs with their proper input types:

```java
@Test
void convertsInMemoryMapToDto() {
    Map<String, Object> source = Map.of(
            "id", 101,
            "name", "An",
            "active", true
    );

    UserDto user = mapper.convertValue(source, UserDto.class);

    assertEquals(101L, user.id());
    assertEquals("An", user.name());
    assertTrue(user.active());
}

@Test
void readsJsonDocumentIntoDto() throws Exception {
    String json = """
            {"id":101,"name":"An","active":true}
            """;

    UserDto user = mapper.readValue(json, UserDto.class);

    assertEquals(101L, user.id());
    assertEquals("An", user.name());
    assertTrue(user.active());
}

@Test
void convertValueDoesNotParseJsonText() {
    String jsonText = "{\"id\":101,\"name\":\"An\",\"active\":true}";

    assertThrows(
            IllegalArgumentException.class,
            () -> mapper.convertValue(jsonText, UserDto.class)
    );
}
```

The final test illustrates the error from using the wrong API. The exact exception may depend on the target type and configuration; the key point is that the JSON string is passed as a Java string value, not as document parser input.

## 21. Quick decision table

| Situation | Choose | Avoid |
|---|---|---|
| Have a Java object and want to map to a compatible DTO | `convertValue` | Serializing to string just to map back if wire bytes aren't needed |
| Have JSON text from request/file | `readValue` | `convertValue(jsonText, Target.class)` |
| Have a `JsonNode` | `treeToValue` or `convertValue` | Converting tree to string and parsing back unnecessarily |
| Want an object as a `JsonNode` | `valueToTree` | Writing JSON string and parsing back just to build a tree |
| Need to verify actual JSON sent over network | `writeValueAsBytes` then test/`readValue` | Testing only with `convertValue` |
| Need a generic target | `TypeReference` or `JavaType` | Raw `List.class`/`Map.class` |
| Mapping has business rules or differing fields | Explicit mapping code | Relying on automatic property matching without checks |
| Need to preserve object identity or original bytes | Design an appropriate dedicated mechanism | Treating `convertValue` as a deep clone or byte-preserving conversion |

## 22. Takeaways

`convertValue` converts an existing in-memory Java value to a target type using Jackson's internal serialization/deserialization mechanism, typically via a token buffer and without creating intermediate JSON text. `readValue` reads a JSON document from a string, bytes, file, or stream, parses tokens, and deserializes them into a Java type.

A JSON string passed into `convertValue` remains a Java `String`; it is not parsed as a JSON object. Use `readValue` for JSON text/bytes, `convertValue` for in-memory objects/Maps, `treeToValue` for `JsonNode` to POJO, and `valueToTree` for POJO to tree. Supply `TypeReference`/`JavaType` for generic targets, use the exact production mapper/modules, and remember that conversion is not guaranteed to be identical to serializing to JSON and parsing back. A successful conversion also does not replace business validation.

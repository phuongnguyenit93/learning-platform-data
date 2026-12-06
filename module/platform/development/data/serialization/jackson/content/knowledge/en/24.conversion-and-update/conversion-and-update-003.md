# Converting a Tree to an Object with treeToValue

Jackson Tree Model allows reading JSON into a JsonNode tree before deciding which Java class to map the data to. After inspecting the structure, selecting a branch, or transforming nodes, an application can use ObjectMapper.treeToValue() to convert that node into a POJO, record, or other Java type.

treeToValue() is useful when only part of the JSON needs to be converted into a DTO, when the payload has dynamic branches, or when the application wants to inspect data with the tree API before binding. Instead of re-parsing a JSON string, Jackson directly reads the existing node structure and applies databinding for the target type.

It is important to distinguish a JSON tree from a Java object. JsonNode holds the structure and token types of the input data; treeToValue() creates a Java object according to the target type. The conversion process is still influenced by annotations, modules, creators, naming strategies, and ObjectMapper's deserialization configuration.

## 1. What does treeToValue() do?

The treeToValue() method belongs to ObjectMapper. It takes a TreeNode (usually a JsonNode) and a target Java type, then converts the node's contents into an instance of that type.

For example, a JSON tree:

~~~json
{
  "id": 101,
  "name": "Linh",
  "active": true
}
~~~

Can be converted to a record:

~~~java
public record UserResponse(
    long id,
    String name,
    boolean active
) {}
~~~

Code:

~~~java
ObjectMapper mapper = new ObjectMapper();

JsonNode root = mapper.readTree(json);

UserResponse user =
    mapper.treeToValue(root, UserResponse.class);
~~~

The result is a UserResponse with id 101, name "Linh", and active true.

treeToValue() does not require creating an intermediate JSON string and calling readValue(). It uses the node tree as the source for databinding. This helps keep a single flow: parse once, inspect or modify nodes, and then convert the needed node to a Java type.

## 2. Pipeline for parsing a tree then converting to a POJO

A common pipeline has three steps:

~~~text
JSON text / InputStream
        |
        v
ObjectMapper.readTree()
        |
        v
      JsonNode
        |
        +--> check structure, presence, node kind
        |
        +--> select subtree to process
        |
        v
ObjectMapper.treeToValue()
        |
        v
      DTO / record
        |
        v
Validation and business logic
~~~

Complete example:

~~~java
String json = """
    {
      "requestId": "REQ-100",
      "customer": {
        "id": 17,
        "name": "Linh"
      },
      "items": [
        {"sku": "BOOK-01", "quantity": 2},
        {"sku": "PEN-02", "quantity": 3}
      ]
    }
    """;

JsonNode root = mapper.readTree(json);

if (!root.isObject()) {
    throw new IllegalArgumentException("Request must be a JSON object");
}

JsonNode customerNode = root.path("customer");

if (!customerNode.isObject()) {
    throw new IllegalArgumentException("customer must be an object");
}

CustomerResponse customer =
    mapper.treeToValue(customerNode, CustomerResponse.class);
~~~

Here, the application only converts the customer branch into CustomerResponse. Other branches can still be processed separately or kept as JsonNode.

This approach is useful when a request has a fixed header, dynamic metadata, and multiple child payloads with different schemas.

## 3. Converting a subtree instead of the entire root

An important advantage of the tree model is being able to select a node at any level.

For example:

~~~json
{
  "eventId": "EVT-500",
  "data": {
    "user": {
      "id": 17,
      "name": "Linh"
    },
    "source": "mobile"
  }
}
~~~

If only user is needed:

~~~java
JsonNode userNode = root.path("data").path("user");

UserResponse user =
    mapper.treeToValue(userNode, UserResponse.class);
~~~

There is no need to create DTOs for the entire envelope if the service only cares about user.

JsonPointer can be used when paths are deep:

~~~java
JsonNode userNode = root.at("/data/user");

if (userNode.isMissingNode()) {
    throw new IllegalArgumentException("data.user is required");
}

UserResponse user =
    mapper.treeToValue(userNode, UserResponse.class);
~~~

at() returns MissingNode if the path does not exist. Check before converting to avoid turning a missing node into an unclear result.

If the path contains a field name with a slash or tilde, it must be escaped per JSON Pointer rules: slash becomes ~1, tilde becomes ~0.

## 4. Converting a tree to a regular Java class

Example class:

~~~java
public class CustomerResponse {
    private long id;
    private String name;

    public CustomerResponse() {
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Then:

~~~java
CustomerResponse customer =
    mapper.treeToValue(customerNode, CustomerResponse.class);
~~~

Jackson uses its standard binding mechanism to instantiate objects and assign properties. Depending on the class, this may use a no-arg constructor and setters, field access, a constructor creator, or a record canonical constructor.

If the class has no constructor Jackson can use, or lacks suitable creator/property mappings, conversion will fail with a mapping error.

treeToValue() does not bypass Databind's object creation rules. Design constructors and properties just as you would when calling readValue() from a JSON string.

## 5. Converting to a Java record

A record is an immutable data type with components and a canonical constructor. Jackson versions that support records can map JSON properties to record components.

~~~java
public record AddressResponse(
    String city,
    String country
) {}

public record CustomerResponse(
    long id,
    String name,
    AddressResponse address
) {}
~~~

JSON:

~~~json
{
  "id": 17,
  "name": "Linh",
  "address": {
    "city": "Ho Chi Minh City",
    "country": "VN"
  }
}
~~~

Conversion:

~~~java
CustomerResponse customer =
    mapper.treeToValue(customerNode, CustomerResponse.class);
~~~

Jackson also converts the nested address object into AddressResponse. The application does not need to extract each field and call the constructor manually.

For records with required components, clearly define how missing properties and explicit nulls are handled. Features like FAIL_ON_MISSING_CREATOR_PROPERTIES or FAIL_ON_NULL_CREATOR_PROPERTIES can help control creator properties, but configure them according to the contract and verify them on your project's Jackson version.

## 6. Converting a tree containing collections or Maps

When the target type is a concrete class, using Class<T> is straightforward. But for generic collections, passing only List.class loses the element type.

Example JSON:

~~~json
[
  {"id": 1, "name": "Linh"},
  {"id": 2, "name": "Minh"}
]
~~~

To convert to List<UserResponse>, you must supply the full generic type.

Using JavaType with ObjectReader:

~~~java
JavaType listType = mapper.getTypeFactory()
    .constructCollectionType(List.class, UserResponse.class);

List<UserResponse> users = mapper.readerFor(listType)
    .readValue(arrayNode.traverse(mapper));
~~~

Or using TypeReference with a parser from the node:

~~~java
List<UserResponse> users = mapper.readValue(
    arrayNode.traverse(mapper),
    new TypeReference<List<UserResponse>>() {}
);
~~~

Some Jackson versions provide treeToValue() overloads accepting JavaType or TypeReference; if using those overloads, verify they exist in your project's jackson-databind version. The readerFor(JavaType).readValue(node.traverse(mapper)) approach clearly expresses the generic type and can be used when separate reader configuration is needed.

For Map:

~~~java
JavaType mapType = mapper.getTypeFactory()
    .constructMapType(
        Map.class,
        String.class,
        UserResponse.class
    );

Map<String, UserResponse> usersByCode =
    mapper.readerFor(mapType).readValue(mapNode.traverse(mapper));
~~~

JavaType describes both key and value types. If only Map.class is used, Jackson typically lacks enough information to instantiate values as UserResponse.

## 7. Converting elements in an ArrayNode

ArrayNode preserves elements in order. Each node can be converted into a DTO:

~~~java
JsonNode itemsNode = root.path("items");

if (!itemsNode.isArray()) {
    throw new IllegalArgumentException("items must be an array");
}

List<ItemResponse> items = new ArrayList<>();

for (JsonNode itemNode : itemsNode) {
    items.add(mapper.treeToValue(itemNode, ItemResponse.class));
}
~~~

For each element, Jackson uses ItemResponse to bind fields. If an element has the wrong structure or cannot be mapped, conversion throws an error.

If you need to know which element failed, you can include the index in the message:

~~~java
List<ItemResponse> items = new ArrayList<>();
int index = 0;

for (JsonNode itemNode : itemsNode) {
    try {
        items.add(mapper.treeToValue(itemNode, ItemResponse.class));
    } catch (JsonProcessingException exception) {
        throw new IllegalArgumentException(
            "Invalid item at index " + index,
            exception
        );
    }

    index++;
}
~~~

For very large arrays, building the entire JsonNode and converting each element can consume significant memory. If the goal is sequential item processing, JsonParser/MappingIterator may be more appropriate.

## 8. Distinguishing NullNode, MissingNode, and Java null before converting

The tree model distinguishes a nonexistent property from a property with a JSON null value.

For example:

~~~json
{
  "nickname": null
}
~~~

With:

~~~java
JsonNode missing = root.get("unknown");
JsonNode explicitNull = root.get("nickname");
~~~

- missing is Java null because get() did not find the property.
- explicitNull is NullNode because the property exists and has JSON null.

If using path():

~~~java
JsonNode missing = root.path("unknown");
JsonNode explicitNull = root.path("nickname");
~~~

- missing is MissingNode.
- explicitNull is NullNode.

Check presence before treeToValue():

~~~java
JsonNode addressNode = root.get("address");

if (addressNode == null) {
    // Property address was not sent.
} else if (addressNode.isNull()) {
    // Property address is present but its value is JSON null.
} else {
    AddressResponse address =
        mapper.treeToValue(addressNode, AddressResponse.class);
}
~~~

Do not treat MissingNode as if it were an empty object. MissingNode represents a nonexistent path, not the JSON object {}.

With NullNode, the result depends on the target type and Databind's null rules. For reference types, JSON null usually maps to Java null; for primitives, a default value or an error may apply depending on configuration. If null has a different business meaning from a missing field, handle it explicitly before converting.

## 9. Checking node shape before treeToValue()

treeToValue() performs mapping; it does not replace verifying whether the node matches the contract shape.

For example, an API requires customer to be an object:

~~~java
JsonNode customerNode = root.path("customer");

if (customerNode.isMissingNode()) {
    throw new IllegalArgumentException("customer is required");
}

if (customerNode.isNull()) {
    throw new IllegalArgumentException("customer must not be null");
}

if (!customerNode.isObject()) {
    throw new IllegalArgumentException("customer must be an object");
}

CustomerResponse customer =
    mapper.treeToValue(customerNode, CustomerResponse.class);
~~~

If the node is a string or array, converting to CustomerResponse can fail with a mapping error. Checking isObject() beforehand yields more specific error messages.

For scalars, type can be verified first:

~~~java
JsonNode quantityNode = root.path("quantity");

if (!quantityNode.isIntegralNumber()
        || !quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException("quantity must be an integer");
}

int quantity = quantityNode.intValue();
~~~

If you only need to extract a scalar value, calling treeToValue() is not strictly necessary. You can use intValue(), textValue(), or decimalValue() after checking type and range.

## 10. treeToValue() still applies target type annotations

Because treeToValue() uses Databind, annotations on the target class remain effective per mapper configuration.

For example:

~~~java
public record UserResponse(
    @JsonProperty("user_id") long id,
    @JsonProperty("display_name") String name
) {}
~~~

Input node:

~~~json
{
  "user_id": 17,
  "display_name": "Linh"
}
~~~

Conversion:

~~~java
UserResponse user =
    mapper.treeToValue(node, UserResponse.class);
~~~

Jackson uses the wire names declared via @JsonProperty.

Similarly, annotations such as @JsonAlias, @JsonFormat, @JsonIgnoreProperties, @JsonCreator, and other property-related metadata can affect binding. This means treeToValue() is not a simple Java-name field copy; it goes through the mapping mechanism configured on ObjectMapper.

## 11. Custom modules are also applied

If ObjectMapper has registered a custom deserializer in a SimpleModule, treeToValue() using that mapper can also invoke the corresponding deserializer.

For example:

~~~java
SimpleModule module = new SimpleModule("money-module");
module.addDeserializer(Money.class, new MoneyDeserializer());

ObjectMapper mapper = JsonMapper.builder()
    .addModule(module)
    .build();

JsonNode moneyNode = mapper.readTree("""
    {
      "amount": 1250.50,
      "currency": "VND"
    }
    """);

Money money = mapper.treeToValue(moneyNode, Money.class);
~~~

The MoneyDeserializer registered in the module handles converting the node into Money. Thus, whether the same type is converted from a JSON string, InputStream, or JsonNode, a properly configured mapper maintains the same deserialization rules.

If the custom deserializer is not invoked, verify that treeToValue() is using the right ObjectMapper. A newly constructed mapper via new ObjectMapper() does not inherit modules registered on another mapper.

## 12. Configuring a strict reader when converting trees

Sometimes a single conversion requires a stricter policy than the default mapper. You can create an ObjectReader for the target type and configure dedicated features:

~~~java
ObjectReader strictReader = mapper.readerFor(UserResponse.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .with(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);

UserResponse user =
    strictReader.readValue(node.traverse(mapper));
~~~

This approach lets you apply reader configuration without altering the entire ObjectMapper.

Some meaningful features:

| Feature | Effect |
|---|---|
| FAIL_ON_UNKNOWN_PROPERTIES | Rejects properties that cannot be mapped to the target type. |
| FAIL_ON_NULL_FOR_PRIMITIVES | Rejects JSON null for primitives. |
| FAIL_ON_MISSING_CREATOR_PROPERTIES | Rejects missing creator properties. |
| FAIL_ON_NULL_CREATOR_PROPERTIES | Rejects creator properties with explicit null. |
| FAIL_ON_TRAILING_TOKENS | Rejects trailing tokens after the root value when reading a document. |

When using ObjectReader with node.traverse(mapper), a parser is created from the tree. FAIL_ON_TRAILING_TOKENS is useful when a parser source might contain extra tokens after the root; with a JsonNode that is already an isolated root tree, there are normally no second sibling roots outside that node.

If a strict policy is needed only for one subtree, a dedicated reader helps isolate that policy from other endpoints.

## 13. How do treeToValue() and convertValue() differ?

Both can convert data to a target type, but their intended uses differ.

| API | Data source | Purpose |
|---|---|---|
| treeToValue(node, Type.class) | TreeNode/JsonNode | Convert an existing JSON node into a Java type. |
| convertValue(source, Type.class) | Java object, Map, or tree | General conversion between data forms supported by Databind. |
| readValue(json, Type.class) | String, bytes, stream, or parser | Parse JSON input and bind into a Java type. |
| readTree(json) | JSON input | Parse into a JsonNode tree for inspection/modification. |

Example treeToValue():

~~~java
UserResponse user = mapper.treeToValue(userNode, UserResponse.class);
~~~

Example convertValue():

~~~java
UserResponse user = mapper.convertValue(
    sourceMap,
    UserResponse.class
);
~~~

Example readValue():

~~~java
UserResponse user = mapper.readValue(json, UserResponse.class);
~~~

If you already have a JsonNode and want to convert that node to a DTO, treeToValue() clearly states the intent. If the source is a Map or another POJO, convertValue() is more suitable. If the source is still JSON text or an InputStream, readValue() is usually the direct path.

convertValue() is not a plain Java object copy; it uses Databind's conversion mechanism and can produce behavior similar to serializing then deserializing in memory. Choose the API based on the source type and clear goal.

## 14. Comparing treeToValue() with readValue(node.traverse())

A node can be converted in two ways:

~~~java
UserResponse first =
    mapper.treeToValue(node, UserResponse.class);
~~~

Or:

~~~java
UserResponse second = mapper.readValue(
    node.traverse(mapper),
    UserResponse.class
);
~~~

Both use Databind to construct the target type. treeToValue() is shorter and makes it explicit that the source is a tree node. readValue() via parser is helpful when you want to pass a customized ObjectReader or process parser streams through a uniform API.

Example reader with custom configuration:

~~~java
ObjectReader reader = mapper.readerFor(UserResponse.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

UserResponse user = reader.readValue(node.traverse(mapper));
~~~

There is no need to convert the node to an intermediate JSON string:

~~~java
// Do not do the following just to call readValue:
String json = mapper.writeValueAsString(node);
UserResponse user = mapper.readValue(json, UserResponse.class);
~~~

Serializing a node to a String and parsing it back incurs extra allocation and parsing overhead when the node is already available.

## 15. Unknown properties and dynamic data

Suppose a node has fields:

~~~json
{
  "id": 17,
  "name": "Linh",
  "metadata": {
    "source": "mobile"
  },
  "experimentalFlag": true
}
~~~

The target type only has id and name:

~~~java
public record UserResponse(long id, String name) {}
~~~

If the mapper ignores unknown properties by default configuration, metadata and experimentalFlag are not retained in UserResponse. If the mapper enables FAIL_ON_UNKNOWN_PROPERTIES, conversion will fail.

If metadata needs to be preserved, include JsonNode in the DTO:

~~~java
public record UserResponse(
    long id,
    String name,
    JsonNode metadata
) {}
~~~

Or convert the metadata branch separately:

~~~java
JsonNode metadataNode = node.path("metadata");

if (!metadataNode.isObject()) {
    throw new IllegalArgumentException("metadata must be an object");
}

MetadataResponse metadata =
    mapper.treeToValue(metadataNode, MetadataResponse.class);
~~~

The tree model lets you keep dynamic parts as JsonNode while fixed parts are converted to DTOs. This is useful when integrating with multiple producers that have varying extension schemas.

## 16. Converting after editing a tree

Another advantage is being able to modify nodes before converting to a DTO.

~~~java
ObjectNode normalized = ((ObjectNode) root).deepCopy();

if (!normalized.has("displayName")
        && normalized.has("name")) {
    normalized.set("displayName", normalized.get("name").deepCopy());
}

normalized.remove("legacyField");

UserResponse user =
    mapper.treeToValue(normalized, UserResponse.class);
~~~

This example makes a copy so the source tree is untouched, renames a legacy field according to compatibility rules, and then converts to a DTO.

This technique can be used in adapters that must accept multiple payload versions. However, do not silently transform data without clear rules. If a producer sends both name and displayName with different values, the application must define precedence or reject the conflict.

If you only need to rename a field, @JsonAlias or a custom deserializer may be more suitable. Tree normalization is useful when multiple transformation steps are needed on a payload prior to binding.

## 17. Common errors when using treeToValue()

| Problem | Cause | How to handle |
|---|---|---|
| Node is not an object | API expects a DTO object, but input is array/scalar/null. | Check isObject() before converting. |
| Missing property | Tree lacks a required field. | Check isMissingNode() or has() beforehand. |
| Explicit null | Field is present but is NullNode. | Determine whether null is valid before converting. |
| Generic collection becomes Map/List with wrong element type | Used only List.class or Map.class. | Use JavaType or TypeReference. |
| Unknown property causes error | Reader/mapper enables FAIL_ON_UNKNOWN_PROPERTIES. | Update DTO, retain JsonNode for dynamic fields, or adjust policy. |
| Custom deserializer does not run | Using a mapper without the registered module. | Convert with the properly configured ObjectMapper. |
| Primitive receives unintended default value | JSON null or missing field handled per primitive/creator rules. | Use wrappers, check presence, and enable strict features appropriately. |
| Data lost after conversion | DTO lacks matching properties and unknown fields are ignored. | Keep subtree as JsonNode or expand DTO. |
| Conversion fails due to nested structure | Child node does not match target type. | Inspect node path and type before mapping. |

treeToValue() typically throws JsonProcessingException when parsing/binding fails. Preserve the root cause for logging or wrap into a contextual adapter error. Do not catch all errors and return an empty DTO, as invalid data could enter business logic.

## 18. Checking results after conversion and business validation

A successful conversion only proves Jackson can create the Java type according to binding rules. It does not guarantee the data satisfies all business constraints.

Example DTO:

~~~java
public record CreateUserRequest(
    String email,
    int age
) {}
~~~

JSON may deserialize successfully, yet an empty email or negative age is still invalid for business rules.

Bean Validation can be used after conversion:

~~~java
CreateUserRequest request =
    mapper.treeToValue(node, CreateUserRequest.class);

Set<ConstraintViolation<CreateUserRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(violations);
}
~~~

With DTO:

~~~java
public record CreateUserRequest(
    @NotBlank @Email String email,
    @Min(0) @Max(130) int age
) {}
~~~

Bean Validation checks value domains after Jackson completes binding. If a field must be present, check presence before treeToValue() or use appropriate creators/features; @NotNull alone does not prove a property was present in JSON if the field has a default or is primitive.

## 19. Testing treeToValue() with JUnit

Example test converting a subtree to a record:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonMappingException;
import org.junit.jupiter.api.Test;

class TreeToValueTest {

    record UserResponse(long id, String name) {}

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void convertsObjectNodeToRecord() throws Exception {
        JsonNode root = mapper.readTree("""
            {
              "data": {
                "id": 17,
                "name": "Linh"
              }
            }
            """);

        UserResponse user = mapper.treeToValue(
            root.path("data"),
            UserResponse.class
        );

        assertEquals(17L, user.id());
        assertEquals("Linh", user.name());
    }

    @Test
    void rejectsWrongRootShape() {
        JsonNode array = mapper.createArrayNode().add(1);

        assertThrows(
            JsonMappingException.class,
            () -> mapper.treeToValue(array, UserResponse.class)
        );
    }

    @Test
    void identifiesMissingSubtreeBeforeMapping() {
        JsonNode root = mapper.createObjectNode();

        JsonNode userNode = root.path("user");

        assertEquals(true, userNode.isMissingNode());
    }
}
~~~

The third test illustrates that the application should recognize MissingNode before converting. If you want to test mapping failure, pass a node with an invalid shape and assert the corresponding exception on your project's Jackson version.

For generic types, write dedicated tests for List<UserResponse> or Map<String, UserResponse>. For custom modules, construct the mapper from production module configuration to ensure treeToValue() uses the right deserializer.

## 20. Choosing the right conversion API

| Situation | API to use |
|---|---|
| Already have JsonNode and need a concrete DTO | treeToValue(node, Target.class) |
| Already have JsonNode and need a generic type | ObjectReader with JavaType and node.traverse(mapper), or a treeToValue overload supporting generic types in your version |
| Have JSON text or InputStream and need DTO directly | readValue() |
| Have JSON text and need to inspect/edit first | readTree() then treeToValue() |
| Have source Map or POJO and want to convert to another type | convertValue() |
| Need to traverse very large data token by token | JsonParser / Streaming API |
| Need to preserve JSON portions without DTO | JsonNode inside DTO or process subtree separately |

Not every payload needs to go through the tree model. If the schema is stable and pre-binding structure checks are unnecessary, direct readValue() is usually simpler. The tree model shines when you need to select branches, retain dynamic data, check presence, or transform JSON before binding.

## Conclusion

treeToValue() converts a JsonNode/TreeNode into a Java type using ObjectMapper's Databind mechanism. It is particularly useful after reading JSON into a tree, when the application wants to inspect structure, select a subtree, or normalize data before creating a DTO.

Verify that the node exists and has the right shape, distinguish MissingNode from NullNode, use JavaType for generic collections, and convert using the properly module-configured mapper. treeToValue() still applies annotations, creators, deserializers, and Databind settings; however, successful conversion does not replace business validation. Choose treeToValue() when the source is already a tree, readValue() when the source is JSON text/stream, and convertValue() when general conversion between Java types is needed.

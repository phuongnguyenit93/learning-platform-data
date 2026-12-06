# Converting an Object to a Tree with valueToTree

In a Java application, data often starts as a POJO, record, Map, or collection. Sometimes the application needs to convert that data into JSON form to inspect fields, add metadata, remove certain attributes, or combine it with a dynamic payload. If the goal is to manipulate the JSON structure in memory, it is not necessary to serialize to a string and parse it back.

Jackson provides the **ObjectMapper.valueToTree()** method to convert a Java value into a JsonNode tree. This method uses Jackson's serialization mechanism to produce the corresponding JSON representation, then returns the appropriate root node such as ObjectNode, ArrayNode, TextNode, or NullNode.

For example, a Java User can be converted into an ObjectNode; a List<User> into an ArrayNode; a String into a TextNode; a null value into a NullNode. Afterwards, the application can use the Tree Model API to read, add, edit, or delete properties.

A key point to remember is that valueToTree() converts a **Java value into a JSON tree representation**. If the input is already a string containing JSON text, the method does not parse that string's contents into an object; it treats the string as a Java String value and creates a TextNode. To parse JSON text, use readTree().

## 1. What is valueToTree()?

valueToTree() is a method on ObjectMapper:

~~~java
<T extends JsonNode> T valueToTree(Object fromValue)
~~~

It takes a Java value and returns a JsonNode representing how that value is serialized under the current Jackson configuration.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

User user = new User(10L, "An", true);

JsonNode tree = mapper.valueToTree(user);
~~~

If User has properties id, name, and active, the resulting tree looks like:

~~~json
{
  "id": 10,
  "name": "An",
  "active": true
}
~~~

It can be accessed as:

~~~java
long id = tree.path("id").asLong();
String name = tree.path("name").asText();
boolean active = tree.path("active").asBoolean();
~~~

There is no need to create an intermediate JSON string to perform operations on the tree.

### 1.1. Visualizing the conversion process

~~~text
Java value
  |
  +-- POJO / record
  +-- Map
  +-- List / array
  +-- String / number / boolean
  +-- null
  |
  v
ObjectMapper.valueToTree(...)
  |
  v
JsonNode
  |
  +-- ObjectNode
  +-- ArrayNode
  +-- TextNode
  +-- NumericNode
  +-- BooleanNode
  +-- NullNode
  |
  v
Read / add / edit / remove / forward
~~~

The node type depends on the JSON representation produced by the serializer. Not every Java value becomes an ObjectNode.

### 1.2. When should it be used?

valueToTree() is useful when:

- You want to inspect or manipulate a JSON structure in memory.
- You need to add metadata to a POJO before sending it out.
- You want to combine typed data with a dynamic payload.
- You need to select fields or alter structure before final serialization.
- You need to convert a DTO to a JsonNode to pass to another API or module that accepts a tree.
- You want to verify the JSON representation in tests without serializing to a String and re-parsing.

If you only need to convert a Java object to JSON text, use writeValueAsString() or writeValue(). If you need to read JSON text, use readTree() or readValue().

## 2. Converting a POJO to an ObjectNode

Example class:

~~~java
public class Customer {

    private Long id;
    private String name;
    private String email;

    public Customer() {
    }

    public Customer(Long id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
~~~

Converting to a tree:

~~~java
ObjectMapper mapper = new ObjectMapper();

Customer customer = new Customer(
    1001L,
    "An Nguyen",
    "an@example.com"
);

JsonNode tree = mapper.valueToTree(customer);
~~~

Type can be verified:

~~~java
if (!tree.isObject()) {
    throw new IllegalStateException("Expected an object tree");
}

ObjectNode object = (ObjectNode) tree;
~~~

The result is an ObjectNode because Customer's serializer produces a JSON object.

Corresponding JSON:

~~~json
{
  "id": 1001,
  "name": "An Nguyen",
  "email": "an@example.com"
}
~~~

If the application knows for certain the root type is always an object, it can receive ObjectNode directly:

~~~java
ObjectNode object = mapper.valueToTree(customer);
~~~

This relies on the guarantee that Customer's representation is an object. If a custom serializer could return a scalar or array, receive JsonNode and check isObject() before casting.

### 2.1. Not every Java field necessarily appears

The tree is created according to Jackson's serialization rules. A field may be absent if:

- It is not considered a serializable property by Jackson.
- It is annotated with @JsonIgnore.
- It is excluded by @JsonInclude.
- The getter or field is not recognized under visibility configuration.
- A custom serializer does not write that property.
- A mix-in rule or filter excludes the property.

Therefore, valueToTree() reflects **the mapper's JSON output**, not a full in-memory copy of the Java object.

## 3. Converting Maps and collections to trees

A Map with keys suited for a JSON object typically becomes an ObjectNode:

~~~java
Map<String, Object> attributes = new LinkedHashMap<>();
attributes.put("source", "import");
attributes.put("attempt", 2);
attributes.put("enabled", true);

JsonNode tree = mapper.valueToTree(attributes);
~~~

Resulting tree:

~~~json
{
  "source": "import",
  "attempt": 2,
  "enabled": true
}
~~~

A List or array typically becomes an ArrayNode:

~~~java
List<String> tags = List.of("java", "jackson", "json");

ArrayNode array = mapper.valueToTree(tags);
~~~

JSON:

~~~json
[
  "java",
  "jackson",
  "json"
]
~~~

A collection containing POJOs is also converted element by element using their respective serializers:

~~~java
List<Customer> customers = List.of(
    new Customer(1L, "An", "an@example.com"),
    new Customer(2L, "Binh", "binh@example.com")
);

ArrayNode customerTree = mapper.valueToTree(customers);
~~~

Each element of the ArrayNode is an object node.

### 3.1. The root type can be an object or array

Do not cast every valueToTree() result to ObjectNode:

~~~java
JsonNode tree = mapper.valueToTree(List.of("A", "B"));

if (tree.isArray()) {
    ArrayNode array = (ArrayNode) tree;
}
~~~

If the input is a collection, array, or a custom serializer returning a JSON array, the root is typically an ArrayNode.

If the input is a scalar, the root may be a TextNode, NumericNode, or BooleanNode. Work with JsonNode when the root shape is not yet guaranteed.

### 3.2. Map keys and complex values

JSON objects have string property names. When a Map uses a non-String key type, Jackson can use a key serializer to convert the key into a property name. The result depends on the key type and serializer configuration.

Do not assume Map<Integer, V> will become a JSON array. It is still typically represented as an object with string key names.

If keys are complex objects or might collide after string conversion, design a dedicated representation, such as List<Entry> or a DTO with key/value fields.

## 4. Converting scalars to JsonNode

valueToTree() is not only for POJOs.

~~~java
JsonNode textNode = mapper.valueToTree("Jackson");
JsonNode numberNode = mapper.valueToTree(42);
JsonNode decimalNode = mapper.valueToTree(new BigDecimal("12.50"));
JsonNode booleanNode = mapper.valueToTree(true);
~~~

Corresponding nodes:

| Java value | Typical JsonNode received | JSON representation |
|---|---|---|
| String | TextNode | "Jackson" |
| Integer | IntNode | 42 |
| Long | LongNode or corresponding integer node | 42 |
| BigDecimal | DecimalNode or corresponding decimal node | 12.50 |
| Boolean | BooleanNode | true |
| List | ArrayNode | [...] |
| Map | ObjectNode | {...} |
| null | NullNode | null |

The exact numeric node type may depend on the Java type, JsonNodeFactory, and numeric read/write configuration. When the contract requires specific precision or value range, check the node type and use decimalValue()/longValue() appropriately.

### 4.1. A null value becomes NullNode

An important detail of valueToTree():

~~~java
JsonNode tree = mapper.valueToTree(null);

assertTrue(tree.isNull());
~~~

The result is NullNode, not Java null.

This is convenient when the Tree Model API needs a JsonNode representing JSON null. However, it differs from some Java-to-Java conversion APIs that may return a Java null reference.

## 5. Distinguishing valueToTree() and readTree()

The two methods serve different purposes.

### 5.1. valueToTree(): Java value to JSON tree

~~~java
String name = "An";

JsonNode tree = mapper.valueToTree(name);
~~~

The result is a TextNode:

~~~json
"An"
~~~

If the String contains JSON text:

~~~java
String rawJson = "{\"id\":10,\"name\":\"An\"}";

JsonNode tree = mapper.valueToTree(rawJson);
~~~

The result is still a TextNode containing the entire string:

~~~json
"{\"id\":10,\"name\":\"An\"}"
~~~

Jackson does not interpret the String's contents as a JSON source.

### 5.2. readTree(): JSON text to tree

If you want to parse the JSON string contents into an object tree:

~~~java
JsonNode tree = mapper.readTree(rawJson);
~~~

Result:

~~~json
{
  "id": 10,
  "name": "An"
}
~~~

Comparison table:

| Need | API |
|---|---|
| POJO → JsonNode | valueToTree() |
| Map/List → JsonNode | valueToTree() |
| Java String → TextNode | valueToTree() |
| JSON text → JsonNode | readTree() |
| JSON InputStream → JsonNode | readTree() |
| JsonNode → POJO | treeToValue() or convertValue() |
| POJO → JSON String | writeValueAsString() |

Do not use valueToTree() to parse JSON files or content received over HTTP. Use readTree() when the input is JSON text/stream.

## 6. Distinguishing valueToTree() and convertValue()

Both use Jackson's databind mechanism to convert values, but their API intents differ.

- valueToTree(source): converts a Java value to a JsonNode.
- convertValue(source, TargetType.class): converts source to another target Java type.
- treeToValue(tree, TargetType.class): converts a JsonNode to a concrete Java type.

Example:

~~~java
Customer customer = new Customer(1L, "An", "an@example.com");

JsonNode tree = mapper.valueToTree(customer);

CustomerView view = mapper.convertValue(
    customer,
    CustomerView.class
);
~~~

If you need a tree to inspect or edit fields, use valueToTree(). If you need another DTO, use convertValue().

Example converting a tree back to a DTO:

~~~java
Customer restored = mapper.treeToValue(tree, Customer.class);
~~~

Do not convert a POJO to a JsonNode only to immediately convert it to another DTO. That adds an unnecessary conversion step. Use convertValue() directly if the end goal is a Java type.

### 6.1. API selection table

| Input | Desired output | API |
|---|---|---|
| Java object | JsonNode | valueToTree() |
| JSON text | JsonNode | readTree() |
| JsonNode | Java class | treeToValue() |
| Java object | Another Java class | convertValue() |
| Java object | JSON String | writeValueAsString() |
| JSON String | Java class | readValue() |

### 6.2. Caveats when converting via tree

A tree representation is a JSON representation. It may lose information that only exists in Java types or in the object graph and is not serialized.

For example:

- Specific Java types may be replaced by a JSON scalar.
- Reference identity may be represented as an ID.
- Fields annotated with @JsonIgnore will not be in the tree.
- Date/time types depend on modules and formats.
- Custom serializers may turn an object into a string or array.
- Objects that cannot be represented in JSON may require custom serializers.

Therefore, valueToTree() is not a Java object clone operation and does not preserve all runtime details.

## 7. ObjectMapper configuration affects the tree

valueToTree() uses the mapper's serialization mechanism. Thus, annotations, modules, and output settings can directly affect the generated tree.

Example:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class UserResponse {

    private String name;
    private String nickname;

    // Getters and setters
}
~~~

If nickname is null, the property may be omitted from the tree due to NON_NULL.

~~~java
UserResponse user = new UserResponse();
user.setName("An");
user.setNickname(null);

JsonNode tree = mapper.valueToTree(user);
~~~

The tree may only contain:

~~~json
{
  "name": "An"
}
~~~

The nickname property does not exist in the tree. This is a missing property, not a NullNode.

If inclusion is configured as ALWAYS, nickname may appear with JSON null:

~~~json
{
  "name": "An",
  "nickname": null
}
~~~

Then:

~~~java
tree.has("nickname"); // true
tree.path("nickname").isNull(); // true
~~~

### 7.1. @JsonProperty and naming strategy

Property names in the tree are the JSON names after Jackson applies annotations and naming strategies.

~~~java
public class User {
    @JsonProperty("display_name")
    private String displayName;
}
~~~

The tree will use display_name if that property is serialized.

If the mapper uses SNAKE_CASE, names like createdAt may be written as created_at. Use JSON names in the Tree Model; do not assume names always match Java fields.

### 7.2. @JsonValue

A value object with @JsonValue can become a scalar node:

~~~java
public final class ProductCode {

    private final String value;

    public ProductCode(String value) {
        this.value = value;
    }

    @JsonValue
    public String value() {
        return value;
    }
}
~~~

~~~java
JsonNode codeTree = mapper.valueToTree(
    new ProductCode("SKU-100")
);
~~~

The result is a TextNode with content SKU-100, not an ObjectNode with a value field.

### 7.3. @JsonUnwrapped

If a child property uses @JsonUnwrapped, the tree reflects the flattened form produced by the serializer. Child properties appear at the parent object level, with prefix/suffix if declared.

This means the Tree Model represents the JSON contract, not necessarily the Java object graph structure.

### 7.4. Custom serializers and modules

If the mapper registers a custom serializer for a type, valueToTree() also uses that serializer. For example, a Money type may be written as a number, object, or string according to the configured serializer.

Modules like JavaTimeModule affect the representation of LocalDate, Instant, and other temporal types. If the mapper lacks the appropriate module or uses the wrong format, the resulting tree may differ from expectations or conversion may fail.

Reuse the mapper already properly configured for the application. Do not create a new ObjectMapper with default settings just to call valueToTree() if the application relies on modules, naming strategies, or custom serializers.

## 8. Converting dates, times, and special types

Example:

~~~java
public record AuditInfo(
    Instant createdAt,
    LocalDate businessDate
) {}
~~~

Converting to tree:

~~~java
JsonNode tree = mapper.valueToTree(
    new AuditInfo(
        Instant.parse("2026-11-12T08:00:00Z"),
        LocalDate.of(2026, 11, 12)
    )
);
~~~

The representation depends on JavaTimeModule and the mapper's date/time configuration. It may be an ISO-8601 string or another format if timestamps are configured.

Example configuring date/time strings:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

The tree will then typically contain TextNodes for supported java.time types.

Do not assume any arbitrary mapper serializes all special types in the same way. Check module dependencies and the application's actual configuration.

## 9. Converting a POJO to a tree then adding metadata

A common scenario is adding source, version, or correlation ID information to a payload before sending it out.

Example:

~~~java
OrderResponse response = orderService.getOrder(orderId);

ObjectNode payload = mapper.valueToTree(response);

payload.put("source", "order-service");
payload.put("schemaVersion", 2);
payload.put("correlationId", correlationId);
~~~

The resulting JSON includes the added metadata:

~~~json
{
  "orderId": "ORD-100",
  "status": "PAID",
  "source": "order-service",
  "schemaVersion": 2,
  "correlationId": "corr-123"
}
~~~

This approach is useful when the business DTO does not need to know about transport metadata, while the outgoing envelope requires extra fields.

### 9.1. Checking the root before modifying

If response's serializer returns an object, casting to ObjectNode makes sense. If unsure, verify:

~~~java
JsonNode tree = mapper.valueToTree(response);

if (!tree.isObject()) {
    throw new IllegalStateException(
        "Order response must serialize as a JSON object"
    );
}

ObjectNode payload = (ObjectNode) tree;
payload.put("source", "order-service");
~~~

Do not call put() on an arbitrary JsonNode. put() is an API of ObjectNode.

### 9.2. Avoiding overwriting existing fields

Before adding metadata, decide on a policy if the property already exists:

~~~java
if (payload.has("schemaVersion")) {
    throw new IllegalStateException(
        "schemaVersion is already present in the response"
    );
}

payload.put("schemaVersion", 2);
~~~

Or use set() if replacement is intentional:

~~~java
payload.set("metadata", mapper.valueToTree(metadata));
~~~

Do not overwrite business fields simply due to metadata name collisions. You can place metadata in a separate object:

~~~json
{
  "data": {
    "orderId": "ORD-100",
    "status": "PAID"
  },
  "meta": {
    "source": "order-service",
    "schemaVersion": 2
  }
}
~~~

An envelope structure avoids collisions and separates business data from transport metadata.

## 10. Combining multiple sources into one tree

valueToTree() can convert each Java source into a JsonNode and attach them to a larger object.

~~~java
ObjectNode envelope = mapper.createObjectNode();

envelope.set("customer", mapper.valueToTree(customer));
envelope.set("order", mapper.valueToTree(order));
envelope.set("metadata", mapper.valueToTree(metadata));
~~~

JSON:

~~~json
{
  "customer": {
    "id": 10,
    "name": "An"
  },
  "order": {
    "id": "ORD-100",
    "total": 250000
  },
  "metadata": {
    "source": "checkout",
    "version": 1
  }
}
~~~

This fits when parts of the payload are constructed by different services or multiple models.

If nodes already exist, there is no need to reconvert them via valueToTree(). They can be attached directly using set() if they have the right type.

### 10.1. set(), replace(), put(), and deepCopy()

Commonly used APIs:

| API | Purpose |
|---|---|
| put(name, value) | Add/replace a scalar property |
| set(name, node) | Add/replace a property with a JsonNode |
| replace(name, node) | Replace an existing property |
| remove(name) | Remove a property |
| putObject(name) | Create a child ObjectNode |
| putArray(name) | Create a child ArrayNode |
| deepCopy() | Create a deep copy of the tree |

Example:

~~~java
ObjectNode payload = mapper.valueToTree(order);

payload.put("source", "batch");
payload.set("customer", mapper.valueToTree(customer));
payload.remove("internalNote");
~~~

If the original tree must remain unchanged:

~~~java
ObjectNode copy = payload.deepCopy();
copy.put("source", "reporting");
~~~

ObjectNode and ArrayNode are mutable. If multiple components share a tree, establish ownership or create a deepCopy() before editing to avoid unintended side effects.

## 11. Converting JsonNode to a POJO after editing

After editing a tree, it can be bound back into a DTO:

~~~java
ObjectNode tree = mapper.valueToTree(customer);

tree.put("name", "An Nguyen");

Customer restored = mapper.treeToValue(
    tree,
    Customer.class
);
~~~

Or:

~~~java
Customer restored = mapper.convertValue(
    tree,
    Customer.class
);
~~~

treeToValue() makes it explicit that the source is a JsonNode. convertValue() is more general and suitable when converting many kinds of Java sources.

When binding back, Jackson still applies deserializers, constructors, annotations, and validation/binding configuration. A tree with a wrongly typed field or a missing required field can cause mapping errors.

valueToTree() does not automatically guarantee the tree can be read back into the original type. For instance, a custom serializer might turn an object into a scalar without a corresponding custom deserializer.

## 12. Is valueToTree() a deep clone of an object?

No. valueToTree() creates a JSON tree representation of the value, not a Java copy preserving all state.

For example:

- Methods not serialized will not appear.
- Transient or ignored fields may be omitted.
- Proxies/lazy properties may be processed according to serializers and access state.
- Reference identity may be represented via JSON identity mechanisms.
- Custom serializers may omit or transform information.
- Special Java types may become different strings/numbers/objects.

If the goal is cloning a Java object, valueToTree() followed by treeToValue() is only suitable if cloning through the JSON contract is acceptable. It can lose concrete types, reference sharing, or information outside JSON.

If you need to clone a JsonNode, using deepCopy() usually expresses the intent better:

~~~java
JsonNode copy = original.deepCopy();
~~~

If you need to copy domain objects, consider a copy constructor, a specialized mapper, or a mapping library tailored to the model.

## 13. Object identity and reference cycles

The Tree Model is a tree-shaped JSON structure, whereas Java object graphs can contain reference cycles. valueToTree() uses Jackson serialization and is therefore governed by reference-handling mechanisms like @JsonIdentityInfo, @JsonManagedReference, @JsonBackReference, and custom serializers.

For example, if User contains List<Order> and Order references User back, a standard serializer may encounter a reference cycle. Relationships or identity must be configured before converting to a tree.

@JsonIdentityInfo may cause the first occurrence of an object to be written in full and subsequent references to be represented by an ID. The tree then preserves JSON reference semantics per configuration, rather than turning every Java link into an independent child object.

Do not use valueToTree() as a workaround to bypass designing around reference cycles. Define the JSON representation of the graph first.

## 14. Polymorphism and type metadata

If a base type uses @JsonTypeInfo, valueToTree() can include the discriminator in the tree according to serializer configuration.

Example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CreatedEvent.class, name = "created"),
    @JsonSubTypes.Type(value = CancelledEvent.class, name = "cancelled")
})
public abstract class DomainEvent {}
~~~

Converting a subtype:

~~~java
DomainEvent event = new CreatedEvent();

JsonNode tree = mapper.valueToTree(event);
~~~

If the serializer is invoked within the base type context or matching polymorphic configuration, the tree may contain eventType. Specific behavior should be verified with the actual mapper and declared type; serializing a runtime subtype directly does not always share the exact same context as serializing via a property declared with the base type.

If type metadata is part of the contract, test both root values and properties typed as the base class.

## 15. Missing, null, and empty in the generated tree

After valueToTree(), states can be inspected:

- Field absent from JSON output: get() returns Java null or path() returns MissingNode.
- Field present with null: NullNode.
- Empty String: TextNode with empty content.
- Empty List: ArrayNode of size 0.
- Empty Map/object: ObjectNode with no properties.
- Number 0 and false: valid NumericNode and BooleanNode.

Example:

~~~java
public class Sample {
    public String name = "";
    public String nickname;
    public List<String> tags = new ArrayList<>();
    public boolean active;
}
~~~

With default inclusion, nickname may be serialized as null. If the mapper uses NON_NULL, nickname may be omitted. name is an empty string, tags is an empty array, and active is false.

Checking:

~~~java
JsonNode tree = mapper.valueToTree(new Sample());

tree.path("name").isTextual();  // true
tree.path("name").textValue();  // ""

tree.path("tags").isArray();    // true
tree.path("tags").size();       // 0

tree.path("active").isBoolean(); // true
tree.path("active").booleanValue(); // false
~~~

If nickname was omitted due to inclusion, tree.path("nickname").isMissingNode() returns true. If nickname was written as null, isNull() returns true.

This is why a tree should not be considered a field-by-field copy of a Java object; the tree reflects output policy.

## 16. Performance and memory

By API design, valueToTree() avoids creating a full JSON String and parsing that String back. It uses Jackson's internal token representation to convert into a tree.

However, the method still constructs the entire JsonNode tree in memory. If the input is a collection with millions of elements, the resulting ArrayNode still holds the entire structure.

Comparison:

| Approach | Intermediate memory | When appropriate |
|---|---|---|
| writeValueAsString() then readTree() | JSON String + tree | When JSON text is also needed |
| valueToTree() | Tree and internal buffers during conversion | When a tree is needed without a String |
| JsonParser streaming | Tokens/buffers and current processing slice | When data is huge and keeping the full tree is unnecessary |
| readTree(InputStream) | Entire tree | When random access over the whole document is needed |

If the payload is small or medium and requires flexible editing, valueToTree() is convenient. If data is very large and only needs record-by-record processing, use the Streaming API to avoid holding the entire tree.

Do not repeatedly call valueToTree() for the same object if you can create the tree once and reuse it within a reasonable scope.

## 17. Exceptions and edge cases to note

valueToTree() can fail if Jackson cannot serialize the input value into a JSON representation.

Common causes:

- No serializer for the data type.
- Custom serializer throws an exception.
- Object graph has unhandled reference cycles.
- A getter throws an exception when invoked.
- A lazy property requires a closed persistence context.
- Unsuitable serializer or module configuration.
- Value cannot be represented per JSON contract.

The method can throw IllegalArgumentException when conversion fails; the root cause may lie inside a wrapped serialization error. When handling it, preserve the cause for diagnostics instead of only logging a generic message.

Example:

~~~java
try {
    JsonNode tree = mapper.valueToTree(source);
    process(tree);
} catch (IllegalArgumentException ex) {
    throw new PayloadMappingException(
        "Could not convert source object to JSON tree",
        ex
    );
}
~~~

Do not catch the error and return an empty ObjectNode. That turns a mapping failure into a seemingly valid payload with missing data.

## 18. Security and sensitive data

valueToTree() uses serialization configuration, so fields Jackson allows to be emitted will appear in the tree. If the tree is logged, cached, or sent to another system, sensitive data can leak.

For example, a User entity has passwordHash, accessToken, or internalNotes. If these fields are not ignored or excluded via a DTO, they can appear in the tree.

Good practices:

- Convert DTOs containing only fields permitted to be exposed.
- Use @JsonIgnore or views/filters where justified and controlled.
- Do not log entire trees of requests/responses containing sensitive data.
- Review custom serializers and MixIns.
- Do not treat valueToTree() as a masking or authorization mechanism.
- Restrict data before converting to a tree if the payload will cross a trust boundary.

The Tree Model makes data easy to inspect and edit; that also makes accidentally logging or forwarding sensitive fields easier.

## 19. Testing valueToTree()

Verify node types, property names, and values.

### 19.1. Testing POJO to ObjectNode

~~~java
@Test
void convertsPojoToObjectTree() {
    Customer customer = new Customer(
        10L,
        "An",
        "an@example.com"
    );

    JsonNode tree = mapper.valueToTree(customer);

    assertTrue(tree.isObject());
    assertEquals(10L, tree.path("id").asLong());
    assertEquals("An", tree.path("name").asText());
}
~~~

### 19.2. Testing collection to ArrayNode

~~~java
@Test
void convertsListToArrayTree() {
    List<String> values = List.of("A", "B");

    JsonNode tree = mapper.valueToTree(values);

    assertTrue(tree.isArray());
    assertEquals(2, tree.size());
    assertEquals("A", tree.get(0).asText());
}
~~~

### 19.3. Testing that a String containing JSON remains a TextNode

~~~java
@Test
void treatsJsonLookingStringAsTextValue() {
    String rawJson = "{\"id\":10}";

    JsonNode tree = mapper.valueToTree(rawJson);

    assertTrue(tree.isTextual());
    assertEquals(rawJson, tree.textValue());
}
~~~

### 19.4. Testing that readTree parses JSON content

~~~java
@Test
void readTreeParsesJsonText() throws Exception {
    String rawJson = "{\"id\":10}";

    JsonNode tree = mapper.readTree(rawJson);

    assertTrue(tree.isObject());
    assertEquals(10, tree.path("id").asInt());
}
~~~

### 19.5. Testing null to NullNode

~~~java
@Test
void convertsNullToNullNode() {
    JsonNode tree = mapper.valueToTree(null);

    assertNotNull(tree);
    assertTrue(tree.isNull());
}
~~~

### 19.6. Testing that mapper configuration is applied

If a DTO uses @JsonProperty, @JsonInclude, or a custom serializer, assert that the tree has the exact names and shapes defined by the contract.

Example:

~~~java
@Test
void appliesJsonPropertyName() {
    User user = new User();
    user.setDisplayName("An");

    JsonNode tree = mapper.valueToTree(user);

    assertTrue(tree.has("display_name"));
    assertFalse(tree.has("displayName"));
}
~~~

Tests should run with the exact ObjectMapper configured by the application, not a custom test mapper that differs from production.

## 20. Common mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Using valueToTree() to parse a JSON String | Confusing a Java String with a JSON source | Use readTree() |
| Casting every result to ObjectNode | Input may be a scalar or array | Receive JsonNode and check isObject()/isArray() |
| Thinking the tree contains every Java field | Ignore, inclusion, and serializers altered output | Check serialization configuration |
| Using valueToTree() to clone objects | Tree does not preserve all runtime state/identity | Use an appropriate copy strategy |
| Converting huge objects to trees and holding them long | Entire JsonNode tree resides in RAM | Use streaming if full tree is unneeded |
| Using valueToTree() to switch between DTOs | Adds an unnecessary tree step | Use convertValue() |
| Calling readTree() on a Java object | Wrong input API | Use valueToTree() |
| Ignoring custom serializers/modules | Tree output differs from expectations | Reuse the configured mapper |
| Treating missing and null identically | Inclusion may omit fields or write NullNode | Check has(), isMissingNode(), isNull() |
| Unchecked overwriting of metadata fields | Field name may already exist | Check for collisions or use an envelope |
| Logging the entire tree | May expose sensitive data | Use safe DTOs and log fields selectively |

## 21. Workflow for using valueToTree()

1. Determine whether the input is a Java value or JSON text.
2. If it is a Java object, Map, collection, or scalar, use valueToTree().
3. If it is a JSON String/InputStream needing parsing, use readTree().
4. Reuse the ObjectMapper with required modules and configuration registered.
5. Receive the result as JsonNode if unsure about the root type.
6. Check isObject(), isArray(), or node type before manipulating.
7. Use ObjectNode/ArrayNode to add, edit, or remove properties when needed.
8. Check for collisions before attaching metadata.
9. Convert back via treeToValue() or convertValue() if a DTO is needed.
10. Do not use tree conversion as a deep clone or schema validation.
11. Set memory limits and choose streaming for large data.
12. Test the actual JSON representation and any affecting annotations/configurations.

## 22. Principles to keep in mind

- valueToTree() converts a Java value to a JsonNode.
- POJO/Map typically produces ObjectNode; List/array produces ArrayNode; scalars produce value nodes.
- Null input produces NullNode, not Java null.
- A String that looks like JSON is still a TextNode; use readTree() to parse JSON content.
- The output reflects serializers, annotations, modules, and mapper configuration.
- Do not assume the tree contains every field or preserves object identity.
- Check node types before casting or editing the tree.
- Use ObjectNode.set()/put()/remove() for intentional edits.
- Use deepCopy() when an independent tree copy is needed.
- Use convertValue() if the goal is another Java type.
- Use the Streaming API when holding the entire payload in memory is unnecessary.
- Do not treat valueToTree() as validation, authorization, or masking.
- Test literal output as well as null, empty, and custom serializer cases.

valueToTree() is a convenient bridge between typed Java models and Jackson's Tree Model. It lets you convert POJOs, Maps, collections, or scalars into a JsonNode according to the application's serialization policy, and then continue manipulating the tree without creating an intermediate JSON String. By clearly distinguishing valueToTree() from readTree() and convertValue(), checking root types, and understanding the impact of mapper configuration and memory limits, applications can handle dynamic payloads cleanly and safely.

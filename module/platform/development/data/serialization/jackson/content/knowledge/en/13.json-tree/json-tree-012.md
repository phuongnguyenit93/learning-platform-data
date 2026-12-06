# Choosing Data Trees When Input Structure Is Not Fixed

Not all JSON has a fixed structure suitable for direct mapping into a single DTO. Some APIs return different fields depending on event type, message brokers carry producer-extensible metadata, webhooks have payloads that vary by version, or part of the data can only be determined after reading a discriminator. In these cases, creating a Java class for every variant can make the model bulky and brittle.

Jackson provides the **tree model** with the base class `JsonNode`. Instead of requiring a fixed Java type upfront, the application reads JSON into a tree of nodes, inspects the actual structure, and then decides how to process each branch. The tree model allows traversing, inspecting, adding, modifying, and removing nodes; once a branch has a clear structure, that branch alone can be converted into a DTO.

Choosing the tree model is appropriate when the JSON structure varies or is only partially known. However, the tree is still held in memory and does not automatically validate business rules. You need to choose among DTO, `Map<String, Object>`, `JsonNode`, and streaming based on schema stability, payload size, and required processing.

## 1. When is the JSON structure not fixed?

A payload can be unfixed in several ways:

- **Optional fields:** different producer versions send different subsets of properties.
- **Extension fields:** an object has a stable core and a group of keys custom-defined per customer or plugin.
- **Varying node types:** a field may be an object in one case, and an array or scalar in another.
- **Event-type-dependent schema:** a `type` key determines the structure of the `data` section.
- **External payloads:** webhooks or messages from partners may add new fields unknown to the application.
- **Partial data needed:** the application only cares about a few fields and does not need to model the entire JSON.

Example of two messages sharing common fields while having different `data` sections:

```json
{
  "eventType": "user.created",
  "eventId": "evt-100",
  "data": {
    "userId": 42,
    "displayName": "An"
  }
}
```

```json
{
  "eventType": "invoice.paid",
  "eventId": "evt-101",
  "data": {
    "invoiceId": "INV-900",
    "amount": 125000.50,
    "currency": "VND",
    "payment": {
      "method": "bank_transfer",
      "reference": "TX-88"
    }
  }
}
```

If there is only one `Event` class with a `data` field of type `Object`, the inner data typically turns into a map and nested types are not clearly represented. If you create a separate DTO for each event type, you need to know the event type before deserializing. The tree model allows reading the common envelope first and then choosing how to handle the `data` branch.

## 2. Options for representing JSON in Jackson

Jackson offers several ways to work with dynamic JSON. No single option fits all cases.

| Representation | Type/API | Strengths | Main limitations |
|---|---|---|---|
| DTO/POJO | Java class, `ObjectMapper` | Static typing, easy checks, validation, and refactoring | Requires a relatively stable schema |
| Map | `Map<String, Object>` | Easy access to dynamic keys, close to JSON object structure | Weak nested typing, requires manual casting and checking |
| Tree model | `JsonNode`, `ObjectNode`, `ArrayNode` | Preserves JSON structure, distinguishes object/array/scalar/null, easy to traverse and edit | Holds entire tree in memory, runtime operations |
| Streaming | `JsonParser`, `JsonGenerator` | Sequential processing, low memory, fits large data | Token control code is more complex |

### 2.1. Use DTOs when the schema is clear

If the API has a stable contract, a DTO is usually the best choice:

```java
public class UserCreatedData {
    private long userId;
    private String displayName;

    // Getter/setter
}

UserCreatedData data =
        mapper.readValue(json, UserCreatedData.class);
```

Static typing provides compiler assistance, good IDE navigation, and Bean Validation on fields. DTOs are also the right place to express required rules, naming, and type conversions.

### 2.2. Use Map when the structure is a simple key/value object

If the payload is just a flat object with dynamic keys, you can read it into a map:

```java
Map<String, Object> attributes = mapper.readValue(
        json,
        new TypeReference<Map<String, Object>>() {}
);
```

This is convenient for simple metadata. However, with nested objects, code must continually check `instanceof Map`, `List`, `Number` and cast. A key can also have different types across messages, causing errors at runtime.

### 2.3. Use JsonNode when inspecting actual structure

The tree model keeps nodes in their exact JSON shape. You can check whether a field is an object, array, text, number, boolean, or null before deciding the next step:

```java
JsonNode root = mapper.readTree(json);

JsonNode data = root.path("data");
if (data.isObject()) {
    // Process object
} else if (data.isArray()) {
    // Process array
} else if (data.isValueNode()) {
    // Process scalar or null
}
```

This approach fits well when an application must adapt to multiple variants while keeping nested structure clear.

## 3. JsonNode and node types

`JsonNode` is the abstract class representing a node in a JSON tree. Jackson provides subclasses corresponding to JSON value forms.

| JSON form | Typical node type | Example |
|---|---|---|
| Object | `ObjectNode` | `{"id":1,"name":"An"}` |
| Array | `ArrayNode` | `[1,2,3]` |
| String | `TextNode` | `"An"` |
| Integer | `IntNode`, `LongNode`, `BigIntegerNode` | `42` |
| Decimal | `DoubleNode`, `DecimalNode` | `12.50` |
| Boolean | `BooleanNode` | `true` |
| JSON null | `NullNode` | `null` |
| Non-existent field when accessed via `path` | `MissingNode` | No corresponding node |

Specific numeric node types depend on the token value, node factory, and Jackson configuration. If numeric precision is a critical requirement, do not rely solely on `JsonNode` class names; inspect how the parser builds nodes and read numbers using the appropriate precision API.

### 3.1. Reading JSON into a tree

Simplest way:

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode root = mapper.readTree(json);
```

`readTree` can read from `String`, `byte[]`, `InputStream`, `Reader`, and sources supported by the mapper. The result is the root node of the tree.

For a JSON object, the root is usually an `ObjectNode`; for a JSON array, the root is an `ArrayNode`; for a JSON scalar, the root can be a value node.

Do not assume root is always an object. If the API may return an array or scalar, check before calling object-specific operations:

```java
if (root == null || root.isNull()) {
    throw new IllegalArgumentException("JSON root has no value");
}

if (!root.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}
```

### 3.2. Distinguishing object, array, and scalar

Some methods for checking node shape:

```java
root.isObject();
root.isArray();
root.isTextual();
root.isNumber();
root.isBoolean();
root.isNull();
root.isValueNode();
root.isContainerNode();
```

- `isContainerNode()` returns true for objects and arrays.
- `isValueNode()` identifies value nodes such as string, number, boolean, and null.
- `isNumber()` indicates the node is numeric; further numeric checks are needed if integers and decimals must be handled differently.

For example:

```java
if (root.isObject()) {
    JsonNode type = root.get("eventType");
    // Read envelope object
} else if (root.isArray()) {
    // Iterate through elements
} else {
    // Handle scalar root per contract
}
```

## 4. Accessing fields and the difference between missing and null

A key aspect of the tree model is distinguishing a non-existent key from an existing key carrying JSON null.

Consider two JSON documents:

```json
{
  "name": "An"
}
```

```json
{
  "name": "An",
  "phone": null
}
```

In the first JSON, the `phone` field is missing. In the second JSON, the `phone` field is present and its value is null. These two states can have different business meanings, especially in partial update APIs.

### 4.1. get() and path()

`get(String)` returns Java `null` if the field does not exist. If the field exists with JSON null, it returns `NullNode`.

```java
JsonNode phone = root.get("phone");

if (phone == null) {
    // Field does not exist
} else if (phone.isNull()) {
    // Field is present and carries JSON null
} else {
    // Has a value
}
```

`path(String)` does not return Java null when a field does not exist; it returns `MissingNode`:

```java
JsonNode phone = root.path("phone");

if (phone.isMissingNode()) {
    // Field does not exist
} else if (phone.isNull()) {
    // Field is present and carries JSON null
} else {
    // Has a value
}
```

`path()` is useful when traversing multi-level paths because you can continue calling `path()` on a missing node without raising a NullPointerException:

```java
String city = root
        .path("customer")
        .path("address")
        .path("city")
        .asText("");
```

However, if you need to distinguish missing from null, do not just extract the value with `asText("")`; check the node first.

### 4.2. has(), hasNonNull(), and isMissingNode()

Commonly used methods:

```java
root.has("phone");
root.hasNonNull("phone");
root.path("phone").isMissingNode();
root.path("phone").isNull();
```

| JSON | `has("phone")` | `hasNonNull("phone")` | `path("phone").isMissingNode()` | `path("phone").isNull()` |
|---|---:|---:|---:|---:|
| `{}` | false | false | true | false |
| `{"phone":null}` | true | false | false | true |
| `{"phone":"123"}` | true | true | false | false |

Use `has()` when you only need to know whether the key appears. Use `hasNonNull()` when you need to know whether the key has a non-null value. Use `isMissingNode()` to check the result of accessing with `path()`.

### 4.3. Default values of asText/asInt/asLong

Methods like `asText()`, `asInt()`, and `asLong()` can return default values when a node cannot be converted. For example:

```java
int quantity = root.path("quantity").asInt(0);
```

This code is convenient when the contract allows missing or wrong-type values to be treated as 0. However, if `quantity` is a required field, this approach can mask data errors. It is better to check explicitly:

```java
JsonNode quantityNode = root.get("quantity");

if (quantityNode == null || !quantityNode.isIntegralNumber()
        || !quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException(
            "quantity must be a valid integer in int range"
    );
}

int quantity = quantityNode.intValue();
```

For large integers, use `bigIntegerValue()`; for exact decimals, use `decimalValue()` after ensuring the node is created and stored with the desired precision.

## 5. Traversing objects and arrays

### 5.1. Traversing object fields

You can iterate over each pair of field name and node:

```java
Iterator<Map.Entry<String, JsonNode>> fields = root.fields();

while (fields.hasNext()) {
    Map.Entry<String, JsonNode> entry = fields.next();

    String fieldName = entry.getKey();
    JsonNode value = entry.getValue();

    System.out.println(fieldName + " -> " + value);
}
```

Or use an enhanced for loop:

```java
for (Map.Entry<String, JsonNode> entry : root.properties()) {
    // The properties() API is available on newer Jackson versions;
    // fields() is more broadly compatible across Jackson 2.x.
}
```

In code needing compatibility across many Jackson 2.x versions, `fields()` is a familiar choice. Only call `fields()` when the node is an object; if the node is an array or scalar, check its shape first.

### 5.2. Traversing array elements

```java
JsonNode items = root.path("items");

if (items.isArray()) {
    for (JsonNode item : items) {
        System.out.println(item.path("id").asText());
    }
}
```

You can access by index:

```java
JsonNode first = items.get(0);
```

If the index does not exist, `get(index)` returns Java null. Use `path(index)` if you want `MissingNode` to check in a uniform way.

### 5.3. Recursively traversing the JSON tree

When nesting structure is unknown upfront, you can write a recursive function to visit every node:

```java
void visit(JsonNode node, String path) {
    if (node.isObject()) {
        Iterator<Map.Entry<String, JsonNode>> fields = node.fields();

        while (fields.hasNext()) {
            Map.Entry<String, JsonNode> field = fields.next();
            visit(field.getValue(), path + "/" + field.getKey());
        }
    } else if (node.isArray()) {
        for (int i = 0; i < node.size(); i++) {
            visit(node.get(i), path + "/" + i);
        }
    } else {
        System.out.println(path + " = " + node);
    }
}
```

This forms the foundation for structured logging tools, field filtering, generic data checks, or payload transformation. For untrusted data, limit nesting depth and node size to avoid overly deep recursion or resource exhaustion.

## 6. Accessing by JSON Pointer

When you need to fetch a deep branch, you can use JSON Pointer with `at()`:

```java
JsonNode city = root.at("/customer/address/city");
JsonNode firstItem = root.at("/items/0");
```

JSON Pointer starts with `/` and separates each token with `/`. Special characters in key names are escaped according to JSON Pointer rules: `~1` represents `/`, `~0` represents `~`.

Example key containing a slash:

```json
{
  "metadata": {
    "source/name": "partner-a"
  }
}
```

Corresponding pointer:

```java
JsonNode source = root.at("/metadata/source~1name");
```

If the path does not exist, `at()` returns `MissingNode`, not Java null. You can check:

```java
JsonNode value = root.at("/customer/address/city");

if (value.isMissingNode()) {
    // Path does not exist
}
```

JSON Pointer is useful when paths are configured externally or when reading a deep branch without writing long `path()` chains.

## 7. Handling common envelopes and dynamic payloads

A common pattern is an envelope with shared fields and a payload that depends on event type.

```json
{
  "eventType": "user.created",
  "eventId": "evt-100",
  "occurredAt": "2025-01-01T00:00:00Z",
  "data": {
    "userId": 42,
    "displayName": "An"
  }
}
```

You can read the whole tree, extract common metadata, and then convert `data` alone into the corresponding DTO:

```java
JsonNode root = mapper.readTree(json);

String eventType = root.path("eventType").asText(null);
String eventId = root.path("eventId").asText(null);
JsonNode dataNode = root.path("data");

if (eventType == null || dataNode.isMissingNode() || dataNode.isNull()) {
    throw new IllegalArgumentException("Event is missing eventType or data");
}

switch (eventType) {
    case "user.created" -> {
        UserCreatedData data =
                mapper.treeToValue(dataNode, UserCreatedData.class);
        handleUserCreated(eventId, data);
    }
    case "invoice.paid" -> {
        InvoicePaidData data =
                mapper.treeToValue(dataNode, InvoicePaidData.class);
        handleInvoicePaid(eventId, data);
    }
    default -> handleUnknownEvent(eventType, eventId, dataNode);
}
```

Benefits of this approach:

- The envelope is processed once.
- Each payload type only needs a DTO when its schema is known.
- New event types can be stored, forwarded, or ignored by policy without modifying the entire model.
- The application can inspect the discriminator before choosing the target type.

Do not resolve payload classes from arbitrary class names supplied in JSON. Use an explicit allowlist such as a switch or controlled registry to prevent external data from deciding which Java classes get instantiated.

## 8. Combining fixed parts with dynamic parts

Not the entire payload has to use the tree model. A balanced option is using DTOs for stable parts and `JsonNode` or `Map` for extensible parts.

### 8.1. DTO with a JsonNode extension

```java
public class PartnerMessage {
    private String partnerId;
    private String messageType;
    private JsonNode attributes;

    // Getter/setter
}
```

Jackson maps the first two fields to static types, while `attributes` keeps the dynamic JSON tree intact.

This fits well when the envelope is stable while the extension schema is defined per partner.

### 8.2. Using @JsonAnySetter to collect unknown fields

If extension fields sit at the same level as fixed fields, you can use `@JsonAnySetter`:

```java
public class PartnerMessage {
    private String partnerId;
    private final Map<String, JsonNode> extra = new LinkedHashMap<>();

    public String getPartnerId() {
        return partnerId;
    }

    public void setPartnerId(String partnerId) {
        this.partnerId = partnerId;
    }

    @JsonAnySetter
    public void addExtra(String name, JsonNode value) {
        extra.put(name, value);
    }

    public Map<String, JsonNode> getExtra() {
        return extra;
    }
}
```

Known properties are assigned to their corresponding fields; remaining properties are routed into the `extra` map. Using `JsonNode` as the value type preserves nested structures better than `Object` if the application needs to keep traversing or converting nodes.

### 8.3. Preserving unknown fields when round-tripping is needed

If an application reads a message, edits a few known fields, and writes it back, the tree model preserves unknown fields that a pure DTO might drop:

```java
ObjectNode root = (ObjectNode) mapper.readTree(json);

root.put("processed", true);
root.put("processedAt", Instant.now().toString());

String output = mapper.writeValueAsString(root);
```

Because the original tree still contains the other fields, they are retained upon re-serialization, except for fields the application actively removes or modifies.

If using DTOs, you can store unknown fields via `@JsonAnySetter` and re-emit them via `@JsonAnyGetter`, or retain a dedicated extension node.

## 9. Converting a JsonNode branch into a POJO

The tree model does not force an application to stay in node form forever. Once a structure is recognized, you can convert a branch into a DTO.

### 9.1. treeToValue()

```java
JsonNode customerNode = root.path("customer");

Customer customer = mapper.treeToValue(
        customerNode,
        Customer.class
);
```

`treeToValue()` interprets the node as the target type and throws a mapping error if the structure is incompatible.

### 9.2. convertValue()

`convertValue()` converts between objects and other types through the internal databinding mechanism:

```java
Customer customer = mapper.convertValue(
        root.path("customer"),
        Customer.class
);
```

You can use it to convert maps to DTOs, DTOs to maps, or nodes to target types. It is convenient for in-memory conversions, though it should not be treated identically to serializing JSON to a string and re-parsing it. Differences in custom serializers/deserializers or special types can affect the outcome.

### 9.3. valueToTree()

In the reverse direction, convert a Java object into a JSON tree:

```java
Customer customer = loadCustomer();

JsonNode customerTree = mapper.valueToTree(customer);
```

Then you can inspect or attach it to another object:

```java
ObjectNode envelope = mapper.createObjectNode();
envelope.put("eventType", "customer.snapshot");
envelope.set("data", customerTree);
```

### 9.4. Validating before converting

Do not call `treeToValue()` on a missing or null node if the contract requires an object:

```java
JsonNode data = root.path("data");

if (data.isMissingNode() || data.isNull() || !data.isObject()) {
    throw new IllegalArgumentException("data must be a JSON object");
}

UserCreatedData eventData =
        mapper.treeToValue(data, UserCreatedData.class);
```

Checking the node shape beforehand ensures errors are reported right at the data boundary instead of surfacing obscure conversion errors deeper down.

## 10. Creating and editing a JSON tree

Jackson allows creating nodes without parsing a JSON string.

### 10.1. Creating ObjectNode and ArrayNode

```java
ObjectNode root = mapper.createObjectNode();

root.put("eventType", "user.created");
root.put("eventId", "evt-200");
root.put("active", true);
root.putNull("optionalNote");

ArrayNode roles = root.putArray("roles");
roles.add("reader");
roles.add("admin");
```

`put()` methods create scalar properties; `putNull()` writes JSON null; `putArray()` creates an array and returns the node to add elements.

### 10.2. Adding nested nodes

```java
ObjectNode customer = root.putObject("customer");
customer.put("id", 42);
customer.put("name", "An");

ObjectNode address = customer.putObject("address");
address.put("city", "Ho Chi Minh City");
address.put("country", "VN");
```

The result is nested objects. No manual bracket concatenation or string escaping is needed.

### 10.3. Modifying, replacing, and removing fields

```java
ObjectNode object = (ObjectNode) mapper.readTree(json);

object.put("status", "processed");
object.put("attempt", 2);
object.remove("temporaryToken");
```

To replace a node with another node:

```java
object.set("metadata", mapper.createObjectNode()
        .put("source", "batch-import"));
```

`set()` takes a node; `put()` is suitable for scalar values such as string, boolean, and number.

### 10.4. Copying nodes before editing

A node can be attached to another tree. If you need to edit a copy without affecting the source tree, use `deepCopy()`:

```java
ObjectNode original = (ObjectNode) mapper.readTree(json);
ObjectNode copy = original.deepCopy();

copy.put("status", "reviewed");
```

If you merely attach the same node to two structures, both variables can reference the same object node. Use deep copy when two independent trees are required.

## 11. Handling data types and unexpected values

Dynamic structure means the application must check node types before reading.

### 11.1. Do not coerce based only on field name

For example, an API usually sends `quantity` as a number, but a buggy producer sends a string:

```json
{
  "quantity": "ten"
}
```

Do not blindly call `asInt()` and accept 0 when it fails to convert. Check:

```java
JsonNode quantity = root.path("quantity");

if (!quantity.isIntegralNumber() || !quantity.canConvertToInt()) {
    throw new IllegalArgumentException("quantity must be a valid integer");
}

int value = quantity.intValue();
```

If both JSON integers and numeric strings are accepted, define explicit conversion rules and raise an error when the string is invalid.

### 11.2. Preserving large integers

With integer nodes:

```java
JsonNode idNode = root.path("id");

if (!idNode.isIntegralNumber()) {
    throw new IllegalArgumentException("id must be an integer");
}

BigInteger id = idNode.bigIntegerValue();
```

If you need to guarantee the value lies within the `long` range, verify before calling `longValueExact()` on BigInteger:

```java
long idAsLong = id.longValueExact();
```

If a node was created as a floating-point type, digits lost due to rounding cannot be recovered. When exact large integers are needed, read directly into `BigInteger` or ensure the tree model constructs exact integer nodes.

### 11.3. Decimals and BigDecimal

For monetary or decimal fields requiring precision:

```java
JsonNode amountNode = root.path("amount");

if (!amountNode.isNumber()) {
    throw new IllegalArgumentException("amount must be a number");
}

BigDecimal amount = amountNode.decimalValue();
```

Remember that `decimalValue()` converts the current node to BigDecimal; if the node was previously stored as a double, double precision errors may already exist. If exact decimal tokens must be preserved, configure node creation appropriately for your Jackson version or deserialize the property directly into `BigDecimal`.

### 11.4. Do not conflate null, empty, and missing

The following three values differ:

- Field does not exist: `MissingNode` when using `path()`.
- Field exists with JSON null: `NullNode`.
- Field exists with empty string: `TextNode("")`.

A PATCH API may define missing as no change, null as clear, and empty string as setting an empty value. Preserve this distinction in processing logic.

## 12. JsonNode and JSON Pointer in flexible schema validation

When structure is not fixed, you can define paths of interest instead of writing a massive DTO.

Example mapping configuration:

```java
List<String> requiredPaths = List.of(
        "/eventId",
        "/data/customer/id"
);

for (String pointer : requiredPaths) {
    JsonNode value = root.at(pointer);

    if (value.isMissingNode() || value.isNull()) {
        throw new IllegalArgumentException(
                "Missing required data at " + pointer
        );
    }
}
```

Then validate each node's type:

```java
JsonNode eventId = root.at("/eventId");
if (!eventId.isTextual() || eventId.textValue().isBlank()) {
    throw new IllegalArgumentException("eventId must be a non-empty string");
}
```

This approach can be useful when building a generic payload validator. However, it does not replace a JSON Schema validator when complex schema rules such as union types, patterns, numeric bounds, array structures, or schema references are required. The tree model only provides the structure for the application to inspect.

## 13. Choosing tree model or streaming for large payloads

The tree model must allocate nodes for the entire JSON. For small and medium payloads, the convenience is usually worthwhile. For files of hundreds of megabytes or streams containing millions of records, holding the entire tree can consume a lot of heap.

Tree model example:

```java
JsonNode root = mapper.readTree(inputStream);
// Entire tree is held in memory
process(root);
```

If you only need to process each element in an array, streaming can be more appropriate:

```java
try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        JsonNode item = mapper.readTree(parser);
        process(item);
    }
}
```

This example reads one object at a time into a tree node, processes it, and releases the reference before reading the next element. Thus, the application only retains one element's tree instead of the whole array. If each element's structure is stable, you can bind directly:

```java
try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected array");
    }

    while (parser.nextToken() == JsonToken.START_OBJECT) {
        EventRecord record = mapper.readValue(parser, EventRecord.class);
        process(record);
    }
}
```

| Criterion | Full tree model | Partial streaming |
|---|---|---|
| Schema | Can vary heavily | Can vary, though tokens must be handled manually or small trees created |
| Memory | Proportional to entire tree | Can be bounded to the part currently being processed |
| Backtracking/multiple lookups | Convenient | Harder because stream advances forward |
| Structural editing | Easy | Must write corresponding tokens |
| Code | Usually short and intuitive | More parser/generator state management |
| Best suited for | Moderate payloads needing inspection/editing | Large files, continuous streams, sequential processing |

A middle-ground option is streaming the envelope and only building a tree for the payload branch that needs processing. This balances flexibility and memory.

## 14. Safety when processing dynamic JSON

Flexible payloads do not mean arbitrary payloads should be permitted. Several important principles:

- **Limit input size:** do not read unbounded trees from external sources.
- **Limit depth and token sizes:** configure parser constraints according to your Jackson version.
- **Do not instantiate arbitrary classes from data:** use a discriminator and an allowlisted subtype registry.
- **Check node types before casting:** avoid default values masking invalid data.
- **Validate critical fields:** the tree model does not automatically enforce required fields or value ranges.
- **Do not log full sensitive payloads:** trees may contain tokens, personal information, or payment data.
- **Keep compatibility rules clear:** decide whether unknown fields are kept, ignored, stored, or rejected.

If using the tree model to forward a payload you do not fully understand, be careful when writing it back: the application could inadvertently re-emit internal fields or sensitive information. Filter fields using an allowlist if the payload crosses into another trust boundary.

## 15. Comprehensive example: webhook with varying schema

Suppose a webhook sends a common envelope, while `payload` varies by event type and may contain extension fields:

```json
{
  "id": "wh-300",
  "type": "order.shipped",
  "payload": {
    "orderId": "ORD-900",
    "carrier": "VNPost",
    "tracking": {
      "code": "TRK-123",
      "url": "https://example.test/track/TRK-123"
    },
    "partnerData": {
      "warehouse": "HCM-1",
      "route": ["HCM", "BD"]
    }
  }
}
```

You can read the envelope and convert the known payload part into a DTO:

```java
public class OrderShippedData {
    private String orderId;
    private String carrier;
    private Tracking tracking;

    // Getter/setter
}

public class Tracking {
    private String code;
    private String url;

    // Getter/setter
}
```

Processing:

```java
JsonNode root = mapper.readTree(webhookBody);

String id = requireText(root, "id");
String type = requireText(root, "type");
JsonNode payload = root.path("payload");

if (!payload.isObject()) {
    throw new IllegalArgumentException("payload must be an object");
}

switch (type) {
    case "order.shipped" -> {
        OrderShippedData data =
                mapper.treeToValue(payload, OrderShippedData.class);

        JsonNode partnerData = payload.path("partnerData");
        storePartnerMetadata(id, partnerData);

        handleShipped(data);
    }
    default -> storeUnknownWebhook(id, type, payload);
}
```

Helper to read required text fields:

```java
private static String requireText(JsonNode object, String field) {
    JsonNode node = object.path(field);

    if (!node.isTextual() || node.textValue().isBlank()) {
        throw new IllegalArgumentException(
                field + " must be a non-empty string"
        );
    }

    return node.textValue();
}
```

Here:

- The envelope is validated with the tree model.
- The `payload` section of a known event is converted into a DTO.
- The schema-less `partnerData` section is retained as a JsonNode.
- Unsupported event types can be stored or handled under an unknown-event policy.

This combination keeps core business data statically typed while keeping extensible data in tree form.

## 16. How to decide in practice

When receiving JSON whose full structure is unknown, you can follow this sequence:

1. **Check root shape:** object, array, or scalar?
2. **Locate stable parts:** envelope, discriminator, ID, timestamp, or required fields.
3. **Identify dynamic branches:** extension fields, custom objects, or event-type-dependent payloads.
4. **Choose representation:** DTO for stable parts, JsonNode for branches needing inspection; Map only fits simple key/value objects.
5. **Distinguish missing and null:** determine the meaning of absent keys, null keys, and empty values.
6. **Check types before reading:** do not let `asInt()` or `asText()` mask invalid tokens.
7. **Convert known branches to DTOs:** use `treeToValue()` once the schema is recognized.
8. **Intentionally keep or strip unknown fields:** especially when forwarding payloads to another system.
9. **Consider memory:** if the document is large, stream everything or combine streaming with per-part trees.
10. **Validate and test variants:** test old payloads, new payloads, missing fields, null, wrong types, and unsupported events.

## 17. Conclusion

Jackson's tree model is well suited when JSON structure is not fixed or only part of the payload is known beforehand. `JsonNode` preserves object, array, and scalar shapes so the application can inspect them before processing; `ObjectNode` and `ArrayNode` allow creating and editing data; `treeToValue()` converts a known branch into a DTO.

Use DTOs for stable contracts, Maps for simple key/value objects, the tree model for dynamic structures needing inspection or transformation, and streaming for large payloads needing sequential processing. Always distinguish missing fields from null fields, check node types before converting, and validate data according to business rules. Combining fixed parts with dynamic parts generally keeps code both strongly typed and adaptable to evolving schemas.

## References

- [Jackson Databind — Tree Model](https://github.com/FasterXML/jackson-databind)
- [Jackson Databind — JsonNode API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/JsonNode.html)
- [Jackson Databind — ObjectNode API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/node/ObjectNode.html)
- [Jackson Databind — ObjectMapper API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)

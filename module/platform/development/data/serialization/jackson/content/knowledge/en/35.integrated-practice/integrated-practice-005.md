# Reading Extensible Data with the JSON Tree Model and Preserving Unknown Fields

A system frequently has to read JSON produced by multiple producer versions. A new producer may add fields that the current consumer does not yet recognize. If the consumer rejects every unknown field, adding an optional property can break the integration. If the consumer silently discards unknown fields, the application can read the message yet lose data when re-serializing or forwarding that message.

Jackson provides two useful mechanisms for this scenario:

- **JSON Tree Model** with `JsonNode`, `ObjectNode`, and `ArrayNode` to flexibly read, inspect, modify, and transform JSON structures.
- **Unknown-property handling** with `@JsonAnySetter`, `@JsonAnyGetter`, or unknown-field ignore policies to decide how unrecognized data is processed.

Choosing the right mechanism depends on the goal. If you need to inspect a few dynamic fields, the tree model is usually clearer. If most of the payload has a fixed schema yet new fields must be preserved, you can bind to a DTO and capture extensions with `@JsonAnySetter`. If you only need to accept payloads with unknown fields and never re-emit them, ignoring unknown properties may suffice.

It is important to distinguish **reading data**, **preserving unrecognized data**, and **preserving exact raw JSON text**. These are three different requirements.

## 1. Why Do Unrecognized Fields Appear?

Suppose a consumer has the DTO:

~~~java
public record CustomerEvent(
        String customerId,
        String eventType
) {}
~~~

The consumer receives JSON:

~~~json
{
  "customerId": "CUS-100",
  "eventType": "CustomerUpdated",
  "preferredLanguage": "vi",
  "marketingConsent": true
}
~~~

`preferredLanguage` and `marketingConsent` are not yet in the current DTO. They can appear because:

- The producer deployed a new version before the consumer did.
- A partner system sends additional metadata.
- Events carry extension fields depending on business type.
- An API gateway or middleware adds properties.
- Payloads are stored long-term while schemas evolve over time.
- A message carries information only relevant to certain consumers.

A consumer can pick one of three policies:

| Policy | Outcome | When Suitable |
|---|---|---|
| Strict | Rejects unknown fields | Commands/requests requiring strict schemas |
| Ignore | Discards unknown fields | Consumer only needs known fields and never round-trips |
| Preserve | Retains unknown fields for re-serialization/forwarding | Event consumers, proxies, integration hubs, extensible data |

No single policy fits every endpoint. Decide based on the contract and the consequences of dropping new fields.

## 2. What Is Jackson's JSON Tree?

The Tree Model represents JSON as a tree of nodes. Each node represents an object, array, or scalar value:

~~~text
ObjectNode
  |
  +-- "customerId"      -> TextNode
  |
  +-- "eventType"       -> TextNode
  |
  +-- "metadata"        -> ObjectNode
  |                         |
  |                         +-- "source" -> TextNode
  |                         +-- "priority" -> IntNode
  |
  +-- "tags"            -> ArrayNode
                            |
                            +-- TextNode
                            +-- TextNode
~~~

Common node types:

| Type | Represents |
|---|---|
| `ObjectNode` | JSON object containing properties |
| `ArrayNode` | JSON array containing elements |
| `TextNode` | JSON string |
| `IntNode`, `LongNode`, `BigIntegerNode` | JSON integer |
| `DecimalNode`, `DoubleNode` | JSON number with fractional part |
| `BooleanNode` | JSON true/false |
| `NullNode` | JSON null |
| `MissingNode` | Result of accessing a non-existent property via APIs like `path()` |

`JsonNode` is the base type for reading and accessing nodes. `ObjectNode` and `ArrayNode` are structurally mutable containers. Scalar nodes are typically used as immutable values.

## 3. Reading JSON into a `JsonNode`

Use `ObjectMapper.readTree()` to parse JSON into a tree:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = """
        {
          "customerId": "CUS-100",
          "eventType": "CustomerUpdated",
          "marketingConsent": true
        }
        """;

JsonNode root = mapper.readTree(json);
~~~

Accessing fields:

~~~java
String customerId = root.path("customerId").asText();
String eventType = root.path("eventType").asText();
boolean consent = root.path("marketingConsent").asBoolean();
~~~

`path()` returns `MissingNode` when a property does not exist, so you can chain `isMissingNode()` without checking for Java `null` first.

If you are certain the root must be an object, check the node type:

~~~java
if (!root.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}

ObjectNode object = (ObjectNode) root;
~~~

Never cast a JSON array or scalar directly to `ObjectNode`. Payloads with the wrong root shape must be handled as contract errors.

## 4. Differences Between `get()`, `path()`, `has()`, and `hasNonNull()`

Property access APIs have different semantics:

~~~java
JsonNode root = mapper.readTree("""
        {
          "name": "An",
          "nickname": null
        }
        """);
~~~

| API | Property Present with Value | Property with Explicit Null | Property Missing |
|---|---|---|---|
| `get(name)` | Returns node | Returns `NullNode` | Returns Java `null` |
| `path(name)` | Returns node | Returns `NullNode` | Returns `MissingNode` |
| `has(name)` | `true` | `true` | `false` |
| `hasNonNull(name)` | `true` | `false` | `false` |

Example:

~~~java
assertTrue(root.has("name"));
assertTrue(root.has("nickname"));
assertFalse(root.hasNonNull("nickname"));
assertFalse(root.has("age"));

assertTrue(root.path("age").isMissingNode());
assertTrue(root.path("nickname").isNull());
~~~

When distinguishing missing from explicit null, do not use `asText()` or `asInt()` alone as a presence check. Those conversion methods can return default values and make both states look identical.

Explicit check example:

~~~java
JsonNode nickname = root.get("nickname");

if (nickname == null) {
    // Property absent.
} else if (nickname.isNull()) {
    // Property present with JSON null.
} else {
    // Property has a concrete value.
}
~~~

## 5. Reading Dynamic Fields Without a DTO for the Entire Payload

The tree model works well when only some fields need processing:

~~~java
JsonNode root = mapper.readTree(json);

String eventType = root.path("eventType").asText();
JsonNode metadata = root.path("metadata");

if (metadata.isObject()) {
    String source = metadata.path("source").asText("unknown");
    int priority = metadata.path("priority").asInt(0);
    process(eventType, source, priority);
}
~~~

The advantage is that consumers do not have to define a DTO for every property. Producers can add fields while logic that does not use them continues reading cleanly.

However, the tree model does not automatically validate contracts. The application must still verify:

- Whether root is an object.
- Whether required fields exist.
- Whether fields have the right node types.
- Whether numbers are within range.
- Whether arrays stay within permitted element counts.
- Whether nested objects have required structures.

`asInt()` can return a default when a node cannot be converted under the used overload. If precise error reporting is required, check `isIntegralNumber()` or `canConvertToInt()` before extracting the value.

## 6. Checking Node Types Before Converting

Do not assume a field always has the expected type:

~~~java
JsonNode quantityNode = root.get("quantity");

if (quantityNode == null || !quantityNode.isIntegralNumber()) {
    throw new IllegalArgumentException(
            "quantity must be an integer"
    );
}

if (!quantityNode.canConvertToInt()) {
    throw new IllegalArgumentException(
            "quantity is outside the supported integer range"
    );
}

int quantity = quantityNode.intValue();
~~~

For strings:

~~~java
JsonNode nameNode = root.get("name");

if (nameNode == null || !nameNode.isTextual()) {
    throw new IllegalArgumentException("name must be a string");
}

String name = nameNode.textValue();
~~~

For booleans:

~~~java
JsonNode enabledNode = root.get("enabled");

if (enabledNode == null || !enabledNode.isBoolean()) {
    throw new IllegalArgumentException("enabled must be boolean");
}

boolean enabled = enabledNode.booleanValue();
~~~

Checking types before converting helps distinguish schema-invalid payloads from default values. This is critical in APIs receiving external data.

## 7. Traversing Objects and Arrays

Unknown fields can be iterated using `fields()`:

~~~java
ObjectNode object = (ObjectNode) root;

Iterator<Map.Entry<String, JsonNode>> fields = object.fields();

while (fields.hasNext()) {
    Map.Entry<String, JsonNode> field = fields.next();

    String name = field.getKey();
    JsonNode value = field.getValue();

    processExtension(name, value);
}
~~~

Traverse arrays using `elements()` or a loop:

~~~java
JsonNode tags = root.path("tags");

if (tags.isArray()) {
    for (JsonNode tag : tags) {
        if (tag.isTextual()) {
            processTag(tag.textValue());
        }
    }
}
~~~

If a field can be either an array or a scalar in real data, do not assume one silently. Specify the contract or support each shape explicitly.

## 8. Accessing Nested Structures

Multiple levels can be traversed using `path()`:

~~~java
String city = root
        .path("customer")
        .path("address")
        .path("city")
        .asText();
~~~

This avoids `NullPointerException` when an intermediate level is missing. However, for required fields, check `MissingNode` and node type instead of accepting an empty string/default:

~~~java
JsonNode cityNode = root.path("customer")
        .path("address")
        .path("city");

if (!cityNode.isTextual()) {
    throw new IllegalArgumentException(
            "customer.address.city must be a string"
    );
}
~~~

A deeply nested missing path does not automatically imply valid data. `path()` provides safe traversal; validation remains the application's responsibility.

## 9. Converting Part of a JSON Tree into a DTO

You do not have to process the entire payload as a tree. You can read the root tree and convert known parts into DTOs with `treeToValue()`:

~~~java
public record CustomerData(
        String customerId,
        String displayName
) {}

JsonNode root = mapper.readTree(json);
JsonNode customerNode = root.path("customer");

CustomerData customer = mapper.treeToValue(
        customerNode,
        CustomerData.class
);
~~~

This is useful when an envelope holds dynamic metadata while the business payload has a stable schema:

~~~json
{
  "eventId": "EVT-900",
  "schemaVersion": 2,
  "metadata": {
    "source": "mobile",
    "traceId": "trace-123"
  },
  "customer": {
    "customerId": "CUS-100",
    "displayName": "Nguyen An"
  }
}
~~~

You can bind the envelope or individual parts independently. Check the node before converting; if `customer` is missing or not an object, raise a clear contract error.

## 10. Converting a DTO into a JSON Tree with `valueToTree()`

The reverse direction uses `valueToTree()`:

~~~java
CustomerData customer = new CustomerData(
        "CUS-100",
        "Nguyen An"
);

JsonNode tree = mapper.valueToTree(customer);
~~~

Metadata can be added to an object tree:

~~~java
ObjectNode root = mapper.createObjectNode();

root.put("eventId", "EVT-900");
root.put("schemaVersion", 2);
root.set("customer", mapper.valueToTree(customer));
~~~

`valueToTree()` uses the mapper's serializer mechanisms to build the node tree. Therefore, annotations, naming strategies, and custom serializers can affect the output. It is not a field-reflection copy independent of Jackson configuration.

If you need to verify exact JSON output, test trees built with the production mapper or assert the JSON string at the contract level.

## 11. Differences Between `readTree()`, `treeToValue()`, `valueToTree()`, and `convertValue()`

| API | Input | Output | Purpose |
|---|---|---|---|
| `readTree(json)` | JSON text/bytes/stream | `JsonNode` | Parse JSON into a tree |
| `treeToValue(node, Type.class)` | JSON tree | Java object | Bind a tree to a target type |
| `valueToTree(value)` | Java object | `JsonNode` | Build a tree via serializer |
| `convertValue(value, Type.class)` | Java value or tree | Java target type | Convert types inside databind |

`readTree()` actually parses a JSON document. `convertValue()` must not be used as a way to parse a Java `String` containing JSON; that `String` is treated as a string value to convert, not a JSON document to parse.

Correct example:

~~~java
JsonNode tree = mapper.readTree(json);
CustomerData customer = mapper.treeToValue(tree, CustomerData.class);
~~~

Another example:

~~~java
CustomerData customer = mapper.convertValue(
        sourceMap,
        CustomerData.class
);
~~~

Pick the API matching the nature of the input data. If the input is a JSON document, parse with `readTree()` or `readValue()`.

## 12. Ignoring Unrecognized Fields with `@JsonIgnoreProperties`

If the consumer only needs known fields and accepts losing extensions, you can use:

~~~java
@JsonIgnoreProperties(ignoreUnknown = true)
public record CustomerEvent(
        String customerId,
        String eventType
) {}
~~~

With JSON:

~~~json
{
  "customerId": "CUS-100",
  "eventType": "CustomerUpdated",
  "futureFlag": true
}
~~~

Jackson can bind the two known fields and discard `futureFlag`.

This feature can also be configured on the mapper:

~~~java
mapper.disable(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
);
~~~

The annotation applies per class; the mapper feature has broader scope. Consider the impact range before changing it.

**Ignoring is not preserving.** Once deserialized into a DTO lacking the property or an extension map, `futureFlag` is lost. If that DTO is serialized again, the field will not reappear.

## 13. Capturing Unknown Fields with `@JsonAnySetter`

If unrecognized fields must be preserved, use `@JsonAnySetter` to receive property names and node values:

~~~java
public class CustomerEvent {
    private String customerId;
    private String eventType;

    private final Map<String, JsonNode> extensions =
            new LinkedHashMap<>();

    public String getCustomerId() {
        return customerId;
    }

    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    public Map<String, JsonNode> getExtensions() {
        return extensions;
    }
}
~~~

When Jackson encounters a property not mapped to any known property, `addExtension()` receives its name and value.

JSON:

~~~json
{
  "customerId": "CUS-100",
  "eventType": "CustomerUpdated",
  "preferredLanguage": "vi",
  "marketingConsent": true,
  "futureMetadata": {
    "sourceVersion": 5,
    "labels": ["vip", "mobile"]
  }
}
~~~

After deserialization, the `extensions` map can contain:

- `preferredLanguage` as `TextNode`.
- `marketingConsent` as `BooleanNode`.
- `futureMetadata` as `ObjectNode` with nested structure.

Using `JsonNode` preserves the extension's JSON structure and types. Using `Map<String, Object>` makes Jackson create generic Java types such as `Map`, `List`, `String`, `Boolean`, and `Number`; this stays flexible but requires care with numeric types and downstream conversions.

## 14. Re-Emitting Extensions with `@JsonAnyGetter`

`@JsonAnySetter` captures fields; `@JsonAnyGetter` writes the map back out as JSON properties at the object level:

~~~java
@JsonAnyGetter
public Map<String, JsonNode> anyProperties() {
    return extensions;
}
~~~

This method can be added to the class from the previous section. During serialization, entries in `extensions` are written as properties at the same level as `customerId` and `eventType`.

Round-trip:

~~~java
CustomerEvent event = mapper.readValue(json, CustomerEvent.class);

String output = mapper.writeValueAsString(event);
JsonNode restoredTree = mapper.readTree(output);
~~~

Testing extension fields:

~~~java
assertEquals("vi", restoredTree.path("preferredLanguage").asText());
assertTrue(restoredTree.path("marketingConsent").asBoolean());
assertEquals(
        5,
        restoredTree.path("futureMetadata")
                .path("sourceVersion")
                .asInt()
);
~~~

This is useful for forward-compatible events or services acting as intermediaries.

## 15. `@JsonAnySetter` and `@JsonAnyGetter` Do Not Preserve Raw JSON Bytes

When parsing and re-serializing, Jackson reconstructs JSON from the data structure. The following lexical details can change:

- Whitespace and line breaks.
- Indentation/pretty printing.
- Object property order.
- String escaping style.
- Number representation, e.g., `1.0` vs. `1.00`.
- Exponential notation for numbers.
- Spacing around colons and commas.

The tree model preserves data semantics as parsed by Jackson, not every character of the original document.

If you must retain verbatim payloads for auditing, digital signatures, signature verification, or byte-for-byte forwarding, store the raw request body/byte array separately per an appropriate policy. Never rely on re-serializing a `JsonNode` as proof that the original text was preserved.

## 16. Nested Unknown Fields Must Be Handled at the Right Level

`@JsonAnySetter` on an outer DTO only captures unknown properties directly on that object. It does not automatically collect unknown fields inside nested DTOs.

Example:

~~~json
{
  "customerId": "CUS-100",
  "address": {
    "city": "Da Nang",
    "districtCode": "D-07"
  }
}
~~~

If `address` binds to an `Address` class with a fixed schema and no any-setter, `districtCode` still follows `Address`'s unknown-property policy.

To preserve unknown fields on nested objects, the nested class also needs an extension map/any-setter:

~~~java
public class Address {
    private String city;

    private final Map<String, JsonNode> extensions =
            new LinkedHashMap<>();

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> anyProperties() {
        return extensions;
    }
}
~~~

Or keep `address` entirely as a `JsonNode` if the consumer does not yet need to bind the nested structure to a DTO.

## 17. Use DTOs for Stable Parts, `JsonNode` for Extensible Parts

A common pattern is an envelope with core fields and an extensible payload:

~~~java
public class IntegrationEvent {
    private String eventId;
    private String eventType;
    private int schemaVersion;
    private JsonNode data;

    // getters/setters
}
~~~

Example JSON:

~~~json
{
  "eventId": "EVT-900",
  "eventType": "CustomerUpdated",
  "schemaVersion": 3,
  "data": {
    "customerId": "CUS-100",
    "newFieldFromProducer": {
      "enabled": true,
      "labels": ["a", "b"]
    }
  }
}
~~~

The consumer can:

1. Bind `eventId`, `eventType`, and `schemaVersion` into explicit types.
2. Keep `data` as a `JsonNode`.
3. Inspect `eventType`/`schemaVersion`.
4. Convert known fields into DTOs if needed.
5. Keep unknown fields for forwarding or storage.

This avoids constantly modifying a DTO for every payload variant.

## 18. Combining an Extension Map with Known Fields

Complete example:

~~~java
public class CustomerEvent {
    private String eventId;
    private String customerId;
    private final Map<String, JsonNode> extensions =
            new LinkedHashMap<>();

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getCustomerId() {
        return customerId;
    }

    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    @JsonAnySetter
    public void captureUnknown(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> unknownProperties() {
        return extensions;
    }
}
~~~

With payload:

~~~json
{
  "eventId": "EVT-900",
  "customerId": "CUS-100",
  "newFeature": {
    "rollout": 25,
    "active": true
  }
}
~~~

Code handling the extension:

~~~java
CustomerEvent event = mapper.readValue(json, CustomerEvent.class);

JsonNode newFeature = event.unknownProperties().get("newFeature");

if (newFeature != null && newFeature.isObject()) {
    int rollout = newFeature.path("rollout").asInt();
    boolean active = newFeature.path("active").asBoolean();

    if (active && rollout > 0) {
        enableCompatibleBehavior(rollout);
    }
}
~~~

The consumer interprets extensions only when it understands their meaning. Other extensions stay preserved for serialization or forwarding.

## 19. Protecting Known Property Names and Avoiding Collisions

An extension map should not be able to override core fields. Define clear namespaces and validate names.

Example disallowing reserved names in extensions:

~~~java
private static final Set<String> RESERVED =
        Set.of("eventId", "customerId", "eventType", "schemaVersion");

@JsonAnySetter
public void captureUnknown(String name, JsonNode value) {
    if (RESERVED.contains(name)) {
        throw new IllegalArgumentException(
                "Extension property uses a reserved name: " + name
        );
    }

    extensions.put(name, value);
}
~~~

Normally Jackson recognizes known properties before calling the any-setter. However, reserved-name checks remain useful when extension maps are constructed from other sources, updated manually, or merged across objects.

During serialization, `@JsonAnyGetter` emits map entries as sibling properties. If the map holds a key matching a standard property, output can produce duplicate JSON keys or unpredictable consumer behavior. Protect this invariant in models and tests.

If producers support namespaced extensions, place them under an explicit property like `extensions` or `metadata` rather than placing everything at root. That reduces collision risk with future fields.

## 20. Preserving Only Permitted Extensions

Keeping every unknown field helps forward compatibility but can cause consumers to store or replay unwanted data. If payloads come from untrusted sources, an allowlist can be used:

~~~java
private static final Set<String> ALLOWED_EXTENSIONS =
        Set.of("preferredLanguage", "marketingConsent", "futureMetadata");

@JsonAnySetter
public void captureUnknown(String name, JsonNode value) {
    if (!ALLOWED_EXTENSIONS.contains(name)) {
        throw new IllegalArgumentException(
                "Unsupported extension: " + name
        );
    }

    extensions.put(name, value);
}
~~~

There are two distinct policies:

- **Preserve all:** retain all unknown fields, suitable for proxies/event relays forwarding data.
- **Allowlist:** retain only approved extensions, suitable for controlled domain boundaries.

If you choose to ignore disallowed extensions, document that decision clearly and do not confuse it with preserving.

## 21. Limiting Size and Depth of Extensible Data

Unknown fields can contain huge objects or arrays. Retaining the full tree can increase memory usage and widen the attack surface.

Limits to consider:

- Maximum HTTP body size.
- Property count per object.
- Array element count.
- Nesting depth.
- String length.
- Number length and precision.
- Count of retained extensions.
- Processing time and concurrent message volume.

Extension count can be checked after parsing:

~~~java
if (event.unknownProperties().size() > 50) {
    throw new IllegalArgumentException(
            "Too many extension properties"
    );
}
~~~

For parser-level limits, Jackson offers `StreamReadConstraints` in supported versions. Specific configuration depends on the Core version; check the API of your dependency. Web server HTTP body limits must also be configured separately.

Never parse an unbounded payload just because unknown fields are stored as `JsonNode`.

## 22. Handling Null, Missing, and Empty Extensions

With an any-setter, a property present with JSON `null` is still a sent property. The received value is `NullNode`, not Java `null` in standard tree access.

Example:

~~~json
{
  "futureFlag": null
}
~~~

After storing:

~~~java
JsonNode futureFlag = event.unknownProperties().get("futureFlag");

assertNotNull(futureFlag);
assertTrue(futureFlag.isNull());
~~~

If the property is absent, the map lacks the key:

~~~java
assertFalse(event.unknownProperties().containsKey("futureFlag"));
~~~

Do not use `Map.get()` alone to distinguish missing from Java `null` values if the map allows null references. For `JsonNode` extensions, store `NullNode` for JSON null and never put Java `null` into the map.

These states differ:

| Payload | Extension Map |
|---|---|
| `futureFlag` absent | Key absent |
| `futureFlag: null` | Key present, value is `NullNode` |
| `futureFlag: false` | Key present, value is `BooleanNode(false)` |
| `futureFlag: {}` | Key present, value is empty `ObjectNode` |

## 23. Modifying Trees Safely

`ObjectNode` and `ArrayNode` are mutable containers. Properties can be added, replaced, or removed:

~~~java
ObjectNode root = (ObjectNode) mapper.readTree(json);

root.put("processed", true);
root.put("schemaVersion", 4);
root.remove("temporaryField");

ObjectNode metadata = root.withObject("metadata");
metadata.put("consumerVersion", "2.1");
~~~

Helpers like `withObject()` may depend on Jackson version; if your project uses another version, inspect the node first and explicitly create/set an `ObjectNode`.

Version-independent example:

~~~java
JsonNode existing = root.get("metadata");
ObjectNode metadata;

if (existing == null) {
    metadata = mapper.createObjectNode();
    root.set("metadata", metadata);
} else if (existing.isObject()) {
    metadata = (ObjectNode) existing;
} else {
    throw new IllegalArgumentException(
            "metadata must be a JSON object"
    );
}

metadata.put("consumerVersion", "2.1");
~~~

If you need to keep the original tree intact, copy before mutating:

~~~java
ObjectNode copy = root.deepCopy();
copy.put("processed", true);
~~~

`deepCopy()` matters for nested containers because a shallow copy can still share mutable child nodes.

## 24. Merging Extensions from Multiple Sources

When combining data, define key collision rules. For instance, an incoming tree can be merged into a target:

~~~java
ObjectNode target = mapper.createObjectNode();
target.put("customerId", "CUS-100");

ObjectNode incoming = (ObjectNode) mapper.readTree("""
        {
          "source": "partner",
          "priority": 2
        }
        """);

incoming.fields().forEachRemaining(entry ->
        target.set(entry.getKey(), entry.getValue())
);
~~~

In this example, matching keys in `incoming` overwrite matching keys in `target` if present. That is an overwrite policy, not a universally right merge rule for every application.

You can choose:

- Existing wins: do not overwrite existing fields.
- Incoming wins: new data overwrites.
- Reject collision: throw an error on duplicates.
- Recursive merge: merge nested objects according to defined rules.
- Keep both: put extensions into separate namespaces.

Do not call `setAll()` or run merge loops without defining collision semantics. With business data, silent overwrites can change an event's meaning.

## 25. Unknown Properties at Top-Level vs. Nested Objects

A DTO with an any-setter at the root only captures unknown fields directly at the root. If JSON has the structure:

~~~json
{
  "eventId": "EVT-900",
  "customer": {
    "customerId": "CUS-100",
    "newCustomerTier": "GOLD"
  }
}
~~~

and `customer` is a separate DTO, `newCustomerTier` must be captured by the `customer` DTO or kept as a `JsonNode`. An any-setter on `EventEnvelope` cannot capture fields inside `customer`.

One design option is:

~~~java
public class EventEnvelope {
    private String eventId;
    private JsonNode customer;

    // getters/setters
}
~~~

Then extract known fields from the `customer` tree or convert the node into a DTO that has an extension map. Choose an explicit retention boundary instead of expecting a root any-setter to catch the entire tree recursively.

## 26. Preserving Unknown Fields Across Schema Version Changes

A versioned envelope guides reading logic:

~~~java
public record EventEnvelope(
        int schemaVersion,
        String eventType,
        JsonNode data
) {}
~~~

Example payload:

~~~json
{
  "schemaVersion": 1,
  "eventType": "CustomerUpdated",
  "data": {
    "customer_id": "CUS-100",
    "name": "Nguyen An",
    "legacy_region": "south"
  }
}
~~~

A newer consumer can:

1. Parse the envelope.
2. Inspect `schemaVersion`.
3. Transform known fields from `data` into the current model.
4. Keep unrecognized fields in an extension map.
5. Write out the new schema or forward the payload per policy.

Migration should be an explicit step:

~~~java
ObjectNode data = (ObjectNode) envelope.data().deepCopy();

if (envelope.schemaVersion() == 1) {
    JsonNode oldName = data.remove("name");

    if (oldName != null && !data.has("displayName")) {
        data.set("displayName", oldName);
    }
}

CurrentCustomer customer =
        mapper.treeToValue(data, CurrentCustomer.class);
~~~

If `CurrentCustomer` must retain unknown fields, it needs an any-setter or an appropriate extension property. Otherwise, `treeToValue` may drop or reject remaining fields depending on configuration.

Do not bump schema versions without defining how old fields are kept, migrated, or removed.

## 27. `@JsonAlias` vs. Preserving Unknown Fields

`@JsonAlias` allows a known property to accept multiple input names:

~~~java
public class Customer {
    @JsonProperty("displayName")
    @JsonAlias({"name", "full_name"})
    private String displayName;

    // getter/setter
}
~~~

Jackson can read `displayName`, `name`, or `full_name` into the same property. When serializing, the canonical name is `displayName`.

Aliases only handle known legacy names in advance. They do not capture arbitrary unknown properties. To retain `newFieldFromProducer`, an extension map or tree model is required.

Aliases can be combined with an any-setter: aliased names are recognized as known properties, while other fields go into the extension map.

## 28. `@JsonIgnoreProperties` vs. `@JsonAnySetter`

| Mechanism | Do Unknown Fields Fail? | Are Unknown Fields Preserved? |
|---|---|---|
| Strict unknown handling | Can be rejected | No |
| `JsonIgnoreProperties(ignoreUnknown = true)` | No | No, discarded |
| `FAIL_ON_UNKNOWN_PROPERTIES = false` | No | No, discarded |
| `JsonAnySetter` storing into map/tree | No, if setter succeeds | Yes |
| Reading everything into `JsonNode` | No DTO needed to accept fields | Yes, in tree |

If the consumer only needs a few fields and never re-serializes the payload, ignoring unknowns may suffice. If the consumer acts as a proxy, stores events, audits, or forwards to other systems, preserving is usually required.

## 29. Duplicate JSON Properties Need a Dedicated Policy

Standard JSON objects are expected to have unique property names, though some payloads may contain duplicate keys:

~~~json
{
  "customerId": "CUS-100",
  "customerId": "CUS-200"
}
~~~

Many parsers default to keeping one value according to their duplicate handling, typically the later occurrence. Once parsed into a tree, information that the key appeared multiple times may be lost.

If duplicate keys pose a security or correctness issue, enable strict duplicate detection on the parser factory per your Jackson version:

~~~java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper strictMapper = JsonMapper.builder(factory)
        .build();
~~~

Exact builder APIs depend on the Jackson Core version. Use the API from your project's managed version.

Duplicate keys cannot be detected by inspecting an `ObjectNode` after parsing if the parser already merged duplicates. Detection must happen during parsing.

## 30. The Tree Model Does Not Preserve All Number Lexical Characteristics

A JSON number can be written in multiple forms:

~~~json
{
  "amountA": 1.0,
  "amountB": 1.00,
  "amountC": 1e0
}
~~~

These values may have equivalent numeric meanings yet different lexical representations. When parsed into nodes and re-serialized, Jackson may emit a different representation.

If decimal scale carries business meaning, use `BigDecimal` and configure/test precision appropriately. If original number tokens must be preserved verbatim for signatures or byte-level auditing, the tree model is insufficient; retain the raw payload or an appropriate token representation.

Never compare monetary amounts using `double` if exact precision is required. Use `BigDecimal` for business decimals and test scale/rounding per contract.

## 31. Controlling Polymorphic Types and Untrusted Data

Unknown fields sometimes contain subtype discriminators or metadata. Never enable broad default typing just to deserialize payloads carrying unknown type names.

For untrusted data:

- Use an explicit subtype allowlist.
- Use logical type IDs instead of arbitrary class names whenever possible.
- Reject unsupported type IDs per contract.
- Never load classes by payload-supplied names.
- Limit JSON size/depth.
- Validate extensions before using them in sensitive logic.

Unknown fields stored in a `JsonNode` must not be automatically interpreted into Java classes. Only convert to DTOs/subtypes permitted by the application.

## 32. Complete Example: Reading a DTO, Preserving Extensions, and Re-Writing

Model:

~~~java
public class CustomerEvent {
    private String eventId;
    private String customerId;

    private final Map<String, JsonNode> extensions =
            new LinkedHashMap<>();

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getCustomerId() {
        return customerId;
    }

    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> getExtensions() {
        return extensions;
    }
}
~~~

Mapper and payload:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .build();

String input = """
        {
          "eventId": "EVT-900",
          "customerId": "CUS-100",
          "preferredLanguage": "vi",
          "futureMetadata": {
            "priority": 2,
            "labels": ["vip", "mobile"]
          }
        }
        """;

CustomerEvent event =
        mapper.readValue(input, CustomerEvent.class);

event.setEventId("EVT-900-processed");

String output = mapper.writeValueAsString(event);
JsonNode result = mapper.readTree(output);
~~~

Verifying extensions:

~~~java
assertEquals("vi", result.path("preferredLanguage").asText());
assertEquals(
        2,
        result.path("futureMetadata").path("priority").asInt()
);
assertEquals(
        "mobile",
        result.path("futureMetadata").path("labels").get(1).asText()
);
~~~

The consumer can update known fields while preserving unknown field structures. Output is data-equivalent JSON, not necessarily identical to the raw input text.

## 33. Testing Tree Access for Missing, Null, and Value

A test should lock down all three states:

~~~java
class JsonTreePresenceTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void distinguishesMissingNullAndValue() throws Exception {
        JsonNode missing = mapper.readTree("{}");
        JsonNode explicitNull = mapper.readTree(
                "{\"futureField\":null}"
        );
        JsonNode value = mapper.readTree(
                "{\"futureField\":\"new\"}"
        );

        assertFalse(missing.has("futureField"));
        assertTrue(missing.path("futureField").isMissingNode());

        assertTrue(explicitNull.has("futureField"));
        assertTrue(explicitNull.path("futureField").isNull());

        assertTrue(value.has("futureField"));
        assertEquals(
                "new",
                value.path("futureField").textValue()
        );
    }
}
~~~

This test is valuable for PATCH, extension maps, and schema migrations. Do not use `asText()` alone to decide whether a property was present.

## 34. Testing `@JsonAnySetter` Preserving Unknown Fields

Model test:

~~~java
@Test
void capturesAndReemitsUnknownFields() throws Exception {
    String json = """
            {
              "eventId": "EVT-900",
              "customerId": "CUS-100",
              "futureFlag": true,
              "futureMetadata": {
                "sourceVersion": 5,
                "labels": ["a", "b"]
              }
            }
            """;

    CustomerEvent event =
            mapper.readValue(json, CustomerEvent.class);

    assertEquals("EVT-900", event.getEventId());
    assertTrue(event.getExtensions().get("futureFlag").asBoolean());

    String output = mapper.writeValueAsString(event);
    JsonNode tree = mapper.readTree(output);

    assertTrue(tree.path("futureFlag").asBoolean());
    assertEquals(
            5,
            tree.path("futureMetadata").path("sourceVersion").asInt()
    );
    assertEquals(
            2,
            tree.path("futureMetadata").path("labels").size()
    );
}
~~~

This test verifies both capturing and re-serializing. Asserting only that the DTO deserialized without error does not prove unknown fields were retained.

## 35. Testing `ignoreUnknown` to Confirm Intentional Discarding

If a model uses `@JsonIgnoreProperties(ignoreUnknown = true)`, tests should document that unknown properties do not reappear:

~~~java
@Test
void ignoresUnknownFieldsWhenConfiguredToDiscardThem() throws Exception {
    String json = """
            {
              "customerId": "CUS-100",
              "futureFlag": true
            }
            """;

    SimpleCustomer customer =
            mapper.readValue(json, SimpleCustomer.class);

    String output = mapper.writeValueAsString(customer);
    JsonNode tree = mapper.readTree(output);

    assertFalse(tree.has("futureFlag"));
}
~~~

The test name clearly states the discard policy. If forwarding data becomes a requirement later, switch the model to an extension map and update contract tests.

## 36. Testing Unknown Fields in Nested DTOs

Example where the nested model also has an extension map:

~~~java
@Test
void preservesUnknownFieldsInsideNestedObject() throws Exception {
    String json = """
            {
              "customerId": "CUS-100",
              "address": {
                "city": "Da Nang",
                "districtCode": "D-07"
              }
            }
            """;

    CustomerWithAddress customer =
            mapper.readValue(json, CustomerWithAddress.class);

    String output = mapper.writeValueAsString(customer);
    JsonNode tree = mapper.readTree(output);

    assertEquals(
            "D-07",
            tree.path("address").path("districtCode").asText()
    );
}
~~~

If only the root DTO has an any-setter, this test is necessary to prove nested fields are not silently lost. Each object level can have its own schema and unknown policy.

## 37. Testing Extension Collisions and Allowlists

If an extension map checks reserved keys, test collision rejection:

~~~java
@Test
void rejectsReservedExtensionName() {
    assertThrows(
            IllegalArgumentException.class,
            () -> mapper.readValue("""
                    {
                      "eventId": "EVT-900",
                      "customerId": "CUS-100",
                      "schemaVersion": 99
                    }
                    """, CustomerEvent.class)
    );
}
~~~

This example applies only if the model enforces matching reserved-key checks. If the application intentionally treats `schemaVersion` as a known property, use a DTO containing that property and test collisions on extension-map mutation APIs rather than expecting an any-setter to receive known properties.

Allowlist tests should cover one permitted extension and one rejected extension. This keeps policies explicit as producers add new fields.

## 38. Testing Tree Migration Without Mutating the Source Node

Example:

~~~java
@Test
void migratesLegacyFieldOnACopy() throws Exception {
    ObjectNode original = (ObjectNode) mapper.readTree("""
            {
              "name": "Nguyen An",
              "region": "south"
            }
            """);

    ObjectNode migrated = original.deepCopy();

    JsonNode legacyName = migrated.remove("name");
    if (legacyName != null && !migrated.has("displayName")) {
        migrated.set("displayName", legacyName);
    }

    assertTrue(original.has("name"));
    assertFalse(original.has("displayName"));

    assertFalse(migrated.has("name"));
    assertEquals("Nguyen An", migrated.path("displayName").asText());
}
~~~

`deepCopy()` ensures migration does not alter the source tree. This matters if the same payload is used for logging, comparisons, or another processing branch.

## 39. Comparing `JsonNode` in Tests

You can parse expected and actual JSON into trees and compare structure:

~~~java
JsonNode expected = mapper.readTree("""
        {
          "eventId": "EVT-900",
          "futureFlag": true
        }
        """);

JsonNode actual = mapper.readTree(output);

assertEquals(expected, actual);
~~~

This avoids fragility from whitespace and pretty-printing. JSON objects should not rely on property order being meaningful; arrays still preserve element order.

If lexical representation matters, such as verifying exact numeric strings or signatures, compare raw bytes/strings per contract and preserve the original payload. Tree equality checks parsed structure/values, not every input character.

## 40. Choosing `Map<String, JsonNode>` vs. `JsonNode` for Extensions

| Storage Approach | Pros | Limitations |
|---|---|---|
| `Map<String, JsonNode>` via any-setter | Clean DTO integration, known fields stay Java properties | Requires any-getter to re-serialize; nested unknowns need separate handling |
| `ObjectNode` for entire object | Keeps JSON structure flexible and easy to add/remove fields | Business code must validate and access nodes manually |
| `JsonNode` for a payload property | Separates stable envelope from evolving payload | Needs extra logic to map payload into DTOs |
| `Map<String, Object>` | Easy to work with Java collections/scalars | Generic number types and nested structures require careful conversion |
| Ignore unknown | Simple, minimal stored data | Cannot round-trip discarded fields |

When schemas are mostly stable, an extension map is usually the balanced choice. When entire payloads vary by event type, keeping a `JsonNode` can feel more natural.

## 41. When to Keep Raw JSON Instead of a Tree

Use a tree when you need to inspect or modify JSON structure. Keep raw JSON when you must preserve the exact input document.

Requirements needing raw bytes/text include:

- Verifying digital signatures over exact byte sequences.
- Storing verbatim audit evidence.
- Forwarding messages byte-for-byte.
- Preserving formatting or lexical number representations.
- Investigating malformed payloads without parser normalization.

An architecture can store both:

~~~java
public record ReceivedMessage(
        byte[] rawBody,
        JsonNode parsedBody
) {}
~~~

Manage lifecycle and access permissions for raw bodies carefully if payloads contain sensitive data. Never log raw bodies indiscriminately.

## 42. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `ignoreUnknown` expecting fields to survive | Fields vanish on re-serialization | Use any-setter or `JsonNode` |
| Any-setter only at root | Unknown fields in nested DTOs still dropped/rejected | Add extension handling at nested level or keep subtree |
| Using `asText()` to distinguish missing/null | States conflated | Check `has`, `isNull`, `isMissingNode` |
| Serializing tree expecting identical raw text | Whitespace/numbers/escapes may change | Store raw body separately |
| Extension map allows reserved keys | Duplicates/collisions with standard properties | Namespaces, allowlists, and collision checks |
| Retaining unbounded fields | Memory/DoS risk | Limit body size, depth, count, and dimensions |
| Enabling default typing for unknown types | Risk of instantiating outside allowlist | Use type IDs and subtype allowlists |
| Using `Map<String,Object>` without testing numbers | Scalar types/conversions may surprise | Use `JsonNode` or `BigDecimal` and test |
| Testing only successful deserialization | Unsure if unknown fields were lost | Test re-serialization and compare trees |
| Expecting one any-setter to catch all nested levels | Misunderstanding annotation scope | Handle per object node or nested DTO |

## 43. Designing a Forward-Compatible Consumer

When a consumer must handle producers that evolve independently:

1. Identify core fields and stable Java types.
2. Decide whether unknown fields are rejected, ignored, or preserved.
3. If preserved, choose a `Map<String, JsonNode>` extension map or `JsonNode` subtree.
4. Define explicit policies for nested unknown fields.
5. Use `@JsonAnySetter` to capture and `@JsonAnyGetter` to re-emit when appropriate.
6. Protect reserved field names and specify collision semantics.
7. Specify null, missing, and empty rules in extensions.
8. Bound payload size, field counts, and depth.
9. Use `schemaVersion`/migration when field meanings change.
10. Test parsing, retaining extensions, re-serializing, and old/new payloads.
11. Keep raw payloads separately if byte-for-byte preservation is required.
12. Never automatically interpret untrusted type metadata.

Forward compatibility does not mean accepting arbitrary structures without control. Consumers must retain what the contract requires and reject or isolate unsafe data.

## 44. Key Takeaways

`JsonNode` is the foundation of Jackson's Tree Model; `ObjectNode` and `ArrayNode` enable flexible access and mutation of objects and arrays. `readTree()` parses JSON into a tree, `treeToValue()` binds nodes into DTOs, and `valueToTree()` constructs trees from Java values. Use `has()`, `hasNonNull()`, `get()`, and `path()` with proper semantics to distinguish missing fields, explicit nulls, and values.

`@JsonIgnoreProperties(ignoreUnknown = true)` or `FAIL_ON_UNKNOWN_PROPERTIES = false` only skips unknown fields; discarded data will not reappear automatically. When unrecognized fields must be kept, use `@JsonAnySetter` to capture them and `@JsonAnyGetter` to re-serialize them, typically into a `Map<String, JsonNode>`. Unknown fields in nested objects must be handled at the appropriate level.

A tree round-trip preserves parsed structure and values rather than every byte or lexical detail. If raw preservation is needed, retain the raw body separately. Finally, guard extension keys, bound payload dimensions, control duplicate properties and polymorphic types, version schemas when needed, and test both capturing and re-emitting unrecognized fields.

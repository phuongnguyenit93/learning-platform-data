# Handling Property Name Collisions After Flattening

Jackson can promote properties of a child object to the same level as properties of the parent object using the @JsonUnwrapped annotation. This technique produces flat JSON, which is convenient for certain APIs or legacy interchange formats. However, when the parent object and child object have properties with the same name, flattening can produce two fields with the same name inside a single JSON object.

For example, the parent object has the order's id, while the child object has the customer's id. If both are flattened without renaming, the JSON may contain two id properties. This makes the data ambiguous and prevents deserialization from clearly determining which object a value belongs to.

The solution is to design wire names to be unique after applying all mapping rules. Jackson supports prefix and suffix attributes on @JsonUnwrapped; additionally, you can rename with @JsonProperty, keep nested objects, or flatten manually using the tree model with a collision check step.

## 1. Flattening Objects with @JsonUnwrapped

Normally, a nested Java object is serialized into a child JSON object:

~~~java
public class ContactInfo {
    public String email;
    public String phone;
}

public class CustomerResponse {
    public String id;
    public ContactInfo contact;
}
~~~

The JSON data has the form:

~~~json
{
  "id": "CUS-100",
  "contact": {
    "email": "linh@example.com",
    "phone": "0900000000"
  }
}
~~~

If the contract requires contact properties to appear directly at the outer level, you can use @JsonUnwrapped:

~~~java
import com.fasterxml.jackson.annotation.JsonUnwrapped;

public class CustomerResponse {
    public String id;

    @JsonUnwrapped
    public ContactInfo contact;
}
~~~

Flattened result:

~~~json
{
  "id": "CUS-100",
  "email": "linh@example.com",
  "phone": "0900000000"
}
~~~

Jackson takes the properties of ContactInfo and writes them at the same level as id. During deserialization, the corresponding fields are collected to construct ContactInfo.

This technique is useful when adhering to a flat wire format while still keeping the Java model organized into objects with distinct responsibilities.

## 2. Why Can Flattening Cause Name Collisions?

Suppose a response has the order's own id and the customer object also has an id:

~~~java
public class CustomerInfo {
    public String id;
    public String displayName;
}

public class OrderResponse {
    public String id;
    @JsonUnwrapped
    public CustomerInfo customer;
}
~~~

Both Java properties map to the JSON name id. The output may contain two fields with the same name:

~~~json
{
  "id": "ORD-100",
  "id": "CUS-17",
  "displayName": "Linh"
}
~~~

A JSON object should have unique member names. RFC 8259 recommends that names within an object be unique; when names are repeated, consumer behavior can vary. One parser might keep the last value, while another might keep the first value, raise an error, or represent both in an internal model.

Therefore, do not rely on field ordering to resolve collisions. Even though Jackson may write or read certain cases like this, the output is no longer a clear and interoperable contract.

Collisions can occur between:

- A parent object property and a property of an unwrapped child object.
- Two child objects unwrapped into the same level.
- A property renamed via @JsonProperty and another property with the same wire name.
- Properties after applying a naming strategy.
- Static properties and dynamic fields emitted into the output by @JsonAnyGetter.

What must be checked is the final JSON name, not just field or getter names in Java.

## 3. Using Prefix to Create a Namespace for Flattened Properties

The most common approach is adding a prefix to every property of the child object:

~~~java
public class OrderResponse {
    public String id;

    @JsonUnwrapped(prefix = "customer_")
    public CustomerInfo customer;
}
~~~

With CustomerInfo having id and displayName, the JSON will look like:

~~~json
{
  "id": "ORD-100",
  "customer_id": "CUS-17",
  "customer_displayName": "Linh"
}
~~~

The order's id name is preserved, while customer fields carry the customer_ prefix. As a result, wire names no longer collide.

A prefix can describe the role of the child object:

- customer_ for customer information.
- billing_ for billing address.
- shipping_ for shipping address.
- audit_ for audit metadata.
- payment_ for payment information.

Example of two child objects both having an id field:

~~~java
public class AddressInfo {
    public String id;
    public String city;
}

public class OrderResponse {
    public String id;

    @JsonUnwrapped(prefix = "billing_")
    public AddressInfo billingAddress;

    @JsonUnwrapped(prefix = "shipping_")
    public AddressInfo shippingAddress;
}
~~~

Output:

~~~json
{
  "id": "ORD-100",
  "billing_id": "ADDR-01",
  "billing_city": "Ha Noi",
  "shipping_id": "ADDR-02",
  "shipping_city": "Da Nang"
}
~~~

Prefixes not only avoid collisions but also help consumers understand which data group a field belongs to.

## 4. Using Suffix When Wire Format Requires Convention-Based Endings

@JsonUnwrapped also supports suffix:

~~~java
public class OrderResponse {
    public String id;

    @JsonUnwrapped(suffix = "_customer")
    public CustomerInfo customer;
}
~~~

If CustomerInfo has id and displayName, the JSON names become id_customer and displayName_customer.

Both prefix and suffix can be combined:

~~~java
public class OrderResponse {
    public String id;

    @JsonUnwrapped(
        prefix = "customer_",
        suffix = "_value"
    )
    public CustomerInfo customer;
}
~~~

Example result:

~~~json
{
  "id": "ORD-100",
  "customer_id_value": "CUS-17",
  "customer_displayName_value": "Linh"
}
~~~

Prefix and suffix are renaming rules applied to unwrapped properties. Choose a readable and consistent convention between producer and consumer. Avoid overly generic prefixes/suffixes or ones that could collide with other field names in the parent object.

## 5. Renaming a Specific Property with @JsonProperty

If only one or a few fields cause a collision, you can rename the wire name of that specific property:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public class CustomerInfo {
    @JsonProperty("customer_id")
    public String id;

    public String displayName;
}

public class OrderResponse {
    public String id;

    @JsonUnwrapped
    public CustomerInfo customer;
}
~~~

Resulting JSON:

~~~json
{
  "id": "ORD-100",
  "customer_id": "CUS-17",
  "displayName": "Linh"
}
~~~

This approach fits when wire names must match an existing contract or when individual fields follow separate conventions.

Distinguish Java names from wire names:

| Java Name | JSON Name |
|---|---|
| OrderResponse.id | id |
| CustomerInfo.id | customer_id |
| CustomerInfo.displayName | displayName |

Jackson uses property names after applying annotations and configuration rules for serialization/deserialization. During design, list all final JSON names and verify that no two properties share the same name.

If you rename a property in a child object, test deserialization as well. @JsonProperty defines the primary wire name for that property; consumers must send the exact published name.

## 6. Keeping Nested Objects When Flattening Is Not Required

@JsonUnwrapped is not always necessary. If the API contract allows nested objects, the following structure is often clearer:

~~~json
{
  "id": "ORD-100",
  "customer": {
    "id": "CUS-17",
    "displayName": "Linh"
  }
}
~~~

Java:

~~~java
public class OrderResponse {
    public String id;
    public CustomerInfo customer;
}
~~~

Advantages:

- The name id can exist at multiple levels without colliding.
- The JSON structure clearly expresses the parent/child relationship.
- Child objects are easy to extend without adding many fields at the root.
- Consumers can map each object into a separate DTO.
- Less reliance on Jackson's unwrapping rules.

When designing a new API, prefer nested structures when they accurately reflect the data model. Flatten only when required by the wire contract, when compatibility with an existing format is needed, or when a flat structure genuinely benefits consumers.

## 7. Collisions After Applying a Naming Strategy

Java names can differ from JSON names due to a naming strategy. For example, a mapper using SNAKE_CASE:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

The Java property customerId may be written as customer_id. If another property has already been explicitly named customer_id, two wire names can collide.

Similarly, @JsonProperty can override the default name produced by a naming strategy. Therefore, inspecting Java field names visually is not enough.

A verification checklist should examine:

1. Property names discovered by Jackson from fields, getters, setters, or creators.
2. Names modified by @JsonProperty or a naming strategy.
3. Prefixes/suffixes applied by @JsonUnwrapped.
4. Dynamic names added by @JsonAnyGetter.
5. Whether the final names are unique within the same object.

If two properties share the same name after applying these rules, rename one via annotation or prefix/suffix. Do not use @JsonPropertyOrder to handle this, because that annotation only controls ordering—it neither renames properties nor eliminates collisions.

## 8. Two Child Objects Unwrapped Simultaneously

A response may flatten multiple child objects:

~~~java
public class AuditInfo {
    public String id;
    public String createdBy;
}

public class PaymentInfo {
    public String id;
    public String status;
}

public class OrderResponse {
    public String id;

    @JsonUnwrapped(prefix = "audit_")
    public AuditInfo audit;

    @JsonUnwrapped(prefix = "payment_")
    public PaymentInfo payment;
}
~~~

JSON:

~~~json
{
  "id": "ORD-100",
  "audit_id": "AUD-01",
  "audit_createdBy": "system",
  "payment_id": "PAY-01",
  "payment_status": "paid"
}
~~~

Without prefixes on both child objects, both promote id to the root and cause a collision. Distinct prefixes create a namespace for each group.

When there are multiple levels of nested unwrapping, compute the final names across all levels. Do not inspect each child object in isolation: two branches might not clash internally yet still collide once promoted to the same parent.

With deep structures or multiple data groups, a consistent prefix convention avoids having to rename fields manually one by one.

## 9. @JsonAnyGetter and @JsonAnySetter Can Also Cause Collisions

@JsonUnwrapped fits a child POJO with a known structure. If you need to promote dynamic fields from a Map to the root object, Jackson offers @JsonAnyGetter:

~~~java
public class ExtensibleResponse {
    public String id;

    private final Map<String, Object> attributes = new LinkedHashMap<>();

    @JsonAnyGetter
    public Map<String, Object> attributes() {
        return attributes;
    }

    @JsonAnySetter
    public void addAttribute(String name, Object value) {
        attributes.put(name, value);
    }
}
~~~

@JsonAnyGetter writes Map entries as sibling properties alongside id. @JsonAnySetter captures properties not mapped to regular properties during deserialization.

However, if the attributes Map contains the key id, the output may have an id name colliding with the class's id property. Thus, dynamic fields also need a namespace or a list of forbidden names.

Example of checking reserved names before adding:

~~~java
private static final Set<String> RESERVED_NAMES =
    Set.of("id", "status", "createdAt");

public void addAttribute(String name, Object value) {
    if (RESERVED_NAMES.contains(name)) {
        throw new IllegalArgumentException(
            "Reserved JSON property name: " + name
        );
    }

    attributes.put(name, value);
}
~~~

In production systems, validate names after applying the corresponding normalization rules. If dynamic field names may come from partners, a prefix such as ext_ can help avoid colliding with static properties.

@JsonAnyGetter and @JsonAnySetter handle dynamic fields; they are not a direct replacement for @JsonUnwrapped on a fixed-schema POJO.

## 10. @JsonUnwrapped Cannot Flatten Every Data Type

@JsonUnwrapped is primarily designed to flatten POJO properties. Do not assume this annotation can flatten any structure such as Map, JsonNode, array, or collection.

If child data is a dynamic Map, consider @JsonAnyGetter or inserting entries directly into an ObjectNode. If data is a JsonNode, the tree model lets you inspect and rename fields explicitly before attaching them to the output.

If a data type uses a custom serializer or special structure, verify support in the Jackson version in use. Some complex mappings, particularly creator-based immutable objects, may have limitations with unwrapped properties. Do not assume every combination of @JsonUnwrapped, @JsonCreator constructors, and custom deserializers behaves identically across versions.

For immutable DTOs using constructor creators, write tests on your actual Jackson version. If unwrapped binding is not supported as needed, safe alternatives include using a wrapper DTO with setters, reading into JsonNode and converting, or writing a custom deserializer.

## 11. Manual Flattening with ObjectNode When Collision Control Is Needed

When flattening rules are complex or dynamic fields must be handled, you can build JSON output using the tree model. This lets you check names before attaching properties.

Example:

~~~java
ObjectNode flattenOrder(
        ObjectMapper mapper,
        OrderResponse order) {

    ObjectNode output = mapper.createObjectNode();

    putUnique(output, "id", mapper.valueToTree(order.id()));

    ObjectNode customer = mapper.valueToTree(order.customer());

    customer.fields().forEachRemaining(entry -> {
        String flattenedName = "customer_" + entry.getKey();
        putUnique(output, flattenedName, entry.getValue().deepCopy());
    });

    return output;
}

private static void putUnique(
        ObjectNode target,
        String name,
        JsonNode value) {

    if (target.has(name)) {
        throw new IllegalArgumentException(
            "Duplicate JSON property after flattening: " + name
        );
    }

    target.set(name, value);
}
~~~

The putUnique helper rejects an already existing name instead of silently overwriting it. When adding another child object, use a distinct prefix and the same check function.

In production code, if value is Java null, explicitly convert it to NullNode or use putNull instead of passing Java null to set(). Also check whether order.customer() is null before calling valueToTree.

The tree model is especially useful when:

- Prefixes depend on data or message type.
- Specific fields must be renamed by custom rules.
- Multiple dynamic data sources are merged together.
- An explicit error is needed when two sources produce the same name.
- Forbidden fields must be inspected and stripped before serialization.

If flat output must be deserialized back, you can split fields by prefix, build subtrees, and use treeToValue to map into child DTOs. Validate required fields and reject invalid names per the contract.

## 12. Collisions Are Not Resolved by Field Order

Some attempt to place the parent field before or after the child field using @JsonPropertyOrder, hoping consumers will pick the right value. This approach is unsafe.

Example:

~~~json
{
  "id": "ORD-100",
  "id": "CUS-17"
}
~~~

Changing the order of two fields does not make their names unique. Consumers still have to decide how to handle duplicate names, and parsers can differ.

The following mechanisms do not resolve collisions:

- @JsonPropertyOrder: controls write order only.
- INDENT_OUTPUT: changes whitespace and formatting only.
- ORDER_MAP_ENTRIES_BY_KEYS: sorts Map entries only.
- SORT_PROPERTIES_ALPHABETICALLY: sorts properties only; does not rename duplicates.
- @JsonAlias: adds accepted input names when reading; does not namespace two values sharing the same name.

You must rename, add a prefix/suffix, keep a nested structure, or reject colliding data.

## 13. Testing Serialization and Deserialization After Flattening

A test should verify both directions:

- Output has unique property names.
- Prefix/suffix is applied properly.
- Parent object values are not confused with child object values.
- Deserialization reconstructs the child object accurately.
- Unknown or dynamic fields are handled per the contract.

Example with mutable beans:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.annotation.JsonUnwrapped;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class UnwrappedCollisionTest {

    public static class CustomerInfo {
        public String id;
        public String displayName;

        public CustomerInfo() {}
    }

    public static class OrderResponse {
        public String id;

        @JsonUnwrapped(prefix = "customer_")
        public CustomerInfo customer;

        public OrderResponse() {}
    }

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void prefixKeepsFlattenedNamesUniqueAndRoundTrips() throws Exception {
        OrderResponse order = new OrderResponse();
        order.id = "ORD-100";

        order.customer = new CustomerInfo();
        order.customer.id = "CUS-17";
        order.customer.displayName = "Linh";

        String json = mapper.writeValueAsString(order);
        JsonNode tree = mapper.readTree(json);

        assertTrue(tree.has("id"));
        assertTrue(tree.has("customer_id"));
        assertTrue(tree.has("customer_displayName"));
        assertEquals("ORD-100", tree.path("id").asText());
        assertEquals("CUS-17", tree.path("customer_id").asText());

        OrderResponse restored =
            mapper.readValue(json, OrderResponse.class);

        assertEquals("ORD-100", restored.id);
        assertEquals("CUS-17", restored.customer.id);
        assertEquals("Linh", restored.customer.displayName);
    }
}
~~~

This test uses mutable classes with no-arg constructors to illustrate standard unwrapped binding. If your project uses records or @JsonCreator constructors, test specifically on your exact Jackson version because creator property support can vary.

Beyond round-trip tests, inspect JSON names using a tree or parser. If you only deserialize and compare objects, some duplicate key cases might be resolved by the parser under a specific rule and the test will miss ambiguous output.

You can check for duplicate fields during parsing using JsonParser's STRICT_DUPLICATE_DETECTION mechanism:

~~~java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper strictMapper = new ObjectMapper(factory);
~~~

When the parser encounters a repeated field name inside an object, strict duplicate detection can raise an error. Use it in tests or at the data intake boundary if the contract requires rejecting duplicate names. It helps detect issues, though it does not replace designing unique property names during serialization.

## 14. Workflow for Handling Name Collisions After Flattening

When adding an unwrapped property, determine all wire names that can be generated:

1. List properties of the parent object.
2. List properties of each unwrapped child object.
3. Apply @JsonProperty and any naming strategy.
4. Add the prefix/suffix of each branch.
5. Add dynamic fields emitted by @JsonAnyGetter or custom serializers.
6. Verify that the final names are unique within the same object.
7. Test both serialization and deserialization.
8. Test inputs with missing fields, nulls, unknown fields, and duplicate names if those cases fall within the contract scope.

You can create a wire name table:

| Source | Java Property | Final JSON Name |
|---|---|---|
| OrderResponse | id | id |
| CustomerInfo | id | customer_id |
| CustomerInfo | displayName | customer_displayName |
| PaymentInfo | id | payment_id |
| PaymentInfo | status | payment_status |

This table exposes collisions before implementation. It also serves as useful documentation for API consumers.

If two sources still produce the same name, halt output generation and report a configuration or data error. Never silently overwrite one value with another, as doing so can cause data loss.

## 15. Choosing a Solution by Structure Type

| Scenario | Appropriate Approach |
|---|---|
| One child POJO has a few fields matching parent names | @JsonUnwrapped(prefix = "...") or suffix. |
| Only one child property needs a different wire name | @JsonProperty on that child property. |
| Multiple child POJOs are flattened | Use a distinct prefix for each branch. |
| Map contains dynamic fields | @JsonAnyGetter/@JsonAnySetter and check reserved names. |
| JsonNode requires controlled flattening | Use ObjectNode, rename each field, and reject collisions. |
| API permits nested structures | Keep child objects instead of flattening. |
| Immutable creator with unwrapped property | Verify support on actual version; consider wrapper DTO or custom deserializer. |
| Names collide after naming strategy | Rename wire names explicitly or adjust naming rules. |

## Conclusion

Flattening objects with @JsonUnwrapped brings child object properties to the same level as the parent object. If two sources share identical JSON names, the output may contain duplicate members and consumers lose a consistent interpretation.

Use prefix or suffix to create namespaces, rename fields with @JsonProperty when needed, or keep nested objects if the contract allows. For Maps and dynamic data, use @JsonAnyGetter or the tree model with collision checks. Evaluate names after applying annotations, naming strategies, and all flattening rules; test both directions to ensure every property has a unique wire name.

# Writing Extension Properties with JsonAnyGetter

In many APIs, an object has several fixed properties but also needs to carry extension properties provided by other systems. For example, an event always has `eventId`, `eventType`, and `createdAt`, yet each event type carries an additional set of data. If you do not want to create a separate Java field for every dynamic property, you can store them in a `Map<String, Object>`.

Jackson provides the `@JsonAnyGetter` annotation to write the entries of that map as **sibling properties** alongside the object's fixed properties during serialization. As a result, the output JSON has a flat structure matching the desired contract, rather than nesting the map inside a separate property like `attributes`.

For example, the Java object might contain `eventId` and an `attributes` map, while the output JSON looks like:

```json
{
  "eventId": "EVT-1001",
  "region": "north",
  "retryCount": 2,
  "source": "mobile"
}
```

`region`, `retryCount`, and `source` come from the extension map. They are written as regular properties of the JSON object. This is the primary role of `@JsonAnyGetter` in Jackson's open-content feature set.

## 1. The Problem When an Object Has Dynamic Properties

With a fixed model, you typically declare each property as a field:

```java
public class Device {
    private String id;
    private String model;
    private String firmwareVersion;
}
```

However, there are cases where the list of properties cannot be known in advance:

- Event metadata depends on each `eventType`.
- Custom properties configured by users.
- Extension information coming from multiple partners with different schemas.
- A gateway that needs to forward unknown fields without changing DTOs whenever upstream adds a field.
- An object with a stable core and a flexible metadata section.

You can use a map to hold the dynamic part:

```java
public class Event {
    private String eventId;
    private Map<String, Object> attributes;
}
```

Without special configuration, Jackson serializes `attributes` as a nested property:

```json
{
  "eventId": "EVT-1001",
  "attributes": {
    "region": "north",
    "retryCount": 2
  }
}
```

This structure is completely valid and can be a good choice if the API contract wants to group extension data inside a child object. However, if the contract requires `region` and `retryCount` to sit directly at the same level as `eventId`, `@JsonAnyGetter` helps produce that structure.

## 2. How Does @JsonAnyGetter Work?

`@JsonAnyGetter` marks an accessor (usually a getter method) that returns additional properties to be written into the JSON object currently being serialized. Typically, the accessor returns `Map<String, ?>` or a compatible map, where:

- The key becomes the property name in JSON.
- The value is serialized using the serializer matching its runtime type or known generic type.
- Each entry is written as a sibling property alongside the object's regular properties.

Minimal example:

```java
import com.fasterxml.jackson.annotation.JsonAnyGetter;

import java.util.LinkedHashMap;
import java.util.Map;

public class Event {
    private String eventId;
    private final Map<String, Object> attributes = new LinkedHashMap<>();

    public Event(String eventId) {
        this.eventId = eventId;
    }

    public String getEventId() {
        return eventId;
    }

    public void addAttribute(String name, Object value) {
        attributes.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, Object> any() {
        return attributes;
    }
}
```

Creating and serializing the object:

```java
ObjectMapper mapper = new ObjectMapper();

Event event = new Event("EVT-1001");
event.addAttribute("region", "north");
event.addAttribute("retryCount", 2);
event.addAttribute("source", "mobile");

String json = mapper.writeValueAsString(event);
System.out.println(json);
```

The JSON has the equivalent structure:

```json
{
  "eventId": "EVT-1001",
  "region": "north",
  "retryCount": 2,
  "source": "mobile"
}
```

Note that the JSON has no property named `any` or `attributes`. The `any()` method name is merely the accessor for Jackson to retrieve the map; the annotation instructs Jackson to write the map's entries directly into the output object.

## 3. Comparing Without and With JsonAnyGetter

| Declaration | Illustrative Output JSON | Meaning |
| --- | --- | --- |
| Regular map getter | `{"eventId":"EVT-1","attributes":{"region":"north"}}` | The map is written as a nested property. |
| Getter with `@JsonAnyGetter` | `{"eventId":"EVT-1","region":"north"}` | Map entries are flattened into sibling properties. |

Example of the two accessor styles:

```java
public Map<String, Object> getAttributes() {
    return attributes;
}
```

and:

```java
@JsonAnyGetter
public Map<String, Object> getAttributes() {
    return attributes;
}
```

The difference lies in the annotation. A regular getter creates an `attributes` property; a getter with `@JsonAnyGetter` emits the map's entries into the current JSON object.

## 4. Using Concrete Value Types Instead of Object When Possible

The example above uses `Map<String, Object>` to illustrate dynamic data. This is a flexible choice, but values can have many different types: string, number, boolean, list, map, or other Java objects.

If the extension area has a clearer schema, use a concrete type:

```java
private final Map<String, String> labels = new LinkedHashMap<>();

@JsonAnyGetter
public Map<String, String> labels() {
    return labels;
}
```

Or if you need to preserve dynamic JSON structure:

```java
private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

@JsonAnyGetter
public Map<String, JsonNode> extensions() {
    return extensions;
}
```

Choosing an appropriate value type offers benefits:

- `Map<String, String>` restricts extension data to strings.
- `Map<String, Object>` is flexible, though consuming code must accept multiple runtime types.
- `Map<String, JsonNode>` is suitable when data is already in JSON tree form and explicit node types must be preserved.
- `Map<String, CustomValue>` is suitable when every entry has a defined Java structure.

`@JsonAnyGetter` does not require every value to be a scalar. Values can be objects or arrays; Jackson will serialize them as nested JSON objects/arrays under their corresponding property names.

Example map:

```java
event.addAttribute("tags", List.of("java", "jackson"));
event.addAttribute("location", Map.of("city", "HCMC", "country", "VN"));
```

The output JSON can be:

```json
{
  "eventId": "EVT-1001",
  "tags": ["java", "jackson"],
  "location": {
    "city": "HCMC",
    "country": "VN"
  }
}
```

The outer map is flattened; the structure of each value is still preserved according to its data type.

## 5. Dynamic Property Names Must Be Valid JSON Names

Map keys become JSON field names. Jackson escapes necessary characters in property names when writing JSON, such as double quotes or backslashes. However, the application should still control keys according to the data contract.

Example keys:

```java
event.addAttribute("display name", "Sensor A");
event.addAttribute("custom\"key", "value");
```

Jackson can escape field names to produce valid JSON. Yet a key that is syntactically valid in JSON is not necessarily valid for business logic. An API may require keys to follow a specific pattern, enforce length limits, forbid internal prefixes, or disallow reserved names.

You should validate keys in the insertion method or business layer:

```java
public void addAttribute(String name, Object value) {
    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("Property name must not be blank");
    }
    if (name.equals("eventId")) {
        throw new IllegalArgumentException("Property name collides with fixed field");
    }
    attributes.put(name, value);
}
```

This example illustrates checking one reserved name. In a real application, you may need a set of reserved names, character rules, length limits, and a case-sensitivity policy.

## 6. Avoiding Key Collisions Between Fixed Properties and Extension Maps

One point requiring special attention is that the map may contain a key matching a regular property of the class.

For example, the object has a fixed property `eventId`, while the map also contains the key `eventId`:

```java
Event event = new Event("EVT-1001");
event.addAttribute("eventId", "OVERRIDE");
```

During serialization, both the regular property and the any-getter entry may emit the field name `eventId` in JSON. A JSON object should not contain duplicate property names because consumers may interpret them differently: some parsers keep the first value, some keep the last value, or reject the payload under a duplicate detection policy.

Jackson should not be relied upon as a conflict-resolution mechanism between an extension map and fixed properties. Prevent collisions before serialization:

- Maintain a reserved names list for fixed fields.
- Reject duplicate keys inside `addAttribute()`.
- Or add a namespace/prefix for extension keys, such as `ext_region`, if the contract allows it.

If the API has a public schema, document clearly which key space is reserved for fixed properties and which is for extension properties. This helps prevent collisions when future DTO versions add new fields.

## 7. Property Ordering When Writing

If the map uses `LinkedHashMap`, iteration order preserves insertion order. Therefore, properties written via `@JsonAnyGetter` typically appear in the map's iteration order, after regular properties in the order chosen by the serializer.

Example:

```java
Map<String, Object> attributes = new LinkedHashMap<>();
attributes.put("first", 1);
attributes.put("second", 2);
attributes.put("third", 3);
```

`HashMap` does not guarantee a stable iteration order. If consumers or snapshot tests require predictable output, choose `LinkedHashMap` or an appropriately ordered map.

However, under the JSON data model, object property order should not carry business meaning. If ordering is part of the data, represent it with a JSON array. Configurations like `@JsonPropertyOrder` can control the order of properties written by databind, but object ordering should not be relied upon as a substitute for arrays.

## 8. Null Values in Extension Maps

A map entry with a `null` value may be serialized as a property with a JSON null value, depending on inclusion policies and serializer configuration:

```java
event.addAttribute("description", null);
```

The JSON may contain:

```json
{
  "eventId": "EVT-1001",
  "description": null
}
```

If the contract wants to omit null entries, you can use an appropriate inclusion configuration on the type or mapper, but you must understand its scope. For example, `@JsonInclude(JsonInclude.Include.NON_NULL)` on a class may affect the class's properties according to inclusion rules; specific behavior for any-getter/map contents also depends on the Jackson version and how the serializer handles maps.

Do not assume that `@JsonInclude` on an any-getter always carries the exact same semantics as placing the annotation on a regular map property. If you need to omit nulls in the extension area, configure and test against your project's exact Jackson version. Another simple approach is to avoid inserting null entries into the map in the business layer.

## 9. JsonAnyGetter Only Controls Serialization

`@JsonAnyGetter` is a mechanism for **writing** dynamic properties out to JSON. It does not automatically collect unknown fields when reading JSON.

If you need both directions, you typically combine:

- `@JsonAnyGetter` to emit map entries as sibling properties during serialization.
- `@JsonAnySetter` to capture properties not mapped to fixed fields during deserialization.

Full example:

```java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;

import java.util.LinkedHashMap;
import java.util.Map;

public class ExtensibleEvent {
    private String eventId;
    private final Map<String, Object> extensions = new LinkedHashMap<>();

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    @JsonAnyGetter
    public Map<String, Object> getExtensions() {
        return extensions;
    }

    @JsonAnySetter
    public void addExtension(String name, Object value) {
        extensions.put(name, value);
    }
}
```

Deserializing JSON:

```json
{
  "eventId": "EVT-1001",
  "region": "north",
  "retryCount": 2
}
```

`eventId` is mapped to the fixed property. Unrecognized fields such as `region` and `retryCount` are passed to the any-setter and stored in `extensions`. When serialized back, `@JsonAnyGetter` emits them as sibling properties, producing a structure similar to the input.

This is a useful pattern for DTOs with an extensible area. However, if you need to distinguish unknown fields from typos, consider your unknown-property policy and validation instead of collecting all fields unconditionally.

## 10. Comparing JsonAnyGetter and JsonAnySetter

| Annotation | Direction | Role | Common Form |
| --- | --- | --- | --- |
| `@JsonAnyGetter` | Serialize: Java → JSON | Takes a map and writes each entry as a JSON object property | Method returning `Map<String, ?>` |
| `@JsonAnySetter` | Deserialize: JSON → Java | Accepts properties not mapped to fixed properties | Method taking `(String name, value)` or suitable map |

The two annotations complement each other but do not replace each other. With only `@JsonAnyGetter`, the map can be written flat, but Jackson does not automatically know to put unknown fields from JSON into the map when reading. With only `@JsonAnySetter`, unknown fields can be collected when reading, but writing the map as sibling properties requires an any-getter.

## 11. JsonAnyGetter Is Not JsonUnwrapped

Both features can produce flat JSON, but they serve different models:

- `@JsonAnyGetter` emits entries of a map as dynamic properties. Property names come from the keys in the map.
- `@JsonUnwrapped` flattens the properties of a child object into the parent object according to naming/prefix/suffix rules. It fits when the child object has a defined Java type.

Example of `@JsonUnwrapped`:

```java
public class Address {
    private String city;
    private String country;
}

public class Customer {
    private String name;

    @JsonUnwrapped(prefix = "address_")
    private Address address;
}
```

The JSON can have `address_city` and `address_country` fields at the same level as `name`. Meanwhile, `@JsonAnyGetter` is suited for a map whose field names are known only at runtime.

Choose `@JsonUnwrapped` when the child object structure has a fixed type; choose `@JsonAnyGetter` when extension properties are stored by dynamic keys.

## 12. Organizing Safe APIs with Extension Areas

An extension area makes a DTO more flexible, but it also makes the API contract less predictable. Clearly define:

1. **Data source:** who is allowed to add dynamic properties — clients, partners, or internal services?
2. **Field names:** are there character rules, length limits, prefixes, or a reserved list?
3. **Value types:** accept all JSON types or only strings/numbers/booleans?
4. **Size:** limit entry count, nested object depth, and total payload size.
5. **Collisions:** how to handle a map key colliding with a fixed field?
6. **Re-reading:** should unknown fields be collected via `@JsonAnySetter` or trigger an error?
7. **Versioning:** when a DTO adds a new fixed property, could it collide with old extension keys?

Do not allow an extension map to override control fields such as `role`, `ownerId`, `status`, or `permissions` if they carry security/business significance. Validate keys and values at the data intake boundary rather than relying on serialization order to decide which value wins.

## 13. When Should You Use JsonAnyGetter?

`@JsonAnyGetter` is appropriate when:

- The JSON contract requires extension properties to sit at the same level as fixed fields.
- Property names are known only at runtime.
- An object has a stable core and dynamic metadata.
- You need to forward extension data without predefining every field.
- Additional data can be managed in a map and validated by specific rules.

You do not necessarily need this annotation if the API contract prefers keeping the map inside an explicit property such as `metadata` or `attributes`. A nested structure often makes it easier to distinguish the extension area from core fields and reduces the risk of name collisions.

If the schema requires strict control, a DTO with explicit fields may be more suitable. If only certain event types have extra properties, subtypes or dedicated DTOs can be used. Choose the JSON structure based on the contract and data-control needs, not merely because an annotation is available.

## 14. Takeaways

- `@JsonAnyGetter` marks an accessor returning a map of extension properties to be serialized.
- Each map entry is written as a sibling property in the JSON object instead of creating a nested map property.
- Map keys become JSON field names; values are serialized according to their respective types.
- Use concrete value types when possible; `Map<String, Object>` is flexible but requires runtime type checking.
- Avoid keys colliding with fixed fields so you do not produce JSON with duplicate property names.
- `LinkedHashMap` provides more stable iteration order, though JSON object property order should not carry business meaning.
- `@JsonAnyGetter` handles serialization only; combine it with `@JsonAnySetter` if you need to collect extension fields during deserialization.
- `@JsonAnyGetter` differs from `@JsonUnwrapped`: one flattens a dynamic map, while the other flattens properties of a child object with a defined type.
- Validate key names, value types, size, and write permissions for extension data at the application layer.

When designing open structures, keep the object's core clear and manage the extension area as a distinct contract. `@JsonAnyGetter` provides a convenient way to represent a map as sibling fields, while controlling field names, collisions, and incoming data remains the application's responsibility.

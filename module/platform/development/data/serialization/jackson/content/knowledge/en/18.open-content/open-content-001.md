# Collecting Extension Properties with JsonAnySetter

In a JSON exchange system, a Java class sometimes knows its core fields in advance but still needs to accept additional fields sent by clients or other service versions. For example, an event may have fixed properties such as `eventId`, `eventType`, and `occurredAt`, while also carrying extra metadata depending on the event type. A device configuration might share common properties like `deviceId` and `name`, yet each device model sends its own options.

Jackson provides the **`@JsonAnySetter`** annotation to collect JSON properties that the target class does not recognize as extension values. This annotation is typically placed on a method that accepts a property name and value, or on a `Map` field. When Jackson encounters a property that does not match a regular property, the any-setter can accept it instead of letting deserialization fail with an unknown property error.

`@JsonAnySetter` is useful when a schema has both a fixed part and an extensible part. It allows preserving data that the current version does not yet understand, supports schema evolution over time, and avoids having to add a new Java field every time an auxiliary property appears in JSON. However, you need to choose the storage data type, constrain accepted names/values, and decide how those properties will be emitted again.

## 1. The Problem: JSON Has Properties Unknown to the Java Class

Suppose an application receives a device configuration:

```json
{
  "deviceId": "sensor-42",
  "name": "Temperature sensor",
  "samplingInterval": 10,
  "calibrationMode": "AUTO",
  "vendorOptions": {
    "precision": 3,
    "sendDiagnostics": true
  }
}
```

The current Java class might declare only two properties:

```java
public class DeviceConfig {
    private String deviceId;
    private String name;

    public String getDeviceId() {
        return deviceId;
    }

    public void setDeviceId(String deviceId) {
        this.deviceId = deviceId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

If the mapper has `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` enabled (usually enabled by default), Jackson may throw an `UnrecognizedPropertyException` when encountering `samplingInterval`, `calibrationMode`, or `vendorOptions`. If this feature is disabled, unknown properties are usually ignored; the application cannot retain the extension data for later processing or recording.

When you want to retain unmodeled properties, you can add an extension storage area and mark the receiving method with `@JsonAnySetter`.

## 2. Using `@JsonAnySetter` on a Method

An any-setter method typically takes two parameters:

- The first parameter is the JSON property name (`String`).
- The second parameter is the property value, with a type chosen by the application.

For example, using `JsonNode` to preserve the JSON data structure:

```java
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;

import java.util.LinkedHashMap;
import java.util.Map;

public class DeviceConfig {
    private String deviceId;
    private String name;
    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    public String getDeviceId() {
        return deviceId;
    }

    public void setDeviceId(String deviceId) {
        this.deviceId = deviceId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    public Map<String, JsonNode> getExtensions() {
        return extensions;
    }
}
```

Reading JSON:

```java
ObjectMapper mapper = new ObjectMapper();
DeviceConfig config = mapper.readValue(json, DeviceConfig.class);

JsonNode interval = config.getExtensions().get("samplingInterval");
JsonNode vendorOptions = config.getExtensions().get("vendorOptions");

System.out.println(interval.intValue());
System.out.println(vendorOptions.path("precision").intValue());
```

Jackson maps `deviceId` and `name` using regular setters. Unrecognized properties are passed to `addExtension(name, value)`. With the `JsonNode` parameter type, the value can be a number, string, boolean, null, object, or array node; nested structures are preserved in the node tree.

`LinkedHashMap` preserves the insertion order of extension properties. This is useful when readable output or stable ordering in test scenarios is needed. By standard, a JSON object should not be treated as a structure where property order carries business meaning; consumers should not depend on that order.

## 3. When Does Jackson Invoke the Any-Setter?

When deserializing a JSON object, Jackson first looks for regular properties that the target class can recognize via fields, setters, writable getters, creators, or annotations. If a property name does not match a known property and is not configured to be ignored, Jackson can pass the value to the any-setter.

```mermaid
flowchart TD
    A[Read FIELD_NAME in JSON] --> B{Does target class have matching property?}
    B -->|Yes| C[Map via regular setter/field/creator]
    B -->|No| D{Is property declared as ignored?}
    D -->|Yes| E[Ignore per ignorals policy]
    D -->|No| F{Is @JsonAnySetter present?}
    F -->|Yes| G[Pass name and value to any-setter]
    F -->|No| H{Is FAIL_ON_UNKNOWN_PROPERTIES enabled?}
    H -->|Yes| I[Throw unknown property error]
    H -->|No| J[Ignore unknown property]
```

The any-setter is a fallback mechanism for unrecognized properties. It does not replace regular setters and does not automatically collect every property. Already declared fields such as `deviceId` are still assigned to their corresponding properties.

If a property name is explicitly marked to be ignored via ignorals configuration, it is handled according to the corresponding ignore policy; you should not rely on the any-setter to collect it again. When you need to store an extension field, avoid simultaneously declaring that field as ignored.

## 4. Choosing a Type for Extension Values

The type of the second parameter determines how Jackson represents unknown values. This is an important decision because it affects processing capability, numeric precision, and later JSON serialization.

### 4.1. Using `JsonNode` When You Need to Preserve JSON Structure

```java
@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    extensions.put(name, value);
}
```

`JsonNode` is suitable when extension values can be any JSON type:

```json
{
  "retryLimit": 5,
  "displayMode": "compact",
  "enabled": true,
  "thresholds": [10, 20, 30],
  "metadata": {
    "source": "partner",
    "labels": ["edge", "temperature"]
  },
  "optionalValue": null
}
```

Each value is stored as an appropriate node. You can check `isNumber()`, `isTextual()`, `isArray()`, `isObject()`, or `isNull()` before using it. This type preserves the distinction between JSON numbers, strings, booleans, objects, arrays, and null.

### 4.2. Using `Object` When You Want Dynamic Java Structures

You can declare the extension area as `Map<String, Object>`:

```java
private final Map<String, Object> extensions = new LinkedHashMap<>();

@JsonAnySetter
public void addExtension(String name, Object value) {
    extensions.put(name, value);
}
```

Jackson uses an untyped deserializer to produce common Java values. Depending on the JSON type and configuration, the result is typically:

| JSON | Typical Java Value |
|---|---|
| string | `String` |
| boolean | `Boolean` |
| integer | `Integer`, `Long`, or an integer type suited to size/configuration |
| floating-point number | Usually `Double` |
| object | `Map` |
| array | `List` |
| null | Java `null` |

The advantage of `Object` is convenience when the application wants to work with standard Java collections and types. The disadvantage is that the concrete type can be unclear, especially for decimal numbers. If you need to preserve decimal precision in untyped data, you can configure `DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS` or choose `JsonNode`.

### 4.3. Using a Concrete Type If All Extensions Share the Same Structure

If every extension value is always a string, you can use `String`. If all extensions are a defined configuration type, using a concrete class can provide better type checking. However, if JSON can contain multiple different value types, a parameter type that is too narrow will cause databinding to fail.

Choose the type according to the actual contract. Do not choose `String` just because it is easy to store if clients can send objects or numbers; do not choose `Object` if the application needs a controlled, strongly typed extension schema.

## 5. Using `@JsonAnySetter` on a Map Field

Jackson also supports placing `@JsonAnySetter` directly on a `Map` field in versions that support field any-setters:

```java
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;

import java.util.LinkedHashMap;
import java.util.Map;

public class PartnerMessage {
    private String messageId;

    @JsonAnySetter
    private final Map<String, JsonNode> extra = new LinkedHashMap<>();

    public String getMessageId() {
        return messageId;
    }

    public void setMessageId(String messageId) {
        this.messageId = messageId;
    }

    public Map<String, JsonNode> getExtra() {
        return extra;
    }
}
```

Jackson puts unrecognized properties into the annotated map. This approach requires less boilerplate if you only need storage. Use an any-setter method when you need to add per-value logic, such as validating names, rejecting disallowed keys, normalizing names, or recording metadata.

Note that the annotated field must be usable by Jackson as an appropriate storage target; a `Map` type is the typical choice. If you need to support multiple Jackson versions or want clearer readability, the two-parameter method is a clear and widely used approach.

## 6. Combining Fixed Properties and Extension Properties

A class often has two data areas:

- **Core properties:** known fields with clear types and validation.
- **Extension properties:** additional fields stored by dynamic name and value.

Example:

```java
public class IntegrationEvent {
    private String eventId;
    private String eventType;
    private Instant occurredAt;
    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    // Getters/setters for fixed properties.

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    public Map<String, JsonNode> getExtensions() {
        return extensions;
    }
}
```

JSON:

```json
{
  "eventId": "evt-100",
  "eventType": "DEVICE_REPORTED",
  "occurredAt": "2026-11-12T09:00:00Z",
  "firmwareVersion": "3.2.1",
  "signalStrength": -61,
  "vendorPayload": {
    "region": "north",
    "flags": ["A", "C"]
  }
}
```

Jackson maps the three core fields to the fixed properties, while `firmwareVersion`, `signalStrength`, and `vendorPayload` are placed into the extensions map. The application can process core fields in a type-safe manner and access an extension only when it understands the meaning of that key.

In the abbreviated example above, you should add constructors and getters/setters matching your project's object creation style, as well as register the Java Time module if using `Instant` with Jackson Databind.

## 7. `@JsonAnySetter` Does Not Automatically Write Extensions Out to JSON

`@JsonAnySetter` only defines how to **read** unknown properties during deserialization. If you want the collected values to be emitted back as top-level properties, Jackson has a companion annotation, **`@JsonAnyGetter`**.

```java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;

public class DeviceConfig {
    private String deviceId;
    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    public String getDeviceId() {
        return deviceId;
    }

    public void setDeviceId(String deviceId) {
        this.deviceId = deviceId;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> any() {
        return extensions;
    }
}
```

When serialized, entries in the map are emitted at the same level as regular properties:

```json
{
  "deviceId": "sensor-42",
  "samplingInterval": 10,
  "calibrationMode": "AUTO",
  "vendorOptions": {
    "precision": 3,
    "sendDiagnostics": true
  }
}
```

Without `@JsonAnyGetter`, the `extensions` map may be serialized as a regular property named `extensions` (depending on getters/visibility and annotations), instead of flattening its entries into top-level fields. Therefore, clearly distinguish between the two goals:

- Want to keep extensions inside a nested object named `extensions`: use a regular getter for the map.
- Want to flatten each entry to the same level as core properties: use `@JsonAnyGetter`.

## 8. Handling Property Name Collisions

When `@JsonAnyGetter` flattens entries to the top level, a key name in the map can collide with a fixed property name. For example, the extension map contains the key `deviceId`, while the class also has a `deviceId` field.

Do not rely on serialization order to resolve conflicts. A JSON object can syntactically contain duplicate names in some parsers, but consumer behavior upon encountering duplicate keys is inconsistent; many parsers keep only one value. That makes the data ambiguous and can introduce security risks.

Reserve a namespace for extensions, for example:

```json
{
  "deviceId": "sensor-42",
  "extensions": {
    "vendorOptions": {
      "precision": 3
    }
  }
}
```

If the contract requires flattening extensions at the top level, reject keys that match core property names and reserved names such as `id`, `type`, and `version`. You can check right inside the any-setter:

```java
private static final Set<String> RESERVED_NAMES = Set.of(
        "deviceId", "eventId", "eventType", "occurredAt"
);

@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    if (RESERVED_NAMES.contains(name)) {
        throw new IllegalArgumentException(
                "Reserved property cannot be stored as an extension: " + name
        );
    }
    extensions.put(name, value);
}
```

The reserved list must reflect the actual contract of the class. If a naming strategy or `@JsonProperty` renames the JSON property, check the key against the corresponding public JSON name, not just the Java field name.

## 9. Handling Duplicate Keys in JSON

JSON text may contain the same property name multiple times, for example:

```json
{
  "deviceId": "sensor-42",
  "vendorMode": "SAFE",
  "vendorMode": "FAST"
}
```

With a standard map, if the any-setter is called multiple times for the same key, the later `put()` operation usually overwrites the earlier value. If duplicate keys are not allowed in the input data, enable duplicate property detection at the parser level appropriate for your Jackson version, such as `StreamReadFeature.STRICT_DUPLICATE_DETECTION` when building `JsonFactory`.

```java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Checking duplicate keys can increase parsing overhead, so choose based on contract requirements and data sources. For sensitive data or behavior-controlling configurations, rejecting duplicate keys is usually more predictable than relying on a "last value wins" rule.

## 10. Differences Between `@JsonAnySetter` and Ignoring Unknown Properties

These two mechanisms solve different needs:

| Mechanism | Behavior on Unknown Property | Retains Data? |
|---|---|---:|
| `@JsonAnySetter` | Passes name and value to extension method/map | Yes |
| `FAIL_ON_UNKNOWN_PROPERTIES` enabled, no any-setter | Throws unknown property error | No |
| `FAIL_ON_UNKNOWN_PROPERTIES` disabled, no any-setter | Ignores unknown property | No |
| `@JsonIgnoreProperties(ignoreUnknown = true)` | Ignores unrecognized property | No |
| `@JsonIgnoreProperties({"legacyField"})` | Ignores specified property | No |

If the goal is **compatibility by preserving new data**, use an any-setter. If the goal is **accepting and discarding out-of-schema data**, use ignore unknown. If the goal is **rejecting unexpected schemas**, keep `FAIL_ON_UNKNOWN_PROPERTIES` enabled and do not declare an any-setter for that type.

Do not enable `ignoreUnknown = true` and expect those fields to still be collected by the any-setter. Once a property is explicitly marked to be ignored, Jackson handles it according to the ignorals policy; choose a clear policy for each class.

## 11. Validating and Limiting Extension Data

Collecting every unknown property is flexible, but it also means input can expand the scope of data the application stores in memory or replays. Never treat every extension as trustworthy simply because the parser could read it.

Useful controls:

- **Key allowlist:** accept only registered extension prefixes or keys, such as `vendor_` or keys in an integration catalog.
- **Size limits:** limit total request size, nesting depth, string length, and collection element count as supported by the parser and HTTP layer.
- **Type checks:** if `samplingInterval` must be an integer, verify the node with `isIntegralNumber()` before using it.
- **Do not bind extensions to arbitrary actions:** do not use client-supplied keys to choose a class to instantiate, a method name to invoke, or a file path.
- **Do not log secrets:** filter tokens, passwords, credentials, and personal data out of extensions before logging or replaying.
- **Define retention policy:** should extensions be preserved across updates or exist only for the current request?

Example of validating an extension:

```java
JsonNode interval = extensions.get("samplingInterval");
if (interval != null) {
    if (!interval.isIntegralNumber() || !interval.canConvertToInt()) {
        throw new IllegalArgumentException(
                "samplingInterval must be a 32-bit integer"
        );
    }

    int seconds = interval.intValue();
    if (seconds < 1 || seconds > 3600) {
        throw new IllegalArgumentException(
                "samplingInterval must be between 1 and 3600"
        );
    }
}
```

Collecting via `@JsonAnySetter` is only the binding step. Structural and business validation still need to be performed afterward.

## 12. Using `@JsonAnySetter` During Schema Evolution

One benefit of an any-setter is allowing older consumer versions to accept new fields without modifying the class every time the schema expands.

For example, the first version of a message:

```json
{
  "eventId": "evt-100",
  "eventType": "DEVICE_REPORTED",
  "temperature": 24.5
}
```

A later version adds:

```json
{
  "eventId": "evt-101",
  "eventType": "DEVICE_REPORTED",
  "temperature": 24.5,
  "humidity": 61.2,
  "firmware": {
    "version": "3.2.1",
    "channel": "stable"
  }
}
```

Older consumers can continue reading the core fields and store `humidity` and `firmware` in the extension map. If the consumer later needs to process `humidity` as core data, a strongly typed property can be added. At that point, the `humidity` field will be mapped to the regular property instead of the any-setter.

An any-setter supports technical compatibility, but it does not automatically solve all versioning issues. If a new field changes the meaning of an old field, alters enum semantics, or introduces new mandatory behavior, an older consumer can still process data incorrectly even if the parser reports no error. Event/API contracts still need versioning rules and documentation.

## 13. Re-emitting JSON with `@JsonAnyGetter`

When a system acts as a gateway or proxy, it may need to read a message, modify core fields, and then write back all unknown extensions. Combining `@JsonAnySetter` and `@JsonAnyGetter` makes this straightforward:

```java
DeviceConfig config = mapper.readValue(incomingJson, DeviceConfig.class);

config.setName("Normalized device name");

String outgoingJson = mapper.writeValueAsString(config);
```

Extension fields are emitted back at the same level if the map is exposed via `@JsonAnyGetter`. Even so, a round-trip does not guarantee preservation of the original text:

- Original whitespace and formatting are not preserved.
- Number representations may be normalized.
- Field ordering may differ.
- Fields that were ignored or moved into regular properties may be emitted differently.
- Duplicate keys may have been merged if the map stores entries by key.

If the requirement is to preserve the exact original JSON bytes, Tree Model or a POJO with an any-setter is not a raw document storage solution; you need to store the raw bytes/string or design a proxy layer that does not parse the body.

## 14. When Should You Use `@JsonAnySetter` vs. Other Approaches?

| Scenario | Appropriate Approach |
|---|---|
| Stable core fields plus some unknown extension fields | `@JsonAnySetter` with `Map<String, JsonNode>` |
| Need to store extensions as dynamic Java types | `Map<String, Object>` and consider numeric coercion |
| Need to ignore all out-of-schema fields | Disable `FAIL_ON_UNKNOWN_PROPERTIES` or use `@JsonIgnoreProperties(ignoreUnknown = true)` |
| Need to reject out-of-schema fields | Keep `FAIL_ON_UNKNOWN_PROPERTIES` enabled and do not use an any-setter |
| Extensions have a fixed schema important to business logic | Create strongly typed properties/DTOs or a dedicated extension class |
| Need to write extensions at the same level as core properties | Combine with `@JsonAnyGetter` |
| Need to preserve exact JSON text/bytes | Store raw input; do not rely on round-tripping through objects/trees |
| Need to stream large dynamic structures | Use the Streaming API and process tokens selectively |

## 15. Complete Example: Collecting and Re-emitting Extensions

The following example uses `JsonNode` to preserve JSON types, `@JsonAnySetter` to capture unknown fields, and `@JsonAnyGetter` to write them back at the same level:

```java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.LinkedHashMap;
import java.util.Map;

public class ExtensibleMessage {
    private String id;
    private String type;
    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        if ("id".equals(name) || "type".equals(name)) {
            throw new IllegalArgumentException("Reserved property: " + name);
        }
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> any() {
        return extensions;
    }
}

class Example {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        String json = """
                {
                  "id": "msg-42",
                  "type": "DEVICE_STATUS",
                  "batteryPercent": 87,
                  "capabilities": ["BLE", "WIFI"],
                  "vendor": {"region": "north", "revision": 2}
                }
                """;

        ExtensibleMessage message = mapper.readValue(
                json,
                ExtensibleMessage.class
        );

        JsonNode battery = message.any().get("batteryPercent");
        if (battery != null && battery.isIntegralNumber()) {
            System.out.println("Battery: " + battery.intValue());
        }

        String roundTrip = mapper.writeValueAsString(message);
        System.out.println(roundTrip);
    }
}
```

In production code, `ExtensibleMessage` and the example runner class should be placed in separate files; the snippet above combines them for illustration. If using Java modules or separate packages, add appropriate imports and visibility. You can add validation for `id`, `type`, and allowed extensions before processing or re-emitting the message.

## 16. Common Mistakes

### 16.1. Expecting the Any-Setter to Be Called for Known Properties

Regular properties are mapped via setters/fields/creators. The any-setter is only a fallback path for unrecognized properties. If you want to customize how a declared field is handled, use a setter, custom deserializer, or an appropriate mechanism for that property.

### 16.2. Using `Map<String, Object>` and Assuming All Numbers Are `BigDecimal`

Floating-point values in untyped binding typically become `Double`. If exact decimals are required, enable `USE_BIG_DECIMAL_FOR_FLOATS` or use `JsonNode` and call `decimalValue()` when the node is numeric.

### 16.3. Forgetting `@JsonAnyGetter` When Wanting Top-Level Output

The any-setter only collects data when reading. To flatten the map into sibling JSON properties, `@JsonAnyGetter` is required. Otherwise, the map may be written as a nested field depending on getters and visibility.

### 16.4. Allowing Extension Keys to Overwrite or Duplicate Core Properties

Duplicate field names can produce ambiguous JSON or cause consumers to pick different values. Reserve namespaces, check reserved names, and avoid duplicate keys.

### 16.5. Collecting Data Without Limits

A client could send a huge number of keys or deeply nested objects. Limit request size, depth, element counts, and allowed keys; do not store arbitrary unvalidated data into databases or logs.

### 16.6. Confusing Extension Collection with Extension Validation

Jackson only moves data into the map. It does not know whether `samplingInterval` is within the allowed range or whether `vendorOptions` has a valid structure under the partner contract. Perform type checks and business rule validation after binding.

### 16.7. Thinking That Round-Trip Preserves Original JSON Text

The any-setter stores the value structure, not the original text. If you need to preserve exact whitespace, ordering, duplicate keys, or numeric formatting, store the raw JSON separately.

`@JsonAnySetter` creates a controlled intake point for properties that the current Java model does not yet know. Combining it with a storage area like `Map<String, JsonNode>` preserves JSON structure flexibly; use `Map<String, Object>` when you want dynamic Java types and accept untyped binding rules. If you need to emit entries back as top-level properties, pair it with `@JsonAnyGetter`. Keep core fields strongly typed, protect reserved names, constrain extension keys/values, and validate data before use. An any-setter makes schema evolution easier, but it does not replace versioning, authorization, and validation design for your JSON contract.

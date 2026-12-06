# Distinguishing Retained Extension Data from Ignored Properties

In an API with an open structure, a client may send additional properties that the current server version does not yet know. Jackson needs a clear policy for these properties: reject the payload, ignore them, or retain them so the application can read and emit them again.

These three approaches have different semantics. By default, Jackson usually raises an error when encountering an unmapped property. The **@JsonIgnoreProperties(ignoreUnknown = true)** annotation allows ignoring unknown properties, but that data is lost from the Java object. The **@JsonAnySetter** annotation can collect unknown properties into a Map; combined with **@JsonAnyGetter**, the application can write them back to JSON at the same level as regular properties.

Choosing the right policy balances version compatibility, data preservation, and schema control.

## 1. Known Properties and Unknown Properties

Suppose the server currently has a DTO:

~~~java
public class EventRequest {
    private String eventId;
    private String eventType;

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }
}
~~~

The server knows two properties: eventId and eventType. A newer client may send additional ones:

~~~json
{
  "eventId": "evt-42",
  "eventType": "USER_CREATED",
  "priority": 3,
  "sourceRegion": "ap-southeast-1"
}
~~~

The first two fields are mapped into the DTO. The latter two do not yet have corresponding properties in the current Java class.

An unknown property is not necessarily invalid data. It might be:

- A new field added in a newer API version.
- Metadata attached by an intermediary system.
- Partner-specific extension properties.
- Data that the current service only needs to forward without interpreting.

However, it could also be a typo or an unpermitted field. Therefore, you should not assume by default that every unfamiliar property should be accepted.

## 2. Default Behavior: Rejecting Unknown Properties

In a typical Jackson Databind configuration, **DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES** is enabled by default. If JSON contains a key that Jackson cannot map to any property and there is no other mechanism to handle unknown properties, deserialization will fail.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

EventRequest request = mapper.readValue(
    """
    {
      "eventId": "evt-42",
      "eventType": "USER_CREATED",
      "priority": 3
    }
    """,
    EventRequest.class
);
~~~

If EventRequest does not declare priority, Jackson may throw UnrecognizedPropertyException, a subtype of JsonMappingException.

Strict mode is suitable when:

- The API contract is closed and every field must be declared.
- You want to catch typos such as eventTye instead of silently ignoring them.
- The payload must be strictly validated before entering the domain.
- Accepting extra fields could impact security or business logic.

If the server needs to stay compatible with newer clients, you can choose one of the strategies below.

## 3. Ignoring Unknown Properties with @JsonIgnoreProperties

If the server only needs known fields and does not need to retain extensions, you can use:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public class EventRequest {
    private String eventId;
    private String eventType;

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }
}
~~~

When reading a payload with additional priority and sourceRegion fields, Jackson assigns the two known properties and discards the remaining ones.

The resulting object only contains:

~~~text
eventId   = "evt-42"
eventType = "USER_CREATED"
~~~

If this object is serialized back to JSON, the two originally unknown fields do not appear because they were never stored in the object.

### 3.1. Ignoring Means Losing Data

Suppose a gateway reads a message from a new client, then writes the message out again to forward it to the next service. If the gateway uses ignoreUnknown = true, extension fields are discarded as soon as deserialization occurs.

~~~text
Input JSON
  eventId
  eventType
  priority       <--- unknown
  sourceRegion   <--- unknown
       |
       v
EventRequest
  eventId
  eventType
       |
       v
Output JSON
  eventId
  eventType
~~~

This may be the right behavior for an endpoint that only cares about those two fields. However, it is unsuitable for a proxy or gateway responsible for forwarding data without losing metadata.

### 3.2. Ignoring Unknown Properties at the ObjectMapper Level

You can disable the feature on the mapper:

~~~java
ObjectMapper mapper = new ObjectMapper()
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

This approach broadly affects all classes read using that mapper. A typo in any DTO may also be ignored without raising an error.

If only one DTO has an open schema, a class-level annotation scopes the policy much more clearly than a global setting.

### 3.3. Do Not Confuse with @JsonIgnoreProperties(value = ...)

The annotation can also specify concrete property names to ignore:

~~~java
@JsonIgnoreProperties({"internalNote", "legacySecret"})
public class EventRequest {
    // ...
}
~~~

This is a list of known properties or specific names to ignore. It differs from ignoreUnknown = true, which allows ignoring any unrecognized property.

Intentionally ignoring properties can be necessary when a DTO must neither accept nor emit a particular field. Be clear about whether you need a policy to exclude specific fields or a policy to accept an open schema.

## 4. Retaining Extension Properties with @JsonAnySetter

When you want to collect unknown properties instead of discarding them, use **@JsonAnySetter**. This annotation marks a method that accepts a property name and its value.

~~~java
import com.fasterxml.jackson.annotation.JsonAnySetter;
import java.util.LinkedHashMap;
import java.util.Map;

public class EventRequest {
    private String eventId;
    private String eventType;

    private final Map<String, Object> extensions = new LinkedHashMap<>();

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    @JsonAnySetter
    public void addExtension(String name, Object value) {
        extensions.put(name, value);
    }

    public Map<String, Object> getExtensions() {
        return extensions;
    }
}
~~~

When Jackson encounters priority or sourceRegion, it finds no known property and therefore invokes:

~~~java
addExtension("priority", 3);
addExtension("sourceRegion", "ap-southeast-1");
~~~

The Java object retains the extension values in the Map. Regular properties are still mapped via getters/setters or annotations as before.

### 4.1. @JsonAnySetter Does Not Create Separate Java Properties per Key

Dynamic keys are stored together in the Map. The application can access them:

~~~java
Object priority = request.getExtensions().get("priority");
Object sourceRegion = request.getExtensions().get("sourceRegion");
~~~

This works well when the number or names of extension fields are not fixed across versions.

You can write dedicated handling methods to extract the expected type and validate it:

~~~java
Object rawPriority = request.getExtensions().get("priority");

if (rawPriority instanceof Number number) {
    int priority = number.intValue();
    // Validate priority limits according to business rules
}
~~~

Do not cast directly without knowing what data clients send. Values in the Map can be String, Number, Boolean, Map, List, or null depending on JSON structure and Databind configuration.

## 5. Re-emitting Extension Properties with @JsonAnyGetter

**@JsonAnySetter** handles the read direction. To emit keys in the Map as sibling properties in JSON, use **@JsonAnyGetter**:

~~~java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import java.util.LinkedHashMap;
import java.util.Map;

public class EventRequest {
    private String eventId;
    private String eventType;

    private final Map<String, Object> extensions = new LinkedHashMap<>();

    // Getters/setters for eventId and eventType

    @JsonAnySetter
    public void addExtension(String name, Object value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, Object> extensionProperties() {
        return extensions;
    }
}
~~~

With the payload:

~~~json
{
  "eventId": "evt-42",
  "eventType": "USER_CREATED",
  "priority": 3,
  "sourceRegion": "ap-southeast-1"
}
~~~

Jackson reads the two known fields into dedicated properties and stores the remaining two fields in extensions. When serializing, @JsonAnyGetter places the Map entries back at the same level:

~~~json
{
  "eventId": "evt-42",
  "eventType": "USER_CREATED",
  "priority": 3,
  "sourceRegion": "ap-southeast-1"
}
~~~

If you have only @JsonAnySetter without @JsonAnyGetter, the data stays in the Java object but is not automatically flattened back to JSON as shown above. If the Map has an unignored regular getter, it may be serialized as a separate property like extensions; that is a different structure from keeping extension keys at the outer level.

## 6. Storing Extension Values as Object or JsonNode?

There are two common choices for the Map's value type.

### 6.1. Map<String, Object>

~~~java
private final Map<String, Object> extensions = new LinkedHashMap<>();

@JsonAnySetter
public void addExtension(String name, Object value) {
    extensions.put(name, value);
}
~~~

Jackson Databind maps JSON into generic Java types. Common results include:

| JSON value | Common Generic Java Type |
|---|---|
| "text" | String |
| true / false | Boolean |
| 123 | Integer type suited to value/configuration |
| 12.5 | Decimal type per configuration |
| null | null |
| {"a":1} | Map |
| [1,2] | List |

The advantage is ease of manipulation with Java collections and direct handoff to application logic. The disadvantage is that nested JSON structures become schema-less Maps/Lists; numeric types may depend on mapper features and settings.

If you need to preserve decimal precision in untyped values, consider **DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS**. For large integers, consider **USE_BIG_INTEGER_FOR_INTS**. These settings control how Jackson produces Java numeric types when there is no concrete target type.

### 6.2. Map<String, JsonNode>

If you need to preserve open JSON structure as nodes, you can use JsonNode:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    extensions.put(name, value);
}

@JsonAnyGetter
public Map<String, JsonNode> extensionProperties() {
    return extensions;
}
~~~

This approach lets you clearly distinguish:

- isTextual()
- isNumber()
- isBoolean()
- isObject()
- isArray()
- isNull()

Example reading a nested extension:

~~~java
JsonNode metadata = request.extensionProperties().get("metadata");

if (metadata != null && metadata.isObject()) {
    String region = metadata.path("region").asText(null);
    JsonNode labels = metadata.path("labels");
}
~~~

JsonNode fits when the server needs to retain or inspect an open structure without mapping it to a concrete class yet. However, it does not preserve exact original bytes, whitespace, escape sequences, or original numeric formatting; it preserves the JSON structure and values as a tree.

### 6.3. Which Type Should You Choose?

| Need | Appropriate Type |
|---|---|
| Application needs to operate on Java values | Map<String, Object> |
| Need to inspect node types and nested JSON structures | Map<String, JsonNode> |
| Extension schema is known and stable | Map with concrete value type or dedicated DTO |
| Need to preserve exact original bytes/text | Store raw payload separately, not just Map/JsonNode |

No single Map type fits every situation. Choose based on how the application will read, validate, and forward extension data.

## 7. Complete Example Retaining Extension Data

The example below uses JsonNode to preserve the structural types of extension values:

~~~java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

public class PartnerEvent {
    private static final Set<String> RESERVED_NAMES =
        Set.of("eventId", "eventType");

    private String eventId;
    private String eventType;

    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    @JsonProperty("eventId")
    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    @JsonProperty("eventType")
    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        if (RESERVED_NAMES.contains(name)) {
            throw new IllegalArgumentException(
                "Extension name is reserved: " + name
            );
        }

        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> extensionProperties() {
        return Collections.unmodifiableMap(extensions);
    }
}
~~~

Reading JSON:

~~~java
ObjectMapper mapper = new ObjectMapper();

PartnerEvent event = mapper.readValue(
    """
    {
      "eventId": "evt-42",
      "eventType": "USER_CREATED",
      "priority": 3,
      "metadata": {
        "region": "ap-southeast-1",
        "labels": ["new", "partner"]
      }
    }
    """,
    PartnerEvent.class
);
~~~

Reading extensions:

~~~java
JsonNode priority = event.extensionProperties().get("priority");
JsonNode metadata = event.extensionProperties().get("metadata");

int priorityValue = priority.intValue();
String region = metadata.path("region").asText();
~~~

Writing back:

~~~java
String output = mapper.writeValueAsString(event);
~~~

Extensions will reappear at the outer level of the JSON object. Ordering and text formatting may differ from the original source; the goal here is to preserve structure and values, not byte-for-byte identity.

## 8. Constraining Property Names and Avoiding Collisions

@JsonAnyGetter flattens the Map to the same level as regular properties. Therefore, keys in the Map should not collide with declared property names.

For example, if the object has a property eventId, and the Map also contains the key eventId, serialization could emit two keys with the same name or produce output dependent on configuration/processing order. That makes the payload confusing and can be interpreted inconsistently by consumers.

Reserve a set of names for extensions and reject occupied names:

~~~java
private static final Set<String> RESERVED_NAMES =
    Set.of("eventId", "eventType");
~~~

In large applications, reserved names can be managed centrally, or extensions can be placed inside a dedicated namespace like extensions if the API contract permits. A nested namespace avoids colliding with new properties added in future versions, though the JSON structure differs from the flattened any-getter approach.

You also need a policy for when incoming JSON contains the same key multiple times. A standard Map holds only one entry per key; earlier values may be overwritten. If duplicate keys pose a security or integrity issue, detect and reject them during reading instead of relying on a Map to retain history.

## 9. Unknown Properties and API Version Compatibility

Retaining extension data is one way to support forward compatibility: an older server version can read payloads from newer clients while keeping fields it does not yet understand.

For example:

- Client v1 sends eventId, eventType.
- Client v2 adds priority.
- Client v3 adds metadata.

Server v1 using @JsonAnySetter can retain priority and metadata even without business logic for them. When forwarding, @JsonAnyGetter re-emits those fields.

However, retaining them is not synonymous with understanding or supporting them. The server still needs to:

- Never use unvalidated extension fields for security or access-control decisions.
- Control the size and depth of extension data.
- Maintain versioning and allowlist policies for fields that business logic actually consumes.
- Avoid re-emitting sensitive data or internal metadata to unauthorized consumers.
- Define which extensions are retained only for forwarding, which are processed, and which must be rejected.

For public APIs, accepting every unfamiliar field may lead clients to assume the server already understands that field. API documentation should state clearly whether extension fields are retained, ignored, or rejected.

## 10. Security When Retaining Extension Data

A Map accepting every unknown key creates a flexible data area, yet it also expands the input surface.

Key principles:

1. Limit request size and extension data size.
2. Limit nested object/array depth.
3. Never automatically bind extensions into arbitrary classes based on client-supplied class names.
4. Never use unvalidated extensions to decide permissions, roles, or access policies.
5. Filter internal keys or keys that could collide with standard properties.
6. Validate types and value ranges before using extensions in business logic.
7. When forwarding payloads, determine which consumers are permitted to receive each metadata group.

In particular, do not enable broad polymorphic default typing just to handle open data. Extension data should be held as ordinary JSON values (JsonNode, Map/List, or scalar) and then converted to concrete types via allowlist rules when needed.

## 11. Testing Retained and Ignored Properties

Explicitly test the chosen policy. For example, with a class using @JsonAnySetter and @JsonAnyGetter:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class PartnerEventTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void retainsUnknownPropertiesAndWritesThemBack() throws Exception {
        String json = """
            {
              "eventId": "evt-42",
              "eventType": "USER_CREATED",
              "priority": 3,
              "metadata": {
                "region": "ap-southeast-1"
              }
            }
            """;

        PartnerEvent event = mapper.readValue(json, PartnerEvent.class);

        assertEquals("evt-42", event.getEventId());
        assertTrue(event.extensionProperties().containsKey("priority"));

        JsonNode metadata = event.extensionProperties().get("metadata");
        assertEquals("ap-southeast-1", metadata.path("region").asText());

        JsonNode output = mapper.readTree(
            mapper.writeValueAsString(event)
        );

        assertEquals(3, output.path("priority").intValue());
        assertEquals(
            "ap-southeast-1",
            output.path("metadata").path("region").asText()
        );
    }
}
~~~

For a DTO using @JsonIgnoreProperties(ignoreUnknown = true), tests should verify that unfamiliar fields do not fail deserialization and do not appear in re-serialized JSON. For the default configuration, tests should verify that payloads with undeclared fields are rejected.

These tests clarify the difference among the three policies: fail, ignore, and retain.

## 12. Comparing Mechanisms for Handling Unknown Properties

| Mechanism | Deserialize Unknown Property | Retained in Object? | Re-serialization |
|---|---|---|---|
| Default FAIL_ON_UNKNOWN_PROPERTIES | Fails with error | No | No complete object from invalid payload |
| @JsonIgnoreProperties(ignoreUnknown = true) | Ignored | No | Unknown fields do not appear |
| Disable FAIL_ON_UNKNOWN_PROPERTIES mapper-wide | Ignored | No | Unknown fields do not appear |
| @JsonAnySetter | Collected into Map | Yes | Only if a matching serialization mechanism exists |
| @JsonAnySetter + @JsonAnyGetter | Collected into Map | Yes | Flattens Map into sibling properties |

Choose according to your application's intent:

- **Fail:** closed contract, want to detect out-of-schema data.
- **Ignore:** only known fields are needed, no need to forward unfamiliar data.
- **Retain:** gateway, proxy, adapter, or open-schema system needs to preserve data it does not understand.

## 13. Choosing the Extension Structure in an API

There are two common contract styles.

### 13.1. Extensions Flattened via Any-Getter

~~~json
{
  "eventId": "evt-42",
  "eventType": "USER_CREATED",
  "priority": 3,
  "sourceRegion": "ap-southeast-1"
}
~~~

The advantage is a compact payload and compatibility with existing APIs. The disadvantage is that extension keys can collide with standard properties in the future.

### 13.2. Extensions Nested Inside a Dedicated Object

~~~json
{
  "eventId": "evt-42",
  "eventType": "USER_CREATED",
  "extensions": {
    "priority": 3,
    "sourceRegion": "ap-southeast-1"
  }
}
~~~

The advantage is a clear namespace, reducing collision risk. The DTO can declare:

~~~java
private Map<String, JsonNode> extensions;
~~~

This structure does not require @JsonAnyGetter if you want the Map to appear under the extensions key as a regular property. Pick one structure and publish it clearly in the API schema; do not let the server flatten in some payloads and nest in others depending on the input.

## 14. Takeaways

- Unknown properties can be rejected, ignored, or retained; the three choices have different consequences.
- By default, Jackson typically enables FAIL_ON_UNKNOWN_PROPERTIES, so unmapped properties can cause UnrecognizedPropertyException.
- @JsonIgnoreProperties(ignoreUnknown = true) discards unfamiliar fields without keeping them in the object.
- @JsonAnySetter accepts unknown property names and values, typically storing them in a Map.
- @JsonAnyGetter flattens Map entries into sibling properties during serialization.
- Map<String, Object> is convenient for Java values; Map<String, JsonNode> preserves JSON structure more explicitly.
- Retaining extension data does not mean the server understands or trusts it; you still must validate, limit size, and control forwarding.
- Avoid extension keys colliding with standard properties and define a policy for duplicate keys.
- Use fail for closed schemas, ignore when unfamiliar data is unneeded, and retain when forwarding or preserving extensions is required.

# Evaluating How to Update Collections, Maps, and Immutable Objects

When Jackson reads JSON into a new object, it constructs state from the input data. However, many applications need to update an existing object: keeping unsent fields, modifying a few fields, adding elements to a collection, or updating some keys in a map. This is a different problem from regular deserialization because the outcome depends on the current state and policies for missing fields, null, or new values.

Jackson supports updating objects via **ObjectReader.readerForUpdating()** and **ObjectMapper.updateValue()**. For nested properties, the **@JsonMerge** annotation can request merging data into the existing value instead of replacing the entire property. Still, collections, maps, and immutable objects have distinct characteristics. Lists are typically merged by appending elements; Maps are merged by key; mutable POJOs can be updated property by property; whereas records and immutable value objects need to be reconstructed as new instances.

To choose the right mechanism, clarify the goal: replacing the whole value, merging contents, skipping null, deleting via null, or creating a new object from old state and incoming changes. Do not treat every Jackson update mechanism as the same kind of merge.

## 1. Fresh deserialization vs. updating an existing object

Normal JSON reading creates a new object:

~~~java
UserProfile profile = mapper.readValue(json, UserProfile.class);
~~~

If you already have a profile and want to apply new data onto it, you can use:

~~~java
UserProfile updated = mapper.readerForUpdating(profile)
        .readValue(json);
~~~

readerForUpdating(profile) creates an ObjectReader bound to the target object. Jackson uses deserializers to update that object according to the properties present in the input. With a typical mutable bean, properties absent from JSON usually remain unchanged; sent properties are processed according to their deserialization and merge rules.

Example:

~~~java
public class UserProfile {
    private String displayName;
    private String email;
    private boolean active;

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }
    public String getEmail() { return email; }
    public void setEmail(String value) { email = value; }
    public boolean isActive() { return active; }
    public void setActive(boolean value) { active = value; }
}
~~~

The current object has displayName = "An Nguyen", email = "an@example.com", and active = true. Update JSON sends only:

~~~json
{
  "displayName": "An N."
}
~~~

After calling readerForUpdating(), displayName is changed to An N., while email and active remain unchanged because they did not appear in the JSON.

### 1.1. readerForUpdating() and updateValue()

The two APIs have similar goals but different inputs:

~~~java
// Read JSON text directly into an existing object.
mapper.readerForUpdating(existing).readValue(jsonText);

// Update from a Java object or JsonNode.
mapper.updateValue(existing, overrides);
~~~

readerForUpdating() accepts JSON data through readValue() overloads. updateValue() accepts a Java object as the override source; Jackson passes that source through internal token machinery and applies it onto the target. If overrides is a JsonNode, the node can serve as the data structure for the update. If overrides is a String, Jackson treats it as a Java string value, without parsing its text as JSON.

updateValue() returns the updated value; for mutable objects, this is usually the target passed in. Do not assume every target type can be updated in place. In particular, immutable objects require a strategy to create a new instance.

## 2. Three states to distinguish during updates

In an update request, each property can fall into one of three situations:

| JSON state | Common meaning in update |
|---|---|
| Field absent | No change requested for that field; keep current value. |
| Field present with null | Null value sent; depending on null policy, may set null, skip, or reject. |
| Field present with value | Replace or merge depending on property type and configuration. |

For example, {} makes no request to update nickname; {"nickname":null} has the field present with null; {"nickname":"An"} sends a new value.

This distinction is critical for PATCH APIs. If a client sends null to clear a value, configuring Nulls.SKIP prevents the request from fulfilling that intent. If the client expects null to mean "do not update", Nulls.SKIP may be appropriate.

## 3. Default behavior: nested object properties are usually replaced

Suppose a bean has a nested object property:

~~~java
public class Address {
    private String city;
    private String district;
    private String postalCode;
    // Getters/setters.
}

public class CustomerProfile {
    private String name;
    private Address address;
    // Getters/setters.
}
~~~

The current object has an address with city = "Ho Chi Minh City", district = "District 1", and postalCode = "700000". Update JSON:

~~~json
{
  "address": {
    "city": "Thu Duc City"
  }
}
~~~

Without enabling merge for the address property, Jackson by default deserializes the address value into a new object and assigns it to the property. The new object contains only the provided data and defaults for the rest. The old district and postalCode can be lost because the entire address was replaced.

Calling readerForUpdating(customer) does not automatically mean every child object is recursively updated into its old instance. To keep unsent child properties, configure merge on the corresponding property.

## 4. Using @JsonMerge for object properties

@JsonMerge instructs Jackson to merge new JSON content into the existing property value, provided the property type and deserializer support updating. For mutable POJOs, Jackson can update properties inside the existing object instead of replacing the entire reference.

~~~java
import com.fasterxml.jackson.annotation.JsonMerge;

public class CustomerProfile {
    private String name;

    @JsonMerge
    private Address address;

    // Getters/setters.
}
~~~

With the same JSON {"address":{"city":"Thu Duc City"}}, Jackson updates city inside the existing Address; district and postalCode keep their old values. @JsonMerge does not mean every Java type can be updated. The property must have an existing value suitable for merging, and the deserializer must support update semantics.

### 4.1. @JsonMerge is not a general-purpose deep merge

Merging follows the rules of the deserializer for that specific type. It is not an arbitrary recursive algorithm over every object graph, nor does it automatically resolve identity, cyclic references, or business conflicts. If a property inside Address is itself a collection/map, evaluate its merge semantics separately.

If the current property is null, Jackson has no old object to update; normally it must instantiate a new value from the input. If a type cannot be updated in place, the outcome depends on the deserializer. Verify behavior with the actual types.

## 5. Updating Collections: replace or append?

Collections have multiple interpretations when updating. For a List<String> property, incoming JSON might mean replacing the whole list, appending elements to the end, merging by logical key, or updating by index position. Jackson cannot automatically infer business meanings such as "merge users sharing the same ID" or "delete elements missing from JSON".

### 5.1. Default: collection property is replaced

~~~java
public class Team {
    private List<String> members = new ArrayList<>();

    public List<String> getMembers() { return members; }
    public void setMembers(List<String> members) { this.members = members; }
}
~~~

Suppose the old list is [An, Binh, Chi] and JSON sends:

~~~json
{"members": ["Dung"]}
~~~

When the property is not annotated for merge, Jackson deserializes a new collection and assigns it to members. As a result, the list contains only Dung. This is usually the right semantics for PUT or when a field represents the full current set of elements.

### 5.2. @JsonMerge with List typically appends elements

~~~java
public class Team {
    @JsonMerge
    private List<String> members = new ArrayList<>();

    public List<String> getMembers() { return members; }
    public void setMembers(List<String> members) { this.members = members; }
}
~~~

With the same old state and JSON {"members":["Dung"]}, collection merge usually adds incoming elements to the existing collection:

~~~text
Before: [An, Binh, Chi]
Input:  [Dung]
After:  [An, Binh, Chi, Dung]
~~~

This is an append operation, not merging by index and not automatically deduplicating. If the same request is sent twice, Dung may appear twice. Therefore, @JsonMerge on a List is only suitable when "append new elements" is what the API intends.

### 5.3. Collection merge does not mean merge by ID

Suppose a collection holds order lines:

~~~java
public record OrderLine(String lineId, String productCode, int quantity) {
}
~~~

JSON sending a line with lineId = "line-1" does not mean Jackson will locate the old line with the same ID and update it. @JsonMerge does not know lineId is a business key. The collection deserializer handles elements per collection behavior, usually appending new values.

If upsert by ID is required, implement it in the service/domain layer:

1. Index existing elements in a map by ID.
2. Iterate through patch elements.
3. If the ID already exists, construct/update the element per business rules.
4. If the ID does not exist, add the new element if permitted.
5. Handle missing elements according to deletion or retention policy.

Do not use append semantics as a substitute for upsert semantics.

## 6. Updating Maps by key

Maps have a key-value structure, so merge semantics are more natural than for collections. When a Map property is marked with @JsonMerge, Jackson can merge new entries into the existing map:

~~~java
public class RuntimeConfig {
    @JsonMerge
    private Map<String, String> labels = new LinkedHashMap<>();

    public Map<String, String> getLabels() { return labels; }
    public void setLabels(Map<String, String> labels) { this.labels = labels; }
}
~~~

Old map:

~~~text
language -> vi
theme    -> light
region   -> ap-southeast
~~~

JSON:

~~~json
{
  "labels": {
    "theme": "dark",
    "timezone": "Asia/Ho_Chi_Minh"
  }
}
~~~

After merging, the map preserves unsent keys and updates/adds keys from input:

~~~text
language -> vi
theme    -> dark
region   -> ap-southeast
timezone -> Asia/Ho_Chi_Minh
~~~

For existing keys, the new value usually replaces the old value. For new keys, the entry is added. This is key-based Map merging, not positional merging.

### 6.1. Map values as objects

If a map has POJO values, e.g., Map<String, NotificationSettings>, consider both map semantics and value semantics. @JsonMerge on the map property requests merging the map; whether an existing value is deeply updated or replaced still depends on how the deserializer handles values and merge settings on that type.

~~~java
public class NotificationSettings {
    private boolean emailEnabled;
    private boolean smsEnabled;
    // Getters/setters.
}

public class UserSettings {
    @JsonMerge
    private Map<String, NotificationSettings> channels = new LinkedHashMap<>();
    // Getters/setters.
}
~~~

If input only updates emailEnabled for key primary, do not assume the old object's smsEnabled is guaranteed to be preserved without testing the value deserializer's merge behavior. When deep merging is critical, explicitly design/test each layer or perform merging in the service with clear logic.

### 6.2. Map does not treat null as key deletion automatically

With JSON {"labels":{"theme":null}}, the map may receive key theme with value null per the null policy. This differs from deleting the entry from the map. If null should mean deleting the key, handle it explicitly in service/patch logic or a custom deserializer. Do not assume @JsonMerge turns null into a remove operation.

## 7. @JsonMerge for Collection and Map together

A combined example:

~~~java
public class ProjectSettings {
    private String projectName;

    @JsonMerge
    private List<String> tags = new ArrayList<>();

    @JsonMerge
    private Map<String, String> properties = new LinkedHashMap<>();

    // Getters/setters.
}
~~~

Initial state:

~~~text
projectName = "Billing"
tags        = [java, backend]
properties  = {region=ap-southeast, mode=stable}
~~~

Input:

~~~json
{
  "tags": ["jackson"],
  "properties": {
    "mode": "strict",
    "timezone": "UTC"
  }
}
~~~

After updating per merge semantics:

~~~text
projectName = "Billing"                 // missing field: kept unchanged
tags        = [java, backend, jackson]  // collection: appended
properties  = {                         // map: merged by key
  region=ap-southeast,
  mode=strict,
  timezone=UTC
}
~~~

A single JSON request can apply different rules to different property types. Scalar fields update when present; collections append; maps merge by key. This is a specific policy, not a universal rule for every API. If an API wants lists replaced while maps are merged, annotate @JsonMerge only on the map.

## 8. Null policies when updating collections and Maps

@JsonMerge controls merging structured values; it does not define the meaning of JSON null on its own. Jackson offers @JsonSetter and Nulls to choose behavior when a property or element receives null.

### 8.1. Keeping current value when property receives null

~~~java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class ProjectSettings {
    @JsonMerge
    @JsonSetter(nulls = Nulls.SKIP)
    private List<String> tags = new ArrayList<>();
}
~~~

With {"tags":null}, Jackson skips assigning null and preserves the current list. This fits if null is defined as "do not update".

### 8.2. Converting null to an empty collection

~~~java
@JsonSetter(nulls = Nulls.AS_EMPTY)
private List<String> tags = new ArrayList<>();
~~~

AS_EMPTY requests using the empty value supplied by the deserializer for that type. For collections, that is usually an empty collection. If applied to a property without merge, it can replace the old list with an empty list; if merge is enabled, verify behavior for your specific type and Jackson version.

### 8.3. Rejecting null

~~~java
@JsonSetter(nulls = Nulls.FAIL)
private Map<String, String> properties = new LinkedHashMap<>();
~~~

Input containing properties: null will be rejected rather than assigning null.

### 8.4. Null inside collections/maps

nulls controls null for the property; contentNulls controls null inside the collection or map:

~~~java
@JsonSetter(contentNulls = Nulls.SKIP)
private List<String> tags = new ArrayList<>();
~~~

With input {"tags":["java",null,"jackson"]}, the null entry can be skipped. Depending on the contract, you can choose FAIL, SKIP, AS_EMPTY, or SET. Distinguish null for the entire collection from null for an individual element.

## 9. Java arrays differ from Collections when updating

Java arrays have fixed size once created and have no append operation. Therefore, do not expect @JsonMerge to append elements to an array like a List. For array properties, the usual update behavior is creating a new array and replacing the reference.

~~~java
public class Snapshot {
    private String[] labels;

    public String[] getLabels() { return labels; }
    public void setLabels(String[] labels) { this.labels = labels; }
}
~~~

If input sends labels, Jackson normally creates a new array and assigns it to the property. If appending is needed, use a List, or manually construct a new array by copying old elements and adding new ones at the application layer.

## 10. Immutable collections and unmodifiable collections

A property typed as List<T> does not guarantee the runtime instance is modifiable. For example:

~~~java
List<String> roles = List.of("USER", "EDITOR");
~~~

List.of() returns an unmodifiable list. If merging requires appending to that list, the operation can throw UnsupportedOperationException when Jackson or the collection deserializer attempts to add elements.

Similarly, Collections.unmodifiableList() and some third-party library collections may not support in-place updates. A declared type of List does not indicate the mutability of the runtime object.

If mutable merging is needed, initialize modifiable collections:

~~~java
private List<String> roles = new ArrayList<>();
private Map<String, String> attributes = new LinkedHashMap<>();
~~~

Or avoid in-place merging: construct a new collection from the old data and patch data, then assign it to a new object. The second approach usually fits immutable domain models better.

## 11. Immutable objects: cannot be updated by mutating fields in place

Immutable objects do not permit changing state after creation. Common types include Java records, classes with only final fields and constructors setting all state, value objects returning immutable collections, and types built via builders that produce an unmodifiable final instance.

~~~java
public record UserProfile(
        String displayName,
        List<String> roles,
        Map<String, String> preferences
) {
    public UserProfile {
        roles = List.copyOf(roles);
        preferences = Map.copyOf(preferences);
    }
}
~~~

Records have no setters for Jackson to update individual components. readerForUpdating(existingRecord) cannot turn a record into a mutable bean. In-place updating is unsuitable; a new record must be constructed from old values and applied changes.

Do not widen field visibility or add setters merely to make Jackson updates work if the domain model needs immutability. Keep immutability in the domain and perform patches via a step that constructs a new instance.

## 12. Creating a new instance from an immutable object and a JSON patch

To distinguish missing fields, null, and new values, the patch can be read as a JsonNode and used to construct a new record. The example below specifies:

- Missing field: keep old value.
- displayName: null: clear display name.
- roles present: replace entire roles list.
- preferences present as object: merge keys into old map.
- preferences is null: clear all preferences.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public static UserProfile applyPatch(
        UserProfile current,
        JsonNode patch,
        ObjectMapper mapper
) throws JsonProcessingException {
    if (!patch.isObject()) {
        throw new IllegalArgumentException("Patch must be a JSON object");
    }

    String displayName = current.displayName();
    if (patch.has("displayName")) {
        JsonNode node = patch.get("displayName");
        displayName = node.isNull() ? null : node.asText();
    }

    List<String> roles = current.roles();
    if (patch.has("roles")) {
        JsonNode node = patch.get("roles");
        if (node.isNull()) {
            roles = List.of();
        } else if (node.isArray()) {
            roles = mapper.convertValue(
                    node,
                    new TypeReference<List<String>>() {}
            );
        } else {
            throw new IllegalArgumentException("roles must be an array or null");
        }
    }

    Map<String, String> preferences = new LinkedHashMap<>(current.preferences());
    if (patch.has("preferences")) {
        JsonNode node = patch.get("preferences");
        if (node.isNull()) {
            preferences.clear();
        } else if (node.isObject()) {
            Map<String, String> incoming = mapper.convertValue(
                    node,
                    new TypeReference<Map<String, String>>() {}
            );
            preferences.putAll(incoming);
        } else {
            throw new IllegalArgumentException("preferences must be an object or null");
        }
    }

    return new UserProfile(displayName, roles, preferences);
}
~~~

In this example, roles is replaced completely when the field appears; preferences is merged by key. This is an API-specific decision. If null inside preferences should delete individual keys, handle entries individually rather than with a simple putAll().

The code uses JsonNode.has() to detect whether a field is present, even when its value is null. path()/asText() alone is insufficient to distinguish missing from null in all situations.

### 12.1. With records, constructors or withers can be used

A record can provide a method creating a copy with one change:

~~~java
public UserProfile withDisplayName(String newName) {
    return new UserProfile(newName, roles, preferences);
}
~~~

This is a wither: a method that does not mutate the current object and returns a new instance. With multiple fields, an apply(patch) method or dedicated mapper can centralize update rules. Every new instance passes through constructor/invariant validation.

Jackson also supports builder-based deserialization via @JsonDeserialize(builder = ...) and @JsonPOJOBuilder, but deserializing a complete JSON document into a builder-backed object differs from patching an existing immutable instance. For patching, the application still needs to combine old state with input and build a new object.

## 13. Builder-based immutable objects

An immutable class can use a builder to create a new instance:

~~~java
public final class ServerConfig {
    private final String host;
    private final int port;
    private final boolean tlsEnabled;

    private ServerConfig(Builder builder) {
        host = builder.host;
        port = builder.port;
        tlsEnabled = builder.tlsEnabled;
    }

    public String getHost() { return host; }
    public int getPort() { return port; }
    public boolean isTlsEnabled() { return tlsEnabled; }

    public Builder toBuilder() {
        return new Builder()
                .host(host)
                .port(port)
                .tlsEnabled(tlsEnabled);
    }

    public static class Builder {
        private String host;
        private int port;
        private boolean tlsEnabled;

        public Builder host(String value) { host = value; return this; }
        public Builder port(int value) { port = value; return this; }
        public Builder tlsEnabled(boolean value) { tlsEnabled = value; return this; }

        public ServerConfig build() {
            if (host == null || host.isBlank()) {
                throw new IllegalStateException("host is required");
            }
            if (port < 1 || port > 65535) {
                throw new IllegalStateException("port is out of range");
            }
            return new ServerConfig(this);
        }
    }
}
~~~

When receiving a patch, you can start from current.toBuilder(), apply sent fields, and call build(). That way the old object is untouched and validation executes when building the new instance.

Jackson supports builder-based deserialization via @JsonDeserialize(builder = ...) and @JsonPOJOBuilder, but deserializing a complete JSON document into a builder-backed object differs from updating an existing immutable instance. For patching, the application still needs to combine old state and input and build a new object.

## 14. @JsonMerge does not replace immutable update mechanisms

@JsonMerge is useful when there is an existing value that a deserializer can update. With records or immutable classes, there are no setters to modify components and inner collections may also be immutable. Therefore, do not rely on @JsonMerge to mutate immutable instances in place.

If a property is an immutable value object, the safe choice is usually:

1. Read the patch into a DTO or JsonNode.
2. Combine the patch with the current value.
3. Construct a new value object via constructor/builder.
4. Replace the reference on the aggregate/root or persist the new object within a transaction.

If an immutable type has a custom deserializer supporting special update behavior, that behavior must be documented and tested independently; do not infer it from general annotations.

## 15. Comparing Jackson's merge with a PATCH contract

readerForUpdating() and @JsonMerge are Jackson mechanisms for updating objects. They do not automatically equate to a specific HTTP PATCH standard.

JSON Merge Patch (RFC 7396) has its own rules: omitted object members are usually preserved; members with null mean deletion; arrays are replaced completely rather than appended. Meanwhile, @JsonMerge on a List can append elements. Therefore, do not claim an endpoint implements JSON Merge Patch solely because it uses @JsonMerge.

If the API must comply with a standard patch format, use an implementation matching that standard's semantics and write tests covering null, missing, arrays, and nested objects. If the API uses custom semantics, clearly document:

- Are missing fields kept unchanged?
- Does null delete, set null, skip, or get rejected?
- Are collections replaced or appended?
- Are Maps merged by key or replaced completely?
- Is deleting a collection element by ID supported?
- How deeply are child objects merged?

## 16. Updating root Collections or Maps

Besides updating properties inside a bean, an existing collection/map can be passed directly to readerForUpdating():

~~~java
List<String> existing = new ArrayList<>(List.of("java", "jackson"));
mapper.readerForUpdating(existing).readValue("[\\"databind\\"]");
~~~

~~~java
Map<String, String> existing = new LinkedHashMap<>();
existing.put("language", "vi");

mapper.readerForUpdating(existing)
        .readValue("{\\"theme\\":\\"dark\\"}");
~~~

For root containers, the deserializer can use the supplied instance to add or put entries into the container. Exact behavior depends on the container type and deserializer. Unmodifiable collections may throw errors; Maps may overwrite matching keys. Verify the behavior of your specific root type with tests rather than inferring from how bean properties are assigned.

When complete replacement of a root collection/map is needed, a clearer approach is to deserialize into a new instance and reassign/replace the reference:

~~~java
List<String> replacement = mapper.readValue(
        json,
        new TypeReference<List<String>>() {}
);
~~~

## 17. Updating collections whose elements are objects

Suppose a user group has a list of members:

~~~java
public class Member {
    private String id;
    private String displayName;
    // Getters/setters.
}

public class Group {
    @JsonMerge
    private List<Member> members = new ArrayList<>();
    // Getters/setters.
}
~~~

Input:

~~~json
{
  "members": [
    {"id": "u-1", "displayName": "An Updated"}
  ]
}
~~~

Collection merging does not automatically look up the existing element with id = "u-1" to update it. It normally adds a new Member to the end of the list. If updating by ID is needed, write custom logic:

~~~java
Map<String, Member> byId = existingMembers.stream()
        .collect(Collectors.toMap(Member::getId, Function.identity()));

for (MemberPatch patch : incomingPatches) {
    Member current = byId.get(patch.id());
    if (current == null) {
        // Add new if policy allows.
    } else {
        // Create new member or update member per business rules.
    }
}
~~~

For immutable domain objects, the update branch constructs a new Member. For mutable objects, the old instance can be updated if the domain permits. In both cases, the logical key and duplicate handling must be decided by the application.

## 18. Controlling collections and Maps after updating

| Aspect | Question to decide |
|---|---|
| Duplicates in List | Are duplicate elements allowed? Should items be deduplicated by ID? |
| List order | Are new elements appended at the end or placed at specific positions? |
| Set | Which equals()/hashCode() detects duplicates? |
| Map key | Can new keys be added? Can old keys be overwritten? |
| Map null value | Is null a valid value or does it mean key deletion? |
| Immutable collection | Can it be mutated in place or must a copy be made? |
| Size | Is there a limit on newly added elements/keys? |
| Idempotency | Does re-sending the same patch create duplicates or further changes? |

For Set, adding elements depends on element equality. For List, Jackson does not know business keys. For Map, the key is a natural identifier, yet null values still need explicit semantics. Do not treat @JsonMerge as a deduplication or validation policy.

## 19. Configuring merge at the property level

@JsonMerge can be placed on an appropriate field or property:

~~~java
public class Preferences {
    @JsonMerge
    private Address address;

    @JsonMerge
    private List<String> interests;

    @JsonMerge
    private Map<String, String> options;
}
~~~

If modifying the class is undesirable, the annotation can be applied via a mix-in:

~~~java
abstract class PreferencesMixin {
    @JsonMerge
    abstract Address getAddress();

    @JsonMerge
    abstract List<String> getInterests();

    @JsonMerge
    abstract Map<String, String> getOptions();
}

mapper.addMixIn(Preferences.class, PreferencesMixin.class);
~~~

A mix-in only supplies annotation metadata to Jackson. It does not change the mutability of runtime objects, does not make records mutable, and does not create ID-based upsert semantics for collections.

## 20. Testing update behavior

Because updates depend on initial state, tests must prepare an object beforehand, apply JSON, and assert both sent fields and unsent fields.

~~~java
import com.fasterxml.jackson.annotation.JsonMerge;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

class MergeUpdateTest {
    static class Settings {
        @JsonMerge
        public List<String> tags = new ArrayList<>();

        @JsonMerge
        public Map<String, String> labels = new LinkedHashMap<>();
    }

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void mergesListAndMapProperties() throws Exception {
        Settings current = new Settings();
        current.tags.addAll(List.of("java", "backend"));
        current.labels.put("theme", "light");
        current.labels.put("language", "vi");

        mapper.readerForUpdating(current).readValue("""
                {
                  "tags": ["jackson"],
                  "labels": {
                    "theme": "dark",
                    "timezone": "UTC"
                  }
                }
                """);

        assertEquals(List.of("java", "backend", "jackson"), current.tags);
        assertEquals("dark", current.labels.get("theme"));
        assertEquals("vi", current.labels.get("language"));
        assertEquals("UTC", current.labels.get("timezone"));
    }
}
~~~

This test captures the specific policy of the Jackson version and containers in use. If the application upgrades Jackson or swaps collection implementations, the test will catch behavioral shifts the API depends on.

Additional tests should cover:

- Missing fields retain old values.
- Explicit null under SET, SKIP, AS_EMPTY, or FAIL.
- Nulls inside lists/maps under contentNulls.
- Lists with duplicate elements and re-sending the patch a second time.
- Maps with duplicate keys and null values.
- Immutable or unmodifiable collections.
- Nested POJOs with/without @JsonMerge.
- Root collection/map updates.
- Records/immutable classes producing new instances instead of in-place updates.
- PATCH distinguishing missing and null.

## 21. Choosing a strategy by data type

| Property type | Replace behavior | Optional merge behavior | Notes |
|---|---|---|---|
| Scalar (String, number, boolean) | New value replaces old value | No deep merge; usually replaced | Null policy controls nulls separately. |
| Nested mutable POJO | Replace object property | @JsonMerge updates child properties | Requires existing object and supporting deserializer. |
| List/Collection | Replace collection | @JsonMerge usually appends elements | Does not upsert by ID or auto-deduplicate. |
| Set | Replace set | Adds elements per equality | Outcome depends on equals()/hashCode(). |
| Map | Replace map | @JsonMerge merges by key | Matching keys usually take new value; null does not auto-delete key. |
| Java array | Replace array | No Collection-style append merge | Construct a new array if elements must be added. |
| Record/immutable POJO | Construct new object | No in-place field updates | Combine patch with old state and invoke constructor/builder. |
| Immutable Collection | Replace with new collection | In-place append can fail | Use copy-on-write or construct new object. |

## 22. Process for evaluating an update API

Before choosing readerForUpdating(), @JsonMerge, or manual merge code, clarify:

1. **Update scope:** updating the root bean, a nested property, or the entire aggregate?
2. **Missing fields:** keep unchanged or use default?
3. **Null:** set null, skip, delete, or reject?
4. **Collection:** replace whole list, append, union, or upsert by ID?
5. **Map:** merge by key, replace whole map, or delete key on null?
6. **Nested object:** replace or merge recursively? Merge to what depth?
7. **Mutability:** are current containers and objects modifiable?
8. **Immutability:** must a new instance be created via constructor, record, or builder?
9. **Idempotency:** does re-sending the same request create duplicates or different results?
10. **Contract:** does the API follow PUT, PATCH, JSON Merge Patch, or custom semantics?
11. **Validation:** check invariants before saving and ensure updates occur inside an appropriate transaction.

## 23. Decision summary

- Use readerForUpdating(existing) when reading JSON text into an existing mutable object and wanting to preserve unsent properties.
- Use @JsonMerge on POJO, collection, or map properties when that type's merge semantics match the contract.
- For List, understand that merging usually appends; upserting by ID requires application logic.
- For Map, key-based merging is usually appropriate, but explicitly specify handling for null values and nested objects.
- For arrays or immutable collections, prefer creating new values rather than mutating in place.
- For records and immutable POJOs, read the patch, combine with current state, and create a new instance via constructor/builder/wither.
- Use @JsonSetter(nulls = ...) and contentNulls = ... to express null policies, without confusing null with missing fields.
- Do not treat @JsonMerge as an automatic implementation of an HTTP PATCH standard; semantics must be defined and tested.

Jackson can assist with updating existing objects, but the right choice depends on the data type and request intent. Scalar properties are typically replaced; @JsonMerge can update mutable POJOs, append to Collections, or merge Maps by key. Those behaviors do not automatically perform ID-based upserts, element deletions, or distinguish all PATCH states. For immutable objects, the right approach is creating a new instance from old state and incoming changes. Define the semantics of missing, null, collections, maps, and nested objects before configuring the mapper; then test with realistic initial states to ensure requests yield consistent, idempotent results matching the API contract.

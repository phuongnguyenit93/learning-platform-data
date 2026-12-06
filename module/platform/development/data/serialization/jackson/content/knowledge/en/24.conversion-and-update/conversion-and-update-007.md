# Handling Missing Properties, Nulls, and Nested Objects During Updates

When an API receives JSON to update an existing Java object, three states must be clearly distinguished: a property absent from the JSON, a property present with a `null` value, and a property present with a nested object that may contain only a few fields. These three cases carry different meanings for the existing data.

Example of an existing profile:

```json
{
  "name": "An",
  "phone": "0900000000",
  "address": {
    "city": "Ho Chi Minh City",
    "street": "Nguyen Hue"
  }
}
```

Update request:

```json
{
  "address": {
    "city": "Da Nang"
  },
  "phone": null
}
```

The application must decide:

- `name` is absent: keep the old name or set it to null?
- `phone` is present with null: delete the phone number, skip updating it, or reject with an error?
- `address` only has `city`: keep the old `street` or replace the whole address with a new object having only city?

Jackson provides `ObjectReader.readerForUpdating()`, the `@JsonMerge` annotation, and null-handling configuration via `@JsonSetter` to control many of these cases. However, you must understand which part each mechanism solves and not equate them with a specific HTTP PATCH standard.

## 1. Distinguishing absent properties, explicit null, and new values

When deserializing JSON into a new object, missing properties usually keep Java default values or class initializers. When updating an existing object, missing properties are normally not reassigned, so current values are preserved.

A property present with JSON `null` is a different case. Jackson has received an explicit instruction that the property's value is null. Under the default configuration for reference types, the current value may be replaced with null.

A property present with another value—such as a string, number, or object—is deserialized and assigned according to that type's mechanism.

| State in JSON | Meaning when updating existing object | Common behavior |
| --- | --- | --- |
| Property absent | No instruction sent to update that property | Keep current value unchanged |
| `"phone": null` | Client sends explicit null | Assigns null by default, unless configured otherwise |
| `"phone": "0912..."` | Client sends new value | Deserializes and assigns new value |
| `"address": {}` | Client sends empty object | Default may replace with empty object; with merge, child fields remain unchanged |
| `"address": {"city":"Da Nang"}` | Client sends partial child object | Default may replace child object; with `@JsonMerge`, updates city and keeps other fields |

Do not collapse missing properties and explicit null into a single state. In update APIs, they usually express two different intents: "no change" and "clear value".

## 2. Updating an existing object with readerForUpdating()

`ObjectMapper.readerForUpdating(existingValue)` creates an `ObjectReader` configured to deserialize input into an existing object. Jackson updates properties present in the JSON and typically leaves absent properties unchanged.

Example mutable DTO:

```java
public class Profile {
    private String name;
    private String phone;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getPhone() {
        return phone;
    }

    public void setPhone(String phone) {
        this.phone = phone;
    }
}
```

Creating the initial object and updating:

```java
ObjectMapper mapper = new ObjectMapper();

Profile profile = new Profile();
profile.setName("An");
profile.setPhone("0900000000");

String updateJson = "{\"name\":\"An Nguyen\"}";

mapper.readerForUpdating(profile).readValue(updateJson);

System.out.println(profile.getName());  // An Nguyen
System.out.println(profile.getPhone()); // 0900000000
```

The JSON lacks the `phone` property, so Jackson does not reassign it. The existing value is preserved.

`readerForUpdating()` mutates the passed-in object. It does not create an independent copy to return to the caller. Therefore, pass the exact object the request is authorized to update and do not share the same mutable instance across concurrent requests.

## 3. Explicit null can erase existing values by default

For reference properties, JSON null is normally assigned as Java null unless configured otherwise:

```java
String updateJson = "{\"phone\":null}";
mapper.readerForUpdating(profile).readValue(updateJson);

System.out.println(profile.getPhone()); // null
```

This may be the intended behavior if the API uses null to request deleting the phone number. However, if null only means "value not provided", configure `Nulls.SKIP` or handle patching with custom rules.

For primitives like `int` or `boolean`, Java has no null value. Jackson can coerce explicit null to the primitive default if `FAIL_ON_NULL_FOR_PRIMITIVES` is disabled. To reject null for primitives, enable the feature:

```java
mapper.enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

In update request DTOs, wrapper types like `Integer` and `Boolean` represent null states more easily than primitives. Even so, wrappers still require clear rules for missing vs. explicit null.

## 4. Skipping explicit null with @JsonSetter(nulls = Nulls.SKIP)

`@JsonSetter` lets you define how Jackson handles JSON null when assigning a property. With `Nulls.SKIP`, Jackson skips assignment when the property appears with value null.

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class Profile {
    private String name;

    @JsonSetter(nulls = Nulls.SKIP)
    private String phone;

    // Getters and setters...
}
```

When updating with:

```json
{"phone":null}
```

Jackson does not assign null to `phone`, so the old value is preserved.

Remember: `Nulls.SKIP` only handles explicit null when the property is provided. Missing properties already cause no assignment, so the old value is likewise preserved during updates.

For a new object, if the field is pre-initialized with a default value in the class, `Nulls.SKIP` can keep that initialized value. If the field has no initial value, it may still be null. `SKIP` does not automatically invent a meaningful business default.

## 5. Jackson's null handling options

`Nulls` defines how explicit JSON null is handled for a property or container content:

| Value | General behavior | Use case |
| --- | --- | --- |
| `SET` | Assigns null per normal behavior | Null is an accepted value |
| `SKIP` | Skips assignment | Null means do not change current value |
| `FAIL` | Throws error on explicit null | Property must not accept null |
| `AS_EMPTY` | Uses empty value provided by deserializer | Null is normalized to a type-appropriate empty value |
| `DEFAULT` | Uses Jackson/property default policy | No custom behavior specified |

Example rejecting explicit null:

```java
@JsonSetter(nulls = Nulls.FAIL)
private String accountId;
```

Example using empty value:

```java
@JsonSetter(nulls = Nulls.AS_EMPTY)
private List<String> tags = new ArrayList<>();
```

For collections, the empty value is usually an empty collection per the deserializer's capabilities. For other types, the empty value depends on the corresponding deserializer; do not assume all types share the same empty value.

## 6. contentNulls handles nulls inside collections or maps

`nulls` controls null for the whole property. `contentNulls` controls null for individual elements/values inside the container.

Example:

```java
public class Profile {
    @JsonSetter(contentNulls = Nulls.SKIP)
    private List<String> tags = new ArrayList<>();
}
```

With JSON:

```json
{"tags":["java",null,"jackson"]}
```

Jackson skips the null element while deserializing the list contents. The resulting list contains `java` and `jackson`.

Compare:

```java
@JsonSetter(nulls = Nulls.SKIP)
private List<String> tags;
```

This configuration skips when **the entire `tags` property** is null:

```json
{"tags":null}
```

Whereas:

```java
@JsonSetter(contentNulls = Nulls.SKIP)
private List<String> tags;
```

skips null on individual elements inside the array/list. The two settings have different scopes and can be combined:

```java
@JsonSetter(nulls = Nulls.SKIP, contentNulls = Nulls.FAIL)
private List<String> tags;
```

This example keeps the current list if the whole property is null, but rejects the input if an element inside the list is null.

## 7. Updating nested objects may replace the old object by default

Consider the model:

```java
public class Address {
    private String city;
    private String street;

    // Getters and setters...
}

public class Profile {
    private String name;
    private Address address;

    // Getters and setters...
}
```

Current object:

```java
Address address = new Address();
address.setCity("Ho Chi Minh City");
address.setStreet("Nguyen Hue");

Profile profile = new Profile();
profile.setName("An");
profile.setAddress(address);
```

Request sends only:

```json
{
  "address": {
    "city": "Da Nang"
  }
}
```

If the `address` property is not configured to merge, Jackson typically deserializes a new `Address` from the JSON object and assigns it to `profile.address`. The result can be:

```json
{
  "city": "Da Nang",
  "street": null
}
```

The old `street` value is lost because the child object was replaced with a new object. This is property replacement behavior, not updating individual fields inside the existing child object.

To preserve `street` and update only `city`, declare merge on the `address` property.

## 8. Using @JsonMerge to update nested objects

`@JsonMerge` marks a property whose structured value should be merged into the existing value rather than replacing the entire property.

```java
import com.fasterxml.jackson.annotation.JsonMerge;

public class Profile {
    private String name;

    @JsonMerge
    private Address address;

    // Getters and setters...
}
```

When updating with:

```java
String updateJson = """
        {
          "address": {
            "city": "Da Nang"
          }
        }
        """;

mapper.readerForUpdating(profile).readValue(updateJson);
```

Jackson uses the existing `Address` as the value to update. The `city` field receives the new value; `street` is absent from JSON so it retains its old value.

Logical result:

```json
{
  "city": "Da Nang",
  "street": "Nguyen Hue"
}
```

`@JsonMerge` applies to a specific property. If a class has multiple nested objects, only properties marked for merge receive this behavior. Do not assume the entire object graph automatically merges recursively just because the root object is being updated.

## 9. Combined example: missing, null, and nested merge

DTO:

```java
public class Profile {
    private String name;

    @JsonSetter(nulls = Nulls.SKIP)
    private String phone;

    @JsonMerge
    private Address address;

    // Getters and setters...
}
```

Initial state:

```java
Profile profile = new Profile();
profile.setName("An");
profile.setPhone("0900000000");

Address address = new Address();
address.setCity("Ho Chi Minh City");
address.setStreet("Nguyen Hue");
profile.setAddress(address);
```

Update request:

```json
{
  "address": {
    "city": "Da Nang"
  },
  "phone": null
}
```

Applying:

```java
mapper.readerForUpdating(profile).readValue(updateJson);
```

Result:

| Property | In JSON | Configuration | Result |
| --- | --- | --- | --- |
| `name` | Absent | No special config needed | Keeps `An` |
| `phone` | Explicit null | `Nulls.SKIP` | Keeps `0900000000` |
| `address.city` | `Da Nang` | `@JsonMerge` on `address` | Updated to `Da Nang` |
| `address.street` | Absent in child object | `@JsonMerge` on `address` | Keeps `Nguyen Hue` |

This example shows how to use different mechanisms for different intents. If the API needs null to delete phone, remove `Nulls.SKIP` or use a different update rule.

## 10. @JsonMerge with Map

With maps, merging is useful when a request only sends certain keys to add or update:

```java
public class Profile {
    @JsonMerge
    private Map<String, String> preferences = new LinkedHashMap<>();

    public Map<String, String> getPreferences() {
        return preferences;
    }

    public void setPreferences(Map<String, String> preferences) {
        this.preferences = preferences;
    }
}
```

Initial value:

```json
{
  "theme": "dark",
  "language": "vi",
  "timezone": "Asia/Ho_Chi_Minh"
}
```

Update JSON:

```json
{
  "preferences": {
    "theme": "light",
    "language": null
  }
}
```

With map merge, the `theme` entry is updated; unsent keys like `timezone` are preserved. The `language` entry is handled per the null policy for map content/values. Unless content null handling is configured otherwise, null may replace the existing value with null.

Null values inside a map can be skipped:

```java
@JsonMerge
@JsonSetter(contentNulls = Nulls.SKIP)
private Map<String, String> preferences = new LinkedHashMap<>();
```

Then explicit null for an entry does not change the old value. Test with your exact map type and Jackson version if map values are nested objects, because deep merging of complex values can depend on the value type's deserializer.

## 11. @JsonMerge with Collection

With collections, merging typically updates the existing collection with incoming elements. For `List`, new elements are usually appended to the end of the current list; do not assume Jackson automatically searches for an element with the same id to update a specific item.

```java
public class Profile {
    @JsonMerge
    private List<String> tags = new ArrayList<>();

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

Initially:

```json
["java", "backend"]
```

Request:

```json
{"tags":["jackson"]}
```

With collection merge, the list can become:

```json
["java", "backend", "jackson"]
```

If you want to replace the entire list with `["jackson"]`, do not use merge on that property or implement dedicated replace semantics.

For `Set`, new elements are added according to the element type's `equals()`/`hashCode()` rules. For `List`, duplicate elements can still be added because lists do not deduplicate. Collection merge is not an "upsert element by id" operation. If updating items by key is needed, write explicit domain logic or a custom deserializer.

Java arrays have resizing limits and are not suitable for append-style collection merging. For updatable data, prefer `List`/`Set` or explicitly define array replacement behavior.

## 12. Null handling and @JsonMerge are two separate decisions

`@JsonMerge` answers the question: when a property has an object/map/collection, update the existing value or replace the property with a new value?

`@JsonSetter(nulls = ...)` answers the question: if the property is sent as explicit null, how does Jackson handle that null?

Example:

```java
@JsonMerge
@JsonSetter(nulls = Nulls.SKIP)
private Address address;
```

Overall result:

| JSON input | Behavior |
| --- | --- |
| No `address` | No assignment; existing address is kept |
| `"address": null` | Null is skipped; existing address is kept |
| `"address": {}` | Merge empty object; no child fields changed |
| `"address": {"city":"Da Nang"}` | Updates city on existing address; other child fields kept |

If `Nulls.SKIP` is replaced with `Nulls.SET`, explicit null can set the entire `address` to null even though the property has `@JsonMerge`. If `Nulls.FAIL` is used, explicit null is rejected. Do not assume `@JsonMerge` decides the meaning of null on its own.

## 13. Missing property differs from empty object

The following two requests are not equivalent:

```json
{}
```

and:

```json
{"address":{}}
```

The first request does not mention `address`; during update, Jackson does not touch that property.

The second request includes the `address` property with an empty object. Without merge, Jackson may create a new empty `Address` object and replace the existing one. With `@JsonMerge`, the empty object is merged into the existing object and no child fields change.

This distinction is useful when an API needs to tell "do not update address" apart from "send an address object without changing any fields". If an empty object is supposed to mean deleting the address, define that explicitly in the contract and handle it separately; do not rely on accidental setter behavior.

## 14. Updating nested objects when the current value is null

`@JsonMerge` can only merge into the current value if a suitable instance already exists. If the current property is null while JSON sends an object:

```json
{"address":{"city":"Da Nang"}}
```

Jackson needs to instantiate a new `Address` and bind the content into it. The result is that the property receives the new object.

If the current property is null and JSON sends null, behavior depends on the null policy:

- `SET` or default: property remains null.
- `SKIP`: no assignment, property stays null.
- `FAIL`: throws error.
- `AS_EMPTY`: asks the deserializer to provide a suitable empty value.

Merging cannot recover old fields if no old object exists. If the application needs default values when a nested object is missing, initialize the field or handle it in the service/domain layer.

## 15. Updating Maps and Collections without losing data

When using `@JsonMerge`, decide semantics for each container:

| Type | Common merge behavior | Things to watch |
| --- | --- | --- |
| `Map<K,V>` | Adds new keys and updates matching-key entries | Unsent entries are kept; null values follow content null policy |
| `List<E>` | Adds incoming elements to existing collection | Does not upsert by id; duplicate elements can repeat |
| `Set<E>` | Adds elements per Set rules | Result depends on `equals()`/`hashCode()` |
| Nested POJO | Binds input fields into existing instance | Only properties configured for merge use these semantics |
| Java array | Unsuitable for resizing merge | Usually replaced or handled with custom logic |

For collections containing objects, do not assume Jackson knows which item in the old list corresponds to a new item. For example:

```json
{"items":[{"id":"A","name":"New name"}]}
```

If the old list has items `A` and `B`, list merge can append a new object `A` at the end instead of finding item `A` and updating it. To upsert by `id`, write service logic:

1. Read the incoming list of updated items.
2. Find existing items by key.
3. Verify update permissions.
4. Update allowed fields.
5. Add new items or remove items per API rules.

That is business logic, not the default semantics of collection merge.

## 16. updateValue() and readerForUpdating()

`ObjectMapper.updateValue()` is a convenience method for updating an existing object with an object containing override values:

```java
Profile updated = mapper.updateValue(profile, overrides);
```

Under the hood, this operation uses the reader-for-updating mechanism to apply `overrides`' properties onto the target. It is often described as a shallow merge: supplied properties replace corresponding values; how nested objects are handled depends on merge configuration like `@JsonMerge`.

Comparison:

| API | Input | Purpose |
| --- | --- | --- |
| `readerForUpdating(existing).readValue(json)` | JSON string/stream/parser | Read JSON directly into an existing object |
| `mapper.updateValue(existing, overrides)` | A Java object containing override values | Update target from the override object's properties |
| `mapper.readValue(json, Type.class)` | JSON | Create a new object |

`updateValue()` is not a full implementation of JSON Merge Patch. It does not define HTTP PATCH semantics for missing/null/arrays. If precise control is required—especially for nested objects—configure `@JsonMerge` and null handling or use a dedicated patch model.

## 17. Distinguishing @JsonMerge from JSON Merge Patch (RFC 7396)

The naming can be confusing, but `@JsonMerge` is a Jackson Databind annotation controlling property updates when deserializing into an existing object. JSON Merge Patch is a protocol-level patch format standard defined in RFC 7396.

Key semantics of JSON Merge Patch:

- Property absent from patch: keep target unchanged.
- Property with null value: remove the corresponding member from the target JSON object.
- Property with object: merge recursively into target object.
- Property with array: replace the entire target array with the new array.

By contrast, `@JsonMerge` on a `List` can append new elements to the existing collection. Therefore, you cannot use `@JsonMerge` and automatically claim the API complies with RFC 7396.

RFC 7396 example:

Target:

```json
{
  "name": "An",
  "phone": "0900000000",
  "address": {
    "city": "Ho Chi Minh City",
    "street": "Nguyen Hue"
  },
  "tags": ["java", "backend"]
}
```

Patch:

```json
{
  "phone": null,
  "address": {
    "city": "Da Nang"
  },
  "tags": ["jackson"]
}
```

Result under JSON Merge Patch:

```json
{
  "name": "An",
  "address": {
    "city": "Da Nang",
    "street": "Nguyen Hue"
  },
  "tags": ["jackson"]
}
```

`phone` is deleted; `address.city` changes while `address.street` stays intact; the `tags` array is completely replaced. These semantics differ from the null skipping and list appending commonly seen with `@JsonSetter`/`@JsonMerge`.

If the API advertises `application/merge-patch+json`, implement RFC 7396 properly or use a dedicated library. If you only use Jackson updates to update DTOs, document the custom semantics in the API contract.

## 18. Distinguishing from JSON Patch (RFC 6902)

JSON Patch uses an explicit list of operations, for example:

```json
[
  {"op":"replace","path":"/address/city","value":"Da Nang"},
  {"op":"remove","path":"/phone"},
  {"op":"add","path":"/tags/-","value":"jackson"}
]
```

Operations can include `add`, `remove`, `replace`, `move`, `copy`, and `test`. This allows clients to specify operations at exact paths. Jackson's `readerForUpdating()` does not natively understand JSON Patch array operations or path syntax.

Choose a patch format based on need:

- JSON Merge Patch fits simple object-shaped patches where null means delete and arrays are replaced wholesale.
- JSON Patch fits when explicit path operations are needed, especially on arrays.
- Jackson update/`@JsonMerge` fits when the application wants direct control over merging into Java objects per custom rules.

## 19. Immutable objects and constructor-based DTOs

`readerForUpdating()` works best with objects that can be mutated via setters, fields, or update mechanisms supported by Jackson. For immutable objects, records, or classes with only final fields, do not assume Jackson will update the existing instance the same way as a mutable bean.

Example record:

```java
public record Profile(String name, String phone, Address address) {
}
```

A record has no setters and its components are immutable. For partial updates, a clearer approach is usually:

1. Deserialize the patch into a separate DTO with nullable/optional fields.
2. Fetch the current object.
3. Apply missing/null/value rules in the service.
4. Construct a new record with the post-update values.

Example:

```java
Profile updated = new Profile(
        patch.name() != null ? patch.name() : current.name(),
        patch.phone() != null ? patch.phone() : current.phone(),
        mergeAddress(current.address(), patch.address())
);
```

This example needs presence state if you must distinguish "missing field" from "explicit null field"; nullable components alone cannot represent both states. You can use an `Optional` wrapper with a dedicated design, a custom `FieldUpdate<T>` type carrying `present` and `value`, or read the patch as a `JsonNode` to check `has()` and `isNull()`.

## 20. Using JsonNode when exact presence distinction is needed

If an API needs to distinguish three states across many properties—missing, null, and value—a patch DTO with nullable fields may not suffice. The Tree Model allows checking field presence:

```java
JsonNode patch = mapper.readTree(json);

if (!patch.has("phone")) {
    // No instruction to update phone.
} else if (patch.get("phone").isNull()) {
    // Client sent explicit null: apply delete or reject policy.
} else {
    String phone = patch.get("phone").asText();
    // Update with new value.
}
```

Notes:

- `has("phone")` returns true if the property is present, even when its value is JSON null.
- `hasNonNull("phone")` returns false if missing or null; do not use it if those two states must be distinguished.
- `get("phone")` returns Java null if the property does not exist; returns `NullNode` if the property has JSON null.
- `path("phone")` returns `MissingNode` if the property does not exist.

The Tree Model makes presence handling explicit but constructs a tree in memory. For small patches, this is usually easy to manage; for large payloads, consider streaming or a specialized patch representation.

## 21. Selective updates and protecting sensitive fields

Do not deserialize an update request directly into an entity/database object that has sensitive fields. If a client can send `role`, `ownerId`, `balance`, `status`, or internal flags, `readerForUpdating()` may update any property Jackson is allowed to bind.

Use a patch DTO containing only fields the client is allowed to modify:

```java
public class UpdateProfileRequest {
    private String displayName;
    private String phone;
    private AddressPatch address;
}
```

Then the service applies each field per an allowlist and checks permissions:

```java
if (patch.hasDisplayName()) {
    profile.setDisplayName(patch.displayName());
}

if (patch.hasPhone()) {
    profile.setPhone(patch.phone()); // May be null if API defines null as clear.
}
```

In this example, `hasDisplayName()`/`hasPhone()` are presence flags provided by the patch model. This is a good representation when missing and explicit null must be distinguished in Java.

`@JsonIgnore` or `@JsonProperty(access = READ_ONLY)` can help protect mappings, but authorization and allowlists in the service are still essential. Annotations do not replace checking the current user's permissions.

## 22. Validation during partial updates

Creation DTOs and update DTOs often have different requirements. For instance, when creating a profile, `name` may be required; when updating phone, the request does not need to send name.

If the same DTO with `@NotBlank` on every field is reused, validation may reject the patch simply because unsent fields are absent. Options to handle this:

- Use separate DTOs for create and update.
- Use validation groups if rules differ while the DTO structure still fits.
- Use a patch model with presence flags and validate only sent fields.
- Validate the object after merging if the final state must remain valid.

Specifically, post-merge validation checks the final object state; patch validation checks the values sent by the client. Both checks may need to coexist.

For example: `address.city` is omitted from the patch, yet the existing object has an invalid city from legacy data. If only the patch is validated, the error goes undetected; if only the final object is validated, the invalid final state is caught, though it may be unclear which request field caused it. Choose appropriate validation boundaries.

## 23. Troubleshooting errors during updates

When using `readerForUpdating()`, common issues include:

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Old field lost even though unsent | Nested property replaced with new object without `@JsonMerge` | Annotate property to merge or merge in service |
| Explicit null unexpectedly clears data | Default null handling sets null | Use `Nulls.SKIP`, `FAIL`, or explicit patch semantics |
| Null cannot clear value | Property uses `Nulls.SKIP` | Review contract; allow `SET` or handle delete command separately |
| Null inside list/map kept | `contentNulls` not configured | Configure content null policy |
| List contains duplicate items after update | Collection merge appends elements instead of upserting by id | Write key-based update logic |
| Child object not merged | Missing `@JsonMerge` or current property is null | Check annotation and existing instance |
| Record/immutable object does not update as expected | No mutable properties to write | Use patch DTO and create new instance |
| Sensitive field updated | DTO/entity allows binding that property | Use allowlisted DTO and enforce authorization |

When debugging, record the JSON patch, object state before update, property annotations, and post-update state. Tests that only check freshly deserialized objects are insufficient to verify update semantics.

## 24. Testing missing, null, and merge

Test each state separately:

| Case | Input | What to verify |
| --- | --- | --- |
| Missing property | `{}` | Current value is kept |
| Default explicit null | `{"phone":null}` | Reference property set to null without null override |
| Explicit null with SKIP | `{"phone":null}` | Current value is kept |
| Explicit null with FAIL | `{"phone":null}` | Deserialization throws error |
| Nested object without merge | `{"address":{"city":"Da Nang"}}` | Child object may be replaced; unsent fields lose old values |
| Nested object with merge | `{"address":{"city":"Da Nang"}}` | city changes; street stays unchanged |
| Empty nested object with merge | `{"address":{}}` | Existing object has no child fields changed |
| Map with merge | `{"preferences":{"theme":"light"}}` | Other keys kept; theme updated |
| List with merge | `{"tags":["jackson"]}` | Element added per collection semantics |
| Null item in list | `{"tags":[null]}` | Outcome follows `contentNulls` |

Example update test:

```java
@Test
void keepsMissingAndSkippedNullButMergesNestedAddress() throws Exception {
    Profile profile = existingProfile();

    String patch = """
            {
              "address": {"city": "Da Nang"},
              "phone": null
            }
            """;

    mapper.readerForUpdating(profile).readValue(patch);

    assertEquals("An", profile.getName());
    assertEquals("0900000000", profile.getPhone());
    assertEquals("Da Nang", profile.getAddress().getCity());
    assertEquals("Nguyen Hue", profile.getAddress().getStreet());
}
```

Tests must use a mapper configured with annotations and modules matching the real application. If using a custom `ObjectMapper` in tests, ensure `@JsonMerge` and null handling are read via the default annotation introspector.

## 25. Workflow for designing update semantics

Before implementing an update endpoint, clearly answer these questions:

1. **What does a missing property mean?** Usually keep unchanged.
2. **What does explicit null mean?** Clear value, ignore, or reject?
3. **What does a partial nested object mean?** Replace whole object or merge child fields?
4. **Does Map merge by key?** Are unsent entries kept?
5. **Does List append or replace?** Is upsert by id required?
6. **What does null inside a container mean?** Keep null, drop element, or reject?
7. **Which fields is the client allowed to update?** Are there internal or sensitive fields?
8. **Is the object mutable or immutable?** Can it be updated in place or must a new instance be created?
9. **Is the patch format RFC 7396/6902?** If so, implement the standard rather than inferring from Jackson updates.
10. **When does validation run?** Check patch, post-merge state, or both?

Once the contract is agreed upon, pick the corresponding mechanisms:

- `readerForUpdating()` for binding JSON into an existing mutable object.
- `@JsonMerge` for POJO/map/collection properties that need merging into current values.
- `@JsonSetter(nulls = ...)` for explicit null on a property.
- `contentNulls` for nulls inside containers.
- `JsonNode` or a patch DTO with presence flags when missing/null/value must be clearly distinguished.
- Service/domain logic for upserting collections by id, deleting relationships, or business rules.
- Standard libraries/implementations for JSON Merge Patch or JSON Patch if the API commits to an RFC.

## 26. Takeaways

- Properties absent from update JSON are usually not reassigned, so current values are kept.
- Explicit JSON null differs from a missing property; for reference types, null replaces the current value by default.
- `readerForUpdating(existing)` updates an existing object and mutates that instance.
- `@JsonSetter(nulls = Nulls.SKIP)` ignores explicit null; `FAIL` rejects it; `SET` assigns null; `AS_EMPTY` uses an empty value.
- `contentNulls` applies to elements/values inside a collection or map, whereas `nulls` applies to the whole property.
- Nested objects may be replaced with new instances by default; `@JsonMerge` instructs Jackson to merge into the existing value.
- `@JsonMerge` can be used with POJOs, Maps, and Collections; Maps usually update entries by key, and Lists usually append elements rather than auto-upserting by id.
- `@JsonMerge` and null handling are two separate decisions; explicit null still obeys the null policy.
- `@JsonMerge` is not JSON Merge Patch RFC 7396; specifically, null and arrays have different semantics.
- `readerForUpdating()` fits mutable objects; immutable objects/records should usually use a patch DTO and instantiate a new instance.
- Use `JsonNode.has()` and `get()` when you need to distinguish missing fields from explicit null.
- Only allow updating allowlisted fields; do not deserialize requests directly into sensitive entities while skipping authorization.
- Write separate tests for missing, null, empty objects, nested partial objects, map/list merges, and content nulls.

When handling partial updates, define the meaning of missing, null, and nested objects before choosing annotations. Jackson provides mechanisms to implement many policies, but the API contract and domain logic must decide when to keep, delete, replace, or merge existing data.

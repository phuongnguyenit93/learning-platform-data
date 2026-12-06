# Reading Updates onto an Existing Object with readerForUpdating

Normally, when calling ObjectMapper.readValue(...), Jackson creates a new object from JSON. However, in some processing flows, the application already has an object and only wants to apply new data onto that object. Jackson Databind provides ObjectMapper.readerForUpdating(existingValue) to create an ObjectReader that reads JSON and updates an existing target.

For example, a user profile already has a name, email, address, and list of roles. The payload only sends a new name. With the update mechanism, properties absent from the JSON can retain their current values instead of being reinitialized as when deserializing a brand-new object.

Three situations must be distinguished:

- **Missing property**: JSON does not mention the property; the current value is typically kept when updating a bean.
- **Property with value**: Jackson applies the new value onto the target.
- **Property with explicit null**: by default, this may overwrite the current value with null; a separate null policy must be configured if you want to skip or reject it.

This lesson covers how to use readerForUpdating, behavior with nested objects and collections, @JsonMerge, handling null, limitations with immutable types, and how to test updates safely.

## 1. Deserializing a new object vs. updating an existing object

Standard deserialization:

```java
UserProfile profile = mapper.readValue(json, UserProfile.class);
```

Jackson creates a new UserProfile from the JSON content. Properties not appearing in the JSON receive values determined by the constructor, initializers, or object creation mechanism.

Updating an existing object:

```java
UserProfile existing = loadProfile();

UserProfile updated = mapper
    .readerForUpdating(existing)
    .readValue(json);
```

In this example, Jackson uses existing as the root target. With a typical mutable bean, properties present in the JSON are applied onto that object; missing properties are typically preserved.

General diagram:

```text
Existing object
      │
      ▼
readerForUpdating(existing)
      │
      ▼
Read JSON
      │
      ├── property present in JSON ──> apply new value
      │
      ├── property missing ──────────> keep current value
      │
      └── property is null ──────────> follow null policy
      │
      ▼
Updated object
```

This is an update mechanism at the Jackson layer. It does not automatically define PATCH business semantics, does not persist the object to a database, and does not guarantee transaction or rollback if reading fails.

## 2. Basic example with a mutable bean

Suppose we have the model:

```java
public class UserProfile {

    private String displayName;
    private String email;
    private int age;
    private boolean active;

    public UserProfile() {
    }

    public UserProfile(
            String displayName,
            String email,
            int age,
            boolean active
    ) {
        this.displayName = displayName;
        this.email = email;
        this.age = age;
        this.active = active;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Create the initial object:

```java
UserProfile existing = new UserProfile(
    "Nguyen An",
    "an@example.com",
    28,
    true
);
```

Payload changing only the name:

```json
{
  "displayName": "An Nguyen"
}
```

Update:

```java
String patchJson = """
    {
      "displayName": "An Nguyen"
    }
    """;

UserProfile result = mapper
    .readerForUpdating(existing)
    .readValue(patchJson);
```

With a mutable bean, the target is updated in place. The values of email, age, and active remain as before because the JSON did not supply those properties.

This can be verified:

```java
assertSame(existing, result);
assertEquals("An Nguyen", existing.getDisplayName());
assertEquals("an@example.com", existing.getEmail());
assertEquals(28, existing.getAge());
assertTrue(existing.isActive());
```

Returning the target allows chaining the read operation in an expression. However, for special types such as arrays or deserializers that do not support in-place updates, the result may be a new instance. Do not assume every Java type can be modified in place.

## 3. Creating an ObjectReader from an existing target

readerForUpdating takes the object to update:

```java
ObjectReader updater = mapper.readerForUpdating(existing);
```

Then it can read from many kinds of sources:

```java
updater.readValue(jsonString);
updater.readValue(inputStream);
updater.readValue(reader);
updater.readValue(file);
```

Additional features can be configured on the reader:

```java
ObjectReader updater = mapper
    .readerForUpdating(existing)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

ObjectReader is configurationally immutable in normal usage. Configuration methods create a new reader. However, a reader created via readerForUpdating(existing) retains a reference to the specific target. Do not share the same reader/mutable target across requests or threads if they might update concurrently.

The proper pattern is to create a reader for each object to update:

```java
UserProfile existing = repository.loadProfile(id);

mapper.readerForUpdating(existing)
    .readValue(requestBody);
```

If you need to reuse common configuration, keep a mapper or target-free reader; create a new readerForUpdating once you have the target object.

## 4. Missing property differs from null property

This is the most important point when using updates.

Suppose the initial object is:

```java
UserProfile existing = new UserProfile(
    "Nguyen An",
    "an@example.com",
    28,
    true
);
```

### 4.1. Missing property

Payload:

```json
{
  "displayName": "An Nguyen"
}
```

email, age, and active are absent. With a normal bean update, Jackson does not call setters for missing properties. Their current values remain unchanged.

### 4.2. Property with explicit null

Payload:

```json
{
  "displayName": "An Nguyen",
  "email": null
}
```

email is present in the JSON with value null. By default, Jackson may call the setter with null, clearing the current email.

| JSON | Meaning during standard bean update |
| --- | --- |
| No email | Keep current email |
| "email": "new@example.com" | Assign new email |
| "email": null | Assign null per default null policy |
| "email": "" | Assign empty string, unless coercion/validation differs |

Do not treat missing and null as the same state. If the API needs to distinguish "no change" from "clear value", keep these semantics explicit in the contract.

### 4.3. Null for primitives

Java primitives like int and boolean cannot hold null. With JSON:

```json
{
  "age": null,
  "active": null
}
```

Behavior depends on deserialization configuration. If you do not want null converted into default values like 0 or false, enable:

```java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();
```

If a property needs an "unknown" or "cleared" state, use wrapper types like Integer or Boolean instead of primitives, and define an appropriate null policy.

## 5. Skipping null with @JsonSetter

If the contract requires null to mean "do not change the current value", null handling can be configured per property using @JsonSetter.

Example:

```java
public class UserProfile {

    private String displayName;
    private String email;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setEmail(String email) {
        this.email = email;
    }

    // Other getters/setters
}
```

With Nulls.SKIP, Jackson skips assignment when the input property is null. The existing email value is preserved.

This can be applied to fields or setters depending on the annotation placement supported by Jackson:

```java
@JsonSetter(nulls = Nulls.SKIP)
private String phoneNumber;
```

Common policies:

| Nulls | Meaning |
| --- | --- |
| Nulls.SET | Assign null to the property; this is the normal behavior |
| Nulls.SKIP | Ignore null value, keep current value during update |
| Nulls.FAIL | Throw error if input is null |
| Nulls.AS_EMPTY | Use empty value according to target type |
| Nulls.DEFAULT | Use Jackson's/property's default policy |

For collections/maps, contentNulls controls null for individual elements or values inside the container, separate from null for the container property itself.

Do not use @JsonInclude(Include.NON_NULL) to solve null handling on read. JsonInclude mainly controls how output is serialized; it does not replace null handling during deserialization.

## 6. Updating nested objects and @JsonMerge

readerForUpdating(existing) updates the root object. But for a nested property, you must distinguish replacing the whole property from merging into the existing child object.

Model:

```java
public class Address {
    private String city;
    private String street;

    // Constructors, getters and setters
}

public class Customer {
    private String name;

    private Address address;

    // Getters and setters
}
```

Current object:

```java
Customer customer = new Customer();
customer.setName("An");

Address address = new Address();
address.setCity("Da Nang");
address.setStreet("Hai Chau");

customer.setAddress(address);
```

Payload contains only part of the address:

```json
{
  "address": {
    "street": "Bach Dang"
  }
}
```

If the address property is not configured to merge, Jackson may replace the property value with a new Address deserialized from the payload. Then city may become null because the new Address object did not receive the city field.

To instruct Jackson to update the existing Address object, use @JsonMerge:

```java
public class Customer {

    private String name;

    @JsonMerge
    private Address address;

    // Getters and setters
}
```

When updating Customer:

```java
mapper.readerForUpdating(customer)
    .readValue("""
        {
          "address": {
            "street": "Bach Dang"
          }
        }
        """);
```

Jackson merges the content into the existing Address according to the update capability of the deserializer for that type. city is preserved, while street receives the new value.

@JsonMerge must be placed on the property to merge; it is not a global switch that automatically makes all nested objects merge.

### 6.1. Merging Maps

For a Map property, @JsonMerge allows merging new entries into the existing Map instead of replacing the entire Map.

```java
public class UserSettings {

    @JsonMerge
    private Map<String, String> preferences =
        new LinkedHashMap<>();

    // Getter and setter
}
```

Initial Map:

```java
preferences.put("theme", "dark");
preferences.put("language", "vi");
```

Payload:

```json
{
  "preferences": {
    "theme": "light",
    "timezone": "Asia/Ho_Chi_Minh"
  }
}
```

After merging, the Map may contain:

```text
theme     -> light
language  -> vi
timezone  -> Asia/Ho_Chi_Minh
```

The theme key is updated; language does not appear in the payload so it remains; timezone is newly added.

Without @JsonMerge, the Map property may be replaced with a new Map containing only entries from the payload. Choose semantics according to the API's intent.

### 6.2. Merging Collections

For a collection property marked with @JsonMerge, Jackson applies the update semantics of the collection deserializer. For standard collections, elements from the input are typically added to the existing collection:

```java
public class UserSettings {

    @JsonMerge
    private List<String> tags = new ArrayList<>();

    // Getter and setter
}
```

Initial List:

```java
tags.add("java");
tags.add("jackson");
```

Payload:

```json
{
  "tags": ["serialization"]
}
```

The result can be:

```json
["java", "jackson", "serialization"]
```

This is append semantics, not full list replacement. If the API expects replacing the list with the exact payload contents, do not enable merge for that property.

For Set, adding elements is governed by equals/hashCode and Set uniqueness rules. For custom collections, behavior depends on the deserializer and specific container type.

### 6.3. Arrays differ from Lists

Java arrays have a fixed size. Jackson cannot expand an existing array to append elements the way it can with a List. For array properties, treat updates as replacing the array value with a new array when content/size changes are needed.

If flexible merge/append is needed, use a List or suitable collection instead of an array.

### 6.4. Do not apply @JsonMerge mechanically

Merging can create unintended accumulated state. For example, a client sends a new List meaning "this is the complete list", yet @JsonMerge appends elements to the old list. The result will contain duplicates or items the client already removed.

Define the meaning of each property:

- **Replace**: payload is the complete new value.
- **Merge**: only sent parts are applied; the rest is kept.
- **Append**: new data is added to the collection.
- **Clear**: payload has an explicit representation to clear the value or collection.

@JsonMerge supports update semantics at the Jackson level; it does not infer the intended business meaning on its own.

## 7. Updating root Maps and Collections

readerForUpdating can also be used with a container as the root target.

### 7.1. Updating a root Map

```java
Map<String, Object> existing = new LinkedHashMap<>();
existing.put("theme", "dark");
existing.put("language", "vi");

Map<String, Object> result = mapper
    .readerForUpdating(existing)
    .readValue("""
        {
          "theme": "light",
          "timezone": "Asia/Ho_Chi_Minh"
        }
        """);
```

With an updatable root Map, new entries are applied onto the existing Map; matching keys are updated and keys absent from the input usually remain.

### 7.2. Updating a root Collection

```java
List<String> existing = new ArrayList<>(
    List.of("java", "jackson")
);

List<String> result = mapper
    .readerForUpdating(existing)
    .readValue("""
        ["serialization"]
        """);
```

With standard collection deserializers supporting updates, input elements are added to the existing collection. Verify specific behavior for the collection type and deserializer registered in the application.

### 7.3. Do not generalize from root containers to property containers

Updating a Map/List as the root target is not identical to updating a Map/List property inside a bean. For properties, @JsonMerge decides between merge and replace. For a root target, the existing container itself is the object being updated.

When an API has multiple nested structures, write separate tests for root Map, Map property, root List, and List property.

## 8. Updating immutable types, records, and objects without setters

readerForUpdating works best with updatable objects: beans with setters, writable fields, or mutable containers.

For immutable types like:

```java
public record UserProfile(
    String displayName,
    String email,
    int age
) {}
```

components cannot be changed after the record is created. You cannot expect Jackson to update individual components directly like a mutable bean.

For records or immutable classes, consider:

- Deserializing into a separate update DTO and then constructing a new record.
- Using a builder or copy method.
- Creating a new object by combining current values with fields present in the payload.
- Using JsonNode to represent presence/null and then building a new object.

A manual example:

```java
public record UserProfile(
    String displayName,
    String email,
    int age
) {
    public UserProfile withDisplayName(String value) {
        return new UserProfile(value, email, age);
    }
}
```

If the payload only contains displayName, the application needs to know whether that field is present before calling withDisplayName. A DTO using simple nullable wrappers cannot reliably distinguish missing from explicit null; you may need JsonNode, a presence wrapper, or a request class with explicit field-state tracking.

Do not use reflection or mutate final fields to force immutable types to behave like mutable beans.

## 9. Updating properties with custom deserializers

When a property has a custom deserializer, updating the existing object depends on whether that deserializer supports updates.

JsonDeserializer has an overload:

```java
deserialize(
    JsonParser parser,
    DeserializationContext context,
    T intoValue
)
```

This overload lets a custom deserializer receive the existing object and update it. A deserializer can also advertise update capability via supportsUpdate(...) in Jackson versions supporting this API.

Illustrative example for a mutable custom type:

```java
public final class PreferencesDeserializer
        extends StdDeserializer<Preferences> {

    public PreferencesDeserializer() {
        super(Preferences.class);
    }

    @Override
    public Boolean supportsUpdate(DeserializationConfig config) {
        return Boolean.TRUE;
    }

    @Override
    public Preferences deserialize(
            JsonParser parser,
            DeserializationContext context,
            Preferences intoValue
    ) throws IOException {
        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw JsonMappingException.from(
                parser,
                "Preferences must be an object"
            );
        }

        while (parser.nextToken() != JsonToken.END_OBJECT) {
            String fieldName = parser.currentName();
            JsonToken token = parser.nextToken();

            switch (fieldName) {
                case "theme" -> {
                    if (token != JsonToken.VALUE_STRING) {
                        throw JsonMappingException.from(
                            parser,
                            "theme must be a string"
                        );
                    }
                    intoValue.setTheme(parser.getText());
                }
                case "language" -> {
                    if (token != JsonToken.VALUE_STRING) {
                        throw JsonMappingException.from(
                            parser,
                            "language must be a string"
                        );
                    }
                    intoValue.setLanguage(parser.getText());
                }
                default -> parser.skipChildren();
            }
        }

        return intoValue;
    }
}
```

This is an illustrative example for a custom type that can be modified in place. In real code, also implement the case without an existing target via the two-argument overload deserialize(parser, context), and ensure both read paths share the same validation rules.

If a custom deserializer does not support updates, Jackson may have to create a new value or fail to apply the desired update semantics. Check the API and behavior of the exact Jackson version in use.

## 10. readerForUpdating is not JSON Merge Patch

readerForUpdating and JSON Merge Patch may look similar because both partially update an object, but they are not the same protocol.

| Aspect | readerForUpdating | JSON Merge Patch (RFC 7396) |
| --- | --- | --- |
| Scope | Update API of Jackson Databind | Patch format rules at the JSON level |
| Target | Existing Java object | Current JSON document |
| Missing property | Deserializer skips updating that property in many standard bean updates | Keep property unchanged |
| Null | Follows Jackson/property null handling | Means deleting the property from the object per RFC |
| Array | Follows deserializer and merge config | Replace entire array with the supplied array |
| HTTP semantics | Not defined by itself | Has its own media type and protocol rules |

If the API declares support for application/merge-patch+json, implement RFC 7396 semantics. Simply calling readerForUpdating is not enough to claim JSON Merge Patch compliance.

Similarly, JSON Patch (RFC 6902) uses operations such as add, remove, replace, move, copy, and test; it is also not equivalent to readerForUpdating.

readerForUpdating is an object binding/updating tool. The application must clearly define the API protocol at a higher layer.

## 11. Building a safe partial update flow

In a profile update API, a flow can be designed as:

```text
HTTP request body
      │
      ▼
Check authentication / authorization
      │
      ▼
Load current object
      │
      ▼
Apply update semantics
      │
      ▼
Validate post-update state
      │
      ▼
Save in transaction
      │
      ▼
Return response
```

Service example:

```java
@Transactional
public UserProfile updateProfile(
        String userId,
        String requestBody
) throws IOException {
    UserProfile profile = repository.findById(userId)
        .orElseThrow(() -> new NotFoundException(userId));

    mapper.readerForUpdating(profile)
        .readValue(requestBody);

    validator.validate(profile);

    return repository.save(profile);
}
```

This is a simple illustration. With a JPA managed entity, modifying fields may already be tracked by the persistence context. With a detached object, saving must follow repository rules.

Do not allow the request body to directly update sensitive fields like id, role, ownerId, createdAt, or internal state if the client lacks permission. Use an allowlisted update DTO or check fields before applying.

### 11.1. Validating after update

A single patch payload may not contain enough fields for validation. For instance, displayName is updated while email comes from the old object. Many invariants can only be checked on the complete state after merging.

Distinguish between:

- Syntax/type validation during deserialization.
- Field-level validation on new values.
- Object-level validation on the post-update state.
- Authorization for each field or operation.

Jackson does not automatically know which fields a user is allowed to edit. Authorization must be enforced in the service/domain layer.

### 11.2. Updates can fail midway

Updating a mutable object may alter some properties before encountering an error on a later property. Do not assume Jackson rolls back changes already applied if deserialization fails.

If atomicity is required at the application layer, you can:

1. Create a copy of the current object.
2. Apply the JSON onto the copy.
3. Validate the copy.
4. Only replace/save the original object once all steps succeed.

Or deserialize into a separate update DTO and then build the new state. This approach is especially useful when objects are shared or have interconnected invariants.

## 12. Unknown properties and strictness when updating

When a payload contains a field absent from the target, behavior depends on DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES and annotations/custom deserializers.

Strictness can be enabled on the reader:

```java
ObjectReader updater = mapper
    .readerForUpdating(existing)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

This helps detect when clients send misspelled field names or attempt to update unsupported fields.

If an update DTO has only the specific editable fields, use that DTO rather than exposing the entire entity. @JsonIgnoreProperties(ignoreUnknown = true) can ignore unknown fields, but that can hide typos or requests containing disallowed fields.

Unknown properties and forbidden properties are also not identical: a field may be known in the model yet still forbidden for the current user to update. Perform authorization checks separately.

## 13. Configuring merge and null per property

An object may need different semantics per field:

```java
public class AccountSettings {

    private String displayName;

    @JsonSetter(nulls = Nulls.SKIP)
    private String phoneNumber;

    @JsonMerge
    private Address address;

    @JsonMerge
    private Map<String, String> preferences =
        new LinkedHashMap<>();

    private List<String> notificationChannels =
        new ArrayList<>();

    // Getters and setters
}
```

In this example:

- displayName is assigned when the payload includes the field.
- phoneNumber skips explicit null.
- address merges into the existing object.
- preferences merges entries.
- notificationChannels is replaced when the property is sent because merge is not enabled.

This illustrates designing semantics per property. Not all fields should share the same update rule.

If phoneNumber needs to be cleared, Nulls.SKIP means null is no longer a way to clear it. You can use an explicit operation, a separate endpoint, a state wrapper, or an appropriate patch protocol.

## 14. Testing readerForUpdating

Test both before and after update state, especially missing, null, nested objects, and collections.

### 14.1. Missing property preserves current value

```java
@Test
void keepsPropertiesMissingFromUpdate() throws Exception {
    UserProfile existing = new UserProfile(
        "An",
        "an@example.com",
        28,
        true
    );

    mapper.readerForUpdating(existing)
        .readValue("""
            {"displayName": "An Nguyen"}
            """);

    assertEquals("An Nguyen", existing.getDisplayName());
    assertEquals("an@example.com", existing.getEmail());
    assertEquals(28, existing.getAge());
    assertTrue(existing.isActive());
}
```

### 14.2. Explicit null handled per policy

With a default property:

```java
@Test
void explicitNullClearsNullableProperty() throws Exception {
    UserProfile existing = new UserProfile(
        "An",
        "an@example.com",
        28,
        true
    );

    mapper.readerForUpdating(existing)
        .readValue("""
            {"email": null}
            """);

    assertNull(existing.getEmail());
}
```

If the property has @JsonSetter(nulls = Nulls.SKIP), the corresponding test should verify the old value remains.

### 14.3. Nested POJO merge

Create a Customer with an existing Address, mark the address property with @JsonMerge, and send JSON containing only street. Verify the old city is retained and street is changed.

### 14.4. Map merge and List append

For properties annotated with @JsonMerge:

- Map keeps keys absent from input and updates matching keys.
- List keeps old elements and adds new elements per collection semantics.
- Without @JsonMerge, container properties are replaced per standard deserialization.

Also test lists with duplicate elements to clearly understand the semantics of the collection type in use.

### 14.5. Testing reader and target identity

```java
@Test
void updatesExistingMutableBeanInstance() throws Exception {
    UserProfile existing = new UserProfile(
        "An",
        "an@example.com",
        28,
        true
    );

    UserProfile returned = mapper
        .readerForUpdating(existing)
        .readValue("""
            {"displayName": "Binh"}
            """);

    assertSame(existing, returned);
}
```

This test applies to ordinary mutable beans. Do not use it as an assumption for arrays, immutable values, or custom deserializers that do not support in-place updates.

### 14.6. Testing mid-update failure

Send a payload with a valid property followed by an invalid-type property. Inspect the object after the exception to see whether partial changes occurred. If atomicity is required, the test must exercise the copy-update flow and assert the original object remains unchanged on error.

## 15. Common pitfalls

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Property absent from JSON loses its value | Deserializing a new object instead of updating target | Use readerForUpdating(existing) |
| Sending null erases current value | Explicit null differs from missing | Use @JsonSetter(nulls = Nulls.SKIP) if null means ignore |
| Nested object is replaced entirely | Property is not configured for merge | Use @JsonMerge if updating the existing child object |
| List gets appended unexpectedly | @JsonMerge enabled on collection | Remove merge if payload must replace the full list |
| Old Map loses entries | Map property replaced instead of merged | Use @JsonMerge if absent keys must be preserved |
| Record is not updated in place | Record/immutable object lacks mutable properties | Create a new instance via DTO/builder/copy method |
| Custom deserializer does not merge as expected | Update overload not supported | Implement an update-aware deserializer or use an intermediate DTO |
| Null into primitive yields default value | Primitives cannot hold null | Enable FAIL_ON_NULL_FOR_PRIMITIVES or use wrappers |
| Shared update reader causes cross-request data bleed | Multiple threads updating the same mutable target | Create reader per target and use proper synchronization/transactions |
| Object partially changed after error | Mutable update does not auto-rollback | Update a copy, validate, then commit |
| Unknown fields silently ignored | Unknown-property policy is lenient | Enable strictness or use an allowlisted update DTO |

## 16. Workflow for choosing update semantics

When building a partial update feature:

1. Determine whether the target is a mutable bean, Map, Collection, array, or immutable object.
2. Choose readerForUpdating(existing) when you want to update an existing root object.
3. Define what missing and explicit null mean for each property.
4. Use @JsonSetter(nulls = ...) to control null when needed.
5. Use @JsonMerge only on nested properties that genuinely need merging.
6. Decide whether collections are replaced or appended/merged.
7. Check whether custom deserializers support updates.
8. Restrict which fields clients are allowed to update.
9. Validate the complete state after updating.
10. If atomicity is needed, update a copy and commit only on success.
11. Write tests for missing, null, nested objects, Map, List, immutable types, and mid-update failures.
12. Confirm API semantics match whatever PATCH protocol the system advertises.

Do not add @JsonMerge to every property just to avoid losing data. Each property needs clear semantics so client and server share the same understanding.

## 17. Comprehensive hands-on exercise

Create a mutable model:

```java
public class Profile {

    private String displayName;
    private String email;

    @JsonSetter(nulls = Nulls.SKIP)
    private String phone;

    @JsonMerge
    private Address address;

    @JsonMerge
    private Map<String, String> preferences =
        new LinkedHashMap<>();

    private List<String> roles = new ArrayList<>();

    // Constructors, getters and setters
}
```

Initialize a populated profile, then perform:

1. Use readerForUpdating(profile) to change only displayName.
2. Send JSON without email and verify email remains unchanged.
3. Send email: null and verify null is applied per default policy.
4. Send phone: null and verify Nulls.SKIP keeps the old phone.
5. Update one field of Address and verify the remaining field is preserved via @JsonMerge.
6. Add a new preference and update an old key.
7. Send a new roles List and verify the non-merged property is replaced.
8. Try enabling @JsonMerge on roles and observe append semantics.
9. Try updating an immutable record with readerForUpdating and compare with creating a new record.
10. Send an unknown field and verify FAIL_ON_UNKNOWN_PROPERTIES.
11. Send a payload with an error after a valid property to observe partial mutation.
12. Create a service that updates a copy, validates, and only then saves.
13. Write tests for each state: missing, value, and null.

The exercise is complete when you can explain accurately which properties are kept, replaced, merged, appended, or cleared after each payload.

## 18. Key principles to remember

- readerForUpdating(existing) creates a reader that uses an existing object as the root target.
- With mutable beans, properties present in JSON are applied to the object; missing properties are typically preserved.
- Explicit null differs from missing and can erase the current value.
- @JsonSetter(nulls = Nulls.SKIP) ignores null for the configured property.
- @JsonMerge controls merging for nested properties; not every property should enable it.
- Map merge keeps entries absent from input and updates matching entries; collection merge usually appends elements.
- Arrays have fixed size and therefore lack List-like append semantics.
- Root Map/Collection updates differ from container properties inside a bean.
- Records and immutable objects should produce new instances via DTOs, builders, or copy methods.
- Custom deserializers must support updates if existing child objects are to be modified.
- readerForUpdating does not implement JSON Merge Patch, JSON Patch, authorization, validation, or persistence.
- Mutable updates can leave partial changes if deserialization fails; use a copy if atomicity is needed.
- Create readers per mutable target; do not share one target across concurrent update threads.
- Test missing, null, merge, replace, nested values, and mid-update failures.

When using readerForUpdating, clearly define which target is updated and the semantics of every property. Distinguish missing from null, enable @JsonMerge only where truly needed, and test the post-update state before saving or returning the object to the rest of the application.

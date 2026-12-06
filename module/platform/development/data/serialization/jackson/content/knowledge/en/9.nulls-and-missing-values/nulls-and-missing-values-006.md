# Distinguishing Skipping Null and Overwriting Existing Values with Null

When updating a Java object from JSON, two cases must be distinguished: a property absent from the JSON and a property present with a `null` value. These two cases are not synonymous.

- **Missing property**: the client did not send that key. When updating an existing object, the property is normally left unchanged.
- **Explicit null**: the client sent the key and a `null` value. Under Jackson's typical default policy for reference properties, the old value may be overwritten with `null`.
- **Concrete value**: the client sent a string, number, boolean, array, or object. This value is mapped according to the target Java type.

Jackson provides null-control mechanisms such as `@JsonSetter` with `Nulls.SET`, `Nulls.SKIP`, `Nulls.FAIL`, and `Nulls.AS_EMPTY`. This lesson focuses on how those choices affect data updates.

## 1. Three Distinct JSON States

Suppose the application manages a profile with a `nickname` property.

**Property absent:**

~~~json
{
  "displayName": "An"
}
~~~

**Property with null value:**

~~~json
{
  "displayName": "An",
  "nickname": null
}
~~~

**Property with empty string:**

~~~json
{
  "displayName": "An",
  "nickname": ""
}
~~~

The three states have different meanings:

| JSON | Meaning |
|---|---|
| Key absent | Property not sent |
| `nickname` is `null` | Explicit `null` sent |
| `nickname` is empty string | A string of length 0 sent |
| `tags` is `[]` | Empty collection sent |
| `tags` is `null` | `null` sent for the entire collection |
| `tags` is `["java"]` | Collection with elements sent |

The application must define the update meaning of each state in the API contract.

## 2. Differences Between Creating a New Object and Updating an Existing Object

### 2.1. Creating a new object

~~~java
public class Profile {
    private String displayName = "Guest";
    private String nickname = "New user";

    public Profile() {
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

If the JSON does not contain `nickname`:

~~~java
Profile profile = mapper.readValue(
        """
        {"displayName":"An"}
        """,
        Profile.class
);
~~~

Jackson creates a new object. Because the JSON has no `nickname`, the property does not receive a value from JSON; the initializer value in the class may remain `"New user"`.

If the JSON sends `nickname` as `null`:

~~~java
Profile profile = mapper.readValue(
        """
        {"displayName":"An","nickname":null}
        """,
        Profile.class
);
~~~

With typical default null handling for reference properties, Jackson assigns `null` to `nickname`. The initial value `"New user"` is replaced.

### 2.2. Updating an existing object with readerForUpdating

Jackson provides `readerForUpdating` to read JSON and apply data onto an existing instance:

~~~java
Profile profile = new Profile();
profile.setDisplayName("Old name");
profile.setNickname("Old nickname");

String json = """
        {
          "displayName": "New name"
        }
        """;

mapper.readerForUpdating(profile).readValue(json);
~~~

After this operation, `displayName` becomes `"New name"`, while `nickname` stays `"Old nickname"` because the property does not appear in the JSON.

If the JSON sends `null`:

~~~java
String json = """
        {
          "displayName": "New name",
          "nickname": null
        }
        """;

mapper.readerForUpdating(profile).readValue(json);
~~~

Under the typical default null policy, the old `nickname` is overwritten with `null`.

| Initial value | Input JSON | Typical result |
|---|---|---|
| "Old" | Property absent | Keeps "Old" |
| "Old" | Property is `null` | Becomes `null` |
| "Old" | Property is `"New"` | Becomes `"New"` |
| "Old" | Property is empty string | Becomes empty string |

This is the core difference: missing usually means do not update the property; explicit `null` is an input value and can mean clear the existing value.

### 2.3. updateValue

`ObjectMapper` also has `updateValue` for applying data from another Java object, such as a `Map`, onto a target:

~~~java
Profile existing = new Profile();

Map<String, Object> updates = new HashMap<>();
updates.put("displayName", "Updated");

mapper.updateValue(existing, updates);
~~~

When you need to clearly express reading a JSON document onto an existing instance, `readerForUpdating` usually makes the intent easier to recognize. Detailed behavior of `updateValue` depends on the source type, target type, and Jackson version; check the API documentation when using it for critical update contracts.

## 3. Controlling Null with @JsonSetter

Jackson 2.x provides the `JsonSetter` annotation with the `nulls` attribute to specify behavior when a property receives JSON `null`.

| Policy | Meaning |
|---|---|
| Nulls.SET | Assigns `null` via the setter/property mechanism |
| Nulls.SKIP | Skips assignment; keeps the existing value |
| Nulls.FAIL | Rejects `null` with an exception |
| Nulls.AS_EMPTY | Uses the empty value provided by the target type's deserializer |
| Nulls.DEFAULT | Uses the default policy of the mapper/property |

### 3.1. Nulls.SET: overwrite with null

`SET` is the normal handling for reference properties when receiving `null`. It can be declared explicitly:

~~~java
public class Profile {
    private String nickname = "Old nickname";

    @JsonSetter(nulls = Nulls.SET)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }

    public String getNickname() {
        return nickname;
    }
}
~~~

When JSON contains:

~~~json
{
  "nickname": null
}
~~~

the setter receives `null` and the old value is replaced with `null`. `SET` is suitable when the API contract specifies that `null` means clearing the value.

With primitives such as `int`, Java cannot store `null`. Specific behavior depends on Jackson's null-handling and features; `FAIL_ON_NULL_FOR_PRIMITIVES` can be used to reject `null` instead of receiving a default value.

### 3.2. Nulls.SKIP: skip assigning null

If you want to keep the old value when JSON sends `null`, use `SKIP`:

~~~java
public class Profile {
    private String nickname;

    public String getNickname() {
        return nickname;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

Suppose the object already has `nickname`:

~~~java
Profile profile = new Profile();
profile.setNickname("Old nickname");

String json = """
        {"nickname":null}
        """;

mapper.readerForUpdating(profile).readValue(json);
~~~

With `SKIP`, the `null` assignment is skipped. `nickname` remains `"Old nickname"`.

`SKIP` only skips property assignment when `null` is received. It does not skip empty strings, `0`, `false`, or empty collections because those values are not JSON `null`.

### 3.3. Nulls.FAIL: reject null

If the property must not accept `null` during mapping:

~~~java
public class Profile {
    private String nickname;

    @JsonSetter(nulls = Nulls.FAIL)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }

    public String getNickname() {
        return nickname;
    }
}
~~~

With JSON:

~~~json
{"nickname":null}
~~~

Jackson rejects `null` and throws an exception during deserialization.

`FAIL` is appropriate when `null` is unacceptable right at the mapping boundary. If you want to collect multiple data errors and return a list of validation violations, Jakarta Bean Validation is usually more suitable. The choice depends on whether the application wants to reject immediately during mapping or construct the object and then check constraints.

### 3.4. Nulls.AS_EMPTY: replace null with an empty value

`AS_EMPTY` instructs the deserializer to create an empty value suitable for the target type instead of assigning `null`.

~~~java
public class Profile {
    private List<String> tags;

    @JsonSetter(nulls = Nulls.AS_EMPTY)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
~~~

JSON:

~~~json
{
  "tags": null
}
~~~

Can be mapped to an empty collection per the empty value provided by that type's deserializer. For `String`, the empty value is typically an empty string; for collections, typically an empty collection. For custom types, the result depends on the deserializer.

`AS_EMPTY` does not mean every type receives the same default value. Check the target type's empty value if this rule matters.

### 3.5. Nulls.DEFAULT: use the default policy

`DEFAULT` asks Jackson to use the default null policy currently applied to the property or mapper. If the application sets default setter info at the mapper level, `DEFAULT` behavior can be affected by that configuration.

For important properties in an API contract, declaring a specific option makes the intent easier to read and less dependent on global configuration changes.

## 4. Placing @JsonSetter on a Property

The annotation can be placed on a setter:

~~~java
@JsonSetter(nulls = Nulls.SKIP)
public void setNickname(String nickname) {
    this.nickname = nickname;
}
~~~

Or on a field recognized by Jackson:

~~~java
public class Profile {

    @JsonSetter(nulls = Nulls.SKIP)
    private String nickname;

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

Placing the annotation near the property helps readers see the null policy right where the data is declared. If annotations appear on multiple accessors of the same logical property, avoid conflicting metadata and verify how Jackson merges properties.

For immutable objects or creator properties, the flow differs from ordinary JavaBean setters. Confirm that annotations and null handling are supported at that location in the Jackson version in use.

## 5. Distinguishing Collection Null from Element Null

A property can be a collection or map. Then there are two levels of `null`:

1. The collection itself is `null`.
2. An element inside the collection is `null`.

Null property:

~~~json
{
  "tags": null
}
~~~

Collection with a null element:

~~~json
{
  "tags": ["java", null, "jackson"]
}
~~~

Jackson allows separate configuration using `nulls` and `contentNulls`.

### 5.1. Null of the entire property

~~~java
public class Profile {
    private List<String> tags;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
~~~

If JSON has `tags` as `null`, Jackson skips assigning the property. When updating an existing instance, the old collection is preserved.

### 5.2. Null of elements

~~~java
public class Profile {
    private List<String> tags;

    @JsonSetter(contentNulls = Nulls.SKIP)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
~~~

If JSON has an array containing `null` elements, `null` elements can be skipped while building the collection, whereas the `tags` property itself is still processed as a normal collection.

They can be combined:

~~~java
@JsonSetter(
        nulls = Nulls.SKIP,
        contentNulls = Nulls.SKIP
)
public void setTags(List<String> tags) {
    this.tags = tags;
}
~~~

Then:
- `tags` is `null`: skips assigning the entire property.
- `tags` is an array with `null` elements: skips the `null` elements.
- `tags` is an empty array: assigns an empty collection because `[]` is a concrete value.

The same rule applies to `Map`: `null` of the entire map differs from `null` of each value.

## 6. @JsonMerge and Updating Nested Objects

Another case is updating a nested object property.

~~~java
public class UserSettings {
    private String theme;
    private NotificationSettings notifications;

    // Getters, setters, and constructors.
}

public class NotificationSettings {
    private boolean emailEnabled;
    private boolean smsEnabled;

    // Getters, setters, and constructors.
}
~~~

When updating an existing object with JSON:

~~~json
{
  "notifications": {
    "emailEnabled": false
  }
}
~~~

Without merge configuration, the `notifications` property can be replaced by a newly created object from the submitted JSON fragment. The old `smsEnabled` value might not be preserved as expected.

Jackson provides `@JsonMerge` to request merging content into the existing value for supported types:

~~~java
public class UserSettings {
    private String theme;

    @JsonMerge
    private NotificationSettings notifications;

    // Getters and setters.
}
~~~

When using an update reader, `@JsonMerge` allows Jackson to update the nested object using that type's merge semantics instead of replacing the entire property with a new value.

Three mechanisms must be distinguished:
- `@JsonMerge` controls how the content of a structured property is updated.
- `@JsonSetter(nulls = ...)` controls `null` of the property.
- `contentNulls` controls `null` in collection elements or map values.

`@JsonMerge` does not automatically mean `null` is always skipped. If JSON sends `notifications` as `null`, specify the property's null policy and test the exact behavior.

## 7. Distinguishing Missing and Explicit Null with JsonNode

If the application needs to decide for itself whether a property was sent, the tree model helps distinguish the two states before updating a DTO or domain object.

~~~java
JsonNode root = mapper.readTree(json);

if (!root.has("nickname")) {
    System.out.println("Property is missing");
} else if (root.get("nickname").isNull()) {
    System.out.println("Property is explicitly null");
} else {
    System.out.println("Property has a value");
}
~~~

Methods to remember:

| Method | Missing property | Property with null | Non-null value |
|---|---|---|---|
| has(name) | false | true | true |
| hasNonNull(name) | false | false | true |
| get(name) | Java `null` | `NullNode` | Corresponding node |
| path(name) | `MissingNode` | `NullNode` | Corresponding node |

Example:

~~~java
JsonNode nicknameNode = root.get("nickname");

if (nicknameNode == null) {
    // Missing nickname key.
} else if (nicknameNode.isNull()) {
    // Has nickname key with JSON null.
} else {
    String nickname = nicknameNode.asText();
    // Has a concrete value.
}
~~~

Do not rely solely on `asText()` or `asInt()` to conclude whether a property was sent, because convenience conversion methods may return default values when a node is missing or incompatible.

## 8. Applying to Partial Update APIs

### 8.1. Meaning of missing and null in PATCH

A `PATCH` contract typically needs to distinguish:

- Missing: keep current value.
- Null: clear current value if the property allows clearing.
- Value: replace with new value.

Suppose the current profile is:

~~~json
{
  "displayName": "An",
  "nickname": "An Nguyen",
  "bio": "Java developer"
}
~~~

A request changing only `displayName`:

~~~json
{
  "displayName": "Binh"
}
~~~

Expected result:

~~~json
{
  "displayName": "Binh",
  "nickname": "An Nguyen",
  "bio": "Java developer"
}
~~~

Another request sending `null` to clear `bio`:

~~~json
{
  "bio": null
}
~~~

Expected result under this contract:

~~~json
{
  "displayName": "Binh",
  "nickname": "An Nguyen",
  "bio": null
}
~~~

You cannot use a global `SKIP` policy for every property if some properties must allow `null` for clearing. Specify policies per property or handle the patch document with explicit logic.

### 8.2. @JsonSetter(nulls = Nulls.SKIP) does not automatically preserve database values

If an update DTO is a new object, Jackson skipping `null` merely means the setter is not called. The property on the new DTO may still be `null` if there is no initializer.

Example:

~~~java
public class ProfileUpdateRequest {
    @JsonSetter(nulls = Nulls.SKIP)
    private String nickname;

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

This declaration does not automatically look up the existing profile in the database to keep the old `nickname`. To keep data, the application must:
- Update the existing instance directly via `readerForUpdating` with an appropriate null policy; or
- Preserve presence state in a patch model and let the application service decide whether to keep, clear, or replace the property.

This is an important difference between null handling during mapping and update logic for stored data.

### 8.3. Using readerForUpdating with a null policy

~~~java
public class Profile {
    private String displayName;
    private String nickname;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getNickname() {
        return nickname;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

~~~java
Profile profile = new Profile();
profile.setDisplayName("An");
profile.setNickname("An Nguyen");

String patchJson = """
        {
          "displayName": "Binh",
          "nickname": null
        }
        """;

mapper.readerForUpdating(profile).readValue(patchJson);
~~~

After reading:
- `displayName` becomes `"Binh"`.
- `nickname` remains `"An Nguyen"` because the `null` assignment was skipped.

If `nickname` needs to be cleared when receiving `null`, use `SET` or the corresponding default policy. Rules must come from the API contract.

## 9. Jackson Update Does Not Automatically Implement JSON Merge Patch

JSON Merge Patch is described in RFC 7396. In this format, `null` in a patch object means removing the corresponding member from the target document; child objects may be merged recursively, while arrays are usually replaced as a single value.

Jackson has object update APIs and the `@JsonMerge` annotation, but simply using `readerForUpdating` or `@JsonMerge` does not mean the application fully implements the JSON Merge Patch protocol.

If an endpoint accepts the `application/merge-patch+json` media type, the application must properly handle RFC 7396 semantics or use a supporting library. JSON Patch per RFC 6902 uses a list of operations such as `add`, `remove`, `replace`, and `test`; it has different semantics from Merge Patch.

## 10. Testing Null Behavior During Updates

Null handling should be tested on an object that already has values. Tests that only deserialize new objects might fail to catch overwriting old data.

Missing property keeps value:

~~~java
@Test
void missingPropertyKeepsExistingValue() throws Exception {
    Profile profile = new Profile();
    profile.setNickname("Old nickname");

    mapper.readerForUpdating(profile)
            .readValue("{\"displayName\":\"New name\"}");

    assertEquals("Old nickname", profile.getNickname());
}
~~~

Explicit `null` clears value under default `SET` policy:

~~~java
@Test
void explicitNullClearsExistingValue() throws Exception {
    Profile profile = new Profile();
    profile.setNickname("Old nickname");

    mapper.readerForUpdating(profile)
            .readValue("{\"nickname\":null}");

    assertNull(profile.getNickname());
}
~~~

Explicit `null` is skipped with `SKIP`:

~~~java
@Test
void explicitNullCanBeSkippedForSelectedProperty() throws Exception {
    Profile profile = new Profile();
    profile.setNickname("Old nickname");

    mapper.readerForUpdating(profile)
            .readValue("{\"nickname\":null}");

    assertEquals("Old nickname", profile.getNickname());
}
~~~

The third test must use a class whose setter or property declares `@JsonSetter(nulls = Nulls.SKIP)`. Using a class with default `SET` will yield a different expected result.

A test suite should include:
- Missing property.
- Explicit `null` property.
- Property with an empty string.
- Property with a normal value.
- `null` collection.
- Empty collection.
- `null` collection elements if the contract allows or rejects that case.

## 11. Validation After Updating

With partial updates, validating individual fields in isolation may not be sufficient. A patch may be valid at the property level yet cause the resulting object to violate invariants when combined with old data.

For example, an object has `startDate` and `endDate`:
- The request only changes `startDate`.
- `endDate` is preserved from old data.
- After merging, `startDate` may be greater than `endDate`.

Therefore, an appropriate workflow is usually:

1. Read the patch and identify which properties were sent.
2. Apply changes to the current state according to the null policy.
3. Check constraints and invariants on the merged object.
4. Persist changes inside a transaction if needed.

Validation on a fresh patch DTO cannot replace validating the final state if rules depend on stored data.

## 12. Choosing a Policy per Use Case

| Update requirement | Suitable policy |
|---|---|
| Missing keeps old value | Property absent from JSON; update reader does not assign that property |
| Null clears old value | `Nulls.SET` or appropriate default policy for reference types |
| Null is disallowed | `Nulls.FAIL` or Bean Validation depending on when rejection is needed |
| Null converted to empty value | `Nulls.AS_EMPTY` |
| Null keeps old value | `Nulls.SKIP` when updating an existing instance |
| Skip `null` in collection elements | `contentNulls = Nulls.SKIP` |
| Merge nested objects | `@JsonMerge` combined with an appropriate update API |
| Need to distinguish missing/null in complex logic | `JsonNode` or a patch model with presence state |

No single policy suits every property. `nickname` may allow `null` to clear; a `roles` list may require never receiving `null`; a notes field may convert `null` to an empty string. The API contract must describe each field clearly.

## 13. Processing Sequence When Updating an Object

When receiving JSON used to update an existing object, determine:

1. Is the JSON syntactically valid?
2. Which properties actually appear?
3. Do present properties have `null`, empty, or concrete values?
4. Will Jackson update an existing object or create a new object?
5. Is each property's null policy `SET`, `SKIP`, `FAIL`, `AS_EMPTY`, or `DEFAULT`?
6. If a property is a collection/map, do the container and content null policies differ?
7. Do nested objects need merging via `@JsonMerge`?
8. After updating, does the object still satisfy validation and domain invariants?
9. Does the API implement `PUT`, `PATCH`, JSON Merge Patch, or JSON Patch matching its published semantics?

Distinguishing skipping `null` from overwriting existing values with `null` helps prevent accidentally deleting data during updates. A missing property typically signals no change for that property; an explicit `null` is an input with its own meaning. Jackson provides the tools to control assignment, while the application must decide the update semantics and verify that the final state is valid.

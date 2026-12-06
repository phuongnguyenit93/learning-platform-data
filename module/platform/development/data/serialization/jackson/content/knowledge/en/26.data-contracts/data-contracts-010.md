# Preserving the Meaning of Null, Missing, and Default Across Versions

In JSON, a property can be **absent**, present with **null**, or present with a **specific value**. These three states are often conflated as "no data", yet they carry different meanings for APIs and long-lived stored data.

For example, these three payloads are not equivalent:

```json
{}
```

```json
{"nickname": null}
```

```json
{"nickname": "An"}
```

An absent property can mean "the sender did not provide this information" or "keep the current value". JSON null can mean "clear the value" or "the value is known to be empty". A concrete value means "set it to this value". If an application changes how it serializes or deserializes without preserving these distinctions, a newer version can lose data, overwrite values unintentionally, or break compatibility with older consumers.

In Jackson, the two directions must be designed separately:

- **Serialization:** decides when null, empty, or default properties are written to JSON or omitted.
- **Deserialization:** decides what happens when a property is present, missing, or null.

Policies in the two directions are not automatically symmetric. Omitting null fields during serialization does not mean every missing field during deserialization becomes null; nor does it mean Jackson automatically applies business defaults.

## 1. Three States of a Property

Consider the nickname property:

| JSON State | Example | Typical Meaning |
|---|---|---|
| Absent/missing | `{}` | No information provided about the property |
| Present with null | `{"nickname": null}` | Information provided and value explicitly specified as null |
| Present with value | `{"nickname": "An"}` | Set or replace with a concrete value |

The application must define semantics per contract. In a user-creation API, missing and null might both result in no nickname. In a profile-update API, missing usually means "no change", whereas null can mean "clear the nickname".

A JSON object can also contain empty but non-null values:

```json
{
  "nickname": "",
  "tags": [],
  "metadata": {}
}
```

An empty string, empty array, and empty object are still present JSON values. They differ from both missing and null.

## 2. Serialization: When to Write Null, Empty, or Default?

With ordinary beans, Jackson typically writes null reference properties as JSON null:

```java
public record Profile(String name, String nickname) {}

Profile profile = new Profile("An", null);
String json = mapper.writeValueAsString(profile);
```

JSON looks like:

```json
{
  "name": "An",
  "nickname": null
}
```

If the contract requires always emitting the property, even when null, use inclusion ALWAYS:

```java
@JsonInclude(JsonInclude.Include.ALWAYS)
public record Profile(String name, String nickname) {}
```

To omit null properties, use NON_NULL:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record Profile(String name, String nickname) {}
```

When nickname is null, output contains only name. NON_NULL omits only null values; empty strings, empty collections, and empty maps are still written.

Common inclusion policies:

| Include | Typical Omission Condition |
|---|---|
| ALWAYS | Does not omit properties based on value |
| NON_NULL | Omits Java null values |
| NON_ABSENT | Omits null and absent values of supported absent types, e.g. Optional.empty() with the corresponding module |
| NON_EMPTY | Omits null and values treated as empty such as empty strings, empty collections/maps, empty arrays |
| NON_DEFAULT | Omits values considered defaults under Jackson rules for that scope/configuration |
| CUSTOM | Uses an application-defined filter |

Example NON_EMPTY:

```java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public record SearchResponse(
        String query,
        List<String> results,
        Map<String, String> facets
) {}
```

If results is an empty list and facets is an empty map, those properties can be omitted. That may prevent consumers from distinguishing "searched and found zero results" from "the server did not supply the field".

NON_DEFAULT must be used cautiously. Default values depend on property type, primitive defaults, default constructors, or inclusion scope. Do not assume a business value like status = "NEW" will automatically be treated as a default as expected.

Inclusion can be configured at the class, property, or mapper level. Property-level rules can override global policies. Define the policy clearly for every contract.

## 3. Serialization and Deserialization Are Separate Policies

Suppose a serializer omits nickname when null:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record Profile(String name, String nickname) {}
```

When writing an object with null nickname, the JSON is:

```json
{"name":"An"}
```

When reading this JSON, Jackson sees no nickname property. On a mutable bean, the field may retain a previously initialized value or Java default. On a record creator, the parameter may receive null or the corresponding primitive default depending on type and configuration.

You cannot infer from NON_NULL that Jackson will apply a business default like "Guest". JsonInclude only governs serialization.

Likewise, deserialization settings for null do not determine whether null is emitted on output. Test both directions independently.

## 4. Missing Properties in Mutable Beans

Consider a class with field initializers:

```java
public class UserPreferences {
    private String theme = "light";
    private boolean emailEnabled = true;

    public String getTheme() {
        return theme;
    }

    public void setTheme(String theme) {
        this.theme = theme;
    }

    public boolean isEmailEnabled() {
        return emailEnabled;
    }

    public void setEmailEnabled(boolean emailEnabled) {
        this.emailEnabled = emailEnabled;
    }
}
```

If JSON omits theme and emailEnabled, Jackson normally does not call setters for those properties. Values set in field initializers/constructors can be retained.

With JSON:

```json
{}
```

the resulting values can be theme = "light" and emailEnabled = true.

If JSON sends:

```json
{
  "theme": null,
  "emailEnabled": false
}
```

theme goes through the property's null policy; emailEnabled is set to false. For reference properties, null is usually assigned. For primitives, watch FAIL_ON_NULL_FOR_PRIMITIVES.

Key takeaway: missing usually does not trigger the setter; explicit null is an input value and triggers the property's null-handling policy.

## 5. Controlling Explicit Null with JsonSetter

@JsonSetter lets you specify how Jackson handles JSON null for a property. The nulls attribute applies to the property itself; contentNulls applies to null elements inside containers.

| Nulls | Behavior |
|---|---|
| SET | Assigns null per normal behavior |
| SKIP | Skips assignment when input is null; existing/initialized value is retained |
| FAIL | Rejects null input |
| AS_EMPTY | Uses the empty value provided by the target type's deserializer |
| DEFAULT | Uses Jackson's default null policy |

Skipping explicit null:

```java
public class UserPreferences {
    private String theme = "light";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setTheme(String theme) {
        this.theme = theme;
    }

    public String getTheme() {
        return theme;
    }
}
```

With {"theme": null}, the setter is skipped and theme stays "light" if the object was initialized with that value.

Rejecting null:

```java
@JsonSetter(nulls = Nulls.FAIL)
public void setEmail(String email) {
    this.email = email;
}
```

If JSON contains null email, Jackson raises a mapping error instead of calling the setter with null.

Using empty value:

```java
@JsonSetter(nulls = Nulls.AS_EMPTY)
public void setTags(List<String> tags) {
    this.tags = tags;
}
```

Empty behavior depends on the target type's deserializer. For standard collections, the empty value is typically an empty collection.

DEFAULT does not mean taking a business value from an annotation. It falls back to Jackson's default null policy.

## 6. Nulls Inside Collection Elements: contentNulls

A collection property can be non-null while its elements include null:

```json
{
  "tags": ["java", null, "jackson"]
}
```

Use contentNulls to control null elements:

```java
public class UserPreferences {
    @JsonSetter(contentNulls = Nulls.SKIP)
    private List<String> tags = new ArrayList<>();
}
```

Distinction:
- nulls: the tags property itself is null.
- contentNulls: an element inside tags is null.

Hence {"tags": null} differs from {"tags": ["java", null]}.

## 7. Creator Properties: Missing and Null

With constructors/property creators, Jackson must instantiate the object by calling the constructor. If a property is missing, the creator parameter still has to receive some value; it cannot simply "skip calling a setter" like a mutable bean.

```java
public record Account(
        String accountNumber,
        BigDecimal balance
) {}
```

Input missing balance:

```json
{"accountNumber":"AC-001"}
```

Depending on parameter type and configuration, Jackson may pass null for BigDecimal. To reject missing creator properties, enable:

```java
ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
        .build();
```

To reject creator properties receiving explicit null:

```java
strictMapper.enable(
        DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES
);
```

For primitives, you can enable:

```java
strictMapper.enable(
        DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES
);
```

These features have broad effects across a mapper/reader. If only one DTO requires strict rules, consider configuring a dedicated ObjectReader or validating at the DTO/service layer.

@JsonProperty(required = true) can express requiredness, especially for creator properties; exact behavior depends on property kind, creator, and version. Explicitly test both missing and explicit null.

## 8. Where Do Actual Default Values Come From?

Defaults can be established at several layers:

1. Java field initializer: value assigned when the object is instantiated.
2. Constructor: constructor supplies a value if the parameter is not provided.
3. Builder: builder holds defaults prior to build().
4. Deserializer: custom deserializer or null provider converts input per rules.
5. Service/domain layer: application applies business defaults after parsing.
6. Migration layer: data from older versions is transformed per schema version.

Field initializer example:

```java
public class NotificationSettings {
    private boolean enabled = true;
    private String channel = "email";
}
```

If JSON omits properties and Jackson constructs the bean and sets only present properties, initializers can remain intact.

Constructor applying a default:

```java
public final class RetryPolicy {
    private final int maxAttempts;

    @JsonCreator
    public RetryPolicy(
            @JsonProperty("maxAttempts") Integer maxAttempts
    ) {
        this.maxAttempts = maxAttempts == null ? 3 : maxAttempts;
    }

    public int getMaxAttempts() {
        return maxAttempts;
    }
}
```

This example merges missing and explicit null into the same default 3. Use this only when the contract defines both cases as having the same meaning. If missing means keep the value while null means clear it, this constructor cannot represent those semantics.

### 8.1. JsonProperty.defaultValue does not apply runtime defaults automatically

You may encounter:

```java
@JsonProperty(defaultValue = "3")
private int maxAttempts;
```

defaultValue in JsonProperty is primarily metadata for modules, frameworks, or schema tools. Jackson Databind does not automatically apply that string as a runtime default for missing properties in all cases.

When actual defaults are needed, use field initializers, constructors, builders, custom deserializers, or explicit migration logic. Do not rely on the defaultValue annotation without testing real runtime behavior.

## 9. Optional Does Not Preserve All Three States Automatically

With jackson-datatype-jdk8 registered, Jackson can handle Optional<T>:

```java
public record Profile(
        String name,
        Optional<String> nickname
) {}
```

Optional.of("An") represents a present value; Optional.empty() represents no value.

However, Optional.empty() does not automatically distinguish a missing JSON property from an explicit null property across all deserialization paths. Both can map to empty. Optional is helpful for modeling presence/absence in the domain, but is not a general tri-state type for PATCH.

To omit absent Optional values during serialization, use JsonInclude.Include.NON_ABSENT when the module supports that absent type. Verify actual JSON output with your exact module/version.

## 10. PATCH: Missing Keeps Existing, Null Can Clear

One of the most important places to separate missing and null is partial-update APIs.

Suppose an existing profile is:

```json
{
  "displayName": "An",
  "nickname": "An Nguyen"
}
```

Client sends:

```json
{
  "displayName": "An Tran"
}
```

Intended meaning is usually: displayName changes to An Tran; nickname was not sent so keep An Nguyen.

If the client sends:

```json
{
  "nickname": null
}
```

intended meaning can be to clear nickname.

A plain DTO:

```java
public record ProfilePatch(
        String displayName,
        String nickname
) {}
```

can collapse both missing and explicit null into Java null. The service cannot tell whether to keep or clear nickname.

### 10.1. Preserving presence with JsonNode

One option is reading the PATCH body into an ObjectNode:

```java
ObjectNode patch = (ObjectNode) mapper.readTree(requestBody);

if (patch.has("nickname")) {
    JsonNode nicknameNode = patch.get("nickname");

    if (nicknameNode.isNull()) {
        profile.clearNickname();
    } else {
        profile.setNickname(nicknameNode.asText());
    }
}

// If patch has no nickname, keep the current value.
```

has("nickname") returns true even when the field exists with JSON null. get("nickname") returns a null-value node for explicit null; if the property does not exist, get returns Java null.

This keeps all three cases distinct and works well when a PATCH contract has many optional fields.

### 10.2. Using a tri-state wrapper

A wrapper type can express three states:
- Undefined: property did not appear.
- Explicit null: property is present and null.
- Value: property has a value.

Conceptual type example:

```java
sealed interface PatchField<T> {
    record Undefined<T>() implements PatchField<T> {}
    record NullValue<T>() implements PatchField<T> {}
    record Value<T>(T value) implements PatchField<T> {}
}
```

Declaring the wrapper type alone is not enough. You need a custom deserializer/binder or initializer so an omitted property stays Undefined while present properties bind to NullValue or Value.

Some libraries provide JsonNullable<T> for this purpose. When using one, inspect its accompanying Jackson module and exact version contract.

### 10.3. JSON Merge Patch

If an API follows JSON Merge Patch (RFC 7396), the basic rules are:
- Absent member: leave target member unchanged.
- Member present with null: remove target member.
- Member present with value: add or replace member.
- Nested objects are merged recursively.
- Arrays are replaced as a whole value, not merged element-by-element.

Example:

```json
{
  "nickname": null,
  "address": {
    "city": "Da Nang"
  }
}
```

These are Merge Patch semantics. Not every endpoint accepting a JSON object automatically follows RFC 7396. When adopting this standard, advertise the application/merge-patch+json media type and implement object/array/null rules accurately.

## 11. Updating Existing Objects with readerForUpdating and JsonMerge

Jackson provides an API to update an existing object:

```java
ObjectReader updater = mapper.readerForUpdating(existingProfile);
updater.readValue(patchJson);
```

With a mutable bean, absent properties are normally left unassigned so existing values are kept. Properties with explicit null pass through the property's null policy.

However, this is not automatically a full JSON Merge Patch implementation. Merging nested objects and collections can differ from expectations; define the contract and test it.

JsonMerge can ask Jackson to merge property contents instead of replacing the entire value in some cases:

```java
public class UserPreferences {
    @JsonMerge
    private Map<String, String> options = new HashMap<>();
}
```

When merging a map, new entries can be added/updated per Jackson semantics. For nested objects and collections, behavior can vary; collections often follow type- and config-specific rules. Never enable JsonMerge globally without testing each property type.

JsonMerge does not mean null automatically becomes "keep unchanged". Combine it with JsonSetter(nulls = ...) when explicit null rules are needed.

## 12. Null, Missing, and Default in Schema Evolution

When an API or message schema gets a new version, common changes include:
- Adding a new property.
- Renaming a property.
- Changing a property type.
- Changing a default.
- Changing null handling.
- Removing an old property.
- Changing enums or polymorphic subtypes.

A small change like omitting null fields to shrink JSON can alter how older consumers interpret payloads if they rely on field presence. Adding new fields can also break older readers if they reject unknown properties.

Evaluate compatibility in both directions:

| Writer | Reader | Question |
|---|---|---|
| Old writer | New reader | If a new field is missing, does the new reader have a safe default? |
| New writer | Old reader | Does the old reader ignore the new field or reject it? |
| New writer with null | Old reader | How does the old reader interpret explicit null? |
| New writer omitting null field | Old reader | Could missing be interpreted as a different default? |
| Data stored years ago | Current code | Are migrations or aliases needed to read the old format? |

A generally safer rule is to add optional properties with clear semantics, preserve the meaning of existing fields, and avoid changing how null/missing are interpreted in minor contract changes.

## 13. Renaming Properties While Still Reading Old Payloads

When a JSON property is renamed, use JsonAlias to accept the old name during deserialization:

```java
public class UserProfile {
    @JsonProperty("displayName")
    @JsonAlias("name")
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Jackson reads both:

```json
{"name":"An"}
```

and:

```json
{"displayName":"An"}
```

When serializing, the primary name selected by JsonProperty—displayName—is used. Aliases primarily support legacy input; they do not cause Jackson to emit both names.

If multiple aliases appear together in one payload, define and test conflict handling. Do not allow senders to supply both old and new names with conflicting values.

## 14. Unknown Properties and Reading Future Payloads

A newer reader or older reader may encounter unfamiliar fields from a newer writer. Two strategies apply:

**Strict reader:** reject unknown properties to detect schema mismatches early.

```java
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

**Forward-tolerant reader:** ignore unfamiliar fields:

```java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Or apply only to a specific DTO:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class LegacyConsumerMessage {
    private String id;
}
```

No single policy fits every system. For critical business commands, strict validation catches errors. For event consumers requiring compatibility with additive fields, ignoring unknown fields can be appropriate.

If unknown fields must be retained for proxying/round-tripping data, use JsonAnySetter to collect extension properties into a map. Ignoring unknown fields means information can be lost when re-serializing.

## 15. Changing a Default Is a Contract Change

Suppose version 1 has:

```java
public class RetryConfig {
    private int maxAttempts = 3;
}
```

Version 2 changes the default to 5. An old payload lacks maxAttempts:

```json
{}
```

When read by version 1, the result is 3; when read by version 2, the result may be 5. The same stored document takes on different meanings depending on code version.

If defaults affect business logic, consider:
- Writing the value explicitly in payloads rather than relying on implicit defaults.
- Including a schemaVersion or configVersion.
- Running a migration when reading legacy data.
- Keeping old-version defaults until data is converted.
- Separating API defaults from domain defaults if the two contracts differ.

Example versioned payload:

```json
{
  "schemaVersion": 1,
  "retry": {}
}
```

Migration logic can apply version 1 defaults before mapping into the current internal model. Do not change global defaults and expect legacy data to preserve its semantics automatically.

## 16. Using schemaVersion and Explicit Migration

For long-lived messages or files, a version field selects the reading rules:

```json
{
  "schemaVersion": 2,
  "profile": {
    "displayName": "An"
  }
}
```

You can deserialize an envelope first:

```java
public record VersionedPayload(
        int schemaVersion,
        JsonNode profile
) {}
```

Then choose the migration:

```java
VersionedPayload payload = mapper.readValue(json, VersionedPayload.class);

JsonNode currentTree = switch (payload.schemaVersion()) {
    case 1 -> migrateV1ToV2(payload.profile());
    case 2 -> payload.profile();
    default -> throw new IllegalArgumentException(
            "Unsupported schema version: " + payload.schemaVersion()
    );
};

CurrentProfile profile = mapper.treeToValue(
        currentTree,
        CurrentProfile.class
);
```

Migration can rename old fields, fill in old-version defaults, translate nulls per historical semantics, normalize enums/date-time formats, or reject data that cannot be interpreted safely.

Separating migration into explicit steps makes testing and auditing easier.

## 17. Testing the Three States with JsonNode

To ensure missing and null are not conflated, test the JSON tree directly:

```java
JsonNode missing = mapper.readTree("{}");
JsonNode explicitNull = mapper.readTree("{\"nickname\":null}");
JsonNode value = mapper.readTree("{\"nickname\":\"An\"}");

assertFalse(missing.has("nickname"));

assertTrue(explicitNull.has("nickname"));
assertTrue(explicitNull.get("nickname").isNull());

assertTrue(value.has("nickname"));
assertTrue(value.get("nickname").isTextual());
assertEquals("An", value.get("nickname").textValue());
```

has() distinguishes a missing field from a null-valued field. hasNonNull() checks that the field exists and is non-null. path() returns MissingNode when the field does not exist:

```java
assertTrue(missing.path("nickname").isMissingNode());
assertTrue(explicitNull.path("nickname").isNull());
```

Do not use asText() as a presence check because it can return empty/default strings for missing or null in ways that hide the distinction in tests.

## 18. Testing JsonSetter for Nulls

Model with default and null policy:

```java
public class Preferences {
    private String theme = "light";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setTheme(String theme) {
        this.theme = theme;
    }

    public String getTheme() {
        return theme;
    }
}
```

Testing missing:

```java
Preferences missing = mapper.readValue("{}", Preferences.class);
assertEquals("light", missing.getTheme());
```

Testing explicit null:

```java
Preferences explicitNull = mapper.readValue(
        "{\"theme\":null}",
        Preferences.class
);
assertEquals("light", explicitNull.getTheme());
```

With Nulls.SET, explicit null is assigned to reference properties. With Nulls.FAIL, tests verify Jackson throws a mapping exception. SKIP skips the null assignment; the retained value comes from the field initializer, constructor, or object being updated.

## 19. Testing Missing and Null on Objects Being Updated

When using readerForUpdating, verify keep-existing-value semantics:

```java
public class Profile {
    private String nickname;

    public Profile() {
    }

    public Profile(String nickname) {
        this.nickname = nickname;
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

Test:

```java
Profile profile = new Profile("An Nguyen");

mapper.readerForUpdating(profile).readValue("{}");
assertEquals("An Nguyen", profile.getNickname());

mapper.readerForUpdating(profile)
        .readValue("{\"nickname\":null}");
assertNull(profile.getNickname());
```

Outcome depends on the property's null policy. If the setter is configured with Nulls.SKIP, explicit null will not change the current value. For nested objects, maps, and collections, test JsonMerge and null handling separately.

## 20. Policy Selection Table by Use Case

| Use Case | Missing | Explicit Null | Value |
|---|---|---|---|
| Resource creation | Use default or reject if required | Accept/reject per schema | Assign value |
| Profile PATCH | Keep existing value | Clear or set null | Update value |
| System configuration | Use version default | Usually reject or clear override | Override config |
| Immutable event | Required fields must usually not be missing | Accept only if allowed by schema | Event data |
| Long-lived stored data | Migration/default per schema version | Preserve historical semantics | Read per schema |
| Search filter | Do not apply filter | Can match null values if defined by contract | Filter by value |

This is a starting pattern; specific contracts must document semantics for every property.

## 21. Workflow for Designing Null/Default Rules in a Contract

When adding or editing a property, explicitly decide:

1. Is the property required in requests?
2. Does missing mean use a default, keep the existing value, or return an error?
3. Is explicit null allowed?
4. If null is allowed, does it mean clear, unknown, or empty?
5. What do empty string, empty array, and empty object mean?
6. Are defaults applied in the Java model, constructor, builder, deserializer, or migration?
7. During serialization, are null/default/empty values emitted or omitted?
8. How do older consumers handle new fields or omitted fields?
9. Does stored data from older versions need migration?
10. Do tests cover missing, null, empty, default, normal values, and older versions?

Document these decisions in the schema/API docs. No property should rely on "Jackson's default behavior" when those semantics affect business data.

## 22. Key Takeaways

Missing, explicit null, and a concrete value are three distinct states. In mutable beans, missing properties usually do not invoke setters so field initializers/constructor values can be retained; explicit null goes through null policies. With creators/records, missing properties must still be resolved when calling constructors and may require FAIL_ON_MISSING_CREATOR_PROPERTIES. Primitives, wrappers, and Optional have different semantics.

On the write side, JsonInclude decides whether null/absent/empty/default properties appear; NON_NULL, NON_ABSENT, NON_EMPTY, and NON_DEFAULT are not equivalent. On the read side, JsonSetter(nulls = ..., contentNulls = ...) controls explicit null; JsonProperty(defaultValue = ...) does not automatically provide runtime defaults for Databind.

For PATCH, missing usually means keep unchanged, null can mean clear, and a value means replace. Plain DTOs can lose the missing/null distinction; use JsonNode, tri-state wrappers, or a presence-aware mechanism. When schemas evolve, test old-writer/new-reader and new-writer/old-reader, preserve defaults per version, and use explicit aliases and migrations.

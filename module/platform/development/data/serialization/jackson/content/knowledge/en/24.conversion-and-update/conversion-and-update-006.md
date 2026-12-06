# Distinguishing Value Replacement and Structural Merging with JsonMerge

## 1. Two different ways to update JSON

When an application receives JSON to update an existing Java object, there are two common ways to handle it:

- **Replace:** the new property value replaces the old value. For a nested object, Jackson may instantiate a new object from JSON and assign it to the property, causing old fields that were not sent to be lost.
- **Merge:** new data is applied onto the existing structure. Unmentioned parts can continue retaining their old values, while sent parts are updated.

Jackson provides the JsonMerge annotation to request merging a property during operations that update an existing object. This annotation is especially useful for nested POJOs, Maps, and Collections.

For example, the existing object:

~~~json
{
  "id": "U-10",
  "profile": {
    "city": "Da Nang",
    "timezone": "Asia/Ho_Chi_Minh"
  },
  "preferences": {
    "theme": "light",
    "language": "vi"
  }
}
~~~

The update JSON only sends:

~~~json
{
  "profile": {
    "city": "Hue"
  },
  "preferences": {
    "theme": "dark"
  }
}
~~~

If the nested properties are replaced wholesale, profile may lose timezone and preferences may lose language. If merged, city changes to Hue, theme changes to dark, while timezone and language are preserved.

## 2. JsonMerge operates during update operations

JsonMerge belongs to the com.fasterxml.jackson.annotation package. It marks a property to be merged with its existing value rather than replacing that value when Jackson performs an update.

Commonly used APIs for updating an existing object:

- ObjectReader.readerForUpdating(existing).readValue(json)
- ObjectMapper.updateValue(existing, overrides)

Example with readerForUpdating:

~~~java
ObjectMapper mapper = new ObjectMapper();

Account account = loadExistingAccount();
String updateJson = """
        {
          "displayName": "Lan Nguyen"
        }
        """;

mapper.readerForUpdating(account).readValue(updateJson);
~~~

Jackson applies properties present in the JSON onto the account instance. Absent properties are normally not updated. JsonMerge changes how a present property is applied when its current value is a mergeable structure.

Point to remember: JsonMerge is not a command that automatically merges every readValue() call into a new object. When creating a new object, there is no old value to merge with. The annotation takes effect in update operations that have an existing instance.

## 3. Java model example

Suppose an account has a nested profile, a preferences map, and a tag list:

~~~java
public class Profile {
    private String city;
    private String timezone;

    public Profile() {
    }

    public Profile(String city, String timezone) {
        this.city = city;
        this.timezone = timezone;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getTimezone() {
        return timezone;
    }

    public void setTimezone(String timezone) {
        this.timezone = timezone;
    }
}
~~~

Mark properties to merge:

~~~java
import com.fasterxml.jackson.annotation.JsonMerge;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class Account {
    private String id;
    private String displayName;

    @JsonMerge
    private Profile profile;

    @JsonMerge
    private Map<String, String> preferences = new LinkedHashMap<>();

    @JsonMerge
    private List<String> tags = new ArrayList<>();

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Profile getProfile() {
        return profile;
    }

    public void setProfile(Profile profile) {
        this.profile = profile;
    }

    public Map<String, String> getPreferences() {
        return preferences;
    }

    public void setPreferences(Map<String, String> preferences) {
        this.preferences = preferences;
    }

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
~~~

JsonMerge is placed on properties that should be updated by merging. Other properties like id and displayName continue using standard update behavior.

## 4. Updating a nested POJO: keeping unsent fields

Create the current object:

~~~java
Account account = new Account();
account.setId("U-10");
account.setDisplayName("Lan");
account.setProfile(
        new Profile("Da Nang", "Asia/Ho_Chi_Minh")
);
~~~

Perform update:

~~~java
String json = """
        {
          "profile": {
            "city": "Hue"
          }
        }
        """;

ObjectMapper mapper = new ObjectMapper();
mapper.readerForUpdating(account).readValue(json);
~~~

Because the profile property has JsonMerge, Jackson updates the existing Profile object. The city field is changed to Hue; the timezone field is absent from JSON so it remains unchanged.

Result:

~~~java
System.out.println(account.getProfile().getCity()); // Hue
System.out.println(account.getProfile().getTimezone()); // Asia/Ho_Chi_Minh
~~~

If JsonMerge is removed from profile, Jackson may deserialize a fresh Profile from the sent JSON object and replace the current property. The new object only has city; timezone was not sent so it takes the type's default value (here null).

| Way of updating profile | city | timezone |
|---|---|---|
| Without JsonMerge | Hue | null |
| With JsonMerge | Hue | Asia/Ho_Chi_Minh |

This is the core difference between replace and merge for a nested POJO.

## 5. Merging Maps by key

For a Map, merging processes entries by key:

- Keys present only in the old Map continue to exist.
- Keys appearing in JSON are added if absent.
- Existing keys are updated with new values.

Suppose the initial Map is:

~~~java
account.getPreferences().put("theme", "light");
account.getPreferences().put("language", "vi");
~~~

Update JSON:

~~~json
{
  "preferences": {
    "theme": "dark",
    "notifications": "enabled"
  }
}
~~~

After updating with JsonMerge:

~~~json
{
  "theme": "dark",
  "language": "vi",
  "notifications": "enabled"
}
~~~

Example:

~~~java
String json = """
        {
          "preferences": {
            "theme": "dark",
            "notifications": "enabled"
          }
        }
        """;

mapper.readerForUpdating(account).readValue(json);

System.out.println(account.getPreferences());
~~~

Without JsonMerge, the Map property is usually replaced by a Map built from the new payload; the language key is lost. With JsonMerge, unmentioned old keys are preserved.

For Maps whose values are objects or nested Maps, how deeply updates occur inside values still depends on the value deserializer and merge metadata on the corresponding property. Do not assume a single annotation on a Map always creates an infinitely recursive deep merge for every nested structure. Place merge policies at the right property boundaries and test actual structures.

## 6. Merging Collections: new elements are appended

For supported Collections, merging usually applies incoming elements to the existing collection instead of replacing the collection with a new instance. For a List, the usual behavior is appending elements from JSON to the end of the list.

Example initial list:

~~~java
account.getTags().add("beta");
account.getTags().add("newsletter");
~~~

Update JSON:

~~~json
{
  "tags": ["premium"]
}
~~~

After merging, the list looks like:

~~~json
["beta", "newsletter", "premium"]
~~~

Collection merging does not automatically recognize which elements represent the same business entity. If beta is sent again, that element may be added a second time. JsonMerge does not automatically deduplicate elements, update an element by ID, or infer deletion from an element's absence.

If you need to replace the entire list, do not use merge on that property or provide a separate replace operation. If you need updating by ID, write domain logic or a custom deserializer matching the data model.

## 7. Scalars and arrays do not have the same merge semantics

Merging makes the most sense for structures that can be updated partially. For scalar values like String, Integer, Boolean, or enums, there are no child parts to merge; the new value typically replaces the old value.

Example:

~~~java
account.setDisplayName("Lan");

mapper.readerForUpdating(account).readValue("""
        {"displayName":"Lan Nguyen"}
        """);

System.out.println(account.getDisplayName()); // Lan Nguyen
~~~

JsonMerge does not turn a String into a character-concatenated structure. Placing the annotation on a scalar does not produce merge behavior equivalent to POJOs, Maps, or Collections; use standard value replacement.

Java arrays have fixed size and cannot append elements directly. Jackson does not support merging arrays by appending like Collections; during updates, arrays are handled by replacing the value. If adding/removing elements is needed, use a Collection like List or write custom update rules.

| Property type | Common merge behavior |
|---|---|
| Nested POJO | Updates existing object with the sent properties |
| Map | Merges entries by key |
| Collection/List | Adds incoming elements to existing collection |
| Java array | Does not support Collection-style merge; uses new value to replace |
| Scalar | No child structure to merge; new value replaces old |

## 8. Running an update with readerForUpdating

A complete example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

public class MergeExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        Account account = new Account();
        account.setId("U-10");
        account.setDisplayName("Lan");
        account.setProfile(
                new Profile("Da Nang", "Asia/Ho_Chi_Minh")
        );
        account.getPreferences().put("theme", "light");
        account.getPreferences().put("language", "vi");
        account.getTags().add("beta");
        account.getTags().add("newsletter");

        String patch = """
                {
                  "displayName": "Lan Nguyen",
                  "profile": {
                    "city": "Hue"
                  },
                  "preferences": {
                    "theme": "dark",
                    "notifications": "enabled"
                  },
                  "tags": ["premium"]
                }
                """;

        mapper.readerForUpdating(account).readValue(patch);

        System.out.println(
                mapper.writerWithDefaultPrettyPrinter()
                        .writeValueAsString(account)
        );
    }
}
~~~

The output demonstrates the rules:

- displayName is a scalar so it is replaced with the new value.
- profile is updated in place; the old timezone is preserved.
- preferences is merged by key; the old language is preserved.
- tags receives the additional premium element at the end.

Properties absent from JSON, such as id, are not updated.

## 9. Updating with ObjectMapper.updateValue

ObjectMapper.updateValue(valueToUpdate, overrides) is a convenience API for applying an object containing override values onto an existing object:

~~~java
Account overrides = new Account();
overrides.setDisplayName("Lan Nguyen");
overrides.setProfile(new Profile("Hue", null));

mapper.updateValue(account, overrides);
~~~

This API is useful when update data is already in a Java object rather than a JSON string. How merging is applied still depends on merge metadata and property deserializers. When the input source is clearly JSON and you want direct visibility into binding, readerForUpdating usually expresses the intent more directly.

Do not confuse updateValue with manually calling setters. Jackson still uses serializers/deserializers and mapper configuration to apply overrides. Test properties with JsonMerge, null policies, and custom deserializers in the exact update flow the application uses.

## 10. Null, missing properties, and merge

JsonMerge does not make null, missing, and value the same state. Distinguish them:

| Input JSON | Meaning in update |
|---|---|
| Property absent | No update data for the property; current value is typically kept |
| Property with value null | Processed per null policy; by default, often replaces current value with null |
| Property with object/Map/Collection | Applies merge if property is annotated and type supports it |
| Property with scalar | Replaces current value with new scalar |

Example:

~~~java
@JsonMerge
private Profile profile;
~~~

With JSON lacking profile, the existing object is kept. With JSON {"profile": null}, profile is typically set to null under default null handling. With JSON {"profile": {"city": "Hue"}}, the existing Profile object is updated.

If explicit null should not clear the existing object, combine with JsonSetter(nulls = Nulls.SKIP):

~~~java
@JsonMerge
@JsonSetter(nulls = Nulls.SKIP)
private Profile profile;
~~~

Then explicit null is skipped per the null policy, while non-null objects are still merged. This is a property-specific policy; test it together with JsonMerge.

## 11. JsonMerge is not JSON Merge Patch (RFC 7396)

The name JsonMerge can easily lead readers to confuse it with the HTTP JSON Merge Patch standard (RFC 7396). These are two different concepts:

- JsonMerge is a Jackson annotation controlling how a property is merged during an object update operation.
- JSON Merge Patch is a standardized patch format for HTTP. Under RFC 7396, objects are merged recursively, a member with value null indicates deleting that member, and arrays are replaced as a whole value.

Comparison:

| Behavior | Jackson JsonMerge | JSON Merge Patch (RFC 7396) |
|---|---|---|
| Scope | Annotated property in an update operation | Algorithm applied to a JSON document |
| Object | Deserializer updates existing object | Recursive member merge |
| Map | Merges entries by key | Null member deletes the corresponding key |
| Collection | May append elements to existing collection | New array replaces old array |
| Null | Follows Jackson's null provider/null policy | Null in patch object means delete member |
| Scalar | Replaces value | Replaces value |

Because semantics differ, do not use JsonMerge and claim the API implements RFC 7396. If an endpoint advertises JSON Merge Patch, use an algorithm or library that implements the specification properly, including member deletion and array replacement rules.

## 12. Merging does not automatically create delete operations

A merge payload usually only specifies values to add or update. The absence of a key does not mean that key should be deleted:

~~~json
{
  "preferences": {
    "theme": "dark"
  }
}
~~~

With Map merge, the old language key remains because the payload does not mention it.

If deleting a key is needed, you can:

- Invoke domain logic to remove keys using a separate deletion list.
- Use a patch DTO with a removeKeys field.
- Use JSON Patch or JSON Merge Patch if the API follows those standards.
- Use a dedicated endpoint for removal.

Do not assume null means key deletion if the current contract defines null as a valid value. Explicitly specify the meaning of null and delete operations.

## 13. Nested merging is not implicitly infinite deep merge

Suppose Account has Profile, and Profile in turn contains an Address object:

~~~java
public class Profile {
    private String city;

    @JsonMerge
    private Address address;

    // getters/setters
}
~~~

~~~java
public class Address {
    private String street;
    private String ward;

    // getters/setters
}
~~~

If address should be updated partially, the address property also needs an appropriate merge policy. The annotation on Account.profile defines how Jackson updates Profile; it should not be taken as a guarantee that every child object at every depth is merged the same way.

Place annotations at each boundary where old structure must be retained, and test nested payloads. This prevents part of the data from being replaced unintentionally or, conversely, old data from lingering when business logic expects a full replacement.

## 14. Limitations and conditions for merge to work

Several points to consider:

- The property must be recognized by Jackson and have an existing value to merge into.
- The data type must have a deserializer supporting updates into an existing value.
- POJOs generally need a way for Jackson to update properties, such as setters or accessible fields per configuration.
- Collections must be mutable if elements are to be appended.
- An immutable or unmodifiable collection may not support in-place merging.
- If the current value is null, Jackson cannot update a nonexistent instance; it must instantiate a new value via the deserializer.
- Custom deserializers must support the update path to participate in merging; not every deserializer can update an old value.

If JsonMerge does not yield expected results, check the property type, current value, collection mutability, custom deserializers, and the update API being called.

## 15. Testing replace and merge

Test the same payload against two models: one property without JsonMerge and one property with the annotation. That makes the difference clear in the results.

Test matrix:

| Case | Current value | Update JSON | Expected result with merge |
|---|---|---|---|
| Partial POJO | Both city and timezone set | Send only new city | city changes, timezone kept |
| Partial Map | theme and language set | Send only new theme | theme changes, language kept |
| Map add key | theme set | Send notifications | notifications key added |
| List append | [beta, newsletter] | [premium] | [beta, newsletter, premium] |
| Scalar update | displayName = Lan | displayName = Lan Nguyen | Replaced with Lan Nguyen |
| Missing property | profile has data | Omit profile | Keep current profile |
| Explicit null | profile has data | profile = null | Follows null policy; default usually sets null |
| Collection duplicate | [beta] | [beta] | May become [beta, beta]; does not auto-dedupe |
| Array | Existing array | New array | Replaces array; does not append like Collection |

Example JUnit test for POJO:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class JsonMergeTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void mergesNestedPojoAndPreservesMissingField() throws Exception {
        Account account = new Account();
        account.setProfile(
                new Profile("Da Nang", "Asia/Ho_Chi_Minh")
        );

        mapper.readerForUpdating(account).readValue("""
                {
                  "profile": {
                    "city": "Hue"
                  }
                }
                """);

        assertEquals("Hue", account.getProfile().getCity());
        assertEquals(
                "Asia/Ho_Chi_Minh",
                account.getProfile().getTimezone()
        );
    }

    @Test
    void mergesMapEntriesInsteadOfReplacingWholeMap() throws Exception {
        Account account = new Account();
        account.getPreferences().put("theme", "light");
        account.getPreferences().put("language", "vi");

        mapper.readerForUpdating(account).readValue("""
                {
                  "preferences": {
                    "theme": "dark"
                  }
                }
                """);

        assertEquals("dark", account.getPreferences().get("theme"));
        assertEquals("vi", account.getPreferences().get("language"));
    }

    @Test
    void appendsIncomingCollectionElements() throws Exception {
        Account account = new Account();
        account.getTags().add("beta");

        mapper.readerForUpdating(account).readValue("""
                {
                  "tags": ["premium"]
                }
                """);

        assertEquals(
                List.of("beta", "premium"),
                account.getTags()
        );
    }
}
~~~

The tests above assume Account declares JsonMerge on profile, preferences, and tags as in the earlier example. Run them on the application's actual Jackson version because deserializer and collection types can affect update details.

## 16. When to use replace, when to use merge?

| Need | Suitable approach |
|---|---|
| Client sends complete child object and wants to replace it | Replace |
| Client sends only a few fields of child object, must keep the rest | JsonMerge |
| Update Map key by key | JsonMerge on Map |
| Append elements to existing Collection | JsonMerge on mutable Collection |
| Replace entire list with payload | Replace |
| Update Collection elements by ID | Domain logic or custom update |
| Delete Map key per standard HTTP semantics | JSON Merge Patch or explicit delete logic |
| Delete an array element by index | JSON Patch or domain operation |
| Null must mean skip | JsonSetter(nulls = Nulls.SKIP) combined with merge if appropriate |

Choose according to business meaning, not merely Java structure. For example, a list of roles may need full replacement to avoid leaving old permissions behind, whereas a UI preferences Map may fit key-by-key merging.

## 17. Conclusion

JsonMerge instructs Jackson to merge JSON values into existing structures during update operations instead of replacing the entire property. For nested POJOs, sent fields are updated and missing fields are preserved; for Maps, entries are merged by key; for Collections, incoming elements are typically appended to the existing collection. Scalars are still replaced, and Java arrays are not merged like Collections. Missing properties usually remain unchanged; explicit null still follows the null policy and may set the current value to null. JsonMerge is not synonymous with JSON Merge Patch RFC 7396: the two mechanisms have different rules for arrays, null, and key deletion. Annotate the right properties, explicitly define null/removal semantics, and test both replace and merge against realistic payloads.

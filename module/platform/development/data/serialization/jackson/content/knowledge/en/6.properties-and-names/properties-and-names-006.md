# Accepting Legacy Names with @JsonAlias

When an API or JSON file changes a property name, the application may need to continue reading data from older clients for a period of time. Jackson provides the `@JsonAlias` annotation so a Java property can accept multiple JSON names during **deserialization**.

Aliases allow data contract transitions to happen incrementally: the application accepts both new and old names while still emitting a single canonical name when serializing. This is a useful way to maintain backward compatibility without having to create multiple Java properties with duplicate meanings.

## 1. The problem when JSON property names change

Suppose an API initially receives JSON with a `name` property:

```json
{
  "name": "An"
}
```

Later, the API contract is standardized to `display_name` to unify naming across services:

```json
{
  "display_name": "An"
}
```

If the application maps only the new name, older clients sending `name` might no longer update the Java property as expected. If you simply rename the property in the DTO without compatibility rules, previously issued payloads will run into issues.

We want to achieve two things:

- When reading JSON, accept both `display_name` and the old name `name`.
- When writing JSON, always emit the canonical name `display_name`.

`@JsonAlias` is designed for this situation.

## 2. How does @JsonAlias work?

`@JsonAlias` declares one or more alternative names that Jackson accepts when reading JSON. The annotation belongs to the `com.fasterxml.jackson.annotation` package in Jackson 2.x and was introduced in version 2.9.

Basic syntax:

```java
@JsonAlias("old_name")
private String newName;
```

Multiple aliases can be declared:

```java
@JsonAlias({"old_name", "legacyName", "previous_name"})
private String newName;
```

The names in the alias are mapped to the same Java logical property. An alias is an additional input name; it does not create extra Java fields and does not produce multiple distinct properties on the object.

### 2.1. Full example with canonical and legacy names

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public class UserRequest {
    @JsonProperty("display_name")
    @JsonAlias({"name", "displayName", "full_name"})
    private String displayName;

    public UserRequest() {
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

In the example:

- `displayName` is the property name in Java.
- `@JsonProperty("display_name")` specifies the canonical JSON name.
- `@JsonAlias({"name", "displayName", "full_name"})` allows reading three additional legacy names.

Jackson can map each of the following payloads into the same `displayName` property:

```json
{"display_name": "An"}
```

```json
{"name": "An"}
```

```json
{"displayName": "An"}
```

```json
{"full_name": "An"}
```

Java code uses the exact same reading logic:

```java
ObjectMapper mapper = new ObjectMapper();

UserRequest request = mapper.readValue(
    """
    {"name": "An"}
    """,
    UserRequest.class
);

System.out.println(request.getDisplayName());
```

Output:

```text
An
```

There is no need to write `if/else` branches to check each JSON name before assigning to the object. Alternative name rules are declared right on the property to be mapped.

## 3. Aliases affect only deserialization

This is the most important characteristic to remember: **`@JsonAlias` only adds accepted names when reading JSON; it does not change the name emitted when serializing.**

Example:

```java
ObjectMapper mapper = new ObjectMapper();

UserRequest request = mapper.readValue(
    """
    {"name": "An"}
    """,
    UserRequest.class
);

String output = mapper.writeValueAsString(request);

System.out.println(output);
```

Output:

```json
{"display_name":"An"}
```

Even though the input used the old name `name`, the output still uses the canonical name `display_name` specified by `@JsonProperty`.

The mapping flow can be illustrated as follows:

```text
Input JSON
   |
   +-- "display_name" --+
   +-- "name" ----------+--> Java property: displayName
   +-- "displayName" ---+
   +-- "full_name" -----+
                              |
                              v
                         Java object
                              |
                              v
                       Output JSON
                              |
                              +--> "display_name"
```

This mechanism lets an API keep accepting older clients while gradually unifying emitted data under the new contract.

If the requirement is to **serialize out different names for different clients**, `@JsonAlias` does not solve that direction. In that case, design separate response DTOs, a custom serializer, or a response transformation layer per API version.

## 4. Using @JsonAlias without renaming the canonical name

Combining `@JsonAlias` with `@JsonProperty` is not mandatory. If the canonical name is already the Java name under Jackson's active rules, you can declare only the alias:

```java
import com.fasterxml.jackson.annotation.JsonAlias;

public class CustomerRequest {
    @JsonAlias({"customer_name", "full_name"})
    private String name;

    public CustomerRequest() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

In this case, Jackson reads these names:

- `name` — the regular property name.
- `customer_name` — alias.
- `full_name` — alias.

When serializing, the emitted name remains the canonical name Jackson determines for the property, which in this simple example is `name`.

If the JSON contract has a clear canonical name that differs from the Java name, declare `@JsonProperty` so readers of the code immediately see the expected output name. Aliases only describe compatible names on the input side.

## 5. Where to place @JsonAlias?

`@JsonAlias` can be placed on a field, setter, or creator/constructor parameter used by Jackson to instantiate the object. Choose a location consistent with how the class declares properties.

### 5.1. Placing on a field

```java
public class ProductRequest {
    @JsonProperty("product_code")
    @JsonAlias({"code", "sku"})
    private String productCode;

    public ProductRequest() {
    }

    public String getProductCode() {
        return productCode;
    }

    public void setProductCode(String productCode) {
        this.productCode = productCode;
    }
}
```

This approach is readable when annotations directly describe a property. Jackson needs to recognize the field according to metadata and corresponding visibility rules; placing annotations on a field can cause it to participate in introspection even when not public.

### 5.2. Placing on a setter

If a project organizes annotations on setters, you can write:

```java
public class ProductRequest {
    private String productCode;

    public String getProductCode() {
        return productCode;
    }

    @JsonProperty("product_code")
    @JsonAlias({"code", "sku"})
    public void setProductCode(String productCode) {
        this.productCode = productCode;
    }
}
```

A setter is the value-receiving point during JavaBean-style data binding. When a property has annotations on multiple members such as field, getter, and setter, Jackson merges metadata according to property introspection rules. Avoid declaring conflicting canonical names or aliases across different locations because the configuration becomes hard to understand and maintain.

### 5.3. Placing on a constructor parameter

For immutable classes, a constructor can be the object instantiation point. In that case, declare the canonical name and aliases on the parameter:

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public class ImmutableUserRequest {
    private final String displayName;

    @JsonCreator
    public ImmutableUserRequest(
            @JsonProperty("display_name")
            @JsonAlias({"name", "fullName"})
            String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Here, `@JsonProperty` specifies the property name for the creator to receive the value; `@JsonAlias` adds alternative input names. For multi-parameter constructors, declare metadata for each parameter matching its corresponding property.

For Java records, annotations can be placed on record components when the Jackson version in use supports records and propagates annotations to the elements Jackson introspects:

```java
public record UserRecord(
    @JsonProperty("display_name")
    @JsonAlias({"name", "fullName"})
    String displayName
) {
}
```

Record support depends on the Jackson major/minor version and JDK; if a project uses an older version, verify record support before adopting this pattern.

## 6. Accepting multiple generations of names during contract changes

An API may have undergone several renames:

| Client Generation | JSON Name |
|---|---|
| Oldest client | `full_name` |
| Intermediate client | `name` |
| Current client | `displayName` |
| New canonical contract | `display_name` |

You can declare all input names on one property:

```java
public class ProfileRequest {
    @JsonProperty("display_name")
    @JsonAlias({"full_name", "name", "displayName"})
    private String displayName;

    public ProfileRequest() {
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

This approach is especially useful when:

- Multiple client versions are active in production.
- The system receives data from multiple sources with different naming conventions.
- You need to migrate gradually from snake_case to camelCase or vice versa.
- Historical data needs to be re-read after the Java model has been standardized.

Although many aliases can be declared, old names should not be kept indefinitely. Each alias is part of the input contract that the application must continue supporting and testing. Track which data sources still send old names, set a deprecation plan, and remove aliases once no clients or data require compatibility.

## 7. @JsonAlias does not replace other annotations

Several annotations have similar names or goals, yet solve different problems:

| Annotation | Purpose |
|---|---|
| `@JsonAlias` | Accepts additional property names during deserialization |
| `@JsonProperty` | Specifies the canonical JSON property name and related metadata |
| `@JsonNaming` | Applies a property naming strategy to a class |
| `@JsonIgnore` | Ignores a property according to annotation rules |
| `@JsonIgnoreProperties` | Ignores listed properties or unknown properties according to annotation configuration |
| `@JsonCreator` | Designates the constructor/factory used to instantiate an object during deserialization |

For example, `@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)` can change the naming rule from `displayName` to `display_name` across the entire class. If only one property needs to accept historical names, `@JsonAlias` usually expresses that specific intent better.

Do not use `@JsonIgnoreProperties(ignoreUnknown = true)` in place of an alias. Configuring unknown property ignoring makes Jackson ignore all unrecognized names within its scope; it does not map old names into the needed property. If a client sends `name` and the application only ignores unknown properties, that value might not be assigned to `displayName`.

## 8. Aliases are property names, not value aliases

`@JsonAlias` operates on **JSON object keys**, not on values.

For example, the following alias allows two key names:

```java
@JsonAlias({"state", "current_state"})
private String status;
```

It can read:

```json
{"state": "ACTIVE"}
```

or:

```json
{"current_state": "ACTIVE"}
```

However, if a legacy system sends the value `"enabled"` instead of `"ACTIVE"`, `@JsonAlias` does not automatically convert that value. That is a value-mapping problem, which can be handled via an enum, `@JsonCreator`, a custom deserializer, or a data transformation layer.

Example enum accepting historical values:

```java
import com.fasterxml.jackson.annotation.JsonCreator;

public enum AccountStatus {
    ACTIVE,
    DISABLED;

    @JsonCreator
    public static AccountStatus fromJson(String value) {
        return switch (value.toLowerCase()) {
            case "active", "enabled" -> ACTIVE;
            case "disabled", "inactive" -> DISABLED;
            default -> throw new IllegalArgumentException(
                "Unknown account status: " + value
            );
        };
    }
}
```

In this example, `@JsonCreator` handles variations of the value. It is independent of `@JsonAlias` handling property names.

## 9. Are aliases case-sensitive?

By default, JSON property names are matched using case-sensitive rules. For example, an alias `user_name` does not implicitly mean `USER_NAME` or `User_Name` is also accepted.

If a system genuinely needs case-insensitive matching, Jackson provides a configuration feature:

```java
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES)
    .build();
```

This feature affects property recognition in general, not just aliases. Therefore, enable it only when the input contract permits case differences; avoid enabling it globally just to fix a single legacy name.

## 10. Handling payloads containing both canonical name and alias

A payload should not send multiple keys representing the same property:

```json
{
  "display_name": "An",
  "name": "Bình"
}
```

Both `display_name` and `name` point to `displayName`. During binding, the assigned value can be overwritten depending on the order properties are processed and the object instantiation mechanism used. With creator properties or special configurations, the outcome also needs to be checked per specific case.

Do not rely on key order to determine business values. A safer approach is to require clients to send only one of the accepted names. If ambiguous payloads must be detected, validate the JSON before binding or use a custom deserializer to reject payloads when multiple names appear together.

Similarly, if a payload repeats an alias multiple times or duplicates JSON keys, do not treat default overwrite behavior as a business rule. Input data should have a single representation per logical value.

## 11. Testing @JsonAlias

Test both directions: all legacy names are read properly and the canonical name is emitted during serialization.

JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class UserRequestTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsLegacyPropertyNames() throws Exception {
        UserRequest fromOldName = mapper.readValue(
            """
            {"name": "An"}
            """,
            UserRequest.class
        );

        UserRequest fromNewName = mapper.readValue(
            """
            {"display_name": "An"}
            """,
            UserRequest.class
        );

        assertEquals("An", fromOldName.getDisplayName());
        assertEquals("An", fromNewName.getDisplayName());
    }

    @Test
    void serializesUsingCanonicalName() throws Exception {
        UserRequest request = new UserRequest();
        request.setDisplayName("An");

        String json = mapper.writeValueAsString(request);

        assertEquals(
            """
            {"display_name":"An"}
            """.trim(),
            json
        );
    }
}
```

Tests should be expanded to match the actual contract:

- One test for each supported alias.
- One test for the canonical name.
- One test verifying that output uses only the canonical name.
- One test for null values or missing fields if those two cases have different meanings.
- One test for payloads containing both an alias and the canonical name if the application needs to reject them or define a clear policy.
- One test for the actual DTO/record/creator version in use.

## 12. Limitations to keep in mind

`@JsonAlias` is a simple property-name compatibility tool, not a general-purpose schema migration mechanism.

- Aliases do not rename properties in Java.
- Aliases do not alter serialized output names.
- Aliases do not convert values, data types, or nested JSON structures.
- Aliases do not automatically accept similar names or different letter casing.
- Aliases do not replace payload validation or API versioning.
- Aliases do not resolve cases where two keys appear together with conflicting values.

If deeper structural changes are needed—for example, an old string field replaced by a nested object—use a separate compatibility DTO or custom deserializer to control the transformation. Do not try to force a list of aliases to handle a major schema change.

## 13. Process for retiring legacy names

A migration process can follow these steps:

1. Identify the new canonical name and historical names appearing in data.
2. Add `@JsonAlias` for the legacy names that still need support.
3. Keep the canonical name with `@JsonProperty` when the contract needs to state it explicitly.
4. Test reading data from each client generation and test the output JSON.
5. Monitor which sources or client versions still send old aliases using appropriate logs/metrics, avoiding logging sensitive data.
6. Announce the deprecation deadline for old names according to API policy.
7. Once legacy clients and data have migrated, remove unnecessary aliases and update tests.

An alias is a bridge during a transition period. It is most effective when there is a clear retirement plan, rather than accumulating legacy names in DTOs indefinitely.

## 14. Key takeaways

- `@JsonAlias` allows a property to accept multiple JSON names during deserialization.
- Combine `@JsonProperty("canonical_name")` with `@JsonAlias({"oldName", "older_name"})` to separate the canonical name from compatibility names.
- Serialization still uses the canonical name; aliases do not create multiple keys in output JSON.
- Aliases apply to keys/properties, not values; use an enum creator or custom deserializer if value mapping is needed.
- Avoid payloads containing multiple names for the same property simultaneously and test conflict policies.
- Keep alias lists concise, track legacy clients, and remove aliases once compatibility is no longer required.

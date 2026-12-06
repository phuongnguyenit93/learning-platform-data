# Renaming Fields with a Strategy for Accepting Legacy Names

When an API changes a JSON property name, producers and consumers are rarely upgraded at the same time. The server may want to adopt the new name as the canonical name while still reading payloads from older clients sending the previous name. Jackson supports this scenario by pairing a primary property name with alternative names.

The standard approach is to use **@JsonProperty** to define the canonical wire name and **@JsonAlias** to accept one or more legacy names during deserialization. When writing JSON, Jackson emits the primary name; when reading JSON, Jackson accepts both the primary name and declared aliases.

For example, an API transitions from displayName to display_name:

~~~java
public record CustomerRequest(
    @JsonProperty("display_name")
    @JsonAlias({"displayName", "name"})
    String displayName
) {}
~~~

New payload:

~~~json
{
  "display_name": "Linh"
}
~~~

Legacy payload is still accepted:

~~~json
{
  "displayName": "Linh"
}
~~~

Another integrated system using a shortened name can also send:

~~~json
{
  "name": "Linh"
}
~~~

When serializing CustomerRequest, Jackson emits the canonical name display_name. Aliases only broaden input reading; they do not cause output to emit multiple names simultaneously.

## 1. Why Do We Need to Accept Legacy Names?

Property renames commonly happen when:

- An API migrates from camelCase to snake_case.
- An old field name no longer reflects business terminology.
- An integrated system already published an old JSON name and cannot update immediately.
- DTOs are standardized after merging multiple data sources.
- A new API version needs to stay compatible with clients of the previous version.
- A field name is changed to avoid ambiguity or conflicts with reserved words in another system.

If you simply rename a Java property or JSON name without a compatibility policy, older clients may send fields the server no longer recognizes. Depending on configuration, those fields may be dropped or trigger UnrecognizedPropertyException.

Accepting aliases lets the server read both new and old names during the transition period. Meanwhile, the server emits only the new name, gradually guiding producers and consumers toward a unified convention.

## 2. Distinguishing Java Names, Canonical JSON Names, and Alias Names

A property can have three distinct groups of names:

| Role | Example | Purpose |
|---|---|---|
| Java name | displayName | Component/field/method name in code |
| Canonical JSON name | display_name | Name the server emits when serializing |
| Alias name | displayName, name | Names the server accepts when deserializing |

The Java name can stay stable in code even when wire names change. This is a major benefit: refactoring a JSON contract does not require renaming variables across the entire application.

Example:

~~~java
public record CustomerRequest(
    @JsonProperty("display_name")
    @JsonAlias({"displayName", "full_name", "name"})
    String displayName
) {}
~~~

In Java code, the accessor remains displayName(). When writing JSON, the canonical name is display_name. When reading, Jackson also accepts displayName, full_name, and name.

Do not confuse aliases with Java names. @JsonAlias declares alternative input names; it does not rename accessors, create extra Java properties, or emit multiple fields in output.

## 3. @JsonAlias Operates on Deserialization

@JsonAlias is designed to declare alternative names when reading JSON. It does not replace the primary property name in serialization.

Example:

~~~java
public class UserRequest {
    @JsonProperty("user_id")
    @JsonAlias({"userId", "id"})
    private Long userId;

    public UserRequest() {
    }

    public Long getUserId() {
        return userId;
    }

    public void setUserId(Long userId) {
        this.userId = userId;
    }
}
~~~

Reading legacy payloads:

~~~java
UserRequest first =
    mapper.readValue("{\"userId\": 10}", UserRequest.class);

UserRequest second =
    mapper.readValue("{\"id\": 10}", UserRequest.class);
~~~

Both cases assign the value to the same userId property.

When serializing:

~~~java
String json = mapper.writeValueAsString(first);
~~~

The emitted field name is user_id, per @JsonProperty. Jackson does not emit userId and id as extra fields.

This is the core principle: **one canonical name to write, multiple names allowed to read**.

## 4. Combining @JsonProperty and @JsonAlias

@JsonProperty sets the property name Jackson uses as primary. @JsonAlias adds alternative input names.

~~~java
public record OrderRequest(
    @JsonProperty("order_id")
    @JsonAlias({"orderId", "id"})
    String orderId,

    @JsonProperty("created_at")
    @JsonAlias({"createdAt", "creationDate"})
    Instant createdAt
) {}
~~~

New payload:

~~~json
{
  "order_id": "ORD-100",
  "created_at": "2026-11-12T10:30:00Z"
}
~~~

Old payload:

~~~json
{
  "orderId": "ORD-100",
  "createdAt": "2026-11-12T10:30:00Z"
}
~~~

Payload from another producer:

~~~json
{
  "id": "ORD-100",
  "creationDate": "2026-11-12T10:30:00Z"
}
~~~

All three map into the same record provided the corresponding value types and formats are valid.

@JsonProperty and @JsonAlias do not resolve every payload difference. If the old name had a different structure—for instance, old createdAt was a Unix timestamp while new created_at is an ISO-8601 string—you need formatting rules or a custom deserializer. Aliases only change field names, not data types or value semantics.

## 5. Using Aliases with Mutable Classes, Getters, and Setters

Aliases can be placed on any property Jackson recognizes via a field, setter, or creator parameter. For mutable classes, placing annotations on the field or setter according to your project's property strategy is clearest.

Example on a field:

~~~java
public class AccountRequest {
    @JsonProperty("account_number")
    @JsonAlias({"accountNumber", "acctNo"})
    private String accountNumber;

    public AccountRequest() {
    }

    public String getAccountNumber() {
        return accountNumber;
    }

    public void setAccountNumber(String accountNumber) {
        this.accountNumber = accountNumber;
    }
}
~~~

Example on a setter:

~~~java
public class AccountRequest {
    private String accountNumber;

    @JsonProperty("account_number")
    @JsonAlias({"accountNumber", "acctNo"})
    public void setAccountNumber(String accountNumber) {
        this.accountNumber = accountNumber;
    }

    public String getAccountNumber() {
        return accountNumber;
    }
}
~~~

Jackson merges metadata from fields, getters, setters, and creators into a logical property. If the same property carries annotations in multiple places, keep the configuration consistent to avoid confusion over the effective wire name.

Never declare the same alias on multiple distinct properties. An alias must map to a unique property within an object.

## 6. Using Aliases with Java Records and Constructor Creators

With Jackson versions supporting records (typically 2.12 and later), aliases can be declared on record components:

~~~java
public record ProfileRequest(
    @JsonProperty("display_name")
    @JsonAlias({"displayName", "name"})
    String displayName,

    @JsonProperty("birth_date")
    @JsonAlias({"birthDate", "dob"})
    LocalDate birthDate
) {}
~~~

Jackson uses component metadata to bind into the canonical constructor.

For immutable classes using @JsonCreator, wire names and aliases can be placed on creator parameters:

~~~java
public class ProductRequest {
    private final String productCode;

    @JsonCreator
    public ProductRequest(
        @JsonProperty("product_code")
        @JsonAlias({"productCode", "sku"})
        String productCode
    ) {
        this.productCode = productCode;
    }

    public String getProductCode() {
        return productCode;
    }
}
~~~

If constructor parameters are used without @JsonCreator or appropriate parameter-name metadata, Jackson may not know how to link inputs to parameters. Aliases do not replace the requirement for valid creator/property definitions.

Test both the canonical name and aliases on your actual runtime Jackson version, especially with records, multi-parameter constructors, and custom annotation introspectors.

## 7. Accepting Legacy Names While Keeping Strict Unknown-Property Policy

An application may want to reject any unrecognized field while still accepting specific published legacy names.

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

DTO:

~~~java
public record UserRequest(
    @JsonProperty("user_id")
    @JsonAlias({"userId", "id"})
    long userId
) {}
~~~

The following payloads resolve to the same property:

~~~json
{"user_id": 10}
~~~

~~~json
{"userId": 10}
~~~

~~~json
{"id": 10}
~~~

Yet an undeclared field is still rejected:

~~~json
{"user_id": 10, "nickname": "linh"}
~~~

An alias is a known name of the property, so it is not treated as an unknown property. Strict mode can remain active to catch typos or out-of-contract fields.

This is useful when an API needs controlled backward compatibility while maintaining a tight schema.

## 8. Combining Aliases with a Naming Strategy

An application may use a global naming strategy:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

Here, Java property displayName may be mapped to display_name by snake_case rules.

To explicitly declare the canonical name and legacy spellings, write:

~~~java
public record UserRequest(
    @JsonProperty("display_name")
    @JsonAlias({"displayName", "name"})
    String displayName
) {}
~~~

@JsonProperty prevents the canonical property name from depending on naming-strategy transformation of the Java name. Aliases should be listed using the exact spelling that older producers actually send. Do not assume aliases are automatically transformed like ordinary property names; test with the production ObjectMapper and active naming strategy.

Without @JsonProperty, the naming strategy can determine the canonical serialized name. When a contract requires fixed wire names, declaring them explicitly makes intent clearer.

Also note that @JsonNaming applies to a specific class, whereas an ObjectMapper naming strategy has broader scope. Inspect actual configurations and avoid class annotations conflicting with application-wide conventions.

## 9. Aliases Are Not Case-Insensitive Matching

@JsonAlias declares exact names. For instance:

~~~java
@JsonAlias({"userId", "user_id_old"})
~~~

does not mean spellings like USERID, UserID, or USER_ID are automatically accepted.

If you want case-insensitive property matching, Jackson provides MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES)
    .build();
~~~

This is a different policy from aliases:

| Mechanism | Scope |
|---|---|
| @JsonAlias | Explicitly listed alternative names |
| ACCEPT_CASE_INSENSITIVE_PROPERTIES | Case-insensitive property matching per configuration |
| @JsonProperty | Primary property name, especially critical for serialization |
| PropertyNamingStrategy | Convention-based property name translation |

Do not enable case-insensitivity merely to accept one specific legacy name. It can cause unintended variations to match and make the input contract broader than intended.

If the API only needs to accept displayName as an alias for display_name, declaring explicit aliases is usually safer and easier to document.

## 10. Handling Payloads That Send Both New and Old Names Simultaneously

A payload might accidentally contain both the canonical name and an alias:

~~~json
{
  "display_name": "Linh Nguyen",
  "displayName": "Linh"
}
~~~

Both names map to the same logical property. During standard binding, whichever field appears later in the JSON may overwrite the earlier value.

Do not rely on JSON field order to decide which value wins. Two differing values make the data ambiguous.

Possible approaches:

- Require producers to send only one of the accepted names.
- Reject the request if the payload includes multiple names mapping to the same property.
- If values are identical, optionally accept them under an explicit policy, while still checking for duplicates.
- Emit metrics on clients still sending legacy aliases to schedule removal.

@JsonAlias maps multiple names to one property; it does not validate that a payload uses only one of those names.

If you must reject payloads providing the same property under multiple spellings, use a custom deserializer or a pre-binding tree check. Default parser duplicate detection only catches identical literal JSON keys; it does not treat display_name and displayName as duplicates because they are distinct strings.

Example tree check:

~~~java
JsonNode root = mapper.readTree(json);

int occurrences = 0;
for (String name : List.of("display_name", "displayName", "name")) {
    if (root.has(name)) {
        occurrences++;
    }
}

if (occurrences > 1) {
    throw new IllegalArgumentException(
        "Provide only one spelling for display name"
    );
}

UserRequest request = mapper.treeToValue(root, UserRequest.class);
~~~

This example fits a simple root object. In production code, verify that root is an object before calling has(), and perform the same check for each nested object if aliases exist across multiple levels.

## 11. Distinguishing Duplicate Keys from Multiple Aliases of One Property

There are two distinct kinds of duplication:

**Literal duplicate key:**

~~~json
{
  "display_name": "Linh",
  "display_name": "Minh"
}
~~~

Here the exact same JSON key appears twice. You can enable strict duplicate detection on JsonFactory:

~~~java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

**Two different aliases pointing to the same property:**

~~~json
{
  "display_name": "Linh",
  "displayName": "Minh"
}
~~~

The JSON keys are not literally identical, so strict duplicate detection does not necessarily catch this. To reject this case, check keys belonging to the same alias group before binding or write a deserializer that enforces it.

These two mechanisms solve different problems. When an API requires high determinism, test both.

## 12. Aliases Change Property Names, Not Structure or Data Types

@JsonAlias only accepts multiple names for the same property. It does not automatically convert:

- A string into an object.
- A nested object into flat fields.
- A Unix timestamp into an ISO date.
- A locale-formatted string "1,25" into a decimal.
- Old enum values into new enum values.
- An array into a scalar.
- Dynamic map keys or field names by an arbitrary rule.

For example, these two payloads:

~~~json
{"createdAt": "2026-11-12T10:30:00Z"}
~~~

~~~json
{"created_at": 1794489000}
~~~

differ in both field name and value type/format. Aliases handle the name part, but cannot turn a Unix timestamp into an Instant.

If legacy data uses a different format, use a custom deserializer, JsonFormat if appropriate, or a dedicated normalization step. Never try to force aliases to bridge differences in data semantics.

Similarly, if the legacy name resides inside a different nested object, handle that structure using a dedicated DTO, tree transformation, or custom deserializer.

## 13. Aliases for Enum Values Are a Different Concern

@JsonAlias applies to property names, not enum string values.

Example:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

If an old producer sends "COMPLETE" while the new API uses PAID, placing @JsonAlias on the status property will not automatically turn the enum value "COMPLETE" into PAID.

You can handle this with @JsonCreator on the enum:

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED;

    @JsonCreator
    public static OrderStatus fromWire(String value) {
        return switch (value) {
            case "NEW" -> NEW;
            case "PAID", "COMPLETE" -> PAID;
            case "CANCELLED" -> CANCELLED;
            default -> throw new IllegalArgumentException(
                "Unsupported order status: " + value
            );
        };
    }

    @JsonValue
    public String toWire() {
        return name();
    }
}
~~~

In this example, "COMPLETE" is accepted on read while serialization always emits the canonical name "PAID". This follows the same read-many-legacy-values, write-one-canonical-value pattern, applied to enum values rather than property names.

For complex logic or multi-version rules, a custom JsonDeserializer for the enum can be clearer.

## 14. Using Mix-Ins When Source Classes Cannot Be Modified

If a DTO or class belongs to an external library, you cannot add @JsonProperty and @JsonAlias directly. Mix-ins let you attach annotations externally.

Library class:

~~~java
public class VendorUser {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

Mix-in:

~~~java
abstract class VendorUserMixIn {
    @JsonProperty("display_name")
    @JsonAlias({"displayName", "name"})
    abstract String getDisplayName();
}
~~~

Registration:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addMixIn(VendorUser.class, VendorUserMixIn.class)
    .build();
~~~

Mix-ins supply annotation metadata to Jackson without altering the original class. Verify that the annotation is placed on an accessor Jackson recognizes on the actual class. If the class uses special getters/setters or creators, declare the matching mix-in signature.

If value logic or structure must change, mix-in annotations may not be enough; consider a module with a custom deserializer instead.

## 15. Aliases in Nested Objects

An alias is declared on a property of its owning type. It does not automatically propagate to other objects that happen to share the same field name.

Example:

~~~java
public record AddressRequest(
    @JsonProperty("postal_code")
    @JsonAlias({"postalCode", "zip"})
    String postalCode
) {}

public record CustomerRequest(
    String name,
    AddressRequest address
) {}
~~~

Input:

~~~json
{
  "name": "Linh",
  "address": {
    "zip": "700000"
  }
}
~~~

The alias zip is recognized inside AddressRequest. If another object also has a postalCode property without declaring the alias, Jackson does not automatically apply AddressRequest's rules to that object.

This lets each DTO control its own contract. When dealing with multiple nested types, declare aliases on the exact properties needed and test actual nested payloads.

## 16. Aliases and @JsonAnySetter

@JsonAnySetter captures properties that do not map to known properties. If an old name is not declared via @JsonAlias, it can fall into the any-setter branch instead of binding to the canonical property.

Example:

~~~java
public class ExtensibleRequest {
    @JsonProperty("display_name")
    @JsonAlias("displayName")
    private String displayName;

    private final Map<String, JsonNode> extra = new LinkedHashMap<>();

    @JsonAnySetter
    public void addExtra(String name, JsonNode value) {
        extra.put(name, value);
    }
}
~~~

displayName is a known alias and binds to the displayName property. Other unrecognized names are routed into extra.

Without declaring the alias, displayName would be handled as a dynamic field. Then the DTO would end up with displayName null and extra holding key displayName, splitting data across two places.

On DTOs with @JsonAnySetter, declare all important legacy names explicitly before capturing dynamic fields. If policy requires rejecting unknown fields, do not use an any-setter to sweep up arbitrary names without validation.

## 17. Tracking and Removing Aliases Over the API Lifecycle

Aliases are typically a transitional compatibility tool. Keeping aliases forever causes contracts to accumulate stale names and become hard to manage.

A migration workflow can look like:

~~~text
Phase 1
  - Server reads both new and legacy names.
  - Server writes only the new name.
  - Track producers still sending legacy names.

Phase 2
  - Notify consumers to migrate to the new name.
  - Provide a deprecation deadline for aliases.
  - Record metrics/alerts by client or integration.

Phase 3
  - Confirm traffic no longer uses aliases.
  - Remove aliases in an appropriate API version.
  - Update contracts and test fixtures.
~~~

Do not log full payloads just to learn which alias was used. Record metrics by recognized property name, endpoint, and non-sensitive client ID.

With many producers, different API versions may require different support windows. Consider endpoint or schema versioning rather than accumulating dozens of aliases with no retirement plan.

Alias names are part of the compatibility contract. Removing an alias is a change that can break older clients; provide release notes or an appropriate version boundary.

## 18. Testing Canonical Names and Legacy Names

Tests should confirm three things:

1. The canonical name is read properly.
2. Legacy aliases read into the same property.
3. During serialization, only the canonical name is emitted.

Example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class PropertyAliasTest {

    record UserRequest(
        @JsonProperty("display_name")
        @JsonAlias({"displayName", "name"})
        String displayName
    ) {}

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsCanonicalName() throws Exception {
        UserRequest request = mapper.readValue(
            "{\"display_name\":\"Linh\"}",
            UserRequest.class
        );

        assertEquals("Linh", request.displayName());
    }

    @Test
    void readsLegacyAlias() throws Exception {
        UserRequest request = mapper.readValue(
            "{\"displayName\":\"Linh\"}",
            UserRequest.class
        );

        assertEquals("Linh", request.displayName());
    }

    @Test
    void writesOnlyCanonicalName() throws Exception {
        UserRequest request = new UserRequest("Linh");

        JsonNode output = mapper.readTree(
            mapper.writeValueAsString(request)
        );

        assertTrue(output.has("display_name"));
        assertFalse(output.has("displayName"));
        assertFalse(output.has("name"));
        assertEquals("Linh", output.path("display_name").asText());
    }
}
~~~

Also add a test with strict unknown-property mode:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
~~~

Verify that aliases are still accepted while a typo such as display_nam is rejected.

If a naming strategy or mix-in is used in production, build the test mapper from that exact configuration. Testing with a plain new ObjectMapper() can miss environment-specific differences.

## 19. Testing When Multiple Names Appear Simultaneously

If the contract requires only one spelling to be sent, test a payload containing both the canonical name and an alias:

~~~json
{
  "display_name": "Linh Nguyen",
  "displayName": "Linh"
}
~~~

With ordinary binding, the property may receive whichever field appeared last. This behavior should not be relied upon as a precedence rule.

You can add a pre-binding check:

~~~java
JsonNode root = mapper.readTree(json);

if (!root.isObject()) {
    throw new IllegalArgumentException("Expected an object");
}

List<String> acceptedNames =
    List.of("display_name", "displayName", "name");

List<String> presentNames = acceptedNames.stream()
    .filter(root::has)
    .toList();

if (presentNames.size() > 1) {
    throw new IllegalArgumentException(
        "Only one display-name property may be supplied"
    );
}

UserRequest request =
    mapper.treeToValue(root, UserRequest.class);
~~~

This illustrates a root-level property check. If aliases appear inside nested objects, inspect the corresponding subtrees. If many properties have aliases, encapsulate the rule in a helper or custom deserializer to avoid duplicating logic.

## 20. When Is a Custom Deserializer Needed Instead of @JsonAlias?

@JsonAlias works well when the only difference is property naming and all names share the same meaning and data type.

Consider a custom deserializer when:

- The old name and new name have different value types.
- A legacy name requires special conversion or normalization.
- Complex precedence rules exist among multiple spellings.
- Payloads containing both old and new names must be rejected.
- Aliases depend on schema version, tenant, or context.
- You need to record exactly which name was used for migration tracking.
- The old structure differs from the new structure rather than merely differing in name.

For example, an old payload sends:

~~~json
{
  "amount": "1,250.50"
}
~~~

while the new payload sends:

~~~json
{
  "total_amount": 1250.50
}
~~~

This is more than a rename: the old type is string and the new type is number. @JsonAlias can accept the name amount, but cannot parse locale-formatted strings. A custom deserializer or normalization step must handle that difference.

If the logic is simply old name -> same property, @JsonAlias is cleaner and easier to document than a custom deserializer.

## 21. Common Mistakes When Using Aliases

| Mistake | Cause | Fix |
|---|---|---|
| Serialization still emits old name | Only alias declared or primary name not explicitly defined | Use @JsonProperty for the canonical wire name |
| Alias is not recognized | Annotation placed on wrong logical property or mapper ignores that metadata | Check field/getter/setter/creator and actual mapper |
| Alias treated as unknown | Alias does not match input spelling or custom deserializer handles fields manually | Test the exact name sent by producers |
| Two properties declare the same alias | Ambiguous input name | Ensure an alias belongs to a single property |
| Both old and new names appear together | Both map to one logical property | Reject or define an explicit policy |
| Alias name changes unexpectedly under naming strategy | Assuming aliases transform automatically | Declare exact spellings and test the production mapper |
| Legacy enum value not recognized | Confusing property aliases with value aliases | Use @JsonCreator or custom enum deserializer |
| Old JSON structure differs from new structure | Aliases only rename fields | Use compatible DTOs, tree normalization, or custom deserializer |
| Old field captured by any-setter | Legacy name not declared as an alias | Declare aliases before capturing dynamic fields |

## 22. Backward-Compatible Rename Workflow

Before renaming a field, determine:

1. The current JSON name producers are sending.
2. The new canonical JSON name the server will emit.
3. Which legacy spellings must still be accepted.
4. Whether old and new values share the same type, format, and meaning.
5. Whether naming strategies or mix-ins affect property names.
6. Whether @JsonAnySetter or unknown-property policies are in effect.
7. Whether payloads could contain multiple aliases at once.
8. When alias usage will be measured and removed.
9. Which tests verify canonical names, legacy names, and canonical output.

A simple change can be implemented as:

~~~java
public record ProfileResponse(
    @JsonProperty("display_name")
    @JsonAlias({"displayName", "fullName"})
    String displayName
) {}
~~~

The server accepts all three names while emitting only display_name. Once all clients have migrated to the new name, the team can remove the aliases in an appropriate contract release.

## Conclusion

Renaming a JSON property while continuing to support older clients can be achieved by combining @JsonProperty and @JsonAlias. @JsonProperty defines the canonical name for writing; @JsonAlias lists alternative names accepted during reading. This keeps Java names stable, supports multiple producer versions, and still emits one uniform wire name.

Use aliases when the difference is purely spelling. When data types, formats, structures, or precedence rules also change, add normalization or a custom deserializer. Avoid duplicate aliases across properties, decide explicitly how to handle payloads sending both old and new names, test in strict mode, and track alias usage to plan their removal.

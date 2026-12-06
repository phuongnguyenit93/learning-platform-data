# Handling Different Property Names Between Java and JSON

Property names in a Java model and field names in JSON do not have to be identical. Java typically uses camelCase, whereas an API might use snake_case, kebab-case, abbreviations, or names left over from an older contract version. Jackson provides naming strategies and annotations to map these names without forcing you to rename fields or getters in Java code.

For example, a Java class has the property firstName, while the partner's JSON uses first_name:

~~~java
public class Customer {
    private String firstName;
}
~~~

~~~json
{
  "first_name": "Mai"
}
~~~

Jackson needs a rule indicating that first_name corresponds to the Java property firstName. That rule can be applied broadly across many properties, declared individually for one property, or accept multiple input names for backward compatibility.

## 1. Java names and JSON names are separate concepts

Jackson works with logical properties discovered from fields, getters, setters, constructors, or annotations. This logical property name is linked to the external name in JSON.

| Concept | Example | Role |
|---|---|---|
| Java property name | firstName | Name in the model and application code |
| JSON property name | first_name | Name appearing in JSON text |
| Alternative input name | given_name | Legacy or variant name accepted on input |
| Naming strategy | SNAKE_CASE | Rule converting Java property names to a JSON convention |

Renaming in JSON does not have to change Java names. The application can still call customer.getFirstName() while JSON uses first_name.

## 2. Renaming a single property with @JsonProperty

@JsonProperty declares the external property name Jackson uses during mapping. This is the direct choice when only one or a few properties have names differing from Java names.

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public class Customer {
    @JsonProperty("first_name")
    private String firstName;

    public String getFirstName() {
        return firstName;
    }

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }
}
~~~

When reading:

~~~java
String json = """
    {
      "first_name": "Mai"
    }
    """;

ObjectMapper mapper = new ObjectMapper();
Customer customer = mapper.readValue(json, Customer.class);

System.out.println(customer.getFirstName());
~~~

When writing:

~~~java
String output = mapper.writeValueAsString(customer);
~~~

The written property name is first_name. Therefore, @JsonProperty("first_name") typically applies to both directions: reading that JSON name into the Java property and using that name when writing the property to JSON.

The annotation can be placed on a field, getter, setter, or constructor parameter. Jackson combines metadata from these members into one logical property. Choose one clear location and avoid declaring conflicting names on the field, getter, and setter of the same property.

### Naming on a getter or setter

When you want to describe the write or read direction explicitly, you can use @JsonGetter and @JsonSetter:

~~~java
public class Customer {
    private String firstName;

    @JsonGetter("first_name")
    public String getFirstName() {
        return firstName;
    }

    @JsonSetter("first_name")
    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }
}
~~~

@JsonGetter marks a getter and the property name used during serialization; @JsonSetter marks a setter and the property name used during deserialization. For common cases needing the same name in both directions, @JsonProperty is usually shorter and easier to understand.

## 3. Bulk renaming with PropertyNamingStrategies

When many properties follow the same convention, you can configure a naming strategy at the ObjectMapper level. For example, PropertyNamingStrategies.SNAKE_CASE converts camelCase Java names to snake_case.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

With the class:

~~~java
public class UserProfile {
    private String firstName;
    private String lastName;
    private String phoneNumber;

    // Constructor, getters, and setters
}
~~~

The corresponding JSON can look like:

~~~json
{
  "first_name": "An",
  "last_name": "Nguyen",
  "phone_number": "0900000000"
}
~~~

The naming strategy is applied while Jackson discovers properties on classes processed by the mapper. Therefore, the rule can also affect properties in nested objects and collection elements, as long as they are bean properties mapped by Jackson.

Some common built-in naming strategies:

| Strategy | Java Name Example | Typical JSON Name |
|---|---|---|
| LOWER_CAMEL_CASE | firstName | firstName |
| SNAKE_CASE | firstName | first_name |
| KEBAB_CASE | firstName | first-name |
| LOWER_DOT_CASE | firstName | first.name |
| UPPER_CAMEL_CASE | firstName | FirstName |
| UPPER_SNAKE_CASE | firstName | FIRST_NAME |

Exact names and behavior of built-in strategies depend on the Jackson version. In a project, use the constants available in PropertyNamingStrategies for the Databind version in use.

### Configuring a naming strategy for a single class

Not every case has the whole mapper sharing one convention. If only one DTO needs snake_case names, you can use @JsonNaming:

~~~java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class PartnerRequest {
    private String requestId;
    private String customerCode;

    // Constructor, getters, and setters
}
~~~

When the mapper reads or writes PartnerRequest, Jackson applies the snake_case rule to the properties of this class. Other classes continue to follow the mapper's general naming strategy configuration.

@JsonNaming is useful when one integration has its own convention, without affecting the remaining DTOs.

## 4. Accepting multiple input names with @JsonAlias

In practice, an API might have previously used the name customerName and later changed it to customer_name. Some legacy data sources still send the old name. If you want to read both the new and old names without changing the canonical name when writing, you can use @JsonAlias.

~~~java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public class Customer {
    @JsonProperty("customer_name")
    @JsonAlias({"customerName", "full_name"})
    private String name;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

All of the following JSON payloads can be read into the same name property:

~~~json
{"customer_name": "Mai"}
~~~

~~~json
{"customerName": "Mai"}
~~~

~~~json
{"full_name": "Mai"}
~~~

When writing the Customer object, the canonical name is customer_name. Aliases are only used to recognize names during deserialization; they do not produce multiple fields in the output JSON.

This is an important distinction:

| Annotation | Reading JSON | Writing JSON |
|---|---|---|
| @JsonProperty("customer_name") | Accepts canonical name customer_name | Writes name customer_name |
| @JsonAlias("customerName") | Also accepts name customerName | Does not change canonical name when writing |

@JsonAlias was introduced in Jackson 2.9. If a project uses an older version, check support or handle legacy names using another compatibility mechanism.

### Aliases are not a bulk renaming rule

Aliases are suitable for accepting a few legacy or inconsistent names for a single property. If all properties share the same camelCase-to-snake_case convention, use a naming strategy. Listing aliases for dozens of properties makes the model hard to read and maintain.

Do not assign the same alias to multiple different properties. When one input name can match multiple properties, data becomes ambiguous and mapping outcomes become hard to predict.

## 5. Specifying read and write access for a property

There are cases where the JSON name is the same, yet the property should only travel in one direction. For example, an API accepts a password when creating an account but must not return the password in the response.

@JsonProperty supports access to restrict access direction:

~~~java
public class AccountRequest {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;

    // Constructor, getters, and setters
}
~~~

In Jackson's context:

- WRITE_ONLY: the property is accepted when reading JSON into Java, but is not written to JSON.
- READ_ONLY: the property is written to JSON, but is ignored when reading JSON into Java.
- READ_WRITE: allows both reading and writing; this is standard behavior.
- AUTO: lets Jackson determine based on property detection and default configuration.

For example, when reading:

~~~json
{
  "username": "mai",
  "password": "secret"
}
~~~

The password property can be assigned into the object. When writing that object to JSON, password does not appear because it is marked WRITE_ONLY.

Do not confuse WRITE_ONLY in JsonProperty.Access with the names of Java operations. WRITE_ONLY means JSON is allowed to write the value into the Java property, while the property is not emitted to JSON. Interpret access permissions from the perspective of the JSON flow.

## 6. Property names in nested objects

Naming strategies and annotations also apply to nested classes. For example:

~~~java
public class Address {
    private String postalCode;
    private String streetName;

    // Getters and setters
}

public class Customer {
    private String fullName;
    private Address shippingAddress;

    // Getters and setters
}
~~~

With a snake_case naming strategy on the mapper, the JSON can be:

~~~json
{
  "full_name": "Mai Nguyen",
  "shipping_address": {
    "postal_code": "700000",
    "street_name": "Nguyen Hue"
  }
}
~~~

The rule applies to fullName, shippingAddress, postalCode, and streetName per class. If only one nested property has a special name, you can place @JsonProperty directly on that property.

For a collection containing DTOs, field names of each element are also handled according to the DTO type's configuration:

~~~json
{
  "customers": [
    {
      "full_name": "Mai Nguyen"
    },
    {
      "full_name": "An Tran"
    }
  ]
}
~~~

Here customers is a property of the enclosing class; full_name is a property of each Customer. The two levels can share the same naming strategy or be customized separately per class.

## 7. Mapping names in constructors and records

For immutable classes without setters, Jackson can use a constructor annotated with @JsonCreator. Parameter names need to be linked to JSON names using @JsonProperty:

~~~java
public class Person {
    private final String firstName;

    @JsonCreator
    public Person(
            @JsonProperty("first_name") String firstName) {
        this.firstName = firstName;
    }

    public String getFirstName() {
        return firstName;
    }
}
~~~

JSON:

~~~json
{
  "first_name": "Mai"
}
~~~

Jackson uses the name in @JsonProperty to pass the value to the constructor parameter. When writing, the getFirstName() getter remains linked to the corresponding logical property and can use the declared external name.

Java records can also describe immutable data:

~~~java
public record Person(
    @JsonProperty("first_name") String firstName,
    @JsonProperty("last_name") String lastName
) {
}
~~~

Record components have their own Java names, while the annotation specifies the JSON names. Jackson supports records in modern versions of the 2.x line; for older projects, verify the Jackson version and creator configuration in use.

## 8. When you cannot modify the Java class: using Mix-ins

Some classes come from external libraries or auto-generated source code. If you cannot add annotations directly, Jackson allows declaring a Mix-in to supply metadata without modifying the original class.

Suppose there is a third-party class:

~~~java
public class ExternalUser {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

You can create a Mix-in:

~~~java
abstract class ExternalUserMixin {
    @JsonProperty("display_name")
    abstract String getDisplayName();

    @JsonProperty("display_name")
    abstract void setDisplayName(String displayName);
}
~~~

Register with the mapper:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalUser.class, ExternalUserMixin.class);
~~~

Jackson uses the annotations in the Mix-in when processing ExternalUser. This approach works well for customizing property names of classes not owned by the application. Mix-ins must be registered during mapper configuration, before the mapper is shared and used.

## 9. Property names, casing, and alternative names

JSON names are usually matched strictly according to mapping rules. For example, first_name, First_Name, and FIRST_NAME are distinct strings. If an API only differs in letter casing, you can consider MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES)
    .build();
~~~

This option allows case-insensitive property name matching when reading. It does not replace a naming strategy and does not declare arbitrary names like given_name or customer_title; for names that differ in wording, use @JsonAlias.

Distinguishing the needs:

| Need | Mechanism |
|---|---|
| firstName in Java corresponds to first_name in JSON | Naming strategy or @JsonProperty |
| Only one class uses snake_case | @JsonNaming |
| Accept both customer_name and customerName | @JsonAlias |
| Ignore case differences when reading | ACCEPT_CASE_INSENSITIVE_PROPERTIES |
| External library class needs custom JSON names | Mix-in |
| Only accept value when reading, do not emit when writing | JsonProperty.Access.WRITE_ONLY |

## 10. Naming strategies do not automatically rename all Map keys

Naming strategies primarily apply to bean properties that Jackson discovers. A Map<String, Object> with a dynamic key like customerName is not necessarily changed to customer_name just because the mapper uses SNAKE_CASE.

Example:

~~~java
Map<String, Object> data = new LinkedHashMap<>();
data.put("customerName", "Mai");

String json = mapper.writeValueAsString(data);
~~~

Map keys are processed by key serializers, not bean property naming strategies. If the contract requires renaming dynamic keys, actively normalize keys before writing or register an appropriate key serializer/deserializer. For keys that are a custom Java type, Jackson also provides separate key conversion mechanisms.

## 11. Avoiding property name conflicts

When multiple members describe one property, Jackson must merge metadata from the field, getter, setter, and creator. Several principles help avoid conflicts:

- Use the same JSON name for the field, getter, and setter if placing annotations in multiple locations.
- Do not map two different Java properties to the same JSON name without an explicit design.
- Do not use the same alias for multiple properties.
- Only use a global naming strategy when DTOs within the mapper's scope truly follow the same convention.
- If a DTO has a distinct naming contract, consider @JsonNaming or local @JsonProperty.
- When changing an API's canonical name, use aliases to read legacy data during the transition; write out a single consistent canonical name.

Example of a property read by an old name but always written with a new name:

~~~java
public class Customer {
    @JsonProperty("display_name")
    @JsonAlias("name")
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

Input can be {"name":"Mai"} or {"display_name":"Mai"}. Output uses the canonical name display_name. As a result, the application can accept the legacy contract while gradually migrating to the new contract.

## 12. Testing both read and write directions

When configuring property names, test both directions separately. A configuration might read the desired name while still writing a different name, especially when using aliases or one-way annotations.

Example testing canonical name and alias:

~~~java
ObjectMapper mapper = new ObjectMapper();

String oldJson = """
    {"name":"Mai"}
    """;

Customer customer = mapper.readValue(oldJson, Customer.class);

String newJson = mapper.writeValueAsString(customer);
System.out.println(newJson);
~~~

The write result uses the canonical name display_name, even though the input used the alias name.

With a naming strategy, you can test round-trip conversion:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();

UserProfile profile = new UserProfile();
profile.setFirstName("An");
profile.setLastName("Nguyen");

String json = mapper.writeValueAsString(profile);
UserProfile copy = mapper.readValue(json, UserProfile.class);
~~~

Round-trip testing helps verify that emitted property names can be read back into the right Java properties. However, if the application needs compatibility across multiple API versions, you still need to test each legacy input name and canonical output name against the contract.

## 13. Choosing the right mechanism

| Situation | Recommended Approach | Reason |
|---|---|---|
| All DTOs use camelCase in Java, snake_case in JSON | Configure SNAKE_CASE on ObjectMapper | One shared rule, fewer repetitive annotations |
| Only one DTO uses a separate naming convention | @JsonNaming | Scopes the rule to the class |
| One property has a fixed JSON name differing from Java | @JsonProperty | Explicit right on the property |
| Old and new APIs use multiple names for the same field | @JsonAlias combined with canonical name | Compatible reads, consistent writes |
| Read name and write name differ intentionally | @JsonSetter and @JsonGetter, or @JsonProperty access | Clearly describes each direction |
| Class belongs to an external library | Mix-in | No need to modify original source code |
| Dynamic keys in a Map need renaming | Key normalization or key serializer | Bean naming strategies do not process arbitrary Map keys |

When designing JSON contracts, keep Java names readable following language conventions and describe external names via Jackson configuration. This keeps the Java model from depending too tightly on the naming style of a specific API, while allowing legacy names to be accepted and canonical names emitted in a controlled manner.

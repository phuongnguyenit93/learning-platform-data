# Flattening Structures with JsonUnwrapped

A Java DTO often contains child objects to model data by logical groups. For example, `Customer` may contain `ContactName` and `Address`. Jackson's default serialization preserves the nested structure: each child object becomes a JSON object under its corresponding property.

In some API contracts, clients expect the properties of a child object directly at the parent level. Jackson provides the **`@JsonUnwrapped`** annotation to flatten a POJO-typed property during both serialization and deserialization. Instead of writing a wrapper object, Jackson writes the child object's properties into the same JSON object as the parent's properties.

`@JsonUnwrapped` can add a `prefix` or `suffix` to distinguish property names after flattening. This is a useful way to convert between a structured Java model and flat JSON without writing custom serializers/deserializers for standard POJO cases.

## 1. Default Nested Structure

Suppose an application has two classes:

```java
public class ContactName {
    private String firstName;
    private String lastName;

    public ContactName() {
    }

    public ContactName(String firstName, String lastName) {
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public String getFirstName() {
        return firstName;
    }

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public void setLastName(String lastName) {
        this.lastName = lastName;
    }
}

public class Customer {
    private long id;
    private ContactName name;

    public Customer() {
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public ContactName getName() {
        return name;
    }

    public void setName(ContactName name) {
        this.name = name;
    }
}
```

When serializing a regular `Customer`, Jackson creates a nested `name` object:

```json
{
  "id": 25,
  "name": {
    "firstName": "An",
    "lastName": "Nguyen"
  }
}
```

This is a natural structure if the API wants to clearly show the relationship between `Customer` and `ContactName`. However, if the contract requires `firstName` and `lastName` to sit alongside `id`, you can use `@JsonUnwrapped`.

## 2. Flattening a POJO with @JsonUnwrapped

Place the annotation on the property holding the child object:

```java
public class Customer {
    private long id;

    @JsonUnwrapped
    private ContactName name;

    public Customer() {
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public ContactName getName() {
        return name;
    }

    public void setName(ContactName name) {
        this.name = name;
    }
}
```

Jackson writes the properties of `ContactName` directly into the parent JSON object:

```json
{
  "id": 25,
  "firstName": "An",
  "lastName": "Nguyen"
}
```

The Java property name `name` no longer appears as a JSON wrapper. The properties inside `ContactName` are promoted to the same level as `id`.

### 2.1. Serialization Example

```java
ObjectMapper mapper = new ObjectMapper();

Customer customer = new Customer();
customer.setId(25L);
customer.setName(new ContactName("An", "Nguyen"));

String json = mapper.writeValueAsString(customer);
System.out.println(json);
```

The result has a flat structure:

```json
{
  "id": 25,
  "firstName": "An",
  "lastName": "Nguyen"
}
```

### 2.2. Deserialization Example

`@JsonUnwrapped` also allows Jackson to map flat properties back into the child object:

```java
String json = """
    {
      "id": 25,
      "firstName": "An",
      "lastName": "Nguyen"
    }
    """;

Customer customer = mapper.readValue(json, Customer.class);

System.out.println(customer.getId());
System.out.println(customer.getName().getFirstName());
```

Jackson reads the `firstName` and `lastName` fields on the parent object, then passes them into the corresponding properties of `ContactName`.

This keeps the Java model structured while satisfying a flat JSON contract. You do not need to write manual code to copy each field from the parent JSON into the child object for normally supported POJO cases.

## 3. Adding a Prefix to Distinguish Property Names

When a parent object has multiple child objects, property names inside them may collide. For example, both `BillingAddress` and `ShippingAddress` have `city`, `street`, and `postalCode`. If both are flattened without renaming, the JSON may end up with duplicate field names.

`@JsonUnwrapped` supports the `prefix` attribute:

```java
public class Customer {
    private long id;

    @JsonUnwrapped(prefix = "billing_")
    private Address billingAddress;

    @JsonUnwrapped(prefix = "shipping_")
    private Address shippingAddress;

    // Getters and setters
}
```

With `Address` having `street`, `city`, and `postalCode` properties, the JSON looks like:

```json
{
  "id": 25,
  "billing_street": "12 Nguyen Hue",
  "billing_city": "Ho Chi Minh City",
  "billing_postalCode": "700000",
  "shipping_street": "8 Le Loi",
  "shipping_city": "Da Nang",
  "shipping_postalCode": "550000"
}
```

The prefix is prepended to each child object property name in JSON. During deserialization, Jackson uses the same rule to recognize and strip the prefix before assigning values to the properties inside the child object.

### 3.1. Prefix Can Represent the Child Object's Namespace

A prefix is not only for avoiding name collisions. It also helps JSON readers identify the origin of each field:

```json
{
  "customer_id": 25,
  "contact_firstName": "An",
  "contact_lastName": "Nguyen"
}
```

A corresponding configuration:

```java
public class Customer {
    @JsonProperty("customer_id")
    private long id;

    @JsonUnwrapped(prefix = "contact_")
    private ContactName contact;
}
```

Parent JSON property names and child object prefixes should be designed consistently with the API contract. Do not choose prefixes solely from Java field names if the API already defines standard naming conventions.

## 4. Using a Suffix to Distinguish Property Names

In addition to prefix, the annotation supports `suffix` to append a string to the end of each child object property name:

```java
public class Measurement {
    private String sensorId;

    @JsonUnwrapped(suffix = "_value")
    private Reading reading;

    // Getters and setters
}
```

If `Reading` has `temperature` and `humidity` properties, the JSON will contain names such as:

```json
{
  "sensorId": "S-01",
  "temperature_value": 28.5,
  "humidity_value": 0.72
}
```

Suffixes are useful when field names must carry a common trailing marker required by a protocol convention or when prefixes are already used for another purpose.

### 4.1. Combining Prefix and Suffix

Both can be used together:

```java
public class Measurement {
    @JsonUnwrapped(prefix = "environment_", suffix = "_reading")
    private Reading reading;
}
```

Child properties get both the leading and trailing strings per configuration, such as `environment_temperature_reading`. This naming can be helpful for legacy schemas, though you should avoid making JSON names overly long or hard to read without a specific compatibility requirement.

## 5. Using @JsonUnwrapped on Fields or Accessors

The annotation can be placed on the field or the getter corresponding to the property to be flattened:

```java
public class Customer {
    private long id;
    private ContactName name;

    public long getId() {
        return id;
    }

    @JsonUnwrapped(prefix = "name_")
    public ContactName getName() {
        return name;
    }

    public void setName(ContactName name) {
        this.name = name;
    }
}
```

Jackson uses annotations during property introspection. If a field and a getter represent the same logical property, place annotations consistently and avoid conflicting declarations.

If the model uses Lombok, records, builders, or custom accessors, determine which accessor Jackson actually sees. Do not assume an annotation placed on a field always behaves as intended if visibility or property creation rules have been customized.

### 5.1. Disabling Unwrapping with enabled = false

`@JsonUnwrapped` has an `enabled` attribute. You can set it to `false` to disable unwrapping at that annotation site:

```java
@JsonUnwrapped(enabled = false)
private ContactName name;
```

In this case, the property is processed as a normal nested structure instead of being flattened. This attribute is useful when the annotation is supplied via configuration or meta-annotations, yet a specific property must keep its wrapper.

## 6. Handling Name Collisions After Flattening

Property names on the parent object and child object may match. For example:

```java
public class Customer {
    private String id;

    @JsonUnwrapped
    private ExternalReference reference;
}

public class ExternalReference {
    private String id;
}
```

Both `Customer.id` and `ExternalReference.id` can be serialized as the key `id`. The JSON may emit two keys with the same name or become ambiguous to clients. During deserialization, two distinct values cannot be unambiguously represented by a single key.

The solution is to use a prefix or suffix:

```java
public class Customer {
    private String id;

    @JsonUnwrapped(prefix = "external_")
    private ExternalReference reference;
}
```

Result:

```json
{
  "id": "C-25",
  "external_id": "CRM-900"
}
```

### 6.1. Checking Collisions Across the Entire Object

When designing flat JSON, check all resulting names after applying:

- Direct property names of the parent object.
- Property names of child objects after prefix/suffix.
- Names produced by `@JsonProperty` or naming strategies.
- Names from any other unwrapped objects.

Do not inspect only source field names. Two differently named Java fields can still produce the same JSON name after annotations or naming strategies are applied.

A JSON object with duplicate keys is not a safe contract: parsers and clients may handle duplicate keys differently, such as keeping the first or last value. Ensure that all names after flattening are unique.

## 7. What Data Types Does @JsonUnwrapped Work With?

`@JsonUnwrapped` is designed to flatten POJO-typed properties whose sub-properties Jackson can introspect and serialize/deserialize as an object.

Suitable example:

```java
public class Person {
    private String firstName;
    private String lastName;
}

public class Employee {
    @JsonUnwrapped
    private Person person;
}
```

Structural types like `Map`, `Collection`, or arrays cannot be unwrapped through this same property-based mechanism:

```java
public class Report {
    @JsonUnwrapped
    private Map<String, Object> attributes; // Not a supported JsonUnwrapped case
}
```

A map has dynamic keys, while a collection/array has indexed elements; they do not have a fixed set of bean properties for Jackson to promote onto the parent object. If you need to flatten a map, look at `@JsonAnyGetter` and `@JsonAnySetter` or write a custom serializer/deserializer.

### 7.1. Do Not Use JsonUnwrapped to Flatten Collections

If a child object contains `List<String> tags`, the `tags` property itself is still a property of the POJO and can be serialized normally inside the parent object:

```java
public class ProfileDetails {
    private String displayName;
    private List<String> tags;
}

public class Profile {
    @JsonUnwrapped
    private ProfileDetails details;
}
```

The JSON can take the form:

```json
{
  "displayName": "An",
  "tags": ["java", "jackson"]
}
```

This is different from placing `@JsonUnwrapped` directly on a `List` or `Map` property. The annotation flattens the bean properties of the POJO; collection values inside each property retain their normal JSON array shape.

## 8. Limitations with Polymorphic Type Information

`@JsonUnwrapped` is not suitable for polymorphic type handling that requires writing type ids such as `@JsonTypeInfo`. When the child object is flattened, there is no longer a separate wrapper object in which to place type metadata in the standard structure. Consequently, combining unwrapping with polymorphic type information may not be supported or may fail to produce the desired JSON contract.

For example, if `PaymentDetails` has multiple subtypes and uses `@JsonTypeInfo` to distinguish `CardPayment` from `BankTransfer`, do not assume that property can be unwrapped while preserving the default type id mechanism.

Design alternatives:

- Keep the child object nested so type metadata has a clear location.
- Promote the discriminator to an explicit property on the parent object and map subtypes manually according to the API contract.
- Use a custom serializer/deserializer if the flat format is a mandatory requirement.

Test both serialization and deserialization. Being able to write output in a custom shape does not mean Jackson will automatically infer the corresponding subtype when reading it back.

## 9. Creators, Immutable Objects, and Special Models

`@JsonUnwrapped` is simplest when the child object is a bean that can be instantiated and populated in the standard way. For immutable objects with parameterized constructors only, factory methods, records, or creator-based deserialization, distributing flat fields into creator parameters is more complex.

Do not assume that adding `@JsonUnwrapped` to a constructor parameter is sufficient across all Jackson versions and all creator styles. Verify support in the version you are using and write round-trip tests with the actual production mapper.

If an immutable model is incompatible with the unwrapping approach in use, practical alternatives include:

- Using an intermediate DTO with setters/default constructor to receive the flat JSON, then converting to the immutable domain object.
- Writing a custom deserializer to read the flat fields and call the constructor/factory method.
- Keeping nested JSON if flattening is not strictly required.

For a custom serializer on a child object, Jackson needs a serializer that supports unwrapping. A custom serializer that simply writes a regular object may not be automatically convertible into flat fields. When writing your own serializer, implement/support the corresponding unwrapping behavior or control the structure in the parent object's serializer.

## 10. Using @JsonAnyGetter When You Need to Flatten a Map

If the goal is to promote entries of a `Map<String, Object>` onto the parent object, `@JsonAnyGetter` is more appropriate than `@JsonUnwrapped`:

```java
public class Event {
    private String type;
    private Map<String, Object> attributes = new LinkedHashMap<>();

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    @JsonAnyGetter
    public Map<String, Object> getAttributes() {
        return attributes;
    }
}
```

With data:

```java
event.setType("user-created");
event.getAttributes().put("userId", 25);
event.getAttributes().put("source", "web");
```

The output has the form:

```json
{
  "type": "user-created",
  "userId": 25,
  "source": "web"
}
```

`@JsonAnyGetter` takes the map entries and writes them as additional properties in the object. This is the right mechanism for dynamic field names.

To accept undeclared fields back into the map instead of regular properties, you can use `@JsonAnySetter`:

```java
public class Event {
    private String type;
    private Map<String, Object> attributes = new LinkedHashMap<>();

    @JsonAnySetter
    public void addAttribute(String name, Object value) {
        attributes.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, Object> getAttributes() {
        return attributes;
    }
}
```

`@JsonAnyGetter`/`@JsonAnySetter` address dynamic properties; `@JsonUnwrapped` addresses fixed bean properties of a child POJO. The two mechanisms serve different purposes.

## 11. Combining JsonUnwrapped with Naming Strategies and JsonProperty

Jackson can apply naming strategies to properties of the child object. If the mapper uses snake case:

```java
ObjectMapper mapper = new ObjectMapper()
    .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
```

Java properties `firstName` and `lastName` are typically emitted as `first_name` and `last_name`. If the child object has a prefix, the final name is affected by both the property naming rule and the unwrapping configuration. Verify the actual JSON using the active mapper, especially when the prefix/suffix also contains underscores or when properties have `@JsonProperty`.

Example using explicit JSON names:

```java
public class ContactName {
    @JsonProperty("given_name")
    private String firstName;

    @JsonProperty("family_name")
    private String lastName;
}

public class Customer {
    @JsonUnwrapped(prefix = "contact_")
    private ContactName name;
}
```

The intended contract has flat fields prefixed with `contact_` combined with the JSON names specified on the child properties. With complex naming strategies or mix-ins, testing serialization and deserialization is the most reliable way to confirm behavior.

## 12. JsonUnwrapped and JsonInclude

`@JsonInclude` can be used on properties inside an unwrapped child object. For example:

```java
public class ContactName {
    private String firstName;

    @JsonInclude(JsonInclude.Include.NON_NULL)
    private String middleName;

    private String lastName;
}

public class Customer {
    @JsonUnwrapped(prefix = "name_")
    private ContactName name;
}
```

If `middleName` is null, the `name_middleName` field is omitted per that property's inclusion policy. The remaining properties are promoted onto the parent object.

Distinguish the two decisions:

- `@JsonUnwrapped` decides at which JSON level child properties are placed and how their names are transformed.
- `@JsonInclude` decides which properties/values are omitted based on inclusion conditions.

If the child object is null, there are no child bean properties to flatten. If the contract needs to explicitly represent the state "child object is absent", design a dedicated status field or use a nested structure instead of relying on an omitted wrapper.

## 13. Testing Serialization and Deserialization

Because `@JsonUnwrapped` changes the names and nesting level of multiple properties, test both directions. JUnit example:

```java
class CustomerUnwrappedTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void serializesNamePropertiesAtCustomerLevel() throws Exception {
        Customer customer = new Customer();
        customer.setId(25L);
        customer.setName(new ContactName("An", "Nguyen"));

        JsonNode json = mapper.readTree(mapper.writeValueAsString(customer));

        assertEquals(25, json.get("id").asLong());
        assertEquals("An", json.get("firstName").asText());
        assertEquals("Nguyen", json.get("lastName").asText());
        assertFalse(json.has("name"));
    }

    @Test
    void deserializesFlatPropertiesIntoNestedObject() throws Exception {
        String json = """
            {
              "id": 25,
              "firstName": "An",
              "lastName": "Nguyen"
            }
            """;

        Customer customer = mapper.readValue(json, Customer.class);

        assertEquals(25L, customer.getId());
        assertNotNull(customer.getName());
        assertEquals("An", customer.getName().getFirstName());
        assertEquals("Nguyen", customer.getName().getLastName());
    }
}
```

The tests confirm the JSON has no `name` wrapper, yet the deserialized Java object still has `ContactName` instantiated and populated with the corresponding values.

### 13.1. Testing Prefixes and Suffixes

When using a prefix/suffix, tests should verify the exact JSON names and ensure the unprefixed names are gone:

```java
JsonNode json = mapper.readTree(mapper.writeValueAsString(customer));

assertTrue(json.has("contact_firstName"));
assertTrue(json.has("contact_lastName"));
assertFalse(json.has("firstName"));
assertFalse(json.has("name"));
```

Then deserialize JSON containing the prefixed keys to verify Jackson strips the prefix when mapping back to the child object.

### 13.2. Checking for Duplicate Names

If parent and child objects could produce the same name, add tests for the prefix/suffix configuration and verify all keys are unique. Do not check output solely by re-reading into `JsonNode`, because a tree parser may retain only one of the values when the input JSON has duplicate keys. Check the naming policy by design and test text/stream output when you need to detect duplicate keys.

## 14. Choosing Between JsonUnwrapped and Other Flattening Approaches

| Mechanism | When to Use | Characteristics |
|---|---|---|
| `@JsonUnwrapped` | A POJO property with a fixed set of bean properties needs to be promoted to the parent object | Supports prefix/suffix and bidirectional mapping in supported cases |
| `@JsonAnyGetter` | Need to write Map entries as dynamic properties | Suited for keys not known in advance |
| `@JsonAnySetter` | Need to accept undeclared JSON properties into a Map or handler | Often combined with any-getter to round-trip open data |
| Custom serializer/deserializer | Flat structure has special rules, polymorphism, or non-standard conversions | Full control, but requires maintaining bidirectional logic manually |
| Separate flat DTO | API contract must be stable and differs from the domain model | Explicit mapping, easier validation and versioning |

Do not use `@JsonUnwrapped` merely to save one object level if a nested structure makes the contract clearer. Flattening turns the child object's property names directly into part of the parent schema, so renaming a child field can become an external API change.

## 15. Common Mistakes

**Placing `@JsonUnwrapped` on a Map, List, or array.** The annotation is designed for POJOs with bean properties, not map/collection structures. Use `@JsonAnyGetter`/`@JsonAnySetter` for dynamic maps or a custom serializer.

**Two child objects producing the same property name.** Use a prefix/suffix to create distinct namespaces and verify names after applying any naming strategy.

**Child object with polymorphic type metadata.** Unwrapping is incompatible with standard `@JsonTypeInfo` type id writing. Keep the wrapper or design a dedicated discriminator/custom mapping.

**Testing only serialization without testing deserialization.** Flat JSON might be written out yet fail to read back into the intended model. Always test both directions if the API requires round-tripping.

**Using immutable constructors/records without verifying support.** Creator-based deserialization has specific limitations when distributing flat fields. Use an intermediate DTO or custom deserializer if needed.

**Custom serializer without unwrapping support.** Hand-written serializers must support the unwrapping mechanism; otherwise, let the parent serializer drive tokens or use dedicated mapping.

**Expecting prefix/suffix to rename Java properties.** They transform names in JSON only, without changing fields/getters in Java objects.

**Using JsonInclude to resolve name collisions.** Inclusion only drops properties based on values; it does not ensure two remaining properties have different names. Resolve collisions via prefix/suffix or schema design.

**Assuming private fields are automatically serialized because of JsonUnwrapped.** The annotation does not replace Jackson's visibility and introspection rules. Both child and parent properties must still be recognized under standard configuration.

## 16. JsonUnwrapped Implementation Workflow

1. Identify which Java property is the child POJO to be flattened.
2. Confirm the JSON contract requires child fields to sit alongside parent fields.
3. Place `@JsonUnwrapped` on the corresponding property.
4. Check whether child property names collide with parent or other child object names.
5. If collision risk exists, pick a stable `prefix` or `suffix` per the API contract.
6. Verify the child type is a Jackson-supported POJO; do not apply directly to Map, Collection, or array.
7. Check limitations with polymorphic types, creator-based immutable models, and custom serializers.
8. Serialize a representative object and verify no unintended JSON wrapper remains.
9. Deserialize flat JSON and verify the child object is restored properly.
10. Add tests for nulls, missing properties, prefix/suffix, duplicate names, and naming strategies if applicable.

## Conclusion

`@JsonUnwrapped` flattens a child POJO's bean properties by placing them in the same JSON object as the parent's properties. `prefix` and `suffix` help produce unique names, preventing collisions when multiple child objects share similar fields. The annotation supports both serialization and deserialization for regular POJO cases, but it is not a flattening mechanism for Map, Collection, or array types and requires weighing limitations around polymorphic type handling, creator-based models, and custom serializers. Design JSON names as part of your API contract, test both directions, and use `@JsonAnyGetter` or custom mapping when data has dynamic keys or special structures.

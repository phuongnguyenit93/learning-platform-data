# Designing Prefixes and Suffixes for Embedded Structures

A DTO often contains child objects to model data in logical groups. For example, Invoice has BillingAddress and ShippingAddress; Customer has ContactInfo; a response may contain creator and updater details. This Java structure is easy to organize, yet sometimes the JSON contract requires child object fields to appear directly at the parent level.

Jackson supports flattening child objects with the **@JsonUnwrapped** annotation. When using this annotation, Jackson does not write the enclosing property name; instead, it brings the child object's properties up to the same level as the parent object's properties.

Flattening can create name collisions. If both child objects have a city field, the JSON could contain two city keys. The prefix and suffix attributes of @JsonUnwrapped let you prepend and append strings to embedded property names, creating a clear namespace for each data group.

For example, instead of nested JSON:

~~~json
{
  "invoiceId": "INV-100",
  "billingAddress": {
    "city": "Hanoi",
    "postalCode": "100000"
  },
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

you can design flat JSON:

~~~json
{
  "invoiceId": "INV-100",
  "billing_city": "Hanoi",
  "billing_postalCode": "100000",
  "shipping_city": "Da Nang",
  "shipping_postalCode": "550000"
}
~~~

The fields remain organized as separate objects in Java; prefixes give them unique names in JSON.

## 1. Embedded Structures and the Duplicate Name Problem

Suppose a Java model:

~~~java
public class Address {
    private String city;
    private String postalCode;

    // Constructors, getters and setters
}

public class Invoice {
    private String invoiceId;
    private Address billingAddress;
    private Address shippingAddress;

    // Constructors, getters and setters
}
~~~

With default serialization, Jackson preserves the nested object structure:

~~~json
{
  "invoiceId": "INV-100",
  "billingAddress": {
    "city": "Hanoi",
    "postalCode": "100000"
  },
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

This structure is clear and is usually a good choice for APIs. However, some contracts require fields at the same level, such as for compatibility with legacy systems, flat form formats, or message broker schemas.

If you flatten two child objects without renaming properties, the result may contain duplicate keys:

~~~json
{
  "invoiceId": "INV-100",
  "city": "Hanoi",
  "postalCode": "100000",
  "city": "Da Nang",
  "postalCode": "550000"
}
~~~

A JSON object should not contain duplicate keys. Some parsers keep the later value, while some tools handle them differently; consumers may lose data or produce inconsistent results.

Prefixes and suffixes solve the problem by turning property names into namespaced names:

~~~text
billingAddress.city       -> billing_city
billingAddress.postalCode -> billing_postalCode

shippingAddress.city       -> shipping_city
shippingAddress.postalCode -> shipping_postalCode
~~~

## 2. What Is @JsonUnwrapped?

@JsonUnwrapped is a Jackson Databind annotation in the com.fasterxml.jackson.annotation package. This annotation instructs Jackson to promote properties of a nested POJO onto the enclosing JSON object.

Example:

~~~java
public class UserResponse {

    private String username;

    @JsonUnwrapped
    private ContactInfo contactInfo;
}
~~~

If ContactInfo has email and phone, the JSON will look like:

~~~json
{
  "username": "an",
  "email": "an@example.com",
  "phone": "0900000000"
}
~~~

The contactInfo property does not appear as a nested object. Its fields are written directly at the UserResponse level.

@JsonUnwrapped can be placed on the field or getter used by Jackson. If the model uses custom visibility or annotations, ensure the annotation sits on the member Jackson recognizes for the property.

### 2.1. Comparing with Nested Serialization

| Representation | JSON |
|---|---|
| Default | {"contactInfo":{"email":"an@example.com"}} |
| @JsonUnwrapped | {"email":"an@example.com"} |
| @JsonUnwrapped(prefix = "contact_") | {"contact_email":"an@example.com"} |

@JsonUnwrapped changes the JSON shape of the property. It does not alter the Java structure or require moving ContactInfo's fields directly into UserResponse.

### 2.2. The Annotation Works for Both Reading and Writing

@JsonUnwrapped is supported for both serialization and deserialization in compatible POJO cases. When writing, Jackson flattens child properties. When reading, Jackson reads flat fields and maps them back into the child object.

Example:

~~~java
UserResponse user = mapper.readValue(json, UserResponse.class);
~~~

If JSON has email and phone at the root level, Jackson can bind them into ContactInfo.

Test both directions. A structure that serializes cleanly is not guaranteed to deserialize properly if there are conflicting field names, incompatible constructors, or differing visibility configurations.

## 3. Using Prefix to Create a Namespace

A prefix is a string prepended to the name of each property in the embedded object.

~~~java
public class Invoice {

    private String invoiceId;

    @JsonUnwrapped(prefix = "billing_")
    private Address billingAddress;

    @JsonUnwrapped(prefix = "shipping_")
    private Address shippingAddress;
}
~~~

With Address having city and postalCode, the JSON:

~~~json
{
  "invoiceId": "INV-100",
  "billing_city": "Hanoi",
  "billing_postalCode": "100000",
  "shipping_city": "Da Nang",
  "shipping_postalCode": "550000"
}
~~~

The prefix expresses the origin of the field. Payload readers can tell that billing_city belongs to the billing address and shipping_city belongs to the shipping address.

### 3.1. Choosing Meaningful Prefixes

A prefix should reflect the role of the embedded object, not merely the Java class name.

Example:

| Java Property | Appropriate Prefix | JSON Field |
|---|---|---|
| billingAddress | billing_ | billing_city |
| shippingAddress | shipping_ | shipping_city |
| contactInfo | contact_ | contact_email |
| auditInfo | audit_ | audit_createdAt |
| sender | sender_ | sender_name |
| receiver | receiver_ | receiver_name |

Names like billing_ and shipping_ convey business semantics. Names like address1_ or object2_ are harder to understand and prone to breaking when DTOs are refactored.

Do not use prefixes tied to class names when class names are merely implementation details. JSON contracts should remain stable when classes are renamed.

### 3.2. Prefixes Are Case-Sensitive

Whether the system uses snake_case, camelCase, or kebab-case, follow a consistent convention:

- billing_city
- billingCity
- billing-city

Do not mix multiple styles inside the same object unless there is a compatibility reason. The prefix must match the exact naming convention of the serialized properties.

### 3.3. Empty Prefix

If no prefix is declared, Jackson uses an empty string. That means child object property names are preserved as-is.

~~~java
@JsonUnwrapped
private Address address;
~~~

This works when there is only one child object and no name collisions. If multiple child objects have overlapping properties, add prefixes or choose a nested JSON structure.

## 4. Using Suffix to Mark Field Groups

A suffix is a string appended to the end of each property name in the embedded object.

~~~java
public class Invoice {

    @JsonUnwrapped(suffix = "_billing")
    private Address billingAddress;

    @JsonUnwrapped(suffix = "_shipping")
    private Address shippingAddress;
}
~~~

JSON:

~~~json
{
  "city_billing": "Hanoi",
  "postalCode_billing": "100000",
  "city_shipping": "Da Nang",
  "postalCode_shipping": "550000"
}
~~~

Suffixes are useful when the contract mandates group-based trailing markers, or when field names need to keep their base name at the front for searching and sorting.

Example:

| Child Property | Suffix | JSON Name |
|---|---|---|
| city | _billing | city_billing |
| postalCode | _billing | postalCode_billing |
| city | _shipping | city_shipping |
| postalCode | _shipping | postalCode_shipping |

A suffix has no special data-type meaning. It is simply a string segment appended to the property name.

### 4.1. When Is a Prefix More Readable Than a Suffix?

Prefixes generally group fields by role when reading a payload:

~~~text
billing_city
billing_postalCode
shipping_city
shipping_postalCode
~~~

Suffixes keep the base field name first:

~~~text
city_billing
postalCode_billing
city_shipping
postalCode_shipping
~~~

Both are valid. Choose based on the integration system's conventions and consumer readability. There is no need to use both prefix and suffix if one of them suffices to prevent collisions.

## 5. Combining Prefix and Suffix

@JsonUnwrapped allows declaring both prefix and suffix simultaneously:

~~~java
public class Invoice {

    @JsonUnwrapped(
        prefix = "billing_",
        suffix = "_address"
    )
    private Address billingAddress;
}
~~~

Property names are transformed according to the pattern:

~~~text
prefix + property name + suffix
~~~

Example:

| Property Name in Address | Prefix | Suffix | JSON Name |
|---|---|---|---|
| city | billing_ | _address | billing_city_address |
| postalCode | billing_ | _address | billing_postalCode_address |

JSON:

~~~json
{
  "billing_city_address": "Hanoi",
  "billing_postalCode_address": "100000"
}
~~~

Combining both parts is useful when a prefix or suffix alone still risks colliding with other properties. However, overly long names make payloads harder to read and work with. Combine them only when the contract has a specific need.

## 6. Complete Example with Two Addresses

Model:

~~~java
public class Address {

    private String street;
    private String city;
    private String postalCode;

    public Address() {
    }

    public Address(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() {
        return street;
    }

    public void setStreet(String street) {
        this.street = street;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
~~~

Parent DTO:

~~~java
public class InvoiceResponse {

    private String invoiceId;

    @JsonUnwrapped(prefix = "billing_")
    private Address billingAddress;

    @JsonUnwrapped(prefix = "shipping_")
    private Address shippingAddress;

    public InvoiceResponse() {
    }

    // Getters and setters
}
~~~

Creating data:

~~~java
InvoiceResponse response = new InvoiceResponse();
response.setInvoiceId("INV-100");
response.setBillingAddress(
    new Address("1 Main Street", "Hanoi", "100000")
);
response.setShippingAddress(
    new Address("9 River Road", "Da Nang", "550000")
);
~~~

Serialize:

~~~java
String json = mapper.writeValueAsString(response);
~~~

JSON:

~~~json
{
  "invoiceId": "INV-100",
  "billing_street": "1 Main Street",
  "billing_city": "Hanoi",
  "billing_postalCode": "100000",
  "shipping_street": "9 River Road",
  "shipping_city": "Da Nang",
  "shipping_postalCode": "550000"
}
~~~

Deserialize:

~~~java
InvoiceResponse restored =
    mapper.readValue(json, InvoiceResponse.class);

assertEquals(
    "Hanoi",
    restored.getBillingAddress().getCity()
);

assertEquals(
    "Da Nang",
    restored.getShippingAddress().getCity()
);
~~~

Jackson strips the prefix when looking up child object properties. billing_city maps to city inside billingAddress; shipping_city maps to city inside shippingAddress.

## 7. Property Names After Applying a Naming Strategy

An application may configure PropertyNamingStrategy or PropertyNamingStrategies to rename Java properties during serialization.

For example, the Java field postalCode may be written as postal_code under snake_case. When combined with @JsonUnwrapped, verify the final name emitted by Jackson and the name expected by the deserializer.

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

With prefix:

~~~java
@JsonUnwrapped(prefix = "billing_")
private Address billingAddress;
~~~

The final JSON name depends on how property names are normalized and how name transformers are applied in your Jackson version and configuration. Do not guess by manually concatenating strings in business code.

Write literal output tests to verify:

- Whether the prefix preserves the intended casing and delimiter.
- Whether child property names are converted to snake_case.
- Whether deserialization recognizes those exact names.
- Whether @JsonProperty on a child property affects the final name as expected.

If the contract requires fixed names regardless of global naming strategies, declare explicit property names with @JsonProperty on child members and test the combined result.

## 8. Combining with @JsonProperty

@JsonProperty sets the JSON name for an individual property. @JsonUnwrapped prefix/suffix transforms the names of an embedded object's properties.

Example:

~~~java
public class Address {

    @JsonProperty("postal_code")
    private String postalCode;

    private String city;
}
~~~

~~~java
public class Invoice {

    @JsonUnwrapped(prefix = "billing_")
    private Address billingAddress;
}
~~~

The intended contract may contain:

~~~json
{
  "billing_postal_code": "100000",
  "billing_city": "Hanoi"
}
~~~

Test the actual result because the final name is formed from the property name Jackson sees and the unwrapped property's name transformer. Do not write service-layer logic to assemble field names manually; let Jackson perform the transformation and lock down the behavior with tests.

@JsonProperty remains useful for giving a child property a stable name when its Java field is renamed. Prefix/suffix only adds a namespace based on the embedding location.

## 9. Embedding Multiple Child Objects in One DTO

A DTO can hold multiple information groups:

~~~java
public class CustomerExport {

    private String customerId;

    @JsonUnwrapped(prefix = "profile_")
    private Profile profile;

    @JsonUnwrapped(prefix = "contact_")
    private ContactInfo contactInfo;

    @JsonUnwrapped(prefix = "audit_")
    private AuditInfo auditInfo;
}
~~~

The JSON may look like:

~~~json
{
  "customerId": "C-100",
  "profile_displayName": "An Nguyen",
  "profile_birthDate": "1995-01-10",
  "contact_email": "an@example.com",
  "contact_phone": "0900000000",
  "audit_createdBy": "system",
  "audit_createdAt": "2026-11-12T08:00:00Z"
}
~~~

Each group has its own prefix so fields do not collide. The Java structure still represents separate domain groups.

However, the more groups are flattened, the harder the JSON becomes to read and the longer field names grow. If a payload has many complex structures, nested objects are usually easier to maintain.

## 10. Multi-Level Embedding

A child object can in turn contain another object. If both levels use @JsonUnwrapped, property names may undergo multiple transformations.

Example:

~~~java
public class ContactInfo {

    private String email;

    @JsonUnwrapped(prefix = "emergency_")
    private EmergencyContact emergencyContact;
}
~~~

~~~java
public class CustomerExport {

    @JsonUnwrapped(prefix = "contact_")
    private ContactInfo contactInfo;
}
~~~

Conceptually, deeply embedded property names can combine namespaces from each level, such as:

~~~text
contact_email
contact_emergency_name
contact_emergency_phone
~~~

Multi-level embedding makes contracts harder to follow and may hit limitations depending on serializer/deserializer types or how Jackson handles nested unwrapping. Do not assume every combination behaves identically across versions.

If nested unwrapping is required, write tests for your exact DTOs, annotations, naming strategies, and Jackson version. For deep structures, consider keeping one level of nested objects to keep the schema easier to understand.

## 11. Avoiding Collisions with Parent Object Properties

Prefixes/suffixes must be designed not only to avoid collisions between child objects, but also with parent object properties.

Example:

~~~java
public class Invoice {

    private String billing_city;

    @JsonUnwrapped(prefix = "billing_")
    private Address billingAddress;
}
~~~

If Address also has a city property, both could produce the key billing_city.

A well-designed schema must ensure transformed names are unique across the entire JSON object:

~~~text
parent property names
        +
first unwrapped property's transformed names
        +
second unwrapped property's transformed names
        +
other unwrapped properties
        =
unique JSON property names
~~~

List out the final JSON names when designing DTOs. If a collision occurs, change the prefix/suffix or keep one group as a nested object.

Do not rely on serialization order to resolve duplicate keys. JSON consumers should never have to guess which value wins.

## 12. Null and Empty Embedded Objects

When a property is unwrapped, the wrapper property no longer has its own name in JSON. This affects how null and empty objects are represented.

Example:

~~~java
public class UserResponse {

    @JsonUnwrapped(prefix = "contact_")
    private ContactInfo contactInfo;
}
~~~

If contactInfo is null, there are no contact_email or contact_phone fields to write. The payload can look identical to when contactInfo is missing altogether.

If ContactInfo exists but all its properties are null or excluded by inclusion rules, the output may likewise contain no contact_ fields.

Therefore, a flat representation often cannot distinguish these states:

- The child object is null.
- The child object was omitted.
- The child object exists but is empty.
- All child properties were omitted from output due to @JsonInclude.

If the contract must distinguish these states, keep the wrapper property or add an explicit marker such as contact_present. A marker requires specific semantics and consistent handling on the read side.

Do not add markers merely to compensate for a confusing flat structure if keeping a nested object is simpler.

## 13. Deserialization and Child Object Instantiation

When reading flat JSON, Jackson must gather fields with the prefix/suffix into the corresponding properties.

Example:

~~~json
{
  "invoiceId": "INV-100",
  "billing_city": "Hanoi",
  "billing_postalCode": "100000"
}
~~~

Jackson needs to instantiate Address for billingAddress and then bind:

- billing_city → Address.city.
- billing_postalCode → Address.postalCode.

This works best when the embedded type is a POJO with an instantiation mechanism supported by Jackson, such as a default constructor and setter/field binding.

If Address is an immutable class with only multi-argument constructors, a record, or a builder, verify unwrapped creator/deserialization support in your Jackson version. Property-based creators may have constraints different from mutable POJOs. Test the actual constructor; if binding is unsuitable, you can use an intermediate DTO or a custom deserializer.

### 13.1. Unknown Properties

If JSON contains billing_region while Address has no region property, behavior depends on unknown-property settings and related annotations.

With FAIL_ON_UNKNOWN_PROPERTIES enabled, Jackson may throw an error if the field is unrecognized. When using @JsonUnwrapped, test exactly how unfamiliar fields are classified and handled across the hierarchy.

Do not disable FAIL_ON_UNKNOWN_PROPERTIES globally just to ignore one unexpected field. If the contract allows extension fields, explicitly define how they are stored or ignored.

### 13.2. Missing Fields in Child Objects

If JSON contains only billing_city without billing_postalCode, the missing property follows Address's construction and Java defaults.

For example, Address might have a postalCode initializer, constructor, or custom validation. Do not assume unwrapped binding automatically generates business defaults. Design defaults in the model or mapping layer and test payloads with missing fields.

## 14. Limitations of @JsonUnwrapped

@JsonUnwrapped is designed for POJOs. Do not apply it directly as an arbitrary flattening mechanism for every data type.

Key limitations:

- Not suitable for arrays, List, Set, or other collections.
- Not a mechanism to flatten arbitrary Map keys/values.
- Not intended to turn a JsonNode tree into an arbitrary set of properties.
- Incompatible with some ways of handling polymorphic type metadata such as @JsonTypeInfo.
- Does not automatically resolve collisions between property names.
- Does not automatically preserve the distinction between a null wrapper and a missing wrapper.
- May have limitations when combined with creators, builders, immutable objects, or nested unwrapping depending on version.

If you need to flatten collections, Maps, or polymorphic structures, consider intermediate DTOs, custom serializers/deserializers, or an alternative schema design. Do not force @JsonUnwrapped to work outside its supported scope.

## 15. When Is Keeping Nested Objects Better?

Flattening is not always the best choice. Nested JSON has several advantages:

~~~json
{
  "invoiceId": "INV-100",
  "billingAddress": {
    "city": "Hanoi",
    "postalCode": "100000"
  },
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
~~~

This structure:

- Preserves natural namespaces.
- Avoids long prefixes/suffixes.
- Represents null or empty objects easily.
- Makes it easy to extend child objects with new fields.
- Simplifies schema and group-level validation.
- Reduces name collisions.

A flat representation can be appropriate when:

- The target system requires a flat object.
- Integrating with legacy formats or fixed external schemas.
- Consumers need direct field access at the root level.
- The child object is merely an organizational group of fields rather than an independent resource.

Without a contract constraint, keeping a nested structure is usually the cleaner design.

## 16. Alternative: Flat DTO and Manual Mapping

If the API requires flat fields while the domain model needs nested structures, two separate DTOs can be used:

~~~java
public record Address(
    String city,
    String postalCode
) {}

public record Invoice(
    String invoiceId,
    Address billingAddress,
    Address shippingAddress
) {}

public record InvoiceFlatResponse(
    String invoiceId,
    String billing_city,
    String billing_postalCode,
    String shipping_city,
    String shipping_postalCode
) {}
~~~

A service mapper converts from the domain DTO to the response DTO:

~~~java
InvoiceFlatResponse toFlat(Invoice invoice) {
    return new InvoiceFlatResponse(
        invoice.invoiceId(),
        invoice.billingAddress().city(),
        invoice.billingAddress().postalCode(),
        invoice.shippingAddress().city(),
        invoice.shippingAddress().postalCode()
    );
}
~~~

Advantages:

- The flat contract is visible directly in the response type.
- No reliance on unwrapping behavior.
- Easy to validate and version.
- Nulls and defaults can be controlled explicitly.

The drawback is extra mapping code and flat fields potentially repeating across DTOs.

Choose @JsonUnwrapped when flattening is a simple property presentation rule. Choose separate DTOs when the API structure differs substantially from the domain model or requires extensive transformation logic.

## 17. Alternative: Custom Serializer/Deserializer

When flattening rules are complex, a custom serializer can write fields as needed:

~~~java
public class InvoiceSerializer extends StdSerializer<Invoice> {

    public InvoiceSerializer() {
        super(Invoice.class);
    }

    @Override
    public void serialize(
        Invoice value,
        JsonGenerator generator,
        SerializerProvider provider
    ) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("invoiceId", value.getInvoiceId());

        if (value.getBillingAddress() != null) {
            generator.writeStringField(
                "billing_city",
                value.getBillingAddress().getCity()
            );
        }

        generator.writeEndObject();
    }
}
~~~

The corresponding deserializer must read the flat fields and reconstruct the child object. This approach is flexible, yet you must handle on your own:

- Missing and null fields.
- Incorrect data types.
- Unknown properties.
- Collisions and duplicate keys.
- Child object constructors/defaults.
- Schema versions and backward compatibility.

Do not write custom serializers/deserializers if @JsonUnwrapped already meets all requirements. Custom code increases maintenance and testing overhead.

## 18. Combining with @JsonInclude

@JsonInclude decides when a property is included in JSON, whereas @JsonUnwrapped decides at which level child properties are represented.

Example:

~~~java
public class UserResponse {

    @JsonUnwrapped(prefix = "contact_")
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private ContactInfo contactInfo;
}
~~~

Understand that inclusion may apply to the wrapper property and/or child properties depending on how Jackson processes serializers. If you want to omit individual null fields inside ContactInfo, you can place inclusion on ContactInfo or its child properties per the contract.

Do not assume @JsonInclude on the wrapper always produces a marker for a null child object. Once a wrapper is unwrapped, it has no key of its own on which to write null like a nested object.

Test these cases:

- contactInfo is null.
- contactInfo exists with null email.
- contactInfo exists with all fields null.
- contactInfo exists with empty values.
- Include.ALWAYS, NON_NULL, or NON_EMPTY per configuration.

## 19. Testing Prefix/Suffix in Both Directions

A test should verify the final JSON names, not merely that the serializer ran without throwing.

Example:

~~~java
@Test
void serializesAddressesWithDistinctPrefixes() throws Exception {
    InvoiceResponse invoice = sampleInvoice();

    JsonNode json = mapper.readTree(
        mapper.writeValueAsString(invoice)
    );

    assertEquals("Hanoi", json.path("billing_city").asText());
    assertEquals("Da Nang", json.path("shipping_city").asText());

    assertFalse(json.has("billingAddress"));
    assertFalse(json.has("shippingAddress"));
}
~~~

Deserialization test:

~~~java
@Test
void deserializesPrefixedAddressFields() throws Exception {
    String json = """
        {
          "invoiceId": "INV-100",
          "billing_city": "Hanoi",
          "billing_postalCode": "100000",
          "shipping_city": "Da Nang",
          "shipping_postalCode": "550000"
        }
        """;

    InvoiceResponse invoice =
        mapper.readValue(json, InvoiceResponse.class);

    assertEquals("Hanoi", invoice.getBillingAddress().getCity());
    assertEquals("Da Nang", invoice.getShippingAddress().getCity());
}
~~~

### 19.1. Testing Combined Suffix and Prefix

If the contract uses both:

~~~java
@JsonUnwrapped(prefix = "billing_", suffix = "_address")
private Address billingAddress;
~~~

Assert the exact name such as billing_city_address. Tests should also verify deserializing from those exact names.

### 19.2. Testing Collisions

Create DTOs where parent and child properties could produce the same name. Verify the chosen schema does not generate duplicate keys. If a collision exists, change the prefix/suffix or change the DTO structure.

### 19.3. Testing Null, Empty, and Unknown Cases

Add tests for:

- Null child object.
- Empty child object.
- Missing child field.
- Explicit null child field.
- Unrecognized flat field.
- Child property renamed by @JsonProperty.
- Naming strategy such as SNAKE_CASE.
- Nested unwrapping if used by the project.
- Immutable/creator-based DTOs.
- Serialization at root and when the object is nested inside another DTO.

## 20. Common Mistakes

| Mistake | Cause | Solution |
|---|---|---|
| Two child objects produce duplicate keys | Flattening without a namespace | Add prefix or suffix |
| Prefix does not match input JSON | Producer and consumer use different naming conventions | Lock names down with contract tests |
| Using @JsonUnwrapped on List/Map | Annotation is not intended for collections/maps | Use DTOs, custom serializers, or a different schema |
| Null child object indistinguishable from missing | Wrapper key was removed when flattening | Keep wrapper or add a marker with defined semantics |
| Creator cannot bind flat fields | Object instantiation mechanism is incompatible with unwrapped properties | Test your version, use an intermediate DTO, or use a custom deserializer |
| Parent field collides with transformed child field | Namespace was not designed globally | Change prefix/suffix |
| Names change unexpectedly | Naming strategy and name transformer interact | Assert literal JSON with the real mapper configuration |
| Unknown property error | Flat field does not match child property | Check prefix, suffix, and unknown-property policy |
| Payload becomes hard to read | Too many unwrapped levels or overly long names | Keep some nested objects |
| Using unwrapped on polymorphic subtypes | Type metadata and flattening are incompatible in some configurations | Use discriminator/nested object or custom mapping |

## 21. Prefix and Suffix Design Workflow

1. Confirm whether the contract truly requires a flat object or can keep nested objects.
2. List the child objects to be embedded.
3. List the final JSON properties of each child object.
4. Compare those names against parent properties and other child objects.
5. Choose a prefix or suffix expressing the business role.
6. Combine both only when additional namespacing is required.
7. Check names after @JsonProperty and naming strategies.
8. Evaluate null child objects, empty objects, and missing fields.
9. Confirm child types are POJOs compatible with @JsonUnwrapped.
10. Check creator, builder, polymorphism, and collection limitations.
11. Write serialization/deserialization tests with literal JSON.
12. Treat prefix/suffix changes as contract changes and manage versions accordingly.

## 22. Principles to Keep in Mind

- Use @JsonUnwrapped when promoting properties of a child POJO to the same level as the parent object.
- Prefix is prepended before child property names; suffix is appended after child property names.
- Prefix/suffix creates namespaces, helping prevent collisions across multiple child objects.
- Choose names based on business roles rather than internal class names.
- Check both parent property names and all post-transformation names.
- Check interactions with @JsonProperty and naming strategies.
- Do not use @JsonUnwrapped for Lists, arrays, Maps, or unsupported structures.
- Do not assume a null wrapper can be distinguished from a missing one after flattening.
- Keep nested JSON when grouped structure carries meaning or needs independent evolution.
- Use flat DTOs or custom serializers when transformation rules exceed what the annotation supports.
- Test both serialization and deserialization, including collisions, nulls, empty objects, and unknown fields.
- Treat prefix/suffix as part of the JSON schema that consumers depend on.

@JsonUnwrapped with prefix and suffix helps keep a Java model organized into clear child objects while emitting flat JSON matching external contracts. Prefixes/suffixes transform property names to separate field groups, yet they do not automatically solve every challenge of open structures. Design non-colliding namespaces, understand unwrapping limitations, define null/empty semantics clearly, and test bidirectionally with your application's exact Jackson configuration.

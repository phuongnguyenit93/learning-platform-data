# Defining a Public JSON Structure Independent of Implementation Classes

An API can change its internal code organization many times: renaming Java fields, splitting classes, switching from entities to records, replacing an ORM, merging or splitting modules, or changing JSON processing libraries. Those changes should not automatically alter the JSON that clients rely on.

To keep a contract stable, you need to define the **public JSON structure** as a dedicated part of API design. That structure specifies property names, data types, null rules, date-time formats, enums, nested objects, error representations, and compatibility rules. Java classes are simply an implementation mechanism for reading or producing the published structure.

In Jackson, this can be achieved using dedicated DTOs/records for the wire format, annotations such as `@JsonProperty` and `@JsonCreator`, serializer/deserializer configurations, mix-ins, or mapping adapters. The choice depends on how strongly the contract needs to be decoupled from the internal model.

## 1. What Is a JSON Contract?

A JSON contract is an agreement between the sender and the receiver on the shape, meaning, and rules of the exchanged data. It answers these questions:

- Which properties does an object have?
- What are the exact property names?
- What data type does each property have?
- Is a property required?
- Are null values allowed?
- How are dates/times, decimals, and enums represented?
- What is the shape of nested objects, collections, and polymorphic data?
- How will older clients handle the server adding a property?
- How will the server handle receiving an unknown property?
- Which fields are read-only, and which fields can the client send?

Example response contract:

```json
{
  "customer_id": "cus-1042",
  "display_name": "Nguyen An",
  "status": "ACTIVE",
  "created_at": "2026-04-18T09:30:00Z"
}
```

The contract can specify:

| Property | JSON Type | Required | Meaning |
| --- | --- | --- | --- |
| customer_id | string | Yes | Stable customer identifier |
| display_name | string | Yes | Display name |
| status | string | Yes | Public status code |
| created_at | string | Yes | Creation timestamp in ISO-8601 UTC |

These rules should not depend on Java field names, database column names, or the classes used inside a service.

## 2. Why Shouldn't JSON Automatically Mirror Implementation Classes?

A quick approach is to serialize a domain entity directly:

```java
public class CustomerEntity {
    private Long id;
    private String fullName;
    private String email;
    private String passwordHash;
    private Instant createdAt;
    private boolean deleted;
    private String internalSegment;

    // getters and setters
}
```

If you return the entity directly, the JSON shape can be affected by all getters, field visibility, annotations, naming strategies, and the current Jackson configuration.

This introduces several risks:

1. Renaming a Java field can rename the JSON property.
2. Adding an internal field can accidentally expose data.
3. Changing an ORM entity or relationship structure can alter the JSON.
4. A getter added for internal purposes can become a JSON property.
5. Lazy relationships can cause serialization to trigger unintended queries or create circular references.
6. Persistence structures do not necessarily match client needs.
7. Scattering Jackson annotations across entities couples the business model to transport details.

In particular, serializing entities can accidentally leak sensitive information such as password hashes, internal tokens, control flags, or staff-only data.

A public contract must be designed intentionally. You should not treat every property visible to Jackson as a property the API is allowed to expose.

## 3. Decoupling the Domain Model from the Wire Model

A common solution is to use a dedicated DTO for requests or responses. This DTO represents the data structure on the wire and is often called a wire model or API model.

Example domain model:

```java
public class Customer {
    private CustomerId id;
    private PersonName name;
    private EmailAddress email;
    private CustomerStatus status;
    private Instant createdAt;

    // Domain behavior and methods
}
```

Response DTO:

```java
public record CustomerResponse(
    @JsonProperty("customer_id") String customerId,
    @JsonProperty("display_name") String displayName,
    String status,
    @JsonProperty("created_at") Instant createdAt
) {}
```

Mapping:

```java
CustomerResponse toResponse(Customer customer) {
    return new CustomerResponse(
        customer.getId().value(),
        customer.getName().displayName(),
        customer.getStatus().externalCode(),
        customer.getCreatedAt()
    );
}
```

Controller returning the DTO:

```java
@GetMapping("/customers/{id}")
public CustomerResponse getCustomer(@PathVariable String id) {
    Customer customer = customerService.findById(id);
    return customerMapper.toResponse(customer);
}
```

The domain model can change its storage representation or method names while the JSON stays the same. Only the mapper between the domain and API model needs to be updated when the implementation changes.

Benefits of a wire DTO:

- **Stability**: JSON names and types are declared explicitly.
- **Safety**: only selected fields are emitted.
- **Independence**: entities can change without forcing clients to change.
- **Testability**: the JSON contract can be tested independently.
- **Versioning**: each API version can have its own DTO or adapter.
- **Clear write permissions**: request DTOs contain only fields the client is allowed to send.
- **Documentation**: the public schema does not have to be inferred from entities.

DTOs do not necessarily require a separate class for every object. Create dedicated types at boundaries where the contract needs to remain stable or differs from the internal model. Simple internal types that are not exposed publicly can reuse existing models if doing so does not constrain the API.

## 4. Explicit JSON Naming with @JsonProperty

Java field names do not have to match JSON names. Use `@JsonProperty` to declare the public name:

```java
public record CustomerResponse(
    @JsonProperty("customer_id") String customerId,
    @JsonProperty("display_name") String displayName,
    @JsonProperty("created_at") Instant createdAt
) {}
```

Output JSON:

```json
{
  "customer_id": "cus-1042",
  "display_name": "Nguyen An",
  "created_at": "2026-04-18T09:30:00Z"
}
```

If you later rename the Java component from displayName to label, the JSON name remains display_name as long as the annotation is preserved.

`@JsonProperty` can also be placed on fields, getters, setters, or constructor parameters. With records, placing the annotation on a component expresses the property name directly at the data declaration.

You should not rely solely on a global naming strategy to define a critical public contract. A naming strategy is useful for applying a consistent convention, but the exact names of public properties should still be verified by contract tests and schemas.

## 5. Naming Strategies and Public Property Names

Jackson supports naming rules such as camel case, snake case, and kebab case. You can configure:

```java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
```

With the DTO:

```java
public record CustomerResponse(
    String customerId,
    String displayName,
    Instant createdAt
) {}
```

a mapper using snake case can produce:

```json
{
  "customer_id": "cus-1042",
  "display_name": "Nguyen An",
  "created_at": "2026-04-18T09:30:00Z"
}
```

A naming strategy is convenient when the entire API follows the same convention. However, if a property has an exceptional name or the contract must preserve a legacy name, you can declare it explicitly with `@JsonProperty`.

Keep in mind that a naming strategy is a mapper configuration. If another mapper is used for a message queue or file export, the output may differ. Therefore:

- Clearly define which mapper is responsible for each protocol.
- Avoid creating ad-hoc mappers inside services.
- Test the output using the actual mapper the application uses.
- Explicitly document exceptional names in DTOs or mix-ins.

## 6. Request DTOs and Response DTOs Have Different Responsibilities

You should not default to using a single DTO for both reading and writing.

A response DTO describes the data the server publishes. A request DTO describes the data the client is allowed to send. The two structures can differ.

Example response:

```java
public record CustomerResponse(
    String id,
    String name,
    String email,
    String status,
    Instant createdAt
) {}
```

Create-customer request:

```java
public record CreateCustomerRequest(
    @NotBlank String name,
    @Email String email
) {}
```

Rename-customer request:

```java
public record RenameCustomerRequest(
    @NotBlank String name
) {}
```

The client must not supply id, status, createdAt, or administrative fields in the creation request. The server generates those values according to business rules.

Using separate DTOs helps prevent mass assignment: if you bind directly into an entity, a client could submit properties that the endpoint did not intend to allow changing.

### 6.1. @JsonProperty access

In some cases, a single DTO needs read-only or write-only properties. Jackson supports:

- `JsonProperty.Access.READ_ONLY`: the property is serialized, but is not bound from normal JSON input.
- `JsonProperty.Access.WRITE_ONLY`: the property is bound from input, but is not emitted in JSON output.
- `JsonProperty.Access.READ_WRITE`: the property can be read and written in both directions.

Example:

```java
public class CredentialView {

    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;
}
```

This is a tool for controlling binding, but it does not replace separating request and response DTOs when the two contracts serve different purposes. For public APIs, separate DTOs are usually easier to understand and safer.

## 7. Controlling Which Properties Are Emitted

You can use annotations to explicitly define which properties belong to the JSON contract.

`@JsonIgnore` excludes a property from binding according to annotation configuration:

```java
public class InternalCustomerView {

    private String name;

    @JsonIgnore
    private String internalNote;
}
```

`@JsonInclude` controls which properties are included in the output based on their values:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record CustomerResponse(
    String id,
    String name,
    String nickname
) {}
```

With this configuration, a null property can be omitted from the JSON. That differs from serializing as:

```json
{
  "nickname": null
}
```

These two shapes can carry different meanings for clients. Therefore, whether to omit null fields or include them with null must be part of the contract.

Common options:

| Configuration | Output Behavior |
| --- | --- |
| ALWAYS | Always writes the property according to serializer rules |
| NON_NULL | Omits properties with null values |
| NON_EMPTY | Omits empty values as defined by the type |
| NON_DEFAULT | Omits values considered defaults |
| NON_ABSENT | Omits absent values such as certain optional/reference types |

Do not enable NON_DEFAULT globally without understanding its impact. A value of false, 0, or an empty string may be meaningful data in the contract.

## 8. Distinguishing Missing, Null, and Default

In JSON, a property can:

1. Be absent.
2. Appear with the value null.
3. Appear with a specific value.
4. Be omitted from output due to a serialization inclusion rule.

Examples:

```json
{}
```

```json
{
  "nickname": null
}
```

```json
{
  "nickname": "An"
}
```

These states are not equivalent. When designing a request, clearly specify:

- Does omitting a field mean keep the existing value, use a default, or return an error?
- Is null allowed?
- Does null mean clear the value?
- Is an empty string valid?
- Where does the server apply default values?

With immutable DTOs, you can use constructors/records and validation to require mandatory fields. If you need to distinguish missing from null in a partial update, a plain nullable field may not suffice; you need a presence wrapper, a tree model, or a request model with explicit presence state.

Do not rely on Java primitives to represent optional properties if you need to distinguish "the client did not send it" from "the client sent false/0". Use wrappers or an appropriate presence-representing type.

## 9. Specifying JSON Data Types Instead of Letting Java Types Decide Arbitrarily

JSON has basic types: object, array, string, number, boolean, and null. Java has a richer type system. The contract must define an explicit mapping.

| Business Data | Common JSON Representation | What Must Be Specified |
| --- | --- | --- |
| ID | string | Format, length, case sensitivity |
| Quantity | number integer | Range and unit |
| Money | number or decimal string | Precision, scale, rounding |
| Date | string date | Format and timezone if applicable |
| Enum | string code | Stable public values |
| Binary | Base64 string or URL | Encoding, size, retrieval method |
| Map | object | Key and value rules |
| List | array | Ordering, uniqueness, empty/null |

Do not let the Java implementation decide implicitly by accident. For example, BigDecimal can be written as a JSON number, but the contract should specify scale/precision and how accurately clients can handle decimals.

### 9.1. IDs should be treated as identifiers, not arithmetic numbers

A code like "000123" should usually be represented as a string, even if it contains only digits. If serialized as a number, leading zeros can be lost and clients might treat it as a quantity for calculations.

Example:

```json
{
  "customer_id": "000123"
}
```

If an ID is a sequential number with mathematical meaning and a clear range, a number may be appropriate. Choose based on the meaning of the data, not on whether the Java field happens to be Long or String.

## 10. Stable Date and Time Formats

Dates and times often cause discrepancies between systems due to timezones, precision, and formatting.

A contract should choose an explicit format, such as ISO-8601 UTC:

```json
{
  "created_at": "2026-04-18T09:30:00Z"
}
```

In Java, use the appropriate representation type:

- Instant for an absolute point on the timeline.
- OffsetDateTime if you need to preserve the submitted offset.
- LocalDate for a calendar date without a time component.
- LocalDateTime for a local date and time when the timezone is determined externally.

Do not use LocalDateTime to represent a global point in time without a timezone/offset. Two systems in different timezones can interpret the same string as different instants.

Jackson typically requires a Java Time module such as jackson-datatype-jsr310 to handle java.time types:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

Verify the actual configuration and test the output string. Do not let one environment write numeric timestamps while another writes ISO strings.

## 11. Public Enums Need Stable Codes

Serializing an enum directly by its Java name couples the contract to constant names:

```java
public enum CustomerStatus {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
```

If SUSPENDED is renamed to PAUSED, the JSON may change along with it. You can keep public codes stable using a DTO string or an enum with an external code:

```java
public enum CustomerStatus {
    ACTIVE("ACTIVE"),
    SUSPENDED("ON_HOLD"),
    CLOSED("CLOSED");

    private final String externalCode;

    CustomerStatus(String externalCode) {
        this.externalCode = externalCode;
    }

    public String externalCode() {
        return externalCode;
    }
}
```

The mapper converts the status to its code:

```java
CustomerResponse toResponse(Customer customer) {
    return new CustomerResponse(
        customer.getId().value(),
        customer.getName().displayName(),
        customer.getStatus().externalCode(),
        customer.getCreatedAt()
    );
}
```

For requests, map the code back and handle unknown values according to a clear policy. Do not use enum ordinals as a JSON contract because constant order can change.

If you use @JsonValue and @JsonCreator on an enum, test both serialization and deserialization, and specify how legacy or unrecognized codes are handled.

## 12. Nested Objects and Collection Structures

The contract should define child objects explicitly rather than letting ORM structures dictate them.

Example:

```json
{
  "customer_id": "cus-1042",
  "address": {
    "line1": "12 Nguyen Hue",
    "city": "Ho Chi Minh City",
    "country_code": "VN"
  },
  "tags": ["premium", "newsletter"]
}
```

Corresponding DTOs:

```java
public record AddressResponse(
    String line1,
    String city,
    @JsonProperty("country_code") String countryCode
) {}

public record CustomerResponse(
    @JsonProperty("customer_id") String customerId,
    AddressResponse address,
    List<String> tags
) {}
```

Also specify:

- Is address required?
- How does address: null differ from omitting address?
- Can tags be null, or is it always an empty array when there are no elements?
- Is order in tags significant?
- Are duplicate tags allowed?
- Can child objects be extended in future versions?

Do not return lazy collections or ORM entity relationships directly. Convert them into DTOs containing only the necessary data to control the number of properties, avoid circular references, and prevent unwanted queries.

## 13. Polymorphic Data and Public Type Discriminators

A property may hold multiple kinds of objects. The contract needs a way to distinguish them.

For example, a notification can be either an email or an SMS:

```json
{
  "type": "email",
  "recipient": "an@example.com",
  "subject": "Welcome"
}
```

or:

```json
{
  "type": "sms",
  "recipient": "+84000000000",
  "message": "Welcome"
}
```

You can use a stable discriminator:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "type"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = EmailNotification.class, name = "email"),
    @JsonSubTypes.Type(value = SmsNotification.class, name = "sms")
})
public sealed interface Notification
    permits EmailNotification, SmsNotification {
}
```

Do not put Java class names or package names into JSON as public type identifiers. Class names can change during refactoring, whereas a discriminator like "email" is part of the contract.

If a public API accepts polymorphic data from clients, allow only explicitly defined subtypes. Avoid overly broad polymorphic typing configurations where external input could instruct Jackson to instantiate arbitrary classes.

For complex schemas or polyglot clients, you can define separate DTOs per subtype and document the discriminator along with required fields.

## 14. Unknown Properties and Forward Compatibility

When the server adds a new property, older clients may not recognize it. Behavior depends on the parser/client:

- A strict client may reject unknown fields.
- A lenient client may ignore them.
- A client using an extension map may preserve them.
- A client forwarding payloads may need to keep unrecognized data intact.

Jackson can be configured to ignore unknown properties:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record CustomerResponse(
    String id,
    String name
) {}
```

Or enable strict behavior to catch malformed payloads:

```java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
```

Choose the policy by role:

- For responses a client receives from a server, ignoring new fields typically aids forward compatibility.
- For requests a server receives from a client, strictness can help catch misspelled field names and non-conforming payloads.
- For messages that need to forward extensions, unknown fields can be preserved in a Map/JsonNode.

Do not enable or disable FAIL_ON_UNKNOWN_PROPERTIES globally without considering all protocols sharing that mapper. You can configure it per reader or per DTO as needed.

## 15. Versioning and Compatible Changes

A JSON contract will evolve. Every change should be evaluated for its impact on producers and consumers.

| Change | Typical Compatibility Level | Notes |
| --- | --- | --- |
| Add an optional property to a response | Usually forward-compatible if clients ignore unknown properties | Strict clients may fail |
| Add a required property to a request | Can break older clients | Older clients do not send the field |
| Rename a property | Usually breaking | Aliases can be supported during a transition period |
| Remove a property | Can be breaking | Older clients may still depend on it |
| Change type from string to number | Breaking | Client parsers and logic may fail |
| Change an enum code | Breaking | Clients may not recognize it |
| Change null to omitted | Can change semantics | Clients may distinguish the two states |
| Change array to object | Breaking | Completely different structure |
| Change a field's meaning while keeping its name | Dangerous | Schema still parses, but business logic breaks |

### 15.1. Aliases to support legacy names

If the server needs to rename an input property, @JsonAlias can accept both the new name and the old name:

```java
public record CreateCustomerRequest(
    @JsonProperty("display_name")
    @JsonAlias("name")
    String displayName
) {}
```

Output still uses the canonical name from @JsonProperty; aliases primarily support deserializing input. This can serve as a transition step allowing clients to upgrade gradually.

Aliases do not automatically resolve conflicts if a payload sends both names simultaneously. Define how to handle that case and write tests for it.

### 15.2. Versioning by URL or media type

An API can be versioned by URL:

```text
/api/v1/customers
/api/v2/customers
```

or by media type/header when the architecture requires content negotiation.

Each version needs a contract that can be defined and tested independently. You can use CustomerV1Response and CustomerV2Response, or adapters converting the domain model into each wire DTO.

Do not silently change the meaning of a field within the same version just because internal code changed.

## 16. JSON Schema and OpenAPI as Public Specifications

Java DTOs and Jackson annotations help implement the mapping, but clients should not have to read Java source code to learn the contract.

You can describe the schema with JSON Schema or OpenAPI. Example concise JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": [
    "customer_id",
    "display_name",
    "status"
  ],
  "properties": {
    "customer_id": {
      "type": "string",
      "minLength": 1
    },
    "display_name": {
      "type": "string",
      "minLength": 1
    },
    "status": {
      "type": "string",
      "enum": ["ACTIVE", "ON_HOLD", "CLOSED"]
    },
    "created_at": {
      "type": "string",
      "format": "date-time"
    }
  },
  "additionalProperties": false
}
```

A schema can specify type, required, enum, formats such as date-time, minimum, maximum, minLength, maxLength, and additionalProperties.

OpenAPI adds endpoint descriptions, methods, status codes, request bodies, responses, and authentication. Java DTOs can be one way to implement the schema, but they are not the public documentation itself.

If generating OpenAPI from annotations, still verify that the generated schema matches the intended contract. Implementation annotations and API documentation can drift if configuration is incomplete.

## 17. Using Mix-Ins or Custom Serializers When You Cannot Modify a Class

Sometimes you cannot add annotations directly to a class:

- The class comes from an external library.
- The model is shared across multiple applications.
- You do not want Jackson annotations inside the domain module.
- The same class needs two different JSON shapes for two protocols.

Jackson supports mix-ins to attach annotations externally:

```java
abstract class CustomerMixin {

    @JsonProperty("customer_id")
    abstract CustomerId getId();

    @JsonIgnore
    abstract String getInternalNote();
}
```

Registration:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addMixIn(Customer.class, CustomerMixin.class)
    .build();
```

Mix-ins keep the original class free of Jackson annotation dependencies. However, they are still configured per class and per mapper. If the same class requires multiple wire shapes, dedicated DTOs/adapters are usually easier to control.

Custom serializers/deserializers are appropriate when the structure differs significantly or requires specialized mapping logic. Do not write a custom serializer just to rename a simple field; @JsonProperty or a DTO is usually more readable.

## 18. Testing the JSON Contract

Contract tests verify that the actual JSON matches the published structure, rather than only checking that Java objects hold the expected values.

Example serializing a response:

```java
@Test
void writesStableCustomerResponseContract() throws Exception {
    CustomerResponse response = new CustomerResponse(
        "cus-1042",
        "Nguyen An",
        "ACTIVE",
        Instant.parse("2026-04-18T09:30:00Z")
    );

    JsonNode json = mapper.readTree(
        mapper.writeValueAsString(response)
    );

    assertEquals("cus-1042", json.path("customer_id").asText());
    assertEquals("Nguyen An", json.path("display_name").asText());
    assertEquals("ACTIVE", json.path("status").asText());
    assertEquals(
        "2026-04-18T09:30:00Z",
        json.path("created_at").asText()
    );
    assertFalse(json.has("customerId"));
}
```

This test verifies the public JSON names. It does not depend on whether the Java component is named customerId or id.

### 18.1. Testing request deserialization

```java
@Test
void readsPublicRequestNames() throws Exception {
    String json = """
        {
          "display_name": "Nguyen An",
          "email": "an@example.com"
        }
        """;

    CreateCustomerRequest request =
        mapper.readValue(json, CreateCustomerRequest.class);

    assertEquals("Nguyen An", request.displayName());
    assertEquals("an@example.com", request.email());
}
```

### 18.2. Testing that internal fields are not exposed

You can check the list of JSON fields:

```java
@Test
void doesNotExposeInternalFields() throws Exception {
    String json = mapper.writeValueAsString(response);

    assertFalse(json.contains("passwordHash"));
    assertFalse(json.contains("internalSegment"));
    assertFalse(json.contains("deleted"));
}
```

Even better is to parse the JSON into a tree and assert that sensitive properties do not appear. Tests should target the public response DTO.

### 18.3. Snapshot tests and semantic tests

Snapshot tests store sample JSON and compare the output. They are useful for detecting any change, though they can be sensitive to whitespace or property order.

Semantic contract tests parse the JSON and verify names, types, values, and presence. They are generally less sensitive to formatting details.

You can combine:

- Semantic tests for critical rules.
- Snapshot/golden files for large payloads where inspecting diffs is helpful.
- Schema validation to check payloads against JSON Schema/OpenAPI.
- Compatibility tests between producer and consumer versions.

Do not rely solely on serializing and deserializing with the same mapper. If the serializer and deserializer share the same bug, a round-trip can still succeed even when the JSON violates the external contract.

## 19. Separating Mappers by Protocol When Necessary

An application may exchange multiple kinds of JSON:

- Public HTTP APIs.
- Event messages.
- File exports.
- Cache payloads.
- Internal RPCs.

Each protocol can have different rules for naming, unknown properties, date/time, polymorphism, or inclusion.

If you use one global mapper whose configuration is mutated per request, protocols can interfere with one another. You can create fixedly configured mappers for each protocol, or use dedicated ObjectReader/ObjectWriter instances.

Example:

```java
ObjectMapper apiMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();

ObjectWriter compactApiWriter = apiMapper.writer()
    .without(SerializationFeature.INDENT_OUTPUT);
```

Finish configuration before using the mapper concurrently. Do not modify naming strategies or modules on a mapper that is actively serving requests.

Whether using one or multiple mappers, wire DTOs and contract tests remain the primary points of control. The mapper is only the mechanism enforcing the contract.

## 20. Workflow for Designing a JSON Contract Independent of Implementation Classes

When building a new API or message schema:

1. Identify the consumers and purpose of the payload.
2. Write public JSON examples before deciding on Java entities or classes.
3. Define property names, types, requiredness, nullability, formats, and semantics.
4. Separate request DTOs and response DTOs when read/write permissions differ.
5. Use @JsonProperty for stable public names.
6. Use mapping between the domain model and wire DTOs.
7. Specify enum codes, date/time, decimals, and polymorphic discriminators.
8. Decide unknown-property and additional-properties policies.
9. Publish the schema via OpenAPI/JSON Schema or equivalent documentation.
10. Write contract tests for serialization and deserialization.
11. Evaluate every change for backward/forward compatibility.
12. Version when making incompatible changes.
13. Test the actual mapper, not just a freshly created mapper in a unit test.
14. Keep internal data and sensitive fields out of public DTOs.

## 21. Comprehensive Practice Exercise

Build a customer API with the domain model:

```java
public class Customer {
    private CustomerId id;
    private PersonName name;
    private EmailAddress email;
    private CustomerStatus status;
    private Instant createdAt;
    private String internalNote;

    // Domain behavior
}
```

Design the response contract:

```json
{
  "customer_id": "cus-1042",
  "display_name": "Nguyen An",
  "email": "an@example.com",
  "status": "ACTIVE",
  "created_at": "2026-04-18T09:30:00Z"
}
```

Steps to implement:

1. Create a CustomerResponse record with property names matching the contract.
2. Create CreateCustomerRequest containing only fields the client is allowed to send.
3. Write a mapper from Customer to CustomerResponse.
4. Rename an internal field in Customer while keeping the JSON output unchanged.
5. Add internalNote to the entity and verify that the response does not expose this field.
6. Define stable enum codes for CustomerStatus.
7. Configure Java Time so created_at has a consistent date-time format.
8. Decide whether email is nullable or required and write corresponding tests.
9. Create a JSON Schema for the response.
10. Write contract tests verifying property names, types, and presence.
11. Try adding an optional property and evaluate its impact on strict/lenient clients.
12. Try renaming a property and using an alias to simulate a transition period.
13. Create a second DTO version if a breaking change is needed.
14. Verify that the response contains no internal fields or unauthorized information.

The exercise is complete when implementation classes can change while the JSON contract stays intact, and any change to public JSON is deliberately reviewed, documented, and tested.

## 22. Key Takeaways

- Public JSON is a contract between producer and consumer, not an automatic mirror of Java entities.
- The contract must define property names, types, requiredness, nullability, formats, and semantics.
- Use request/response DTOs to control data crossing the API boundary.
- @JsonProperty keeps JSON names stable when Java component names change.
- Naming strategies are convenient for shared conventions, but must be tested on the actual mapper.
- @JsonIgnore, @JsonInclude, and JsonProperty.Access control binding/output; they do not replace DTO design.
- Missing, null, empty, and default are distinct states.
- IDs, decimals, date/time, and enums require stable public formats.
- Do not expose Java class names as type discriminators.
- Unknown property policies must fit requests, responses, and message forwarding.
- Adding fields, renaming, changing types, or changing semantics can affect compatibility.
- JSON Schema/OpenAPI describes the contract for consumers; Java annotations are only part of the implementation.
- Mix-ins or custom serializers are useful when classes cannot be modified or require specialized mapping.
- Contract tests must verify the actual JSON, not just round-trips within the same mapper.
- Keep internal fields, sensitive data, and persistence structures out of the public contract.

Design the public JSON first, then map internal models onto that structure. When the contract is expressed through DTOs/schemas and tested independently, renaming classes, changing ORMs, or refactoring the domain no longer automatically changes the data clients depend on.

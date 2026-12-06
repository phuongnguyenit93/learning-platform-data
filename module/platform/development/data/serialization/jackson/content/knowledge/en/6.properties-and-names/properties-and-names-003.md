# Naming Properties with JsonProperty

In a Java application, property names in a class do not always match the key names used in JSON by an external system. Java typically uses `camelCase`, whereas an API might specify `snake_case`, abbreviations, or legacy names from an older protocol version. Jackson provides the `@JsonProperty` annotation to explicitly declare the JSON property name corresponding to a Java property.

`@JsonProperty` lets a Java class keep naming that aligns with the language and internal conventions while still adhering to external data contracts. This annotation can affect both conversion directions: reading JSON into Java objects (deserialization) and writing Java objects to JSON (serialization).

## 1. The problem of mismatched property names

Suppose an external system sends JSON:

```json
{
  "student_id": 23,
  "full_name": "Nguyen Van An",
  "is_active": true
}
```

In Java, the development team wants to use property names following the `camelCase` convention:

```java
public class Student {
    private long studentId;
    private String fullName;
    private boolean active;

    // Constructor, getters, and setters.
}
```

If Jackson uses Java property names according to default rules, the expected JSON names would be `studentId`, `fullName`, and `active`. However, the external system's contract requires `student_id`, `full_name`, and `is_active`.

This is where `@JsonProperty` is helpful. The annotation specifies the property name that Jackson must use when working with JSON:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class Student {
    @JsonProperty("student_id")
    private long studentId;

    @JsonProperty("full_name")
    private String fullName;

    @JsonProperty("is_active")
    private boolean active;

    public Student() {
    }

    public long getStudentId() {
        return studentId;
    }

    public void setStudentId(long studentId) {
        this.studentId = studentId;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

When serializing, Jackson writes the keys `student_id`, `full_name`, and `is_active`. When deserializing, Jackson looks for those exact keys and assigns the values to the corresponding Java properties.

## 2. Syntax and placement of the annotation

`@JsonProperty` belongs to the `com.fasterxml.jackson.annotation` package:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
```

Basic usage:

```java
@JsonProperty("json_name")
private String javaProperty;
```

The annotation can be placed on members that Jackson recognizes as a property:

- Class field.
- Getter.
- Setter.
- Constructor parameter used to instantiate the object.
- Record component in Jackson versions that support records.

### 2.1. Placing on a field

Placing the annotation on a field is a direct and readable way to declare the JSON name right at the property:

```java
public class Product {
    @JsonProperty("product_code")
    private String code;

    public Product() {
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }
}
```

Jackson can combine field information with getters/setters to recognize a logical property. An annotation on a field can also cause the field to be considered a mapped property even if the field is not public, depending on introspection and visibility configuration. Do not assume that every private field is automatically accessed in every configuration without an appropriate annotation or visibility rule.

### 2.2. Placing on a getter

An annotation on a getter specifies the JSON name for the emitted property and can also participate in property metadata when Jackson merges members with the same name:

```java
public class Product {
    private String code;

    @JsonProperty("product_code")
    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }
}
```

This approach can be suitable when you want to express the JSON name directly on the public accessor. However, for a property that has a field, getter, and setter, place the annotation consistently in one clear location rather than declaring different names on each member.

### 2.3. Placing on a setter

An annotation on a setter can specify the JSON name used when Jackson assigns a value into the object:

```java
public class Product {
    private String code;

    public String getCode() {
        return code;
    }

    @JsonProperty("product_code")
    public void setCode(String code) {
        this.code = code;
    }
}
```

In regular JavaBean classes, Jackson typically merges the field, getter, and setter into one property. Placing the annotation on the setter is often useful when focusing configuration on the read direction, though you need to understand how Jackson merges property metadata. For new DTOs, placing the annotation on the field or declaring it clearly on a constructor/record component usually helps readers quickly identify the JSON contract.

### 2.4. Placing on a constructor parameter

If a class lacks a no-arg constructor or you want to instantiate the object via a constructor, you can combine `@JsonCreator` and `@JsonProperty`:

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public class Customer {
    private final long id;
    private final String name;

    @JsonCreator
    public Customer(
            @JsonProperty("customer_id") long id,
            @JsonProperty("customer_name") String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

When reading JSON, Jackson uses the names declared on the parameters to pass values into the constructor. This approach works well for immutable classes with `final` fields. `@JsonCreator` identifies the constructor or factory method used to create the object; parameters are explicitly named using `@JsonProperty`.

### 2.5. Placing on a record component

A record can declare JSON names directly on its components:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.UUID;

public record UserResponse(
    @JsonProperty("user_id") UUID userId,
    @JsonProperty("display_name") String displayName,
    @JsonProperty("is_active") boolean active
) {
}
```

Jackson supports records in compatible versions (records are supported in Jackson 2.12 and later). Ensure you use a library version compatible with your project's Java and framework versions. Record components make DTOs immutable and express JSON property names right in the data declaration.

## 3. Using JsonProperty in both conversion directions

An important point is that `@JsonProperty` does not only rename when writing JSON. The same name is used to recognize the property when reading JSON.

Full example:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;

public class Account {
    @JsonProperty("account_no")
    private String accountNumber;

    @JsonProperty("owner_name")
    private String ownerName;

    public Account() {
    }

    public Account(String accountNumber, String ownerName) {
        this.accountNumber = accountNumber;
        this.ownerName = ownerName;
    }

    public String getAccountNumber() {
        return accountNumber;
    }

    public String getOwnerName() {
        return ownerName;
    }
}

public class JsonPropertyExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        String json = """
            {
              "account_no": "AC-1024",
              "owner_name": "Lan"
            }
            """;

        Account account = mapper.readValue(json, Account.class);
        System.out.println(account.getAccountNumber());

        String output = mapper.writeValueAsString(account);
        System.out.println(output);
    }
}
```

The emitted JSON uses the names `account_no` and `owner_name`, not `accountNumber` and `ownerName`.

Conversion flow:

```text
JSON: "account_no"
       |
       | @JsonProperty("account_no")
       v
Java: accountNumber
       |
       | @JsonProperty("account_no")
       v
JSON: "account_no"
```

The Java property name can change internally without necessarily altering the JSON contract, as long as the annotation and related parts are updated properly.

## 4. Attributes of @JsonProperty

Besides the JSON name, `@JsonProperty` has several attributes to control metadata and access direction. General syntax:

```java
@JsonProperty(
    value = "json_name",
    required = false,
    index = -1,
    defaultValue = "",
    access = JsonProperty.Access.AUTO
)
private String javaProperty;
```

Common parameters:

| Attribute | Meaning | Notes |
|---|---|---|
| `value` | Property name in JSON | This is the most commonly used parameter; can be shortened to `@JsonProperty("name")` |
| `required` | Marks the property as required in certain creator contexts | Especially meaningful for constructor/factory parameters; does not replace business validation |
| `index` | Property order index in formats that support ordering | JSON objects semantically should not depend on key order |
| `defaultValue` | Metadata describing a default value | Do not assume Jackson Databind automatically assigns this value in every missing-data case |
| `access` | Specifies the read/write direction of the property | Use `READ_ONLY`, `WRITE_ONLY`, `READ_WRITE`, or `AUTO` |
| `namespace` | Property namespace in formats that support namespaces | Usually more useful for formats like XML; JSON does not have property namespaces in the same way |

### 4.1. The value attribute

`value` is the property name Jackson uses in JSON:

```java
@JsonProperty("order_number")
private String orderNumber;
```

Can be written in full:

```java
@JsonProperty(value = "order_number")
private String orderNumber;
```

Both forms are equivalent. If no value is passed, the annotation does not specify a custom name, and Jackson relies on the remaining property recognition rules.

### 4.2. The access attribute

`access` specifies which direction the property is used in:

| Value | When reading JSON to Java | When writing Java to JSON |
|---|---|---|
| `AUTO` | Jackson auto-determines by accessors/visibility | Jackson auto-determines by accessors/visibility |
| `READ_ONLY` | Does not accept a value from JSON via this property | Can emit the value to JSON |
| `WRITE_ONLY` | Can accept a value from JSON | Does not emit the value to JSON |
| `READ_WRITE` | Accepts a value from JSON | Writes the value to JSON |

The names `READ_ONLY` and `WRITE_ONLY` are understood from the perspective of the property in JSON: `READ_ONLY` means the client can read the returned value but cannot write that value via JSON; `WRITE_ONLY` means the client can send the value in, but does not receive that value back in the JSON response.

For example, a request may need to receive a password to create an account, but must not serialize the password into the response:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class RegistrationRequest {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}
```

During deserialization, Jackson can assign `password` from JSON. During object serialization, this property is not written to JSON. However, `WRITE_ONLY` only controls how Jackson maps the property; it is not an overall authorization or security mechanism. Avoiding returning passwords in responses still requires proper DTO design and processing flows, not logging passwords, not storing passwords in plaintext, and protecting endpoints with authentication/authorization mechanisms.

`READ_ONLY` example for a system-generated code:

```java
public class OrderResponse {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private String orderId;

    private String status;

    // Getters and setters.
}
```

`orderId` can appear in the returned JSON, but is not taken from input JSON via that property. When requests and responses have different contracts, separate DTOs are often even clearer than sharing one class and relying entirely on access modes.

### 4.3. The required attribute

`required` marks a property as required in contexts supported by Jackson, especially for properties passed into a creator such as a constructor or factory method:

```java
public class PaymentRequest {
    private final String reference;

    @JsonCreator
    public PaymentRequest(
            @JsonProperty(value = "reference", required = true)
            String reference) {
        this.reference = reference;
    }

    public String getReference() {
        return reference;
    }
}
```

Do not treat `required = true` as a complete validation solution for all fields/setters. Enforcement behavior depends on property type, creator, and Jackson version/configuration. For business data, you still need required checks in the validation or use-case layer, such as `@NotBlank`, `@NotNull`, or corresponding logic. Key presence in JSON and value validity are two different requirements.

### 4.4. The index attribute

`index` provides property ordering in formats or writers that support indices:

```java
public class Coordinates {
    @JsonProperty(value = "latitude", index = 1)
    private double latitude;

    @JsonProperty(value = "longitude", index = 2)
    private double longitude;
}
```

Do not design JSON APIs that require clients to depend on key order within an object. According to JSON semantics, an object is a set of name/value pairs; member order should not carry business meaning. If deterministic output ordering is needed for compatibility or textual comparison, use appropriate property ordering configurations and test separately.

### 4.5. The defaultValue attribute

`defaultValue` describes metadata about a default value:

```java
@JsonProperty(value = "locale", defaultValue = "vi-VN")
private String locale;
```

Do not assume that Jackson Databind will automatically assign `"vi-VN"` to the field whenever the `locale` key is missing. This attribute mainly provides metadata for tools or integration layers. If the application needs an actual default value, implement it explicitly in the constructor, factory, setter, builder, or request normalization step.

Example setting a default in the constructor:

```java
public class SearchRequest {
    private String locale;

    public SearchRequest() {
        this.locale = "vi-VN";
    }

    public String getLocale() {
        return locale;
    }

    public void setLocale(String locale) {
        this.locale = locale;
    }
}
```

If JSON explicitly sends `locale` as `null`, the setter may overwrite the default value with `null`. If you want to handle that case as well, define an explicit policy instead of relying solely on the constructor.

## 5. Distinguishing JsonProperty and JsonAlias

`@JsonProperty` specifies the canonical property name that Jackson uses. Meanwhile, `@JsonAlias` declares additional alternative names accepted when reading JSON.

For example, an API previously sent `fullName`, then standardized on `full_name`:

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public class PersonRequest {
    @JsonProperty("full_name")
    @JsonAlias({"fullName", "name"})
    private String fullName;

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }
}
```

Result:

- When reading `{"full_name":"Lan"}`, Jackson assigns it to `fullName`.
- When reading `{"fullName":"Lan"}`, Jackson also recognizes the alias.
- When reading `{"name":"Lan"}`, Jackson can also recognize the second alias.
- When writing the Java object to JSON, the canonical name `full_name` is used.

`@JsonAlias` mainly takes effect in the deserialization direction. It does not cause Jackson to emit all alternative names. This is a useful way to maintain compatibility when an API renames a field while still needing to accept legacy payloads.

If a JSON payload sends multiple aliases simultaneously for the same property, avoid relying on order to decide the final value. The data contract should specify one canonical name and clients should send only one variant. If intentional conflict handling is needed, build validation logic or a dedicated deserializer.

## 6. JsonProperty and naming strategies

Jackson can apply a general naming rule to a class or mapper, such as converting Java names from `camelCase` to `snake_case`. `@JsonProperty` is helpful when a property has a special name or must preserve a fixed contract name.

Example using a naming strategy for an entire class:

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class CustomerProfile {
    private String firstName;
    private String lastName;
    private String phoneNumber;

    // Constructor, getters, and setters.
}
```

With the strategy above, properties are converted according to snake case rules, for example `firstName` becomes `first_name`.

If one field needs a special name, it can be declared explicitly:

```java
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class CustomerProfile {
    private String firstName;

    @JsonProperty("contact")
    private String phoneNumber;
}
```

Here, `firstName` follows the naming strategy and `phoneNumber` uses the explicit name `contact`. A name explicitly declared via `@JsonProperty` is treated as a specified property name; you should not expect the naming strategy to further transform it like an inferred name.

A naming strategy can be applied mapper-wide if all contracts processed by the mapper follow one convention:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.setPropertyNamingStrategy(
    PropertyNamingStrategies.SNAKE_CASE
);
```

Consider the scope before setting a global strategy. If an application integrates with multiple partners using different conventions, use dedicated mappers or DTOs for each contract. Avoid reconfiguring a shared mapper per request.

## 7. JsonProperty with immutable types and builders

For immutable classes, fields are usually `final` and there are no setters. Jackson needs to know how to supply values when instantiating the object.

### 7.1. Constructor annotated with JsonCreator

```java
public final class MoneyAmount {
    private final BigDecimal amount;
    private final String currency;

    @JsonCreator
    public MoneyAmount(
            @JsonProperty("amount") BigDecimal amount,
            @JsonProperty("currency") String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

Constructor parameter names are declared directly, so Jackson does not have to guess parameter names from bytecode or rely on the parameter-names module. `@JsonCreator` indicates that this constructor is the instantiation point when reading JSON.

### 7.2. Record

For simple DTOs, a record is often more concise:

```java
public record ProductResponse(
    @JsonProperty("product_id") long id,
    @JsonProperty("display_name") String name,
    @JsonProperty("unit_price") BigDecimal unitPrice
) {
}
```

Records are suitable when data consists mainly of values and setters are unnecessary. Ensure the Jackson version supports records and configure modules appropriate for component types, such as Java Time if the record contains `Instant` or `LocalDate`.

### 7.3. Builder

If a class uses a builder, Jackson can integrate with the builder via `@JsonDeserialize` and `@JsonPOJOBuilder`:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import com.fasterxml.jackson.databind.annotation.JsonPOJOBuilder;

@JsonDeserialize(builder = ApiSettings.Builder.class)
public class ApiSettings {
    private final String endpoint;
    private final int timeoutSeconds;

    private ApiSettings(Builder builder) {
        this.endpoint = builder.endpoint;
        this.timeoutSeconds = builder.timeoutSeconds;
    }

    public String getEndpoint() {
        return endpoint;
    }

    public int getTimeoutSeconds() {
        return timeoutSeconds;
    }

    @JsonPOJOBuilder(withPrefix = "with")
    public static class Builder {
        private String endpoint;
        private int timeoutSeconds;

        @JsonProperty("service_url")
        public Builder withEndpoint(String endpoint) {
            this.endpoint = endpoint;
            return this;
        }

        @JsonProperty("timeout_seconds")
        public Builder withTimeoutSeconds(int timeoutSeconds) {
            this.timeoutSeconds = timeoutSeconds;
            return this;
        }

        public ApiSettings build() {
            return new ApiSettings(this);
        }
    }
}
```

In the builder, `@JsonProperty` is placed on the value-accepting methods to specify the JSON names. `withPrefix = "with"` tells Jackson how to recognize builder methods. If the builder uses `setX`, `withX`, or another naming pattern, configure the prefix matching the actual builder API.

## 8. Property naming affects API compatibility

JSON names are part of the contract between producer and consumer. Changing a key name can prevent older clients from reading data or cause them to send fields that the new server does not recognize.

Legacy API example:

```json
{
  "customerName": "Lan"
}
```

The new API wants to standardize on:

```json
{
  "customer_name": "Lan"
}
```

You can maintain the ability to read both names during the transition period:

```java
public class CustomerRequest {
    @JsonProperty("customer_name")
    @JsonAlias("customerName")
    private String customerName;

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }
}
```

The server reads both the new and old names, while emitting the canonical name `customer_name` when serializing. This helps clients migrate gradually. Aliases do not replace versioning plans: you still need to track which clients still send the old name, announce deprecation timelines, and remove the alias once the contract allows.

Do not change `@JsonProperty` merely to make Java code look nicer if the JSON name is already a published contract. You can rename the Java field while keeping the JSON name via the annotation to avoid unintended API changes.

## 9. Avoiding conflicts when placing annotations

A JavaBean property can be synthesized by Jackson from a field, getter, and setter. If each member declares a different name or access mode, the result can become unpredictable and depend on visibility configuration or how Jackson merges metadata.

Example to avoid:

```java
public class User {
    @JsonProperty("user_name")
    private String name;

    @JsonProperty("display_name")
    public String getName() {
        return name;
    }

    @JsonProperty("login_name")
    public void setName(String name) {
        this.name = name;
    }
}
```

Here, the same property has three declared names. Do not rely on how Jackson picks or merges declarations to build an API contract.

Choose one canonical name and place the annotation in a consistent location:

```java
public class User {
    @JsonProperty("user_name")
    private String name;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

If a property genuinely requires different reading and writing behavior, express it explicitly using `access`, `@JsonAlias`, separate DTOs, or a dedicated serializer/deserializer. Do not use conflicting annotation names as an implicit way to create two contracts.

## 10. JsonProperty is not a security mechanism

`@JsonProperty(access = WRITE_ONLY)` can prevent Jackson from writing a property to JSON, but it does not replace access control and secure data design. Similarly, `@JsonIgnore` only affects mapping according to configuration; it does not protect data in logs, databases, debuggers, or other output paths.

For sensitive data:

- Use separate request DTOs and response DTOs if the two directions have different fields.
- Do not directly serialize entities containing passwords, tokens, secrets, or internal information.
- Do not log sensitive payloads; mask data according to logging policies.
- Perform authentication and authorization at the appropriate layers.
- Explicitly test that JSON responses do not contain disallowed fields.

Example with separate request and response DTOs:

```java
public record CreateUserRequest(
    String username,
    String password
) {
}

public record UserResponse(
    long id,
    String username
) {
}
```

The request contains the password to create the account; the response does not have that field. This design makes the output contract clear directly from the data type.

## 11. Testing JsonProperty

Test both the read and write directions. Testing only one direction can miss cases where the server accepts the right name but returns the wrong one, or vice versa.

Testing example with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class StudentJsonPropertyTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void deserializesUsingExternalPropertyNames() throws Exception {
        String json = """
            {
              "student_id": 23,
              "full_name": "Lan",
              "is_active": true
            }
            """;

        Student student = mapper.readValue(json, Student.class);

        assertEquals(23L, student.getStudentId());
        assertEquals("Lan", student.getFullName());
        assertTrue(student.isActive());
    }

    @Test
    void serializesUsingExternalPropertyNames() throws Exception {
        Student student = new Student();
        student.setStudentId(23L);
        student.setFullName("Lan");
        student.setActive(true);

        JsonNode json = mapper.readTree(mapper.writeValueAsString(student));

        assertEquals(23L, json.path("student_id").asLong());
        assertEquals("Lan", json.path("full_name").asText());
        assertTrue(json.path("is_active").asBoolean());
        assertTrue(json.get("studentId") == null);
    }
}
```

The two tests verify the contract in both directions. You can add tests for legacy aliases, access modes, missing/null fields, and naming strategies if those cases belong to the API contract.

When comparing JSON, prefer parsing into a `JsonNode` and comparing structure if key order is not a requirement. Verbatim string comparison can cause tests to fail merely due to whitespace or property order even when the JSON content is equivalent.

## 12. Common pitfalls

### JSON keys still use the old name

Common causes are placing the annotation on the wrong property, Jackson recognizing a different accessor, or visibility/naming strategy settings affecting property merging. Inspect the actual emitted JSON and standardize annotation placement.

### Jackson does not recognize an alias name

`@JsonAlias` mainly takes effect when reading JSON. If you want a different output name, you must declare the canonical name with `@JsonProperty`.

### Using required but the field is not validated as expected

`required` has special meaning for creator properties. For regular beans/setters, do not rely on it as general-purpose mandatory validation. Validate input constraints in the validation or use-case layer.

### Using defaultValue but the field remains null

`defaultValue` is metadata, not an automatic default assignment mechanism for all property types. Set defaults using constructors, builders, or a data normalization step.

### Setting access in the wrong direction

Remember to read/write from the JSON perspective: `READ_ONLY` means clients only read the value in JSON responses; `WRITE_ONLY` means clients send the value in JSON requests without receiving it back on serialization.

### Annotations in multiple places causing unpredictable results

Fields, getters, and setters can be merged into one property. Avoid declaring different names on each member; choose one canonical name and a consistent declaration spot.

## 13. Workflow for choosing a JSON name for a property

When designing a DTO or integrating an API, you can follow these steps:

1. Read the JSON contract and identify exact key names, including casing, underscores, and abbreviations.
2. Choose Java property names following internal conventions, usually `camelCase`.
3. Add `@JsonProperty` to link the canonical JSON name with the Java property.
4. If legacy names must be accepted, add `@JsonAlias` for the read direction and keep `@JsonProperty` as the canonical output name.
5. If read/write direction needs restriction, consider `access`; for differing request/response shapes, prefer separate DTOs when it clarifies the contract.
6. If the class is immutable, declare a creator/constructor or use a record and put names on parameters/components.
7. Check interactions with naming strategies, visibility, and class accessors.
8. Write tests for actual input and output JSON; verify there are no unintended keys.
9. When renaming a published key, plan compatibility and alias removal along the API lifecycle.

## 14. Quick reference table

| Need | Suitable Usage |
|---|---|
| Rename JSON relative to Java field | `@JsonProperty("json_name")` |
| Accept both old and new names during deserialization | `@JsonProperty` combined with `@JsonAlias` |
| Allow reading from JSON response only, reject input | `@JsonProperty(access = READ_ONLY)` |
| Accept input only, do not write to JSON | `@JsonProperty(access = WRITE_ONLY)` |
| Instantiate immutable object via constructor | `@JsonCreator` and `@JsonProperty` on parameters |
| Name a record component | `@JsonProperty` on the component |
| Convert names by convention for an entire class | `@JsonNaming` |
| Record required metadata for a creator property | `required = true`, while still running business validation |
| Describe default value metadata | `defaultValue`, while implementing default assignment logic yourself |
| Control order in supported formats | `index`, without using JSON key order as a business rule |

`@JsonProperty` is a key tool for keeping JSON contracts stable while Java models adhere to internal naming conventions. Define one canonical JSON name, declare it consistently, use aliases when compatibility is needed, and test both reading and writing. When request and response contracts differ, separate DTOs usually provide clearer data control than relying solely on annotations on a shared class.

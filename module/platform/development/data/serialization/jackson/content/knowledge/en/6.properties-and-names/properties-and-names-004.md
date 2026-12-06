# Applying Naming Strategies per Class and Across the Mapper

In Java, property names are usually written in `lowerCamelCase`, such as `firstName`, `createdAt`, or `accountId`. A JSON API, on the other hand, might specify names in `snake_case`, `kebab-case`, `PascalCase`, or a custom convention. Having to manually rename every field couples the Java model tightly to one API's format.

Jackson provides **Property Naming Strategies** to convert Java property names to JSON property names according to a uniform rule. You can apply a strategy to an entire `ObjectMapper`, or to a single class using the `@JsonNaming` annotation. This is also used when reading JSON: Jackson maps JSON property names back to the right Java properties according to the corresponding strategy.

The examples in this article use modern Jackson 2.x with the `PropertyNamingStrategies` API (available since Jackson 2.12). If your project uses an older version, check the corresponding API in the Javadoc for that exact version.

## 1. Why do we need a naming strategy?

Suppose a Java model has these properties:

```java
public class UserProfile {
    private String firstName;
    private String lastName;
    private String emailAddress;

    // constructors, getters, and setters
}
```

By default, Jackson usually writes properties keeping their camelCase names:

```json
{
  "firstName": "An",
  "lastName": "Nguyen",
  "emailAddress": "an@example.com"
}
```

An external API might require:

```json
{
  "first_name": "An",
  "last_name": "Nguyen",
  "email_address": "an@example.com"
}
```

The Java model can keep `firstName`, `lastName`, and `emailAddress`. The naming strategy handles mapping names between the two conventions. As a result, names in the source code do not need to change just because an external system uses a different JSON convention.

## 2. Built-in naming strategies

Jackson 2.x provides the `PropertyNamingStrategies` class with several common strategies:

| Strategy | Example from `firstName` | Where commonly seen |
|---|---|---|
| `LOWER_CAMEL_CASE` | `firstName` | Common Java convention; also the default |
| `UPPER_CAMEL_CASE` | `FirstName` | Property names starting with an uppercase letter |
| `SNAKE_CASE` | `first_name` | REST APIs or JSON using underscores |
| `UPPER_SNAKE_CASE` | `FIRST_NAME` | Systems using uppercase constant/field names with underscores |
| `KEBAB_CASE` | `first-name` | JSON or configurations using hyphens |
| `LOWER_CASE` | `firstname` | Convention converting all characters to lowercase without separators |
| `LOWER_DOT_CASE` | `first.name` | Systems using dots as separators |

Conversion examples for several names:

| Java Name | `SNAKE_CASE` | `KEBAB_CASE` | `UPPER_SNAKE_CASE` |
|---|---|---|---|
| `firstName` | `first_name` | `first-name` | `FIRST_NAME` |
| `createdAt` | `created_at` | `created-at` | `CREATED_AT` |
| `accountId` | `account_id` | `account-id` | `ACCOUNT_ID` |

Strategies handle uppercase boundaries and acronyms according to Jackson's rules. For special names such as `URLValue`, `userID`, or names with consecutive acronyms, verify the actual output with your project's exact Jackson version instead of assuming the conversion algorithm.

Not every JSON system accepts every naming style. Choose a convention based on the API contract or schema of the integrated system.

## 3. Applying a strategy to an entire `ObjectMapper`

When most models in an application share a single convention, configuring the naming strategy at the mapper level is the simplest approach.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;

ObjectMapper mapper = new ObjectMapper();
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
```

From this point on, POJOs processed by the mapper will use `snake_case` for properties that do not have an explicit name.

Example model:

```java
public class Customer {
    private String customerName;
    private String phoneNumber;
    private boolean active;

    public Customer() {
    }

    public Customer(String customerName, String phoneNumber, boolean active) {
        this.customerName = customerName;
        this.phoneNumber = phoneNumber;
        this.active = active;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public String getPhoneNumber() {
        return phoneNumber;
    }

    public void setPhoneNumber(String phoneNumber) {
        this.phoneNumber = phoneNumber;
    }

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Writing the object:

```java
Customer customer = new Customer("An Nguyen", "0900000000", true);

String json = mapper.writeValueAsString(customer);
```

The JSON has the corresponding property names:

```json
{
  "customer_name": "An Nguyen",
  "phone_number": "0900000000",
  "active": true
}
```

### 3.1. The naming strategy is also used when reading JSON

Naming strategies do not apply only during serialization. During deserialization, Jackson uses the same rule to map JSON names to Java properties:

```java
String json = """
        {
          "customer_name": "An Nguyen",
          "phone_number": "0900000000",
          "active": true
        }
        """;

Customer restored = mapper.readValue(json, Customer.class);
```

Jackson maps `customer_name` to `customerName`, `phone_number` to `phoneNumber`, and `active` to the corresponding property. Therefore, the same mapper can be used for both reading and writing under the `snake_case` contract.

### 3.2. Configure before sharing the mapper

An `ObjectMapper` can be reused across multiple requests once configuration is complete. The naming strategy is part of serialization/deserialization configuration, so set it up right at initialization:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);

// Share the mapper for general use only after configuration is complete.
```

Do not repeatedly change the naming strategy on a mapper that is being used by multiple threads. If two API groups require different naming conventions, consider creating two pre-configured mappers or applying `@JsonNaming` on each class.

## 4. Applying a strategy to a single class with `@JsonNaming`

When most models use camelCase but one DTO must follow a `snake_case` contract, you do not need to change the whole mapper's configuration. You can annotate the class with `@JsonNaming`:

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class PaymentRequest {
    private String transactionId;
    private String paymentMethod;
    private Long accountId;

    // constructors, getters, and setters
}
```

When serializing, property names are converted to:

```json
{
  "transaction_id": "TX-100",
  "payment_method": "CARD",
  "account_id": 2001
}
```

When deserializing, Jackson also recognizes `transaction_id`, `payment_method`, and `account_id` according to the strategy declared on the class.

`@JsonNaming` requires a strategy class, such as `PropertyNamingStrategies.SnakeCaseStrategy.class`. Distinguish this class from the instance constant `PropertyNamingStrategies.SNAKE_CASE` used when configuring the mapper.

### 4.1. One mapper, multiple conventions per DTO

You can use one default mapper for multiple classes, where only the annotated class uses a custom convention:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

ObjectMapper mapper = new ObjectMapper();

public class InternalUser {
    private String firstName;
    // getters and setters
}

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class ExternalUserRequest {
    private String firstName;
    // getters and setters
}
```

With the default configuration, `InternalUser` has the JSON property `firstName`, while `ExternalUserRequest` has the property `first_name`. This is useful when internal models and DTOs communicating with external systems have different contracts.

If the mapper is also configured globally, the naming strategy declared directly with `@JsonNaming` on a class will be used for that class. Classes without the annotation continue using the global strategy.

## 5. Combining naming strategies with `@JsonProperty`

A naming strategy is suitable when property names can be derived from a general rule. However, sometimes an API specifies a special name that does not follow the overall convention. In that case, use `@JsonProperty` to explicitly declare the external name:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class AccountResponse {
    private String accountName;

    @JsonProperty("account_id")
    private String accountId;

    // getters and setters
}
```

With a mapper using `SNAKE_CASE`, `accountName` is derived as `account_name`; `accountId` has the explicit name `account_id`. The explicit name provided by `@JsonProperty` is used as the JSON name rather than being further transformed by the naming strategy.

The annotation can also be placed on a getter, setter, or field depending on how Jackson detects properties. If multiple members of the same property carry different annotations, ensure they are consistent to prevent Jackson from merging metadata unpredictably.

### 5.1. Accepting multiple input names with `@JsonAlias`

When an API is migrating from an old name to a new name, it may need to accept both names during a compatibility period. `@JsonAlias` declares alternative names accepted during deserialization:

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public class AccountRequest {
    @JsonProperty("account_id")
    @JsonAlias({"accountId", "id"})
    private String accountId;

    public String getAccountId() {
        return accountId;
    }

    public void setAccountId(String accountId) {
        this.accountId = accountId;
    }
}
```

With the configuration above, Jackson accepts `account_id`, `accountId`, or `id` when reading JSON. When serializing, the canonical name written is `account_id`. `@JsonAlias` does not produce multiple output names; it supports reading data compatibly.

## 6. Scope of effect: POJO properties are not all JSON keys

A property naming strategy is designed to rename properties that Jackson discovers on POJOs/beans. It is not a string transformation applied to every key in JSON.

Example with a `Map`:

```java
Map<String, Object> values = Map.of(
        "firstName", "An",
        "custom-key", 10
);

String json = mapper.writeValueAsString(values);
```

Map keys are application-supplied data. A POJO naming strategy does not automatically change `firstName` to `first_name` inside a map. If map keys need standardization, transform them in the data processing layer or use a custom serializer/deserializer for the appropriate map type.

Similarly, a naming strategy does not automatically rename strings appearing inside JSON values, text content, URLs, or keys within a raw JSON tree in general. It only governs property names when Jackson introspects models.

## 7. Distinguishing naming strategies from related mechanisms

Several other mechanisms also affect JSON name recognition, but solve different problems:

| Mechanism | Purpose | Example |
|---|---|---|
| Property naming strategy | Translates property names according to a general rule | `firstName` → `first_name` |
| `@JsonProperty` | Declares an explicit JSON name for one property | `@JsonProperty("account_id")` |
| `@JsonAlias` | Accepts additional alternative names during deserialization | Accepts both `account_id` and `id` |
| `@JsonIgnore` | Ignores a property during JSON processing per configuration/annotation | Neither reads nor writes the marked property |
| `ACCEPT_CASE_INSENSITIVE_PROPERTIES` | Allows case-insensitive property name matching | `first_name` and `FIRST_NAME` can be accepted per configuration |

In particular, a naming strategy is not the same as case-insensitive mode. If an API sends the wrong separator or a property name outside the convention, do not expect `SNAKE_CASE` to automatically accept every variant. Use aliases for specific input names or configure case-insensitivity when the contract allows.

## 8. Creating a custom naming strategy

Built-in strategies cover most common conventions. If your system has a custom rule, Jackson 2.12+ allows creating a strategy by extending `PropertyNamingStrategies.NamingBase` and implementing `translate()`:

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;

public class ApiPrefixNamingStrategy
        extends PropertyNamingStrategies.NamingBase {

    @Override
    public String translate(String propertyName) {
        if (propertyName == null || propertyName.isBlank()) {
            return propertyName;
        }
        return "api_" + propertyName;
    }
}
```

Register for the entire mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.setPropertyNamingStrategy(new ApiPrefixNamingStrategy());
```

Or apply to a single class:

```java
@JsonNaming(ApiPrefixNamingStrategy.class)
public class PartnerRequest {
    private String partnerCode;
    private String requestTime;

    // getters and setters
}
```

The JSON names will be `api_partnerCode` and `api_requestTime` respectively unless overridden by another explicit name. This example is intentionally simple to illustrate the extension point; in practice, a strategy should describe a clear, documented convention tested with representative names.

A custom naming strategy should have these characteristics:

- **Deterministic:** the same input name always yields the same output name.
- **Independent of request state:** avoid holding user data or changing output based on time.
- **Collision-free:** two distinct properties should not be transformed into the same JSON name.
- **Reversible:** if the same strategy is used for deserialization, the output name must map consistently back to the Java property.
- **Tested with acronyms and edge-case names:** such as single-character names, abbreviations, names that already contain separators, and names starting with special characters.

If a rule only applies to one or two properties, `@JsonProperty` is usually clearer and easier to maintain than writing a custom strategy.

## 9. Situations to watch out for

### 9.1. Two properties can collide after transformation

Suppose a model has both `userName` and `user_name`. When applying `SNAKE_CASE`, the names may converge to the same JSON name depending on how Jackson detects properties. This creates a mapping conflict or causes data to be processed unexpectedly.

Avoid designing two Java properties with different names that map to the same JSON name. If two fields genuinely carry different meanings, specify explicit JSON names and verify the class metadata/serialization.

### 9.2. Boolean getters can affect property names

JavaBeans has the `isActive()` getter convention for booleans. Jackson can detect a property from getter/setter/field before applying the naming strategy. If a class has both `isActive()` and `getActive()`, or inconsistent field/getter names, identify the logical property name Jackson sees before concluding the strategy transformed it wrongly.

### 9.3. Inheritance and overlapping property names

When a model inherits fields or getters from a superclass, Jackson aggregates properties visible on the type being serialized/deserialized. Annotations and explicit names on superclasses/subclasses can affect the final metadata. For complex hierarchies, write tests against the concrete type used in the API rather than testing only the superclass in isolation.

### 9.4. Naming strategies do not replace schema validation

Converting `firstName` to `first_name` does not guarantee the JSON conforms to the entire contract. Data types, required fields, nullability, enums, date/time formats, and nested structures still must be validated separately. A naming strategy solves only one part: property names.

## 10. Testing serialization and deserialization

A good test should verify both writing and reading. Example with JUnit 5 and Jackson 2.x:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class NamingStrategyTest {
    @Test
    void usesSnakeCaseForSerializationAndDeserialization() throws Exception {
        ObjectMapper mapper = new ObjectMapper()
                .setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);

        Customer customer = new Customer("An Nguyen", "0900000000", true);

        String json = mapper.writeValueAsString(customer);
        assertTrue(json.contains("\"customer_name\""));
        assertTrue(json.contains("\"phone_number\""));

        Customer restored = mapper.readValue(json, Customer.class);
        assertEquals("An Nguyen", restored.getCustomerName());
        assertEquals("0900000000", restored.getPhoneNumber());
        assertTrue(restored.isActive());
    }
}
```

In the example above, `Customer` is the class with constructor and accessors from Section 3. The test checks the JSON name contract rather than comparing the entire JSON string by field order. This avoids making tests dependent on property order if order is not part of the contract.

With `@JsonNaming`, write a dedicated test proving that a DTO's annotation works correctly when the mapper retains the default naming strategy or has a different global configuration.

## 11. Choosing the right configuration scope

| Context | Suitable Approach |
|---|---|
| Entire API uses `snake_case` | Global configuration on the mapper dedicated to that API |
| Most models stay camelCase, only one DTO uses `snake_case` | `@JsonNaming` on that DTO |
| One property has a special name | `@JsonProperty` |
| Accept multiple legacy names during migration | `@JsonAlias` combined with canonical name |
| Custom naming convention for one partner | Custom naming strategy or explicit annotations, depending on scope |
| Map keys need renaming | Handle keys separately or use a map serializer/deserializer |

In large applications, you can separate mappers by communication boundary: a mapper for the REST API, a mapper for internal files, or a mapper for a partner system. Each mapper should have a clear configuration, be created once, and be reused. This avoids a naming strategy change accidentally affecting other payloads.

## 12. Conclusion

Property naming strategies help Jackson map Java property names to JSON naming conventions and back. Use global configuration when a group of models shares a contract; use `@JsonNaming` when only one class needs a separate convention; use `@JsonProperty` for special names and `@JsonAlias` for alternative input names. Remember that this strategy applies to POJO properties, does not automatically change all `Map` keys, and does not replace schema or API contract validation.

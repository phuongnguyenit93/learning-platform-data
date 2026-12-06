# Distinguishing Mapping Annotations from Actual Validation Constraints

When building an API that consumes JSON, a Java DTO often carries multiple annotations at the same time. Some annotations belong to Jackson and determine how JSON is read or written. Other annotations belong to Jakarta Bean Validation and validate the data after it has been mapped into a Java object.

The two groups of annotations may appear next to each other on the same field, yet they solve two different problems:

- **Mapping annotations:** describe property names, JSON types, formats, conversion behavior, null handling, subtypes, or whether a property participates in serialization/deserialization.
- **Validation constraints:** describe what data is considered valid according to application rules—for example, a string must not be blank, a monetary amount must be positive, an email must match a valid format, or a list must not exceed the allowed element count.

Jackson can read syntactically valid JSON and construct a DTO, yet that object can still violate business rules. Conversely, a seemingly valid value cannot be checked by validation if Jackson failed to map the JSON into Java types beforehand.

Therefore, you must clearly separate the stages: JSON parsing, JSON-to-object mapping, validation checking, and finally business processing.

## 1. Mapping and Validation Answer Different Questions

Suppose an API receives an account creation request:

```json
{
  "display_name": "An Nguyen",
  "email_address": "an@example.com",
  "age": 17
}
```

Jackson needs to know:

- Which Java property does `display_name` map to?
- Does `email_address` correspond to `email` or another name?
- Is `age` a JSON number or string?
- Do dates, enums, or custom types need format conversion?

Those are mapping questions.

The application also needs to know:

- Can the display name be blank?
- Is email properly formatted and required?
- Does the registrant meet the service's minimum age requirement?
- Is the name length within bounds?

Those are validation and business questions.

A DTO can combine both groups:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class CreateAccountRequest {
    @JsonProperty("display_name")
    @NotBlank
    @Size(max = 80)
    private String displayName;

    @JsonProperty("email_address")
    @NotBlank
    @Email
    private String email;

    @Min(18)
    private Integer age;

    // Getters and setters...
}
```

`@JsonProperty` tells Jackson the JSON property name. `@NotBlank`, `@Size`, `@Email`, and `@Min` are validation constraints. The fact that Jackson assigns a value to a field does not mean those constraints have been checked.

## 2. Common Jackson Annotations in the Mapping Group

The annotations below control how Jackson reads or writes JSON. They do not automatically replace Bean Validation.

| Annotation | Primary Role | Example |
| --- | --- | --- |
| `@JsonProperty` | Sets the JSON name or marks a property as participating in mapping | Java `displayName` ↔ JSON `display_name` |
| `@JsonAlias` | Accepts alternative names during deserialization | Accepts `email`, `email_address`, or `mail` |
| `@JsonIgnore` | Excludes a property from mapping per annotation config | Do not read/write an internal field |
| `@JsonInclude` | Controls when a property is written to JSON | Omit null or empty values when serializing |
| `@JsonFormat` | Specifies how certain types are represented or read | Date-time format or numeric shape |
| `@JsonCreator` | Designates constructor/factory used to create objects | Construct an immutable DTO from JSON |
| `@JsonSetter` | Customizes property assignment, including null handling | Reject explicit JSON null |
| `@JsonDeserialize` | Selects a deserializer or input conversion | Read a custom type |
| `@JsonSerialize` | Selects an output serializer | Write value in a custom wire format |
| `@JsonTypeInfo` | Configures subtype metadata for polymorphism | Discriminator `kind` |

For example, `@JsonFormat` can require a date to be parsed according to a specific pattern. If the string cannot be parsed, Jackson reports a mapping/format error. That is not the same as a business constraint like "the booking date must be in the future". The format pattern determines whether a string can be converted into a date type; validation determines whether the converted date is acceptable.

## 3. @JsonProperty Does Not Mean Data Is Required or Valid

`@JsonProperty` is commonly used to set the property name in JSON:

```java
public class CustomerRequest {
    @JsonProperty("customer_name")
    private String name;
}
```

Jackson uses the name `customer_name` when reading/writing according to appropriate settings. This annotation does not guarantee:

- That the property must appear in JSON.
- That the value is non-null.
- That the string is not empty or whitespace-only.
- That the value satisfies business rules.

If you need to require a value after mapping, use an appropriate validation constraint:

```java
@JsonProperty("customer_name")
@NotBlank
private String name;
```

Even when a property has `@NotBlank`, validation only runs when the application actually invokes Bean Validation—for example via `@Valid` in Spring MVC or `Validator.validate()` in Java code. Calling `ObjectMapper.readValue()` alone does not automatically run all constraints on the DTO.

### 3.1. @JsonProperty's required attribute has limited scope

`@JsonProperty(required = true)` is often misunderstood as a general-purpose required validation:

```java
@JsonProperty(value = "customer_name", required = true)
private String name;
```

Jackson's `required` attribute primarily applies to creator properties—such as constructor or factory method parameters used by Jackson to instantiate an object. It is not a general validation mechanism that guarantees every regular field/getter/setter is always present and non-null.

If the contract requires a mandatory value, use Bean Validation such as `@NotNull` or `@NotBlank` and ensure validation is triggered. If you need to distinguish a missing property from a property with JSON null during deserialization itself, use creator/null handling suited to the contract and test both cases.

## 4. @JsonAlias Is Only an Alternative Input Name

`@JsonAlias` allows Jackson to accept multiple JSON names for the same property during deserialization:

```java
public class CustomerRequest {
    @JsonProperty("email_address")
    @JsonAlias({"email", "mail"})
    @NotBlank
    @Email
    private String email;
}
```

The following payloads can map to the same `email` property:

```json
{"email_address":"an@example.com"}
```

```json
{"email":"an@example.com"}
```

```json
{"mail":"an@example.com"}
```

Aliases apply mainly to the read direction. When serializing, the primary property name configured for the property is used. `@JsonAlias` does not validate email content and does not make the property required.

This is a way to support backward compatibility when an API renames a field. Validation still applies to the Java property after Jackson has assigned the value, regardless of which alias the input used.

## 5. @JsonIgnore and @JsonInclude Are Not Constraints

`@JsonIgnore` controls whether a property participates in mapping:

```java
@JsonIgnore
private String internalToken;
```

It does not mean the value of `internalToken` is valid or invalid. When a field is ignored, Jackson skips reading or writing it according to the annotation configuration; Bean Validation does not turn `@JsonIgnore` into a data validation rule.

`@JsonInclude` controls property serialization, for example:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
private String middleName;
```

If `middleName` is null, the property may be omitted from the JSON output. This does not mean null is forbidden on JSON input. Inclusion is an output policy; a constraint like `@NotNull` is an object validation policy.

A DTO can have `@JsonInclude(NON_NULL)` and still accept null on input unless other validation or null handling is configured. The two behaviors must be designed separately.

## 6. @JsonFormat Checks Parseability, Not Business Rules

Example date property:

```java
public class BookingRequest {
    @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "yyyy-MM-dd")
    private LocalDate bookingDate;
}
```

`@JsonFormat` tells Jackson how to read/write the date value according to a pattern. A malformed string like `"31/12/2026"` may fail to parse against `yyyy-MM-dd`.

However, a date that parses successfully such as `"2020-01-01"` can still be invalid if business rules require the booking date to be in the present or future. A constraint like `@FutureOrPresent` expresses that condition:

```java
@JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "yyyy-MM-dd")
@FutureOrPresent
private LocalDate bookingDate;
```

The two annotations perform different jobs: Jackson converts the string into `LocalDate`; Bean Validation compares the converted date against the current time.

## 7. @JsonSetter nulls and the Difference Between Missing and Null

A property can be in three distinct states:

```json
{}
```

The property is absent.

```json
{"name": null}
```

The property is present with JSON null.

```json
{"name": ""}
```

The property is present with an empty string.

`@JsonSetter` can configure how explicit null is handled:

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class CreateUserRequest {
    @JsonSetter(nulls = Nulls.FAIL)
    private String name;
}
```

With this configuration, when JSON explicitly sends `"name": null`, Jackson rejects it during deserialization. But if JSON omits `name` completely, the setter may not be called and the property may retain its default or initial value. Hence, `Nulls.FAIL` does not replace checking that a required property is present.

Common `Nulls` options:

| Value | General Meaning |
| --- | --- |
| `SET` | Assigns null per normal behavior |
| `SKIP` | Skips assignment when input is null |
| `FAIL` | Throws an error on explicit null |
| `AS_EMPTY` | Uses the empty value provided by the deserializer |
| `DEFAULT` | Uses the default policy at property/configuration level |

Null handling is part of mapping. Validation like `@NotNull` checks the Java value after the object has been constructed. Depending on your goal, you can use both: `Nulls.FAIL` to reject explicit null early, and `@NotNull` to guard the object across all other creation paths.

## 8. Jackson Coercion Is Also Not Business Validation

Jackson can convert certain JSON types into Java types according to coercion rules or `CoercionConfig`. For example, some configurations allow reading numeric strings as integers or treating empty strings as null/empty values.

Suppose:

```json
{"quantity":"12"}
```

If coercion allows it, Jackson can map the string `"12"` to `int` or `Integer`. That only indicates the data is convertible under the mapper policy; it does not ensure quantity is greater than 0 or within warehouse stock limits.

Business constraints must be declared separately:

```java
@Positive
@Max(1000)
private Integer quantity;
```

If the contract requires a JSON number and does not accept strings, configure stricter coercion or use an appropriate type/deserialization policy. Validation will not necessarily detect the difference between number `12` and string `"12"` after Jackson has coerced both into the same `Integer`.

This is why the contract needs clear decisions at both layers:

- Jackson mapping specifies which JSON shapes are accepted and converted into Java types.
- Validation specifies which Java values are allowed to proceed into business logic.

## 9. What Is Jakarta Bean Validation?

Jakarta Bean Validation defines a standard API for declaring and executing constraints on Java objects. Annotations are typically imported from `jakarta.validation.constraints`.

Common constraints:

| Constraint | Meaning |
| --- | --- |
| `@NotNull` | Java value must not be null |
| `@NotBlank` | String must be non-null and have at least one non-whitespace character |
| `@NotEmpty` | String/collection/map/array must not be null or empty |
| `@Size(min, max)` | String length or container element count bounds |
| `@Min` / `@Max` | Integer lower/upper bounds |
| `@DecimalMin` / `@DecimalMax` | Decimal lower/upper bounds |
| `@Positive` / `@PositiveOrZero` | Number must be positive or non-negative |
| `@Negative` / `@NegativeOrZero` | Number must be negative or non-positive |
| `@Email` | Checks string against the provider's email rules |
| `@Pattern` | String must match a regular expression |
| `@Past` / `@PastOrPresent` | Date/instant must be in the past or no later than present |
| `@Future` / `@FutureOrPresent` | Date/instant must be in the future or no earlier than present |
| `@AssertTrue` / `@AssertFalse` | Boolean value must be true/false per constraint |

Each constraint has its own semantics. For instance, `@Email` does not replace `@NotBlank`: many providers treat null or an empty string as valid for `@Email` because requiring a value is the job of another constraint. If an email must both be provided and well-formed, combine `@NotBlank` and `@Email`.

## 10. Example DTO Combining Mapping and Validation

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class CreateAccountRequest {
    @JsonProperty("display_name")
    @NotBlank(message = "Display name must not be blank")
    @Size(max = 80, message = "Display name must not exceed 80 characters")
    private String displayName;

    @JsonProperty("email_address")
    @JsonAlias("email")
    @NotBlank(message = "Email is required")
    @Email(message = "Email format is invalid")
    private String email;

    @JsonProperty("age")
    @NotNull(message = "Age is required")
    @Min(value = 18, message = "Age must be at least 18")
    private Integer age;

    // Getters and setters...
}
```

The Jackson annotations specify how JSON is mapped:

- `display_name` binds to `displayName`.
- `email_address` is the primary name, with `email` as a read alias.
- `age` maps to an integer property.

The constraints specify whether the post-mapping data is valid:

- Name must not be null, empty, or whitespace-only.
- Name must not exceed 80 characters.
- Email must be present and well-formed.
- Age must be provided and at least 18.

If JSON cannot be parsed into the Java type, an error occurs before validation. If JSON parses and binds into the object with `age = 16`, validation reports a `@Min` violation.

## 11. @Valid for Validating Nested Objects

Constraints on a child DTO are not evaluated automatically merely because a parent object has that property. You need cascade validation with `@Valid`:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

public class CreateOrderRequest {
    @NotNull
    @Valid
    private CustomerRequest customer;

    @NotNull
    @Valid
    private AddressRequest shippingAddress;
}
```

Child DTO:

```java
public class CustomerRequest {
    @NotBlank
    private String name;

    @NotBlank
    @Email
    private String email;
}
```

When the validator checks `CreateOrderRequest`, `@Valid` tells it to descend into `CustomerRequest` and `AddressRequest` to validate their internal constraints.

For collections, you can combine container element validation:

```java
public class CreateOrderRequest {
    @NotEmpty
    private List<@NotNull @Valid OrderLineRequest> lines;
}
```

Here:

- `@NotEmpty` requires the list to have at least one element.
- `@NotNull` on the type argument requires each element to be non-null.
- `@Valid` cascades into each `OrderLineRequest`.

Without `@Valid`, constraints inside child DTOs may not be checked when only the parent object is validated.

## 12. Invoking Bean Validation Directly in Java

Bean Validation does not depend on Jackson. An application can construct an object via constructor, builder, database mapper, or test and invoke the validator directly.

Example:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import jakarta.validation.ConstraintViolation;

import java.util.Set;

try (ValidatorFactory factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();

    CreateAccountRequest request = new CreateAccountRequest();
    request.setDisplayName("   ");
    request.setEmail("not-an-email");
    request.setAge(16);

    Set<ConstraintViolation<CreateAccountRequest>> violations =
            validator.validate(request);

    for (ConstraintViolation<CreateAccountRequest> violation : violations) {
        System.out.printf(
                "%s: %s%n",
                violation.getPropertyPath(),
                violation.getMessage()
        );
    }
}
```

`Validator.validate()` returns a set of `ConstraintViolation` objects. If the set is empty, the object violates no constraints active in the current validation group. If non-empty, each violation holds the property path, message, invalid value, and constraint descriptor.

To execute validation, the application needs a Bean Validation provider on the classpath. Adding only the annotation API without a provider implementation can cause `ValidatorFactory` creation to fail.

## 13. Validation in Spring MVC After Jackson Deserialization

In Spring MVC, a JSON request body typically flows through these steps:

```text
HTTP request body
       │
       ▼
HttpMessageConverter (Jackson)
       │ parse + deserialize
       ▼
CreateAccountRequest
       │
       ▼
@Valid / Bean Validation
       │
       ├── Constraint violations → return validation error
       │
       └── Valid → invoke controller/service
```

The controller can declare:

```java
@PostMapping("/accounts")
public ResponseEntity<Void> create(
        @Valid @RequestBody CreateAccountRequest request
) {
    accountService.create(request);
    return ResponseEntity.noContent().build();
}
```

Spring uses the message converter to deserialize the JSON first. Once the object is created, `@Valid` triggers Bean Validation on the request object. If constraints are violated, Spring MVC normally throws `MethodArgumentNotValidException` and returns a validation error response according to application configuration.

If the JSON is syntactically invalid or fails to map to the DTO, the error occurs during message conversion before validation can run. In Spring, body-reading failures are usually represented by `HttpMessageNotReadableException` with an underlying Jackson cause.

### 13.1. Validation dependencies in Spring Boot

With Spring Boot, you need the validation starter matching your application version, for example:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-validation")
}
```

Spring Boot 3 uses the `jakarta.validation.*` namespace; older Spring Boot 2 projects typically use `javax.validation.*`. Do not mix annotation APIs from both namespaces in the same application if the dependency stack does not support them.

`@Valid` is the standard Jakarta Bean Validation annotation used for cascading. `@Validated` is a Spring annotation typically used when validation groups or Spring-style method validation are needed. For a simple request DTO, `@Valid` on `@RequestBody` is usually sufficient.

## 14. Differences Between @Valid and @Validated

| Annotation | Origin | Common Role |
| --- | --- | --- |
| `@Valid` | Jakarta Validation | Triggers cascade validation on nested objects/fields; works in many integrations such as Spring MVC |
| `@Validated` | Spring Framework | Triggers validation in Spring and supports specifying validation groups; commonly used on beans/services or methods |

Example using groups:

```java
public interface CreateGroup {}
public interface UpdateGroup {}

public class UserRequest {
    @NotBlank(groups = CreateGroup.class)
    private String username;
}
```

Controllers or services can use Spring-supported mechanisms to select the appropriate group. If you use only `@Valid` without configuring another group, validation typically runs with the `Default` group.

Validation groups are useful when the same DTO has different rules for create and update. However, if the rules differ too much, separate DTOs per use case are usually easier to understand.

## 15. Distinguishing Missing, Null, Empty, and Blank Properties in Validation

The following states are not identical:

| Java Value After Mapping | `@NotNull` | `@NotEmpty` | `@NotBlank` |
| --- | --- | --- | --- |
| `null` | Violated | Violated | Violated |
| `""` | Valid | Violated | Violated |
| `"   "` | Valid | Valid per standard length check | Violated |
| `"An"` | Valid | Valid | Valid |

`@NotEmpty` checks non-null and size greater than 0; a whitespace-only string still has length greater than 0. `@NotBlank` is for strings and requires at least one non-whitespace character.

A missing property in JSON is not a distinct Java value after the object has been constructed. If a DTO field is not assigned, it usually retains its default value:

- Reference types are typically `null` if uninitialized.
- Primitive `int` defaults to `0`.
- Primitive `boolean` defaults to `false`.

Therefore, `@NotNull` on `Integer` can detect a missing field after mapping because its value is null; `@NotNull` on primitive `int` cannot distinguish a missing field from `0`. When you need to distinguish them, use wrapper types (`Integer`, `Boolean`) or appropriate creator/property-presence handling.

## 16. @NotNull Is Not Equivalent to @JsonSetter(nulls = FAIL)

These two annotations differ in timing and scope:

```java
@JsonSetter(nulls = Nulls.FAIL)
@NotNull
private String reference;
```

- `@JsonSetter(nulls = FAIL)` rejects explicit JSON null while Jackson is deserializing the property.
- `@NotNull` checks the Java value after the object has been constructed and Bean Validation runs.

If a field is missing, `@JsonSetter(nulls = FAIL)` is not necessarily triggered because the setter receives no explicit null. `@NotNull` can catch a remaining null value when the validator checks the object.

Combining both can be useful if you want null errors caught early during mapping while still protecting the object when constructed from other sources. If you only need to validate a DTO after deserialization, Bean Validation may be enough.

## 17. Class-Level Constraints and Multi-Field Business Rules

Not every rule belongs to a single field. For example, `startDate` must precede `endDate`, or at least one of `phone` and `email` must be provided.

You can use a class-level constraint with a custom annotation or suitable standard constraints.

Conceptual example for start/end dates:

```java
@ValidDateRange
public class BookingRequest {
    private LocalDate startDate;
    private LocalDate endDate;
}
```

`@ValidDateRange` is an application-defined constraint whose `ConstraintValidator` checks the relationship between the two fields. This is business/data validation; Jackson only needs to map each date string into `LocalDate` according to the defined format.

Do not try to encode cross-field rules by piling mapping annotations onto individual fields. Mapping focuses on turning JSON into a model; validation checks the consistency of that model.

## 18. Validation Does Not Replace Security and Business Authorization Checks

Passing Bean Validation does not mean the request is authorized to perform the action. For example:

- `@Positive` verifies that an amount is greater than 0, not that the user has permission to pay that amount.
- `@Size(max = 100)` bounds string length, not SQL injection if code builds unsafe queries.
- `@Email` checks address syntax, not that the mailbox exists or the sender owns it.
- `@Pattern` confirms a string matches a regex, not authorization.

After mapping and validation, the application still must perform domain checks, authorization, uniqueness checks, current-state checks, and rules depending on databases or services.

## 19. Processing Order and Error Classification

A JSON request typically goes through these stages:

| Stage | Component | Error Example |
| --- | --- | --- |
| 1. Read bytes and parse JSON | Jackson Core | JSON missing a brace, comma, or quote |
| 2. Map JSON into DTO | Jackson Databind | Token mismatches type, unparseable date, invalid creator |
| 3. Object validation | Jakarta Bean Validation | `@NotBlank`, `@Min`, `@Email` violated |
| 4. Domain checks | Service/domain model | End date before start date, account already exists |
| 5. Authorization | Security/application | User lacks permission for the operation |
| 6. Persist and business execution | Repository/service | Unique constraint violation, concurrent state change |

Do not lump every error into "invalid JSON". JSON can be syntactically valid yet fail type mapping; an object can map cleanly yet violate constraints; an object can pass validation yet still be disallowed by domain rules or authorization.

## 20. Suggested Error Handling in APIs

In Spring MVC, you can classify errors by exception:

- `HttpMessageNotReadableException`: the body could not be read/deserialized, usually due to JSON syntax, token shape, or mapping format.
- `MethodArgumentNotValidException`: the DTO was bound, but constraint violations occurred when `@Valid` ran.
- Dedicated domain exceptions: data passed basic validation but violated business rules.

API responses should tell the client which field failed and why, while avoiding stack traces or internal details. Example validation error structure:

```json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "message": "Email format is invalid"
    },
    {
      "field": "age",
      "message": "Age must be at least 18"
    }
  ]
}
```

Mapping errors can use a different code, such as `INVALID_REQUEST_FORMAT`, because the client needs to know the JSON could not be read into the request model. Separating error codes helps frontends, API consumers, and operational logs pinpoint the exact stage where the failure occurred.

## 21. Testing Mapping and Validation Separately

You should test the two responsibilities independently.

### 21.1. Testing mapping

```java
ObjectMapper mapper = new ObjectMapper();

CreateAccountRequest request = mapper.readValue(
        """
        {
          "display_name": "An Nguyen",
          "email": "an@example.com",
          "age": 20
        }
        """,
        CreateAccountRequest.class
);

assertEquals("An Nguyen", request.getDisplayName());
assertEquals("an@example.com", request.getEmail());
assertEquals(20, request.getAge());
```

This test confirms property names and aliases map correctly. It does not prove that constraints were run.

### 21.2. Testing validation

```java
Validator validator = Validation.buildDefaultValidatorFactory().getValidator();

CreateAccountRequest request = new CreateAccountRequest();
request.setDisplayName("   ");
request.setEmail("not-an-email");
request.setAge(16);

Set<ConstraintViolation<CreateAccountRequest>> violations =
        validator.validate(request);

assertFalse(violations.isEmpty());
```

This test confirms constraints are enforced on the Java object. It does not test JSON names or coercion.

### 21.3. Integration testing both stages

An integration test can deserialize JSON into a DTO and then call the validator, mirroring the HTTP pipeline. Include cases for:

- Well-structured JSON with valid data.
- Well-structured JSON with data violating constraints.
- Syntactically invalid JSON.
- Syntactically valid JSON with tokens mismatching Java types.
- Missing properties.
- Explicit null properties.
- Empty strings and whitespace-only strings.
- Legacy aliases and new property names.

Separating mapping tests and validation tests helps identify which layer is broken when a test fails.

## 22. Choosing Annotations by Purpose

| Requirement | Appropriate Tool |
| --- | --- |
| Rename a JSON field | `@JsonProperty` |
| Accept a legacy name when reading | `@JsonAlias` |
| Exclude a property from JSON mapping | `@JsonIgnore` |
| Omit null/empty when serializing | `@JsonInclude` |
| Parse dates by pattern | `@JsonFormat` |
| Reject explicit null on property assignment | `@JsonSetter(nulls = Nulls.FAIL)` |
| Require a non-null Java value | `@NotNull` |
| Require string with non-whitespace characters | `@NotBlank` |
| Limit string length or element count | `@Size` |
| Validate email | `@Email` |
| Validate positive number | `@Positive` |
| Validate future date | `@Future` |
| Validate child object | `@Valid` |
| Validate relationship across multiple fields | Class-level custom constraint or domain validation |

If an annotation does not express the exact question the application needs to answer, you may be using it at the wrong layer.

## 23. Key Takeaways

- Jackson mapping annotations determine how JSON is parsed, renamed, converted, and written; they do not automatically run Bean Validation.
- `@JsonProperty` sets a property's name; it is not a general required or non-null constraint.
- `@JsonProperty(required = true)` applies primarily to creator properties; it does not replace `@NotNull`/`@NotBlank` for normal DTOs.
- `@JsonAlias` accepts alternative input names; validation still checks the same Java property after mapping.
- `@JsonInclude` controls output; it does not forbid null on input.
- `@JsonFormat` defines conversion/representation; constraints like `@FutureOrPresent` validate the parsed date value.
- `@JsonSetter(nulls = FAIL)` handles explicit JSON null during mapping; it does not automatically catch every missing property.
- Bean Validation uses `@NotNull`, `@NotBlank`, `@Size`, `@Min`, `@Email`, and other constraints to validate Java objects.
- `@Valid` cascades validation into nested objects/collections; without it, child DTO constraints may not run when validating the parent.
- Spring MVC usually deserializes the request body first and then triggers validation via `@Valid`.
- JSON syntax/mapping errors differ from validation errors and from domain/authorization errors.
- Test mapping and validation separately, then add integration tests for the complete request pipeline.

When designing data contracts, use Jackson annotations to describe how JSON becomes a Java object and use Bean Validation to describe which objects are accepted. Separating these two responsibilities helps an API clearly handle syntax errors, type mismatches, missing data, and business rule violations.

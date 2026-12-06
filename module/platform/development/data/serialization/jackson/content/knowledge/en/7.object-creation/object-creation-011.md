# Distinguishing Object Creation Capability from Data Validity

When Jackson reads JSON into a Java object, successfully constructing the object only proves the data passed one part of the mapping process. It does not prove the data satisfies application requirements. An object can be created successfully yet still lack a name, hold a malformed email, have a negative quantity, or violate business rules.

Two responsibilities must be distinguished:

- **Object creation and data binding**: Jackson parses JSON, resolves the target type, instantiates the object, and populates properties.
- **Validation**: the application checks whether the created object satisfies data and business constraints.

Jackson focuses on converting JSON structure into Java structure. Jakarta Bean Validation provides a mechanism to declare and enforce constraints on objects. Constructors, factory methods, and domain models can also guard invariants the application forbids breaking.

## 1. A Successfully Created Object Is Not Necessarily Valid

Suppose an API receives an account creation request. The following JSON is syntactically valid and can map into a Java class:

~~~json
{
  "username": "",
  "email": "not-an-email",
  "age": -5
}
~~~

If the class has matching constructors and properties, Jackson can instantiate an object from this data. Yet under typical requirements:

- Username must not be blank.
- Email must follow a valid format.
- Age must be greater than or equal to 18.

The object was created, but its data violates the contract.

Processing should be viewed in stages:

~~~mermaid
flowchart TD
    A[JSON text or bytes] --> B[Parse JSON]
    B -->|Valid syntax| C[Jackson data binding]
    B -->|Invalid syntax| X[Parse error]
    C -->|Object created and mapped| D[Java object]
    C -->|Wrong type or cannot construct| Y[Mapping / creation error]
    D --> E[Bean Validation]
    E -->|Constraints violated| Z[Validation error]
    E -->|Constraints satisfied| F[Check business rules]
    F -->|Valid| G[Execute use case]
    F -->|Business invariant violated| H[Business error]
~~~

Four questions can be separated:

1. Is the JSON syntactically valid?
2. Can the JSON values map to the target Java types?
3. Does the constructed object satisfy data constraints?
4. Is the data valid in the current business context?

Each question belongs to a different processing layer. Do not treat `ObjectMapper` returning an object as proof that all four questions have been answered.

## 2. Jackson Is Responsible for Object Creation and Mapping

### 2.1. Creating JavaBeans with Constructor and Setters

A typical JavaBean has a no-arg constructor, fields, and setters:

~~~java
public class CreateAccountRequest {

    private String username;
    private String email;
    private Integer age;

    public CreateAccountRequest() {
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }
}
~~~

With this class, Jackson typically performs these steps:

1. Parse JSON into a token stream.
2. Determine the target type as CreateAccountRequest.
3. Instantiate using the no-arg constructor.
4. Locate properties corresponding to JSON keys.
5. Convert values to Java types.
6. Invoke setters or assign fields per metadata and configuration.
7. Return the mapped instance.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = """
        {
          "username": "an",
          "email": "an@example.com",
          "age": 25
        }
        """;

CreateAccountRequest request =
        mapper.readValue(json, CreateAccountRequest.class);
~~~

At this point, Jackson has finished instantiating the object and mapping data. Jackson does not infer that username must have at least three characters or age must exceed 18 unless the application supplies such rules.

### 2.2. Creating via Constructor or Factory Method

Immutable classes may have no setters. The application passes data into a constructor to instantiate the object:

~~~java
public class Money {

    private final String currency;
    private final long amount;

    @JsonCreator
    public Money(
            @JsonProperty("currency") String currency,
            @JsonProperty("amount") long amount) {
        this.currency = currency;
        this.amount = amount;
    }

    public String getCurrency() {
        return currency;
    }

    public long getAmount() {
        return amount;
    }
}
~~~

Here, Jackson uses the designated creator to construct the object. JSON values are converted into constructor arguments before the complete instance is returned.

A constructor can validate some invariants at creation time:

~~~java
public Money(String currency, long amount) {
    if (currency == null || currency.isBlank()) {
        throw new IllegalArgumentException("Currency is required");
    }
    if (amount < 0) {
        throw new IllegalArgumentException("Amount cannot be negative");
    }

    this.currency = currency;
    this.amount = amount;
}
~~~

If the constructor rejects the data, Jackson cannot complete instantiation and the error may be wrapped in a mapping exception. This is validation performed by the model itself, not automatic Bean Validation.

Constructors are well suited for guarding essential object invariants. However, do not put all request format rules, localized error messages, or database checks inside constructors. Those responsibilities belong in the validation layer or application/domain services.

### 2.3. Creating Records

Records are a concise choice for data-carrying DTOs:

~~~java
public record AccountRequest(
        String username,
        String email,
        Integer age
) {
}
~~~

Modern Jackson versions support records. Jackson maps data to the record's canonical constructor. Records have no setters; once constructed, components cannot be reassigned like ordinary JavaBean properties.

Records can also carry validation annotations:

~~~java
public record AccountRequest(
        @NotBlank String username,
        @NotBlank @Email String email,
        @NotNull @Min(18) Integer age
) {
}
~~~

These annotations describe constraints. Jackson successfully creating the record still does not mean constraints were executed. The application must invoke a Validator or let the framework trigger validation via the appropriate mechanism.

Support for records and annotations depends on Java, Jackson, and Bean Validation provider versions. Verify the actual versions used in your project.

## 3. What Does Jackson Check During Mapping?

Jackson can reject data when it cannot parse or convert according to the target type. These are checks supporting parsing and data binding.

### 3.1. Checking JSON Syntax

Malformed JSON cannot be parsed:

~~~json
{
  "username": "an",
  "age": 25,
}
~~~

A trailing comma at the end of an object is not standard JSON syntax. The parser can throw an error before Jackson constructs any object.

### 3.2. Checking Type Mapping Compatibility

Suppose Java declares:

~~~java
private int age;
~~~

Yet JSON sends an object:

~~~json
{
  "age": {
    "value": 25
  }
}
~~~

Jackson cannot map that object structure to an int under normal rules and throws a mapping error.

Similarly, unrecognized enum values, mismatched nested structures, or unsuitable creators can cause mapping to fail.

### 3.3. Unrecognized Properties

JSON may contain a property not present on the target class:

~~~json
{
  "username": "an",
  "department": "Engineering"
}
~~~

In standard Jackson Databind defaults, DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES is enabled. Unknown properties then cause reading to fail. If disabled or if the class uses JsonIgnoreProperties(ignoreUnknown = true), Jackson ignores the property.

This is a structural mapping policy. It does not check whether username itself is valid.

### 3.4. Required Values in Creators

Jackson has features for properties passed into creators, such as FAIL_ON_MISSING_CREATOR_PROPERTIES and FAIL_ON_NULL_CREATOR_PROPERTIES in supported versions. JsonProperty(required = true) also plays a role for creator properties.

These mechanisms help control missing or null data during object creation. However, they do not replace general validation:

- They do not check whether username matches a format.
- They do not check whether email is valid.
- They do not check whether age falls within business bounds.
- They do not check whether two fields are mutually consistent.

Therefore, distinguish **conditions for Jackson to create an object** from **conditions for the application to accept the object**.

## 4. Jakarta Bean Validation Checks Constraints on Objects

Jakarta Bean Validation is a specification for declaring and enforcing data constraints via annotations. An implementation such as Hibernate Validator evaluates those constraints.

Common annotations:

| Annotation | Meaning |
|---|---|
| @NotNull | Value must not be null |
| @NotBlank | String must be non-null and contain at least one non-whitespace character |
| @NotEmpty | String, collection, map, or array must not be empty for supported types |
| @Size(min, max) | Constrains size or length |
| @Min(value) | Numeric value must be greater than or equal to threshold |
| @Max(value) | Numeric value must be less than or equal to threshold |
| @Positive | Numeric value must be positive |
| @Email | Validates email format according to provider rules |
| @Pattern | String value must match a regular expression |
| @Valid | Triggers recursive validation on nested objects when validator runs |

These annotations only declare constraints. To enforce them, something must invoke validation.

### 4.1. Declaring Constraints on DTOs

Account creation request example:

~~~java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class CreateAccountRequest {

    @NotBlank
    @Size(min = 3, max = 30)
    private String username;

    @NotBlank
    @Email
    private String email;

    @NotNull
    @Min(18)
    private Integer age;

    public CreateAccountRequest() {
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }
}
~~~

The constraints express the data contract:

- username must not be null, empty, or whitespace-only; length from 3 to 30.
- email must have content and pass email format validation.
- age must have a value and be at least 18.

Choose Integer rather than int for age so validation can detect null. With int, a missing property keeps default 0; Min(18) would still flag it as failing, yet the application loses the ability to distinguish null from 0.

### 4.2. Calling Validator in Standalone Java

In applications without Spring, you can invoke Jakarta Bean Validation directly:

~~~java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;

import java.util.Set;

public class AccountValidationDemo {

    public static void main(String[] args) {
        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {

            Validator validator = factory.getValidator();

            CreateAccountRequest request = new CreateAccountRequest();
            request.setUsername("");
            request.setEmail("not-an-email");
            request.setAge(15);

            Set<ConstraintViolation<CreateAccountRequest>> violations =
                    validator.validate(request);

            if (!violations.isEmpty()) {
                for (ConstraintViolation<CreateAccountRequest> violation
                        : violations) {
                    System.out.println(
                            violation.getPropertyPath() + ": "
                                    + violation.getMessage()
                    );
                }
                return;
            }

            System.out.println("Request is valid");
        }
    }
}
~~~

Calling validator.validate(request) is when constraints are actually evaluated. Merely creating an annotated object does not run validation.

Each ConstraintViolation provides property path, invalid value, message, and constraint metadata. The application can format violations into a consistent API error payload.

Running this example requires the Jakarta Validation API and a compatible implementation such as Hibernate Validator. Adding only the API dependency without a provider is not enough to build a default validator.

### 4.3. Distinguishing @NotNull and @NotBlank

The two constraints have different meanings:

~~~java
@NotNull
private String displayName;
~~~

@NotNull only requires the value not to be null. Empty strings and whitespace-only strings pass this constraint.

~~~java
@NotBlank
private String username;
~~~

@NotBlank requires a non-null string with at least one non-whitespace character. For username fields, NotBlank is usually closer to the intended meaning than NotNull.

Similarly, Size(min = 3) checks length but does not replace NotBlank. A string of three spaces satisfies the length check while still not being a valid username. Combine constraints when the contract requires both.

## 5. Validating Nested Objects

A DTO can contain other objects:

~~~java
public class CreateOrderRequest {

    @NotBlank
    private String orderId;

    @NotNull
    @Valid
    private CustomerInfo customer;

    @NotEmpty
    @Valid
    private List<OrderLineRequest> lines;

    // Constructor, getters, and setters.
}
~~~

@Valid signals that when the validator checks CreateOrderRequest, it should also validate nested objects. Without @Valid, the validator only checks top-level properties on the parent object without descending into inner attributes.

Example:

~~~java
public class CustomerInfo {

    @NotBlank
    private String name;

    @Email
    @NotBlank
    private String email;

    // Constructor, getters, and setters.
}
~~~

~~~java
public class OrderLineRequest {

    @NotBlank
    private String productCode;

    @Min(1)
    private int quantity;

    // Constructor, getters, and setters.
}
~~~

When calling validator.validate(orderRequest), the validator can report violations on nested paths such as customer.email or lines[0].quantity.

@Valid does not cause Jackson to validate child objects automatically. Jackson still only creates and maps structures; Bean Validation performs recursive validation when invoked.

## 6. Validation in Spring Boot

Spring Boot integrates Bean Validation with Spring MVC. When an endpoint receives a request body, Spring converts JSON first and then triggers validation if the parameter is annotated appropriately.

Example:

~~~java
@RestController
@RequestMapping("/accounts")
public class AccountController {

    @PostMapping
    public ResponseEntity<String> create(
            @Valid @RequestBody CreateAccountRequest request) {

        return ResponseEntity.ok("Account request accepted");
    }
}
~~~

Spring Boot applications typically include the validation starter:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
}
~~~

When a request arrives:

1. The HTTP message converter reads the body.
2. Jackson parses JSON and maps it to CreateAccountRequest.
3. Spring triggers Bean Validation due to @Valid.
4. If constraints are violated, Spring MVC throws a validation error; for typical request bodies, the common exception is MethodArgumentNotValidException.
5. If validation passes, the controller method receives the object and continues processing.

Example JSON:

~~~json
{
  "username": "",
  "email": "wrong",
  "age": 15
}
~~~

This JSON is syntactically valid and maps cleanly to the DTO. Yet validation fails because username is empty, email is malformed, and age is under 18.

### 6.1. Distinguishing Mapping Errors from Validation Errors in APIs

These errors occur at different stages:

| Situation | Stage | Example |
|---|---|---|
| Malformed JSON syntax | Parse | Missing brace or trailing comma |
| Value cannot convert to Java type | Data binding | JSON object sent for an int field |
| Object cannot be created | Object creation | No suitable creator or constructor rejects data |
| Object created but violates constraints | Bean Validation | Empty username, age below threshold |
| Constraints satisfied but violates business rules | Business validation | Duplicate email in database |

In Spring MVC, failures reading or mapping the request body are typically represented by HttpMessageNotReadableException. Bean Validation errors on request bodies are typically represented by MethodArgumentNotValidException. Method validation mechanisms and exception types can vary across Spring versions and validated parameter types.

Applications should map these errors to consistent responses while preserving root causes for logging and diagnostics.

### 6.2. Returning Structured Validation Errors

An exception handler can collect field errors:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, String>> handleValidation(
            MethodArgumentNotValidException exception) {

        Map<String, String> errors = new LinkedHashMap<>();

        exception.getBindingResult()
                .getFieldErrors()
                .forEach(error ->
                        errors.put(error.getField(), error.getDefaultMessage())
                );

        return ResponseEntity.badRequest().body(errors);
    }
}
~~~

Example response:

~~~json
{
  "username": "must not be blank",
  "email": "must be a well-formed email address",
  "age": "must be greater than or equal to 18"
}
~~~

In production applications, use stable error codes and standardized or localized messages. Do not rely completely on default provider messages, as wording can change across versions or locales.

## 7. Data Validation Differs from Business Invariants

Bean Validation fits constraints expressible directly on the object: non-null, non-empty, length, numeric bounds, formats, or relationships among fields. However, not every rule belongs in a DTO.

For example, a money transfer request may satisfy:

- Amount is greater than 0.
- Currency code is non-blank.
- Source account has a valid format.

Yet the request may still be disallowed because the source account is locked, the destination account does not exist, balance is insufficient, the user lacks permission, or the transaction exceeds limits given current state.

These conditions depend on system data, authorization, or runtime state. They belong in application/domain services and must be checked in business context.

### 7.1. Constraints on the DTO

The DTO describes input data:

~~~java
public class TransferRequest {

    @NotBlank
    private String sourceAccount;

    @NotBlank
    private String destinationAccount;

    @NotNull
    @Positive
    private BigDecimal amount;

    // Constructor, getters, and setters.
}
~~~

Constraints reject requests missing accounts or having non-positive amounts before reaching business logic.

### 7.2. Rules Depending on System State

The service checks business conditions:

~~~java
@Service
public class TransferService {

    public void transfer(TransferRequest request) {
        Account source = accountRepository
                .findByNumber(request.getSourceAccount())
                .orElseThrow(() -> new AccountNotFoundException("Source account not found"));

        Account destination = accountRepository
                .findByNumber(request.getDestinationAccount())
                .orElseThrow(() -> new AccountNotFoundException("Destination account not found"));

        if (source.isLocked()) {
            throw new BusinessRuleException("Source account is locked");
        }

        if (source.getBalance().compareTo(request.getAmount()) < 0) {
            throw new BusinessRuleException("Insufficient balance");
        }

        source.debit(request.getAmount());
        destination.credit(request.getAmount());
    }
}
~~~

This example illustrates responsibility boundaries. In production systems, checking balance and recording transactions must run within proper transactions and concurrency control so two transfers cannot spend the same stale balance.

Do not place database queries inside constraint annotations merely to validate everything in one place. Rules depending on system state belong in a layer with full context and transaction control.

### 7.3. Guarding Invariants in Domain Objects

A domain object can protect itself against invalid state:

~~~java
public class Money {

    private final String currency;
    private final BigDecimal amount;

    public Money(String currency, BigDecimal amount) {
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }

        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must be non-negative");
        }

        this.currency = currency;
        this.amount = amount;
    }

    public String getCurrency() {
        return currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
~~~

The constructor invariant ensures every successfully instantiated Money has a valid currency and non-negative amount under the chosen rules. This helps when objects are created from multiple sources, not solely HTTP JSON.

Still, pick the right boundary: a DTO may accept invalid input to return multiple validation errors at once; a domain value object should normally forbid invalid states from existing after initialization.

## 8. Common Misconceptions About Required, Null, and Validation

### 8.1. JsonProperty(required = true) Is Not General Validation

The required attribute plays a role in creator-property mapping where supported by Jackson. It does not replace NotBlank, Size, or business rules. A username present in JSON as an empty string still passes creator-property presence checks.

### 8.2. NotNull Does Not Distinguish Missing Properties from Explicit Null

For a reference field:

~~~java
@NotNull
private Integer quantity;
~~~

Both JSON omitting quantity and JSON with quantity equal to null generally leave null on the newly created object, after which NotNull reports a violation.

If the contract must differentiate both states, a plain DTO may not carry enough information. Consider tree models, custom deserializers, or explicit presence-tracking wrappers. Do not assume NotNull tells you whether the client sent the key.

### 8.3. Primitives Can Hide Missing Data

With:

~~~java
@NotNull
private int quantity;
~~~

This declaration makes no sense because primitives cannot be null. If the property is omitted, the field keeps its default 0; NotNull will not detect the missing state. To require a value and distinguish it from 0, use Integer with NotNull, and add Min(1) if business rules require positive quantities.

### 8.4. Validation Does Not Run Automatically Just Because Annotations Exist

The code below only declares metadata:

~~~java
public class UserRequest {
    @NotBlank
    private String name;
}
~~~

If code simply calls mapper.readValue(json, UserRequest.class), Jackson creates the object. Without calling validator.validate(request) or having a framework trigger validation, constraints remain unenforced.

In Spring MVC, @Valid @RequestBody is one way to trigger validation. In standalone Java, the application must invoke Validator directly.

## 9. Processing Order and Proper Design

A request pipeline typically runs in this order:

1. **Parse**: confirm JSON syntax is valid.
2. **Bind/create**: Jackson converts JSON into a DTO.
3. **Validate DTO**: check input data constraints.
4. **Map/use case**: transform the DTO into a command or domain input.
5. **Check business rules**: verify permissions, state, and system data.
6. **Execute**: run the operation inside a transaction as needed.

Each step should return meaningful error categories. Avoid lumping all errors into a single "Invalid JSON" message, because clients and developers need to know whether the issue lies in syntax, data types, constraints, or business rules.

| Layer | Question | Common Mechanism |
|---|---|---|
| JSON parser | Is the text valid JSON? | Jackson Core |
| Data binding | Can the Java type be created and populated? | Jackson Databind |
| DTO validation | Does data satisfy constraints? | Jakarta Bean Validation |
| Domain invariant | Can the object exist in a valid state? | Constructor/factory/domain method |
| Business validation | Is the action allowed under current state? | Application/domain service |

## 10. Implementation Checklist

When building endpoints or JSON processing logic, determine:

- Target Java type and how Jackson instantiates it: no-arg constructor, creator, or record.
- Which properties are required, which may be null, and which need wrapper types.
- Which errors stem from malformed JSON or unmappable types.
- Which constraints can be declared via Jakarta Bean Validation.
- Where validation is triggered: direct Validator call or `@Valid` in Spring.
- Whether nested objects require `@Valid` for recursive validation.
- Which rules depend on databases, permissions, or business state and belong in services/domain.
- Whether missing properties must be distinguished from null properties.
- Whether API responses separate parse, mapping, validation, and business-rule errors.

Understanding the difference between object creation capability and data validation prevents a common design mistake: treating an object returned by Jackson as ready for business execution. Jackson guarantees conversion within its mapping capabilities and configuration; validation and domain logic decide whether the data is acceptable to the application.

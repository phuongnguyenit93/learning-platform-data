# Combining JSON Schema or Bean Validation When Appropriate

Jackson Databind converts JSON into Java objects and vice versa. This mapping process checks JSON syntax, token types, and whether Java values can be constructed, but it does not automatically verify the entire data contract or application business rules.

For example, a request might parse into a valid Java DTO yet still lack a required API field, contain a string exceeding the allowed length, have an end date before the start date, or use an invalid combination of fields. To control these cases, applications commonly pair Jackson with **JSON Schema** and/or **Bean Validation**.

These two mechanisms solve different layers of problems:

- **JSON Schema** validates the structure and values of a JSON document before or independently of binding into a DTO: required properties, JSON types, string/number bounds, object/array structures, enums, additional properties, and other schema rules.
- **Bean Validation** validates the state of Java objects after Jackson deserializes them: `@NotNull`, `@NotBlank`, `@Size`, `@Positive`, collection element constraints, nested object validation, and cross-field rules.

Not every application needs both. Choose the validation layer based on where the contract is shared and which kinds of errors must be detected. If JSON is a public contract across multiple languages or services, JSON Schema helps producers and consumers share rules. If rules are tied to Java models and backend logic, Bean Validation is usually the natural choice. For critical APIs, the two layers can complement each other.

## 1. What Jackson Does and Does Not Do

Jackson can reject malformed JSON, tokens incompatible with target types, unrecognized enums under default settings, unknown properties when `FAIL_ON_UNKNOWN_PROPERTIES` is enabled, or objects that cannot be instantiated according to configured creators/constructors.

Example DTO:

```java
public class CreateUserRequest {
    private String name;
    private String email;
    private Integer age;

    // Getters and setters
}
```

The following JSON can deserialize into an object successfully:

```json
{
  "name": " ",
  "email": "not-an-email",
  "age": -5
}
```

All values have types compatible with the Java properties: string, string, and integer. Jackson does not inherently know that a name must contain non-whitespace characters, that an email must follow application formatting rules, or that age must be non-negative.

Jackson is also not a JSON Schema validator. Annotations like `@JsonProperty(required = true)` do not replace a full schema validator; their support and semantics are tied to specific data binding behavior. Similarly, `@JsonInclude` controls serialized output, not input request validation.

## 2. Two Points of Data Validation

A common pipeline places schema validation before binding, then object validation after binding:

```text
HTTP request body / JSON bytes
          |
          v
       Jackson
          |
          v
      JsonNode
          |
          +----> JSON Schema validation
          |            |
          |            +-- schema error -> return request error
          |            |
          |            v
          |       valid schema
          |
          v
    ObjectMapper.readValue()
          |
          v
      Java DTO
          |
          v
      Bean Validation
          |
          +-- constraint violations -> return field errors
          |
          v
   business / service layer
```

Each layer can be used on its own:

- JSON Schema before binding when you need to validate the exact JSON document sent by a producer.
- Bean Validation after binding when you need to validate Java objects and relationships across properties.
- Both when you need a shareable JSON contract as well as object/domain validation.

Do not confuse successful JSON parsing with a valid request. Those are two separate steps.

## 3. JSON Schema Validates Contracts at the JSON Document Level

JSON Schema is a format for describing JSON structure and constraints. A schema can specify:

- Whether the root must be an object, array, string, number, boolean, or null.
- Which properties are required to appear.
- Data types of individual properties.
- Bounds such as `minLength`, `maxLength`, `minimum`, `maximum`.
- Allowed values using `enum` or `const`.
- Array structure and element counts.
- Whether additional properties are allowed.
- Nested structures, `$ref` references, composition, and conditional schema rules.

Example schema for a user creation request:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["name", "email", "age"],
  "properties": {
    "name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "email": {
      "type": "string",
      "format": "email",
      "maxLength": 254
    },
    "age": {
      "type": "integer",
      "minimum": 0,
      "maximum": 130
    }
  },
  "additionalProperties": false
}
```

This schema specifies that the root object must have three keys, `name` is a length-bounded string, `email` is a string in email format, `age` is an integer within range, and unlisted properties are rejected.

### 3.1. required vs. type and null

In JSON Schema, `required` requires the key to be present. It does not by itself forbid null values. If a property must be present and non-null, declare both `required` and a type excluding `null`:

```json
{
  "type": "object",
  "required": ["email"],
  "properties": {
    "email": {
      "type": "string"
    }
  }
}
```

With this schema:

| JSON | Result |
|---|---|
| `{}` | Invalid because key `email` is missing |
| `{"email": null}` | Invalid because null is not a string |
| `{"email": "a@example.com"}` | Valid for type/required |

To allow null, the schema can use a type array:

```json
{
  "type": ["string", "null"]
}
```

### 3.2. additionalProperties and unknown properties

`additionalProperties: false` rejects properties not listed in the schema. This is a JSON-document-level check.

Jackson has its own mechanism, `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. The two mechanisms are not identical:

- JSON Schema checks property names against the schema before or independently of the DTO.
- Jackson checks whether properties can map into Java types during binding.

If JSON Schema permits open properties while the Jackson DTO lacks `@JsonAnySetter` and still enables `FAIL_ON_UNKNOWN_PROPERTIES`, binding can still fail. Conversely, if Jackson ignores unknown properties, it may drop data that the schema allowed.

Define a consistent policy. For open payloads, you can use a schema-typed `additionalProperties` and `@JsonAnySetter` to collect extensions. For strict APIs, set `additionalProperties: false` and keep the matching unknown-property policy.

### 3.3. Enum validation with JSON Schema

A schema can restrict string values:

```json
{
  "type": "string",
  "enum": ["NEW", "PAID", "CANCELLED"]
}
```

This checks the value set at the JSON level before Jackson converts the string to a Java enum. If the Java enum has an `UNKNOWN` fallback while the schema does not list `REFUNDED`, the schema will still reject `REFUNDED`. That may be desirable if the contract must be strict; if consumers need compatibility with new enum values, the schema must have an appropriate policy as well.

### 3.4. format is not always an assertion

JSON Schema defines formats such as `email`, `date`, `date-time`, `uri`, and others. Depending on the dialect and validator, `format` may be treated as an annotation or an assertion; many libraries require enabling format assertions or registering specific format validators.

Therefore, do not assume that writing `"format": "email"` guarantees every validator will reject invalid emails. Check the documentation and format-validation settings of your validator. If a format is mandatory, enable the corresponding assertion or add an explicit constraint.

## 4. Integrating a JSON Schema Validator with Jackson

Jackson produces `JsonNode`, which is convenient for passing JSON into a JSON Schema validator library. The validator library is a separate component; Jackson does not execute schema keywords itself.

A typical implementation flow:

1. Use `ObjectMapper.readTree()` to parse the request into a `JsonNode`.
2. Pass the node into a JSON Schema validator that has loaded/compiled the schema.
3. If there are errors, translate validation messages into an API error response.
4. If valid, use `treeToValue()` or `convertValue()` to build the DTO.
5. Run Bean Validation if object-level constraints remain.

Illustrative example using NetworkNT JSON Schema Validator. Initialization APIs can vary across library versions, so pin dependencies and consult the documentation for your project's version:

```java
JsonNode schemaNode = mapper.readTree(schemaJson);
JsonNode inputNode = mapper.readTree(requestBody);

JsonSchemaFactory factory = JsonSchemaFactory.getInstance(
    SpecVersion.VersionFlag.V202012
);
JsonSchema schema = factory.getSchema(schemaNode);

Set<ValidationMessage> errors = schema.validate(inputNode);
if (!errors.isEmpty()) {
    throw new InvalidRequestSchemaException(errors);
}

CreateUserRequest request = mapper.treeToValue(
    inputNode,
    CreateUserRequest.class
);
```

The types `JsonSchemaFactory`, `JsonSchema`, `SpecVersion`, and `ValidationMessage` in the example belong to the validator library, not Jackson. Verify the exact package imports and overloads for the NetworkNT version your application uses.

### 4.1. Loading and caching schemas

Do not read and compile schema files on every request. Schemas rarely change per request, so load, resolve `$ref`, and compile once at application startup, then reuse the prepared schema object.

Example service design:

```java
public class UserSchemaValidator {
    private final JsonSchema schema;

    public UserSchemaValidator(JsonSchema schema) {
        this.schema = schema;
    }

    public void validate(JsonNode input) {
        Set<ValidationMessage> errors = schema.validate(input);
        if (!errors.isEmpty()) {
            throw new InvalidRequestSchemaException(errors);
        }
    }
}
```

Initialize `JsonSchema` in the composition root and inject it into the service. If schemas vary by API version, manage a cache keyed by schema/version rather than overwriting an instance actively in use by requests.

### 4.2. Managing `$ref` and external schemas

Schemas can reference other schemas via `$ref`. Explicitly decide which schema sources may be loaded. For production applications, bundle schemas or use a trusted registry, control network access, and cache results. Never allow incoming requests to supply arbitrary schema URIs that cause the validator to fetch resources from untrusted URLs.

Ensure the validator uses the dialect declared in `$schema`. Certain keywords and semantics differ across Draft 7, 2019-09, and 2020-12. Configuring the wrong dialect can cause the schema to be interpreted unintentionally.

## 5. Bean Validation Checks Java Objects

Jakarta Bean Validation (formerly Javax Bean Validation) defines constraint annotations and the `Validator` API to validate objects. A common implementation is Hibernate Validator.

Common constraints:

| Annotation | Common Meaning |
|---|---|
| `@NotNull` | Value must not be null |
| `@NotEmpty` | Non-null and non-empty for supported types |
| `@NotBlank` | Non-null string with at least one non-whitespace character |
| `@Size(min, max)` | Size/length within limits |
| `@Min`, `@Max` | Integer value within limits |
| `@Positive`, `@PositiveOrZero` | Positive or non-negative number |
| `@DecimalMin`, `@DecimalMax` | Bounds for decimal types |
| `@Email` | Validates email form per implementation/spec |
| `@Pattern` | String matches a regular expression |
| `@Past`, `@Future` | Date/instant before or after the present |
| `@Valid` | Cascades validation into nested objects or container elements |

Constraints can be placed on fields, getters, constructor parameters, or method parameters depending on the validation target. In request DTOs, placing them on fields/properties is usually clearest.

## 6. Declaring Constraints on a DTO

Example user creation request:

```java
public class CreateUserRequest {
    @NotBlank
    @Size(max = 80)
    private String name;

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    @NotNull
    @Min(0)
    @Max(130)
    private Integer age;

    // Getters and setters
}
```

Here:

- `@NotBlank` rejects null, empty strings, and whitespace-only strings.
- `@Size(max = 80)` caps name length.
- `@Email` checks email formatting according to the validator.
- `@NotNull` ensures age is provided and non-null.
- `@Min` and `@Max` bound age.

Use `Integer` instead of `int` when you need to distinguish missing/null age from age 0. With primitives, Jackson cannot assign null to the field; the default value may be 0, losing the signal that the field was omitted.

### 6.1. Composing constraints accurately

`@Size` does not forbid null on its own. Many constraints like `@Size`, `@Pattern`, or `@Email` treat null as valid so they can be paired with `@NotNull`/`@NotBlank` when required.

Example:

```java
@NotBlank
@Size(min = 8, max = 64)
private String password;
```

`@NotBlank` checks for content; `@Size` checks length. The two constraints complement each other.

`@Email` does not verify that an email address actually exists or belongs to the user. It only checks syntax according to the validator's rules.

## 7. Running Bean Validation After Jackson Deserialization

In plain Java, you can obtain a `Validator` from `Validation`:

```java
ValidatorFactory factory = Validation.buildDefaultValidatorFactory();
Validator validator = factory.getValidator();
```

After Jackson creates the DTO:

```java
CreateUserRequest request = mapper.readValue(
    requestBody,
    CreateUserRequest.class
);

Set<ConstraintViolation<CreateUserRequest>> violations =
    validator.validate(request);

if (!violations.isEmpty()) {
    throw new RequestValidationException(violations);
}
```

`validator.validate()` returns a set of constraint violations. Each violation provides:

- Property path: path to the violating property.
- Message: interpolated message.
- Invalid value: value that failed the constraint.
- Root bean and related leaf bean.
- Constraint descriptor and annotation metadata.

Applications typically convert violations into an HTTP 400 response with field error details. Do not echo the raw `invalidValue` back to the client if it might contain passwords, tokens, or sensitive data.

### 7.1. Helper for DTO validation

Validation can be encapsulated in a helper:

```java
public final class BeanValidationSupport {
    private final Validator validator;

    public BeanValidationSupport(Validator validator) {
        this.validator = validator;
    }

    public <T> void validate(T value) {
        Set<ConstraintViolation<T>> violations = validator.validate(value);
        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }
    }
}
```

`Validator` is designed for reuse. Create `ValidatorFactory`/`Validator` during application startup and close the factory on shutdown if required by your framework's lifecycle. Do not create a new factory per request.

## 8. Cascade Validation for Nested Objects

Constraints on a parent object do not automatically execute on child objects. Place `@Valid` on properties that should cascade:

```java
public class AddressRequest {
    @NotBlank
    private String street;

    @NotBlank
    private String city;

    @NotBlank
    @Pattern(regexp = "[0-9]{5,10}")
    private String postalCode;

    // Getters and setters
}

public class CreateUserRequest {
    @NotBlank
    private String name;

    @NotNull
    @Valid
    private AddressRequest address;

    // Getters and setters
}
```

`@NotNull` requires address to exist; `@Valid` asks the validator to evaluate constraints inside `AddressRequest`.

If you use `@Valid` without `@NotNull`, a null value generally produces no cascade violations because there is no child object to inspect. If address is mandatory, use both.

### 8.1. Cascading into collection elements

Bean Validation supports container element constraints:

```java
public class CreateOrderRequest {
    @NotEmpty
    private List<@NotNull @Valid OrderLineRequest> lines;
}

public class OrderLineRequest {
    @NotBlank
    private String sku;

    @Positive
    private int quantity;
}
```

`@NotEmpty` requires the list to contain elements. `@NotNull` checks that each element is non-null. `@Valid` cascades into each `OrderLineRequest`, where `sku` and `quantity` are validated.

For maps, constraints can target both keys and values:

```java
private Map<@NotBlank String, @NotNull @Valid SettingRequest> settings;
```

This requires Bean Validation 2.0 or higher (Jakarta Bean Validation 2.0/3.0+) and an implementation supporting container element constraints.

## 9. Class-Level Constraints for Multi-Field Validation

Some rules cannot be checked independently on single fields. For example, a start date must precede an end date.

```java
@ValidDateRange
public class BookingRequest {
    private LocalDate startDate;
    private LocalDate endDate;

    // Getters and setters
}
```

Constraint annotation:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = DateRangeValidator.class)
public @interface ValidDateRange {
    String message() default "startDate must be on or before endDate";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Validator:

```java
public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, BookingRequest> {

    @Override
    public boolean isValid(
            BookingRequest value,
            ConstraintValidatorContext context) {

        if (value == null
                || value.getStartDate() == null
                || value.getEndDate() == null) {
            return true;
        }

        return !value.getEndDate().isBefore(value.getStartDate());
    }
}
```

A class-level validator can inspect multiple properties at once. The example leaves individual `@NotNull` constraints to decide whether each date is required; the class-level validator checks the relationship only when both dates are present.

### 9.1. Attaching a violation to a specific property

By default, class-level violations carry an object-level path. You can construct a property path so the API attaches the error closer to the field:

```java
context.disableDefaultConstraintViolation();
context.buildConstraintViolationWithTemplate(
        "endDate must not be before startDate")
    .addPropertyNode("endDate")
    .addConstraintViolation();
return false;
```

This helps clients display the error next to `endDate`. Keep messages clear and avoid putting internal details into returned text.

## 10. Validation Groups for Different Flows

The same DTO can be used across multiple stages. For example, when creating a user, `password` is required; when updating a profile, password might not be sent.

Declare groups:

```java
public interface Create {}
public interface Update {}
```

Assign constraints by group:

```java
public class UserCommand {
    @NotBlank(groups = {Create.class, Update.class})
    private String name;

    @NotBlank(groups = Create.class)
    @Size(min = 12, groups = Create.class)
    private String password;
}
```

Select the group when validating:

```java
validator.validate(command, Create.class);
validator.validate(command, Update.class);
```

If you always want `Default` group constraints to run alongside another group, use a group sequence or declare an interface extending `Default` as appropriate. Do not assume `validator.validate(value, Create.class)` automatically runs all `Default` constraints; group selection must be designed explicitly.

### 10.1. Group sequences

`@GroupSequence` can specify an ordering of groups—for example, running basic structural checks before more expensive rules. When an earlier group in the sequence produces violations, subsequent groups are skipped. Use sequences when validation order matters and you want to avoid running later checks on an object that already failed earlier conditions.

## 11. JSON Schema and Bean Validation Complement Each Other

Both mechanisms can express similar constraints, which does not mean you must duplicate every rule in both places.

| Criterion | JSON Schema | Bean Validation |
|---|---|---|
| Input | JSON document / JsonNode | Java object |
| Timing | Can run before data binding | Runs after object construction or during lifecycle validation |
| Required keys | Has `required` keyword | Typically sees object state after binding; missing and null may have merged |
| JSON types | `type`, `oneOf`, `anyOf`, ... | Java types and value constraints |
| String/number limits | `minLength`, `maximum`, ... | `@Size`, `@Min`, `@DecimalMax`, ... |
| Nested structures | `properties`, `items`, `$ref` | `@Valid` and container element constraints |
| Cross-field rules | `if/then/else`, composition, schema logic | Class-level constraints or method validation |
| Cross-language sharing | Strong; schema is a language-neutral artifact | Tied to Java/Jakarta ecosystem |
| Rules depending on service/database | Unsuitable when runtime state queries are needed | Better placed in service/domain layer; constraint validators should only use intentional dependencies |

A practical split:

- JSON Schema validates the public contract structure and limits expressible independently of Java.
- Bean Validation validates Java DTO constraints, including nested objects and cross-field rules.
- The service/domain layer validates rules needing external data such as whether an email already exists, whether an account has permission, whether balance is sufficient, or whether the current state permits a transition.

Do not force every business rule into Bean Validation just because you can write a `ConstraintValidator`. Checks requiring I/O or transactional consistency usually belong in the service/domain layer.

## 12. Subtle Differences to Handle Carefully

### 12.1. Missing and null

JSON Schema can distinguish a missing key from a key present with null via `required` and `type`. After Jackson binds into a plain DTO, both cases may collapse into null.

Examples:

```json
{}
```

and:

```json
{"email": null}
```

If the DTO only has `String email`, Bean Validation `@NotNull` sees null in both cases. If business logic must distinguish "field omitted" from "null sent to clear value", preserve presence information—for example:

- Validate `JsonNode`/JSON Schema before binding.
- Use wrapper types representing absent/present/null.
- Use a custom deserializer or patch DTO with presence flags.
- Use JSON Merge Patch / JSON Patch with defined semantics.

### 12.2. Unknown properties

JSON Schema `additionalProperties` and Jackson `FAIL_ON_UNKNOWN_PROPERTIES` must align. If the schema permits extensions but the DTO does not capture them, data may be dropped or cause a binding failure depending on configuration.

### 12.3. Enum values

JSON Schema `enum` can reject a new literal before Jackson sees it. If a DTO enum uses an `UNKNOWN` fallback, decide whether the schema allows open values. A schema enumerating a fixed set and a DTO mapping any value to `UNKNOWN` represent two conflicting policies.

### 12.4. Format validation

Bean Validation `@Email` and JSON Schema `format: email` do not necessarily use the same algorithm or strictness. If producers and consumers require identical results, define shared test cases and verify the validator configurations on both sides.

### 12.5. Jackson coercion

Jackson can convert certain tokens to Java types according to coercion settings. JSON Schema normally checks the original JSON type. For example, the string `"25"` might be coerced by Jackson into an integer under one setting, whereas a schema with `type: integer` rejects it because the original JSON value is a string.

If the contract demands exact JSON types, validate against the schema before binding and avoid unintended coercion. If coercion is permitted, document it in the contract and test it.

## 13. Integrating Bean Validation with Spring or Other Frameworks

In Spring MVC, a request body can be deserialized by Jackson and then validated with Bean Validation via `@Valid` or `@Validated`:

```java
@RestController
@RequestMapping("/users")
public class UserController {
    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreateUserRequest request) {
        userService.create(request);
        return ResponseEntity.noContent().build();
    }
}
```

The framework needs a Bean Validation provider on the classpath and proper configuration. With Spring Boot, the validation starter normally provides the required integration; the Spring Boot/Jakarta namespace versions must be compatible across your application.

If validation fails, the framework can throw exceptions such as `MethodArgumentNotValidException` (Spring MVC) or the equivalent exception in your stack. Provide an exception handler to translate errors into a consistent response.

### 13.1. Jakarta or javax?

Older Bean Validation versions use the `javax.validation.*` namespace. Jakarta Bean Validation 3.0 moved to `jakarta.validation.*`. Do not mix both namespaces in the same model or dependency graph if your framework only supports one generation of the API.

Example Jakarta imports:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
```

For older projects, `javax.validation.*` may be required by the framework version. Inspect your dependency tree and framework baseline before choosing imports.

## 14. Standardizing Error Responses Returned to Clients

A JSON Schema validator and Bean Validation can emit errors in different formats. The API should normalize them into a consistent response structure, for example:

```json
{
  "type": "https://example.com/problems/validation",
  "title": "Request validation failed",
  "status": 400,
  "errors": [
    {
      "path": "email",
      "code": "NotBlank",
      "message": "Email is required"
    },
    {
      "path": "age",
      "code": "Minimum",
      "message": "Age must be zero or greater"
    }
  ]
}
```

Fields can include:

- `path`: JSON Pointer or Bean Validation property path.
- `code`: stable error code for client handling.
- `message`: standardized/localized display message.
- `rejectedValue`: include only if safe and necessary; never return passwords or tokens.

JSON Schema typically uses JSON Pointer to locate errors in the document; Bean Validation uses property paths. You can normalize both to a single convention such as JSON Pointer or dotted paths like `address.postalCode`.

Do not return stack traces, internal class names, or the entire raw input JSON in production error responses.

## 15. Example Complete Pipeline in Plain Java

The following example illustrates the sequence of tree parsing, schema validation, binding, and Bean Validation. `schemaValidator` represents an adapter around the chosen JSON Schema library:

```java
public class RequestPipeline {
    private final ObjectMapper mapper;
    private final JsonSchemaValidator schemaValidator;
    private final Validator beanValidator;

    public RequestPipeline(
            ObjectMapper mapper,
            JsonSchemaValidator schemaValidator,
            Validator beanValidator) {
        this.mapper = mapper;
        this.schemaValidator = schemaValidator;
        this.beanValidator = beanValidator;
    }

    public <T> T readAndValidate(
            String json,
            Class<T> targetType) throws JsonProcessingException {

        JsonNode tree = mapper.readTree(json);

        schemaValidator.validate(tree);

        T value = mapper.treeToValue(tree, targetType);

        Set<ConstraintViolation<T>> violations = beanValidator.validate(value);
        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }

        return value;
    }
}
```

Adapter interface:

```java
public interface JsonSchemaValidator {
    void validate(JsonNode document);
}
```

An adapter keeps business code from depending directly on a specific schema library's API. It is also the right place to translate schema validation messages into structured exceptions or errors.

In production applications, distinguish JSON syntax exceptions, schema errors, binding errors, and Bean Validation errors so responses and telemetry carry accurate classification codes. Do not collapse all failures into a generic "invalid JSON" error.

## 16. Performance and Lifecycle

Validation has a cost. Key principles:

- Create `ObjectMapper`, `ValidatorFactory`, `Validator`, and compiled schemas at startup, then reuse them across the application lifecycle.
- Avoid reading the same request body multiple times; parse into `JsonNode` once if schema validation is needed before binding.
- For large payloads, consider a streaming-capable JSON Schema validator if performance/memory demands it; the tree model holds the entire document in memory.
- Limit request size and JSON depth at appropriate HTTP/parser layers to guard against oversized or abnormally nested payloads.
- Avoid constraint validators that issue database queries per property or cause N+1 queries.
- Use validation groups or staged pipelines if there are expensive checks.
- Cache schemas by version and manage schema updates deliberately.

Do not skip validation solely for throughput when processing untrusted data. Measure with representative payloads and optimize the placement and type of validation.

## 17. When Is Only One Mechanism Needed?

**Bean Validation alone** can be enough when:

- The contract is consumed solely within the Java ecosystem.
- Java DTOs are the primary contract definition.
- Constraints focus on object values, nested beans, and cross-field rules.
- No independent schema needs to be shared with external clients or services.

**JSON Schema alone** can be enough when:

- JSON documents must be validated independently of Java.
- Schemas are shared across multiple languages or consumers.
- Rules mainly cover structure, required keys, types, enums, and JSON value bounds.
- After validation, the system maps to a representation that does not need Bean Validation.

**Use both** when:

- A public API has a versioned schema contract.
- The backend still needs constraints on DTOs and nested objects.
- There are cross-field rules or custom constraints tied to Java models.
- Both document-level errors and object/domain-level errors must be caught.

Rules requiring external data such as access permissions, database existence, transaction state, or account limits should be checked in the service/domain layer after the request passes input validation.

## 18. Common Mistakes

**Assuming successful Jackson deserialization means the request is valid.** Parsing only confirms JSON can be mapped; schema/Bean Validation or business checks are still needed for other constraints.

**Using Bean Validation to detect missing JSON fields when the DTO lost presence information.** `@NotNull` does not distinguish an omitted key from a key sent as null in a plain DTO. Use JSON Schema or explicit presence representation when that distinction matters.

**Using `@Valid` while forgetting `@NotNull`.** `@Valid` cascades when the child object exists; it does not require the property itself to be present.

**Using `@Size` to enforce non-null strings.** `@Size` normally accepts null. Combine it with `@NotNull` or `@NotBlank` depending on type and meaning.

**Assuming `format: email` is always enforced.** Format assertions depend on dialect/validator settings. Enable format validation or add an explicit constraint and test it.

**Confusing `required` with forbidding null.** JSON Schema `required` only requires the key to be present; the type must exclude null if null is invalid.

**Disabling `FAIL_ON_UNKNOWN_PROPERTIES` without checking the schema.** Unknown fields can be silently dropped. Explicitly decide whether to ignore, capture, or reject them.

**Schema allows additional properties while the DTO does not store them.** Binding may drop them or fail depending on Jackson config. Use `@JsonAnySetter` if extensions must be preserved.

**Conflicting schema enums and fallback enums.** The schema may reject a value before Jackson can map it to `UNKNOWN`. Align the contract and compatibility policy.

**Querying the database inside a constraint validator for every field.** This ties validation to I/O and can create heavy load. Move appropriate business checks to the service/domain layer.

**Creating ValidatorFactory or compiling schemas on every request.** Reuse initialized objects over an appropriate lifecycle.

**Returning sensitive rejected values in validation errors.** Normalize error messages and omit passwords, tokens, or private information.

## 19. Implementation Workflow

1. Identify the JSON contract to share and version.
2. Use JSON Schema for document constraints such as required keys, types, enums, ranges, arrays, nested structures, and additional properties when appropriate.
3. Choose the right JSON Schema dialect and configure validator format assertions.
4. Parse the request once into `JsonNode` if schema validation is required before binding.
5. Bind the DTO only after the document passes schema validation.
6. Place Bean Validation constraints on DTOs; use `@Valid` for nested objects and container elements.
7. Use class-level constraints for cross-field rules, while moving checks that depend on databases/services to the business layer.
8. Distinguish missing, null, empty, and unknown properties/enums per the contract.
9. Normalize schema and Bean Validation errors into a consistent response with path/code/message.
10. Cache schemas, mappers, and Validators for the application lifecycle.
11. Write tests for malformed structure, missing fields, nulls, unknown enums, nested violations, cross-field violations, and coercion.
12. Keep schemas, DTOs, and client contracts synchronized in your versioning/release workflow.

## 20. Testing Validation Layers

Separate tests by where failures are caught:

| Test | Component Under Test |
|---|---|
| Syntactically invalid JSON | Jackson parser |
| Missing `email` key | JSON Schema `required` |
| `email` is a number instead of string | JSON Schema type or Jackson binding |
| `email` is an empty string | Schema `minLength` and/or Bean Validation `@NotBlank` |
| Negative `age` | Schema `minimum` and/or Bean Validation `@Min` |
| Unknown property | Schema `additionalProperties` and Jackson unknown-property policy |
| Enum literal absent from contract | Schema `enum` and enum deserializer policy |
| Address missing `city` | Schema nested `required` and Bean Validation cascade |
| `endDate` before `startDate` | Class-level Bean Validation constraint or schema conditional rule |
| Email already exists in database | Service/domain validation |

If the same rule appears in both the schema and Bean Validation, tests should verify that the two do not conflict. You can maintain a shared JSON contract test suite as a common source of truth usable across different implementation languages.

## Conclusion

Jackson handles parsing and data binding; JSON Schema validates JSON documents against a language-independent contract; Bean Validation checks Java objects after deserialization. JSON Schema fits required keys, JSON types, enums, nested structures, and additional properties. Bean Validation fits property constraints, collection elements, nested objects, and cross-field rules. When combining them, validate against the schema before binding if you need to preserve the distinction between missing and null, then run Bean Validation on the DTO. Keep checks that depend on databases or system state in the service/domain layer, standardize client error responses, and reuse mappers, validators, and compiled schemas.

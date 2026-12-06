# Separating Syntax Checking, Type Mapping, and Business Validation

When receiving JSON from a client or external system, an application must determine whether the data is valid. However, "valid" has several different meanings. A string can be syntactically valid JSON yet fail to match the Java type required by the API; an object can map into a DTO successfully yet still violate business rules.

Therefore, you should separate input validation into distinct layers:

1. **JSON syntax and structure checking:** Is the input valid JSON, is it a single document, is it within reading limits, and does it have the appropriate basic shape?
2. **Type mapping:** Can the JSON be converted into the DTO/Java type according to the Jackson contract? Do fields have the right types, names, formats, and allowed subtypes?
3. **Data constraint validation:** Do the mapped values satisfy constraints such as requiredness, length, email format, positive numbers, or cross-field relationships?
4. **Business validation:** Is the operation valid in the current system state—for example, is stock sufficient, does the account have permission, is the delivery date not before the order date, and do referenced codes exist?

Each layer has different goals, tools, and error categories. Jackson primarily handles JSON parsing and binding data into Java types. Bean Validation checks constraints on the constructed object. Domain/application services check invariants and rules that depend on business logic or external data. You should not cram every rule into a custom deserializer or treat successful deserialization as proof that a request is valid.

The examples use Jackson 2.x, Java 17, and Jakarta Bean Validation (`jakarta.validation`). For older projects using Bean Validation 2.0, imports may be `javax.validation`; use the namespace matching your framework version.

## 1. Four Validation Layers with Distinct Responsibilities

A typical request processing flow:

```text
HTTP body / message / file
          |
          v
  1. Parse JSON syntax
     - valid tokens
     - single document
     - size/depth limits
          |
          v
  2. Jackson data binding
     - JSON -> DTO/Java type
     - field names, types, formats, subtypes
          |
          v
  3. Bean Validation
     - @NotNull, @Size, @Positive
     - cross-field constraints
          |
          v
  4. Domain/business validation
     - permissions, state, inventory
     - reference data, transaction
          |
          v
       Execute use case
```

| Layer | Question to Answer | Error Examples | Appropriate Handler |
|---|---|---|---|
| JSON syntax | Is the body valid JSON? | Missing `}`, unclosed quote, invalid token | Jackson Core parser / HTTP message converter |
| Type mapping | Does the JSON match the DTO and Java types? | `quantity` is an object when integer is expected; invalid date format; unknown subtype | Jackson Databind, DTO, and mapper config |
| Data constraints | Do values in the DTO satisfy declared constraints? | Blank name, malformed email, negative quantity | Jakarta Bean Validation |
| Business logic | Is the request valid given the system state? | Out of stock, cancelled order, caller does not own the resource | Domain model / application service |

A request can pass the first three layers and still fail at the business layer. For instance, `quantity = 2` is valid JSON, maps to `int`, and satisfies `@Positive`, yet inventory only has one item left. That is neither a syntax error nor a Jackson error.

## 2. Layer 1: JSON Syntax Checking

The JSON parser checks the lexical and syntactic structure of JSON: braces, quotes, commas, colons, `true`/`false`/`null` literals, and number formats. The following example is valid:

```json
{
  "orderId": "ORD-100",
  "quantity": 2,
  "gift": false
}
```

The following examples are syntactically invalid:

```text
{"orderId":"ORD-100", "quantity": 2,}
```

```text
{'orderId':'ORD-100'}
```

```text
{"orderId":"ORD-100" "quantity":2}
```

Errors at this layer are usually represented by `JsonParseException` or a subtype of `JsonProcessingException`. The parser does not yet know whether `quantity` is a business-valid quantity; it only knows whether the JSON tokens are valid.

### 2.1. Parsing into `JsonNode` to check syntax independently

If you need to cleanly separate the parsing step from DTO binding, you can parse the body into a tree:

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode root = mapper.readTree(jsonText);
if (root == null || !root.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}
```

`readTree()` forces Jackson to read the JSON into a `JsonNode`; syntax errors are detected during parsing. Checking `isObject()` verifies the root shape, not the entire schema or business logic.

If the JSON is valid but the root is an array when the API expects an object, parsing still succeeds. The application needs to check the root shape or let DTO binding report the appropriate error.

### 2.2. Ensuring a single JSON document

Some APIs must reject content that has a second JSON value appended after the first document. You can enable `FAIL_ON_TRAILING_TOKENS`:

```java
ObjectMapper strictMapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

Example body:

```text
{"orderId":"ORD-100"} {"admin":true}
```

The first JSON object is valid, but the overall body contains an extra root value. For a single-document contract, trailing data must be rejected. `FAIL_ON_TRAILING_TOKENS` instructs Jackson to verify that no tokens other than whitespace remain after reading the value.

If the protocol intentionally carries multiple root JSON values or NDJSON, do not apply a single-document policy to the entire sequence. Use the appropriate sequence API and define clear framing.

### 2.3. Detecting duplicate object keys

JSON objects should have unique property names. The following payload has a duplicate key:

```json
{
  "role": "user",
  "role": "admin"
}
```

Many parsers keep the last occurrence or apply their own rules. If duplicate keys could cause discrepancies between a gateway, validator, and service, enable strict duplicate detection on the parser factory:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Depending on the Jackson 2.x version, the older `JsonParser.Feature.STRICT_DUPLICATE_DETECTION` API may also appear; use the factory/stream feature API suited to your project's managed version. Duplicate detection adds memory and CPU overhead because the parser must track field names in the current object.

### 2.4. Resource limits during parsing

JSON can be syntactically valid yet too large or too deeply nested to process safely. Limit request body sizes at the HTTP server/gateway and consider `StreamReadConstraints` in Jackson Core on supported versions:

```java
JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(100)
                .maxStringLength(1_000_000)
                .maxNumberLength(1_000)
                .build())
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

The thresholds in the example are illustrative; choose limits based on your application's valid payload sizes. `StreamReadConstraints` was introduced in newer Jackson 2.x versions; check your actual version before using it. Parser-level limits do not replace HTTP server body limits because the server may already have read or buffered the data before Jackson processes it.

## 3. Layer 2: Mapping JSON to Java Types

Once JSON is parsed, Jackson Databind converts tokens into Java objects according to the target type. Example:

```java
public class CreateOrderRequest {
    private String productCode;
    private int quantity;
    private LocalDate deliveryDate;

    // getters and setters
}
```

JSON:

```json
{
  "productCode": "KB-01",
  "quantity": 2,
  "deliveryDate": "2026-11-12"
}
```

Jackson checks whether tokens can be converted into the property types. If `quantity` receives an object instead of a number, binding fails. If `deliveryDate` uses an unsupported format or the Java Time module is missing, binding can fail even though the JSON is syntactically valid.

Errors at this layer are usually `JsonMappingException` or subtypes such as `MismatchedInputException`, `InvalidFormatException`, `UnrecognizedPropertyException`, or missing subtype errors. These are mapping errors, not JSON syntax errors.

### 3.1. Using explicit DTOs for the input contract

Do not deserialize every request into a database entity or a schemaless `Map<String, Object>` if the contract expects specific types. A DTO specifies which fields are supported and their expected types:

```java
public record CreateOrderRequest(
        String productCode,
        Integer quantity,
        LocalDate deliveryDate) {
}
```

Wrapper types like `Integer` help distinguish missing/null values from zero. Using primitive `int` can result in a default of `0` when the field is absent, depending on creator/binding mode. For required data, wrappers usually pair better with `@NotNull`.

### 3.2. Configuring unknown properties

By default, Jackson Databind normally enables `FAIL_ON_UNKNOWN_PROPERTIES`, though frameworks may configure this differently. When enabled, JSON containing a field not present in the DTO causes an error:

```json
{
  "productCode": "KB-01",
  "quantity": 2,
  "debug": true
}
```

If `CreateOrderRequest` does not have `debug`, Jackson may throw `UnrecognizedPropertyException`.

You can disable the feature for a specific reader:

```java
ObjectReader reader = mapper.readerFor(CreateOrderRequest.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

CreateOrderRequest request = reader.readValue(jsonText);
```

Tolerant input is useful when an API must remain compatible with clients sending extra fields, but it can also mask typos like `quanity`. Choose strict or tolerant per contract; do not disable it globally just because one endpoint needs tolerance.

### 3.3. Controlling coercion and type mismatches

Jackson can convert certain scalar values between types according to coercion settings. For example, depending on mapper configuration and version, the string `"2"` may be converted into the integer `2`.

If the API requires a JSON number, do not accidentally accept a JSON string:

```json
{"quantity":"2"}
```

Control coercion using settings appropriate for your Jackson version, or use a custom deserializer when the contract requires strict token types. Tests should distinguish `2` from `"2"`; do not just assert the final Java value if both inputs could be coerced.

In Jackson 2.12 and later, `CoercionConfig` lets you set behavior per logical type or specific class. Since defaults and APIs can vary across versions, configure explicitly and test boundary inputs instead of relying on implicit behavior.

### 3.4. Format checking and modules

A JSON string may parse cleanly yet fail to map to the target type. Example:

```json
{"deliveryDate":"12/11/2026"}
```

If the DTO uses `LocalDate` and the mapper only accepts ISO `yyyy-MM-dd`, binding fails. You can specify a format with `@JsonFormat`:

```java
public record CreateOrderRequest(
        String productCode,
        Integer quantity,
        @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "dd/MM/uuuu")
        LocalDate deliveryDate) {
}
```

The mapper also needs the Java Time module:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

Format controls how a data type is represented or parsed. It does not prove the date makes sense in business terms. `31/02/2026` is a valid JSON string, yet it is not a valid calendar date and will be rejected during date parsing.

## 4. Successful Type Mapping Does Not Mean Valid Data

Suppose the DTO is:

```java
public record CreateOrderRequest(
        String productCode,
        Integer quantity) {
}
```

JSON:

```json
{
  "productCode": "",
  "quantity": -10
}
```

Jackson can map this successfully because `productCode` is a string and `quantity` is an integer. Yet the data does not meet input requirements: the product code is empty and the quantity is negative.

That is the job of the validation layer. Jackson should not decide that `quantity` must be greater than 0 merely because it is deserializing an `Integer` property.

A clean separation of responsibilities:

- Jackson: "Can this token become an `Integer`?"
- Bean Validation: "Is this `Integer` value greater than 0?"
- Domain service: "Is this product sellable and does the warehouse have enough stock?"

## 5. Layer 3: Constraint Checking with Bean Validation

Jakarta Bean Validation provides annotations to declare constraints on DTOs or domain objects. Common constraints:

| Annotation | Meaning |
|---|---|
| `@NotNull` | Value must not be null |
| `@NotBlank` | String must be non-null and contain at least one non-whitespace character |
| `@NotEmpty` | String/collection/map/array must not be null or empty |
| `@Size(min, max)` | Length or element count limit |
| `@Positive` | Number must be greater than 0 |
| `@PositiveOrZero` | Number must be greater than or equal to 0 |
| `@Min` / `@Max` | Integer bounds |
| `@DecimalMin` / `@DecimalMax` | Decimal bounds |
| `@Email` | Validates email format according to validator implementation |
| `@Pattern` | Matches string against a regular expression |
| `@Past` / `@Future` | Checks point in time relative to the present |

Example DTO:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import java.time.LocalDate;

public record CreateOrderRequest(
        @NotBlank
        @Size(max = 40)
        String productCode,

        @NotNull
        @Positive
        Integer quantity,

        @NotNull
        LocalDate deliveryDate) {
}
```

After Jackson constructs the DTO, invoke the validator:

```java
ValidatorFactory factory = Validation.buildDefaultValidatorFactory();
Validator validator = factory.getValidator();

Set<ConstraintViolation<CreateOrderRequest>> violations =
        validator.validate(request);

if (!violations.isEmpty()) {
    throw new ConstraintViolationException(violations);
}
```

`Validator` checks constraint annotations on an existing object. It does not parse JSON and cannot inspect properties that Jackson already rejected earlier.

In server applications, `ValidatorFactory` is typically created and managed at application startup; do not create a new one per request. Frameworks like Spring Boot usually auto-configure Bean Validation when the appropriate dependency is present.

## 6. Distinguishing `@NotNull`, `@NotBlank`, and `@NotEmpty`

These three constraints are not interchangeable:

| Value | `@NotNull` | `@NotEmpty` | `@NotBlank` |
|---|---:|---:|---:|
| `null` | Invalid | Invalid | Invalid |
| `""` | Valid | Invalid | Invalid |
| `"   "` | Valid | Valid | Invalid |
| `"An"` | Valid | Valid | Valid |
| Empty collection | Valid | Invalid | Not applicable to collections |

For example, `productCode` usually needs `@NotBlank`; an items list may need `@NotEmpty`; `quantity` needs `@NotNull` combined with `@Positive`.

Do not assume `@NotNull` rejects empty strings or that `@Size(min = 1)` rejects null. Most constraints such as `@Size` treat null as valid so they can be composed with `@NotNull` when required.

## 7. Cascade Validation for Nested Objects

If a request contains child objects, use `@Valid` to trigger recursive validation:

```java
public record AddressRequest(
        @NotBlank String street,
        @NotBlank String city,
        @NotBlank String postalCode) {
}

public record CreateCustomerRequest(
        @NotBlank String name,
        @NotNull @Valid AddressRequest address) {
}
```

`@Valid` instructs the validator to validate constraints inside `AddressRequest`. Without `@Valid`, constraints inside the child object may not be evaluated when validating the parent object.

For collections:

```java
public record CreateOrderRequest(
        @NotEmpty
        List<@NotNull @Valid OrderLineRequest> lines) {
}
```

This example requires the list to be non-empty, each element to be non-null, and each `OrderLineRequest` to be validated. Container element validation syntax requires Bean Validation 2.0 or higher.

Cascade validation only checks constraints declared on objects. It does not automatically load related entities from a database or verify ownership.

## 8. Cross-Field Validation Using Class-Level Constraints

Some rules involve multiple properties, such as `endDate` having to be after `startDate`. You can use a class-level constraint.

Annotation:

```java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = DateRangeValidator.class)
public @interface ValidDateRange {
    String message() default "endDate must be on or after startDate";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Validator:

```java
public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, BookingRequest> {

    @Override
    public boolean isValid(BookingRequest value,
                           ConstraintValidatorContext context) {
        if (value == null
                || value.startDate() == null
                || value.endDate() == null) {
            return true; // @NotNull checks both fields separately.
        }

        return !value.endDate().isBefore(value.startDate());
    }
}
```

DTO:

```java
@ValidDateRange
public record BookingRequest(
        @NotNull LocalDate startDate,
        @NotNull LocalDate endDate) {
}
```

The validator returns `true` when fields are null to avoid duplicating `@NotNull` responsibilities. If you want to attach the error to a specific property, use `ConstraintValidatorContext` to add a property node.

Class-level constraints fit pure data rules on an object. If a rule depends on database state, transaction timing, or caller permissions, move it to the domain/application layer.

## 9. Layer 4: Business Validation in Domain/Application Services

Bean Validation cannot answer every question. For example, a request contains:

```json
{
  "productCode": "KB-01",
  "quantity": 2
}
```

The DTO may satisfy `@NotBlank` and `@Positive`, yet the system still needs to verify:

- Does product `KB-01` exist and is it currently available for sale?
- Does the caller have permission to purchase this product?
- Does the warehouse have at least two items in stock?
- Is the current order still in a state that allows adding items?
- Is the applied price still valid at the time of ordering?

These are rules that depend on system data and state. Place them in an application service or domain model so transactions and authorization can be controlled.

Example:

```java
public Order createOrder(CreateOrderRequest request, UserId currentUser) {
    Product product = productRepository.findByCode(request.productCode())
            .orElseThrow(() -> new ProductNotFoundException(request.productCode()));

    authorizationService.requireCanPurchase(currentUser, product);

    if (!product.isAvailable()) {
        throw new ProductUnavailableException(product.getCode());
    }

    if (inventory.availableQuantity(product.getCode()) < request.quantity()) {
        throw new InsufficientStockException(product.getCode());
    }

    return orderRepository.save(
            Order.create(currentUser, product, request.quantity())
    );
}
```

The snippet illustrates the order of responsibilities; checking inventory and creating the order must happen within an appropriate transaction or use reservation/locking mechanisms to avoid race conditions. Simply reading inventory beforehand and writing the order afterward does not guarantee stock remains available under concurrent requests.

## 10. Do Not Put Database Queries Inside Custom Deserializers

A custom deserializer is meant for converting JSON tokens into a Java type, such as parsing a currency code or custom date format. It is usually not the right place to query whether a product exists in a database.

If a deserializer calls a repository:

- JSON parsing becomes coupled to databases and transactions.
- A single request can trigger multiple queries during binding.
- Unit tests have to set up both the mapper and repositories.
- Reference data errors get mixed with format/typing errors.
- Re-deserializing payloads in batches or caches can trigger unexpected side effects.

Instead, deserialize `productCode` as a string or value object, validate the code format, and resolve the product in the application service. For batches, collect unique codes and query once.

An exception can be a custom value type with a pure parser that accesses no external state, such as `Money`, `PhoneNumber`, or `CurrencyCode`. Even then, rules depending on regions/countries or mutable data should still be checked at the business layer.

## 11. A Manual Processing Pipeline with Jackson and Validator

If you are not using an HTTP framework with automatic binding, you can express the steps explicitly:

```java
public final class OrderRequestProcessor {
    private final ObjectReader reader;
    private final Validator validator;
    private final OrderService orderService;

    public OrderRequestProcessor(ObjectMapper mapper,
                                 Validator validator,
                                 OrderService orderService) {
        this.reader = mapper.readerFor(CreateOrderRequest.class)
                .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
        this.validator = validator;
        this.orderService = orderService;
    }

    public Order handle(String json, UserId currentUser) throws IOException {
        // Steps 1 + 2: Jackson parses JSON and binds it into a DTO.
        CreateOrderRequest request = reader.readValue(json);

        // Step 3: Check constraints on the DTO.
        Set<ConstraintViolation<CreateOrderRequest>> violations =
                validator.validate(request);
        if (!violations.isEmpty()) {
            throw new RequestValidationException(violations);
        }

        // Step 4: Check business rules and execute the use case.
        return orderService.createOrder(request, currentUser);
    }
}
```

In this example, `ObjectReader` performs both parsing and binding in a single pass. If you need to report syntax errors separately from mapping errors, you can categorize Jackson exceptions or parse via Core/Tree first, though parsing the entire body twice is not necessary for every API.

Validation should not be skipped when deserialization succeeds. Conversely, do not run Bean Validation on an object if Jackson failed and did not produce a DTO.

## 12. Is It Necessary to Parse JSON Twice?

You do not always need to split parsing and binding into two read passes. `ObjectMapper.readValue()` already uses the parser to read syntax and bind tokens directly into the target object.

Splitting into two steps is useful when:

- You need to inspect the root shape before choosing a DTO.
- You need to handle dynamic JSON or an out-of-schema discriminator.
- You need to store or transform the JSON tree before binding.
- You need to return different error messages for syntax versus structure.

However, parsing into `JsonNode` and then serializing/re-parsing into a DTO increases CPU and memory usage. For APIs with fixed DTOs, reading directly with `ObjectReader` is usually sufficient; classify errors based on exception types and run Bean Validation afterward.

If you parse a tree first and bind from the tree, avoid calling `readValue()` again on the raw body; use `treeToValue()` or `convertValue()` when appropriate. `convertValue()` does not fully replace parsing external JSON and should not be used as a business validation step.

## 13. Checking Object and Array Structures Explicitly

Some APIs need to distinguish root objects, arrays, or scalars. With the tree model:

```java
JsonNode root = mapper.readTree(json);

if (root == null || !root.isObject()) {
    throw new InvalidRequestShapeException("Root JSON value must be an object");
}

JsonNode lines = root.get("lines");
if (lines == null || !lines.isArray()) {
    throw new InvalidRequestShapeException("lines must be an array");
}
```

This is structural validation at the JSON boundary. Afterward, each element still needs type and constraint checking. If a DTO declares `List<OrderLineRequest>`, Jackson handles most structural/type checks automatically.

Do not call `path()` followed by `asInt()` without checking node types if the contract strictly requires a number. Coercive accessors like `asInt()` can return defaults or convert values; check `isInt()`/`isNumber()` and value ranges when needed.

## 14. Missing, Null, and Default Value Are Three Distinct States

A field can:

1. Be absent in JSON.
2. Appear with JSON `null`.
3. Appear with a specific value.

Examples:

```json
{}
```

```json
{"quantity":null}
```

```json
{"quantity":0}
```

With `Integer quantity`, Jackson normally leaves null for both missing fields and explicit null unless another creator/default/custom handling applies. With primitive `int`, a missing field may retain the default `0`; explicit null may be handled according to `FAIL_ON_NULL_FOR_PRIMITIVES` and coercion settings.

If the API needs to distinguish "field not sent" from "null sent to clear a value", a plain DTO may be insufficient. You can use a tri-state wrapper, custom deserializer, `JsonNode`/`Optional` by custom design, or a `PatchField<T>` type representing `ABSENT`, `NULL`, `VALUE`.

Do not automatically treat `null` as a default value if doing so could unintentionally overwrite existing data.

## 15. Distinguishing Syntax, Mapping, and Bean Validation with Different Errors

Example payloads:

**A. Invalid JSON syntax:**

```text
{"quantity": 2,
```

The parser cannot complete the object. This is a parse error.

**B. Valid JSON but wrong type:**

```json
{"quantity":{"value":2}}
```

The JSON parses, but an object cannot map to `Integer`. This is a mapping error.

**C. Valid JSON, mapping succeeds, but violates a constraint:**

```json
{"quantity":-2}
```

Jackson produces `Integer(-2)`. `@Positive` rejects the value. This is a validation error.

**D. Data satisfies constraints but violates business rules:**

```json
{"productCode":"KB-01","quantity":2}
```

The product code format is valid and quantity is positive, yet the product may be discontinued or out of stock. This is a business rule violation.

Proper classification helps the API return meaningful error codes and messages, while keeping logs and metrics from lumping every error into an opaque "bad request" bucket.

## 16. Designing Consistent Input Error Responses

Errors can be standardized into a common response structure:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Request contains invalid values",
  "errors": [
    {
      "field": "quantity",
      "code": "Positive",
      "message": "must be greater than 0"
    }
  ]
}
```

Error groups can be mapped as follows:

| Internal Error | Suggested API Code | Common HTTP Status |
|---|---|---|
| JSON parse error | `MALFORMED_JSON` | 400 Bad Request |
| Jackson mapping/type error | `INVALID_FIELD_TYPE` or `INVALID_REQUEST_FORMAT` | 400 Bad Request |
| Bean Validation violation | `VALIDATION_FAILED` | 400 or 422 per API contract |
| Business rule violation | Specific business code, e.g. `INSUFFICIENT_STOCK` | 409, 422, or status matching contract |
| Authentication/authorization failure | `UNAUTHENTICATED` / `FORBIDDEN` | 401 / 403 |

HTTP status codes must be consistent with the API contract. Some systems use 400 for all invalid requests; others distinguish 400 and 422. What matters is that clients can identify the error category and know whether to fix the payload, re-authenticate, or retry later.

Never expose stack traces, internal class names, SQL, or sensitive raw payloads in error responses.

## 17. Spring MVC Example: Jackson Binding First, Bean Validation Second

In Spring MVC, `@RequestBody` is typically handled by the Jackson HTTP message converter; `@Valid` asks Bean Validation to check the object after successful deserialization.

DTO:

```java
public record CreateOrderRequest(
        @NotBlank String productCode,
        @NotNull @Positive Integer quantity) {
}
```

Controller:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public OrderResponse create(
            @Valid @RequestBody CreateOrderRequest request,
            Principal principal) {
        return orderService.create(request, principal.getName());
    }
}
```

Execution order:

1. The HTTP converter reads the body and uses Jackson to deserialize it into `CreateOrderRequest`.
2. If the JSON has syntax or type errors, the converter throws an error and the controller method is not called.
3. If deserialization succeeds, Spring runs Bean Validation requested by `@Valid`.
4. If constraints fail, Spring typically throws `MethodArgumentNotValidException` and does not call the controller method.
5. If the DTO is valid, the controller invokes the service; the service then checks business rules and permissions.

In Spring Boot, you need the appropriate Bean Validation implementation dependency, usually the validation starter. Adding annotations alone without a provider means validation may not run.

## 18. Handling Jackson Errors and Bean Validation Errors Separately in Spring

You can use `@RestControllerAdvice` to standardize responses:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> handleUnreadableBody(
            HttpMessageNotReadableException exception) {
        ApiError error = new ApiError(
                "INVALID_REQUEST_BODY",
                "Request body is malformed or has an incompatible value",
                List.of()
        );
        return ResponseEntity.badRequest().body(error);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> handleBeanValidation(
            MethodArgumentNotValidException exception) {
        List<FieldErrorDetail> details = exception.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> new FieldErrorDetail(
                        error.getField(),
                        error.getCode(),
                        error.getDefaultMessage()))
                .toList();

        return ResponseEntity.badRequest().body(new ApiError(
                "VALIDATION_FAILED",
                "Request contains invalid values",
                details
        ));
    }
}
```

`HttpMessageNotReadableException` can wrap JSON parse errors, mapping errors, format errors, or other body-reading errors; if you need finer classification, inspect the cause chain carefully and map appropriate Jackson subtypes. Do not assume every error inside the wrapper exception is a syntax error.

`MethodArgumentNotValidException` represents Bean Validation errors on an argument marked `@Valid`. If using method validation or validating service methods via `@Validated`, you may encounter `ConstraintViolationException` or framework-version-specific exceptions.

Keep error responses stable and avoid relying on full internal Jackson messages, as wording may change across versions.

## 19. Business Validation and State Conflict Errors

Business validation typically depends on current data. Example:

```java
public OrderResponse create(CreateOrderRequest request, String username) {
    Product product = productRepository.findByCode(request.productCode())
            .orElseThrow(() -> new ProductNotFoundException(request.productCode()));

    if (!product.isActive()) {
        throw new ProductUnavailableException(product.getCode());
    }

    User user = userRepository.findByUsername(username)
            .orElseThrow(UnauthenticatedUserException::new);

    Order order = orderService.place(user, product, request.quantity());
    return OrderResponse.from(order);
}
```

`ProductNotFoundException`, `ProductUnavailableException`, or inventory errors are not `JsonMappingException`. They describe business state and should have dedicated error codes.

If state can change concurrently, validation and action must execute within a transaction or via an appropriate atomic mechanism. You should not check a condition in the controller and assume it still holds when the service writes data later.

## 20. Using Bean Validation Groups for Multi-Stage DTO Validation

A single DTO may be used across multiple steps with different constraints. Bean Validation groups allow separating them:

```java
public interface CreateChecks {}
public interface UpdateChecks {}
```

```java
public class AccountRequest {
    @NotNull(groups = UpdateChecks.class)
    private Long id;

    @NotBlank(groups = {CreateChecks.class, UpdateChecks.class})
    private String username;

    // getters and setters
}
```

Invoke validation by group:

```java
validator.validate(request, CreateChecks.class);
validator.validate(request, UpdateChecks.class);
```

Groups help distinguish constraints by use case, but you should not turn one DTO into a universal model for every endpoint if contracts differ significantly. Separate DTOs are usually clearer when create and update have different field semantics, especially for missing/null handling.

## 21. Custom Constraints Should Not Depend on Mutable State When Avoidable

You can create a custom `ConstraintValidator` for format rules, such as a product code pattern:

```java
@Target({ElementType.FIELD, ElementType.PARAMETER})
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = ProductCodeValidator.class)
public @interface ValidProductCode {
    String message() default "invalid product code";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

```java
public class ProductCodeValidator
        implements ConstraintValidator<ValidProductCode, String> {

    private static final Pattern FORMAT = Pattern.compile("[A-Z]{2}-[0-9]{2,8}");

    @Override
    public boolean isValid(String value, ConstraintValidatorContext context) {
        return value == null || FORMAT.matcher(value).matches();
    }
}
```

This validator only checks format. It does not query the database to check whether the product code exists. The rule "code must have a valid format" is stable and pure data; the rule "product is active and belongs to the user's tenant" depends on system state and belongs in the service.

If a custom validator requires dependency injection or a repository, control the lifecycle/provider carefully and avoid issuing a separate query per collection element. For multiple codes, batch lookup in the service is usually more efficient.

## 22. Testing Each Layer Independently

To pinpoint which layer produces an error, write focused tests for each stage.

### 22.1. Testing syntax and document framing

```java
@Test
void rejectsMalformedJson() {
    String malformed = "{\"quantity\":2";

    assertThrows(JsonProcessingException.class,
            () -> mapper.readTree(malformed));
}

@Test
void rejectsTrailingRootValue() {
    String twoDocuments = "{\"quantity\":2} {\"quantity\":3}";

    assertThrows(JsonProcessingException.class,
            () -> strictReader.readValue(twoDocuments));
}
```

The second test requires `strictReader` with `FAIL_ON_TRAILING_TOKENS` enabled.

### 22.2. Testing type mapping

```java
@Test
void rejectsObjectWhereIntegerIsExpected() {
    String wrongType = "{\"productCode\":\"KB-01\",\"quantity\":{}}";

    assertThrows(JsonMappingException.class,
            () -> mapper.readValue(wrongType, CreateOrderRequest.class));
}
```

This test should not depend on Bean Validation because the DTO was never created.

### 22.3. Testing Bean Validation

```java
@Test
void rejectsNonPositiveQuantity() throws Exception {
    CreateOrderRequest request = mapper.readValue(
            "{\"productCode\":\"KB-01\",\"quantity\":-1}",
            CreateOrderRequest.class);

    Set<ConstraintViolation<CreateOrderRequest>> violations =
            validator.validate(request);

    assertTrue(violations.stream()
            .anyMatch(v -> v.getPropertyPath().toString().equals("quantity")));
}
```

Jackson succeeds; the validator fails. This test demonstrates that the two layers can produce different outcomes on the same payload.

### 22.4. Testing business rules

```java
@Test
void rejectsOrderWhenInventoryIsInsufficient() {
    when(inventory.availableQuantity("KB-01")).thenReturn(1);

    assertThrows(InsufficientStockException.class,
            () -> orderService.create(
                    new CreateOrderRequest("KB-01", 2, LocalDate.now()),
                    userId));
}
```

This is an application/domain service test. There is no need to set up a JSON parser because the goal is verifying the inventory rule after the request has already become a DTO.

## 23. Full-Pipeline Integration Testing

After unit testing each layer, include integration tests that exercise the real boundary:

- Malformed body returns a parse/bad-request error.
- Syntactically valid JSON with wrong type returns a mapping error.
- Mapped DTO violating `@NotBlank`/`@Positive` returns a validation error.
- Valid DTO lacking permission or sufficient stock returns the corresponding business error.
- Valid request passes all steps and produces the expected result.

With Spring, you can use `MockMvc` or `WebTestClient` to pass through the HTTP converter, Bean Validation, and exception handler. Tests that call controller methods directly bypass part of the HTTP pipeline.

Example test matrix:

| Payload / State | Parse | Mapping | Bean Validation | Business | Result |
|---|---|---|---|---|---|
| JSON missing `}` | Fail | Not run | Not run | Not run | 400 malformed body |
| `quantity` is an object | Pass syntax | Fail | Not run | Not run | 400 invalid type |
| `quantity = -1` | Pass | Pass | Fail | Not run | Validation error |
| `quantity = 2`, stock = 1 | Pass | Pass | Pass | Fail | Insufficient stock |
| `quantity = 2`, in stock, authorized | Pass | Pass | Pass | Pass | Order created |

## 24. Do Not Turn Every Error Into the Same Message

If every error returns `"Invalid JSON"`, clients struggle to know how to fix the request:

- Malformed JSON needs braces/quotes fixed.
- Type mismatch needs the correct JSON token type.
- Constraint violations need corrected values.
- Business conflicts may require choosing another product or retrying later.

Use stable error codes and field paths whenever possible. You do not need to expose Jackson implementation details; translate technical errors into clear API messages.

Example response:

```json
{
  "code": "INVALID_FIELD_TYPE",
  "message": "One or more fields have an incompatible type",
  "errors": [
    {
      "field": "quantity",
      "message": "must be a JSON integer"
    }
  ]
}
```

For business errors:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "message": "The requested quantity is not available",
  "errors": []
}
```

Messages should not reveal internal information such as exact stock counts if policy forbids disclosing them.

## 25. Common Design Mistakes

| Practice | Problem | Better Approach |
|---|---|---|
| Treating successful deserialization as a valid request | DTO may hold null, empty strings, or negative numbers | Run Bean Validation after binding |
| Putting database queries inside deserializers | Binding depends on infrastructure and easily causes N+1 queries | Resolve references in the application service |
| Using `@NotNull` to check JSON syntax | Constraints only run after object creation | Let the Jackson parser handle syntax |
| Using `readTree()` and `asInt()` without checking type | May accept/coerce wrong input types | Check node types or bind a strict DTO |
| Disabling unknown-property failure globally | Hides typos and alters contracts on all endpoints | Use dedicated readers/DTOs per use case |
| Ignoring missing/null distinction | Can accidentally delete or overwrite data | Use a tri-state patch DTO when needed |
| Putting every rule in a custom deserializer | Mixes parsing, binding, validation, and business logic | Separate layers by responsibility |
| Returning stack traces or raw bodies in errors | Can leak sensitive data | Standardize error responses and redact logs |
| Testing only with a self-created unit mapper | Does not reflect production mapper/framework config | Add integration tests via the real converter |
| Not limiting JSON size/depth | Can cause excessive CPU/RAM consumption | Limit HTTP body size and parser constraints |

## 26. Recommended Implementation Workflow

When building an endpoint that accepts JSON, follow this sequence:

1. Define input DTOs and Java types accurately reflecting the JSON contract.
2. Specify strict/tolerant behavior for unknown fields, trailing tokens, duplicate keys, and coercion.
3. Configure necessary Jackson modules, formats, and subtype allowlists.
4. Limit request body size, nesting depth, and string/number lengths as needed.
5. Deserialize into the DTO using a properly configured mapper/reader.
6. Run Bean Validation for requiredness, length, range, format, and nested objects.
7. Run domain/application validation for permissions, state, reference data, and invariants.
8. Perform state changes inside an appropriate transaction or atomic mechanism.
9. Standardize errors by layer so clients know whether to fix the payload or handle a conflict.
10. Test each layer individually and run integration tests through the real pipeline.

## 27. Key Takeaways

JSON syntax checking, type mapping, and business validation are three distinct responsibilities; Bean Validation typically serves as the data-constraint layer between mapping and domain rules. Jackson verifies valid JSON tokens and converts them into Java types according to configuration. Bean Validation checks values on the constructed object. Domain/application services check rules that depend on permissions, state, and system data.

Let each layer handle the category of errors it understands best. Configure Jackson explicitly for syntax/framing and type binding; use DTOs with Bean Validation for constraints; use domain/services for business rules. Testing each layer independently and then running full-pipeline integration tests keeps error classification accurate, contracts maintainable, and business logic cleanly separated from JSON parsing.

# Distinguishing JSON Read Errors from Bean Validation Errors

In a Spring MVC application using Jackson, a JSON request passes through at least two distinct checking stages. First, Spring uses an HTTP message converter and Jackson to read the JSON and instantiate a Java object. Only after the object is created successfully does Bean Validation check constraints such as required fields, lengths, email format, or numeric bounds. The two stages have different purposes and different exceptions.

JSON syntax errors, wrong token types, or failures to construct the DTO are typically reported by Spring via `HttpMessageNotReadableException`. JSON that can be read but violates validation annotations typically leads to `MethodArgumentNotValidException` when the controller uses `@Valid` or `@Validated` appropriately. Starting in Spring Framework 6.1, Spring MVC's built-in method validation may also report `HandlerMethodValidationException`. Service-layer validation via a method-validation proxy may report `ConstraintViolationException` or `MethodValidationException` depending on configuration.

Distinguishing these errors helps the API return consistent statuses and error bodies, log the true root cause, and avoid confusing binding errors with business errors. This lesson focuses on Spring MVC, Jackson Databind, and Bean Validation, with a dedicated note on WebFlux at the end.

## 1. Pipeline from JSON to Controller

For an endpoint accepting JSON, the processing flow is typically:

```text
HTTP request body
       |
       v
Spring HttpMessageConverter
       |
       v
Jackson parser + databinding
       |
       +---- JSON syntax / token / type / creator error
       |                  |
       |                  v
       |       HttpMessageNotReadableException
       |
       v
Java request DTO created
       |
       v
Bean Validation (@Valid / @Validated)
       |
       +---- constraint violations
       |                  |
       |                  v
       |       MethodArgumentNotValidException
       |       or HandlerMethodValidationException
       |
       v
Controller method
       |
       v
Application service / domain rules
```

Jackson must be able to create the DTO before Bean Validation checks the fields on that DTO. If the JSON is broken or a property cannot be converted to its Java type, the controller is typically not invoked and Bean Validation on the DTO does not run.

Example request DTO:

```java
public record CreateUserRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Email
    String email,

    @NotNull
    @Min(18)
    Integer age
) {}
```

The following inputs belong to different layers:

| Request Body | Error Layer | Cause |
|---|---|---|
| `{"displayName":"An"` | JSON parsing | Missing closing brace or invalid JSON structure |
| `{"age":"many"}` | Jackson databinding | String cannot be converted to `Integer` under current configuration |
| `{"email":"not-an-email"}` | Bean Validation | Valid JSON, but `email` violates `@Email` |
| `{"displayName":" ","email":"a@example.test","age":17}` | Bean Validation | JSON binds cleanly, yet violates `@NotBlank`/`@Min` |

The first error encountered in the pipeline usually determines which exception the API receives. If JSON fails to bind, the application cannot collect all Bean Validation violations on the DTO.

## 2. JSON Read Errors: HttpMessageNotReadableException

In Spring MVC, `@RequestBody` is read through an `HttpMessageConverter`. When the converter cannot read the body into the parameter type, Spring typically throws `HttpMessageNotReadableException`.

Common causes:

- Malformed JSON syntax: missing braces, trailing commas, unclosed strings.
- Empty body when the request body is required.
- Token incompatible with target type: string sent for integer, object sent for string.
- Unconvertible values: out-of-range numbers, unknown enum values, badly formatted dates.
- Required creator properties missing or null under configuration.
- Unknown properties rejected when `FAIL_ON_UNKNOWN_PROPERTIES` is enabled.
- Custom deserializers or constructors/factories rejecting input.
- Truncated body, wrong encoding, or mismatched content type/converter.

Malformed JSON example:

```json
{
  "displayName": "An",
  "email": "an@example.test"
```

Wrong type example:

```json
{
  "displayName": "An",
  "email": "an@example.test",
  "age": "twenty"
}
```

Invalid enum value example:

```json
{
  "status": "WAITING_FOR_APPROVAL"
}
```

If the Java enum has no matching constant and the mapper is not configured to handle unknown enum values, Jackson cannot instantiate the DTO.

### 2.1. Underlying Jackson exceptions

`HttpMessageNotReadableException` is a Spring-layer exception. Its underlying cause can be a Jackson exception such as:

| Jackson Exception | Common Meaning |
|---|---|
| `JsonParseException` | Parser cannot read JSON syntax |
| `MismatchedInputException` | Token does not match target data type |
| `InvalidFormatException` | Value format cannot be converted to target type |
| `UnrecognizedPropertyException` | JSON contains an unaccepted property |
| `ValueInstantiationException` | Constructor/factory failed to instantiate the object |
| `JsonMappingException` | General error during mapping |

These exceptions are useful when diagnosing causes, but the API should not couple deeply to internal messages or class names of every Jackson version. Spring provides a more stable exception boundary for controller advice: `HttpMessageNotReadableException`.

### 2.2. Syntactically valid JSON can still fail to read

Not every `HttpMessageNotReadableException` is a JSON syntax error. For example:

```json
{"age": "twenty"}
```

This JSON is valid according to the JSON grammar. The error happens when Jackson tries to convert the string token into `Integer`. Therefore, API responses should use codes like `REQUEST_BODY_UNREADABLE` or `REQUEST_BODY_INVALID` rather than always calling it `MALFORMED_JSON`.

### 2.3. Jackson configuration affects binding results

The exact same JSON can succeed or fail depending on the mapper:

- `FAIL_ON_UNKNOWN_PROPERTIES` decides whether unknown fields are rejected.
- Coercion rules decide whether strings/numbers/booleans are coerced across token types.
- `DeserializationFeature` governs null handling for primitives, unknown enums, and creator properties.
- `@JsonFormat` and the Java Time module govern date/time parsing.
- Custom deserializers can add parsing rules.

Tests must use the application's actual `ObjectMapper`. Do not rely on results from `new ObjectMapper()` if production has a different configuration.

## 3. Bean Validation Errors: MethodArgumentNotValidException

Once Jackson constructs the DTO successfully, Spring invokes Bean Validation if the controller parameter is annotated with `@Valid` or `@Validated`:

```java
@RestController
@RequestMapping("/users")
public class UserController {

    @PostMapping
    public UserView create(
            @Valid @RequestBody CreateUserRequest request) {
        return userService.create(request);
    }
}
```

If the DTO has constraint violations and no `BindingResult`/`Errors` parameter is declared immediately after the validated parameter, Spring MVC typically throws `MethodArgumentNotValidException`.

Example JSON:

```json
{
  "displayName": " ",
  "email": "not-an-email",
  "age": 17
}
```

JSON binds into `CreateUserRequest`. The validator then finds:

- `displayName` violates `@NotBlank`.
- `email` violates `@Email`.
- `age` violates `@Min(18)`.

This is not a JSON read error. Jackson finished its job; the data had valid Java types but failed the declared constraints.

### 3.1. FieldError and ObjectError

`MethodArgumentNotValidException` exposes `BindingResult`:

```java
BindingResult result = exception.getBindingResult();

List<FieldError> fieldErrors = result.getFieldErrors();
List<ObjectError> objectErrors = result.getGlobalErrors();
```

- `FieldError` represents a constraint on a specific field, such as `email` or `age`.
- `ObjectError` represents an object-level constraint, such as two fields `startDate`/`endDate` being inconsistent.

Information typically useful for the response:

- Field or object path.
- Stable validation code.
- Resolved/localized message.

You do not need to return the rejected value. A field might contain a password, token, personal email, or sensitive data.

### 3.2. @Valid and @Validated

`@Valid` is the Jakarta Bean Validation annotation used to trigger cascade validation for objects and nested objects. `@Validated` is Spring's annotation supporting validation groups and used in certain method validation mechanisms.

Nested DTO example:

```java
public record AddressRequest(
    @NotBlank String city,
    @NotBlank String country
) {}

public record CreateCustomerRequest(
    @NotBlank String name,
    @Valid @NotNull AddressRequest address
) {}
```

`@Valid` on `address` instructs the validator to descend into `AddressRequest`. Without `@Valid`, constraints inside `AddressRequest` might not be cascade-checked even though Jackson instantiated the nested object.

`@Valid` does not define constraints itself. It only triggers cascade validation; fields still need `@NotNull`, `@NotBlank`, or appropriate constraints.

### 3.3. Validation groups

A DTO can have different constraints depending on create vs. update operations:

```java
public interface OnCreate {}
public interface OnUpdate {}

public record UserCommand(
    @NotNull(groups = OnUpdate.class)
    Long id,

    @NotBlank(groups = {OnCreate.class, OnUpdate.class})
    String username
) {}
```

The controller can select the group:

```java
@PostMapping
public UserView create(
        @Validated(OnCreate.class) @RequestBody UserCommand command) {
    return userService.create(command);
}

@PutMapping("/{id}")
public UserView update(
        @PathVariable Long id,
        @Validated(OnUpdate.class) @RequestBody UserCommand command) {
    return userService.update(id, command);
}
```

When using groups, tests must confirm the right group is activated. If no group is specified, Bean Validation uses the `Default` group; constraints bound exclusively to other groups will not run automatically.

## 4. Spring MVC Method Validation Starting in Spring 6.1

Starting in Spring Framework 6.1, Spring MVC includes built-in method validation for constraints placed directly on controller method parameters or return values. When method-level validation triggers, the exception can be `HandlerMethodValidationException`.

Example:

```java
@GetMapping("/{id}")
public UserView get(
        @PathVariable @Positive Long id,
        @RequestParam @Min(0) int revision) {
    return userService.get(id, revision);
}
```

If `id` or `revision` violates a constraint, Spring MVC can throw `HandlerMethodValidationException`. This is method-argument-level validation; it differs from Jackson errors when reading a request body.

In a controller method having both a `@Valid` request body and constraints directly on other parameters, built-in method validation may aggregate validation results. Thus, in Spring 6.1+, do not assume every controller validation error is always `MethodArgumentNotValidException`.

### 4.1. Do not confuse method validation with conversion errors

Example:

```http
GET /users/abc
```

If path variable `id` has type `Long`, the string `abc` cannot be converted to `Long`. This is typically a Spring conversion error, such as `MethodArgumentTypeMismatchException`, not Bean Validation.

Conversely:

```http
GET /users/-1
```

The value `-1` converts to `Long` successfully. Then `@Positive` rejects it via method validation.

The difference:

| Input | Result |
|---|---|
| `abc` for a `Long` parameter | Conversion/type mismatch |
| `-1` for a `@Positive Long` parameter | Bean Validation |
| JSON `age` as `"many"` | Jackson databinding failure |
| JSON `age` as `17` with `@Min(18)` | Bean Validation |

### 4.2. @Validated on controllers and Spring MVC 6.1

In older applications, class-level `@Validated` on controllers was commonly used to trigger method validation via an AOP proxy. Spring MVC 6.1 has its own built-in method validation. Spring documentation recommends avoiding class-level `@Validated` on controllers if you want to use the newer built-in mechanism, because class-level `@Validated` can route checks through AOP instead of native MVC handling.

Choose one mechanism matching your Spring version and application configuration. Verify actual exceptions with `MockMvc`; do not write advice catching only one validation exception while missing the other.

## 5. Validation in Services and ConstraintViolationException

Validation can also run in application services, not only in controllers. With proxy-based method validation, a service is typically annotated with `@Validated` and parameters/return values carry constraints:

```java
@Service
@Validated
public class TransferService {

    public TransferReceipt transfer(
            @NotNull @Valid TransferCommand command) {
        // Application use case
        return execute(command);
    }
}
```

When Spring method validation is configured via `MethodValidationPostProcessor`, method constraint violations can be reported with `ConstraintViolationException`. With Spring Framework 6.1+ adaptation settings, applications may use `MethodValidationException` to receive method-validation result structures.

Do not treat every `ConstraintViolationException` as a JSON read error. It can originate from a service method, scheduled job, or any point invoking a validator. If the exception occurs after the controller successfully bound the request, the cause belongs to validation at the service/domain boundary.

### 5.1. Distinguishing input validation from business rules

Bean Validation fits local constraints:

- Required fields.
- String length.
- Numeric ranges.
- Email or code formats.
- Cross-field relationships within the same DTO.

Business rules usually require state outside the DTO:

- Does the user have permission to edit the resource?
- Is the account active?
- Is the current balance sufficient?
- Is the username already taken by someone else?
- Has the order already transitioned to another state?

Do not turn every business rule into Bean Validation just to have a single exception type. Rules needing databases, actors, or transactions should be checked inside application/domain services with dedicated business exceptions.

## 6. BindingResult: Handling Validation Errors Directly in the Controller

If a controller needs to handle validation errors itself, declare `BindingResult` or `Errors` immediately after the parameter being validated:

```java
@PostMapping
public ResponseEntity<?> create(
        @Valid @RequestBody CreateUserRequest request,
        BindingResult bindingResult) {

    if (bindingResult.hasErrors()) {
        return ResponseEntity.badRequest()
            .body(toValidationResponse(bindingResult));
    }

    return ResponseEntity.ok(userService.create(request));
}
```

When Bean Validation fails, Spring can populate `BindingResult` so the controller decides the response. Parameter order matters: `BindingResult` must immediately follow the validated argument.

`BindingResult` does not catch Jackson parse/binding errors. If malformed syntax or wrong types prevent instantiating the DTO, `HttpMessageNotReadableException` is still thrown before there is a `BindingResult` for the controller to inspect.

Therefore, even when using `BindingResult`, the application still needs an exception handler for `HttpMessageNotReadableException`. If endpoint-specific handling is unnecessary, `@RestControllerAdvice` usually keeps controllers cleaner and responses uniform.

## 7. Building Stable Error Responses with @RestControllerAdvice

Never return stack traces or internal exception messages directly to clients. Build a response contract with stable error codes, safe messages, and a list of field violations where appropriate.

Example record:

```java
public record FieldViolation(
    String field,
    String code,
    String message
) {}
```

You can use `ProblemDetail` from Spring Framework 6+:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> handleUnreadableBody(
            HttpMessageNotReadableException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "Request body is missing or cannot be read."
        );
        problem.setTitle("Invalid request body");
        problem.setProperty("code", "REQUEST_BODY_UNREADABLE");

        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleBeanValidation(
            MethodArgumentNotValidException exception) {

        List<FieldViolation> violations =
            exception.getBindingResult().getFieldErrors().stream()
                .map(error -> new FieldViolation(
                    error.getField(),
                    Objects.toString(error.getCode(), "invalid"),
                    Objects.toString(error.getDefaultMessage(),
                        "Invalid value.")
                ))
                .toList();

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "One or more request fields are invalid."
        );
        problem.setTitle("Validation failed");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("errors", violations);

        return ResponseEntity.badRequest().body(problem);
    }
}
```

A JSON read error response might look like:

```json
{
  "type": "about:blank",
  "title": "Invalid request body",
  "status": 400,
  "detail": "Request body is missing or cannot be read.",
  "code": "REQUEST_BODY_UNREADABLE"
}
```

A Bean Validation response might look like:

```json
{
  "type": "about:blank",
  "title": "Validation failed",
  "status": 400,
  "detail": "One or more request fields are invalid.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "email",
      "code": "Email",
      "message": "must be a well-formed email address"
    },
    {
      "field": "age",
      "code": "Min",
      "message": "must be greater than or equal to 18"
    }
  ]
}
```

Specific messages depend on the validation provider, message bundle, and locale. For long-lived API contracts, rely on application-controlled error codes; messages can then be localized or adjusted without forcing clients to parse text.

### 7.1. Handling HandlerMethodValidationException

With Spring MVC 6.1+, add a dedicated handler if controllers use built-in method validation:

```java
@ExceptionHandler(HandlerMethodValidationException.class)
ResponseEntity<ProblemDetail> handleMethodValidation(
        HandlerMethodValidationException exception) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST,
        "One or more method arguments are invalid."
    );
    problem.setTitle("Validation failed");
    problem.setProperty("code", "METHOD_ARGUMENT_VALIDATION_FAILED");

    return ResponseEntity.badRequest().body(problem);
}
```

This example returns a general response to avoid coupling the error contract tightly to Spring's internal API. If you need a list of fields/parameters, iterate `getAllValidationResults()` and `getResolvableErrors()`, or use the visitor API of `HandlerMethodValidationException`. Extraction details depend on Spring version; write tests for request parameters, path variables, and cascaded request bodies.

### 7.2. Handling ConstraintViolationException at the service boundary

If service method validation is enabled, you can map `ConstraintViolationException` to a validation response when it originates from user input:

```java
@ExceptionHandler(ConstraintViolationException.class)
ResponseEntity<ProblemDetail> handleConstraintViolation(
        ConstraintViolationException exception) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST,
        "One or more supplied values are invalid."
    );
    problem.setTitle("Validation failed");
    problem.setProperty("code", "CONSTRAINT_VIOLATION");

    return ResponseEntity.badRequest().body(problem);
}
```

Do not assume every `ConstraintViolationException` is a client error. Some violations can stem from internal bugs or invalid data from another system. Identify the source and error contract; if service validation does not directly reflect the request, a different log/response may be needed instead of always returning 400.

### 7.3. Handling BindException and other parameter errors

`BindException` typically relates to `@ModelAttribute` binding/validation. `MethodArgumentTypeMismatchException` typically relates to query parameter or path variable conversion. `MissingRequestParameterException` and `MissingRequestHeaderException` are other request contract errors.

Do not lump everything into `HttpMessageNotReadableException`. Handle errors by boundary so response codes remain accurate:

| Exception | Example | Category |
|---|---|---|
| `HttpMessageNotReadableException` | Malformed JSON body or wrong types | Body parsing/binding |
| `MethodArgumentNotValidException` | JSON DTO violates `@NotBlank` | DTO Bean Validation |
| `HandlerMethodValidationException` | `@Positive` on path/query/body method argument in Spring MVC 6.1+ | Method validation |
| `ConstraintViolationException` | Service method validation via proxy | Method/service validation |
| `BindException` | `@ModelAttribute` binding/validation | Model binding |
| `MethodArgumentTypeMismatchException` | `/users/abc` for `Long id` | Parameter conversion |
| `MissingServletRequestParameterException` | Missing required query parameter | Request contract |

## 8. Do Not Return Rejected Values or Raw JSON to Clients

`FieldError` provides `getRejectedValue()`, but you should not include it in responses by default. It may contain:

- Passwords or password reset tokens.
- Access tokens, API keys, or secrets.
- Emails, phone numbers, or personal data.
- Document contents or sensitive business data.

Likewise, never return Jackson's `exception.getMessage()` verbatim to clients. Messages can include input values, internal class names, Java paths, or configuration details. Use generic messages and stable error codes; record selective details in internal logs.

Logs should include correlation/request ID, HTTP route, exception category, and safe paths/properties. Avoid logging full bodies in production, especially on endpoints accepting credentials or personal data.

### 8.1. Should you extract field paths from Jackson exceptions?

Jackson's `JsonMappingException` includes a path reference identifying the offending property, such as `age` or `items[2].price`. This can be helpful for logs and diagnostic responses.

However:

- Not every cause is a `JsonMappingException`.
- Paths may reflect Java property names or internal metadata.
- Parser syntax errors may have no field path.
- Messages/paths may vary across Jackson versions.
- Return paths only when they do not reveal sensitive internal structure.

If an API needs consistent field paths, build an explicit mapping from exception categories and test it against your managed Jackson version. Never parse message strings with regex to determine field names.

## 9. Processing Order and What Does Not Run When Binding Fails

Consider this body:

```json
{
  "displayName": "An",
  "email": "wrong",
  "age": "many"
}
```

If `age` cannot convert to `Integer`, Jackson cannot construct a complete `CreateUserRequest`. Spring throws `HttpMessageNotReadableException`. The validator does not run on this DTO, so the API does not report `@Email` and other constraints in the same request.

If `age` is sent as `17`:

```json
{
  "displayName": "An",
  "email": "wrong",
  "age": 17
}
```

Jackson can instantiate the DTO. Bean Validation runs and can report multiple violations at once: invalid email format and `age` less than 18.

This is why tests must separate:

1. Body cannot be deserialized.
2. Body deserializes cleanly but fails validation.
3. Body deserializes and validates successfully.

Do not write a single test asserting only status 400 for all three cases; such a test does not prove the application classifies causes correctly.

## 10. Testing with MockMvc

`MockMvc` tests the full Spring MVC pipeline: HTTP request, message converter/Jackson, Bean Validation, controller advice, and response. It is the right place to verify that both error categories produce distinct error codes.

Slice test example:

```java
@WebMvcTest(UserController.class)
@Import(ApiExceptionHandler.class)
class UserControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    UserService userService;

    @Test
    void malformedJsonReturnsUnreadableBodyCode() throws Exception {
        mockMvc.perform(post("/users")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                .value("REQUEST_BODY_UNREADABLE"));

        verifyNoInteractions(userService);
    }

    @Test
    void wrongJsonTypeReturnsUnreadableBodyCode() throws Exception {
        mockMvc.perform(post("/users")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "displayName": "An",
                      "email": "an@example.test",
                      "age": "many"
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                .value("REQUEST_BODY_UNREADABLE"));

        verifyNoInteractions(userService);
    }

    @Test
    void beanValidationFailureReturnsValidationCode() throws Exception {
        mockMvc.perform(post("/users")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "displayName": " ",
                      "email": "not-an-email",
                      "age": 17
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                .value("VALIDATION_FAILED"))
            .andExpect(jsonPath("$.errors").isArray())
            .andExpect(jsonPath("$.errors.length()").value(3));

        verifyNoInteractions(userService);
    }
}
```

This example uses `@MockBean` as is common in Spring Boot tests. Newer Spring Boot versions may use Spring Test's newer mock-bean annotation. The test illustrates the contract; adapt fixtures, service methods, and responses to your project.

### 10.1. Why verifyNoInteractions matters

For both JSON read errors and Bean Validation errors, the controller method must not invoke the application service. This assertion confirms errors are rejected before business side effects occur.

If a test checks only status 400, the service might still have been invoked prior to error handling in a misordered custom flow. Verifying interactions protects the boundary between input validation and use-case execution.

### 10.2. Verifying specific field errors

Beyond the top-level error code, tests can verify individual fields:

```java
mockMvc.perform(post("/users")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "displayName": "An",
              "email": "invalid",
              "age": 17
            }
            """))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.errors[*].field",
        hasItems("email", "age")));
```

Do not depend on the ordering of field errors unless ordering is part of the API contract. If clients expect deterministic order, sort by field/code before returning the response and test that rule.

## 11. Testing Jackson and the Validator Independently

`MockMvc` verifies integration. Independent unit tests help isolate bugs faster.

### 11.1. Jackson tests check binding only

```java
class CreateUserRequestBindingTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsValidJsonIntoDto() throws Exception {
        CreateUserRequest request = mapper.readValue(
            """
            {
              "displayName": "An",
              "email": "an@example.test",
              "age": 20
            }
            """,
            CreateUserRequest.class
        );

        assertEquals("An", request.displayName());
        assertEquals("an@example.test", request.email());
        assertEquals(20, request.age());
    }

    @Test
    void rejectsWrongTokenType() {
        assertThrows(JsonProcessingException.class, () ->
            mapper.readValue(
                """
                {
                  "displayName": "An",
                  "email": "an@example.test",
                  "age": "many"
                }
                """,
                CreateUserRequest.class
            )
        );
    }
}
```

Jackson tests do not automatically run Bean Validation merely because the DTO carries `@NotBlank` or `@Email`. If JSON is valid while the email is malformed, `readValue` still returns the DTO; the validator must be invoked in its own test or through Spring MVC integration.

### 11.2. Validator tests check constraints only

```java
class CreateUserRequestValidationTest {
    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void reportsAllInvalidFields() {
        CreateUserRequest request =
            new CreateUserRequest(" ", "not-an-email", 17);

        Set<ConstraintViolation<CreateUserRequest>> violations =
            validator.validate(request);

        assertEquals(3, violations.size());
        assertTrue(violations.stream()
            .anyMatch(v -> v.getPropertyPath().toString()
                .equals("displayName")));
        assertTrue(violations.stream()
            .anyMatch(v -> v.getPropertyPath().toString()
                .equals("email")));
        assertTrue(violations.stream()
            .anyMatch(v -> v.getPropertyPath().toString()
                .equals("age")));
    }
}
```

This test constructs the DTO directly and does not test JSON parsing. That is intentional: it isolates the validator from Jackson. In practice, reuse the Spring-managed `Validator` rather than instantiating a new factory in every test.

### 11.3. Integration tests verify actual exceptions

When you need to verify which exact exception Spring MVC throws for a specific version, message converter setup, and method signature, use `MockMvc`. A Jackson unit test cannot prove how Spring wraps errors, and a Validator unit test cannot prove the controller triggered validation.

## 12. Commonly Misclassified Errors

Some request errors fall outside the two main categories:

| Scenario | Common Spring Exception | Meaning |
|---|---|---|
| Malformed JSON body | `HttpMessageNotReadableException` | Jackson parse failure |
| Valid JSON with wrong token type | `HttpMessageNotReadableException` | Jackson binding failure |
| DTO violates `@NotBlank` | `MethodArgumentNotValidException` or `HandlerMethodValidationException` | Bean Validation |
| Path variable fails conversion to `Long` | `MethodArgumentTypeMismatchException` | Spring conversion |
| Required query parameter missing | `MissingServletRequestParameterException` | Request contract |
| Unsupported `Content-Type` | `HttpMediaTypeNotSupportedException` | HTTP media type negotiation |
| `Accept` has no matching representation | `HttpMediaTypeNotAcceptableException` | Response negotiation |
| `@ModelAttribute` bind/validate fails | `BindException` or `MethodArgumentNotValidException` depending on flow | Model binding/validation |
| Service method parameter violates constraint | `ConstraintViolationException` or `MethodValidationException` | Method validation |

In particular, an unsupported `Content-Type` is not a JSON syntax error. If a client sends XML to an endpoint accepting only JSON, the error belongs to media type handling. Let a dedicated handler or Spring's default handling return `415` accurately.

## 13. Choosing HTTP Status Codes

Spring MVC commonly returns `400 Bad Request` for:

- `HttpMessageNotReadableException`.
- `MethodArgumentNotValidException`.
- `HandlerMethodValidationException` when input validation fails.
- Many request parameter conversion/binding errors.

`400` is widely used because the request cannot be processed under the contract. Some APIs choose `422 Unprocessable Content` for syntactically parsed data that fails semantic validation. Either approach works if the contract is consistent and documented.

If you choose `422`:

- JSON syntax errors or wrong token types should still be `400`.
- Bean Validation after successful binding can be `422`.
- Clients must know the distinction without relying on message text.
- Every endpoint must follow the same policy.

Do not change HTTP status codes merely because exception classes differ. Base them on the semantics the API publishes to clients.

## 14. Handling Detailed Parse Errors Without Leaking Data

You can classify causes in internal logs:

```java
Throwable cause = exception;
while (cause.getCause() != null && cause.getCause() != cause) {
    cause = cause.getCause();
}

log.warn(
    "Unreadable request body: route={}, causeType={}",
    request.getRequestURI(),
    cause.getClass().getSimpleName()
);
```

This snippet illustrates identifying the root cause type; production code should bound loop depth and include appropriate logger/context. Never log raw bodies or full exception messages by default.

If you want to classify parser syntax errors vs. databinding type mismatches for metrics:

- Check whether the cause chain contains `JsonParseException`.
- Check whether the cause chain contains `MismatchedInputException`/`InvalidFormatException`.
- Keep a fallback category for other mapping errors.
- Do not assume the cause chain always has the same depth or exception wrapper.

Metrics should use low-cardinality labels such as `parse`, `bind`, `validation`, `conversion`. Never use raw field values, request IDs, or messages as metric labels.

## 15. Message Localization and Error Codes

Bean Validation supports message templates:

```java
public record CreateUserRequest(
    @NotBlank(message = "{user.displayName.required}")
    String displayName,

    @Email(message = "{user.email.invalid}")
    String email
) {}
```

A resource bundle can provide localized messages:

```properties
user.displayName.required=Display name is required.
user.email.invalid=Email address is invalid.
```

Spring can resolve messages via `MessageSource` and the request locale. If error responses must support multiple languages, use resolved messages rather than manually concatenating annotation strings.

However, messages are presentation content. Clients should rely on stable codes like `USER_DISPLAY_NAME_REQUIRED` or `VALIDATION_FAILED`, not parse English sentences. You can map default constraint codes (`NotBlank`, `Email`, `Min`) to application codes if the API needs a stricter contract.

## 16. WebFlux Has Different Exception Boundaries

This lesson focuses on the Spring MVC Servlet stack. In Spring WebFlux, common exceptions have different names:

- `ServerWebInputException` for unreadable/unconvertible input in WebFlux.
- `WebExchangeBindException` for WebFlux binding/validation errors.

Do not copy an MVC handler verbatim and expect WebFlux to throw the same exception types. If an application uses both MVC and WebFlux, define a shared error contract while implementing separate adapters/handlers for each stack, and test with `MockMvc` and `WebTestClient` respectively.

## 17. Common Mistakes When Configuring Exception Handling

| Symptom | Cause | Fix |
|---|---|---|
| Malformed JSON returns 500 | `HttpMessageNotReadableException` unhandled or advice not scanned | Add handler in `@RestControllerAdvice` and test with `MockMvc`. |
| Wrong JSON type is labeled Bean Validation | All request errors merged into one handler | Handle `HttpMessageNotReadableException` separately. |
| `@NotBlank` does not run | Missing `@Valid`/`@Validated` or missing cascade `@Valid` | Check controller signature and validation provider. |
| Nested DTO is not validated | Missing `@Valid` on nested property | Add cascade validation and test nested violations. |
| Controller receives DTO and calls service even when invalid | `BindingResult` not checked | Check `hasErrors()` before calling service. |
| Spring 6.1 returns unexpected validation exception | Method-level constraints or AOP `@Validated` on controller | Identify active validation mechanism and handle `HandlerMethodValidationException`. |
| Service `ConstraintViolation` returned as JSON parse error | Overly broad catch or status-only classification | Separate service/method validation from message conversion. |
| Response leaks passwords/rejected values | Returning full `FieldError` or exception message | Return only controlled field/code/message. |
| Wrong `Content-Type` returns unclear error | Media type error merged into body parse error | Keep `HttpMediaTypeNotSupportedException` handling separate. |
| Tests assert only status 400 | Fails to verify exact error layer | Assert error code and verify service was not invoked. |

## 18. Implementation Workflow

1. Create dedicated request DTOs with field types and Bean Validation constraints.
2. Ensure the production Jackson mapper has defined module, coercion, and unknown-property policies.
3. Put `@Valid` or `@Validated` on `@RequestBody`; add `@Valid` on nested DTOs.
4. Identify the Spring version and method-validation mechanism in use.
5. Handle `HttpMessageNotReadableException` as a body read/binding error.
6. Handle `MethodArgumentNotValidException` for DTO validation.
7. On Spring MVC 6.1+, consider `HandlerMethodValidationException` for method argument validation.
8. For service method validation, handle `ConstraintViolationException`/`MethodValidationException` and distinguish their origin.
9. Use `@RestControllerAdvice` to standardize error codes, statuses, and response shapes.
10. Never return raw exception messages, rejected values, or request bodies.
11. Write `MockMvc` tests for malformed JSON, wrong token types, Bean Validation failures, and valid requests.
12. Verify the application service is not called when binding or validation fails.
13. Separately test conversion errors, media type errors, and validation groups.
14. Keep error contracts consistent across endpoints and document status codes in the API specification.

JSON read errors and Bean Validation errors occur at two separate stages. `HttpMessageNotReadableException` indicates Spring/Jackson could not construct an object from the body; `MethodArgumentNotValidException` indicates the object was constructed yet violated constraints. Spring MVC 6.1 adds `HandlerMethodValidationException` for built-in method validation, while service method validation has its own exception boundaries. Classifying errors by their exact stage lets the API return safe errors, helps clients tell syntax/type mistakes apart from invalid values, and ensures application services execute only after requests pass all required input checks.

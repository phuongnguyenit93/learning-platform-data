# Standardizing Mapping Error Responses Without Exposing Internal Structure

In a Spring application, JSON requests are typically read by Jackson before the controller method is called. If the body has invalid syntax, cannot map to the DTO, or contains unconvertible values, Spring MVC usually wraps the Jackson failure in `HttpMessageNotReadableException`. If the application returns the raw exception message, stack trace, class names, or internal property paths to clients, the response can expose implementation structure and unnecessary details.

A well-designed API needs a **stable error contract**: an appropriate HTTP status, a machine-handleable error code, a concise public message, a field path only when safe, and a request/correlation ID for looking up internal logs. Technical details belong on the server side, where access controls and data protection policies apply.

In Spring MVC, error handling can be centralized with `@RestControllerAdvice` returning `ProblemDetail` or a uniform error DTO. The key is classifying errors by origin, exposing only explicitly allowed details, and avoiding turning every exception into a 400 error.

## 1. Why Should You Never Return Jackson Exceptions Directly?

A mapping error can contain many internal details:

- Java class and package names.
- DTO property or field names.
- Constructor, creator parameter, or setter names.
- Target Java types such as `BigDecimal`, `LocalDate`, or enum implementations.
- Invalid input values.
- File paths, line numbers, or library details.
- Stack traces and call stack structure.
- Custom deserializer or module details.

Example of what NOT to return to clients:

~~~json
{
  "error": "com.fasterxml.jackson.databind.exc.InvalidFormatException",
  "message": "Cannot deserialize value of type `java.time.LocalDate` from String \"not-a-date\": Failed to deserialize java.time.LocalDate",
  "path": "com.example.internal.api.CreateOrderRequest[\"deliveryDate\"]"
}
~~~

This response leaks internal packages, Java types, field names, and input values. It also forces clients to depend on Jackson's messages, which can change across versions.

A better public response:

~~~json
{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "The request body contains a value in an unsupported format.",
  "code": "INVALID_REQUEST",
  "requestId": "req-7f3a2"
}
~~~

Clients only need to know the request is invalid and receive a code to display or handle. Operations teams use `requestId` to locate the detailed exception in internal logs.

## 2. Separating Syntax Errors, Mapping Errors, and Business Errors

Not all JSON-related errors are the same.

| Error Category | Example | Typical Handling |
|---|---|---|
| JSON syntax | Missing brace, stray comma, unclosed string | `400 Bad Request` |
| Databinding/type mismatch | String cannot convert to date or number | `400 Bad Request` |
| Unknown property | JSON has field unsupported by DTO in strict mode | `400` or custom compatibility policy |
| Validation | Missing field, length exceeded, negative quantity | `400` or `422` per API contract |
| Unsupported media type | `Content-Type` not accepted by endpoint | `415 Unsupported Media Type` |
| Payload too large | Body exceeds transport limit | `413 Payload Too Large` |
| Server mapping/configuration | Misconfigured serializer, DTO definition, or module | `500 Internal Server Error` |
| Business conflict | Resource already exists or state transition disallowed | `409 Conflict` or contract status |

Spring MVC typically reads bodies via `HttpMessageConverter`. For JSON, the converter uses Jackson. If Jackson cannot read the body, the failure happens before the controller receives the DTO and is represented by Spring as `HttpMessageNotReadableException`.

Conversely, an error occurring in a business service after the controller has received the DTO should not be classified as a JSON error. Separate these layers to avoid returning wrong statuses or masking server-side bugs.

## 3. Using @RestControllerAdvice as a Centralized Handler

`@RestControllerAdvice` applies across controllers and writes response bodies automatically. It is the right place to standardize HTTP errors:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ProblemDetail> handleUnreadableBody(
            HttpMessageNotReadableException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "The request body is invalid."
        );

        problem.setTitle("Invalid request");
        problem.setType(URI.create(
            "https://api.example.test/problems/invalid-request"
        ));
        problem.setProperty("code", "INVALID_REQUEST");

        return ResponseEntity.badRequest().body(problem);
    }
}
~~~

This is a basic example for Spring Framework 6 and later, where the `ProblemDetail` API exists. Spring Boot 3 uses Spring Framework 6. For older Spring applications, use a custom error DTO returned via `ResponseEntity`.

Do not create a new `ObjectMapper` inside the exception handler. The handler merely constructs a standardized response; the mapper configured by Spring for reading requests remains managed at the MVC layer.

## 4. ProblemDetail and RFC 7807

Spring's `ProblemDetail` represents problem responses per RFC 7807. Standard fields include:

| Field | Meaning |
|---|---|
| `type` | URI identifying the problem type |
| `title` | Short, stable summary |
| `status` | HTTP status |
| `detail` | Public explanation for this specific occurrence |
| `instance` | URI referencing the occurrence |
| Extension properties | Error code, request ID, or public metadata |

Example:

~~~java
ProblemDetail problem =
    ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);

problem.setType(URI.create(
    "https://api.example.test/problems/invalid-request"
));
problem.setTitle("Invalid request");
problem.setDetail("The request body could not be processed.");
problem.setProperty("code", "INVALID_REQUEST");
problem.setProperty("requestId", requestId);
~~~

Spring can serialize `ProblemDetail` to JSON with an appropriate content type such as `application/problem+json` depending on message converter configuration and framework version.

Extension fields should have stable names and meanings. Never put exception class names, stack traces, Java packages, or raw Jackson messages into properties.

`type` should be a stable URI pointing to documentation describing the error type; there is no need to generate a unique URI per request. If `instance` is used, reference the occurrence without embedding query strings, tokens, or sensitive data.

## 5. Designing Stable Error Codes

HTTP statuses indicate the outcome category at the protocol level; error codes let clients distinguish specific failures.

Example:

| Code | HTTP Status | Public Meaning |
|---|---:|---|
| `INVALID_JSON` | 400 | Body is not valid JSON |
| `INVALID_REQUEST` | 400 | Body does not match endpoint contract |
| `INVALID_FIELD_VALUE` | 400 | A value has an unsupported format |
| `VALIDATION_FAILED` | 400 or 422 | Data fails constraints |
| `UNSUPPORTED_MEDIA_TYPE` | 415 | `Content-Type` is not supported |
| `PAYLOAD_TOO_LARGE` | 413 | Request exceeds size limit |
| `INTERNAL_ERROR` | 500 | Server-side processing error |

Pick one convention and apply it consistently. If the API uses 400 for all validation errors, do not switch a subset of endpoints to 422 arbitrarily. You may use `422 Unprocessable Content` if the API contract explicitly defines syntactically valid requests whose contents cannot be processed, provided clients are informed and documentation is consistent.

Never use human-readable messages as error codes. Messages change by locale or wording; codes should be stable constants clients can switch on.

## 6. HttpMessageNotReadableException Is the Common Entry Point

When Jackson cannot read a request body, Spring MVC typically throws `HttpMessageNotReadableException`. The underlying cause can be:

- `JsonParseException`: JSON syntax error.
- `JsonMappingException`: failure mapping into Java types.
- `InvalidFormatException`: value cannot convert to the target type.
- `UnrecognizedPropertyException`: unrecognized property.
- `StreamConstraintsException`: parser limit exceeded.
- An `IOException` from the input source or a custom deserializer.

Do not inspect `HttpMessageNotReadableException`'s message to classify the error. Its message usually embeds text from nested exceptions and can change across Jackson versions.

You can traverse the cause chain to classify by exception type:

~~~java
static <T extends Throwable> T findCause(
        Throwable error,
        Class<T> expectedType) {

    Set<Throwable> visited =
        Collections.newSetFromMap(new IdentityHashMap<>());

    Throwable current = error;

    while (current != null && visited.add(current)) {
        if (expectedType.isInstance(current)) {
            return expectedType.cast(current);
        }
        current = current.getCause();
    }

    return null;
}
~~~

Using an identity set prevents infinite loops if a custom exception has an unusual cause cycle. Inside the handler, you can inspect a few known exception types and map them to public error codes.

You do not need to classify every Jackson subclass. If no specific type matches, return a general invalid-request response and keep details in logs.

## 7. Distinguishing JSON Syntax Errors from Mapping Errors

You can classify at a practical level of granularity:

~~~java
@ExceptionHandler(HttpMessageNotReadableException.class)
public ResponseEntity<ProblemDetail> handleUnreadableBody(
        HttpMessageNotReadableException exception) {

    JsonParseException parseError =
        findCause(exception, JsonParseException.class);

    StreamConstraintsException constraintError =
        findCause(exception, StreamConstraintsException.class);

    if (constraintError != null) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "INVALID_REQUEST",
            "The request body exceeds an allowed structure or value limit."
        );
    }

    if (parseError != null) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "INVALID_JSON",
            "The request body is not valid JSON."
        );
    }

    return problem(
        HttpStatus.BAD_REQUEST,
        "INVALID_REQUEST",
        "The request body does not match the expected format."
    );
}
~~~

A `problem` helper can build `ProblemDetail` with shared `type`, `title`, and `code`:

~~~java
private ResponseEntity<ProblemDetail> problem(
        HttpStatus status,
        String code,
        String detail) {

    ProblemDetail body =
        ProblemDetail.forStatusAndDetail(status, detail);

    body.setTitle(status.getReasonPhrase());
    body.setProperty("code", code);

    return ResponseEntity.status(status).body(body);
}
~~~

In real code, add the request ID from a dedicated provider. This example never returns exception messages or raw values to clients.

Not every `JsonParseException` needs a distinct message. Classification should help clients take useful action rather than creating dozens of implementation-coupled error codes.

## 8. StreamConstraintsException Needs Bounded Public Messages

When Jackson Core is configured with `StreamReadConstraints`, the parser can reject strings, numbers, or nested structures exceeding limits.

Example:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(80)
    .maxStringLength(500_000)
    .maxNumberLength(500)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();
~~~

If a client sends a payload exceeding a limit, avoid returning raw messages like `"String value length exceeds the maximum allowed"` if you do not wish to disclose internal policy thresholds. Instead return:

~~~json
{
  "code": "INVALID_REQUEST",
  "title": "Invalid request",
  "detail": "The request body exceeds an allowed limit.",
  "status": 400
}
~~~

If the limit is total body bytes enforced at the gateway/server, `413` is usually more appropriate. If the limit is parser nesting or token bounds, `400` can be retained per API contract. Align classification across gateway and clients.

Do not automatically turn every `StreamConstraintsException` into `413` when the limit is not total body size.

## 9. Unknown Properties and Untrusted Field Names

When `FAIL_ON_UNKNOWN_PROPERTIES` is enabled, Jackson can throw `UnrecognizedPropertyException`. This exception may contain the property name sent by the client.

That name is untrusted data. It can be arbitrarily long, contain control characters, hold sensitive data accidentally sent by the client, or match internal field names.

Do not echo arbitrary property names into responses or unbounded logs. The safe default is a generic error:

~~~json
{
  "code": "INVALID_REQUEST",
  "detail": "The request contains a field that is not supported."
}
~~~

If the API needs to identify fields, use a public field allowlist. For example, mapping internal properties to published wire names:

~~~java
private static final Map<String, String> PUBLIC_FIELD_NAMES =
    Map.of(
        "deliveryDate", "deliveryDate",
        "quantity", "quantity"
    );

static Optional<String> publicFieldName(String internalName) {
    return Optional.ofNullable(PUBLIC_FIELD_NAMES.get(internalName));
}
~~~

If no mapping exists, omit the field name. Never assume the property name inside the exception matches the public JSON name; mix-ins, naming strategies, and aliases can make wire names differ from Java names.

## 10. InvalidFormatException and Input Values

`InvalidFormatException` can contain the unconvertible value and target type.

Suppose a client sends:

~~~json
{
  "deliveryDate": "tomorrow-ish"
}
~~~

Jackson may report it cannot convert the string to `LocalDate`. Never return `getValue()` or `getTargetType().getName()` to clients. The value could contain tokens, PII, or large data; the target type exposes internal model classes.

You can return a controlled public field path and a generic message:

~~~json
{
  "code": "INVALID_FIELD_VALUE",
  "detail": "A field contains a value in an unsupported format.",
  "field": "deliveryDate"
}
~~~

If the field is not in the public allowlist, omit the `field` property from the response and return `INVALID_REQUEST`.

If the API needs to state the expected format, use contract phrasing such as `"must be a date in YYYY-MM-DD format"`, never Java class names.

## 11. Do Not Return JsonMappingException.getPath() Directly

`JsonMappingException` can provide a path containing field names and indices. Paths are useful for internal debugging, yet they are not always safe to expose publicly.

For example, an internal path might contain Java property names instead of wire names, nested classes or properties unpublished by the public API, client-supplied dynamic map keys, huge indices, or very long field chains.

Use the path for internal log investigation, while public field paths should be built via an allowlist. If nested paths must be returned, map every segment against the public schema and cap segment count and length.

Do not call `exception.getPathReference()` and embed the raw string into responses. That string is generated from mapping metadata and may include client-controlled property names or keys.

## 12. Standardizing Bean Validation Errors

Validation errors typically occur after Jackson constructs the DTO. In Spring MVC, `@Valid` or `@Validated` on a request body can produce `MethodArgumentNotValidException`.

Controller example:

~~~java
@PostMapping("/orders")
public OrderResponse createOrder(
        @Valid @RequestBody CreateOrderRequest request) {
    return orderService.create(request);
}
~~~

DTO:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerName,
    @Min(1) @Max(100) int quantity
) {}
~~~

The handler can convert `FieldError` entries into a public error list:

~~~java
@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> handleValidation(
        MethodArgumentNotValidException exception) {

    List<Map<String, String>> errors =
        exception.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(this::toPublicFieldError)
            .filter(Objects::nonNull)
            .limit(20)
            .toList();

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST,
        "One or more fields failed validation."
    );
    problem.setTitle("Validation failed");
    problem.setProperty("code", "VALIDATION_FAILED");
    problem.setProperty("errors", errors);

    return ResponseEntity.badRequest().body(problem);
}
~~~

Cap the number of returned errors so a request with thousands of violations does not produce a massive response. Never return the full `BindingResult` or exception object.

## 13. Producing Public Validation Messages Instead of Default Messages

`FieldError.getDefaultMessage()` can contain internal messages, constraint names, placeholders, or content interpolated from input data. Avoid exposing default messages directly in public APIs by default.

Map validation codes to public messages:

~~~java
private Map<String, String> toPublicFieldError(FieldError error) {
    Optional<String> field = publicFieldName(error.getField());

    if (field.isEmpty()) {
        return null;
    }

    String code = error.getCode();

    String message = switch (code == null ? "" : code) {
        case "NotBlank", "NotNull" -> "This field is required.";
        case "Size" -> "This field has an invalid length.";
        case "Min", "Max", "Positive" ->
            "This field is outside the allowed range.";
        case "Email" -> "This field must contain a valid email address.";
        default -> "This field is invalid.";
    };

    return Map.of(
        "field", field.get(),
        "code", safeValidationCode(code),
        "message", message
    );
}
~~~

The `safeValidationCode` helper should return an allowlisted code, not arbitrary class names or messages—for example `REQUIRED`, `INVALID_LENGTH`, `OUT_OF_RANGE`, and `INVALID_FORMAT`.

Never include rejected values in responses. An email error does not need to echo the email; a password error must never return the password; an account number error must never display the submitted value.

## 14. Distinguishing Deserialization Errors from Validation Errors

Jackson may reject input before the DTO is constructed—for example `quantity` receiving a string that cannot parse as `int`. Bean Validation runs after binding and checks whether `quantity` is between 1 and 100.

Two distinct cases:

~~~json
{"quantity":"many"}
~~~

This is a type conversion error during binding.

~~~json
{"quantity":1000}
~~~

The `int` reads cleanly yet exceeds `@Max(100)`, so this is a validation error.

Use distinct error codes if clients handle them differently, such as `INVALID_FIELD_VALUE` and `VALIDATION_FAILED`. Both can still return `400` if the API contract defines validation errors as `400`.

Do not catch every error and return `"Validation failed"`. Doing so prevents clients and operators from distinguishing malformed JSON, wrong data types, and business rule violations.

## 15. Method Validation and ConstraintViolationException

Beyond request body validation, Spring supports method validation for controller or service parameters. Depending on the Spring Framework version and activation style, errors can be `HandlerMethodValidationException` or `ConstraintViolationException`.

Do not assume all validation errors are `MethodArgumentNotValidException`. Handle the types your application actually triggers:

~~~java
@ExceptionHandler(ConstraintViolationException.class)
public ResponseEntity<ProblemDetail> handleConstraintViolation(
        ConstraintViolationException exception) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST,
        "One or more request parameters are invalid."
    );
    problem.setTitle("Validation failed");
    problem.setProperty("code", "VALIDATION_FAILED");

    return ResponseEntity.badRequest().body(problem);
}
~~~

`ConstraintViolation.getPropertyPath()` can include internal class, method, and parameter names. Never return that raw path. If you need to identify a query parameter or path variable, use the endpoint's public metadata or an allowlist mapping.

With `HandlerMethodValidationException` in Spring Framework 6.1+, add a dedicated handler and extract errors using its API. If the application uses an older version, do not reference types absent from the classpath.

## 16. Other HTTP Errors Requiring Consistent Handling

Standardizing mapping errors does not stop at Jackson. An API typically needs conventions for:

| Exception / Scenario | Common Status |
|---|---:|
| `HttpMessageNotReadableException` | 400 |
| `MethodArgumentNotValidException` | 400 or 422 |
| `HttpMediaTypeNotSupportedException` | 415 |
| `HttpMediaTypeNotAcceptableException` | 406 |
| `MissingServletRequestParameterException` | 400 |
| `MethodArgumentTypeMismatchException` | 400 |
| `MaxUploadSizeExceededException` | 413 |
| `NoHandlerFoundException` / missing route | 404 |
| `AccessDeniedException` | 403 |
| `AuthenticationException` | 401 |
| `DataIntegrityViolationException` | 409 or matching domain error |
| Unexpected `Exception` | 500 |

Exact statuses depend on Spring configuration, container, security filter chain, and API contract. Some upload/body-size limits may be rejected at a proxy or servlet container before reaching controller advice.

Never map all exceptions to `400`. Mapper misconfigurations or database failures are server issues; returning `400` misleads clients into fixing requests and skews operational metrics.

## 17. Oversized Body Errors May Occur Outside Controller Advice

Request body size limits can be enforced at:
- API gateway or reverse proxy.
- Servlet container.
- Multipart resolver.
- Body-reading filters.
- Bounded `InputStream`.
- Jackson `StreamReadConstraints`.

If a gateway returns `413` before the request reaches the application, `@RestControllerAdvice` cannot rewrite that response. For consistent responses, configure error responses at the gateway/server or document the difference in the contract.

Distinguish body byte limits from parser constraints:
- Body byte limits typically map to `413 Payload Too Large`.
- Nesting/string/number constraints are structural/token bounds, usually classified as invalid requests per contract.
- Business collection bounds are usually validation or request errors.

Do not report `413` for every parser error merely because they involve something "too large".

## 18. Fallback for Unexpected Errors

Provide a final fallback handler for unhandled exceptions:

~~~java
@ExceptionHandler(Exception.class)
public ResponseEntity<ProblemDetail> handleUnexpected(
        Exception exception,
        HttpServletRequest request) {

    String requestId = requestIdProvider.currentRequestId();

    log.error(
        "Unhandled request failure, requestId={}",
        requestId,
        exception
    );

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.INTERNAL_SERVER_ERROR,
        "The server could not complete the request."
    );
    problem.setTitle("Internal server error");
    problem.setProperty("code", "INTERNAL_ERROR");
    problem.setProperty("requestId", requestId);

    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
        .body(problem);
}
~~~

Stack traces appear only in internal logs. Responses contain no exception message, class name, or cause.

Never catch `Throwable` to turn every failure into a JSON response. Severe failures like `OutOfMemoryError` or JVM errors must not be treated like ordinary request validation. Fallbacks should catch `Exception` or appropriate exception hierarchies.

Ensure more specific handlers are declared and selected properly by Spring. An overly broad fallback can shadow specialized handlers if advice setup or ordering is misconfigured.

## 19. Request ID and Correlation ID

Clients need an identifier to contact support or trace request status. You can use trace IDs from Micrometer Tracing/OpenTelemetry or generate a request ID in a filter.

Rules:
- Each request gets a stable correlation ID throughout the pipeline.
- Put the ID into MDC so logs attach it automatically.
- Return the ID in `ProblemDetail`.
- If accepting a header from clients, validate length and allowed characters.
- Do not use request IDs as metric labels.
- Never embed tokens or credentials inside IDs.

Simple servlet filter example generating an ID:

~~~java
public class RequestIdFilter extends OncePerRequestFilter {

    private static final String HEADER = "X-Request-Id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();

        MDC.put("requestId", requestId);
        response.setHeader(HEADER, requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

This example always generates IDs on the server. If you need to accept an ID sent by a gateway, check a character allowlist and length limit before deciding whether to keep or replace it. Never reflect arbitrary headers back into responses.

If the application already has tracing infrastructure, prefer reusing the trace context instead of creating competing IDs. Request IDs and trace IDs can serve different roles; API documentation should clarify which field clients report to support.

## 20. Safe Logging for Mapping Errors

Internal logs need enough context for investigation without recording sensitive data.

For expected request errors:
- Log at `INFO`/`WARN` or an agreed level.
- Record endpoint group, error code, exception class, and request ID.
- Optionally record `JsonLocation` or a sanitized public field path.
- Never log raw request bodies.
- Never log rejected values.
- Never log full exception messages if they embed input.

For unexpected server errors:
- Log the stack trace once at the proper boundary.
- Attach request ID and trace ID.
- Avoid re-logging the same exception at every layer.
- Preserve the cause for investigation.

A clean log event:

~~~text
event=request_mapping_failed
requestId=req-7f3a2
endpoint=create-order
errorCode=INVALID_FIELD_VALUE
exceptionType=InvalidFormatException
locationLine=1
locationColumn=42
~~~

This is a structural example. If field/path names could hold client data, log them only after bounding and sanitizing. Never use exception messages as metric tags because dynamic values create high cardinality.

## 21. Sanitizing and Bounding Error Metadata Size

Even seemingly harmless metadata can be client-controlled. Property names, map keys, path segments, and query parameters can be huge or contain control characters.

When placing a field path in a response:
- Use only field names published in the API schema.
- Bound the number of segments.
- Bound total length.
- Strip control characters.
- Omit dynamic map keys from public paths unless necessary.
- If no public path can be resolved, omit the field and return a general error.

When returning a validation error list:
- Cap the error count.
- Cap each message's length.
- Sort deterministically if clients rely on stable output.
- Never return rejected values.
- Prevent duplicate violations from inflating response size.

If the API uses nested paths such as `items[2].quantity`, allow schema-verified paths with bounded indices. Never concatenate raw segments from an exception into a string unchecked.

## 22. Never Let the Error Handler Trigger a Second Failure

Exception handlers are application code too and can fail. Examples:
- Reading a request ID from an uninitialized bean.
- Serializing an error object unsupported by Jackson.
- Looking up a nonexistent code in a message source.
- Reading the body a second time after the stream was already consumed.
- Putting complex or cyclic objects into `ProblemDetail` extensions.

Keep error responses simple: strings, numbers, booleans, and small well-structured lists/maps. Never place exception objects or request DTOs into `ProblemDetail`.

If the handler localizes messages, use a message catalog with a safe fallback. Even if lookup fails, a general `detail` should still be returned. Never let message translation break the primary error response.

Also ensure logging inside the handler cannot throw another exception. If a log appender fails, the public response should still be produced when possible.

## 23. Configuring ObjectMapper in Spring Boot

Spring Boot normally auto-configures `ObjectMapper` and `HttpMessageConverter`s based on classpath, properties, and custom beans. If the application needs custom Jackson settings, use the builder/customizer or bean mechanism matching your Boot version.

Example:

~~~java
@Configuration
public class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.failOnUnknownProperties(true);
            builder.featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
            );
        };
    }
}
~~~

Customizer APIs may differ by Spring Boot version. Use the same mapper configuration for request handling and integration tests.

Never instantiate a separate `ObjectMapper` inside controllers or advice to re-parse bodies. Doing so bypasses `JavaTimeModule`, naming strategies, mix-ins, constraints, and custom modules configured for MVC.

If a specialized endpoint needs its own factory, wire it explicitly into the appropriate `HttpMessageConverter` and test the real request path. Simply declaring a `JsonFactory` bean does not guarantee converters use it if MVC configuration has been customized.

## 24. Relationship Between @ControllerAdvice and Spring Security

Some errors occur before requests reach a controller, such as authentication or authorization failures in the security filter chain. These errors usually do not follow the same path as `HttpMessageNotReadableException`.

For uniform responses:
- Configure `AuthenticationEntryPoint` for 401.
- Configure `AccessDeniedHandler` for 403.
- Use `ControllerAdvice` for MVC errors after request dispatch.
- Configure gateway/proxy error responses for 413/502/504 where needed.
- Share the same error codes/schemas across layers if required by the contract.

Never leak principal details, internal roles, token validation internals, or security policies in responses. A 401 should indicate authentication is required; a 403 should indicate the action is not permitted. Never confirm whether a resource exists if doing so discloses information to unauthorized callers.

## 25. Testing Responses with MockMvc

Handler tests should verify status, content type, error codes, and absence of internal leaks.

Malformed JSON test example:

~~~java
@WebMvcTest(OrderController.class)
@Import(ApiExceptionHandler.class)
class OrderControllerErrorTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsSafeProblemForMalformedJson() throws Exception {
        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":"))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON
            ))
            .andExpect(jsonPath("$.code").value("INVALID_JSON"))
            .andExpect(jsonPath("$.detail").exists())
            .andExpect(jsonPath("$.trace").doesNotExist())
            .andExpect(jsonPath("$.exception").doesNotExist());
    }
}
~~~

This example assumes the handler classifies `JsonParseException` as `INVALID_JSON` and the Spring version serializes `ProblemDetail` with `application/problem+json`. Depending on test setup and version, you may need converter configuration or contract-specific media type assertions.

Do not assert only status 400. A handler can return the right status while accidentally embedding a stack trace or raw input in the body.

## 26. Testing Validation and the Field Allowlist

Validation tests should verify:
- Status and error code.
- Only public field paths appear.
- Messages come from the public list.
- Rejected values do not appear.
- Returned error count does not exceed the cap.

Example:

~~~java
mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "customerName": "",
              "quantity": 0
            }
            """))
    .andExpect(status().isBadRequest())
    .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
    .andExpect(jsonPath("$.errors.length()").value(2))
    .andExpect(jsonPath("$.errors[0].message").exists());
~~~

Do not depend on `FieldError` ordering unless Spring/validator ordering is guaranteed. If the API requires deterministic output, sort errors by public field and code before serializing.

Add tests with long or unusual unknown field names to confirm the handler never echoes them. Add tests with malformed passwords/tokens to verify rejected values never appear in responses or captured test logs.

## 27. Verifying Server Errors Are Not Masqueraded as Client Errors

A fallback handler must return 500 with a generic message:

~~~java
mockMvc.perform(get("/test/unexpected-error"))
    .andExpect(status().isInternalServerError())
    .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
    .andExpect(jsonPath("$.detail").value(
        "The server could not complete the request."
    ))
    .andExpect(jsonPath("$.stackTrace").doesNotExist());
~~~

Tests should also verify that internal exceptions are logged with request IDs in an appropriate test setup without appearing in the response.

Never assert Jackson's verbatim messages in API tests. Assert public codes, statuses, and shapes so Jackson upgrades do not break client contracts.

## 28. Testing Real Configuration and Different Execution Paths

`@WebMvcTest` is great for MVC slices, yet it does not always load:
- Security filter chains.
- Gateway/container body limits.
- Custom `HttpMessageConverter`s.
- Production `ObjectMapper` beans.
- `MessageSource` or tracing integrations.

Add integration tests whenever these layers affect error responses. Test:
- Malformed JSON.
- Valid JSON with wrong types.
- Unknown properties.
- Validation failures.
- Missing body.
- Unsupported `Content-Type`.
- Oversized bodies at server/gateway layers where the test environment supports it.
- Unexpected service errors.
- Authentication/authorization errors.

Each error can originate at a different layer. A test suite that invokes controller methods directly skips the Jackson `HttpMessageConverter` and fails to verify real mapping behavior.

## 29. Documenting the Error Contract for Clients

OpenAPI or API references should describe:
- Possible HTTP statuses.
- Problem response schema.
- Stable list of error codes.
- Which fields are always present vs. optional.
- That field paths may be omitted when unsafe or indeterminate.
- Request ID for contacting support.
- Retry rules for transient vs. client request errors.

Contract example:

~~~yaml
Problem:
  type: object
  required:
    - title
    - status
    - code
    - requestId
  properties:
    type:
      type: string
      format: uri
    title:
      type: string
    status:
      type: integer
    detail:
      type: string
    code:
      type: string
    requestId:
      type: string
    field:
      type: string
~~~

This schema is an example. If using RFC 7807, keep standard fields and clearly define extension properties. Clients should switch on `status` and `code`, rather than parsing free-form messages or depending on exception names.

When adding new error codes, consider backward compatibility. Never change existing codes simply because Jackson changed an exception subclass or message.

## 30. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Proper Practice |
|---|---|---|
| Returning `exception.getMessage()` | Leaks Java types, fields, and inputs | Fixed public messages |
| Returning stack traces | Leaks packages, classes, and system structure | Log internally only |
| Returning rejected values | Can leak passwords, tokens, or PII | Never echo values |
| Returning raw `JsonMappingException` path | Leaks internal properties/keys | Public field allowlist |
| Catching every exception and returning 400 | Masks server bugs | Separate 4xx and 5xx |
| Using messages as error codes | Clients couple to wording/version | Stable error codes |
| Logging raw bodies on every error | Data exposure and log volume risk | Log sanitized metadata |
| Writing a separate handler per DTO | Scattered error logic | Centralized advice and contract mapping |
| Creating `ObjectMapper` inside advice | Differs from production MVC config | Use Spring-managed mapper |
| Returning thousands of validation errors | Huge responses and resource waste | Cap returned error count |

## 31. Implementation Workflow

When standardizing Jackson errors in Spring:

1. Identify all layers that can reject requests: gateway, servlet container, message converter, Databind, validation, and business layer.
2. Pick a uniform error schema, preferring `ProblemDetail` when supported by your Spring version.
3. Define stable HTTP statuses and error codes.
4. Create `@RestControllerAdvice` to handle MVC errors.
5. Classify `HttpMessageNotReadableException` by cause type, not by message text.
6. Map parser constraints, syntax failures, and type mismatches to generic public responses.
7. Expose field paths only via an allowlist.
8. Standardize `MethodArgumentNotValidException` and method validation.
9. Keep server failures at 500 and log stack traces internally once.
10. Propagate request/correlation IDs across the entire request.
11. Never log raw bodies, rejected values, or unbounded metadata.
12. Configure security/gateway error handlers for failures occurring outside MVC.
13. Test with `MockMvc` and integration tests through real `HttpMessageConverter`s.
14. Document error codes and schemas for clients.

## Conclusion

Standardizing mapping error responses in Spring gives clients a stable contract without coupling them to Jackson internals. `@RestControllerAdvice` serves as the central handler for MVC errors; `ProblemDetail` expresses `status`, `title`, `detail`, and error codes cleanly. `HttpMessageNotReadableException` should be classified via its cause chain, while validation errors should be mapped to public field paths and controlled messages.

Never return exception messages, stack traces, Java types, raw inputs, or internal mapping paths to clients. Use stable error codes, request IDs for log lookup, bounded error metadata, and a clear separation between client and server errors. Test malformed JSON, mapping, validation, body limits, security, and fallbacks so public responses remain safe, consistent, and useful.

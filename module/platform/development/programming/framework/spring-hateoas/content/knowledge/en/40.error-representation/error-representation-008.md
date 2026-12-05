# Error Media Type

A REST API needs to return errors in a format clients can parse and handle reliably. If each endpoint invents its own error JSON structure, clients must write multiple parsing branches and struggle to distinguish an error category from a specific error occurrence. HTTP Problem Details standardizes error descriptions using the `application/problem+json` media type.

Spring HATEOAS provides the `Problem` type to construct representations in this format, along with the `MediaTypes.HTTP_PROBLEM_DETAILS_JSON` constant. Spring Framework also provides `ProblemDetail`, `ErrorResponse`, and `ResponseEntityExceptionHandler` to integrate Problem Details into Spring MVC exception handling. The two APIs serve similar goals yet are distinct Java types; pick a consistent construction approach for each processing flow.

In a hypermedia API, error responses must still carry the proper HTTP status and provide enough context for clients to decide on the next step. Problem Details is not a HAL resource: it does not automatically have `_links` or `_embedded`. If help paths or related URIs are needed, advertise them via extension members or the HTTP `Link` header with appropriate relations.

## Why Do You Need an Error Media Type?

The HTTP status code indicates the outcome at the protocol level, such as `400 Bad Request`, `403 Forbidden`, `404 Not Found`, or `409 Conflict`. However, a status code often does not explain the specific business cause.

For example, two requests may both receive `409 Conflict`:

- An order has already been paid and cannot be canceled.
- A reservation code has already been used by another transaction.

The client needs to know the problem kind to show an appropriate message, guide the user, or decide whether retrying is possible. `application/problem+json` provides a shared structure to convey that information.

Not every error response requires a Problem Details body. If the HTTP status alone suffices for the client to understand and no extra details are needed, the response may omit a body. Problem Details is appropriate when the API needs to convey richer error semantics in a reusable structure.

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-paid",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already been paid.",
  "instance": "urn:uuid:72f1df7c-7ca4-44e2-9a35-f2c772d25b12"
}
```

Clients can handle all Problem Details uniformly first, then inspect `type` to identify the specific business case. This avoids inferring the error kind from the `detail` string, which may be localized or reworded.

## application/problem+json and RFC 9457

RFC 9457, *Problem Details for HTTP APIs*, defines the JSON model and the `application/problem+json` media type. This RFC supersedes RFC 7807. The standard members of a Problem Details object are:

| Member | Meaning | Notes |
|---|---|---|
| `type` | URI reference identifying the problem category | Primary identifier of the problem type; if absent, defaults to `about:blank` |
| `title` | Short, human-readable summary of the problem category | Should stay stable across occurrences, aside from localization |
| `status` | HTTP status code corresponding to the problem | Advisory only; the HTTP response status is the source of truth for the protocol |
| `detail` | Specific explanation for this occurrence | Do not use for client-side error classification via string comparison |
| `instance` | URI reference identifying the specific problem occurrence | Can use a unique URI or URN per occurrence |

All members above except the default meaning of `type` may be omitted. The RFC permits adding top-level extension members to convey data specific to the problem type.

Example validation error with an `errors` extension:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more request fields are invalid.",
  "instance": "urn:uuid:42f8ed0e-ec64-4f3e-9f11-86f63f8a75a4",
  "errors": [
    {
      "pointer": "#/quantity",
      "code": "must-be-positive",
      "detail": "Quantity must be greater than zero."
    },
    {
      "pointer": "#/email",
      "code": "invalid-format",
      "detail": "Email address is not valid."
    }
  ]
}
```

`errors` is not a standard RFC 9457 member; it is an API-defined extension. API documentation must describe its schema, meaning, and how clients process this extension.

### type and instance Do Not Mean the Same Thing

`type` identifies a problem category, such as "order already paid". Many different occurrences can share the same `type`.

`instance` identifies a specific occurrence, such as one cancellation attempt for an order at a point in time. It is useful for logs, customer support, and trace correlation. You can use `urn:uuid:...` or a support-system URI if that URI genuinely identifies a single occurrence.

If `type` is a dereferenceable HTTP URI, documentation at that URI should explain the problem category to humans or support tools. Clients should not automatically fetch the `type` URI in every situation; only dereference it when displaying documentation or aiding debugging. `type` is primarily an identifier, not a mandatory navigation command.

### Body status and HTTP Status

A response may include `status: 409`, yet the server must still send the HTTP status `409 Conflict`. Clients and intermediaries use the HTTP status to process the response. The body `status` member helps preserve context when the payload is persisted or forwarded across systems.

Never return HTTP `200 OK` simply because the body includes `"status": 400`. Doing so misleads caches, gateways, monitoring, and HTTP clients about the request outcome.

## Distinguishing Error Media Types from Success Media Types

A media type describes the format of a response body. It is independent of the request body's media type and the HTTP status code.

| Component | Example | Role |
|---|---|---|
| Request `Content-Type` | `application/json` | Format of the body sent by the client |
| Request `Accept` | `application/hal+json, application/problem+json` | Formats the client can accept |
| Success response `Content-Type` | `application/hal+json` | Resource representation with HAL hypermedia links |
| Error response `Content-Type` | `application/problem+json` | Problem Details per RFC 9457 |
| HTTP status | `400`, `403`, `409`, `500` | Request outcome at the HTTP layer |

Example of a client sending JSON while accepting both HAL and Problem Details:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json, application/problem+json

{
  "productId": "P-100",
  "quantity": -2
}
```

If the request is valid, the server can return `application/hal+json`. If the request fails validation, the server can return `application/problem+json`. The response `Content-Type` reflects the actual body returned.

Do not serialize a Problem Details object and label it `application/hal+json` if the body lacks HAL structure. Similarly, a successful resource response should never be labeled `application/problem+json`.

## How Does application/problem+json Differ from application/hal+json?

HAL describes resources and navigation relations via `_links` and `_embedded`. Problem Details describes an HTTP problem via `type`, `title`, `status`, `detail`, `instance`, and extension members.

| Characteristic | HAL JSON | Problem Details JSON |
|---|---|---|
| Media type | `application/hal+json` | `application/problem+json` |
| Signature structure | `_links`, `_embedded` | `type`, `title`, `status`, `detail`, `instance` |
| Purpose | Represents resources and navigability | Explains HTTP/API-level errors |
| Used for | Success responses or resource representations | Typically used for `4xx` and `5xx` responses |
| Links | Link relations serialized inside `_links` | Can extend with URIs or use HTTP `Link` headers |

An error response can still provide a URI to documentation or a related resource. For example:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Link: <https://api.example.com/help/permissions>; rel="help"

{
  "type": "https://api.example.com/problems/insufficient-permission",
  "title": "Permission denied",
  "status": 403,
  "detail": "You do not have permission to approve this order.",
  "instance": "urn:uuid:0ec8b150-7c1c-4ca3-9f32-7b7f8f8bda64"
}
```

The `Link` header uses Web Linking to advertise the `help` relation. This is how to provide HTTP links outside the Problem Details JSON. If an in-body extension member is desired, the API can define `help` or `supportUri`, provided its semantics are documented.

## Error Media Types in Spring HATEOAS

Spring HATEOAS 3.1.2 provides several constants in `org.springframework.hateoas.MediaTypes`:

| Constant | Value | Role |
|---|---|---|
| `HTTP_PROBLEM_DETAILS_JSON` | `application/problem+json` | Problem Details media type per RFC 9457 |
| `HTTP_PROBLEM_DETAILS_JSON_VALUE` | `application/problem+json` | `String` form for use in annotations |
| `VND_ERROR_JSON` | `application/vnd.error+json` | Legacy vendor error media type |
| `VND_ERROR_JSON_VALUE` | `application/vnd.error+json` | Corresponding `String` form |

For new APIs, prefer `application/problem+json` and RFC 9457. Spring HATEOAS offers the `Problem` type in the `org.springframework.hateoas.mediatype.problem` package to build Problem Details.

`VndErrors` and `VndErrors.VndError` in `org.springframework.hateoas.mediatype.vnderrors` have been deprecated since Spring HATEOAS 1.1; the API documentation advises using `Problem` for vendor-neutral error messages. The `VND_ERROR_JSON` constant still exists for compatibility, but the legacy format should not be chosen for new contracts.

## Creating Problem Details with Spring HATEOAS Problem

`Problem` is Spring HATEOAS's domain type for building Problem Details responses. You can create an empty instance with `Problem.create()`, then configure `type`, `title`, `status`, `detail`, `instance`, and extension properties.

Example payment service rejecting a transaction due to insufficient balance:

```java
import java.net.URI;
import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.mediatype.problem.Problem;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

record PaymentRequest(UUID orderId, BigDecimal amount) {}

record PaymentResult(
        boolean success,
        BigDecimal balance,
        BigDecimal amount
) {}

@RestController
public class PaymentController {

    private final PaymentService payments;

    public PaymentController(PaymentService payments) {
        this.payments = payments;
    }

    @PutMapping("/api/payments")
    public ResponseEntity<?> issuePayment(@RequestBody PaymentRequest request) {
        PaymentResult result = payments.issuePayment(
                request.orderId(), request.amount());

        if (result.success()) {
            return ResponseEntity.ok(result);
        }

        Problem problem = Problem.create()
                .withType(URI.create(
                        "https://api.example.com/problems/out-of-credit"))
                .withTitle("Insufficient credit")
                .withStatus(HttpStatus.FORBIDDEN)
                .withDetail("The account balance is lower than the payment amount.")
                .withInstance(URI.create("urn:uuid:" + UUID.randomUUID()))
                .withProperties(Map.of(
                        "balance", result.balance(),
                        "required", result.amount()
                ));

        return ResponseEntity.status(HttpStatus.FORBIDDEN)
                .contentType(MediaTypes.HTTP_PROBLEM_DETAILS_JSON)
                .header(HttpHeaders.LINK,
                        "<https://api.example.com/help/payments>; rel=\"help\"")
                .body(problem);
    }
}
```

`PaymentRequest`, `PaymentResult`, and `PaymentService` are domain types of the application. The example uses record accessors like `orderId()` and `balance()`; adapt to your actual model.

Key points to note:

- `withType(...)` takes a URI identifying the problem category. The URI should be controlled by the API and have explanatory documentation.
- `withStatus(...)` sets the status in the body; `ResponseEntity.status(...)` sets the corresponding HTTP status.
- `withInstance(...)` creates a unique identifier for the error occurrence.
- `withProperties(...)` adds top-level JSON extension members.
- `contentType(MediaTypes.HTTP_PROBLEM_DETAILS_JSON)` advertises the proper media type.
- The `Link` header provides a support link with the `help` relation.

The Spring HATEOAS reference describes `Problem` in terms of RFC 7807. RFC 9457 superseded RFC 7807 and maintains a compatible Problem Details JSON model; when using extension members, follow RFC 9457 rules and current API documentation.

## Using Spring Framework's ProblemDetail

Spring Framework also provides `org.springframework.http.ProblemDetail`. This type integrates directly with Spring MVC exception handling, `ErrorResponse`, and `ResponseEntityExceptionHandler`.

Example handling a business error using `@RestControllerAdvice`:

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderAlreadyPaidException.class)
    public ProblemDetail handleOrderAlreadyPaid(OrderAlreadyPaidException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "A paid order cannot be cancelled."
        );

        problem.setType(URI.create(
                "https://api.example.com/problems/order-already-paid"));
        problem.setTitle("Order cannot be cancelled");
        problem.setInstance(URI.create("urn:uuid:" + UUID.randomUUID()));
        problem.setProperty("orderId", exception.getOrderId());

        return problem;
    }
}
```

Spring MVC uses `status` inside `ProblemDetail` to set the HTTP status. When serialized with Jackson, entries in the map populated via `setProperty(...)` are promoted to top-level JSON fields rather than nested inside a `properties` object.

Starting with Spring Framework 7.1, `instance` is no longer automatically populated with the request path. Under RFC 9457, `instance` should identify the specific problem occurrence. Therefore, assign an explicit occurrence URI/URN whenever an identifier is needed for lookup or support.

### How Do Problem and ProblemDetail Differ?

| Type | Package | When to Use |
|---|---|---|
| `Problem` | `org.springframework.hateoas.mediatype.problem` | When building Problem Details using Spring HATEOAS's domain API and `MediaTypes.HTTP_PROBLEM_DETAILS_JSON` |
| `ProblemDetail` | `org.springframework.http` | When integrating directly with Spring MVC exception handling and `ErrorResponse` |

The two types are not the same class and their APIs should not be mixed on a single object. Both can represent Problem Details fields; pick the type suited to your application's error-handling layer.

## Handling MVC Exceptions with ResponseEntityExceptionHandler

Spring Framework defines:

- `ProblemDetail`: the Problem Details body.
- `ErrorResponse`: contract providing HTTP status, response headers, and a Problem Details body.
- `ErrorResponseException`: base exception implementing `ErrorResponse`.
- `ResponseEntityExceptionHandler`: base class for `@ControllerAdvice`, handling Spring MVC exceptions and `ErrorResponseException`.

To enable Problem Details for built-in MVC exceptions in Spring Boot, configure:

```yaml
spring:
  mvc:
    problemdetails:
      enabled: true
```

Spring Boot will auto-configure a `ResponseEntityExceptionHandler` to handle built-in exceptions. If the application needs to alter how a specific exception is handled, pay attention to the ordering of custom `@ControllerAdvice` relative to the auto-configured handler.

If you need to customize multiple MVC exceptions, extend `ResponseEntityExceptionHandler`:

```java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@RestControllerAdvice
public class GlobalApiExceptionHandler extends ResponseEntityExceptionHandler {

    @ExceptionHandler(OrderAlreadyPaidException.class)
    public ProblemDetail handleOrderAlreadyPaid(OrderAlreadyPaidException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "A paid order cannot be cancelled."
        );
        problem.setType(URI.create(
                "https://api.example.com/problems/order-already-paid"));
        problem.setTitle("Order cannot be cancelled");
        problem.setProperty("orderId", exception.getOrderId());
        return problem;
    }
}
```

This class also needs to import `java.net.URI`. `ResponseEntityExceptionHandler` already handles built-in MVC exceptions; the `@ExceptionHandler` method above adds mapping for the application's business exception.

`ResponseEntityExceptionHandler` also exposes overrideable methods to customize responses per error group or at the final `ResponseEntity` creation point. When overriding, preserve the status and required headers supplied by Spring unless the API contract intentionally changes them.

## Content Negotiation for Error Media Types

Clients can advertise support for Problem Details in `Accept`:

```http
Accept: application/hal+json, application/problem+json
```

Success responses can use HAL JSON, while error responses use Problem Details JSON. The server must ensure a message converter can write the corresponding body and emit the right `Content-Type`.

Spring Framework recognizes `ProblemDetail` as a body whose producible media types include `application/problem+json` or `application/problem+xml`. When suitable Jackson JSON/XML support is on the classpath, the converter prefers Problem Details media types during content negotiation.

Practical rules:

1. Use `Accept` for the client to declare which error media types it understands.
2. Use `Content-Type` for the server to declare the actual body format returned.
3. Do not replace the HTTP status with a field in JSON.
4. If `title` or `detail` is localized via `Accept-Language`, send `Content-Language` and consider `Vary: Accept-Language`.
5. If the same URI can return different bodies based on `Accept`, caches must distinguish variants, typically using `Vary: Accept`.
6. Never return HTML stack traces or default error pages to API clients when the contract requires Problem Details.

RFC 9457 permits Problem Details content to be negotiated via HTTP mechanisms. The RFC's examples also illustrate a server returning `application/problem+json` even when the client did not list that media type in `Accept`, per HTTP rules. Even so, API clients should explicitly send `application/problem+json` to express their error-handling capabilities.

## Extension Members and Support Links

RFC 9457 permits top-level extension members. They are useful when an error category needs extra information for the client, such as:

- `errors`: list of validation errors.
- `retryable`: indicates whether the operation may be retried under business rules.
- `orderId`: identifier of the related order.
- `balance`: current balance in a payment error.
- `accounts`: list of URIs for related resources.

None of the extension members above are universal standards. Every extension must be documented and have a stable data type.

If a support path is needed, you can use the HTTP `Link` header:

```http
Link: <https://api.example.com/help/orders>; rel="help"
```

If a URI needs to be included in the body, use an extension member with a clear name and semantics:

```json
{
  "type": "https://api.example.com/problems/payment-required",
  "title": "Payment is required",
  "status": 402,
  "detail": "Complete payment before dispatch.",
  "instance": "urn:uuid:2d91ef67-fc39-4b16-8a62-16dcebf84d9d",
  "paymentUri": "https://api.example.com/payments/P-42"
}
```

`paymentUri` is an API extension. Clients must not assume every Problem Details response contains this field.

### Do Not Stuff All of HAL into Problem Details Arbitrarily

Problem Details and HAL address two distinct contracts. If a Problem Details body gets an ad-hoc `_links` object, HAL-only clients will not automatically treat it as a valid HAL representation. You can:

- Use the HTTP `Link` header to supply standard support links.
- Define an extension member with its own schema and semantics.
- Return an error resource in a separate hypermedia media type if the application truly needs to model errors as navigable resources.

Never label Problem Details as `application/hal+json` just to include `_links`; choose the media type according to the actual structure of the representation.

## Validation Errors and JSON Pointer

For validation errors, clients usually need to know which field failed. RFC 9457 allows APIs to define an extension such as `errors`, where each item can use a JSON Pointer to pinpoint the location in the request body.

Example request:

```json
{
  "customer": {
    "email": "not-an-email"
  },
  "items": [
    { "productId": "P-100", "quantity": 0 }
  ]
}
```

Error response:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "detail": "Correct the invalid fields and submit the request again.",
  "instance": "urn:uuid:4e1a6ed5-7ac4-4c0a-8fb6-98b3e1ed08a0",
  "errors": [
    {
      "pointer": "#/customer/email",
      "code": "invalid-email",
      "detail": "Enter a valid email address."
    },
    {
      "pointer": "#/items/0/quantity",
      "code": "must-be-positive",
      "detail": "Quantity must be greater than zero."
    }
  ]
}
```

JSON Pointer uses a `#` URI fragment and `/`-separated segments. If a property name contains `~` or `/`, JSON Pointer must escape them as `~0` or `~1`, respectively. Use an appropriate library or helper to build pointers rather than concatenating strings manually when field names might contain special characters.

Never put sensitive user-submitted values into `detail` or extension members. For validation failures, return only the pointer, code, and a safe message.

## Localizing title and detail

`title` is a summary of the problem type and should stay stable across occurrences, except for translations. `detail` explains the specific occurrence and may vary by context. The server can use `Accept-Language` to select the language:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/problem+json
Accept-Language: vi
```

Example response:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi
Vary: Accept-Language
```

Spring Framework supports message codes for `type`, `title`, and `detail` of `ErrorResponse`. `ResponseEntityExceptionHandler` can resolve those message codes via `MessageSource`. For custom exceptions, organize message bundles by locale so error content remains consistent.

Never use a localized `detail` sentence as a conditional key on the client. Clients should classify errors by `type` or a stable `code` extension.

## Testing Error Media Types with MockMvc

Tests should verify HTTP status, media type, and Problem Details fields. Example controller returning `409 Conflict` when canceling an already paid order:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ErrorMediaTypeTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsProblemDetailsForPaidOrderCancellation() throws Exception {
        mockMvc.perform(post("/api/orders/ORD-1001/cancellation")
                .accept(MediaTypes.HTTP_PROBLEM_DETAILS_JSON))
            .andExpect(status().isConflict())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HTTP_PROBLEM_DETAILS_JSON))
            .andExpect(jsonPath("$.type").value(
                    "https://api.example.com/problems/order-already-paid"))
            .andExpect(jsonPath("$.title").value("Order cannot be cancelled"))
            .andExpect(jsonPath("$.status").value(409))
            .andExpect(jsonPath("$.instance").exists())
            .andExpect(header().string("Link", containsString("rel=\"help\"")));
    }
}
```

The test assumes fixture `ORD-1001` exists and is already in state `PAID`. If the controller uses Spring HATEOAS `Problem`, `Content-Type` should be compatible with `MediaTypes.HTTP_PROBLEM_DETAILS_JSON`. If using `ProblemDetail`, Spring Framework selects the Problem Details media type via the message converter.

### Verifying Extension Members

For validation errors, verify that extension members have the expected structure:

```java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaTypes.HTTP_PROBLEM_DETAILS_JSON)
        .content("""
                {
                  "productId": "P-100",
                  "quantity": 0
                }
                """))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HTTP_PROBLEM_DETAILS_JSON))
    .andExpect(jsonPath("$.type").value(
            "https://api.example.com/problems/validation-error"))
    .andExpect(jsonPath("$.errors").isArray())
    .andExpect(jsonPath("$.errors[0].pointer").exists())
    .andExpect(jsonPath("$.errors[0].code").exists());
```

This test snippet is an addition inside the same `ErrorMediaTypeTest` class; it requires importing `org.springframework.http.MediaType` and the static imports declared above. The request payload must match the application's validation DTO.

### Testing Success and Error Media Types Separately

If the same endpoint can return HAL on success and Problem Details on error, test both branches. Do not check only the JSON body because both media types use JSON syntax yet carry different semantics.

Scenarios to cover:

| Scenario | Assertion |
|---|---|
| Valid request | `2xx` status and `Content-Type: application/hal+json` |
| Invalid request data | `4xx` status and `Content-Type: application/problem+json` |
| Unexpected exception | `5xx` status and error body leaks no stack trace |
| `Accept` includes Problem Details | Error response has the right media type |
| Validation failure | `errors` has `pointer`/`code` matching the contract |
| Error with help link | HTTP `Link` header contains relation `help` |
| Different locales | `Content-Language` and `title`/`detail` match locale |

## Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Returning HTTP 200 with a body containing `status: 400` | Gateways and clients treat the request as successful | Set the HTTP status matching the error |
| Labeling Problem Details as `application/hal+json` | HAL clients attempt to parse a body lacking HAL structure | Use `application/problem+json` |
| Labeling arbitrary error JSON as `application/problem+json` | Clients cannot rely on the RFC 9457 schema | Return standard members and documented extensions |
| Using `detail` to classify errors | Clients break when text is localized or reworded | Use `type` or a stable extension code |
| Using the same URI for every `instance` | Cannot distinguish individual error occurrences | Generate a unique occurrence URI/URN |
| Using `type` instead of `instance` | Conflates error category with specific occurrence | Keep `type` stable and `instance` unique |
| Returning stack traces or SQL messages | Exposes implementation details and sensitive data | Translate internal exceptions into safe messages |
| Treating extension members as RFC standards | Other clients do not know how to interpret them | Document extensions and their schemas |
| Using `VndErrors` for new APIs | Depends on a deprecated abstraction | Use `Problem` or `ProblemDetail` |
| Confusing `Problem` with `ProblemDetail` | Uses wrong package or converter | Pick the API matching Spring HATEOAS vs. Spring Framework layer |
| Assuming Problem Details automatically has `_links` | Clients cannot find HAL relations | Use `Link` headers or defined extensions |
| Checking only the JSON body | Misses incorrect status and media type | Assert status, `Content-Type`, headers, and body |

## Workflow for Designing Error Media Types

1. Choose the HTTP status that accurately reflects the error semantics.
2. Use `application/problem+json` for JSON Problem Details.
3. Choose a stable `type` URI for each problem kind and provide documentation where appropriate.
4. Set a stable `title` and a safe, occurrence-specific `detail`.
5. Use a distinct `instance` URI/URN when individual occurrence tracing is needed.
6. Only add extension members whose schema and semantics are published.
7. Use Spring HATEOAS `Problem` or Spring Framework `ProblemDetail` according to your error-handling architecture.
8. Use `ResponseEntityExceptionHandler` or `@RestControllerAdvice` to standardize MVC and business errors.
9. Advertise support links via the HTTP `Link` header or an appropriate extension.
10. Test HTTP status, media type, body, extensions, locale, and headers with `MockMvc`.

## Conclusion

`application/problem+json` provides a uniform RFC 9457 error format for REST APIs. The HTTP status still determines the protocol outcome; `type`, `title`, `detail`, `instance`, and extension members help clients understand the cause and handle the error. Spring HATEOAS provides `Problem` along with `MediaTypes.HTTP_PROBLEM_DETAILS_JSON`; Spring Framework provides `ProblemDetail`, `ErrorResponse`, and `ResponseEntityExceptionHandler`. In hypermedia APIs, distinguish Problem Details from HAL, publish support links via the appropriate mechanism, and keep extension members stable. When status, media type, error type, and instance are cleanly designed, clients can handle errors consistently without depending on message strings or implementation details.

## References

- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): `application/problem+json` media type, standard members, extension members, and problem types.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP status codes, content negotiation, and response semantics.
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): HTTP `Link` headers and link relations.
- [Spring HATEOAS Reference – HTTP Problem Details](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.problem): `Problem` type and building Problem Details responses.
- [Spring HATEOAS – Problem API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/problem/Problem.html): factories, standard members, and extension properties.
- [Spring HATEOAS – MediaTypes API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html): `HTTP_PROBLEM_DETAILS_JSON` and `VND_ERROR_JSON`.
- [Spring Framework – Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail`, `ErrorResponse`, `ResponseEntityExceptionHandler`, and Spring MVC integration.

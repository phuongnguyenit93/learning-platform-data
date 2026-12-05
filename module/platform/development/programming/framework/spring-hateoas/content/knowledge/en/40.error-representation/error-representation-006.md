# Error Codes and Relations in Spring HATEOAS

A REST API needs to return errors clearly enough for clients to understand what happened and how to proceed next. The HTTP status indicates the outcome category at the protocol level, but sometimes does not explain the specific business error. For example, `409 Conflict` can occur when an order has already shipped and cannot be canceled, when a username is already taken, or when a data version conflicts. Clients need a stable error identifier to distinguish these cases.

In an API using Spring HATEOAS, errors can also provide relations leading to help documentation, resource state, or next steps. Good design separates machine-readable error codes from human-facing messages while publishing links with clear semantics. This lesson uses RFC 9457 Problem Details as the foundation, adds application-specific error codes, and explains how to provide relations in error responses.

## 1. Why Are Error Codes Needed Beyond HTTP Statuses?

The HTTP status describes the outcome at the protocol level:

| Status | General Meaning | Example in an Order API |
| --- | --- | --- |
| `400 Bad Request` | Request is syntactically or structurally invalid. | Unparseable JSON or malformed parameter. |
| `401 Unauthorized` | Request lacks valid authentication credentials. | Missing or expired access token. |
| `403 Forbidden` | Server understood the request but denies permission. | User is not allowed to cancel someone else's order. |
| `404 Not Found` | Resource not found or server chooses not to disclose its existence. | Order ID does not exist. |
| `409 Conflict` | Request conflicts with the current state of the resource. | Order has shipped so it cannot be canceled. |
| `422 Unprocessable Content` | Request content is syntactically valid but semantically unprocessable. | Delivery date field violates business rules. |
| `429 Too Many Requests` | Client sent too many requests within a time window. | Order creation rate limit exceeded. |
| `503 Service Unavailable` | Server is temporarily unable to process requests. | Dependent service is under maintenance. |

A single status can represent many different errors. If a client only checks `409`, it cannot tell whether to ask the user to choose another username or inform them that the order state has changed. Business error codes provide finer-grained classification, such as `ORDER_ALREADY_SHIPPED` or `USERNAME_ALREADY_TAKEN`.

Error codes do not replace HTTP statuses. Use the status that matches HTTP semantics, then use the error code to identify the specific cause within that status category.

## 2. RFC 9457 Problem Details

RFC 9457 defines the Problem Details structure for HTTP APIs. Spring Framework supports this structure via `ProblemDetail`, `ErrorResponse`, `ErrorResponseException`, and `ResponseEntityExceptionHandler`.

A Problem Details JSON object typically contains these members:

| Member | Meaning |
| --- | --- |
| `type` | URI identifying the error type; this is the primary identifier of the problem type. |
| `title` | Short summary of the error type. |
| `status` | HTTP status described in the body. |
| `detail` | Specific explanation for this error occurrence. |
| `instance` | URI reference identifying the specific error occurrence. |

Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Cannot cancel a shipped order",
  "status": 409,
  "detail": "The order has already transitioned to SHIPPED.",
  "instance": "urn:uuid:8c9a1a9e-83db-4fcb-8d42-6a1d0b2a3f10"
}
~~~

`type` identifies the error category, whereas `instance` identifies a specific occurrence. Many requests can share the same `type`, but each occurrence has a distinct `instance`. When `type` is omitted, RFC 9457 defaults to `about:blank`, meaning the problem carries no additional semantics beyond the HTTP status.

## 3. Distinguishing the type URI and Application Error Codes

Both `type` and `code` can appear in an error response, and each should have a clear role:

- `type` is the standard identifier of the problem type per RFC 9457. Clients use this URI as the primary identifier.
- `code` is an API-defined extension, usually a short token such as `ORDER_ALREADY_SHIPPED`, useful for logging, UI mapping, or compatibility with internal systems.
- `title` and `detail` are for humans; clients should not parse these strings to drive branching logic.

Example:

~~~json
{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Cannot cancel a shipped order",
  "status": 409,
  "detail": "The order has already transitioned to SHIPPED.",
  "instance": "urn:uuid:8c9a1a9e-83db-4fcb-8d42-6a1d0b2a3f10",
  "code": "ORDER_ALREADY_SHIPPED"
}
~~~

Do not generate a new code for every request. `ORDER_ALREADY_SHIPPED` must remain stable across occurrences and must not contain order IDs, usernames, timestamps, or private data. Occurrence details belong in `instance` or separate correlation fields.

If the API already treats the `type` URI as a sufficient identifier, adding `code` is optional. If you do add `code`, maintain a one-to-one or documented mapping between `code` and `type` to prevent the two identifiers from contradicting each other.

Use a stable absolute URI for `type`. If the URI uses HTTP or HTTPS and is dereferenceable, the documentation served there should explain the problem type and how to resolve it. Clients should not automatically fetch the `type` URI during normal request flows; only developer support tools should access it when needed for lookup.

## 4. Designing an Error Code Taxonomy

A practical taxonomy usually groups codes by domain or resource, then describes the specific business condition:

| Error Code | HTTP Status | Meaning |
| --- | --- | --- |
| `ORDER_NOT_FOUND` | 404 | Order was not found. |
| `ORDER_ALREADY_SHIPPED` | 409 | Cannot cancel an order that has already shipped. |
| `ORDER_VERSION_CONFLICT` | 409 | Order version is no longer the latest. |
| `ORDER_INVALID_TRANSITION` | 409 | Invalid state transition. |
| `CUSTOMER_SUSPENDED` | 403 or 409 depending on semantics | Customer is suspended and cannot perform the operation. |
| `VALIDATION_FAILED` | 400 or 422 per contract | Input data failed validation. |
| `RATE_LIMIT_EXCEEDED` | 429 | Request rate limit exceeded. |

Choose the status based on HTTP semantics, not the error code name. For instance, `ORDER_ALREADY_SHIPPED` usually fits `409 Conflict` because the request conflicts with the order's current state.

Naming guidelines:

- Use uppercase with underscores for readability.
- Do not include dynamic values in codes.
- Do not reuse an old code for a different meaning.
- Do not couple codes to Java exception class names or package names.
- Publish the list of codes, corresponding statuses, and recommended client behavior.
- Keep codes stable throughout the committed API version lifecycle.

## 5. Using ProblemDetail in Spring Framework

Spring Framework provides `ProblemDetail` to represent RFC 9457. You can create the body with `forStatusAndDetail`, set `type`/`title`/`instance`, and add extension members with `setProperty`.

~~~java
ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.CONFLICT,
        "The order has already transitioned to SHIPPED."
);

problem.setType(URI.create(
        "https://api.example.com/problems/order-already-shipped"));
problem.setTitle("Cannot cancel a shipped order");
problem.setInstance(URI.create("urn:uuid:" + UUID.randomUUID()));
problem.setProperty("code", "ORDER_ALREADY_SHIPPED");
~~~

With Jackson configured by Spring for Problem Details, entries in `properties` are serialized as top-level JSON attributes. Thus `code` appears alongside `type`, `title`, `status`, and the other standard members.

`instance` should identify the occurrence. You can use a `urn:uuid:` URI if the client only needs a unique reference identifier; if you provide a dereferenceable URI to inspect occurrence details, protect that endpoint according to your security policy. Do not use a generic resource path as `instance` if it cannot distinguish individual error occurrences.

## 6. Centralizing Exception Handling with @RestControllerAdvice

Avoid constructing Problem Details separately in every controller. A centralized exception handler keeps status, `type`, `code`, and formatting consistent:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderAlreadyShippedException.class)
    ResponseEntity<ProblemDetail> handleOrderAlreadyShipped(
            OrderAlreadyShippedException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The order has already shipped and cannot be canceled."
        );

        problem.setType(URI.create(
                "https://api.example.com/problems/order-already-shipped"));
        problem.setTitle("Cannot cancel a shipped order");
        problem.setInstance(URI.create("urn:uuid:" + UUID.randomUUID()));
        problem.setProperty("code", "ORDER_ALREADY_SHIPPED");

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

This example assumes `OrderAlreadyShippedException` is a business exception thrown by a service. The controller does not need to know how to build error JSON; it simply invokes the use case and lets the exception handler convert errors into HTTP responses.

In real applications, you can use `ResponseEntityExceptionHandler` as a base class to handle standard MVC exceptions, then add handlers for business exceptions. Spring MVC also provides `ErrorResponse` so exceptions can encapsulate status, headers, and a `ProblemDetail` body.

## 7. Keeping HTTP Status and Body Status Consistent

A response conveys status in two places:

- The HTTP status line, e.g., `409 Conflict`.
- The `status` member in the Problem Details body.

Both values must match. When creating `ProblemDetail` via `forStatus` or `forStatusAndDetail`, `status` is populated from the argument. When building a `ResponseEntity`, use that same status:

~~~java
return ResponseEntity.status(problem.getStatus())
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
~~~

Never return HTTP `200` with a body containing `status: 409`. Clients, proxies, monitoring, and retry policies rely on the actual HTTP status; the body only adds detail.

## 8. Validation Error Codes and Field-Level Error Lists

A single request can have multiple validation errors. RFC 9457 allows a problem type to define an extension member, such as `errors`, containing a list of errors keyed by location in the request.

~~~json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Submitted data is invalid",
  "status": 422,
  "detail": "Two fields need to be corrected.",
  "instance": "urn:uuid:4e4cfa3a-95c4-4d74-bd7b-2e0e4e16c770",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "code": "EMAIL_INVALID",
      "pointer": "#/email",
      "detail": "Email format is invalid."
    },
    {
      "code": "QUANTITY_OUT_OF_RANGE",
      "pointer": "#/quantity",
      "detail": "Quantity must be greater than 0."
    }
  ]
}
~~~

`pointer` can use a JSON Pointer to indicate the location in the request body. Clients should use `code` to identify the error kind and `pointer` to bind the message to the corresponding field. Do not require clients to parse `detail`, since messages may be localized or revised.

If the API uses `400 Bad Request` for validation, keep that status consistent across the contract. If choosing `422 Unprocessable Content`, clearly document when `422` applies and lock those semantics down with tests.

## 9. Error Codes Must Be Stable, Messages Can Change

Clients can use the error code to choose behavior:

~~~java
switch (problem.code()) {
    case "ORDER_ALREADY_SHIPPED" ->
            showMessage("The order has already been shipped.");
    case "ORDER_VERSION_CONFLICT" ->
            reloadOrder();
    case "VALIDATION_FAILED" ->
            showFieldErrors(problem.errors());
    default ->
            showGenericError();
}
~~~

This example illustrates client-side logic. The error code is a stable token; display text can come from the client's localization resources or from server-localized `title`/`detail` fields.

Do not use message sentences as logic keys. Changing punctuation, language, or wording should never force clients to re-release. Also never put stack traces, class names, SQL, internal hostnames, or credentials into `detail`.

## 10. What Purpose Do Relations in Error Responses Serve?

An error response can still help clients navigate or resolve the issue. Relations can point to:

- `help`: guides users or clients on how to handle the error type.
- `describedby`: documentation describing the problem type or error structure.
- Extension relations with absolute URIs: API-specific business resources, such as a dispute workflow or support request.

The relation indicates the link's meaning; `href` indicates the destination. Do not name relations after Java methods or controller names if clients are expected to understand the semantics long-term.

For example, a response can advertise links to error documentation using the HTTP `Link` header:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Link: <https://docs.example.com/problems/order-already-shipped>; rel="describedby"
Link: <https://support.example.com/orders>; rel="help"
~~~

RFC 9457 does not mandate a specific link structure inside the Problem Details body. The `Link` header uses Web Linking to advertise relations without altering the standard `application/problem+json` structure.

## 11. Adding Link Headers with Spring

You can add multiple link relations to an error response via `HttpHeaders`:

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_PROBLEM_JSON);
headers.add(HttpHeaders.LINK,
        "<https://docs.example.com/problems/order-already-shipped>; rel=\"describedby\"");
headers.add(HttpHeaders.LINK,
        "<https://support.example.com/orders>; rel=\"help\"");

return ResponseEntity.status(HttpStatus.CONFLICT)
        .headers(headers)
        .body(problem);
~~~

Each `Link` header has a target URI and a relation. Use registered relations when the semantics fit; for API-specific relations, use absolute URIs to avoid name collisions. Ensure documentation URIs are stable and contain no tokens or user data.

When using `Link` headers, clients must read response headers. If you want links inside the JSON body so clients only need to parse the body, define an extension member with an explicit schema and keep that schema stable.

## 12. When Should You Use Extension Links in Problem Details?

An API can define a `links` extension member:

~~~json
{
  "type": "https://api.example.com/problems/payment-required",
  "title": "Payment completion required",
  "status": 409,
  "code": "PAYMENT_REQUIRED",
  "links": [
    {
      "rel": "payment",
      "href": "https://api.example.com/orders/o-42/payment",
      "title": "Open payment workflow"
    },
    {
      "rel": "help",
      "href": "https://docs.example.com/problems/payment-required",
      "title": "Payment guide"
    }
  ]
}
~~~

This is an application-defined extension, not a mandatory standard member of RFC 9457. API documentation must describe the data type, cardinality, relation rules, and how clients handle unknown links. Clients must ignore extensions they do not understand so the API can add fields in the future.

If links are needed in both headers and body, avoid publishing conflicting URIs in the two places. Pick one primary source or clearly define the purpose of each.

## 13. Distinguishing Problem Details from HAL Error Representations

`application/problem+json` and `application/hal+json` are two media types with different goals:

| Media Type | Primary Structure | How Links Are Published |
| --- | --- | --- |
| `application/problem+json` | RFC 9457: `type`, `title`, `status`, `detail`, `instance`, and extensions. | Can use HTTP `Link` headers or API-defined `links` extensions. |
| `application/hal+json` | HAL: payload, `_links`, and optionally `_embedded`. | Uses link relations inside `_links`. |

`ProblemDetail` does not automatically become a HAL representation just because the application uses Spring HATEOAS. If a response uses `application/problem+json`, do not arbitrarily add `_links` and assume clients understand HAL semantics. If an API wants a HAL error body, define a dedicated `RepresentationModel` and consistently advertise the HAL media type.

Example HAL error model:

~~~java
class HalApiError extends RepresentationModel<HalApiError> {

    private final String code;
    private final String title;
    private final String detail;

    HalApiError(String code, String title, String detail) {
        this.code = code;
        this.title = title;
        this.detail = detail;
    }

    public String getCode() { return code; }
    public String getTitle() { return title; }
    public String getDetail() { return detail; }
}
~~~

The controller can add a `help` link using Spring HATEOAS `Link` builders and return `HalApiError` with the appropriate HTTP status and `MediaTypes.HAL_JSON`. This is a custom application error contract; it is not automatically RFC 9457 Problem Details. Choose one media type as a clear contract for clients.

## 14. Choosing Appropriate Relations and Avoiding Misuse of self

The relation must describe the link's purpose in the context of the error response:

| Relation | When Appropriate | Example |
| --- | --- | --- |
| `help` | Guides how to resolve the error. | Guide page for completing payment. |
| `describedby` | Documentation describing the error structure or type. | Documentation for problem type `ORDER_ALREADY_SHIPPED`. |
| `about` | Resource that is the subject referred to by the response/link. | The order resource related to the error. |
| Custom relation URI | Domain-specific action or resource. | `https://api.example.com/rels/request-review`. |

Do not use `self` for a help page simply because it is the only link. `self` must point to the represented resource itself. Problem Details `instance` already identifies the occurrence; if the occurrence has its own endpoint, advertise an explicit link relation to that endpoint.

Do not assign the `retry` relation if the link does not genuinely describe a repeatable request. For transient errors, HTTP `Retry-After` may be more appropriate to indicate when the client should retry.

## 15. Error Codes and Relations for Recoverable Errors

A useful error response not only states that the request failed, but also helps the client discover the next step. Example of an incomplete payment:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Link: <https://api.example.com/orders/o-42/payment>; rel="https://api.example.com/rels/payment"
Link: <https://docs.example.com/problems/payment-required>; rel="help"

{
  "type": "https://api.example.com/problems/payment-required",
  "title": "Payment completion required",
  "status": 409,
  "detail": "The order has not been paid yet.",
  "instance": "urn:uuid:cb0d8a80-3c3a-42f4-9d8d-7c9a8f3e47f0",
  "code": "PAYMENT_REQUIRED"
}
~~~

The client can rely on `code` or `type` to recognize the issue, then follow the `payment` relation to continue. The server must still verify permissions and state when the client calls that link; advertising a link is not authorization.

If no action is appropriate, do not invent dummy links. An error response should only publish relations whose destinations and semantics are genuinely useful.

## 16. Do Not Leak Sensitive Information in Errors

Error representations are frequently logged by clients, gateways, and observability systems. Publish only the data needed for clients to understand and resolve the issue:

- Never return stack traces or exception class names.
- Never return SQL, database statements, or internal schema structures.
- Never return tokens, secrets, passwords, or authentication credentials.
- Do not let `detail` reveal the existence of an account if security policy requires concealing it.
- Never put PII into `type`, `code`, or relation URLs.
- Never allow an `instance` endpoint to expose internal logs without authorization.

Error codes should describe the problem category, not user data. If a correlation ID is needed, use an opaque identifier from which sensitive information cannot be inferred.

## 17. Localizing title and detail

`title` and `detail` are human-readable text and can therefore be localized according to `Accept-Language`. `type` and `code` must remain stable regardless of language.

For example, two responses can differ in display content while sharing the same identifiers:

~~~json
{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Không thể hủy đơn hàng đã giao",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED"
}
~~~

~~~json
{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Cannot cancel a shipped order",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED"
}
~~~

If the representation varies by `Accept-Language`, HTTP caches must distinguish variants appropriately, typically via `Vary: Accept-Language`. Never translate `code` or change the `type` URI by locale.

## 18. Testing Error Codes and Problem Details with MockMvc

Tests must lock down the HTTP status, content type, `type` URI, and `code`:

~~~java
mockMvc.perform(post("/orders/{id}/cancel", shippedOrderId)
        .with(user("buyer-7").roles("CUSTOMER"))
        .with(csrf())
        .accept(MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(status().isConflict())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.type").value(
            "https://api.example.com/problems/order-already-shipped"))
    .andExpect(jsonPath("$.status").value(409))
    .andExpect(jsonPath("$.code").value("ORDER_ALREADY_SHIPPED"))
    .andExpect(jsonPath("$.instance").isNotEmpty());
~~~

The test assumes the user is authorized to call the action while the order has already shipped, so the error stems from business state rather than authorization. If a CSRF token is missing or the principal lacks permission, the request could be rejected before the business exception is handled.

Do not rely solely on asserting long `detail` strings if messages can be localized. Prefer `type`, `status`, and `code` for contract assertions.

## 19. Testing Relations in the Link Header

`MockMvc` can verify that the error response advertises the expected relations:

~~~java
import java.util.Collection;

import static org.assertj.core.api.Assertions.assertThat;

mockMvc.perform(post("/orders/{id}/cancel", shippedOrderId)
        .with(user("buyer-7").roles("CUSTOMER"))
        .with(csrf())
        .accept(MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(status().isConflict())
    .andExpect(result -> {
        Collection<String> links =
                result.getResponse().getHeaders(HttpHeaders.LINK);
        assertThat(links).anyMatch(value ->
                value.contains("rel=\"describedby\""));
        assertThat(links).anyMatch(value ->
                value.contains("rel=\"help\""));
    });
~~~

The test uses AssertJ to inspect each `Link` header value; this works even when the container preserves multiple separate headers. For stricter checks, parse each `Link` header into its relation and target rather than doing substring matching alone.

Also verify `href` to ensure relations point to the right documentation. Avoid hardcoding production hostnames in tests if the application runs behind a reverse proxy; you can check the URI path or use a configured base URL for the test environment.

## 20. Testing Extension Links and Client Fallbacks

If the API defines `links` inside the Problem Details body, tests must verify:

- Each link has a valid `rel` and `href`.
- Required relations are present for the corresponding problem type.
- Clients ignore unknown relations or extensions.
- Target URIs do not contain tokens or sensitive data.
- Links are omitted when the action is unavailable.

Consumer tests should simulate a response containing a new extension to confirm that older clients can still read `type`, `status`, and `code`. RFC 9457 requires consumers to ignore unrecognized extension members, allowing problem types to evolve without breaking clients.

## 21. Testing Error Codes Across Status Categories

Maintain a contract test matrix for common scenarios:

| Scenario | Status | Type/Code to Verify |
| --- | --- | --- |
| Order does not exist | 404 | `order-not-found` / `ORDER_NOT_FOUND` |
| Order already shipped | 409 | `order-already-shipped` / `ORDER_ALREADY_SHIPPED` |
| Stale version | 409 | `order-version-conflict` / `ORDER_VERSION_CONFLICT` |
| Validation error | 422 | `validation-failed` / `VALIDATION_FAILED` |
| Insufficient permissions | 403 | Type/code per authorization policy |
| Rate limit exceeded | 429 | `rate-limit-exceeded` / `RATE_LIMIT_EXCEEDED` |
| Service temporarily unavailable | 503 | `service-unavailable` / `SERVICE_UNAVAILABLE` |

Not every error requires a separate code if the HTTP status is already expressive enough. Prioritize codes for cases where clients need distinct handling or operations teams need stable categorization.

## 22. Common Design Pitfalls

**Using HTTP status as the sole error code.** A single status can represent multiple business situations; add a stable `code` when clients must differentiate them.

**Using `title` or `detail` as logic keys.** Text can change or be localized; clients should use `type`/`code`.

**Using `code` instead of the `type` URI.** RFC 9457 defines the `type` URI as the primary identifier of the problem type. `code` should only be a supplementary extension.

**Generating a new `code` per occurrence.** `code` must identify the error type; `instance` identifies the occurrence.

**Returning a body `status` that differs from the HTTP status.** Synchronize both values so clients, proxies, and monitoring behave correctly.

**Putting stack traces in `detail`.** Only return guidance helping clients recover; record internal details in server logs.

**Confusing the `type` URI with a link relation.** `type` identifies the problem type; a relation describes the meaning of a link.

**Stuffing `_links` into `application/problem+json` without a contract.** Use `Link` headers or extension `links` with an explicit schema; if HAL is desired, choose a separate HAL representation.

**Using relations with mismatched semantics.** `help` and `describedby` must point to appropriate documentation; action links should appear only when the action is genuinely available.

**Not testing errors behind authorization.** Tests must set up appropriate principals and CSRF tokens to ensure errors are produced at the intended layer.

## 23. Practice Exercise and Completion Criteria

Build an error contract for an order API:

1. Create a taxonomy comprising `ORDER_NOT_FOUND`, `ORDER_ALREADY_SHIPPED`, `ORDER_VERSION_CONFLICT`, and `VALIDATION_FAILED`.
2. Choose an HTTP status and stable `type` URI for each problem type.
3. Use `ProblemDetail` and `@RestControllerAdvice` to return `application/problem+json` responses.
4. Add the `code` extension member and a unique `instance` for each occurrence.
5. Create a validation extension containing `code` and a JSON Pointer for each field.
6. Add `describedby` and `help` relations via the HTTP `Link` header.
7. If links are needed in the body, define a `links` extension and document its schema.
8. If the API chooses HAL errors, create a dedicated `RepresentationModel` and consistently advertise `application/hal+json`.
9. Use `MockMvc` to verify status, media type, `type`, `code`, `instance`, and relations.
10. Test that clients ignore unknown extensions and do not parse `title`/`detail`.
11. Confirm error bodies do not leak stack traces, SQL, tokens, or personal data.
12. Write accessible problem-type documentation describing how clients resolve each error.

You have mastered designing error codes and relations when you can distinguish HTTP status, problem `type` URI, application error `code`, and occurrence `instance`; produce consistent Problem Details responses; publish help links using semantically accurate relations; and test contracts so clients handle errors without depending on message text or internal implementation details.

## Official References

- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Framework – Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [IANA – Link Relation Types](https://www.iana.org/assignments/link-relations/link-relations.xhtml)

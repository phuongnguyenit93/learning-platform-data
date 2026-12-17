# Handling 400, 401, 403, 404, 409, 412, and 422 by contract

## 1. Why handle errors according to the HTTP contract?

A reliable HTTP client must understand response semantics, especially when the server returns 4xx. Codes 400, 401, 403, 404, 409, 412, and 422 all fall under client-side error categories in HTTP, yet they describe very different situations: invalid request, unauthenticated, unauthorized, resource not found, state conflict, unmet update precondition, or semantically unprocessable content.

If a client lumps all of them into one generic "HTTP error" exception, the application may retry incorrectly, display confusing messages, skip re-authentication, overwrite newer data, or leak information. Looking solely at the status code while ignoring the response body and headers leaves the client without the data needed to map errors into business actions.

This lesson belongs to the **Responses and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module teaches how to design reliable HTTP clients for service integration: constructing URIs, headers, and methods; reading responses; authentication, timeouts, retries, and connection management; practicing with JDK HttpClient and Spring RestClient/WebClient; and handling errors, observability, and abnormal network testing.

After this lesson, you will be able to:

- Distinguish the meanings and handling of 400, 401, 403, 404, 409, 412, and 422.
- Design consistent error responses using HTTP status codes, headers, and Problem Details.
- Map error responses into meaningful exceptions or domain results on the client side.
- Decide when to fix the request, re-authenticate, reload fresh data, resolve a conflict, or stop processing.
- Test error contracts and avoid unsafe automatic retries.

## 2. Error-response handling model

When receiving a response, the client should inspect three layers of information:

1. **HTTP status:** communicates the protocol-level outcome and error category.
2. **HTTP headers:** provide information such as authentication challenges, validators, content type, request identifiers, and related guidance.
3. **Response body:** supplies stable error codes, displayable descriptions, and contract-defined error details.

```mermaid
flowchart TD
    A["Send HTTP request"] --> B["Receive response"]
    B --> C{"Status code"}
    C -->|2xx| D["Read body and map result"]
    C -->|400 / 422| E["Inspect request and validation"]
    C -->|401| F["Authenticate / refresh credentials per policy"]
    C -->|403| G["Check permissions; stop if unauthorized"]
    C -->|404| H["Map resource not found"]
    C -->|409| I["Resolve state conflict"]
    C -->|412| J["Re-read representation / validator"]
    E --> K["Return typed error to business layer"]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
```

The final action must follow the API and business contract. Not every 4xx error is caused by the end user; 401 can stem from expired credentials, 404 from concurrent data changes, and 409 from state transitions the client is unaware of.

## 3. Distinguishing the seven status codes

| Status | Standard name | Practical meaning | Typical client action |
|---|---|---|---|
| 400 | Bad Request | Server cannot or will not process the request due to a perceived client error | Check URI, headers, parameters, body, and contract; fix the request |
| 401 | Unauthorized | Request lacks valid authentication credentials for the target resource | Acquire or refresh credentials per authentication mechanism |
| 403 | Forbidden | Server understood the request but refuses to authorize it | Check permissions, scopes, tenant, or policy |
| 404 | Not Found | Target resource/representation not found or server conceals existence | Map to not found; verify ID/route |
| 409 | Conflict | Request conflicts with the current state of the resource | Fetch latest state and resolve conflict |
| 412 | Precondition Failed | Condition given in request headers evaluated to false | Re-read representation/validator and re-evaluate |
| 422 | Unprocessable Content | Content syntax is understood, but semantic processing failed | Fix data or business rules |

Definitions follow current HTTP semantics in RFC 9110. The standard name for 422 is **Unprocessable Content**; "Unprocessable Entity" appears in older specifications and libraries.

### 3.1. 400 Bad Request — invalid request

400 is typically used when the server cannot process a request due to an apparent client-side error. Examples:

- Malformed URI or query parameters violating the contract.
- Syntactically broken JSON or an unparseable body.
- Missing required request-level header.
- Invalid header value or request structure.
- The API defines a general input rule and standardizes on 400 when violated.

For instance, JSON missing a closing brace or a page parameter containing letters when the contract requires an integer may yield 400, depending on how the API defines validation.

Clients should validate data before sending when possible, without assuming every server returns the same 400 body. When the response includes Problem Details, inspect the published type, code, or extension fields to determine the cause.

**Do not retry the exact same request unchanged.** If the request is structurally wrong, resending it verbatim only repeats the failure.

### 3.2. 401 Unauthorized — lacks valid authentication

401 means the request lacks valid authentication credentials for the resource. Examples:

- Missing access token on an endpoint requiring Bearer authentication.
- Expired token or invalid token signature.
- Revoked credentials or failure to satisfy the server's authentication scheme.

Per HTTP rules, a 401 response must include at least one **WWW-Authenticate** header containing a challenge applicable to the resource. With Bearer tokens, servers may return a challenge per RFC 6750, such as describing an `invalid_token` error.

Clients must distinguish:

- **No credentials yet:** perform the application's login/token-acquisition flow.
- **Expired credentials:** refresh the token if a valid refresh token exists and policy permits.
- **Invalid/revoked credentials:** require re-authentication or propagate the error to the caller.
- **Valid token lacking permission:** usually 403, not a reason for endless token refreshes.

Only automatically refresh and resend once when the error is accurately identified as a recoverable credential error. Avoid infinite 401 → refresh → 401 loops. Never log tokens or Authorization headers.

### 3.3. 403 Forbidden — not authorized to execute

403 indicates the server understood the request but refuses to authorize it. The caller may be authenticated, yet the principal lacks the required permission, scope, role, or tenant/resource access.

Examples:

- A user can read a profile but lacks permission to delete it.
- A service account lacks the `inventory.write` scope.
- The resource belongs to another tenant and policy denies access.
- The account is locked by business policy.

Clients should not automatically refresh tokens just because 403 was returned. Refreshing a token does not grant permissions that were never assigned. Inspect permissions, scopes, tenant, or service-account setup; if permissions cannot change on the client side, return an appropriate error to the business layer.

**Security note:** An API may return 404 instead of 403 to avoid disclosing whether a resource exists. Clients must adhere to the contract and not infer resource existence from a single status code.

### 3.4. 404 Not Found — resource not found

404 indicates the server could not find a current representation for the target resource or does not wish to disclose that one exists.

Common causes:

- Wrong ID or resource has been deleted.
- Incorrect URI path, wrong API version, or misconfigured route.
- Resource is outside the current tenant's scope.
- Server intentionally hides the resource for security policy reasons.

Clients should map 404 to a "not found" outcome or a specific domain exception. In UIs, display an empty state or a resource-not-found message depending on business needs.

Do not automatically retry a 404 GET repeatedly unless the contract documents eventual consistency or the resource is being created asynchronously. If the API uses an async creation flow, use the published job identifier and bounded polling mechanism.

### 3.5. 409 Conflict — conflicts with current state

409 is used when a request cannot be completed due to a conflict with the current state of the target resource. Servers typically provide enough detail for the client to identify the conflict type and potentially resolve it.

Examples:

- Creating an account with an already-used username or email.
- Transitioning an order to CANCELLED when it is already SHIPPED.
- Executing a business action disallowed by the current state.
- Sending a duplicate creation command for an existing business key.

409 usually calls for a **business decision**, not simply resending the request. The client can fetch the latest state, surface the conflict, or prompt the user to choose a resolution.

Example Problem Details response:

```json
{
  "type": "https://api.example/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Order cannot be cancelled after shipment.",
  "code": "ORDER_ALREADY_SHIPPED",
  "instance": "/orders/ord-42"
}
```

Clients should rely on the stable code (`ORDER_ALREADY_SHIPPED`) rather than matching the `detail` string, as descriptive text may change or be localized.

### 3.6. 412 Precondition Failed — request precondition no longer holds

412 reflects that **one or more preconditions passed in request headers evaluated to false**. A common case is conditional updates using `ETag` and `If-Match`.

Suppose a client reads a product and receives:

```http
HTTP/1.1 200 OK
ETag: "product-v7"
Content-Type: application/json

{"id":"p-42","name":"Keyboard","price":120}
```

The client modifies the price and sends:

```http
PUT /products/p-42
If-Match: "product-v7"
Content-Type: application/json

{"id":"p-42","name":"Keyboard","price":135}
```

Meanwhile, another client updated the product to version `product-v8`. The `If-Match: "product-v7"` precondition fails; the server returns 412 without applying the conditional update.

The client must fetch the new representation/ETag, compare changes, and decide whether to reapply the edit or ask the user to resolve it. Do not automatically swap in the new ETag and resend the old body, as that can overwrite another user's update.

`If-Match` uses strong comparison. Weak ETags (`W/"..."`) do not satisfy `If-Match` strong comparison. The API contract must define how ETags are issued and how clients send validators.

### 3.7. 422 Unprocessable Content — syntax understood, semantically invalid

422 applies when the server understands the content's media type and syntax, but cannot process the contained instructions semantically. Examples:

- Valid JSON, but end date is earlier than start date.
- Quantity is a valid integer, but exceeds a business threshold.
- A field required by business rules is missing.
- Product code has valid format, but is disallowed for that order type.

Example:

```json
{
  "type": "https://api.example/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "One or more fields violate business rules.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "endDate",
      "code": "END_BEFORE_START",
      "message": "End date must be after start date."
    },
    {
      "field": "quantity",
      "code": "QUANTITY_LIMIT_EXCEEDED",
      "message": "Quantity exceeds the allowed limit."
    }
  ]
}
```

Clients can map `errors` into field-level form errors. Do not assume all APIs use identical field names; extension fields must be documented in the contract.

### 3.8. Distinguishing 400 and 422

| Question | 400 | 422 |
|---|---|---|
| Does the server understand the request syntax/format? | No, or the request violates a general API rule | Yes |
| Where does the problem lie? | Structure, syntax, parameters/headers, or request-level rules | Content semantics and validation |
| Example | Malformed JSON, badly formatted query parameter | Valid JSON, but end date precedes start date |
| Client action | Fix request construction or formatting | Fix values/content per business rules |

This is a clean way to structure a contract, not a mandatory rule that all validation errors must use 422. Some APIs return 400 for all validation errors. Clients must follow the API's actual published contract.

## 4. Standardizing error bodies with Problem Details

RFC 9457 defines **Problem Details for HTTP APIs**, a common format for describing HTTP errors. Common media types are `application/problem+json` or `application/problem+xml`.

Standard members:

| Field | Meaning | Notes |
|---|---|---|
| `type` | URI identifying the problem type | Machine-readable identifier for classification; should remain stable |
| `title` | Short summary of the problem type | May be localized; do not use as a machine code |
| `status` | HTTP status associated with the problem | Server generating the body should keep this aligned with the actual HTTP status |
| `detail` | Specific explanation for this occurrence | Must not include stack traces or secrets |
| `instance` | URI reference to this specific occurrence | May be an internal URI or event ID per contract |

APIs may add extension members such as `code`, `errors`, `traceId`, or `retryAfterSeconds`. Define clear schemas and semantics, and avoid arbitrarily changing field types across endpoints.

Example response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8f21

{
  "type": "https://api.example/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "The submitted order violates validation rules.",
  "instance": "/orders",
  "code": "ORDER_VALIDATION_FAILED",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
```

Consistent design rules:

- The HTTP status is the primary source for the protocol outcome. The `status` field in the body should match the actual status; clients must handle mismatches by policy and record a contract violation.
- `type` and `code` must remain stable across deployments; never use prose descriptions as logic keys.
- `detail` is meant for human readers and may change or be localized.
- `errors` should have a consistent structure, such as field path, error code, and safe parameters so UIs can build messages.
- Never return stack traces, SQL, table names, token contents, secrets, internal file paths, or sensitive data.
- If an error response has no body or the wrong content type, the client must still handle the status safely.

Not every endpoint needs Problem Details for every response. However, APIs integrated by multiple clients should publish a consistent error format with backward-compatible schema evolution.

## 5. Key headers in error contracts

| Header | Related to | How clients use it |
|---|---|---|
| `WWW-Authenticate` | 401 | Identify authentication challenge/scheme and scheme-specific error details |
| `ETag` | Representation validator | Store validator for use in `If-Match`/`If-None-Match` |
| `If-Match` | Update precondition | Send previously received validator to prevent lost updates |
| `Content-Type` | Error body format | Decode Problem Details when media type matches or per policy |
| `X-Request-Id` or trace context | Request tracking | Correlate logs/traces; do not use as an error code |
| `Retry-After` | Wait guidance when defined by contract | Respect within deadline; do not assume all 4xx responses are retryable |

`If-Match` is a request header; `ETag` typically appears in responses. Clients must never fabricate arbitrary ETags. Validators must come from a representation the client actually read and be preserved verbatim.

## 6. Mapping HTTP errors to client-side domain errors

The business layer should not depend on all HTTP transport details. Create an adapter layer responsible for:

1. Reading status, headers, and Problem Details.
2. Normalizing error codes and request/trace identifiers.
3. Converting transport/protocol failures into typed exceptions or results.
4. Retaining status and necessary metadata for the calling layer.
5. Redacting sensitive data from logs and user-facing messages.

Example domain error model:

```java
public sealed class CatalogApiException extends RuntimeException
    permits ValidationException, AuthenticationException,
            AccessDeniedException, ResourceNotFoundException,
            StateConflictException, PreconditionFailedException,
            RemoteRequestException {

    private final int status;
    private final String code;
    private final String requestId;

    protected CatalogApiException(
            String message, int status, String code, String requestId) {
        super(message);
        this.status = status;
        this.code = code;
        this.requestId = requestId;
    }

    public int status() { return status; }
    public String code() { return code; }
    public String requestId() { return requestId; }
}
```

Subclasses add specialized data, such as a list of field violations or conflict type. The snippet omits constructors and subclass declarations to focus on the model.

### 6.1. Suggested mapping table

| HTTP status | Suggested domain exception/result | Information to retain |
|---|---|---|
| 400 | `InvalidRemoteRequestException` | `code`, relevant field/query/header if safe |
| 401 | `AuthenticationException` | authentication scheme, `code`; do not retain tokens |
| 403 | `AccessDeniedException` | resource/action/scope to the extent allowed in logs |
| 404 | `ResourceNotFoundException` or `Optional.empty()` per API | resource type, non-sensitive ID, request ID |
| 409 | `StateConflictException` | conflict `code` and state/resolution hints |
| 412 | `PreconditionFailedException` | current ETag/validator if provided by server |
| 422 | `ValidationException` | list of field errors, error codes, and parameters |

Not every 404 should return `Optional.empty()`. If an endpoint requires the resource to exist to perform a command, an exception may be more appropriate. Choose result types based on business semantics and stay consistent.

### 6.2. Error handling with Spring RestClient

`retrieve()` allows configuring status handlers via `onStatus`. The example below illustrates mapping 404 and 422; applications should extract Problem Details parsing and exception creation into a shared helper.

```java
BookDto book = restClient.get()
    .uri("/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new ResourceNotFoundException(
                "Book not found",
                response.getStatusCode().value(),
                response.getHeaders().getFirst("X-Request-Id")
            );
        }
    )
    .onStatus(
        status -> status.value() == 422,
        (request, response) -> {
            ProblemDetail problem = objectMapper.readValue(
                response.getBody(),
                ProblemDetail.class
            );
            throw ValidationException.from(problem);
        }
    )
    .body(BookDto.class);
```

This illustrates the processing flow; exception constructors, reading the response stream, and deserialization must be adapted to your data types and Spring version. In production, avoid reading the body multiple times and add a fallback when the error body is empty or not `application/problem+json`.

You can configure default status handlers on the builder so all clients share the same policy. Reserve endpoint-specific handlers for genuine behavioral differences.

### 6.3. Error handling with Spring WebClient

With `WebClient`, `retrieve()` supports `onStatus` returning an exception publisher. Example:

```java
Mono<BookDto> bookMono = webClient.get()
    .uri("/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        response -> response.bodyToMono(ProblemDetail.class)
            .defaultIfEmpty(ProblemDetail.forStatus(404))
            .map(problem -> new ResourceNotFoundException(
                problem.getDetail(),
                404,
                response.headers().header("X-Request-Id").stream()
                    .findFirst().orElse(null)
            ))
    )
    .onStatus(
        status -> status.value() == 422,
        response -> response.bodyToMono(ProblemDetail.class)
            .map(ValidationException::from)
    )
    .bodyToMono(BookDto.class);
```

In this condensed example, ensure `ValidationException.from` returns an exception compatible with the mapper signature of your Spring/Reactor version. If the error body might be empty, add `defaultIfEmpty` and a fallback exception. Never call `block()` inside a reactive pipeline just to extract an error body.

When full status control is needed, use `exchangeToMono` and turn each status into a typed branch. Always consume or release the response body so connection resources are not held.

### 6.4. JDK HttpClient

JDK HttpClient does not automatically turn every 4xx status into an exception. `send()` can return an `HttpResponse` with status 400, 401, 403, 404, 409, 412, or 422; the client must inspect the status and decode the body itself.

```java
HttpResponse<String> response =
    httpClient.send(request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();

if (status >= 200 && status < 300) {
    return objectMapper.readValue(response.body(), BookDto.class);
}

ProblemDetailDto problem = tryReadProblem(response);

throw switch (status) {
    case 401 -> new AuthenticationException(problem);
    case 403 -> new AccessDeniedException(problem);
    case 404 -> new ResourceNotFoundException(problem);
    case 409 -> new StateConflictException(problem);
    case 412 -> new PreconditionFailedException(problem);
    case 422 -> new ValidationException(problem);
    default -> new RemoteRequestException(status, problem);
};
```

`ProblemDetailDto` and the exception classes are application-defined types. `tryReadProblem` must handle empty bodies, unexpected media types, malformed JSON, and preserve the actual HTTP status even when decoding fails.

## 7. Retry decisions and post-error actions

Not all 4xx responses should be treated as transient. The table below provides a baseline policy; API contracts and business rules may dictate otherwise.

| Status | Retry identical request? | Priority action |
|---|---|---|
| 400 | No | Fix URI, headers, parameters, or request structure |
| 401 | No blind loops; may resend once after a successful refresh | Execute authentication flow matching the scheme |
| 403 | No | Check permissions/scopes/policies or stop |
| 404 | Usually no | Verify route/resource; poll only when supported by contract |
| 409 | Do not repeat as-is | Fetch latest state, resolve conflict, build a new request if business allows |
| 412 | Do not repeat with old validator | Read new representation/ETag, merge or prompt for decision |
| 422 | No | Fix data/validation; do not retry identical payload |

### 7.1. 401 and token refresh

If the API uses OAuth 2.0 Bearer tokens, the client may refresh upon receiving an `invalid_token` error per contract while refresh credentials remain valid. A safe flow requires:

- Refresh only when status/challenge/error code indicates credentials are refreshable.
- Synchronize refreshes so concurrent expired requests do not trigger a stampede of refresh requests.
- Resend the request up to a policy-bounded limit, typically once.
- Ensure the request body is replayable if resending is needed.
- If refresh fails, terminate the authentication flow and require re-login.
- Never log access tokens, refresh tokens, or the Authorization header.

### 7.2. 409 and conflict resolution

409 usually requires fetching fresh state or taking a different business action. For example, when a username is taken, the client can ask the user to choose another username. When an order has already shipped, the client must stop the cancellation attempt and show the current state.

If the server returns a stable conflict code, the client can map each case to the right UI or workflow. Do not automatically retry just hoping a conflict disappears after a few milliseconds.

### 7.3. 412 and optimistic concurrency

When updating with ETag/If-Match:

1. GET the representation and store the ETag.
2. The user edits the data.
3. Send PUT/PATCH with `If-Match` set to the read ETag.
4. If the server returns 412, fetch the new representation/ETag.
5. Compare changes, merge safely, or ask the user to resolve.
6. Send a new request only after deciding the new content and using the new validator.

This mechanism prevents **lost updates**: a stale client cannot silently overwrite another client's changes. Never drop `If-Match` just to "make the request go through."

## 8. Designing a server API for consistent errors

A well-designed API standardizes how statuses, error codes, response schemas, and headers are chosen.

### 8.1. Example contract matrix

| Scenario | Status | Example code | Server behavior |
|---|---:|---|---|
| Malformed JSON syntax | 400 | `MALFORMED_REQUEST` | Do not run business logic |
| Missing or expired token | 401 | `INVALID_CREDENTIAL` | Return appropriate `WWW-Authenticate` |
| Valid token lacking permission | 403 | `INSUFFICIENT_PERMISSION` | Reject; do not disclose sensitive data |
| Non-existent ID | 404 | `RESOURCE_NOT_FOUND` | Do not return a resource representation |
| State disallows operation | 409 | `STATE_CONFLICT` | Provide a safe conflict code |
| ETag mismatches `If-Match` | 412 | `PRECONDITION_FAILED` | Do not apply conditional update |
| Syntactically valid body failing rules | 422 | `VALIDATION_FAILED` | Return field errors per schema |

This table is a sample contract. If an existing API uses 400 for validation or 404 to hide access denial, the client must follow the published convention.

### 8.2. Example creating ProblemDetail in Spring

```java
@ExceptionHandler(OrderValidationException.class)
ResponseEntity<ProblemDetail> handleValidation(
        OrderValidationException ex) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.UNPROCESSABLE_ENTITY,
        "The submitted order violates validation rules."
    );

    problem.setType(URI.create(
        "https://api.example/problems/order-validation"
    ));
    problem.setTitle("Order validation failed");
    problem.setProperty("code", "ORDER_VALIDATION_FAILED");
    problem.setProperty("errors", ex.violations());

    return ResponseEntity
        .status(HttpStatus.UNPROCESSABLE_ENTITY)
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
}
```

Spring Framework supports `ProblemDetail` and extension properties in modern versions. Verify your Jackson and Spring Boot configuration to ensure extension members serialize in the expected format. The example omits handlers for other exceptions.

### 8.3. Returning 401 with the proper challenge

Example Bearer challenge response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="catalog", error="invalid_token"
Content-Type: application/problem+json

{
  "type": "https://api.example/problems/invalid-credential",
  "title": "Authentication required",
  "status": 401,
  "code": "INVALID_CREDENTIAL"
}
```

The challenge must reflect the actual scheme and authentication guidance per standard. Never include tokens, credentials, or sensitive internal reasons in the response.

### 8.4. Preventing error bodies from leaking internals

An error response may reach end users, centralized logs, or other integrated systems. Include only what the client needs to act:

- Public, stable error code.
- Safe description free of secrets.
- Appropriate field paths and validation codes.
- Request ID/trace ID for lookup support.
- Retry/validator info when explicitly part of the contract.

Never include stack traces, SQL queries, internal hostnames, Java class names, server file paths, tokens, or another tenant's data in error bodies.

## 9. Handling non-standard or incomplete error bodies

Clients must prepare for responses that deviate from the ideal contract:

- 4xx status with no body.
- Empty body with `Content-Length: 0`.
- `Content-Type` is `text/plain` or HTML from a proxy/gateway.
- `application/problem+json` containing broken JSON.
- Body `status` field differing from the actual HTTP status.
- New extension fields appearing or arriving with unexpected types.
- Server returning localized messages or unsafe content.

A safe fallback strategy:

1. Extract the actual HTTP status and headers first.
2. If content type is Problem Details and the body parses cleanly, extract `type`, `code`, and known extensions.
3. If the body cannot be parsed, build a generic error from the status and request ID.
4. Never let a body-parsing failure hide the original status.
5. Never display untrusted raw body text to users without filtering/sanitizing.

Do not require every client to understand every extension field. Clients should ignore unknown fields and depend only on contracted fields.

## 10. Observability and error logging

To diagnose integration errors, record selectively:

| Field | Purpose |
|---|---|
| Upstream/service name | Identify the dependent system |
| HTTP method and route template | Identify the operation while avoiding URLs containing IDs |
| HTTP status | Classify the protocol result |
| Problem type or code | Classify the cause per contract |
| Exception category | Separate HTTP response errors from transport failures |
| Request ID / trace ID | Look up corresponding logs and traces |
| Attempt number | Distinguish individual attempts from the overall call |
| Duration | Measure latency and detect timeouts |
| Retry decision | Explain why the client did or did not resend |

Never log `Authorization`, cookies, passwords, refresh tokens, personal payloads, or full bodies by default. When payload inspection is required, use masked data with controlled access.

Metrics should use a bounded set of labels such as upstream, method, route template, status class, and error category. Never use request IDs, user IDs, or full URLs as metric labels because cardinality will explode.

## 11. Contract testing for the seven statuses

Unit tests for exception-mapping functions are useful, but insufficient. You must test an HTTP client actually receiving and processing responses.

| Test case | Simulated response | What to verify |
|---|---|---|
| Malformed request | 400 + Problem Details | Maps request error; no retry |
| Expired token | 401 + `WWW-Authenticate` | Refreshes per policy at most once; tokens not logged |
| Missing permission | 403 | No blind refresh/retry; permission error preserved |
| Missing resource | 404 | Maps not found; not arbitrarily converted to null |
| Conflicting state | 409 + code | Transitions to conflict-resolution workflow |
| Stale ETag | 412 | Does not resend old body with new validator |
| Business validation | 422 + errors | Parses field violations and surfaces them properly |
| Empty error body | 4xx without body | Exception still carries status |
| Broken JSON body | 4xx + malformed Problem Details | Fallback does not hide original status |
| Different content type | 4xx + `text/html` | Does not misparse or expose HTML |
| Body status mismatch | HTTP 422, body status 400 | Records contract violation, uses actual HTTP status |
| New extension field | 422 + unknown field | Ignores unknown field, still processes standard fields |

Available tools:

- `MockRestServiceServer` for testing `RestTemplate` and `RestClient` request/response interactions via Spring's corresponding API.
- `WireMock` or `MockWebServer` for real HTTP stub servers, especially when testing headers, content types, error bodies, redirects, or connections.
- `WebTestClient` for testing server endpoints; outbound `WebClient` usually pairs better with an HTTP stub server when verifying client behavior.
- Dedicated test helpers to verify request counts, especially for token refresh and retries.

A good test asserts status, exception type, error code, relevant headers, and attempt count. Do not assert only "an exception was thrown."

## 12. Integration scenario examples

### Scenario A: product update hits 412

1. Service A GETs `/products/p-42`, receiving ETag `product-v7`.
2. User edits the price.
3. Service A sends PUT with `If-Match: "product-v7"`.
4. Service B already updated the product to `product-v8` and returns 412.
5. Service A GETs the new representation, shows the current changes, and asks to merge or confirm.
6. Once new updated content is ready, the client sends a new request with ETag `product-v8`.

If the client swaps the header to `product-v8` while still sending the old payload, Service B's newer data can be overwritten.

### Scenario B: order creation returns 422

The client sends valid JSON, but product quantity exceeds the limit. The server returns 422 with code `QUANTITY_LIMIT_EXCEEDED` and an error on `items[0].quantity`. The adapter maps this to `ValidationException`; the UI binds the error to the exact field. The user adjusts the quantity and submits a new request.

Do not auto-retry because the same payload cannot become valid without changing the data or rules.

### Scenario C: 401 followed by token refresh

The client receives 401 with a challenge indicating the token is no longer valid. The token manager refreshes the access token and resends once. If the second attempt still returns 401, the client terminates the authentication flow and reports an error. If it receives 403, the client stops refreshing and inspects granted scopes/permissions.

## 13. Design and operations checklist

Before integrating an HTTP API, verify:

- [ ] The contract clearly defines the semantics of 400, 401, 403, 404, 409, 412, and 422.
- [ ] The client uses the actual HTTP status to classify outcomes.
- [ ] The API publishes Problem Details or an equivalent error schema.
- [ ] `type`/`code` identifiers are stable; the client does not rely on `detail` strings.
- [ ] 401 includes `WWW-Authenticate` matching the scheme; token refreshes are bounded.
- [ ] 403 is not mistaken for an expired token.
- [ ] 404 is handled per resource and security policies.
- [ ] 409 has a state-resolution workflow.
- [ ] 412 uses validators/ETags; clients never drop preconditions to overwrite data.
- [ ] 422 has a consistent validation-errors structure.
- [ ] Empty bodies, wrong content types, or broken JSON all have safe fallbacks.
- [ ] Domain exceptions preserve required status, code, and request ID.
- [ ] Retry policies never blindly resend 4xx requests.
- [ ] Logs/metrics/traces never leak secrets or sensitive data.
- [ ] Tests verify status, headers, body, exceptions, and attempt counts.

## 14. Self-check questions

1. One request has malformed JSON syntax, while another has valid JSON with an end date before the start date. How can an API use 400 and 422 to distinguish them?
2. Why should a client not refresh tokens infinitely upon receiving 403?
3. When receiving 404, can you conclude for certain that the resource does not exist? Explain the role of security policy.
4. What is the core difference between 409 and 412? Give one example for each status.
5. Why should a client not automatically update the ETag after a 412 and resend the old body?
6. Why classify errors by `code` or `type` instead of matching `detail` text?
7. If the server returns HTTP 422 but the Problem Details body cannot be parsed, what information should the client preserve?
8. For a POST that hits 401, when is resending after token refresh safe, and what property of the request body must be checked?

## 15. References

- **RFC 9110 — HTTP Semantics:** definitions of status codes 400, 401, 403, 404, 409, 412, 422 and request conditions. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` format, standard members, and extension members. https://www.rfc-editor.org/rfc/rfc9457
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer authentication, `WWW-Authenticate`, and `invalid_token` errors. https://www.rfc-editor.org/rfc/rfc6750
- **RFC 9110 — Conditional Requests:** ETag, `If-Match`, and preconditions in HTTP Semantics. https://www.rfc-editor.org/rfc/rfc9110#section-13
- **Spring Framework — REST Clients:** status and response handling with RestClient/WebClient. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — Error Responses:** `ProblemDetail`, `ErrorResponse`, and `ResponseEntityExceptionHandler`. https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html

Specific APIs and exception types depend on your project's JDK, Spring Framework, and HTTP connector versions. Check your dependency versions and test against real upstream responses before release.

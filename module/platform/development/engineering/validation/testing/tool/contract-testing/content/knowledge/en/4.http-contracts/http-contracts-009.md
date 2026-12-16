# Error Structures, Error Codes, and Information Consumers Must Read

When an HTTP API returns an error, the consumer needs to know more than "the request failed." It must decide **whether to fix input data, prompt the user to sign in, retry later, resolve a conflict, or halt the workflow**. Two responses sharing status `409 Conflict` can trigger completely different actions if one means out of stock while the other means an idempotency key was reused with a different payload.

In Java/Spring systems, **contract testing** must verify error cases with the same rigor as success cases. Pact lets consumers describe error responses their application code truly depends on and verify them against the provider; Pact Broker links contracts and verification results by version; Spring Cloud Contract can generate provider tests and stubs containing error responses. The goal is an error interface stable enough for consumers to handle reliably while avoiding leaking internal provider details.

## 1. HTTP Errors Are Also Part of the Contract

Suppose Order Service calls Inventory Service to reserve two items:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: order-451-reserve

{"sku":"SKU-451","quantity":2}
```

If stock is insufficient, the provider may return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "The requested quantity is not available.",
  "instance": "/problem-occurrences/occ-7a1",
  "code": "INSUFFICIENT_STOCK",
  "traceId": "trace-7a1"
}
```

In this situation, the consumer should inspect the **HTTP status** to classify the error tier, then read the **stable `code`** to identify "insufficient stock" precisely and perhaps offer the option to reduce quantity. `traceId` helps correlate logs during incident support. Consumers should not branch on the English prose in `detail`: that message may be reworded or localized without changing business meaning.

Distinguish three layers:

| Layer | What information does it hold? | What does the consumer use it for? |
|---|---|---|
| HTTP status | Protocol-level outcome, e.g., `400`, `401`, `409`, `429`, `503` | Classify the error and apply general handling policies |
| Business/machine-readable error code | Stable code like `INSUFFICIENT_STOCK`, `INVALID_QUANTITY` | Select specific business handling branch |
| Detail payload | `detail`, `errors`, `traceId`, `instance`, extra info | Display appropriate information, highlight invalid fields, aid diagnostics |

Not every API must use the field name `code` or the exact structure shown here. However, consumer and provider must agree on the **shape, semantics, and stability** of fields the consumer reads.

## 2. Designing Around Actual Consumer Needs

Before choosing a JSON schema, list the decisions the consumer must make upon receiving an error:

1. **Can the request be corrected?** If `quantity` is negative or `sku` is missing, the consumer needs to know which field failed and which rule was violated.
2. **Is user action needed?** For `INSUFFICIENT_STOCK`, the application can prompt for a lower quantity instead of retrying automatically.
3. **Should the login session be refreshed?** On `401`, the client can trigger authentication; `403` normally indicates an authorization issue distinct from being unauthenticated.
4. **Can it retry?** On `429` or `503`, the client can apply backoff and `Retry-After`, accounting for operation idempotency.
5. **Should a conflict be resolved?** On `409` or `412`, the client may reload the resource or update data before resending.
6. **Is support escalation needed?** A safe `traceId` or `instance` helps locate provider logs without exposing internal details.
7. **Can the workflow proceed?** An order must not be marked completed merely because an HTTP request was sent; the consumer must distinguish success, definite failure, and indeterminate timeout outcomes.

From these decisions, define concrete error contracts per interaction. Doing so avoids adding bloated fields "just in case" that no consumer actually uses.

## 3. Using Problem Details as a Foundational Error Structure

For HTTP APIs, **Problem Details for HTTP APIs** is a standardized error response format. Its JSON encoding uses media type `application/problem+json` (described in RFC 9457), with familiar members:

| Member | Meaning | Key notes |
|---|---|---|
| `type` | URI identifying the **problem type** | Should be stable; may link to docs. Default `about:blank` applies when no specific type exists |
| `title` | Short, human-readable summary of the problem type | Do not use as control-flow key; may be localized |
| `status` | HTTP status corresponding to the problem | Informational copy in body; actual HTTP status must stay consistent |
| `detail` | Specific explanation of this problem occurrence | May vary by case, language, and security policy |
| `instance` | URI identifying a specific occurrence | Can link to an incident record if supported |

Applications may add **extension members** such as `code`, `errors`, `traceId`, or `retryable`. Extensions carry no universal standard semantics on their own; when published, the provider must define their meaning and consumer usage.

Example validation error:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-reservation",
  "title": "Invalid reservation",
  "status": 422,
  "detail": "One or more reservation fields are invalid.",
  "code": "INVALID_RESERVATION",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than zero."
    }
  ],
  "traceId": "trace-402"
}
```

`errors` is an extension defined by the example API, **not a mandatory RFC 9457 field**. `pointer` points into the request JSON using JSON Pointer syntax; `message` is only for display or diagnostics. If a team uses `field` instead of `pointer`, that is equally valid once agreed upon by both sides.

### 3.1. Should "type" or "code" be the primary identifier?

Two common design styles exist:

- **`type` as primary identifier:** the consumer branches on the problem-type URI, e.g., `https://api.example.test/problems/insufficient-stock`; `code` is optional convenience if needed.
- **`code` as primary system identifier:** the consumer branches on a stable machine-readable code like `INSUFFICIENT_STOCK`, while `type` provides description and documentation for the same error category.

Both work well. What matters is choosing **one consistent convention**. Never turn `type` into a unique per-request URI, because consumers can no longer recognize the *problem category*. Per-occurrence URIs, if needed, belong in `instance`.

### 3.2. Do not equate plain JSON with Problem Details

`application/json` and `application/problem+json` are two distinct media types even though both use JSON syntax. If an API advertises error responses as Problem Details, the consumer must support that representation; when sending `Accept`, consider including both:

```http
Accept: application/json, application/problem+json
```

Do not assume every client sending `Accept: application/json` automatically declares acceptance of exact `application/problem+json`. In Spring, check message converters, exception handlers, and content negotiation configuration so errors still produce the committed representation.

## 4. Choosing HTTP Status by Error Nature

HTTP codes indicate outcome class, not business error codes. For JSON APIs, consider this design reference:

| HTTP status | Typical scenario | Information consumers typically need |
|---|---|---|
| `400 Bad Request` | Malformed JSON syntax, uninterpretable request parameters | General `code`; optional safe error location |
| `401 Unauthorized` | Missing or invalid authentication credentials | Auth policy; `WWW-Authenticate` where applicable |
| `403 Forbidden` | Authenticated yet unauthorized to perform action | Access error code; avoid revealing protected data |
| `404 Not Found` | Resource does not exist, or intentionally hidden by policy | Suitable code; consumers avoid inferring hidden state |
| `409 Conflict` | Current resource state conflicts with operation | Code distinguishing out of stock, version conflict, or idempotency |
| `412 Precondition Failed` | `If-Match` or other precondition failed | Version conflict info and how to reload |
| `415 Unsupported Media Type` | Request sent with unsupported media type | How to resend with an accepted `Content-Type` |
| `422 Unprocessable Content` | Syntactically readable body violates processing rules | Field error list or business code |
| `429 Too Many Requests` | Rate limit exceeded | Retry policy; `Retry-After` if supplied |
| `500 Internal Server Error` | Unexpected provider error | General error code, trace ID; never expose stack traces |
| `502 Bad Gateway` / `504 Gateway Timeout` | Gateway received upstream error or timed out | Indeterminate operation status and retry policy |
| `503 Service Unavailable` | Provider temporarily unavailable | `Retry-After` if present, backoff, and fallback |

This table is a **design guide**, not a rigid single mapping for every API. For instance, "insufficient stock" may be exposed as `409` due to conflict with stock state, while another system picks another 4xx code. Once published, changing status codes can break consumers branching on status.

Commonly confused cases:

- `400` denotes syntax or request-interpretation failure; `422` fits when syntax is valid yet content cannot be processed per published rules.
- `401` concerns authentication, whereas `403` concerns authorization. The English phrase "Unauthorized" on 401 often misleads developers.
- `409` may represent business conflict or idempotency conflict. Both share the status yet require distinct business codes.
- `404` may intentionally mask the existence of protected resources; consumers must not infer permissions from responses.
- `503` is usually transient, yet does not mean clients may unconditionally retry every operation.

## 5. Business Error Codes Must Be Stable and Clearly Scoped

When designing `code`, use machine-readable identifiers rather than natural-language descriptions. Examples:

| Error code | Illustrative HTTP status | Meaning and consumer action |
|---|---|---|
| `INVALID_QUANTITY` | 422 | Fix quantity; optionally highlight quantity field |
| `INSUFFICIENT_STOCK` | 409 | Do not retry immediately; offer choosing a lower quantity |
| `SKU_NOT_FOUND` | 404 | Review SKU or product catalog |
| `IDEMPOTENCY_KEY_CONFLICT` | 409 | Do not replay that key with a different payload |
| `VERSION_CONFLICT` | 412 | Reload resource/ETag and ask user to confirm changes |
| `RATE_LIMIT_EXCEEDED` | 429 | Wait per policy, avoid tight retry loops |
| `UPSTREAM_UNAVAILABLE` | 503 | Apply backoff/circuit breaker if operation is safe to retry |
| `INTERNAL_ERROR` | 500 | Show generic error and record correlation/trace ID |

A good error code should have:

1. **Stable meaning:** the same code represents the same category of issue; never repurpose it later for a different error.
2. **Useful granularity:** if two errors require different consumer actions, consider two distinct codes.
3. **Documented scope:** which codes belong to which endpoints/services, and which are shared across APIs.
4. **Extensibility plan:** consumers need a safe fallback when receiving an unfamiliar new code.
5. **Relationship to HTTP status:** docs must state the status/code combinations the provider actually emits.

Do not rename `INSUFFICIENT_STOCK` to `OUT_OF_STOCK` merely for cosmetic preference: that can break existing clients. When adding new codes, ensure older consumers can gracefully handle unrecognized codes.

## 6. Validation Errors: Identifying the Right Fields for Consumer Handling

For forms or complex input APIs, consumers often need to know **which field failed**. Example:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"","quantity":0}
```

Provider may return:

```json
{
  "type": "https://api.example.test/problems/invalid-reservation",
  "title": "Invalid reservation",
  "status": 422,
  "code": "INVALID_RESERVATION",
  "errors": [
    {"pointer": "/sku", "code": "REQUIRED", "message": "SKU is required."},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE", "message": "Quantity must be positive."}
  ]
}
```

Constraints to clarify:

- Must `errors` be an array, can it be empty, and does ordering matter?
- Does `pointer` use JSON Pointer relative to the request body or internal Java bean/field names? For nested structures, `/items/0/quantity` is clearer than `items[0].quantity` if adopting JSON Pointer.
- Field-level `code` states the violation category (required, format, range); problem-level code represents the error group.
- `message` may vary in wording or language; consumers should use `code` and `pointer` to highlight fields.
- For cross-field errors, use a problem-level code or a clearly documented target location; do not force every rule onto an arbitrary field.
- Never echo `rejectedValue` when it could contain passwords, tokens, personal data, or sensitive content.

A field-error contract does not need to freeze every word of message prose. Lock the semantics, field names, data types, and error codes the client relies on; test localized prose separately if localization is an API commitment.

## 7. Which Information Should Consumers Read, and Which Is Only for Observability?

| Field | Use in consumer logic? | Reason |
|---|---|---|
| HTTP status | Yes, for classification | Decides auth, conflict, rate-limit, and server-error branches |
| Stable `type` or `code` | Yes, when published | Selects exact business handling |
| `errors[].pointer` and `errors[].code` | Yes, for input errors | Maps errors to UI fields or API adapters |
| `Retry-After` | Yes, if client retries | Communicates wait interval per protocol |
| `WWW-Authenticate` | Yes, if client supports that auth scheme | Expresses auth challenge |
| `title` / `detail` / `message` | Mainly for safe display | Phrasing and language may change |
| `traceId` / `instance` | For logging and incident support | Identifies occurrences; not a business code |
| Stack traces, SQL table names, internal hosts | Should not appear in public responses | Leaks implementation details or sensitive data |

If `traceId` is provided, the contract should specify its optional presence and format. **Never** tie tests to one hard-coded trace value. In multi-service environments, correlation/trace IDs help trace failures yet never replace error codes interpretable by consumers.

Additionally, `detail` must never be a raw exception message. Strings like `SQL syntax error at table payment_credentials` or full stack traces are both unstable and security risks. Internal logs can store richer diagnostics under access control; public responses need only actionable client information.

## 8. Designing Retries and Idempotency from Error Semantics

Consumers commonly encounter three very different categories of outcomes:

1. **Definite request errors:** `INVALID_QUANTITY`, `IDEMPOTENCY_KEY_CONFLICT`. Retrying the same data generally accomplishes nothing.
2. **State-dependent errors:** `INSUFFICIENT_STOCK`, `VERSION_CONFLICT`. Consumers should re-evaluate state or ask the user to adjust.
3. **Transient errors:** `RATE_LIMIT_EXCEEDED`, `UPSTREAM_UNAVAILABLE`. Retrying can help if the API and operation allow it.

`Retry-After` in HTTP can contain wait seconds or an HTTP-date. Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
```

This header does not make every request safe to retry. For `GET`, repeating usually causes no side effects; for state-creating `POST`, the consumer needs an idempotency policy or outcome verification before resending.

Crucially, **a timeout is not an HTTP error response**. If a client sends a request, the provider succeeds, and the network drops before the response arrives, the consumer does not know the final outcome. Never assume a request failed solely from `IOException` or timeout. For writes, use idempotency keys, status queries, or reconciliation workflows.

A custom API flag like `retryable: true` can offer a hint, yet clients must still apply retry caps, exponential backoff, jitter, and per-operation safety policies. Never retry indefinitely based on a body flag.

## 9. Implementing Consistent Errors in Spring Boot

Spring Framework provides `ProblemDetail` for Problem Details representations. In Spring Boot 3 / Spring Framework 6+, you can build a `@RestControllerAdvice` to standardize error responses. The illustrative snippet below assumes the controller throws `InsufficientStockException` and uses Bean Validation for inputs:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService service;

    ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    ResponseEntity<ReservationResponse> reserve(
            @Valid @RequestBody ReserveRequest request,
            @RequestHeader("Idempotency-Key") String key) {

        ReservationResponse result = service.reserve(request, key);
        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }
}

record ReserveRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record ReservationResponse(
    String reservationId,
    String status
) {}
```

Handling business and validation errors with `ProblemDetail`:

```java
@RestControllerAdvice
class ReservationErrorHandler {

    private static final MediaType PROBLEM_JSON =
        MediaType.parseMediaType("application/problem+json");

    @ExceptionHandler(InsufficientStockException.class)
    ResponseEntity<ProblemDetail> insufficientStock(
            InsufficientStockException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Requested quantity exceeds available stock."
        );
        problem.setType(URI.create(
            "https://api.example.test/problems/insufficient-stock"));
        problem.setTitle("Insufficient stock");
        problem.setProperty("code", "INSUFFICIENT_STOCK");

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(PROBLEM_JSON)
            .body(problem);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidRequest(
            MethodArgumentNotValidException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.UNPROCESSABLE_ENTITY,
            "One or more reservation fields are invalid."
        );
        problem.setType(URI.create(
            "https://api.example.test/problems/invalid-reservation"));
        problem.setTitle("Invalid reservation");
        problem.setProperty("code", "INVALID_RESERVATION");

        List<Map<String, String>> errors = ex.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                "pointer", "/" + error.getField().replace(".", "/"),
                "code", "INVALID_FIELD"
            ))
            .toList();

        problem.setProperty("errors", errors);
        return ResponseEntity.status(HttpStatus.UNPROCESSABLE_ENTITY)
            .contentType(PROBLEM_JSON)
            .body(problem);
    }
}
```

This is an **illustrative implementation skeleton**; imports, services, exceptions, and test configuration must be supplied by the project. In production code, validation errors should map each `FieldError` to a specific stable code (such as `MUST_BE_POSITIVE`), rather than one generic `INVALID_FIELD` as in this minimal example. For nested JSON structures, convert field names to JSON Pointers with proper escaping; `.replace(".", "/")` illustrates simple fields only.

`ProblemDetail` supports standard properties and extensions via `setProperty`; Spring/Jackson serializes them per Problem Details conventions. Run tests against your application's actual MVC/converter configuration to confirm `Content-Type` and emitted fields, especially with custom exception handlers.

### Do not turn all exceptions into business errors

Missing headers, wrong media types, unparseable JSON, auth failures, and domain errors arise at different layers. Adding a handler for `InsufficientStockException` does not automatically unify all other errors. Define a consistent policy across framework errors, security filters, and gateways while preserving required protocol headers such as `WWW-Authenticate` or `Retry-After` where applicable.

## 10. How Java/Spring Consumers Read Errors

A resilient client separates **protocol decoding**, **error code interpretation**, and **business handling**. Illustrative logic:

```text
response = POST /api/reservations

if HTTP 201:
    read ReservationResponse and proceed with order creation
if HTTP 409 and code == INSUFFICIENT_STOCK:
    prompt user to adjust quantity
if HTTP 409 and code == IDEMPOTENCY_KEY_CONFLICT:
    stop replay, record integration issue
if HTTP 422 and code == INVALID_RESERVATION:
    read errors[] to highlight input fields
if HTTP 401:
    execute appropriate authentication flow
if HTTP 429 or 503:
    check Retry-After, HTTP method, and safety before retrying
if remaining HTTP 5xx or unrecognized code:
    return controlled upstream error and log traceId
if connection error or timeout:
    outcome may be indeterminate; apply idempotency/lookup workflow
```

With Spring `RestClient` or `WebClient`, centralize error handling inside the adapter instead of duplicating branching across business controllers. When parsing Problem Details, allow new extensions without breaking existing fields; when using Java/Jackson DTOs, configure unknown-property tolerance per project policy.

A simple DTO covering only the fields the consumer uses might be:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
record ApiProblem(
    String type,
    Integer status,
    String code,
    String traceId,
    List<ApiFieldError> errors
) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record ApiFieldError(
    String pointer,
    String code
) {}
```

The consumer does not need to deserialize every Problem Details field if it relies only on `status`, `code`, and `errors`. Still, it must handle non-Problem Details responses (e.g., a gateway returning HTML or an empty body), malformed JSON bodies, missing `code`, or newly introduced codes. That is vital for integration fault tolerance.

## 11. Pact: Testing Error Interactions from the Consumer Side and Verifying the Provider

Consumer-driven contracts should start from the client code branches executed on errors. For instance, Order Service must receive `409/INSUFFICIENT_STOCK` when an SKU is out of stock.

Illustrative Pact interaction with Pact JVM/JUnit 5 (imports and concrete HTTP client class omitted):

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryErrorPactTest {

    @Pact(consumer = "Order Service", provider = "Inventory Service")
    RequestResponsePact outOfStock(PactDslWithProvider builder) {
        return builder
            .given("SKU-451 has zero available stock")
            .uponReceiving("a reservation request with insufficient stock")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json, application/problem+json",
                "Idempotency-Key", "pact-out-of-stock-451"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-451")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(409)
            .headers(Map.of("Content-Type", "application/problem+json"))
            .body(new PactDslJsonBody()
                .stringValue(
                    "type",
                    "https://api.example.test/problems/insufficient-stock")
                .stringValue("code", "INSUFFICIENT_STOCK")
                .stringType("traceId"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "outOfStock")
    void clientMapsOutOfStockError(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        OutOfStockException error = assertThrows(
            OutOfStockException.class,
            () -> client.reserve("SKU-451", 2, "pact-out-of-stock-451")
        );

        assertEquals("INSUFFICIENT_STOCK", error.code());
    }
}
```

`stringType("traceId")` indicates the consumer needs only a string, not a fixed trace ID. `stringValue("code", "INSUFFICIENT_STOCK")` enforces the exact error code because the client branches on it. If the API does not commit to returning a trace ID, do not add a mandatory matcher merely because observability infrastructure happens to supply one.

Consumer tests must invoke the **real `InventoryClient`** to verify both HTTP request construction and error response handling. Mocking the client class to throw an exception directly skips verifying HTTP status, `Content-Type`, and JSON-to-business-code mapping.

Provider verification pulls published Pacts, sets up state `SKU-451 has zero available stock`, and sends the request to the real Spring app. Example state handler:

```java
@State("SKU-451 has zero available stock")
void sku451IsUnavailable() {
    inventoryTestFixture.replaceAvailable("SKU-451", 0);
}
```

`inventoryTestFixture` is a project-specific test utility; states must be reproducible without relying on shared data. If the provider changes `code`, `status`, or `Content-Type`, this interaction detects the change.

**Limitation:** A Pact interaction verifies the response to the described request. It does not prove the provider left inventory untouched after a failed request or that a retried request does not create duplicate transactions. Multi-call invariants and side effects require separate provider integration/scenario tests.

## 12. Spring Cloud Contract: Generating Tests and Stubs for Error Responses

When the provider manages contracts with Spring Cloud Contract, validation error branches can be expressed like this:

```groovy
Contract.make {
    description "Reject a reservation with a non-positive quantity"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            header("Accept", "application/json, application/problem+json")
            header("Idempotency-Key", "scc-invalid-qty-451")
        }
        body(
            sku: "SKU-451",
            quantity: 0
        )
    }

    response {
        status 422
        headers {
            header("Content-Type", "application/problem+json")
        }
        body(
            type: "https://api.example.test/problems/invalid-reservation",
            title: "Invalid reservation",
            status: 422,
            code: "INVALID_RESERVATION",
            errors: [
                [pointer: "/quantity", code: "INVALID_FIELD"]
            ]
        )
    }
}
```

The Spring Cloud Contract Verifier plugin generates provider tests from the contract; generated stub artifacts allow consumers to test error handling against the same structure without running the provider. Provider tests must still set up appropriate data and endpoint configurations; never assume a stub proves the real API behaves identically.

If the implementation publishes a granular code such as `MUST_BE_POSITIVE`, put that exact code in the contract instead of the generic example code. When responses contain dynamic fields like `traceId` or `instance`, use appropriate matchers or omit them if unused by the client; never freeze one test run's ID.

## 13. Error Test Matrix Needed for a Reservation API

So contracts do not cover only the happy path, identify key scenarios:

| State/request | Agreed HTTP status | Error code | What consumer must prove |
|---|---|---|---|
| Malformed JSON | 400 | `MALFORMED_JSON` | Display/log request error, do not parse as success response |
| `quantity=0` | 422 | `INVALID_RESERVATION` | Read `errors[].pointer`, highlight quantity |
| SKU does not exist | 404 | `SKU_NOT_FOUND` | Show alternative SKU selection |
| SKU has 0 stock, requests 2 | 409 | `INSUFFICIENT_STOCK` | Show out-of-stock message, avoid tight retries |
| Reuse key with different payload | 409 | `IDEMPOTENCY_KEY_CONFLICT` | Stop invalid replay |
| Missing/invalid credentials | 401 | `AUTH_REQUIRED` if published | Distinguish login error, avoid leaking credentials |
| Authenticated yet lacking permission | 403 | `ACCESS_DENIED` if published | Do not disclose hidden data |
| Send `Content-Type: text/plain` | 415 | `UNSUPPORTED_MEDIA_TYPE` if published | Fix request media type |
| Exceed rate limit | 429 | `RATE_LIMIT_EXCEEDED` | Backoff, read `Retry-After` if present |
| Inventory temporarily down | 503 | `SERVICE_UNAVAILABLE` | Safe retry/fallback policy |

Not every endpoint needs every row in the table. Pick scenarios where the consumer actually has handling branches, and add provider tests for errors involving side effects. A consumer may treat `403` and `404` identically in UI per security policy; contracts should describe precisely what the provider commits to returning.

### Testing error responses in Spring MVC

In Spring Boot, `MockMvc` tests the provider's real handlers. Example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReservationErrorContractTest {

    @Autowired MockMvc mvc;

    @Test
    void invalidQuantityHasStableProblemCodeAndField() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.parseMediaType(
                    "application/json, application/problem+json"))
                .header("Idempotency-Key", "invalid-qty-test-451")
                .content("""
                    {"sku":"SKU-451","quantity":0}
                    """))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
            .andExpect(jsonPath("$.code").value("INVALID_RESERVATION"))
            .andExpect(jsonPath("$.status").value(422))
            .andExpect(jsonPath("$.errors[0].pointer").value("/quantity"));
    }
}
```

If a response contains multiple field errors, array order may be uncommitted. In that case assert an element with `pointer=/quantity` exists instead of assuming `errors[0]`. This snippet assumes the request fails only on quantity, illustrating one deterministic case. Proper fixtures, security settings, and exception handlers are needed for tests to reach the intended branch.

Providers also need post-condition tests—for instance, confirming stock remains unchanged after a quantity error—and multi-call idempotency tests. These checks complement HTTP-boundary contract tests.

## 14. Evolving Error Contracts Without Breaking Consumers

An API may leave its endpoint and success response schema unchanged yet still break integrations by changing error reporting:

| Provider change | Risk to consumer |
|---|---|
| `409 + INSUFFICIENT_STOCK` becomes `422 + OUT_OF_STOCK` | Status/code branching stops matching |
| Removing `code` from error responses | Clients lose ability to distinguish causes sharing an HTTP status |
| Changing `errors` from array to object | Form mappers or deserializers fail |
| Changing `pointer` from JSON Pointer to Java bean field name | Clients highlight wrong fields |
| Adding a new business error code | Clients with closed enums fail on unknown codes |
| Changing `Content-Type` from `application/problem+json` to HTML | Clients fail to parse error response |
| Changing `Retry-After` or advertised wait behavior | Retry policy and UX degrade |
| Putting machine codes in `detail` prose | Clients relying on display strings break on localization |

Certain additive changes may remain compatible if consumers are designed flexibly—such as adding `traceId` or new extension fields. Still, "adding a field" can break overly strict deserializers; verify against all supported consumers.

A safe change workflow includes:

1. Identify which fields and error codes consumers actually read.
2. Update or add Pact interactions / Spring Cloud Contracts for the new behavior.
3. Run provider verification on the new provider build, and consumer tests against matching stubs/contracts.
4. Tag contracts and verification results with exact versions, branches, and environments.
5. With Pact Broker, run `can-i-deploy` to evaluate compatibility evidence across recorded versions.
6. If a change can break consumers, retain old behavior during a transition period or release an appropriate API version with migration guidance.

Pact Broker evaluates only described and verified interactions. It cannot detect changes to an error code that no consumer ever put into a contract.

## 15. Bringing Error Contracts into CI/CD and Operations

A practical automated cycle:

```mermaid
flowchart TD
    A[Consumer defines error-handling branches] --> B[Consumer test with Pact mock or SCC stub]
    B --> C[Publish versioned contract/stub]
    C --> D[Provider runs verification against Spring app]
    D --> E[Run stateful tests for post-conditions and retries]
    E --> F[Check pre-deploy compatibility]
    F --> G[Deploy and monitor error rates, codes, traceId]
```

Details to capture in pipelines and logs:

- Interaction name, request method/path, HTTP status, stable error code, and consumer/provider versions.
- Response `Content-Type` and behavioral headers such as `Retry-After` when present.
- Provider state or fixture used, with enough context to reproduce failures.
- Trace/correlation ID for cross-service incident investigation.
- Data to **scrub from logs and contract artifacts**: Authorization tokens, session cookies, passwords, personal data, and error bodies holding sensitive information.

In production operations, tracking error rates by business code reveals subtle shifts invisible from HTTP status alone. For example, a flat `409` rate paired with a spike in `IDEMPOTENCY_KEY_CONFLICT` signals a client changed how it generates keys. This monitoring complements contract tests and exposes cases not yet encoded into interactions.

For third-party APIs, consumers can use Pact mocks/stubs to test how adapters handle vendor errors; since vendors do not participate in verification, add sandbox smoke tests and monitoring. Never report "provider compatibility verified" solely because consumer tests pass against self-authored fixtures.

## 16. Checklist for Designing and Testing Error Responses

- [ ] Identified what actions the consumer must take for each significant error scenario.
- [ ] Every error has an appropriate HTTP status and a stable business error code when clients branch on it.
- [ ] Agreed on response structure and `Content-Type`, including errors emitted by frameworks or gateways.
- [ ] If using Problem Details, `type`, `title`, `status`, `detail`, `instance`, and extensions are defined purposefully.
- [ ] `errors` has a clear structure for validation errors, with pointers/codes clients can process.
- [ ] Business branching never depends on `detail` or `message` prose.
- [ ] Safe fallbacks exist for unknown error codes, missing/malformed bodies, and network failures lacking HTTP responses.
- [ ] Retry policy, `Retry-After`, timeouts, and idempotency are documented explicitly.
- [ ] Public responses never contain stack traces, SQL, credentials, or personal data.
- [ ] Consumer tests exercise the real HTTP client/adapter, checking status, media type, code, and error mapping.
- [ ] Provider verification runs against isolated test data states and checks real responses.
- [ ] Post-conditions, concurrency, and replays have supplemental integration/scenario tests.
- [ ] Contracts, stubs, and verification results are versioned for CI/CD.
- [ ] Adding, removing, renaming error codes, or changing response structures is evaluated as a contract change.

A **good error contract** moves the consumer from "request failed" to "knowing exactly what to do next." HTTP status handles classification, stable error codes handle business decisions, and detail fields support users and operations. When these commitments are expressed clearly in Pact, Spring Cloud Contract, isolated test data, and CI/CD compatibility checks, integration-breaking changes can be caught before reaching API consumers.

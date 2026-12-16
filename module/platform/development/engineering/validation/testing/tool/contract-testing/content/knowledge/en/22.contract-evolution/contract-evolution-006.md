# Changing Status Codes, Headers, or Error Structures

An API can keep the exact same URL and HTTP method and still break consumers simply by changing a **status code**, a **response header**, or the **error body structure**. For example, a consumer treats HTTP 404 as "order does not exist," yet the provider switches that case to 200 with an error body; or the provider still returns 422 yet changes the `Content-Type` header from `application/json` to `application/problem+json` that the client cannot decode. These are all changes to the HTTP response contract, even though the endpoint did not change.

In **contract testing** with Pact and Spring Cloud Contract, a response contract is more than just the success JSON. It encompasses status, headers, body, error payloads, and the semantics the consumer actually relies on. Whether a change is compatible depends on **published consumer behavior**, how matchers are defined, and the deployment order between consumer and provider.

This lesson focuses on evaluating and rolling out changes across those three groups in Java/Spring: identifying breaking changes, designing error contracts, writing interactions for error cases, evolving via expand-and-contract, and using Pact Broker/CI to catch changes before deployment. The scope fits services learning to automate contract testing with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification and CI/CD integration.

## 1. A Response Contract Consists of More Than a JSON Body

An HTTP response can be described through the following parts:

| Component | Example | What consumers may depend on |
|---|---|---|
| Status code | 200, 201, 202, 204, 404, 409, 422, 429, 503 | Success branches, retries, business errors |
| Headers | `Content-Type`, `Location`, `ETag`, `Retry-After` | Decoding method, navigation, caching, retry |
| Success body | `OrderDto` JSON | Field names, data types, business values |
| Error body | Problem Details or custom error envelope | Error codes, messages, field errors, correlation |
| Content negotiation | `application/json`, `application/problem+json` | Selected serializer/deserializer |
| Semantics | Idempotency, retry-after, conditional requests | How consumers retry or handle outcomes |

An example success response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-42
ETag: "order-v7"

{
  "orderId": "ORD-42",
  "status": "CREATED"
}
~~~

And an error response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-confirmed",
  "title": "Order cannot be confirmed",
  "status": 409,
  "detail": "The order has already been confirmed.",
  "code": "ORDER_ALREADY_CONFIRMED"
}
~~~

Consumers may not care about every header or every field in the body. Contracts should record **what the consumer actually needs to operate**, rather than unnecessarily locking down the entire implementation. However, if the consumer branches on status or reads `Retry-After` to adjust retries, that part is an important contract even though it is outside the JSON body.

### 1.1. Distinguishing Syntax from Semantics

Two responses can share the same JSON structure yet carry different semantics:

- 200 + order body: request succeeded.
- 202 + operation body: request accepted for asynchronous processing, not yet completed.
- 204: succeeded with no response body.
- 404: resource not found, or API intentionally hides existence.
- 409: conflict with current resource state.
- 422: syntactically understood request violating business/validation rules per API convention.
- 429: rate limited; `Retry-After` may guide retry timing.
- 503: service temporarily unavailable; retries must follow policy and idempotency capabilities.

Never swap 202 for 200 just because "both are 2xx." Consumers may expect to poll an operation upon receiving 202; 200 could mislead them into thinking work is complete. Similarly, 404 and 403 can carry different security intents. **Broad 2xx/4xx/5xx status classes are insufficient to describe a contract.**

## 2. When Is a Status Code Change a Breaking Change?

The status code is a direct part of the HTTP response. If the consumer contract demands an exact status, changing status on the provider can fail Pact or generated provider tests even if the body stays unchanged.

| Before | After | Risk to consumer |
|---|---|---|
| 200 OK | 202 Accepted | Consumer may mistakenly believe task is complete |
| 200 OK | 204 No Content | Client tries to deserialize body when none exists |
| 201 Created | 200 OK | Consumer may need `Location` or newly-created resource semantics |
| 404 Not Found | 200 OK + error body | Consumer checking only status may treat error as success |
| 404 Not Found | 403 Forbidden | Changes access-permission semantics and handling branch |
| 400 Bad Request | 422 Unprocessable Content | Consumer may map specific status to different validation errors |
| 409 Conflict | 400 Bad Request | Consumer loses ability to distinguish state conflict from malformed request |
| 429 Too Many Requests | 503 Service Unavailable | Retry policy, metrics, and circuit breakers may differ |
| 503 Service Unavailable | 500 Internal Server Error | Consumer may not retry 500 errors or may classify incidents differently |

This table is a risk assessment, not a claim that every consumer breaks. One consumer might accept a range of statuses via matchers or generic handling; another might depend on an exact status. **Contract tests must reflect what consumers need**, rather than labeling all status changes as always breaking or always safe.

### 2.1. Example of a Consumer Depending on Status

Suppose `checkout-service` calls `order-service`:

~~~java
Mono<OrderView> getOrder(String id) {
    return webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderView.class);
}
~~~

This code handles 2xx using `WebClient` defaults and converts 4xx/5xx statuses into errors; it does not yet distinguish 404 from 409 in detail. If the consumer requires different behavior by status, it must handle them explicitly, for instance:

~~~java
Mono<OrderView> getOrder(String id) {
    return webClient.get()
        .uri("/v1/orders/{id}", id)
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            if (response.statusCode().value() == 404) {
                return Mono.error(new OrderNotFoundException(id));
            }
            if (response.statusCode().value() == 409) {
                return response.bodyToMono(ApiProblem.class)
                    .flatMap(problem -> Mono.error(
                        new OrderConflictException(problem.code())));
            }
            return response.createException().flatMap(Mono::error);
        });
}
~~~

Example abbreviated; exceptions and DTOs are application code. When a consumer branches like this, statuses 404 and 409 are **logic inputs**, so changing them must be reviewed as a contract change.

### 2.2. Exact Status Code Matcher or Status Set?

With Pact, a typical response interaction declares a specific status, such as 200 or 404. If a consumer accepts multiple statuses and has logic for each, describe separate interactions for meaningful scenarios. Do not vaguely loosen status checks just to let any provider response pass.

One interaction for an existing order and one for a missing order:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact existingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-42 exists")
        .uponReceiving("a request for an existing order")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("orderId", "ORD-42")
            .stringValue("status", "PAID"))
        .toPact();
}
~~~

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("a request for a missing order")
        .path("/v1/orders/ORD-404")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringType("title", "Order not found")
            .integerType("status", 404)
            .stringValue("code", "ORDER_NOT_FOUND"))
        .toPact();
}
~~~

Example uses Pact JVM DSL; imports and declaring multiple `@Pact` methods depend on JUnit integration/version. The goal is clarifying that **404 is an independent response contract**, not just a secondary error body of the 200 interaction.

## 3. Headers Are Part of the Contract, Even Though Often Forgotten

Headers can control how consumers decode, authenticate, cache, retry, or trace requests. Header changes must be evaluated by meaning, not just by name.

| Header | Role | Example potentially breaking change |
|---|---|---|
| `Content-Type` | Selects body format | `application/json` → `application/problem+json` when client only has JSON DTO decoder |
| `Location` | Locates new resource or operation | Dropping header after 201 leaves consumer unaware of newly created URI |
| `Retry-After` | Guides when to retry | Dropping header in 429/503 strips server-specified retry policy |
| `ETag` | Validator for conditional requests | Changing semantics or format used by consumer in `If-Match`/`If-None-Match` |
| `Cache-Control` | Caching policy | Changing public/private or max-age can cause stale/leaked data |
| `WWW-Authenticate` | Authentication challenge | Dropping challenge or changing scheme prevents client re-authentication |
| `Deprecation` / `Sunset` | API lifecycle notice | Changing how consumers read end-of-support warnings |
| `X-Correlation-ID` or `traceparent` | Links logs/traces | Dropping correlation ID can break traceability if required by consumer |

### 3.1. Header Names and Header Values

HTTP header names are case-insensitive per HTTP semantics. `Content-Type` and `content-type` are the same header name. Yet **header values** have their own rules; not all values are treated identically.

For example:

~~~http
Content-Type: application/json
~~~

and

~~~http
Content-Type: application/problem+json
~~~

are not two spellings of the same media type. Consumers may select decoders based on `Content-Type`, so changing media type is a significant change.

For Pact, verify the matchers declared for headers and how the verifier matches values. Do not rely on header-name casing differences to create new contracts; focus on **values and semantics**. For headers carrying tokens, timestamps, or dynamic IDs, type/format matchers may be needed instead of exact values.

### 3.2. Content-Type: Small Header Change, Big Change in Reading the Body

A JSON response can be sent as `application/json` or `application/problem+json`. Both contain JSON syntax, yet consumer frameworks do not necessarily map them into the same DTO or handling branch.

For example:

~~~java
webClient.get()
    .uri("/v1/orders/{id}", id)
    .retrieve()
    .bodyToMono(OrderView.class);
~~~

If the provider returns an error body as Problem Details while the consumer only expects DTO `OrderView`, decoding can fail or lose information. Consumers should have handlers matching the error status and media type.

### 3.3. Location and 201 Created

When creating a resource:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-42
Content-Type: application/json
~~~

Consumers can use `Location` to fetch the newly created resource. If the provider changes 201 to 200 and omits `Location`, even if the body still holds `orderId`, consumers relying on that header break. If consumers do not use `Location` and contracts do not require it, adding a `Location` header is generally a safer additive change.

### 3.4. Retry-After and 429/503 Statuses

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
~~~

Consumers can wait before retrying. If the provider omits `Retry-After` or changes the value format to one the client parser does not support, retry behavior may become too aggressive or unbounded. Clearly decide whether the API supports delay-seconds, HTTP-date, or both per standards and client capabilities.

### 3.5. Do Not Contract Infrastructure Headers

Some headers are generated automatically by proxies, gateways, load balancers, or servers: `Server`, `Date`, `Via`, certain trace headers. If the consumer does not depend on them, do not lock exact values in Pact. Doing so makes contracts fragile due to environment differences even when the API remains compatible.

Include in contracts only the headers the consumer **reads, sends back, or relies on for decisions**. If a header is purely for internal observability, test it at the appropriate observability or integration layer.

## 4. Error Structure Is Public API, Not an Internal Detail

Many systems write Pacts only for success responses. Yet consumers frequently need controlled error handling: missing orders, state conflicts, invalid data, insufficient permissions, rate limits, or provider downtime.

An error contract should specify:

- Status code.
- `Content-Type`.
- Stable error code for consumer branching.
- Body structure and field types.
- Which fields may be absent or null.
- How field-level validation errors are represented.
- Correlation/trace identifier if needed by the consumer.
- Rules preventing exposure of sensitive information.

Do not force consumers to parse free-form message strings to identify errors. Messages can vary by language, wording, or phrasing; **stable error codes** are far better for machine logic.

### 4.1. Using Problem Details

RFC 9457 defines Problem Details for HTTP APIs, obsoleting and replacing RFC 7807. An example response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/v1/orders",
  "code": "ORDER_VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

Standard members typically include `type`, `title`, `status`, `detail`, and `instance`; extensions such as `code` and `errors` are API-defined. Consumers should rely only on extensions published as part of the contract. Do not assume every Problem Details provider shares identical field errors or error codes.

In Spring Framework 6+, the `ProblemDetail` type supports the Problem Details model; older Spring versions may require custom DTOs/exception handlers. Do not mix Spring 6 classes or APIs into a Spring 5 project without upgrading accordingly.

### 4.2. Custom Error Envelopes

Some APIs already use an envelope:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order was not found",
    "correlationId": "trace-91"
  }
}
~~~

This is also a valid contract if managed stably. However, avoid changing structure from:

~~~json
{ "error": { "code": "ORDER_NOT_FOUND" } }
~~~

to:

~~~json
{ "code": "ORDER_NOT_FOUND" }
~~~

without a compatibility plan. Consumers deserializing into `ErrorResponse.error.code` will no longer be able to read the data.

### 4.3. Stable Error Codes, Flexible Messages

Recommended design:

| Field | Desired stability | Should consumers branch on it? |
|---|---|---|
| `status` | Per HTTP semantics | Yes, when specified by API |
| `code` | Stable, machine-readable | Yes |
| `title` | Short, controlled changes allowed | Usually no |
| `detail`/`message` | Human-readable, localizable | Should not |
| `field` | Public field name in validation | Possibly, if client displays field-level errors |
| `correlationId` | Dynamic per request | Only for tracing, not business branching |
| `type` | URI identifying problem kind | Can be used if specified as stable |

Do not use messages like `"Order not found"` as logic keys when `ORDER_NOT_FOUND` exists. Wording updates should not become breaking changes if consumers only need the code; conversely, changing an error code can break consumers even if the message remains intact.

## 5. Evolving Error Contracts with Expand-and-Contract

A major change like switching error envelopes must be rolled out in phases.

Suppose the old API returns:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order was not found"
  }
}
~~~

The new API wants to use Problem Details:

~~~json
{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "code": "ORDER_NOT_FOUND"
}
~~~

Do not replace the old response immediately with the new one if running consumers only understand the old envelope.

A roadmap:

1. **Inventory:** find which consumers parse `error.code`, `error.message`, `status`, and `Content-Type`.
2. **Expand:** provider adds the new mechanism while retaining the old response or offering versioned endpoints/negotiation.
3. **Consumer migration:** update consumers to understand both old and new forms, with tests for both responses.
4. **Publish contracts:** new consumer tests generate pacts representing the response shapes needing support.
5. **Provider verification:** verify pacts of deployed consumer versions and new versions slated for rollout.
6. **Deploy provider:** maintain compatibility with old consumers during the transition window.
7. **Deploy consumers:** only after the new provider is ready and `can-i-deploy` has suitable evidence.
8. **Observe:** monitor traffic/error handling to see if old consumers are still active.
9. **Contract:** remove the old format after consumers have migrated and no supported versions remain.

~~~mermaid
flowchart LR
  A["Provider v1<br/>old error envelope"] --> B["Expand<br/>support new format, keep old format"]
  B --> C["Consumer migration<br/>reads both formats"]
  C --> D["Provider + consumer<br/>verified and deployed"]
  D --> E["Contract<br/>remove old format"]
~~~

Clearly define how the provider selects the error format during transition: API version, `Accept` header, endpoint version, or controlled rollout. Never mix two structures unpredictably without a deterministic rule. If media types change, content negotiation must be explicitly designed.

## 6. Status Code Changes: Compatibility Classification and Rollout

A status code change often requires consumers to understand both new and old semantics during a transition window, or releasing a new API version.

### 6.1. Moving from 200 to 202

**Before:**

~~~http
POST /v1/reports
HTTP/1.1 200 OK

{ "reportId": "R-42", "status": "READY" }
~~~

**After:**

~~~http
POST /v1/reports
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-42
Retry-After: 3

{ "operationId": "OP-42", "status": "PENDING" }
~~~

This is not just a code change. The API shifts from synchronous completion to asynchronous processing. Consumers must understand `operationId`, polling `Location`, `Retry-After`, and pending states. The safe approach is adding an operation flow or new endpoint version, updating consumers, and rolling out in order; never replace 200 with 202 while keeping the same body and hoping clients understand.

### 6.2. Moving from 404 to 204

Some APIs use 404 when no data exists; others use 204 for empty collections. The two semantics differ:

- `GET /orders/ORD-404`: single resource does not exist → 404.
- `GET /orders?customer=C1`: valid collection with zero elements → 200 with empty array or 204 per contract.

Do not swap statuses arbitrarily without distinguishing resources from collections. Consumers may use 404 to display "not found" or trigger a creation flow.

### 6.3. Moving from 400 to 422

If an API previously returned 400 for all validation errors, then splits 400 (syntax/parse) and 422 (semantic validation), consumers may need to update mappings. Some clients treat all 4xx identically; others display field errors only upon receiving 422. Test each important response, not just a single happy path.

### 6.4. Moving from 409 to 200 with Business Status

For example, a provider changes duplicate confirmation from 409 to 200 with body `alreadyConfirmed=true`. This may be a reasonable idempotent design, yet old consumers may catch 409 exceptions to show a conflict. Define the new semantics and roll out via versioning/consumer migration; it cannot be called non-breaking just because 200 is a success code.

## 7. Header Changes: Adding Is Usually Safer Than Removing or Changing Semantics

### 7.1. Adding an Optional Header

Adding a new header ignored by old consumers generally has good compatibility:

~~~http
X-API-Revision: 3
~~~

However, if a consumer has HTTP intermediaries or strict policies accepting only a fixed allowlist of headers, adding a header can still interfere. Contract tests should constrain only headers the consumer uses.

### 7.2. Removing a Header Consumers Use

If a consumer reads `Location` after 201, dropping the header is breaking. If a consumer reads `Retry-After` after 429, dropping it alters retry behavior. If a consumer needs `ETag` to send `If-Match`, dropping it or changing semantics can break optimistic concurrency.

### 7.3. Changing Content-Type

Switching `application/json` to `application/problem+json` or a vendor media type requires evaluating consumer decoders. To upgrade formats, both media types can be supported during transition via `Accept` negotiation.

### 7.4. Moving a Header into a Body Field or Vice Versa

Moving a correlation ID from a header into the JSON body is not automatically compatible. Consumers may extract the ID from response headers for logging or forwarding. If needed, provide both temporarily and remove one format once consumer migration finishes.

### 7.5. Changing Dynamic Header Values

Some headers carry timestamps, tokens, or correlation IDs. Contracts should not exact-match sample values if they must vary per request. Use type/format matchers if consumers only need syntax; if consumers require a value related to the request, design assertions/contracts for that relationship. Avoid storing real tokens or sensitive data in Pact artifacts.

## 8. Pact: Writing Contracts for Status, Headers, and Error Bodies

A Pact HTTP interaction can describe status, headers, and body. Example where a consumer needs 404 Problem Details:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    PactDslJsonBody error = new PactDslJsonBody()
        .stringType("type",
            "https://api.example.com/problems/order-not-found")
        .stringType("title", "Order not found")
        .integerValue("status", 404)
        .stringValue("code", "ORDER_NOT_FOUND");

    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("a request for an order that does not exist")
        .method("GET")
        .path("/v1/orders/ORD-404")
        .willRespondWith()
        .status(404)
        .headers(Map.of(
            "Content-Type", "application/problem+json"))
        .body(error)
        .toPact();
}
~~~

Sample uses Pact JVM DSL; builder/annotation names and matchers may differ by version. Consumer tests must call the **real HTTP client** against the Pact mock server and assert how the client translates 404/error bodies into application outcomes. Declaring the DSL alone does not prove the client handles it properly.

### 8.1. Which Matchers Should Be Exact vs. Type-Based?

| Component | Typically appropriate matcher | Reason |
|---|---|---|
| Status 404 | Exact | Consumer distinguishes missing resources |
| `Content-Type application/problem+json` | Exact or media-type-appropriate matcher | Client needs the right decoder |
| `code ORDER_NOT_FOUND` | Exact | Machine-readable business error |
| `title` | Type/string if consumer does not depend on phrasing | Allows copy edits |
| `detail` | Type/string if display-only | Can change or be localized |
| `correlationId` | Type/format | Value differs per request |
| `errors[].field` | Type/exact depending on client | Consumer may use field name for display |
| `errors[].code` | Exact if consumer maps errors | Machine-readable contract |

Do not loosen all fields to string matchers. If an error code is a business signal, matchers must guard its exact value. Conversely, exact-matching timestamps or correlation IDs often makes pacts brittle.

### 8.2. Header Matching Should Be Intentional

For example:

~~~java
.headers(Map.of(
    "Content-Type", "application/problem+json",
    "Retry-After", "30"))
~~~

Include `Retry-After` in the interaction only if the consumer relies on it. If the value can vary, use an appropriate matcher for your Pact version rather than exact `"30"`. Header names in HTTP are case-insensitive; do not create separate interactions just because `Content-Type` has different capitalization.

### 8.3. Provider Verification Needs Separate Provider States for Errors

Pact provider tests must prepare state so error responses are genuinely produced by the provider:

~~~java
@State("order ORD-404 does not exist")
void orderIsAbsent() {
    fixture.ensureOrderAbsent("ORD-404");
}
~~~

If tests merely mock the controller to return 404 without running the production error handler/serialization within the scope being verified, body structure or header bugs can slip through. Fixtures must set up scenarios sufficient for the provider to traverse the real error-handling path.

## 9. Spring Cloud Contract: Describing Status, Headers, and Error Responses

SCC can describe HTTP responses in Groovy/YAML contracts and generate provider tests/stubs. Illustrative Groovy DSL example:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Missing order returns problem details"

    request {
        method GET()
        url "/v1/orders/ORD-404"
    }

    response {
        status NOT_FOUND()
        headers {
            contentType("application/problem+json")
        }
        body(
            type: "https://api.example.com/problems/order-not-found",
            title: "Order not found",
            status: 404,
            code: "ORDER_NOT_FOUND"
        )
    }
}
~~~

This is a sample contract; check status/header/body syntax with your SCC version and DSL. Generated provider tests verify the implementation per configured test mode/base class. Generated stubs return 404 and Problem Details according to the contract.

Another contract for 429:

~~~groovy
Contract.make {
    description "Rate limited response tells consumer when to retry"

    request {
        method GET()
        url "/v1/orders"
    }

    response {
        status TOO_MANY_REQUESTS()
        headers {
            header("Retry-After", "30")
            contentType("application/problem+json")
        }
        body(
            status: 429,
            code: "RATE_LIMITED"
        )
    }
}
~~~

Ensure the provider actually emits the header per policy and consumers understand its semantics. Stubs merely simulate responses; generated provider tests verify the provider implementation.

## 10. Standardizing Error Handling in Spring

A Spring MVC application can use `@RestControllerAdvice` to map exceptions into consistent responses. Illustrative example with Spring Framework 6+:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested order does not exist.");

        problem.setType(URI.create(
            "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity
            .status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
~~~

This snippet illustrates Spring Framework 6+ `ProblemDetail` usage; imports, serialization, and adding extension properties must match your version. On Spring 5, use a custom error envelope DTO and return the corresponding `ResponseEntity`.

What contracts must protect is the **HTTP-observable response**:

- Status 404.
- `Content-Type application/problem+json`.
- `type`/`title`/`status`/`code` per published semantics.

Do not put Java exception names like `OrderNotFoundException` in contracts; that is an implementation detail. Consumers do not need to know which exception class the provider uses.

### 10.1. Do Not Leak Internals in Error Responses

Never return stack traces, SQL, table names, connection strings, secrets, token contents, or internal exception messages. Error contracts should use public error codes and safe details. If a correlation ID is needed for troubleshooting, use an identifier containing no secrets and avoid putting sensitive trace data into Pact fixtures.

### 10.2. Maintain a Single Source of Status/Error-Code Mapping

If multiple controllers map exceptions independently, the same business error can yield different statuses or codes across endpoints. A centralized exception handler or error mapper reduces drift. However, do not force all errors into one generic 400/500 status if consumers need to distinguish error types.

## 11. Adding Error Fields Without Breaking Old Consumers

Adding fields is generally more compatible than removing/renaming fields, though not always. Check consumer deserializers and matchers:

- Jackson may ignore unknown fields by default in some setups, yet applications may enable fail-on-unknown.
- Consumers using records/constructors or strict schemas may react differently.
- Pact matching typically checks expected fields and relevant matchers; extra object keys do not necessarily fail by default, yet do not assume this if strict matching/plugins are active.
- New fields might be sent as null/empty and change semantics.

Example old envelope:

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found"
}
~~~

Adding `correlationId`:

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found",
  "correlationId": "trace-91"
}
~~~

If consumers are not strict and do not depend on closed schemas, adding a field is typically additive. Before rollout, test consumer Pacts and real deserializers. If old consumers are strict, API versioning or content negotiation may be needed.

## 12. Removing or Renaming Error Fields Is a Classic Breaking Change

For example:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND"
  }
}
~~~

changed to:

~~~json
{
  "problem": {
    "code": "ORDER_NOT_FOUND"
  }
}
~~~

Consumers reading `error.code` will no longer find data. Keeping the same `code` value does not save the contract because the field path changed.

A safe plan:

1. Add the new `problem` field while keeping `error`.
2. Update consumers to prefer `problem` and fall back to `error`.
3. Publish a new pact showing consumer support for the new structure.
4. Provider verifies deployed consumer versions and the new version.
5. Deploy provider maintaining both structures during transition.
6. Deploy new consumers, monitoring traffic and old versions.
7. Once no consumers need `error`, drop the old field in a planned change.

If both structures cannot be returned simultaneously, consider API versioning or media type versioning. Never change silently and update only stubs; the production provider must genuinely follow the new contract.

## 13. Versioning and Content Negotiation

Several strategies exist for evolving responses:

| Strategy | How it works | When appropriate |
|---|---|---|
| Additive response | Add new fields/headers, keep old semantics | Compatible change and old consumers ignore additions |
| API version path | `/v1` and `/v2` have separate contracts | Major status/body semantics changes |
| Media type versioning | `Accept` selects representation | Consumers can negotiate formats |
| Feature/compatibility flag | Enable new response for specific consumer group | Controlled rollout, requires clear governance |
| Expand-and-contract | Provide both forms during transition then drop old form | Multi-consumer migration |
| Consumer-specific endpoint | Separate contracts by use case | Only when differences have clear business rationale |

Do not use feature flags to hide unstable responses. If one application version returns two different contracts based on configuration, tests and deployments must record flag conditions. Otherwise, Pact verification may pass under test config while production returns another response.

### 13.1. Status Code Changes Often Require Versioning or Dual Behavior

Unlike adding an optional field, changing 200 to 202 alters operation semantics. You can retain the old endpoint and create a new endpoint/representation, or have consumers send managed `Accept` headers/feature flags. Avoid returning different statuses randomly by node or rollout timing without explicit routing/version mechanisms.

## 14. Pact Broker and CI: Catching Breaking Response Changes

A consumer-driven workflow:

~~~mermaid
flowchart TD
  A["Consumer updates client/error handling"] --> B["Pact consumer tests<br/>status + headers + body"]
  B --> C["Publish pact<br/>consumer version"]
  C --> D["Pact Broker"]
  D --> E["Provider verification<br/>provider version"]
  E --> F{"Matching pass?"}
  F -->|"No"| G["Publish failure<br/>and analyze breaking change"]
  F -->|"Yes"| H["Publish success"]
  G --> I["Do not promote incompatible build"]
  H --> J["can-i-deploy per environment"]
  J --> K["Deploy exact verified artifact"]
~~~

For example, a provider change dropping `Content-Type` or turning 404 into 200 will fail provider verification if consumer pacts demand the old status/header. The Broker stores results by participant/version; CI uses `can-i-deploy` to evaluate relevant consumer/provider versions in the target environment.

Distinguish clearly:

- **Pact publish:** consumer published expectations; does not mean provider supports them yet.
- **Provider verification:** provider implementation ran against pacts and results were published.
- **Deployment record:** version actually deployed to an environment.
- **Can-I-Deploy:** decision based on recorded compatibility evidence, not a runtime check itself.

Pending pacts can alter how new mismatches affect provider builds, yet **a verification failure is still a failure**. Never use pending to turn a wrong status/header/error contract into success. New consumers still need evidence of provider support before deploying.

## 15. Safe Sequence for Deploying Status/Header/Error Changes

Suppose `order-service` wants to migrate its old error envelope to Problem Details while adding `Retry-After` for 429.

### Phase A — Consumer Discovery

- List deployed/released consumer versions.
- Find which clients read `error.code`, `error.message`, `status`, `Content-Type`, or `Retry-After`.
- Inspect current Pact artifacts and provider verification history.
- Identify which consumers ignore new fields and which are strict.

### Phase B — Expand Provider

- Add the new error mapper or support the new response version.
- Keep the old response for old consumers during migration.
- Add `Retry-After` with specified semantics.
- Write SCC generated provider contracts or Pact provider verification for each response format.
- Test Spring error handlers, content negotiation, and security behavior.

### Phase C — Migrate Consumers

- Update deserializers/clients to read Problem Details.
- Retain fallback for the old envelope if needed.
- Add Pact consumer interactions for new status, headers, and body.
- Publish pacts with immutable application versions/branches.

### Phase D — Verify and Deploy

- Run provider verification against pacts of deployed consumers and new pacts.
- Distinguish regressions from new requirements in mismatches.
- Run `can-i-deploy` for the target environment.
- Deploy the compatible provider first, then deploy new consumers.
- Record deployments and monitor actual errors.

### Phase E — Contract Old Structure

- Confirm no consumer versions still require the old response.
- Inspect metrics/logs and deployment inventory.
- Remove the old response in a controlled release.
- Clean up old pacts/stubs per retention policy without deleting needed evidence.
- Maintain contract tests for the new response.

## 16. Diagnosing Pact/SCC Mismatches

| Symptom | Common cause | Investigation direction |
|---|---|---|
| Expected 404, actual 200 | Provider changed status or exception mapping | Inspect controller/advice and state fixtures |
| Expected 201, actual 200 | Resource creation semantics changed | Inspect `Location` and response contract |
| `Content-Type` mismatch | Converter or media type changed | Inspect consumes/produces, message converters |
| Missing `Location` | Provider omitted header or test target bypassed proper handler | Inspect actual response |
| `Retry-After` mismatch | Dynamic value/format differs or header not set | Lock format, use appropriate matcher |
| Expected `application/json`, actual `problem+json` | Error handler switched to Problem Details | Update consumers systematically or preserve old format |
| Body field `error.code` missing | Envelope/Problem Details mapping changed | Inspect DTOs, serializers, exception advice |
| New field breaks consumer parsing | Strict deserializer or closed schema | Test real client and Jackson config |
| Consumer gets 2xx with no body | Provider switched to 204 | Check if consumer calls `bodyToMono`/expects body |
| Local passes, CI fails | Different profile, version, dependency, or error handler | Compare Spring configs and artifacts |
| Pact passes yet consumer fails in production | Contract lacks header/status/error path used by client | Add interactions reflecting client behavior |
| SCC generated tests do not run | Wrong plugin lifecycle or test mode | Inspect generated sources and test counts |

Do not edit Pact matchers to hide mismatches before determining **what the consumer actually needs**. If a consumer relies on 404 to trigger a creation flow, switching to 200 changes behavior; loosening status matchers does not fix the logic.

## 17. Hands-On Exercise: Changing an Error Envelope

Current API:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json
~~~

~~~json
{
  "error": {
    "code": "CUSTOMER_NOT_FOUND",
    "message": "Customer was not found"
  }
}
~~~

Target API:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.com/problems/customer-not-found",
  "title": "Customer not found",
  "status": 404,
  "code": "CUSTOMER_NOT_FOUND"
}
~~~

Current consumer:

~~~java
record LegacyError(
    String code,
    String message
) {}

record LegacyErrorEnvelope(
    LegacyError error
) {}
~~~

Questions:

1. Does the status code change? No, still 404.
2. Does `Content-Type` change? Yes; the consumer may need a matching decoder.
3. Does body structure change? Yes; `error.code` becomes `code`.
4. Will the old consumer still deserialize? Not necessarily; it expects a nested `error` field.
5. Is updating only the stub enough? No; the real provider must support it and consumer code must be updated.
6. How to roll out safely? Expand response or version endpoint/media type, migrate consumers, verify, and deploy in order.

Follow-up exercise: the provider changes a 429 response from `Retry-After: 30` to an HTTP-date. The consumer parser only supports seconds. This is a change in header semantics even though status and body are unchanged; contracts/tests must reflect the actual format the client understands.

## 18. Checklist for Reviewing Response Contract Changes

- [ ] Does the new status code preserve business semantics or alter handling flows?
- [ ] Does the consumer branch on specific status codes?
- [ ] Does a new 2xx change body/completion expectations?
- [ ] Does `Content-Type` change media types or decoders?
- [ ] Were `Location`, `ETag`, `Retry-After`, or `WWW-Authenticate` added, removed, or changed in semantics?
- [ ] Do dynamic headers use type/format matchers instead of exact values?
- [ ] Are error codes stable and machine-readable?
- [ ] Are `message`/`title`/`detail` mistakenly used by consumers as logic keys?
- [ ] Did the error body change field paths, types, optionality, or nullability?
- [ ] Are stack traces, SQL, secrets, or sensitive data leaked in errors?
- [ ] Do Pact consumer tests call the real HTTP client and cover error paths?
- [ ] Does provider verification prepare state to produce real errors?
- [ ] Do SCC contracts/generated tests verify status, headers, and error bodies?
- [ ] Were deployed/released consumer versions checked?
- [ ] Do breaking changes have an expand-and-contract or API versioning strategy?
- [ ] Are provider/consumer versions and artifact identities published accurately?
- [ ] Is `can-i-deploy` run for the exact environment before rollout?
- [ ] Do deployment records reflect actual versions after rollout/rollback?
- [ ] Are separate tests present for non-contract semantics such as retry, caching, auth, and delivery when needed?

## 19. Relation to Spring Cloud Contract

Spring Cloud Contract and Pact can both protect status/headers/bodies, yet their contract sources and test generation workflows differ:

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Source of expectations | Consumer Pact tests | Groovy/YAML contract DSL |
| Provider tests | Pact verifier reads pacts | Maven/Gradle plugin generates provider tests |
| Status/header/error | Response interaction matchers | `response` block in DSL |
| Consumer tests | Pact mock server + real client | Stub Runner + real client |
| Versioning/deployment | Pact Broker participant versions and Matrix | Contract/stub artifact versions and CI governance |

In SCC, contract sources can describe 404 and `application/problem+json`; plugins generate provider tests and stubs. Consumers use Stub Runner to test clients. Passing generated tests proves only that the provider meets the selected contracts; it does not replace deployment compatibility, smoke/security, or migration tests.

Do not assume Pact Broker understands SCC DSL artifacts, and do not assume an SCC stub artifact automatically has a verification record in Pact Broker. If using both, each integration needs its own contract source and version evidence.

## 20. Official References

- [Pact documentation — HTTP interactions](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact documentation — Matching rules](https://docs.pact.io/getting_started/matching)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)

**Conclusion:** Status codes, headers, and error structures are all part of the HTTP contract when consumers depend on them. Changing 200 to 202, removing `Location`, changing `Content-Type`, or moving `error.code` to another path can break integrations even when URL and method stay identical. Describe accurately what consumers use with Pact or Spring Cloud Contract, test providers using real implementations, roll out breaking changes via expand-and-contract, and use Pact Broker/CI to protect running consumer versions. Contract tests are useful only when statuses, headers, and error bodies reflect actual client behavior; a single success JSON response cannot represent the entire API.

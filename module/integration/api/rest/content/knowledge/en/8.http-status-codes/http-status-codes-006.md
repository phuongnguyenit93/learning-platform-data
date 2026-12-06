# 400, 415, 422 for Syntax, Media Type, and Unprocessable Content

## 1. Problem: One API, Three Distinct Kinds of Invalid Requests

In a REST API, returning the exact HTTP status code tells the client **what it needs to fix**: fix request structure, change the uploaded data format, or adjust content that was parsed successfully. If every error returns `400 Bad Request`, clients and operations teams must guess the cause. Conversely, using `422` for all validation errors while ignoring `Content-Type` makes the HTTP contract inconsistent.

This lesson belongs to the **Status Codes** chapter in the `INTEGRATION_API_REST` module. Learners design REST APIs around resources, URIs, HTTP methods, status codes, and data contracts while practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent stacks.

Consider an order-creation endpoint:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "customerId": "cus-128",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
```

The server can reject this request for three different reasons:

| Code | HTTP Name | Core Issue | Example |
| --- | --- | --- | --- |
| **400** | Bad Request | Request is structurally/syntactically invalid or cannot be processed as a valid request | JSON missing a brace, malformed header or query parameter |
| **415** | Unsupported Media Type | Representation format of the request content or content coding is unsupported by the endpoint | Sending `Content-Type: application/xml` when the endpoint only accepts JSON |
| **422** | Unprocessable Content | Server understands the media type and syntax is valid, but cannot process the **instructions/semantics** inside the content | Valid JSON but `quantity = -2` violates order creation rules |

The name `422 Unprocessable Content` comes from HTTP Semantics (RFC 9110). The older name `422 Unprocessable Entity` still appears in libraries, enums, and historical docs. **Code 422 is still the exact same status code**; there is no need to change your API just because a library uses the older name.

The goal after this lesson is to inspect a request, classify the issue accurately, craft a clear contractual response, and write tests locking down 400/415/422 behavior.

## 2. Technical Boundaries Between the Three Codes

### 2.1. `400 Bad Request`: Invalid Request at the Syntax/Structure Layer

`400` is a broad code indicating the server cannot or will not process the request due to an apparent client error. HTTP does not restrict `400` solely to malformed JSON: invalid request framing, invalid message syntax, improper request routing, or malformed query/header parameters also commonly use `400`.

Under **this lesson's conventions**:

- Body claims to be JSON but **fails JSON parsing**: `400`.
- Query value `?page=abc` when the contract expects an integer: `400`.
- Required business header with invalid format, e.g., unparseable date: typically `400`.
- Empty body when the endpoint requires a body: typically `400`, unless the contract applies a different representation/check.

Example of invalid JSON body:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"customerId": "cus-128", "items": [
  {"sku": "BOOK-01", "quantity": 2}
```

Missing `]` and `}`, so the JSON parser fails before checking item quantities or customer ID:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Invalid JSON content",
  "status": 400,
  "detail": "Unable to parse JSON syntax in the request body.",
  "instance": "/orders"
}
```

**Note:** Valid JSON missing a required property, such as `{"items":[]}`, is a different issue from JSON missing a brace. An API convention may return `422` for post-parse structural/semantic validation; many frameworks default to `400`. Choose and publish a consistent convention, and do not confuse parsing errors with validation errors.

### 2.2. `415 Unsupported Media Type`: Uploaded Representation Not Accepted

`415` occurs when the server refuses to process the request because **the format of the request content is unsupported by the endpoint**. The basis may be `Content-Type`, `Content-Encoding`, or direct inspection of the content format. `415` is about *request content*, not the response format the client wants back.

Example where `POST /orders` only accepts `application/json`:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml

<order><customerId>cus-128</customerId></order>
```

Response:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported content format",
  "status": 415,
  "detail": "POST /orders only supports Content-Type: application/json.",
  "instance": "/orders",
  "supportedMediaTypes": ["application/json"]
}
```

Distinctions to keep clear:

- `Content-Type` **describes the type of data the client is sending**. `application/xml` is rejected if the endpoint only accepts JSON.
- `Content-Encoding` describes how the content is encoded, such as compression. If the request uses a content coding the server does not support, `415` can also apply.
- `Accept` **describes the response type the client wants to receive**. If the server cannot produce an acceptable representation, the relevant code is usually `406 Not Acceptable`, **not 415**.
- `application/problem+json` in the response describes **the media type of the returned error**, not that the endpoint accepts `application/problem+json` as an order-creation body.

If a request carries a body **without sending `Content-Type`**, behavior depends on the contract and how the server determines format; an endpoint requiring explicit JSON declaration may reject with `415`. There is no HTTP rule forcing every missing-`Content-Type` request to return `415`. APIs must document and test this decision.

### 2.3. `422 Unprocessable Content`: Representation Understood, Cannot Execute

Under HTTP semantics, `422` fits when the server **understands the content type** and **content syntax is valid**, yet the instructions inside cannot be processed. For JSON APIs, these are typically semantic data validation errors.

Example with syntactically valid JSON and properly formatted headers, but a negative quantity:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "customerId": "cus-128",
  "items": [
    { "sku": "BOOK-01", "quantity": -2 }
  ]
}
```

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Data does not meet order creation rules",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/orders",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "must_be_positive",
      "message": "Quantity must be greater than 0."
    }
  ]
}
```

Scenarios commonly fitting `422` under **the chosen contract**:

- Negative or zero `quantity`; `startDate` later than `endDate`.
- Valid JSON where `items` cannot be empty under business rules.
- Syntactically valid property values violating cross-field business rules, such as a discount exceeding order limits.
- A JSON Patch document valid in syntax and media type whose operations cannot be applied semantically; note that certain resource conflicts should be classified as `409` or `412` per contract.

**Do not automatically return 422 for every client-side error.** If the root issue is a conflict with current resource state, missing authentication, lack of permission, or a missing resource, other statuses are more accurate.

## 3. Decision Flow for 400 – 415 – 422

```mermaid
flowchart TD
    A["Receive request"] --> B{"Request-line / headers / query<br/>valid per contract?"}
    B -- "No" --> C["400 Bad Request"]
    B -- "Yes" --> D{"Body has supported media type<br/>and content coding?"}
    D -- "No" --> E["415 Unsupported Media Type"]
    D -- "Yes" --> F{"Content parseable<br/>per declared syntax?"}
    F -- "No" --> C
    F -- "Yes" --> G{"Content processable<br/>per contract rules?"}
    G -- "No, semantic violation" --> H["422 Unprocessable Content"]
    G -- "Yes" --> I["Continue business processing"]
    I --> J{"Conflict or other HTTP<br/>precondition?"}
    J -- "Yes" --> K["Check 409 / 412 / 404 / ..."]
    J -- "No" --> L["200 / 201 / 202 / 204 ..."]
```

This is a **reasoning model**, not a mandated internal execution order for every framework. Authentication, authorization, routing, size limits, and middleware may reject requests earlier with `401`, `403`, `404`, `413`, etc. The final code must reflect the meaningful HTTP-interface cause without leaking sensitive data.

### Quick Decision Table

| Request Sent to a JSON-Only API | What Is Wrong | Suggested Code | Why? |
| --- | --- | --- | --- |
| `Content-Type: application/json`, body `{"a":}` | Malformed JSON syntax | **400** | Cannot be parsed into data |
| `Content-Type: text/plain`, body is a JSON string | Wrong media type | **415** | Header declares an unsupported format |
| `Content-Type: application/xml`, valid XML body | Wrong media type | **415** | Endpoint does not support XML |
| `Content-Type: application/json`, body `{"quantity":-1}` | Value rule violation | **422** | JSON parses, but negative quantity cannot be accepted |
| `Content-Type: application/json`, body `{"quantity":1}` | Valid | **201** on successful creation | Can create new resource |
| `?limit=abc` on API requiring an integer | Malformed query parameter | **400** | Request structure/format error |
| `Accept: application/xml`, server only emits JSON | Unsatisfiable response representation | **406** if strict negotiation applies | `Accept` is not `Content-Type` |
| Resource already exists and rules forbid duplicates | Resource state conflict | **409** | Current state context matters |
| `If-Match` no longer matches resource version | HTTP condition unmet | **412** | Expresses failed HTTP precondition |
| Missing or invalid token when auth required | Authentication | **401** | Not a body error |

## 4. When Both 400 and 422 Seem Plausible

### 4.1. Post-Parse Validation and API Conventions

Frameworks often group many request validation errors under `400`. For instance, Spring MVC defaults to `400` for `MethodArgumentNotValidException` when a `@RequestBody @Valid` parameter fails Bean Validation. An API can still be HTTP-consistent if it clearly documents this convention.

An alternative contract option is:

| Validation Layer | Illustrative Policy |
| --- | --- |
| JSON syntax errors, conversions prior to structured data | `400` |
| URL/query/header parse errors or request framing | `400` |
| Syntactically valid JSON violating schema/Bean Validation | `422` |
| Schema-valid body violating pure content business invariants | `422` |
| Valid body conflicting with current resource state | `409` or `412` depending on precondition |

For the same endpoint, **document the policy explicitly rather than expecting clients to guess**. Specifically, consider syntactically valid JSON with the wrong shape:

```json
{
  "customerId": "cus-128",
  "items": "not a list"
}
```

There is no universal mandate that this must be `400` or `422`. A binding library may throw a deserialization error and return `400`; a schema validation layer after JSON parsing may return `422`. What matters is **classifying by actual processing stage**, documenting it, and testing compatibility.

### 4.2. 422 vs. 409 for Business Rules?

Distinguish by asking: does the error lie **within the request content itself**, or is the request valid yet **contradictory to the system's current state**?

- `{"quantity":-2}`: invalid for any order -> `422` fits well.
- `{"startDate":"2027-06-02","endDate":"2027-05-01"}`: inverted date range -> `422`.
- Submitting an already-created order code when the server forbids duplicates -> usually `409 Conflict`.
- Updating a resource with `If-Match` carrying a stale ETag -> `412 Precondition Failed`.
- Requesting a valid quantity when current inventory is exhausted: depending on the domain model, `409` usually conveys the inventory state conflict clearly; an API may choose another domain error as long as the contract is consistent.

Selection rules communicate **client recoverability**. Clients handling `422` typically ask the user to fix input fields; with `409`, clients typically re-read resource state before deciding next steps.

## 5. Other Statuses to Avoid Confusing

| Code | Core Semantics | Comparison with 400/415/422 |
| --- | --- | --- |
| **401 Unauthorized** | Request lacks valid authentication credentials | Do not classify as 422 because a token is missing; for challenge schemes, response includes appropriate `WWW-Authenticate` |
| **403 Forbidden** | Server understands request but refuses authorization | Does not mean the body data is invalid |
| **404 Not Found** | No current representation for target resource or hiding existence | Distinct from an invalid JSON field |
| **405 Method Not Allowed** | Resource exists but does not support the sent HTTP method | Response must include `Allow` |
| **406 Not Acceptable** | Cannot supply a response satisfying `Accept` under strict negotiation | Relates to response representation, not request body media type |
| **409 Conflict** | Cannot complete due to conflict with current resource state | Requires resolving state before resubmitting |
| **412 Precondition Failed** | An HTTP precondition such as `If-Match` evaluated false | Used for conditional requests |
| **413 Content Too Large** | Request content exceeds server's accepted limit | Not wrong media type or quantity validation |
| **428 Precondition Required** | Server requires the client to send a conditional request | Used to prevent lost updates via preconditions |
| **429 Too Many Requests** | Rate limit exceeded | May include `Retry-After` if determinable |
| **500 Internal Server Error** | Unexpected server error | Never turn DB/code bugs into `422` when payload is valid |
| **503 Service Unavailable** | Service temporarily unavailable | Do not blame client; may include `Retry-After` |

Never use `422` for database timeouts, lost queue connections, or null pointers. Those failures do not prove the client's data is nonsensical.

## 6. Designing Uniform Errors with Problem Details

A status code is only the first part of the contract. Clients need information **stable enough to handle programmatically** and **clear enough to display**.

RFC 9457 defines *Problem Details for HTTP APIs*, typically sent with `Content-Type: application/problem+json`. Main properties:

| Property | Role | Recommended Convention |
| --- | --- | --- |
| `type` | URI identifying the problem type; defaults to `about:blank` if omitted | Stable over time, points to explanatory docs |
| `title` | Short description of the problem type | Can be localized; do not branch logic on it |
| `status` | HTTP code for the problem | Matches HTTP response status; clients prioritize actual wire status |
| `detail` | Specific explanation for this occurrence | Concise, safe, exposes no internal details |
| `instance` | URI identifying the specific occurrence/location | Can be the request URI or an appropriate correlation URI |
| Extension properties | Extra API-defined information | E.g., `errors`, `traceId`, `supportedMediaTypes` |

Example `422` with multiple field errors:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Invalid data",
  "status": 422,
  "detail": "Please check the highlighted fields.",
  "instance": "/orders",
  "traceId": "req-c8f1",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "must_be_positive",
      "message": "Quantity must be greater than 0."
    },
    {
      "pointer": "/items/1/sku",
      "code": "required",
      "message": "Item SKU is required."
    }
  ]
}
```

The `errors` array and `pointer` layout here are **API-defined extensions**, not mandatory RFC 9457 properties. When using JSON Pointer, consistently escape special characters per JSON Pointer syntax; if the framework only emits Bean Validation paths like `items[0].quantity`, map them carefully or document that format.

Never expose stack traces, SQL queries, passwords, tokens, payment card data, internal account info, or unnecessary exception class names in responses. Log technical details server-side under access controls and attach a `traceId` for investigation.

### Response Content Must Fit the Context

- `400`: state the type of syntax/format error. No need to echo back the entire malformed body.
- `415`: indicate which media types are supported. For `PATCH`, `Accept-Patch` can advertise patch document media types; for unsupported content coding, use appropriate signals per relevant specs.
- `422`: identify which field or rule failed, using **stable error codes** so clients can build good UX.

Avoid overusing undocumented extensions: one clear contract beats responses packed with arbitrary fields.

## 7. Designing the OpenAPI Contract for the Three Codes

OpenAPI 3.0 example describing `POST /orders` accepting only JSON, returning the created resource on success, and returning Problem Details on errors:

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the new order
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  id: { type: string }
        '400':
          description: Invalid request syntax or structure
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '415':
          description: Unsupported Content-Type or Content-Encoding
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '422':
          description: Syntactically valid content that violates rules
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku: { type: string, minLength: 1 }
              quantity: { type: integer, minimum: 1 }
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string, format: uri-reference }
        errors:
          type: array
          description: Custom extension for validation errors
          items:
            type: object
            properties:
              pointer: { type: string }
              code: { type: string }
              message: { type: string }
```

Notes when reading the contract:

1. `requestBody.content` advertises the media types the operation accepts. If an endpoint supports multiple media types, document and test each one.
2. OpenAPI schemas help clients understand valid data, yet **do not themselves define the policy to return 400 or 422**. That is expressed via response descriptions and actual behavior.
3. 4xx responses should share a common schema, while `415` can add `supportedMediaTypes` and `422` can include `errors`.
4. If supporting `application/merge-patch+json`, `application/json-patch+json`, or a vendor media type, list the exact media type; the `+json` suffix does not mean an endpoint automatically accepts every suffixed type.
5. OpenAPI does not replace testing. Verify response status, `Content-Type`, body, and extension fields.

## 8. Implementation Practice with Java and Spring MVC

In Spring MVC, common interception points:

| Stage | Common Exception | Default Status in Many Spring MVC Configs | Lesson Policy |
| --- | --- | --- | --- |
| Check input media type on handler with `consumes` | `HttpMediaTypeNotSupportedException` | 415 | Keep **415** |
| JSON body read/binding fails | `HttpMessageNotReadableException` | 400 | Keep **400** |
| `@Valid @RequestBody` fails Bean Validation | `MethodArgumentNotValidException` | 400 | **Customize 422** to distinguish post-parse validation |
| Query param cannot convert to target type | `MethodArgumentTypeMismatchException` | 400 | Keep **400** |
| Business invariant fails on valid data | App-defined domain exception | No uniform default | Map to **422** or other semantically accurate status |

Exception names are examples for common MVC flows; exact behavior depends on message converters, data types, validators, configuration, and Spring version. Never write one handler catching `Exception` and forcing everything into `422`.

### 8.1. Controller Declaring Media Type and Validation

```java
// Illustrates Spring MVC and Jakarta Bean Validation.
// Annotations/imports and OrderService/OrderCreated classes are condensed.

record OrderLine(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLine> items
) {}

@RestController
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping(
        path = "/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<OrderCreated> create(
        @Valid @RequestBody CreateOrderRequest request
    ) {
        OrderCreated result = orders.create(request);
        return ResponseEntity
            .created(URI.create("/orders/" + result.id()))
            .body(result);
    }
}
```

The `consumes` attribute declares request media types; `produces` declares success responses. Returning `application/problem+json` on error responses can be handled by Spring via `ProblemDetail` or a custom handler. `@Valid` only triggers validation when an appropriate validator is present in the app.

### 8.2. Mapping Exceptions to Problem Details

```java
// Spring MVC example (Spring Framework 6+), imports condensed.
@RestControllerAdvice
class ApiProblemHandler {

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ResponseEntity<ProblemDetail> unsupportedMedia(
        HttpMediaTypeNotSupportedException ex
    ) {
        return problem(
            HttpStatus.UNSUPPORTED_MEDIA_TYPE,
            "unsupported-media-type",
            "Unsupported content format",
            "Please send Content-Type: application/json."
        );
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ProblemDetail> unreadable(
        HttpMessageNotReadableException ex
    ) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "malformed-request",
            "Invalid request content",
            "Unable to read request body with the declared syntax."
        );
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidBody(
        MethodArgumentNotValidException ex
    ) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.UNPROCESSABLE_ENTITY,
            "One or more fields failed validation rules."
        );
        body.setTitle("Invalid data");
        body.setType(URI.create(
            "https://api.example.test/problems/validation-failed"
        ));

        // API-defined "errors" extension.
        body.setProperty("errors",
            ex.getBindingResult().getFieldErrors().stream()
                .map(e -> Map.of(
                    "field", e.getField(),
                    "code", "invalid_value",
                    "message", "Invalid value"
                ))
                .toList()
        );
        return ResponseEntity
            .status(HttpStatus.UNPROCESSABLE_ENTITY)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .body(body);
    }

    private ResponseEntity<ProblemDetail> problem(
        HttpStatus status,
        String code,
        String title,
        String detail
    ) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(title);
        body.setType(URI.create("https://api.example.test/problems/" + code));
        return ResponseEntity.status(status)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .body(body);
    }
}
```

This is a **technical sample to learn the mapping mechanism**, omitting full imports, business exception handling, content negotiation, i18n, `instance`, logging, and security. `Map.of` rejects null values; the example deliberately uses fixed message strings to avoid unexpected null/internal messages or sensitive user data. In real products, emit meaningful error codes and mapped field paths (including list elements) so clients can pinpoint the right field.

Spring normally resolves JSON deserialization errors before Bean Validation. If an API picks `422` for all post-parse JSON Schema errors yet uses DTOs that fail deserializing mismatched types, you need an appropriate validation strategy and per-case tests; **merely adding an `@ExceptionHandler` cannot turn every shape error into 422**.

### 8.3. Mapping Business Errors

A domain exception like `InvalidOrderPeriod` (end date earlier than start date) can map to `422`. Meanwhile, `OrderAlreadyExists` or stale-version updates should consider `409`/`412`. Keep domain exceptions decoupled from HTTP in the business layer, and map them at the API layer; avoid letting domain logic throw `HttpMessageNotReadableException` or depend directly on HTTP.

## 9. Testing the API with cURL

Examples use the same endpoint, assuming the server supports JSON and applies the `422` policy for Bean Validation. Replace `https://api.example.test` with your test environment address when running.

### Test A: Malformed JSON -> 400

```bash
curl -i -X POST 'https://api.example.test/orders' \
  -H 'Content-Type: application/json' \
  --data-binary '{"customerId":"cus-128","items":['
```

Expected: HTTP **400**, `Content-Type: application/problem+json`, error type `malformed-request` or `malformed-json` per contract.

### Test B: Unsupported Media Type -> 415

```bash
curl -i -X POST 'https://api.example.test/orders' \
  -H 'Content-Type: application/xml' \
  --data-binary '<order><customerId>cus-128</customerId></order>'
```

Expected: HTTP **415**, body stating supported media types. Do not check only prose in `detail`; assert both code and `type`.

### Test C: Valid JSON, Negative Quantity -> 422

```bash
curl -i -X POST 'https://api.example.test/orders' \
  -H 'Content-Type: application/json' \
  --data-binary '{"customerId":"cus-128","items":[{"sku":"BOOK-01","quantity":-2}]}'
```

Expected: HTTP **422**, validation error code, pointing to `items[0].quantity` or the matching JSON Pointer.

### Test D: Valid JSON -> 201

```bash
curl -i -X POST 'https://api.example.test/orders' \
  -H 'Content-Type: application/json' \
  --data-binary '{"customerId":"cus-128","items":[{"sku":"BOOK-01","quantity":2}]}'
```

Expected: HTTP **201 Created** if order creation completes synchronously, with `Location` pointing to the created resource. If designed asynchronously, `202 Accepted` with a status-checking mechanism per contract.

### Automated Tests Should Cover at Least

| Test | Input Content | Status to Assert | Additional Checks |
| --- | --- | --- | --- |
| Malformed JSON | Missing brace / bad comma | 400 | `type`, `status`, no parser stack trace leaked |
| Unsupported body media type | `Content-Type: text/plain` | 415 | Document supported formats |
| Unsupported content coding | Unsupported `Content-Encoding` | 415 **if rejected due to coding** | Do not confuse corrupt decompression with unsupported |
| Semantic invalid body | `quantity=-1` | 422 | Stable field path and error code |
| Invalid query param | `page=abc` | 400 | Error tied to query, not claiming bad JSON |
| Unsupported response type | Unsatisfiable `Accept` | 406 if endpoint enforces strict negotiation | Do not use 415 |
| Resource state conflict | Duplicate order / illegal state transition | 409 per contract | Client has resolution guidance |
| Optimistic concurrency | Stale `If-Match` | 412 | Accurate ETag/precondition |
| Authentication/authorization | Missing token / insufficient rights | 401 / 403 | Not turned into validation error |
| Valid create | Valid JSON and business success | 201 or 202 per contract | Has identifier, `Location`, or tracking URL |

A good **contract test** verifies status, headers, schema, and stable error codes. Avoid using localized prose messages as branching keys since display text can be localized.

## 10. Media Types in PATCH, Multipart, and Versioned APIs

Advanced scenarios where `415` is often misused:

### JSON Patch and Merge Patch

Suppose a resource supports `PATCH` with `application/json-patch+json`, yet the client sends:

```http
PATCH /orders/ord-128 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"status":"CANCELLED"}
```

If the endpoint **does not support merge patch**, an appropriate response is `415`. The server can advertise `Accept-Patch: application/json-patch+json` per PATCH protocol. If the body uses the right media type and valid JSON, yet the patch operations cannot apply to the current resource, distinguish `422` from `409`/`412` based on the specific cause and HTTP preconditions.

### Multipart and File Uploads

`multipart/form-data` is accepted only if the endpoint contract supports multipart. Uploading a file to a JSON-only endpoint typically returns `415`. If the media type is right yet an image fails business rules (e.g., byte size within limit but unacceptable aspect ratio), `422` can fit; if the file exceeds the server's request body limit, consider `413`.

### Vendor Media Types

`application/vnd.example.order.v2+json` is a specific media type. An endpoint supporting `application/json` **does not automatically** support every vendor media type ending in `+json`. Document the `consumes` list, version conversion behavior, and `415` errors explicitly.

## 11. Idempotency, Caching, and Retry Behavior After Errors

4xx statuses help clients spot fixable errors, yet clients still need a **controlled retry strategy**:

| Status | What Should the Client Usually Do? | Should It Retry the Exact Request? |
| --- | --- | --- |
| 400 | Fix structure, syntax, or parameters | **No**, if input is unchanged |
| 415 | Change `Content-Type`/`Content-Encoding` and serialization per contract | **No**, when resending identically |
| 422 | Ask user to fix fields or resolve violated rules | **No**, if content is unchanged |
| 409 | Fetch current state or follow conflict-handling instructions | Only once conflict is resolved |
| 429, 503 | Wait per policy, `Retry-After` if present, backoff with jitter | Possibly, when safe and permitted by contract |

`POST` can cause side effects. If a client times out after sending a valid request, it **cannot be sure whether the server already created the resource**. Designing idempotency keys and deduplication is a separate problem; returning accurate `400`, `415`, and `422` responses **does not prevent** duplicate transactions when connectivity drops after commit.

Regarding caching: by default, do not assume every 4xx error response can be stored by a shared cache for multiple users. Cacheability depends on status, headers, and context; errors containing private info should include proper cache controls, e.g., `Cache-Control: no-store` when needed. Never allow shared caches to store validation details containing user data.

## 12. Security and Observability in Error Handling

**Security:** Returning the right status code matters less than avoiding data leaks. For sensitive resources, authentication/authorization layers may reject before body validation runs. Do not disclose account existence, secrets, DB schemas, SQL queries, or internal details just to give a 422 response "plenty of detail."

**Observability:** record metrics by `route`, `method`, `status`, and `problem.type`; avoid using user IDs, dynamic URI values, or free-form messages as metric labels to prevent cardinality explosion. Attach request ID/trace ID for log lookup while masking or stripping sensitive payloads.

Example server-side log entry:

```json
{
  "timestamp": "2027-01-15T09:15:00Z",
  "level": "INFO",
  "route": "POST /orders",
  "status": 422,
  "problemType": "validation-failed",
  "traceId": "req-c8f1",
  "fieldCodes": ["must_be_positive"]
}
```

An unusual spike in `400` may indicate a buggy client deploy or parser change. Rising `415` can signal a media-type contract mismatch between SDK/client and server. Rising `422` may point to UX issues, form validation, or new business rules. Yet a wave of `422`s can also come from a server bug accidentally mapping all exceptions to 422: always inspect root causes and redacted request samples.

## 13. Common Design Mistakes

1. **Returning 422 for malformed JSON:** business validation cannot run when the parser fails to build data. Use 400 for syntax errors under lesson conventions.
2. **Returning 400 for unsupported Content-Type when the contract promised 415:** the client does not know to change serialization; use 415 for media-type errors.
3. **Returning 415 because the client set the wrong `Accept`:** confuses request representation with response negotiation; check 406 if the contract enforces it.
4. **Returning 422 for DB outages or timeouts:** blames the client for a server/dependency failure.
5. **Lumping all rule violations into 422 without separating conflicts/preconditions:** clients cannot tell whether to edit the body or re-read state.
6. **Spring defaulting to 400 for `@Valid` while OpenAPI says 422:** docs and runtime diverge; add an appropriate handler or update the docs.
7. **Returning unstable error messages:** forces clients to parse natural language; provide meaningful `type` and `code`.
8. **Returning field errors without clear paths:** hard to display errors for array items; use contractual field paths or JSON Pointers.
9. **Returning full exceptions or raw request bodies:** exposes sensitive data and increases security risk.
10. **Not testing 4xx in CI:** upgrading frameworks/message converters silently alters statuses without warning clients.

## 14. Practice Exercise: Classifying and Designing Responses

You own `POST /orders`. The contract only accepts `application/json`, line items must have `quantity >= 1`, `customerId` cannot be blank, and duplicate orders with an existing `externalOrderId` are disallowed. Define the policy:

- Unparseable data or malformed request parameters: `400`.
- Unsupported body media type: `415`.
- Parseable body failing validation: `422`.
- Duplicate `externalOrderId` matching an existing order: `409`.
- Valid data created synchronously: `201`.

### Task A: Classification

| # | Scenario | Suggested Answer | Explanation |
| --- | --- | --- | --- |
| 1 | `Content-Type: application/json`; body `{"items":[}` | **400** | JSON parse error |
| 2 | `Content-Type: text/plain`; body `{"items":[]}` | **415** | Media type unsupported |
| 3 | `Content-Type: application/json`; body `{"customerId":"c1","items":[]}` | **422** | Valid JSON, violates minItems |
| 4 | `Content-Type: application/json`; `quantity:0` | **422** | Quantity rule |
| 5 | `Content-Type: application/json`; missing comma between two fields | **400** | Syntax error |
| 6 | `Content-Type: application/xml`; valid XML body | **415** | XML not accepted |
| 7 | `Accept: application/xml`; valid JSON body | **406** if no matching response representation and strict negotiation applies | Response negotiation |
| 8 | `externalOrderId` already exists | **409** | Resource conflict |
| 9 | Server cannot connect to DB | Appropriate **5xx** | Server failure, not payload |
| 10 | `Content-Type: application/json`; valid data and creation completed | **201** | New resource created |

### Task B: Error Contract Design

Create three Problem Details responses for scenarios 1, 2, and 3. Each response must have `type`, `title`, `status`, and a safe `detail`. For 422, add an `errors` array pointing to `/items` and code `min_items`. For 415, add the list of supported media types. State which extra properties are custom API extensions.

### Task C: Spring Implementation and Testing

Create DTO `CreateOrderRequest` using Bean Validation and an endpoint `@PostMapping(consumes = "application/json")`. Write `@RestControllerAdvice` mapping:

- `HttpMessageNotReadableException` -> `400`.
- `HttpMediaTypeNotSupportedException` -> `415`.
- `MethodArgumentNotValidException` -> `422` per exercise policy.

Write three HTTP tests sending bad syntax, bad media type, and bad `quantity`, verifying `status`, `Content-Type`, `problem.type`, and `problem.status`. Add one test for unsupported response `Accept` and one test for valid order creation.

### Task D: Contract Review

Verify that OpenAPI publishes `requestBody.content` accurately, 400/415/422 statuses share a common error schema, and the Java/Spring implementation matches documentation. Describe client retry behavior after each error type. Give an example where you would pick 409 over 422 and explain why.

## 15. Self-Check Questions

1. Under what conditions can two requests with the exact same valid JSON string but different `Content-Type` headers return 415 and 422?
2. Must syntactically valid JSON missing a required field return 422 in every framework? How would you align the contract?
3. Why is `Accept: application/xml` not a reason to return 415?
4. What role does `Content-Encoding` play in deciding to use 415?
5. When does `409 Conflict` convey the issue more accurately than `422 Unprocessable Content`?
6. Why should a failure to connect to PostgreSQL never be mapped to 422?
7. Which status does Spring MVC normally return when `@RequestBody @Valid` fails validation? What must change if you want 422?
8. How do `type` and `title` in Problem Details differ in stability for clients?
9. Why does `errors` with JSON Pointer not automatically become a mandatory RFC 9457 standard property?
10. For a POST order-creation operation, why do retries after timeouts still need idempotency even when 400/415/422 responses are clearly designed?
11. Which tests would you use to prove the OpenAPI contract and Java/Spring code do not drift apart?
12. What does a sudden spike in 415 after a mobile app rollout suggest about client/server version coordination?

**Key takeaway:** `400` means the request could not be interpreted as valid at the syntax/structure level; `415` means the uploaded content format is unsupported; `422` means the server understood the representation and syntax but cannot process its semantic content. In borderline cases, define conventions, respect HTTP codes with dedicated meanings like 409/412/406, publish error responses using Problem Details, and use contract tests to ensure clients handle them reliably.

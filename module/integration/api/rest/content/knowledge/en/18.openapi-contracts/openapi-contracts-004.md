# paths, operations, parameters, and requestBody

> **Chapter:** OpenAPI Contracts  
> **Module:** `INTEGRATION_API_REST` — learn to design REST APIs around resources, URIs, HTTP methods and status codes, and clear data contracts; practice authentication, authorization, error handling, and testing with Java/Spring or equivalent technology.

OpenAPI helps describe **how clients are allowed to call an API** without reading server source code. Yet an OpenAPI document that parses cleanly can still lead clients to send wrong URIs, put JSON into query strings, misunderstand a required header, or assume `required: true` automatically guarantees server-side validation.

This lesson focuses on four blocks tightly coupled to an HTTP request: **`paths`** identify access points; **operations** state which method is performed; **`parameters`** describe data in path/query/header/cookie; and **`requestBody`** describes the payload content sent up. We use **OpenAPI 3.1** and an order-management REST API example, then map it to Spring Boot controllers and contract tests.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Paths Object`, `Path Item Object`, and `Operation Object`, avoiding confusion between URLs and HTTP methods.
2. Properly declare `in: path`, `query`, `header`, and `cookie`, including `required`, data types, formats, and serialization.
3. Define `requestBody` with media types, JSON Schemas, examples, and the different `required` rules.
4. Choose where to place inputs between URI parameters and the body according to HTTP semantics.
5. Map the specification to Spring MVC `@GetMapping`, `@PostMapping`, `@PatchMapping`, `@PathVariable`, `@RequestParam`, `@RequestHeader`, and `@RequestBody`.
6. Test consistency across OpenAPI, error responses, authentication/authorization, and actual runtime behavior.
7. Avoid common pitfalls in client generation, component reuse, and contract changes.

## 1. Four Layers in an API Call

Example: `POST /api/orders` accepts a JSON body and an `Idempotency-Key` header. In OpenAPI, responsibilities are clearly separated:

| Section | Definition |
| --- | --- |
| `servers` | Base URL, e.g., `https://api.example.test/api`. |
| `paths` / Path Item | `/orders` — URI of the resource; holds methods such as `get`, `post`. |
| **Operation** | `post` describes order creation; `get` describes reading the collection. |
| `parameters` | Query, path, header, or cookie inputs; e.g., `Idempotency-Key` in header. |
| `requestBody` | Body with media type `application/json` and schema. |
| `responses` | Status codes, headers, and response bodies, e.g., `201` and `Location`. |
| `components` | Schemas, parameters, and security schemes reused via `$ref`. |

If `servers.url` already contains `/api`, then `paths./orders` corresponds to the public URI `/api/orders`; do not repeat `/api` in the path merely because the Spring controller uses that prefix.

## 2. Paths Object and Path Item: Modeling Resources

A minimal structure:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.test/api
paths:
  /orders:
    get:
      summary: List orders
      responses:
        '200':
          description: Matching orders
    post:
      summary: Create an order
      responses:
        '201':
          description: Order created
  /orders/{orderId}:
    get:
      summary: Get an order
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: integer, format: int64 }
      responses:
        '200':
          description: Order found
```

Key rules:

- `paths` keys are **paths starting with `/`**; segments like `{orderId}` are **template expressions**.
- `/orders` is a collection resource; `/orders/{orderId}` describes a specific resource. They do not dictate methods by themselves; `get` and `post` are the operations.
- Every template variable used in a path must have a **corresponding path parameter**, at either the Path Item or Operation level; path parameters are **always** `required: true`.
- Do not create two equivalently shaped path templates differing only in variable names, such as `/orders/{id}` and `/orders/{orderId}`, expecting routers to treat them as distinct paths.
- Avoid ambiguous URIs alongside concrete routes like `/orders/search` and `/orders/{orderId}` unless routing, types, and precedence are controlled and tested on the actual framework.
- Query strings **do not belong in path keys**. Write `/orders` with `parameters: in: query`, never a path `/orders?page=1`.

### Shared Parameters on a Path Item

If both GET and PATCH use `orderId`, we can place the parameter on the Path Item:

```yaml
paths:
  /orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        description: Stable numeric order identifier
        schema: { type: integer, format: int64, minimum: 1 }
    get:
      operationId: getOrder
      responses:
        '200': { description: Current order }
    patch:
      operationId: patchOrder
      responses:
        '204': { description: Updated }
```

An Operation can **override** a shared parameter by the same `(name, in)` pair, but an override cannot delete a parameter declared at the Path Item level. A parameter list cannot contain two entries with duplicate `(name, in)`.

**Where to place a shared parameter?** Put it on the Path Item when operations truly share the exact same definition; put it on the Operation if the parameter serves only that method (such as `Idempotency-Key` for POST or `If-Match` for PATCH).

## 3. Operation Object: Behavior of a Method

An Operation Object sits under `get`, `post`, `put`, `patch`, `delete`, etc. of a Path Item. It includes an **`operationId` unique across the entire spec** (important for SDKs), `summary`/`description`, `tags`, `parameters`, `requestBody`, `responses`, `security`, and optionally `deprecated`. **`responses` is a required field**; `requestBody` should only be used when the HTTP method has well-defined body semantics.

```yaml
post:
  operationId: createOrder
  summary: Create an order
  tags: [Orders]
  responses:
    '201': { description: Created }
    '409': { description: Business conflict }
```

The HTTP method determines protocol semantics; `operationId` is only a documentation identifier, **not** an idempotency key. Changing `operationId`, media types, or required parameters can break generated clients.

## 4. Parameters: Four Locations, Four Constraint Types

OpenAPI 3.x declares a Parameter Object with `name`, `in`, `required`, and typically `schema`. The four values of `in` are:

| `in` | Actual Location | Example | Typical Use Cases |
| --- | --- | --- | --- |
| `path` | A segment of the URI path. | `/orders/{orderId}` | Resource identification; **must have** `required: true`. |
| `query` | Query string after `?`. | `?page=2&size=20` | Filtering, sorting, pagination, searching. |
| `header` | HTTP request header. | `If-Match: "v3"` | Conditional requests, idempotency/correlation per contract. |
| `cookie` | Cookie sent with the request. | `Cookie: preference=compact` | Cases needing cookie state; evaluate CSRF and security. |

Full query example:

```yaml
parameters:
  - name: page
    in: query
    description: 1-based page number
    required: false
    schema:
      type: integer
      minimum: 1
      default: 1
  - name: size
    in: query
    required: false
    schema:
      type: integer
      minimum: 1
      maximum: 100
      default: 20
  - name: status
    in: query
    required: false
    schema:
      type: string
      enum: [NEW, PAID, CANCELLED]
```

`default: 20` documents the default value **per contract** rather than making Spring automatically inject 20 when a client omits the parameter. The controller must enforce that default. Conversely, `required: false` does not mean an empty string or out-of-range value will be accepted automatically.

### Path: Must Match Name and Type

```yaml
- name: orderId
  in: path
  required: true
  schema: { type: integer, format: int64, minimum: 1 }
```

Path expression `{orderId}` must match `name: orderId`; do not set `in: query` and expect `/orders/{orderId}` to be described accurately. If the real path expects a UUID, the schema must reflect that type; OpenAPI does not convert database IDs into your desired schema.

### Header: Presence Does Not Equal Permission

```yaml
- name: If-Match
  in: header
  required: true
  description: Strong ETag of the current order representation
  schema: { type: string }
  example: '"order-42-v3"'
```

Even though OpenAPI marks it required, Spring/API gateways must still check for the header's presence and **evaluate the HTTP precondition**. For an endpoint requiring a specific strong ETag, a missing header can return `428 Precondition Required` per contract; a supplied validator that no longer matches can return `412 Precondition Failed`.

Standard HTTP headers such as **`Authorization`, `Content-Type`, and `Accept` should not be described as `in: header` Parameter Objects**; per OpenAPI, header parameter definitions with these names are ignored. Instead:

- `Authorization`: declare `components.securitySchemes` and `security`.
- `Content-Type`: derived from keys in `requestBody.content`.
- `Accept`: media types supported under `responses[*].content`.

Business headers such as `Idempotency-Key` or `If-Match` are proper parameters.

## 5. Serialization: One Array Can Have Multiple URL Forms

The schema defines the **logical value**, while clients also need to know how to serialize it into a query string. Two key properties are `style` and `explode`.

Multi-status filter example:

```yaml
- name: status
  in: query
  required: false
  style: form
  explode: true
  schema:
    type: array
    items:
      type: string
      enum: [NEW, PAID, CANCELLED]
```

With `style: form` and `explode: true`, the client sends:

```http
GET /api/orders?status=NEW&status=PAID HTTP/1.1
```

If using `explode: false` with `style: form`, the typical representation is:

```http
GET /api/orders?status=NEW,PAID HTTP/1.1
```

These two forms **cannot be treated as equivalent** if the server only supports one. Spring binding/query parsers, gateways, and client SDKs must be tested against the published serialization configuration.

Useful rules:

- Query parameters typically default to `style: form`; default `explode` depends on the style, usually `true` for `form`.
- Path/header parameters use different serialization styles, such as `simple`; do not assume query rules apply everywhere.
- `deepObject` can describe a **flat query object**, e.g., `filter[status]=PAID`; deeply nested object behavior is not standardized reliably across all SDKs.
- Percent-encoding and reserved characters in URIs must be handled properly. `allowReserved` does not mean skipping all encoding or permitting injection.
- Parameter identity is `(name, in)`. HTTP header names are case-insensitive; an API should not create header parameters differing only in casing.

**Never concatenate SQL strings from `sort` or filters** just because the inputs are declared in OpenAPI. `schema` provides documentation and client generation, while runtime still needs validation/allowlists and parameterized queries.

## 6. `requestBody`: HTTP Content Differs from `parameters`

A `requestBody` looks like:

```yaml
requestBody:
  description: Order data to create
  required: true
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/CreateOrderRequest'
```

Three levels of `required` to distinguish:

1. **`requestBody.required: true`**: by contract, the operation requires **a request body to be present**; this property defaults to `false`.
2. **`schema.required: [productId, quantity]`**: inside the JSON object, **these properties must appear**. It does not govern whether the HTTP body itself exists.
3. **`nullable`/types allowing `null`**: whether a property's value may be `null`. In **OpenAPI 3.1**, based on JSON Schema, you can write `type: ["string", "null"]`; `required` only controls property presence and does not forbid null.

Schema example:

```yaml
components:
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [productId, quantity]
      properties:
        productId:
          type: integer
          format: int64
          minimum: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 100
        note:
          type: ["string", "null"]
          maxLength: 500
```

Valid body:

```json
{"productId":15,"quantity":2,"note":null}
```

Invalid body:

```json
{"productId":15,"quantity":0}
```

In the second example, the JSON is **syntactically valid** but violates `minimum: 1`. The API may return `400` or `422 Unprocessable Content` per its published validation policy; putting constraints in OpenAPI does not choose the status code for the server.

### Media Types Under `requestBody.content`

An operation can accept one or more media types:

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/CreateOrderRequest'
      examples:
        basic:
          summary: Two items
          value: { productId: 15, quantity: 2 }
```

`application/json` is the `Content-Type` the client must send; `Accept` negotiates the **response** media type. If an endpoint only accepts JSON and the client sends `text/plain`, the appropriate HTTP status is usually **`415 Unsupported Media Type`**, not a "missing query parameter" error.

Other content types must be described with accurate media types:

| Media Type | Use When | Notes |
| --- | --- | --- |
| `application/json` | Creating/updating a resource with JSON. | Check required fields, enums, and schema. |
| `application/merge-patch+json` | PATCH using JSON Merge Patch. | `null` means removing the member in the patch; do not treat it as arbitrary JSON. |
| `application/json-patch+json` | PATCH using a list of JSON Patch operations. | Schema is an array of `op/path/value` instructions. |
| `multipart/form-data` | Multiple parts, possibly combining files and metadata. | Object schema describes parts; `encoding` can specify per-property media types. |
| `application/x-www-form-urlencoded` | Form-encoded data in the body. | Still belongs in `requestBody`, not moved to `parameters: query`. |

**Do not abuse GET request bodies.** HTTP defines no general semantics for GET bodies, and many clients/proxies/toolchains do not handle them reliably. For querying collections, prefer declared query parameters; if complex queries require a body, design an appropriate operation (such as POST search) with clearly documented semantics and cache policy.

## 7. Lesson-Complete OpenAPI 3.1 Example

The following is a minimal contract suitable for practicing `paths`, operations, parameters, `requestBody`, and security. `servers.url` already ends with `/api`, so path keys only use `/orders`. This illustrates a fictional product; production needs detailed idempotency/authorization policies and additional responses if applicable.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.test/api
security:
  - bearerAuth: []

paths:
  /orders:
    get:
      operationId: listOrders
      tags: [Orders]
      summary: List orders visible to caller
      parameters:
        - name: page
          in: query
          schema: { type: integer, minimum: 1, default: 1 }
        - name: size
          in: query
          schema: { type: integer, minimum: 1, maximum: 100, default: 20 }
        - name: status
          in: query
          style: form
          explode: true
          schema:
            type: array
            items:
              type: string
              enum: [NEW, PAID, CANCELLED]
      responses:
        '200':
          description: Matching orders
          content:
            application/json:
              schema: { $ref: '#/components/schemas/OrderPage' }
        '401': { description: Authentication required }
        '403': { description: Forbidden }

    post:
      operationId: createOrder
      tags: [Orders]
      summary: Create an order
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1, maxLength: 128 }
          description: Key for deduplicating retries within published window
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: '#/components/schemas/CreateOrderRequest' }
            examples:
              basic:
                value: { productId: 15, quantity: 2 }
      responses:
        '201':
          description: Created
          headers:
            Location:
              description: URI of the created order
              schema: { type: string }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '400': { description: Malformed request }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '409': { description: Stock or idempotency conflict }
        '415': { description: Unsupported media type }
        '422': { description: Valid JSON with invalid field values }

  /orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema: { type: integer, format: int64, minimum: 1 }
    get:
      operationId: getOrder
      tags: [Orders]
      responses:
        '200':
          description: Current order
          headers:
            ETag:
              description: Strong validator used by conditional PATCH
              schema: { type: string }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '404': { description: Order not found or not disclosed }

    patch:
      operationId: patchOrder
      tags: [Orders]
      summary: Update note if representation has not changed
      parameters:
        - name: If-Match
          in: header
          required: true
          description: Current strong entity tag from GET
          schema: { type: string }
          example: '"order-42-v3"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema: { $ref: '#/components/schemas/OrderNotePatch' }
      responses:
        '204': { description: Updated; GET to obtain new ETag }
        '400': { description: Invalid request }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '404': { description: Order not found or not disclosed }
        '409': { description: Business state conflict }
        '412': { description: If-Match condition failed }
        '415': { description: Unsupported patch media type }
        '428': { description: If-Match required }

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [productId, quantity]
      properties:
        productId: { type: integer, format: int64, minimum: 1 }
        quantity: { type: integer, minimum: 1, maximum: 100 }
        note: { type: ["string", "null"], maxLength: 500 }
    OrderNotePatch:
      type: object
      additionalProperties: false
      properties:
        note: { type: ["string", "null"], maxLength: 500 }
    Order:
      type: object
      required: [id, status]
      properties:
        id: { type: integer, format: int64 }
        status: { type: string, enum: [NEW, PAID, CANCELLED] }
        note: { type: ["string", "null"] }
    OrderPage:
      type: object
      required: [items, page, size, hasNext]
      properties:
        items:
          type: array
          items: { $ref: '#/components/schemas/Order' }
        page: { type: integer, minimum: 1 }
        size: { type: integer, minimum: 1 }
        hasNext: { type: boolean }
```

**Two points to deliberately complete during implementation:**

- `GET /orders/{orderId}` must **actually emit** a strong `ETag` matching the representation as described in `responses.'200'.headers.ETag`. Tests must assert this header; never let PATCH require a validator while the API offers no way to fetch it.
- `OrderNotePatch` uses JSON Merge Patch, where `note: null` means **delete the member** per RFC 7396; the server must explicitly define whether deleting the note is valid. Mechanically declaring nullable does not replace patch semantics.

## 8. Mapping to Java/Spring MVC

| OpenAPI | Spring MVC | What Must Be Enforced |
| --- | --- | --- |
| `paths./orders.get` | `@GetMapping` | Query filters, pagination bounds, read permissions. |
| `in: path` | `@PathVariable` | Exact name and type of `orderId`. |
| `in: query` | `@RequestParam` | Defaults, min/max, enum values, and serialization. |
| `in: header` | `@RequestHeader` | Presence **and** validity, e.g., idempotency key. |
| `requestBody.content` | `@RequestBody`, `consumes` | Media type, JSON parsing, Bean Validation. |
| `responses.'201'` | `ResponseEntity.created(...)` | Resource creation and accurate `Location`. |

Spring Boot 3 skeleton example (persistence/security omitted for brevity):

```java
record CreateOrderRequest(
    @jakarta.validation.constraints.NotNull
    @jakarta.validation.constraints.Positive Long productId,
    @jakarta.validation.constraints.NotNull
    @jakarta.validation.constraints.Min(1)
    @jakarta.validation.constraints.Max(100) Integer quantity
) {}

record OrderView(long id, String status) {}

@RestController
@RequestMapping("/api/orders")
@Validated
class OrderController {
    private final OrderService service;
    OrderController(OrderService service) { this.service = service; }

    @GetMapping
    ResponseEntity<?> list(
        java.security.Principal user,
        @RequestParam(defaultValue = "1") @Min(1) int page,
        @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
        @RequestParam(required = false) java.util.List<String> status) {
        return ResponseEntity.ok(
            service.listVisible(user.getName(), page, size, status));
    }

    @PostMapping(consumes = "application/json")
    ResponseEntity<OrderView> create(
        java.security.Principal user,
        @RequestHeader("Idempotency-Key") String key,
        @Valid @RequestBody CreateOrderRequest body) {
        OrderView order = service.create(user.getName(), key, body);
        return ResponseEntity
            .created(java.net.URI.create("/api/orders/" + order.id()))
            .body(order);
    }
}
```

MVC/Bean Validation imports and `OrderService` must be supplied in the project. `@Validated` and `@Valid` alone do not guarantee every rule: checking `status` against the enum, `Idempotency-Key` length/bounds, duplicate-creation locking, tenant authorization, and DTO/JSON validation all depend on configuration. `additionalProperties: false` in the schema also requires configuring Jackson or an equivalent runtime validator to reject unknown fields.

For `GET /orders/{orderId}`, emit a strong `ETag` if `PATCH` requires `If-Match`; the service must check versions via atomic updates rather than merely comparing strings in the controller. OpenAPI descriptions and code must agree on `415` for wrong `Content-Type` and `400/422` for invalid input.

## 9. Reusing Parameters/Schemas via `components`

```yaml
components:
  parameters:
    Page:
      name: page
      in: query
      schema: { type: integer, minimum: 1, default: 1 }
paths:
  /products:
    get:
      parameters:
        - $ref: '#/components/parameters/Page'
      responses:
        '200': { description: Product page }
```

`components.schemas` holds JSON schemas, `components.parameters` holds Parameter Objects, and `components.requestBodies` holds Request Body Objects; `$ref` must point to the right object kind and resolve cleanly. Only reuse when contract semantics match. OpenAPI **3.1** uses JSON Schema closer to the standard than 3.0; verify nullable/union differences and linter/SDK generator support before switching versions.

## 10. Authentication, Authorization, and Errors

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []
```

This is a **mechanism description**; it does not verify JWTs or prove a user has access to an order. The server must check permissions on every operation: `401` for missing valid authentication, `403` for denied actions, or `404` when policy requires hiding resource existence. An operation with `security: []` overrides inherited security policies: review carefully before release.

Document meaningful error codes such as `400`, `401/403`, `404`, `409`, `412/428`, `415`, `422`, and `429` if used by the API. Error responses should define `application/problem+json` with `type`, `title`, `status`, `detail`, and a stable `code`; never expose SQL, stack traces, or secrets in public responses. `bearerFormat: JWT` is only a token format hint.

## 11. Contract and Drift Testing

Do not stop at validating that YAML parses. Verify **structure**, **HTTP runtime**, and **permissions/correctness**.

| Test | Request/Condition | Expectation |
| --- | --- | --- |
| Path/query | `GET /orders?page=0`, `size=101` | 4xx matching contract, no unbounded query. |
| Query serialization | `?status=NEW&status=PAID` | Server receives both values per `form/explode=true`. |
| Path binding | `GET /orders/abc` when ID is numeric | Clear type/path error; never fetches wrong order. |
| Media type | POST body `text/plain` | `415` when only JSON is allowed. |
| Required body/fields | POST with no body, missing `quantity`, `quantity=0` | Error per contract; no resource created. |
| Header/created | POST missing key or valid POST | Missing key rejected properly; success returns `201` + accurate `Location`. |
| Authz | User B reads order A | `403/404` per policy, no data disclosed. |
| Conditional patch | Missing `If-Match` or stale tag | `428/412`; no lost updates. |
| Idempotency | Retry POST with same key/payload | Does not create two logical orders. |
| Evolution | Changing `operationId`, media type, required field | CI catches unintentional breaking changes. |

MockMvc can verify the HTTP contract of POST:

```java
@Test
void createdResponseIncludesLocation() throws Exception {
    when(service.create(eq("alice"), eq("once"), any()))
        .thenReturn(new OrderView(42L, "NEW"));
    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .header("Idempotency-Key", "once")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"productId\":15,\"quantity\":2}"))
        .andExpect(status().isCreated())
        .andExpect(header().string("Location", "/api/orders/42"))
        .andExpect(jsonPath("$.id").value(42));
}
```

This is a **test skeleton** (requiring MockMvc, security-test, Mockito, and a service mock). It does not prove idempotency or authorization when the service is mocked; supplement with integration tests using a real DB, concurrent requests, and different principals.

CI should flow through: **parse OAS 3.1 → lint/resolve `$ref` → check compatibility → HTTP contract tests → security/concurrency tests**. Whether using contract-first or springdoc/code-first, always check for drift between spec and runtime.

## 12. Common Design Mistakes

| Wrong | Right |
| --- | --- |
| `paths: /orders?page=1` | `paths: /orders`, `page` is a query parameter. |
| `/orders/{id}` missing `in: path, required: true` | Declare parameter matching the template variable name. |
| Putting JSON body into `parameters` | Use `requestBody.content.application/json`. |
| `Authorization` or `Content-Type` as header parameters | Use security schemes and `requestBody` media types. |
| Confusing `requestBody.required` with `schema.required` | Check body presence and property presence separately. |
| Duplicate or arbitrarily changed `operationId` | Unique, stable IDs for SDKs. |
| Valid schema but runtime skips validation | Use Bean Validation, JSON config, and integration tests. |
| Documenting only `200` even when returning `201/204/409` | Document actual statuses/headers/errors. |
| Trying Swagger UI manually and calling it contract QA | Run lint, CI contract tests, and security tests. |

## 13. Practice Exercise: OpenAPI for Support Tickets

Design `GET /api/tickets` (multi-value `status` filter, 1-based `page`, max `size` 50), `POST /api/tickets` (JSON `subject`, `description`, required `Idempotency-Key`), `GET /api/tickets/{ticketId}`, and `PATCH /api/tickets/{ticketId}` (Merge Patch, `If-Match`).

**Requirements:** declare two Path Items and four Operations with unique `operationId`; `ticketId` in path, `page/size/status` in query, key and ETag in headers; schemas `CreateTicketRequest`, `Ticket`, `TicketPatch`; `201` with `Location`, `204` on successful patch, `401/403/404/409/412/415/428` where appropriate; Bearer security and Problem Details. Also write a controller skeleton and at least six tests covering serialization, validation, media type, permissions, stale ETag, and POST retries.

Example requests to model accurately:

```http
GET /api/tickets?status=OPEN&status=PENDING&page=2&size=10 HTTP/1.1
Accept: application/json
```

```http
PATCH /api/tickets/101 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "ticket-101-v2"

{"subject":"Need login assistance"}
```

**Self-check:** GET uses query parameters; POST/PATCH use `requestBody`, and headers stay out of JSON; path templates require path parameters; mismatched `If-Match` returns `412` per HTTP semantics, while missing required preconditions can return `428`. Enforce authorization outside schemas.

## 14. Publishing Checklist

- [ ] `paths` and `servers` form accurate URIs; every path template has a required parameter.
- [ ] Every operation has a unique `operationId`, `responses`, and clear HTTP semantics.
- [ ] Query/path/header/cookie parameters have accurate schemas and serialization.
- [ ] Bodies use `requestBody.content` with right media types; body-required vs. property-required distinguished.
- [ ] Authentication, authorization, errors, and response headers are documented and tested.
- [ ] `$ref` resolves cleanly, schemas and Spring runtime are consistent, and CI checks compatibility.

**Conclusion:** `paths` define **where resources live**, operations define **methods and behaviors**, `parameters` define **URI/header/cookie inputs**, and `requestBody` defines **HTTP body content**. An OpenAPI contract is only trustworthy when runtime behavior, client SDKs, and tests all adhere to it.

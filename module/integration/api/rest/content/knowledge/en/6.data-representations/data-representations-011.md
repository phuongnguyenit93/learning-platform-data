# Response Envelopes and Trade-offs of Wrapping Every Result

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, this lesson examines how to design REST API response bodies: returning the resource representation directly versus placing that representation inside an outer wrapper object, commonly called a **response envelope**.

The goal is building a data contract that is ergonomic for clients while preserving the semantics of resources, URIs, HTTP methods, and status codes. These choices directly affect pagination, caching, authentication, authorization, error handling, OpenAPI documentation, and API testing in Java/Spring or equivalent technologies.

After this lesson, you will be able to:

- Distinguish a data envelope from the HTTP message and the resource representation.
- Choose when to return a resource directly and when to use `data`, `meta`, and `links`.
- Spot the pitfalls of a "every response uses the same wrapper" rule.
- Design separate contracts for success, errors, lists, and no-content responses.
- Implement and test the chosen contract without losing HTTP semantics.

## 1. What is a response envelope?

Suppose a client requests an order:

```http
GET /orders/184 HTTP/1.1
Accept: application/json
```

A response returning the resource representation directly might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-184-v7"

{
  "id": 184,
  "status": "CONFIRMED",
  "totalAmount": 420000,
  "currency": "VND"
}
```

With an envelope, order data is placed under a `data` field:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-184-v7"

{
  "data": {
    "id": 184,
    "status": "CONFIRMED",
    "totalAmount": 420000,
    "currency": "VND"
  },
  "meta": {
    "schemaVersion": "1"
  }
}
```

Three layers must be distinguished here:

| Layer | Role | Example |
| --- | --- | --- |
| HTTP message | Conveys communication outcome and transport control | `200`, `Content-Type`, `ETag`, `Location` |
| Body envelope | Organizes payload and supplemental info per API contract | `data`, `meta`, `links` |
| Resource representation | Resource attributes and links needed by clients | `id`, `status`, `totalAmount`, `currency` |

An envelope does not replace HTTP. A body containing `success: false` does not turn HTTP `200 OK` into an error for proxies, monitoring tools, or clients that check only status codes.

Conversely, HTTP does not require every JSON body to have `data`. Returning a resource directly does not automatically make an API less RESTful; adding an envelope does not automatically make an API more REST-compliant either.

## 2. Why do many APIs want a shared envelope?

### 2.1. Room for metadata outside business data

An order list may need a next-page cursor or query limit info. If the JSON root is an array, adding these fields to the body later requires changing the response shape.

```json
{
  "data": [
    {
      "id": 184,
      "status": "CONFIRMED"
    },
    {
      "id": 185,
      "status": "SHIPPED"
    }
  ],
  "meta": {
    "pageSize": 2,
    "hasNext": true
  },
  "links": {
    "self": "/orders?limit=2",
    "next": "/orders?limit=2&after=185"
  }
}
```

`meta` describes the query result, not attributes of an individual order. Clients can read `data` for display and `links.next` to advance pages.

Links in the example are relative URIs; clients resolve them against the base URI per the API contract. In real implementations, sort order and cursor structure must be designed stably; `after=185` here only illustrates response shape.

### 2.2. Makes conventions across endpoints more predictable

When list endpoints consistently use `data`, `meta`, and `links`, clients and SDKs can share pagination handling logic. This helps when multiple teams build parts of the same API.

However, conventions deliver value only when fields have stable meanings. If `meta` is pagination info in one endpoint, error details in another, and resource attributes in a third, clients still have to guess endpoint by endpoint.

### 2.3. Provides an intentional extension point

An existing envelope allows adding supplemental fields without changing the JSON root from an array to an object. Even so, adding fields is compatible only when clients accept unknown fields; clients using overly strict schema validators may still be affected.

An envelope creates an extensibility mechanism, not a guarantee that every change is compatible.

## 3. The cost of wrapping every result

### 3.1. Adds structure without always adding meaning

For a small resource, the difference between `order.id` and `response.data.id` is minor. Yet if the wrapper holds only `data`, with no metadata or concrete extension need, its benefit may be outweighed by maintenance costs.

Costs include repeated payload boilerplate, extra wrapper types in SDKs, longer OpenAPI schemas, and unwrapping layers in clients. For small, high-frequency responses, repeated fields also increase bytes transferred; actual impact should be measured under real traffic.

### 3.2. Easily creates two sources of truth for outcomes

Look at this response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "code": 404,
  "message": "Order not found",
  "data": null
}
```

Clients must decide whether to trust the HTTP status or the body's `code`. HTTP-based tooling may record this as a successful request even while the application reports a missing resource.

A clearer expression uses HTTP `404` and a documented error contract. If the body needs a business error code, it should carry a distinct role such as `ORDER_NOT_FOUND` rather than serving as an arbitrary duplicate of the HTTP status.

An API can still include `success` in its contract, provided consistency with HTTP is defined and you weigh whether clients genuinely need that duplicated signal.

### 3.3. Generic wrappers can weaken the contract

A Java type like this looks convenient:

```java
public record ApiResponse(
    boolean success,
    Object data,
    Object error,
    String message
) {}
```

Yet it permits many nonsensical states:

- `success = true` while `error` is populated.
- `success = false` with no error details.
- `data` being an order on one endpoint, a string on another, and an error object on a third.
- Both `data` and `error` populated with no rule explaining why.

Using `ApiResponse<T>` improves `data` typing, yet you still must specify concrete schemas per endpoint and rules per response type. A Java generic does not automatically solve JSON contracts, OpenAPI docs, or client compatibility.

### 3.4. Wrappers can mask the true representation type

A global wrapper can accidentally turn file downloads, binary payloads, streams, or specialized media-type errors into differently structured JSON. A client negotiated one data type and received another.

Therefore, the helpful question is "does this response type need an envelope?", not merely "can an interceptor wrap everything?".

## 4. Responses that must honor their own semantics

| Case | What the contract should express | Impact on envelope |
| --- | --- | --- |
| `GET` resource succeeds | `200` with representation in chosen media type | May be direct or enveloped |
| `POST` creates resource | Typically `201`, returning `Location` when appropriate and defined body | Envelope does not replace `Location` |
| `DELETE` succeeds, choosing no content | `204 No Content` | Send no JSON, not even `{"data": null}` |
| Conditional `GET`, resource unchanged | `304 Not Modified`, no content | Do not wrap body; client reuses cached representation |
| `HEAD` | Headers matching the `GET` request, no response body | Never inject an envelope into the body |
| File download | File media type and relevant headers | Never auto-convert files into JSON envelopes |
| Event or data stream | Stream format per contract | Standard JSON envelopes can break stream framing |
| HTTP error | Error status and matching error schema | Do not force errors into the success data schema |

`204` and `304` have no body yet can still carry permitted headers appropriate for each case. "No body" does not mean all supplemental metadata disappears.

Example order creation with envelope:

```http
HTTP/1.1 201 Created
Location: /orders/186
Content-Type: application/json

{
  "data": {
    "id": 186,
    "status": "PENDING",
    "totalAmount": 280000,
    "currency": "VND"
  }
}
```

Example deletion under a no-content contract:

```http
HTTP/1.1 204 No Content
```

If an API needs to return information after deletion, design a `200` response with an appropriate body. Never return `204` and still send a wrapper for "consistency."

## 5. Designing three explicit contracts

A pragmatic approach distinguishes single resources, resource collections, and errors. They can share conventions without forcing one object shape on every scenario.

### 5.1. Single resource

Two valid options:

```json
{
  "id": 184,
  "status": "CONFIRMED"
}
```

Or:

```json
{
  "data": {
    "id": 184,
    "status": "CONFIRMED"
  }
}
```

If choosing the second option, state whether `data` is required, whether it can be `null`, and how not-found is represented. In this lesson's illustrative contract, a single-resource endpoint's success response has a non-null object `data`; not-found returns `404`.

Do not use `200` with `data: null` as a blanket replacement for `404` across all single-resource endpoints. If a specialized query has a "no value yet" concept where returning `null` is valid, document that meaning explicitly.

### 5.2. Resource collection

A successful query with zero items normally returns `200` with an empty list:

```json
{
  "data": [],
  "meta": {
    "pageSize": 20,
    "hasNext": false
  },
  "links": {
    "self": "/orders?limit=20",
    "next": null
  }
}
```

Under this contract:

- `data` is always an array, never switching to `null` or an object when empty.
- `pageSize` is the maximum page limit applied, not the total result count.
- `hasNext` indicates whether a next page exists under the defined pagination scheme.
- `next` is a URI or `null` and always appears per the chosen schema.
- `totalElements` is omitted if the server does not commit to computing exact totals.

Computing totals can be expensive in queries or ill-suited to rapidly changing data. Do not add a total field merely because an envelope template usually includes one. If an approximate total is provided, name and document it so clients know it is an estimate.

### 5.3. Errors

You can use Problem Details per RFC 9457 with media type `application/problem+json`:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "No order matched the request.",
  "instance": "/orders/184",
  "code": "ORDER_NOT_FOUND",
  "traceId": "a73f8d20"
}
```

`type` identifies the error category; `title` and `detail` provide human-readable context. `status`, when present, must match the HTTP status. `code` and `traceId` are API-defined extension fields; `traceId` is not required by Problem Details.

Clients should branch on status, problem type, or stable error code rather than parsing prose sentences in `detail`. Never include stack traces, secrets, or sensitive internal details in error bodies.

Do not place this object inside `data` while labeling it `application/problem+json`: Problem Details members would no longer sit where clients expect. If a system picks a custom error schema, publish that contract's exact schema and media type.

## 6. Envelopes and cross-cutting concerns

### 6.1. Caching, ETags, and per-request changing metadata

A static wrapper does not break caching on its own. Trouble arises when every call injects the current `timestamp` or a unique request ID into the body.

```json
{
  "data": {
    "id": 184,
    "status": "CONFIRMED"
  },
  "meta": {
    "generatedAt": "2026-01-10T09:30:00Z",
    "requestId": "req-72a"
  }
}
```

If the same order yields a different body on every request, representation comparison and ETag generation must account for those changes. In particular, never emit the same strong ETag for byte-different bodies simply because `data` is identical.

Design approaches to consider:

- Include timestamps in the body only when meaningful to the representation.
- Place request correlation IDs in response headers when used solely for request tracing.
- Define validators and cache policies across the entire chosen representation.
- Design caching separately for user-dependent, permission-scoped, or negotiated content.

Moving `requestId` to a header makes bodies stabler, yet does not solve privacy or all caching concerns by itself. `Cache-Control`, `Vary` when applicable, and authorization conditions still need proper design.

### 6.2. Idempotency and retries

An envelope does not create idempotency. Adding `success: true` or `requestId` does not prevent an order creation command from executing twice on client retry.

For endpoints supporting idempotency keys, the server must manage keys and business outcomes per contract: key scope, retention window, mismatched-payload handling, and concurrent request responses. Returned bodies may be wrapped or unwrapped; correctness lives in operation handling.

Furthermore, idempotency does not mean every call must return byte-identical bodies or statuses. Distinguish resource side effects from the response replay strategy committed by the API.

### 6.3. Authentication and authorization

A success envelope must never mask authentication or authorization failures. For example, returning `200` with `success: false` for auth errors can cause SDKs and monitoring layers to bypass HTTP error handling.

For `401`, responses need an appropriate `WWW-Authenticate` challenge. For `403`, the contract should express access denial. If a system uses `404` to avoid disclosing resource existence, keep that policy consistent so it is never leaked by `detail`, `code`, `meta`, or envelope links.

Likewise, wrapping a DTO inside `data` is not an access control step. DTOs must still contain only fields the caller may read; links and metadata must also respect access scope.

## 7. Illustrations in Java/Spring

The snippets below illustrate response contracts, not a complete application. Assume the service layer handles business logic, authorization, and returns appropriate DTOs; `public` types belong in separate Java files when implemented.

### 7.1. Define clearly scoped data types

Example using Java with `record` support:

```java
public record OrderView(
    long id,
    String status,
    long totalAmount,
    String currency
) {}

public record DataResponse<T>(T data) {}

public record PageMeta(int pageSize, boolean hasNext) {}

public record PageLinks(String self, String next) {}

public record PageResponse<T>(
    java.util.List<T> data,
    PageMeta meta,
    PageLinks links
) {}
```

`totalAmount` here is in the unit published by this example's contract, measured in dong for `VND`. A multi-currency API must define exact units and rounding rules; an envelope does not resolve business data rules.

Records express data shape only. They do not guarantee `data` is non-null, lists contain no `null` items, or `pageSize` is positive. Enforce those invariants at construction sites and document them in schemas.

### 7.2. Set status and headers at the HTTP layer

Controller excerpt assuming an existing `orderService`:

```java
import java.net.URI;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@GetMapping("/orders/{id}")
public ResponseEntity<DataResponse<OrderView>> getOrder(
        @PathVariable("id") long id) {
    OrderView order = orderService.getVisibleOrder(id);
    return ResponseEntity.ok(new DataResponse<>(order));
}

@PostMapping("/orders")
public ResponseEntity<DataResponse<OrderView>> createOrder(
        @RequestBody CreateOrderRequest request) {
    OrderView created = orderService.create(request);

    URI location = ServletUriComponentsBuilder.fromCurrentRequest()
        .path("/{id}")
        .buildAndExpand(created.id())
        .toUri();

    return ResponseEntity.created(location)
        .body(new DataResponse<>(created));
}

@DeleteMapping("/orders/{id}")
public ResponseEntity<Void> deleteOrder(
        @PathVariable("id") long id) {
    orderService.deleteVisibleOrder(id);
    return ResponseEntity.noContent().build();
}
```

`CreateOrderRequest`, authentication mechanisms, and service implementations belong to the host application. In the read path, if no accessible order exists, the service throws an exception mapped by the error handler to an appropriate HTTP status. Never replace that error path with `new DataResponse<>(null)`.

The example constructs the envelope explicitly at the endpoint so the return type stays visible. Shared factories or conventions can reduce boilerplate provided actual schemas remain easy to inspect. When running behind a reverse proxy, public URI building and trusted forwarded-header handling must also be configured properly.

### 7.3. Be cautious with global response wrapping

Spring provides hooks like `ResponseBodyAdvice` to intercept responses before writing the body. Using it to wrap every response creates explicit edge cases to handle:

- Do not double-wrap a body that is already `DataResponse` or `PageResponse`.
- Do not rewrite a Problem Details error body into a success schema.
- Do not attach a body to `204`, `304`, or `HEAD` responses.
- Do not apply JSON wrapping to files, binary payloads, or streaming.
- Do not assume every converter handles an envelope object; for example, a string converter may already have been selected from the original return type.
- Do not let OpenAPI describe the raw DTO while runtime emits `{"data": ...}`.

If a project chooses automation, restrict its scope with an explicit rule and add tests for non-JSON paths. The aim is reducing boilerplate while keeping the contract transparent and verifiable.

## 8. Describing envelopes accurately in OpenAPI

Client code generation needs to see the actual wire schema. If the body contains `data`, the schema must contain `data`; do not declare only `Order` because that is the internal domain model.

Minimal OpenAPI example for the order-reading endpoint:

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}:
    get:
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
      responses:
        '200':
          description: Accessible order
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '404':
          description: No matching order found
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  schemas:
    Order:
      type: object
      required: [id, status, totalAmount, currency]
      properties:
        id:
          type: integer
          format: int64
        status:
          type: string
        totalAmount:
          type: integer
          format: int64
          description: Amount in dong under this VND contract
        currency:
          type: string
          enum: [VND]
    OrderResponse:
      type: object
      required: [data]
      properties:
        data:
          $ref: '#/components/schemas/Order'
    Problem:
      type: object
      required: [type, title, status, code]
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
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        traceId:
          type: string
```

The `Problem` schema above is a specific contract of the illustrative API: this API requires `type`, `title`, `status`, and `code`. This is not a claim that the RFC mandates every Problem Details response to include all of those fields.

Pagination endpoint docs must explicitly describe `data` as an array, metadata fields, and link `null` rules. `204` and `304` responses do not declare a JSON body merely to force a uniform schema.

## 9. Choose envelopes by need, not by slogan

| Condition | Option worth considering | What must be finalized |
| --- | --- | --- |
| Single resource, minimal supplemental metadata | Return DTO directly | Resource schema and error contract |
| Multiple clients already standardized on reading `data` | Envelope for JSON success responses | Concrete types, null rules, and HTTP exceptions |
| List needing pagination or links | Object with `data`, `meta`, `links` | Meaning of page size, cursors, totals, and links |
| Errors needing consistent structure | Dedicated error schema, optionally Problem Details | HTTP status, media type, and stable error codes |
| Files, streams, or no-content responses | Contract per response type | Never force into JSON wrappers |
| API with active clients | Keep current contract or plan migration | Versioning, support schedule, and compatibility checks |

A coherent convention might be: "JSON success responses for single resources use `data`; JSON lists add `meta` and `links`; errors use Problem Details; no-content and file responses follow their own semantics." That rule is far more concrete than "wrap everything."

You can equally choose to return single resources directly and use envelopes only for collections. Clients follow each endpoint's schema; justified and published differences do not mean an inconsistent contract.

## 10. Changing response shape is a contract change

Switching from:

```json
{
  "id": 184
}
```

to:

```json
{
  "data": {
    "id": 184
  }
}
```

changes the client's access path from `id` to `data.id`. This is a breaking change even when business data is identical.

When migration is needed:

1. Inventory clients and how they decode responses.
2. Select a mechanism to publish the new contract, such as a new API version per convention.
3. Update OpenAPI, SDKs, and examples alongside runtime behavior.
4. Maintain the old contract for the committed deprecation window while clients still use it.
5. Verify compatibility before retiring the old version.

Never arbitrarily return wrapped on some calls and unwrapped on others for the same endpoint, status, and media type just to appease two client groups. If multiple representations are supported, selection must be explicit and caches must distinguish variants properly.

## 11. What should contract tests verify?

Do not assert only `response.data != null`. Tests must cover both HTTP semantics and payload structure:

| Scenario | What to confirm |
| --- | --- |
| Read existing resource | `200`, right media type, `data` is an object matching schema |
| Read missing resource | `404`, matches error schema and is not wrapped in success schema |
| Create resource | `201`, valid `Location`, and body matches contract |
| Delete under no-content contract | `204`, empty body |
| List with zero results | `200`, `data` is `[]`, metadata and links match convention |
| Conditional request matching validator | `304`, no JSON body |
| `HEAD` | No response body |
| Authentication or authorization error | Status, required headers, and error payload match policy |
| File or streaming | Media type and format remain intact after shared middleware |
| SDK generated from OpenAPI | Client types match the actual server response body |

Example Spring MockMvc test snippet, assuming a fixture with order `184` and an appropriately authorized caller:

```java
mockMvc.perform(get("/orders/184")
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.data.id").value(184));

mockMvc.perform(delete("/orders/184"))
    .andExpect(status().isNoContent())
    .andExpect(content().string(""));

mockMvc.perform(get("/orders/999999")
        .accept(MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(status().isNotFound())
    .andExpect(content()
        .contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.status").value(404))
    .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"))
    .andExpect(jsonPath("$.data").doesNotExist());
```

These are contract test snippets; when applying them, configure fixtures, imports, and security setup (including CSRF if applicable) for your application. If using automatic wrappers, run tests through the real MVC configuration to catch interactions with converters and error handlers.

## 12. Common design mistakes

- **Always returning `200` and letting clients read `success`:** loses HTTP error signals for components that do not inspect bodies. Return statuses reflecting the real outcome.
- **Always returning `data: null` when no data exists:** conflates empty lists, missing resources, and no-content responses. Define each case separately.
- **Letting `message` drive control flow:** causes wording or language updates to break clients. Use stable error codes or problem types.
- **Double-wrapping already enveloped responses:** creates `data.data` and diverges from schema docs. Assign clear responsibility for envelope creation.
- **Dumping everything into `meta`:** turns metadata into an unschemaed dumping ground. Include only fields with clear names, types, and meanings.
- **Putting request IDs and current timestamps into every body:** causes representations to mutate constantly and hinders validators. Place them according to actual usage needs.
- **Treating wrappers as a security mechanism:** sensitive data can still leak inside `data`, `meta`, errors, and links. Enforce permissions in the proper processing path.
- **Changing wrappers without updating docs:** OpenAPI-generated clients fail decoding even when HTTP calls succeed. Keep schemas and runtime synchronized.

An envelope has value when it organizes data and metadata to meet concrete client needs. Sound decisions preserve HTTP semantics, document every response shape clearly, and prove through tests that runtime behavior matches the documentation.

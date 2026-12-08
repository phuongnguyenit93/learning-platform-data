# Method, Path, Query, Header, and Body

An HTTP API receives a request over the network and interprets that request as an action on a resource. To understand how an API works, you need to be able to read five fundamental components: **HTTP method**, **path**, **query parameter**, **header**, and **body**. Each component carries a different kind of information; placing data in the wrong location or misunderstanding their meaning can cause the application to process requests inconsistently, expose data, or allow unauthorized operations.

In API Security, understanding HTTP structure is the first step toward designing controls for each endpoint and business flow. The method expresses the action, the path identifies the resource, the query adds lookup parameters, headers carry request metadata, and the body typically contains the data to be processed. All data coming from the client must be treated as untrusted until it is validated and appropriate policies are applied.

## 1. Structure of an HTTP Request

A typical HTTP/1.1 request looks like this:

```http
PATCH /api/v1/orders/8f12?notify=false HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
Content-Type: application/json
X-Request-Id: 7f4d2c

{
  "shippingAddress": {
    "city": "Da Nang",
    "street": "12 Nguyen Van Linh"
  }
}
```

This request can be read as follows:

| Component | Example Value | Role |
|---|---|---|
| Method | `PATCH` | Requests a partial update to a resource |
| Path | `/api/v1/orders/8f12` | Identifies the target order |
| Query | `notify=false` | Adds an option to the request |
| Header | `Authorization`, `Accept`, `Content-Type` | Carries authentication credentials, desired response format, and submitted content format |
| Body | Shipping address JSON | Carries the data to be processed |

The server parses the request, applies routing, authentication, authorization, validation, and business rules, and then returns an HTTP response. The response also has a status code, headers, and optionally a body.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "8f12",
  "status": "PENDING_PAYMENT",
  "shippingAddress": {
    "city": "Da Nang",
    "street": "12 Nguyen Van Linh"
  }
}
```

This is an illustrative example. Actual header names, status codes, and response contents depend on the system's API contract.

## 2. HTTP Method: What Action Does the Request Want to Perform?

The HTTP method indicates the client's intent toward the resource. A method does not grant permissions to the caller; it only describes the action the server is being asked to perform. The server must decide whether that method is supported at the endpoint and whether the current identity is authorized to perform the corresponding action.

| Method | Common Meaning | Key HTTP Properties |
|---|---|---|
| `GET` | Read a resource representation or collection | Safe, idempotent, often cacheable |
| `HEAD` | Same as `GET`, but returns no response body | Safe, idempotent |
| `POST` | Create a resource or perform an action | Not idempotent by default |
| `PUT` | Create or replace the representation at the target URI | Idempotent under HTTP semantics |
| `PATCH` | Apply a partial modification | Not idempotent by default |
| `DELETE` | Request deletion of a resource | Idempotent under HTTP semantics |
| `OPTIONS` | Query supported communication options | Safe; commonly used for capabilities and CORS preflight |

### What Do Safe and Idempotent Mean?

A **safe** method is defined as a method where the client does not request a state change on the resource. `GET` is a classic example. The server may still write access logs, increment operational counters, or update technical data, but `GET` should never be used to perform business actions such as processing payments, deleting accounts, or confirming orders.

An **idempotent** method means that sending the same request multiple times has the same intended effect on resource state as sending it once. For example, setting a shipping address state to a fixed value via `PUT` can be idempotent. Sending `DELETE` multiple times still results in the final state where the resource is deleted, even though subsequent responses may differ from the first.

`POST` typically creates a new resource or executes a command, so resending it can produce multiple results. `PATCH` is also not idempotent by default: assigning a fixed value may be idempotent, whereas incrementing a quantity by one is not. If a client needs to retry an order creation or payment operation, the API can support an idempotency key and rules for returning the stored result from the first processing attempt.

HTTP-level idempotency does not automatically prevent all forms of abuse. The server still needs authentication, authorization, rate limiting, concurrency control, and business state checks. An idempotent `PUT` request can still be abused to overwrite data on an object the caller does not own.

### Choosing Methods Based on Business Semantics

Example with an order resource:

```http
GET    /api/v1/orders/8f12
POST   /api/v1/orders
PUT    /api/v1/orders/8f12/shipping-address
PATCH  /api/v1/orders/8f12
DELETE /api/v1/orders/8f12
```

Do not use `GET` for operations with side effects simply because it is easy to invoke from a browser. Crawlers, proxies, caches, or browsers may automatically resend read requests. Do not funnel many unrelated actions into a single `POST /orders/action` endpoint if doing so makes authorization and validation contracts unclear. The method and endpoint should clearly express the operation the server performs.

The server should reject unsupported methods. HTTP typically uses `405 Method Not Allowed` and may send an `Allow` header listing the methods supported for that resource. Hiding a button in the frontend or omitting a method from documentation is not an authorization control.

## 3. Path: Identifying the Resource or Functional Area

The path is the hierarchical portion of the URI, typically used to identify a resource. For example:

```text
/api/v1/customers
/api/v1/customers/42
/api/v1/customers/42/orders
/api/v1/orders/8f12/items/3
```

Segments such as `42`, `8f12`, or `3` are typically path parameters. They tell the server which object the client is referencing.

In REST, URIs are commonly designed around nouns representing resources. Collections typically use plural forms such as `/orders`, while a specific resource uses `/orders/{orderId}`. Sub-resources can be represented by nested paths such as `/orders/{orderId}/items`. This is a readability design convention, not a mandatory HTTP syntax rule.

Path parameters must be parsed and validated against their expected data types. If `orderId` must be a UUID, the server should reject malformed values with an appropriate error. However, a valid ID does not prove the caller has permission to access that object. The server must still check ownership, tenant, role, and business context before returning data or modifying state.

Do not rely on unpredictable IDs as the sole security control. Sequential numbers, UUIDs, or random identifiers can all leak through responses, client-side logs, links, or other endpoints. Access decisions must be based on server-side authorization.

The path is also not an appropriate place to transmit secrets such as passwords, access tokens, or sensitive personal data. URLs can appear in browser history, access logs, proxy logs, analytics systems, and the `Referer` header in certain contexts. Place authentication credentials in properly designed headers or cookies, and minimize sensitive data in URLs.

## 4. Query Parameters: Filtering, Pagination, and Query Options

The query is the portion following `?` in the URI. Key-value pairs are typically joined with `&`:

```http
GET /api/v1/orders?status=SHIPPED&page=0&size=20&sort=createdAt,desc
```

This example requests a list of orders with status `SHIPPED`, page number 0, a maximum of 20 items, sorted by creation time in descending order.

Query parameters are suited for data that qualifies how a collection is queried: filtering, pagination, sorting, searching, or representation selection. They do not normally establish identity or access rights. If a client sends `?userId=42` or `?tenantId=9`, the server must not assume the caller is authorized to view data belonging to that user or tenant. Access scope must be determined from server-side identity and policy.

### Controlling Query Parameters to Prevent Dangerous Queries

Query parameters are untrusted input. Clearly define:

- The list of supported filter names and the data type of each filter.
- Maximum number of values, string length, and how duplicate parameters are handled.
- Default values and bounds for `page`, `size`, `limit`, and `offset`.
- Allowed sort fields and valid sort directions.
- Maximum execution time, depth, or complexity of search queries.

Never concatenate query values directly into SQL statements or column names. Use parameterized queries for values and an allowlist for field names or sort directions, since column names generally cannot be bound as regular values. Enforce page size limits on the server; never trust `size=1000000` just because the client sent it.

Repeated parameters such as `?role=USER&role=ADMIN` may be interpreted by frameworks as a list, the first value, or the last value. If multiple proxies, gateways, and applications interpret them differently, the request can produce inconsistent behavior. The API contract should clearly define how duplicate parameters are handled and reject ambiguous cases that have no business meaning.

Query strings are commonly written to access logs and can be stored in browser history. Therefore, do not pass passwords, tokens, one-time verification codes, or sensitive data via query parameters. Using HTTPS is still necessary, but it does not make URLs a safe place to carry secrets.

## 5. Headers: Metadata and Request Control Information

Headers are metadata fields accompanying a request or response. Headers help both sides understand how to process content, authentication, caching, request origin, and communication properties.

Common request headers:

| Header | Purpose | Security Notes |
|---|---|---|
| `Authorization` | Carries authentication credentials, e.g., Bearer token | Do not log tokens; verify signature, issuer, audience, expiration, and required permissions |
| `Content-Type` | Indicates the format of the submitted body | Do not trust this declaration instead of validating and parsing the actual content |
| `Accept` | Indicates the response formats the client accepts | Handle unsupported formats explicitly; may return `406` |
| `Host` or `:authority` | Identifies the request authority | Configure valid hosts; avoid trusting arbitrary hosts when building absolute URLs or resolving tenants |
| `Origin` | Indicates the origin initiating the request in a browser context | Used for CORS; not proof of authentication or authorization |
| `Cookie` | Sends stored cookies matching the domain/path | For cookie-based authentication, configure cookie attributes properly and protect against CSRF |
| `If-Match` | Sends a version/ETag precondition on updates | Helps prevent overwriting modified data; the server must evaluate the condition |
| `X-Request-Id` | Supports request tracing if defined by the system | Do not use as identity or permissions; bound and normalize the value |

Important response headers:

| Header | Purpose |
|---|---|
| `Content-Type` | Format of the response body |
| `Cache-Control` | Specifies whether caches may store the response and for how long |
| `ETag` | Identifies the representation version for caching or conditional updates |
| `Location` | Indicates the URI of a newly created resource or redirect target depending on status code |
| `Allow` | Lists supported methods, typically accompanying `405` |
| `Retry-After` | Suggests when to retry, typically used with `429` or certain temporary errors |

### Never Trust Client-Supplied Headers by Default

Clients can freely set headers such as `X-User-Id`, `X-Role`, `X-Tenant-Id`, `X-Forwarded-For`, or `X-Forwarded-Host`. If an application treats these values as an authority source without a trusted proxy validating and overwriting them, a caller can spoof their identity or source address.

`Forwarded` and `X-Forwarded-*` headers should only be trusted when requests pass through proxies or load balancers configured in a trusted list. The application must know which proxies are allowed to add or modify headers, and client-supplied values must be stripped at the trust boundary. Never use `X-Request-Id` or custom headers as an authentication mechanism.

### CORS Is Not Authorization

CORS (Cross-Origin Resource Sharing) is a browser mechanism that controls whether JavaScript from one origin is allowed to read a response from another origin. CORS does not prevent arbitrary clients from sending HTTP requests and does not replace authentication or authorization. Calls from curl, mobile apps, or other servers are not subject to the same browser response-reading restrictions.

For APIs using cookies, CSRF must be considered because browsers can automatically send cookies according to domain, path, and SameSite rules. Strict CORS configuration, appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes, and CSRF tokens when needed work together as complementary controls. Never carelessly enable `Access-Control-Allow-Origin: *` with credentials, and never reflect arbitrary `Origin` values without checking an allowlist.

## 6. Body: Data Sent for Server Processing

The body typically carries data to create or update a resource. A body can be JSON, URL-encoded form data, multipart, plain text, or binary data. The format should be declared via `Content-Type`.

JSON example:

```http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "items": [
    { "productId": "P-100", "quantity": 2 }
  ],
  "shippingAddressId": "ADDR-12"
}
```

URL-encoded form example:

```http
POST /api/v1/login HTTP/1.1
Content-Type: application/x-www-form-urlencoded

username=an&password=example
```

Multipart example for file uploads:

```http
POST /api/v1/files HTTP/1.1
Content-Type: multipart/form-data; boundary=----form-boundary

------form-boundary
Content-Disposition: form-data; name="description"

Invoice scan
------form-boundary
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

...binary file content...
------form-boundary--
```

Not all methods normally carry a body. `GET` typically passes query conditions via query parameters; the semantics of a GET body are not universally defined in a way systems can reliably depend on, so APIs should not be designed to rely on it. `POST`, `PUT`, and `PATCH` commonly carry a body. The server must explicitly define which body formats are accepted for each endpoint and method.

### Body Validation

At a minimum, the server must verify:

- Does the body match a format supported by the endpoint?
- Can the JSON be parsed, are all required fields present, and are data types and value ranges valid?
- Are strings bounded in length, and are arrays bounded in element count and nesting depth?
- Do referenced IDs in the body exist and belong to a scope the caller is authorized to use?
- Are sensitive fields such as `ownerId`, `tenantId`, `role`, `price`, `balance`, or `status` allowed to be set by the client?
- Are body size, multipart part count, file size, and parse time within limits?

Do not bind request JSON directly into entities that contain internal fields. Use a request DTO containing only allowed input properties, and then apply business rules in the service layer. When returning a response, use a response DTO to restrict readable properties. Being authorized to access an object does not mean every field in that object can be viewed or modified.

For file uploads, do not rely solely on the filename or MIME type declared by the client. Enforce size limits, verify the actual format, safely rename files for storage, prevent path traversal, and store files in a location that cannot be executed directly. If file contents are processed or decompressed, enforce limits on decompressed size and processing time.

### Content-Type and Accept

`Content-Type` describes the format of the submitted body. If an endpoint only supports JSON and receives a different format, the server may return `415 Unsupported Media Type`. `Accept` describes the response format the client wants to receive. If the server cannot produce a compatible format, it may return `406 Not Acceptable`.

Do not automatically parse arbitrary formats or enable broad polymorphic deserialization without a clear need and explicit policy. Parsers and file-processing libraries are part of the attack surface; keep versions updated, configure them securely, and enforce resource limits.

## 7. REST and Resource Organization

REST (Representational State Transfer) is an architectural style for distributed systems. An API is commonly described as RESTful when it organizes communication around resources, resource representations, and consistent HTTP rules. Frequently cited principles include:

1. **Client–server:** There is a clear separation of responsibilities between the client interface and data storage/processing.
2. **Stateless:** Each request carries all context needed for the server to process it; the server does not rely on implicit session state between two requests.
3. **Cacheable:** Responses explicitly indicate whether they can be cached and under what conditions.
4. **Uniform interface:** Resources are identified by URIs, operations use HTTP semantics, and data is exchanged as representations.
5. **Layered system:** Clients can communicate through gateways, proxies, or intermediary layers without needing to know the full internal architecture.
6. **Code on demand:** An optional constraint allowing a server to supply executable code to a client in certain systems.

Stateless does not mean the server stores no user data or has no database sessions. It means the server does not rely on implicit conversational state to understand the next request. With Bearer tokens, each request typically sends a token so the server can determine identity and permissions. Tokens must be protected, time-bounded, and validated in the proper context.

REST also does not mean every endpoint must be pure CRUD. Command-style business operations such as confirming a payment or issuing an invoice can be modeled as resource or action endpoints with a clear contract. What matters is that the method, path, status code, and permissions accurately reflect the impact of the request.

## 8. HTTP Responses and Status Codes

Status codes indicate the processing outcome at the protocol level. Common status code classes:

| Class | Meaning |
|---|---|
| `1xx` | Informational intermediate response |
| `2xx` | Request processed successfully |
| `3xx` | Redirection or use of a cached response |
| `4xx` | Request is invalid or not permitted in the current context |
| `5xx` | Server or upstream encountered an error during processing |

Status codes an API should use consistently:

| Code | Common Meaning | Example |
|---|---|---|
| `200 OK` | Request succeeded with an appropriate response | Successful read or update with a body |
| `201 Created` | Resource created successfully | Order created; often includes `Location` |
| `202 Accepted` | Request accepted for asynchronous processing | Report export job queued |
| `204 No Content` | Succeeded with no response body | Successful delete or update with no content returned |
| `400 Bad Request` | Malformed syntax or invalid request | Broken JSON, malformed query |
| `401 Unauthorized` | Missing or invalid authentication credentials | Missing, expired, or invalid token |
| `403 Forbidden` | Authenticated but not permitted to perform the action | Missing functional permission |
| `404 Not Found` | Resource not found or existence intentionally concealed | Non-existent ID; out-of-scope object per policy |
| `405 Method Not Allowed` | Method not supported for the resource | Sending `DELETE` to a read-only endpoint |
| `409 Conflict` | Conflict with current state | Updating a locked order |
| `412 Precondition Failed` | Request condition such as `If-Match` failed | ETag has changed |
| `413 Content Too Large` | Body exceeds allowed limit | Uploaded file too large |
| `415 Unsupported Media Type` | Body format not supported | Sending XML to a JSON-only endpoint |
| `422 Unprocessable Content` | Valid syntax, but content cannot be processed per rules | Field value violates business constraints |
| `429 Too Many Requests` | Rate limit exceeded | Calling the API too frequently |
| `500 Internal Server Error` | Unexpected server error | Unhandled exception |
| `503 Service Unavailable` | Service temporarily unavailable | Maintenance or temporary overload |

`401` and `403` have distinct meanings. `401` states that the request lacks valid authentication credentials; `403` states that the server recognizes the identity but denies the action per policy. In some cases, an API may return `404` instead of `403` to avoid disclosing whether an object exists. Choose according to your threat model and apply consistently.

Do not return stack traces, SQL queries, tokens, or internal details in error responses. Use a uniform error structure, stable error codes, and a request ID to assist log correlation. Clients should rely on status codes and documented error codes rather than parsing internal message strings.

## 9. Implementation Example with Spring Boot

Spring MVC annotations map each HTTP component to Java method parameters:

| Annotation | Component |
|---|---|
| `@GetMapping`, `@PostMapping`, `@PatchMapping`... | Method and path |
| `@PathVariable` | Path parameter |
| `@RequestParam` | Query parameter |
| `@RequestHeader` | Header |
| `@RequestBody` | Body |
| `@Valid` | Triggers validation on the request object |

Example endpoint for listing orders:

```java
@RestController
@Validated
@RequestMapping("/api/v1/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping
    public Page<OrderSummaryResponse> searchOrders(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "0") @Min(0) int page,
            @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {

        return orderService.searchVisibleOrders(status, page, size);
    }
}
```

This is a condensed example illustrating the mapping. In a real application, you must configure method validation according to the Spring version in use, handle `Accept` via the framework's content negotiation mechanism, and obtain the caller's identity from the security context. The `searchVisibleOrders` service must enforce user/tenant scoping itself; it must never return all orders just because the request has valid query parameters.

Example endpoint for updating a shipping address:

```java
public record UpdateShippingAddressRequest(
    @NotBlank @Size(max = 120) String street,
    @NotBlank @Size(max = 80) String city
) {}
```

```java
@PatchMapping("/{orderId}/shipping-address")
public OrderResponse updateShippingAddress(
        @PathVariable UUID orderId,
        @Valid @RequestBody UpdateShippingAddressRequest request,
        @RequestHeader(name = "If-Match", required = false) String ifMatch,
        @AuthenticationPrincipal Jwt jwt) {

    UUID customerId = UUID.fromString(jwt.getSubject());
    return orderService.updateShippingAddress(
        customerId, orderId, request, ifMatch);
}
```

The service must verify that the user has permission on `orderId`, that the order is in a state allowing modification, and that `If-Match` matches the current version if the API requires optimistic concurrency. The DTO restricts which fields can be updated; the client cannot supply `ownerId`, `totalAmount`, or `paymentStatus` through this request.

## 10. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Having a UUID in the path makes the object safe | An ID does not replace authorization; object-level permissions must be checked |
| `GET` does not modify data, so it carries no risk | GET can still expose data, generate heavy load, or be abused to enumerate objects |
| CORS blocks unauthorized callers from invoking the API | CORS primarily restricts browser JavaScript from reading cross-origin responses; it is not an authentication mechanism |
| Since HTTPS is used, tokens can be passed in the query string | URLs can be logged or saved in browser history; use appropriate headers/cookies and protect secrets |
| If the client sends `role=ADMIN`, the server can use it for authorization | Permissions must come from trusted server-side identity and policies |
| Repeated `PUT` and `DELETE` requests are always safe | Idempotency only describes the intended state effect; authorization, validation, and abuse controls are still required |
| `Content-Type: application/json` proves the body is safe | The header only declares the format; content still needs parsing, validation, and resource limits |
| Hiding a button in the frontend protects the method | Requests can be sent directly; the server must enforce checks on every method |

## 11. Testing Requests and the HTTP Contract

For each endpoint, test both valid requests and malformed or unauthorized variants:

1. Send the expected method, path, query, headers, and body; verify the status code, response schema, and side effects.
2. Send unsupported methods; verify the server rejects them properly and triggers no business side effects.
3. Replace path IDs with IDs belonging to another user or tenant; verify out-of-scope objects cannot be read or modified.
4. Replace query filters, sort, page, and size with invalid, repeated, or out-of-bounds values; verify the server handles them cleanly without triggering expensive queries.
5. Omit, corrupt, or spoof authentication headers; verify requests are rejected and custom headers cannot impersonate a user.
6. Send bodies with missing fields, wrong types, added sensitive properties, oversized JSON, or unsupported Content-Type; verify validation and limits are enforced.
7. Check whether responses leak internal fields, tokens, personal data, or exception details.
8. Send repeated or concurrent requests for create, update, payment, and delete operations; verify idempotency and business state conform to the contract.

You can use curl to observe requests and responses:

```bash
curl -i \
  -X GET \
  'https://api.example.com/api/v1/orders?status=SHIPPED&page=0&size=20' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Accept: application/json'
```

```bash
curl -i \
  -X PATCH \
  'https://api.example.com/api/v1/orders/8f12/shipping-address' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"street":"12 Nguyen Van Linh","city":"Da Nang"}'
```

Do not put real tokens into shell history, shared scripts, or CI logs. Use test credentials with appropriate scope and expiration.

## 12. Checklist for Reading and Designing an HTTP API

- [ ] Methods accurately express read, create, replace, partial update, or delete semantics.
- [ ] Paths identify resources clearly; path parameters are parsed and validated.
- [ ] Query parameters only accept documented filters, pagination, sorting, and options; size and complexity are bounded.
- [ ] Headers are categorized by purpose; identity and permissions are never taken from arbitrary client-sent headers.
- [ ] Bodies require supported Content-Type, clear schemas, DTO allowlists, and size limits.
- [ ] Responses return appropriate status codes, Content-Type, cache policies, and data fields.
- [ ] Every request is authenticated and authorized per endpoint, method, object, and property.
- [ ] CORS, cookies, and CSRF protections match the actual client model; CORS is not treated as authorization.
- [ ] Error responses do not leak secrets, stack traces, or internal data.
- [ ] Tests cover wrong methods, out-of-scope IDs, anomalous queries, spoofed headers, invalid bodies, and repeated requests.

## Conclusion

Method, path, query, headers, and body form the HTTP contract followed by both client and server. Reading each component properly leads to clear endpoint design, consistent validation, and predictable error handling. In a secure API, the server does not stop at successfully parsing a request—it verifies identity, function- and object-level permissions, allowed properties, business state, and resource limits before performing an action or returning data.

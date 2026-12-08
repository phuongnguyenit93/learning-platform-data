# Allowlisting methods, paths, parameters, and enums

APIs receive data from clients via HTTP methods, paths, query strings, headers, and request bodies. Every component can be modified manually, sent with unexpected values, or represented differently to bypass inspection layers. Therefore, an API must clearly define which methods, routes, parameters, and enums are supported, and then reject values that fall outside the contract.

Allowlisting is the appropriate approach for input validation: only accept a known set of values that are meaningful to the endpoint. This approach reduces the processing surface, avoids unexpected code branches, and makes the API contract easier to test. However, a syntactically valid value may still be disallowed under the caller's permissions. Allowlist validation must be combined with authentication, authorization, business state checks, and resource limits.

## 1. What is an allowlist and why use it?

An allowlist defines in advance the set of methods, paths, parameter names, formats, or values that an API accepts. A request proceeds only when the relevant components match the defined contract.

For example, an order search endpoint only supports:

```http
GET /api/orders?status=PAID&sort=createdAt&direction=DESC&page=0&size=50
```

The contract may specify:

- Only accept `GET` on the `/api/orders` route.
- Only accept the query parameters `status`, `sort`, `direction`, `page`, and `size`.
- `status` only accepts `PENDING`, `PAID`, `CANCELLED`, or `SHIPPED`.
- `sort` only accepts `createdAt`, `totalAmount`, or `orderNumber`.
- `direction` only accepts `ASC` or `DESC`.
- `page` is a non-negative integer; `size` is from 1 to 100.

Requests with `sort=customerEmail`, `size=100000`, or `debug=true` must be rejected if those values are not part of the contract.

Allowlisting is generally safer and easier to maintain than trying to enumerate every dangerous string to block. A blacklist such as blocking only `'`, `..`, or the keyword `DROP` often misses alternative encodings, new syntax, and dangerous values not thought of in advance.

| Approach | Characteristics | Limitations |
|---|---|---|
| Allowlist | Accepts clearly defined values | Requires updating the contract when adding new features or values |
| Denylist/blacklist | Blocks certain known dangerous values | Hard to cover all variants and easily creates a false sense of security |
| Data type validation | Checks UUIDs, integers, dates/times, lengths | A valid type does not guarantee the value belongs to the allowed business set |
| Authorization | Checks whether the caller has permission to perform the action | Does not replace syntax, range, and input limit checks |

A secure API typically combines allowlisting with data types, size limits, business validation, and authorization.

## 2. Allowlisting HTTP methods

Each resource should support only the HTTP methods it genuinely needs. The same URI can represent multiple actions, and each method needs its own policy.

Example:

| Route | Supported methods | Action |
|---|---|---|
| `/api/orders/{id}` | `GET`, `HEAD` | Read order and allowed metadata |
| `/api/orders/{id}` | `PATCH` | Update allowed fields |
| `/api/orders/{id}` | `DELETE` | Cancel order under business conditions |
| `/api/orders` | `GET`, `POST` | Search or create orders |
| `/api/orders/{id}/approve` | `POST` | Execute approval command |

Do not enable `PUT`, `DELETE`, or other methods merely because the framework supports them. If an endpoint has no need for a method, do not declare the corresponding route, and ensure proxies, gateways, and backends do not implicitly map that method to another operation.

### 2.1. Handling unsupported methods

For an existing route with an unsupported method, the API typically returns `405 Method Not Allowed` and may provide an `Allow` header listing the supported methods. For a non-existent route, the response is typically `404 Not Found`. Behavior must be consistent across the API gateway, reverse proxy, and application server.

Do not automatically convert unknown methods to `GET` or `POST`. Do not use a single broad path protection rule that allows all methods on that route. Authorization configuration must evaluate both method and path.

Negative test example:

```http
TRACE /api/orders/ORD-42 HTTP/1.1
Host: api.example.test
```

Methods such as `TRACE` or `CONNECT` are usually unnecessary for business APIs. If unused, disable them at the web server, proxy, and framework levels. Also check `X-HTTP-Method-Override` or the `_method` parameter if the framework supports them. If the gateway checks `POST` while the backend switches the method to `DELETE`, policy enforcement can be bypassed.

### 2.2. Handling OPTIONS and CORS

`OPTIONS` can be used to advertise route capabilities or handle CORS preflight requests. Allowing a preflight request does not mean the caller has been granted permission to execute the method specified in `Access-Control-Request-Method`.

Example of a browser checking before sending `DELETE`:

```http
OPTIONS /api/orders/ORD-42 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization,content-type
```

After preflight, the actual `DELETE` request must still pass authentication, function authorization, object authorization, and business rules. CORS controls whether the browser allows JavaScript to read the response; it is not an API authorization mechanism.

## 3. Allowlisting paths and routes

The path determines which handler or resource the request will reach. Do not validate paths using loose string matching and assume all sub-routes are safe.

### 3.1. Declare specific routes

Prefer explicit route templates:

```text
GET    /api/orders
POST   /api/orders
GET    /api/orders/{orderId}
PATCH  /api/orders/{orderId}
POST   /api/orders/{orderId}/cancel
```

Each route must have a specific method, handler, and policy. Avoid rules like `path.startsWith("/api/order")`, because they can accidentally match `/api/orders-admin`, `/api/order-export`, or a new route with a different sensitivity level.

If prefixes must be used, ensure segment boundaries are checked. `/api/orders/` and `/api/orders-admin/` are two distinct branches. Test the actual route matcher rather than just reading the configuration.

### 3.2. Consistent path normalization

Proxy, gateway, and application layers may interpret paths differently. Variants that should be tested include:

- Repeated slashes: `/api//orders/42`.
- Dots and parent segments: `/api/orders/../admin`.
- Percent-encoded characters: `%2e`, `%2f`, `%5c`.
- Backslashes: `\`.
- Double encoding: `%252e%252e`.
- Path parameters or matrix parameters if supported by the framework: `/orders;mode=admin/42`.
- Unicode normalization and visually similar characters.
- Trailing slashes and route aliases.

For example, a gateway might inspect `/api/orders/%2e%2e/admin` before decoding, while the backend decodes and normalizes it to `/api/admin`. If the two layers disagree, the request can pass the gateway allowlist yet reach a different handler in the backend.

Define a single canonicalization rule and apply it consistently before routing and authorization. Do not decode repeatedly. For invalid or ambiguous encodings or path structures, reject the request rather than guessing intent. Also test direct requests to the backend if the backend is reachable outside the gateway.

### 3.3. Validate path variables by data type

Path variables such as `orderId`, `userId`, or `tenantId` must follow a specific format. If an ID is a UUID, parse it into a UUID and reject invalid strings. If it is a business code, restrict the charset, length, and normalization rules.

Example:

```java
@GetMapping("/api/orders/{orderId}")
public OrderView getOrder(@PathVariable UUID orderId) {
    // An invalid UUID will not be accepted as an arbitrary ID.
    return orderService.get(orderId);
}
```

Do not use client-supplied path variables as arbitrary file paths, class names, table names, or service names. If the business logic needs to select a resource type or operation, map the input value through a fixed allowlist table.

A valid path also does not prove the caller has permission to access the resource. After parsing the ID, the API must still verify tenant, owner, or access relationships.

## 4. Allowlisting query parameters

Query parameters affect search, filtering, pagination, sorting, and sometimes business behavior. Each endpoint should publish its list of parameter names, types, occurrence counts, default values, and limits.

Example search contract:

| Parameter | Required | Type / allowlist | Limits |
|---|---|---|---|
| `status` | No | `PENDING`, `PAID`, `CANCELLED`, `SHIPPED` | Single value |
| `sort` | No | `createdAt`, `totalAmount`, `orderNumber` | Single value |
| `direction` | No | `ASC`, `DESC` | Single value |
| `page` | No | Integer | 0 or greater |
| `size` | No | Integer | 1 to 100 |
| `from` | No | ISO-8601 date | Must not exceed the business time range |
| `to` | No | ISO-8601 date | Must be after or equal to `from` |

### 4.1. Reject undeclared parameters

Requests like the following must be rejected if `debug`, `includeDeleted`, or `internalTenant` are not in the contract:

```http
GET /api/orders?status=PAID&debug=true&internalTenant=tenant-999
```

Do not silently convert unknown parameters into internal options. In particular, never let clients control fields such as `tenantId`, `ownerId`, `isAdmin`, `includeDeleted`, or `bypassCache` unless the endpoint explicitly defines and controls them.

If the API needs to evolve in the future, add parameters to the contract through versioning or a documented compatibility process. Ignoring all unknown parameters can be useful for certain APIs needing forward compatibility, but ignored parameters must never affect logic in middleware or other layers.

### 4.2. Handling duplicate parameters

A query string can contain the same parameter name multiple times:

```text
?role=user&role=admin
?page=1&page=999999
?status=PAID&status=CANCELLED
```

One framework might take the first value, the last value, or return a list. If the gateway and backend choose differently, HTTP parameter pollution can occur.

For single-valued parameters, reject requests when the parameter appears more than once. For supported multi-valued parameters, clearly define the maximum number of elements, duplicate handling, and whether order is significant. Do not let different layers independently pick a value.

### 4.3. Numeric limits and pagination

Checking numeric types alone is insufficient. `size=999999999` may be a valid integer yet cause oversized queries or excessive memory consumption. Enforce min/max bounds, check for overflow, and compute offsets safely.

Example:

```java
public record OrderSearchQuery(
        OrderStatus status,
        OrderSort sort,
        SortDirection direction,
        @Min(0) int page,
        @Min(1) @Max(100) int size) {}
```

Beyond DTO validation, the endpoint must enforce limits on total page count or query time ranges if business rules require them. Do not allow `size=0`, negative numbers, or ambiguous default values that cause inconsistent behavior across layers.

### 4.4. Never use arbitrary column names or expressions for sorting

Do not concatenate the `sort` value directly into an SQL statement:

```java
// Unsafe: the client controls column names/expressions.
String sql = "SELECT * FROM orders ORDER BY " + sort;
```

Prepared statements protect parameter values, but they do not turn column names or SQL keywords into ordinary bind parameters. Map allowlisted enums or tokens to fixed columns:

```java
String orderBy = switch (sort) {
    case CREATED_AT -> "created_at";
    case TOTAL_AMOUNT -> "total_amount";
    case ORDER_NUMBER -> "order_number";
};
```

Then use prepared statements for data values. Never let clients directly send `ORDER BY`, table names, column names, operators, or SQL fragments.

## 5. Allowlisting body parameters and headers

### 5.1. Use request DTOs instead of binding directly to entities

Request bodies must have a clear schema. Include in the DTO only the fields the client is allowed to send. Do not bind JSON directly to persistence entities containing fields such as `id`, `tenantId`, `ownerId`, `role`, `status`, `createdAt`, or `approvedBy`.

Example:

```java
public record CreateOrderRequest(
        @NotBlank @Size(max = 80) String reference,
        @NotNull List<@Valid OrderLineRequest> items,
        @NotNull DeliveryMethod deliveryMethod) {}

public record OrderLineRequest(
        @NotNull UUID productId,
        @Min(1) @Max(100) int quantity) {}
```

The server determines tenant, owner, initial status, and system fields from the principal and trusted business data. The DTO only restricts which fields can be submitted; the service must still verify that the caller has permission to create the order and purchase the specified products.

### 5.2. Handling unknown fields

For JSON APIs with fixed schemas, consider rejecting undeclared fields instead of silently ignoring them. This helps catch mistaken client fields early and prevents mass assignment through future DTO changes.

Example valid JSON:

```json
{
  "reference": "WEB-2026-0042",
  "deliveryMethod": "STANDARD",
  "items": [
    {"productId": "a2d8e8e1-2c4a-4c2d-9e3a-6b1f8a7d3c90", "quantity": 2}
  ]
}
```

If the client also sends `status`, `tenantId`, or `approvedBy`, the API should reject the request per the contract. JSON deserializer configuration must be verified to ensure unknown properties are not unintentionally ignored. For endpoints with extensible schemas, define a dedicated namespace or extension object, bound its size, and prevent extensions from overwriting system fields.

### 5.3. Allowlisting necessary headers

HTTP headers are not always single-valued and may be added by proxies. The API should identify which headers are used by the application, which are managed by infrastructure, and which are untrusted.

Examples of headers an application may need:

| Header | Purpose | Controls |
|---|---|---|
| `Authorization` | Credentials | Use authentication mechanism; do not log the value |
| `Content-Type` | Body type | Accept only supported media types |
| `Accept` | Desired response type | Support only published representations |
| `Idempotency-Key` | Identify retry operations | Limit length and format |
| `If-Match` | Version/ETag precondition | Parse per HTTP syntax and verify version |
| `X-Request-Id` | Correlation ID if client-supplied | Limit length; never use as identity |

Do not trust self-asserted identity or privilege headers such as `X-User-Id`, `X-Role`, or `X-Tenant-Id` unless they are generated and protected by a trusted proxy. If a proxy injects internal headers, strip client-supplied values before injecting trusted values and restrict direct calls to the backend.

Header names are case-insensitive in HTTP, and some headers can appear multiple times. For sensitive or single-valued headers like `Authorization`, reject duplicate or ambiguous values rather than letting the proxy and application pick different ones.

## 6. Allowlisting enums and finite values

Enums are well-suited when a parameter has only a finite set of values, such as order status, sort direction, delivery method, or report type.

Example:

```java
public enum DeliveryMethod {
    STANDARD,
    EXPRESS,
    PICKUP
}
```

The API only accepts the defined values. Values such as `OVERNIGHT_ADMIN`, `FREE`, or arbitrary strings must be rejected if they are not in the enum.

### 6.1. Do not use default values to mask invalid enums

A common mistake is assigning a default value when enum parsing fails:

```java
// Avoid: an invalid value is turned into another option.
DeliveryMethod method = parse(value).orElse(DeliveryMethod.STANDARD);
```

This can cause the server to execute a different action when the client sends an invalid value. For fields with business or security impact, invalid values must be explicitly rejected.

```java
public enum DeliveryMethod {
    STANDARD("standard"),
    EXPRESS("express"),
    PICKUP("pickup");

    private final String wireValue;

    DeliveryMethod(String wireValue) {
        this.wireValue = wireValue;
    }

    public static DeliveryMethod fromWireValue(String value) {
        return Arrays.stream(values())
                .filter(item -> item.wireValue.equals(value))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException(
                        "Unsupported delivery method"));
    }
}
```

Error messages returned to the client should identify the invalid field without exposing stack traces or internal details. Internal logs can record the error code and endpoint without logging full sensitive payloads.

### 6.2. Specify casing and alias rules clearly

If the API only accepts `STANDARD`, then `standard`, `Standard`, or `STANDARD ` must be handled under a consistent rule. Whitespace trimming or case normalization may be used if explicitly documented in the contract, but avoid silently accepting multiple variants on some endpoints while handling them differently on others.

If aliases must be supported for backward compatibility, map each alias explicitly to its canonical value, document the deprecation timeline, and plan its removal. Do not use fuzzy matching or guess the closest enum.

### 6.3. Enums do not replace authorization

The value `role=ADMIN` may be a valid enum value in the system, but that does not mean every caller is allowed to assign that role. Validation only confirms that the value belongs to the defined set; authorization determines whether the actor has permission to request that change.

Similarly, `status=APPROVED` may be a valid order state, but a client must not be allowed to supply that state directly in a standard update endpoint. State transitions must go through dedicated commands, permission checks, and state transition rules.

## 7. Normalize and validate once according to the contract

Input validation should have a clear boundary. Avoid having the gateway decode once, the controller decode again, the service trim differently, and the repository perform its own type conversions.

A pipeline can consist of:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Enforce size and header limits]
    B --> C[Check method and route allowlist]
    C --> D[Normalize path using a single rule]
    D --> E[Parse query, headers, and body]
    E --> F[Validate parameter names and enums]
    F --> G[Validate types, formats, ranges, and cardinality]
    G --> H[Authentication and authorization]
    H --> I[Check business rules and state]
    I --> J[Execute business logic]
    J --> K[Response matching schema]
```

In practice, authentication can be placed earlier to avoid leaking route or validation details to unauthenticated callers. What matters is not executing side effects before completing required checks. Size and basic syntax checks must occur early enough to protect resources; permission checks must occur before accessing or modifying protected data.

### 7.1. Validate Content-Type and size

If an endpoint only accepts JSON, reject unsupported media types with `415 Unsupported Media Type`. Limit body size, array element count, object depth, and string length to prevent excessive CPU or memory consumption.

Do not rely solely on `Content-Length`: requests can be sent using streaming or chunked encoding. Limits must be enforced in the server/container and at the body reading layer. For file uploads, check actual byte size, content type by bytes, and separate storage rules.

### 7.2. Validate types and limits

Each field should have:

- Exact data type: UUID, integer, decimal, boolean, date/time, or enum.
- Minimum/maximum length.
- Valid value range.
- Cardinality: single-valued or multi-valued, maximum number of elements.
- Clear normalization rules.
- Cross-field relationships, such as `from <= to` or `quantity * unitPrice` within limits.

Do not run complex regexes on unbounded input, as this can cause Regular Expression Denial of Service (ReDoS). Enforce length limits before applying regexes, and prefer dedicated parsers for dates/times, URIs, emails, or numbers.

## 8. Validation error responses

Requests containing invalid methods, paths, parameters, or enums must receive consistent responses: typically `400 Bad Request`; `405` for unsupported methods on an existing route; `404` for non-existent routes/resources per policy; `413 Content Too Large` for bodies exceeding limits; `415 Unsupported Media Type` for unsupported content types.

Example error response using Problem Details:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-parameter",
  "title": "Invalid request parameter",
  "status": 400,
  "detail": "The value of 'direction' is not supported.",
  "errors": [
    {
      "name": "direction",
      "code": "UNSUPPORTED_ENUM_VALUE"
    }
  ]
}
```

Do not return stack traces, SQL queries, internal file paths, class names, system configuration, or lists of secret values. Non-sensitive enums can be published in API documentation so clients know how to use them.

If the caller lacks permission to access the resource, avoid returning detailed validation errors that could reveal fields or the existence of private data. Responses must align with authorization policy and resource hiding rules.

## 9. Common allowlisting mistakes

**Allowlisting only the path without checking the method.** A route may be safe for `GET` but dangerous for `DELETE` or `PATCH`. Enforce the method-and-path pair.

**Using overly broad string prefixes.** `/api/admin` may unintentionally match `/api/administrator`. Use segment-aware route matchers and test similar-looking paths.

**Gateway and backend normalizing paths differently.** Encoded slashes, dot segments, or double decoding can send requests to a different handler than the one inspected. Normalize consistently and reject ambiguous encodings.

**Ignoring unknown query parameters.** Unsupported parameters might still be consumed by middleware or another layer. Reject or isolate extensions under an explicit contract.

**Accepting duplicate parameters when layers pick different values.** This is the root of HTTP parameter pollution. Define cardinality and reject duplicates for single-valued parameters.

**Using `sort` values directly in SQL.** Column names and expressions must be mapped through a fixed allowlist; use prepared statements for data values.

**Binding JSON directly to entities.** Clients can add `role`, `tenantId`, `ownerId`, or `status`. Use field-allowlisted DTOs and reject unknown fields when appropriate.

**Invalid enums falling back to defaults.** Clients can inadvertently trigger another action. Reject values outside the supported set.

**Trusting self-asserted client headers.** `X-User-Id` or `X-Role` are not trustworthy identities. Only use internal headers generated by a trusted proxy after stripping client-sent values.

**Using validation in place of authorization.** A `tenantId` in valid UUID format can still belong to a tenant the caller has no access to. Validation must be followed by permission checks on principal and resource.

## 10. Testing allowlists

Testing should cover valid values, out-of-allowlist values, and representation variants. For each endpoint, keep the rest of the request constant and vary one component at a time to verify the exact control layer.

| Group | Test case | Expected result |
|---|---|---|
| Method | Send a supported method | Routed to the right handler and proceeds through authorization |
| Method | Send `TRACE`, `CONNECT`, or an unsupported method | Rejected; business handler does not run |
| Method | Send `POST` with a method override to `DELETE` | Rejected or handled per published policy; no bypass |
| Path | Send a valid route | Matches the right handler |
| Path | Send a similar-looking prefix or route alias | Does not accidentally match a sensitive route |
| Path | Send `%2f`, `%2e`, double encoding, or backslash | Consistently normalized or rejected |
| Query | Send declared parameters | Parsed with correct type and value |
| Query | Send an unknown parameter | Rejected per contract |
| Query | Send the same single-valued parameter multiple times | Rejected regardless of order |
| Query | Send `page=-1`, `size=1000000` | Rejected for out-of-range values |
| Query | Send `sort` containing SQL or an unknown expression | Not concatenated into SQL |
| Body | Send valid fields | Parsed and validated |
| Body | Also send `role`, `tenantId`, or `status` | Rejected or unable to modify system fields per contract |
| Enum | Send a value in the set | Parsed correctly |
| Enum | Send an unknown value, wrong case, or whitespace | Handled per published rules; does not fall back to default |
| Header | Send duplicate `Authorization` | Rejected or handled under a uniform rule |
| Header | Send spoofed `X-Role: ADMIN` or `X-User-Id` | Does not affect effective identity or permissions |
| Content | Send an unsupported media type | Returns `415` |
| Content | Send an oversized body | Returns `413` without reading the full body into memory |
| Resource | Send a valid UUID belonging to another tenant | Passes validation but rejected by authorization |

Test across multiple layers: router/framework, gateway, controller, service, and database integration. A unit test for an enum parser will not catch a gateway allowing the wrong method; a route test does not prove the backend cannot be called directly.

## 11. Maintaining allowlists across API versions

An allowlist is part of the API contract. When adding methods, routes, query parameters, or enum values, update all of the following in sync:

- API documentation and OpenAPI schema.
- Router and gateway configuration.
- Validation DTOs/parsers.
- Authorization policies.
- Client SDKs and integration examples.
- Unit tests, integration tests, and security regression tests.
- Monitoring to detect clients still sending old or unsupported values.

Do not add a new enum value merely to avoid compatibility errors if the business logic has not yet defined how to handle it. For legacy clients, aliases may be maintained during a transition period, but document the deadline, deprecation warnings, and removal plan.

Unknown enum values in responses from a downstream service must also be handled intentionally. If an API proxy forwards enums from another system, decide whether to preserve the unknown string, map it to `UNKNOWN`, or reject it; never let a default parser create new privileges or actions. Document this decision in the version contract and do not silently drop critical information.

## 12. Allowlist design checklist

Before releasing an endpoint, confirm:

- [ ] Supported HTTP methods are listed with separate permissions for each action.
- [ ] Unsupported methods are not mapped to other handlers; method overrides are disabled or strictly controlled.
- [ ] Routes are declared explicitly without relying on ambiguous prefixes.
- [ ] Gateway and backend normalize paths using the same rule without repeated decoding.
- [ ] Path variables have restricted types, charsets, and lengths.
- [ ] Query parameters have allowlisted names, types, ranges, cardinality, and duplicate rules.
- [ ] Sort/filter column names are mapped from a fixed allowlist.
- [ ] Request bodies use DTOs with allowed fields; unknown properties are handled explicitly.
- [ ] Used headers have a defined purpose; client-supplied identity headers are not trusted.
- [ ] Enums have clear value sets and case rules; unknown values do not fall back to defaults.
- [ ] Content-Type, body size, array size, string length, and JSON depth are bounded.
- [ ] Validation does not replace authorization or business rules.
- [ ] Error responses do not leak stack traces, sensitive data, or internal details.
- [ ] Tests cover valid values, out-of-allowlist values, duplicates, encodings, and bypasses.
- [ ] Allowlist changes are updated alongside API versions, documentation, and security tests.

## 13. Design principle

Define the input contract per endpoint: which methods are supported, which paths are routed, which parameters are accepted, the type and limits of each parameter, which headers are trusted, and which enums are valid. Use specific allowlists, normalize consistently, and reject ambiguous input. For structured data, use parsers and DTOs instead of string concatenation or direct entity binding.

After validation, continue checking permissions on functions, objects, and business states. A valid method, a properly formatted UUID, or an allowlisted enum does not grant access on its own. **Allowlisting narrows what the API can understand and process; authorization decides what the caller is allowed to do with that data.**

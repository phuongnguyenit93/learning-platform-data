# Methods, Routes, Parameters, Headers, and Payloads

An HTTP API can be viewed as a contract composed of multiple cooperating parts: the **method** specifies the type of operation, the **route** identifies the target resource or action, **parameters** provide data for locating or filtering, **headers** carry metadata and control information, and the **payload** carries the content sent or received. If even a single part mismatches the contract, client and server can interpret things differently even when the endpoint returns a seemingly reasonable status code.

API test design must therefore inspect the entire request and response component by component, while also verifying the relationships among them. For example, GET /orders/123 may match the route yet still be wrong if the server accepts an unsupported body, ignores permissions in Authorization, misinterprets the includeItems query parameter, or returns a payload violating the schema. Tests checking only "status is 200" miss most of the contract.

Within the scope of VALIDATION_TESTING_TEST_DESIGN, this lesson guides converting an API contract into test conditions and test cases with clear inputs, expected results, and traceability. Content focuses on methods, routes, path/query parameters, headers, payloads, responses, and their interactions; it also covers testing boundary values, validation errors, compatibility, and consumer-provider contracts.

## 1. What Makes Up an API Request?

An HTTP request typically consists of the following components:

1. **Method:** the action or semantics of the request, e.g., GET, POST, PUT, PATCH, DELETE.
2. **Route/target URI:** the resource path and associated URI components.
3. **Path parameter:** a value embedded in a route segment, e.g., /orders/{orderId}.
4. **Query parameter:** parameters after the ?, commonly used for filtering, pagination, or representation options.
5. **Header:** metadata such as Authorization, Content-Type, Accept, If-Match, Idempotency-Key.
6. **Payload/body:** uploaded data, typically JSON, form, multipart, or a byte stream.

The response also has its own contract:

- Status code.
- Response headers.
- Payload or empty body.
- Schema, data types, required fields, and nullability rules.
- Observable impacts on resource state.

Example:

~~~http
POST /v1/orders?notify=false HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-8f12

{
  "customerId": "C-100",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
~~~

In this request, the method is POST, the route is /v1/orders, the query parameter is notify, authentication and content-describing headers are sent, and the JSON payload contains the customer and line items. Tests need to determine whether each component is valid and what happens when one component is wrong.

## 2. Turning API Contracts into Test Conditions

Before writing tests, gather contract sources:

- API documentation or OpenAPI specification.
- Business rules and access permissions.
- Request/response schemas.
- Published HTTP conventions and semantics.
- Agreements between consumers and providers.
- Backward compatibility behavior and versioning policies.

Do not infer the contract solely from the current implementation. If documentation and actual behavior conflict, record the ambiguity for the API owner to decide; tests should not silently turn an implementation bug into a new rule.

### Contract Decomposition Template

| Component | Questions to answer | Example |
|---|---|---|
| Method | Which methods are permitted and what are their semantics? | POST creates an order |
| Route | Which path maps to the operation? | /v1/orders/{orderId} |
| Path parameter | Type, format, and value domain? | orderId non-empty, valid ID format |
| Query parameter | Required, default, repeatable? | page=1, size=20 |
| Header | Which headers are required, optional, or forbidden? | Authorization, Accept |
| Payload | Schema, required fields, types, limits? | items is an array with at least one element |
| Response | Which status, headers, and schema must be returned? | 201, Location, body contains id |
| Side effect | What state is created/modified? | A new order is saved |

Each rule should have an ID or source reference to link with test cases. If an operation has multiple independent conditions, split them into groups of test conditions instead of lumping all errors into one general test.

## 3. HTTP Methods and Semantics

A method is not just a string to match. It describes the operation's meaning and sets expectations regarding impact, safety (safe), and safe repeatability (idempotent).

### Common Methods

| Method | Common purpose | Safe? | Idempotent? |
|---|---|---|---|
| GET | Read resource representation | Yes | Yes |
| HEAD | Retrieve metadata like GET without returning a body | Yes | Yes |
| POST | Create a resource or perform an action per endpoint semantics | No | Not by default |
| PUT | Create/replace resource representation at a known URI | No | Yes |
| PATCH | Apply partial modifications | Not by default | Depends on patch semantics and format |
| DELETE | Delete or mark a resource as deleted | No | Yes per HTTP semantics |
| OPTIONS | Discover methods or communication capabilities | Yes | Yes |

Safe means the request is defined as read-only, requesting no changes to resource state. Idempotent means executing the same request multiple times produces an intended effect equivalent to executing it once. This does not require every response to be identical; for instance, the first DELETE may return 204 and the next 404, yet the final state remains the same per contract.

### Checking Supported Methods

For each route, determine:

- Which methods are allowed.
- What status an unsupported method returns, typically 405 Method Not Allowed.
- Whether the response includes an Allow header listing permitted methods when appropriate.
- Whether the method causes unintended side effects.
- Whether the method adheres to published safe/idempotent semantics.

For instance, if /v1/orders/123 only supports GET, a POST request to the same route must not accidentally modify the order. If the route does not exist, the response may be 404; if the route exists but the method is disallowed, it is typically 405. Tests must distinguish these two scenarios per the router and API contract.

### Checking Safety of GET and HEAD

A GET request may produce operational logs or metrics, but it must not cause business changes such as deducting stock, charging money, or transitioning order state. Tests should send the same request multiple times and verify business state remains unchanged.

For HEAD, check that status and headers correspond to GET per contract while verifying the response has no body. Do not just check that the client hides the body; inspect the actual response.

### Checking PUT and Idempotency

If PUT /profiles/42 replaces the profile representation with the sent payload, sending the same payload multiple times must leave the resource in the same state. Verify:

- The resource after the first call.
- The resource after the second call.
- Side effects such as emitting events or sending notifications per contract.

If every PUT sends an email or creates a new transaction, evaluate whether the endpoint truly adheres to published semantics or whether those effects need idempotent handling.

### Checking POST and Idempotency Keys

POST is generally not idempotent by default. If the API supports Idempotency-Key, resending the same request with the same key may have to return an equivalent result without creating duplicate resources or payments. Tests must determine:

- Is the key required?
- Is the uniqueness scope per user, endpoint, or system-wide?
- How are the same key and same payload handled?
- How are the same key and a different payload handled?
- How are expired keys or keys reused after the retention window handled?

Do not assume every POST can be safely resent. Pull rules from the specific contract.

## 4. Routes and Route Matching

Routes identify the invoked operation or resource. A route can contain static segments and path parameters.

Example:

~~~text
GET    /v1/orders
POST   /v1/orders
GET    /v1/orders/{orderId}
PATCH  /v1/orders/{orderId}
DELETE /v1/orders/{orderId}
GET    /v1/customers/{customerId}/orders
~~~

### Cases to Test

- Exact route maps to the right operation.
- Static segments are not confused with path parameters.
- Near-miss non-existent routes return appropriate results.
- Missing or extra segments are handled properly.
- Nested routes do not hijack each other's requests.
- Unsupported methods on an existing route are distinguished from non-existent routes.
- Trailing `/`, case sensitivity, and URL encoding rules are consistent.

### Route Conflict Example

Two routes:

~~~text
GET /v1/orders/search
GET /v1/orders/{orderId}
~~~

If the router treats `search` as an `orderId` value, requests to /v1/orders/search may hit the wrong operation. Tests must verify static routes resolve accurately per router configuration. Do not test only a typical ID.

### Non-Existent and Near-Match Routes

| Request | Expectation to verify |
|---|---|
| /v1/orders/123 | Detail route exists |
| /v1/orders | Collection route exists |
| /v1/order/123 | Singular/plural segment mismatch; typically does not match |
| /v1/orders/123/items/1/extra | Extra segment; must not be wrongly matched |
| /v1/orders/ | Per the API's trailing slash rule |
| /v1/orders/%31%32%33 | Per URI decoding and normalization rules |

### URL Encoding and Special Characters

Path parameters may contain characters requiring percent-encoding. Determine which formats the API accepts and at which layer the router decodes. Encoded `/` characters may be handled differently across proxies, web servers, and frameworks. Tests should include Unicode characters, spaces, `%`, `?`, and `#` if they fall within the valid ID domain.

Avoid double-decoding or normalizing differently between the gateway and application. If two layers interpret URIs differently, it can cause route mismatches or authorization checks on a different resource than the one actually accessed.

## 5. Path Parameters

A path parameter is part of the path and usually identifies a resource.

Example:

~~~text
GET /v1/orders/{orderId}
~~~

Test design questions:

- Is the path parameter required?
- Are data type and format valid?
- How are empty, oversized, or invalid-character values handled?
- What does a validly formatted but non-existent ID return?
- How is an existing ID belonging to another user handled?
- What is the behavior for a deleted or expired ID?
- Is the path parameter decoded/normalized before authorization checks?

### Equivalence Partitions for IDs

| Partition | Example | Expected outcome |
|---|---|---|
| Valid and existing ID | ORD-1001 | Return resource if caller has permission |
| Valid format but non-existent | ORD-9999 | 404 or response per policy |
| Malformed | *** | Validation error, typically 400 |
| Empty or missing segment | /v1/orders/ | Route mismatch or error per contract |
| Too long | ID exceeding limit | Controlled rejection |
| Another user's ID | Valid ID without access permission | 403 or 404 per anti-enumeration policy |

Do not conflate "not found" and "unauthorized" if security policy requires distinguishing them or intentionally concealing resource existence. Tests must follow the security contract.

## 6. Query Parameters

Query parameters typically control filtering, sorting, pagination, or representation options without changing the route.

Example:

~~~text
GET /v1/orders?status=PAID&page=2&size=20&sort=createdAt,desc
~~~

### Properties to Verify

- Exact parameter name.
- Whether required or optional.
- Default value when absent.
- Data type and valid domain.
- Rule when a parameter appears multiple times.
- Distinction between absent, empty, and populated parameters.
- Rule for combining multiple filters.
- Order and encoding of values.
- Behavior for unsupported parameters.

### Absent, Empty, and Explicit Values

These three requests can carry different meanings:

~~~text
GET /v1/orders
GET /v1/orders?status=
GET /v1/orders?status=PAID
~~~

The first request provides no filter; the second provides an empty filter; the third filters by status. The API must define how each case is handled. Do not let a framework silently coerce all of them to the same value unintentionally.

### Repeated Query Parameters

~~~text
GET /v1/orders?status=PAID&status=SHIPPED
~~~

Repeated parameters may be interpreted as a list, taking the first value, taking the last value, or rejected. Tests must specify the rule. In particular, the gateway and application must agree on interpretation to prevent differing checks across layers.

### Testing Pagination

For `page` and `size`, determine:

- Whether pages are 0-indexed or 1-indexed.
- Minimum and maximum `size`.
- Default values.
- How negative `page` or `size=0` is handled.
- Whether out-of-range pages return an empty list or an error.
- Whether results are stable across sorting and mutating data.
- Whether metadata (`total`, `page`, `size`, `next`) is consistent with the body.

Boundary values should include first page, last page, minimum size, maximum size, and one unit above maximum. If the API supports cursor pagination, test empty cursor, invalid cursor, expired cursor, and repeated cursor.

## 7. Headers and Request Metadata

Headers pass metadata and govern how the server authenticates, decodes, represents, or processes requests. Headers often apply broadly, so errors can affect many routes.

Common headers:

| Header | Purpose | Typical test conditions |
|---|---|---|
| Authorization | Authenticate or carry credentials | Missing, invalid, expired, insufficient permission |
| Content-Type | Format of uploaded payload | Correct media type, wrong type, missing header |
| Accept | Response format accepted by client | Supported JSON, unsupported type, multiple types |
| Accept-Language | Representation language if supported by API | Default, supported, unsupported language |
| If-Match | Conditional update by ETag | Matching, stale, or missing ETag per contract |
| If-None-Match | Cache validation | Matching and non-matching ETag |
| Idempotency-Key | Prevent duplicate effects on retry | New key, repeated key same payload, repeated key different payload |
| X-Correlation-ID or traceparent | Request tracing | Preserve or generate ID per policy |

Header names are case-insensitive per HTTP, though values and handling rules may be case-sensitive. Tests should verify semantics rather than requiring the server to accept only one header name casing.

### Authorization

Basic cases:

- Missing header.
- Unsupported scheme.
- Malformed token.
- Expired or revoked token.
- Valid token missing scope/role.
- Valid token with permission.
- Valid token but resource belongs to another tenant/user.

Outcomes may be 401 Unauthorized for authentication issues and 403 Forbidden for permission issues, though some APIs use 404 to avoid disclosing resource existence. Expected results must come from the published security policy.

Do not put real tokens or secrets in fixtures, logs, or test documentation. Use mock credentials or test tokens with controlled lifecycles.

### Content-Type

Content-Type describes the format of the sent body. If an endpoint accepts JSON, tests should verify:

- `application/json` is accepted.
- Unsupported media types are rejected per contract, usually 415 Unsupported Media Type.
- Missing headers are handled consistently.
- Charset is handled per rules.
- A body mismatching the media type is not accidentally parsed as another format.

### Accept

Accept indicates the response formats the client accepts. If the server cannot produce a matching representation, it may return 406 Not Acceptable. Tests must verify whether the API supports requested media types, selection precedence when multiple values exist, and wildcard handling per contract.

### Conditional and Caching Headers

With If-Match/If-None-Match, tests must verify valid, invalid, and changed ETags between read and update. This validates optimistic concurrency or cache validation. Do not just check status; verify the resource is not overwritten when the condition fails.

## 8. Request Payloads and Schemas

The payload is the primary data portion of the request. For JSON, the schema typically specifies:

- Data types of objects, arrays, strings, numbers, booleans, and null.
- Required and optional fields.
- Read-only or write-only fields.
- Value domains, lengths, patterns, and quantity limits.
- Relationships between fields.
- Rules for unknown fields.
- Versioning and schema evolution rules.

Example order creation payload:

~~~json
{
  "customerId": "C-100",
  "items": [
    {
      "sku": "SKU-01",
      "quantity": 2
    }
  ],
  "note": "Deliver during business hours"
}
~~~

### Required and Optional Fields

For each field, record:

- Is it required to be present?
- Is `null` allowed?
- Is there a default value?
- Is an empty string valid?
- Are there length limits or numeric bounds?
- Can it be omitted during updates?

"Missing field" differs from "field with value `null`" and from "empty string." For instance, when PATCHing a profile:

- Omitting `displayName`: keep current name.
- `displayName` is `null`: clear name if permitted by contract.
- `displayName` is empty string: set empty name or reject per validation.

Do not assume these three cases are equivalent.

### Data Types and Coercion

If `quantity` must be an integer, tests should verify:

- Valid integer.
- Decimal like 2.5.
- String like `"2"`.
- Boolean or object.
- Null.
- Overflowing oversized number.
- Negative, 0, and upper boundary values.

Some frameworks automatically coerce strings to numbers. Determine whether the API permits coercion; do not let implicit parser behavior become an unintended contract.

### Unknown Fields

When a payload contains fields outside the schema, the API may:

- Reject the request.
- Ignore unknown fields.
- Store extension fields if supported.

This rule affects compatibility when newer clients send additional fields. Tests must verify published behavior, especially for sensitive fields like `role`, `isAdmin`, `price`, or `ownerId` that clients must not set arbitrarily.

## 9. Nested Payloads, Collections, and Boundary Values

Complex payloads require testing both structure and content.

For an `items` array, common cases include:

- Missing array.
- Empty array.
- One element.
- Multiple elements.
- Maximum element count.
- Over limit.
- Duplicate elements.
- Element with wrong type or missing fields.
- One invalid element among valid elements.

If the contract requires all elements to be valid to accept the request, test an invalid element at the start, middle, and end to ensure validation misses none. If the API allows partial success, the response must clearly describe each successful and failed element.

### Boundary Values for Numeric Fields

Suppose `quantity` ranges from 1 to 100:

| Value | Target |
|---:|---|
| -1 | Below valid domain |
| 0 | Out-of-domain lower boundary |
| 1 | Valid lower boundary |
| 2 | Near lower boundary |
| 99 | Near upper boundary |
| 100 | Valid upper boundary |
| 101 | Above upper boundary |

For currency, avoid floating-point if the contract requires decimal precision. Verify scale, rounding, and minor units per currency.

### Boundary Values for Strings

- Empty.
- Whitespace only.
- Minimum length.
- Maximum length.
- One character or byte over maximum.
- Unicode and combining characters.
- Control characters or characters needing escaping.
- Valid and invalid patterns.

If the limit is measured in bytes, construct data whose encoded byte length hits the exact boundary. Do not use `String.length()` as the oracle for byte length.

## 10. Content Negotiation and Response Formats

APIs may support multiple media types or representation versions. Tests must verify request headers and corresponding responses.

Cases:

- `Accept: application/json` receives JSON.
- `Accept` containing multiple media types in priority order.
- `Accept: */*` per server policy.
- Unsupported media type.
- Response `Content-Type` matches the body.
- Response has no body when the contract specifies an empty body.
- HEAD returns no body.

Do not merely parse the response into an object and ignore headers. Clients may rely on `Content-Type`, `charset`, `ETag`, or cache control.

## 11. Status Codes and Response Contracts

Status codes are part of the contract, but insufficient on their own to verify a response. Tests must inspect headers, payloads, and post-request state.

Common codes:

| Status | Common meaning | What to verify |
|---|---|---|
| 200 OK | Request succeeded with representation or result | Correct body, headers, and state |
| 201 Created | New resource created | ID, Location if applicable, body, and persisted state |
| 202 Accepted | Accepted for asynchronous processing | Job ID or tracking status; do not assume completed |
| 204 No Content | Succeeded with no body | Body is truly empty |
| 400 Bad Request | Request has syntax or validation errors per contract | Appropriate error code and field details |
| 401 Unauthorized | Missing or invalid authentication info | Challenge/header if applicable, no data disclosed |
| 403 Forbidden | Insufficient permissions | No forbidden side effects |
| 404 Not Found | Route or resource not found | Not confused with method error or concealment policy |
| 405 Method Not Allowed | Method unsupported for route | Allow header when appropriate |
| 406 Not Acceptable | No representation matching Accept | Do not return wrong media type |
| 409 Conflict | State or data conflict | Conflict description and state not wrongly overwritten |
| 412 Precondition Failed | Condition such as If-Match not met | Resource not overwritten |
| 413 Content Too Large | Payload exceeds limit | Controlled rejection |
| 415 Unsupported Media Type | Media type unsupported | Do not parse wrong format |
| 422 Unprocessable Content | Syntactically valid content but semantically invalid, if API uses this code | Validation details per contract |
| 429 Too Many Requests | Rate limit exceeded | Retry-After if provided, no over-processing |
| 500 Internal Server Error | Unexpected server error | No stack trace or secrets leaked |
| 503 Service Unavailable | Service temporarily unavailable | Retry guidance and dependency state |

Using 400, 422, or another code for validation varies across APIs. Tests must take exact codes from the contract rather than applying one universal convention to all services.

### Inspecting Error Payloads

Error responses may contain:

- Stable error code.
- Message displayable or handleable by the client.
- Per-field error list.
- Correlation/trace ID.
- Retry info or when to retry.

Avoid asserting on long message strings if they can change by language or version. Prefer stable error codes and structures; test user-facing messages separately if required.

## 12. Headers and Payloads Must Be Consistent with Each Other

Some defects only surface when components combine.

Examples:

- `Content-Type: application/json` while body is XML.
- `Accept: application/xml` while server always returns JSON.
- `If-Match` header references an old ETag while body updates the new resource.
- Same `Idempotency-Key` with different payloads.
- Tenant header points to tenant A while payload contains `customerId` belonging to tenant B.
- `Authorization` has a read-only scope while method is DELETE.

Design pairwise or risk-based combination tests to verify the server validates relationships across components rather than only checking fields in isolation.

### Representative Combination Matrix

| Method | Header | Payload | Expectation to verify |
|---|---|---|---|
| GET | Valid Authorization | None | Return readable resource |
| GET | Token missing permission | None | Deny per policy, leak no data |
| POST | JSON Content-Type | Valid payload | Create resource properly |
| POST | Wrong Content-Type | Valid JSON | Reject media type |
| POST | JSON Content-Type | Schema-invalid JSON | Reject validation |
| PATCH | Matching If-Match | Valid patch | Update current version |
| PATCH | Stale If-Match | Valid patch | Reject conflict/precondition, do not overwrite |
| POST | Repeated Idempotency-Key | Same payload | Do not create duplicate effects per contract |

You do not need a Cartesian product of every factor when the count is large. Prioritize combinations posing security, data impact, compatibility, or gateway-vs-application divergence risks.

## 13. Authentication and Access Control by Route and Method

Authorization rarely applies only at a coarse API level. Permissions can depend on method, route, resource, tenant, and user state.

For example, a role might:

- Read its own orders.
- Not read others' orders.
- Edit an order while status is still DRAFT.
- Not delete a paid order.
- Have broader admin permissions yet still remain constrained by tenant policies.

### Permission Matrix

| Role | GET /orders/{id} | PATCH /orders/{id} | DELETE /orders/{id} |
|---|---|---|---|
| Order owner | Allow if order belongs to self | Allow in supported states | Per policy |
| Other user | Deny/conceal | Deny | Deny |
| Admin | Per administrative permissions | Per administrative permissions and state | Per administrative policy |
| Token missing scope | Deny | Deny | Deny |

Each cell should be populated with actual product rules. Tests should cover the same route with multiple methods and the same method across routes with differing policies.

### Verifying No Side Effects on Rejection

When a request is rejected for authentication, authorization, or validation, check:

- Resource is not modified.
- No partial transactions or records are created.
- No unintended business events are emitted.
- No notifications are sent or sensitive services called.
- Data belonging to other resources is not leaked.

Checking status 403 alone is insufficient if the system already altered state before rejecting.

## 14. API Versioning and Contract Compatibility

APIs can be versioned via path (`/v1/...`), headers, media types, or other mechanisms. Tests must verify the right version is selected and old clients are not broken outside policy.

Questions:

- Which versions are supported?
- What is the default version if the client specifies none?
- What does a non-existent version return?
- Is there a deprecation period?
- Are new fields added in a backward-compatible way?
- Do removed or re-typed fields impact existing clients?
- Does the response change semantics even when the schema is unchanged?

### Backward Compatibility

Changes are often compatible when adding optional response fields that old clients ignore. Adding a required request field, however, can break old clients. Changing numeric field units, altering status meanings, or changing processing order can also break the contract even when field names and types remain unchanged.

Contract tests should verify both structure and semantics. If a consumer relies on `totalAmount`, check currency units and rounding rules, not just the `number` type.

## 15. Contract Testing Between Consumer and Provider

Contract tests verify both sides communicate according to a shared contract. The consumer is the component sending requests or consuming responses; the provider is the component supplying the API.

A contract can include:

- Method and route.
- Request path/query/header/body.
- Response status/header/body.
- Schema and data types.
- Error and retry rules.
- Relevant security conditions.
- Committed semantics and side effects.

### Consumer-Driven Contracts

The consumer describes the interactions it needs the provider to support. The provider verifies it satisfies those expectations. This is helpful when multiple clients share an API and each depends on only a subset of the contract.

However, a consumer-driven contract should not describe only what a client happens to be doing if the API has broader mandatory rules. The provider still needs to test its public contract and business requirements.

### Provider Verification

The provider runs contract tests with sample requests and verifies real responses match expectations. Ensure underlying data and state are sufficient for stable results without depending on production environments.

### When Are Contract Tests Needed?

- Multiple consumers share one API.
- Consumers and providers release independently.
- A gateway or adapter transforms requests/responses.
- Message or API schemas are version-managed.
- API changes risk breaking existing clients.

Contract tests complement unit and integration tests; they do not replace testing business logic or full user journeys.

## 16. Testing OpenAPI or Schemas

If an API is described using OpenAPI or an equivalent schema, the specification can be used to derive test conditions and automate checks.

Items to cross-check:

- Paths and methods.
- Path/query/header parameters.
- Types, formats, `required`, `nullable`, and `default`.
- Request body media types and schemas.
- Response statuses, headers, and schemas.
- Security schemes and scopes.
- Enums, patterns, `min`/`max`, `minLength`/`maxLength`, and array limits.
- Request/response examples.

Schema validation can catch structurally invalid payloads, yet cannot verify all business rules on its own. For example, a schema allowing `quantity` from 1 to 100 does not know whether an item is out of stock.

### Avoiding Drift Between Schema and Implementation

If OpenAPI states `customerId` is required yet the server accepts it missing, determine whether the documentation or implementation is wrong. If tests are auto-generated from schemas, verify that schemas accurately reflect requirements and are versioned alongside code.

## 17. Designing Test Cases by Request Component

A practical approach is building a test condition matrix per component, then adding risky combinations.

### Method

- Valid method.
- Unsupported method.
- Wrong casing or malformed method if client sends raw requests.
- Safe methods cause no state changes.
- Idempotent methods sent repeatedly.
- Methods requiring a body when body is missing or empty.

### Route

- Exact route.
- Missing/extra segments.
- Valid and invalid path parameters.
- Static route conflicting with dynamic route.
- Trailing slash, encoding, and casing per rules.

### Parameter

- Required and optional.
- Missing, empty, null if applicable.
- Wrong type or wrong format.
- Min/max and out-of-bounds values.
- Repeated parameters.
- Defaults and multi-parameter combinations.

### Header

- Missing, valid, invalid, or expired.
- Supported and unsupported media types.
- Valid/invalid conditional headers.
- Duplicate or conflicting headers if gateways could produce them.
- Correlation and trace headers preserved or generated properly.

### Payload

- Minimal valid body.
- Missing required fields.
- Null, empty, and omitted fields.
- Wrong type, wrong format, unsupported enum.
- Boundary values, empty/single/multi-element collections.
- Unknown fields, read-only fields, or sensitive fields.
- Large, deeply nested, or malformed payloads if in scope.

### Response

- Status code.
- Headers and media type.
- Body/schema and data.
- Error code and error details.
- Side effects and resource state.

## 18. Complete Example: Order Creation API

Suppose the API has this illustrative contract:

~~~text
POST /v1/orders
Headers:
  Authorization: Bearer token
  Content-Type: application/json
  Accept: application/json
  Idempotency-Key: required

Request body:
  customerId: required string
  items: required array, at least 1 item
  items[].sku: required string
  items[].quantity: integer from 1 to 100

Success:
  201 Created
  Location: /v1/orders/{orderId}
  Response body contains orderId, status and totalAmount
~~~

This is a hypothetical contract to illustrate test design; real systems must use approved values and rules.

### Representative Test Cases

| ID | Component | Input | Expected result |
|---|---|---|---|
| ORD-API-01 | Full request | Valid method, route, headers, and body | 201, Location present, body has ID and right initial state |
| ORD-API-02 | Method | Send GET to POST-only route | 405, appropriate Allow, no order created |
| ORD-API-03 | Route | Send to wrong path /v1/order | 404 per routing contract, no order created |
| ORD-API-04 | Authorization | Missing token | 401, no order created |
| ORD-API-05 | Authorization | Valid token missing scope | 403 or published policy, no order created |
| ORD-API-06 | Content-Type | Send text/plain | 415, no order created |
| ORD-API-07 | Accept | Accept only unsupported media type | 406 if specified by contract |
| ORD-API-08 | customerId | Missing field | Validation error per contract |
| ORD-API-09 | items | Empty array | Validation error; no order created |
| ORD-API-10 | quantity | 0 | Validation error |
| ORD-API-11 | quantity | 1 | Valid if other conditions pass |
| ORD-API-12 | quantity | 100 | Valid at upper boundary |
| ORD-API-13 | quantity | 101 | Validation error |
| ORD-API-14 | Idempotency | Same key, same payload sent twice | No duplicate order; response per idempotency contract |
| ORD-API-15 | Idempotency | Same key, different payload | Reject conflict or published behavior |
| ORD-API-16 | Response | Successful order creation | Right Content-Type, valid Location, valid schema |

### Checking Side Effects

For tests rejected due to method, authentication, media type, or validation, check:

- No new order created.
- No inventory deducted.
- No payment charged.
- No order creation event emitted.
- Invalid payload not saved as a partial state.

If the API has a pre-payment reservation mechanism, expected results must accurately reflect order and rollback/reservation release policies.

## 19. Request/Response and Assertion Example

Valid request:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer test-token
Content-Type: application/json
Accept: application/json
Idempotency-Key: test-order-001

{
  "customerId": "C-100",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-9001

{
  "orderId": "ORD-9001",
  "status": "PENDING_PAYMENT",
  "totalAmount": 250000,
  "currency": "VND"
}
~~~

Assertions should check:

- Status is 201 per contract.
- Location points to a valid resource route.
- Body has non-empty `orderId` and accurate `status`.
- `totalAmount` and `currency` follow rules, not just types.
- Order can be read back via API if required by contract.
- Only one order was created for that idempotency key.

Do not hard-code IDs if server-generated. Instead, validate format, existence, and linkage between body and `Location`.

## 20. Designing Negative Tests Without Masking Causes

A request can fail on multiple components simultaneously. If method is wrong, token is missing, and body violates schema, the first response does not reveal how the server handles the remaining errors.

To verify a specific rule, keep all other components valid and vary one primary factor. Examples:

- Test wrong `Content-Type` while route, method, auth, and payload are valid.
- Test payload missing `customerId` while headers and auth are valid.
- Test token missing permissions while payload is valid.

Then add targeted combination tests to verify validation order, security, and gateway behavior.

### Identifying Validation Precedence

An API might validate in this order:

1. Routing and method.
2. Authentication.
3. Authorization.
4. Content negotiation and media type.
5. Payload parsing.
6. Schema validation.
7. Business rules.
8. State persistence and side effects.

Actual order depends on architecture. Tests should not assume order unless required by the contract, yet must verify security boundaries are enforced before sensitive effects.

## 21. Testing Repeatability, Concurrency, and Conditional Requests

APIs updating resources may need to prevent data overwrites when two clients edit concurrently.

Example:

~~~http
PATCH /v1/profiles/42 HTTP/1.1
If-Match: "version-7"
Content-Type: application/merge-patch+json

{ "displayName": "Lan" }
~~~

Tests must verify:

- Matching current ETag allows the update.
- Mismatched stale ETag rejects per contract, typically 412.
- When rejected, data is not overwritten.
- Success response returns the new ETag if supported by API.
- Two concurrent updates do not lose data outside policy.

### Idempotency and Retries

Clients may retry when disconnected after the server processed the request. If the endpoint supports idempotency, tests should simulate:

- Server processes successfully but client misses response.
- Client resends same key and payload.
- Server returns stored result or equivalent response.
- No extra side effects are created.

If the same key has a different payload, the API needs clear behavior to avoid mistakenly reusing a past result for a different operation.

## 22. Testing Duplicate Headers, Proxies, and Request Normalization

In production environments, requests may pass through CDNs, API gateways, reverse proxies, and the application. Different layers may normalize headers or URIs differently.

Scenarios to consider:

- Headers appearing multiple times.
- Comma-separated header values.
- Extra whitespace in headers.
- Invalid or overly long headers.
- Conflicting `Content-Length` and `Transfer-Encoding`.
- Proxy decoding URLs differently from the application.
- Gateway and provider handling duplicate query parameters differently.

These cases can affect security and routing. Test at a level appropriate for the architecture; do not craft non-standard requests via standard clients if the client normalizes them before sending. When needed, use raw HTTP clients or dedicated gateway tests in an isolated environment.

## 23. Traceability from API Contract to Test Cases

Each test must trace back to the operation and rule it protects.

An ID structure might include:

- `API-ORD-POST-ROUTE-01` for route/method.
- `API-ORD-AUTH-01` for authentication.
- `API-ORD-PAYLOAD-QUANTITY-BOUND-01` for payload boundary.
- `API-ORD-RESP-201-01` for response contract.
- `API-ORD-IDEMPOTENCY-01` for repeated requests.

### Sample Traceability Table

| Requirement/Contract ID | Component | Test ID | Evidence |
|---|---|---|---|
| ORD-API-METHOD-01 | Method | ORD-API-02 | Status, Allow, order state |
| ORD-API-AUTH-01 | Authorization | ORD-API-04/05 | Status and no side effects |
| ORD-API-REQ-01 | Payload schema | ORD-API-08/09/10 | Error code and state |
| ORD-API-QTY-01 | Quantity range | ORD-API-11/12/13 | Boundary values and response |
| ORD-API-RESP-01 | Response schema | ORD-API-16 | Headers, body, and Location |
| ORD-API-IDEMP-01 | Idempotency | ORD-API-14/15 | Count of resources and transactions created |

### API Test Specification Template

| Field | Information to record |
|---|---|
| Test ID | Unique identifier |
| API operation | Method and route |
| Contract reference | Operation/requirement/schema ID |
| Path parameters | Name, type, value |
| Query parameters | Name, value, default, and repeat cases |
| Headers | Values and requirement conditions |
| Payload | Body or reason for no body |
| Preconditions | User, permissions, and data state |
| Expected status | Exact HTTP code per contract |
| Expected headers | Content-Type, Location, ETag, retry metadata... |
| Expected body | Schema, values, and business rules |
| Side effects | State created/modified or required to remain unchanged |
| Evidence | Sanitized response, resource state, events, and logs |

## 24. API Coverage Matrix

For an operation, a matrix can track coverage dimensions:

| Dimension | Partitions to consider |
|---|---|
| Method | Valid method, unsupported method, safe/idempotent semantics |
| Route | Valid, invalid, missing/extra segments, dynamic/static routes |
| Path parameter | Valid, malformed, non-existent, unauthorized, boundaries |
| Query parameter | Missing, default, empty, repeated, wrong type, boundaries, combinations |
| Header | Missing, valid, invalid, expired, unsupported, conflicting |
| Payload | Minimal, full, missing field, null, wrong type, boundaries, unknown fields |
| Response | Status, headers, schema, empty body, errors, and metadata |
| Side effect | Create, update, delete, unchanged on rejection |
| Compatibility | Old/new versions, consumer contracts, schema evolution |

You do not need tests for every combination. Use equivalence partitioning, boundary value analysis, decision tables, and risk analysis to select representative cases, then add combinations that could cause security defects or data impacts.

## 25. Test Design Process for an API Operation

1. **Identify the operation.** Record method, route, and version.
2. **Read the contract.** Gather parameters, headers, payload, response, security, and side effects.
3. **Decompose each component.** Separate path/query parameters, headers, and payload fields.
4. **Determine valid domains.** Types, formats, required, nullable, defaults, enums, min/max, and size limits.
5. **Create equivalence partitions.** Valid, invalid, missing, empty, wrong type, unauthorized, and non-existent.
6. **Choose boundary values.** Min-1, min, min+1, max-1, max, max+1 or data-type equivalents.
7. **Identify relevant combinations.** Method with permissions, Content-Type with payload, If-Match with version, idempotency key with repeated requests.
8. **Define response oracle.** Status, headers, schema, data, and error codes.
9. **Verify side effects.** Check state and external effects on both success and failure.
10. **Choose test boundary.** Unit adapter, component, contract, integration, or end-to-end depending on the question.
11. **Write test cases and trace.** Link IDs to operation, schema, and business rules.
12. **Check compatibility.** Cross-check providers/consumers and supported versions.
13. **Store evidence.** Redacted requests/responses, resource state, logs, and configuration.

## 26. Common Mistakes

- **Checking only status codes.** Skipping headers, body, schema, and side effects.
- **Testing only payloads.** Skipping methods, routes, permissions, and content negotiation.
- **Confusing 404 with 405.** A non-existent route differs from an existing route with a disallowed method.
- **Not checking method semantics.** GET causing side effects or PUT not being idempotent outside the contract.
- **Assuming POST can be safely retried.** May create duplicate resources or transactions.
- **Not distinguishing path and query parameters.** Routers or clients may process them differently.
- **Ignoring repeated parameters.** Gateway and application may pick different values.
- **Confusing absent, null, and empty string.** Especially error-prone with PATCH and defaults.
- **Not testing byte encoding.** Unicode can exceed limits even when character count is unchanged.
- **Accepting off-contract coercion.** Numeric strings or decimals may be implicitly converted.
- **Mocking the whole provider and calling it a contract test.** Fails to verify the real provider.
- **Not checking side effects when requests are rejected.** Data may have been saved or money charged before the error.
- **Hard-coding server-generated IDs.** Produces brittle test expectations.
- **Not testing schema compatibility.** Small changes can break legacy consumers.
- **Logging real tokens or sensitive payloads.** Exposes secrets in test artifacts.
- **Building oversized combinations without risk focus.** Increases test count while reducing diagnosability.

## 27. Checklist Before Accepting API Tests

- Method and route match the contract.
- Unsupported methods are tested and distinguished from non-existent routes.
- Path parameters have tests for format, value domain, and access permissions.
- Query parameters have tests for missing, default, empty, repeated, and boundary values when applicable.
- Required, optional, and invalid headers are tested.
- Content-Type and Accept are verified alongside payload/response.
- Payloads are tested for required, nullable, type, format, enum, min/max, and unknown fields.
- Tests exist for empty, single-element, multi-element, and limit-sized arrays.
- Response status, headers, and schema are fully verified.
- Error responses have stable error codes and expose no sensitive data.
- Access permissions are tested by method, route, resource, and tenant.
- Rejected requests produce no forbidden side effects.
- Idempotency, conditional requests, and retries are tested if supported by the API.
- Consumer/provider contracts and versions are cross-checked.
- Tests have IDs, data, expected results, and links to contract sources.
- Requests/responses are saved as evidence without containing real secrets.

An API operation is only thoroughly tested when its method, route, parameters, headers, and payload are verified as parts of a single contract. When each part has clear valid domains, boundary values, and error behavior—and responses and side effects are verified—tests protect how consumers and providers communicate rather than merely confirming the endpoint responds.

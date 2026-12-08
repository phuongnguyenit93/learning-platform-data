# Endpoint Description

## 1. What is an Endpoint in an API DSL?

In an API system, an endpoint is an entry point that a client can call to request an operation or retrieve a resource. An endpoint is typically defined by an address, a method, input parameters, request data types, possible returned responses, and security rules.

In a DSL (*Domain-Specific Language*) for APIs, an endpoint is described using a declarative structure that is both human-readable and machine-processable. From that description, the system can generate API documentation, validate correctness, generate server routing, generate client SDKs, create mock servers, and build contract tests.

An illustrative endpoint description example:

~~~text
api "Order API" version "v1" {
    endpoint GET "/orders/{orderId}" {
        operationId: "getOrder"
        summary: "Retrieve order details"

        pathParam orderId: UUID

        response 200: Order
        response 404: ErrorResponse
    }
}
~~~

The syntax above is only an example to explain the concept; each DSL may choose its own grammar and keywords. The meaning of the model is that the endpoint has a GET method, a route containing a path parameter `orderId`, a stable operation ID, and two response contracts.

Describing an endpoint is not merely writing down a URL. It is part of the *API contract*, defining what the client is allowed to send, what the server commits to returning, which conditions produce errors, and how the two sides interact.

A well-described endpoint helps:
- Clients know how to call the API without reading the implementation.
- Servers have a clear contract to implement.
- Documentation is generated consistently.
- Breaking changes are detected before release.
- Client/server stubs are generated.
- Mocks and contract tests are created.
- Authentication, authorization, rate limits, and deprecation are managed.
- Endpoints are tracked across versions and deployment environments.

## 2. Endpoint Contract and Core Components

An endpoint contract typically consists of the following groups of information:

| Component | Role |
|---|---|
| API/service | Which API the endpoint belongs to |
| Method | Type of HTTP or RPC operation |
| Path/route | Address and routing structure |
| Operation ID | Stable identifier of the operation |
| Summary/description | Explanation of purpose and behavior |
| Parameters | Input via path, query, header, or cookie |
| Request body | Data sent by the client |
| Responses | Status codes, headers, and body returned by the server |
| Schemas | Data types of requests/responses |
| Security | Authentication and authorization requirements |
| Errors | Error codes and error structure |
| Examples | Request, response, and error examples |
| Lifecycle | Version, deprecation, and sunset policy |
| Runtime binding | Executing handler or operation |

Not every endpoint needs every component. For example, GET typically has no request body; a public endpoint may not require authentication; an endpoint returning 204 has no response body.

The DSL must distinguish required parts, optional parts, and defaults. If a field is omitted, the reader must know whether it is inferred, uses a default, or does not apply.

## 3. API Organization and Namespaces

Endpoints typically belong to an API, service, or resource group. A DSL should provide an organizational mechanism to avoid duplicate routes and operation IDs.

Example:

~~~text
api "Commerce API" {
    basePath: "/api/v1"

    resource "orders" {
        endpoint GET "/{orderId}" {
            operationId: "getOrder"
        }

        endpoint POST "/" {
            operationId: "createOrder"
        }
    }
}
~~~

Some common organizational models:
- API-level: name, version, server URL, contact, and license.
- Service-level: grouping endpoints by bounded context or service.
- Resource-level: grouping by orders, customers, payments.
- Tag-level: grouping for documentation and navigation.
- Module-level: reusing schemas, parameters, and security definitions.

### 3.1. Base path

A base path is a shared prefix for routes. If `basePath` is `/api/v1` and the endpoint path is `/orders/{orderId}`, the effective route is `/api/v1/orders/{orderId}`.

Rules for slash concatenation, trailing slash handling, and route normalization must be defined. `/api/v1` + `orders` should not yield different results depending on the implementation.

### 3.2. Server environments

An API may have multiple servers:
- Development.
- Staging.
- Production.
- Regional endpoint.
- Tenant-specific endpoint.

Server URLs may contain environment variables or placeholders. Actual credentials or secrets should not be embedded directly into server URLs in public documentation.

### 3.3. Namespaces and imports

Large DSLs can split endpoints and schemas into modules. Imports must resolve names unambiguously, detect circular dependencies, and avoid naming conflicts between two modules.

## 4. HTTP Methods and Semantics

For HTTP APIs, the method expresses the kind of operation the client is requesting.

| Method | Common meaning | Characteristics to describe |
|---|---|---|
| GET | Read a resource or representation | Safe, typically no body |
| POST | Create a resource or perform an action | May not be idempotent |
| PUT | Replace the representation at the URI | Typically idempotent |
| PATCH | Partial update | Semantics depend on patch format |
| DELETE | Delete a resource | Idempotency per contract |
| HEAD | Retrieve metadata like GET without a body | Headers match GET |
| OPTIONS | Query communication capabilities | Allow/CORS or capability metadata |

### 4.1. Safe methods

Safe methods are not designed to request changes to server business state. A GET request should not create an order or charge money simply because a client called it.

The server may write logs, cache, or update metrics when handling GET; that does not change HTTP safe semantics.

### 4.2. Idempotent methods

An idempotent operation has the same intended effect when called multiple times with the same request. PUT and DELETE are typically designed to be idempotent under HTTP semantics. POST can be made idempotent using an idempotency key.

Endpoint descriptions must state clearly whether retries are safe, especially for payments, reservations, and operations producing side effects.

### 4.3. Non-standard methods

A DSL may support custom methods or RPC actions. If so, semantics, proxy compatibility, cache behavior, and tooling support must be described. Custom methods should not be invented merely to make operation names look like business actions.

## 5. Paths and Route Templates

A path identifies the resource or operation being accessed.

Example:

~~~text
GET /customers/{customerId}/orders/{orderId}
~~~

The route template has two static segments and two path parameters.

### 5.1. Path parameters

A path parameter is part of the route and is typically required:

~~~text
endpoint GET "/orders/{orderId}" {
    pathParam orderId: UUID
}
~~~

The following must be specified:
- Parameter name matching the placeholder exactly.
- Data type.
- Format or constraints.
- Required semantics.
- Encoding and normalization.
- Behavior on invalid values.

If a route has a placeholder without a parameter declaration, the contract should report an error.

### 5.2. Route specificity and ambiguity

Two routes can overlap:

~~~text
GET /orders/{orderId}
GET /orders/search
~~~

If the router processes the parameterized route before the static route, the string `search` may be interpreted as `orderId`. The DSL or runtime needs rules to prioritize static routes, enforce explicit constraints, or detect route ambiguity at compile time.

### 5.3. Path constraints

Parameters can be constrained by type or pattern:

~~~text
pathParam orderId: UUID
pathParam year: Integer min 2000 max 2100
~~~

If using regex patterns, avoid overly expensive patterns or ones prone to denial of service. Types and constraints must be enforced consistently across the router and validation layer.

### 5.4. Trailing slash and normalization

It must be decided whether `/orders` and `/orders/` are treated as the same route or different routes. URL normalization must align with the reverse proxy, router, and API gateway.

## 6. Parameters

Parameters are inputs passed outside the request body. HTTP APIs typically have four locations:

- Path: identifying segments within the route.
- Query: filters, pagination, search, or options.
- Header: metadata, version, conditional requests, or correlation.
- Cookie: session or certain client state.

Example:

~~~text
endpoint GET "/orders/{orderId}" {
    pathParam orderId: UUID
    queryParam expand: String optional
    headerParam If-None-Match: String optional
}
~~~

### 6.1. Parameter metadata

Each parameter should describe:
- Name.
- Location.
- Data type and format.
- Required/optional.
- Default value.
- Allowed values.
- Minimum/maximum.
- Pattern.
- Description.
- Example.
- Deprecated flag.

### 6.2. Required and optional

Path parameters are typically required. Query/header parameters may be optional. The DSL must clearly define how omitting a parameter differs from passing an empty value or `null`.

### 6.3. Default value

If a parameter has a default, it must be specified whether the default is applied at the client, gateway, or server. A default in documentation does not automatically mean the server will use that value.

### 6.4. Repeated parameters

Queries may allow repetition:

~~~text
GET /orders?status=NEW&status=PAID
~~~

How collections are serialized must be defined: repeated keys, comma-separated, space-delimited, or another format. Client generators and server parsers must use the same convention.

### 6.5. Serialization and encoding

Arrays, objects, and reserved characters can be encoded in multiple ways. The endpoint DSL should support or choose clear defaults for query serialization, percent-encoding, and case sensitivity of header names.

### 6.6. Parameter validation

Validation may include:
- Required.
- Length.
- Numeric range.
- Pattern.
- Enum.
- Format.
- Cross-parameter constraints.

For example, `startDate` must be less than `endDate`. Cross-parameter constraints need clear diagnostics and error contracts.

## 7. Request Body

The request body contains data sent by the client to the server, typically used in POST, PUT, and PATCH.

Example:

~~~text
endpoint POST "/orders" {
    requestBody: CreateOrderRequest
    contentType: "application/json"
}
~~~

### 7.1. Request schema

The schema describes:
- Object fields.
- Primitive types.
- Nested objects.
- Arrays.
- Required fields.
- Nullable fields.
- Enum values.
- Format.
- Constraints.
- Default values.
- Additional properties policy.

Example:

~~~text
schema CreateOrderRequest {
    customerId: UUID required
    items: OrderItem[] required minItems 1
    note: String optional maxLength 500
}
~~~

### 7.2. Required and nullable

Required answers whether a field must appear. Nullable answers whether a field is allowed to carry a `null` value.

A field can be required yet nullable, or optional yet non-null when present. The DSL needs to express these two concepts separately.

### 7.3. Content-Type

Endpoints can accept JSON, XML, form data, multipart, or binary content. Each media type has its own schema or encoding.

Do not assume every request body is JSON if the endpoint accepts file uploads or streams.

### 7.4. Multipart and file upload

For multipart, describe:
- Part name.
- Content type.
- File size limit.
- Required/optional.
- Metadata fields.
- Number of files.
- Streaming behavior if applicable.

### 7.5. PATCH semantics

PATCH needs to specify the update format:
- JSON Merge Patch.
- JSON Patch.
- Custom partial-update schema.
- Field mask.

If not specified clearly, clients will not know what omitted, `null`, or empty fields mean.

### 7.6. Request body and idempotency

For resource-creating or side-effecting operations, an idempotency key or request token can be declared. The server must describe the uniqueness scope, retention duration, and behavior when a key is resent with a different payload.

## 8. Response Contract

An endpoint can return multiple responses depending on the outcome.

Example:

~~~text
endpoint GET "/orders/{orderId}" {
    response 200: Order
    response 304: NoBody
    response 404: ErrorResponse
    response 500: ErrorResponse
}
~~~

A response contract should describe:
- HTTP status code.
- Description.
- Response headers.
- Media type.
- Body schema.
- Example.
- Condition producing the response.
- Whether there is a body.

### 8.1. Success responses

Not every success is 200:
- 200 OK: request succeeded, may have a body.
- 201 Created: resource created; typically includes Location.
- 202 Accepted: accepted for asynchronous processing.
- 204 No Content: succeeded without a body.
- 206 Partial Content: returned a partial representation.

A DSL should support declaring specific statuses and not assume every success response shares the same schema.

### 8.2. Multiple success responses

An operation may return 200 or 206 depending on Range, 200 or 204 depending on whether a representation exists, or 202 when processed in the background. Each response needs its own condition and schema.

### 8.3. Response headers

Some headers carry meaning in the contract:
- Location.
- ETag.
- Last-Modified.
- Retry-After.
- Cache-Control.
- RateLimit headers.
- Correlation/request ID.

Data types and conditions of appearance must be described.

### 8.4. No-content response

A 204 response has no body. The contract should not attach a body schema to this status. Similarly, a HEAD response has no body even though headers may describe the representation.

### 8.5. Streaming response

An endpoint can return:
- Server-Sent Events.
- NDJSON.
- Binary stream.
- File download.
- Long-lived stream.

Media type, framing, stream termination, mid-stream errors, and cancellation semantics must be described.

## 9. Error Contract

Errors are part of the API contract. Clients need to distinguish validation errors, authentication, authorization, missing resources, conflicts, rate limits, and system errors.

An error schema can include:

~~~text
schema ApiError {
    code: String required
    message: String required
    requestId: String optional
    details: ErrorDetail[] optional
}
~~~

Example response:

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "The requested order does not exist",
  "requestId": "req-8c12"
}
~~~

### 9.1. HTTP status and error code

HTTP status expresses the outcome category at the protocol level. Error code expresses the specific cause in the domain.

For example, multiple error codes can share 409 Conflict:
- `ORDER_ALREADY_CANCELLED`.
- `INVENTORY_VERSION_CONFLICT`.
- `DUPLICATE_REQUEST`.

HTTP status should not be used as the sole error code.

### 9.2. Error catalog

A DSL can declare a shared error catalog:
- Code.
- Status.
- Message template.
- Retryable flag.
- Documentation link.
- Safe details.
- Localization key.

### 9.3. Validation errors

Validation errors should pinpoint the field/path, code, and message. For nested objects, the path might be `items[2].quantity`. Raw exceptions or stack traces should not be returned to clients.

### 9.4. Retryability

The contract can indicate whether an error is retryable. Retry policies need to consider:
- Idempotency.
- Retry-After.
- Backoff.
- Maximum attempts.
- Deadline.
- Whether side effects have already occurred.

### 9.5. Problem Details

An API can use RFC 9457 Problem Details for HTTP errors. The DSL can map error schemas to standard fields such as `type`, `title`, `status`, `detail`, and `instance`, while adding extension fields for domain error codes.

## 10. Authentication and Authorization

An endpoint may require one or more security schemes:
- API key.
- HTTP Basic.
- Bearer token.
- OAuth 2.0.
- OpenID Connect.
- Mutual TLS.
- Cookie/session authentication.

Illustrative example:

~~~text
security {
    scheme BearerAuth
    scopes: ["orders:read"]
}

endpoint GET "/orders/{orderId}" {
    security: BearerAuth
}
~~~

### 10.1. Authentication

Authentication determines who the client or principal is. The contract needs to state the scheme, credential location, and how the client supplies credentials.

Never put actual secrets into DSL source or generated documentation.

### 10.2. Authorization

Authorization determines which operations a principal is allowed to perform on which resources. Scopes, roles, or permission names can be described.

Examples:
- `orders:read`.
- `orders:write`.
- `payments:refund`.

Scopes in the contract are metadata for clients and tooling; the server must still enforce authorization at runtime.

### 10.3. Security inheritance

Security can be declared at the API level and overridden at the endpoint level. Distinguish:
- Inherit security.
- Add requirements.
- Replace requirements.
- Explicitly disable security.

If the DSL uses a list of security schemes, AND/OR semantics must be clearly defined. For example, two schemes in the same requirement may both be needed simultaneously, whereas two separate requirement objects may be alternatives.

### 10.4. Public endpoints

Public endpoints must be declared explicitly. Do not accidentally omit the security field and let different generators infer different defaults.

### 10.5. Security responses

Responses `401` and `403` should be described where appropriate. Distinguish missing or invalid credentials from a valid principal lacking permission.

## 11. Headers, Caching, and Conditional Requests

Endpoints can use headers to control caching and consistency.

### 11.1. ETag

An ETag is a validator for a representation. Clients can send `If-None-Match` to ask whether the representation has changed. If unchanged, the server can return 304.

### 11.2. Conditional update

`If-Match` can be used to prevent overwriting data that changed since the previous read. If the version does not match, the server can return `412 Precondition Failed`.

### 11.3. Cache policy

The contract can describe:
- Whether it is cacheable.
- `Cache-Control` directives.
- Shared/private cache.
- Max age.
- `Vary` headers.
- Invalidation behavior.

Responses containing sensitive data should not be declared cacheable if policy forbids it.

### 11.4. Correlation headers

Request IDs or trace contexts help link API requests with logs and distributed traces. A DSL can describe accepted or returned headers, while the runtime needs to generate and propagate values according to standards.

## 12. Pagination, Filtering, and Sorting

Collection endpoints typically need pagination to avoid returning excessive data.

### 12.1. Offset pagination

Example:

~~~text
GET /orders?offset=20&limit=10
~~~

The contract must specify:
- Default limit.
- Maximum limit.
- Offset base.
- Stable ordering.
- Behavior when offset exceeds the number of elements.

Offset pagination is simple, but can skip or duplicate items when data changes between requests.

### 12.2. Cursor pagination

Example:

~~~text
GET /orders?cursor=eyJpZCI6IjEwMCJ9&limit=20
~~~

A cursor typically represents a position within a stable ordering. The contract needs to describe whether the cursor is opaque or readable, expiration, next/previous tokens, and how invalid cursors are handled.

### 12.3. Response metadata

A paginated response may include:
- `items`.
- `nextCursor`.
- `previousCursor`.
- `hasMore`.
- `totalCount` if supported.

Do not promise `totalCount` if computing the total is too expensive or produces inconsistent results.

### 12.4. Filtering

A filter DSL can describe filter parameters and allowed operators:
- `eq`.
- `ne`.
- `gt`/`gte`.
- `lt`/`lte`.
- `in`.
- `contains`.
- `prefix`.

Fields and operators must be restricted to avoid query injection or resource-intensive queries.

### 12.5. Sorting

The sort contract needs to specify allowed sort fields, asc/desc direction, default order, and stable tie-breakers. Pagination typically requires a stable sort to avoid duplicates or missing results.

## 13. Versioning and Compatibility

APIs can change over time. Endpoint DSLs need to express versions at the API, route, header, or media-type level according to the chosen strategy.

### 13.1. Versioning strategies

Common approaches:
- URI versioning: `/api/v1/orders`.
- Header versioning.
- Media type versioning.
- Query parameter versioning.

Each approach has trade-offs regarding caching, routing, documentation, and client compatibility.

### 13.2. Backward-compatible changes

Some changes are generally lower risk:
- Adding a new endpoint.
- Adding an optional request field.
- Adding a response field if clients ignore unknown fields.
- Adding an enum value only when clients can handle unknown values.

Even seemingly compatible changes must consider client code generators and strict schema validation.

### 13.3. Breaking changes

Examples:
- Removing or renaming a field.
- Changing a field type.
- Making an optional field required.
- Changing a route or method.
- Removing a response status.
- Changing operation semantics.
- Changing security requirements.
- Changing an enum in a way old clients cannot handle.

### 13.4. Deprecation

An endpoint or field can be marked deprecated along with:
- Reason.
- Replacement.
- Deprecation date.
- Sunset date.
- Migration guide.
- Documentation link.

Deprecation does not automatically mean the endpoint has been removed. The runtime and gateway need separate policies for when service stops.

### 13.5. Compatibility checking

A contract diff tool can compare two versions and classify changes:
- Compatible.
- Potentially breaking.
- Breaking.
- Documentation-only.
- Security-impacting.

Do not compare schemas alone; route, method, status codes, security, headers, and declared semantics must also be examined.

## 14. Operation ID, Tags, and Documentation Metadata

Operation ID is the unique identifier for an operation within an API document and is often used to generate methods in SDKs.

Examples:
- `getOrder`.
- `createOrder`.
- `cancelOrder`.
- `listCustomerOrders`.

Use names that are stable and unique within the API scope. Changing an operation ID can alter public method names in generated SDKs even if the route does not change.

### 14.1. Summary and description

Summary should be short and describe the action. Description explains:
- Usage conditions.
- Business rules.
- Side effects.
- Authorization.
- Retry behavior.
- Consistency guarantees.
- Special limitations.

### 14.2. Tags

Tags group endpoints by resource or capability so documentation is easy to navigate. An endpoint can have multiple tags if appropriate.

### 14.3. External documentation

Can link to:
- Guides.
- Runbooks.
- Schema registry.
- Error catalog.
- Changelog.
- Security policy.

Links must be stable and must not point to documents accessible only to DSL authors if the API documentation is public.

## 15. Examples and Sample Payloads

Examples help clients understand how to use an endpoint and help test/mock tooling generate data.

An endpoint can have:
- Request example.
- Success response example.
- Error example.
- Parameter example.
- Per-media-type examples.

Example:

~~~http
POST /api/v1/orders
Content-Type: application/json
Authorization: Bearer <token>

{
  "customerId": "7d2a9d2a-6d18-4c11-a0c2-123456789abc",
  "items": [
    {"productId": "SKU-100", "quantity": 2}
  ]
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/ORD-204
Content-Type: application/json

{
  "id": "ORD-204",
  "status": "PENDING"
}
~~~

Examples must match the schema and contain no real credentials or personal data. Synthetic data with valid formats can be used.

### 15.1. Examples and defaults

An example illustrates a case. A default is a value applied when input is omitted according to the contract. These two concepts must not be confused.

### 15.2. Multiple examples

Multiple examples can be declared for:
- Business states.
- Errors.
- Client types.
- Payload variants.
- Boundary cases.

### 15.3. Example validation

Tooling can parse examples and validate them against schemas to detect outdated documentation.

## 16. OpenAPI and API Description Standards

OpenAPI is a widely used specification for describing HTTP APIs in a machine-readable format. An API DSL can map its endpoint model to an OpenAPI document.

Commonly mapped concepts:
- API metadata → `info`.
- Server definitions → `servers`.
- Endpoint method/path → `paths` and operations.
- Parameters → `parameters`.
- Request body → `requestBody`.
- Response contracts → `responses`.
- Data types → `components/schemas`.
- Security schemes → `components/securitySchemes`.
- Tags → `tags`.
- Examples → `examples`.
- Deprecation → `deprecated`.
- Operation ID → `operationId`.

### 16.1. A DSL can express more than OpenAPI

A DSL can contain runtime bindings, authorization policies, internal workflows, retry strategies, or data lineage that OpenAPI does not express directly. When exporting, vendor extensions or keeping metadata in a separate artifact may be needed.

### 16.2. OpenAPI does not replace implementation

OpenAPI describes the contract. It does not guarantee the server implements the contract properly. Contract tests or runtime validation are needed to detect discrepancies between the description and the implementation.

### 16.3. Import and round-trip

If the DSL imports OpenAPI, it must define which constructs are preserved, which are unsupported, and how extensions are handled. Round-trips may not be lossless if the DSL and OpenAPI differ in expressive power.

### 16.4. Schema dialect

The JSON Schema dialect or schema semantics used by the DSL must be specified. A schema keyword can carry different semantics across dialects or generators.

## 17. From Endpoint Contract to Runtime Routing

Endpoint descriptions can be used to build route tables or server stubs.

Conceptual pipeline:

~~~text
Endpoint DSL
    |
    v
Parser / Semantic Validator
    |
    v
Endpoint Model
    |
    +----> OpenAPI Generator
    |
    +----> Client SDK Generator
    |
    +----> Server Stub Generator
    |
    +----> Mock Server
    |
    v
Runtime Route Registry
    |
    v
Handler Binding
~~~

### 17.1. Route registry

A runtime route registry needs to know:
- Method.
- Normalized path.
- Path parameter matcher.
- Handler ID.
- Authentication policy.
- Request validator.
- Response serializer.
- Middleware chain.

### 17.2. Handler binding

An endpoint contract can bind to a handler:

~~~text
endpoint POST "/orders" {
    operationId: "createOrder"
    requestBody: CreateOrderRequest
    response 201: Order

    handler: OrderController.create
}
~~~

Bindings should be checked at startup or build time. If the handler does not exist, has an incompatible signature, or cannot serialize the response schema, the system should report a clear error.

### 17.3. Middleware

Endpoints can inherit or specify middleware:
- Authentication.
- Authorization.
- Validation.
- Rate limiting.
- Logging.
- Tracing.
- Transaction.
- Idempotency.
- Error mapping.

Middleware ordering can affect behavior. The DSL needs to define precedence and override behavior.

### 17.4. Contract enforcement

The runtime can validate requests and responses against the contract:
- Invalid requests return 4xx.
- Handlers returning responses that do not match the schema are detected.
- Undeclared status codes are warned or blocked according to policy.
- Required headers are checked.

Response validation can incur overhead, so policies are needed based on environment or criticality.

## 18. Validation When Describing Endpoints

Validation can take place at multiple layers.

### 18.1. Syntax validation

Checks grammar:
- Valid method.
- Valid route string.
- Syntactically valid blocks and declarations.
- Validly structured field declarations.

### 18.2. Semantic validation

Checks:
- No duplicate `operationId`.
- Path placeholders have corresponding parameters.
- Valid parameter locations.
- Request schema exists.
- No conflicting duplicate response statuses.
- Referenced schemas resolve.
- Security schemes are declared.
- No route ambiguity.
- Handler binding exists.

### 18.3. Contract validation

Checks schema and protocol:
- GET/HEAD bodies according to policy.
- 204 has no body.
- Valid status codes.
- Appropriate content types.
- Consistent required fields.
- Examples match schemas.
- Response headers have valid types.

### 18.4. Policy validation

Policies may stipulate:
- Every data-writing endpoint must require authentication.
- Public endpoints must be approved.
- Side-effecting operations require an idempotency strategy.
- Error responses must not contain stack traces.
- Production endpoints must have rate limits.
- Deprecated endpoints must have a replacement.

### 18.5. Diagnostics

Diagnostics should include:
- Stable error code.
- Severity.
- Source range.
- Endpoint/operation ID.
- Message.
- Related location.
- Suggested fix if determinable.

## 19. Security Considerations

Endpoint descriptions are where the API's attack surface is defined. A good contract helps tooling and reviewers spot risks early.

### 19.1. Input validation

Specify types, ranges, lengths, enums, and formats. Do not rely on client validation because requests can be sent directly to the server.

### 19.2. Injection

Query, path, and body data must be treated as untrusted. The DSL can describe the schema, but the implementation must use parameterized queries, safe serialization, and appropriate output encoding.

### 19.3. Mass assignment

Do not bind request objects directly onto entire domain entities if clients can send sensitive fields such as `role`, `ownerId`, or `internalStatus`. Request schemas should only expose fields clients are permitted to modify.

### 19.4. Authorization at resource level

Endpoint-level scopes may not be sufficient. The server must also check whether the principal has permission to access the specific resource ID. Token verification should not be treated as proof that a user may read every order.

### 19.5. Rate limiting and quotas

Limits can be described by:
- Client/API key.
- User.
- Tenant.
- Endpoint.
- Time window.
- Burst and sustained rate.

Responses when limits are exceeded must be defined, typically accompanied by status 429 and retry metadata.

### 19.6. Sensitive data

Schemas should mark sensitive fields so documentation, logs, tracing, and generated examples know how to redact them. Do not place real secrets or personal data in examples.

### 19.7. CORS and browser access

If an API is called from a browser, CORS must be configured at the gateway/server. CORS does not replace authentication or authorization. Contracts can record related metadata, though actual policies typically live in API gateway or server configuration.

## 20. Endpoint Observability and Operations

Endpoint contracts can supply metadata for the runtime to emit consistent telemetry.

Useful information:
- Operation ID.
- API version.
- Route template.
- Request/trace ID.
- Status code.
- Latency.
- Error category.
- Retry count.
- Consumer/client category if permitted.

Do not use raw paths containing dynamic IDs as metric labels due to high cardinality. Use route templates such as `/orders/{orderId}`.

### 20.1. Logging

Logs can record operation ID, status, duration, and correlation ID. Request/response bodies require redaction per schema and policy.

### 20.2. Metrics

Common metrics:
- Request count per operation.
- Error rate.
- Latency histogram.
- Rate-limit count.
- Validation failure count.
- Request/response size.
- Active requests.

### 20.3. Distributed tracing

An HTTP request can create a server span tagged with the operation ID and propagate trace context to downstream services. Contract metadata helps dashboards group traces by operation.

### 20.4. Health and readiness

Health endpoints typically have their own contract and security policy. Avoid returning internal details such as database credentials or stack traces in health responses.

## 21. Async Operations, Callbacks, and Webhooks

Not every endpoint returns results immediately.

### 21.1. Long-running operations

An endpoint can return 202 Accepted and an operation reference:

~~~text
POST /reports {
    response 202: OperationReference
}

GET /operations/{operationId} {
    response 200: OperationStatus
}
~~~

The contract needs to describe:
- Operation ID.
- Polling endpoint.
- Status lifecycle.
- Retry interval.
- Expiration.
- Cancellation if supported.
- Final result reference.

### 21.2. Webhooks

A webhook is a client-provided endpoint for the server to call when an event occurs. The contract needs to describe:
- Event types.
- Payload schema.
- Signature verification.
- Retry policy.
- Delivery timeout.
- Duplicate delivery semantics.
- Ordering guarantees.
- Replay protection.

### 21.3. Callback URLs

If a request allows clients to submit a callback URL, SSRF risks must be checked. The server should not arbitrarily call user-supplied URLs without an allowlist, DNS/IP validation, and egress policies.

### 21.4. Event-driven APIs

For asynchronous messaging, endpoint contracts can be extended or linked to message channels/schemas. HTTP endpoints must be distinguished from event channels so clients understand transport and delivery semantics.

## 22. Versioning Schemas and Reusable Components

Schemas are often reused across multiple endpoints. A DSL should support component reuse to avoid duplicate definitions.

Example:

~~~text
schema Address {
    line1: String required
    city: String required
    postalCode: String optional
}

schema Customer {
    id: UUID required
    address: Address optional
}
~~~

### 22.1. Reusable parameters

Shared parameters such as `pageSize`, `correlationId`, or `locale` can be defined once and referenced from multiple endpoints.

### 22.2. Reusable responses

Common error responses such as `Unauthorized`, `Forbidden`, or `InternalServerError` can be reused.

### 22.3. Schema composition

Can support:
- Reuse/reference.
- Composition such as `allOf`/`oneOf`/`anyOf`.
- Enums.
- Discriminators.
- Generic schemas if supported by the DSL.
- Bounded recursive schemas.

Composition semantics must be specified so validation and code generation remain consistent.

### 22.4. Schema evolution

When a schema is used by many endpoints, changing a single component can impact multiple operations. Tooling should show dependencies and breaking-change impact.

## 23. Code Generation and Client SDKs

Endpoint DSLs can generate client SDKs for different languages.

Generated clients can provide:
- Methods by `operationId`.
- Typed request objects.
- Typed responses/results.
- Error models.
- Authentication configuration.
- Retry behavior per contract.
- Pagination helpers.
- Async operation polling.
- Serialization and validation.

### 23.1. Naming

Operation IDs and schema names affect the public API of the SDK. Rules for camelCase/PascalCase conversion, reserved words, and collisions between operations are required.

### 23.2. Unknown enum values

Clients should have a way to handle new enum values if the server expands them. If a generator produces closed enums, a new value may cause older clients to fail during deserialization.

### 23.3. Error handling

SDKs should preserve status code, error code, request ID, and safe details. Do not collapse all errors into a single generic exception that loses essential information.

### 23.4. Generated code compatibility

SDK versions should be tied to API contract revisions. Upgrading the generator version can produce large diffs even when the contract has not changed; generator changes must be distinguished from API changes.

## 24. Documentation and API Portals

Documentation can be generated from the endpoint DSL:
- API overview.
- Endpoint list.
- Request/response schemas.
- Authentication guide.
- Error catalog.
- Examples.
- Version history.
- Deprecation notices.
- Rate limit policy.

Documentation should be generated from the same contract model as code generation to prevent drift.

### 24.1. Try-it-out

API portals may allow users to test requests. Requirements:
- Use an appropriate environment.
- Do not expose tokens.
- Warn on operations with side effects.
- Restrict permissions.
- Redact sensitive responses.
- Provide a mechanism to reset test data.

### 24.2. Documentation completeness

Policies can require public endpoints to have summaries, descriptions, examples, auth requirements, and error responses. Missing information can be a warning or release blocker depending on severity.

## 25. Common Mistakes

1. **Describing only method and path:** clients do not know the request/response contract.
2. **Lacking a stable operation ID:** generated SDKs unexpectedly rename methods.
3. **Not distinguishing required and nullable:** clients send or omit fields with incorrect semantics.
4. **Not describing parameter serialization:** query arrays/objects get encoded differently.
5. **Omitting the error contract:** clients must parse unstable messages.
6. **Using one schema for all success responses:** fails to represent 201, 202, 204, or 206 accurately.
7. **Not defining idempotency:** retries can create duplicate side effects.
8. **Security documented only in prose:** runtime fails to enforce policies.
9. **Not checking route ambiguity:** requests go to the wrong handler.
10. **Letting handlers decide the contract:** docs, clients, and servers drift apart.
11. **Not versioning schemas:** component changes break multiple endpoints.
12. **Unvalidated examples:** documentation examples do not work.
13. **Using raw URLs as metric labels:** cardinality grows uncontrollably.
14. **Leaking secrets in examples/logs:** sensitive data gets exposed.
15. **Treating OpenAPI as implementation:** contract is not enforced at runtime.
16. **Lacking a deprecation policy:** clients have no migration path.

## 26. Workflow for Designing and Implementing an Endpoint DSL

A practical workflow:

1. **Define API boundary:** service, namespace, version, and server environments.
2. **Design resources and routes:** method, path, naming, and route specificity.
3. **Define operation identity:** stable `operationId`, tags, and description.
4. **Describe parameters:** path, query, header, cookie, types, and serialization.
5. **Describe request body:** media type, schema, required/nullable, and validation.
6. **Describe responses:** status, headers, content type, body, and examples.
7. **Define error catalog:** HTTP status, domain code, retryability, and safe details.
8. **Declare security:** authentication schemes, scopes, inheritance, and public endpoints.
9. **Define behavior:** idempotency, caching, pagination, async operations, and webhook semantics.
10. **Manage versions:** compatibility, deprecation, and sunset.
11. **Resolve reusable components:** schemas, parameters, responses, and security schemes.
12. **Validate contract:** syntax, semantics, route overlap, schemas, and policies.
13. **Generate artifacts:** OpenAPI, docs, SDKs, server stubs, and mock servers.
14. **Bind runtime handlers:** routing, middleware, request validation, and response enforcement.
15. **Integrate observability:** operation IDs, logs, metrics, and traces.
16. **Test:** contract, compatibility, security, examples, and runtime conformance.
17. **Review and publish:** version contract, release notes, and migration guide.

## 27. Conclusion

Endpoint description in an API DSL is how the communication contract between client and server is declared using a structured model that can be validated and processed automatically. A complete endpoint needs to specify method, path, operation identity, parameters, request body, response statuses/schemas, error contract, security, and behaviors such as idempotency, pagination, caching, or asynchronous processing.

An endpoint DSL is valuable when the same contract model is used to generate OpenAPI, documentation, SDKs, server routing, and contract tests. This requires clear schemas and semantics, multi-layer validation, controlled versioning, runtime enforcement, and data protection. When endpoints are described consistently from design through operations, clients and servers can evolve more independently while maintaining compatibility.

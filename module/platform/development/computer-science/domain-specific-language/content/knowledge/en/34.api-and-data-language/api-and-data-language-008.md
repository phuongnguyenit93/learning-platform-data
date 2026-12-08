# Request and Response Examples in API and Data DSLs

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role of request and response examples in designing, describing, and testing API DSLs.
- Read an API contract and identify the endpoint, method, input, output, status codes, and schemas.
- Write clear, consistent, and reusable JSON request/response examples.
- Describe create, read, update, and delete data operations with concrete examples.
- Distinguish valid requests, syntactically malformed requests, wrong-type requests, and requests violating business rules.
- Design success responses, error responses, empty responses, and partial responses.
- Represent filtering, sorting, pagination, authentication, and concurrency control in API examples.
- Describe idempotency, asynchronous operations, batch requests, and streaming responses.
- Keep examples synchronized with schemas, API versions, and actual server behavior.
- Use examples as a basis for documentation, contract testing, mock servers, and client generation.

## 1. What Are Request and Response Examples?

In an API, a request is a message sent by a client to a server to ask for an operation or retrieve data. A response is a message sent back by the server describing the processing outcome, returned data, or errors that occurred.

An API DSL can declaratively describe operations, data types, parameters, constraints, and result structures. Request and response examples turn those descriptions into concrete scenarios that integrators can read, test, and cross-check.

A simple example:

**Request**

~~~http
GET /api/v1/customers/CUS-1042
Accept: application/json
Authorization: Bearer <access-token>
~~~

**Response**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "CUS-1042",
  "name": "Nguyen An",
  "email": "an@example.com",
  "active": true
}
~~~

The request indicates the client wants to read the customer with ID `CUS-1042`. The response indicates the server found the resource and returned a JSON representation.

Examples are not mere decorative illustrations. They clarify details often missed in abstract descriptions, such as field names, data types, default values, status codes, date/time formats, and error representations.

## 2. Why Do API DSLs Need Concrete Examples?

An API contract may describe a schema accurately yet remain hard to understand if readers cannot see realistic data. Request/response examples help multiple teams work against the same contract.

- **Integrators:** know which headers, query parameters, and bodies to send.
- **Server developers:** understand the inputs and outputs the implementation must conform to.
- **Client developers:** know how to parse responses and handle errors.
- **Testers:** have sample inputs and expected outcomes.
- **Operators:** understand status codes, correlation IDs, and error details.
- **DSL designers:** verify whether the declarative syntax can express real-world scenarios.

Examples also help catch contradictions. If the schema declares `quantity` as an integer but a sample response contains the string `"five"`, the contract and example are inconsistent. If an operation is documented to return `201 Created` yet the example returns `200 OK` without explanation, integrators do not know which behavior is standard.

### 2.1. Examples must reflect committed behavior

Examples should demonstrate data and behavior the API actually supports. Do not include a field only in an example without having it in the schema, or illustrate an error the server never returns per contract.

### 2.2. Examples do not replace schemas

A schema describes the valid set of values and general constraints. An example only shows one or a few concrete cases. One valid example does not prove all other cases are valid.

### 2.3. Examples are part of the communication contract

When examples appear in official documentation, users treat them as how the API operates. Therefore, examples must be versioned alongside the API and verified whenever the contract changes.

## 3. Components of a Request

An HTTP request typically includes a method, URL, headers, and optionally a body.

~~~http
POST /api/v1/orders?notifyCustomer=true HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Idempotency-Key: 8d6f0c20-2d65-4a62-8a0f-82ac7f9d6a15

{
  "customerId": "CUS-1042",
  "items": [
    {
      "productId": "PRD-100",
      "quantity": 2
    }
  ],
  "shippingAddressId": "ADDR-08"
}
~~~

### 3.1. Method

The method expresses the client's intent. Common methods:

| Method | Common purpose | Example |
|---|---|---|
| GET | Read a resource | Retrieve customer details |
| POST | Create a resource or perform an action | Create an order |
| PUT | Replace the entire resource representation | Update complete profile |
| PATCH | Partially update a resource | Change email |
| DELETE | Delete or request deletion of a resource | Delete address |

Exact semantics must be defined in the API. Do not choose methods solely from endpoint names.

### 3.2. Path parameters

Path parameters identify a resource or scope:

~~~http
GET /api/v1/orders/ORD-2048
~~~

In this example, `ORD-2048` is the order ID. Path parameters are typically required route components.

### 3.3. Query parameters

Query parameters are typically used to filter, sort, paginate, or adjust how results are returned:

~~~http
GET /api/v1/orders?status=PAID&limit=20&offset=40
~~~

Describe types, defaults, limits, and behavior when parameters repeat or are invalid.

### 3.4. Headers

Headers carry metadata about content, authentication, caching, tracing, or update preconditions:

~~~http
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
If-Match: "version-7"
X-Correlation-ID: corr-91a2
~~~

Headers should not substitute for ordinary business data when that data belongs to the resource representation.

### 3.5. Request body

The body holds data sent to the server. The API must specify accepted media types, body schemas, required and optional fields, size limits, encoding rules, and behavior when the body is empty or missing.

### 3.6. Requests without a body

GET and DELETE typically do not need a body. An API can define a body for these methods, though compatibility across proxies, clients, and intermediaries must be considered. Complex filters are sometimes better suited to dedicated query endpoints.

## 4. Components of a Response

An HTTP response typically consists of a status code, headers, and an optional body.

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/ORD-2048
ETag: "order-v1"

{
  "id": "ORD-2048",
  "status": "PENDING",
  "createdAt": "2026-11-15T10:30:00Z"
}
~~~

### 4.1. Status codes

Status codes communicate outcomes at the protocol level:

| Code | Common meaning |
|---|---|
| 200 OK | Request succeeded, may include data |
| 201 Created | New resource was created |
| 202 Accepted | Request accepted for asynchronous processing |
| 204 No Content | Succeeded without a body |
| 400 Bad Request | Request malformed or invalid at the request level |
| 401 Unauthorized | Missing or invalid authentication |
| 403 Forbidden | Authenticated, but lacking permission |
| 404 Not Found | Resource or route not found |
| 409 Conflict | Conflict with current state |
| 412 Precondition Failed | Request precondition such as `If-Match` failed |
| 422 Unprocessable Content | Readable content failed processing rules |
| 429 Too Many Requests | Rate limit exceeded |
| 500 Internal Server Error | Unexpected internal error |
| 503 Service Unavailable | Service temporarily unavailable |

Specific codes must follow operation semantics. Do not return `200` for every outcome simply because the server received the request.

### 4.2. Response headers

Useful headers include:
- `Content-Type`: response data format.
- `Location`: URI of a newly created resource.
- `ETag`: version or fingerprint of the resource representation.
- `Cache-Control`: caching policy.
- `Retry-After`: duration the client should wait before retrying.
- `X-Correlation-ID`: identifier linking requests and logs.

### 4.3. Response body

The body can contain a resource, collection, metadata, error object, or job status. The API must distinguish always-present fields, nullable fields, and potentially absent fields.

### 4.4. Responses without a body

`204 No Content` should not carry a JSON body. If clients need the updated resource, the API can return `200` with the representation or provide a GET endpoint to read it back.

## 5. Declaring Requests and Responses in an API DSL

An API DSL can declaratively represent operations, routes, request schemas, and response schemas.

Hypothetical example:

~~~text
api CustomerApi {
    basePath = "/api/v1"

    operation getCustomer {
        method = GET
        path = "/customers/{customerId}"

        pathParameter customerId: CustomerId required

        response 200: Customer
        response 404: ApiError
    }
}
~~~

A complete operation can declare an identifier, method and path, path/query/header parameters, request body, responses by status code, security requirements, and media types.

### 5.1. Separate schemas for requests and responses

Write data types do not always match read data types.

~~~text
type CreateCustomerRequest {
    name: String required
    email: EmailAddress required
    password: Secret required
}

type CustomerResponse {
    id: CustomerId
    name: String
    email: EmailAddress
    createdAt: Instant
}
~~~

A customer creation request may accept `password` or an invitation code, whereas the response never returns `password`. Separating requests and responses controls which fields clients may send and which fields the server may expose.

### 5.2. Read-only and write-only fields

A schema can mark:
- Read-only: generated or managed by the server; clients must not send it on create/update.
- Write-only: clients may send it, but the server never returns it (e.g., passwords).
- Immutable: set only at creation; cannot change via standard updates.

### 5.3. Schema composition

Shared types can be reused:

~~~text
type Address {
    line1: String required
    city: String required
    postalCode: String
    countryCode: String required
}

type CustomerResponse {
    id: CustomerId
    name: String
    address: Address
}
~~~

Composition lets operations share a single address definition instead of duplicating schemas.

## 6. Create Resource Example (Create)

Creating a resource typically uses POST to a collection endpoint.

**Request**

~~~http
POST /api/v1/customers HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "name": "Nguyen An",
  "email": "an@example.com",
  "phone": "+84901234567"
}
~~~

**Response**

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/customers/CUS-1042

{
  "id": "CUS-1042",
  "name": "Nguyen An",
  "email": "an@example.com",
  "phone": "+84901234567",
  "active": true,
  "createdAt": "2026-11-15T10:30:00Z"
}
~~~

### 6.1. Clients do not supply IDs when server-managed

If the ID is server-generated, the request should not require the client to supply an ID. The response returns the assigned ID for use in subsequent requests.

### 6.2. Default values

For example, the response has `active = true` even though the request omitted `active`. This is a server-applied default. The contract must clarify default values and when they apply.

### 6.3. Server-generated fields

`createdAt`, `updatedAt`, `version`, or audit metadata are typically server-managed. Clients should not be allowed to forge these fields in ordinary requests.

### 6.4. Creating resources with relationships

If a request supplies `customerId` or `addressId`, the API must specify that the server checks whether the referenced resource exists and whether the client is authorized to use it.

## 7. Read Resource Example (Read)

Reading a single resource typically uses GET with an ID.

**Request**

~~~http
GET /api/v1/customers/CUS-1042 HTTP/1.1
Accept: application/json
~~~

**Response**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-v3"

{
  "id": "CUS-1042",
  "name": "Nguyen An",
  "email": "an@example.com",
  "phone": "+84901234567",
  "active": true,
  "createdAt": "2026-11-15T10:30:00Z",
  "updatedAt": "2026-11-15T11:00:00Z"
}
~~~

### 7.1. Not found

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/not-found",
  "title": "Customer not found",
  "status": 404,
  "detail": "No customer exists with the supplied identifier.",
  "instance": "/api/v1/customers/CUS-9999"
}
~~~

### 7.2. Resources hidden by access policy

A system may return `404` instead of `403` to avoid disclosing the existence of a resource. This is a security decision that must be applied consistently.

### 7.3. Reading collections

~~~http
GET /api/v1/customers?active=true&limit=2 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "id": "CUS-1042",
      "name": "Nguyen An",
      "active": true
    },
    {
      "id": "CUS-1050",
      "name": "Tran Binh",
      "active": true
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "eyJpZCI6IkNVUy0xMDUwIn0"
  }
}
~~~

Collection responses typically need pagination metadata rather than returning a bare array with no continuation info.

## 8. Full and Partial Update Examples (PUT/PATCH)

PUT typically represents full replacement of a resource according to API semantics. PATCH represents partial modification.

### 8.1. PUT

**Request**

~~~http
PUT /api/v1/customers/CUS-1042 HTTP/1.1
Content-Type: application/json
If-Match: "customer-v3"

{
  "name": "Nguyen An",
  "email": "an.new@example.com",
  "phone": "+84909998877",
  "active": true
}
~~~

**Response**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-v4"

{
  "id": "CUS-1042",
  "name": "Nguyen An",
  "email": "an.new@example.com",
  "phone": "+84909998877",
  "active": true,
  "updatedAt": "2026-11-15T11:15:00Z"
}
~~~

With PUT, clarify whether fields omitted from the representation are cleared, reset to defaults, or preserved. Full replacement semantics typically require clients to send all managed fields in the representation.

### 8.2. PATCH

**Request**

~~~http
PATCH /api/v1/customers/CUS-1042 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "customer-v3"

{
  "phone": "+84909998877"
}
~~~

**Response**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-v4"

{
  "id": "CUS-1042",
  "name": "Nguyen An",
  "email": "an@example.com",
  "phone": "+84909998877",
  "active": true
}
~~~

### 8.3. Distinguishing omitted fields and setting null

In some PATCH formats:
- An omitted field means no change.
- A field with value `null` means delete or set to `null`.

Rules depend on the patch format. For instance, JSON Merge Patch and JSON Patch have different semantics, so the API must specify the exact media type.

### 8.4. Multi-operation PATCH

An API can support JSON Patch:

~~~json
[
  {
    "op": "replace",
    "path": "/phone",
    "value": "+84909998877"
  },
  {
    "op": "remove",
    "path": "/nickname"
  }
]
~~~

When using this format, specify supported operations and behavior when one operation in the list fails. Some APIs apply the entire patch transactionally, while others define different semantics.

## 9. Delete Resource Example (DELETE)

**Request**

~~~http
DELETE /api/v1/customers/CUS-1042 HTTP/1.1
If-Match: "customer-v4"
~~~

**Response**

~~~http
HTTP/1.1 204 No Content
~~~

Another API may return `200` with the deleted state or `202` if deletion is processed asynchronously.

### 9.1. Soft delete

If a resource is marked deleted rather than physically removed, the API must describe those semantics. The client may receive `204` while the resource remains in the system for auditing or recovery.

### 9.2. Repeated deletion

If the client sends a second DELETE, the API can return `404`, `204`, or another response per contract. DELETE idempotency concerns the final state, not necessarily returning identical responses every time.

### 9.3. Referential constraints

If a resource is still referenced, the server may reject with `409 Conflict`, cascade delete if specified, transition to an inactive state, or require deleting child resources first.

Error example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/resource-in-use",
  "title": "Customer is still referenced",
  "status": 409,
  "detail": "The customer has active orders and cannot be deleted."
}
~~~

## 10. Request Validation and Error Responses

A request can fail at multiple layers. Good examples show which errors are returned and what the error structure looks like.

### 10.1. JSON syntax error

~~~http
POST /api/v1/customers HTTP/1.1
Content-Type: application/json

{
  "name": "Nguyen An",
  "email":
~~~

The response can be `400 Bad Request` because the body cannot be parsed.

### 10.2. Missing required field

Request:

~~~json
{
  "name": "Nguyen An"
}
~~~

Response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "errors": [
    {
      "field": "email",
      "code": "required",
      "message": "Email is required."
    }
  ]
}
~~~

### 10.3. Wrong data type

Request:

~~~json
{
  "name": "Nguyen An",
  "age": "twenty"
}
~~~

If `age` is declared as an integer, the server can return an error identifying the field and expected type.

### 10.4. Constraint violation

Examples include malformed emails, `quantity` less than `1`, or strings exceeding length limits. Constraints should be documented in the schema and reflected in error responses.

### 10.5. Business error

A request can satisfy the schema yet be invalid for the current business state—for example, attempting to cancel a shipped order. The API can return `409 Conflict` or `422` per defined semantics.

### 10.6. A consistent error format

Problem Details is a common way to represent HTTP errors:

~~~json
{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Order cannot be submitted",
  "status": 409,
  "detail": "The order is already in a terminal state.",
  "instance": "/api/v1/orders/ORD-2048",
  "code": "ORDER_ALREADY_FINAL"
}
~~~

An API can add fields like `code`, `errors`, `traceId`, or `invalidParams`. Keep standard fields intact and define extensions clearly.

## 11. Examples by Error Category

A complete example suite should cover multiple scenarios, not just one success response.

| Scenario | Illustrative status | What to explain |
|---|---:|---|
| Unparseable JSON | 400 | Syntax location or cause |
| Missing token | 401 | How to authenticate |
| Insufficient permission | 403 | Required permissions |
| Resource not found | 404 | Non-existent resource or route |
| Data conflict | 409 | Conflict and resolution |
| Stale version | 412 | How to re-read and retry safely |
| Constraint violation | 422 | Field, code, and message |
| Too many requests | 429 | `Retry-After` or rate-limit metadata |
| Server error | 500 | Correlation ID, no stack trace leaked |
| Service unavailable | 503 | Retry policy and `Retry-After` |

Do not return internal details such as stack traces, SQL statements, secrets, or hostnames in production responses. Users need enough information to fix their request or contact support, while internal details belong in secured logs.

## 12. Filtering, Sorting, and Pagination Examples

Collection APIs typically need query parameters to select a subset of data.

**Request**

~~~http
GET /api/v1/orders?status=PAID&createdAfter=2026-11-01T00%3A00%3A00Z&sort=-createdAt,id&limit=20&cursor=eyJpZCI6Ik9SRC0xMDAifQ HTTP/1.1
Accept: application/json
~~~

**Response**

~~~json
{
  "items": [
    {
      "id": "ORD-2048",
      "status": "PAID",
      "total": 1250000,
      "createdAt": "2026-11-15T10:30:00Z"
    }
  ],
  "page": {
    "limit": 20,
    "nextCursor": "eyJpZCI6Ik9SRC0tMTAwIn0",
    "hasMore": true
  }
}
~~~

### 12.1. Filtering

Filtering must define which fields are filterable, supported operators, and value encoding. Do not allow clients to pass arbitrary field names or expressions unless the server enforces an allowlist.

### 12.2. Sorting

Sorting must specify allowed sort fields, ascending or descending direction, default order, a tie-breaker for stable results, and `null` ordering behavior.

### 12.3. Offset pagination

~~~http
GET /api/v1/orders?limit=20&offset=40
~~~

Offsets are easy to understand, but can be slow at large offsets and produce shifting results across pages when new data is inserted.

### 12.4. Cursor pagination

Cursors are typically based on values from the last record on the previous page. They can be more stable on large datasets if sort keys are suitable and indexed.

### 12.5. Page metadata

Responses should clearly indicate current limit, next cursor, whether more pages remain, and total element count if the API supports it and counting is cost-effective.

Not every API needs `totalCount`. On large datasets, exact counts can be expensive.

## 13. Authentication and Authorization Examples

Authentication establishes who the client or user is. Authorization determines which operations they are permitted to perform.

**Request**

~~~http
GET /api/v1/orders/ORD-2048 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

**Response when token is missing or invalid**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication",
  "title": "Authentication required",
  "status": 401,
  "detail": "A valid access token is required."
}
~~~

**Response when lacking permission**

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/forbidden",
  "title": "Access denied",
  "status": 403,
  "detail": "The caller cannot view this order."
}
~~~

### 13.1. Do not return secrets in response bodies

Access tokens, passwords, API keys, and secrets should not be echoed in ordinary representations.

### 13.2. Scopes and roles

An API DSL can declare per-operation security requirements:

~~~text
operation refundOrder {
    method = POST
    path = "/orders/{orderId}/refund"
    requires = [orders:write, refunds:create]
}
~~~

Request/response examples should make required permissions clear if integrators need to know them.

### 13.3. Multi-tenant

If an API serves multiple tenants, the server must determine the tenant from a trusted context. Never trust a `tenantId` in the body without verifying permissions.

## 14. Optimistic Concurrency Example with ETag

Two clients can read and update the same resource concurrently. Without version checks, the later update can overwrite the earlier update's changes.

### 14.1. Reading version

~~~http
GET /api/v1/orders/ORD-2048 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{
  "id": "ORD-2048",
  "status": "PENDING",
  "note": "Call customer"
}
~~~

### 14.2. Conditional update

~~~http
PATCH /api/v1/orders/ORD-2048 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{
  "note": "Customer confirmed"
}
~~~

If the resource is still at version 7, the server updates it and returns a new ETag.

### 14.3. Version conflict

If another client has already updated to version 8, the server can return:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/version-conflict",
  "title": "Resource has changed",
  "status": 412,
  "detail": "Reload the resource and apply the update again."
}
~~~

The client must re-read the data and decide whether to merge or ask the user to resolve it. Do not automatically retry indefinitely with the stale ETag.

## 15. Idempotency and Request Retries

Idempotency describes whether resending the same request produces additional side effects. This is critical for creating orders, processing payments, or submitting commands.

### 15.1. Idempotency key

~~~http
POST /api/v1/payments HTTP/1.1
Idempotency-Key: pay-ORD-2048-attempt-1
Content-Type: application/json

{
  "orderId": "ORD-2048",
  "amount": 1250000,
  "currency": "VND"
}
~~~

If the client does not receive a response due to a timeout, it can resend with the same key. The server recognizes this as the same logical operation and returns the stored result if the contract supports it.

### 15.2. Key scope

Specify whether keys are unique per client or per account, key retention duration, how two requests with the same key but different bodies are handled, how long old responses are replayed, and whether keys can be reused after expiration.

### 15.3. Not every request needs a key

GET typically does not need an idempotency key. POST creating resources or performing side-effecting actions may need one. The decision depends on operation semantics.

### 15.4. Replayed response example

~~~http
HTTP/1.1 201 Created
Idempotency-Replayed: true
Content-Type: application/json

{
  "paymentId": "PAY-9001",
  "status": "AUTHORIZED"
}
~~~

The replay header is just an example; the API must define how replayed responses are identified if clients need to distinguish them.

## 16. Asynchronous Requests and Responses

An operation may take longer than HTTP connection limits allow. The API can accept the request, create a job, and return processing status.

**Request**

~~~http
POST /api/v1/reports HTTP/1.1
Content-Type: application/json

{
  "reportType": "MONTHLY_SALES",
  "month": "2026-10",
  "format": "CSV"
}
~~~

**Response**

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/jobs/JOB-7201
Retry-After: 3

{
  "jobId": "JOB-7201",
  "status": "QUEUED",
  "statusUrl": "/api/v1/jobs/JOB-7201"
}
~~~

Client checks status:

~~~http
GET /api/v1/jobs/JOB-7201 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "JOB-7201",
  "status": "SUCCEEDED",
  "progress": 100,
  "resultUrl": "/api/v1/reports/RPT-2026-10"
}
~~~

### 16.1. Job states

A lifecycle may include `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`, and `EXPIRED`. State transitions must be defined. For instance, a `SUCCEEDED` job should not transition back to `RUNNING` without creating a new job or invoking a dedicated retry operation.

### 16.2. Retrieving results

The result URL may return a file, metadata, or a report resource. Result retention duration and access permissions must be specified.

### 16.3. Cancelling jobs

The API can provide:

~~~http
DELETE /api/v1/jobs/JOB-7201
~~~

The response may be `202` if the cancellation request was accepted while the task has not yet stopped completely.

## 17. Batch Requests and Responses

Batch APIs allow sending multiple operations in a single request to reduce round-trips.

**Request**

~~~http
POST /api/v1/batch HTTP/1.1
Content-Type: application/json

{
  "operations": [
    {
      "id": "op-1",
      "method": "GET",
      "path": "/customers/CUS-1042"
    },
    {
      "id": "op-2",
      "method": "GET",
      "path": "/orders/ORD-2048"
    },
    {
      "id": "op-3",
      "method": "POST",
      "path": "/notifications",
      "body": {
        "customerId": "CUS-1042",
        "template": "ORDER_UPDATE"
      }
    }
  ]
}
~~~

**Response**

~~~json
{
  "results": [
    {
      "id": "op-1",
      "status": 200,
      "body": {
        "id": "CUS-1042",
        "name": "Nguyen An"
      }
    },
    {
      "id": "op-2",
      "status": 404,
      "error": {
        "code": "ORDER_NOT_FOUND",
        "message": "Order was not found."
      }
    },
    {
      "id": "op-3",
      "status": 202,
      "body": {
        "notificationId": "NTF-301",
        "status": "QUEUED"
      }
    }
  ]
}
~~~

### 17.1. Batches are not necessarily transactional

A batch can execute each operation independently. If the second operation fails, the first operation may still succeed. Do not assume the whole batch rolls back unless the API guarantees atomic batches.

### 17.2. Correlating results

Each operation needs an ID so clients can match responses to their corresponding requests. Do not rely solely on array order if the server can process or return results out of order.

### 17.3. Batch limits

Cap operation count, total body size, processing time, and nesting depth to prevent oversized requests.

### 17.4. Dependencies between operations

Some batch APIs allow later operations to reference results of earlier operations. Execution ordering and failure handling for source operations must be specified.

## 18. Streaming Requests and Responses

For large datasets or continuous events, responses can be streamed instead of waiting for the entire result.

### 18.1. NDJSON

Each line is a JSON object:

~~~http
GET /api/v1/events/stream HTTP/1.1
Accept: application/x-ndjson
~~~

Illustrative response:

~~~text
{"id":"EVT-1","type":"ORDER_CREATED"}
{"id":"EVT-2","type":"PAYMENT_AUTHORIZED"}
{"id":"EVT-3","type":"ORDER_SHIPPED"}
~~~

### 18.2. Server-Sent Events

SSE sends events in `text/event-stream` format:

~~~text
event: progress
data: {"jobId":"JOB-7201","percent":25}

event: progress
data: {"jobId":"JOB-7201","percent":60}

event: completed
data: {"jobId":"JOB-7201","resultUrl":"/reports/RPT-2026-10"}
~~~

### 18.3. Streaming semantics

Define when the stream starts, each message's type, heartbeats, how errors are reported after headers have been sent, how clients reconnect, event IDs and resume cursors, backpressure, and buffer limits.

### 18.4. Mid-stream errors

Once response headers are sent, the server can no longer change the status code. Errors can be represented as a final event or message. Clients must be able to distinguish normal completion from a broken stream.

## 19. Content Negotiation and Serialization

APIs can support multiple representation formats.

### 19.1. Content-Type

`Content-Type` describes the format of the body being sent:

~~~http
Content-Type: application/json
~~~

### 19.2. Accept

`Accept` describes the format the client wishes to receive:

~~~http
Accept: application/json
~~~

If the server does not support the requested format, it can return `406 Not Acceptable`. If the request body uses an unsupported media type, it can return `415 Unsupported Media Type`.

### 19.3. JSON serialization

Specify whether field names use `camelCase` or `snake_case`, how enums, decimals, dates/times, `null`s, and absent fields are represented, Unicode escaping, and large numbers exceeding the precision limits of certain runtimes.

### 19.4. Decimals and currency

Monetary amounts can be represented as JSON numbers or decimal strings. Choosing between them depends on client precision and the contract. If JSON numbers are used, specify precision and rounding rules.

### 19.5. Dates and times

A timestamp with timezone can be represented as:

~~~json
{
  "createdAt": "2026-11-15T10:30:00Z"
}
~~~

A calendar date without time can be:

~~~json
{
  "birthDate": "1995-04-21"
}
~~~

Do not mix date-only with timestamps or omit timezones ambiguously.

### 19.6. Enums and unknown values

When a server adds a new enum value, older clients may not recognize it. The contract should state whether clients must accept unknown enums, fall back, or raise an error.

## 20. Null, Absent Fields, and Default Values

These three states can carry different meanings:

- Absent field: the server omits the field or the client does not request changing the field.
- Field with `null`: the value is explicitly absent/empty.
- Field with default value: the server or schema assigns a value when no input is provided.

Response example:

~~~json
{
  "id": "CUS-1042",
  "middleName": null,
  "nickname": "An"
}
~~~

If `nickname` is omitted entirely, clients should not assume it is `null` unless the contract specifies so.

### 20.1. PATCH and absent fields

In PATCH, an omitted field typically means leave unchanged. Sending `null` may mean clear the value. Illustrate this with dedicated examples.

### 20.2. Default values

Schemas can define defaults for fields at creation. Responses should reflect the actual persisted value rather than merely echoing the request body.

### 20.3. Optional and nullable are not the same

Optional means the field may not appear. Nullable means the field can carry `null`. A field can be optional without being nullable, or required yet nullable.

## 21. Empty Collection Responses and Partial Responses

### 21.1. Empty collections

When no resources match, collection APIs typically return `200` with an empty list:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "limit": 20,
    "hasMore": false
  }
}
~~~

Finding an empty collection differs from GET on a specific non-existent resource, which typically returns `404`.

### 21.2. Partial responses

An API can support field selection:

~~~http
GET /api/v1/customers/CUS-1042?fields=id,name,email
~~~

The response includes only the requested fields. The contract must specify which mandatory fields are always returned and whether clients can request disallowed fields.

### 21.3. Partial success

A batch or aggregate operation may produce partial results. Responses must clearly identify which parts succeeded, which failed, and which can be retried.

### 21.4. Do not use null to hide errors

If the server fails to fetch a field due to a downstream error, returning `null` may mislead clients into thinking the value is genuinely empty. Define partial errors or field statuses if the API supports them.

## 22. Versioning and Backward Compatibility

API contracts change over time. Examples must be tied to the appropriate version.

### 22.1. Version in path

~~~http
GET /api/v1/customers/CUS-1042
~~~

This is visible and usually straightforward to document.

### 22.2. Version in header

An API may select versions via media types or custom headers. Documentation must clearly show request headers and how the server selects the schema.

### 22.3. Compatible changes

Changes can typically remain compatible when adding optional response fields, adding new operations, adding query parameters with safe defaults, or expanding enums in ways clients tolerate.

Changes risking breaking clients:
- Removing fields.
- Renaming fields.
- Changing data types.
- Changing `null` semantics.
- Adding required fields to existing requests.
- Changing status codes or error formats clients depend on.

### 22.4. Examples must match versions

If schema v2 changes `amount` from integer to decimal string, v1 examples must not be rewritten to match the new schema. Documentation must show which version each example belongs to.

### 22.5. Deprecation

If an operation is slated for retirement, deprecation headers or metadata and migration docs can be provided. Examples should guide users toward replacement operations.

## 23. Examples in OpenAPI or API Descriptions

Many API description formats allow attaching examples to schemas, parameters, or responses.

Abbreviated OpenAPI example:

~~~yaml
paths:
  /customers:
    post:
      summary: Create a customer
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateCustomerRequest'
            example:
              name: Nguyen An
              email: an@example.com
      responses:
        '201':
          description: Customer created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/CustomerResponse'
              example:
                id: CUS-1042
                name: Nguyen An
                email: an@example.com
                active: true
        '422':
          description: Validation error
          content:
            application/problem+json:
              example:
                title: Request validation failed
                status: 422
                errors:
                  - field: email
                    code: invalid_format
~~~

This illustrates how things are organized; an internal API DSL may use different syntax. What matters is linking schemas and examples explicitly so tools can verify consistency.

### 23.1. Examples and schemas

Schemas define general constraints. Examples are sample values. Tooling can validate examples against schemas to detect stale documentation.

### 23.2. One schema, multiple examples

An operation should have multiple examples when multiple scenarios matter: minimal success, success with optional fields, invalid requests, not found, conflicts, paginated results, and async cases.

### 23.3. Named examples

Example names should describe scenarios, such as **successful-create**, **missing-email**, or **version-conflict**, so documentation is easy to navigate.

## 24. Writing Clear and Safe Examples

Good examples are realistic enough for readers to apply without disclosing real data.

### 24.1. Use synthetic data

Use synthetic names, emails, IDs, and numbers. Never copy real access tokens, customer details, account numbers, or production data.

### 24.2. Use consistent values

If the customer ID in a request is `CUS-1042`, the response and follow-up examples should use the same ID when illustrating the same flow.

### 24.3. Avoid misleading data

If a field is a UTC timestamp, include the `Z` suffix. If an amount is in VND, the contract must specify the unit or currency field.

### 24.4. Do not include real secrets

Tokens in examples should be unmistakable placeholders like `<access-token>`. Never use live tokens or keys capable of accessing systems.

### 24.5. Explain what changed

For PATCH examples, highlight which fields changed and which stayed intact. For error responses, explain what the client should do next.

### 24.6. Keep examples concise

Each example should focus on one goal. There is no need to include every field in a response if unrelated to what is being explained. A separate full example can show the complete resource.

## 25. Using Examples to Generate Mock Servers and Clients

Request/response examples can support parallel development between clients and servers.

### 25.1. Mock responses

Mock servers read the API contract and return sample responses. Frontend teams can build before the backend is finished.

### 25.2. Mocks must reflect state

If a request creates an order, a mock can generate a synthetic ID and state. However, mock behavior must remain consistent with real schemas and semantics.

### 25.3. Client generation

From schemas, tools can generate request models, response models, API clients, enums, and validation helpers. Examples show developers how to invoke operations and handle results, though they do not replace type-safe client models.

### 25.4. Contract testing

Consumer-driven contract tests confirm servers produce the responses clients depend on. Provider tests verify servers return the right statuses, headers, and schemas.

### 25.5. Example-based testing

Documentation examples can be executed as tests:
1. Send sample requests to a mock or test server.
2. Check status codes.
3. Validate responses against schemas.
4. Check important fields and values.
5. Record results to detect contract drift.

## 26. Testing Requests and Responses

API testing requires multiple layers.

### 26.1. Schema validation

Check requests and responses against schemas: required fields, data types, formats, enums, min/max, patterns, array items, and nested objects.

### 26.2. Status codes

Verify operations return the right status for each scenario, not just the body.

### 26.3. Headers

Verify `Content-Type`, `Location`, `ETag`, `Retry-After`, `Cache-Control`, and correlation IDs when required by the contract.

### 26.4. Negative tests

Send requests with missing fields, wrong types, invalid formats, oversized bodies, or invalid parameters. Verify stable error formats and no leaked internal details.

### 26.5. Authorization tests

Test missing tokens, invalid or expired tokens, valid tokens lacking scopes, accessing resources of another tenant, and differing read/write permissions.

### 26.6. Concurrency tests

Read the same `ETag` and send two updates. Confirm only the update matching the current version succeeds while the stale request receives a conflict/precondition error.

### 26.7. Idempotency tests

Send two requests with the same idempotency key. Verify duplicate transactions or resources are not created when the operation promises idempotency by key.

### 26.8. Pagination tests

Test first page, last page, invalid cursors, expired cursors, sort ties, and data changing between reads.

### 26.9. Serialization tests

Test Unicode, decimals, timestamps, `null`, absent fields, and unrecognized enums.

### 26.10. Compatibility tests

Run older clients against newer servers and vice versa within the committed compatibility scope. Verify whether adding response fields breaks older clients.

## 27. Workflow for Building an API Example Suite

A workflow can proceed as follows:

1. List operations and primary use cases.
2. Identify methods, paths, parameters, headers, and bodies.
3. Define separate request and response schemas when needed.
4. Choose status codes for each outcome.
5. Write minimal success examples.
6. Write success examples with optional fields or nested relationships.
7. Write error examples for validation, authentication, authorization, not found, and conflicts.
8. Add examples for filtering, sorting, pagination, and concurrency.
9. Add idempotency or async flows if operations have side effects or are long-running.
10. Validate all examples against schemas.
11. Run example-based and contract tests.
12. Tag examples with API versions and update alongside contract changes.

## 28. Comprehensive Example: Creating and Reading an Order

### 28.1. Creating an order

**Request**

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Idempotency-Key: order-create-2026-11-15-001

{
  "customerId": "CUS-1042",
  "items": [
    {
      "productId": "PRD-100",
      "quantity": 2
    },
    {
      "productId": "PRD-205",
      "quantity": 1
    }
  ],
  "shippingAddressId": "ADDR-08",
  "note": "Deliver after 5 PM"
}
~~~

**Response**

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/ORD-2048
ETag: "order-v1"

{
  "id": "ORD-2048",
  "customerId": "CUS-1042",
  "status": "PENDING",
  "items": [
    {
      "productId": "PRD-100",
      "quantity": 2,
      "unitPrice": "125000.00",
      "lineTotal": "250000.00"
    },
    {
      "productId": "PRD-205",
      "quantity": 1,
      "unitPrice": "300000.00",
      "lineTotal": "300000.00"
    }
  ],
  "subtotal": "550000.00",
  "currency": "VND",
  "shippingAddressId": "ADDR-08",
  "note": "Deliver after 5 PM",
  "createdAt": "2026-11-15T10:30:00Z"
}
~~~

The server returns the ID, applied prices, and totals. Clients do not decide `unitPrice` when pricing is server-managed.

### 28.2. Reading an order

**Request**

~~~http
GET /api/v1/orders/ORD-2048 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

**Response**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v1"

{
  "id": "ORD-2048",
  "customerId": "CUS-1042",
  "status": "PENDING",
  "subtotal": "550000.00",
  "currency": "VND",
  "createdAt": "2026-11-15T10:30:00Z"
}
~~~

### 28.3. Updating the note

**Request**

~~~http
PATCH /api/v1/orders/ORD-2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v1"

{
  "note": "Deliver after 6 PM"
}
~~~

**Response**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v2"

{
  "id": "ORD-2048",
  "status": "PENDING",
  "note": "Deliver after 6 PM",
  "updatedAt": "2026-11-15T10:45:00Z"
}
~~~

### 28.4. Invalid quantity error

**Request**

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "CUS-1042",
  "items": [
    {
      "productId": "PRD-100",
      "quantity": 0
    }
  ]
}
~~~

**Response**

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "minimum",
      "message": "Quantity must be at least 1."
    }
  ]
}
~~~

### 28.5. Stale version update error

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/version-conflict",
  "title": "Order has changed",
  "status": 412,
  "detail": "The supplied ETag is no longer current."
}
~~~

### 28.6. What the examples demonstrate

- POST creates a resource and returns `201` with `Location`.
- Server assigns the ID and computes prices.
- GET reads the resource by ID.
- PATCH modifies only the sent field.
- ETag protects concurrent updates.
- `422` describes validation errors by field.
- `412` informs the client to fetch the latest version.

## 29. Self-Check Exercises

### Exercise 1: Request anatomy

Write a GET request for an order with a path parameter, authorization header, and `Accept` header. Explain the role of each component.

### Exercise 2: Create response

Design a request and response for a product-creation operation. Identify client-sent fields and server-generated fields.

### Exercise 3: PUT and PATCH

A customer has `name`, `email`, and `phone`. Write a PUT example replacing the whole resource and a PATCH example changing only `phone`. Explain the meaning of omitted fields and `null` fields.

### Exercise 4: Error responses

Design a validation error response when an email format is invalid and a business error response when a delivered order cannot be cancelled.

### Exercise 5: Pagination

Write a request fetching the next page via cursor and a response containing `nextCursor` and `hasMore`. Explain why sorting needs a stable tie-breaker.

### Exercise 6: Authentication

Distinguish `401` and `403` responses with examples. State what information must not appear in error bodies.

### Exercise 7: Idempotency

A client initiates a payment and experiences a timeout. Write the retry request with the same `Idempotency-Key` and explain how the server avoids creating duplicate payments.

### Exercise 8: Async operation

Design a report-creation request, `202` response, and completed job GET response. Identify states and the result URL.

### Exercise 9: Batch API

Design a batch containing three operations where one operation fails. Explain how clients correlate each result and clarify whether the batch is atomic.

### Exercise 10: Contract testing

Choose an operation and design tests for schema, status, headers, success, validation errors, authorization, concurrency, and backward compatibility.

## Conclusion

Request and response examples turn API contracts into concrete scenarios that clients, servers, testers, and integrators can share. A complete example suite needs to show methods, paths, headers, bodies, status codes, response schemas, and key error cases. In API and data DSLs, distinguish request schemas from response schemas, clearly document `null` and absent fields, and keep examples aligned with validation, pagination, authentication, idempotency, concurrency, and versioning. When examples are validated against schemas and executed as contract tests, they become verifiable documentation, reducing misunderstandings and catching drift between API descriptions and implementations early.

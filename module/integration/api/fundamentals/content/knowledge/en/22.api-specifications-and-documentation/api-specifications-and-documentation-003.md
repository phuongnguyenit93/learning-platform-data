# Describing Paths, Operations, Parameters, Requests, and Responses with OpenAPI

## 1. From a Running API to a Readable and Verifiable Contract

In the **INTEGRATION_API_FUNDAMENTALS** module, learners build the mindset of treating an **API as a communication contract between systems**: from request–response, data, and HTTP to errors, versioning, compatibility, security, reliability, and performance. So that the contract does not live only in code or word of mouth, it must be described in a structured form.

**OpenAPI Specification (OAS)** is a standardized way to describe an HTTP API interface. An OpenAPI document tells integrators:

- Which **paths** the API exposes and which HTTP methods they use?
- What a given **operation** is meant to do, and what identifier names it?
- Where callers send **path/query/header/cookie parameters** and in what format?
- Whether a request has a **body**, which media types it accepts, and which schema it must satisfy?
- Which **HTTP statuses**, response bodies, and response headers the server may return?
- Which endpoints require authentication and how security schemes are described?
- Which schemas, parameters, and responses can be reused via **components**?

Example of an order-creation API request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: order-ORD-81-create

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

A single sentence saying "`POST /v1/orders` creates an order" is not enough. Consumers also need to know **whether `customerId` is required, the minimum `quantity`, what ID the created order receives, whether the response is `201` or `202`, where `Location` points, whether retries cause duplicates, and what format errors take**.

OpenAPI helps embed **machine-readable** answers into documentation, yet **does not guarantee the server implements them faithfully**. Specifications must connect to tests, validation, and documentation–runtime synchronization processes.

### Learning Outcomes

After completing this lesson, you will be able to:

1. Navigate the OpenAPI structure tree: `openapi`, `info`, `servers`, `paths`, `components`.
2. Describe **path templates** and operations for GET, POST, PUT, PATCH, and DELETE.
3. Define and distinguish **path/query/header/cookie parameters**.
4. Author `requestBody`, `content`, `schema`, and valid examples.
5. Document **response statuses, bodies, media types, response headers**, and Problem Details errors.
6. Reuse models/parameters/responses via `$ref` while keeping semantics clear.
7. Document **authentication, pagination, concurrency, idempotency, and async operations** in the right places.
8. Verify specifications using validators, consumer-focused reviews, and contract tests.

## 2. Structural Map of an OpenAPI Document

An OpenAPI document consists of these main blocks:

~~~mermaid
flowchart TD
    A["OpenAPI document"] --> B["openapi / info"]
    A --> C["servers"]
    A --> D["paths"]
    A --> E["components"]
    A --> F["security / tags"]
    D --> G["Path Item"]
    G --> H["GET / POST / PUT / PATCH / DELETE..."]
    H --> I["parameters"]
    H --> J["requestBody"]
    H --> K["responses"]
    E --> L["schemas"]
    E --> M["parameters / responses"]
    E --> N["securitySchemes"]
~~~

### 2.1. Minimal Document

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths: {}
~~~

This is a **structurally valid skeleton** that does not yet describe any endpoints. An integration-ready API needs far more detail.

Meaning:

- `openapi`: the **OpenAPI Specification** version this document conforms to.
- `info.title`: API name for human readers.
- `info.version`: version of the **document/API published by the author**, not the HTTP protocol version and not required to match `openapi`.
- `paths`: collection of paths and operations.

**`openapi: 3.1.0` differs from `info.version: 1.0.0`.** A v2 API description can still be authored in OpenAPI 3.1.

### 2.2. Components and the Questions They Answer

| Block | Question | Example |
| --- | --- | --- |
| `info` | What is the API, which version? | `title: Orders API` |
| `servers` | Where is the base URL? | `https://api.example.com` |
| `paths` | Which resources and URI templates exist? | `/v1/orders/{orderId}` |
| Operation | Which method, what purpose? | `get:`, `post:` |
| `parameters` | Are values in URI/query/header/cookie? | `orderId`, `limit` |
| `requestBody` | What structure does the body have? | JSON for creating an order |
| `responses` | Which status/headers/body are returned? | `200`, `201`, `400`, `404` |
| `components.schemas` | Which models are reused? | `Order`, `CreateOrderRequest` |
| `components.securitySchemes` | Which authentication mechanisms apply? | HTTP bearer |
| `security` | Which auth mechanism does an operation require? | `bearerAuth: []` |

OpenAPI is an **interface description**, not a configuration file that auto-creates databases, deploys API gateways, or enforces real permissions.

### 2.3. Using OpenAPI 3.1 as the Example Baseline

This lesson uses **OpenAPI 3.1.x** to model schemas under modern JSON Schema semantics, especially when `null` values are needed:

~~~yaml
deliveryNote:
  type: [string, "null"]
~~~

If your team uses OpenAPI 3.0.x, nullable representation and several schema rules differ; adapt to your real **OAS version and toolchain** instead of copying YAML blindly.

## 3. Declaring API Info and Base Servers

### 3.1. `info` for Integrators

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: >
    HTTP API for creating, retrieving, and updating orders.
    Write operations must follow the authorization and
    concurrency/idempotency rules documented per operation.
  contact:
    name: API Integration Team
    url: https://developer.example.com/support
  license:
    name: Example Documentation License
    url: https://developer.example.com/license
servers:
  - url: https://api.example.com
    description: Production API
  - url: https://sandbox-api.example.com
    description: Sandbox API
paths: {}
~~~

Domains using `example.com` here are **illustrative addresses**, not active endpoints.

### 3.2. How Server URLs and Paths Combine

Given:

~~~yaml
servers:
  - url: https://api.example.com
paths:
  /v1/orders:
    get:
      responses:
        '200':
          description: Collection returned
~~~

The target URI is:

~~~text
https://api.example.com/v1/orders
~~~

Do not put full domains inside `paths` keys like:

~~~yaml
paths:
  https://api.example.com/v1/orders:  # Not standard OpenAPI structure
~~~

`paths` holds **paths relative to the server URL**, starting with `/`. Server URLs may include a base path; verify concatenation to avoid `/v1/v1/...` or missing slashes.

### 3.3. Servers at Multiple Levels

OpenAPI allows `servers` declarations at document, path, and operation levels. This helps when a specific operation uses a different host, though:

- Avoid mixing unrelated API domains into one unreadable document.
- When generating code, verify tooling fully supports operation-level servers.
- Ensure published URLs match the right environments and never expose private internal hosts not meant for consumers.

Normally, start from **one clear base server** and override only when necessary.

## 4. `paths` and URI Templates: Targeting the Right Resource

### 4.1. What Is a Path Item?

In OpenAPI, a key like `/v1/orders/{orderId}` is a **path template**. The object beneath it is a **Path Item**, containing operations and shared parameters.

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      summary: Get an order
      responses:
        '200':
          description: Order found
        '404':
          description: Order not found
    delete:
      summary: Delete an order when permitted
      responses:
        '204':
          description: Order deleted or no longer linked
~~~

This snippet shows the shape of a Path Item; it is **incomplete** because the `{orderId}` template variable must have a matching `in: path` parameter with `required: true`.

### 4.2. Path Templates Cover the Path Portion Only

Valid and common:

~~~text
/v1/orders
/v1/orders/{orderId}
/v1/orders/{orderId}/items
/v1/orders/{orderId}/items/{itemId}
~~~

Never put query strings inside `paths` keys:

~~~yaml
paths:
  /v1/orders?status=paid:  # Wrong approach: query params belong in parameters
~~~

Instead, use:

~~~yaml
paths:
  /v1/orders:
    get:
      parameters:
        - name: status
          in: query
          schema:
            type: string
      responses:
        '200':
          description: Matching orders returned
~~~

### 4.3. Path Templates Must Map to Parameters

~~~yaml
paths:
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        description: Stable identifier of the order
        schema:
          type: string
          minLength: 1
    get:
      responses:
        '200':
          description: Order found
~~~

Curly braces in path templates are not code. They mark **path variables** to be substituted with real values when calling the API.

### 4.4. Parameter Names Must Match Exactly

If the URI is:

~~~text
/v1/orders/{orderId}
~~~

you must declare `name: orderId`, not `orderID` or `id`.

For `in: path`:

- `required` **must be `true`**.
- Values must be properly serialized/percent-encoded when building URIs.
- Never infer caller authorization from URL text alone.
- If identifiers allow special characters, specify allowed formats and encoding policies.

### 4.5. Multiple Path Templates Can Be Ambiguous

Example:

~~~text
/v1/orders/{orderId}
/v1/orders/me
~~~

A literal path like `/v1/orders/me` must be distinguishable from the `{orderId}` placeholder. OpenAPI matching favors concrete literal paths, yet **the live API gateway/framework must still route them properly**.

Avoid templates that share the same shape:

~~~text
/v1/orders/{orderId}
/v1/orders/{id}
~~~

since they cannot be unambiguously distinguished from the URL alone.

## 5. Operations: HTTP Methods Bound to a Path Item

Within a Path Item, each method property such as `get`, `post`, `put`, `patch`, or `delete` defines a specific **operation**.

### 5.1. Same Path, Multiple Operations

~~~yaml
paths:
  /v1/orders:
    get:
      summary: List orders
      operationId: listOrders
      responses:
        '200':
          description: Collection returned
    post:
      summary: Create a new order
      operationId: createOrder
      responses:
        '201':
          description: Order created
~~~

GET and POST **share a path, not semantics**:

- GET `/v1/orders`: reads a list according to filtering/pagination rules.
- POST `/v1/orders`: requests creating a new order.

Do not lump every HTTP method into one vague "`/orders` endpoint" description while ignoring **operation semantics**.

### 5.2. Methods and Request Bodies

| Method | Typical intent | Where primary data usually lives |
| --- | --- | --- |
| GET | Read collection/resource | Path/query, request headers |
| HEAD | Read response metadata | Path/query, request headers |
| POST | Create resource or send command | Usually `requestBody` |
| PUT | Set/replace state at URI | Usually `requestBody` |
| PATCH | Partial update per patch format | Usually `requestBody` |
| DELETE | Remove link/resource per API semantics | Path/headers; avoid assuming body |

For GET/HEAD/DELETE, **do not design request bodies to pass filters or business commands assuming all clients and proxies support them**. HTTP and OpenAPI impose constraints and semantics around bodies on certain methods; standard integration APIs should use path/query for GET and explicit POST operations for commands needing a body.

### 5.3. Describe Behavior Instead of Restating the Method Name

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      summary: Retrieve an order
      description: >
        Returns the order visible to the authenticated caller.
        The caller must be authorized for this order and tenant.
      responses:
        '200':
          description: Order representation returned
        '404':
          description: Order not found or not visible
~~~

`summary` helps readers scan quickly. `description` explains conditions and meanings that an HTTP method alone cannot convey.

## 6. `operationId`, `summary`, `description`, and `tags`

### 6.1. `operationId` Uniquely Identifies an Operation in the Document

~~~yaml
get:
  operationId: getOrder
  summary: Get order by ID
  description: Returns one order if the caller is authorized to read it.
  tags:
    - Orders
  responses:
    '200':
      description: Order returned
~~~

`operationId` is commonly used to:

- Generate function/method names in SDKs.
- Locate operations in documentation.
- Link contract tests and code.
- Compare changes across specification versions.

It must be **unique across the entire OpenAPI document**. Avoid:

~~~text
GET /v1/orders      -> operationId: orders
POST /v1/orders     -> operationId: orders
~~~

Because code generators or tools may produce colliding function names.

### 6.2. Renaming `operationId` Can Affect SDKs

If the server keeps the same HTTP URI and method yet renames `operationId: getOrder` to `findOrderById`, hand-written HTTP callers are unaffected. However, consumers **regenerating SDKs from OpenAPI** face public method renames.

Treat `operationId` as part of the **tooling contract** whenever customers rely on generated clients.

### 6.3. `tags` Group Operations for Discovery

~~~yaml
tags:
  - name: Orders
    description: Order creation and retrieval
  - name: Order Operations
    description: Long-running order workflow operations
paths:
  /v1/orders:
    get:
      tags: [Orders]
      operationId: listOrders
      responses:
        '200':
          description: OK
~~~

Tags serve **documentation and tooling organization** and do not represent authorization scopes.

## 7. Parameters: Four Declared Locations

The OpenAPI `Parameter Object` centers on two fields:

~~~yaml
name: limit
in: query
~~~

`in` specifies the **location**:

| `in` | Location in HTTP request | Example |
| --- | --- | --- |
| `path` | URI path template | `/orders/{orderId}` |
| `query` | Query string | `?limit=20` |
| `header` | HTTP request header | `If-Match: "order-v8"` |
| `cookie` | Request cookie | `session=...` |

### 7.1. Parameters Are Not the Request Body

Wrong approach:

~~~yaml
parameters:
  - name: customerId
    in: body
~~~

OpenAPI 3.x **has no `in: body`** in Parameter Object. JSON bodies must be modeled using `requestBody.content`.

### 7.2. `required` and Location

- Path parameters: `required: true` is mandatory.
- Query/header/cookie parameters: `required` defaults to `false` if omitted.
- If a critical query parameter is genuinely mandatory, set `required: true`.
- If the server applies a default when omitted, document **runtime behavior** explicitly, not just the schema annotation.

### 7.3. Parameter `schema` vs Parameter `content`

A Parameter Object may use either `schema` or `content` to describe its value under OAS rules; **never use both simultaneously on the same parameter**.

For most IDs, limits, status filters, or `If-Match`, `schema` is the clearest and most tool-compatible option.

### 7.4. Placing Parameters at Path Item vs Operation Level

When two operations share `{orderId}`:

~~~yaml
paths:
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      responses:
        '200':
          description: Found
    patch:
      responses:
        '200':
          description: Updated
~~~

Path-level parameters apply to all operations under that Path Item. Operation-level parameters can **override** a path-level parameter with the same `(name, in)` pair, though they cannot "remove" a declared path-level parameter.

Never duplicate `(name, in)` pairs in the same parameter list to avoid tooling ambiguity.

## 8. Path Parameters: Clear IDs, Mandatory, and Not Proof of Access

### 8.1. Complete Example

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          description: Opaque order identifier, not a user name
          schema:
            type: string
            minLength: 1
            maxLength: 128
          example: ORD-81
      responses:
        '200':
          description: Order found
        '404':
          description: Order not found or not visible
~~~

### 8.2. Do Not Attach Security Assumptions to ID Formatting

An ID shaped like `ORD-81` is still **client-supplied input**. The server must verify:

- Whether the resource exists.
- Which tenant owns the resource.
- Whether the caller has permission to perform the operation on that resource.
- Whether resource existence should be hidden with a `404` response.

OpenAPI describes `orderId` as a string; it **does not enforce BOLA or tenant isolation** for the server.

### 8.3. Path vs Query

Typical design pattern:

~~~text
GET /v1/orders/ORD-81    -> a specific resource
GET /v1/orders?status=paid&limit=20 -> collection query
~~~

There is no mechanical rule that every identifier must live in the path, yet URI structure and contracts should distinguish **resource identity** from **collection filtering/pagination**.

## 9. Query Parameters: Filtering, Sorting, and Pagination

### 9.1. Describing a Collection Query

~~~yaml
paths:
  /v1/orders:
    get:
      operationId: listOrders
      summary: List orders visible to the caller
      parameters:
        - name: status
          in: query
          required: false
          description: Filter orders by known status values
          schema:
            type: string
            enum: [created, processing, completed, cancelled]
        - name: limit
          in: query
          required: false
          description: Maximum number of items per page
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          description: Opaque cursor from the previous page
          schema:
            type: string
      responses:
        '200':
          description: Orders returned
~~~

Example request:

~~~http
GET /v1/orders?status=processing&limit=20&cursor=eyJwYWdlIjoyfQ HTTP/1.1
Host: api.example.com
~~~

Cursor values are illustrative only. **Clients must never assume they can decode, edit, or forge cursors** if the contract defines opaque cursors.

### 9.2. Optional Queries and Server Defaults

`limit` is not in `required` and declares `default: 20`. However, `default` in JSON Schema **does not force the server to apply 20**; the application must implement and test it.

A contract should state clearly:

> If `limit` is omitted, the server uses 20; values greater than 100 are rejected.

If the server chooses to **clamp to 100** instead of rejecting, document that behavior explicitly rather than assuming readers infer it from `maximum: 100`.

### 9.3. Query Filters Do Not Replace Authorization

~~~http
GET /v1/orders?tenantId=TENANT-B HTTP/1.1
Authorization: Bearer <redacted>
~~~

Even if `tenantId` is a documented query parameter, the server must verify tenant access; never treat a caller-supplied filter as proof of belonging to that tenant.

### 9.4. Repeated Values or Array Query Parameters

Example:

~~~http
GET /v1/orders?status=created&status=processing HTTP/1.1
~~~

Serialization can be described as:

~~~yaml
- name: status
  in: query
  style: form
  explode: true
  schema:
    type: array
    items:
      type: string
      enum: [created, processing, completed, cancelled]
~~~

With `style: form` and `explode: true`, an array query parameter serializes as **multiple keys with the same name**. Docs must match actual server/framework and SDK behavior.

## 10. Header Parameters: Request Metadata

### 10.1. `If-Match` for Conditional Updates

~~~yaml
paths:
  /v1/orders/{orderId}:
    patch:
      operationId: patchOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: If-Match
          in: header
          required: true
          description: Strong entity tag of the representation to update
          schema:
            type: string
          example: '"order-v8"'
      responses:
        '200':
          description: Order updated
        '412':
          description: Precondition failed
~~~

Request:

~~~http
PATCH /v1/orders/ORD-81 HTTP/1.1
If-Match: "order-v8"
Content-Type: application/merge-patch+json

{"deliveryNote":"Morning delivery"}
~~~

If the representation changed, the server can return `412 Precondition Failed`. This prevents **lost updates**, not general duplicate POST retries.

### 10.2. Do Not Describe `Authorization` as a Regular Header Parameter

Wrong approach for bearer auth:

~~~yaml
parameters:
  - name: Authorization
    in: header
    schema:
      type: string
~~~

In OpenAPI, bearer/OAuth2/API key mechanisms belong in **`components.securitySchemes` and `security`**, not as a regular `Authorization` Parameter Object substituting for the auth model.

Standard headers like `Accept`, `Content-Type`, and `Authorization` have dedicated mechanisms in OAS; declaring them as regular header parameters can be ignored per OpenAPI semantics.

### 10.3. Application Idempotency Headers

~~~yaml
- name: Idempotency-Key
  in: header
  required: true
  description: >
    Stable key for retries of the same logical create-order operation.
    The key is scoped to the authenticated client and order-creation operation.
  schema:
    type: string
    minLength: 8
    maxLength: 255
  example: order-create-ORD-81-a1
~~~

**Describing only the header name and type is insufficient.** Document scope, retention, same-key/different-payload handling, retries while processing, and whether results can be looked up by ID.

Never log tokens or secret values in examples. `Idempotency-Key` is **not a credential**, yet it may contain business identifiers whose logging should be controlled.

## 11. Cookie Parameters and Their Limits

A Cookie parameter can be declared as:

~~~yaml
parameters:
  - name: localePreference
    in: cookie
    required: false
    description: User-selected language preference
    schema:
      type: string
      enum: [vi, en]
~~~

An HTTP request may contain:

~~~http
GET /v1/catalog HTTP/1.1
Cookie: localePreference=vi
~~~

However:

- Cookies carrying **session/authentication** should not be described as plain string parameters and assumed to cover auth.
- If a cookie is a credential, use an appropriate **security scheme**, such as API key `in: cookie` when that matches real API auth.
- Cookies are sent automatically by browsers; APIs using cookie-based authentication must address **CSRF and SameSite/Origin policies** per their threat model.
- Never place real session cookie values in OpenAPI examples, logs, or diagnostic responses.

### 11.1. When to Avoid Cookie Parameters

For machine-to-machine integrations, query/header parameters and bearer/client-credential schemes are usually clearer than browser-state preference cookies. Choose mechanisms based on ecosystem fit, not merely because OpenAPI permits `in: cookie`.

## 12. Serialization: `style`, `explode`, and Wire Formatting

A schema `type: array` alone does not tell clients **how to pass the array in a URI**.

### 12.1. Common Styles

| Location | Common style | Conceptual example |
| --- | --- | --- |
| Path | `simple` | `/orders/ORD-81`; arrays may become comma-separated per rules |
| Query | `form` | `?status=created&status=processing` or `?status=created,processing` |
| Header | `simple` | Header value serialized accordingly |
| Cookie | `form` | Cookie serialized appropriately |

With `style: form`, `explode` defaults to `true` per OAS rules; for many other styles, it defaults to `false`. Declare it explicitly wherever tools might disagree, especially for arrays and objects.

### 12.2. Same Array, Two Representations

~~~yaml
- name: status
  in: query
  style: form
  explode: true
  schema:
    type: array
    items: {type: string}
~~~

Request:

~~~http
GET /v1/orders?status=created&status=processing HTTP/1.1
~~~

Changed to:

~~~yaml
style: form
explode: false
~~~

Request:

~~~http
GET /v1/orders?status=created,processing HTTP/1.1
~~~

**Do not change `explode` merely for shorter URLs** if the server and legacy clients rely on the other format. Serialization is part of the contract.

### 12.3. Object Query Parameters and `deepObject`

Some APIs express filter objects:

~~~text
?filter[status]=processing&filter[priority]=high
~~~

OpenAPI offers `style: deepObject` for query objects within spec limits. For deeply nested objects or arrays of complex objects, serialization may **lack consistent tool support**; consider flat query parameters or a POST query operation if complexity truly calls for a body.

### 12.4. Percent-Encoding and Sensitive Data

Never build URLs by unencoded string concatenation. Query strings and paths are recorded in logs, browser histories, and potentially referrers depending on policy. **Never put access tokens, secrets, card numbers, or unnecessary PII in query parameters** just because query parameters are easy to declare.

## 13. `requestBody`: Representing the Request Body

In OpenAPI 3.x, request bodies are defined under an operation's `requestBody`.

### 13.1. Creating an Order with JSON

~~~yaml
paths:
  /v1/orders:
    post:
      operationId: createOrder
      requestBody:
        required: true
        description: Desired order creation input
        content:
          application/json:
            schema:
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
                      sku:
                        type: string
                        minLength: 1
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Order created
~~~

**Two levels of `required` mean different things**:

- `requestBody.required: true`: the operation requires a request body.
- `schema.required: [customerId, items]`: inside the JSON body object, these two properties must be present.

Do not confuse the two mechanisms.

### 13.2. HTTP `Content-Type` and Media Types in `content`

Given:

~~~yaml
requestBody:
  content:
    application/json:
      schema:
        type: object
~~~

the server states that the request body is described with media type `application/json`. On the wire, clients must send the matching `Content-Type: application/json`.

If an endpoint supports **multiple media types**, document each one. Do not assume `application/json` handles binary files or form uploads.

### 13.3. A Body Is Not a "Body Parameter"

You cannot place a multi-field JSON object into a `Parameter Object` with `in: body`. This is a frequent pitfall when reading older specs or non-OAS 3.x libraries.

### 13.4. Optional Request Bodies with Operation Conditions

Some operations need no body. When marking a body optional, explain **what the operation does when the body is omitted**. Never set `requestBody.required: false` to disguise the fact that the API actually requires a field in almost every case.

## 14. Multiple Media Types: JSON, Merge Patch, and Multipart

### 14.1. PATCH with JSON Merge Patch

~~~yaml
paths:
  /v1/orders/{orderId}:
    patch:
      operationId: patchOrder
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                deliveryNote:
                  type: [string, "null"]
            example:
              deliveryNote: Deliver after 6 PM
      responses:
        '200':
          description: Updated representation
~~~

Under **JSON Merge Patch**, a property set to `null` means **delete that member** from the target JSON object, not necessarily storing literal `null`. If special business semantics apply, document them explicitly.

### 14.2. JSON Patch Describes a Different Document

~~~yaml
requestBody:
  required: true
  content:
    application/json-patch+json:
      schema:
        type: array
        items:
          type: object
          required: [op, path]
          properties:
            op:
              type: string
              enum: [add, remove, replace, move, copy, test]
            path:
              type: string
            value: {}
      example:
        - op: replace
          path: /deliveryNote
          value: Deliver after 6 PM
~~~

This schema is **abbreviated for illustration** and does not encode per-operation JSON Patch rules (such as `from` being required for `move`/`copy`). Production specs should use proper schemas or state exact constraints.

### 14.3. Uploads with `multipart/form-data`

~~~yaml
requestBody:
  required: true
  content:
    multipart/form-data:
      schema:
        type: object
        required: [file]
        properties:
          file:
            type: string
            format: binary
          description:
            type: string
~~~

OpenAPI 3.1 and JSON Schema toolchains may interpret binary representations differently; verify support in your parser/generator. Never copy an upload schema without testing real requests through your client library.

### 14.4. Different Media Types Can Mean Different Semantics

A `PATCH` with `application/merge-patch+json` is not automatically equivalent to `PATCH` with `application/json-patch+json`. The server must select parsers and validation based on `Content-Type`; unsupported media types can return `415 Unsupported Media Type` per the contract.

## 15. Request Schemas: Types, Requiredness, Constraints, and Meaning

### 15.1. Input Models Need Clear Constraints

~~~yaml
type: object
required: [customerId, items]
properties:
  customerId:
    type: string
    minLength: 1
    maxLength: 128
  items:
    type: array
    minItems: 1
    maxItems: 100
    items:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 999
additionalProperties: false
~~~

Bounds tell consumers **what input is valid** and help protect the server from oversized payloads, yet:

- Schema validation does not replace authorization.
- JSON bounds do not replace gateway body size limits.
- `maximum: 999` does not replace real inventory checks.
- `customerId` is user input; the server must verify caller–customer ownership.

### 15.2. Required and Nullable Are Two Separate Conditions

In OpenAPI 3.1:

~~~yaml
type: object
required: [id, status]
properties:
  id:
    type: string
  status:
    type: string
  deliveryNote:
    type: [string, "null"]
~~~

This allows `deliveryNote` to be **absent**, a string, or `null`. If the field must always be present even when null, add `deliveryNote` to `required`.

| Schema state | Missing | Null |
| --- | --- | --- |
| Optional, string | Valid | Invalid |
| Optional, string/null | Valid | Valid |
| Required, string | Invalid | Invalid |
| Required, string/null | Invalid | Valid |

### 15.3. `default` in Schemas Does Not Guarantee Server Application

~~~yaml
limit:
  type: integer
  default: 20
~~~

`default` is a JSON Schema annotation and does not force validators to transform omitted values into `20`. Document the actual runtime policy and test the live server.

Similarly, `example` helps readers visualize data; it is not guaranteed to be accepted by the server at runtime in all states.

### 15.4. Pattern, Format, and Validation

~~~yaml
customerId:
  type: string
  pattern: '^CUS-[0-9]+$'
createdAt:
  type: string
  format: date-time
~~~

In JSON Schema, `format` may act as an **annotation** or an enforced assertion depending on dialect and validator config. If the server must strictly validate timestamps, verify the live runtime enforces it rather than trusting `format: date-time` alone.

Avoid overly complex regexes that different client/server regex engines interpret differently; favor clear ID contracts, reasonable max lengths, and consistent validation.

## 16. Separating Request Schemas and Response Schemas

A resource may have these fields:

~~~json
{
  "id":"ORD-81",
  "status":"created",
  "createdAt":"2026-11-27T09:00:00Z",
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Clients should not submit `id`, `status`, or `createdAt` as if they controlled server-assigned identifiers and state. Instead of reusing one schema everywhere:

~~~yaml
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderLine'

    Order:
      type: object
      required: [id, status, customerId, items]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [created, processing, completed, cancelled]
        customerId:
          type: string
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderLine'
        createdAt:
          type: string
          format: date-time

    OrderLine:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
~~~

Benefits:

- Requests contain only fields **the caller is allowed to set**.
- Responses express **server-managed state**.
- Prevents mass assignment when backends bind requests directly to database entities.
- Makes evolving outputs easier without accidentally opening new inputs.

Never assume `readOnly` or `writeOnly` in a schema replaces **server-side authorization and validation**; those keywords aid description, while runtime must enforce rules.

## 17. Examples at Three Levels: Schema, Media Type, and Parameter

### 17.1. Examples Illustrate the Contract, Not Replace Validation

~~~yaml
properties:
  quantity:
    type: integer
    minimum: 1
    maximum: 999
    examples: [2, 5]
~~~

OpenAPI 3.1 uses modern JSON Schema where **Schema Object** `examples` is an array of illustrative values. Yet validation relies on `type/minimum/maximum`, not on whether an input matches one of the examples.

### 17.2. Whole-Body Examples at the Media Type Object Level

~~~yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/CreateOrderRequest'
      examples:
        standardOrder:
          summary: Create a standard order
          value:
            customerId: CUS-81
            items:
              - sku: BOOK-42
                quantity: 2
        secondOrder:
          summary: Create another order
          value:
            customerId: CUS-91
            items:
              - sku: PEN-18
                quantity: 5
~~~

Here `examples` is a **map of Example Objects** on the OpenAPI Media Type Object, distinct from the `examples` array in JSON Schema.

### 17.3. Parameter Examples

~~~yaml
- name: orderId
  in: path
  required: true
  schema:
    type: string
  example: ORD-81
~~~

For parameters, `example` at the Parameter Object level shows the wire value. Avoid declaring conflicting examples in multiple places and expecting tools to pick the right one.

### 17.4. Examples Should Represent Realistic Scenarios

Quality examples show:

- Validly formatted IDs and enums.
- Numeric values with units, such as `amountMinor` and `currency`.
- Optional and nullable fields behaving semantically.
- Both accepted requests and policy-rejected requests.
- Response headers aligned with status and body.
- No real API keys, access tokens, session cookies, or real people's PII.

In particular, if the JSON schema requires `quantity >= 1` while an example uses `quantity: 0`, client SDKs and readers receive contradictory signals.

## 18. `responses`: Mapping HTTP Codes to Outcome Contracts

Within each operation, `responses` documents possible responses.

~~~yaml
post:
  operationId: createOrder
  responses:
    '201':
      description: Order created successfully
    '400':
      description: Malformed request
    '401':
      description: Missing or invalid authentication
    '403':
      description: Caller is not permitted to create an order
    '409':
      description: Business conflict or incompatible idempotency replay
    '422':
      description: Semantically invalid order input
~~~

### 18.1. Why Are Status Codes Usually Quoted?

In YAML, writing:

~~~yaml
responses:
  '200':
    description: OK
~~~

is clearer because OpenAPI Response Object keys are **strings** representing status codes. Quoting prevents YAML parser quirks and keeps documents consistent.

### 18.2. `description` Is Required in Response Objects

A response:

~~~yaml
'200':
  description: Order returned
~~~

requires `description`; never supply `content` without it. Descriptions should state **business meaning**, not just repeat "Successful response."

### 18.3. `default` Response Is Not a Data Default Value

~~~yaml
responses:
  '200':
    description: OK
  default:
    description: Unexpected error response
~~~

In a **Responses Object**, `default` describes a fallback response for unlisted status codes; it is **unrelated** to JSON Schema's `default` keyword. Document specific meaningful statuses (`201/202/204/409/412/429`) instead of dumping everything into `default`.

### 18.4. Do Not Promise a Status Merely by Writing It Down

If the handler returns `200` while OpenAPI documents `201`, code generators, SDKs, and contract tests break or mislead. Docs must track implementation, and tests must verify **real statuses, headers, and bodies**.

## 19. `200`, `201`, `202`, `204`, and `304`: All "Success," Different Contracts

| Status | Typical meaning | Expected body and metadata |
| --- | --- | --- |
| **200 OK** | Read/action succeeded with result | Body matching published schema, if applicable |
| **201 Created** | Resource created successfully | `Location` may point to new resource; body per contract |
| **202 Accepted** | Request accepted for processing, **not finished** | Operation ID/status URL and lookup instructions |
| **204 No Content** | Succeeded with no response body | **Do not declare a JSON body for 204** |
| **304 Not Modified** | Conditional GET/HEAD: representation unchanged | **No response body**; relies on revalidation metadata |

### 19.1. `200` with Body

~~~yaml
'200':
  description: Order returned
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/Order'
~~~

### 19.2. `201` Creating a New Resource

~~~yaml
'201':
  description: Order created
  headers:
    Location:
      description: URI of the created order resource
      schema:
        type: string
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/Order'
~~~

HTTP response:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-81
Content-Type: application/json

{"id":"ORD-81","status":"created"}
~~~

The body above is abbreviated for illustration; in practice it must **actually match the published `Order` schema**. Avoid examples missing required fields in production docs.

### 19.3. `202`: Cannot Yet Conclude Business Completion

~~~yaml
'202':
  description: >
    The creation command has been accepted.
    Follow the operation resource to determine final outcome.
  headers:
    Location:
      description: URI of the operation status resource
      schema:
        type: string
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/OperationStatus'
~~~

Example:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json

{"operationId":"OP-81","state":"queued"}
~~~

**`202` does not mean the target resource is finished.** Clients must know when to GET the operation status, whether the operation can be cancelled, and how to handle eventual failure.

### 19.4. `204` Has No JSON Body

~~~yaml
'204':
  description: Order cancellation completed with no response body
~~~

Do not document:

~~~yaml
'204':
  description: Cancelled
  content:
    application/json:
      schema:
        type: object
~~~

because `204` semantically has **no message content**. If you need to return a result object, choose an appropriate status code per contract.

### 19.5. `304` Is Not an Empty Body Substituting for `200`

Conditional GET:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
If-None-Match: "order-v8"

HTTP/1.1 304 Not Modified
ETag: "order-v8"
~~~

`304` carries no representation body. Clients/caches reuse stored representations under HTTP caching and conditional request semantics. For sensitive personal data, proper cache policies and authorization checks are required—not just adding an ETag.

## 20. Describing Error Responses with Problem Details

A well-designed API lets consumers **handle errors programmatically**, rather than parsing English prose strings from bodies.

### 20.1. Problem Details

With media type `application/problem+json`, you can use the Problem Details model:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-order",
  "title":"Order input is invalid",
  "status":422,
  "detail":"One or more items are invalid.",
  "instance":"/v1/orders",
  "code":"INVALID_ORDER",
  "errors":[
    {"pointer":"/items/0/quantity","code":"MUST_BE_POSITIVE"}
  ]
}
~~~

Here:

- `type`, `title`, `status`, `detail`, and `instance` belong to the Problem Details model.
- `code` and `errors` are **application extensions**, optional under Problem Details.
- `pointer` identifies the failing field per a convention the API should document clearly.

### 20.2. Describing the Schema

~~~yaml
components:
  schemas:
    Problem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
          minimum: 100
          maximum: 599
        detail:
          type: string
        instance:
          type: string
        code:
          type: string
      additionalProperties: true
~~~

This is an abbreviated schema. `additionalProperties: true` allows error extensions per contract; if consumers depend on a concrete `errors` structure, define a dedicated schema for it. **Never require consumers to branch by matching exact `title` or `detail` text**, as wording may change.

### 20.3. Error Response in an Operation

~~~yaml
'422':
  description: Request body is syntactically valid but violates business constraints
  content:
    application/problem+json:
      schema:
        $ref: '#/components/schemas/Problem'
      examples:
        invalidQuantity:
          value:
            type: https://api.example.com/problems/invalid-order
            title: Order input is invalid
            status: 422
            code: INVALID_ORDER
~~~

### 20.4. `400`, `401`, `403`, `404`, `409`, `412`, `415`, `422`, `429`, and `5xx`

| Status | Typical scenario | How consumers should interpret |
| --- | --- | --- |
| **400** | Malformed JSON, invalid query syntax | Fix the request |
| **401** | Missing or invalid credential | Valid authentication needed |
| **403** | Authenticated yet forbidden | Do not blindly retry |
| **404** | Resource missing or existence hidden by policy | Do not infer permissions from ID |
| **409** | State conflict, incompatible key reuse | Check state / current operation |
| **412** | `If-Match`/precondition failed | Re-read resource version and decide |
| **415** | Unsupported `Content-Type` | Send a supported media type |
| **422** | Structurally valid yet semantically invalid | Fix fields or business conditions |
| **429** | Rate limit exceeded | Wait per policy/`Retry-After` |
| **500/502/503/504** | Server, gateway, or downstream failure | Never assume business side effects did not commit |

Do not list **every status in this table on every operation** if the operation cannot actually emit them; keep documentation faithful to runtime behavior rather than padding status lists.

### 20.5. Never Expose Secrets in Errors or Examples

Do not return:

~~~json
{"error":"Token eyJ... invalid for user private@example.com"}
~~~

Return only controlled reasons/codes and request/operation IDs where appropriate. Store sensitive diagnostics in restricted internal logging systems rather than copying them into public responses.

## 21. Response Headers Are Part of the Contract

### 21.1. Documenting `Location`, `ETag`, and `Retry-After`

~~~yaml
responses:
  '201':
    description: Order created
    headers:
      Location:
        description: URI of the new order
        schema:
          type: string
      ETag:
        description: Validator for the returned order representation
        schema:
          type: string
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/Order'
  '429':
    description: Too many requests
    headers:
      Retry-After:
        description: Delay or HTTP-date to retry according to server policy
        schema:
          type: string
    content:
      application/problem+json:
        schema:
          $ref: '#/components/schemas/Problem'
~~~

`Retry-After` in HTTP can be **integer seconds or an HTTP-date**, not strictly an integer. Typing it as `type: integer` alone can misrepresent valid server responses.

### 21.2. `Content-Type` Is Described via `content`

Do not define:

~~~yaml
headers:
  Content-Type:
    schema:
      type: string
~~~

to declare a JSON response; OAS models it via `response.content` with media type `application/json`. Standard `Content-Type` headers have their own dedicated placement under OAS semantics.

### 21.3. Correlation Headers

An API may include:

~~~http
X-Request-Id: REQ-81
~~~

And document it as:

~~~yaml
headers:
  X-Request-Id:
    description: Request correlation identifier generated or normalized by the server
    schema:
      type: string
~~~

Never treat a request ID as an access token or proof of commit; it is **diagnostic metadata for tracing**. If the API also returns `operationId` in the body, clarify the distinct roles of the two IDs.

## 22. Collection Responses: Items, Pagination, and Metadata

### 22.1. Avoid Returning Bare Arrays When Cursors Are Needed

A list response might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {
      "id":"ORD-81",
      "status":"created",
      "customerId":"CUS-81",
      "items":[{"sku":"BOOK-42","quantity":2}]
    }
  ],
  "page":{
    "nextCursor":"cursor-page-2"
  }
}
~~~

Schema:

~~~yaml
OrderPage:
  type: object
  required: [items, page]
  properties:
    items:
      type: array
      items:
        $ref: '#/components/schemas/Order'
    page:
      type: object
      required: [nextCursor]
      properties:
        nextCursor:
          type: [string, "null"]
~~~

`nextCursor: null` differs from omitting `page`. If `null` means "no further pages," document and enforce it consistently.

### 22.2. Query Params Must Align with Pagination Responses

When clients call `?limit=20&cursor=...`, the server must publish:

- Is `limit` applied before or after permission filtering?
- Is `cursor` opaque, expiring, or bound to tenant/filter?
- Which sort order is guaranteed?
- If underlying data changes between pages, can duplicates or omissions happen?
- Which error code applies to invalid or expired cursors?

OpenAPI expresses **shape**, while ordering and consistency guarantees usually live in `description` and contract tests.

### 22.3. Filter Responses by Authorization

Do not claim an API returns every order in the system simply because `GET /v1/orders` returns `200`. The description should clearly state **only orders the caller is permitted to view**. Response schemas do not replace row- and field-level authorization.

## 23. `securitySchemes` and `security`: Authentication in the Right Place

### 23.1. Declaring HTTP Bearer

~~~yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []
~~~

`bearerFormat: JWT` is a **documentation hint**, not proof that the server verifies JWTs or that validators check signatures. The server must validate tokens, issuers, audiences, expiry, and scopes per real policy.

### 23.2. Operation-Level Security

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Authorized order returned
~~~

An operation can override root-level `security`. If an endpoint is truly **public**, set `security: []` to clear the inherited requirement. Still enforce real authorization checks if the endpoint handles any sensitive data.

### 23.3. OR and AND Models in Security Requirement Objects

~~~yaml
security:
  - bearerAuth: []
  - apiKeyAuth: []
~~~

Two objects in the array express **alternatives** (OR).

~~~yaml
security:
  - bearerAuth: []
    secondFactorScheme: []
~~~

Two schemes inside **the same object** express **both required** (AND), assuming both schemes are defined and supported. Never confuse the two forms, as tooling and code generators interpret them completely differently.

### 23.4. API Key in Header

~~~yaml
components:
  securitySchemes:
    apiKeyAuth:
      type: apiKey
      in: header
      name: X-API-Key
~~~

Because `X-API-Key` is a credential, do not define it as an ordinary `parameters` entry and assume authentication is modeled properly.

### 23.5. OAuth2 Scopes and Resource Permissions

OpenAPI can describe OAuth2 flows and scopes, yet:

- The `orders:read` scope does not automatically entitle a caller to read **ORD-81**.
- The server still needs object- and tenant-level authorization.
- Broad scopes do not substitute for ownership and business policy checks.
- `401/403` errors, token expiry, and rotation belong in separate runtime/security contracts.

## 24. `components` and `$ref`: Controlled Reuse

### 24.1. Common Component Groups

~~~yaml
components:
  schemas:
    Order:
      type: object
  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      schema:
        type: string
  responses:
    NotFound:
      description: Resource not found
  requestBodies:
    CreateOrder:
      required: true
      content:
        application/json:
          schema:
            $ref: '#/components/schemas/Order'
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
~~~

This example demonstrates **component shapes**, not optimal request design—since `CreateOrder` references `Order` only to keep the syntax brief. Real APIs should separate `CreateOrderRequest` and `Order` as shown in Section 16.

### 24.2. `$ref` Is a JSON Reference, Not a Class Name

~~~yaml
$ref: '#/components/schemas/Order'
~~~

This pointer targets the `Order` object inside the same document. Paths under `#/components/...` must exist and match the object type expected at the reference site.

Common mistake:

~~~yaml
$ref: '#/components/schema/Order'   # Wrong: schema instead of schemas
~~~

or pointing to an object with a different name.

### 24.3. Reusing Parameters

~~~yaml
components:
  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      description: Stable order ID
      schema:
        type: string
paths:
  /v1/orders/{orderId}:
    parameters:
      - $ref: '#/components/parameters/OrderId'
    get:
      responses:
        '200':
          description: Found
~~~

Keeping a single source of truth avoids GET treating `orderId` as a string while PATCH treats it as an integer.

### 24.4. Reusing Error Responses

~~~yaml
components:
  responses:
    Unauthorized:
      description: Missing or invalid credential
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
paths:
  /v1/orders:
    get:
      responses:
        '401':
          $ref: '#/components/responses/Unauthorized'
~~~

Reuse brings consistency, yet **do not hide operation-specific failures behind one generic response**, such as `409` on order state conflict or `412` on ETag mismatch.

### 24.5. Reference Cycles and Extending Models

Schemas can validly contain nested or recursive references under JSON Schema, though code generators do not support them uniformly. Make sure to:

- Verify all `$ref`s resolve cleanly.
- Avoid unintended cycles in DTOs.
- Test whether your tooling handles `allOf`/`oneOf`/`anyOf`/`discriminator` cleanly.
- Avoid over-complicated composition solely to shave off YAML lines.

**The goal is an understandable, usable contract**, not maximizing `$ref` count.

## 25. End-to-End OpenAPI 3.1 Example: Orders API

This section brings the concepts together into a **reasonably complete API description document**. The spec illustrates:

- `GET /v1/orders`: lists orders the caller is authorized to view, paginated.
- `POST /v1/orders`: creates an order, requiring a JSON body and `Idempotency-Key`.
- `GET /v1/orders/{orderId}`: retrieves one order by ID.
- `PATCH /v1/orders/{orderId}`: updates the delivery note via JSON Merge Patch and `If-Match`.
- `GET /v1/order-operations/{operationId}`: polls an in-progress order creation operation.

### 25.1. Sample Specification

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: >
    Illustrative order management API for integration contracts.
    All resources must enforce permissions and tenant isolation on the server.

servers:
  - url: https://api.example.com
    description: Production (illustrative)

tags:
  - name: Orders
    description: Order collections and resources
  - name: Order Operations
    description: Long-running order commands

security:
  - bearerAuth: []

paths:
  /v1/orders:
    get:
      tags: [Orders]
      operationId: listOrders
      summary: List visible orders
      description: >
        Returns orders that the authenticated caller can read.
        Cursor values are opaque and scoped to the query and caller.
      parameters:
        - $ref: '#/components/parameters/Limit'
        - $ref: '#/components/parameters/Cursor'
      responses:
        '200':
          description: A page of orders
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'

    post:
      tags: [Orders]
      operationId: createOrder
      summary: Create an order
      description: >
        A retry using the same idempotency key and equivalent
        business input must not create a second order operation.
        If processing cannot complete synchronously, the API
        may return a durable operation resource with status 202.
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        required: true
        description: Customer and order lines to create
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            examples:
              standardOrder:
                summary: One order with one line
                value:
                  customerId: CUS-81
                  items:
                    - sku: BOOK-42
                      quantity: 2
      responses:
        '201':
          description: Order created and committed
          headers:
            Location:
              description: URI of the created order
              schema:
                type: string
            ETag:
              description: Strong validator for conditional updates
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '202':
          description: Operation durably accepted but not completed
          headers:
            Location:
              description: URI of the operation status resource
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/UnprocessableContent'

  /v1/orders/{orderId}:
    parameters:
      - $ref: '#/components/parameters/OrderId'

    get:
      tags: [Orders]
      operationId: getOrder
      summary: Get an order by ID
      description: >
        Caller must be authorized to view the order. A not-found
        response may avoid disclosing cross-tenant resource existence.
        Sensitive representations must not be stored in shared caches.
      responses:
        '200':
          description: Order representation
          headers:
            ETag:
              description: Validator for subsequent If-Match updates
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

    patch:
      tags: [Orders]
      operationId: patchOrder
      summary: Update an order delivery note
      description: >
        Uses JSON Merge Patch. A null member value removes the
        member; omission leaves it unchanged. Requires an ETag
        precondition and authorization for the target order.
      parameters:
        - $ref: '#/components/parameters/IfMatch'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              $ref: '#/components/schemas/PatchOrderRequest'
            examples:
              updateNote:
                value:
                  deliveryNote: Deliver after 6 PM
              removeNote:
                value:
                  deliveryNote: null
      responses:
        '200':
          description: Updated order representation
          headers:
            ETag:
              description: Updated representation validator
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '412':
          $ref: '#/components/responses/PreconditionFailed'
        '422':
          $ref: '#/components/responses/UnprocessableContent'

  /v1/order-operations/{operationId}:
    parameters:
      - $ref: '#/components/parameters/OperationId'
    get:
      tags: [Order Operations]
      operationId: getOrderOperation
      summary: Get order creation progress
      description: >
        Returns the state of a previously accepted operation.
        The caller must be authorized for its tenant and resource.
      responses:
        '200':
          description: Operation state returned
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      description: Stable order identifier
      schema:
        type: string
        minLength: 1
      example: ORD-81

    OperationId:
      name: operationId
      in: path
      required: true
      description: Stable long-running operation ID
      schema:
        type: string
        minLength: 1
      example: OP-81

    Limit:
      name: limit
      in: query
      required: false
      description: >
        Maximum items in one page; server uses 20 if omitted.
      schema:
        type: integer
        minimum: 1
        maximum: 100
        default: 20

    Cursor:
      name: cursor
      in: query
      required: false
      description: Opaque cursor returned by the previous page
      schema:
        type: string

    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      description: >
        Key identifying one logical create-order operation.
        Reusing it with different semantic input is rejected.
      schema:
        type: string
        minLength: 8
        maxLength: 255
      example: order-ORD-81-create-a1

    IfMatch:
      name: If-Match
      in: header
      required: true
      description: Strong ETag of the representation being changed
      schema:
        type: string
      example: '"order-v8"'

  schemas:
    OrderLine:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 128
        quantity:
          type: integer
          minimum: 1
          maximum: 999
      additionalProperties: false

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
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderLine'
      additionalProperties: false

    PatchOrderRequest:
      type: object
      properties:
        deliveryNote:
          type: [string, "null"]
          maxLength: 500
      additionalProperties: false

    Order:
      type: object
      required: [id, customerId, items, status, version]
      properties:
        id:
          type: string
        customerId:
          type: string
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderLine'
        status:
          type: string
          enum: [created, processing, completed, cancelled]
        version:
          type: integer
          minimum: 1
        createdAt:
          type: string
          format: date-time
        deliveryNote:
          type: [string, "null"]
          maxLength: 500

    OrderPage:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Order'
        page:
          type: object
          required: [nextCursor]
          properties:
            nextCursor:
              type: [string, "null"]

    OrderOperation:
      type: object
      required: [operationId, state]
      properties:
        operationId:
          type: string
        state:
          type: string
          enum: [queued, running, succeeded, failed]
        orderId:
          type: [string, "null"]

    Problem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
        code:
          type: string
      additionalProperties: true

  responses:
    BadRequest:
      description: Malformed request or invalid parameter syntax
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    Unauthorized:
      description: Missing or invalid authentication credential
      headers:
        WWW-Authenticate:
          description: Authentication challenge
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    Forbidden:
      description: Caller is not allowed to perform the operation
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    NotFound:
      description: Resource not found or not visible to the caller
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    Conflict:
      description: Conflicting resource state or idempotency key
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    PreconditionFailed:
      description: If-Match does not match the current resource state
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    UnprocessableContent:
      description: Request violates semantic business constraints
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
~~~

### 25.2. Reading the Specification Top to Bottom

To understand `POST /v1/orders`, follow this sequence:

1. `servers`: base URL `https://api.example.com`.
2. `paths./v1/orders.post`: order creation operation.
3. `security`: requires bearer authentication per document-level requirement.
4. `parameters`: required `Idempotency-Key` header.
5. `requestBody.content.application/json`: JSON input matching `CreateOrderRequest`.
6. `responses.'201'`: created synchronously, returns `Order` JSON and `Location`.
7. `responses.'202'`: accepted for async processing, returns `OrderOperation` and status URL.
8. `responses.4xx`: Problem Details matching each failure category.

This is a **contract expressing intent**; testing must confirm the live server executes these rules faithfully.

### 25.3. What Needs Adding for Production

This sample intentionally omits system-specific requirements:

- Detailed `429/5xx` responses and retry semantics.
- Order cancellation / `DELETE` policy.
- SLOs, timeouts, reconciliation, and `Idempotency-Key` TTL.
- OAuth2 scope models and field-level authorization.
- Versioning, deprecation, and compatibility policies.
- Audit events for sensitive operations.
- Cache/`no-store` classifications per data sensitivity.

**A long example is not automatically production-ready.** Validate schemas, references, permissions, failure behavior, and contract tests in your real deployment context.

## 26. From OpenAPI to a Real Request–Response Cycle

### 26.1. Step 1: Client Looks Up the Operation

In the document:

~~~text
POST /v1/orders
operationId = createOrder
requestBody = CreateOrderRequest
security = bearerAuth
header = Idempotency-Key
~~~

The client prepares:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: order-ORD-81-create-a1
Content-Type: application/json
Accept: application/json

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

### 26.2. Step 2: Server Authenticates and Validates

The server executes steps that a YAML file **cannot perform on its own**:

~~~text
1. Verify actual Bearer credential
2. Resolve tenant/client and order-creation permissions
3. Check Content-Type, parse JSON
4. Validate CreateOrderRequest schema
5. Validate customerId and quantity against business rules
6. Claim/check Idempotency-Key inside trusted scope
7. Persist transaction/operation state with proper durability
8. Build response matching status/schema/headers
~~~

Never assume `schema.required` protects customer permissions or payment operation uniqueness.

### 26.3. Step 3A: Order Created Synchronously

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-81
ETag: "order-v1"
Content-Type: application/json

{
  "id":"ORD-81",
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}],
  "status":"created",
  "version":1
}
~~~

The client receives the resource ID and representation, and can continue with GET or conditional PATCH using the ETag if permitted.

### 26.4. Step 3B: Server Offloads to Background Processing

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"queued"
}
~~~

The client must not treat `202` as "order created." It must GET the operation status:

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"succeeded",
  "orderId":"ORD-81"
}
~~~

### 26.5. Step 3C: Validation Error

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-order",
  "title":"Order input is invalid",
  "status":422,
  "code":"INVALID_ORDER"
}
~~~

**This response differs from `401/403/409/412` in cause and remediation.** Integrators must rely on structured statuses, codes, and contract descriptions rather than displaying a generic "API failed" alert.

## 27. OpenAPI Describes Shape; Business Semantics Require Prose and Tests

### 27.1. What Schemas Express Well

| Topic | OAS construct |
| --- | --- |
| URI templates and methods | `paths`, `get`/`post`/`patch` |
| Operation name/ID | `operationId` |
| Path/query/header/cookie | `parameters` |
| JSON body, media types | `requestBody.content` |
| Required properties, types, enums, ranges | JSON Schema |
| Response statuses/bodies/headers | `responses` |
| Authentication schemes | `securitySchemes`, `security` |
| Model reuse | `components`, `$ref` |

### 27.2. What Needs Descriptions, Examples, and Contract Tests

| Topic | What to document further |
| --- | --- |
| Resource-level authorization | Tenant ownership, policy, field-level rules |
| Retry idempotency | Scope/key TTL, same-key conflict, commit outcomes |
| Pagination | Stable sort order, cursor expiry, consistency |
| `202` state handling | Completion, failure, polling, and reconciliation |
| Null/default | Omitted vs null, runtime defaults, update semantics |
| Retries/timeouts | When to retry, `5xx` after commit, status lookup |
| Caching | Freshness, variants, read permissions, read-after-write |
| Version evolution | New enums, deprecation, backward compatibility |
| Multi-system transactions | Partial success, compensation, confirmation |

For example, `quantity: integer, minimum: 1` does not explain whether inventory exists; `status: completed` does not specify whether the **order** completed or **payment** completed. Those semantics need explicit field/code naming and domain documentation.

### 27.3. Writing Verifiable Descriptions

Vague:

> "Creates an order and returns the result on success."

Specific:

> "POST creates an order within the authenticated tenant's scope. Using the same Idempotency-Key and intent does not create a second order within the published retention window. When synchronous processing finishes, returns `201` with the order's Location; when durably accepted for async completion, returns `202` with the operation status URL. Response `409` indicates a state conflict or reusing a key with different content."

Clear descriptions allow consumers to write accurate retry logic **before integration tests even begin**.

## 28. Specification Lifecycle: Design-First and Code-First

### 28.1. Design-First

~~~mermaid
flowchart LR
    A["Integration requirements"] --> B["OpenAPI draft"]
    B --> C["Contract review"]
    C --> D["Mock / SDK / Tests"]
    D --> E["Server implementation"]
    E --> F["Conformance tests"]
    F --> G["Publish docs"]
~~~

Advantages:

- Consumers review paths, parameters, and responses before server code is written.
- Mocks and SDKs can be generated early.
- Ambiguous states or missing `409/412` error contracts surface early.

Disadvantage: if the team fails to keep spec and code synchronized, the document **drifts** from runtime behavior.

### 28.2. Code-First

~~~mermaid
flowchart LR
    A["Implement controllers / models"] --> B["Generate OpenAPI"]
    B --> C["Review generated contract"]
    C --> D["Fix annotations & examples"]
    D --> E["Contract tests"]
    E --> F["Publish docs"]
~~~

Advantage: structural descriptions can be derived from implemented code. Risks:

- Generators may miss business semantics.
- Error responses or headers may lack annotations.
- Nullable/default metadata may differ from runtime validation.
- Internal endpoints not meant for publication can be emitted accidentally.

**No automated approach is foolproof.** Treat the contract as an owned artifact and test continuously to detect drift.

### 28.3. A Change Cycle Should Include

1. Proposing changes to operations/parameters/schemas.
2. Diffing against the published contract.
3. Assessing consumer compatibility.
4. Updating OpenAPI, examples, and error responses.
5. Running spec validation/linting and generated SDK smoke tests if used.
6. Running contract tests verifying the server.
7. Publishing/versioning docs and release notes.

Do not update YAML weeks after release; consumers may already be integrating against stale docs.

## 29. Verification Layers for an OpenAPI Document

Never equate "valid YAML" with "accurate API contract." There are at least five independent verification layers.

### 29.1. Layer 1 — YAML/JSON Syntax

Example YAML mistake:

~~~yaml
paths:
  /v1/orders:
  get:              # Wrong indentation: get is not nested under the path item
    responses:
      '200':
        description: OK
~~~

This YAML may still parse cleanly while producing an **object tree different from the author's intent**. Inspect the parsed tree, not just indentation visually.

### 29.2. Layer 2 — OpenAPI Structure and Validity

Verify:

- `openapi` matches a toolchain-supported version.
- `info` contains required fields.
- `paths` uses properly formatted path templates.
- Every operation defines `responses`.
- Every Response Object has `description`.
- Every path template variable has a matching parameter.
- Path parameters specify `in: path, required: true`.
- All `$ref`s resolve to targets of the proper object type.
- `operationId` values have no duplicates.
- Parameter serialization and media types are structurally valid.

**An OpenAPI validator** catches this layer of errors, yet cannot know whether a new enum value triggers double charges or bypasses authorization.

### 29.3. Layer 3 — Payload JSON Schema

Inspect examples:

~~~json
{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":0}]
}
~~~

If the schema specifies `minimum: 1` for quantity, this example is **invalid**. Tests must catch this rather than merely rendering clean docs.

Similarly:

- Do live responses include all `required` fields?
- Does the server emit literal `null` when the schema permits only `string`?
- Do output enums stay within the documented set?
- Are `additionalProperties: false` objects enforced as described?
- Do validator and serializer disagree on `default` or `format`?

### 29.4. Layer 4 — Protocol Contract

Do not validate bodies alone. Verify:

| Check | Example |
| --- | --- |
| HTTP status | Synchronous POST creation returns `201`; async returns `202` |
| Headers | `Location` carries resource/operation URI per contract |
| Media type | Error responses carry `application/problem+json` |
| Empty bodies | `204`, `304` carry no JSON representation body |
| Cache validators | `ETag` matches the representation |
| Request serialization | Query array `explode` matches wire format |
| Authentication | `401/403` and `WWW-Authenticate` match scheme |
| Concurrency | Mismatched `If-Match` returns `412` |

### 29.5. Layer 5 — Business Behavior and Reliability

Test what OpenAPI can only **describe in prose**:

- Callers cannot read orders from other tenants.
- Retrying with the same `Idempotency-Key` never creates two order operations.
- Clients do not treat `504` as "uncommitted."
- Cursors never leak unauthorized data.
- `202` operations have durable state, not volatile in-memory queues lost on restart.
- PATCH JSON Merge Patch `null` deletes members per spec semantics.
- When new states appear, clients do not take dangerous actions via faulty defaults.

**The quality of an OpenAPI artifact is measured by how accurately integrations can be built against it**, not simply having zero lint errors.

## 30. Evolving an OpenAPI Contract Without Breaking Consumers

### 30.1. Changes That Require Careful Review

| Change | Risk |
| --- | --- |
| Removing a path/method | Old clients lose the operation |
| Renaming `operationId` | Generated SDK method names change |
| Renaming a path parameter | SDKs/mappings and route templates may break |
| Turning optional query into required | Old clients receive `400` |
| Changing query serialization `explode` | Client and server parse inconsistently |
| Replacing `application/json` with another media type | `415` or client parse failures |
| Adding a required request property | Old clients omit the field |
| Allowing `null` in a response field | Old clients may crash or misbranch |
| Adding an enum value in responses | Closed-enum SDKs may fail |
| Changing `200` to `202` | Old clients assume immediate completion |
| Removing `Location` response header | Clients lose resource lookup URI |
| Changing `public`/`private`/`no-store` | Privacy and caching risks |
| Changing query or input field defaults | Identical requests behave differently |
| Changing `409` to `200` for the same case | Retry conflict handling may break |

### 30.2. Do Not Compare Schemas Alone

A commit modifying only:

~~~yaml
description: >
  Omitted notifyCustomer now means false instead of true.
~~~

can be a **breaking semantic change** even though `requestBody` structure did not change.

Conversely, adding an optional response field is lower risk if consumers follow tolerant-reader patterns—though you must still verify whether the field contains sensitive data or turns a public response into a personalized one.

### 30.3. Document Version vs Path Version

`info.version: 1.1.0` can mark a new revision of the API specification. It **does not create a `/v1.1/orders` endpoint** or deploy a new server version.

Decisions to introduce `/v2/...`, media-type versioning, or capabilities must follow published versioning policies. Above all, consumers need to know:

- When compatibility changes.
- How long versions coexist.
- How to migrate requests and responses.
- Whether SDKs or retry logic must change.

### 30.4. Contract Diffs, SDKs, and Consumer-Driven Tests

A pipeline might run:

~~~text
Change OpenAPI
   |
   +--> Parse/lint/validate
   +--> Diff against published contract
   +--> Generate SDK and compile smoke tests
   +--> Consumer contract tests
   +--> Server conformance tests
   +--> Security/business scenario tests
   |
   v
Review + publish versioned documentation
~~~

Diffs flag **potential breaking changes**, yet cannot prove all consumers use the API properly. Business logic like pricing, authorization shifts, or reconciliation states still requires dedicated scenario tests.

## 31. Common OpenAPI Authoring Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting full domain in `paths` | Malformed combined URIs | Use `servers` and `/` relative paths |
| Putting `?limit=10` in path keys | Query fails to become a Parameter Object | Use `parameters` with `in: query` |
| Missing parameter for `{orderId}` | Incomplete path template | Declare `in: path`, `required: true` |
| Marking path parameter optional | Violates OAS rules | Must set `required: true` |
| Defining body as `parameters in: body` | Invalid in OAS 3.x | Use `requestBody` |
| Modeling bearer token as ordinary header param | Fails to model auth properly | Use `securitySchemes` |
| Omitting `responses` on an operation | Incomplete output contract | Declare status code map |
| Omitting `description` on a response | Invalid Response Object | Document the outcome |
| Using `204` with a JSON body | Violates HTTP semantics | Remove content or pick another status |
| Treating `202` as committed completion | Clients act prematurely | Provide operation status resource |
| Putting `Content-Type` in response headers for JSON | Wrong OAS placement | Use `responses.content` |
| Treating schema `default` as auto-fill | Runtime ignores omitted defaults | Document/test server behavior |
| Confusing `required` with non-null | SDKs/validators misinterpret | Specify presence and type separately |
| Adding response enums without testing old SDKs | Deserialization or logic failures | Unknown-safe policies and contract tests |
| Confusing JSON Merge Patch and JSON Patch | `null` and arrays misprocessed | Match media type and schema |
| Relying on `format: date-time` for validation | Invalid dates slip past | Verify validator runtime mode |
| Reusing one schema for requests and responses | Mass assignment / data exposure | Separate input and output models |
| Wrong `$ref` path | Tools fail to resolve | Validate references |
| Duplicate `operationId` | SDK method collisions | Use unique, stable IDs |
| Query arrays missing `style/explode` | SDK sends unexpected wire format | Document serialization explicitly |
| Returning `500` for validation/authz | Clients cannot recover properly | Return accurate status/Problem Details |
| Putting all responses under `default` | Obscures `201/202/409/412` | Document concrete statuses |
| Assuming OpenAPI enforces auth/TTL/idempotency | Runtime fails silently | Contract tests and runtime enforcement |
| Putting real tokens in examples | Credential leakage | Use synthetic placeholders only |
| Updating docs without SDK/mock/tests | Drift and broken integrations | Tie CI/reviews to the contract |

## 32. Practice Exercises with Hints

### Exercise 1 — Path Template Missing Parameter

Given:

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      responses:
        '200':
          description: Found
~~~

What is missing?

**Hint:** Define `orderId` as a parameter with `in: path`, `required: true`, and a schema type, placed at either Path Item or operation level.

### Exercise 2 — Query String in Path Key

Someone wrote `paths: /v1/orders?status=created`. Fix it.

**Hint:** Keep `/v1/orders` under `paths`; declare `status` with `in: query` and an enum/filter schema.

### Exercise 3 — Two Operations Sharing an `operationId`

Both GET and POST `/v1/orders` use `operationId: orders`. Why is this risky?

**Hint:** `operationId` must be unique; SDK generators can emit colliding method names. Use `listOrders` and `createOrder`.

### Exercise 4 — Body Declared via Parameter Object

A `POST` spec uses `in: body` for JSON. Is this valid in OAS 3.1?

**Hint:** No. Use `requestBody.required` and `content.application/json.schema`.

### Exercise 5 — Two Levels of `required`

`requestBody.required: true` is set, yet the schema omits `required: [customerId]`. Must the server receive `customerId`?

**Hint:** Cannot be inferred as required. `requestBody.required` requires the body itself; `schema.required` requires the property. Specify both if both are mandatory.

### Exercise 6 — `201` or `202`?

The Orders API responds once a job is enqueued, before an order ID exists. Should it document `201` or `202`?

**Hint:** `202` fits accepted-but-incomplete work. Provide `Location`/status operation lookup and never claim the order is already created.

### Exercise 7 — `204` with JSON

A `DELETE` documents `'204': content: application/json` with body `{"deleted":true}`. Is there a contradiction?

**Hint:** Yes. `204` has no body; either drop the body or switch to an appropriate status when returning a representation.

### Exercise 8 — Error Response Missing Description

~~~yaml
responses:
  '404':
    content:
      application/problem+json:
        schema:
          type: object
~~~

What is missing?

**Hint:** Response Objects require `description`; also reuse a `Problem` schema and explain `404` visibility semantics.

### Exercise 9 — `Authorization` as a Header Parameter?

A spec documents bearer tokens via `parameters: in: header, name: Authorization`. Is this good practice?

**Hint:** No. Model authentication with `components.securitySchemes` (HTTP bearer) and `security`.

### Exercise 10 — Query Array Serialization

The server expects `?status=created&status=processing` while the generated client sends `?status=created,processing`. Where is the mismatch?

**Hint:** `style: form`, `explode` serialization contract, and SDK behavior disagree. Specify explicitly and test live requests.

### Exercise 11 — Nullable Field

A schema defines `deliveryNote.type: [string, "null"]` without listing it in `required`. Is a body omitting `deliveryNote` valid?

**Hint:** Yes, under those two constraints. Nullability and requiredness are independent properties.

### Exercise 12 — Schema `default`

Query parameter `limit` has `default: 20`, yet the server defaults to `100` when omitted. What is the issue?

**Hint:** Document and runtime drift; `default` annotations do not self-execute. Align runtime or contract so semantics match.

### Exercise 13 — ETag Header

A `PATCH` operation needs lost-update protection. Where should `If-Match` be documented, and what HTTP code applies when the precondition fails?

**Hint:** Header parameter on the operation, `required: true` if policy mandates it, and `412 Precondition Failed` on validator mismatch.

### Exercise 14 — Separate Request/Response Schemas

Order responses include `id`, `status`, and `createdAt`. Should clients be allowed to send all three in `CreateOrderRequest`?

**Hint:** Not by default; separate server-managed fields from client input to prevent mass assignment.

### Exercise 15 — New Response Value and Legacy SDKs

The server adds `awaiting_review` to the `status` enum. JSON remains valid, yet an old SDK uses a closed enum. Is there risk?

**Hint:** Yes. Old consumers may fail to deserialize or mis-handle the state; evaluate backward compatibility and unknown-safe handling.

### Exercise 16 — `Content-Type`

A client sends `Content-Type: application/json`, while the server accepts only `application/merge-patch+json` on PATCH. What must be documented?

**Hint:** `requestBody` must specify the exact media type; runtime may return `415` per contract. Never assume plain JSON carries Merge Patch semantics.

### Exercise 17 — Scopes and Resource Authorization

OpenAPI declares `security: [{bearerAuth: []}]`. Does this ensure User A cannot read User B's order?

**Hint:** No. Security schemes describe authentication; the server must still enforce object- and tenant-level authorization.

### Exercise 18 — Idempotency Header

An endpoint marks `Idempotency-Key` required. Does that guarantee POST will not duplicate orders on retry?

**Hint:** No. The server must atomically claim keys, enforce scoping, store results/operations, handle concurrent duplicates, and protect downstream effects.

### Exercise 19 — One API, Many Clients

The team renames `operationId: getOrder` to `retrieveOrder`, keeping method and URI intact. Who can break?

**Hint:** Users of generated SDKs may experience public method renames; hand-coded HTTP callers are typically unaffected. Review tooling compatibility.

### Exercise 20 — Example Violating Schema

A body example shows `quantity: 0` while the schema requires `minimum: 1`. Should it remain in successful `requestBody` examples to "illustrate an error"?

**Hint:** No. Successful request examples must be valid; place invalid payloads in negative test suites/error guides and label them clearly as invalid.

## 33. Pre-Release Checklist for OpenAPI Specifications

- [ ] Choose an **OpenAPI version** compatible with your toolchain and distinguish it from `info.version`.
- [ ] Populate `info.title`, `info.version`, and environment-accurate `servers`.
- [ ] Keys under `paths` are URI path templates starting with `/`, without embedded query strings.
- [ ] Every path variable has a matching **parameter with `in: path` and `required: true`**.
- [ ] Every HTTP operation has a **unique `operationId`**, clear `summary`, and helpful `description`.
- [ ] Distinguish GET/POST/PUT/PATCH/DELETE per **HTTP semantics**.
- [ ] Query parameters document filters/sorting/limit/cursor and actual **runtime defaults**.
- [ ] Query arrays/objects specify `style/explode` serialization explicitly when needed.
- [ ] Never model bodies as `Parameter Object in: body`; use **`requestBody`**.
- [ ] `requestBody` defines `required`, `content`, media types, and accurate schemas.
- [ ] Specify explicitly when `application/json`, `application/merge-patch+json`, `application/json-patch+json`, or multipart are accepted.
- [ ] Request models accept only caller-editable fields; prevent mass assignment.
- [ ] JSON Schemas accurately capture **required, nullable, enums, min/max, array cardinality, and additionalProperties**.
- [ ] Never assume schema `default` or `format` self-executes/validates in every tool.
- [ ] Examples use synthetic **schema-valid data**, free of real credentials or PII.
- [ ] Every operation declares `responses`; every Response Object has a `description`.
- [ ] Document **distinct statuses per outcome**: `200/201/202/204/304`, rather than collapsing everything into `200`.
- [ ] `204` and `304` declare no JSON response body.
- [ ] `201/202` declare `Location`/operation IDs where needed with clear lookup flows.
- [ ] Key errors have **structured statuses and schemas**; use Problem Details where appropriate.
- [ ] `401/403/404/409/412/422/429` are clearly differentiated per real scenario.
- [ ] Response headers (`ETag`, `Location`, `Retry-After`, request correlation) are documented where used.
- [ ] `Content-Type` and `Authorization` are not mis-modeled as ordinary header parameters.
- [ ] Auth uses **`securitySchemes` and `security`**, distinguishing root defaults from operation overrides.
- [ ] Server enforces **tenant/resource authorization**, never relying on OpenAPI security schemes alone.
- [ ] `$ref` pointers in `components` resolve cleanly; no ambiguous duplicate parameters.
- [ ] Document **caching, retries, timeouts, idempotency, pagination, and async statuses** wherever consumers are affected.
- [ ] Review **compatibility** before altering enums, defaults, requiredness, URIs, serialization, media types, or `operationId`.
- [ ] Run OpenAPI validation/linting and validate examples against schemas.
- [ ] Run protocol contract tests verifying statuses, headers, and bodies.
- [ ] Run business/security tests verifying permissions, concurrency, partial failures, and retries.
- [ ] Release docs in lockstep with matching code/SDK/mock versions under a drift-prevention process.

---

**Key Takeaway:** In OpenAPI, **`paths` defines URI templates**, each **operation** binds an HTTP method to specific behavior, **`parameters` describes path/query/header/cookie inputs**, **`requestBody` defines payload schemas and media types**, and **`responses` specifies returned statuses, headers, and bodies**. `components` and `$ref` enable controlled contract reuse, while `securitySchemes`/`security` describe authentication mechanisms. Yet specifications do not enforce authorization, idempotency, reliability, or business rules by themselves. Well-documented APIs enable **clients to construct valid requests, interpret responses and errors accurately, retry safely, and verify live behavior against the contract**.

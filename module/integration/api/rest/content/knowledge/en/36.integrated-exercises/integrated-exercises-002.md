# Integrated Exercise: Authoring OpenAPI and Reviewing Client Flows Before Implementation

## 1. Objectives and Deliverables

A REST API may work properly on the server yet still be painful to integrate if clients have to guess field names, error codes, pagination mechanics, or retry behavior. This exercise puts the **API contract and client behavior** on the review table before the Java/Spring team begins implementation. This is an integrated exercise for the **INTEGRATION_API_REST** module: designing APIs around resources, URIs, HTTP methods and status codes; combining data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing.

After this exercise, learners should be able to:

1. Translate business requirements into resources, endpoints, and HTTP status codes with clear rationale.
2. Write an OpenAPI 3.1 specification describing requests/responses, schemas, headers, security, and errors.
3. Trace the end-to-end path of a real client, including branches for timeouts, retries, expired tokens, version conflicts, and pagination.
4. Propose contract tests along with readiness criteria to decide whether the API is ready for implementation.

**Deliverables to submit**: `openapi.yaml` file, `client-flow.md` sequence/diagram, an HTTP scenario matrix, and review minutes documenting agreed points, items needing changes, and owners. Below is a reference solution you can use as a benchmark; when doing the exercise, try drafting your own contract before reading the sample specification.

## 2. Business Scenario and Scope

A shopping application has the following flow: an authenticated user creates a **draft order** from a list of SKUs, reviews the order, updates the shipping address, confirms the order, and views order history. The server calculates prices and totals; the client only sends SKUs and quantities. Users may only view/edit their own orders.

Rules agreed for the exercise:

| Rule | Contract to express |
| --- | --- |
| Create order | `POST /v1/orders` accepts `items` and `shippingAddress`, returns `201 Created`, `Location`, order body, and `ETag`. Initial order has `status=draft`. |
| Deduplication | Client sends `Idempotency-Key` on POST. Same user, method, URI, key, and same payload within a 24-hour window returns the original result; reusing the key with a different payload returns `409`. |
| Read order | `GET /v1/orders/{orderId}` returns `200` with `ETag`; supports `If-None-Match` to return `304` when the representation has not changed. |
| Edit order | `PATCH /v1/orders/{orderId}` uses `application/merge-patch+json` and requires `If-Match` (strong ETag). Updates address while `draft` or transitions `draft → confirmed`; processed atomically. |
| Concurrency | Missing `If-Match`: `428`; stale version: `412`; invalid state transition or order no longer editable: `409`. |
| Order history | `GET /v1/orders?limit=20&cursor=...` returns `data` and `nextCursor` (null at end); cursor is an opaque string, not a page number. |
| Security | Bearer token; `401` when unauthenticated, `403` when lacking functional permission, `404` when not found or when concealing existence of a specific order. |
| Errors and limits | Returns `application/problem+json`; `400` for malformed syntax/input, `422` for syntactically valid data failing business validation, `429` with `Retry-After` on rate limiting. |

**Exercise boundaries:** do not design payments, inventory reservation, email, or actual shipping. Those capabilities require separate contracts. Examples use `VND`, with prices in minor currency units to avoid floating-point errors when summing money.

### Resource Decisions Before Writing YAML

| Need | Resource and method | Why |
| --- | --- | --- |
| Create new order | `POST /v1/orders` | Server assigns ID and creates the resource. |
| List orders | `GET /v1/orders` | Queries a paginated collection. |
| View order | `GET /v1/orders/{orderId}` | Identifies a specific resource. |
| Change address / confirm | `PATCH /v1/orders/{orderId}` | Partially updates resource state, protected by version control. |

URIs use **plural nouns**. Do not create paths like `/createOrder`, `/updateAddress`, or `/confirmOrder` for these operations. Business state lives in the order representation and state transition rules.

## 3. Reference OpenAPI 3.1 Specification

Save the following as `openapi.yaml`. This is a design contract, not proof that the server is already implemented correctly. In a real project, add your domain, retention policies, and examples as agreed by both teams.

~~~yaml
openapi: 3.1.0
info:
  title: Order Draft API
  version: 1.0.0
  description: API for creating, reading, updating, and confirming a user's orders.
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []
tags:
  - name: Orders
    description: Orders belonging to the authenticated user

paths:
  /v1/orders:
    post:
      tags: [Orders]
      operationId: createOrder
      summary: Create a draft order
      description: >
        Idempotency-Key is stored for 24 hours per principal, method, and URI.
        Same key and payload returns the same status, body, and result headers;
        same key with a different payload returns 409.
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
            example:
              items:
                - sku: BOOK-JAVA
                  quantity: 2
              shippingAddress:
                recipientName: Nguyen An
                street: 12 Nguyen Hue
                city: Ho Chi Minh City
      responses:
        '201':
          description: Order created; valid replay returns the initial creation result
          headers:
            Location:
              description: URI of the newly created order
              schema:
                type: string
                format: uri-reference
            ETag:
              $ref: '#/components/headers/ETag'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
              example:
                id: 9e2c9e3e-73b4-45bb-b5c4-9f8d4c2f1438
                status: draft
                currency: VND
                items:
                  - sku: BOOK-JAVA
                    quantity: 2
                    unitPriceMinor: 150000
                    lineTotalMinor: 300000
                totalAmountMinor: 300000
                shippingAddress:
                  recipientName: Nguyen An
                  street: 12 Nguyen Hue
                  city: Ho Chi Minh City
                createdAt: '2026-11-18T08:00:00Z'
                updatedAt: '2026-11-18T08:00:00Z'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Problem'
        '409':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/RateLimited'
    get:
      tags: [Orders]
      operationId: listOrders
      summary: List orders belonging to the user
      description: >
        Sorted by updatedAt descending, then id descending to break ties
        at identical timestamps. Cursor is opaque; clients must not parse it.
      parameters:
        - name: limit
          in: query
          description: Page size
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          description: Cursor returned by the previous page
          schema:
            type: string
            minLength: 1
      responses:
        '200':
          description: A page of orders; data array may be empty
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/RateLimited'

  /v1/orders/{orderId}:
    parameters:
      - $ref: '#/components/parameters/OrderId'
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Get an order and its current version
      parameters:
        - name: If-None-Match
          in: header
          description: Client's current ETag to revalidate the representation
          schema:
            type: string
      responses:
        '200':
          description: Order details
          headers:
            ETag:
              $ref: '#/components/headers/ETag'
            Cache-Control:
              description: Private cache only and must revalidate before reuse
              schema:
                type: string
              example: private, no-cache
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '304':
          description: Unchanged relative to If-None-Match; no body
          headers:
            ETag:
              $ref: '#/components/headers/ETag'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Problem'
        '404':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/RateLimited'
    patch:
      tags: [Orders]
      operationId: patchOrder
      summary: Change address or confirm a draft order
      description: >
        Only draft orders may be edited. Can update shippingAddress or set
        status=confirmed. The server applies the entire patch atomically.
      parameters:
        - $ref: '#/components/parameters/IfMatch'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              $ref: '#/components/schemas/PatchOrder'
            example:
              shippingAddress:
                recipientName: Nguyen An
                street: 21 Le Loi
                city: Ho Chi Minh City
      responses:
        '200':
          description: Updated order
          headers:
            ETag:
              $ref: '#/components/headers/ETag'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Problem'
        '404':
          $ref: '#/components/responses/Problem'
        '409':
          $ref: '#/components/responses/Problem'
        '412':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
        '428':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/RateLimited'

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
      schema:
        type: string
        format: uuid
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      description: Unique key for one order-creation intent, e.g. a UUID
      schema:
        type: string
        minLength: 8
        maxLength: 128
    IfMatch:
      name: If-Match
      in: header
      required: true
      description: Strong ETag obtained from the latest GET/POST/PATCH
      schema:
        type: string
  headers:
    ETag:
      description: Strong entity tag of the current order representation
      schema:
        type: string
  responses:
    Problem:
      description: API error, see HTTP status and code field
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unauthorized:
      description: Missing or unacceptable authentication credentials
      headers:
        WWW-Authenticate:
          schema:
            type: string
          example: Bearer
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    RateLimited:
      description: Rate limit exceeded
      headers:
        Retry-After:
          description: Number of seconds or HTTP-date before retrying
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
  schemas:
    Address:
      type: object
      additionalProperties: false
      required: [recipientName, street, city]
      properties:
        recipientName:
          type: string
          minLength: 1
          maxLength: 120
        street:
          type: string
          minLength: 1
          maxLength: 240
        city:
          type: string
          minLength: 1
          maxLength: 120
    CreateOrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 99
    CreateOrder:
      type: object
      additionalProperties: false
      required: [items, shippingAddress]
      properties:
        items:
          type: array
          minItems: 1
          maxItems: 50
          items:
            $ref: '#/components/schemas/CreateOrderItem'
        shippingAddress:
          $ref: '#/components/schemas/Address'
    PatchOrder:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        shippingAddress:
          $ref: '#/components/schemas/Address'
        status:
          type: string
          enum: [confirmed]
    OrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity, unitPriceMinor, lineTotalMinor]
      properties:
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
        unitPriceMinor:
          type: integer
          minimum: 0
        lineTotalMinor:
          type: integer
          minimum: 0
    Order:
      type: object
      additionalProperties: false
      required: [id, status, currency, items, totalAmountMinor,
                 shippingAddress, createdAt, updatedAt]
      properties:
        id:
          type: string
          format: uuid
          readOnly: true
        status:
          type: string
          enum: [draft, confirmed]
        currency:
          type: string
          const: VND
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
        totalAmountMinor:
          type: integer
          minimum: 0
          readOnly: true
        shippingAddress:
          $ref: '#/components/schemas/Address'
        createdAt:
          type: string
          format: date-time
        updatedAt:
          type: string
          format: date-time
    OrderSummary:
      type: object
      additionalProperties: false
      required: [id, status, totalAmountMinor, updatedAt]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [draft, confirmed]
        totalAmountMinor:
          type: integer
          minimum: 0
        updatedAt:
          type: string
          format: date-time
    OrderPage:
      type: object
      additionalProperties: false
      required: [data, nextCursor]
      properties:
        data:
          type: array
          items:
            $ref: '#/components/schemas/OrderSummary'
        nextCursor:
          type: [string, 'null']
          description: null if there are no more pages
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
          description: Stable business error code for clients
        traceId:
          type: string
          description: Trace identifier; contains no sensitive data
~~~

**What OpenAPI alone cannot guarantee:** schema validation tools cannot prove that "the same key does not create two orders," ownership access control, PATCH atomicity, state transition preconditions, or ETag correctness. These rules must be stated in descriptions, integration tests, and server code. In addition, `format: uuid` and `format: date-time` may be handled differently by validators; choose a consistent validation tool and configuration.

## 4. End-to-End Client Flow Review

Before writing controllers, both teams walk through the following diagram; every arrow should map to at least one operation in OpenAPI:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant A as Order API
    U->>C: Select SKU and enter address
    C->>C: Generate and store key for order-creation intent
    C->>A: POST /v1/orders + Bearer + Idempotency-Key
    A-->>C: 201 + Location + ETag "ord-1" + Order(draft)
    C->>A: GET /v1/orders/{id}
    A-->>C: 200 + ETag "ord-1" + Order(draft)
    U->>C: Change address
    C->>A: PATCH /v1/orders/{id} + If-Match "ord-1"
    A-->>C: 200 + ETag "ord-2" + Order(draft)
    U->>C: Confirm
    C->>A: PATCH /v1/orders/{id} + If-Match "ord-2"
    A-->>C: 200 + ETag "ord-3" + Order(confirmed)
    C->>A: GET /v1/orders?limit=20
    A-->>C: 200 + data + nextCursor
~~~

### Reading a Real HTTP Exchange

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 8eaa68e1-39fb-451b-9317-9908d9c40fd4

{"items":[{"sku":"BOOK-JAVA","quantity":2}],"shippingAddress":{"recipientName":"Nguyen An","street":"12 Nguyen Hue","city":"Ho Chi Minh City"}}

HTTP/1.1 201 Created
Location: /v1/orders/9e2c9e3e-73b4-45bb-b5c4-9f8d4c2f1438
ETag: "ord-1"
Content-Type: application/json

{"id":"9e2c9e3e-73b4-45bb-b5c4-9f8d4c2f1438","status":"draft","currency":"VND","items":[{"sku":"BOOK-JAVA","quantity":2,"unitPriceMinor":150000,"lineTotalMinor":300000}],"totalAmountMinor":300000,"shippingAddress":{"recipientName":"Nguyen An","street":"12 Nguyen Hue","city":"Ho Chi Minh City"},"createdAt":"2026-11-18T08:00:00Z","updatedAt":"2026-11-18T08:00:00Z"}
~~~

To update the address, the client sends `PATCH` with `Content-Type: application/merge-patch+json`, `If-Match: "ord-1"`, and a body containing only the full `shippingAddress`. The server returns the new representation along with the new ETag. The client uses the new ETag when confirming with body `{"status":"confirmed"}`. With JSON Merge Patch, `null` means removing a field; this contract does not allow deleting required fields, so the client must not send `null` to "delete the address."

**Distinguishing the two conditional headers:** `If-None-Match` is used on GET to avoid re-downloading an unchanged representation (`304` with no body); `If-Match` is used on PATCH to avoid overwriting a newer version (`412` if the ETag does not match). Clients must not construct or guess ETags themselves.

### Error Branching

| Situation observed by client | Correct client action | Server expectation |
| --- | --- | --- |
| POST sent but connection dropped; unknown if order was created | Keep the **same** `Idempotency-Key` and payload to retry within the contract window; do not generate a new key | Return the result of the first POST; do not create a second order |
| POST with same key but different body | Generate a new key only when the user genuinely creates a new order intent; report a logic bug on accidental reuse | `409` with an error code distinguishing same-key different-payload |
| Access token expired | Attempt to obtain a valid token via the agreed login/refresh flow and retry within client policy limits | `401` and `WWW-Authenticate`; do not turn into `403` |
| User lacks functional permission | Show unauthorized message; do not retry with the same permission | `403` |
| Reading non-existent ID or another user's ID | Show "not found"; do not reveal the order owner | `404` per agreed security policy |
| PATCH missing `If-Match` | Fetch details and ETag again, then ask the user to confirm changes | `428 Precondition Required` |
| PATCH with stale ETag | GET the order again, compare new data, let user decide whether to submit a new change | `412 Precondition Failed`, do not overwrite data |
| Order already confirmed and user attempts to edit address | Lock edit action and display current status | `409 Conflict` with business error code |
| SKU unavailable, quantity fails rules | Display the issue on the corresponding line item | `422 Unprocessable Content` with safe error details |
| Client sends broken JSON, invalid query limit | Fix request; do not retry verbatim | `400 Bad Request` |
| GET with matching `If-None-Match` | Use cached representation, only when that cached copy is actually still available | `304 Not Modified`, no body |
| `429` or transient server error | For `429`, respect `Retry-After`; use backoff with jitter and bounded attempts; for PATCH with unknown outcome, GET to reconcile before resending | Server does not induce unbounded client retries; returns traceable errors |

Note: keep the `Idempotency-Key` across retries of the same order-creation intent. After receiving confirmation or after the 24-hour window expires, the client must have a reconciliation strategy using known resources/orders before creating a new intent. Never assume any `POST` is idempotent without a contract like this one.

## 5. Contract and Compatibility Review Before Writing Java/Spring

Hold a review session with at least client, backend, and QA representatives. Go through the OpenAPI document, diagrams, and HTTP examples; for each row below, record **PASS**, **NEEDS CHANGE**, or **OPEN QUESTION**, along with the decision.

| Review area | Questions that must be answered |
| --- | --- |
| Resources and HTTP | Are URIs consistent? Does `POST` return `201`/`Location`? Does `GET` have no side effects? Is `PATCH` handled atomically? |
| Schemas and data | Which fields are required, what are max element counts, is `null` allowed? Does the client send prices or does the server compute them? |
| State policy | Which transitions are valid? What is the effect of confirming twice? How does `409` differ from `412`? |
| Retry and concurrency | Where are keys generated/stored, what is their scope and TTL? Does ETag change on every update? On PATCH timeout, how does the client reconcile? |
| Pagination | Default/max limit? How is cursor bound to user and filters? When orders are created/updated between pages, how are duplicates or omissions accepted? |
| Security | How is ownership checked in the backend? Could tokens appear in query strings/logs? Is leaking another account's order prevented? |
| Caching and errors | Does `304` have a body? Are cache headers appropriate for personal data? Do errors include `application/problem+json`, `code`, `traceId` without leaking sensitive info? |
| Client operations | Are timeouts, retry budgets, `Retry-After` handling, offline UX, and screen state transitions finalized? |
| Compatibility | Do schema changes break older clients? Is there a deprecation/versioning notice mechanism and matching SDK/mock example updates? |

Specifically for cursor pagination, the sample spec fixes ordering and the meaning of `nextCursor`; **stability when data mutates between page fetches remains an open decision**. You must choose one model (consistent snapshot, or near-real-time list allowing duplicates/omissions), document it in the contract, and write matching tests. At minimum, clients should deduplicate by `id`; this alone does not recover skipped records.

### Sample Critique: Catching 5 Flaws Before Implementation

Suppose a team receives a flawed proposal: `POST /createOrder` accepts no idempotency key; `PATCH` takes no `If-Match`; the server returns all errors as `200 {"success":false}`; the order list only uses `page=1` with no defined sort; any user can read another user's order by ID. Fix the contract and explain the risks:

1. `POST` without an idempotency key can create duplicate orders after a timeout.
2. `PATCH` without version control can overwrite changes from another device.
3. HTTP `200` for errors breaks HTTP semantics, retry logic, alerting, and client generators.
4. Pagination without deterministic sorting produces irreproducible results when data changes.
5. Missing per-resource authorization is an object-level authorization flaw; a valid token does not grant read access to every order.

## 6. Pre- and Post-Implementation Test Plan

**Before the server exists:** use an OpenAPI lint/validation tool to catch syntax and reference issues, spin up a mock server from the spec, and generate sample requests or a trial SDK. For example, if the project uses Redocly CLI:

~~~bash
npx @redocly/cli lint openapi.yaml
~~~

Once the Java/Spring server exists, turn each behavior into contract/integration tests with an isolated database and tokens for at least two accounts. A minimum test suite can be structured as follows:

| Test ID | Setup and action | Passing criteria |
| --- | --- | --- |
| CT-01 | POST valid body and new key | `201`, `Location` resolves to GET `200`, body matches schema, strong ETag present |
| CT-02 | Repeat POST with same key and payload (including simulated lost response) | Same result and only one order in the DB |
| CT-03 | Repeat key but change quantity | `409`, still only one order |
| CT-04 | Two clients GET same ETag; A PATCHes successfully, B PATCHes with old ETag | A gets new ETag, B gets `412`, A's data is not overwritten |
| CT-05 | PATCH without `If-Match` | `428`, data unchanged |
| CT-06 | Confirm order, then edit address | Confirmation succeeds; editing after confirmation returns `409` |
| CT-07 | GET with `If-None-Match` equal to current ETag | `304`, no body |
| CT-08 | Missing/expired token; token lacking permission; user B reads A's order | Handled as `401`, `403` when appropriate, `404` for concealed ID; no data leakage |
| CT-09 | List with `limit=2`, traverse until `nextCursor=null` | Enforces agreed limit/order, cursor works, no other account's orders leaked |
| CT-10 | Malformed JSON, business-invalid data, rate limit | Returns `400`, `422`, `429` with documented media types/headers |
| CT-11 | Compare actual responses against OpenAPI using contract testing | No unexpected response fields, wrong types, wrong status codes, or missing required headers |

An idempotency test must verify **database side effects**, not just check that both responses returned `201`. An authorization test must use **two genuinely different principals** to catch ID-based access vulnerabilities. Retry testing must simulate response loss **after the server has committed**, since that is the case most likely to produce duplicate orders.

### Submission Items and Self-Assessment Rubric

| Category | Max points | Required evidence |
| --- | ---: | --- |
| Resources, HTTP methods, statuses, lifecycle | 20 | Decision table and API paths with rationale |
| Valid OpenAPI, schemas, and examples | 25 | Lints cleanly; schemas/headers/security/responses consistent |
| Success and failure client flows | 25 | Diagrams; actionable retry/token/ETag/cursor handling |
| Security and consistency | 15 | Ownership, idempotency, concurrency rules, no data leakage |
| Pre-implementation testing and review | 15 | Test cases, mock/contract checks, list of open questions |
| **Total** | **100** | |

Proceed to implementation only when no open questions remain that affect how clients call the API: at minimum, status meanings, idempotency key TTL, PATCH timeout behavior, per-order security, and pagination stability must be settled. Changes made after the review must be updated across OpenAPI, client docs, and test cases in a single reviewable change.

## 7. Self-Check Questions

1. Why can resending the same payload with a **new key** after a POST timeout cause a serious bug?
2. When GET returns `304`, what condition must the client satisfy before using its cached data?
3. What is the difference in meaning and client handling among `409`, `412`, and `428`?
4. Why does declaring `bearerAuth` in OpenAPI still not prove per-order ownership authorization exists?
5. If `nextCursor` is non-null while a new order is inserted at the top of the list, what must the contract specify so clients do not draw wrong conclusions?
6. Which test distinguishes a server that merely returns formatted responses from one that truly prevents duplicate orders?

**Reference answers:** (1) a new key may be interpreted as a new intent; (2) the client must hold a corresponding cached representation that is still valid and properly scoped; (3) `409` is a business/key rule conflict, `412` is a failed ETag precondition, `428` is a missing required precondition; (4) authentication differs from resource-level authorization; (5) cursor consistency semantics under data mutations must be specified; (6) testing DB record counts/side effects under post-commit retries.

# Finalizing Specifications, Examples, and Test Criteria for Integration Handoff

An API can work cleanly in development and still fail when connected to another system: two teams assume different currency units, one waits for `201 Created` while the other returns `200 OK`, or a redelivered webhook causes the receiver to record a transaction twice. To hand off an integration, implicit assumptions must become **a contract that can be read, executed, and verified**.

Within the **INTEGRATION_API_FUNDAMENTALS** module on designing APIs as communication contracts between systems, this lesson belongs to the **Comprehensive Case Studies and API Contract Review** chapter. We combine request–response models, HTTP semantics, data formats, error handling, versioning, compatibility, security, reliability, and performance to assemble an **integration handoff package**. The desired outcome is not just a tidy OpenAPI file, but shared agreement between provider and consumer on: *what is sent, what is received, when errors occur, how retries work, and what evidence proves handoff acceptance?*

## 1. Scenario and Handoff Scope

Suppose **Order Service** exposes an API to a **partner's ERP system** to create and look up orders. When an order's status changes, Order Service sends a webhook to the ERP. This is a hypothetical scenario; `example.com` domains, limit values, and timestamps are illustrative only and must be replaced with project-approved values in real deployments.

Scope of the `v1` handoff package:

| Business flow | Contract | Initiator | Purpose |
| --- | --- | --- | --- |
| Create order | `POST /v1/orders` | ERP → Order Service | Create an order using ERP's reference ID without duplicating on retry |
| Look up order | `GET /v1/orders/{orderId}` | ERP → Order Service | Retrieve status and total amount for one order |
| Receive order status | Webhook `order.status_changed` | Order Service → ERP | Push status updates so ERP syncs asynchronously |

Sample business rules requiring mutual confirmation:

- Each client supplies a unique `externalReference` per order. One reference must never accidentally create two separate orders.
- `currency` within this example accepts `VND` only. All `*Minor` fields are **integers in the smallest currency unit**; for VND here, `150000` represents 150,000 VND. Never pass `float` decimals for money calculations.
- An order contains 1 to 100 line items. Ignoring discounts/taxes/fees in this example, `totalMinor = Σ(quantity × unitPriceMinor)`.
- `status` uses only `CREATED`, `CONFIRMED`, `CANCELLED`. Adding new statuses requires reviewing client enum compatibility.
- Timestamps use ISO 8601 with timezone offset, e.g., `2026-11-27T08:00:00Z`.
- Authorization is scoped by client/tenant; one tenant's ERP must never access another tenant's orders.

**Out of scope for this example:** payments, inventory, refunds, pagination, and updates via `PATCH`. If a real project includes those flows, add them to the handoff package before acceptance; never assume they are implicitly covered by this spec.

## 2. Structure of the Handoff Package

A handoff package contains at least six components linked by contract version and test-case IDs:

| Component | Minimum content | Primary audience |
| --- | --- | --- |
| **Machine-readable spec** | OpenAPI, URIs, HTTP methods, security, schemas, parameters, responses, errors, webhooks | Developers, CI, client/mock generators |
| **Business conventions** | Currency units, statuses, uniqueness, idempotency, timestamps, access rights | Business analysts, backend, ERP teams |
| **Executable examples** | Success, error, retry, webhook, and signature request/response samples | Integrators, QA |
| **Acceptance test suite** | Test IDs, preconditions, actions, expected outcomes, evidence | QA and representatives of both systems |
| **Environment & ops guide** | Sandbox, token issuance, test data, endpoint config, rate limits, timeouts, logging, incident contacts | DevOps, security, operations |
| **Decision / sign-off record** | Spec version, agreed changes, exceptions, test results, approver signatures | API owner and integration owner |

Specs, examples, and tests **must speak the same language**. If OpenAPI declares `totalMinor` as an integer while an example returns `"150000"` or a test expects `150000.0`, the handoff package fails review.

```mermaid
flowchart LR
    A["Business rules"] --> B["OpenAPI + webhook contract"]
    B --> C["Mock / sandbox environment"]
    B --> D["Request-response examples"]
    B --> E["Contract tests"]
    C --> F["Testing with real ERP"]
    D --> F
    E --> G["Acceptance sign-off record"]
    F --> G
    G --> H["Monitored release"]
```

## 3. OpenAPI Specification as the Handoff Foundation

The example below uses **OpenAPI 3.1** to describe two endpoints and one webhook consistently. This represents the contents of a sample `openapi-orders-v1.yaml` file; replace hostnames, auth server URLs, and operational policies for your real environment.

```yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
  description: Sample API to create and look up orders for ERP integration
servers:
  - url: https://sandbox.api.example.com
    description: Sandbox environment
  - url: https://api.example.com
    description: Production environment
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      security:
        - OrderOAuth: [orders:write]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Stable key for a single order-creation intent
          schema:
            type: string
            minLength: 1
            maxLength: 128
        - name: X-Correlation-Id
          in: header
          required: false
          schema:
            type: string
            minLength: 1
            maxLength: 64
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            example:
              externalReference: ERP-2026-1042
              currency: VND
              items:
                - sku: SKU-A
                  quantity: 2
                  unitPriceMinor: 75000
      responses:
        '201':
          description: Order created; valid retries may replay the same result
          headers:
            Location:
              description: URI of the newly created resource
              schema:
                type: string
            X-Correlation-Id:
              description: Request correlation identifier
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
              example:
                id: ord_1024
                externalReference: ERP-2026-1042
                status: CREATED
                currency: VND
                totalMinor: 150000
                items:
                  - sku: SKU-A
                    quantity: 2
                    unitPriceMinor: 75000
                createdAt: '2026-11-27T08:00:00Z'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          $ref: '#/components/responses/Problem'
        '403':
          $ref: '#/components/responses/Problem'
        '409':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/Problem'
        '500':
          $ref: '#/components/responses/Problem'
        '503':
          $ref: '#/components/responses/Problem'
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Look up an order by ID
      security:
        - OrderOAuth: [orders:read]
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 64
        - name: X-Correlation-Id
          in: header
          required: false
          schema:
            type: string
            minLength: 1
            maxLength: 64
      responses:
        '200':
          description: Order details
          headers:
            X-Correlation-Id:
              description: Request correlation identifier
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          $ref: '#/components/responses/Problem'
        '403':
          $ref: '#/components/responses/Problem'
        '404':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/Problem'
        '500':
          $ref: '#/components/responses/Problem'
        '503':
          $ref: '#/components/responses/Problem'
webhooks:
  orderStatusChanged:
    post:
      operationId: receiveOrderStatusChanged
      summary: Order Service pushes order status to ERP
      parameters:
        - name: X-Webhook-Timestamp
          in: header
          required: true
          schema:
            type: string
        - name: X-Webhook-Signature
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/OrderStatusEvent'
      responses:
        '204':
          description: ERP accepted the event for processing
        '401':
          description: Invalid webhook signature
        '500':
          description: ERP temporarily unable to ingest event
components:
  securitySchemes:
    OrderOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.com/oauth2/token
          scopes:
            orders:read: Read authorized orders
            orders:write: Create authorized orders
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [externalReference, currency, items]
      properties:
        externalReference:
          type: string
          minLength: 1
          maxLength: 64
        currency:
          type: string
          enum: [VND]
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderItem'
    OrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity, unitPriceMinor]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 10000
        unitPriceMinor:
          type: integer
          minimum: 0
          maximum: 999999999999
    Order:
      type: object
      required:
        - id
        - externalReference
        - status
        - currency
        - totalMinor
        - items
        - createdAt
      properties:
        id:
          type: string
          example: ord_1024
        externalReference:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
        currency:
          type: string
          enum: [VND]
        totalMinor:
          type: integer
          minimum: 0
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
        createdAt:
          type: string
          format: date-time
    OrderStatusEvent:
      type: object
      required: [eventId, type, occurredAt, data]
      properties:
        eventId:
          type: string
        type:
          type: string
          const: order.status_changed
        occurredAt:
          type: string
          format: date-time
        data:
          type: object
          required: [id, externalReference, status]
          properties:
            id:
              type: string
            externalReference:
              type: string
            status:
              type: string
              enum: [CREATED, CONFIRMED, CANCELLED]
    Problem:
      type: object
      required: [type, title, status, detail, code, correlationId]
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
        code:
          type: string
        correlationId:
          type: string
  responses:
    Problem:
      description: Error structured per application/problem+json
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
```

This is a **complete sample specification within the three defined flows**, yet does not replace deployment details agreed outside OpenAPI such as idempotency key retention, webhook retry schedules, credential contacts, and operational SLOs. Those policies are defined in the following sections and must tie to the same contract version.

### Decisions to lock during schema review

- **Names and types:** Distinguish `integer` vs. `string`, `required` vs. optional, omitted vs. `null`. Do not add `nullable: true` in OpenAPI 3.1; express nullability via JSON Schema such as `type: [string, 'null']`.
- **Values and bounds:** `items` accepts 1–100 elements; `quantity` runs 1 to 10,000; `unitPriceMinor` is non-negative. Verify payload limits and max `totalMinor` to avoid integer overflow in client languages.
- **Statuses and ordering:** Publish supported enums and valid transitions, e.g., `CREATED → CONFIRMED` or `CREATED → CANCELLED`. Never add statuses without evaluating active clients.
- **Extensible responses:** Clients should ignore new fields that preserve existing semantics; providers still evaluate compatibility impact before adding fields or enums.
- **Identifiers:** `id` is server-generated by Order Service; `externalReference` is ERP-supplied. The two never substitute for each other.
- **Authorization:** `orders:read` and `orders:write` scopes are declared per operation; beyond scopes, enforce tenant/order-level authorization.
- **Errors:** Unified `Problem` structure where HTTP status and `code` reflect the real cause. Never flatten every error into HTTP `200` with `"success": false`.

## 4. Request–Response Examples as a Verification Reference

Examples must match schema data exactly; tokens and endpoints below are simulated.

### 4.1. Successful order creation

```http
POST /v1/orders HTTP/1.1
Host: sandbox.api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-erp-2026-1042
X-Correlation-Id: trace-6f5a
```

```json
{
  "externalReference": "ERP-2026-1042",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-A",
      "quantity": 2,
      "unitPriceMinor": 75000
    }
  ]
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_1024
X-Correlation-Id: trace-6f5a
```

```json
{
  "id": "ord_1024",
  "externalReference": "ERP-2026-1042",
  "status": "CREATED",
  "currency": "VND",
  "totalMinor": 150000,
  "items": [
    {
      "sku": "SKU-A",
      "quantity": 2,
      "unitPriceMinor": 75000
    }
  ],
  "createdAt": "2026-11-27T08:00:00Z"
}
```

`Location` gives the client the lookup URI for the newly created order. Upon receiving `201`, ERP should persist `id` alongside `externalReference` for reconciliation and webhook handling.

### 4.2. Order lookup

```http
GET /v1/orders/ord_1024 HTTP/1.1
Host: sandbox.api.example.com
Authorization: Bearer <access-token>
Accept: application/json
X-Correlation-Id: trace-6f5b
```

When found within authorized scope, the server returns `200 OK` and a schema-compliant `Order`. If missing or belonging to another tenant whose existence must not be disclosed, per this example's policy the server returns `404 Not Found`; clients must never infer order ownership from error differences.

### 4.3. Structured business error

Suppose ERP sends a validly formatted SKU that is no longer available for sale. The JSON is valid, yet violates business rules:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Correlation-Id: trace-6f5c
```

```json
{
  "type": "https://docs.example.com/errors/sku-unavailable",
  "title": "Unprocessable order",
  "status": 422,
  "detail": "SKU-A is not available for ordering.",
  "instance": "/v1/orders",
  "code": "SKU_UNAVAILABLE",
  "correlationId": "trace-6f5c"
}
```

ERP must branch on **HTTP `status` and stable `code`**, never parsing `detail` prose. `detail` is diagnostic text subject to wording changes. Error details must never expose internal state or another tenant's data.

### 4.4. Distinguishing error categories and client actions

| HTTP | When used in the sample contract | Expected ERP behavior |
| --- | --- | --- |
| `400 Bad Request` | Malformed JSON, missing required fields, wrong types | Fix payload; do not retry verbatim |
| `401 Unauthorized` | Missing, expired, or invalid token | Obtain valid token then resend per auth policy |
| `403 Forbidden` | Valid token lacking required scope/permission | Stop and request proper permissions |
| `404 Not Found` | Order nonexistent or concealed outside authorized scope | Check ID and permissions; do not probe other tenants |
| `409 Conflict` | Idempotency key reused with different payload, or duplicate business reference | Reconcile intent; never mint a new key to blind-retry |
| `422 Unprocessable Content` | Structurally valid payload violating business rules | Fix data/business state before resending |
| `429 Too Many Requests` | Rate limit exceeded | Slow down; honor `Retry-After` if present |
| `500 Internal Server Error` | Unexpected server error | Check transaction status before retrying creation |
| `503 Service Unavailable` | Dependency temporarily unavailable | Retry with backoff, attempt caps, and idempotency |

The contract must clarify `Retry-After` behavior on `429/503` when supplied (either integer seconds or an HTTP-date). Never promise that every transient error heals on immediate retry.

## 5. Two Operational Clauses Commonly Missed

### 5.1. Idempotency during order creation

Within the example contract, the API applies this policy:

1. ERP generates one `Idempotency-Key` per **order-creation intent** and reuses that exact key on retries, never minting a new key after a timeout.
2. Order Service stores `(client_id, Idempotency-Key)` alongside a normalized request fingerprint and outcome, retained for **at least 72 hours** per sample agreement.
3. Retrying the same key and payload within retention returns **the same order and `201 Created` result** without creating a second record.
4. Reusing the key with a different payload returns `409 Conflict` (example code `IDEMPOTENCY_KEY_REUSED`).
5. `externalReference` still enforces per-client uniqueness. Reusing an existing reference under a different idempotency key creates no new order and returns `409` for ERP reconciliation.
6. After key retention expires, ERP must never assume retries are safe: first reconcile via saved references or agreed support workflows.

"72 hours" is a **business decision in this hypothetical scenario**, not an HTTP or OpenAPI default. Real projects size retention around outage windows, batch schedules, recovery workflows, and data policies.

Critical test: submit an order creation, simulate a dropped response, and resend with the exact same key. Pass requires **one order** with the exact same ID, not merely two `201` responses.

### 5.2. Asynchronous webhooks

Example webhook Order Service sends to ERP's registered endpoint:

```http
POST /integrations/order-events HTTP/1.1
Host: erp.example.com
Content-Type: application/json
X-Webhook-Timestamp: 1795766470
X-Webhook-Signature: sha256=<hex-hmac-sha256>
```

```json
{
  "eventId": "evt_9001",
  "type": "order.status_changed",
  "occurredAt": "2026-11-27T08:01:00Z",
  "data": {
    "id": "ord_1024",
    "externalReference": "ERP-2026-1042",
    "status": "CONFIRMED"
  }
}
```

*Note:* `X-Webhook-Timestamp` must match the send time of that specific webhook attempt. The value above illustrates format only; in implementation, timestamp and signature are generated together for each delivery.

Webhook security rules must be explicit, e.g.:

```text
signedPayload = UTF8(timestamp + "." + rawRequestBody)
signature = HMAC_SHA256(subscriptionSecret, signedPayload)
header = "sha256=" + lowercaseHex(signature)
```

ERP verifies signatures over **raw body bytes** prior to JSON parsing or transformation, compares digests using timing-safe comparison, and rejects timestamps outside the agreed anti-replay window (e.g., ±5 minutes with synchronized clocks). Every redelivery carries a fresh timestamp and matching signature. Signing secrets are scoped per subscription, rotated on schedule, and excluded from logs.

Illustrative delivery policy:

- ERP responds `204 No Content` after **durably persisting** the event for processing; it need not finish synchronous business updates inside the webhook HTTP connection.
- On timeout or non-`2xx` responses, Order Service retries with backoff up to agreed attempt/time limits (e.g., 24 hours before moving to manual handling).
- Delivery is **at-least-once**: the same `eventId` can arrive multiple times. ERP must deduplicate by `eventId`.
- Never assume ordered arrival. When an older event arrives after a newer one, ERP applies version/state rules or `GET`s current state.
- Receiving `204` confirms durable receipt/storage, not completion of all ERP workflows.
- Reconcile undelivered events and provide a safe replay path.

`POST /v1/orders` success and webhook delivery are independent outcomes. Handoff requires testing dropped webhooks, duplicates, out-of-order arrivals, and bad signatures.

## 6. Turning Specifications Into Measurable Test Criteria

Good test criteria state **preconditions, actions, exact outcomes, and verification evidence**. "API is stable" cannot be signed off; "valid request returns `201` matching schema, and same-key retry leaves exactly one order" is verifiable.

### Requirement → Test → Evidence Matrix

| ID | Contract requirement | Test action | PASS condition |
| --- | --- | --- | --- |
| `CT-01` | Valid order creation | POST with `orders:write` token, new key, sample payload | `201`, `Location` present, `Order` matches schema, `totalMinor = 150000` |
| `CT-02` | Order lookup | GET ID returned from `CT-01` with `orders:read` | `200`, ID and reference match, schema-valid |
| `CT-03` | Same-intent idempotency | Repeat `CT-01` POST with same key and payload | Same ID and `201` result; system holds only one order |
| `CT-04` | Same key, different intent | POST same key with altered `quantity` | `409` with stable error code; no new order created |
| `CT-05` | Unique business reference | POST existing `externalReference` with a new key | `409`; no duplicate record created |
| `CT-06` | JSON/schema validation | Send malformed JSON, missing `items`, or wrong `quantity` type | `400`, `application/problem+json` identifying the issue |
| `CT-07` | Business validation | Send format-valid SKU unavailable for sale | `422` and `code = SKU_UNAVAILABLE` |
| `CT-08` | Authentication | Send request missing or using invalid token | `401`, no resource created/accessed |
| `CT-09` | Authorization | Send token lacking required scope | `403`; no unauthorized access |
| `CT-10` | Tenant isolation | GET an order ID belonging to another tenant | `404` per sample policy; zero order data leaked |
| `CT-11` | Valid webhook | Transition order status; receive signed event | Signature verified, event stored, `204` returned |
| `CT-12` | Duplicate webhook | Deliver same `eventId` twice | ERP applies business side effect once only |
| `CT-13` | Forged / replayed webhook | Invalid signature or expired timestamp | ERP rejects; never stores as valid event |
| `CT-14` | Late / out-of-order webhook | Deliver older status after newer status | ERP does not overwrite newer status with older one |
| `CT-15` | Rate limiting | Exceed agreed request threshold | Receives `429`, honors `Retry-After`/backoff without retry storms |
| `CT-16` | Network drop during create | Server creates order, response lost before reaching ERP | Same-key retry avoids duplicates; reconciliation confirms one order |
| `CT-17` | Load and latency | Run approved read/write traffic profile | Meets agreed SLOs within degradation bounds |
| `CT-18` | Version compatibility | Run v1 client contract tests against new release | All committed v1 behaviors continue passing |

Link every test directly to `operationId`, schema fields, business rules, or operational policies. For example, `CT-04` asserts both HTTP `409` and **zero new orders**; checking HTTP status alone never proves data safety.

### Given–When–Then template

```gherkin
Feature: Safe order creation on retry

  Scenario: Retry same key after lost response
    Given ERP holds a token with scope orders:write
    And no order exists with externalReference "ERP-2026-1042"
    When ERP POSTs /v1/orders with Idempotency-Key "order-erp-2026-1042"
    And the request succeeds yet the first response is lost
    And ERP POSTs the identical request with the same Idempotency-Key
    Then ERP receives 201 with the exact same order id
    And the system contains exactly one order for externalReference "ERP-2026-1042"
```

Automated suites combine schema checks, consumer contract tests, and sandbox integration runs. Still, **contract tests do not replace business testing**: a schema-valid response can carry wrong amounts or incorrect real-world statuses.

### Testing levels and ownership

| Test layer | Question answered | Where executed |
| --- | --- | --- |
| OpenAPI lint/schema | Valid YAML? Valid `$ref`s? Complete security/statuses/schemas? | Provider CI |
| Provider contract test | Does the real server honor the published contract? | Order Service CI and sandbox |
| Consumer contract test | Does the live ERP client decode and handle properly? | ERP CI and test environment |
| Business E2E | Create → GET → webhook → sync → reconcile all work? | Connected two-system sandbox |
| Security/negative test | Blocked on bad token, missing scope, forged sig, cross-tenant ID? | Sandbox with isolated test data |
| Reliability/performance test | Behavior under retries, timeouts, duplicate webhooks, high load? | Staging matching expected scale |
| Post-release smoke test | Endpoints, tokens, webhooks, and metrics live? | Production with controlled test transactions |

Whenever the spec changes, re-run affected tests; if a change can break clients, evaluate versioning and secure consumer sign-off before releasing.

## 7. Building Examples and Test Datasets

Examples should remain reproducible and aligned across docs, mocks, test scripts, and logs. Minimum test dataset:

| Data item | Sample value | Purpose |
| --- | --- | --- |
| Valid client | `erp_sandbox_a` | Create/read orders in tenant A |
| Other-tenant client | `erp_sandbox_b` | Verify tenant A's orders stay unreadable |
| Available SKU | `SKU-A` | Test `201` and total calculation |
| Discontinued SKU | `SKU-DISCONTINUED` | Test `422` business error |
| Fresh reference | `ERP-2026-1042` | Test creation and idempotency |
| Existing reference | `ERP-2026-EXISTING` | Test business reference conflict |
| Webhook subscription | ERP sandbox endpoint, dedicated secret | Test signatures, replays, retries, duplicates |

To keep tests repeatable:

1. Use **per-run data namespaces** or controlled sandbox resets so `externalReference` never collides across runs.
2. Fix deterministic inputs, without hardcoding dynamic `id`, `createdAt`, tokens, or signatures. Assert invariant fields and capture generated IDs in test context.
3. Verify outcomes in the source system or via verification APIs; idempotency tests must inspect persisted order counts, not just two HTTP responses.
4. Isolate sandbox credentials from production. Never commit secrets, access tokens, or real personal data to repos or evidence logs.
5. Tag logs in both systems with test run IDs / correlation IDs for cross-system tracing.

Conceptual JavaScript/TypeScript verification example:

```ts
const response = await client.post("/v1/orders", requestBody, {
  headers: {
    Authorization: `Bearer ${token}`,
    "Idempotency-Key": idempotencyKey
  }
});

expect(response.status).toBe(201);
expect(response.data.externalReference).toBe(requestBody.externalReference);
expect(response.data.totalMinor).toBe(
  requestBody.items.reduce(
    (sum, item) => sum + item.quantity * item.unitPriceMinor,
    0
  )
);
expect(response.headers.location).toContain(response.data.id);
```

This illustrates one assertion pattern; CI suites also validate OpenAPI schemas, error branches, idempotency, and authorization. Configure test runners so failed test logs never print bearer tokens.

## 8. Consistency Check Before Sending to Partners

Cross-check specs, prose docs, and tests:

| Review question | Red flag | Fix |
| --- | --- | --- |
| Every operation defines method, path, and auth? | Doc lists an endpoint missing `security` in OpenAPI | Add scopes, auth schemes, and `401/403` cases |
| Request/response schemas align? | Example shows `total` while schema defines `totalMinor` | Establish single source of truth and sync examples |
| Time, money, and enum fields carry semantics? | Types given without units or status meanings | Add business conventions and boundary tests |
| Key error branches covered? | Docs show all failures as `500` | Classify `400/401/403/404/409/422/429/5xx` |
| Retry rules prevent duplicates? | Client retries POST with new keys | Publish idempotency and test lost responses |
| Webhooks cover duplicates, lag, spoofing? | Only one happy-path event shown | Add signatures, replay windows, dedup, retries, ordering |
| Cross-system tests executed? | Provider tests pass yet ERP hasn't run | Execute E2E in sandbox and archive evidence |
| Ops ownership and incident handling clear? | Nobody knows who handles timeouts | Add runbooks, escalation paths, recovery criteria |
| Compatibility/versioning documented? | Enums or units changed unannounced | Assess breaking changes and migration timelines |

Human-readable guides are essential, yet a **versioned single-source contract** lets CI catch drift automatically. Tie OpenAPI versions to commits/releases, keep changelogs, and retain prior published specs for regression testing.

## 9. Preparing the Handoff Environment and Operations Guide

Before sign-off, the API owner must provide:

**Connectivity:** sandbox and production URLs; `client_id`/credential onboarding; OAuth token endpoint; scopes; network/TLS/IP allowlist requirements if any; webhook subscription registration; and key rotation procedures. Never transmit secrets in shared docs.

**API calling conventions:** connect and total timeouts, retryable statuses, backoff, honoring `Retry-After`, idempotency retention, request limits, total calculation rules, timestamp formatting, and UTF-8 encoding. No latency or quota value is a commitment until both sides agree.

**Observability and support:** environment names, API owner, ERP owner, incident channel, `X-Correlation-Id`, per-client/endpoint/status dashboards and logs, order reconciliation steps, and failed-webhook handling. Scrub tokens, secrets, and sensitive data from logs.

**Version management:** where specs and changelogs live, additive field/enum policies, breaking-change notices, v1 support schedule, and upgrade requirements. `/v1` commits to the public contract, not internal implementation layout.

**Pilot rollout plan:** schedule, test data, on-call contacts on both sides, client config rollback steps, and abort triggers if money discrepancies, dropped webhooks, or duplicate orders occur.

Clarify ownership with a responsibility matrix:

| Task | Order Service | ERP | QA / Business |
| --- | --- | --- | --- |
| Publish and maintain OpenAPI | Lead | Review usability | Confirm completeness |
| Provision sandbox and tokens | Lead | Receive and configure securely | Verify tests execute |
| Build consumer contract tests | Support | Lead | Review scenarios |
| Test webhooks, signatures, retries | Emit events and redeliveries | Verify, dedup, ACK | Inspect results and evidence |
| Reconcile money, orders, statuses | Export source data | Match received state | Business sign-off |
| Post-launch incident monitoring | Own API & delivery | Own client & sync | Assess business impact |

## 10. Acceptance Sign-Off and Release Handoff Criteria

Record **spec version**, **deployed build version**, **environment**, **owners**, **test outcomes**, and **open exceptions** in the handoff record. Mark "complete" only when every mandatory criterion has evidence:

1. **Contract approved:** final OpenAPI validates cleanly, schemas match examples, and business/security/webhook rules are signed off in writing.
2. **Real integration verified:** ERP completes create → GET → webhook → reconcile by ID and business reference.
3. **Zero duplicates or lost transactions:** timeout, retry, idempotency, duplicate-webhook, and out-of-order tests pass or have documented mitigations.
4. **Access security verified:** tokens and scopes hold; cross-tenant reads fail; forged and replayed webhooks are rejected.
5. **Diagnosable errors:** stable error codes, correlation IDs, two-sided logs, and an on-call drill tracing a test error succeed.
6. **Performance/reliability targets met:** P95/P99 latencies, error rates, load profiles, retry timing, and webhook backlog limits are **agreed numerically** and tested in a suitable environment.
7. **Release readiness:** deployment schedule, smoke tests, on-call roster, safe config rollback, and incident notification/recovery plans are ready.

Sample sign-off table:

| Test ID | Outcome | Evidence | Verifier | Notes / exceptions |
| --- | --- | --- | --- | --- |
| `CT-01` | PASS / FAIL / BLOCKED | Run ID, report link, correlation ID | API owner + ERP owner | ... |
| `CT-03` | PASS / FAIL / BLOCKED | Order ID, record count, retry logs | QA + ERP owner | ... |
| `CT-11` | PASS / FAIL / BLOCKED | Event ID, signature check, ACK | API owner + ERP owner | ... |
| `CT-17` | PASS / FAIL / BLOCKED | Load report, latency & error charts | SRE + ERP owner | ... |

A **BLOCKED** test never counts as **PASS**. Any waived exception must record impact, remediation deadline, approver, and production constraints. Acceptance sign-off certifies evidence within the agreed scope, not a magic promise that no future bug will ever happen.

## 11. Applied Exercise: Spotting an Unready Contract

A team hands a partner three items: an OpenAPI file describing only `POST /v1/orders` with `200`, a JSON screenshot `{ "total": 150000.0 }`, and the note "call again if it errors." In production, the API actually returns `201` with `totalMinor`, and webhooks can redeliver three times.

**Task:** identify at least five gaps preventing handoff and propose required test evidence.

**Suggested solution:**

- OpenAPI mismatches runtime responses: align on `201 Created`, `Location` header, and `Order` schema.
- JSON sample differs in field name/type and omits currency units; provide runnable examples and integer money tests.
- Missing POST retry idempotency risks duplicate orders; define stable keys and lost-response tests.
- Unspecified webhooks omit signatures, ACK, retries, duplicates, and ordering; add full webhook specs plus redelivery and spoofing tests.
- Missing error taxonomy, stable `code`s, and per-status client actions.
- Missing OAuth scopes/tokens, tenant isolation, rate limits, timeouts, sandbox access, test data, and support contacts.
- Missing test matrix, reconciliation evidence, and formal acceptance record between provider and consumer.

While OpenAPI, examples, tests, and runtime behavior contradict each other, the integration is not ready for handoff even if a single call returns success.

## 12. Final Checklist for Handoff Owners

Before handing documentation to implementation or partner teams, ask yourself:

- Can someone new to the project grasp the purpose, boundaries, and sequence of integration flows?
- Does every endpoint define request, response, statuses, schemas, permissions, and success/error examples?
- Are field types, units, defaults, limits, and semantics consistent everywhere?
- Are idempotency, retries, timeouts, webhooks, and reconciliation specified clearly?
- Do tests carry `ID`s, inputs, expected results, environments, and evidence?
- Are sandbox access and credential instructions sufficient for the consumer to test safely?
- Are owners, support contacts, versions, changelogs, rollout plans, and incident procedures defined?
- Are acceptance sign-off criteria verifiable and agreed by both sides?

**A good handoff deliverable is an executable, verifiable contract.** OpenAPI defines structure; examples clarify usage; business rules explain meaning; tests and evidence prove both systems share the same understanding; runbooks keep production safe. When all pieces align, API integration gains clear acceptance criteria, sharply reducing contract misunderstandings throughout development and operations.

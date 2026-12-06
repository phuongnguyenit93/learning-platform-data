# Mock Servers, Auto-Generated SDKs, and the Limits of Spec-Driven Tools

## 1. An SDK Working Against a Mock Does Not Mean Real Integration Is Safe

A team is building an order management API for partners. The API team writes OpenAPI documentation, generates a mock server, and generates a TypeScript SDK from the same specification. During the demo, the client sends:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-order-001

{
  "externalOrderId": "WEB-001",
  "items": [{"sku": "SKU-12", "quantity": 2}]
}
```

The mock immediately returns:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-100

{
  "id": "ORD-100",
  "externalOrderId": "WEB-001",
  "status": "created"
}
```

The SDK parses the response without type errors, and the screen displays “Order created successfully”. However, on the real server, two concurrent requests with the same `externalOrderId` might create duplicate orders, inventory might run out after the client reads the catalog, the token might lack permissions in that tenant, or the response might have been committed and lost, causing the client to retry and create a second order.

**What did the mock prove?** With appropriate configuration, the mock proves that the client knows how to **call the right URI/method, send fields in the right shape, and read a response simulated according to the contract**. It does **not automatically prove** transactions, authorization, concurrency, idempotency, performance, consistency, or production infrastructure behavior.

In the **API Specifications and Documentation for Integration** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson presents how to leverage **mock servers**, **auto-generated SDKs**, and **API specifications** for parallel development while maintaining the mindset that an API is a **communication contract between systems**. Choices must be weighed against integration needs, reliability, security, performance, and compatibility.

**Main thesis:** **Specifications align what the parties expect; tools accelerate work and verify part of the contract; real behavior must be verified against the implementation and real failure paths.**

## 2. Role Map: Specification, Documentation, Mock, SDK, and Implementation

| Component | Question Answered | Primary Value | Limitations |
| --- | --- | --- | --- |
| **API specification** | Which endpoints, parameters, schemas, security schemes, and statuses exist? | Machine-readable contract, input for review/tooling. | Does not execute domain logic on its own. |
| **Human documentation** | When to call, what examples look like, how retry/permissions/consistency work? | Communicates semantics and workflows. | Can drift from reality if unverified. |
| **Mock server** | Given such a request, what would a simulated response look like? | Parallel frontend/consumer development, demos, testing negative cases. | May be static, lacking state/races/backend. |
| **Generated SDK** | How to make HTTP calls and map types/models according to the spec? | Reduces boilerplate, improves discoverability/type safety. | Does not understand business intent; may need configuration fixes and wrappers. |
| **Server stub/scaffold** | How to generate routers/interfaces for the provider to implement? | Fast server scaffolding, enforces signatures. | Lacks domain services, policies, and persistence. |
| **Conformance/contract tests** | Does the real implementation honor the tested commitments? | Detects drift between spec, SDK, and server. | Only covers tested cases; does not prove the entire system. |
| **Production API** | Under network failures and real load, are commitments upheld? | Authoritative behavior with real data. | Requires continuous observability, maintenance, versioning, and testing. |

A common workflow:

```mermaid
flowchart LR
    R["Integration needs"] --> S["Specification + semantic description"]
    S --> M["Mock server"]
    S --> K["Generate SDK/client"]
    S --> P["Server implementation"]
    M --> C["Consumer development"]
    K --> C
    P --> V["Contract/integration tests"]
    C --> V
    V --> O["Deployment & observability"]
    O --> S
```

Teams do not always follow this exact order. A code-first team might build the server first and then extract the spec; a contract-first team locks the spec early. **What matters is having a process to detect and handle drift**, rather than arguing that the label “spec-first” creates quality by itself.

## 3. What Can OpenAPI Describe and What Can It Not?

OpenAPI 3.1 can describe paths, HTTP methods, parameters, request bodies, response statuses, media types, security scheme requirements, JSON Schema-based schemas, and examples.

Examples of questions that can be clearly described:

- `POST /v1/orders` accepts `application/json` containing `externalOrderId` and `items`.
- `GET /v1/orders/{orderId}` takes the `orderId` path parameter.
- `201` has an `Order` body and `Location`; `409` has an `application/problem+json` body.
- `quantity` is a positive integer; `status` belongs to the published set of values.
- The operation requires a bearer security scheme according to the documentation.

Things **not automatically enforced by OpenAPI alone**:

- Does the server actually verify the signature/access-token, audience, and scope?
- Does the caller have permission on that **specific order** and its tenant?
- Can two concurrent requests create the same business key or exceed inventory?
- Is the idempotency key stored atomically and replayed properly after a lost response?
- Under what business conditions is `409 INSUFFICIENT_STOCK` returned?
- How is a collection sorted when queries are continuously changing? How is the cursor bound to the filter/tenant?
- Does the service meet required p99 latency and rate limits?
- Do webhooks carry valid signatures and get processed idempotently?
- If the gateway returns HTML/`502` instead of Problem Details, how does the SDK handle it?

**OpenAPI `description` and extension fields can state these rules in prose**, but that does not mean every generator, mock, or test tool will understand or enforce them. This is the boundary between **describing a contract** and **guaranteeing runtime behavior**.

### 3.1. “Matching the Schema” Is Only a Necessary Condition

A response:

```json
{"id":"ORD-100","status":"created"}
```

can match the `Order` schema, yet be wrong in business terms if that order was not actually committed, does not belong to an authorized caller, or was cancelled before the response was sent. Therefore, contract tests must include **preconditions, state transitions, side effects, and negative paths** whenever possible, not just body validation.

### 3.2. Three Content Sources That Easily Drift Apart

```text
OpenAPI says: POST orders may return 409 + code DUPLICATE_ORDER
Web docs say: Duplicate automatically returns existing order with 200
Real server:  Database unique violation becomes 500
```

Consumers do not know which source to trust. A good process defines **what serves as the source of truth**, builds docs/SDK/mocks from a versioned revision, and uses tests to verify real behavior. When reality differs from the spec, fix the appropriate source and re-verify—do not edit documentation just to legitimize an unintended bug.

## 4. Three Ways to Build Mock Servers and Their Scope of Trust

| Type | How It Works | Best For | Risks |
| --- | --- | --- | --- |
| **Example-based static mock** | Selects a response declared in the spec/fixtures. | Demos, frontend UI layout, inspecting shape/status. | Always returns the same order/status, with no state or concurrency. |
| **Schema-driven dynamic mock** | Generates values satisfying types/constraints; can pick examples. | Testing deserializers with diverse inputs, early development. | Random data may make no business sense relationally; responses are still only “right shape”. |
| **Stateful / scenario mock** | Maintains state or dedicated transition scenarios. | Create→get→cancel workflows, retry/invalid states, consumer tests. | Becomes a second implementation prone to drifting from the real server; does not prove production. |

There is also **service virtualization / proxy record-replay**, which records and replays interactions with a real system. This approach is useful for environments lacking upstream dependencies, but you must strip secrets/PII, recognize stale data, manage read/write access to recordings, and avoid assuming new error modes are present in the recordings.

### 4.1. Mock Fidelity Has Multiple Dimensions

A mock can have:

- **Shape fidelity:** right URIs, fields, media types, and statuses.
- **Behavior fidelity:** understands state transitions, validation, and business errors.
- **Temporal fidelity:** simulates timeouts, delays, retries, and eventual consistency.
- **Security fidelity:** simulates allow/deny by identity and tenant.
- **Operational fidelity:** rate limits, quotas, paging, load shedding, and backend failures.

Not every mock needs to simulate all five dimensions. However, documentation and test reports must state **which dimension is being tested**, avoiding claiming “integration passed” when only response examples were tested.

## 5. OpenAPI 3.1 Example as Source for Mocks and SDKs

Below is a **concise, structured** specification for an Orders API; all URIs, IDs, and domain rules are illustrative. We will use this same file to explain the limits of mocks and code generation.

```yaml
openapi: 3.1.0
info:
  title: Partner Orders API
  version: 1.0.0
  description: >
    Illustrative API to create, read, and list orders.
    Certain idempotency, authorization, and consistency rules
    are described in prose but must be enforced at runtime.
servers:
  - url: https://api.shop.example/v1
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: >
        Bearer credentials for the resource server. bearerFormat is a
        documentation hint and does not automatically verify signatures or JWT claims.
  schemas:
    OrderLine:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    CreateOrder:
      type: object
      additionalProperties: false
      required: [externalOrderId, items]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 120
        items:
          type: array
          minItems: 1
          items:
            $ref: "#/components/schemas/OrderLine"
    Order:
      type: object
      required: [id, externalOrderId, status, createdAt]
      properties:
        id:
          type: string
        externalOrderId:
          type: string
        status:
          type: string
          enum: [created, confirmed, cancelled]
        createdAt:
          type: string
          format: date-time
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Order"
        pageInfo:
          type: object
          required: [hasNextPage, nextCursor]
          properties:
            hasNextPage:
              type: boolean
            nextCursor:
              type: [string, "null"]
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Application extension, not a required RFC 9457 member.
paths:
  /orders:
    post:
      operationId: createOrder
      summary: Create an order
      description: >
        externalOrderId is unique per tenant. With the same Idempotency-Key,
        the same logical request within the contract TTL does not create a second order.
        201 is returned only when the order resource has been created.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
          description: Key for a logical operation within the tenant scope.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrder"
            examples:
              simple:
                summary: Create a single-item order
                value:
                  externalOrderId: WEB-001
                  items:
                    - sku: SKU-12
                      quantity: 2
      responses:
        "201":
          description: Order created
          headers:
            Location:
              description: URI of the newly created order resource
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              examples:
                created:
                  value:
                    id: ORD-100
                    externalOrderId: WEB-001
                    status: created
                    createdAt: "2026-11-27T09:00:00Z"
        "400":
          description: Malformed request
        "401":
          description: Invalid or missing credentials
        "403":
          description: Caller is not allowed to create orders
        "409":
          description: Business key or idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
              examples:
                duplicateReference:
                  value:
                    type: https://api.shop.example/problems/order-duplicate
                    title: External reference already used
                    status: 409
                    code: EXTERNAL_ORDER_DUPLICATE
        "422":
          description: Syntactically valid content but semantically invalid
        "429":
          description: API call quota exceeded
  /orders/{orderId}:
    get:
      operationId: getOrder
      summary: Look up an order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order within the scope the caller is allowed to read
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Does not exist or is not disclosed
  /orders/search:
    get:
      operationId: searchOrders
      summary: List orders by cursor
      description: >
        Illustrative default sort: createdAt DESC, id DESC.
        Opaque cursor bound to tenant/filter/sort; does not promise an
        immutable snapshot while data changes continuously.
      parameters:
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          schema:
            type: string
      responses:
        "200":
          description: Page of results (including empty items)
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
        "400":
          description: Invalid cursor or query
```

### 5.1. What the Spec Does Well

The spec above tells a generator:

1. There are operations `createOrder`, `getOrder`, `searchOrders`.
2. `Idempotency-Key` is required for order creation (at the declared contract level).
3. Request field `quantity` is a positive integer.
4. Success codes and error cases have expected shapes.
5. `OrderPage.pageInfo.nextCursor` accepts a string or `null` in OpenAPI 3.1 JSON Schema.
6. There are `201` and `409` examples for mock servers or docs to use.

### 5.2. What the Spec Cannot Decide on Its Own

OpenAPI does not know whether `SKU-12` is in stock, whether `WEB-001` already exists in the tenant, whether a `JWT` has a valid signature/audience/scope, or whether 10 concurrent calls commit a duplicate order. `description` states the business rule, but storage constraints and separate verification logic are required.

### 5.3. Intentional Omissions

The abridged example does not fully describe all 5xx errors, Error Problem schemas for every status, caching/pagination TTLs, scope-based authorization, and error recovery policies. **Do not treat the example as a production-ready API.** Its purpose is to distinguish what tools can generate from what humans must design and test.

## 6. How Do Static Mocks Use Response Examples?

With an OpenAPI-based mocking tool, you can send:

```http
POST /v1/orders HTTP/1.1
Host: localhost:4010
Content-Type: application/json
Idempotency-Key: example-K

{"externalOrderId":"WEB-001","items":[{"sku":"SKU-12","quantity":2}]}
```

and receive a `201` response matching the declared example. This scenario **illustrates a local development workflow**, not a guarantee that every mock framework selects responses in the same way. Some allow requesting a specific status via configuration or custom headers; others only return the default response.

### 6.1. A Mock May Not Read the Body

A simple static mock might still return `201` for:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"externalOrderId":"","items":[]}
```

even though the payload violates the schema. Never assume a tool is **validating requests** simply because it was given an OpenAPI file; enable validation mode and test invalid cases as well. Even when schema validation is enabled, rules like “the external reference must be unique” remain beyond pure schema capabilities.

### 6.2. A Single Example Is Usually the “Happy Path”

If the spec only contains a `201` example, a consumer might finish the order-creation UI without ever handling `401`, `409`, `429`, or `503`. You need **multiple examples/scenarios**, and intentionally testing error paths is strongly encouraged:

| Scenario | Expected Response | What the Consumer Must Prove |
| --- | --- | --- |
| Valid order | `201` + `Location`/`Order` | Stores order ID and status. |
| Missing/invalid token | `401` + error | Does not leak bearer token; proper auth recovery. |
| Unauthorized tenant | `403` or `404` per policy | Does not snoop on resources. |
| Duplicate external ref | `409 EXTERNAL_ORDER_DUPLICATE` | Does not create a second order or blindly retry. |
| Malformed JSON | `400` | Displays input error. |
| Invalid quantity/semantics | `422` per contract | Fixes the request instead of retrying the same payload. |
| Rate quota | `429` + optional `Retry-After` | Backoff and retry budget. |
| Gateway failure | `502/503/504` or timeout | Does not assume Problem JSON is always present; reconciles the operation. |

### 6.3. Do Not Confuse Expected Mock Results With Provider Correctness

If the mock always returns `201`, do not conclude the real API will always succeed. If the mock returns `409` from a fixture, do not conclude real transactions protect uniqueness properly under competing requests. A mock is a **set of examples or a stand-in system**; only the real server holds domain authority.

## 7. Stateful Mocks: Simulating Workflows Without Creating an Illusion of Reliability

A useful scenario:

```text
Initial mock state: ORD-100 does not exist

POST /orders (WEB-001)  → 201 + ORD-100, status=created
GET  /orders/ORD-100   → 200 + created
POST /orders (WEB-001) → 409 + EXTERNAL_ORDER_DUPLICATE
POST /orders/ORD-100/cancellations → 200/202 per contract
GET  /orders/ORD-100   → 200 + cancelled
```

To achieve this, the mock needs state, identity/scope, and transition logic. This works well for end-to-end UI tests, but the more business rules you put in the mock, the higher the risk of **maintaining two diverging implementations**.

### 7.1. What Should Be Simulated?

- **States the consumer must handle:** created, confirmed, cancelled, failed.
- **Communication flows:** create, read, update, list, pagination, error paths.
- **Timing:** latency and delayed results in async tasks.
- **Response variability:** missing optional fields, null, unknown enums, and HTTP errors.
- **Failure modes:** timeouts before/after the mock stores an operation, duplicate deliveries, malformed gateway bodies.

There is no need to simulate real inventory allocation algorithms inside a frontend mock. When the domain model is complex, provide a **real integration test environment** rather than tasking the mock with proving correctness.

### 7.2. Replay Is Not Always Idempotent

If a mock stores records in memory and restarts, its state is lost; the same POST with the old key may create a new order. If tests do not enable persistence, an “idempotency test” may only hold within a single process. For transaction, restart, and lease tests, you need real storage or an equivalent environment.

## 8. Simulating Layered Failures: Schema Errors, HTTP Errors, and Network Failures

An API consumer must distinguish:

```text
1. Request validation error → receives HTTP 400/422 response.
2. Domain conflict          → receives HTTP 409 + code.
3. Authentication failure   → receives HTTP 401/403.
4. Overload/rate limiting   → receives HTTP 429/503.
5. Gateway error            → receives 502/503/504, body may be HTML.
6. Network timeout/drop     → may not receive an HTTP response at all.
7. Partial/truncated body   → may receive headers then drop mid-body.
8. Successful commit, lost response → client does not know if it succeeded.
```

**You cannot replace a “no HTTP response” scenario with a mock `HTTP 500`** and claim timeouts were tested properly. Client handling needs tests for network drops, aborts, and DNS/TLS/connect timeouts as supported by the environment, and must treat a POST as potentially committed before the response was lost.

### 8.1. Align Simulation With Testing Goals

| Goal | Appropriate Mechanism |
| --- | --- |
| Check UI validation | Static mock returning `400/422`. |
| SDK error differentiation | Fixture/generator returning multiple statuses/media types. |
| Retry on `429` | Mock supporting `Retry-After` and asserting attempts/backoff. |
| Client timeout | Proxy/fault injection dropping connections or delaying past deadline. |
| Server crash after commit | Integration environment + storage + kill/fault injection. |
| Race duplicate order | Concurrency test on real DB/service. |
| Webhook redelivery | Event sender test replaying the same event ID. |

A mock is valuable when it clarifies the **boundaries of simulation**, not when it hides unverified parts of the system.

## 9. Mock Authentication Differs From Real Security

Declaring:

```yaml
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

does not make the server verify tokens, issuer, audience, expiry, signature, key rotation, or principal on its own. A mock often only checks whether an `Authorization` header exists, or checks nothing at all.

### 9.1. Tests Required in an Enforced Environment

1. No token → `401` per contract.
2. Expired token / wrong audience/issuer → rejected.
3. Valid token but missing scope/action → `403` or corresponding policy.
4. Tenant A caller using tenant B's order ID → cannot read or write.
5. Users barred from viewing details about other orders → errors do not leak existence/state.
6. Resource URLs or signed download URLs do not bypass revoked permissions.
7. Gateway and application both verify appropriate claims; never trust a self-declared `tenantId` from the request.

### 9.2. A Public Mock Is an Exposure Surface

Do not put production secrets, live access tokens, real customers, or full PII responses into public examples/fixtures. If a mock server is hosted on the Internet, apply dedicated auth/rate limits, log redaction, data minimization, and access controls. A mock containing production extracts that were casually “renamed” can still leak sensitive information.

## 10. Mock Limitations on Idempotency and Concurrency

A schema-valid `201` response **does not prove** an at-most-one business effect:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Order API
    participant D as Storage
    C->>A: POST /orders + key K
    A->>D: Commit order ORD-100
    D-->>A: Committed
    A--xC: 201 response lost
    C->>A: Retry POST /orders + same key K
    A->>D: Find recorded operation K
    D-->>A: Existing ORD-100
    A-->>C: Replay/result per contract
```

A static mock can return the same `ORD-100` both times **without handling persistence at all**. That does not prove the real service has an idempotency record, key scoping, fingerprinting, TTL, concurrent insert protection, or crash recovery.

### 10.1. A Real Test

Run concurrent requests:

```text
POST K, body A   concurrently x 10
→ exactly one logical order/business effect
→ replay/in-progress responses follow the contract
→ DB constraints and outbox do not create 10 orders or 10 distinct events

POST K, body B (different fingerprint)
→ conflict per contract, not accepted as replay of A

POST K after lost response
→ looks up old operation/result, does not create a second one within TTL
```

A provider may choose different replay HTTP statuses according to its contract, but the invariants must hold. Never rely on matching mock response bodies to conclude “idempotency passed”.

### 10.2. Operations With Different Keys Still Need Business Constraints

If `K1` and `K2` both create `externalOrderId=WEB-001`, **key-based** idempotency does not automatically prevent business-key duplication. You need a unique constraint on `(tenantId, externalOrderId)` or an equivalent mechanism and proper conflict mapping. A mock “returning 409 on the second request” can exercise client behavior; production requires race protection.

## 11. Mock Pagination: Page Shape Does Not Prove Correct Data Traversal

A static mock might use:

```json
{
  "items": [
    {
      "id": "ORD-100",
      "externalOrderId": "WEB-001",
      "status": "created",
      "createdAt": "2026-11-27T09:00:00Z"
    }
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "mock-next"
  }
}
```

If `GET ...?cursor=mock-next` keeps returning the same body, the consumer can enter an infinite loop. In mocks, provide **at least two pages and a final page**, intentionally include multiple records with identical timestamps and a page with fewer items than `limit` while still having a next page, and verify the client does not rely on `items.length < limit` to stop.

### 11.1. Semantics That Do Not Come Automatically From Schema

- Are the default sort order and tie-breaker guaranteed?
- Is the cursor opaque and bound to tenant/filter/sort?
- What code represents an expired cursor?
- Is the collection live or snapshot-based? What happens on inserts/deletes between pages?
- Is there an exact `total`, an estimated total, or none?
- Is the client responsible for deduplication/reconciliation?
- Which page sizes are allowed, and are they clamped?

An `OrderPage` JSON Schema only describes `items[]` and `pageInfo`; **it does not prove data completeness or ordering correctness**. For critical system synchronization, run integration tests against changing data with checkpoints/sequences defined by the business contract.

### 11.2. Testing Mocks With Fixed Scenarios

```text
Request 1: GET /orders/search?limit=2
Response: items=[A, B], hasNextPage=true, nextCursor=C1

Request 2: GET /orders/search?limit=2&cursor=C1
Response: items=[C], hasNextPage=false, nextCursor=null

Request 3: GET /orders/search?cursor=BAD
Response: 400 INVALID_CURSOR

Request 4: GET /orders/search?limit=2&cursor=C1&sort=other
Response: 400 CURSOR_SCOPE_MISMATCH or policy-defined error
```

These are contract scenarios, not a standard token format. Verify against the real server that cursor logic stays consistent across the dataset, tenant isolation, and state transitions.

## 12. Mocking Async Operations and Webhooks: States Cannot Be Inferred From 202

A reporting API might return:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-42
Content-Type: application/json

{"id":"OP-42","status":"queued"}
```

A mock can let the client poll:

```text
GET OP-42 attempt 1 → queued
GET OP-42 attempt 2 → running
GET OP-42 attempt 3 → succeeded + result URI
```

But the real server can retry attempts, stop due to quota, get cancelled mid-completion, suffer downstream timeouts, or deliver webhooks twice or out of order. Never treat `202` as `succeeded`; never use a mock that “always succeeds on attempt 3” as the basis for SLOs or consistency.

### 12.1. Webhook Events Need Their Own Contract

Webhooks are not automatically described in full by ordinary request/response paths; OpenAPI 3.1 provides a `webhooks` mechanism, yet you still must define the **event schema, payload signing, event ID, delivery retries, authentication, out-of-order handling, retention, and idempotent receiving**.

A mock webhook receiver/sender helps test serializers, HTTP callbacks, and SDK webhook handlers. It does not prove production secret rotation, network firewalls, dead-letter queues, or transactional outboxes.

### 12.2. Cancellation Races

Mock cancellation scenarios should cover at least:

- Cancel before the worker starts → `cancelled`.
- Cancel while running → `cancellation_requested`, then `cancelled` or success/failure per contract.
- Cancel after already succeeded → conflict or returning current state per contract, **not falsely pretending cancellation succeeded**.

In production, state transitions must be protected by transactions, expected versions, or lease fencing—not just a sequential mock script.

## 13. How Do Auto-Generated SDKs Help in API Integration?

An SDK (*Software Development Kit*) typically includes models/types, endpoint call methods, URL/query construction, body serialization, header setting, and response parsing. Tools like **OpenAPI Generator**, **Swagger Codegen**, or other maintained generators can turn an OpenAPI document into client code for supported languages and runtimes.

A generated TypeScript client might expose an interface like:

```typescript
interface CreateOrderRequest {
  externalOrderId: string;
  items: Array<{ sku: string; quantity: number }>;
}

interface Order {
  id: string;
  externalOrderId: string;
  status: "created" | "confirmed" | "cancelled";
  createdAt: string;
}

interface OrdersApi {
  createOrder(
    body: CreateOrderRequest,
    idempotencyKey: string
  ): Promise<Order>;

  getOrder(orderId: string): Promise<Order>;
}
```

**This is an illustrative interface**, not a function or method signature produced identically by every generator. From the same spec, different generators and language templates may name classes, properties, options objects, and HTTP result wrappers differently.

### 13.1. Practical Benefits

- **Discoverability:** IDEs autocomplete operations, parameters, and request types.
- **Less boilerplate:** reduces manual URI concatenation, path/query encoding, media type setting, and response parsing.
- **Consistency:** multiple consumers share default serialization and error-handling conventions.
- **Speed:** frontend, mobile, and backend teams can start from the spec before the provider finishes.
- **Versioning:** SDKs can be published against a locked OpenAPI version.
- **Contract drift signal:** schema changes cause code generation or typechecking to surface discrepancies, depending on the generator.

These benefits materialize only when the generator **properly supports the OpenAPI version/features used** and the generated code is reviewed and tested on the target runtime.

### 13.2. An SDK Is Not a Service

An SDK is **a way to call an API**; it does not replace resource-server authentication/authorization, transactions, business retry policies, snapshot consistency, or monitoring. A common mistake is thinking “we have an SDK, so the client definitely sends everything right.” In reality, an SDK can let callers pass values outside business ranges if not validated at runtime, or a token can still expire between two requests.

## 14. Reproducible and Controlled SDK Generation Pipelines

A typical pipeline:

```mermaid
flowchart TD
    A["OpenAPI source revision"] --> B["Lint + semantic review"]
    B --> C["Bundle/resolve refs"]
    C --> D["Generate SDK (pinned tool/template)"]
    D --> E["Format/lint/typecheck/build"]
    E --> F["Run SDK tests vs mock"]
    F --> G["Run integration tests vs provider"]
    G --> H["Publish versioned SDK"]
    H --> I["Release notes + consumer upgrades"]
```

### 14.1. Example Command

Example command with a matching OpenAPI Generator CLI configuration:

```bash
openapi-generator-cli generate \
  -i openapi/orders-api.yaml \
  -g typescript-fetch \
  -o generated/orders-client
```

This command only **illustrates the workflow**; it does not mean the current machine has the CLI, template, or matching version installed. In CI, **pin the versions** of the generator, container image/runtime, templates, and custom configs; do not pull “latest” and expect output diffs to come solely from OpenAPI.

### 14.2. Lock Down the SDK Generation Inputs

To achieve a reproducible build, record:

| Attribute | Example to Record |
| --- | --- |
| **OpenAPI revision** | Commit hash/tag of the reviewed specification. |
| **Generator name/version** | Exact tool and version. |
| **Templates/config** | Flags such as nullable/enum/date mapping and custom codegen settings. |
| **Target runtime** | Node/browser/JVM, HTTP client, module format, TypeScript version. |
| **Dependencies** | Lockfile, transitive deps, security scan. |
| **Artifact version** | SDK version aligned with API contract and changelog. |
| **Validation results** | Spec lint, typecheck, unit/integration tests. |

### 14.3. Regeneration Can Overwrite Manual Edits

If a developer directly edits a generated file to patch a URL encoder, the next generation pass may wipe it out. Prefer:

- Fixing the spec if the root cause is the contract.
- Fixing templates/config or reporting an upstream issue if the generator has a bug.
- Placing custom logic in a **handwritten wrapper/middleware** outside the generated directory.
- Using controlled post-generation patches with tests and an owner if unavoidable, never silent hotfixes.

Generated code is a **governed artifact**, not a scratch area where anyone can make ad-hoc edits and forget to update the source of generation.

## 15. OpenAPI/JSON Schema Support Varies by Tool

OpenAPI 3.1 aligns with **JSON Schema Draft 2020-12** through the OAS dialect; many generators and mocking tools have uneven historical support for OpenAPI 3.0 or JSON Schema features. Always test the features **actually used in your spec**, rather than merely checking whether the tool “can open the file”.

### 15.1. Types and Null in OpenAPI 3.1

```yaml
properties:
  approvedAt:
    type: [string, "null"]
    format: date-time
  note:
    type: string
required: [approvedAt]
```

Three states are distinct:

1. Missing key `approvedAt` → invalid schema if the field is required.
2. `"approvedAt": null` → valid under the union type above.
3. `"approvedAt": "2026-11-27T09:00:00Z"` → valid if properly formatted.

If the generated SDK emits `approvedAt?: string` (an optional string) and **disallows `null`**, contract semantics have been lost. If a generator turns every nullable field into an optional one, it may cause the client to omit a field the server requires.

### 15.2. OAS 3.0 `nullable` Is Not the Standard Way in 3.1

OpenAPI 3.0 had the `nullable: true` keyword. With OAS 3.1 and JSON Schema union types, use `type: [string, "null"]` under the appropriate dialect. Tools upgraded from 3.0 to 3.1 may misinterpret or ignore keywords if they still follow older schema logic.

### 15.3. `readOnly`/`writeOnly` Does Not Mean “Rename Field”

`readOnly` indicates a field used in responses, while `writeOnly` indicates a field used in requests per schema semantics. A generator may split request/response models or reuse types depending on its capabilities. If it shares one type between `CreateOrder` and `Order` and marks ID as required/readOnly without testing, the SDK may wrongly **force callers to supply a server-issued ID**.

### 15.4. `additionalProperties` and Client Forward Compatibility

`additionalProperties: false` applies to the schema object being validated and can prevent adding fields under validation; a strict SDK may strip or drop unknown response fields. If a provider wants to evolve with additive fields while staying compatible, consider:

- Should input objects block unknown fields for security and caller intent?
- Should output objects let consumers ignore new fields?
- Do client SDK serializers/deserializers act as a “tolerant reader”?
- Do request and response schemas have different policies?

Never claim “adding a field is always compatible” if your generated SDK itself is configured to reject unknown fields.

## 16. `oneOf`, `anyOf`, `allOf`, and Polymorphism

An API supports multiple payment types:

```yaml
PaymentMethod:
  oneOf:
    - $ref: "#/components/schemas/CardMethod"
    - $ref: "#/components/schemas/BankTransferMethod"
  discriminator:
    propertyName: kind
    mapping:
      card: "#/components/schemas/CardMethod"
      bank_transfer: "#/components/schemas/BankTransferMethod"
```

For the example to make sense, the referenced schemas must consistently define `kind` and their respective fields. `oneOf` requires an instance to match **exactly one** schema under JSON Schema semantics; `anyOf` requires at least one; `allOf` requires satisfying **all** of them. Do not naively interpret `allOf` as “class inheritance” in every runtime.

### 16.1. Common Codegen Failure Modes

- Generating a union type while losing the discriminator mapping.
- Treating `oneOf` as a wide-open interface without variant validation.
- Turning optional fields from one variant into required fields in another.
- Throwing an exception on encountering a new variant instead of a defined fallback.
- Producing duplicate model names or cyclic references due to tool limitations.

### 16.2. How to Test

Create fixtures for **each variant**, missing discriminators, unknown discriminators, ambiguous schema matches, and nested unions. Test SDK serialize→HTTP→deserialize against the real server/validator, not just typechecking. For payments or identity, never let a new variant silently get handled as an older type with the wrong semantics.

## 17. Numbers, Timestamps, Binaries, and Data-Loss Risks

Real APIs carry data that cannot be safely represented using common default types.

| Contract Characteristic | Codegen/Runtime Risk | Handling Strategy |
| --- | --- | --- |
| Large `integer`/`int64` | JavaScript `number` cannot accurately represent integers beyond 2^53−1. | Choose string/BigInt-aware mapping and an explicit wire contract. |
| Decimal money | Binary floating point introduces precision errors. | Integer minor units or exact decimal representations/codecs. |
| ISO date-time | Timezone offsets get dropped or rounded; parsers differ. | RFC 3339 with timezone, tested mapping/tolerance. |
| `format: uuid` | Some generators treat it as plain string without validating. | Runtime validation if needed; never treat a UUID as authentication. |
| Binary file | Generator buffers the entire body into memory. | Use streaming clients or an appropriate file API endpoint. |
| `application/x-ndjson` | Default SDK calls a JSON parser for a single JSON document. | Support a dedicated incremental parser. |
| Map/object keys | Serializer changes casing or strips null/undefined fields. | Test exact wire representation and null/absent semantics. |
| Header enum/HTTP-date | Tool maps to string without proper parsing or escaping. | Tests for headers/status/codecs and client clock skew. |

### 17.1. `format: int64` Is Not an Automatic Solution for JS

OpenAPI includes common `format` metadata, but that does not guarantee a JavaScript SDK uses `bigint` on the wire or preserves precision when parsing large JSON numbers. If clients must preserve exact IDs, account numbers, or large minor units, **choose a tested representation and serializer**. For string-based IDs, never coerce them into numbers and strip leading zeros.

### 17.2. Timestamps Do Not Define the Source of Time

A `format: date-time` describes the shape of a timestamp, not whether it is **server commit time**, **client event time**, or **business effective time**. If an SDK converts every timestamp into a `Date` and serializes back to UTC, ensure that does not alter local wall-time semantics (for example, delivery windows).

## 18. Generating an SDK Does Not Implement Authorization and Secret Management Correctly

An SDK generator may inject a bearer token into a header:

```typescript
const client = new OrdersClient({
  baseUrl: "https://api.shop.example/v1",
  accessToken: "<access-token>"
});
```

This is **only an example SDK configuration API**, not representative of every generator. The SDK knows how to **send credentials**, but does not automatically:

- Verify issuer, audience, signature, and scope on the server.
- Design the right OAuth/OIDC flow, PKCE, client credentials, or secret rotation for the app.
- Ensure tokens are stored securely on web, mobile, or server.
- Prevent browser code from accidentally embedding a **client secret** or service account key.
- Prevent tokens from being forwarded to external URLs via redirects or returned links.
- Enforce object-level authorization and tenant isolation.

### 18.1. Base URL and Redirects

A generated SDK may let callers configure `baseUrl`. Never send `Authorization` to a URL taken directly from user input or an unverified response object. If an API returns absolute `next`/`Location` URIs, wrappers must **validate scheme/origin/allowlist** before attaching credentials; SDKs and network stacks handle redirects differently.

### 18.2. Header Logging and Tracing

Generated HTTP clients may support debug logs; enabling verbose mode that logs raw `Authorization`, `Cookie`, API keys, sensitive request bodies, or signed URLs creates severe credential leakage risk. Enforce redaction, audit policies, and sandbox tests free of real data.

### 18.3. “Security Scheme Required” Does Not Mean Every Consumer Is Authorized

`security: [{bearerAuth: []}]` states that the operation requires bearer authentication per contract, yet the server must still check **resource-level permissions**. For `GET /orders/{orderId}`, a valid bearer token for tenant B is not authorized to read tenant A's order; mocks without a tenant-aware store may miss this.

## 19. Error Handling: Generated SDKs Rarely Know Business Remediation

An SDK may throw an exception on non-2xx HTTP responses or return a result wrapper containing status, body, and headers. Yet it does not know on its own:

- `409 EXTERNAL_ORDER_DUPLICATE` may require **reconciling the reference**, not retrying like `503`.
- `412 Precondition Failed` requires re-fetching the ETag and reviewing state, not forcing a new version.
- `422 INVALID_QUANTITY` requires fixing input.
- `429`/`503` require bounded backoff and respecting `Retry-After` when present.
- `504`/network timeouts on POST may occur **after commit**.
- `GET /operations/{id}` returning `200 + status:"failed"` means the GET succeeded, while the business operation failed.
- A gateway may return HTML or an empty body instead of the Problem Details described for the app server.

### 19.1. Two-Layer Error Contracts

```text
HTTP response status: 409
Content-Type: application/problem+json
Problem type/code: EXTERNAL_ORDER_DUPLICATE
  → caller should look up the business key and resolve the conflict

HTTP response status: 503
Content-Type: text/html (gateway)
  → caller must not assume res.json() will succeed
  → safely retry GET within budget; POST must use idempotency

Network error: no response arrives
  → HTTP status and operation commit outcome are unknown
  → reconcile by key/operation ID rather than creating a new logical operation
```

### 19.2. SDK Abstractions Can Hide Important Headers

If a generated method only returns `Promise<Order>` and discards `Location`, `ETag`, `Retry-After`, `Link`, or `X-Request-ID`, consumers lose signals needed to drive workflows. Check whether the SDK provides **raw response / with-http-info** access or middleware to read statuses and headers; choose an appropriate generator or template.

Exposing every header publicly is not always necessary; preserve **the signals the contract requires consumers to use**.

## 20. Retries, Timeouts, and Idempotency Belong in a Verified Policy Layer

A common anti-pattern:

```typescript
// Dangerous: automatically retrying all HTTP errors across every method.
async function callWithInfiniteRetry(action: () => Promise<unknown>) {
  for (;;) {
    try {
      return await action();
    } catch {
      // Unbounded attempts, no distinction between errors or side effects.
    }
  }
}
```

If `POST /orders` already committed but the response was lost, retrying with a **new Idempotency-Key** can create a second order. If `429` triggers immediate synchronized retries, hundreds of clients can cause a retry storm.

### 20.1. Decisions a Retry Policy Must Make Explicitly

| Attribute | Question |
| --- | --- |
| Idempotency | Which methods/operations are safe to retry? Are there keys/fingerprints/TTLs? |
| Error classification | How do network timeouts, 429/503, 409, and 401/403/422 differ? |
| Attempt budget | Maximum attempts for a single logical operation? |
| Total deadline | When to stop even if attempts remain? |
| Backoff/jitter | How to avoid synchronized retry bursts? |
| `Retry-After` | How to parse delta-seconds/HTTP-date and coordinate with backoff? |
| Cancellation | Does caller abort stop waiting and close connections properly? |
| Observability | How are correlation/operation IDs, attempt counts, and final outcomes recorded? |

`Idempotency-Key` is a convention used by many APIs, **not magic automatically applied to every POST**. Scope, fingerprinting, TTL, concurrent replay, and key-reuse outcomes must be enforced and documented by the server.

### 20.2. An Illustrative Wrapper That Does Not Blindly Retry POST

```typescript
async function readOrderSafely(
  orderId: string,
  token: string,
  fetchOrder: (id: string, token: string) => Promise<Order>
): Promise<Order> {
  // GET is generally idempotent under HTTP semantics, yet retries still need
  // failure classification, a total deadline, backoff, and endpoint auth.
  try {
    return await fetchOrder(orderId, token);
  } catch (err) {
    // A domain-specific error adapter should preserve HTTP status, headers,
    // Problem Details, and correlation ID when available.
    throw normalizeClientError(err);
  }
}
```

This example **does not implement retries**; it only illustrates separating error normalization from the generated client. `normalizeClientError` must be defined by the application. For POSTs with side effects, the policy needs dedicated logic; never wrap it in a generic retry helper lacking contract rules.

## 21. Pagination, Streaming, and Binaries: SDKs Often Need a Supporting Layer

A client generated from `GET /orders/search` may handle individual requests:

```typescript
const page = await api.searchOrders({ limit: 20, cursor: "..." });
```

It does not necessarily handle **traversing all pages** or mutable data properly.

### 21.1. A Pagination Iterator Is More Than a Loop

An iterable needs to:

1. Use `nextCursor`/`hasNextPage` strictly per contract rather than incrementing numbers.
2. Keep filters, sorting, tenant, credentials, and paging policies consistent.
3. Detect repeated or expired cursors, with a max-pages/deadline cap to prevent infinite loops.
4. Handle `429`/`503` within retry budgets without losing the checkpoint.
5. Avoid stitching pages across mismatched snapshots if the workflow requires consistency.
6. Deduplicate by stable ID and version/event ID when business processing requires it.
7. Avoid holding millions of records in memory under large workloads.

An SDK without a built-in iterator can still work, but the consumer must build that logic. **Generators cannot infer full pagination semantics from `items[]` and a `nextCursor` type alone.**

### 21.2. Streaming and Multipart Responses

If an endpoint returns NDJSON, SSE, or a 5 GiB file, a generated SDK might:

- Try to parse the entire body as one JSON document.
- Buffer the entire file before returning an object.
- Ignore backpressure or cancellation.
- Fail to expose HTTP range/ETag headers for resuming.
- Mishandle signed download URIs with short TTLs or different origins.

Test real large-data paths; you may need a low-level HTTP streaming API instead of the generated model parser, or a dedicated wrapper. `206 Partial Content` for byte ranges differs from cursor pagination on `GET /orders?cursor`.

### 21.3. Compression / Content-Encoding

Generators typically do not control gzip/Brotli/HTTP/2 end-to-end; the HTTP runtime or proxy may handle compression transparently. Clients must know whether the runtime auto-decompresses so they do not double-decode. Static mock servers returning plain JSON do not prove an SDK handles real gzip responses, ETags, and cache variants.

## 22. Browser, Node.js, Mobile, and Server: Generated Code Must Match the Runtime

A TypeScript SDK that works cleanly on Node 22 may behave very differently in a browser:

| Factor | Browser | Server/Node |
| --- | --- | --- |
| CORS | Fetch is subject to CORS/preflight and exposed response headers. | Usually has no browser CORS enforcement. |
| Secrets | Must not contain confidential client secrets. | Can use secrets from a secret manager, never hardcoded. |
| Cookie/session | SameSite/credentials, CSRF protections. | Dedicated cookie jar and auth configuration. |
| Streaming | ReadableStream support varies by runtime/browser. | Node streams/Fetch/HTTP clients differ. |
| TLS/proxy | Managed mostly by browser/OS. | Custom proxy/CA/TLS configs require verification. |
| Redirect | Browsers impose specific restrictions/mechanisms. | HTTP clients have their own policies; must prevent token leakage. |
| Package | ESM/CJS, bundling, tree-shaking, and globals. | Node version, module system, and dependencies. |

### 22.1. CORS Is Not Authorization

A mock server might enable `Access-Control-Allow-Origin: *` for demos. Production may require origin allowlists, credential restrictions, and preflight responses. CORS is solely a **browser mechanism** governing whether cross-origin JavaScript can read responses under policy; it does not replace object-level auth and does not block non-browser callers.

### 22.2. Generated SDKs Are Maintainable Software

Track dependency vulnerabilities, module format breakages, minimum runtime versions, package integrity/signing, changelogs, and API compatibility. Never publish an SDK just because the generator exited with code 0; run build, test, and import smoke tests in the target runtime.

## 23. When to Write a Custom SDK Wrapper Instead of Editing Generated Code Directly

A common architecture:

```mermaid
flowchart TD
    A["Application business flow"] --> B["Handwritten integration adapter"]
    B --> C["Generated API client"]
    C --> D["HTTP transport/runtime"]
    D --> E["API provider"]
    B --> F["Auth provider/token refresh"]
    B --> G["Retry/deadline/idempotency policy"]
    B --> H["Pagination/operation polling"]
    B --> I["Error mapping/telemetry"]
```

**The generated client** translates spec operations and fields into requests and responses. **The handwritten adapter** applies business policies and rules the generator cannot know. This separation lets you regenerate the SDK safely without wiping critical logic.

### 23.1. Example Wrapper for Order Placement

```typescript
type CreateOrderIntent = {
  externalOrderId: string;
  items: Array<{ sku: string; quantity: number }>;
  operationId: string;
};

async function submitOrder(
  sdk: GeneratedOrdersApi,
  intent: CreateOrderIntent
): Promise<Order> {
  const idempotencyKey = intent.operationId;
  if (!idempotencyKey) throw new Error("Missing stable operation ID");

  try {
    return await sdk.createOrder({
      externalOrderId: intent.externalOrderId,
      items: intent.items
    }, idempotencyKey);
  } catch (error) {
    const normalized = normalizeClientError(error);
    if (normalized.code === "EXTERNAL_ORDER_DUPLICATE") {
      // Look up the existing reference per policy and verify tenant ownership.
      // Do not assume every conflict means the prior request succeeded.
      throw new Error("Order reference conflict: reconcile before retry");
    }
    throw normalized;
  }
}
```

Types and functions such as `GeneratedOrdersApi` and `normalizeClientError` are **illustrative code**. Production implementations must establish idempotency key scope, fingerprinting, TTL, persisted intent, and recovery workflows on connection loss. Keys must never contain sensitive data or depend on the current timestamp on each retry.

### 23.2. Wrappers Must Not Silently Hide Contract Drift

If the server returns an unexpected error code or schema diverging from the spec, do not catch every error in a wrapper and turn it into `null`/`[]` just to keep the UI from throwing. Doing so corrupts business behavior and hides drift signals. Normalize while preserving status, code, and correlation metadata, emit metrics, and test for discrepancies.

## 24. “Contract Tests” Span Multiple Distinct Verification Levels

Saying “we have contract tests” is still not specific enough. An API contract covers **syntax, schema, behavior, and operations**, so verification needs multiple layers as well.

| Level | Purpose | Example | Does Not Prove on Its Own |
| --- | --- | --- | --- |
| **Spec lint** | Valid OpenAPI, consistent naming/style. | No duplicate `operationId`, every `$ref` resolves. | That the real server implements it right. |
| **Schema validation** | Body/requests match declared JSON Schema. | `quantity` integer ≥ 1. | DB uniqueness or tenant permissions. |
| **Example verification** | Do examples match response schemas? | `201` example contains required `createdAt`. | That a business result actually committed. |
| **Mock contract test** | Consumer handles simulated shapes/statuses. | `201`, `409`, `429`, `204`. | Post-commit timeouts, races, or real gateway behavior. |
| **Provider contract test** | Real server returns right method/status/schema/headers. | `409` includes Problem Details on business key collision. | All concurrency, scale, or security cases unless explicitly tested. |
| **Consumer-driven contract test** | Provider meets contract needs used by a specific consumer. | Consumer A needs `Order.id` and `status`. | Endpoints/flows outside that consumer's scenarios. |
| **Integration/E2E test** | Real components work together properly. | DB unique + outbox + auth + retry. | Full production scale and SLOs if environment is small. |
| **Non-functional/security tests** | Capacity, tenant isolation, fault tolerance. | Races, rate limits, malformed input. | A mathematical proof across all executions. |

A spec linter checking the string `format: date-time` does not replace verifying whether the system emits valid UTC/offsets. A consumer test calling `GET /orders/ORD-100` does not replace checking that `GET /orders/ORD-OTHER-TENANT` is rejected.

### 24.1. Mock Pass + Provider Pass Are Two Different Assertions

Suppose you test the same request:

```text
Against mock:
  POST /orders → 201 with sample id=ORD-100
  PASS: client can deserialize shape

Against provider:
  POST /orders → 201, Location matches created resource
  GET Location → order exists and belongs to caller tenant
  Retry same idempotency key → no second order
  Concurrent duplicate business key → at most one resource
  PASS: selected business/transport contract conditions hold
```

Asserting that `Order.status` belongs to an enum does not prove the whole workflow; choose appropriate **observables** for each kind of postcondition.

## 25. Provider Contract Verification: Testing the Real Server

A provider test creating an order in a test environment can:

1. Read a pinned OpenAPI version.
2. Provision isolated actors/tenants, auth, and test data.
3. Send HTTP requests through the exact route/gateway under test.
4. Compare status, media type, body, and headers against the contract.
5. Query/inspect business state if the contract promises side effects.
6. Clean up data safely without touching real accounts.

### 25.1. Pseudocode Test Example

```typescript
test("createOrder keeps a stable idempotent result", async () => {
  const key = "test-op-" + uniqueTestId();
  const body = {
    externalOrderId: "test-ext-" + uniqueTestId(),
    items: [{ sku: "SKU-TEST", quantity: 1 }]
  };

  const first = await api.post("/v1/orders", body, {
    headers: { "Idempotency-Key": key },
    auth: testTenantCredential
  });
  expect(first.status).toBe(201);
  expect(first.headers.location).toMatch(/^\/v1\/orders\//);

  const replay = await api.post("/v1/orders", body, {
    headers: { "Idempotency-Key": key },
    auth: testTenantCredential
  });
  // Exact replay status may be 200 or 201 depending on the API contract.
  expect([200, 201]).toContain(replay.status);
  expect(replay.body.id).toBe(first.body.id);

  const resources = await adminTestHarness.findOrdersByExternalRef(
    body.externalOrderId
  );
  expect(resources).toHaveLength(1);
});
```

Helpers like `uniqueTestId`, `api`, `testTenantCredential`, and `adminTestHarness` are **illustrative pseudocode** and must be implemented safely in a test environment. If a provider returns `202` and an operation resource instead, adjust tests to match the **real contract** rather than forcing every API to use 201 and identical bodies.

### 25.2. Response Validation Must Account for Content Negotiation

If a consumer sends `Accept: application/json`, the provider must not return `application/xml` simply because the response carries equivalent meaning. If a response has `Content-Encoding: gzip`, validators must decode content encoding properly; `204` has no body to validate as JSON. For gateway errors, separate the **application contract** from the **gateway error envelope contract**.

### 25.3. Status Codes Are More Than Numbers

A provider returning `HTTP 200 {"status":"failed"}` can be valid for a **GET operation monitor**, yet it cannot arbitrarily replace `HTTP 409` on `POST /orders` with a `{"success":false}` body while claiming the contract stayed intact. Tests must understand **HTTP methods and operation semantics**, not evaluate status codes out of context.

## 26. Consumer-Driven Contracts: Verifying the Real Intersection

Instead of the provider guessing whether clients use the entire API, a consumer can publish its critical interactions:

```text
Consumer: Mobile Checkout
Request:  POST /v1/orders
          Content-Type: application/json
          Idempotency-Key: stable-key
          body externalOrderId/items

Expected:
  201 → response contains id/status + Location
  409 + code EXTERNAL_ORDER_DUPLICATE → reconcile by reference
  429 + Retry-After → wait/backoff

Consumer: Warehouse Synchronizer
Request: GET /v1/orders/search?limit=100&cursor=...
Expected:
  200 → items[] and pageInfo.nextCursor
  400 + INVALID_CURSOR → restart safely
```

These interactions can be expressed with a consumer-driven contract framework (such as Pact where appropriate) or versioned, jointly reviewed fixtures/tests. No framework replaces **defining accurate semantic expectations**.

### 26.1. Benefits

- Providers know which fields and statuses consumers actually depend on.
- Breaking changes can be caught **before release**.
- Teams communicate using concrete test cases instead of vague promises that “it will stay compatible.”
- Contract artifacts become repeatable checks across provider versions.

### 26.2. Limitations

A consumer contract does not test cases it never declared. If all consumers only test the `201` happy path, `409`/timeout/tenant leaks can still occur. If only a mock broker records interactions, there is no guarantee the production server runs provider verification against the right version or deployment topology.

### 26.3. Avoid Letting Consumer Tests Lock Down Unpromised Details

If the spec says `Order` may gain optional fields later, consumer tests should not assert that **the body must contain strictly three keys and no more**, unless that is an explicit commitment. Consumer-driven tests should focus on **required observables** and real constraints, not turn JSON key serialization order or human-readable `detail` strings into an implicit protocol.

## 27. Testing What OpenAPI Struggles to Express: State, Races, and Dynamic Data

### 27.1. Domain Invariants

A business constraint like “the sum of succeeded and held refunds must not exceed the captured amount” requires testing **transactional behavior**:

```text
Given payment captured=500000 minor units
  refunded=200000
  held=0

When two requests concurrently reserve 200000 each
Then at most one new 200000 hold commits
And refunded + held <= captured remains true
And the rejected operation returns its documented conflict
```

A stateful mock can demonstrate `409` to a consumer, but real DB transactions and isolation enforce the invariant under concurrency.

### 27.2. Event/Webhook Ordering

```text
Received: operation.succeeded(version=7)
Then received: operation.running(version=5)

Expected: consumer does not overwrite version 7 with 5
```

An OpenAPI `webhooks` schema can validate event structure, yet **does not force receivers to deduplicate by eventId** or apply version ordering. Scenario tests covering duplicates, delays, invalid signatures, and failed ACKs are essential.

### 27.3. Pagination Consistency

Test multiple records sharing identical timestamps, plus inserts, deletes, and updates to sort keys between pages. If the API promises a snapshot, prove the cursor preserves the same dataset/version under those semantics. If live, document duplicates/missing items and consumer reconciliation; never promise “exactly once” just because an SDK page iterator loops to completion.

### 27.4. Infrastructure Failures Mid-Commit

Especially for POST:

```text
T1: DB commits order
T2: Server prepares to return 201
T3: Connection drops
T4: Client receives no HTTP response
T5: Client retries POST with same key
```

A static mock cannot prove crash recovery because it never actually commits. Tests using fault injection and real storage clarify idempotency semantics and operation lookup capability.

## 28. CI/CD: Detecting Drift Before Release

A recommended pipeline:

```mermaid
flowchart TD
    A["PR changing OpenAPI or server"] --> B["Parse + lint spec"]
    B --> C["Check references + examples"]
    C --> D["Compatibility diff vs released contract"]
    D --> E{"Approved breaking change?"}
    E -->|No| X["Fail PR / fix contract"]
    E -->|Yes| F["Generate SDK + compile"]
    F --> G["Mock-based consumer tests"]
    G --> H["Provider verification on test deployment"]
    H --> I["Security + concurrency + fault tests"]
    I --> J["Publish versioned docs/SDK"]
    J --> K["Release with observability"]
```

### 28.1. Linting and Diffing Are Necessary, Not the Final Verdict

A tool comparing OpenAPI versions can detect:

- Removed endpoints, HTTP methods, or parameters.
- Changing an optional field to required.
- Modifying response or request enums.
- Removing response statuses or schema properties.
- Changing media types or security requirements.

Yet it may **miss**:

- Changing default ordering in `description` or implementation.
- Changing business semantics of `409` while keeping the same status code.
- Shortening cursor or idempotency key TTLs.
- Increasing response latency from 200 ms to 30 s.
- Missing tenant isolation checks on the real server.
- Changing retry/side-effect behavior after timeouts.

Thus, **diff reports are input for human review**, not a substitute for evaluating behavioral and consumer compatibility.

### 28.2. Do Not Over-Trust Auto-Fixed Specs

Lint tools can rewrite `operationId` names or populate default missing statuses, yet those edits can change public SDK method names. Never auto-merge “format-only” edits into a released spec if they alter the generated SDK's API surface.

### 28.3. Keep Specs and Generated Artifacts Aligned to the Same Commit/Release

If the mock deploys from spec commit A, the SDK package builds from spec B, and the server runs release C, test results become misleading. Tag **spec revision, generator version, and server release** in build metadata and logs so you know exactly which components are being compared.

## 29. Limits of “Lint Green”, “Mock Green”, and “Compile Green”

These statements mean very different things:

```text
OpenAPI lint PASS
  → document meets enabled lint rules

Generated SDK TypeScript compile PASS
  → generated code passes typechecking/build in that environment

Mock-based client tests PASS
  → client handles the configured mock scenarios

Provider integration tests PASS
  → a set of expectations passed against the provider test environment

Production SLO/security PASS
  → requires separate observation/evaluation under real load, data, and permissions
```

### 29.1. Typical False Positives

| “PASS” Report | Why It Is Still Not Enough |
| --- | --- |
| Generated SDK has the right method name | HTTP path/query encoding may fail on reserved characters. |
| Create request compiles cleanly | API may return `409` due to unsimulated business state. |
| Mock auth passes with string `"token"` | Real server checks scope, audience, and tenant. |
| Mock returns the same order on retry | Real service lacks atomic deduplication under races. |
| SDK parses page 1 | Page 2 may loop, expire cursors, or change filters. |
| Swagger UI shows 201 | Gateway may return 502 HTML or network timeout. |
| Server response matches schema | Side effect may duplicate data or cross authorization boundaries. |
| Contract diff reports no breaking change | Default sort, TTL, or error semantics may have changed. |

### 29.2. Possible False Negatives

A spec validation tool might report an error because it does not yet support valid OAS 3.1 JSON Schema features; a generator might choke on `type: ["string","null"]` even though the server enforces it properly. In those cases, **verify tool compatibility** rather than intentionally degrading your contract just to appease an outdated tool.

## 30. Managing Versions Across Specs, Mocks, SDKs, and Servers

A system can have multiple **independent** version axes:

| Versioned Item | Example | What to Know |
| --- | --- | --- |
| API contract | `/v1`, `/v2` or date/media headers. | Which requests, responses, and semantics are supported. |
| OpenAPI document | `info.version: 1.2.0`, source revision. | Docs can change for bugfixes without bumping the major endpoint version. |
| Generated SDK package | `@shop/orders-sdk@3.1.0`. | API of the library itself, runtime dependencies, and generator output. |
| Mock fixtures/scenarios | `mock-cases@5`. | Which test cases/modes are being simulated. |
| Provider deployment | `orders-service 2026.11.27.2`. | Deployed code and applied migrations. |

**Never assume SDK v3 means it only calls HTTP API v3.** An SDK major version might increment due to TypeScript export changes, minimum runtime bumps, or error representations without changing the wire protocol version. Conversely, API v2 can be supported within the same SDK package if designed that way.

### 30.1. Breaking Changes When Regenerating SDKs

Changing OpenAPI is not the only thing that breaks an SDK:

- A generator upgrade switches signatures from positional args to a request object.
- Date mapping switches from string to `Date`.
- Exception types/names change, breaking callers' catch blocks.
- HTTP client dependencies change default redirect/retry behavior.
- Package switches to ESM-only, breaking legacy CommonJS environments.
- Enums shift from string unions to enum objects, breaking compile/runtime usage.
- Operation names change due to `operationId` tweaks.
- The SDK starts rejecting unknown fields it previously ignored.

Maintain an **SDK changelog** and appropriate semver/version policies even when the provider HTTP API remains unchanged.

### 30.2. Deprecation and Migration

When deprecating a field or endpoint, do not simply delete it from the newly generated SDK. Announce timelines, alternatives, migration guides, SDK version mappings, deprecation warnings in older versions, and transition contract tests. For HTTP, `Deprecation` and `Sunset` have dedicated RFCs, yet headers never replace clear documentation and partner communication.

### 30.3. Multiple SDK Languages

Passing TypeScript generator tests does not mean Java, Kotlin, Python, or C# SDKs are correct. Languages differ in nullability, integer precision, time types, HTTP stacks, async IO, and error handling. Run **at least one consumer smoke/integration suite per key language/runtime** instead of assuming all generated outputs behave identically.

## 31. Securing the Toolchain and Generated Code

Generators, specs, and templates are part of your **software supply chain**:

1. **Spec inputs are not implicitly trusted code.** They may contain remote `$ref` targets, URLs, example payloads, and vendor extensions from untrusted sources.
2. **Templates/codegen** emit source code or build scripts; execute only reviewed, version-pinned dependencies and templates.
3. **Plugins/packages** bring transitive dependencies and vulnerabilities; scan, lock, and review licenses and provenance.
4. **Public mock servers** can receive malicious traffic; set rate limits and never expose admin/test routes in production.
5. **Example credentials** must never be real secrets; never commit access tokens, private keys, or production PII in OpenAPI examples.
6. **Generated code** still requires SAST, linting, and dependency scanning; automated output does not guarantee security.
7. **CI permissions** should be least-privilege: doc/SDK generation jobs do not need production database or secret access.
8. **Remote refs** can change independently; bundle or pin sources by process to avoid building from unexpected external URL content.

### 31.1. Path and Header Injection Bugs

If a generator encodes path parameters improperly, an `externalOrderId` containing `/`, `?`, `#`, or special Unicode characters can alter the target URI. Test percent-encoding, query arrays/repeated parameters, header escaping, and path template precedence (`/orders/search` vs `/orders/{orderId}`). Never assume inputs are properly encoded by an SDK solely because their type is `string`.

### 31.2. Example Supply Chain Risks

Public documentation is widely indexed and copied. Putting a production token in an `example` leaks credentials even if later removed from Git. Use clear placeholders, secret scanning, and synthetic fixtures for realistic-looking data.

### 31.3. Mock Endpoints and SSRF

Some test/mocking harnesses allow forwarding requests or calling configured callback URLs. If URLs come directly from user input, that can enable SSRF against internal or metadata services. Enforce allowlists/origins, DNS/IP/redirect checks, and egress policies. Mocks should never hold broad network access solely for demos.

## 32. Case Study: Both SDK and Mock Are Green, Yet Partners Create Duplicate Orders

### 32.1. Context

An e-commerce platform integrates with an ERP partner. The provider publishes OpenAPI, generates a TypeScript SDK, and gives the partner a mock server.

Published contract:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: erp-order-00017
Content-Type: application/json

{
  "externalOrderId": "00017",
  "items": [{"sku": "SKU-12", "quantity": 2}]
}
```

The mock always returns:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-100
Content-Type: application/json

{
  "id":"ORD-100",
  "externalOrderId":"00017",
  "status":"created",
  "createdAt":"2026-11-27T09:00:00Z"
}
```

The partner runs unit tests and mock integration: all green. The provider also has a sequential order-creation test, but never tests two concurrent requests or lost responses. In real deployment, this happens:

```mermaid
sequenceDiagram
    participant C as ERP Consumer
    participant A as Order API
    participant D as DB
    C->>A: POST /orders + key K
    A->>D: INSERT Order ORD-201
    D-->>A: Commit
    A--xC: 201 response lost
    C->>A: Retry with new key K2
    A->>D: INSERT Order ORD-202
    D-->>A: Commit
    A-->>C: 201 ORD-202
    Note over C,D: Two orders due to missing scoped uniqueness protection
```

A secondary issue: the consumer SDK parses `externalOrderId="00017"` into the number `17` to “normalize types,” stripping leading zeros. Later, the client fails to reconcile references properly.

### 32.2. Why Each Tool Missed It

| Tool/Test | What Was Checked | What Was Missed |
| --- | --- | --- |
| OpenAPI lint | Valid paths, types, and refs. | Is `externalOrderId` preserved as an opaque string across all systems? |
| Static mock | `201` body deserializes cleanly. | Are state and idempotency keys persisted? |
| Generated SDK | Request/response types compile. | Client generates a new key on retry, coerces ID to number. |
| Provider happy-path test | One order gets created. | Concurrent duplicate inserts, DB unique constraints, and lost responses. |
| UI demo | Confirmation page appears. | Two orders committed in the DB with the same business reference. |
| HTTP monitoring | High `201` rate. | Business duplication and reconciliation mismatch. |

### 32.3. Fixing the Contract and Implementation

**Provider:**

1. Define `externalOrderId` as an **opaque string** unique per `(tenantId, externalOrderId)`.
2. Enforce a unique constraint in storage, not just a pre-insert “does it exist?” query.
3. Bind `Idempotency-Key` to tenant, operation type, and request fingerprint within a published TTL.
4. Persist the operation record and order business effect atomically or with a recovery protocol.
5. Map business duplicates to `409` with a stable Problem Details code; specify how same-key replays respond.
6. Add negative examples to the spec and stateful mock so consumers can practice error handling.
7. Test concurrency on a real DB, crashes after commit/before response, isolation, and downstream outboxes.

**Consumer:**

1. Persist a stable logical operation ID/key **before the first attempt**, and reuse it across retries.
2. Never mint a new key on timeout; never assume a timeout means the operation failed.
3. Preserve `externalOrderId` as a string across database reads/writes without stripping leading zeros.
4. Distinguish `409` business-key conflicts from valid same-key replays.
5. On ambiguous status, look up by reference and reconcile per contract.
6. Add client tests with mock/network fault injection and a real integration environment.

### 32.4. Running Regression Tests

```text
Test A — SDK serialize:
  input externalOrderId = "00017"
  wire body still contains "00017", not 17

Test B — same key replay:
  N concurrent POST same key + same fingerprint
  at most one logical order is committed

Test C — business-key collision:
  two distinct keys with same tenant+externalOrderId
  at most one order; other receives documented conflict

Test D — crash-after-commit:
  response first attempt lost
  retry using same key obtains reference to original order

Test E — token scope:
  tenant B cannot fetch/create/reconcile orders of tenant A

Test F — 429/503:
  client respects retry budget and Retry-After without minting new key
```

Only after these tests do you have strong evidence of contract enforcement. A good mock helps consumers start early; **responsibility for consistency remains with the provider holding authoritative storage**, and consumers must manage keys and references properly.

## 33. Practical Matrix: Which Tool Verifies What?

| Scenario | Static/Schema Mock | Stateful Mock | Generated SDK Test | Provider/Integration Test |
| --- | --- | --- | --- | --- |
| URI, method, query names | Good if spec/tool is right. | Good. | Good with wire assertions. | Must verify real gateway/routing. |
| Response JSON schema | Good. | Good. | Deserialization/type assertions. | Must validate provider output. |
| Request `required`/minLength | Only if validation is enabled. | Possible. | May compile, runtime uncertain. | Must test real validator. |
| `null` vs missing | Only with diverse fixtures. | Possible. | Especially useful for type/serialization. | Test real server contract. |
| `oneOf`/discriminator | May be incomplete. | Needs scripts. | Verifies generator mapping. | Validate real variants. |
| `204` no body | Good if scenario selected. | Good. | Verifies parser branch. | Verify server/gateway. |
| `409` Problem Details | Possible via fixture. | Simulates domain conflict. | Verifies errors/status/code. | Ensures real conflict handling. |
| `429 Retry-After` | Fixture headers. | Can simulate quota. | Verifies backoff policy. | Real quota/gateway behavior. |
| Invalid/expired token | Usually lacks real auth. | Can simulate. | Verifies auth header handling. | Security verification required. |
| Cross-tenant ID access | Not built in. | Needs identity model. | SDK does not guarantee it. | Real auth/object-level test. |
| Concurrent duplicate keys | Usually no. | Limited fidelity. | Client can issue concurrently. | Real DB unique/transaction test. |
| Idempotency after crash | No. | Usually not durable. | Tests client key reuse. | Storage + fault injection. |
| Paginated response shape | Yes. | Yes. | Yes. | Yes. |
| Stable pagination under mutations | No. | Needs complex model. | Tests checkpoint logic. | Real data/state/DB test. |
| Async `202` operation lifecycle | Per-state fixtures. | Good for UI flows. | Tests polling handler. | Real worker/queue/outbox test. |
| Webhook duplicate/order | Mostly manual fixtures. | Can emit events. | Tests receiver logic. | Signature/delivery integration. |
| Compression/streaming | Limited by tool. | Limited. | Runtime decode/parser tests. | Proxy/CDN/large-data test. |
| Gateway HTML/timeout | Needs fault proxy. | Needs advanced mock. | Tests network failure handling. | Real failure path via gateway. |
| p95/p99 performance | Not representative. | Not representative. | Microbenchmarks insufficient. | Real load/observability testing. |
| Security of SDK dependencies | No. | No. | SCA/SAST/toolchain scan. | Provider checks differ. |

This matrix is **guidance for selecting techniques**, not a claim that a specific tool definitely does or does not support every feature. An advanced mocking framework may support fault injection and stateful scripts, yet similarity to production must still be assessed against the real implementation.

### 33.1. A Minimum Test Plan for an Orders API

To avoid testing only the happy path, include at least:

```text
Transport/schema:
  GET/POST right path, params, Content-Type, Accept, headers, 201/409.

Validation:
  quantity 0, missing items, unknown field, null vs absent,
  malformed JSON, Unicode/leading zeros, max lengths.

Security:
  invalid token, wrong scope, cross-tenant get/create, response redaction.

Idempotency/concurrency:
  same key replay, same key different payload,
  different keys same business reference, crash-after-commit.

Pagination:
  limit 1/100, final page, cursor mismatch/expiry,
  tied timestamps, inserts/deletes during traversal.

Reliability:
  429/503/Retry-After, connection drop, gateway HTML error,
  malformed/truncated body, SDK deadline and backoff.

Evolution:
  new optional field, unknown enum, new error code,
  spec change + regenerated SDK across runtimes.
```

## 34. Practice Exercises

**Exercise 1 — Mock limitations.** A client sends a POST and a static mock returns 201 with an order ID. What has been verified, and what cannot yet be concluded about the real backend?

**Exercise 2 — Contract shape vs domain.** `quantity=2` passes schema validation, yet inventory is out of stock. Does the mock returning 201 prove the business logic is valid?

**Exercise 3 — OpenAPI security.** Does `security: [{bearerAuth: []}]` cause the server to validate JWTs and check tenants automatically? What tests are needed?

**Exercise 4 — Status handling.** An SDK calls `response.json()` on every `2xx`. What problem will it hit if the server returns `204 No Content`?

**Exercise 5 — HTTP errors.** The mock only returns JSON Problem Details, whereas the real gateway occasionally returns HTML `502`. How should the SDK react?

**Exercise 6 — Missing/null.** OpenAPI 3.1 defines `approvedAt` as required with `type:[string,"null"]`. The generated SDK emits `approvedAt?: string`. What is wrong here?

**Exercise 7 — oneOf.** `PaymentMethod` has card and bank transfer variants. The generator picks the first model for all payloads. Which tests are needed?

**Exercise 8 — Large numbers.** `externalOrderId="00017"` is converted into an integer by the SDK. What bugs can occur?

**Exercise 9 — Int64.** The backend returns 9007199254740993 in JSON, and a JavaScript SDK maps it to `number`. Why is this dangerous?

**Exercise 10 — Retries.** A client sends a POST to create an order, the server commits, and then the connection drops. The SDK retries with a new key. What can happen, and how do you fix it?

**Exercise 11 — Error codes.** An SDK switches on `problem.detail`. The provider changes the message language. What is a better design?

**Exercise 12 — Mock state.** Why does a static mock returning `ORD-100` multiple times fail to prove idempotency across restarts?

**Exercise 13 — Cursors.** A mock returns `hasNextPage:true` and the same `nextCursor` indefinitely. What protections does the client need?

**Exercise 14 — Pagination consistency.** Using a keyset cursor and stable sort, can you guarantee every record is seen exactly once when `updatedAt` changes continuously?

**Exercise 15 — SDK headers.** A generator only returns `Order`, dropping `ETag`/`Retry-After`. Which behaviors are affected?

**Exercise 16 — CORS.** A browser cannot call the API because of CORS, while the Node SDK still succeeds. Does that mean API authorization is working properly?

**Exercise 17 — Spec diff.** A tool reports no breaking changes because schemas are unchanged, yet the provider changes the default sort from `createdAt DESC` to `updatedAt DESC`. Can this be breaking?

**Exercise 18 — Test scope.** Provider contract tests only check the `201` happy path. Why can `409` conflicts and cross-tenant isolation still be broken?

**Exercise 19 — Packaging.** The SDK is regenerated with a newer generator, changing ESM/CJS exports even though OpenAPI did not change. Does the SDK need its own version and release note?

**Exercise 20 — SSRF.** A test harness accepts a callback URL for sending webhooks; an attacker supplies a private metadata endpoint. What are the risks and mitigations?

**Exercise 21 — Async.** A mock returns `202 + operationId` and always returns `succeeded` on the third poll. Can the client treat `202` as business success?

**Exercise 22 — Credential leaks.** An SDK automatically forwards bearer tokens when following redirects to a URL provided in a response. What is the issue, and how do you prevent it?

**Exercise 23 — Contract-driven workflow.** Name at least four verification layers from the OpenAPI source to SDK release.

**Exercise 24 — Consumer-driven contracts.** If one consumer only requires `Order.id` and `status`, can the provider drop `createdAt` that was promised in the public spec?

**Exercise 25 — Large files.** An endpoint streams multi-GiB NDJSON, but the generated SDK buffers and parses the whole response as a single JSON object. What needs to change?

**Exercise 26 — Fixing mismatches.** The mock, docs, and server return three different error shapes for a duplicate order. What should you do first instead of editing the mock to always return 201?

<details>
<summary>Suggested Answers</summary>

1. It only proves one mocked interaction has the right shape and parses as configured; it does not prove domain writes, auth, uniqueness, concurrency, durability, or performance.
2. No. Schema only checks input shape and ranges; business inventory requires real state and atomic enforcement; mocks can provide a 409 scenario to exercise the client.
3. No. It is a security requirement declaration; the server must validate tokens, claims, and permissions; test 401/403, audience/scope, and object/tenant-level access.
4. `204` has no response content; parsing JSON will fail. The SDK must branch on status/Content-Type and contract rules.
5. Do not assume Problem JSON is always returned; inspect status/content-type, preserve safe raw diagnostics, retry/abort per policy, and never mask errors as business success.
6. A **required** field means it must be present; a string/null union means its value may be null. An optional string allows omission and forbids null—wrong in both directions.
7. Test fixtures for each variant, valid/unknown discriminators, malformed/ambiguous variants, and round-trip serialize/deserialize against the real API.
8. Stripped leading zeros, altered identity/business key, broken lookup/uniqueness, potentially collapsing distinct IDs into one.
9. `number` cannot accurately represent every integer beyond `Number.MAX_SAFE_INTEGER`; use an exact wire representation and mapping such as string or a BigInt-aware codec.
10. A second order may be created without business-key protection; retain a stable idempotency key/fingerprint/scope and look up the operation when outcomes are ambiguous.
11. Use stable Problem `type`/`code` fields combined with HTTP status; `detail` is human-readable and may be localized.
12. A mock may simply return the same fixture repeatedly without persisting state; restarts, races, and transactions remain untested.
13. Max-page caps, repeated-cursor detection, deadlines, pagination invariants, and infinite-loop guards; test continuation on the real server.
14. No. Mutable sort keys can cause records to shift across cursors; use snapshots, change feeds, or reconciliation suited to the goal.
15. Conditional updates/ETags, cache revalidation, `429/503` retries, and diagnostics can break or go missing; expose raw-response access or a wrapper.
16. No. CORS is a browser policy, not a substitute for authentication/authorization; Node is not bound by browser CORS enforcement.
17. Yes. Ordering is part of the behavioral contract and affects pagination/sync; schema diffs miss semantic changes.
18. A single success test misses conflicts, tenant leaks, state validation, and retries after timeouts; dedicated negative, concurrency, and security suites are required.
19. Yes. The SDK has its own API surface and runtime compatibility, requiring versioning and changelogs even when the HTTP API stays unchanged.
20. SSRF to metadata or internal endpoints; validate callback destinations, redirects, DNS/IPs, egress allowlists, access permissions, and rate limits.
21. No. `202` only acknowledges acceptance and can still fail or be cancelled; track the operation to a terminal state and inspect postconditions.
22. Bearer tokens leak to external hosts; validate trusted origins/TLS, disable or control redirects, and never auto-forward credentials to arbitrary URLs.
23. Parse/lint spec, schema/example validation, compatibility diff, generate+compile SDK, mock consumer tests, provider verification, security/race tests, and publish versioned artifacts.
24. Do not rely on a single consumer test. The public contract may commit `createdAt` to other consumers; removing a field is breaking unless properly versioned/migrated.
25. Use a streaming/NDJSON parser with backpressure, bounded memory, abort support, checkpoints, and completeness checks; a low-level HTTP wrapper may be required.
26. Identify the canonical contract and consumer expectations, compare diverging sources, choose the semantically right behavior, add tests/fixtures, and update implementation, docs, and mocks consistently.

</details>

## 35. Checklist for Responsible Use of Mock Servers and Generated SDKs

1. **Goal:** Are you testing UI shapes, runtime semantics, security, or business effects? Is the test scope stated clearly?
2. **Source of truth:** Do OpenAPI, docs, and the server have a process to reconcile drift?
3. **Spec validity:** Are OAS version, refs, parameters, media types, errors, and examples parsed and linted cleanly?
4. **OpenAPI 3.1 features:** Do your generator and mock tools handle JSON Schema unions, nulls, `oneOf`, `allOf`, and discriminators properly?
5. **Examples:** Are there at least happy paths, auth errors, validation errors, conflicts, rate/overload responses, and empty collections?
6. **Mock mode:** Are static/dynamic/stateful/record-replay modes and covered fidelity dimensions documented?
7. **Mock security:** Are mocks free of real secrets/PII, with public traffic limits and callback URL safeguards?
8. **Business state:** Do you avoid treating a mocked `201` example as proof of DB commits or authorization?
9. **Idempotency:** Are scope, keys, fingerprints, TTLs, replays, concurrent races, and lost responses tested on real storage?
10. **SDK generation:** Are spec revision, generator version/templates, dependencies, and build targets pinned?
11. **Custom logic:** Is there a dedicated wrapper for authentication, idempotency, retries, polling, pagination, and telemetry?
12. **Data types:** Are null/missing, int64, decimals, timestamps, opaque IDs, and unknown enums tested for wire fidelity?
13. **HTTP:** Are `200/201/202/204/409/412/422/429/503`, media types, headers, and empty bodies handled properly?
14. **Errors:** Do app Problem Details, gateway HTML/empty responses, and network timeouts have safe fallbacks?
15. **Retries:** Are non-idempotent operations protected from blind retries, with deadlines, backoff, jitter, and `Retry-After`?
16. **Client runtime:** Have browser CORS, Node/mobile streams, TLS, module formats, and redirects been tested?
17. **Pagination:** Are default sorts, cursor binding/expiry, terminal pages, mutations, dedup, and checkpoint semantics clear?
18. **Async/webhooks:** Do consumers avoid treating `202` as success, and are event signatures, ordering, dedup, and cancel races tested?
19. **Large data:** Does the SDK avoid buffering files/NDJSON beyond RAM limits and support abort/streaming where needed?
20. **Provider tests:** Is the real server tested for schemas, statuses, headers, and business effects within test scope?
21. **Consumer contracts:** Are key interactions versioned and verified against the provider?
22. **Security:** Are object-level auth, tenant isolation, secret redaction, and arbitrary URL/SSRF protections tested?
23. **CI/CD:** Do spec diffs, example validation, SDK generation/compile, mock tests, and provider tests all run?
24. **Versioning:** Are API versions separated from SDK package versions, and are generator/runtime upgrades reviewed like releases?
25. **Observability:** Can production detect drift, unknown codes, retries, cursor failures, and SDK adoption?
26. **Review:** Does the team distinguish “tool PASS” from “implementation satisfies contract and business invariants”?

## 36. References and Conclusion

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): defines OpenAPI documents, operations, security schemes, examples, schemas, callbacks/webhooks, and specification constraints.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): foundation for schema validation, `type` unions, composition keywords, and null handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, media types, content negotiation, validators, `202`, `204`, `409`, `412`, and retry considerations.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): standard error response format and extension members; avoid branching logic on `detail` prose.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and `429 Too Many Requests`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache controls, validators, and privacy.
- [OpenAPI Generator](https://openapi-generator.tech/): ecosystem for generating client SDKs and server stubs from OpenAPI with varied generators and templates.
- [Swagger Codegen](https://github.com/swagger-api/swagger-codegen): OpenAPI/Swagger code generation tool; verify real spec version support.
- [Stoplight Prism](https://github.com/stoplightio/prism): example API mocking and validation tool driven by API descriptions; features depend on version and configuration.
- [WireMock](https://wiremock.org/): example HTTP stubbing/mocking tool usable for scenarios and fault testing; does not model real-system business invariants automatically.
- [Pact](https://docs.pact.io/): documentation on consumer-driven contract testing; provider verification still must run against the real implementation.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): risks covering object-level authorization, data exposure, resource consumption, and API inventory.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): reference for HTTP API security practices, credentials, validation, and logging.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): further reading on concurrency, failure semantics, event ordering, and cross-system consistency.

**Key takeaway:** **Mock servers** let teams develop early, check shapes, and practice configured scenarios; **auto-generated SDKs** cut boilerplate, enable type checking, and improve call consistency. Yet **neither proves the backend executes the business contract properly**. OpenAPI gives all parties a shared vocabulary for paths, schemas, responses, and security requirements; commitments like **resource-level authorization, uniqueness, idempotency, retries after timeouts, state transitions, pagination consistency, webhook delivery, and SLOs** must be designed, implemented, and proven with provider/consumer contract tests, integration/security tests, and real observability. Tools work best when you **know precisely what they verify — and what they leave unverified**.

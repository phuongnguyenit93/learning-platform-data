# Syntactic, Semantic, and Behavioral Contracts Callers Can Rely On

## 1. Why Can Valid JSON Still Be a Broken API?

An ordering application calls an inventory reservation API and receives HTTP `201 Created` along with JSON containing every documented field. However, the inventory system records the number of **cartons** reserved, whereas the ordering application assumes it is the number of **individual items**. The request is well-formed and the response is well-formed, yet the business outcome is wrong.

Another failure: the reservation API reports success, then the client resends the exact same request because the network connection dropped. The server creates a second reservation. If the caller was instructed that it could resend the request with the same deduplication key, this is a **behavioral** bug, even though both responses are valid JSON and each individual response has a clear meaning.

In integration API design, an **API contract** consists of the rules the provider commits to uphold and the consumer is permitted to rely on. To understand a contract, it can be divided into three complementary layers:

| Contract Layer | Question Answered | Example in Reservation API |
| --- | --- | --- |
| **Syntax** | What **shape** do sent and received messages have? | `POST /v1/reservations`, JSON containing `sku`, integer `quantity`, string `orderId`. |
| **Semantics** | What do the fields, codes, and operations **mean**? | `quantity = 3` means reserve **3 individual items**, not 3 cartons; `409` with `INSUFFICIENT_STOCK` means the warehouse lacks sufficient stock. |
| **Behavior** | Under specific conditions, states, and request sequences, how **will the system react**? | Reserve only when sufficient quantity exists; successful reservation reduces available stock; resending with the same key within the committed window does not create a second reservation. |

**Syntax lets two programs understand message structure; semantics ensures they interpret the content correctly; behavior makes outcomes predictable as systems interact over time.** The three layers are related, but do not substitute for one another. A contract may also specify authentication, authorization, load limits, versioning, and key operational properties.

## 2. Syntactic Contract: What Can Machines Verify Structurally?

The syntactic contract describes the exchange surface: HTTP methods, URLs, path/query parameters, headers, media types, body structure, data types, and verifiable structural constraints.

Suppose an inventory service publishes a reservation creation operation as follows:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Idempotency-Key: order-5831-stock-1
Content-Type: application/json
Accept: application/json

{
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "warehouseId": "HCM-01",
  "quantity": 3
}
```

In this example, syntactic commitments include:

- Use `POST` to `/v1/reservations`; do not substitute `GET` or send to another URL.
- `Content-Type: application/json` indicates the body is JSON; `Accept: application/json` states the desired response format.
- `orderId`, `sku`, and `warehouseId` are non-empty strings; `quantity` is an **integer greater than or equal to 1**; all of these fields are required.
- The `Idempotency-Key` header is a non-empty string, required for this operation per the illustrative contract.
- On success, the response includes explicitly typed fields, such as string `reservationId` and RFC 3339 date-time `expiresAt`.

A successful response might be:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/RSV-9027

{
  "reservationId": "RSV-9027",
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "warehouseId": "HCM-01",
  "reservedQuantity": 3,
  "status": "ACTIVE",
  "expiresAt": "2026-11-27T09:40:00Z"
}
```

The difference between `quantity: 3` and `quantity: "3"` is a **data type** difference; omitting a required field is a **structural** difference; an `expiresAt` timestamp violating the published format is a **syntactic** difference.

### 2.1. How Far Can Schemas Go?

JSON Schema, OpenAPI, or an appropriate message description language can express most shape rules. An OpenAPI 3.0.3 snippet illustrates **part** of the requirement:

```yaml
openapi: 3.0.3
info:
  title: Inventory Reservation API
  version: 1.0.0
paths:
  /v1/reservations:
    post:
      summary: Create a stock reservation
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orderId, sku, warehouseId, quantity]
              properties:
                orderId: { type: string, minLength: 1 }
                sku: { type: string, minLength: 1 }
                warehouseId: { type: string, minLength: 1 }
                quantity: { type: integer, minimum: 1 }
      responses:
        '201':
          description: Reservation created
          headers:
            Location:
              description: Path of the newly created reservation
              schema: { type: string }
          content:
            application/json:
              schema:
                type: object
                required: [reservationId, orderId, sku, warehouseId, reservedQuantity, status, expiresAt]
                properties:
                  reservationId: { type: string }
                  orderId: { type: string }
                  sku: { type: string }
                  warehouseId: { type: string }
                  reservedQuantity: { type: integer, minimum: 1 }
                  status: { type: string, enum: [ACTIVE] }
                  expiresAt: { type: string, format: date-time }
        '400':
          description: Invalid request
        '409':
          description: State conflict or idempotency key conflict
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

This is a **condensed specification for learning**: production use still requires error schemas, other responses, examples, policies, and semantic descriptions. Constraints like `minimum: 1` validate the **numeric input value**, but cannot prove that the warehouse actually has enough stock or reserved the right quantity.

### 2.2. Things Schemas Cannot Decide on Their Own

A schema knows `reservedQuantity` is an integer; it does not know which unit that integer uses, whether existing reservations were subtracted, or whether it represents an actual hold in the warehouse system. Nor does a schema prove atomicity of the reservation operation or determine what happens when two customers claim the last item at the same time.

Therefore, **schema validation is necessary but not sufficient**. An API can pass every structural check while still violating semantic or behavioral contracts.

## 3. Semantic Contract: What Do the Data and States Actually Mean?

The semantic contract defines the **correct interpretation** of the objects and values exchanged by the API. Even if both sides know a field is an `integer`, if they interpret its unit or calculation differently, the integration still fails.

For the reservation example, the following must be published clearly:

| Element | Semantic Interpretation in Example |
| --- | --- |
| `orderId` | Order identifier provided by the consumer, used to correlate the reservation with the order. |
| `sku` | Identifier for a sellable product type as defined by the inventory system. |
| `warehouseId` | Warehouse code requested for reservation; the operation is only permitted within the caller's access scope. |
| `quantity` | Number of **individual items** to reserve, a positive integer. |
| `reservedQuantity` | Number of items **successfully** reserved for this reservation, not total stock or requested quantity. |
| `status: ACTIVE` | The reservation is currently in effect at creation time, prior to being confirmed, cancelled, or expired. |
| `expiresAt` | UTC timestamp at which the reservation hold is expected to expire if no completion action occurs per the contract. |
| `201 Created` | The service created a new reservation resource; `Location` indicates where that resource is identified. |
| `409` / `INSUFFICIENT_STOCK` | Request is valid in shape, but sufficient stock cannot be reserved due to conflict with currently available inventory. |

### 3.1. Same Data Type, Different Meaning

For example, `quantity: 3` could be interpreted as three cartons, three pieces, or three packs. All three satisfy the `integer` schema yet yield different outcomes. Semantics must clarify **units**, **calculation rules**, **special values** (`0`, `null`, omitted fields), and **effective timestamps**.

In a payment API, `amount: 100000` must specify the currency and minor unit; in a telemetry API, `temperature: 25` must specify Celsius or Fahrenheit. Changing a field's meaning while preserving its name and data type allows older clients to succeed technically while failing functionally.

### 3.2. HTTP Status Codes and Business Error Codes

HTTP provides general semantics for status codes, yet a service still must specify clearly **which business error maps to which case**. Example conventions for the illustrative API:

| Case | HTTP | Suggested `error.code` | How the Caller Should Interpret |
| --- | --- | --- | --- |
| Missing `sku`, malformed JSON, or wrong type for `quantity` | `400` | `INVALID_REQUEST` | Fix the request before calling again. |
| Missing or expired credentials | `401` | `UNAUTHENTICATED` | Re-authenticate appropriately. |
| Lacks permission to reserve stock at the requested warehouse | `403` | `WAREHOUSE_FORBIDDEN` | Do not continue with current permissions. |
| SKU does not exist | `404` | `SKU_NOT_FOUND` | Product identifier could not be found. |
| SKU exists but available stock is insufficient | `409` | `INSUFFICIENT_STOCK` | Must reduce quantity, choose another warehouse, or change business decision. |
| Reusing the same idempotency key with a different payload | `409` | `IDEMPOTENCY_KEY_CONFLICT` | Two distinct operations must not share the same key. |
| Exceeded published request rate limit | `429` | `RATE_LIMITED` | Wait per retry policy, potentially using `Retry-After`. |
| Service temporarily unavailable | `503` | `SERVICE_UNAVAILABLE` | May consider safe retry per policy. |

A sample error:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Insufficient available stock to reserve 3 items",
    "requestId": "req-a731"
  }
}
```

In the illustrative contract, this error means **no new reservation was created by the failed request**. That is a *behavioral* promise tied directly to the semantics of the error. Consumers should branch on the stable `error.code`, not string-match `message`, since messages may be translated or reworded.

## 4. Behavioral Contract: What Happens to State and Over Time?

Syntax describes messages; semantics interprets them. The **behavioral** contract defines the relationship between a request, prior state, resulting state, and events occurring over time. In an API with write operations, this layer often determines the true reliability of the integration.

### 4.1. Preconditions, Postconditions, and Invariants

You can apply **design by contract** thinking:

- **Preconditions:** what must be true before execution? Example: valid token, user has warehouse permission, SKU exists, and `quantity >= 1`.
- **Postconditions:** when the operation reports success, what state must hold? Example: exactly one new reservation exists for the request, available stock has decreased accordingly, and the reservation has a reference ID.
- **Invariants:** what must hold across all operations? Example: reserved quantity does not exceed allocatable stock under warehouse rules; the same unit of stock must never be simultaneously allocated to two active reservations.

Each condition must be stated in a verifiable way. For instance, if the system permits overselling under a special policy, that policy must be stated explicitly instead of blindly asserting a "non-negative" invariant.

### 4.2. Two Requests Arriving Concurrently

Suppose a warehouse has only 3 available items left. Two clients almost simultaneously send requests to reserve 3 items each. If both succeed, the system has allocated 6 items when only 3 existed; that is a behavioral bug related to **concurrency**, even if every request and response is syntactically valid.

Under an example contract committing not to over-reserve stock, the correct outcome must be that only one request gets the 3 items, while the other receives `409 INSUFFICIENT_STOCK` (unless inventory was actually replenished between the two operations). The provider can use database transactions, locks, atomic conditional updates, or another mechanism to uphold the promise; **the client relies on the committed outcome, not the internal implementation**.

### 4.3. Retrying on Lost Responses: Conditional Idempotency

Under HTTP semantics, `POST` is **not inherently idempotent**. In this example, the contract can add an application-defined mechanism:

1. The consumer generates a unique `Idempotency-Key` for **one reservation intent**, e.g., `order-5831-stock-1`.
2. The server scopes the key to the caller identity and endpoint. Within **24 hours of first processing**, requests with the same key and same payload return the **original creation result** and do not create a second reservation.
3. If the same key is sent with a different payload, the server returns `409 IDEMPOTENCY_KEY_CONFLICT`.
4. Once the key expires after 24 hours, the caller **must not assume** resending is safe; it should look up the order/reservation status via a provided reconciliation mechanism before deciding to create a new one.

**Two different time windows:** the reservation in the example may expire after 10 minutes, while the idempotency key is retained for 24 hours. Replaying the original creation result does not mean the reservation is still `ACTIVE` at retry time. If current state is needed, the consumer must call a status lookup endpoint, such as `GET /v1/reservations/{reservationId}` when the service publishes one.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Reservation API
    C->>P: POST /reservations, key=K, quantity=3
    P->>P: Check stock, create reservation RSV-9027
    P--xC: 201 Created (response lost on network)
    Note over C: Unsure whether server processed it
    C->>P: Identical POST, key=K
    P-->>C: Return original creation result, do not create twice
    C->>P: GET /reservations/RSV-9027 (if needed)
    P-->>C: Current state of the reservation
```

This model is only a **proposed contract for the example**, not the default behavior of every system supporting an `Idempotency-Key` header. If publishing an idempotency mechanism, the API must clarify key scope, retention window, payload comparison rules, and error responses.

### 4.4. States and Event Ordering

A reservation may have a published lifecycle:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Created successfully
    ACTIVE --> CONFIRMED: Valid confirmation
    ACTIVE --> CANCELLED: Valid cancellation
    ACTIVE --> EXPIRED: Timed out without confirm/cancel
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The states and transitions here are illustrative only. The contract must specify clearly: can an `EXPIRED` reservation still become `CONFIRMED`, does calling `CANCELLED` multiple times cause an error, and how is observable outcome defined when expiration processing runs late. For an asynchronous API, it must also state when processing completes, how progress is queried, and which intermediate states may appear. The schema of the `status` field alone does not answer those questions.

## 5. Three Layers Together Form a Reliable Contract

You can picture the validation flow as follows:

```mermaid
flowchart TD
    R["Request from consumer"] --> S{"Valid syntax?"}
    S -- No --> E400["4xx: describe input error"]
    S -- Yes --> M{"Valid semantics and business rules?"}
    M -- No --> E4xx["Appropriate 4xx: permissions, not found, conflict..."]
    M -- Yes --> B["Execute committed behavior"]
    B --> O["Response + state consistent with contract"]
```

This is a **separation of responsibilities**, not necessarily the exact internal check order in every server. For example, a service may authenticate before reading the entire request; that does not change the requirement to return responses matching the public contract.

| Violation Type | Example | Consequence on Caller Side |
| --- | --- | --- |
| **Syntax** | API returns `reservedQuantity` as a string instead of an integer. | Deserializer or validator fails. |
| **Semantics** | API returns quantity in cartons instead of individual items. | Client computes wrong quantities despite parsing successfully. |
| **Behavior** | API processes the same idempotency key into two reservations. | Duplicate reservation, wrong inventory, or corrupted orders. |
| **Committed operational behavior** | API published a maximum 15-second data lag but returns data older than that limit. | Client makes decisions on data violating agreed freshness. |

## 6. Communication Contracts Must Account for HTTP, Security, and Operations

An API does not merely exchange JSON objects. Consumers also need to know how to call safely, handle network failures, and use the service within sustainable limits.

### 6.1. HTTP Establishes Built-In Expectations

- `GET` has safe and idempotent read semantics; this **does not guarantee** two responses at different times contain identical data, because system state can change.
- `PUT` and `DELETE` are defined as idempotent in intended effect, even though status codes or response bodies across calls may differ.
- `POST` is not inherently idempotent; if safe retries are needed for resource creation, design an appropriate mechanism and publish it explicitly.
- `200`, `201`, `202`, and `204` carry distinct semantics: success with content, resource created, accepted for processing but not yet complete, or success with no body. Do not substitute them arbitrarily if callers rely on the distinction.
- `400`, `401`, `403`, `404`, `409`, `429`, and `503` reflect different cause categories. Business error codes should supply stable additional detail so clients can choose how to react.

### 6.2. Security Is Part of Permitted Behavior

The contract needs to define authentication mechanisms, permission scopes, and resource visibility. For instance, the same syntactically valid request might be allowed for warehouse `HCM-01` but denied for another warehouse. **The server must enforce authorization checks**, even if the client hides action buttons. Consumers must not assume access rights merely because they know a URL or resource identifier.

Information such as access tokens, personal data, or internal details should not appear in publicly shareable error messages. When tracing is needed, use `requestId` or correlation IDs and appropriate logging mechanisms.

### 6.3. Reliability, Latency, and Limits Must Have Clear Scope

Contracts often specify **rate limits**, maximum payload sizes, pagination, data freshness, timeouts, and retryability. Latency or availability targets must include measurement methods and scope if treated as commitments; a statement like "the API is very fast" is insufficient for designing client systems.

When encountering `429` or `503`, callers should honor `Retry-After` if present and apply backoff, retry limits, and timeouts. Yet a timeout or network error **does not prove the server did not process the request**; especially for writes, rely on published idempotency or state reconciliation mechanisms to avoid duplicate side effects.

## 7. What Changes Break a Contract?

**Backward compatibility** in an API means clients complying with the old contract can still operate properly against the new version within prior guarantees. It must be evaluated across all three layers, not only by comparing two schema files.

| Change | Affected Layer | Compatibility Risk |
| --- | --- | --- |
| Change `quantity` from `integer` to `string` | Syntax | Clients reading/checking the old type may fail. |
| Remove `orderId` from a required response | Syntax | Clients relying on this field lose reconciliation data. |
| Keep `quantity` numeric but switch from **items** to **cartons** | Semantics | Clients parse it yet order the wrong amount. |
| Change `409 INSUFFICIENT_STOCK` to `200` with `status: FAILED` without notice | Semantics and behavior | Old clients mistake failure for success. |
| Switch reservation mechanism from atomic to eventual, allowing overselling | Behavior | Breaks the published invariant even if the response is unchanged. |
| Shorten idempotency key retention from 24 hours to 1 minute | Behavior | Clients retrying after 1 minute may create duplicate operations. |
| Change database while preserving exact observable commitments | Internal implementation | Usually compatible for callers. |
| Add an **optional** field to the response | Extensible syntax | Usually compatible if the contract permits consumers to ignore unknown fields; overly strict clients may still be affected. |

For incompatible changes, you can release a new version, support both in parallel for a defined window, provide a migration guide, and test with consumers. **Adding `/v2` does not automatically make a change safe**; you must document which commitments changed, which clients are affected, and when support for the old version ends.

## 8. Turning the Contract into Concrete Tests

Contract testing should not merely match JSON against one happy-path example. For the reservation API, you can build the following matrix:

| Test | Layer Protected | Expectation |
| --- | --- | --- |
| Missing `sku`, `quantity` is a string, or malformed JSON | Syntax | Receive `400 INVALID_REQUEST`, no reservation created. |
| `quantity = 3` in response | Semantics | System interprets and stores **3 individual items**, not 3 cartons. |
| Warehouse has 5 items, reserve 3 succeeds | Behavior | One reservation created; available stock decreases per rules. |
| Warehouse has 2 items, request to reserve 3 | Semantics + behavior | `409 INSUFFICIENT_STOCK`; no new reservation. |
| Two clients concurrently request to reserve all 3 available items | Behavior | No allocation exceeding 3 items occurs per published invariant. |
| After creation succeeds with lost response, resend same payload and key within 24 hours | Behavior | No extra reservation created; original creation result returned. |
| Reuse key with different payload | Valid syntax; invalid semantics + behavior | `409 IDEMPOTENCY_KEY_CONFLICT`. |
| Token lacks permission for specified warehouse | Security + behavior | `403`; no side effects. |
| Reservation expired, then confirm is called | State + behavior | Follows published state transition rules; does not silently confirm an expired reservation. |

Three levels of verification typically complement one another:

1. **Structural checks:** verify requests/responses conform to OpenAPI/schemas, supported headers, and status codes.
2. **Business example checks:** verify meaning and outcomes with known data, edge cases, units of measure, permissions, and business errors.
3. **Interaction sequence checks:** test retries, concurrency, timeouts, state transitions, idempotency, delayed data, and conditions spanning more than a single request.

Providers can run contract tests in their pre-deployment pipeline; consumers can capture key expectations and run integration or consumer-driven contract tests. They catch discrepancies early, but cannot replace aligning on undocumented rules.

## 9. How to Write a Contract Clear Enough for Others to Rely On

When preparing to publish an endpoint for another system, phrase commitments in testable language:

1. **Identify the operation.** Publish the HTTP method, URL, request/response format, and authentication requirements.
2. **Define the data.** State each required field, data type, value domain, unit of measure, rounding rules, meaning of `null`, and data effective timestamp if relevant.
3. **Specify conditions and outcomes.** Describe when the operation succeeds, rejection criteria, HTTP status/error code meanings, and effects on system state.
4. **Describe hard cases.** Clarify concurrency, retries, timeouts, idempotency keys, state transitions, consistency, and data freshness when they affect business logic.
5. **Publish operational boundaries.** Authentication, authorization, load limits, pagination, SLA/SLO if agreed, compatibility, and versioning policy.
6. **Prove with examples and tests.** Include success, error, and edge-case requests/responses plus behavioral tests so both provider and caller confirm a shared understanding.

A helpful wording check is to ask: *"If the server's database and programming language were completely replaced, could the consumer rely on this statement to keep working properly?"* If yes, it is likely an observable commitment that belongs in the contract. If it only mentions internal table layouts or thread pools not guaranteed to clients, it is usually an implementation detail.

## 10. Self-Check Questions

**Scenario 1.** The API still returns `200` and a numeric `price` field, but previously the price was in VND and now it is in USD. Which layer is this bug in? **Semantics**: the data type and HTTP status may still be valid, yet changing the currency unit corrupts data usage.

**Scenario 2.** The API makes a new header mandatory that old clients omit. What kind of change is this? Primarily a **syntactic/invocation-condition contract** change, potentially breaking compatibility since old requests are no longer accepted.

**Scenario 3.** Two requests each reserve 3 items when the warehouse only has 3, yet both receive `201`. What is the most critical defect? **Behavior**: the system fails to uphold its committed inventory invariant and concurrency handling.

**Scenario 4.** A client sends `POST` and hits a timeout. Can it conclude the request did not execute and resend unconditionally? **No.** A timeout only tells the client it did not receive a response in time. It must check the idempotency contract or state lookup mechanism before deciding to retry.

**Scenario 5.** The API adds a new response field without changing old fields. Is it guaranteed backward-compatible? **Not necessarily.** You must know whether the old contract permitted extensible fields and whether clients ignore unknown fields.

An API can truly serve as a **communication contract between systems** when callers clearly know **what to send** (syntax), **how to interpret results** (semantics), and **what to expect across states, time, and errors** (behavior). Implementations may change, but published commitments must be upheld or transitioned in a controlled manner when releasing a new contract.

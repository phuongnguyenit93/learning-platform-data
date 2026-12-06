# Reviewing a Contract for Security, Reliability, Performance, and Compatibility

Designing an API means designing a **communication contract between systems**: callers need to know how to send requests, how to interpret responses, what success requires, what errors may occur, and how upgrades will affect existing integrations. An API returning schema-valid JSON can still be dangerous if it leaks customer data, creates duplicate orders on retry, degrades severely under load, or changes behavior and breaks existing partners.

This lesson practices **reviewing an API contract across four dimensions**: security, reliability, performance, and compatibility. Rather than treating them as four disconnected checklists, we use an order-integration scenario to show how each decision affects the others. The durations, limits, and identifiers below are **illustrative assumptions** and must be replaced with measured data, policies, and actual system capacity in implementation.

## 1. Context and the Initial Contract

A retail platform exposes an order-creation API so partner ERPs can submit orders from their own systems. ERPs may lose connectivity and need to retry. Another partner may send hundreds of orders concurrently during peak events. Orders must verify prices, permission to use the shipping address, product availability, and inventory before confirmation.

The development team proposes an initial contract:

```http
POST /v1/orders?api_key=key_example_123 HTTP/1.1
Content-Type: application/json

{
  "customerId": "customer-887",
  "items": [
    { "sku": "SKU-101", "quantity": 2, "unitPrice": 125000 }
  ],
  "shippingAddressId": "address-41"
}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": true,
  "orderId": "order-901",
  "message": "Created"
}
```

The documentation currently says only: "Resend the request on error; GET returns up to 10,000 orders; JSON will be updated when new fields are added." There is no specification for errors, timeouts, per-customer permissions, duplicate request control, or versioning.

At first glance, the endpoint looks simple. Yet when reviewed against **real operational scenarios**, at least four groups of risks emerge:

| Dimension | Findings in initial contract | Potential consequences |
| --- | --- | --- |
| **Security** | API key in query string; client supplies `customerId` and `unitPrice` without verification rules | Secrets may appear in logs; cross-tenant access; price tampering |
| **Reliability** | `POST` can be retried without idempotency; `200` does not clarify whether the order was saved or merely accepted | Duplicate orders, ambiguous state when responses are lost |
| **Performance** | No limit on body size or order line items; list returns up to 10,000 records without clear pagination | High memory use, slow response times, and database load |
| **Compatibility** | Only a `success` flag and `message` string; no enums, error codes, change policy, or version lifecycle | Each partner guesses differently; changing one detail can cause a breaking change |

A good review must propose **concrete contract changes**, how to prove those changes work, and who owns them. Writing "needs better security" or "should be faster" is not actionable for implementation and testing.

## 2. Defining the Contract and Obligations That Must Hold

Before changing the endpoint, agree on **the obligations the API must uphold**:

1. Partners can create or view orders only within their granted tenant and permission scope.
2. Selling prices, item availability, and ordering rules are verified against authoritative data in the business service; arbitrary client-supplied prices are never accepted.
3. When a partner resends the **same order-creation intent** after a timeout or lost response, the system creates no unintended extra orders.
4. Callers can distinguish **request accepted**, **processing**, **order created**, and **failed**.
5. A dependency error never turns an incomplete operation into a "successful" order; data stays consistent enough to make valid transaction decisions.
6. The API defines clear rate, time, size, and query limits so partners can plan capacity.
7. Clients integrated against the published contract continue working when the server upgrades under the compatibility policy.

In this scenario, **asynchronous acceptance** is chosen because order verification may depend on external systems and exceed the desired HTTP deadline. This is an **example choice**, not a mandate for every order-creation API. If the service can verify and persist the resource immediately within the request, `201 Created` with `Location` may be the cleaner contract.

The contract is split into two resources: the *order submission* and the confirmed *order*. This separation clarifies intermediate states while processing is unfinished:

```mermaid
flowchart LR
    ERP["Partner ERP"] -->|"POST /v1/orders"| GW["Gateway"]
    GW --> API["Order API"]
    API --> STORE["Persist submission durably"]
    STORE --> WORKER["Order workflow"]
    WORKER --> INV["Inventory"]
    WORKER --> PRICE["Pricing"]
    WORKER --> ORDER["Order when valid"]
    ERP -->|"GET /v1/order-submissions/{id}"| GW
```

The gateway enforces ingress policies, while the Order service checks resource-level permissions and owns business rules, deduplication, and consistency. If a BFF serves web/mobile apps, the BFF only adapts communication shape per client type; it never decides in place of the Order service whether an order was created.

## 3. Security Review: Who Calls, What They Can Do, and Which Data Is Trusted?

### 3.1. Authentication and keeping credentials confidential

Avoid placing access tokens or API keys in URLs, as URLs appear in access logs, history, analytics, and diagnostics. Example moving to HTTPS with `Authorization: Bearer`:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7350b34b-8c65-4aa5-8a2e-1e04d389e49a
```

This is an example using a bearer token; **not every system must choose the same token type**. The contract must specify token issuance/rotation, lifetime, audience, *scopes*, revocation, and TLS requirements. When using JWTs, validation must verify the signature with allowed algorithms/keys, issuer, audience, expiration, and relevant claims — never merely decode the payload and trust its contents.

Never place secrets in error bodies, logs, metrics, traces, or documentation examples using real credentials. The value `key_example_123` in the initial contract is illustrative only and not a real key.

### 3.2. Tenant and resource-level authorization

A valid token does **not** prove the caller may create orders for any `customerId`. In a multi-tenant environment:

- Tenant identity must bind to a trusted authenticated principal; never trust a caller-supplied `X-Tenant-Id` header blindly.
- The business service verifies the partner has permission to order for the specified customer and use the specified `shippingAddressId`.
- Action-level permissions: `orders:create` does not automatically grant `orders:read:any` or access to another tenant's orders.
- Submission status endpoints must verify the caller is authorized to view that specific submission; knowing `submissionId` is not an access grant.
- Rejection responses must follow a consistent cross-tenant non-disclosure policy, using `403` or `404` as appropriate.

Specifically enforce **object-level authorization**, not just coarse gateway scopes. The gateway handles initial authentication; the Order service holds the context to make the final business authorization decision.

### 3.3. Separating caller-supplied inputs from authoritative data

The partner sends only SKU, quantity, and shipping reference; `unitPrice` must not be used as the final selling price. The business service fetches valid quotes and verifies permissions, quantity limits, product status, and inventory before confirming the order.

Revised request example:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 7350b34b-8c65-4aa5-8a2e-1e04d389e49a
Content-Type: application/json

{
  "externalReference": "erp-2026-00125",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ],
  "shippingAddressId": "address-41"
}
```

The contract must define mandatory validation: `items` non-empty, `sku` matching format and length limits, `quantity` as an integer within bounds, `externalReference` constrained by character set and length, line-item count capped, and body within maximum size. These limits must be published and synchronized across gateway, schemas, and service.

For URIs or resource references sent by clients, the server must never automatically fetch uncontrolled internal URLs. If the system must fetch external resources, enforce allowlists and destination checks to prevent SSRF.

## 4. Reliability Review: Knowing How Far a Request Progressed

### 4.1. Responses reflect actual state

When the server has **durably persisted the request** for further processing but the order is not yet confirmed, it returns, for example:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/order-submissions/sub-125
Cache-Control: no-store

{
  "submissionId": "sub-125",
  "state": "accepted",
  "statusUrl": "/v1/order-submissions/sub-125"
}
```

`202 Accepted` indicates the system accepted the request for processing; **it does not commit that the final business outcome will succeed**. If the request cannot be persisted within the published durability guarantee, never return `202` as if it were accepted.

The client polls status:

```http
GET /v1/order-submissions/sub-125 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "submissionId": "sub-125",
  "state": "succeeded",
  "orderId": "order-901",
  "orderUrl": "/v1/orders/order-901"
}
```

Example lifecycle: `accepted → processing → succeeded` or `accepted/processing → failed`. For `failed`, the response provides a stable business error code and safe details for the partner to handle or reconcile. The API should publish submission retention duration, polling frequency, and cancellation or expiration rules (if any).

### 4.2. Idempotency to prevent duplicates on retry

Clients can time out after the server has accepted and persisted the submission. Never infer that "no response received" means "nothing was created." This contract requires `Idempotency-Key` on `POST /v1/orders`.

Illustrative rules to publish and enforce:

1. Keys are checked within the scope of **authenticated tenant + operation + key**; do not share a single global keyspace where two tenants collide.
2. The server stores the key alongside a **normalized payload fingerprint** and acceptance result atomically with submission creation or an equivalent durable structure.
3. Two requests with the same key and equivalent payload within the retention period map to **the same submission**, creating no new business request.
4. Reusing the key with a different payload returns a deterministic error, such as `409 Conflict` with `code="IDEMPOTENCY_KEY_REUSED"`.
5. The contract states the **key retention window**, e.g., 24 hours in this hypothetical system, and behavior after expiration. Once expired, reusing the key may no longer deduplicate; the client must reconcile via `externalReference` or status endpoints per policy.
6. When two concurrent requests send the same key, key storage must resolve races atomically. Never run a separate SELECT "does key exist" followed by INSERT without a unique constraint or transaction.

`Idempotency-Key` is not an authentication mechanism, does not replace a business key if the system requires a unique `externalReference`, and does not automatically make downstream side effects in Inventory/Payment idempotent. Those components need their own duplicate protection and reconciliation inside their workflows.

### 4.3. Timeouts, retries, and dependency failures

The contract must tell callers which errors may be retried, after how long, and how:

| Scenario | Expected behavior |
| --- | --- |
| `400` due to malformed JSON | Fix request; do not retry unchanged |
| `401` or `403` | Fix authn/authz; do not auto-retry indefinitely |
| `409` due to idempotency key reused with different payload | Stop and resolve key conflict |
| `422` due to syntactically valid data violating input rules | Fix data; do not retry unchanged |
| `429 Too Many Requests` | Slow down; respect `Retry-After` if provided |
| `503 Service Unavailable` | May backoff and retry while within deadline and idempotency holds |
| Timeout or connection drop after `POST` | Query submission if an ID is known; otherwise retry with **same key, same payload** per policy |

Configure timeouts per hop and overall deadline. Retries require attempt caps, exponential backoff with jitter, and an overall budget; gateway, BFF, and client should not multiply nested retries uncontrollably. For long tasks, the HTTP request confirms durable acceptance only; the internal workflow runs independently with trackable state.

If payment or inventory hold times out, the Order service must not assume it succeeded or failed. Use correlation keys, status lookups, and/or designed compensating actions. Avoid returning `succeeded` before business conditions are genuinely confirmed.

## 5. Performance Review: Predictable and Measurable Limits

### 5.1. Bounding the cost of a single request

Two HTTP requests to `POST /v1/orders` can carry vastly different costs: an order with 2 line items versus an order with 50,000 line items. Both schemas and runtime layers must cap size and complexity.

| Control | Illustrative contract | Purpose |
| --- | --- | --- |
| Line-item count | `1–100 items` | Prevents a single request from causing huge fan-out |
| Quantity per line | Integer `1–1000`, with total check | Blocks abnormal quantities |
| Body size | e.g., max `256 KiB` | Bounds parsing and memory cost |
| HTTP submission acceptance latency | e.g., p95 ≤ `300 ms` under defined load | Lets callers set realistic timeouts |
| Partner traffic | Published per-tenant quota/rate limit | Prevents one tenant from starving shared resources |
| Active worker concurrency | Server-side queue/concurrency caps | Protects dependencies during spikes |

These numbers are for illustration only. Before committing to SLOs, measure with representative workloads: valid/error ratios, average and upper-bound item counts, dependency latency, and peak concurrency. The `202` response p95 measures **acceptance** time, not end-to-end order completion p95. Define two separate SLIs/SLOs.

The gateway may reject oversized payloads with `413 Content Too Large` and enforce edge rate limits. The service also needs independent validation because internal callers may bypass the public gateway. Under overload, returning controlled `429` or `503` responses with retry guidance is generally safer than maintaining an unbounded queue.

### 5.2. List queries: do not load 10,000 orders at once

Replace "`GET /v1/orders` returns up to 10,000 orders" with paginated results using a capped `limit`, e.g., max 100:

```http
GET /v1/orders?limit=50&status=confirmed HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "items": [
    { "id": "order-901", "status": "confirmed", "createdAt": "2026-11-27T09:00:00Z" }
  ],
  "nextCursor": "opaque-cursor-example"
}
```

The contract must state a stable sort order (e.g., `createdAt DESC, id DESC`), cursor semantics, cursor TTL, filter bounds, and invalid-cursor responses. Cursors must bind to caller permissions and relevant filters; callers must not be able to switch tenants by tampering with a cursor. Paginating over mutating data can still encounter inserts or deletes; document list consistency guarantees and consider snapshots when business needs require them.

Project only fields needed for the view and avoid embedding full customer objects in list responses. If filtering/sorting is supported, accept only allowlisted field names backed by appropriate indexes and cost caps; never pass raw client filter strings into SQL.

### 5.3. Caching, compression, and aggregation load

Per-tenant order data is sensitive; never enable shared caching for authenticated responses. For example, submission status uses `Cache-Control: private, no-store` to prevent unintended caching of order data. For public, infrequently changing data, use appropriate ETags/caching and compression when beneficial; measure actual CPU, payload size, bandwidth, and latency.

If a BFF calls Catalog, Pricing, and Order services to assemble a screen, design explicit timeout budgets, bulkheads, and fan-out limits. A recommendation service failure might degrade gracefully; a mandatory pricing failure during order confirmation cannot be ignored. Performance optimizations must never produce responses with untrusted prices or bypassed permissions.

## 6. Compatibility Review: Protecting Integrated Clients

Not every JSON change is safe. Compatibility depends on schemas, behavior, real data, and how existing clients actually consume the API.

| Proposed change | Risk to existing clients | Handling approach |
| --- | --- | --- |
| Rename `orderId` to `id` and remove old field | Clients reading `orderId` break | Keep legacy field during transition or release a new contract/version |
| Change `status="confirmed"` to `"succeeded"` | Enum branching breaks | Document enums; even adding new values can break strict clients |
| Change `totalAmount` type from number to string | Breaks parsing and arithmetic | Treat as breaking change; design a new version |
| Require a new request field for all clients | Legacy clients fail despite previously valid payloads | Use safe defaults, transitional support, or a new version |
| Add optional response field | Usually extensible, though strict parsers may still reject it | Test with real consumers, communicate clearly, preserve legacy field semantics |
| Lower `limit` cap or change list sort order | Can break polling/pagination | Announce and support transition per policy |
| Change synchronous `201` POST to async `202` | Clients expect `orderId` immediately | Major behavioral change; requires versioning or explicit agreement/migration |
| Change error code meaning and retry rules | Clients may retry wrongly or halt processing | Keep error contract stable and test error scenarios |
| Make `Idempotency-Key` mandatory | Legacy clients get rejected | Requires migration plan, adoption tracking, and deprecation deadline |

Thus, the revised contract in this lesson represents a **target design for a phased version**, not an unannounced in-place replacement of an active partner API. For a live API:

1. Inventory partners/clients and the fields, error codes, and response latencies they rely on.
2. Publish the new contract alongside OpenAPI, SDK samples, `202` and idempotency guides; maintain the old version for the agreed support window.
3. Have partners test in sandbox and pass contract tests before shifting traffic.
4. Track old vs. new version traffic, per-client errors, and migration progress.
5. Retire the old version only after notice, transition window, acceptance criteria, and a rollback plan.

URI versioning like `/v1` or `/v2` is only a notation. A **compatibility policy** is needed for schemas, semantics, error codes, required fields, and generated data; changing the version number alone does not guarantee successful integration.

## 7. Revised Contract: Illustrated with OpenAPI

The following OpenAPI 3.1 snippet focuses on the **core commitments** of the example. It does not replace a full production specification: remaining error responses, security bounds, final outcome schemas, permission descriptions, and edge examples must be completed before publication.

```yaml
openapi: 3.1.0
info:
  title: Partner Order API
  version: 2.0.0
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []
paths:
  /v2/orders:
    post:
      operationId: submitOrder
      summary: Accept an order creation request
      description: >
        Idempotency-Key is required. A 202 result confirms the submission
        was durably accepted, not that the order has finished creating.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Client-generated key scoped to tenant and operation;
            key retention duration is published in the API documentation.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/SubmitOrderRequest'
      responses:
        '202':
          description: Accepted for asynchronous processing
          headers:
            Location:
              description: Submission status URI
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Submission'
        '409':
          description: Idempotency key reused with a different payload
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '429':
          description: Rate limit exceeded
          headers:
            Retry-After:
              description: Time or seconds until retry if determinable
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
  /v2/order-submissions/{submissionId}:
    get:
      operationId: getOrderSubmission
      summary: Check order submission status
      parameters:
        - in: path
          name: submissionId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Current submission status
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Submission'
        '404':
          description: Not found or not permitted to view
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    SubmitOrderRequest:
      type: object
      required: [externalReference, items, shippingAddressId]
      properties:
        externalReference:
          type: string
          minLength: 1
          maxLength: 100
        shippingAddressId:
          type: string
          minLength: 1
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
                maxLength: 80
              quantity:
                type: integer
                minimum: 1
                maximum: 1000
    Submission:
      type: object
      required: [submissionId, state]
      properties:
        submissionId:
          type: string
        state:
          type: string
          enum: [accepted, processing, succeeded, failed]
        orderId:
          type: string
          description: Present only once the order has been created successfully
        orderUrl:
          type: string
        code:
          type: string
          description: Business error code if submission failed
    ApiProblem:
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
        code:
          type: string
        traceId:
          type: string
```

**What to look for when reviewing an OpenAPI sample:** The schema describes data shape, but **does not prove** tenant authorization, atomic idempotency storage, actual quotas, authoritative pricing checks, or that `202` is returned only after durable persistence. Those properties must be documented in behavioral specs, acceptance criteria, and integration tests.

Conversely, properly implemented code is still insufficient if documentation omits responses and errors; partners cannot program retries, display states, or handle breaking changes around undocumented behavior.

## 8. Consistent Error Design So Clients Act Correctly

An error response should use an appropriate HTTP status, a machine-readable error code, clear information, and a safe correlation ID:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Request key already used for different data",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "traceId": "req-6bc91"
}
```

`application/problem+json` follows HTTP *problem details*; `code` and `traceId` are API-defined extension fields. `traceId` helps partners report issues to support, without granting public lookup access to sensitive data via that ID alone.

| HTTP status | Intended meaning in this problem | Typical client action |
| --- | --- | --- |
| `202` | Submission accepted, business processing incomplete | Store `submissionId` and poll/track |
| `400` | Request syntax/format error | Fix request |
| `401` | Valid authentication missing | Refresh/establish credentials |
| `403` | Authenticated but not authorized | Do not retry unchanged |
| `404` | Resource not found within permitted scope | Check ID/permissions; avoid cross-tenant disclosure |
| `409` | Idempotency or state conflict per contract | Resolve conflict |
| `422` | Syntactically valid data fails rules | Fix data per error code |
| `429` | Rate limited | Slow down, follow retry policy |
| `503` | Service temporarily unavailable | Backoff while within deadline; keep the same retry key |

Never return all errors as `200 {"success": false}`, because HTTP tooling, observability systems, and clients struggle to detect failures. Also never return SQL, stack traces, tokens, or another tenant's data in error bodies. To keep clients from depending on `title`/`detail` prose, provide meaningful `code` values with a stable lifecycle.

## 9. Review Matrix: Findings, Severity, and Exit Criteria

A review must translate findings into concrete items with severity and verification criteria. The table below assumes the API is pre-release:

| Finding | Priority | Required change | Acceptance criteria |
| --- | --- | --- | --- |
| Auth key in URL | **P0** | Move to header-based auth, require TLS, redact logs | Zero tokens in URLs/logs/traces; legacy endpoint handled via migration plan |
| No checks on tenant, customer, or shipping address | **P0** | Bind identity, enforce authorization in Order service | Cross-tenant access attempts rejected without leaking resources |
| Client supplies final price | **P0** | Server validates price via authoritative source | Modifying `unitPrice` in request cannot alter charged amount |
| `POST` retry causes duplicate orders | **P0** | Idempotency with atomic key persistence and submission states | Retries within retention window resolve to one submission with zero duplicate side effects |
| `200` conflates accepted and completed | **P0** | `202` + status endpoint; explicit states and final errors | Partners distinguish pending/succeeded/failed via contract |
| Unbounded body, line items, and concurrency | **P1** | Schemas, quotas, body limits, concurrency caps | Load tests and oversized payloads still protect resources |
| 10,000-order list lacking pagination | **P1** | Cursor and capped `limit`, stable ordering | Multi-page queries stay within cap; invalid cursors handled cleanly |
| Missing error taxonomy | **P1** | Error contract, error codes, and retry guidance | Contract tests cover primary errors |
| No migration path for existing clients | **P0 before migration** | New version, sandbox, deprecation policy | Legacy partners keep working during support window; migration tracked |
| No partner-facing quality telemetry | **P1** | Metrics, traces, dashboards, and alerts | p95 acceptance rate, completion time, and per-route errors measured |

P0/P1 priorities reflect an assessment **in this hypothetical context**, not a universal standard across organizations. If the system has no live users yet, the team can fix the required items before launch; if the API already serves partners, changes must ship with a compatibility and migration plan.

## 10. Four-Dimensional Test Plan on the Same Contract

### Security and data

- Send invalid/expired/wrong-audience tokens: rejected before business processing.
- Use tenant A's token to pass tenant B's `shippingAddressId` or query B's `submissionId`: cross-tenant access blocked.
- Send off-contract `customerId` or `unitPrice`: cannot bypass pricing/permission rules; error format matches published schema.
- Send oversized strings, out-of-bounds quantities, wrong types: validation triggers; no secrets/PII in logs.

### Reliability and state

- Send two concurrent `POST`s with the same key and payload: only one submission and zero duplicate orders.
- Resend the same key after a lost `202` response: returns the same submission per policy.
- Send the same key with a different payload: `409` per error contract.
- Inject Pricing/Inventory timeout: order is never falsely marked `succeeded`; workflow handles pending/failed/reconciliation properly.
- Apply load triggering rate limits: `429` returned and client retry logic avoids retry storms.
- Restart workers after returning `202`: submissions are not lost and either resume or fail explicitly.

### Performance and scalability

- Measure p50/p95/p99 submission acceptance with typical and max-bound payloads; verify CPU, memory, and connection usage.
- Measure **workflow completion time** separately from `202` response time; verify queue depth and recovery when dependencies slow down.
- Test pagination with over-limit values and invalid cursors: errors or normalization match contract; no unbounded queries.
- Run multi-tenant load to catch noisy-neighbor scenarios where one tenant starves another's workers.

### Compatibility and evolution

- Run consumer-driven contract tests or sandbox tests against at least one existing client.
- Verify how clients handle added response fields and new enums under commitments; never assume every client ignores unknown fields.
- Test switching from synchronous `201` to asynchronous `202` as a **version change**, supporting both contracts during transition.
- Use OpenAPI diffs to catch schema changes, then manually review semantic shifts that automated diffs miss (permissions, ordering, error codes, latency, retries).

Mark items "passed" only with evidence: test results, redacted HTTP traces, load numbers, and partner test reports. An endpoint passing in a local dev environment does not prove duplicate protection, proper authorization, or compatibility with live clients.

## 11. Observing the API to Catch Contract Failures in Production

Post-release, measure **actual contract behavior**, not just request counts:

| Signal | What it detects |
| --- | --- |
| `2xx`/`4xx`/`5xx` rates and machine error codes by route | Client misuse, backend errors, or unexpected policy shifts |
| p95/p99 latency of `POST /orders` | Whether submission acceptance meets deadlines |
| Time from `accepted` to `succeeded/failed` | How long workflows actually take |
| Submission failure rate by cause | Input validation issues vs. business dependency failures |
| Idempotency hits and key/payload conflicts | Whether partner retries are healthy or causing conflicts |
| `429` by client group and queue depth | Whether quotas/concurrency stay balanced |
| `/v1` vs. `/v2` traffic share | Version migration progress and sunset readiness |

Metrics should use bounded-cardinality labels such as `route="/v2/orders"`, `status_class="4xx"`, or `error_code="IDEMPOTENCY_KEY_REUSED"` from a fixed catalog. Never put `orderId`, `submissionId`, `clientId`, tokens, or customer IDs into metric labels; use access-controlled logs/traces to look up specific requests. Correlation IDs propagate across hops, while sensitive business data and tokens must be redacted.

Operations teams must align on diagnosis: rising `409`s may indicate a client mutating payloads on retry; fast acceptance p95 with slow completion points to worker/dependency saturation; rising `401`s after an upgrade may signal a breaking auth change. Dashboards should distinguish these causes instead of blaming a vague "API error."

## 12. Synthesis Exercise: Choosing the Right Decision

Evaluate four proposals raised during a design review:

**Proposal A:** "To keep the API lightweight, skip permission checks in the Order service because the gateway already validated the token."

**Review note:** Rejected. The gateway validates identity and coarse policies, whereas only the Order service holds context for tenant, shipping address, and business-state authorization. Enforce defense at the decision point.

**Proposal B:** "To make retries easier, the ERP generates a new idempotency key on each attempt after a timeout."

**Review note:** Rejected. A new key can be interpreted as a new business intent and create duplicate orders. Reuse the same key and payload within the retention window for the same intent; reconcile if the outcome remains unclear.

**Proposal C:** "To respond faster, return `202` as soon as the request enters RAM; workers will persist it later."

**Review note:** Unsafe for a contract promising durable acceptance. If the process crashes after `202` but before persistence, the request is lost. Persist durably or enqueue reliably before confirming acceptance.

**Proposal D:** "To support more fields, change the status enum and remove legacy fields within the same version since the new OpenAPI spec is updated."

**Review note:** Requires compatibility review. Partners coded against the legacy schema may break; updating OpenAPI does not automatically update live clients. Design a new contract version or explicit transition period with consumer testing.

## 13. Pre-Release Contract Sign-Off Checklist

| Area | Questions to answer | Minimum evidence |
| --- | --- | --- |
| **Security** | Who authenticates, where are tenant/resource permissions enforced, which fields hold secrets/PII, and which client inputs are untrusted? | Brief threat model, cross-tenant auth tests, token/log redaction config |
| **Reliability** | Can `POST` timeouts duplicate, what does `202` actually guarantee, how do errors/retries work, and how are failed workflows reconciled? | Concurrent idempotency tests, failover tests, lost-response and submission-state scenarios |
| **Performance** | What are body/item/limit/concurrency caps, are acceptance and completion SLOs separated, and what does overload return? | Representative load tests, p95/p99 numbers, resource and queue limits |
| **Compatibility** | Which fields and behaviors do legacy clients rely on, is this change breaking, and is there a migration/rollback plan? | OpenAPI diff + consumer tests + deprecation schedule |
| **Operations** | Do metrics distinguish client errors, service errors, and integration errors? | Dashboards/alerts, cross-system traces, and stable error codes |

A contract is truly ready only when callers can code **success, failure, and retry paths accurately**, the API provider can prove its commitments via tests, and future evolution has a clear path that protects active clients.

**Takeaway:** Security defines **who has access and which data is trusted**; reliability defines **what state a request reached**; performance defines **predictable limits and service levels**; compatibility defines **which commitments must hold as the system evolves**. Reviewing all four together on a single contract uncovers flaws that inspecting individual HTTP endpoints or JSON schemas in isolation easily misses.

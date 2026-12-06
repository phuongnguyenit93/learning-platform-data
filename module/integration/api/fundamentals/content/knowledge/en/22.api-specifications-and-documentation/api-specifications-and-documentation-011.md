# Synchronizing Documentation With Live Behavior and Controlling Contract Drift

## 1. When OpenAPI Says 201 While the Server Returns 202: Wrong Documentation Is an Integration Bug

A team deploys an API allowing partners to generate order reconciliation reports. The documentation page states:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{"from":"2026-11-01","before":"2026-12-01","format":"csv"}
```

```http
HTTP/1.1 201 Created
Location: /v1/report-exports/exp_901
Content-Type: application/json

{"id":"exp_901","downloadUrl":"/v1/report-exports/exp_901/content"}
```

The partner follows the documentation: after the POST, they read `downloadUrl` and start downloading the file. Yet the newly deployed server switched to asynchronous processing:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Retry-After: 10

{"operationId":"op_901","state":"QUEUED"}
```

This is not just an HTTP code mismatch: the client expects **the file to already exist**, whereas in reality the job has **only been accepted**. If an SDK only decodes the `201` response type, it can fail. If another client treats `202` as final success, it may record a nonexistent report as completed. Both are failures in the **integration contract**.

Other forms of drift:

- Documentation says `limit` max is 100, while the gateway rejects anything over 50.
- OpenAPI specifies an `application/json` body, while the server returns an undeclared `application/problem+json`.
- The contract says `PATCH` returns `204`, while the server returns a body with `200`, breaking generated SDK code.
- Docs omit `429 Retry-After` even though the system frequently rate-limits callers.
- Swagger UI lists a field as optional while the runtime validator requires it.
- The server starts returning a sensitive field and older SDKs fail to handle it.
- Documentation examples contain real tokens and email addresses, creating data-exposure risk.

**API documentation is part of the inter-system communication product, not optional post-coding notes.** Both the description and the implementation must evolve together, backed by verifiable evidence.

The lesson **“Synchronizing Documentation With Live Behavior and Controlling Contract Drift”** belongs to the **API Specifications and Documentation for Integration** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module builds the foundation for designing APIs as **communication contracts between systems**, spanning request–response models, exchanged data, and HTTP through errors, versioning, and compatibility, while examining security, reliability, performance, and API design tailored to integration needs.

After completing this lesson, learners will be able to:

1. Distinguish **intended specifications**, **reference guides**, **runtime behavior**, and **evidence from running environments**.
2. Identify discrepancies (*contract drift*) across paths, methods, statuses, headers, bodies, schemas, authentication, permissions, retries, pagination, and business semantics.
3. Use OpenAPI, verifiable examples, provider/consumer contract tests, linting, diffs, and CI to prevent drift before deployment.
4. Design production drift monitoring **without logging secrets or personal data**.
5. Handle incidents, versioning, multi-environment rollouts, and ownership workflows for keeping documentation updated.

## 2. A “Contract” Is Broader Than an OpenAPI File

An API contract encompasses the shared expectations both producer and consumer rely on, not merely a single YAML file.

| Component | Example | Consequence if Wrong |
|---|---|---|
| **Entry point** | Base URL, path, API version | Clients call the wrong target |
| **HTTP method** | GET, POST, PATCH, DELETE | Side effects and retries are misunderstood |
| **Request parameters** | `limit`, `cursor`, `If-Match` | Wrong data selected or updated |
| **Media type** | `application/json`, `application/problem+json` | Parser cannot decode payload |
| **Request/response schema** | required, null, enum, format | Validation/deserialization failures |
| **Status codes** | 200, 201, 202, 204, 304, 409, 429 | Client misreads progress or outcome |
| **HTTP response headers** | `Location`, `ETag`, `Retry-After` | Cannot track jobs or retry properly |
| **Authentication** | OAuth2 bearer, API key, mTLS | Connection fails or security degrades |
| **Authorization** | Role, tenant, object ownership | Data leaks or false denials |
| **Business behavior** | When is payment settled? Can cancellation undo? | Double charges or wrong state |
| **Reliability** | Idempotency, deadline, retry | Duplicate jobs and retry storms |
| **Performance** | Quota, page max, cache, payload size | Timeouts and overload |
| **Evolution** | Defaults, unknown fields, versioning | Older clients break |
| **Support info** | Sandbox, examples, error codes, changelog | Partners guess during integration |

OpenAPI describes **many** items in this table, yet requirements like “when a payment actually commits” or “job cancellation is best effort” still need **written explanations, state diagrams, and behavioral tests**.

### Three Outputs That Should Be Separated

- **Machine-readable specification:** e.g., OpenAPI 3.1, JSON Schema, and corresponding event schemas.
- **Human-readable documentation:** explains purpose, request/response patterns, business flows, errors, security notes, and migration guides.
- **Executable evidence:** contract tests, integration tests, synthetic smoke tests, and telemetry proving the promised behaviors.

All three must tie back to the **same contract version**—you cannot let new Swagger docs, old partner docs, and production represent three conflicting truths.

## 3. Defining Contract Drift: What Forms Does It Take?

*Contract drift* occurs when documentation/specifications and live behavior **no longer agree** within a published version and environment.

### 3.1. Structural Drift

```text
OpenAPI: POST /v1/orders returns 201 with:
  { id: string, status: string }

Runtime returns:
  201 with { order_id: number, state: string }
```

Field names and types differ; generated clients may fail.

### 3.2. HTTP Protocol Drift

```text
Docs: 201 Created + Location: /v1/orders/{id}
Runtime: 200 OK without Location
```

The client expects the newly created resource URI, yet receives none.

### 3.3. Semantic Drift

```text
Docs: "Cancel the payment intent before capture"
Runtime: "Cancel returns 200 but capture may still proceed silently"
```

The JSON may match the schema while still **violating the business promise**.

### 3.4. Security Drift

```text
Docs: every GET /v1/orders/{id} enforces per-order access control
Runtime: cache hit skips tenant verification
```

A schema-valid `200` response does not prove authorization is right.

### 3.5. Operational Drift

```text
Docs: limit <= 100, rate limit 1000 requests/minute
Gateway: limit <= 50, rate limit 200 requests/minute
```

Technical docs might reflect the backend accurately yet be **wrong for the behavior callers actually observe through the gateway**.

### 3.6. Temporal and State Drift

```text
Docs: task operation kept for 7 days
Runtime: status resource returns 404 after 24 hours
```

A quick manual smoke test will not catch TTL drift; scheduled tests or fake clocks are needed.

## 4. Why Does Drift Happen Even When Teams Use OpenAPI?

Common causes:

1. **Specs and code are edited in independent pull requests** without cross-verification gates.
2. A developer changes a handler or status code and forgets to update docs.
3. A gateway, CDN, WAF, or proxy alters headers/statuses outside the API team's visibility.
4. CI only validates YAML syntax without sending requests to a real producer.
5. Generated SDKs and documentation portals are built from **different spec commits**.
6. Hand-copied examples in READMEs or portals are never re-run when schemas change.
7. Multiple deployment regions run different versions or configs.
8. Mock servers simulate the **spec**, while integration tests never compare spec against runtime.
9. New fields leak into responses from database mappings without compatibility checks.
10. Non-structural contracts like **idempotency, pagination order, and 404 vs 403** lack tests.
11. Gateway rate limits/quotas are owned by another team outside the spec authors.
12. Nobody owns resolving mismatches, or there is no deprecation process.

**A syntactically valid OpenAPI file only proves it parses cleanly. It does not prove the server implements it correctly.**

## 5. Choosing a Source of Truth and Defining Accountability Order

Teams can govern APIs via **design-first**, **code-first**, or **hybrid** workflows, provided there is a clear rule on the **approved contract source**.

| Approach | Description | Strengths | Risks |
|---|---|---|---|
| **Design-first** | Discuss/approve OpenAPI before implementation; server and client conform to contract | Ideal for multi-team/partner alignment | Spec can outpace code unless enforced by contract tests |
| **Code-first** | Generate OpenAPI descriptions from annotations/schemas/routers | Basic paths/types stay close to code | Misses permissions, business effects, proxies, and runtime exceptions |
| **Hybrid** | Define contract, codegen/validate at key points, verify bidirectionally | Flexible with existing toolchains | Requires clear ownership to avoid competing sources |

### Essential Governance Rules

- Maintain **one approved contract per API version and release environment**.
- Code or spec edits altering behavior require a **change record** linked to the contract.
- Documentation, SDK, mock, and test artifacts must come from the **same revision** for any release.
- CI must verify **implementation conformance**, not merely diff two descriptions.
- Release notes must highlight consumer-impacting changes.
- Runtime observations exist to **detect mismatches**, not to silently rewrite specs to legitimize buggy behavior.

A “spec-first” workflow without tests produces **specs reflecting wishes rather than execution**. A “code-first” workflow without review treats every careless code change as an **automatically ratified new contract**.

## 6. Traceability: From Business Requirements to Release

A healthy change carries a clear trace path:

```mermaid
flowchart TD
    A[Integration needs and expected behavior] --> B[Propose contract change]
    B --> C[Review business, security, compatibility]
    C --> D[OpenAPI + docs + examples]
    D --> E[Implementation + tests]
    E --> F[CI: lint, schema, contract, integration]
    F --> G[Release artifacts tied to spec revision]
    G --> H[Staging/sandbox and smoke tests]
    H --> I[Deploy production by version/region]
    I --> J[Runtime verification, telemetry, feedback]
    J --> B
```

Metadata can be tracked as:

```json
{
  "service": "orders-api",
  "apiVersion": "v1",
  "specRevision": "git-commit-example-abc123",
  "implementationRevision": "git-commit-example-def456",
  "environment": "staging",
  "deploymentId": "release-2026-11-27.2"
}
```

This is **illustrative metadata**, not JSON meant to be returned to end users. Keep version/revision fields free of secrets, sensitive internal paths, or undisclosed internal details.

### Do Not Conflate Document Versions With URL Versions

An OpenAPI `info.version: 1.4.2` can describe an API mounted at `/v1`. `info.version` tracks the **producer's document/API revision**, not routing mechanics or URI constraints. Document your versioning policy explicitly.

## 7. Contract Inventory: What Each Endpoint Needs

For every operation, documentation should cover at least:

| Item | Details to Document |
|---|---|
| Goal | Use case and business resource |
| Path + method | `GET /v1/orders/{id}` |
| Authn/authz | Credentials, scopes/roles, tenant/object-level access |
| Parameters | Path, query, headers, allowlists, defaults, max limits |
| Request body | Content type, required/optional/null, size limits |
| Success responses | Meaning of each status, body shape, headers |
| Error responses | 4xx/5xx, error codes, retryability, remediation |
| Concurrency | ETag, `If-Match`, conflict semantics |
| Idempotency | Which operations require a key; mismatch/retention rules |
| Pagination | Filters, sorting, cursors, consistency |
| Cache | `Cache-Control`, `Vary`, `ETag`, and data classification |
| Async | Status resource, polling, cancel, expiry |
| Quota | Rate limits, `429`, `Retry-After`, batch costs |
| Examples | Valid, unauthorized, validation error, retry, conflict |
| Compatibility | Field extensions, enums, deprecations, versions |
| SLO/limits | Timeouts, payload, batch sizes, expected scale if published |

Not every endpoint uses every item above; however, **anything that affects client decisions must have an owner and be documented in the right place**.

### Crucially: Do Not Just List Status Codes

Writing `"409": "Conflict"` in OpenAPI is not enough. Consumers need to know **what conflicted**—an ETag mismatch, business state, idempotency payload mismatch, or quota limit—because recovery actions differ sharply.

## 8. Abridged OpenAPI 3.1 Example: Orders and Report Exports

A specification covering two behavioral patterns:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.4.0
servers:
  - url: https://api.example.test
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read an order within the authenticated scope
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Current representation retrieved successfully
          headers:
            Cache-Control:
              schema:
                type: string
              description: Caching policy for private data
            ETag:
              schema:
                type: string
              description: Validator for the selected representation
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "304":
          description: Not modified for a valid conditional GET
          headers:
            ETag:
              schema:
                type: string
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden
        "404":
          description: Not found or hidden by policy
  /v1/report-exports:
    post:
      operationId: createReportExport
      summary: Create an asynchronous report export job
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Stable key for one export creation intent
          schema:
            type: string
            minLength: 1
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateExportRequest"
      responses:
        "202":
          description: Request accepted; final outcome not yet guaranteed
          headers:
            Location:
              description: URI to track this API operation
              schema:
                type: string
            Retry-After:
              description: Polling interval hint per specific contract
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "400":
          description: Malformed or missing input
        "401":
          description: Unauthenticated
        "403":
          description: Not allowed to create exports
        "409":
          description: Conflicting state per published error code
        "429":
          description: Quota exceeded; may include Retry-After
        "503":
          description: Service temporarily unavailable
  /v1/operations/{operationId}:
    get:
      operationId: getOperation
      summary: Track operation status
      security:
        - bearerAuth: []
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Status read succeeded; job may still be in progress
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "404":
          description: Does not exist or hidden by policy
        "410":
          description: Status resource expired and no longer accessible
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status, totalAmountMinor, currency]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [READY, PACKING, SHIPPED]
        totalAmountMinor:
          type: integer
          minimum: 0
        currency:
          type: string
          pattern: "^[A-Z]{3}$"
      additionalProperties: true
    CreateExportRequest:
      type: object
      required: [from, before, format]
      properties:
        from:
          type: string
          format: date
        before:
          type: string
          format: date
        format:
          type: string
          enum: [csv]
      additionalProperties: false
    Operation:
      type: object
      required: [operationId, state]
      properties:
        operationId:
          type: string
        state:
          type: string
          enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
      additionalProperties: true
```

**This is a training OpenAPI excerpt, not a complete production contract.** It omits examples, Problem Details schemas, full field/TTL definitions, and permission scope details. The spec demonstrates one crucial point: **export creation uses `202`/operation**, so prose docs must never describe an instant `201`/file.

### 8.1. A 200 on an Operation Does Not Mean the Job Succeeded

`GET /v1/operations/op_901` can return `200 OK` with `state: RUNNING` or `FAILED`. HTTP `200` confirms **reading the status resource succeeded**, not that the background job reached a successful outcome.

### 8.2. OpenAPI Does Not Enforce Runtime Compliance on Its Own

Declaring `additionalProperties: false` on `CreateExportRequest` does not prevent a handler from ignoring unknown input fields unless runtime validation runs. Declaring `bearerAuth` does not ensure every gateway/handler checks permissions. Matching **code, policies, and executable tests** are required.

## 9. Synchronizing HTTP Methods, Statuses, and Response Headers

HTTP semantics are one of the easiest places to drift because many teams look only at JSON bodies.

| Behavior | Expected Contract | Drift to Catch |
|---|---|---|
| `GET` reads a resource | No client-requested business side effects | GET triggers unexpected writes or charges |
| `HEAD` | Same semantics as GET without response body | API sends a body or mismatched metadata |
| Synchronous creation | Typically `201 Created` and `Location` if URI published | Switches to 200/202 without updating clients |
| Accepted async | `202 Accepted` + tracking per API convention | Docs say completed while job is still queued |
| `204` response | Must not send a message body | Handler serializes JSON after 204 |
| Conditional GET | `ETag`, `If-None-Match`, `304` per HTTP conditions | Returns 304 before checking authorization |
| Concurrency | `If-Match`, `412` on failed precondition | API silently overwrites older versions |
| Redirect | `Location`, method semantics, token safety | SDK follows redirects and leaks `Authorization` |
| Rate limit | `429`, `Retry-After` if provided; quota scope | Server throttles while docs advise immediate retry |
| Temporary unavailability | `503`, retry per policy, optional `Retry-After` | Docs only mention generic 500 |
| Expired resource | `404`/`410` per retention and privacy policy | Docs promise 7-day retention while server deletes early |

### 9.1. Does a Success Status Carry a Body?

An API returning `204 No Content` must not send a body. If OpenAPI documents `204` alongside `content: application/json` and an SDK tries to parse JSON, the two sides disagree. Test raw HTTP wire responses, not just pre-serialization server objects inside a framework.

### 9.2. `Location`, `Content-Location`, and `Retry-After` Are Not Interchangeable

`Location` is commonly used in creation/redirect workflows, `Content-Location` identifies a URI for the returned representation, and `Retry-After` conveys timing hints per HTTP semantics. Documentation should not treat them as interchangeable labels for a generic “status URL”.

### 9.3. Gateways Can Generate Responses Themselves

If the gateway emits `429` before reaching the backend, testing only the Orders handler misses the headers and payload consumers actually receive. **Contracts at the public boundary** must be verified along the path through the relevant gateway, CDN, and WAF.

## 10. Synchronizing Request Schemas and Validation Rules

Contracts must answer specifically:

- Which fields are `required`?
- Which fields accept `null`?
- When a field is omitted, does the server apply an actual default or merely annotate `default` in the schema?
- Are unknown fields rejected or ignored?
- Is a numeric type an integer, string, or decimal string?
- What are the date formats, timezones, precision, and boundary rules?
- What are the body size, array length, field length, and nesting depth limits?
- Is an enum closed or extensible?
- What update and concurrency semantics apply to PUT/PATCH?
- Which fields are read-only vs writable, and by which roles?

Drift example:

```yaml
# OpenAPI snippet
type: object
required: [customerId, deliveryMethod]
properties:
  customerId:
    type: string
  deliveryMethod:
    type: string
    enum: [HOME, PICKUP]
additionalProperties: false
```

Yet the live handler accepts:

```text
Input: {"customerId":"cust_17","deliveryMethod":"DRONE"}
Runtime: 201 Created

→ Violates the enum contract if the server accepts DRONE
  without documenting it; conversely, if DRONE is a valid
  feature, update rollout/version/schema properly.
```

### 10.1. Test Both Positive and Negative Inputs

Testing valid payloads is insufficient. Send missing fields, nulls, wrong types, unknown enums, unknown keys, oversized arrays, Unicode, and numbers exceeding safe integers, then compare status, error bodies, **and side effects** against the contract.

### 10.2. Never Treat OpenAPI `default` as a Runtime Guarantee

Putting `default: 20` on `limit` documents intent; the server must still enforce it. Some tools embed defaults in SDKs, while others do not. Never assume your API framework populates schema defaults automatically.

### 10.3. Request vs Response Openness Can Differ

A server may reject unknown fields on command requests to stop silent drops, while clients ignore unknown response fields to support additive evolution. Documentation must state both policies clearly; OpenAPI schemas do not force all deserializers to behave the same way.

## 11. Synchronizing Error Contracts, Not Just Happy Paths

An expected error response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "INVALID_DELIVERY_METHOD",
  "invalidParams": [
    {
      "name": "/deliveryMethod",
      "reason": "Supported values are HOME and PICKUP."
    }
  ]
}
```

In RFC 9457, `type`, `title`, `status`, `detail`, and `instance` are the defined Problem Details members; `code` and `invalidParams` are **extension members in this example contract**, not mandatory fields on every HTTP error.

### Questions Documentation Must Answer

- When is `400` returned instead of `422`?
- On bad credentials, does `401` include an appropriate challenge?
- When a caller lacks permission to know a resource exists, does the API return `403` or `404`?
- On update conflicts, is it `409` or `412`?
- When an idempotency key is reused with a different payload, what error code is returned?
- When returning `429`, when is `Retry-After` included?
- On timeout when upstream may have committed, how does the client look up the original intent?
- Are error codes stable across versions; how should clients fall back on unknown codes?
- Do examples leak stack traces, internal details, or PII?

**Never promote an accidental `500` into an “official contract” just because it occurred in production.** Determine whether it is an implementation/infrastructure bug or an intentional change.

## 12. Synchronizing Authentication, Authorization, and Privacy

OpenAPI can declare:

```yaml
security:
  - bearerAuth: []
```

Yet that only describes authentication at the API operation level. It **does not fully express**:

- How is the current tenant derived?
- Is the user permitted to view a specific order?
- Which endpoints accept client-credentials tokens?
- Which scopes/roles are required beyond basic authentication?
- How are emails, addresses, and file downloads access-checked?
- Is permission revocation respected across in-flight requests and cache hits?
- Which truly public endpoints may use shared caches?
- How does webhook delivery verify signatures or certificates?
- Which fields must be excluded from logs, docs, and examples?

### A Security Drift That Schema Tests Miss

```text
GET /v1/orders/ord_401
Token user A → 200 with order A
Token user B → 200 also matches schema, yet returns A's order

OpenAPI schema validation: PASS
Authorization contract: CRITICAL FAIL
```

Run **cross-user/tenant negative tests** on both the producer and gateway, not merely content-type or required-field checks.

### Documentation Must Never Store Real Credentials

Portal examples and test collections must use **dummy tokens, dummy accounts, and approved synthetic/anonymized data**. Never place live bearer tokens, cookies, HMAC secrets, signed URLs, real PII, or sensitive internal hostnames in OpenAPI examples.

## 13. Synchronizing Pagination, Filtering, and Sorting

A collection contract might state:

```http
GET /v1/orders?status=READY&sort=createdAt,id&limit=20 HTTP/1.1
Authorization: Bearer <access_token>
```

```json
{
  "items": [
    {"id":"ord_401","status":"READY"},
    {"id":"ord_402","status":"READY"}
  ],
  "page": {
    "limit": 20,
    "nextCursor": "opaque-example",
    "hasMore": true
  }
}
```

Things **impossible to deduce from schema alone**:

- Default and maximum `limit`; do endpoint and gateway agree?
- Are filters applied before or after authorization and pagination?
- Does `sort` have a stable tie-breaker?
- Is the cursor bound to filter/tenant/sort?
- What snapshot guarantees apply while data changes?
- Is `hasMore` exact or a hint?
- Is `totalCount` exact or supported at all?
- Do item summary fields vary with `fields`/`include` parameters?

**Changing the default sort order without touching JSON structure can be a breaking behavioral change.** Contract tests must cover semantics and pagination under changing data, not just “GET returns 200 and items is an array”.

## 14. Synchronizing Caching, ETags, and Related Headers

Documentation might promise:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "ord_401-v5"
Content-Type: application/json

{"id":"ord_401","status":"READY"}
```

Client calls again:

```http
GET /v1/orders/ord_401 HTTP/1.1
Authorization: Bearer <access_token>
If-None-Match: "ord_401-v5"
```

If the representation is unchanged **and the caller still has access**, the API can return `304 Not Modified`. If access was revoked, never return 304 just because the old ETag matched.

### Common Drift Mistakes

- Docs specify `no-store`, while a CDN overrides it to cache publicly.
- Docs promise `ETag`, yet the server omits it or fails to update it when representations change.
- `Vary` omits headers/variants that affect the representation.
- A shared cache serves user A's response to user B because the key omits auth/tenant context.
- The server returns 304 to a client with no matching cached representation.
- Expiry or permission revocation fails to block access to cached content per policy.
- `Cache-Control: no-cache` is misread as “do not store”.

**`no-cache` allows caches to store responses but requires revalidation before reuse; `no-store` forbids HTTP caches from storing responses per RFC 9111 semantics.** Docs should explain appropriate directives for public vs private data rather than just naming flags.

### 14.1. Layers That Must Be Verified

- Origin service and framework middleware.
- API Gateway, proxy, and CDN.
- Client HTTP caches and service workers, if any.
- Backend application caches such as Redis.
- Configuration differences across production, staging, and regions.

A spec that holds at origin can **fail at the edge**; behavior at the public boundary is what consumers actually experience.

## 15. Synchronizing Reliability, Retries, Idempotency, and Background Jobs

Docs that advise “retry POST on timeout” without an idempotency policy can cause duplicate payments or exports.

### 15.1. A Lost Response Does Not Prove the Operation Failed

```text
Client POST /v1/report-exports
Server creates op_901 and commits
202 response is lost on the wire
Client retries with a new key
Server creates op_902

→ Two jobs for a single user intent.
```

Contracts must publish `Idempotency-Key`, scoping, payload fingerprinting, retention, and intent-lookup procedures. Tests must simulate **response loss after commit**.

### 15.2. HTTP Timeouts Differ From Operation Deadlines

```text
POST timeout: 10 seconds on client
Export job execution deadline: 30 minutes
Status retention: 7 days
Result retention: 24 hours
```

These milestones are **distinct**; writing a single `timeout: 10s` in docs can mislead partners into thinking jobs cancel when the HTTP client stops waiting. Separate each concept and its state machine clearly.

### 15.3. `Retry-After` Has Defined HTTP Semantics

`Retry-After` can be a **non-negative integer of seconds** or an **HTTP-date**, used in contexts like `503`, `3xx`, or `429`. For `202` polling, an API may use it as a hint under a **published convention**, though not every `202` carries one by default.

Contract tests should verify format, units, valid values, and that clients do not retry before the server-requested interval.

### 15.4. Retrying Does Not Imply Idempotency

A non-idempotent POST does not become safe merely because a `503` includes `Retry-After`. Specs and docs must explain how to **check status or reconcile** when the outcome is unknown.

## 16. Request/Response Examples Are Test Assets, Not Manual Copy-Paste

An API page might show:

```http
POST /v1/report-exports HTTP/1.1
Authorization: Bearer <test_token>
Content-Type: application/json
Idempotency-Key: export-intent-example-1

{"from":"2026-11-01","before":"2026-12-01","format":"csv"}
```

and response:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_demo_901
Content-Type: application/json

{"operationId":"op_demo_901","state":"QUEUED"}
```

If the team renames `"operationId"` to `"id"` in the schema and forgets the example, the documentation contradicts itself. Manage examples as **golden fixtures** validated in CI:

1. Parse example JSON.
2. Validate requests and responses against their matching schemas.
3. Verify status, media type, and headers match the operation.
4. Run against a mock or staging producer to confirm examples remain executable.
5. Snapshot/diff examples on every change; review semantic differences.
6. Generate user-facing examples from **approved fixtures**, never from PII-laden production traffic.

### 16.1. Schema-Valid Examples Can Still Be Semantically Wrong

A type-valid JSON sample might show `state: "SUCCEEDED"` before a job creates a file. Pair schema snapshots with **scenario tests** verifying state transitions or running against a real producer.

### 16.2. Never Use IDs or Tokens That Trigger Real Side Effects

Example collections should target **sandbox/test tenants** and synthetic resources; an illustrative POST must never charge payments or email real users in production if someone clicks “Try it out”.

## 17. SDKs, Mock Servers, and Portals Must All Flow From the Contract

An API ecosystem often delivers:

- A reference documentation portal.
- Downloadable OpenAPI JSON/YAML.
- Java, JavaScript, Python, or other language SDKs.
- Postman collections or `curl` snippets.
- Mock servers and sandboxes.
- Webhook/event payload examples.
- Error handling, migration, and changelog guides.

If each artifact is edited independently, discrepancies emerge **among the docs themselves**, even before calling the server.

### 17.1. Recommended Release Pipeline Order

```text
Reviewed Contract Revision
       │
       ├─> OpenAPI / schema validation
       │
       ├─> Reference documentation render
       │
       ├─> SDK generation/build/test
       │
       ├─> Mock behavior + example fixtures
       │
       ├─> Consumer/provider contract tests
       │
       └─> Changelog + migration guide
```

Tooling varies, yet you need **revision identity** to know which spec generated SDK `v1.4.0` and which producer revision it was tested against.

### 17.2. Generated Code Does Not Guarantee Behavioral Compliance

SDKs generated from OpenAPI typically know paths, request/response types, and expected statuses. They may **not know**:

- Specific `Retry-After` wait rules for your API.
- When a `202` task actually finishes.
- That idempotency keys must remain stable after timeouts.
- Read-model eventual consistency lag.
- Per-user object-level permissions.
- Cancellation points of no return or partial side effects.

These require documentation, corresponding client logic, and sometimes **SDK integration tests**. Never treat clean code generation as proof that a consumer works properly.

### 17.3. Mocks Only Prove the Simulated Contract

A mock server configured from OpenAPI may return `202` while production still returns `201`. Tests run solely against mocks prove the client understands the **expected contract**, not that the **producer obeys it**.

Maintain at least one test path against a real producer in a controlled environment, plus post-deploy verification at the public boundary.

## 18. Multi-Layered Verification: Each Layer Catches Different Drift

A thorough verification strategy spans multiple layers:

| Layer | Checks | Catches | Does Not Guarantee on Its Own |
|---|---|---|---|
| **Parse/lint spec** | Syntax, references, style, doc rules | Broken OpenAPI, missing descriptions | Runtime correctness |
| **Schema/example validation** | Sample bodies match schema | Wrong required/type/examples | Workflows and authorization |
| **Provider contract test** | Real handler/server vs spec | Status/header/schema mismatches | All gateway/region paths |
| **Consumer-driven test** | Expectations active consumers rely on | Changes breaking specific consumers | Unregistered consumers |
| **Integration test** | Gateway, DB, auth, cache, queue, upstream | Cross-layer discrepancies | Full production load/traffic |
| **End-to-end journey** | Full workflow | Workflow/side-effect bugs | Unmodeled edge cases |
| **Post-deploy smoke test** | Public endpoints on new release | Wrong URL/config/routing/headers | Full business coverage |
| **Runtime conformance signal** | Controlled observation on live traffic | Drift from config or feature flags | 100% validation of every response |

**Confidence comes from combining these layers, not from a single tool.**

### 18.1. Do Not Let CI Stop at “OpenAPI Parses Cleanly”

A valid YAML file with working `$ref` links and complete `operationId` values can still claim POST returns `201` while the server returns `202`. Require **conformance evidence** from the implementation.

### 18.2. Test According to Risk and Change Impact

Endpoints handling payments, permissions, sensitive downloads, and critical state updates demand stricter verification than public catalog GETs. You can tier tests to keep CI fast, yet **never skip critical risks simply because tests are hard to write**.

## 19. A CI Pipeline That Stops Contract Drift at Pull Requests

A pipeline can follow this flow:

```mermaid
flowchart TD
    A[PR changes code or contract] --> B[Parse + lint OpenAPI]
    B --> C[Validate JSON Schema + examples]
    C --> D[Diff against previously released contract]
    D --> E{Unapproved breaking change?}
    E -- Yes --> X[Block PR or require version/migration]
    E -- No --> F[Build/test provider]
    F --> G[Provider conformance tests]
    G --> H[Consumer contracts + SDK tests]
    H --> I[Integration/negative/security tests]
    I --> J{All critical gates PASS?}
    J -- No --> Y[Do not produce release artifacts]
    J -- Yes --> K[Bundle spec + docs + SDK by revision]
    K --> L[Deploy staging and run smoke tests]
    L --> M[Phased rollout + production monitoring]
```

This is an **illustrative pipeline design**, not a guarantee any CI platform enables these gates automatically. Each team must select tools and weigh costs.

### 19.1. Failures That Should Break the Build

- OpenAPI fails to parse, has unresolved `$ref`s, or is structurally invalid.
- Operations removed or methods changed outside versioning policy.
- Sample responses fail declared schema validation.
- Provider returns status, content type, or body diverging from contract in tests.
- Required fields removed or data types changed without migration.
- Supported consumer-driven contract tests fail.
- Sensitive endpoints drop auth requirements or fail security tests.
- Missing changelog/migration notes when release policy requires them.

### 19.2. Changes Requiring Manual Review

Not every diff allows machines to judge “breaking” accurately. Changing `status` meaning from “request recorded” to “payment settled” leaves JSON schemas untouched. Domain owners must confirm semantic alignment, update docs, test scenarios, and communicate the change.

## 20. Linting and Validating OpenAPI: Useful Yet Limited

Linting catches issues such as:

- Path parameter `{orderId}` missing a parameter with `in: path`.
- Broken `$ref` or unresolvable schema.
- Missing `operationId`, summary, or description per internal style guide.
- A `204` response improperly declaring a payload.
- Endpoints using inconsistent naming or error conventions.
- Endpoints needing security without declaring it.
- Examples using wrong formats, types, or enum values.
- Missing or policy-inconsistent `Retry-After` descriptions.
- Deprecated schemas/operations lacking a migration plan.

### 20.1. Linters Can Enforce Internal Governance Rules

Example internal rule-set:

```text
Every public operation:
  - has a stable operationId
  - declares authentication expectations
  - documents common error shape or approved exception
  - has at least one valid success example
  - has an owner and changelog link
  - declares request size/page size bounds when relevant
  - declares 429 and related throttle behavior when rate-limited
```

This is an illustrative internal policy; not every item is mandated by OpenAPI or HTTP. Distinguish **syntax errors**, **style policy violations**, and **runtime contract mismatches**.

### 20.2. JSON Schema Formats and Validator Versions

OpenAPI 3.1 aligns with JSON Schema 2020-12. However, not all libraries enforce `format: date-time` as a strict assertion across all configurations. When valid timestamps matter, check the **validator mode and runtime validation explicitly**, rather than relying on the keyword appearing in the schema.

### 20.3. Never Treat “No Response Schema” as “Any Body Is Fine”

Omitting a content schema on a response avoids validation errors, yet creates a **verification blind spot**. If an endpoint returns JSON used by consumers, document at least the fields and states clients depend on along with extension rules.

## 21. Provider Contract Tests: Comparing OpenAPI Against the Live Server

A provider test sends requests to a **running implementation**, captures raw HTTP responses, and compares:

- Method/path.
- Authentication + authorization.
- Status code.
- Response `Content-Type` and required headers.
- Body schema, required/optional/null handling.
- Error shapes and failure statuses.
- Behaviors dictated by test setup, such as side effects or state transitions.

### 21.1. Example Test for `202` Behavior

The following TypeScript/Node.js snippet is an **illustrative example** targeting an isolated test server; it checks only part of the contract and does not replace full schema/authorization validation:

```typescript
import assert from "node:assert/strict";
import { test } from "node:test";

const baseUrl = process.env.API_TEST_BASE_URL;
const accessToken = process.env.API_TEST_TOKEN;

test("POST report exports accepts an asynchronous operation", async () => {
  assert.ok(baseUrl, "Configure isolated test server");
  assert.ok(accessToken, "Configure test-only credential");

  const response = await fetch(baseUrl + "/v1/report-exports", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + accessToken,
      "Content-Type": "application/json",
      "Idempotency-Key": "fixture-report-export-001"
    },
    body: JSON.stringify({
      from: "2026-11-01",
      before: "2026-12-01",
      format: "csv"
    })
  });

  assert.equal(response.status, 202);
  assert.match(
    response.headers.get("content-type") ?? "",
    /^application\/json(?:\s*;|$)/i
  );

  const location = response.headers.get("location");
  assert.ok(location, "202 response must carry status URI in this API");

  const body: unknown = await response.json();
  assert.ok(
    body && typeof body === "object" && !Array.isArray(body),
    "JSON object required"
  );

  const parsed = body as Record<string, unknown>;
  assert.equal(typeof parsed.operationId, "string");
  assert.equal(parsed.state, "QUEUED");
});
```

**Limitations of this sample test:**

- `API_TEST_BASE_URL` must point to a safe environment with synthetic data; never run state-mutating POST tests against unauthorized production accounts.
- A fixed idempotency key collides across repeated runs; test fixtures need isolation/reset or unique intent IDs.
- The test checks the fixture's expected `QUEUED` state; production might transition quickly to `RUNNING`, so the real contract might allow any non-terminal state. Bind tests to **guarantees actually upheld by the fixture and timing**.
- It does not verify `Location` resolution, permissions, errors, full schemas, or callbacks.
- **Public gateway** methods/statuses/headers can differ from internal tests; add an integration/smoke layer.

### 21.2. Asserting on the HTTP Body Matters More Than Internal Objects

If a handler returns a valid JavaScript object, yet the framework or proxy turns it into an empty `204` or rewrites `Content-Type`, unit tests pass while clients receive a broken response. Contract tests should inspect the **HTTP wire representation** at the promised boundary.

### 21.3. Verify Side Effects

For POST operations that create jobs, verify in the database/queue that only **one operation** is created per idempotency scope. If a response is lost after commit, retrying with the same key must not spawn a second operation. Schema-only tests never catch this.

## 22. Consumer-Driven Contract Tests: Protecting Active Expectations

A provider may assume adding a response field is non-breaking, yet an older SDK using a strict decoder might reject new fields. A **consumer-driven contract** captures the expectations active supported consumers rely on.

Example:

```text
Consumer Warehouse UI:
  - GET /v1/orders/{id} with authorized token
  - requires id: string
  - requires status: "READY" | "PACKING" | "SHIPPED"
  - accepts additional response properties
  - treats unknown status as unsupported, not delivered

Consumer Report Batch:
  - POST /v1/report-exports with Idempotency-Key
  - expects 202 and status URL
  - polls until terminal state
  - does not assume file ready at HTTP 202
```

The provider verifies these expectations against its real implementation, not just mocks.

### 22.1. What Makes Consumer Contracts Valuable?

- They capture **the exact fields and behaviors consumers use**.
- When provider behavior shifts, tests highlight impact on specific integrators.
- They run pre-release to catch incompatibilities early.
- They help teams coordinate proactively with consumers before altering contracts.

### 22.2. Limitations

- Consumer contracts do not cover unrecorded consumers.
- Consumers may lag in updating tests after business flows evolve.
- Contracts only verify declared interactions; they do not automatically catch authorization flaws, consistency bugs, caching issues, or retry bugs.
- Different consumers may expect different fields; avoid forcing all clients onto a single task-agnostic mock.

Combine **producer conformance, consumer contracts, security/negative tests, and version tracking**.

## 23. Integration Tests: Checking Gateway, Cache, Queue, and Upstream Together

A real request traverses multiple layers:

```mermaid
sequenceDiagram
    participant C as API Client
    participant G as Gateway/CDN
    participant A as Orders API
    participant D as Database
    participant Q as Job Queue
    C->>G: POST /report-exports + token/key
    G->>A: Forward and apply policy
    A->>D: Persist operation intent
    A->>Q: Schedule job via outbox/policy
    A-->>G: 202 + Location
    G-->>C: 202 + Location or transformed response
```

Even when the API handler always returns `202`, the gateway can:

- Strip or rewrite `Location`.
- Return `429` under an undocumented quota.
- Reject `Idempotency-Key` headers or apply different size caps.
- Inject redirects or redirect to the wrong origin.
- Alter `Content-Type` and error bodies.
- Cache responses that must remain uncached.
- Time out after the backend already committed.

### Key Integration Tests

1. **Public base URL** routes to the right deployment/version.
2. Credentials, roles, and tenants are enforced uniformly across gateway and service.
3. `Location` and status URIs work from external callers.
4. `Retry-After` and quota semantics are observable by clients.
5. Error bodies remain consistent without exposing internal PII.
6. Caching headers and `ETag`/`304` behave properly at the edge.
7. Timeouts do not trigger automatic duplicate POST retries across layers.
8. Operation status survives restarts and worker recovery.
9. Feature flags or regions do not yield undocumented contract variations.
10. Sandboxes reproduce published scenarios reliably.

**Passing at the origin does not prove the public contract passes.**

## 24. Semantic and State Testing: Beyond JSON Schema

A JSON response can match its schema every time while the system mishandles business logic.

### 24.1. Report Export State Scenarios

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    QUEUED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED: Past point of no return
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

If documentation states cancellation is **best effort**, clients must never treat a cancel request's `202` as `CANCELLED`. Tests should cover races between cancellation and completion, cancellation retries, cleanup, and terminal states.

### 24.2. Payment Scenarios

Tests may verify:

- A POST with an idempotency key creates at most one payment intent within scope.
- Response timeouts after provider charges do not cause double charges on same-key retries.
- `SUCCEEDED` occurs only once sufficient contract evidence exists for the payment state.
- New clients cannot exploit unknown fields to alter fees or roles.
- Conflict or timeout errors never assert “not charged” when the outcome is unknown.

### 24.3. Pagination Scenarios

Two consecutive pages must honor filters, sorting, and cursor policies even amid inserts and deletes—not merely return valid JSON arrays. When an API commits to snapshots, tests must mutate data and verify snapshot stability.

### 24.4. Security Scenarios

User B must never view, update, or download User A's files merely by knowing an ID. This must hold across **cache hits, conditional GETs, batch endpoints, includes, Range requests, and signed URL issuance**.

## 25. Negative Tests, Boundary Tests, and Fault Injection

Happy paths rarely expose documentation drift. Exercise the failure modes integrators encounter in practice:

| Case | What Must Be Proven |
|---|---|
| Missing required field | Expected status, error code, zero side effects |
| Misspelled unknown field | Documented reject/ignore policy, no silent false success |
| Null in non-nullable field | Proper validation, no state mutation |
| Unsupported enum value | Contract-defined error or fallback |
| Huge integers, invalid dates, Unicode | Consistent type/format/range handling |
| Oversized body or too many batch IDs | Published status/limit, no resource exhaustion |
| Tenant B accesses Tenant A's ID | 403/404 per policy, no metadata leak |
| Idempotency key with same payload | Returns original intent/result within retention |
| Idempotency key with different payload | Mismatch error, no second side effect |
| Lost response after commit | Client can look up and reconcile |
| Wrong ETag in PATCH/PUT | 412 when precondition fails per contract |
| Expired file/result | 404/410 or signed-URL renewal per policy |
| Excessive `Retry-After` | Client aborts early rather than breaching deadline |
| Gateway returns 429 before handler | Errors/headers match public contract |
| Duplicate or out-of-order webhooks | Deduplication, authoritative state checks, no stale overwrites |
| Worker crash between commit and event | Outbox/recovery without lost notifications or duplicates |
| Stale cache plus permission change | Never serves revoked data |
| New schema version in one region | Callers route consistently to compatible versions |

### Never Probe Destructive Paths Carelessly in Production

Scenarios risking data loss, charges, or load spikes belong in sandbox/staging with synthetic resources and appropriate mocks. Production smoke checks must be **safe, idempotent, or read-only per contract** and stay within quotas.

## 26. Contract Diffing: Catching Breaking Changes Before Release

Comparing proposed OpenAPI specs against released versions highlights:

- Removed or renamed paths or HTTP methods.
- Dropping a status code or response header clients rely on.
- Turning optional request fields into required ones.
- Tightening field, array, enum, or body constraints.
- Changing types/formats, e.g., integer → string.
- Removing needed response properties.
- Changing security requirements or scopes.
- Dropping supported media types.
- Altering unknown-field, default, or pagination rules.
- Changing error contracts or retry behavior.

### 26.1. “Additive” Changes Are Not Always Compatible

| Change | Risk |
|---|---|
| Adding a response field | Strict decoders may fail; responses grow larger |
| Adding an enum value | Exhaustive switches/decision logic may break |
| Adding an optional request field | New clients hitting older servers may fail or silently drop data |
| Adding `202` to an endpoint previously always returning `201` | Fundamentally changes client workflows |
| Adding a required response field | New clients reading older servers may fail |
| Adding a mandatory authorization scope | Previously succeeding clients get rejected |
| Raising default page size | Increases payload bytes, latency, and load |
| Changing cache policy | Impacts staleness, privacy, and request rates |

**Diff tools cannot judge business semantics.** Human reviewers must decide when changes demand a new version, migration guide, opt-in flag, or deprecation window.

### 26.2. Documentation-Only Changes Can Also Break Consumers

If a producer misbehaved for months and consumers built against that live behavior, rewriting OpenAPI to match runtime legalizes a **breaking discrepancy** for consumers who followed the docs. Assess blast radius before assuming “runtime is truth, just patch the docs”.

## 27. Controlled Runtime Drift Monitoring and Data Protection

In production, lightweight telemetry helps surface undeclared responses or altered headers:

```json
{
  "route": "POST /v1/report-exports",
  "apiVersion": "v1",
  "deploymentId": "release-example-2026-11-27",
  "httpStatus": 202,
  "contentType": "application/json",
  "hasLocation": true,
  "responseSchemaCheck": "PASS",
  "specRevision": "example-abc123"
}
```

This is **aggregate/illustrative metadata**, needing neither raw request/response bodies nor tokens.

### 27.1. Practical Signals

- Status codes absent from the approved contract.
- Unexpected media types.
- Missing `Location`, `ETag`, or `Retry-After` headers when required by contract.
- Schema mismatch rates on controlled sampled responses.
- Endpoints returning 404/410 earlier than published retention.
- Spikes in rate-limit rejections after gateway config changes.
- Rising p95/p99 latency after adding response fields.
- Consumer-reported SDK deserialization errors.
- Different regions returning conflicting schemas or behaviors under the same version.
- Authorization tests catching mismatches between cache hits and cache misses.

### 27.2. Never Treat Traffic Sampling as a License to Log PII

Never ship raw bearer tokens, cookies, card data, addresses, or full personal payloads into observability backends just to validate schemas. Instead:

- Log metadata, statuses, and validation pass/fail counts without storing payloads.
- Validate inline along controlled paths and emit only **aggregated error codes**.
- Use synthetic canary requests with test credentials.
- Mask/redact fields and headers according to data classification.
- Enforce retention, sampling limits, read permissions, and telemetry audits.
- Never log raw signed URLs.

### 27.3. Unseen Responses in Production Do Not Mean None Exist

Rare errors, edge cases, and low-traffic regions may not appear in production telemetry. Runtime monitoring is **one detection layer**, never a replacement for contract testing hard scenarios.

## 28. Environments, Regions, and Feature Flags: Same API Name Does Not Guarantee Same Behavior

A team might have:

```text
Sandbox       /v1/report-exports → 202, returns operationId
Staging       /v1/report-exports → 202, returns operationId
Production A  /v1/report-exports → 202, returns operationId
Production B  /v1/report-exports → 201, returns downloadUrl
```

If Production B has not been upgraded, the new spec does not accurately describe all user-facing regions. Clients load-balanced across A and B will fail intermittently.

### What Multi-Environment Contracts Must Specify

- Which version is deployed in each environment and region.
- Which features are **opt-in** vs default.
- Whether sandboxes match real behavior or apply simulated limits.
- Documented differences (quotas, auth, data, billing, webhook delivery).
- Migration paths and support windows for older versions.
- Verified release/spec revisions.
- On rollback, whether newer clients still send fields older backends reject.

### 28.1. Sandboxes Should Not Breed False Confidence

A sandbox returning static `200` JSON fails to teach partners about `429`, `503`, idempotency mismatches, async polling, or webhook retries. Provide safe **test triggers/fixtures** with clear documentation so consumers can simulate important error branches.

### 28.2. When Misconfiguration Causes Drift

Do not hastily rewrite public docs to match a broken rollout. Identify the intended contract, open an incident, and fix the config or deployment. If the new behavior is approved as the new contract, follow formal versioning and change control.

## 29. Ownership and Documentation Maintenance Workflows

A spec becomes “orphaned” when no team owns it. Assign at least:

| Role | Responsibilities |
|---|---|
| **API product/domain owner** | Approves business semantics, lifecycle, and deprecation |
| **API implementation owner** | Code, schema enforcement, provider tests |
| **Security/privacy reviewer** | Auth, permissions, sensitive data, doc examples |
| **Platform/gateway owner** | Routing, quotas, caching, headers, and edge behavior |
| **SDK/client owner** | Consumer compatibility, generated SDK tests |
| **Documentation owner** | Reference docs, guides, examples, portal, changelog |
| **Release/SRE owner** | Deployment revisions, smoke checks, drift alerts, and incidents |

One person may cover multiple hats in a small team. What matters is that **every discrepancy has an escalation path and decision maker**, rather than assigning responsibility vaguely to “the dev team”.

### 29.1. When a PR Changes the Contract

A review checklist might ask:

1. Is the change described in OpenAPI?
2. Are corresponding docs and examples updated?
3. Do runtime validators/schema parsers support it?
4. Do existing consumers continue working?
5. Is a migration, deprecation, or version bump required?
6. Did security, authz, caching, or quotas change?
7. Does the gateway/CDN require config updates?
8. Were positive/negative and provider/consumer tests added?
9. Are monitoring and rollback plans ready?
10. Do release artifacts link to the approved revision?

### 29.2. Reject “Update Docs After Deploy” as Default Practice

If a change is known to break clients, prepare docs before or alongside rollout so consumers have time to upgrade. For non-breaking changes, publish docs with the matching release—never leave stale examples misleading users for weeks.

## 30. When Drift Hits Production: Triage and Remediation

Suppose a partner reports `POST /report-exports` returns `202` while docs still say `201`. Do not simply edit one line in Swagger UI; investigate **root cause, blast radius, and impact**.

### Response Workflow

```mermaid
flowchart TD
    A[Mismatch detected] --> B[Verify safely with request and revision]
    B --> C[Classify: code bug, config, spec, or intentional change]
    C --> D[Assess consumers, regions, security, and side effects]
    D --> E{Urgent risk?}
    E -- Yes --> F[Mitigate: rollback, feature gate, bypass cache, or pause]
    E -- No --> G[Choose code fix or contract update via review]
    F --> G
    G --> H[Add regression/contract tests]
    H --> I[Publish docs, SDK, migration if needed]
    I --> J[Monitor and close incident]
```

### 30.1. Choosing Code Fix vs Documentation Update

| Situation | Primary Action |
|---|---|
| Code violates the approved promise | Fix code or roll back to restore compliance |
| Docs are stale while new behavior is approved and migrated | Update docs, examples, and SDK; verify compatibility |
| Producer and consumer interpret business meaning differently | Align contract via review, possibly versioning |
| Gateway serves responses outside policy | Fix gateway config and test the public boundary |
| Unintended new behavior leaks data | Treat as a security incident, never just a doc fix |
| Unclear which system is right | Do not guess; engage owners, reproduce, and decide expected semantics |

### 30.2. Communicating Impact to Consumers

When integrators are affected, communicate:

- Affected endpoint and version.
- Documented behavior vs actual behavior.
- Timeframe and scope of impact, if known.
- Safe temporary workarounds, especially for side-effecting POSTs.
- Remediation/migration steps and how to verify.
- Idempotency/reconciliation steps if operations may have duplicated or ended ambiguously.

Never tell partners to “just retry everything” when duplicate charges or duplicate jobs are possible.

## 31. Practical Case Study: Multi-Environment Report Export Integration

Suppose an organization uses `INTEGRATION_API_FUNDAMENTALS` to teach communication contract design; apply those principles to the report-export API scenario below.

### Context

A partner integrates with the Orders API:

- OpenAPI says `POST /v1/report-exports` returns `201 Created` with `downloadUrl`.
- The new server returns `202 Accepted` with `operationId`.
- The gateway enforces 50 requests/minute while docs claim 200.
- `GET /operations/{id}` includes `ETag` in staging, yet omits it in production.
- A new region returns `state: "PROCESSING"`, whereas the enum only lists `QUEUED|RUNNING|SUCCEEDED|FAILED`.
- When jobs expire, one region returns `410` while another returns `404`.
- Docs describe `Idempotency-Key`, yet the default SDK generates a fresh key on every retry.
- Sandbox only mocks `200` and never simulates `429`/`503`.
- The gateway sometimes returns HTML on `502`, yet the SDK always parses JSON.
- The `report-export.succeeded` webhook carries an event ID, yet the consumer does not deduplicate.
- Portal response examples include real emails and file paths copied from old logs.
- One developer suggests rewriting the entire spec to match current production and skipping tests.

### Your Tasks

1. Classify the mismatches into **schema, HTTP, behavior, auth/privacy, and operational** drift.
2. Determine the expected contract for POST export: `201` or `202`? What decisions do you need from the domain owner?
3. What is the impact of `201 → 202` on older clients? Why is changing the status number insufficient?
4. Propose error-body rules when the gateway returns `502/503`; under what circumstances might the API not control the response body?
5. Design a synchronization plan spanning OpenAPI, reference docs, SDKs, mocks/sandboxes, and runtime.
6. Propose provider contract tests for POST and GET operation endpoints.
7. Propose consumer tests covering polling, unknown states, retries, and idempotency.
8. Design post-deploy smoke tests through the gateway to catch regional config drift.
9. Write a policy keeping examples free of real PII, tokens, or signed URLs.
10. Propose a versioning/migration strategy for clients expecting only `201`.
11. List at least ten security and negative-behavior tests.
12. Create a table of owners, CI gates, rollback plans, and release sign-off criteria.

### Solution Hints

- **(1)** `201/202` and `Location` are HTTP/semantic drift; the `state` enum is schema drift; quota/`ETag`/expiry differences are operational drift; real emails pose a privacy incident risk; SDK retry key generation is correctness/reliability drift.
- **(2)** If reports are generated asynchronously, `202` + operation tracking makes more sense; confirm published commitments, migration paths, and consumer impact before deciding.
- **(3)** Clients might try downloading a file that does not exist yet, fail JSON parsing, or record premature completion. Versioning, capabilities, or adapters are required—not just editing YAML.
- **(4)** APIs/gateways should standardize errors they control; when an intermediary or load balancer fails, bodies may deviate from schemas, so clients need safe status-based fallbacks.
- **(5)** Enforce a single spec revision, generate docs/SDK/mocks from the same source, test provider implementations, verify end-to-end through the gateway, and monitor post-deploy samples.
- **(6)** Assert `202`, media type, `Location`, `operationId`, state, authorization, and zero duplicate jobs.
- **(7)** Use stable keys, backoff polling, safe unknown-enum fallbacks, and lost-response recovery tests.
- **(8)** Run synthetic canaries per region verifying response headers/statuses against the deployed revision.
- **(9)** Replace all credentials and personal data with synthetic fixtures; audit docs, SDKs, and test logs.
- **(10)** Treat as a potential breaking change with migration guides for `201` clients; keep the older version or offer an opt-in contract transition.
- **(11)** Test cross-tenant access, invalid tokens, insufficient scope, `429`, `503`, timeout after commit, expired status, cache permissions, unknown fields, webhook deduplication, and CDN configs.
- **(12)** Assign each area an owner, CI gate, pass/fail criteria, and incident escalation path.

**Extension exercise:** Build a three-dimensional **endpoint × behavior × environment** matrix across Production A/B, Staging, and Sandbox. Record expected status/body/headers alongside observed test outputs, highlighting drift visually. Produce a “contract diff report” for adding an enum value or altering `Idempotency-Key` retention, explaining why business review is essential even when schema diff tools mark a change additive.

## 32. Comprehensive Test Matrix for Documentation and Runtime

A strong test suite prioritizes **meaningful coverage**, not redundant cases.

| # | Published Commitment | Verification Method | Expected Outcome |
|---|---|---|---|
| 1 | Correct path/method | Send requests via public route | No misrouting or unexpected 404 |
| 2 | `202` async on export creation | Provider test with fixtures | Status, body, and `Location` match |
| 3 | `201` only when resource exists per contract | Alternate scenarios if supported | Never document `201` for unfinished jobs |
| 4 | Required request fields | Omit `format` | Structured error, no operation created |
| 5 | Unknown fields | Include `unexpectedField` | Matches documented reject/ignore policy |
| 6 | Response schema | Validate runtime body | Types, requiredness, and nullability match |
| 7 | Unknown enum | Producer emits controlled new value | Client falls back or handles version properly |
| 8 | Authentication | Omit token / invalid bearer token | Proper `401`/challenge |
| 9 | Object-level auth | Tenant B reads Tenant A's operation | Zero data leakage |
| 10 | Field-level auth | Request restricted fields | Never returns unauthorized fields |
| 11 | `ETag`/`304` | Conditional GET | Auth checked before `304`, variant honored |
| 12 | `Cache-Control` | Through CDN and browser | No shared-cache storage of PII |
| 13 | Pagination | Filters/sorts/cursors across pages | Correct scope and ordering |
| 14 | Default/max `limit` | Omitted and over-max requests | Matches documented limits |
| 15 | `429`/`Retry-After` | Controlled quota exhaustion | Right status, header, and quota scope |
| 16 | `503`/gateway errors | Simulate upstream unavailability | Client handles non-JSON bodies safely |
| 17 | Idempotent POST retry | Lost response after commit | Single logical operation/intent |
| 18 | Idempotency mismatch | Same key, different payload | Error returned, no second side effect |
| 19 | Async operation states | Poll until terminal | Transitions follow policy |
| 20 | Cancellation behavior | Cancel/complete race | Never falsely reports `CANCELLED` |
| 21 | Expiry | Fake clock past status/result TTL | `404`/`410`/metadata matches policy |
| 22 | Webhook dedup | Deliver duplicate events | No duplicate side effects |
| 23 | Webhook auth | Invalid signature | Rejected before dispatch |
| 24 | Doc examples | Validate fixtures against spec | Schema-valid, zero PII |
| 25 | Generated SDK | Test V1/V2 consumers | No parsing or workflow failures |
| 26 | Mock vs provider | Same scenario suite | Zero undocumented differences |
| 27 | Region rollout | Test each region | Correct contract/version served |
| 28 | Gateway header changes | Compare origin vs edge | Required headers preserved |
| 29 | Schema diff | Compare approved spec vs proposal | Breaking changes reviewed |
| 30 | Runtime drift signal | Synthetic/sampled metadata | Alerts on drift without storing PII |
| 31 | Rollback | Operate against new-version data | No data loss or unintended effects |
| 32 | Documentation publishing | Build docs from release revision | Never serves stale specs for new releases |

### 32.1. Failures That HTTP Status Codes Alone Will Miss

`POST /report-exports` returns `202` yet creates two operations on retry → **contract failure** despite a valid status.

`GET /orders/{id}` returns `200` with all fields, yet belongs to another tenant → **security contract failure** despite matching JSON Schema.

`GET /orders?limit=20` returns a 20-item array yet filters authorization after pagination → can **leak existence or produce short pages** even though schema checks pass.

`POST /cancel` returns `202` and reports `CANCELLED` while payment was already captured → **semantic drift**.

## 33. Checklist for Keeping Documentation Accurate Throughout the API Lifecycle

- [ ] Maintain one approved contract per published release/version.
- [ ] Pin documentation, OpenAPI, examples, SDKs, and mocks to the same spec revision.
- [ ] Assign owners for business semantics, implementation, gateway, security, docs, and releases.
- [ ] Ensure every endpoint documents method/path, auth, parameters, bodies, statuses, headers, and errors.
- [ ] Distinguish required, optional, nullable, default, and unknown fields in schemas.
- [ ] Configure JSON Schema/OpenAPI validators matching the published spec version.
- [ ] Document `200/201/202/204/304/4xx/5xx` with accurate semantics.
- [ ] Test `Location`, `ETag`, `Cache-Control`, `Retry-After`, and media types.
- [ ] Provide synthetic examples for error codes and Problem Details extensions with zero real data.
- [ ] Test tenant, object, and field authorization independently of schema validation.
- [ ] Define and test pagination, filtering, sorting, and cursor semantics under changing data.
- [ ] Publish and test idempotency, retry, timeout, and lost-response recovery workflows.
- [ ] Define clear state machines and contracts for async jobs, webhooks, cancellation, and retention.
- [ ] Test caching, CDN, and gateway behavior at the public boundary.
- [ ] Run linting, `$ref` resolution, schema validation, and example checks in CI.
- [ ] Run provider contract tests comparing real server responses against the approved spec.
- [ ] Protect supported consumers with consumer-driven contract tests.
- [ ] Include negative, boundary, and security tests checking side effects.
- [ ] Run contract diffs to catch breaking changes requiring review and migration.
- [ ] Ship release notes, deprecations, and version policies alongside deployments.
- [ ] Ensure sandboxes and mocks exercise key error branches, not just the happy path.
- [ ] Map versions and run smoke checks across staging, production, and all regions.
- [ ] Emit telemetry flagging unexpected statuses, schemas, or headers without logging secrets or PII.
- [ ] Establish triage rules deciding whether to **fix code or update docs** when drift appears.
- [ ] Never equate current runtime behavior with approved intended behavior automatically.
- [ ] Maintain rollback strategies covering code, data, and consumer compatibility for every change.
- [ ] Ensure docs/portals prevent users from accidentally firing requests with real side effects.
- [ ] Never mistake green CI and clean readbacks for formal proof or flawless production behavior; dedicated QA and live verification remain essential.

## 34. Key Takeaways

**API documentation is part of the communication contract**, not a side artifact allowed to lag several releases behind. If OpenAPI promises `201 Created` while runtime returns `202 Accepted`, or if the spec mandates `no-store` while the CDN serves user data from a shared cache, those discrepancies break integrations and endanger data security.

**Synchronizing a contract requires three complementary sources of evidence:** (1) reviewed specifications and documentation, (2) tests against the **real implementation**—covering provider, consumer, integration, and business scenarios—and (3) post-deployment verification at the boundary callers actually hit. Clean OpenAPI syntax checks or successful code generation are **never enough** to confirm proper behavior.

**Controlling drift is a continuous discipline.** Assign contract owners, tie docs, examples, and SDKs to a single spec revision, catch breaking diffs in CI, test authz and HTTP semantics, check gateways and regions after deploy, monitor discrepancies safely without logging raw PII or tokens, and enforce clear paths for fixing code/config or approving contract updates. For changes with business impact, never edit documentation merely to legitimize existing bugs without assessing consumer risk.

**Within `INTEGRATION_API_FUNDAMENTALS`**, this discipline connects HTTP semantics, data modeling, security, versioning, reliability, and performance toward one shared goal: **consumers can trust that what an API publishes matches what it executes within the chosen contract**.

**References:**

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html) — defining API operations, request/response bodies, headers, schemas, security, and examples.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) — object validation, requiredness, null handling, format keywords, and schema composition.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods, response semantics, status codes, conditional requests, and representation metadata.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — Cache-Control, validators, shared/private caches, and reuse rules.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — structured errors and extension members.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — `429 Too Many Requests` and related status codes.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) and [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) — partial-update semantics.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — authorization and resource-consumption risks in API execution.

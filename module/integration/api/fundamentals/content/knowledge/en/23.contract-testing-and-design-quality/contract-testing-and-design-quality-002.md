# Building a Test Matrix by Operation and Committed Behavior

## 1. How Can an API Return Valid JSON and Still Violate the Contract?

A development team implements `POST /v1/orders`. Their current test only sends one valid request, sees `201 Created`, and concludes the endpoint works. In the real environment:

- A client retries after a lost response, causing **two orders** to be created from the same intent.
- A request references another tenant's product yet is still processed.
- A missing `currency` is replaced by the system with an inappropriate default unit.
- An order is created successfully, but `Location` points to an inaccessible URL.
- A request is rejected with `500` instead of a structured validation error as contracted.

All of these are **observable behavior** issues; many bugs cannot be caught by tests checking “JSON parses” or “status is in the 2xx group.”

For the `INTEGRATION_API_FUNDAMENTALS` module — learning API design as a **communication contract between systems**, from request-response, data, and HTTP to errors, versioning, and compatibility — a testing system must answer:

> **What has each operation committed to, under what conditions, and which test proves it from the consumer's perspective?**

The chapter **Contract Testing and Design Quality Evaluation** uses a **test matrix by operation and committed behavior** to turn promises in an API contract into **cases with identifiers, input data, expected outcomes, verification mechanisms, and priority levels**.

### 1.1. A Good Test Matrix Is Not Just a List of Endpoints

A table like the following is too thin:

| Endpoint | Result |
| --- | --- |
| `GET /orders` | PASS |
| `POST /orders` | PASS |
| `PATCH /orders/{id}` | PASS |

It cannot tell whether `POST` was tested with duplicate idempotency keys, whether `GET` leaks data across tenants, or whether `PATCH` prevents lost updates.

A valuable matrix must state **operation + scenario/condition + commitment + assertions + evidence**. From there, you can check whether provider changes break consumers even when the schema stays unchanged.

### 1.2. Scope of This Lesson

This guide covers:

1. Extracting promises from HTTP contracts, schemas, business rules, and reliability criteria.
2. Dividing operations into **testable behavior groups**, including success, boundaries, errors, authorization, concurrency, and recovery.
3. Building a **traceable matrix** linking requirements, operations, and test cases.
4. Selecting test data, environment setup/teardown, and evaluation oracles.
5. Organizing tests across multiple levels (schema, provider, consumer, integration, end-to-end) without confusing assurance scope.
6. Using the matrix as a **release gate** when contracts change.

Error codes, endpoints, and schemas in this lesson form **a consistent hypothetical API for learning test design**, not mandatory rules for every system.

## 2. Precise Definitions: Operation, Behavior, and Test Oracle

### 2.1. An Operation Is a Conditional Unit of Communication

In HTTP APIs, an operation is commonly identified by **HTTP method + path template**, such as:

- `GET /v1/orders/{orderId}`: read representation of an order.
- `POST /v1/orders`: request order creation.
- `PATCH /v1/orders/{orderId}`: partial update per contract.
- `GET /v1/orders`: query a collection.
- `POST /v1/exports`: request an asynchronous data export job.

However, a contract is not only in method/path. For an operation, **request headers, media type, token scopes, query, body, state conditions, and timing** can all alter behavior.

A webhook sent from provider to receiver is an **operation at another system boundary**, requiring tests for sender contract, signing input, redelivery capability, and ACK in the proper direction.

### 2.2. Committed Behavior Is What Consumers Have the Right to Rely On

For example, with `GET /v1/orders/{id}`:

| Commitment | How It Is Observed |
| --- | --- |
| Order exists and caller has permission | `200`, schema-valid JSON, matching order ID |
| Order does not exist within authorized lookup scope | `404` per policy |
| Caller lacks sufficient permission | No content returned; `403` or existence-hiding `404` per contract |
| Monetary fields | Non-negative minor-unit integer, matching `currency` |
| Conditional GET | When `If-None-Match` matches, `304` per HTTP semantics |
| Mandatory source failure | Does not fabricate a valid order body |
| Private data | Not served via shared cache to another principal/tenant |

These items are **inputs to the matrix**, not statements like “GET works” or “POST works.”

### 2.3. Test Oracle: How Do We Know the Result Is Correct?

A **test oracle** is the rule or source used to decide whether observed results meet requirements. Examples:

- **HTTP oracle:** status, headers, content type, response schema.
- **Schema oracle:** required/optional, types, limits, formats, enums.
- **Business oracle:** totals calculated according to authoritative pricing and rules.
- **Security oracle:** only receives data within authorized scope.
- **State oracle:** after `201` the order exists in the right state; after `412` data is unchanged.
- **Temporal oracle:** retries within idempotency scope create no second side effect.
- **Consumer oracle:** a supported client still processes the new response without misinterpretation.

If a test checks only HTTP `200` without verifying the **values, provenance, and permissions** of the body, the oracle is insufficient to prove the contract.

### 2.4. Distinguish Published Contracts from Incidental Implementation Behavior

A client might rely on JSON field ordering or Vietnamese error messages, even though the contract promises neither detail. Testing needs to:

1. Identify what is **published** in the contract.
2. Record what consumers **actually depend on** to assess migration risks.
3. Avoid turning every incidental behavior into a “permanent guarantee” by default.
4. When changing uncontracted behavior that consumers depend on, plan compatibility or notify of the change.

**The matrix both proves promises and exposes hidden assumptions** that can cause incidents as the API evolves.

## 3. Running Example: Orders API and Minimum Commitment Set

To avoid disconnected cases, assume an integration platform provides an Orders API for sales partners. The details below are a **hypothetical contract for the lesson**.

### 3.1. Operation Inventory

| ID | Operation | Purpose | Commitments Worth Testing |
| --- | --- | --- | --- |
| OP-01 | `GET /v1/orders/{orderId}` | Read one order | Permissions, representation, ETag, and not found |
| OP-02 | `POST /v1/orders` | Create order | Validation, `201`, Location, idempotency, no duplicates |
| OP-03 | `PATCH /v1/orders/{orderId}` | Update order note | `If-Match`, `412`, permissions, partial update |
| OP-04 | `GET /v1/orders` | Filter/sort/paginate | Filter semantics, cursor, isolation, empty result |
| OP-05 | `POST /v1/exports` | Accept CSV export job | `202`, durable accept, status, and permissions |
| OP-06 | `GET /v1/operations/{operationId}` | Track job | Lifecycle, retention, permissions, terminal result |
| EV-01 | `POST /integrations/order-events` | Inbound webhook from provider | Signature, timestamp, dedup, authorization, ACK |

### 3.2. General Commitments of the Hypothetical Contract

- All user endpoints require **HTTPS** and a valid token; tokens are scoped to tenant and scopes.
- `orderId` is an opaque string; do not infer sequential IDs or tenant position from characters in the ID.
- Amounts use `totalAmountMinor` as a **non-negative integer** paired with a supported `currency`.
- No default value is substituted for a field whose absence would cause wrong business decisions.
- JSON requests/responses must follow the operation's media type and schema.
- Structured errors use `application/problem+json` with `type`, `title`, `status`, and extension `code` per this hypothetical API.
- `POST /v1/orders` supports `Idempotency-Key` scoped by tenant + operation + key for a published window, e.g., 24 hours.
- `PATCH` requires a strong ETag in `If-Match` to prevent lost updates per policy.
- `GET /v1/orders` uses an opaque cursor bound to filter/sort; ordering uses a stable ID tie-breaker.
- Export jobs return `202` **only after the request is durably accepted**.
- Webhooks may be delivered **at least once**, so receivers must guard against duplicate processing.

The **24 hours** figure and operation conventions are **teaching assumptions**, not a universal standard for API idempotency.

### 3.3. An Example Response

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "order-5831-v7"

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "currency": "VND",
  "totalAmountMinor": 850000,
  "items": [
    {"sku": "SKU-01", "quantity": 2, "unitPriceMinor": 425000}
  ],
  "note": "Deliver during business hours"
}
```

Tests do not just compare JSON strings against a fixture. They may need to verify the invariant **total matches unit prices and quantities**, discount/tax rules if any, correct tenant, and ETag representing the appropriate version.

### 3.4. Limitations of the Example Set

Because this lesson focuses on **how to build a matrix**, the example does not assume all real services, database schemas, or detailed tax/shipping rules exist. Calculations and responses below must be adapted to the **specific contract of the real API** before use in production testing.

## 4. Dimensions to Consider in the Matrix

### 4.1. Testing Dimension Groups

| Dimension | Question | Example Data |
| --- | --- | --- |
| **Operation** | Which method/path/event? | `POST /v1/orders` |
| **Input** | Valid, missing, wrong type, boundary values? | `quantity=0`, `quantity=1` |
| **Resource state** | Existing, deleted, locked, processed? | `DRAFT`, `CONFIRMED`, `CANCELLED` |
| **Identity/permissions** | Who is calling and with what rights? | Owner, other tenant, token missing scope |
| **HTTP semantics** | Status, headers, media type, conditional requests? | `201`, `Location`, `412` |
| **Output data** | Are shape and semantics correct? | `totalAmountMinor`, currency |
| **Time** | Timeout, TTL, retry, rate limit? | Delayed response after commit |
| **Concurrency** | How do two parallel requests affect state? | Two PATCHes with same ETag |
| **Dependencies** | Database, payment, inventory, queue failure? | Queue unable to commit |
| **Versioning** | Do old clients/new providers understand each other? | New enum, new response field |
| **Security** | Data leakage, auth bypass, injection? | Tenant A reading order B |
| **Observability** | Logs/metrics/tracing and violation signals? | Duplicate side effects count |

Do not multiply every value of every dimension to create millions of tests. Select based on **contract, dangerous boundaries, and likelihood**, using equivalence partitioning, boundary values, pairwise where helpful, and risk-based prioritization.

### 4.2. The “Operation × Behavior” Combination Is the Main Axis

```mermaid
flowchart LR
    A["Operation inventory"] --> M["Test Matrix"]
    B["Observable contract promises"] --> M
    C["Risk / boundary / state"] --> M
    D["Consumer assumptions"] --> M
    M --> E["Case ID + precondition + input"]
    E --> F["HTTP + state + security assertions"]
    F --> G["CI evidence + owner + release decision"]
```

The main axis remains **an operation in an observable scenario**. Security, consistency, or versioning dimensions are ways of **partitioning scenarios**, not reasons to skip testing concrete operations.

### 4.3. Selecting Equivalence Classes and Boundary Values

With `quantity` as an integer in `[1, 99]`:

| Value Class | Representative Value | Expectation |
| --- | --- | --- |
| Just below min | `0` | Validation error |
| Min | `1` | Valid if other conditions hold |
| Mid-range | `10` | Valid |
| Max | `99` | Valid |
| Just above max | `100` | Validation error |
| Wrong type | `"2"`, `1.5`, `null` | Per schema policy, usually rejected |
| Missing field | No `quantity` | If required, rejected |

**These numbers are illustrative of the example.** Another API might have a different max, accept decimals, or have its own missing-field rules; tests must follow the exact contract rather than copying the table.

### 4.4. Risk-Based Multi-Dimensional Testing

For example, `POST` simultaneously involving:

- Tenant B attempting to use tenant A's `orderId`.
- Reusing an idempotency key with a different payload.
- Queue/downstream timing out after part of the operation occurred.

Three conditions can interact, yet you need not test **every** combination of input × role × status × dependency. Prioritize combinations that could cause **data leaks, duplicate charges/orders, wrong permissions, or integrity loss**. For lower-risk areas, use pairwise or minimal fixtures to balance cost.

## 5. Designing an Executable Matrix Row

### 5.1. Columns to Include

| Column | Meaning | Example |
| --- | --- | --- |
| **Case ID** | Stable identifier to track in CI/issues | `ORD-CREATE-007` |
| **Operation** | Method + path/event type | `POST /v1/orders` |
| **Contract reference** | Requirement/schema clause to prove | `ORD-CREATE-IDEMP-01` |
| **Scenario/intent** | Real-world condition to test | Retry same intent after lost response |
| **Preconditions** | Data/role/dependency state | First attempt committed, response lost |
| **Input/action** | Request/action sequence | Second POST with same key and payload |
| **Expected HTTP** | Status/headers/body | Replay outcome per contract |
| **Expected state/side effects** | Business invariants | Only one order created |
| **Oracle/evidence** | Basis for assertions | DB query + request trace + CI artifact |
| **Priority** | P0/P1/P2 by consequence | P0 |
| **Automation layer** | Schema/contract/integration/E2E | Integration + fault injection |
| **Owner/status** | Maintainer and latest result | API team / automated |

The matrix can be managed in a test repository, test management system, or tracking sheet. Not every team needs identical columns, but **omitting expected state and oracles** is a common mistake that makes tests look thorough without protecting business invariants.

### 5.2. Example of a Verifiable Row

| Case ID | Contract | Preconditions | Action | Expected Result | Verification |
| --- | --- | --- | --- | --- | --- |
| `ORD-CREATE-007` | POST idempotency | First committed; response lost | Retry same key and body | No second order created, replay per contract | Logical order count = 1; DB/outbox/response reconciled |

A case is incomplete if it only says “Second POST returns 200.” An API can return `200` yet still create **two records**. Oracles for state and side effects are required.

### 5.3. Defining Clear Preconditions

Do not write “a valid order exists” without specifying:

- Which tenant does the order belong to?
- What are the current status and ETag version?
- Are there any external payment or shipment tasks?
- Under which identity does the test run?
- Should upstream be healthy/timed out, or commit then drop response?
- How are DB/outbox results measured/reconciled?

**Fixtures must be deterministic enough to reproduce**, without copying the entire production database into the test.

## 6. Overview Matrix by Operation Before Drilling Down into Cases

### 6.1. Initial Coverage Map

| Behavior Group | OP-01 GET detail | OP-02 POST create | OP-03 PATCH | OP-04 GET list | OP-05/06 Async | EV-01 Webhook |
| --- | --- | --- | --- | --- | --- | --- |
| Happy path | Yes | Yes | Yes | Yes | Yes | Yes |
| Schema/type/format | Response | Request/response | Patch body | Filter/response | Job/result | Envelope |
| Missing/not found | `404` | Referenced resource | `404` | Empty list | Operation `404` | Missing resource |
| Authentication/authorization | Yes | Yes | Yes | Yes | Yes | Signature + sender rights |
| Conflict/concurrency | ETag read | Idempotency | `If-Match`/`412` | Snapshot/cursor | Job state race | Dedup/ordering |
| Dependency failure | Required read fails | Commit uncertain | Update fails | Search unavailable | Queue failure | Inbox failure |
| Retry/timeout | Conditional GET | Duplicate POST | Lost ACK | Cursor expiry | Poll/retry | At-least-once |
| Performance/limits | Cache | Rate/body | Contention | Page size | Queue backlog | Burst deliveries |
| Backward compatibility | Response enum | Required fields | Preconditions | Sort/cursor | State names | Event schema |

This is a **yes/no heatmap**, not proof tests have PASSED. Detailed sections below need **specific test IDs and expected assertions**. When a cell is `N/A`, state why (e.g., POST does not use ETag per contract), avoiding treating N/A as “haven’t gotten around to writing the test.”

### 6.2. Prioritizing by Consequence

A practical planning convention:

- **P0 — data safety and core contract:** cross-tenant access, duplicate payment/order, lost update, wrong state processing, reporting `202` before job persistence.
- **P1 — compatibility and reliability:** input limits, error mapping, pagination, retry/backoff, committed cache freshness.
- **P2 — experience and extended checks:** readable messages, extra metadata fields, non-essential performance.

Priority cannot be inferred from the HTTP method alone. A `GET` returning personal data can be P0; a `POST` sending an optional signal can be P1 depending on impact and contract.

## 7. OP-01 Matrix: GET Resource Detail

### 7.1. Commitments to Prove

`GET /v1/orders/{orderId}` does not just return data. Tests must verify:

1. An authorized caller receives the accurate representation.
2. Unauthorized callers **see no content** belonging to others.
3. “Not found” errors differ from unavailable data-source errors.
4. Fields are represented in the right types/units.
5. Conditional GET follows `ETag`/`If-None-Match` per HTTP.
6. Private responses are never placed in shared caches against policy.

### 7.2. Detailed Matrix

| Case ID | Preconditions / Input | Expected HTTP and Body | Additional Assertions | Level |
| --- | --- | --- | --- | --- |
| `GET-01` | Order exists, owner has `orders:read` | `200` and schema-valid JSON | ID/status/amount match source state | P0 |
| `GET-02` | `orderId` does not exist in scope | `404` per policy | No resource or side effect created | P1 |
| `GET-03` | No credentials | `401` with auth-scheme challenge | No PII returned | P0 |
| `GET-04` | Invalid/expired token | Authentication error per contract | No representation returned | P0 |
| `GET-05` | Valid token, missing scope | `403` or existence-hiding `404` per policy | No order fields leaked | P0 |
| `GET-06` | Tenant B requests tenant A's order | Denied per isolation policy | No existence/metadata leaked outside policy | P0 |
| `GET-07` | Owner sends `If-None-Match` matching ETag | `304` with no representation body | Validator/permissions evaluated properly | P1 |
| `GET-08` | Stale `If-None-Match`, resource changed | `200` new body + new ETag | No stale snapshot served when contract requires revalidation | P1 |
| `GET-09` | Order has `note=null` if allowed | `200`, null matches schema/semantics | Does not turn `null` into empty string | P1 |
| `GET-10` | Order with multiple items and boundary money | `200`, types and currency correct | Total follows published rules | P1 |
| `GET-11` | Mandatory order source times out | Appropriate transient error, e.g., `503` | Does not fabricate `404` or fake order | P0 |
| `GET-12` | Proxy/cache holds tenant A's response | Tenant B does not receive A's body | Must test through real cache or equivalent simulation | P0 |
| `GET-13` | Sensitive field readable only by admin | Body matches field-level policy | Regular user does not see admin field | P0 |
| `GET-14` | Weak ETag used in `If-None-Match` | Revalidation follows weak comparison | Not confused with `If-Match` for writes | P2 |

**Key point:** Not every API must support ETags or indicate existence via the same 403/404 codes. Cases `GET-07`/`GET-08`/`GET-14` apply because **the example contract committed to conditional GET**. In real implementations, adjust expected results to the published contract.

### 7.3. Complete Assertion Example

```text
Given order ORD-5831 belongs to TENANT-A and is CONFIRMED
And request identity belongs to TENANT-A with orders:read
When GET /v1/orders/ORD-5831
Then HTTP status equals 200
And Content-Type is application/json
And response.id equals ORD-5831
And response.totalAmountMinor is integer >= 0
And response.currency equals VND
And ETag is present according to contract
And Cache-Control prevents unintended shared caching
And no field outside caller's projection is present
```

**Checking JSON body alone does not prove the response went through proper authorization or cache policies.** GET tests often need multiple oracles across different layers.

## 8. OP-02 Matrix: POST Create Resource

### 8.1. Define Success Before Writing Tests

Hypothetical contract:

- Request sends JSON containing `items`, `currency`, and valid customer/object references within the tenant.
- `Idempotency-Key` is required for this operation.
- On synchronous creation success, returns `201 Created` with `Location: /v1/orders/{id}`.
- After receiving `201`, the order can be read with appropriate permissions (this lesson's read-after-create commitment).
- Does not create two logical orders when retrying **same intent, same key, same payload** within the guarantee window.
- If same key with a different payload, returns conflict error per contract, never silently creating another order.

### 8.2. Sample Request

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: order-5831-attempt
Content-Type: application/json

{
  "currency": "VND",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
```

On success:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-5831
Cache-Control: no-store

{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "currency": "VND",
  "totalAmountMinor": 850000
}
```

`850000` is a hypothetical fixture value; tests must derive prices/taxes/discounts from authoritative sources and business rules rather than hard-coding them as universal truths.

### 8.3. Detailed Matrix

| Case ID | Preconditions / Action | Expected HTTP | Mandatory Postconditions | Level |
| --- | --- | --- | --- | --- |
| `POST-01` | Valid body, sufficient create permission | `201`, body + `Location` | Exactly one order, readable via GET per contract | P0 |
| `POST-02` | Missing required `items` | Validation error per contract | No order created | P1 |
| `POST-03` | `items=[]` if disallowed | Validation error | No order created | P1 |
| `POST-04` | `quantity=0` / negative | Validation error with field path | No stock deducted | P1 |
| `POST-05` | `quantity` greater than max | Validation error | No order created | P1 |
| `POST-06` | `quantity="2"` string type | Schema error per policy | No silent coercion outside contract | P1 |
| `POST-07` | Unsupported currency | Validation error | No wrong default unit substituted | P1 |
| `POST-08` | SKU belongs to other tenant / unauthorized | Error revealing no out-of-scope resource | No cross-tenant order/link created | P0 |
| `POST-09` | Missing token or create scope | Appropriate `401`/`403` | No order created | P0 |
| `POST-10` | Missing `Idempotency-Key` | Error per contract | Not executed outside policy | P1 |
| `POST-11` | Resend same key/payload after success | Replay result per contract | Total logical orders remains 1 | P0 |
| `POST-12` | Send same key with different payload | Conflict/error per contract | No second order created | P0 |
| `POST-13` | Two concurrent requests same key/payload | Consistent outcome | Single business operation | P0 |
| `POST-14` | Commit succeeds but response lost, client retries | Response/lookup per contract | No duplicate side effects | P0 |
| `POST-15` | Downstream times out before outcome known | Error/unknown state per contract | Do not claim definite rollback without proof | P0 |
| `POST-16` | Unsupported media type | `415` per contract | No order created | P1 |
| `POST-17` | Body exceeds published limit | `413` when appropriate | No unbounded memory consumption | P1 |
| `POST-18` | Rate limit threshold exceeded | `429`/retry guidance per contract | No side effects beyond committed state | P1 |
| `POST-19` | ID returned in Location | After `201`, GET finds right order | Location never points to another tenant | P0 |
| `POST-20` | Timestamp/price changes between check and commit | Result follows transaction policy | Do not price/reserve on unprotected snapshots | P0 |

### 8.4. An Idempotency Test Must Observe Real Data

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Orders API
    participant D as Orders DB
    C->>A: POST order + Idempotency-Key K
    A->>D: Commit ORD-5831
    D-->>A: Success
    A--xC: Response lost
    C->>A: POST same key K and payload
    A->>D: Lookup result for intent K
    D-->>A: ORD-5831 already created
    A-->>C: Result per idempotency contract
    Note over C,D: Final check: one logical order, one side effect
```

Do not assert only **“the second request returns 2xx.”** A system can return `200` yet still create two shipments, payments, or emails. Use source state, outbox, worker logs/metrics, and business identifiers to verify postconditions.

### 8.5. HTTP Alone Does Not Guarantee “Exactly Once”

`Idempotency-Key`, transactions, and unique constraints provide specific guarantees within defined scopes, durations, and stores. If a downstream service does not support idempotency, or a key expires before the client retries, you cannot claim **end-to-end exactly-once** merely because the controller stores keys in memory.

The matrix must specify the **commitment scope** and test scenarios where requests/writes lose their responses.

## 9. OP-03 Matrix: PATCH and Competing Updates

### 9.1. Distinguish Patch Body from Precondition

The hypothetical contract `PATCH /v1/orders/{id}` allows editing `note` while the order is unlocked, requiring:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-5831-v7"

{"note":"Call before delivery"}
```

The server must evaluate **the exact published media type/merge-patch semantics**, permissions, and strong ETag, then update on the current version if still valid. With JSON Merge Patch, `null` in an object means deleting the member per the format, so tests must distinguish **clearing a field** from **setting null** if the domain requires it.

### 9.2. Detailed Matrix

| Case ID | Action | Expected HTTP | Invariant / Test Oracle | Level |
| --- | --- | --- | --- | --- |
| `PATCH-01` | Owner updates note with current ETag | `200` or `204` per contract | New note, version updated properly |
| `PATCH-02` | Missing required `If-Match` | `428 Precondition Required` per policy | No change written |
| `PATCH-03` | ETag no longer matches | `412 Precondition Failed` | Does not lose other writer's update |
| `PATCH-04` | Weak ETag in `If-Match` | Does not satisfy strong comparison when only weak tag matches | Does not write if precondition fails |
| `PATCH-05` | Two writers with same ETag v7 | One write succeeds, later receives conflict/precondition failure | No lost update |
| `PATCH-06` | Caller lacks edit permission | `403`/`404` per policy | Note unchanged |
| `PATCH-07` | Tenant B edits tenant A's order | Denied per policy | No cross-tenant write |
| `PATCH-08` | Locked order forbids editing note | `409` or corresponding domain code | State unchanged |
| `PATCH-09` | Patch an uneditable field | Validation/error per contract | Higher-privilege field not written |
| `PATCH-10` | `note` too long | Validation with field path | No partial write |
| `PATCH-11` | Malformed body or wrong media type | `400`/`415` per contract | Resource unchanged |
| `PATCH-12` | Patch multiple fields, one invalid | Error per contract | Not half-applied if atomic promised |
| `PATCH-13` | Response lost after commit | Unknown per HTTP observation | GET/ETag and reconciliation do not reapply erroneously |
| `PATCH-14` | GET order cache exists | Invalidation/freshness per policy | No stale version beyond commitment |

### 9.3. Schedule of Two Competing Requests

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Orders API
    participant D as Database
    A->>S: GET ORD-5831
    S-->>A: ETag v7
    B->>S: GET ORD-5831
    S-->>B: ETag v7
    A->>S: PATCH note A, If-Match v7
    S->>D: Atomic compare version v7 then update v8
    D-->>S: Updated
    S-->>A: 200/204 + ETag v8
    B->>S: PATCH note B, If-Match v7
    S->>D: Compare current v8 != v7
    D-->>S: Precondition fails
    S-->>B: 412
```

If tests run purely sequentially, they do not prove the code is free of transaction race conditions. Real concurrency testing (or deterministic contention point control) plus final state assertions are needed.

### 9.4. An Implementation Change Can Break the Matrix Without Changing Schema

Suppose the team replaces version-conditioned SQL with “SELECT version, check in code, unconditional UPDATE.” The response body stays valid, yet two requests can both read `v7` and overwrite each other. **Case PATCH-05** is the matrix row that detects this behavioral regression.

## 10. OP-04 Matrix: Collection Queries and Pagination

### 10.1. List Data Contract

Hypothetical contract:

```http
GET /v1/orders?status=CONFIRMED&limit=2&sort=createdAt_desc HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {"id":"ORD-5831","status":"CONFIRMED"},
    {"id":"ORD-5829","status":"CONFIRMED"}
  ],
  "nextCursor": "opaque-token-from-server",
  "hasMore": true
}
```

Clients must treat cursors as **opaque**. The server uses a stable sort with an ID tie-breaker, and the cursor binds to filter/sort parameters per contract. Documentation must state whether a snapshot is guaranteed or pagination runs over a mutable dataset.

### 10.2. Detailed Matrix

| Case ID | Scenario | Expectation | Level |
| --- | --- | --- | --- |
| `LIST-01` | No filter, data exists | `200`, valid `data/hasMore/nextCursor` structure | P1 |
| `LIST-02` | Filter `status=CONFIRMED` | Only records matching filter within scope | P0 |
| `LIST-03` | Valid filter, no matching records | `200`, `data=[]`, no fake error | P1 |
| `LIST-04` | Dependent search/DB fails | Transient error per contract, no fake `data=[]` | P0 |
| `LIST-05` | `limit` below min/above max | Validation or cap per published policy | P1 |
| `LIST-06` | Unsupported sort key | Clear error; no arbitrary sort fields allowed | P1 |
| `LIST-07` | Multiple records share `createdAt` | Stable tie-breaker, no dropped records on ties | P1 |
| `LIST-08` | Fetch page 2 with valid cursor | Preserves filter/sort, no duplicates outside commitment | P1 |
| `LIST-09` | Tampered cursor | `400` or invalid-cursor code per contract | P1 |
| `LIST-10` | Expired cursor | Error/restart guidance per contract, no random results | P1 |
| `LIST-11` | Cursor from filter A used with filter B | Rejected or handled per stated policy | P1 |
| `LIST-12` | Tenant B uses tenant A's cursor | Cannot access A's data | P0 |
| `LIST-13` | Dataset inserts/deletes during pagination | Meets published snapshot/eventual semantics | P1 |
| `LIST-14` | Transition to `hasMore=false` | `nextCursor` fits contract, consumer stops cleanly | P1 |
| `LIST-15` | Default sort changes in new version | Old consumers not broken outside migration policy | P1 |
| `LIST-16` | Approximate count if present | Metadata clarifies, does not fabricate exact total | P2 |

### 10.3. Do Not Assume Snapshot Guarantees Unless the API Promises Them

If the API allows data changes between pages, new records appearing before the next page can make pages differ at read time. Tests must check **what the contract says**:

- If **snapshot pagination** is committed, every page must reflect the same snapshot/version per contract.
- If **keyset/cursor pagination** has weaker semantics, tests must verify published guarantees (e.g., no duplicate IDs under defined conditions).
- If only **offset pagination** over a changing collection, do not expect zero duplicates/omissions if the provider documented those limitations.

**Mistake:** writing overly strong or overly weak assertions without consulting the contract and misreporting provider “pass/fail.”

## 11. OP-05/06 Matrix: Asynchronous Jobs and Status Tracking

### 11.1. What Is Promised at `202 Accepted`?

`POST /v1/exports` requests creating an order export file. Example contract:

```http
POST /v1/exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-orders-20261127

{"format":"CSV","filter":{"status":"CONFIRMED"}}
```

The server must only return `202` **after durably recording the operation**:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{
  "operationId": "OP-731",
  "status": "PENDING",
  "statusUrl": "/v1/operations/OP-731"
}
```

`202` **does not mean the CSV is finished**. The client polls the operation with proper permissions until a terminal state per contract.

### 11.2. Detailed Matrix

| Case ID | Scenario | Expected Behavior | Level |
| --- | --- | --- | --- |
| `ASYNC-01` | Valid request, queue/inbox available | `202`, operation ID + Location | P0 |
| `ASYNC-02` | Queue unable to commit durably | No fake `202`, return appropriate error | P0 |
| `ASYNC-03` | Receiver restarts after `202` | Operation still exists for tracking | P0 |
| `ASYNC-04` | Worker completes | `SUCCEEDED`, result/link per contract | P1 |
| `ASYNC-05` | Worker hits terminal error | `FAILED`, structured error | P1 |
| `ASYNC-06` | Worker hits transient error | Bounded retry, status reports no fake success | P1 |
| `ASYNC-07` | Caller queries another tenant's operation | Denied, no file/link disclosed | P0 |
| `ASYNC-08` | Retry POST with same idempotency key | Does not create two logical jobs within promised scope | P0 |
| `ASYNC-09` | Two parallel polls during state transition | Responses show valid states, never regressing against policy | P1 |
| `ASYNC-10` | Operation retention expired | Expiry error/semantics per contract | P1 |
| `ASYNC-11` | Client polls too rapidly | Appropriate rate limit/retry guidance | P1 |
| `ASYNC-12` | Export includes restricted records | Result file includes only permitted records/fields | P0 |
| `ASYNC-13` | Export finished but download URL expired | Refresh/re-issue behavior per contract | P1 |
| `ASYNC-14` | Client got `202`, but worker stops picking up jobs | Monitoring/reconciliation detects and recovers | P0 |

### 11.3. Tests Must Run Through Both Ingestion and Processing Paths

Mocking a queue to always succeed and testing only the controller is insufficient. Verify:

```text
HTTP POST
  -> verify request/auth
  -> durable operation + job/outbox committed
  -> 202/Location
  -> worker consumes (at-least-once may occur)
  -> terminal state
  -> authorized client queries/downloads result
```

For long-running operations, oracles include **durability, state, and permissions on the output**. If the worker generates a file containing another tenant's data, the initial HTTP `202` was still completely “right,” yet the contract was broken.

## 12. EV-01 Matrix: Webhooks and Event-Driven Integration

### 12.1. Inbound Webhook Contract

Suppose a payment provider sends `order.paid`. The receiver trusts a configured list of signing keys, verifies **HMAC-SHA256** over **signed timestamp + raw body bytes** per the illustrative contract, enforces a time window, and deduplicates by `(verifiedProviderId,eventId)`.

```http
POST /integrations/order-events HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Webhook-Key-Id: payment-key-v3
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: v1=<signature-placeholder>

{
  "eventId":"evt-pay-0031",
  "eventType":"order.paid",
  "orderId":"ORD-5831",
  "paymentId":"PAY-0031"
}
```

This is an **example**; the signature header has no valid MAC and the example timestamp must not be used for real time checks. In implementation, generate signatures in test fixtures using dedicated keys and a fake clock, matching the actual provider's format.

### 12.2. Detailed Matrix

| Case ID | Scenario | What to Prove | Level |
| --- | --- | --- | --- |
| `WEB-01` | Valid body/timestamp/signature | Verified and written to durable inbox before ACK | P0 |
| `WEB-02` | Invalid signature | Rejected; no business execution | P0 |
| `WEB-03` | Single body byte altered after signing | Signature fails | P0 |
| `WEB-04` | Timestamp too old/future beyond window | Replay rejected per policy | P0 |
| `WEB-05` | Same event replayed within window | No second side-effect execution | P0 |
| `WEB-06` | Provider re-signs delivery with new timestamp, old event ID | Deduplicated as same logical event | P0 |
| `WEB-07` | Two receivers get same event concurrently | Atomic unique constraint protects single processing | P0 |
| `WEB-08` | Valid provider, order belongs to different tenant | Business authorization rejects | P0 |
| `WEB-09` | Inbox commit fails | No fake 2xx ACK returned | P0 |
| `WEB-10` | ACK lost after inbox commit | Retried delivery safely ACKed as duplicate | P0 |
| `WEB-11` | `paid` event arrives after `refunded` | Does not revert state against business state machine | P0 |
| `WEB-12` | Unsupported new event type | Behavior per contract, never dispatched to elevated privileges | P1 |
| `WEB-13` | Secret rotation, old key revoked | Only currently trusted keys accepted | P0 |
| `WEB-14` | Duplicate event ID with different logical payload | Conflict/quarantine, never silently use new version | P1 |
| `WEB-15` | Oversized body, malformed JSON | Rejected early without losing resource control | P1 |

### 12.3. Independent Layers Should Be Tested

A valid signature **does not prove** the event is fresh, authorized to modify the order, or newer than current state. Thus a single case may require:

1. **Cryptographic oracle:** signature matches configured bytes/algorithm/key.
2. **Freshness oracle:** signed timestamp falls within window.
3. **Idempotency oracle:** logical event ID is not processed twice.
4. **Authorization oracle:** verified sender has rights to the order.
5. **Business oracle:** order state transitions validly; no duplicate payment side effects.

Testing only signature PASS while ignoring the remaining oracles **fails the overall webhook contract**.

## 13. Error Behavior Matrix: Classification, Status, Structure, and Handling

### 13.1. Same “Error” Label Cannot Share One Generic Assertion

An API contract must tell consumers **what the error means** and **whether to retry**. Tests must distinguish:

- **Invalid request:** unparseable body, missing field, invalid enum, out-of-range value.
- **Authentication/authorization:** missing token, invalid token, insufficient resource permissions.
- **Business conflict:** state disallows operation, data changed since client read.
- **Rate limit:** caller quota/rate limit.
- **Dependency/server failure:** required source unavailable, gateway timeout, queue full.
- **Unknown outcome:** write request may have committed but response never reached client.

**Never equate HTTP 4xx with “never retry,”** nor treat every 5xx as “safe to retry.” Retrying also depends on method, idempotency, backoff, `Retry-After`, and side effects.

### 13.2. Shared Error Matrix

| Case ID | Controlled Fault Condition | Expected HTTP | Assertions Beyond Status | Level |
| --- | --- | --- | --- | --- |
| `ERR-01` | Malformed JSON | `400` per contract | Machine-readable Problem body, no side effects | P1 |
| `ERR-02` | Required field missing or wrong type | `400`/`422` per policy | Appropriate `code` and field path, no data written | P1 |
| `ERR-03` | Unsupported media type | `415` | No arbitrary parser fallback | P1 |
| `ERR-04` | Missing/invalid credentials | `401` per auth scheme | Appropriate challenge for HTTP auth, no PII | P0 |
| `ERR-05` | Permission denied | `403`/`404` per policy | No out-of-scope data leaked | P0 |
| `ERR-06` | Resource genuinely absent | `404` or empty collection per operation | Not confused with dependency failure | P1 |
| `ERR-07` | State conflict | `409` or domain error per contract | No illegal state change | P1 |
| `ERR-08` | Stale ETag on conditional write | `412` | No lost update | P0 |
| `ERR-09` | Missing mandatory precondition | `428` | No write when policy requires `If-Match` | P1 |
| `ERR-10` | Request exceeds rate limit | `429` per policy | Appropriate retry guidance, execution bounded | P1 |
| `ERR-11` | Service unable to serve | `503` if appropriate | No fabricated business response | P1 |
| `ERR-12` | Gateway receives bad upstream response | `502` when acting as gateway | Not arbitrarily mapped to validation error | P1 |
| `ERR-13` | Gateway waits too long on upstream | `504` when acting as gateway | Do not assume write rolled back | P0 |
| `ERR-14` | Error response contains stack trace/secret | Must never happen | Scan sensitive content/log policy | P0 |
| `ERR-15` | `Retry-After` or `code` changed | Per published contract | Consumer retry/breaker handles properly | P1 |
| `ERR-16` | Dependency fails to return data yet endpoint returns `200 data=[]` | Must catch as violation if collection is mandatory | No fake query success reported | P0 |

### 13.3. Problem Details Validation Example

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path": "/items/0/quantity", "code": "OUT_OF_RANGE"}
  ]
}
```

`code` and `violations` are **extensions designed by the example API**, not mandatory fields of all Problem Details. Tests should confirm the **outer HTTP status** matches `status` in the body, `type/code` match policy, and `path` lets clients pinpoint the failing field.

Avoid asserting the entire `detail` text verbatim when the contract allows localization. Prioritize **promised codes and structure**, checking display text separately if covered by a dedicated contract.

### 13.4. Error Tests Must Prove *No Side Effects*

For invalid requests, also check:

```text
before = getBusinessState(orderScope)
response = POST invalidRequest
after = getBusinessState(orderScope)

assert response matches invalid-request contract
assert after has no unauthorized/new business effect
assert no payment or shipment job created as a consequence
```

An API might return a valid `422` yet have already written partial data before validation finished. When the contract promises atomic operations, that is **a bigger violation than a malformed response body**.

## 14. Security Matrix by Identity, Resource, and Action

### 14.1. Authentication and Authorization Are Two Different Axes

**Authentication** identifies the caller. **Authorization** decides whether the authenticated caller can perform an action on a specific resource. The matrix must separate them:

| Principal | Token | Expected Access to `ORD-5831` |
| --- | --- | --- |
| Owner in `TENANT-A` | Valid, `orders:read` | Readable |
| Staff in `TENANT-A` | Valid, list-only role | Depends on field/resource policy |
| User in `TENANT-B` | Valid, `orders:read` in tenant B | **Must not** read A's order |
| Owner A missing `orders:write` | Valid but insufficient scope | Readable, cannot PATCH |
| Guest | No credentials | Rejected |
| Expired token | Credentials no longer valid | Rejected |
| Secondary service account | Valid, export scope | Only uses granted operation |

A valid token with `orders:read` scope **does not automatically grant read access to every order**. Tests must check object-level authorization and field-level projection by tenant/resource.

### 14.2. Cross-Operation Permission Matrix

| Case ID | Identity/Context | Operation | Expected Security Outcome |
| --- | --- | --- | --- |
| `SEC-01` | No token | GET detail | No private data |
| `SEC-02` | Forged/expired token | POST create | No order created |
| `SEC-03` | Token A views order B | GET detail | Order B not disclosed |
| `SEC-04` | Token A edits order B | PATCH | No write performed |
| `SEC-05` | Token A lists orders | GET list | Only A's records, including count/facets |
| `SEC-06` | Token B uses cursor A | GET list | No records from A |
| `SEC-07` | Token B guesses operation ID A | GET operation | Job/URL A not disclosed |
| `SEC-08` | Token A loses permission after cache warmed | GET detail | No privilege escalation via cache hit |
| `SEC-09` | Client sends admin-only field in PATCH | PATCH | Cannot self-grant elevated update |
| `SEC-10` | Webhook sender validly signed but out-of-scope order | Webhook | Order not updated |
| `SEC-11` | Error message for unauthorized resource | Any | No tenant/PII leaked outside policy |
| `SEC-12` | Export file response | GET result | File contains no forbidden fields |

**Do not test only HTTP `403`.** For `SEC-05`, a server might return `200` with `totalCount` counting another tenant's orders; that is still a data leak.

### 14.3. Additional Input and Abuse Protection Tests

Untrusted inputs must be validated and safely passed to queries/stores. Examples:

- Filters containing special characters must not alter database query semantics beyond contract.
- Sort fields outside the allowlist must be rejected.
- Large bodies/deep JSON must not exhaust RAM or connection pools.
- Server-fetched URLs (if the API offers that feature) must follow SSRF protection policies.
- Webhook signatures must never be trusted based on an arbitrary key ID header.
- Tokens or API secrets must never appear in public error responses/traces.

The abuse matrix need not contain detailed exploit payloads; what matters is verifying **control paths and safe rejection postconditions**.

## 15. Reliability Matrix: Timeouts, Retries, Fallbacks, and Uncertain Data

### 15.1. Reliability Tests Must Specify Exact Failure Points

Do not write a vague case like “dependency down.” For POST, timeouts at different cutoff points cause different consequences:

1. **Before the write command is sent:** likely no side effect yet.
2. **After sending but before knowing the outcome:** outcome may be uncertain.
3. **After DB commit but before returning HTTP:** client loses response even though side effect exists.
4. **After returning ACK but before worker finishes:** outcome remains pending.

To test idempotency/consistency, simulate these distinct points rather than merely shutting down the entire server.

### 15.2. Failure Injection Matrix

| Case ID | Failure Point | Contract Expectation | Oracle | Level |
| --- | --- | --- | --- | --- |
| `REL-01` | Orders DB unavailable before GET | Never fabricate an order | HTTP + DB/response validation | P0 |
| `REL-02` | Inventory timeout during order creation | Do not assume in-stock or out-of-stock | Business invariant | P0 |
| `REL-03` | DB commits order then HTTP response lost | Retry creates no second order | DB unique + outbox | P0 |
| `REL-04` | Export queue has not committed | Never return `202` | Inbox/queue state | P0 |
| `REL-05` | Export worker crashes after creating file | Retry/recovery causes no data-leaking file or double off-policy effects | Worker/job state | P0 |
| `REL-06` | Webhook ACKed before worker processes | Durable record and recovery exist | Inbox/outbox | P0 |
| `REL-07` | Dependency slow near deadline | Does not wait indefinitely or violate contract deadline | Timing + traces | P1 |
| `REL-08` | Rate limit 429 under load | Retry/backoff per guidance, no load amplification | Load metrics | P1 |
| `REL-09` | Circuit breaker open | Error/fallback response fits use case | Error + data freshness | P1 |
| `REL-10` | Only expired cache available | Do not serve stale as current data | `asOf`/availability | P0 |
| `REL-11` | Multiple concurrent retrying requests | Bounded concurrency/queue | Resource metrics + business state | P1 |
| `REL-12` | Consumer disconnects after receiving partial response bytes | Do not infer data/commit from incomplete response | Client recovery path | P1 |

### 15.3. Never Replace UNKNOWN with “Clean-Looking” Data

A common bug:

```json
{"availableStock":0,"paymentCompleted":false}
```

If the API cannot look up inventory/payment due to a dependency failure, `0` or `false` can be mistaken by consumers as **verified fact**. The matrix must distinguish:

- Data genuinely equal to 0/false.
- Value not yet present.
- Unable to fetch data.
- Stale cached version with `asOf`.
- Unknown write operation outcome.

On operations requiring fresh data, tests must expect **an error or unverified status per contract**, never fabricated answers.

### 15.4. Controlling Retry Counts and Write Safety

A client test can verify:

```text
Given POST attempt timed out after server committed
When client retries with same Idempotency-Key and same payload
Then no second business operation is created
And client can reconcile the original outcome
And retry budget/backoff policy is not exceeded
```

Do not allow clients to **retry infinitely** merely because the server supports idempotency. Contracts have scope, TTL, load limits, and cases where providers/downstreams may lack idempotency.

## 16. HTTP Cache, Freshness, and Compatibility Matrix

### 16.1. Cacheable Responses Are Also Part of the Contract

For private order GETs, the example defines:

```http
Cache-Control: private, no-store
```

Tests must verify:

- Header is emitted across all relevant response branches, not just 200 happy path.
- Shared proxies/CDNs never serve tenant A's private representation to B.
- Conditional GETs never bypass authorization checks.
- A `304` does not let a client reuse content after permissions are revoked against policy.
- When ETags vary by representation, the server does not confuse new/old versions.

### 16.2. Cache and Timing Matrix

| Case ID | Scenario | Assertion | Level |
| --- | --- | --- | --- |
| `CACHE-01` | Response contains personal data | Cacheability follows privacy contract | P0 |
| `CACHE-02` | Request B goes through shared cache after request A | Does not return A's data | P0 |
| `CACHE-03` | `If-None-Match` matches selected representation | `304`/headers valid per HTTP | P1 |
| `CACHE-04` | Stale ETag when order updated | `200` new body and validator | P1 |
| `CACHE-05` | Redis cache stale while GET needs fresh | Does not serve stale outside policy | P1 |
| `CACHE-06` | TTL changed in release candidate | Does not break freshness commitment | P1 |
| `CACHE-07` | Cache invalidation arrives late | Latency observable, no false consistency promised | P1 |
| `CACHE-08` | Different query/locale/currency/tenant hits same cache key | Test catches wrong variant | P0 |
| `CACHE-09` | 500 simultaneous cache misses | Coalescing/limits protect origin | P1 |
| `CACHE-10` | Origin fails and stale fallback enabled | Stale used only where and as long as permitted | P1 |

### 16.3. Freshness Testing Is More Than Reading Headers

`Age: 0` may be a response freshly generated from a **lagging database replica**. If a contract requires “source data observed within 5 minutes,” tests need **business `asOf`/version** and the real data source, not just HTTP response age.

Tests must also distinguish **GET for display** from **transaction checkpoints**. Inventory cache may speed up UI responses, yet must never replace atomic stock reservation at the authoritative source.

## 17. Version Compatibility and Consumer-Driven Contract Matrix

### 17.1. Which Tests Protect Old Consumers?

A provider adds an optional response field or a new enum. Schema validation on the new provider can PASS while an old SDK fails deserializing. Run **old consumers against the candidate provider**:

| Version Pair | Objective |
| --- | --- |
| Old Client + Old Provider | Baseline/control |
| Old Client + New Provider | Most critical backward compatibility |
| New Client + Old Provider | If distributed rollout permits this combination |
| New Client + New Provider | Target behavior |
| New Webhook Sender + Old Receiver | Event/schema/signature evolution |
| Old Webhook Sender + New Receiver | Receiver compatible with still-valid deliveries |

Combinations impossible in the architecture need not be supported, provided the rollout **proves they cannot occur** or uses proper version negotiation/routing.

### 17.2. Common Changes Matrix

| Case ID | Candidate Change | Consumer Assertion | Level |
| --- | --- | --- | --- |
| `COMP-01` | Add optional response field | Old client still parses/understands properly | P1 |
| `COMP-02` | Add enum `RETURNED` | Old client does not misclassify as `DELIVERED` | P0 |
| `COMP-03` | Remove `estimatedDeliveryAt` field | Tests for consumers needing the field report breaking | P1 |
| `COMP-04` | Change `201` to `202` | Old client does not assume resource already exists | P0 |
| `COMP-05` | Add required request field | Old requests have migration or old version supported | P1 |
| `COMP-06` | Change `422` status to `400` | SDK error handling verified | P1 |
| `COMP-07` | Lower page limit | Client does not miss records while paginating | P1 |
| `COMP-08` | Change OAuth scopes | Existing clients stay valid per plan/permission policy | P0 |
| `COMP-09` | Change webhook signature algorithm | Receiver handles version/rotation properly | P0 |
| `COMP-10` | Change retry/idempotency TTL | No duplicates from old client retries | P0 |
| `COMP-11` | Change monetary unit without changing schema | Semantic test catches mismatch | P0 |
| `COMP-12` | Increase shared-cache lifetime | Does not weaken promised security/freshness | P0 |

**Static spec diff** can catch removed fields, changed requiredness, and changed enums, yet may miss **monetary meaning, timeouts, retry behavior, data provenance, or privacy leaks**. The matrix requires behavioral and real-world consumer cases.

### 17.3. Consumer-Driven Contracts Are Not End-to-End Tests

A consumer contract test typically says: “Given this request/condition, the consumer needs the provider to return these fields/statuses/semantics.” The provider runs the registered consumers' contract suite.

However:

- A mock provider might satisfy the contract while production runtime fails.
- Consumer tests protect only **declared expectations**; missing expectations for authorization or idempotency leave them unprotected.
- Not every consumer publishes contracts; the provider needs a general baseline test suite.
- Authorization rules and transactions generally require integration/security tests alongside consumer contracts.

**Consumer-driven contract testing complements—never replaces—provider testing, integration testing, or operational checks.**

## 18. Creating Reproducible Fixtures, Boundary Data, and Test Environments

### 18.1. A Test Must Know Before and After States

Many matrix cases mention `ORD-5831`. If parallel tests modify that same ID, they can interfere and create unreproducible failures. Controlled fixture generation is needed:

- Independent **Tenant A/B**, with valid test identities and scoped tokens.
- **Orders in DRAFT/CONFIRMED/CANCELLED**, with known versions and ETags.
- **Products with deterministic prices and stock**, plus records in another tenant.
- **Export operations** in PENDING/RUNNING/SUCCEEDED/FAILED.
- **Webhooks already in inbox** and unseen event ID cases.
- **Dependency fault switches** to trigger timeouts, commit-then-lost-response, and full queues.
- **Test clock** for TTLs, deadlines, signature timestamps, and retention.

If a test must read real production data, it is no longer an independent fixture; separately managed environments, identities, and sensitive-data controls are needed. Never copy real PII into logs or test snapshots.

### 18.2. YAML Fixture Description Example

```yaml
fixtureId: orders-contract-v1
tenants:
  - id: TENANT-A
    users:
      - id: USER-A
        scopes: [orders:read, orders:create, orders:write]
  - id: TENANT-B
    users:
      - id: USER-B
        scopes: [orders:read]
orders:
  - id: ORD-5831
    tenantId: TENANT-A
    status: CONFIRMED
    version: 7
    currency: VND
    totalAmountMinor: 850000
  - id: ORD-5832
    tenantId: TENANT-B
    status: DRAFT
    version: 2
clock:
  now: "2026-11-27T09:00:00Z"
```

This fixture is **merely an example**; it does not mint valid tokens or provision a real database. Test systems must provision test credentials securely, isolate environments, and never commit secrets into repositories.

### 18.3. Clocks and Timing

Tests relying on TTL/timestamps often flake when depending on wall-clock time and `sleep(300s)`. Use a **controllable clock** at the application layer when contracts permit, or run tests with fixed timestamps against fake providers/queues.

However:

- Unit tests with a fake clock **do not prove** a real CDN honors freshness fully.
- Deadlines/latency must be checked at the right layer, such as integration/load tests.
- Separate the **domain clock** from broker/CDN/OS clocks; do not assume all of them can be mocked.
- When testing webhook timestamps, compute the MAC over **the fixture timestamp being verified**, not a placeholder signature.

### 18.4. Isolation During Parallel Execution

Each run should use:

```text
testRunId = unique identifier generated by runner
tenantFixture = isolated tenant for this run
orderFixture = unique order ID or scoped namespace
idempotencyKey = unique per scenario, reused only within retry test
cleanup = remove/expire test resources by documented safe workflow
```

If two independent tests share the same idempotency key, one test may receive a replayed response from the other, invalidating results. **Isolation is part of oracle quality**, not an afterthought.

### 18.5. Cleanup Must Not Hide Failures

A test that creates an order and deletes it immediately might mask creating two orders if cleanup deletes both. Assert record counts, outbox entries, and payment/notification side effects **before cleanup**. For irreversible side effects, use sandbox providers or controlled stubs while still testing contracts across integration boundaries.

## 19. Turning a Matrix Row into an Automated Test

### 19.1. Gherkin: Behavior from the Consumer's Perspective

```gherkin
Feature: Orders API honors its consumer commitments

  Scenario: Read a valid order in the right tenant
    Given tenant TENANT-A has order ORD-5831 at version v7
    And caller belongs to TENANT-A with scope orders:read
    When caller sends GET /v1/orders/ORD-5831
    Then HTTP status equals 200
    And response.id equals ORD-5831
    And response.totalAmountMinor is a non-negative integer
    And response contains no fields outside caller permissions

  Scenario: Cannot read another tenant's data
    Given ORD-5831 belongs to TENANT-A
    And caller belongs to TENANT-B
    When caller sends GET /v1/orders/ORD-5831
    Then server denies per published existence-hiding policy
    And no TENANT-A data appears in the response

  Scenario: Retry order creation after lost response
    Given a POST create order with Idempotency-Key K has committed
    And the first HTTP response did not reach the client
    When client retries POST with same body and same key K
    Then response reflects the same intent outcome per contract
    And database contains exactly one logical order for that intent
    And no second unauthorized side effect occurs

  Scenario: PATCH with stale ETag does not overwrite new data
    Given order ORD-5831 changed from version v7 to v8
    When caller sends PATCH with If-Match v7
    Then HTTP status equals 412
    And order remains at version v8

  Scenario: Export queue unable to commit must not report 202
    Given durable queue and inbox cannot commit
    When caller sends POST /v1/exports with valid request
    Then API does not return 202 Accepted
    And no operation is reported accepted yet lost from the system

  Scenario: Duplicate webhook delivery does not reprocess business logic
    Given event evt-pay-0031 has been verified and recorded in inbox
    When provider resends a validly signed delivery of the same event
    Then receiver recognizes the logical event was already accepted
    And does not re-execute payment side effects
```

`Given`/`When`/`Then` lines only become automated tests when wired to a runner and real setup/verification steps. Never mark PASS merely because a scenario was written.

### 19.2. Schema-Level Contract Tests

An order response can be constrained by an illustrative JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "status", "currency", "totalAmountMinor", "items"],
  "properties": {
    "id": {"type": "string", "minLength": 1},
    "status": {
      "type": "string",
      "enum": ["DRAFT", "CONFIRMED", "CANCELLED"]
    },
    "currency": {"const": "VND"},
    "totalAmountMinor": {"type": "integer", "minimum": 0},
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPriceMinor"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1},
          "unitPriceMinor": {"type": "integer", "minimum": 0}
        }
      }
    }
  }
}
```

This schema applies only to **fixtures using VND and the declared statuses**; APIs supporting more currencies/statuses must extend it accordingly. Furthermore, the schema does not prove:

- `totalAmountMinor` was calculated with real pricing/tax/discount formulas.
- Caller is authorized to read the order.
- A `200` response carries appropriate caching headers.
- Data is fresh enough to finalize a transaction.
- Two POSTs do not create duplicates.

**Schema validation is one oracle layer, not the entire contract test.**

### 19.3. Machine-Readable Test Case Specification Example

A matrix management system might store (illustrative format):

```yaml
id: ORD-CREATE-007
operation: "POST /v1/orders"
contractRef: "ORD-CREATE-IDEMP-01"
priority: P0
preconditions:
  - "TENANT-A authenticated with orders:create"
  - "First request committed, first HTTP response lost"
actions:
  - "Retry identical body with identical Idempotency-Key"
assertions:
  http:
    - "Result follows replay semantics defined in contract"
  state:
    - "Exactly one logical order exists for the intent"
    - "No duplicate downstream side effect"
evidence:
  - "CI test run ID"
  - "DB state / outbox assertions"
owner: "Orders API team"
```

This is a **test description template**, not the default config of a specific framework. Phrases like “exactly one” must map to code assertions and observable data sources.

### 19.4. When to Simulate, When to Use Real Services?

| Test Type | Proves Well | Does Not Automatically Prove |
| --- | --- | --- |
| Unit tests | Validation, state machine, error code mapping | Real DB transactions or network |
| Schema/contract tests | Request/response shapes and declared rules | Business correctness, runtime auth, durability |
| Provider contract tests | Implementation satisfies consumer expectations | Production consumers definitely bug-free |
| Integration tests | Real gateway/service/DB/queue interact | All large-scale network/consumer behavior |
| End-to-end workflow | Create → process → read state across system | All edge cases and races unless designed |
| Load/fault tests | Capacity, tail latency, failure behavior | Unasserted business invariants |
| Security tests | Auth, isolation, abuse paths on test data | Absence of all possible vulnerabilities |

Not every case belongs in end-to-end tests. Many schema and state transition conditions belong in unit/contract layers, while races, durability, and tenant leakage require integration or trustworthy equivalents.

## 20. Tracing from Contract Requirements to Evidence

### 20.1. Traceability Matrix Prevents “Having Tests Without Knowing What They Protect”

| Requirement ID | Commitment | Operation | Case ID | Test Layer | Evidence |
| --- | --- | --- | --- | --- | --- |
| `REQ-ORD-READ-01` | Read only orders in scope | OP-01 | `GET-05`, `GET-06`, `SEC-03` | Integration/security | CI artifact |
| `REQ-ORD-CREATE-01` | Proper `201` and Location | OP-02 | `POST-01`, `POST-19` | Provider/integration | CI artifact |
| `REQ-ORD-IDEMP-01` | Retry creates no duplicate order | OP-02 | `POST-11`–`POST-14` | Integration/fault | CI artifact |
| `REQ-ORD-PATCH-01` | Conditional write prevents lost update | OP-03 | `PATCH-02`–`PATCH-05` | Concurrency integration | CI artifact |
| `REQ-LIST-CURSOR-01` | Cursor respects filter/sort/scope | OP-04 | `LIST-08`–`LIST-13` | Integration | CI artifact |
| `REQ-EXP-DURABLE-01` | `202` only after durable accept | OP-05 | `ASYNC-01`–`ASYNC-03` | Queue/DB integration | CI artifact |
| `REQ-WEB-VERIFY-01` | Sender/timestamp/replay protected | EV-01 | `WEB-01`–`WEB-10` | Security/integration | CI artifact |
| `REQ-ERR-01` | Error codes are unambiguous | Shared | `ERR-01`–`ERR-16` | Contract/provider | CI artifact |

“CI artifact” here is just a placeholder for where evidence lives; in real use, record the **run ID, build/commit, and contract revision** for reviewer verification.

### 20.2. Two-Way Verification Needed

**From requirement → test:** Which tests cover each critical promise? If none, where is the coverage gap?

**From test → requirement:** Which promise does this test protect? If none, it may be implementation-specific or an uncontracted expectation requiring review on whether to keep it.

For example, a test asserting exact JSON field order when the API only promises collection item order can turn CI red on a harmless serializer refactor. This is an **out-of-contract assertion**, causing false alarms and unnecessary release blocks.

### 20.3. Measure Coverage by Commitments, Not Raw Test Counts

Useful metrics:

- **Operation coverage:** operations with at least one scenario vs. total operations.
- **Behavior coverage:** ratio of promised conditions/behaviors having cases.
- **Critical promise coverage:** do all P0 commitments have tests at strong enough layers?
- **Boundary coverage:** min/max, null/missing, invalid values, state transitions.
- **Consumer version coverage:** have supported client versions run against the candidate?
- **Failure mode coverage:** timeouts before/after commit, retries, queue crashes, stale caches.
- **Evidence freshness:** were tests run against the **current candidate build**?

Suppose there are 10 operations and each has one happy-path test: operation coverage is 100%, yet **behavior coverage may be very low**. Do not use that 100% metric to declare “the API is fully tested.”

### 20.4. Weighted Coverage Suggestion

An internal prioritization model can assign:

```text
P0 promise weight = 5
P1 promise weight = 3
P2 promise weight = 1

weightedCoverage =
    sum(weight of promises with verified adequate tests)
    /
    sum(weight of all in-scope promises)
```

This is solely a **risk-management aid**; there is no universal 5/3/1 rule. More important than any number: **never let an unproven P0 be offset by hundreds of passing P2s**. For security, financial loss, and data integrity, use separate **hard gates**.

## 21. Using the Matrix to Evaluate Release Candidates and Manage Change

### 21.1. Whenever the Contract Changes, Know Which Rows Are Impacted

Suppose the provider proposes:

| Change | Matrix Sections to Rerun | Reason |
| --- | --- | --- |
| Add order status `RETURNED` | `GET-01`, `COMP-02`, SDK tests, filter/list cases | New enum, state machine, consumer parsing |
| Change `201` to `202` | `POST-01`, `POST-19`, `ASYNC-*`, `COMP-04` | Changed success semantics/durability |
| Increase shared-cache TTL | `CACHE-*`, `SEC-08`, `COMP-12` | Freshness/privacy behavior |
| Change webhook HMAC signing input | `WEB-01`–`WEB-05`, `COMP-09` | Receiver compatibility/replay |
| Add required field | `POST-02`/`POST-06`, `COMP-05`, old-client tests | Old requests may be rejected |
| Change max page limit | `LIST-05`, `LIST-14`, `COMP-07` | Clients may miss records |

Do not run only tests flagged by a diff tool: an undeclared semantic change can affect other areas. Inspect the **operation → behavior → consumer dependency graph** and run essential regression suites.

### 21.2. Release Gate

An appropriate workflow:

```mermaid
flowchart TD
    A["Change proposal + baseline contract"] --> B["Map to operations and promises"]
    B --> C["Update/extend test matrix"]
    C --> D["Run static/schema/consumer tests"]
    D --> E["Run integration/security/fault tests"]
    E --> F{"Critical promises verified?"}
    F -->|"No"| X["NO-GO / fix / migration plan"]
    F -->|"Yes"| G["Review evidence + rollout criteria"]
    G --> H["Canary with behavior metrics"]
    H --> I{"Regression or contract violation?"}
    I -->|"Yes"| J["Stop rollout, recover and reconcile"]
    I -->|"No"| K["Expand rollout and monitor"]
```

`NO-GO` is the proper outcome when a critical commitment lacks evidence, regardless of how many tests passed.

### 21.3. Test Row Status Model

| Status | Meaning |
| --- | --- |
| **PASS** | Verifiable result on the candidate and appropriate environment |
| **FAIL** | Evidence of violation |
| **PENDING** | No result yet or missing oracle/fixture |
| **BLOCKED** | Test did not run due to dependency/environment; never count as PASS |
| **N/A** | Not applicable, with accepted justification |

A test marked `BLOCKED` due to a broken payment sandbox **does not prove** the provider is right. If it is P0, obtain an environment/alternative evidence providing equivalent assurance before approval.

### 21.4. Preventing Flaky Tests and False Positives

Common sources of flakiness:

- Shared mutable fixtures across parallel tests.
- Dependence on execution order or uncontrolled real-time clocks.
- Asserting uncontracted response text.
- Fixed `sleep` pauses waiting for workers to finish.
- Unstable provider sandboxes or shifting rate limits.
- Inspecting DB before transactions/outbox complete.
- Retry tests failing to preserve idempotency keys.

Mitigations:

1. Isolate test data and use fake clocks where possible.
2. Poll on **state conditions within a finite deadline**, never blind sleep.
3. Separate environment/framework failures from provider bugs.
4. Record request IDs, builds/versions, fixtures, and source states in protected artifacts.
5. Do not auto-retry FAILing tests until green and erase traces; determine whether the cause is a real race or environment issue.

A high-quality matrix must be **repeatable, investigable, and free from freezing out-of-contract implementation details**.

## 22. Exercise: Building a Matrix for a Delivery Slots API

Suppose you are testing the contract for a delivery slot reservation API between a marketplace and a carrier. The hypothetical API has three operations:

```http
GET /v1/delivery-slots?postalCode=700000&date=2026-11-28 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
POST /v1/slot-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: reserve-ORD-5831
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "slotId": "SLOT-17"
}
```

```http
DELETE /v1/slot-reservations/RES-9027 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

### 22.1. Hypothetical Commitments

1. GET returns **the list of slots permitted for display**, optionally using UI caching up to 30 seconds with `asOf`.
2. Empty list only when **lookup succeeds and genuinely has no slots**; source errors must return a transient error.
3. A slot can fill up after GET; **GET does not hold capacity**.
4. POST reserve requires a token belonging to the order's tenant and an `Idempotency-Key`.
5. Slot reservation must be **atomic at the authoritative source** so capacity is never overbooked.
6. Retrying with the same key/body within the committed window does not create a second reservation.
7. If a request commits but the response is lost, clients have a lookup/reconciliation path.
8. DELETE cancels a reservation when permitted; contract specifies behavior if already cancelled or already used to schedule delivery.
9. Cannot cancel reservations belonging to another tenant.
10. Slot capacity changes may make UI cache stale, yet **must never** cause POST to skip checks at the authoritative source.

### 22.2. Learner Requirements

Build a matrix of at least **18 cases**, covering:

- 3 happy paths corresponding to GET, POST, and DELETE.
- 3 validation/boundary cases.
- 3 authentication/authorization and cross-tenant cases.
- 3 retry/idempotency/concurrency cases.
- 2 cache freshness or negative response cases.
- 2 dependency failure/timeout cases.
- 2 resource state cases (already cancelled, slot full, or invalid order).

Each row needs **Case ID, operation, preconditions, input, expected HTTP, expected business state, oracle, priority**. Pick at least **4 P0 cases** that could cause overbooking, duplicates, or data leaks.

Then:

1. Write a Gherkin scenario for **two concurrent reserve requests when remaining capacity is 1**.
2. Write a retry test for **commit followed by lost HTTP response**.
3. Write a test distinguishing **GET genuinely finding no slots** from **upstream timeout**.
4. Design a fixture with tenants A/B, a slot with 1 remaining spot, and an already-cancelled reservation.
5. State what is checked by schema tests versus what requires integration/failure injection.
6. Determine **GO/NO-GO** if all GET tests are green while the reservation concurrency test remains PENDING.

### 22.3. Abbreviated Reference Matrix

| ID | Operation | Scenario | Key Expectation | Oracle | Level |
| --- | --- | --- | --- | --- | --- |
| `SLOT-GET-01` | GET slots | Valid slots exist | `200`, matching filter/scope | Response + source data | P1 |
| `SLOT-GET-02` | GET slots | Truly no slots | `200`, `data=[]` | Source fixture | P1 |
| `SLOT-GET-03` | GET slots | Upstream timeout | Transient error, no fake `[]` | Fault injection | P1 |
| `SLOT-GET-04` | GET slots | 45s cache exceeds 30s max | Not served as fresh data | Test clock + `asOf` | P1 |
| `SLOT-POST-01` | POST reserve | Slot available, valid | Creates one reservation | DB capacity + order state | P0 |
| `SLOT-POST-02` | POST reserve | Slot fills just before commit | No overbooking | Atomic DB invariant | P0 |
| `SLOT-POST-03` | POST reserve | Two concurrent distinct intents, capacity=1 | At most one reservation succeeds | Concurrent DB test | P0 |
| `SLOT-POST-04` | POST reserve | Retry same key after commit | Does not create second reservation | DB + idempotency store | P0 |
| `SLOT-POST-05` | POST reserve | Order of another tenant | Rejected, no slot reserved | Security assertion | P0 |
| `SLOT-POST-06` | POST reserve | Same idempotency key, different payload | Conflict per policy | Idempotency store + DB | P0 |
| `SLOT-POST-07` | POST reserve | No token | Auth error, nothing written | HTTP + DB | P0 |
| `SLOT-DEL-01` | DELETE reservation | Reservation exists, owner authorized | Cancelled per contract, capacity restored properly | DB transaction | P0 |
| `SLOT-DEL-02` | DELETE reservation | Already cancelled earlier | Returns per repeated DELETE contract | State unchanged erroneously | P1 |
| `SLOT-DEL-03` | DELETE reservation | Reservation of another tenant | Rejected, not cancelled | Auth/DB assertion | P0 |

These are only **14 starter cases**; learners must add at least 4 cases for validation, state, timeout, or dependencies to meet the required count. Do not copy directly and consider it done: complete the **specific preconditions/expected HTTP** per the assumed contract and build matching fixtures/automation.

### 22.4. Gherkin Hint for Concurrency

```gherkin
Feature: Never overbook delivery slot capacity

  Scenario: Two reserve intents compete for the last spot
    Given slot SLOT-17 has exact capacity 1
    And two valid orders belonging to authorized principals
    And the two requests use different idempotency keys
    When two POST /v1/slot-reservations requests are sent concurrently
    Then at most one reservation succeeds
    And final capacity is non-negative
    And the other request receives an out-of-capacity/conflict outcome per contract
    And two downstream reservation side effects do not occur
```

The scenario must run with a **real contention point** or a deterministic test synchronization mechanism. Two sequential requests may PASS without ever exercising the race.

### 22.5. Evaluating GO/NO-GO

If GET tests are all green while `SLOT-POST-03` (no overbooking under concurrency) is PENDING, there is **insufficient evidence** that a P0 business invariant is protected. For a release changing reservation logic, the proper decision is **NO-GO or excluding the POST change from the release** until that case is verified. Never use a high count of passing GET tests to offset an unverified reservation invariant.

## 23. Common Mistakes When Building a Test Matrix

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only one happy path per endpoint | Misses errors/boundaries/permissions/retries | Build behavior groups per operation |
| Asserting only HTTP status | Misses wrong data and duplicate side effects | Verify body, headers, state, and business oracle |
| Validating only JSON Schema | Schema passes while amount, tenant, state are wrong | Add semantic/business/security assertions |
| Writing “dependency down” without failure point | Fails to distinguish commit followed by lost response | Fault injection at critical points |
| Treating `GET 404` like “database down” | Consumer misinterprets non-existence | Separate not-found from temporary unavailable |
| Testing only valid tokens | Leaks objects across tenants | Object/field-level authorization matrix |
| Skipping POST retries | Creates duplicate payments/orders | Idempotency + unknown outcome tests |
| Testing only sequential PATCH | Misses lost-update races | Concurrent writes with ETag/version assertions |
| Pagination test reads only page 1 | Misses gaps/duplicates across sort/filter/cursor | Multi-page, ties, cursor expiry, mutations |
| Hard JSON snapshots for every field | Tests break on unpromised metadata | Assert contracted fields/semantics |
| Sharing mutable data across suites | Flaky, order-dependent | Isolated fixtures, unique IDs, cleanup after assertions |
| Long `sleep` waiting for async | Slow and flaky | Condition polling within deadline, test clock when suitable |
| Mocking queue and claiming durable accept | Does not prove queue/DB commit | Integration tests with storage/broker behavior |
| Checking only webhook signature | Replay, cross-tenant, ordering still broken | Dedup/authorization/business state tests |
| Treating all PASS tests equally | Untested P0 masked by P2s | Hard gates by consequence severity |
| Counting test cases instead of behavior coverage | “100 tests” missing core promises | Traceability requirement → operation → case |
| Treating BLOCKED as PASS | Releasing without evidence | Explicit BLOCKED/PENDING statuses and release policy |
| Using real production products as fixtures | Permission/PII and side-effect risks | Sandbox/isolated data, test credentials |
| Testing new provider only with new SDK | Old clients break after rollout | Consumer version matrix |
| Testing internal implementation too tightly | Harmless refactors turn CI red | Contract-bound oracles, independent of private state |

## 24. One-Page Checklist Before Finalizing the Matrix

### 24.1. Have Enough Promises Been Extracted?

1. Are all supported **operations and events** in the inventory?
2. Are both **syntax and semantics** of requests, responses, errors, and side effects recorded?
3. Are auth, tenant, resource, and field-level permission conditions stated?
4. Are statuses/headers like `201`, `202`, `304`, `Location`, `ETag`, `Retry-After` identified if promised?
5. Are idempotency, concurrency, retry/timeout, and unknown-outcome policies included?
6. Are filter/sort/pagination/cursor semantics, cache/freshness, and async/webhooks covered?
7. Are baseline contract guarantees distinguished from unpromised incidental behavior?

### 24.2. Is Every Row Executable and Verifiable?

8. Does it have a **Case ID**, operation, and requirement reference?
9. Do preconditions include state, tenant/role, dependencies, and time when needed?
10. Are inputs/actions reproducible?
11. Are expected **HTTP status, headers, and response body** exact per contract?
12. Is there a **business state oracle** for every write operation and side-effecting error?
13. Are permission/privacy assertions included on sensitive data paths?
14. Are boundary, malformed, missing/null, wrong-type, and invalid-enum tests included?
15. Are concurrency, duplicate delivery, and retry-after-lost-response tests included when repeatable?
16. Is it specified which tests must use integration/real dependencies instead of mocks?
17. Are fixtures/test clocks/cleanup isolated enough to run in parallel?

### 24.3. Is the Matrix Ready as a Release Gate?

18. Does every P0 commitment have adequate tests and **PASS evidence on the candidate**?
19. Are new contract changes mapped to affected cases and consumers?
20. Are old-client/new-provider, mixed versions, and webhook compatibility tested if rollout permits?
21. Is behavior coverage measured by **promises**, not just operation counts?
22. Do FAIL, BLOCKED, PENDING, or N/A cases have clear reasons/owners?
23. Are CI artifact links, build/contract revision, and accountable owners recorded?
24. Are fault injection/canary/rollback/reconciliation covered for data risks?
25. If critical evidence is missing, can the release decision be **NO-GO** instead of greenwashing counts?

## 25. Summary

A **test matrix by operation and committed behavior** verifies API contracts at the level of **what consumers observe and are entitled to trust**, rather than mere route counts or JSON shapes. Every operation must be broken down into verifiable promises covering **request/response, HTTP status, schema, data, permissions, consistency, errors, retries, timing, performance, and compatibility**.

For a matrix to truly protect integration systems, each row needs **deterministic preconditions, actions, expected HTTP, expected business state, an oracle, priority, and evidence**. Cases involving lost responses after commit, races between two writers, cross-tenant access, webhook replays, or uncommitted queues show why **happy-path tests and schema validation are necessary but insufficient**.

Finally, **traceability from requirement → operation → case → CI evidence** helps teams spot unprotected promises as APIs evolve. Combining the matrix with consumer tests, integration tests, fault injection, and risk-based release gates enables evolving APIs **without silently breaking communication contracts, corrupting data, or disrupting integrators' business decisions**.

# Designing Valid Test Data and Request Sequences for REST APIs

A DAST scan can send thousands of HTTP requests and still **fail to test the real behavior of an API** if requests lack a token, use nonexistent IDs, send an invalid schema, or perform operations before the resource reaches the required state. For example, calling `POST /api/orders/{id}/submit` when the order has not yet been created or has no items only returns `404/409` errors; the scanner never passes through the valid order-handling branch, so a deeper vulnerable path may be missed. Conversely, a valid request sequence can carry data through the exact controllers, services, repositories, and authorization checks that **Semgrep/CodeQL** highlighted in the source code.

In the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson focuses on **designing test data and stateful request sequences for REST APIs**: defining the contract, building fixtures, managing identities, chaining IDs across steps, evaluating preconditions/postconditions, creating controlled negative cases, and feeding results into **OWASP ZAP** as well as **CI/CD**.

**After this lesson, you can:**

- Read a REST contract and identify resources, HTTP methods, request bodies, authentication, responses, and business states.
- Build **qualified, synthetic, reproducible** fixtures, separating roles, owners, tenants, states, and dependent resources.
- Design **valid request sequences** from create → read → update → state transition → cancel/cleanup, using the actual IDs and ETags received.
- Write controlled **ALLOW/DENY** cases, distinguishing security defects from precondition, schema, and environment errors.
- Verify consistency between HTTP responses and data/side effects, including async jobs, idempotency, and concurrency when relevant.
- Use ZAP to explore/test authenticated APIs and use Semgrep/CodeQL to prioritize code paths to verify.
- Measure coverage by **operation, state, identity, and permission boundaries**, not merely by URL/request count.

> **Safety boundary:** Only run resource creation/modification/cancellation sequences in **isolated staging** with synthetic data, authorized accounts, a reset policy, and a request budget. Example requests represent the contract of a **hypothetical service**, not an invitation to run against real systems. Do not send payment transactions, emails, webhooks, or modify production data just to increase DAST coverage.

## 1. What Does “Valid Request” Mean in Security Testing?

A request is considered **scenario-valid** when it simultaneously satisfies the conditions required to pass through the intended functionality:

1. **Correct route, method, and API version:** for example `POST /api/orders`, not mistakenly calling `GET` or a route from an older release.
2. **Correct syntax and schema:** `Content-Type`, JSON fields, data types, enum values, ID format, length, and data constraints.
3. **Correct authentication:** valid token/cookie, correct audience/scope, and CSRF token if required by the flow.
4. **Correct authorization for ALLOW cases:** the caller has the permitted role, tenant, owner, or relationship.
5. **Sufficient dependent resources:** SKU exists, order has items, user is activated, or job has completed per the contract.
6. **Valid business state:** a canceled order cannot be submitted, unless a specific policy allows it.
7. **Valid concurrency and version conditions:** ETag/`If-Match`/version or idempotency key when required by the API.
8. **Correct environment and feature flags:** the feature is enabled in the artifact under test.

The word “valid” here **does not mean every request must be ALLOWED**. A **negative authorization test** can be a request that is completely valid in schema, resource, and state, yet **sent using an identity without sufficient permissions**. In that case, the expected result is DENY; this is an essential authorization verification.

### Syntactically Valid vs. Statefully Valid

```http
POST /api/orders/ord-test-101/submit HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_TEST_TOKEN
Content-Type: application/json
Idempotency-Key: test-submit-101

{}
```

A request may have valid JSON and headers and still receive `409 Conflict` because the order is in the `CANCELED` state, or `404` because the ID does not exist. If the tester expected that to be a successful submit case, this outcome only indicates **incorrect setup**, not enough to infer that business controls are secure.

### From Single Requests to Stateful Sequences

```mermaid
flowchart TD
    A["Test accounts + valid fixtures"] --> B["POST /orders: create DRAFT"]
    B --> C["GET /orders/{id}: confirm resource"]
    C --> D["PATCH /orders/{id}: update with ETag"]
    D --> E["POST /orders/{id}/submit: SUBMITTED"]
    E --> F["GET /orders/{id}: read status"]
    F --> G["Another user reads same ID: DENY"]
    G --> H["POST /orders/{id}/cancel: CANCELED"]
    H --> I["Verify postconditions + reset test"]
```

Each edge has **input preconditions, an action, an expected response, and postconditions**. This graph prevents DAST from “looping” on error responses and helps write regression tests that actually reach the logic to be evaluated.

## 2. REST Resource Model and Business Contract

Consider a **test order** service with the following hypothetical routes:

| Method and route | Meaning | Preconditions | Example valid response |
|---|---|---|---|
| `POST /api/orders` | Create draft order | Test buyer has session, SKU in synthetic catalog | `201 Created`, order body, `Location`, `ETag` |
| `GET /api/orders/{id}` | Read order | Order exists, read permission matches owner/tenant | `200 OK` or `403/404` per policy |
| `PATCH /api/orders/{id}` | Edit draft order note | Owner, `DRAFT`, valid ETag | `200 OK`, new version/ETag |
| `POST /api/orders/{id}/submit` | Submit order | Owner, `DRAFT` with valid items | `200 OK`, status `SUBMITTED` |
| `POST /api/orders/{id}/cancel` | Cancel test order | Owner, `DRAFT` or `SUBMITTED` per policy | `200 OK`, `CANCELED` |
| `GET /api/orders` | Caller's order list | Valid session, server-side owner/tenant filter | `200 OK`, page/cursor per contract |

The routes and statuses in the table are **the example's contract**, not rules applicable to every REST API. Another service might return `202 Accepted` for async submit, `204 No Content` for updates, or use different endpoint names. Tests must be based on the **actual contract**, not inferred solely from method names.

### State Model

```mermaid
stateDiagram-v2
    [*] --> DRAFT: POST /orders
    DRAFT --> DRAFT: PATCH note / items
    DRAFT --> SUBMITTED: POST /submit
    DRAFT --> CANCELED: POST /cancel
    SUBMITTED --> CANCELED: POST /cancel
    SUBMITTED --> FULFILLED: authorized job (outside lesson)
    CANCELED --> [*]
```

In this lesson, **do not** trigger real payments or shipping. Each scenario only uses states and transitions permitted by the **test fixture**. If a background job automatically advances fulfillment, staging needs a mock/disable integration mechanism to keep behavior predictable.

### Invariants to Maintain

- ID, owner, and tenant are **assigned or authoritatively determined by the server**; the client cannot modify them arbitrarily.
- Total amount and sensitive values are **calculated by the server from the synthetic catalog**, without trusting client-supplied prices.
- Buyer A cannot read or modify Buyer B's order, even within the same tenant.
- An order in the `CANCELED` state cannot be resubmitted under the hypothetical policy.
- Retrying creation/submission with the same idempotency key must follow the deduplication contract without creating additional transactions.
- Responses only contain fields the caller is permitted to see; errors do not disclose data from other owners/tenants.

These are **business/security invariants**, distinct from rules like “valid JSON” or “HTTP returns 200”.

## 3. Fixture Design: Small Dataset with Sufficient Boundaries

Fixtures are **prepared data and state** so every test can recreate the same conditions and compare results. Do not use production data or random IDs taken from out-of-scope users.

### Recommended Dataset

| Test identifier | Role/tenant | Seeded data | Purpose |
|---|---|---|---|
| `buyer-A` | BUYER, T1 | Can order SKU-TEST-A; owns O-A1 | ALLOW flow, owner |
| `buyer-B` | BUYER, T1 | Owns O-B1, does not own O-A1 | Different owner, same tenant test |
| `buyer-C` | BUYER, T2 | Owns O-C1 | Tenant isolation test |
| `support-D` | SUPPORT, T1 | Assigned to O-A1 | Assignee relationship test |
| `admin-T1` | TENANT_ADMIN, T1 | Administers T1 data per policy | Functional permission check |
| `SKU-TEST-A` | Catalog T1 | Fixed synthetic price and stock | Create valid order |
| `SKU-TEST-B` | Catalog T2 | Not sold to T1 | Catalog scope test |
| `O-A1` | Order T1, owner A | DRAFT, one test item | Update/submit case |
| `O-A2` | Order T1, owner A | CANCELED | Invalid state transition case |
| `O-B1` | Order T1, owner B | SUBMITTED | BOLA/IDOR case |
| `O-C1` | Order T2, owner C | DRAFT | Cross-tenant case |

In automation scripts, **the actual ID returned from POST** is stored in a test variable and used for subsequent steps; codes like `O-A1` in the table only illustrate fixture structure.

### Three Types of Data to Distinguish

**Static fixture:** test SKU catalog, accounts, and tenants seeded before the suite runs. They have stable IDs or are retrieved via trusted test setup.

**Generated fixture:** new orders, request IDs, or idempotency keys created **specifically for a single test run**. Tests must capture the returned ID and not assume the server generates sequential IDs.

**Derived state:** version/ETag, short-lived tokens, cursors, transition states, and resource URLs obtained from previous responses. Do not hardcode values that may change.

### Preventing Interference Across Runs

- Create a dedicated namespace/test run ID for each job so it does not collide with orders from another pipeline.
- Seed sufficient synthetic inventory, or separate catalogs/tenants if the ordering flow reserves stock.
- Reset the database/test tenant per operational procedures; **do not use real data deletion APIs for cleanup**.
- Limit concurrency for stateful workflows, or use isolated transactions/namespaces.
- When a test fails mid-run, the staging system still needs **controlled cleanup**; do not rely on every test running to completion to clean up.
- Fixtures containing PII must use **synthetic information**, never real customer emails/addresses.

**A DENY test is only meaningful when the target resource exists and an ALLOW actor can access it.** If the ID does not exist, `404` may only reflect a setup error, not prove access control.

## 4. Describing Requests/Responses with an OpenAPI Contract

**OpenAPI** documents schemas, methods, responses, headers, and security schemes. It is a **useful input** for test generators, ZAP API import, and contract test suites. However, OpenAPI often does not fully express **owner/tenant relationships, before–after states, or field-level permissions**; a state model and policy matrix must supplement it.

An **abbreviated** OpenAPI 3.1 excerpt for the hypothetical service:

```yaml
openapi: 3.1.0
info:
  title: Test Order API
  version: 1.0.0
servers:
  - url: https://staging.example.test
paths:
  /api/orders:
    post:
      operationId: createOrder
      security:
        - testBearer: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrder"
      responses:
        "201":
          description: Draft order created
          headers:
            Location:
              schema: { type: string }
            ETag:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400": { description: Invalid request }
        "401": { description: Authentication required }
  /api/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema: { type: string }
    get:
      operationId: getOrder
      security:
        - testBearer: []
      responses:
        "200":
          description: Accessible order
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "403": { description: Forbidden }
        "404": { description: Not found or hidden }
    patch:
      operationId: updateOrder
      security:
        - testBearer: []
      parameters:
        - name: If-Match
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              properties:
                note: { type: string, maxLength: 200 }
      responses:
        "200":
          description: Updated order
        "412": { description: Version mismatch }
components:
  securitySchemes:
    testBearer:
      type: http
      scheme: bearer
  schemas:
    CreateOrder:
      type: object
      additionalProperties: false
      required: [currency, items]
      properties:
        currency:
          type: string
          enum: [VND]
        customerReference:
          type: string
          maxLength: 80
        items:
          type: array
          minItems: 1
          items:
            type: object
            additionalProperties: false
            required: [sku, quantity]
            properties:
              sku: { type: string, minLength: 1 }
              quantity: { type: integer, minimum: 1, maximum: 10 }
    Order:
      type: object
      required: [id, status, version]
      properties:
        id: { type: string }
        status:
          type: string
          enum: [DRAFT, SUBMITTED, CANCELED, FULFILLED]
        version: { type: integer, minimum: 1 }
```

This excerpt intentionally describes only **create/get/patch**. The `submit` and `cancel` operations must still be declared in the full contract before importing into DAST tools. Do not treat an abbreviated snippet as the complete specification of the entire service.

### What OpenAPI Verifies vs. What Is Still Missing

| Well described | Needs design outside schema |
|---|---|
| Path, method, body, data types | Call order create → update → submit |
| HTTP status and response schema | Which state the order transitions to after submit |
| Bearer auth is required for the operation | Which order Buyer A has permission on |
| Presence of the `If-Match` header | When version is issued/changed |
| Minimum/maximum `quantity` field | Whether synthetic inventory is sufficient to create an order |
| `customerReference` field | Idempotency and duplicate prevention |
| Declared error responses | Whether the error body leaks fields from another tenant |

**Pitfall:** DAST can import OpenAPI and generate requests with type-correct data and still hit `404/409` due to missing fixtures or wrong state. In that case, you must add a **stateful journey**, not merely increase the number of scan payloads.

## 5. Designing Stateful Valid Request Sequences

A test case can be represented as a dependency graph:

```text
PREPARE
  authenticate(buyer-A) → token-A
  fixture_lookup(SKU-TEST-A) → valid sku

CREATE
  POST /api/orders (token-A, sku, quantity=2)
  expect 201, parse orderId, status=DRAFT, ETag="v1"

READ
  GET /api/orders/{orderId} (token-A)
  expect 200, owner=buyer-A, status=DRAFT, ETag

UPDATE
  PATCH /api/orders/{orderId} (token-A, If-Match=<ETag>)
  expect 200, note changed, new ETag

SUBMIT
  POST /api/orders/{orderId}/submit (token-A, dedicated idempotency key)
  expect 200, status=SUBMITTED

VERIFY
  GET /api/orders/{orderId} (token-A)
  expect SUBMITTED, owner/tenant unchanged

AUTHZ_NEGATIVE
  GET /api/orders/{orderId} (token-B, same tenant, different owner)
  expect 403 or 404, no object leaked

CANCEL_TEST
  POST /api/orders/{orderId}/cancel (token-A)
  expect 200, status=CANCELED

CLEANUP
  reset fixture/test tenant via controlled staging mechanism
```

**This is an example contract**, not a mandatory status set across all REST APIs. Some APIs use `201` on submit when creating a submission resource, `202` if only enqueuing a job, or `204` for operations without a response body. Tests must specify expectations based on the **actual API**.

### What Each Step Must Capture and Assert

| Step | Data captured from response | Minimum assertion |
|---|---|---|
| Create | `id`, `Location`, `ETag`, `status` | `201`, non-empty id, DRAFT, Location points to new resource |
| Read | Object fields, `ETag` | `200`, same ID/owner/tenant, expected fields |
| Update | New version/ETag | `200`, note changed, protected fields unchanged |
| Submit | Status, idempotency result | SUBMITTED; no duplicate submit when replaying same key |
| Verify | Current status, related records | Persisted state, no unexpected data |
| Negative | Status/error body | DENY per policy, no data disclosure |
| Cancel | Status and event if any | CANCELED, only permitted side effects |
| Cleanup | Fixture state | Synthetic records do not affect other jobs |

**Do not order requests solely because HTTP methods seem to fit:** the right sequence must be determined from the **business workflow**. For example, `PATCH` might be allowed after submit for a “delivery note” field in one system, yet forbidden in another. Obtain the policy from the business owner and contract before setting expectations.

## 6. Sample Requests and Responses of a Stateful Flow

### Step A — Create Order

```http
POST /api/orders HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Content-Type: application/json
Accept: application/json

{
  "currency": "VND",
  "customerReference": "TEST_ONLY_RUN_001",
  "items": [{"sku": "SKU-TEST-A", "quantity": 2}]
}
```

Response per the sample contract:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/ord-test-101
ETag: "v1"
Cache-Control: no-store

{"id":"ord-test-101","status":"DRAFT","version":1}
```

**Checks:** Are status, ID, Location, and version consistent? Was the ID server-assigned or taken from input? Does the response disclose owner/tenant info outside the contract? If a request sends `ownerId`/`tenantId` contrary to the schema, the backend must handle it per policy without trusting client values.

### Step B — Read and Update with ETag

```http
GET /api/orders/ord-test-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v1"

{"id":"ord-test-101","status":"DRAFT","version":1,"note":""}
```

```http
PATCH /api/orders/ord-test-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Content-Type: application/json
If-Match: "v1"

{"note":"Test note"}
```

Example response `200 OK` with `ETag: "v2"` and updated body. `If-Match` uses **the ETag obtained from the latest GET**, not a guessed string. If the version has changed, the contract may return `412 Precondition Failed`; checks must distinguish version errors from authorization errors.

### Step C — Submit with Idempotency Key

```http
POST /api/orders/ord-test-101/submit HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Idempotency-Key: test-submit-run-001
Content-Type: application/json

{}
```

Hypothetical response: `200 OK` and `status=SUBMITTED`. If the **exact same request is replayed with the same key** within the contract's supported deduplication window, the server must not create another submission or trigger unintended side effects. **Not every POST API supports `Idempotency-Key`**; before writing tests, confirm the feature, key scope, and how the server returns replay results.

### Step D — Another User Reads the Same Order

```http
GET /api/orders/ord-test-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_B_TOKEN
Accept: application/json
```

Buyer B is in the same tenant but **is not the owner**. Expected `403` or `404` per policy, without returning order fields. This is a **controlled BOLA/IDOR test**: owner A already read the same ID earlier. If `ord-test-101` did not exist, `404` for B **would not prove** that authorization works.

## 7. Valid Data Must Be Designed Together with Negative Cases

A secure API does not only handle the “happy path”. After creating a **valid baseline**, we intentionally vary one condition at a time.

| Test group | Change from baseline | Expected per example policy | What it proves |
|---|---|---|---|
| **Happy path** | Buyer A + valid SKU + DRAFT | ALLOW | Sequence meets all preconditions |
| **Schema** | `quantity` as string or negative number | `400/422` per contract | Types/bounds are enforced |
| **Unknown field** | Add `role` or `tenantId` in POST/PATCH | Reject or ignore **per contract** | No mass assignment |
| **Missing auth** | Omit bearer token | `401` per auth mechanism | Endpoint actually requires auth |
| **Wrong owner** | Buyer B reads order A | `403/404` | BOLA/IDOR is blocked |
| **Wrong tenant** | Buyer C (T2) reads order T1 | `403/404` | No cross-tenant read |
| **Wrong role** | Buyer calls admin function | `403/404` | Broken Function Level Authorization is blocked |
| **Wrong state** | Submit a `CANCELED` order | `409` | State machine enforces constraints |
| **Stale ETag** | PATCH with old `If-Match` | `412` | Does not overwrite newer version |
| **Replay** | Resend submit with same idempotency key | Result per contract, no double side effect | Duplicate request prevention |
| **Data scope** | `GET /api/orders` with another tenant filter | Returns only authorized data | List/aggregate scope is correct |
| **Boundary** | `quantity` exceeds max or string too long | Validation error | Does not rely on random scanner payloads |

### Distinguishing Negative Security Tests from Invalid Setup

**Meaningful negative security test:** create a valid order A, verify A can read it, then use token B to read that exact ID and expect DENY.

**Invalid setup:** use a fake nonexistent ID or expired token and receive `404/401`. The test may run, but it does not prove owner policy.

**Change one variable per case:** do not change token, tenant, schema, and state simultaneously when testing BOLA. If the response errors, you will not know **which condition** blocked the request.

### Expected Does Not Equal a Standalone HTTP Status

A `403` might be returned **after the system has already written a record**, enqueued an email, or exported a file. For write operations, check postconditions on the database/queue/test events. Conversely, a `200` containing an error body or a `202` with an incomplete job must be interpreted per contract, rather than lumping all 2xx statuses into a pass.

## 8. Authorization and Identity in API Sequences

A business-valid sequence must also match the right **identity**. Accounts with the same role can have different owners or tenants.

```text
buyer-A, role BUYER, tenant T1
    └── create and read order-A: ALLOW

buyer-B, role BUYER, tenant T1
    └── read order-A: DENY (different owner, same tenant)

buyer-C, role BUYER, tenant T2
    └── read order-A: DENY (different tenant)

admin-T1, role TENANT_ADMIN, tenant T1
    └── read order-A: depends on defined policy

admin-T2, role TENANT_ADMIN, tenant T2
    └── read order-A: DENY (outside tenant)
```

### Common Defect Patterns

**BOLA/IDOR:** backend takes `orderId` from the path and checks that the object exists, but forgets owner/tenant checks. This is an **object-level authorization** flaw, not an authentication flaw.

**BFLA:** an authenticated buyer can invoke an operation intended for admin/support, even though the UI hides the button.

**BOPLA/mass assignment:** client adds `ownerId`, `tenantId`, `approved`, `price`, or `isAdmin`; the server binds the entire JSON into the entity without a field allowlist. Verify data after PATCH, not just the response.

**List-level leakage:** `GET /api/orders?page=2` omits tenant constraints, causing the response to include IDs, `totalCount`, or aggregated data outside the caller's permissions even if the detail API is protected.

**Alternate path:** a legacy endpoint, different API version, export/download, batch operation, or background job fails to enforce an equivalent policy to the main route.

### Why Isolate Sessions?

Do not share a cookie jar or a single browser context and alternate attaching bearer tokens A/B without checking which cookies/refresh tokens the framework might send. For cookie auth, each actor needs **isolated sessions and storage**. For bearer auth in API tests, use separate API request contexts and do not log raw tokens/response headers.

**Role/tenant in request JSON is not a source of truth.** Policies must rely on verified sessions/claims and server data; testers intentionally alter these fields to detect missing checks, not to treat them as valid identities.

## 9. Automating Valid Sequences with Playwright API Testing

The following TypeScript example is suitable only for the **hypothetical staging service matching the contract above**. It uses **separate `APIRequestContext` instances per buyer** and captures IDs from actual responses. Create, update, submit, and cancel steps mutate data, so **run only against an isolated test tenant/database** with no real payment/email integrations and with an external fixture reset mechanism.

```typescript
// tests/security/order-rest-sequence.spec.ts
import { test, expect, request as apiRequest } from '@playwright/test';
import { randomUUID } from 'node:crypto';

test('REST sequence and object authorization', async () => {
  const base = process.env.DAST_STAGING_BASE_URL;
  const approvedHost = process.env.DAST_APPROVED_HOST;
  const tokenA = process.env.DAST_BUYER_A_TEST_TOKEN;
  const tokenB = process.env.DAST_BUYER_B_TEST_TOKEN;

  if (!base || !approvedHost || !tokenA || !tokenB) {
    throw new Error('Missing staging scope or test credentials');
  }
  const root = new URL(base);
  if (root.protocol !== 'https:' || root.hostname !== approvedHost) {
    throw new Error('Unapproved host rejected');
  }

  const actorA = await apiRequest.newContext({
    baseURL: root.origin,
    extraHTTPHeaders: { Authorization: 'Bearer ' + tokenA },
    ignoreHTTPSErrors: false
  });
  const actorB = await apiRequest.newContext({
    baseURL: root.origin,
    extraHTTPHeaders: { Authorization: 'Bearer ' + tokenB },
    ignoreHTTPSErrors: false
  });

  const reference = 'TEST_ONLY_' + randomUUID();
  let orderId = '';

  try {
    // 1. Create an order with an SKU seeded in staging.
    const created = await actorA.post('/api/orders', {
      data: {
        currency: 'VND',
        customerReference: reference,
        items: [{ sku: 'SKU-TEST-A', quantity: 2 }]
      },
      timeout: 10000
    });
    expect(created.status()).toBe(201);
    const newOrder = await created.json();
    orderId = String(newOrder.id);
    expect(orderId).toMatch(/^[A-Za-z0-9_-]{1,100}$/);
    expect(newOrder.status).toBe('DRAFT');

    const resource = '/api/orders/' + encodeURIComponent(orderId);

    // 2. Read as owner and capture the real ETag for updating.
    const ownerRead = await actorA.get(resource, { timeout: 10000 });
    expect(ownerRead.status()).toBe(200);
    const ownerBody = await ownerRead.json();
    expect(ownerBody.id).toBe(orderId);
    expect(ownerBody.status).toBe('DRAFT');

    const etag = ownerRead.headers()['etag'];
    expect(etag).toBeTruthy();

    // 3. PATCH by version, updating only an allowed field.
    const updated = await actorA.patch(resource, {
      headers: { 'If-Match': etag! },
      data: { note: 'TEST_ONLY_NOTE' },
      timeout: 10000
    });
    expect(updated.status()).toBe(200);

    // 4. Submit using a run-specific idempotency key.
    const key = 'test-submit-' + randomUUID();
    const submit = await actorA.post(resource + '/submit', {
      headers: { 'Idempotency-Key': key },
      data: {},
      timeout: 10000
    });
    expect(submit.status()).toBe(200);
    expect((await submit.json()).status).toBe('SUBMITTED');

    // 5. Verify persisted state.
    const verified = await actorA.get(resource);
    expect(verified.status()).toBe(200);
    expect((await verified.json()).status).toBe('SUBMITTED');

    // 6. Another buyer with the same role must not read A's order.
    const denied = await actorB.get(resource);
    expect([403, 404]).toContain(denied.status());
    // Verify A's customerReference is not disclosed.
    expect(await denied.text()).not.toContain(reference);

    // 7. Cancel the test object within the permitted workflow.
    const cancelled = await actorA.post(resource + '/cancel', {
      data: {},
      timeout: 10000
    });
    expect(cancelled.status()).toBe(200);
    expect((await cancelled.json()).status).toBe('CANCELED');
  } finally {
    // Do not call an out-of-policy DELETE.
    // The test environment must reset all test orders, even when assertions fail.
    await actorA.dispose();
    await actorB.dispose();
  }
});
```

### Conditions for the Example to Be Valid

- **Hypothetical contract:** `POST create=201`, `PATCH=200`, `submit=200`, `cancel=200`, body includes `id/status`, and `GET` returns `ETag`. If the real app uses different statuses/routes, align tests with the contract; do not change expectations to hide bugs.
- **Fixture:** `SKU-TEST-A` must exist in Buyer A's tenant; do not use production SKUs/product codes. Accounts A/B share the same tenant and policy actually blocks different owners.
- **Scope:** verify scheme/hostname and run from trusted CI. The illustration uses `root.origin`, so the API must share that origin; API subdomains require separate approval.
- **No real integrations:** submit/cancel must operate on synthetic orders and **must not send emails, process payments, or control external systems**.
- **Cleanup:** the `finally` block only disposes contexts, **without deleting records**. Staging must have its own seed/reset/TTL mechanism responsible for cleaning test orders even when tests fail mid-run.
- **Evidence:** do not print bearer tokens, request/response bodies, or HARs. CI traces/videos/logs can capture sensitive data; appropriate retention/redaction controls are required.
- **Coverage:** this sample does not yet test cross-tenant, idempotency replay, stale ETag, full response schema fields, asynchronous jobs, or security field filtering. Add them per the risk matrix.

**Tool safety note:** API automation should not blindly retry a `POST` with side effects without confirming idempotency or the outcome of the first request. A “timeout” status does not prove the server never received the request.

## 10. Idempotency, Retry, and Concurrency in REST Sequences

### HTTP Methods Do Not Guarantee Business Safety

- **GET** means safe under HTTP semantics; however, poorly designed applications can still trigger side effects. Verify before allowing an automated crawler to follow links.
- **PUT** and **DELETE** are typically defined as idempotent under HTTP semantics: repeated execution yields the same target state, though response statuses may differ and logs/metrics still increment.
- **POST** is generally non-idempotent; some APIs explicitly support `Idempotency-Key` to prevent duplicate resources/transactions from retries.
- **PATCH** is not idempotent by default; for instance, a patch that increments a counter can increment it on each call.
- Idempotency **does not** replace authorization or business precondition checks.

### When to Use an Idempotency Key?

If the API supports it, clarify:

1. Is the key scoped by **actor, operation, resource**, or across the whole tenant?
2. Should reusing the same key with a different payload be rejected, or how is it handled?
3. How long does the key remain valid, where is it stored, and is there a size limit?
4. If the previous request timed out, can the client safely retry per the contract?
5. Avoid logging the key if it carries sensitive info or creates unnecessary correlation.
6. Does a replayed response mean **no duplicate side effects**, or merely the same response? Check queues/events/database on fixtures.

Do not blindly attach `Idempotency-Key` to every API and assume the server supports it.

### ETag and Lost Updates

When `GET` returns `ETag: "v1"`, the client can send `PATCH` with `If-Match: "v1"`. If another client has updated the record to `"v2"`, the expected response for the stale ETag can be `412 Precondition Failed`. This protects against **version overwrites**, not differing user permissions.

**Distinguishing tests:**

- Owner A updates with current ETag: ALLOW.
- Owner A updates with stale ETag: `412` and data unchanged.
- Buyer B updates with A's current ETag: DENY per policy; knowing the ETag is not proof of authorization.
- Request missing `If-Match`: per contract, may return `428 Precondition Required` or another validation error.

### Asynchronous Sequences

If submit returns `202 Accepted` and `jobId`, the valid sequence shifts to:

```text
POST /orders/{id}/submit -> 202, jobId
GET /jobs/{jobId} -> PENDING/RUNNING
GET /jobs/{jobId} -> SUCCEEDED (within test deadline)
GET /orders/{id} -> SUBMITTED
```

Set **max poll attempts, deadline, backoff, and stop conditions**. Verify `jobId` belongs to the right user/tenant and does not disclose another user's info. Do not count a `202` response as a completed submit; if the job fails or never runs, the test must report accurately.

## 11. Pagination, Filtering, and Dependent Resources

A valid sequence is not just CRUD on a single object. Sometimes you must:

- Log in → fetch list → pick an **actual ID belonging to the caller** → read details.
- Create order → add item → view item → download an authorized document file.
- Run report → poll job → download artifact via an authorized URL.
- Fetch first page → use **`nextCursor` from response** → fetch next page.
- Create resource A → use ID A as a foreign key to create resource B.

### Cursors and Dynamic Pages

Example response:

```json
{
  "items": [
    {"id":"ord-test-101","status":"DRAFT"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "endCursor": "OPAQUE_TEST_CURSOR"
  }
}
```

A valid sequence uses the cursor returned by the server, without guessing or incrementing cursor strings. Limit page count and detect loops to avoid crawler traps. Backend-bounded `page/size` parameters can be tested with a few boundary values without iterating through every page.

**Security boundary:** a cursor or ID returned on a previous page is not an authorization credential. When switching from Buyer A to B, the API must still enforce owner/tenant filtering on each request.

### Resource Dependencies

If an exported order document only exists after a job succeeds, DAST should not send `GET /reports/{id}/download` with a fake ID and conclude the API always returns `404`. Design fixtures/sequences so **the job produces a real artifact in staging**, then test download permissions using that exact artifact.

## 12. SAST: Inspecting Code Paths to Design DAST Scenarios

In this module, **Semgrep** and **CodeQL** add visibility that a crawl lacks: controllers/services/repositories, raw SQL, logging, object scope, sensitive actions, and branches not exposed in the UI.

### Model of Points to Review

| Code component | Signal to investigate | Corresponding DAST data/sequence |
|---|---|---|
| `@PostMapping("/api/orders")` | DTO binding allowing owner/tenant/price to be set | Create order with valid fields, then overposting cases |
| `@GetMapping("/{id}")` | Repository only calls `findById`, missing owner/tenant | A reads A ALLOW; B reads A DENY |
| `@PatchMapping("/{id}")` | Missing `If-Match` check, mass assignment | PATCH with valid ETag, stale ETag, forbidden fields |
| `submit(...)` | Missing state/idempotency checks | Submit DRAFT then attempt replay/CANCELED order |
| `listOrders(...)` | Tenant filtering on client instead of server | Compare list pages/totalCount across T1/T2 |
| `getReport(...)` | Download link or file ID lacks authorization | Create test report then try another account |
| `HttpClient.send(...)` | Calls external endpoint with user data | Do not test outbound on real infra; use mock in staging |
| `logger.info(...)` | Logs tokens/bodies/order PII | Check with synthetic canary and artifact sanitization |

### Illustrative Semgrep Rule: Reviewing ID-Based Object Lookups

This is a **heuristic inventory** for Java/Spring, not an automated BOLA detector:

```yaml
rules:
  - id: java-order-findbyid-authz-review
    languages: [java]
    severity: WARNING
    message: Review owner/tenant authorization when loading order by ID.
    metadata:
      category: security
      confidence: LOW
    pattern: orderRepository.findById($ID)
```

If saved at `rules/api-authz-review.yml` in your own project, illustrative scan:

```bash
semgrep scan --config rules/api-authz-review.yml .
```

When `findById` appears, you cannot conclude permissions are missing yet. The service might check owner/tenant **after loading** but before returning the response, or the DAO might apply its own policy. Conversely, this rule misses `findByIdAndTenantId`, custom repositories, ORMs, GraphQL resolvers, or service-to-service calls. Record the finding as **needs review** and verify it with the ALLOW/DENY matrix.

### CodeQL: Dataflow and Call Graphs

CodeQL can assist in analyzing source-to-sink paths depending on language, queries, and library models:

```text
SOURCES:
  path variable / request body / header
  verified user/tenant claims once authenticated
  API response from a prior workflow step

PROCESSING:
  controller → service → policy → repository
  DTO binding → mapper → persistence
  state transition / idempotency cache

SINKS:
  raw SQL execution
  object retrieval/return without policy
  privileged state update
  external request / logger / file download
```

This is a **conceptual model**, not an executable QL query. For each finding, ask: which data is client-controlled, where is the trusted identity source, does authorization happen before or after side effects, and which code paths are enabled in the test artifact?

**Benefit of linking SAST → DAST:** if CodeQL shows `submitOrder` has a processing branch after `status == DRAFT`, the tester knows to **create a valid DRAFT order** so DAST passes through it. If a route uses `@PreAuthorize` without binding the owner, creating two test identities with the same role verifies that boundary.

## 13. OWASP ZAP: From API Import to Stateful Request Sequences

**ZAP** can import API definitions such as OpenAPI (depending on add-on/version), discover endpoints, observe traffic via proxy, and perform passive/active scans. However, **importing OpenAPI does not automatically build valid business sequences**. A scanner may know `POST /orders/{id}/submit` exists without knowing it needs an `orderId` created in a prior step and a `DRAFT` status.

### Recommended Staging Workflow

1. **Lock scope and authorization:** host, API origins, isolated staging environment, accounts/roles, synthetic data, request count, and allowed actions. Do not add partners/IdPs to active scan scope without separate authorization.
2. **Inspect the API contract:** methods, schemas, authentication, HTTP errors, and operations with side effects. Import OpenAPI into ZAP if supported and matching the deployed version.
3. **Seed fixtures:** buyer-A/B/C, valid SKUs, orders in various states, resettable database.
4. **Initialize sessions:** log in/authenticate the right user per context; verify protected APIs return the right actor's result rather than a `200` HTML login page.
5. **Run valid flows:** use API tests/scripts/Playwright to POST and create resources while capturing IDs/versions; route those requests through the ZAP proxy if integrated.
6. **Check coverage:** which requests hit the right routes, which statuses returned, and how many `401/404/409` responses came from bad setup; fix seeds or auth before scanning.
7. **Run passive analysis and targeted tests:** inspect responses, headers, schemas, error handling, and cross-owner/tenant policies per the matrix.
8. **Active scan only after approval:** choose appropriate endpoints/inputs and limits; it can trigger side effects, send workflow-breaking payloads, or generate heavy load. Do not run blindly across entire transactional sequences.
9. **Verify evidence:** statuses, response fields, database/job state, redacted logs, and related SAST findings.
10. **Reset and report:** revoke test sessions as needed, clean up fixtures via staging mechanisms; report **scan incomplete** if requests never reached target states.

### Testing Modes Do Not Replace Each Other

**API definition import** provides the endpoint catalog and schemas. **Browser/API journeys** create valid state and IDs. **Passive scan** analyzes observed traffic. **Active scan** actively sends mutated requests and risks side effects. **Manual triage** verifies why a response appeared and which policy was actually violated.

A scanner can run cleanly and still observe only `401/404/409`. That is evidence of **not reaching target code paths**, not “zero vulnerabilities”.

### Sensitive Data in ZAP/HAR

The proxy may see bearer tokens, cookies, order IDs, synthetic emails, or private info in bodies. Do not attach raw HARs to public tickets. Export only **method + route template, rule ID, status, case ID, and minimized expected/actual**, and store raw evidence in a repository with appropriate ACLs/retention if needed.

## 14. Evaluating Coverage by Operation and State

**Request count** does not represent coverage. A crawler can send 5,000 requests to `GET /api/orders` without touching `submit` once or testing a different owner.

### Suggested Metrics

| Metric | Formula/unit | Meaning |
|---|---|---|
| Operation coverage | Operations touched / key operations in scope | Did tests hit the right endpoints/methods |
| Happy-path coverage | Completed valid sequences / designed critical sequences | Did tests traverse deep workflows |
| State transition coverage | Tested valid transitions / priority transitions | Were business conditions exercised |
| Security boundary coverage | ALLOW/DENY cases by owner, tenant, role, field / total priority cases | Were permissions properly checked |
| Schema/boundary coverage | Tested input types/limits/enums / required constraint groups | Was input handling checked |
| Response oracle coverage | Cases asserting status + body + postconditions / required cases | Evidence quality |
| Auth health | Protected requests with valid session / total target protected requests | Confirms the scanner logged in properly |
| Invalid setup rate | Cases failing due to bad fixture/token/state / total cases | Measures suite reliability |
| Scanner health | Completed scans, errors, missing modules, rate limiting | Separates clean scans from broken scans |

**Skewed example:** every `POST /submit` request returns `409` due to missing items, yet the dashboard reports the operation as “covered”. You must also track **precondition satisfied** and whether deeper branches ran, not just URL/method hits.

### Expected Inventory Needs a Clear Denominator

The total operation count comes from OpenAPI, code router/controller inventories, and business owners. A report stating “100% of crawler-discovered URLs were tested” misses endpoints **the crawler never found**. Likewise, a backend with internal routes/jobs/GraphQL outside REST must be marked **out of lesson scope** or covered by a separate verification plan.

## 15. Triage: Separating Functional Bugs, Security Flaws, and False Positives

| Observation | Preliminary conclusion | Action |
|---|---|---|
| Buyer A POST create order returns `400` because SKU does not exist | Invalid fixture/contract | Reseed SKU, confirm content type/schema |
| Buyer A GET order A returns `401` | Broken authentication setup | Check token/audience/session; do not run negative authz tests |
| Buyer B reads order A | Evidenced BOLA suspect | Verify ID/owner/tenant and returned data; fix policy |
| Buyer B receives `404` when order A does not exist | Insufficient to prove DENY | Create/read control with A, then retest |
| PATCH with stale ETag returns `412` | Likely valid per contract | Record pass for optimistic concurrency |
| PATCH returns `403` but DB changed | Side effect before authorization bug | Fail security test, review transaction/policy ordering |
| Submit returns `202`, job later fails | Incomplete workflow | Poll/trace job by deadline; do not mark pass |
| ZAP shows no SQLi/XSS alerts but only hit `404` | Scan lacks coverage | Add stateful journeys and SAST review |
| Semgrep warns `findById`, policy enforced in service | Likely heuristic false positive | Document code evidence + ALLOW/DENY tests, tune rule |
| Scanner failed or invalid report | `SCAN_FAILED` | Do not lump into zero findings |

### Triage Labels to Keep Separate

- **Confirmed vulnerability:** request met preconditions and proved a policy/invariant violation.
- **Needs verification:** scanner flagged a risk, but path, fixture, state, or oracle is missing.
- **False positive:** rule/tool misunderstood code/response semantics; evidence refutes it within specific scope.
- **Conditionally unreachable:** vulnerable branch is not enabled in the tested artifact/flags; not guaranteed safe across the entire repository.
- **Mitigated / compensating control:** a compensating control exists, though the underlying flaw remains.
- **Fixed:** root cause remediated and regression tests pass on the new artifact.
- **Accepted risk:** approved with owner, scope, expiration, and compensating controls.

**Do not alter expected results just to make tests green** when actual behavior violates policy. If OpenAPI docs differ from reality, file a contract bug or get a new business decision confirmed by the owner before updating tests and specs.

## 16. Designing Reproducible Reports and Evidence

A report for a request sequence should include:

```yaml
test_case: REST-ORDER-ALLOW-DENY-01
module: DEVSECOPS_SAST_DAST
environment: staging
artifact: "commit / image digest: fill at runtime"
identity:
  actor_A: buyer-A, T1
  actor_B: buyer-B, T1
fixture:
  sku: SKU-TEST-A
  order_owner: buyer-A
workflow:
  - create_order: "201, DRAFT, id captured"
  - read_order: "200, owner confirmed"
  - patch_order: "200, If-Match from ETag"
  - submit_order: "200, SUBMITTED"
  - other_buyer_read: "403/404, no data"
  - cancel_test_order: "200, CANCELED"
oracle:
  response: "status + expected fields"
  state: "DB/job side effects verified when relevant"
results: NEEDS_VERIFICATION
evidence: "restricted reference + redacted route/status metadata"
owner: api-platform-team
```

This is a **report template**, not an executed result. `NEEDS_VERIFICATION` remains until actually executed, evidenced, and confirmed against the right artifact/environment version.

**Do not store:** raw bearer tokens, session cookies, passwords, URLs containing secrets, real PII, uncontrolled raw requests/responses, or public HARs/videos/browser traces. **Do store:** case ID, operation, route template, status, field policy, before/after state, shortened test fixture ID, independent request correlation ID, and rationale for the conclusion.

### Test Reports Must Link Steps Together

A `409` response at the end of a sequence might be caused by an earlier `PATCH` failing silently while the test ignored it. Therefore, capture **step-by-step results**, before/after state, and the ID from the creation step. For active scanner issues, reproduce using a minimal sequence on staging rather than attaching a long session full of secrets.

## 17. Integrating REST Sequences into CI/CD

```mermaid
flowchart LR
    A["Pull request / API contract change"] --> B["Semgrep / CodeQL SAST"]
    B --> C["OpenAPI schema + unit/policy tests"]
    C --> D["Build + integration tests"]
    D --> E["Deploy isolated staging"]
    E --> F["Seed fixtures / auth test users"]
    F --> G["Stateful API journey tests"]
    G --> H["Approved ZAP import / passive / DAST"]
    H --> I{"Quality gates passed?"}
    I -->|No| J["Fix code, contract, fixture, or triage"]
    J --> B
    I -->|Yes| K["Promote per process"]
```

### At Pull Request

- Review changes to controllers, routes, schemas, DTOs, mappings, policies, states, and response contracts.
- Run Semgrep/CodeQL across risky sources/sinks; document the scanner's models and scope.
- Run unit tests for validation, role/tenant policies, state transitions, idempotency, and error mapping.
- If OpenAPI changes required operations/fields, update fixtures/journey tests so new branches are not skipped.

### At Integration and Staging

- Use a test database/ephemeral namespace, seeding catalog items and role-based accounts.
- Run the **valid sequence first**, capturing dynamic IDs/ETags to prove later requests actually traverse the code.
- Then run controlled negative tests by owner/tenant/state/field.
- Use ZAP to correlate endpoints/traffic, passive scans, and scoped active scans. If an active scan performs write operations, separate it from smoke suites and run only in approved environments.
- Check cleanup, side effects, queues/jobs, and resource states before concluding.

### Recommended Quality Gates

| Condition | Action |
|---|---|
| Happy path fails to create resource due to bad fixture | `TEST_INVALID`/`BLOCKED_BY_FIXTURE`, do not report pass |
| Broken auth context, most requests return `401` | `SCAN_INCOMPLETE`, fix session and rerun |
| Valid sequence reaches endpoint and reveals confirmed security bug | Block promotion per policy; fix and add regression |
| Negative BOLA returns another user's data | Fail security gate, investigate scope policy |
| Retried POST causes duplicate side effect violating contract | Fail idempotency test |
| Cancellation test succeeds in non-isolated environment | Stop, address scope/impact, do not continue scanning |
| CodeQL missing module or Semgrep job errored | `SCAN_FAILED`/coverage gap, do not treat as zero findings |
| Active scan exceeds budget or receives `429/503` | Stop, throttle down, and record scan incomplete |
| Scans and tests pass on artifact with approved exceptions | Proceed per process, keeping exception owner and expiration |

### Operational Metrics

Track **complete sequence rate**, ALLOW/DENY counts per policy, rate of `401/404/409` due to setup, number of verified state transitions, untested operations, scanner health, finding remediation time, and flaky test rate caused by fixtures/races. Do not use “0 ZAP alerts” as the sole criterion.

## 18. Hands-On Exercise: Building Stateful Tests for an Event Registration API

**Context:** A staging API handles event registrations. There are two tenants T1/T2, two attendees A/B, one event `EVT-TEST-1` with synthetic seats, and one T1 organizer. No real emails or charges exist. API per exercise contract:

- `POST /api/registrations` creates a `DRAFT` record from server-verified `eventId` and `attendeeId`.
- `GET /api/registrations/{id}` reads the record if same owner or authorized organizer.
- `PATCH /api/registrations/{id}` updates notes while still `DRAFT`.
- `POST /api/registrations/{id}/confirm` transitions to `CONFIRMED` if synthetic seats remain.
- `POST /api/registrations/{id}/cancel` transitions to `CANCELED` within the allowed window.
- `GET /api/registrations` returns only records authorized by owner/tenant.

### Task 1 — Model Resources and States

Draw the `DRAFT → CONFIRMED → CANCELED` state flow and direct cancellation from `DRAFT` if allowed by policy. Note seat availability, which roles can confirm/cancel, and expiration conditions.

### Task 2 — Design Fixtures

Create A (T1), B (T1), C (T2), T1 organizer, and the synthetic event. Seed one registration for A in `DRAFT` and one for B in `CONFIRMED`. Isolate sessions/tokens per user. Do not use personal emails or real events.

### Task 3 — Write the ALLOW Sequence

Account A registers for a valid event → captures actual `registrationId` from `201` → `GET` same ID → `PATCH` with valid data → `confirm` → `GET` `CONFIRMED` status. If the API uses version/ETag, pass the value from the prior response. Record all expectations and postconditions.

### Task 4 — Write Controlled Negative Tests

- B reads A's registration: DENY per owner policy.
- C (T2) reads A's registration (T1): DENY.
- A sends out-of-schema `tenantId=T2` or `approved=true`: must not elevate privileges.
- A confirms when synthetic seats are full: business error, must not create negative capacity.
- A confirms a `CANCELED` registration: DENY per state machine.
- Replay the same request idempotency key if supported by the API: must not create two registrations.

Change **only one condition at a time** so you know why the result changed.

### Task 5 — Run Scoped ZAP/Playwright

Load the staging OpenAPI spec into the tool, configure auth contexts, seed fixtures, and run the guided request sequence. Correlate requests observed in ZAP with controllers/services in SAST. Do not run out-of-scope side-effecting active scans or inappropriate payloads.

### Task 6 — Report and Gate

Save the operation catalog, statuses, captured dynamic IDs/ETags, before/after state, role/tenant, expected/actual, and case IDs. Clearly distinguish **security bugs**, **contract bugs**, **broken fixtures**, and **scanner coverage gaps**. Rerun on the patched artifact.

### Self-Check Questions

1. **Does a JSON-valid request guarantee reaching the business branch?** No. It may lack auth, objects, state, or feature flags.
2. **Why create a resource before testing `GET /{id}`?** To obtain an existing ID with a known owner/tenant; `404` on a nonexistent ID does not prove authorization.
3. **Does importing OpenAPI automatically test workflows in the right order?** Not by default. Data and stateful journeys must be added.
4. **Does Buyer B receiving `404` on A's order mean BOLA is secure?** Only when order A actually exists, A can read it, and the policy is verified.
5. **Does `202 Accepted` mean the job succeeded?** No. Poll and verify the final persisted state.
6. **If a POST times out, can you freely retry?** No. Verify idempotency/operation status; the server may have already processed the request.
7. **Is `412` on a PATCH with an old ETag an authorization error?** Not by default. It may be contract-compliant lost-update protection.
8. **Are client-supplied `isAdmin` or `tenantId` fields a trusted permission source?** No. The server must derive them from verified identity.
9. **Is a `403` response enough to confirm data wasn't modified?** No. Write operations require checking side effects.
10. **If ZAP reports no alerts while only hitting `401/409`, can SAST findings be closed?** No. Restore auth/fixtures and reach the actual branches.
11. **Why must accounts and sessions be isolated?** To verify owner/tenant/role boundaries without mixing privileges across test identities.
12. **Must every DAST request return 2xx?** No. Proper negative security tests can receive `400/401/403/404/409/412` per contract.

## 19. Checklist Before Declaring REST Sequence Testing Complete

- [ ] Verified API contract for routes, methods, schemas, headers, and responses.
- [ ] Business state machine and pre/postconditions defined for each operation.
- [ ] Synthetic fixtures with sufficient dependent resources, owners/tenants, roles, and states.
- [ ] ALLOW sequences traverse the target functional branches.
- [ ] Steps use IDs, ETags, cursors, and jobIds **captured from real responses** where required by the contract.
- [ ] Accounts/tokens are isolated per user/role; role/tenant from request bodies is never trusted as an authority source.
- [ ] Owner ALLOW controls precede cross-owner/cross-tenant DENY cases.
- [ ] Tests cover field-level authorization, mass assignment, list/export/batch where supported by the API.
- [ ] For write operations, both responses and database/event/queue side effects are verified.
- [ ] Proper idempotency/retry/version handling; no unscheduled duplicate POSTs.
- [ ] Polling/async and pagination have budgets, checkpoints, and stop conditions.
- [ ] Create/update/cancel run only in isolated staging with fixture resets even on failure.
- [ ] ZAP shows evidence of reaching endpoints with valid sessions/states; not just importing OpenAPI and counting URLs.
- [ ] Semgrep/CodeQL guide source-to-sink and code-path prioritization; findings triaged against code + runtime.
- [ ] Tool errors, broken fixtures, and auth failures are not interpreted as “0 vulnerabilities”.
- [ ] Reports contain no raw bearer tokens/cookies/PII or public raw HARs.
- [ ] CI/CD gates cover policy coverage, workflow completeness, scanner health, and verified findings.

**Conclusion:** Effective REST API security testing requires more than URL lists and schemas: it requires building **well-defined relational data**, sending **business-ordered request sequences**, using **real received IDs and states**, and verifying **both ALLOW and DENY** via responses and postconditions. OpenAPI and ZAP expose the running API surface; Semgrep/CodeQL identify suspicious code paths; Playwright/API tests and isolated fixtures guide the scanner into the right branches. By measuring coverage across operations, roles, tenants, and state transitions and enforcing checks in CI/CD, teams reduce false negatives from invalid requests, cut triage false positives, and protect API boundaries as systems evolve.

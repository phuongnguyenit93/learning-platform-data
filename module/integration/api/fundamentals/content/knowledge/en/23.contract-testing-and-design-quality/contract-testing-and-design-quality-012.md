# Using Sandboxes and Sample Data to Test Real Integration Flows

An integration team can read OpenAPI carefully, craft valid HTTP requests, and pass unit tests, yet only when chaining operations into **a stateful journey** do critical issues appear: insufficient token scopes, missing sample entities, a newly created order not yet readable by another service, duplicate webhook deliveries, or a `POST` timing out after the server already persisted the order. Therefore, before connecting to production, developers need an authorized test environment containing business-realistic data and a way to verify real outcomes.

**A sandbox** is an integration environment dedicated to development and testing, typically isolated from production resources, using test credentials and synthetic data while simulating or running part of the real API behavior. Sandboxes let partners walk through multi-step flows, verify contracts, trigger error paths, and confirm how their systems behave. However, **a sandbox alone never proves production has identical data, permissions, load, latency, or infrastructure failures**.

The lesson **"Using Sandboxes and Sample Data to Test Real Integration Flows"** belongs to the **Contract Testing and Design Quality Evaluation** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module treats APIs as communication contracts between systems: understanding request–response and HTTP, exchanged data, errors, versioning, security, reliability, and performance to build fit-for-purpose integrations. Thus, "getting one request to succeed" is not the finish line; we need **end-to-end behavioral verification, covering both success paths and deliberate failures**.

Our running example is an **illustrative B2B Orders API**. Partner `Partner ERP` uses the sandbox to create orders, read statuses, confirm orders, receive webhooks, and reconcile state. Every URL, tenant ID, placeholder token, SKU, and limit here is **purely illustrative**, not credentials or parameters of any real service.

After this lesson, you can:

1. Distinguish sandboxes, mock servers, integration/staging environments, and production by realism, safety, and limits.
2. Design **sample datasets with realistic business relationships**, states, tenant permissions, and useful boundary values.
3. Execute an end-to-end test flow from credential setup, order creation, and status lookup through webhook handling and final state checks.
4. Verify authentication, authorization, validation, conflict, rate-limit, timeout, and idempotency error behaviors.
5. Write repeatable tests with bounded deadlines, seeding/cleanup, and zero dependence on leftover state from prior runs.
6. Separate what the sandbox verified from remaining risks that still require production-grade evaluation.
7. Establish evidence-backed integration acceptance criteria rather than relying on a "200 OK" screen alone.

## 1. Why Use a Sandbox Instead of Testing Directly on Production?

An innocent-looking API call can mutate real state unintentionally:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [{"sku": "SKU-A", "quantity": 2}]
}
~~~

On production, this request might book a real order, reserve inventory, trigger emails, generate invoices, or initiate payment. Repeatedly probing error paths, sending malformed payloads, or dropping connections on purpose can disrupt real customers and incur financial cost.

A sandbox establishes a safe testing boundary:

- Supports **synthetic customers, SKUs, orders, jobs, and transactions**.
- Issues dedicated testing tokens and scopes.
- Lets you send invalid payloads, simulate missing permissions, and retry safely without affecting real users.
- Lets you test webhooks against a test callback receiver.
- Provides documented mechanisms to reset or clean up data.
- Captures repeatable test evidence whenever SDKs or APIs change.

**A sandbox is not "production where anything goes".** It still enforces access boundaries, rate limits, data hygiene, abuse prevention, and cleanup policies.

## 2. Distinguishing Sandbox, Mock, Integration, Staging, and Production

Five environments are frequently conflated:

| Environment | Primary Purpose | Possible Realism | Key Limitations |
| --- | --- | --- | --- |
| **Mock server** | Verify request/response shapes before backend readiness | Static fixtures or rule stubs | Often lacks DB, real auth, or business side effects |
| **Partner sandbox** | Onboarding, API learning, controlled workflow tests | Real API, simulated dependencies, or hybrid | Data, quotas, and latency differ from production |
| **Integration environment** | Test interactions among services owned by the dev team | Real dependencies/containers/test services | May lack full edge gateways or external partners |
| **Staging / pre-production** | Validate release candidates and production-like config | Closer to production architecture | Data shapes and traffic patterns may still diverge |
| **Production** | Serve real business traffic | Actual operational behavior | Never a place for arbitrary fault probing or test mutations |

Labels are not standardized across vendors. One provider's sandbox merely replays static fixtures; another runs production backend code backed by an isolated database and payment simulator. **Inspect the sandbox's actual capabilities** rather than guessing from its name.

### Example of a Consequential Difference

A sandbox may return `201 Created` synchronously for all valid orders, whereas production uses async queues for certain order types. Integrators checking only `201` may fail to implement `202 Accepted` polling before go-live.

Conversely, a sandbox may deliberately enforce low quotas to protect shared resources. Hitting `429` in a sandbox does not imply production shares the same limit; clients must still implement `429` handling per the contract.

## 3. Three Layers of Evidence When Claiming "Sandbox Tested"

Avoid collapsing distinct evidence tiers:

1. **Requests transmit and parse cleanly**: HTTP method, URL, headers, and JSON match syntax.
2. **Contract compliance holds**: responses, statuses, errors, security, schemas, idempotency, and lifecycles match commitments.
3. **Business workflows converge properly**: final state, linked entities, webhooks, and downstream side effects align.

For example:

~~~text
POST /orders → 201
~~~

proves only that this specific request was accepted. It **does not prove**:

~~~text
GET /orders/{id} → right resource and tenant
Inventory reservation → applied exactly once
Webhook order.created → receiver verifies signature and stores durably
ERP local state → converges across retries and duplicates
~~~

If a sandbox omits Inventory or webhooks, test reports must state **only what was observed**, without claiming coverage of unsimulated components.

## 4. What Should a Well-Documented Sandbox Publish?

| Aspect | Information to Publish | Why It Matters |
| --- | --- | --- |
| Base URL | Host/region, TLS, and API version | Prevents accidentally calling production |
| Credentials | How test tokens, scopes, and rotation work | Enforces least privilege and avoids leaking secrets |
| Tenant model | Test tenant IDs, sample orgs, isolation | Enables BOLA and cross-tenant testing |
| Dataset | Fixed fixtures, seeding APIs, and reset hooks | Keeps tests repeatable |
| Behavior parity | Which components are real, mocked, or divergent | Prevents overconfident conclusions |
| Data retention | TTLs for orders, jobs, results, events, and cleanup | Stops tests breaking on expired or leftover data |
| Quotas | Rate limits, concurrent jobs, max body sizes | Guides realistic backoff logic |
| Time model | Real vs simulated clock, timezones, delays | Supports deadline and date-range testing |
| Webhooks | Callbacks, signing, retries, replays, and test triggers | Exercises asynchronous event handling |
| Async behavior | Queues, polling intervals, terminal states | Prevents premature success assumptions or hangs |
| Failure simulation | Supported ways to trigger errors safely | Covers negative paths reliably |
| Reset/support | Reset endpoints/procedures and support channels | Recovers corrupted test environments |
| Versioning | Matching specs, SDKs, and release versions | Prevents doc-vs-runtime mismatches |

Sandbox limitations **must be stated explicitly in documentation**, particularly when latency, payments, email/SMS, inventory locking, or production eventual consistency are not simulated.

## 5. Illustrative Architecture for a B2B Sandbox Flow

~~~mermaid
flowchart LR
    C["Partner Test Client"] --> G["Sandbox API Gateway"]
    G --> O["Orders Sandbox API"]
    O --> D[("Isolated Test DB")]
    O --> I["Inventory Simulator"]
    O --> X[("Durable Outbox")]
    X --> W["Webhook Dispatcher"]
    W --> R["Partner Test Receiver"]
    R --> P[("Partner Test Inbox")]
    P --> E["ERP Test Processor"]
    O --> Q["Order Status API"]
    C --> Q
~~~

A realistic sandbox may include:

- **Gateway** validating tokens and enforcing routes/rate limits.
- **Orders API** handling validation, idempotency, and state transitions.
- **Isolated database** storing test resources.
- **Inventory simulator** configured with stock levels.
- **Outbox/dispatcher** ensuring events survive commits reliably.
- **Partner test webhook receiver** verifying signatures, deduplication, and processing.
- **Status API** enabling reconciliation when events are delayed.

Not every sandbox implements every piece of this diagram. If the Inventory stub always answers "in stock", **you cannot rely on that sandbox to prove atomic stock locking under contention**.

## 6. Preparing Test Principals and Security Boundaries

Example test accounts:

| Principal | Tenant | Scopes | Purpose |
| --- | --- | --- | --- |
| `svc_order_writer_a` | `org_a` | `orders:create orders:read` | Create and read org A orders |
| `svc_order_reader_a` | `org_a` | `orders:read` | Verify read-only constraints |
| `svc_order_writer_b` | `org_b` | `orders:create orders:read` | Verify tenant isolation |
| `svc_webhook_admin_a` | `org_a` | `webhooks:manage` | Configure callbacks and replays |
| Expired/invalid token | None | None | Negative authentication tests |

These are **illustrative principals**. Actual bearer tokens, JWT claims, OAuth flows, and scope names are defined by the provider.

### Setup Steps

1. Confirm the base URL targets **sandbox**, never production.
2. Provision or obtain test tenants and principals through approved onboarding channels.
3. Store credentials in a secrets manager or CI environment variables—never commit them to code.
4. Assign a unique test run identifier, such as `run_20261127_a1`, to tag created resources.
5. Seed fixtures strictly inside your assigned tenant/namespace.
6. Configure an HTTPS test webhook receiver if webhooks are supported.
7. Verify scopes and permissions before executing workflow tests.
8. Set test timeouts, retry budgets, and cleanup hooks.

**Never reuse production tokens in a sandbox** unless the provider explicitly designs for it; separating credentials prevents environment mix-ups and limits blast radius.

## 7. Designing Sample Datasets with Valid Business Relationships

A frequent onboarding snag: partners copy a sample JSON payload, yet **the referenced customer or SKU does not exist in the sandbox**. Calls return `404` or `422`, leaving developers unsure whether the bug lies in the API or the data.

Prepare a **cohesive relational dataset**:

| Fixture ID | Type | State | Testing Purpose |
| --- | --- | --- | --- |
| `cus_a_valid` | Customer | Active, belongs to org_a | Valid order creation |
| `cus_b_valid` | Customer | Active, belongs to org_b | Tenant isolation |
| `sku_a_in_stock` | SKU | Stock 20 in org_a | Happy path |
| `sku_a_out_of_stock` | SKU | Stock 0 in org_a | Business validation |
| `sku_a_discontinued` | SKU | Discontinued | State/rule violation |
| `ord_a_pending` | Order | Pending | Confirm/cancel transitions |
| `ord_a_confirmed` | Order | Confirmed | Read/reconciliation |
| `ord_a_cancelled` | Order | Cancelled | Terminal state rules |
| `ord_b_private` | Order | Belongs to org_b | Cross-tenant negative case |
| `job_a_running` | Async job | Running | Polling flow |
| `job_a_failed` | Async job | Failed | Terminal failure handling |
| `evt_a_duplicate` | Event | Redelivered with same event ID | Webhook deduplication |

Exact static IDs do not need to be identical across every environment. Use **logical fixture names** mapped dynamically to IDs returned during sandbox setup so tests survive resets.

### A Corrupted Fixture Must Not Cause "Fake Success"

If `sku_a_out_of_stock` accidentally gets reset to stock 20, the out-of-stock test should fail clearly for that reason. Never let tests replenish stock silently and still claim "out-of-stock handling passed".

## 8. Static Sample Data, Dynamic Data, and Sensitive Data

| Data Approach | Strengths | Risks / Limits |
| --- | --- | --- |
| **Static seed** | Easy to inspect; predictable boundary cases | Parallel runs may mutate shared state |
| **Factory/API-generated** | Each run gets isolated entities | More complex setup and cleanup |
| **Snapshot reset** | Restores environment to clean state | Resets can disrupt concurrent teams |
| **Synthetic generator** | Scales across sizes and variants | May create domain-nonsense inputs |
| **Anonymized production-like data** | Closer to real distributions | Re-identification risk; strict governance needed |
| **Mocked dependency data** | Easy to force error scenarios | Does not prove real dependency behavior |

A practical hybrid: **immutable core fixtures + run-scoped dynamic resources + configurable simulators**. This supports both edge-case testing and realistic flows with minimal contention.

### Data Safety Rules

- Prefer **purely synthetic data** clearly recognizable as test data.
- Never copy real customers, emails, phone numbers, card numbers, or production tokens into sandboxes.
- Use `example.com` for sample email addresses where appropriate.
- Never assume "anonymized" data carries zero re-identification risk.
- Enforce retention, access control, masking, and cleanup on sandboxes too.
- Whenever real-person data could be involved, obtain explicit legal basis and organizational approval.

Sandboxes often carry lighter monitoring than production; **never turn them into replicas of sensitive customer data**.

## 9. Include Both Valid Defaults and Boundary Values in Test Data

Suites that only submit "quantity 2, valid SKU" stay green forever without testing validation logic.

### Input Data Matrix

| Case | Sample Input | Expected Contract Behavior |
| --- | --- | --- |
| Valid | `quantity=2`, SKU in stock | Creates order |
| Empty list | `items=[]` | `422` validation error |
| Zero quantity | `quantity=0` | `422` validation error |
| Negative quantity | `quantity=-1` | `422` validation error |
| Exceeds max | `quantity=1000000` | Validation/limit error |
| Wrong type | `quantity="two"` | `400` or `422` per contract |
| Nonexistent SKU | `sku=unknown` | Business error, no order created |
| Insufficient stock | `sku_a_out_of_stock` | Conflict/validation per contract |
| Cross-tenant customer | `cus_b_valid` with org_a token | Safely rejected |
| Duplicate idempotency | Same key + same payload | Same logical outcome |
| Idempotency conflict | Same key + different payload | Clear error, no new order |
| Unicode | Accented Vietnamese text / valid emoji | Preserves encoding cleanly |
| Null vs absent | `deliveryNote=null` vs omitted | Matches published semantics |

Status codes above are **examples**; `409`, `400`, and `422` must align across the API spec, runtime, and tests. Never treat observed sandbox quirks as undocumented contract policy.

## 10. Seeding, Resetting, and Cleanup Belong in Test Design

A test depending on `ord_a_pending` becomes flaky the moment an earlier test confirms that order. Establish **who owns fixtures and who may mutate them**.

Example lifecycle:

~~~text
Start run R
  → Validate sandbox version/capabilities
  → Create isolated tenant namespace or tag R
  → Seed customers and SKUs
  → Create scenario orders/jobs/events
  → Execute tests and collect evidence
  → Verify side effects
  → Clean up created resources per policy
  → Record run outcome and residual artifacts
End run R
~~~

### Never Wipe Another Team's Data During Cleanup

On shared sandboxes, avoid unfiltered `DELETE /orders` or tenant-wide wipes unless operating inside a dedicated disposable tenant. Delete only resources created by **run R**, tracked via correlation tags or an explicit manifest.

### Cleanup Can Fail Too

Report `CLEANUP_PENDING` along with leftover resource IDs whenever deletion fails. Never swallow cleanup errors silently or let subsequent runs reuse dirty resources.

### Make Seeding Idempotent

Running a seed script twice should verify "fixture already exists in valid state" or create cleanly scoped instances rather than duplicating customers/SKUs and breaking queries. Stable IDs require clear naming and unique-key strategies.

## 11. Design the Integration Scenario Before Sending Requests

Avoid firing random requests to see what returns `200`. Write **structured scenarios specifying preconditions, execution steps, and exit criteria**.

A "Create and Confirm Order" scenario specification:

| Component | Details |
| --- | --- |
| Goal | Client creates an order, confirms it, and syncs state to ERP |
| Environment | Sandbox with Orders API, Inventory simulator, and webhooks |
| Principal | Service account in org_a with required scopes |
| Fixtures | Active customer, in-stock SKU, quantity 2 |
| Expected effects | One logical order, one reservation per contract, valid event |
| Triggers | POST create order and POST confirm |
| Observations | HTTP responses, GET order, webhook inbox, ERP test state |
| Stop condition | Order confirmed or terminal error with clear cause |
| Failure branches | Validation/auth/idempotency errors, timeouts, delayed webhooks |
| Cleanup | Delete dynamic fixtures or apply short TTL |
| Evidence | Request IDs, order ID, version, event ID, normalized timestamps |

### Given–When–Then Table

~~~gherkin
Feature: Create and confirm an order in sandbox
  Scenario: Create an order with an in-stock SKU
    Given tenant org_a has customer cus_104 and sufficient stock for SKU-A
    And the client holds a token with orders:create and orders:read
    When the client sends POST /v1/orders with a fresh Idempotency-Key
    Then the API returns 201 and a valid Location header
    And GET on Location returns the same order ID
    And the order state satisfies the contract
~~~

This template captures intent; runnable tests bind steps to real sandbox endpoints, fixtures, and assertions.

### Separate Preconditions from Test Conclusions

If the customer fixture belongs to the wrong tenant, do not let a `403` lead you to file a bug against order-creation logic. Verify seeding prerequisites before measuring target endpoints.

## 12. Step 1 — Send POST to Create an Order in the Sandbox

Request with full integration context:

~~~http
POST /v1/orders HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: run_20261127_a1-create-001
X-Correlation-Id: run_20261127_a1

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ],
  "clientReference": "run_20261127_a1-order-001"
}
~~~

`clientReference` and `X-Correlation-Id` are **assumed to be supported by this illustrative API**; never invent fields or headers and expect a real backend to understand them unless documented.

Illustrative response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517
X-Request-Id: req_82a

{
  "id": "ord_517",
  "status": "pending",
  "version": 1,
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-A", "quantity": 2}
  ]
}
~~~

### Illustrative cURL Command

~~~bash
curl --request POST \
  "https://sandbox-api.example.com/v1/orders" \
  --header "Authorization: Bearer YOUR_SANDBOX_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --header "Idempotency-Key: run_20261127_a1-create-001" \
  --data '{
    "customerId":"cus_104",
    "items":[{"sku":"SKU-A","quantity":2}],
    "clientReference":"run_20261127_a1-order-001"
  }'
~~~

Replace `YOUR_SANDBOX_TOKEN` and fixtures with provisioned sandbox credentials and data. **Never send requests to illustrative example URLs against real services.** Keep real tokens out of source code, logs, and shared docs.

### What to Assert

- Status code matches contract (`201` here).
- `Location` points to a dereferenceable resource.
- Body includes `id` and `status` with valid types and semantics.
- `customerId` matches the request and tenant scope.
- One logical order was created; do not infer Inventory finalized from `201` while the workflow remains `pending`.
- Request ID is captured for tracing failures.

## 13. Step 2 — GET and Reconcile Resource State

After receiving `ord_517`, fetch it:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_517-v1"

{
  "id": "ord_517",
  "status": "pending",
  "version": 1,
  "customerId": "cus_104"
}
~~~

Verify **cross-operation consistency**:

1. IDs in `Location` and the POST body identify the exact same order.
2. An org_a resource is readable with an org_a token.
3. An org_b resource cannot be read with an org_a token.
4. `version`/`ETag` follow published provider semantics.
5. Post-creation state aligns with expectations rather than checking only "GET returns 200".

### Watch Out for Eventual Consistency

Some APIs write to a primary store and read from replicas or search indexes. Right after `201`, `GET` may briefly miss the entity **when the contract does not guarantee read-after-write consistency**.

Accordingly, tests should:

- Check whether immediate reads are promised by contract.
- If eventual consistency is documented, poll with a **bounded deadline, backoff, and jitter**.
- Avoid treating an instant `404` as permanent failure or creating duplicate orders right away.
- Avoid unbounded retries or masking breaches of consistency SLOs.
- Use versions or update watermarks so stale snapshots are rejected.

Never paper over a failure with an arbitrary `sleep(10)` without verifying documented consistency bounds.

## 14. Step 3 — Execute Workflow State Transitions

Suppose newly created sandbox orders start in `pending` and require an explicit confirmation call:

~~~http
POST /v1/orders/ord_517/confirmations HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-token-with-orders-confirm-scope>
Content-Type: application/json
Idempotency-Key: run_20261127_a1-confirm-001

{"requestedBy": "integration-test"}
~~~

Sample response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_517",
  "status": "confirmed",
  "version": 2
}
~~~

Under this **illustrative contract**, confirmation completes synchronously. If a real service confirms asynchronously with `202`, transition to polling the operation resource instead of treating `202` as `confirmed`.

### Evidence to Collect

- Token carries genuine confirmation permissions for this order.
- Operation moves state cleanly from `pending` to `confirmed`.
- Subsequent `GET /orders/ord_517` reflects the updated status and version.
- Repeating the confirmation request handles idempotency or state conflict consistently per contract.
- Inventory simulator records a reservation per sandbox policy.
- Zero unintended mutations outside tenant org_a.

### Negative Branch

Try confirming `ord_a_cancelled` or an order owned by tenant B. Contracts may specify `409` for invalid states and `403`/`404` for unauthorized access. Crucially, invalid requests must leave DB state untouched.

## 15. Step 4 — Receive Webhooks Using a Durable Test Receiver

When the sandbox emits `order.confirmed` webhooks, partners need a real callback endpoint to test behavior outside synchronous request–response.

~~~mermaid
sequenceDiagram
    participant C as Partner Client
    participant O as Orders Sandbox
    participant W as Webhook Dispatcher
    participant R as Partner Test Receiver
    participant I as Receiver Inbox
    C->>O: POST confirmation
    O-->>C: 200 confirmed
    O->>W: Persist event
    W->>R: POST order.confirmed
    R->>R: Verify signature + subscription
    R->>I: Idempotent insert + COMMIT
    R-->>W: 204 No Content
    C->>O: GET /orders/{id} for reconciliation
    O-->>C: Confirmed v2
~~~

Illustrative webhook payload:

~~~http
POST /callbacks/orders HTTP/1.1
Host: partner-test.example.com
Content-Type: application/json
X-Webhook-Timestamp: 2026-11-27T09:02:00Z
X-Webhook-Signature: <signature>

{
  "eventId": "evt_717",
  "eventType": "order.confirmed",
  "tenantId": "org_a",
  "resource": {"type":"order","id":"ord_517"},
  "resourceVersion": 2,
  "occurredAt": "2026-11-27T09:01:59Z"
}
~~~

**`X-Webhook-Signature` is an illustrative header name**; follow the real provider's signature algorithm verbatim. Never compare signatures loosely or trust callbacks purely based on path URL.

### What Should the Test Receiver Do?

1. Enforce payload size limits and processing timeouts.
2. Verify signatures over the raw body bytes and match the right subscription/tenant.
3. Validate minimal envelope fields, including event ID, type, and version.
4. Persist the event into a **durable inbox** with an appropriate unique key.
5. Return `2xx` only after committing if acknowledgment promises durable acceptance.
6. Have an internal worker apply updates idempotently with version guards.
7. Record event IDs, delivery attempts, and timestamps in redacted audit logs.

Never stop at checking "the callback endpoint was hit". Track **which events arrived, how many times, which version applied, and final local state**.

## 16. Step 5 — Verify Business Outcomes and Reconcile Independently

After confirming and receiving callbacks, cross-check at least two independent observation sources:

| Source | Expected Value |
| --- | --- |
| Orders Sandbox GET | `ord_517 status=confirmed version=2` |
| Partner webhook inbox | Event ID `evt_717` received and verified |
| Partner ERP test state | `ord_517 status=confirmed sourceVersion=2` |
| Inventory simulator | Exactly one reservation per contract |
| Audit/correlation | All steps share logical run/request IDs |
| Test cleanup manifest | Lists all created resource IDs |

An E2E test must not stop at "webhook returned `204`" when the business goal is updating ERP state. A receiver might ACK after inbox persistence while its downstream worker silently fails.

### Separate HTTP Success from Business Success

- `POST confirmations 200` confirms the HTTP transition succeeded per contract.
- Webhook callback `204` may only prove **durable inbox persistence**.
- Final ERP test state holds only once workers apply the event and reconcile.
- Source API state may advance concurrently; version guards keep stale events from overwriting newer state.

If ERP state mismatches, mark the test failed or `reconciliation pending` per policy—never mark it passed purely on the first two HTTP responses.

## 17. Exercise Negative Scenarios Directly in the Sandbox

Sandboxes are ideal for sending **deliberately invalid synthetic inputs** without harming production users.

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Missing token | Omit `Authorization` | `401` per auth contract |
| Expired token | Use expired test token | `401`; client stops unbounded retries |
| Wrong scope | Call POST with reader token | `403`/`404` per policy |
| Cross-tenant access | org_a token reads org_b order | Neither exposes nor alters resource |
| Malformed JSON | Truncate closing brace | `400` with safe error body |
| Missing required field | Omit `customerId` | Validation error |
| Wrong data type | `quantity="x"` | Validation error without silent coercion |
| Zero quantity | `quantity=0` | Business validation error |
| Out-of-stock SKU | Use out-of-stock fixture | Conflict/business error |
| Already cancelled order | Attempt confirmation | State transition rejected |
| Unsupported method | Send `PUT` on unsupported route | `405`/`Allow` per HTTP |
| Unsupported media type | `Content-Type: text/plain` | `415` where applicable |
| Quota exceeded | Use official sandbox trigger | `429` and backoff behavior |
| Payload too large | Exceed documented limit | `413` if declared |

Never flood shared sandboxes with unlimited traffic just to trigger `429`. Rely on **provider-supported failure triggers/configurations**, or dedicated controlled environments.

### Verify Side Effects Stay Clean on Errors

A cross-tenant request might return `403` yet accidentally mutate the database before running authorization. Negative tests must assert **no unauthorized state changes**, events, or reservations occurred.

## 18. Duplicate Requests: Testing Idempotency in the Sandbox

A high-value test for `POST /orders`:

~~~text
Request A:
  key=order-intent-K
  payload=P
  → order ord_517

Request B:
  key=order-intent-K
  payload=P
  → same logical order ord_517 per contract

Request C:
  key=order-intent-K
  payload=Q != P
  → conflict/validation error per contract
~~~

Assertions:

- Requests A and B never create two logical orders.
- Reservations, payments, and events are never duplicated.
- Request C returns a stable error code/body without silently creating an order from payload Q.
- Keys scope properly by tenant, operation, and principal per contract.
- Post-TTL expiration behavior is documented and tested in a suitable environment.

### Never Call Again with a Fresh Key to "Test Retries"

A new key signals a **new business intent**, making a second order legitimate. Duplicate-prevention tests must **reuse the exact key for the same logical intent** and compare business outcomes rather than HTTP status codes alone.

### Testing Concurrency

Where permitted within sandbox quotas, issue two concurrent POSTs sharing the same key. This exercises DB unique constraints and transactions, though avoid high-volume loads on shared sandboxes; run heavy concurrency suites in team-owned integration stacks.

## 19. A Timeout Does Not Prove an Order Was Not Created

Scenario to simulate deliberately:

~~~mermaid
sequenceDiagram
    participant C as Partner Client
    participant G as Sandbox Gateway
    participant O as Orders Sandbox
    participant D as Test DB
    C->>G: POST /orders + key K
    G->>O: Forward
    O->>D: COMMIT order ord_517
    D-->>O: Success
    Note over G: Delay/drop response after commit
    G-->>C: 504 or dropped connection
    C->>G: Retry with same key K & payload
    G->>O: Idempotency lookup
    O-->>C: Same logical order per contract
~~~

**Catch:** if a sandbox fault switch merely returns `HTTP 504` before calling backend logic, the test never tests **commit followed by lost response**. True verification needs an authorized post-commit fault-injection hook or a controllable integration harness.

If the sandbox lacks post-commit fault hooks, record `"failure-after-commit unverified in sandbox"` and cover it in team-owned integration/fault tests. **Never disrupt shared infrastructure just to induce errors.**

### A Common Client Pitfall

Clients often catch `TimeoutError` and synthesize `statusCode=504`. In reality, client-side timeouts produce **no HTTP response at all**—a transport error distinct from gateway `504`. SDKs must distinguish both when deciding retry and reconciliation steps.

## 20. Rate Limits and Backoff: Use Safe Simulation Hooks

When sandboxes enforce principal quotas, verify client handling of `429 Too Many Requests` and `Retry-After` if published.

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "API rate limit exceeded",
  "status": 429
}
~~~

Clients should:

- Parse `Retry-After` in both integer-seconds and HTTP-date formats.
- Wait at least the server-indicated interval when required by policy.
- Apply jitter **without firing earlier than permitted**.
- Bound total attempts and end-to-end deadlines.
- Prevent layered retries across SDKs, gateways, and workers from amplifying load into retry storms.
- Halt cleanly with clear diagnostics once retry budgets exhaust.

### Layered Verification

- **Unit:** retry scheduler computes delays, caps, and deadlines accurately.
- **Contract:** sandbox/provider matches status and header contracts.
- **Integration:** real HTTP client parses `Retry-After` and schedules delays.
- **Controlled E2E:** rate-limit encounters recover cleanly without breaking business outcomes.

Never assume sandbox quotas match production limits. Verify **contractual behavior and client resilience**, not exact numeric quotas observed once.

## 21. Testing Asynchronous Tasks: From `202` to Terminal Outcome

Some operations cannot finish inside one HTTP request, such as large exports or bulk imports:

~~~http
POST /v1/export-jobs HTTP/1.1
Host: sandbox-api.example.com
Authorization: Bearer <sandbox-token-with-export-scope>
Content-Type: application/json
Idempotency-Key: run_20261127_a1-export-001

{
  "reportType": "orders",
  "format": "csv",
  "filter": {"status": "confirmed"}
}
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json

{
  "id": "job_901",
  "status": "queued",
  "polling": {"suggestedIntervalMs": 3000}
}
~~~

`202 Accepted` indicates only task admission; **it never proves job success**.

### Test Steps

1. Extract `jobId` from the body or `Location`.
2. Poll `GET /v1/export-jobs/job_901` within a client wait budget.
3. Expect documented non-terminal states: `queued`, `running`, `retrying`, or safe fallback states.
4. Stop on **any terminal state**: `succeeded`, `failed`, `cancelled`, or `timed_out` per API.
5. On `succeeded`, fetch the download artifact and validate contents/permissions.
6. On `failed`, assert safe error codes and **do not** attempt downloading results.
7. Verify job/artifact TTLs, tenant permissions, and cleanup.
8. Treat `GET status 200` solely as **status read success**, never job completion.

### Four Distinct Clocks Not to Confuse

| Duration | Meaning |
| --- | --- |
| **Per-request timeout** | Max wait for a single HTTP GET/POST |
| **Client wait deadline** | Total budget the client/test spends polling for completion |
| **Job execution deadline** | Max time the backend allows an async job to run |
| **Result artifact TTL** | How long output stays downloadable post-completion |

Sandboxes typically complete jobs faster than production. Tests should exercise **meaningful states and bounds** rather than assuming production exports always finish in 3 seconds.

## 22. Duplicate, Out-of-Order Webhooks, and Lost Responses: Beyond Happy Paths

Suppose a provider emits:

~~~text
evt_21: order.created, version 1
evt_22: order.confirmed, version 2
evt_23: order.cancelled, version 3
~~~

The receiver might receive:

~~~text
1. evt_23 (v3)
2. evt_21 (v1)
3. evt_22 (v2)
4. evt_22 (v2) a second time, different deliveryId
~~~

Receivers applying state strictly by **arrival order** corrupt final state. Verify:

- Deduplication by canonical event identity within proper tenant/subscription scope.
- Version-guarded updates: v1/v2 never overwrite v3.
- Re-delivered identical event IDs produce zero duplicate business effects.
- Signatures verified on **every delivery attempt**.
- When the receiver commits its inbox yet its `204` response drops, sender retries cause zero duplicate side effects.
- Post-ACK worker failures route cleanly to internal retries/DLQ.

### Replay Tests Must Distinguish Event vs Delivery Identity

~~~json
{
  "eventId": "evt_22",
  "deliveryId": "del_099",
  "eventType": "order.confirmed",
  "resourceId": "ord_517",
  "resourceVersion": 2
}
~~~

During replays, original `eventId` and `resourceVersion` remain unchanged per contract, whereas `deliveryId`, `sentAt`, and signatures vary. Consumers deduplicating on `deliveryId` mistakenly re-apply replayed events.

### Triggering Scenarios in Sandboxes

Use official test-event triggers, replay APIs, programmable receiver errors, or provider-backed fault injection. If the sandbox cannot reorder events, move reordering checks to integration suites backed by test queues. **Never assume unadvertised sandbox guarantees.**

## 23. Missed Webhooks: Testing Reconciliation, Not Just Callback Retries

Partners can stay offline past retry/replay windows. Relying purely on webhooks leaves ERP state incomplete.

Illustrative recovery workflow:

~~~mermaid
flowchart TD
    A["Test receiver offline"] --> B["Provider creates/updates orders"]
    B --> C["Receiver recovers"]
    C --> D{"Events still replayable?"}
    D -->|"Yes"| E["Replay / read change feed from checkpoint"]
    D -->|"No"| F["Snapshot source state + delta catch-up"]
    E --> G["Version guard + dedup"]
    F --> G
    G --> H["Compare source vs ERP state"]
    H --> I["Commit checkpoint + record evidence"]
~~~

Tests should check:

1. Receiver stays offline for a **sandbox-supported window**.
2. Events fire and provider tracks delivery state clearly.
3. Upon recovery, missed events replay or reconcile via authoritative GET/feed APIs.
4. Consumer handles duplicates/reordering without regressing state.
5. Expired retention cursors yield clear errors and documented full-resync paths.
6. Snapshot and change-feed checkpoints align cleanly where specified.
7. Final ERP state matches authoritative source truth.

### Retention Test Limits

If a sandbox retains events for 24 hours while production keeps 7 days, sandbox replays prove the **reconciliation mechanism**, not exact production retention limits. Document the exact tested window.

## 24. Simulating Payments and External Dependencies Without Real Charges

Many sandboxes connect to payment, notification, tax, or shipping simulators supporting **deterministic triggers**.

Illustrative synthetic payment scenarios:

| Fixture Key | Simulated Condition | Client Expectation |
| --- | --- | --- |
| `pay_test_success` | Payment succeeds | Order transitions forward per workflow |
| `pay_test_declined` | Payment declined | Surface business failure without infinite retries |
| `pay_test_pending` | Authorization pending | Poll or await webhook per contract |
| `pay_test_timeout_before_commit` | Failed before commit | Retry according to policy |
| `pay_test_timeout_after_commit` | Committed but response lost | Reconcile status using idempotency |
| `pay_test_duplicate_callback` | Duplicate webhook | Only one valid business effect |
| `pay_test_refund_failed` | Refund rejected | Workflow enters clear error state |

These are **custom lesson identifiers**, not test cards or parameters of any real payment gateway. Use only triggers documented by the connected sandbox; never generate or test with real card numbers.

### Realism Questions to Ask

- Does the simulator validate payloads as strictly as production?
- Does it exercise real idempotency and duplicate delivery?
- Does it persist state or return canned stateless JSON?
- Can it simulate **post-commit network faults** rather than pre-handler `503`s?
- Does it support async settlement, chargebacks, or refund lifecycles?
- Does it match production schemas, error codes, and API versions?
- Are simulator data and credentials strictly isolated from production?

Overly simplistic stubs help UI development yet **fail to prove monetary workflows or transactional consistency**.

## 25. Time in Sandboxes: Clocks, Timezones, and Deadlines

Real integrations depend heavily on time:

- `createdAt` and `updatedAt`.
- Token expiration.
- Idempotency key TTLs.
- Delivery windows.
- `Retry-After` thresholds.
- Reporting date filters.
- Job and artifact expiration.
- Timestamped webhook signatures.

Tests tied to wall-clock time or local timezones drift unpredictably between runs.

### Practical Rules

1. **Format sample data in explicit UTC/offsets** per contract.
2. Convert to user timezones strictly at UI/presentation layers where appropriate.
3. Track in-process wait deadlines using **monotonic clocks**, not wall-clock time.
4. Inject **mocked clocks** inside unit/integration suites for expiration math.
5. Never assume a shared sandbox lets callers shift system time globally.
6. Test inclusive/exclusive boundaries on date-range queries explicitly.
7. Account for second vs millisecond precision and timezone serialization.
8. Never compute timeouts by subtracting timestamps across unsynchronized hosts.

### Date-Range Query with Explicit Contract

~~~http
GET /v1/orders?createdFrom=2026-11-01T00%3A00%3A00Z&createdTo=2026-12-01T00%3A00%3A00Z HTTP/1.1
~~~

Guides must clarify whether `createdFrom` and `createdTo` are inclusive or half-open `[from, to)`, because boundary mismatches omit or double-count midnight events. Follow the API's declared semantics strictly.

## 26. Automating End-to-End Journeys Without Fixed Sleeps

Test runners can isolate state using `run_id` across sequential API calls.

Illustrative Python-style skeleton:

~~~python
def run_order_sandbox_journey(client, fixtures, receiver, run_id):
    """Illustrative skeleton: client/fixtures/receiver are undefined abstractions."""
    token = fixtures.token("org_a_writer")
    customer_id = fixtures.customer("org_a_active")
    sku = fixtures.sku("org_a_in_stock")

    intent_key = f"{run_id}-create"
    created = client.create_order(
        token=token,
        idempotency_key=intent_key,
        customer_id=customer_id,
        items=[{"sku": sku, "quantity": 2}],
    )
    assert created.status_code == 201
    order_id = created.json()["id"]

    order = client.get_order(token=token, order_id=order_id)
    assert order.json()["id"] == order_id

    # Test confirmation only when principal and contract permit.
    confirm_token = fixtures.token("org_a_confirmer")
    confirmed = client.confirm_order(
        token=confirm_token,
        order_id=order_id,
        idempotency_key=f"{run_id}-confirm",
    )
    assert confirmed.status_code == 200

    source = client.get_order(token=token, order_id=order_id)
    assert source.json()["status"] == "confirmed"

    event = receiver.await_matching_event(
        order_id=order_id,
        event_type="order.confirmed",
        deadline_seconds=30,
    )
    assert event["resourceVersion"] == source.json()["version"]
    assert receiver.business_state(order_id) == "confirmed"
~~~

This is **pedagogical Python-like pseudocode**: `client`, `fixtures`, `receiver`, and HTTP helpers are abstract stubs and cannot execute as written. Adapt assertions to your sandbox contract, especially if confirmation is async.

### Wait With a Bounded Deadline

Helper avoiding blind `sleep(5)`:

~~~python
from time import monotonic, sleep

def wait_for_condition(check, *, timeout_seconds=30, interval_seconds=0.5):
    deadline = monotonic() + timeout_seconds
    while monotonic() < deadline:
        value = check()
        if value:
            return value
        sleep(min(interval_seconds, max(0, deadline - monotonic())))
    raise TimeoutError("Test condition did not become true")
~~~

Respect minimum polling intervals and `Retry-After` directives when present; the snippet illustrates **bounded test waiting**, not production SDK retry backoff. When deadlines expire, **fail with rich diagnostics** instead of hanging forever.

## 27. Multi-User Sandboxes: Isolate Both Tenants and Individual Runs

Shared sandboxes often serve multiple partners and CI runners simultaneously. Enforce two isolation tiers:

- **Tenant isolation:** org_a data is unreadable and immutable to org_b.
- **Test-run isolation:** concurrent run R never corrupts entities read by run S.

### Helpful Practices

- Dedicated integration-test tenants if supported.
- Dynamically created entities tagged with `run_id` and traceable references.
- Unique idempotency keys **per distinct logical intent**.
- Zero sharing of mutable order fixtures across parallel suites.
- Ownership-verified cleanup via manifests plus data TTLs.
- Rate-cap concurrent jobs/webhooks so runs never starve other sandbox users.
- Filter receiver callbacks strictly by subscription, tenant, order ID, and run ID.

### An Easily Missed Test Bug

Two tests create orders using `Idempotency-Key: demo-001` under the same principal. Test two gets replayed test one's order and falsely marks order creation green. Keys must remain **identical across retries of one intent** yet **unique across distinct logical intents**.

## 28. Testing Concurrency Without Overwhelming Shared Sandboxes

Concurrency proves unique constraints, transition locking, and duplicate prevention. Yet unthrottled stress testing against shared public sandboxes is inappropriate.

Tier environments cleanly:

| Objective | Preferred Environment |
| --- | --- |
| Two POSTs with identical idempotency key | Sandbox if permitted, or isolated integration stack |
| Concurrent updates sharing ETag/`If-Match` | Sandbox using isolated dynamic test resource |
| Confirm vs cancel race | Controlled integration/fault harness, targeted E2E |
| 10,000 concurrent callers | Dedicated performance/stress environment |
| Multiple webhook workers handling one event | Integration tests against a real inbox DB |
| Connection pool exhaustion | Monitored staging/perf environment |

Effective concurrency tests assert **invariants**, not merely "many requests got 200". Two simultaneous confirmations must yield at most one payment capture when the contract forbids duplicates.

### Watch Out for Early Rate Limiting

If the sandbox gateway rejects requests with `429` before reaching backend handlers, no database race actually ran. Separate **gateway throttling** from **backend concurrency correctness**.

## 29. Sandbox Contract Tests: Validate Runtime Behavior, Not Only cURL Examples

Sandboxes can serve as targets for runtime provider conformance suites:

~~~text
Approved OpenAPI
    +
Request/response fixtures
    +
Sandbox implementation
    ↓
Validate HTTP status, media type, headers, schemas
    +
Business scenario assertions
~~~

Be careful: generic validators produce misleading noise if the sandbox contains **intentional differences** from production. Track explicit versioned profiles or deviation lists.

### Valuable Runtime Checks

- `POST /orders` enforces schemas and `Idempotency-Key`.
- `201` supplies `Location` and spec-compliant body fields.
- `GET /orders/{id}` matches scope and representation.
- `422` emits Problem Details/error codes per spec.
- `401`/`403` never disclose resource details or PII.
- Legacy SDKs decode new enums and optional fields per compatibility policy.
- `429 Retry-After` and `503` align with retry guidance.
- Async operations return `202` with pollable job URIs.

**A valid OpenAPI file never proves the sandbox or production server conforms to it.** Execute suites against live runtime implementations.

## 30. SDK and Client Versions: Verify Bidirectional Compatibility

Suppose the provider rolls out v2 adding `fulfillmentChannel`. Sandboxes may allow switching profiles/versions to verify the compatibility matrix:

| | Server v1 | Server v2 |
| --- | --- | --- |
| **Client v1** | Baseline | Backward compatibility |
| **Client v2** | Fallback during rolling deploy | New functionality |

Common failure modes:

- Strict v1 JSON parsers reject additive fields.
- v2 clients call new endpoints hitting un-upgraded servers/regions.
- New enums cause legacy clients to misinterpret states.
- Omitted optional fields pick up unexpected defaults altering behavior.
- Sandbox schemas diverge from actual production releases.
- Adapters re-serialize JSON and drop unknown properties.

### Fixture Scenario Across SDK Versions

Decode identical order fixtures with both SDK v1 and SDK v2, testing payloads **with** and **without** new fields. Legacy clients receiving unknown enums must safely fall back instead of triggering dangerous auto-confirm or refund actions.

Sandboxes effectively expose parser and workflow skew. **Testing only new SDKs against new servers never establishes backward compatibility.**

## 31. Sandbox Test Results Must Serve as Reproducible Evidence

A spreadsheet cell reading `"PASS"` hides **what ran, against which build, and with which fixtures**. Capture enough context for independent triage and replay:

~~~json
{
  "testRunId": "run_20261127_a1",
  "environment": "orders-sandbox",
  "apiContractVersion": "1.2.0",
  "clientSdkVersion": "2.3.1",
  "tenantAlias": "org_a_test",
  "scenarioId": "create-confirm-order",
  "result": "PASSED",
  "startedAt": "2026-11-27T09:00:00Z",
  "finishedAt": "2026-11-27T09:00:25Z",
  "resources": {
    "orderId": "ord_517",
    "eventIds": ["evt_717"]
  },
  "assertions": {
    "createStatus": "PASSED",
    "resourceReadBack": "PASSED",
    "confirmation": "PASSED",
    "webhookInbox": "PASSED",
    "erpConvergence": "PASSED"
  },
  "limitations": [
    "Inventory sandbox uses a deterministic simulator",
    "No production-scale load was exercised"
  ]
}
~~~

This is an **illustrative report template**, not a mandatory standard JSON schema. Versions, timestamps, and IDs are synthetic examples.

### Collect Minimum Reproducible Evidence Without Leaking Secrets

Record:

- Test, run, and scenario IDs.
- API, SDK, and contract versions plus target environment.
- HTTP status and error code (when failing).
- Request/correlation IDs and test resource IDs.
- Per-assertion pass/fail status and root cause.
- Retry counts, deadlines, and final outcome.
- Simulator/mock caveats and unsimulated dependencies.
- Cleanup status and any leftover test artifacts.

**Never dump bearer tokens, webhook secrets, full card numbers, or raw PII** into bug reports. Redact stored request/response bodies and set retention limits.

### Distinguish Failed Cases from Unverified Cases

Use explicit result states:

| Result | Meaning |
| --- | --- |
| **PASSED** | Assertions ran and succeeded |
| **FAILED** | Assertions ran and failed |
| **BLOCKED** | Missing token, fixture, or capability prevented execution |
| **SKIPPED** | Explicitly not applicable with stated rationale |
| **INCONCLUSIVE** | Insufficient evidence (e.g., lost connectivity mid-run) |
| **CLEANUP_PENDING** | Flow may have passed yet resources remain to clean up |

Never count `BLOCKED` inside `PASSED` stats. If the sandbox lacks post-commit fault injection, mark resiliency **unverified** instead of claiming pass.

## 32. Observability to Isolate Client, Gateway, Backend, and Simulator Faults

Requests traverse multiple hops:

~~~mermaid
flowchart LR
    A["Partner SDK"] --> B["DNS / TLS / Gateway"]
    B --> C["Orders Handler"]
    C --> D["DB / Queue"]
    C --> E["Inventory Simulator"]
    D --> F["Webhook Dispatcher"]
    F --> G["Partner Receiver"]
~~~

A `504` may originate at the gateway, whereas a client connect timeout fires **before hitting the service at all**. Sandboxes need clear trace signals so teams triage accurately.

### Useful Observation Checkpoints

| Hop | Evidence |
| --- | --- |
| Client | Request ID, endpoint, attempt count, timeout, exception class |
| Gateway | Route, status, upstream duration, auth outcome |
| API | Validation/authz decision, business rule result, resource ID |
| DB/queue | Transaction commit/rollback, outbox row |
| Simulator | Scenario ID, configured stub response |
| Webhook sender | Event ID, delivery attempt ID, HTTP delivery code |
| Receiver | Signature check, inbox commit, business state |
| Reconciliation | Source version, local version, drift/repair status |

If a client sees `504` while the Orders DB already committed the row, you have observed a **post-commit timeout**, ideal for checking idempotency recovery.

### Correlation IDs Do Not Substitute for Authorization

Client-supplied `X-Correlation-Id` helps stitch logs together, yet backends must never derive tenant or permissions from it. Treat it purely as untrusted tracing metadata, validating length and sanitizing before logging.

## 33. Sandbox Limitations Must Appear in Test Conclusions

Common divergences between sandboxes and production:

| Dimension | Typical Sandbox Behavior | Cannot Predict About Production |
| --- | --- | --- |
| Latency | Fast under light load | p95/p99 latency under real traffic |
| Database | Small unfragmented tables | Query plans and lock contention at scale |
| Inventory | Always available or rule stubs | Multi-warehouse contention races |
| Payments | Canned scenario responses | Real settlement, disputes, reconciliation |
| Email/SMS | Suppressed or routed to test sink | Real deliverability and cost |
| Webhooks | Single worker or brief retries | Real volume bursts and reordering |
| Quotas | Tight caps or unmetered free tiers | Production rate tiers and noisy neighbors |
| IAM | Simplified test scopes | Full org policies and audit trails |
| Storage | Short artifact TTLs | Production retention and GC overhead |
| Regions | Single region | Multi-region failover and replication lag |
| Security | Synthetic tokens and test data | Real PII and credential blast radius |
| Rollouts | Uniform single version | Mixed versions during rolling updates |
| Data skew | Hundreds of clean items | Cardinality and weird edge records |

### Never Treat Shared Sandboxes as Default Load-Testing Targets

Measuring 50,000 RPS or intentionally killing brokers belongs strictly in **authorized, isolated load/chaos environments**. Public shared sandboxes serve multiple partners and are rarely provisioned for stress testing.

### Sandboxes Remain High Value Despite Imperfect Parity

They validate **contract consumption, relational data linking, core workflows, and supported failure branches**, while clarifying which risks must be proven elsewhere. Valuable tests **state the exact boundaries of their evidence**.

## 34. From Sandbox Pass to Production Readiness: Remaining Gates

Maturity progression:

~~~mermaid
flowchart TD
    A["Sandbox: request/response + fixtures"] --> B["Contract/SDK compatibility"]
    B --> C["DB and queue integration/fault tests"]
    C --> D["Security review + cross-tenant tests"]
    D --> E["Staging E2E + controlled performance"]
    E --> F["Runbooks, alerting, quotas, rollback"]
    F --> G["Guarded production canary"]
    G --> H["Post-rollout monitoring and reconciliation"]
~~~

Some steps run in parallel depending on architecture, yet never skip unverified critical risks.

### Pre-Credential Readiness Questions

1. Does the client implement proper auth flows and minimal scopes?
2. Does code separate network/transport errors from HTTP error payloads?
3. Do all state-mutating POSTs implement idempotency or reconciliation?
4. Do clients respect backoff, per-call timeouts, overall wait deadlines, and terminal job states?
5. Does the webhook receiver enforce signature verification and durable deduplication?
6. Is there an operational runbook for dropped webhooks or expired cursors?
7. Are tenant data and PII guarded across requests, responses, logs, and caches?
8. Are active API and legacy SDK versions cross-tested for compatibility?
9. Does the integration handle documented production quotas and latency SLOs?
10. Are monitoring, alerting, support escalation, and rollback plans ready?

**Sandbox green is a milestone, not a guarantee against production incidents.**

## 35. Case Study: Every HTTP Step Passed Yet ERP Shows Wrong State

**Context:** Partner `org_a` creates and confirms an order in sandbox. `POST /orders` returns `201`; `POST /confirmations` returns `200`; webhook `order.confirmed` returns `204`. Dashboards show 100% green HTTP requests.

Yet Partner ERP still displays the order as `pending`.

### Hypotheses to Investigate

- Receiver returned `204` before committing its durable inbox and crashed.
- Receiver persisted the inbox row, but its background processor threw an error.
- An overlapping run shared the same order ID or tenant fixture.
- Event v2 applied first, then a delayed v1 event arrived and overwrote v2.
- Receiver deduplicated on `deliveryId` or dropped events prematurely.
- New event schema fields caused silent parser ignores with no alert.
- ERP adapter mis-mapped `confirmed` → `processing`.
- The E2E script asserted only callback HTTP 204 rather than ERP state.
- Reconciliation GET read an out-of-date replica and stalled.

### Structured Triage Steps

1. Query authoritative Orders API: confirm `ord_517 status=confirmed version=2`.
2. Inspect delivery logs: confirm `evt_717` delivered and acknowledged `204`.
3. Inspect redacted receiver inbox: verify `evt_717` presence and processing status.
4. Inspect worker logs, DLQs, and version guards.
5. Query Partner ERP test state via authorized API/storage.
6. Compare `sourceVersion` against local version; run reconciliation if supported.
7. Replay the identical event in the harness to verify idempotency.
8. Add a regression assertion checking final business state and store evidence.

### Lesson Learned

**"Every HTTP call returned 2xx" never defines "business integration succeeded".** Sandbox tests must assert convergence at both source and sink, especially across queues, webhooks, and async workers.

## 36. Case Study: Sandbox Created Orders Cleanly Yet Production Created Duplicates

**Context:** An integration team runs 100 happy-path passes in the sandbox; every `POST /orders` returns `201`. They declare order creation reliable.

In production, a gateway timeout occurs **after Orders commits**. Thinking the call failed, the client generates a fresh idempotency key and retries, resulting in two real orders and double inventory reservations.

### Blind Spots in the Test Plan

- Never tested unknown outcome after lost HTTP responses.
- Never verified reusing the same idempotency key per logical business intent.
- Never verified backend transaction and uniqueness constraints.
- Never asserted count of logical orders after retries.
- Lacked a reconciliation lookup flow on ambiguous failures.
- Sandbox only simulated pre-execution errors, omitting post-commit faults.

### Remediation Test Suite

| Layer | Scenario |
| --- | --- |
| Unit | Identical key+payload shares one intent; key+different payload triggers conflict |
| Integration | Two concurrent POSTs sharing one key produce a single DB record |
| Contract | Replay response, key-conflict error, and TTL documented and tested |
| Sandbox E2E | Create order, valid retry, GET reconciliation check |
| Fault injection | Commit then drop response; retry with identical key |
| Observability | Multiple request IDs link to one logical order and side effect |
| Runbook | Look up ambiguous outcomes before inventing new keys |

### Remaining Caveats

If the sandbox lacks a genuine **post-commit fault hook**, document clearly that post-commit tests ran in a separate integration stack. Never claim "tested 504 after commit" when you only configured the gateway to return `504` before forwarding.

## 37. Common Misconceptions When Testing in Sandboxes

| Misconception | Why It Fails | How to Handle It |
| --- | --- | --- |
| "Sandboxes are exact mini-productions." | Dependencies and data can be stubbed. | Read parity/deviation matrices carefully. |
| "Mock returning 201 proves DB persistence." | Mocks are frequently stateless. | Test real runtime and persisted readbacks. |
| "One working cURL finishes integration." | Omits workflows, errors, and side effects. | Test multi-step stateful end states. |
| "Sandbox tokens don't need security." | Still usable credentials subject to abuse. | Use secret stores and rotation. |
| "Synthetic data needs no authorization checks." | Tenant isolation is a system property. | Run cross-tenant negative tests. |
| "Copying production without names is safe." | Re-identification risks persist. | Prefer purely synthetic fixtures. |
| "Static ID fixtures stay in their initial state." | Concurrent runs mutate shared data. | Use resets, immutable seeds, or run isolation. |
| "Sharing one idempotency key across tests is easier." | Later runs replay prior test outputs. | Generate unique keys per logical intent. |
| "Retrying timeouts with a new key is safer." | Guarantees duplicate creation on post-commit drops. | Reuse key + reconcile state. |
| "HTTP 504 proves backend never committed." | Gateways time out after DB commits too. | Run post-commit fault-injection suites. |
| "GET immediately after POST always sees the entity." | Eventual consistency can delay readbacks. | Verify contract; poll within bounded deadlines. |
| "`sleep(10)` makes async tests reliable." | Both slow and flaky under load variance. | Use condition polling with deadlines. |
| "Webhook 204 means ERP updated cleanly." | Receiver might merely persist inbox rows. | Assert end-state convergence. |
| "Replaying events recreates business events." | Replays only re-notify delivery attempts. | Enforce event-ID/business idempotency. |
| "No webhook received means API skipped firing." | Callback URL, TLS, or signature bugs occur locally. | Check delivery reports and receiver logs. |
| "Hammering sandboxes proves load readiness." | Shared quotas throttle or break neighbors. | Use dedicated load environments. |
| "Sandbox quotas match production quotas." | Sandbox tiers are often intentionally small or relaxed. | Verify 429 handling; read production docs. |
| "Cursors are offsets we can increment." | Cursors carry opaque scope and TTLs. | Pass `nextCursor` verbatim per contract. |
| "PASS/FAIL totals tell the whole story." | Omits versions, fixtures, and coverage gaps. | Attach structured evidence and caveats. |
| "Treat BLOCKED by missing tokens as PASS." | No assertions actually ran. | Classify statuses honestly. |
| "Green sandbox skips security review." | Production IAM, PII, and traffic differ sharply. | Enforce multi-layer security reviews. |
| "Test data never needs cleanup." | Exhausts quotas and pollutes later suites. | Track manifests, TTLs, and cleanups. |
| "Testing one org_a user verifies authz." | Misses cross-tenant leakage. | Test across at least two distinct tenants. |
| "Passing with new SDK proves old SDK compatibility." | Legacy deserializers/enums may break. | Test client/server version matrices. |
| "Induce errors by attacking shared infra." | Impacts all concurrent sandbox tenants. | Use authorized fault-simulation triggers. |
| "All 2xx statuses mean valid business outcomes." | Async jobs and workers can fail after ACK. | Reconcile final authoritative states. |

## 38. Sandbox Testing Checklist: Preparation, Execution, and Wrap-Up

### Before Execution

- [ ] Confirmed **sandbox base URL**, API/SDK/contract versions, and simulator caveats.
- [ ] Obtained isolated least-privilege test credentials and stored them securely.
- [ ] Verified zero unauthorized production tokens, URLs, or personal customer data in tests.
- [ ] Provisioned at least two tenants and principals where isolation tests apply.
- [ ] Prepared customers, SKUs, order states, jobs, and events with valid business links.
- [ ] Confirmed deterministic reset, seeding, or run-scoped dynamic creation mechanisms.
- [ ] Scoped unique idempotency keys per logical intent to prevent cross-run collisions.
- [ ] Reviewed published retention, quotas, timeouts, callbacks, and cleanup rules.
- [ ] Confined all mutating side effects strictly to sandbox resources.
- [ ] Documented scenario specs: inputs, steps, expected states, error branches, and evidence.
- [ ] Logged known sandbox-to-production parity gaps in the test plan.

### Executing Happy Paths

- [ ] Sent requests with proper HTTP methods, URLs, media types, and credentials.
- [ ] Checked HTTP statuses, headers, and full response schemas—not just `2xx`.
- [ ] Captured returned resource/order IDs dynamically instead of hardcoding values.
- [ ] Verified created resources via `GET` or authoritative lookup APIs.
- [ ] Asserted resource status and version after every major transition.
- [ ] Polled async jobs to terminal state within explicit client wait budgets.
- [ ] Verified webhook signatures and durable inbox storage before accepting events.
- [ ] Reconciled final ERP/consumer state independently against provider responses.
- [ ] Asserted downstream business effects rather than counting HTTP responses alone.
- [ ] Recorded request/correlation IDs for troubleshooting in redacted logs.

### Executing Negative and Reliability Tests

- [ ] Tested missing tokens, insufficient scopes, cross-tenant IDs, and bad payloads.
- [ ] Asserted **zero unauthorized side effects** when negative requests fail.
- [ ] Tested same key + same payload and same key + different payload.
- [ ] Executed safe concurrent request tests within permitted sandbox limits.
- [ ] Distinguished HTTP `504` responses from HTTP-less transport timeouts.
- [ ] Tested recovery on **lost responses post-commit** in fault-enabled stacks.
- [ ] Verified `429`/`Retry-After`, exponential backoff, jitter, and total deadlines.
- [ ] Tested `failed`, `cancelled`, and `timed_out` jobs where supported.
- [ ] Tested duplicate webhooks, bad signatures, out-of-order arrivals, and replays.
- [ ] Tested missed-event recovery/cursor expiry or logged lack of sandbox support.
- [ ] Tested Unicode, `null`, empty strings, and timezone/date boundaries where relevant.
- [ ] Avoided unapproved stress testing on shared sandboxes.

### Post-Execution

- [ ] Reported statuses accurately as `PASSED`, `FAILED`, `BLOCKED`, `SKIPPED`, or `INCONCLUSIVE`.
- [ ] Linked test reports to API, SDK, spec versions, and run IDs.
- [ ] Archived reproducible evidence scrubbed of tokens, secrets, and PII.
- [ ] Explicitly highlighted mocked/simulated dependencies and unverified production risks.
- [ ] Cleaned up strictly run-owned resources per sandbox policy.
- [ ] Recorded leftover artifact manifests and ownership whenever cleanup failed.
- [ ] Added permanent regression cases whenever real bugs or incidents emerged.
- [ ] Scheduled follow-up integration, staging, performance, and security verifications.
- [ ] Based production promotion criteria on business outcomes and residual risk rather than raw pass counts.

## 39. Practice Scenarios: What to Test and What Data Is Required?

**Scenario A — Sandbox returns static hardcoded JSON.** A team claims order transactions are end-to-end verified because `POST /orders` returned `201`. Is that justified?

**Hint:** No. Static mock output proves nothing about DB persistence, Inventory, webhooks, or workflow state. Inventory real sandbox capabilities and test missing layers separately.

**Scenario B — Sample customer missing.** The quickstart references `cus_104`, yet `POST /orders` returns `404`. Fix the API or the fixture?

**Hint:** Verify prerequisites and tenant permissions, seed valid customer/SKU fixtures, or fix doc references before assuming backend bugs.

**Scenario C — Fixture contention.** Test A confirms `ord_pending`, causing Test B—which expects `pending` state—to fail. Solution?

**Hint:** Use immutable fixtures or run-scoped dynamic resources with proper isolation and cleanup; never let parallel suites share mutable orders.

**Scenario D — Two tenants.** User org_a guesses `ord_b_private` and gets `200` with org_b details. What defect is this?

**Hint:** Broken Object Level Authorization; suites must include cross-tenant isolation and field-level checks beyond happy paths.

**Scenario E — Reader token calls POST.** Sandbox returns `403` as expected, yet a new order appears in the DB. Does the test pass?

**Hint:** No. Negative security tests must assert zero unintended side effects.

**Scenario F — 201 immediately followed by 404 on GET.** Is the backend guaranteed buggy?

**Hint:** Depends on consistency promises. Under published eventual consistency, bounded polling fits; under promised read-after-write consistency, it violates the contract.

**Scenario G — Retry with a fresh key.** A client times out, retries identical JSON with a new key, and gets two orders. Is the API faulty?

**Hint:** Not necessarily. A distinct key signals a distinct logical intent. Clients must reuse the original key or reconcile first per contract.

**Scenario H — Fault before or after commit?** A sandbox toggle returns `504` before invoking the order service. Have you verified post-commit lost-response idempotency?

**Hint:** No. That requires a true post-commit fault hook or dedicated integration harness.

**Scenario I — Job `failed` returned via HTTP `200`.** A test checks only `GET status 200` and reports export success. Where is the bug?

**Hint:** Succeeding at reading status differs from job outcome; assert terminal states and downloadable results.

**Scenario J — Webhook 204 while ERP stays pending.** Can you mark the flow green?

**Hint:** Not when ERP sync is the business goal. Verify inbox, worker execution, and convergence via authoritative state.

**Scenario K — Out-of-order events.** A receiver handles `cancelled v3` followed by `confirmed v2`, reverting to confirmed. What must be verified?

**Hint:** Resource version guards, monotonic state transitions, and out-of-order replay tests.

**Scenario L — Historical event replay.** An event occurred last week while its delivery webhook was signed today. Reject it just because `occurredAt` looks old?

**Hint:** Not if replays are valid per contract; separate delivery-attempt signature timestamps from domain occurrence time.

**Scenario M — Low sandbox quota.** Clients hit `429` after 10 requests. Can you conclude production stops at 10?

**Hint:** No. Quotas differ per environment; test `429` handling mechanics and read environment limits separately.

**Scenario N — Test data with real emails.** A team copies 10,000 production rows into sandbox and blanks out names. Is it safe?

**Hint:** Cannot be assumed safe. Remaining columns carry re-identification risk and compliance rules; prefer synthetic data with strict access/retention controls.

**Scenario O — Clock-induced flakiness.** Tests issue near-expiry tokens that pass locally yet fail on CI workers. What is the fix?

**Hint:** Clock injection or controlled test clocks, verify clock skew leeway, avoid drifted hosts, and make timezones explicit.

**Scenario P — Two runs reuse one idempotency key.** Run 2 receives Run 1's cached `201` order and marks itself passed. What went wrong?

**Hint:** Use unique keys per logical test intent while preserving keys across retries of the same intent, and assert exact resource linkage.

**Scenario Q — Cleanup skips webhook subscriptions.** Deleted orders stop arriving, yet dangling subscriptions keep posting noise after tests finish. Risk?

**Hint:** Pollutes later runs and leaks test payloads; include subscriptions, callbacks, and pending events in cleanup manifests.

**Scenario R — Old SDK crashes on additive field.** Sandbox v2 passes new OpenAPI schemas, yet client v1 fails parsing `fulfillmentChannel`. Which test was missing?

**Hint:** Consumer/SDK compatibility matrices alongside provider schema validation.

**Scenario S — Stress tests degrade shared sandbox.** A team launches hundreds of thousands of concurrent calls to gauge p99. Appropriate?

**Hint:** Not without explicit permission. Run heavy load tests inside isolated performance environments with proper bounds and monitoring.

**Scenario T — Report says only "20/20 PASS".** A reviewer must decide on production credentials. What is missing?

**Hint:** Contract versions, covered scenarios, environment parity caveats, tenant/auth coverage, business convergence checks, failure tests, evidence, and remaining blind spots.

## 40. Sample Sandbox Test Plan Template for Any New API

Turn these concepts into practice starting with a **focused, intentional starter suite**. You do not need every failure mode on day one—clarity of scope and a clear path to expand matter most.

### Step A — Define Test Contracts and Fixtures

Select a concrete workflow such as **create and confirm order**:

~~~yaml
scenarioId: orders-create-confirm
environment: sandbox
tenant: org_a
requiredScopes:
  - orders:create
  - orders:read
  - orders:confirm
fixtures:
  customer: active_customer_in_org_a
  sku: in_stock_sku_in_org_a
  quantity: 2
expectedOutcome:
  orderStatus: confirmed
  webhookEventType: order.confirmed
  erpState: confirmed
isolation:
  runIdRequired: true
  cleanupOwnedResourcesOnly: true
limitations:
  - inventory_is_simulated
  - production_scale_not_tested
~~~

This is an **illustrative manifest**, not a schema for any specific test runner. Treat these keys as suggestions for structuring runbooks, configs, and test suites.

### Step B — Start with 8 High-Signal Tests

| ID | Scenario | Passing Evidence |
| --- | --- | --- |
| **S01** | Authorized GET | Returns right org_a entity matching body schema |
| **S02** | Valid order creation | `201`, `Location`, matching GET readback |
| **S03** | Invalid quantity creation | Validation error with zero persisted orders |
| **S04** | Reader token calls POST | Rejected cleanly with zero side effects |
| **S05** | org_a accesses org_b order | Neither reads nor mutates other tenant's data |
| **S06** | Replay POST with identical key/payload | Produces strictly one logical order |
| **S07** | Confirm order + receive webhook | Signature valid; inbox and ERP states converge |
| **S08** | Delayed/duplicate webhooks | Deduplication, version guard, and final state stay accurate |

Once teams build maturity, add:

- Post-commit fault injection and unknown-outcome recovery.
- Pending, failed, and cancelled async job flows.
- Cursor pagination, replay, and full resyncs.
- Token expiration and key rotation.
- Cross-version SDK v1/v2 schema compatibility.
- Soak/load and fault injection in dedicated environments.

### Step C — Define Pre-Rollout Acceptance Criteria

Sample acceptance statement:

> The partner has executed all mandatory scenarios against the sandbox under the target contract version; every failure has an identified root cause and remediation plan; every risk unsimulated by the sandbox has supplementary tests or approved mitigations. Test reports explicitly document sandbox limitations, use zero unauthorized production data or credentials, and support full reconciliation and cleanup.

Exact sign-off thresholds belong to risk owners and API leads. Avoid letting **one blanket pass percentage** mask differing severity levels across bugs.

## Key Takeaways

**A sandbox is where you verify API contracts through realistic journeys and domain-linked data, not merely an alternate host for one-off cURL calls.** Meaningful tests pair proper credentials/scopes with relational fixtures, deterministic steps, observable end states, and safe repeatability.

Combine **happy paths, negative cases, idempotency, bounded retries, timeouts, async job lifecycles, webhooks, and reconciliation**. On auth or validation failures, assert **zero unauthorized side effects**; on mutating call timeouts, never assume the backend rolled back; on webhooks, never equate `204` with finished downstream ERP updates. Use run IDs, synthetic data, isolation, deadlines, and cleanup so suites never interfere with one another.

Finally, **sandbox pass never proves total production safety**. Document every simulated dependency and untested characteristic—real load, multi-region replication, real settlement, long retention, and post-commit faults. Pair sandbox evidence with contract, integration, security, performance, and controlled E2E tests to make **accurate, safe, and verifiable** integration decisions.

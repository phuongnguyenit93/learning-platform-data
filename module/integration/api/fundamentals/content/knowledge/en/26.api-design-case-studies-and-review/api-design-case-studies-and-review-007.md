# Designing an API Versioning Plan Where Existing Integrations Keep Working

When an API is used by multiple systems, changing its data structure or behavior can break a stable integration immediately after deployment. Therefore, API versioning is a problem of managing the **communication contract** between provider and consumer, not merely changing `/v1` to `/v2`.

This lesson belongs to the topic **Comprehensive Case Studies and API Contract Review** in the **INTEGRATION_API_FUNDAMENTALS** module. We will design a versioning plan drawing on knowledge of request–response, URIs, HTTP, data structures, error codes, security, reliability, and performance. The goal is to roll out new capabilities while existing integrations continue to meet their committed contracts throughout the transition period.

## 1. Scenario: An Orders API Needs a Structural Change

Suppose an order management service has a v1 API serving three consumer groups:

| Consumer | How it uses API v1 | Constraints to clarify |
| --- | --- | --- |
| Shipping partner | Reads orders and delivery statuses on a schedule | Cannot update its application immediately when the provider releases a new version |
| Accounting system | Syncs total amounts and payment statuses nightly | Performs financial reconciliation; requires currency units and status meanings not to change |
| Legacy mobile app | Displays orders via the API | A portion of users keep running older app versions for weeks or months |

The development team wants to standardize the resource model and add data for a new product. API v1 returns:

```http
GET /v1/orders/ord_1024 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "orderId": "ord_1024",
  "status": "paid",
  "total": 150000,
  "currency": "VND"
}
```

In the v1 contract, `total` is an **integer representing the smallest currency unit**, `status` accepts lowercase values such as `pending`, `paid`, `cancelled`; `orderId` is the identifier consumers use to cross-reference orders.

The proposed design for v2 is:

```http
GET /v2/orders/ord_1024 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "id": "ord_1024",
  "state": "PAID",
  "amount": {
    "minorUnits": 150000,
    "currency": "VND"
  },
  "updatedAt": "2026-06-02T08:30:00Z"
}
```

V2 renames `orderId` to `id`, `status` to `state`, moves `total` and `currency` into `amount`, and adds the update timestamp. Replacing the v1 response directly with the v2 response could cause the accounting program reading `total` to lose data, and old apps expecting `status: "paid"` to display incorrectly. Even though the server still returns `200 OK`, **the integration contract has been broken**.

**Target outcome:** design v2 clearly, continue serving v1 with its original semantics, migrate consumers gradually, and retire v1 only when there is evidence of readiness.

## 2. Reviewing the Contract Before Deciding to Bump the Version

An API contract is more than field names in JSON. Five groups of commitments must be checked together:

1. **Structure:** URI, HTTP methods, headers, query parameters, field names, data types, required values, and `null`.
2. **Semantics:** measurement units, total calculation rules, status meanings, filtering and pagination rules.
3. **Behavior:** HTTP status codes, errors, event ordering, idempotency, retries, and when data takes effect.
4. **Security:** authentication method, permission scopes, visible data, and rate limits.
5. **Operations:** latency, availability, size limits, retention periods, and release cadence.

The table below helps classify common changes. Compatibility conclusions must be based on **how consumers actually process responses**, not on provider assumptions alone.

| Proposed change | Risk to v1 clients | Handling approach |
| --- | --- | --- |
| Add optional `updatedAt` | May be safe if clients ignore unknown fields; clients validating JSON against a closed schema may still fail | Test against existing clients before adding to v1 |
| Change `total` from integer to object | Clients reading the amount will error or misinterpret it | Apply only in v2; keep returning integer in v1 |
| Change `paid` to `PAID` | Clients using string comparisons or fixed value sets will fail | Keep legacy status codes in v1; map in the adapter |
| Require a new field on `POST` | Previously valid requests may be rejected | Supply defaults/legacy path in v1 or require v2 |
| Add a new status value | Clients using closed enums may fail to recognize it | Define compatibility rules before enabling the feature |
| Change `201 Created` to `200 OK`, or change error codes | Client logic may branch on HTTP codes | Preserve v1 HTTP behavior; document v2 separately |
| Change currency unit or rounding rule | Can create financial discrepancies despite valid JSON | Keep v1 units; convert in a controlled way with boundary tests |
| Change access permissions or load limits | Integrations may hit `401`, `403`, `429`, or degraded performance | Evaluate security and compatibility per client group |

In particular, **seemingly additive changes** can still cause failures if clients decode strictly, handle statuses with a `switch` lacking a default branch, or rely on data ordering. Versioning decisions must be confirmed through contracts and real testing.

### Building a consumer inventory

Before releasing v2, build a maintainable table for each integration:

| Item to record | Questions to answer |
| --- | --- |
| Application name, owning unit, point of contact | Who can modify and release a new client version? |
| Endpoints/methods and webhooks in use | Which parts of the contract does the consumer depend on? |
| Running library/application versions | How many legacy versions cannot be upgraded yet? |
| Traffic by client and version | Which clients are still calling v1? How is it measured daily/weekly? |
| Retry, cache, timeout, idempotency behavior | Could switching versions duplicate transactions or drop events? |
| Test environment, release schedule, approver | When can testing run and who signs off on cutover? |
| Criticality and rollback path | Which business operations would an incident impact? |

Zero observed traffic does not mean zero remaining users. If clients are not yet fully identified, add logging/metrics by application identity or API key (without logging sensitive tokens), combined with outreach to integration teams.

## 3. Finalizing the Versioning Strategy and Compatibility Rules

For this scenario, the sensible approach is **running `/v1` and `/v2` concurrently on the same business service**:

- `/v1` continues accepting requests and returning responses matching the v1 contract, including committed field names, types, meanings, and error codes.
- `/v2` publishes its own contract; new or upgraded clients explicitly call v2.
- The provider does not automatically route v1 requests to the v2 path and return v2 payloads.
- Both versions operate on the same data source and business rules to avoid creating two divergent order records or two different payment outcomes.

```mermaid
flowchart LR
    A["Legacy partners / clients"] --> V1["/v1: validate + adapt v1 contract"]
    B["Upgraded clients"] --> V2["/v2: validate + adapt v2 contract"]
    V1 --> S["Shared business service"]
    V2 --> S
    S --> D[("Unified order data")]
    S --> E["Event queue / internal integrations"]
```

Here, `/v1` and `/v2` are **public contract** versions, not necessarily two separate application deployments. Each version's adapter or facade validates input, maps requests/responses and error codes; the shared business service enforces order rules.

**Why choose URI versioning?** This case requires two contracts to coexist in parallel while multiple client groups upgrade on different schedules. `/v1` and `/v2` paths are easy to recognize, route, log, and document. Headers or media types are also valid choices if the ecosystem already standardizes on them. What matters is consistency; do not create two conflicting version-selection mechanisms.

### Invariant rules for v1

Document clearly and verify in contract tests:

- Previously valid v1 requests continue to be accepted with the same semantics, except for mandatory security changes handled via a dedicated plan.
- v1 fields are not silently removed, renamed, retyped, or changed in unit.
- Statuses, errors, and headers that clients depend on remain compatible.
- Updates to internal storage models must not break the ability to construct v1 responses.
- If a new feature creates data that v1 cannot represent accurately, compatibility must be resolved **before** allowing that feature to affect v1 clients.

Simply appending a version suffix without upholding these rules will not protect legacy integrations.

## 4. Designing the Adapter Layer and Handling Hard Cases

A mapping table separates **representation** changes from **business** changes:

| Canonical shared data | v1 response | v2 response |
| --- | --- | --- |
| `order.id` | `orderId` | `id` |
| `order.paymentState = PAID` | `status: "paid"` | `state: "PAID"` |
| `order.totalMinorUnits` | `total` (integer) | `amount.minorUnits` (integer) |
| `order.currency` | `currency` | `amount.currency` |
| `order.updatedAt` | Not required publicly | `updatedAt` in ISO 8601 UTC |

Illustrative pseudocode for the two presenters:

```ts
function toV1(order: Order) {
  return {
    orderId: order.id,
    status: toLegacyStatus(order.paymentState),
    total: order.totalMinorUnits,
    currency: order.currency
  };
}

function toV2(order: Order) {
  return {
    id: order.id,
    state: order.paymentState,
    amount: {
      minorUnits: order.totalMinorUnits,
      currency: order.currency
    },
    updatedAt: order.updatedAt.toISOString()
  };
}
```

The `toLegacyStatus` function must have a tested mapping table. For example, `PAID → paid`, `PENDING → pending`, `CANCELLED → cancelled`. Never silently map a new status like `PARTIALLY_REFUNDED` to `paid` just to avoid a technical error: accounting may mistakenly assume the entire amount remains paid.

When v2 introduces a new status absent from v1, the design team must choose and record a clear business decision, such as:

1. Do not enable the feature producing the new status for orders that v1 clients still have to process.
2. Roll out the feature only to groups already upgraded to v2, while verifying compatibility of any shared data.
3. Add a compatible representation accepted by v1 clients **after testing and agreement**, provided it does not distort meaning.

If no faithful representation exists, this is a **release blocker**, not a bug to be papered over with an arbitrary default.

### Write requests, retries, and idempotency

The hardest compatibility problems often sit in write APIs. Suppose v1 uses:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: req-789
```

```json
{
  "total": 150000,
  "currency": "VND"
}
```

V2 uses the `amount` structure, yet both must invoke the same order-creation rules. If a client resends a request after a timeout, `Idempotency-Key` must prevent duplicate orders; key storage and matching must be scoped by client identity, operation type, and normalized business content. Do not let the two adapters perform two independent writes for the same business intent.

Error scenarios must also be aligned:

- A v1 client sends a request missing `total`: return the HTTP status and error structure matching v1.
- A v2 client sends an invalid `amount.minorUnits`: return an error matching the v2 contract.
- Both hit a business conflict: apply the shared business rule, then translate the error code/response into each version's format.
- Timeouts or transient errors: retry rules, `Retry-After` if present, and idempotency must prevent unintended duplicate effects.

### Webhooks and related contracts

If the system emits `order.paid` events, review **webhook payloads, event names, signing mechanisms, retries, delivery order, and acknowledgment rules**. A client calling REST v1 may simultaneously receive v1 webhooks; migrating only the REST endpoint is insufficient. Assign a webhook subscription version per consumer, keeping legacy payloads for v1 subscriptions and emitting v2 payloads for upgraded ones. Events across two versions are two **representations of the same business event**, not two separate transactions.

Do not change OAuth scopes, broaden order visibility, or skip authorization checks in the legacy adapter. Both versions must enforce user/order access policies properly, and logs must never expose access tokens or unnecessary personal data.

## 5. Gated Rollout Plan

Below is a sample plan organized by **phases**, without assuming fixed calendar day counts. The v1 support window must reflect service commitments, criticality, and each partner's release capability.

| Phase | Key activities | Gate to advance |
| --- | --- | --- |
| **0. Inventory** | Identify consumers, endpoints, webhooks, usage levels, contracts, and owners | Consumer inventory and contacts exist; unmeasured clients are noted |
| **1. Freeze v1 contract** | Snapshot v1 OpenAPI/schemas, request–response examples, error codes, and behavioral tests; design v2 OpenAPI | Review confirms breaking changes live in v2; no hidden semantic drift in v1 |
| **2. Parallel deployment** | Add v2 adapter sharing business logic; keep v1 routes and unified data intact | v1 contract tests pass; v2 functional and security tests pass |
| **3. Controlled testing** | Run staging tests and compare responses; shadow traffic for read operations only with data protection | Semantic differences explained; zero duplicate transactions or data leaks |
| **4. Group-by-group migration** | Enable v2 per client/tenant; provide SDKs, docs, sandbox tests; monitor errors and latency | Pilot clients confirm business outcomes; metrics meet agreed thresholds |
| **5. Announce v1 sunset** | Publish official notice, support upgrades, track v1 traffic, follow up with unmigrated teams | Owner sign-off and evidence that no critical v1 dependencies remain |
| **6. Controlled v1 shutdown** | Block or remove v1 on the committed schedule; prepare incident support | Notice period elapsed, exceptions resolved, shutdown criteria met |

Different groups may be in different phases: client A is already on v2 while client B still calls v1. Do not force a big-bang cutover unless a business requirement strictly demands it.

**Per-client migration workflow:**

1. Deliver the v1/v2 diff guide, migration instructions, request/response examples, error schemas, and sandbox access.
2. Client verifies read, create/update, pagination, webhook, and retry flows in staging.
3. Enable v2 for a slice of traffic or one tenant; monitor both business outcomes and technical errors.
4. Expand once acceptance criteria are met and an owner signs off.
5. Mark "migrated" only after confirming the client sends zero v1 requests and holds no v1 webhook subscriptions.

### Rollback and data safety

During transition, keep v1 routes operational so clients can switch configuration back to v1 **if the features they use remain compatible with v1**. If v2 has already created data or new states that v1 cannot understand, a pre-designed compatibility mechanism or feature restriction must be in place before using v2; simply switching URLs cannot roll back data.

Per-client/tenant feature flags can quickly disable a new feature if v2 routes hit an issue. Distinguish:

- **Client rollback:** point the pilot client back to the supported v1 contract.
- **Application logic rollback:** disable or revert to a safe code version.
- **Data rollback:** perform only when a tested reverse migration script exists; never assume database changes can be automatically inverted.

Avoid "dual writes" from v1/v2 into two separate databases without explicit consistency design and reconciliation. A single source of truth reduces the risk of two versions returning conflicting business results.

## 6. Contract Testing and Compatibility Acceptance

Test from two perspectives: **does v1 continue working as before**, and **does v2 fulfill the new contract**.

### Minimum test suite

| Test category | Representative cases | Expected result |
| --- | --- | --- |
| v1 contract | Legacy client decodes responses, sends valid requests, reads legacy enums | Works without modifying the client |
| v2 contract | Required fields, data types, `null`, `amount`, timestamps, error codes | Matches v2 OpenAPI/schemas |
| Semantics | Large currency figures, cancelled orders, refunds, rounding, new statuses | No unit mismatches or distorted meanings |
| HTTP behavior | `200/201/204`, `400/401/403/404/409/422/429`, retries, caching | Statuses and behavior match each published contract |
| Writes | Resending with same idempotency key, retry after timeout, calling across both versions | No duplicate business effects beyond defined rules |
| Authorization | Cannot read another tenant's orders; expired scopes/tokens | Both v1 and v2 enforce access checks |
| Webhooks | Payloads, signatures, duplicates, retries, ACKs, event ordering | Legacy consumers still process valid events |
| Performance & load | Mixed v1/v2 traffic, large requests, dependency failures | Meets agreed SLOs and resource bounds |

Beyond schema validation, run **contract tests with real client versions** or test suites supplied by partners. OpenAPI can verify structure, but cannot catch a client interpreting `total` in a different unit or relying on an undocumented sort order.

Example regression test for v1 (illustrative TypeScript):

```ts
it("preserves fields required by v1 clients", async () => {
  const response = await api.get("/v1/orders/ord_1024");

  expect(response.status).toBe(200);
  expect(response.data.orderId).toBe("ord_1024");
  expect(response.data.status).toBe("paid");
  expect(response.data.total).toBe(150000);
  expect(typeof response.data.total).toBe("number");
  expect(response.data.currency).toBe("VND");
});
```

This test only illustrates key fields. In a real project, add tests for error branches, status sets, authorization, response headers, and end-of-day reconciliation. When schemas change, diff the new v1 definition against the published v1 contract and block unapproved divergences.

### Monitoring during parallel operation

Dashboards should slice by `api_version`, `client_id` or tenant, endpoint, and HTTP status. Useful signals include:

- Request counts, active clients remaining on v1, and trends across relevant time windows.
- `4xx`, `5xx`, timeout rates, and high-percentile latencies; compare v1 before and after v2 launch.
- Client-side parse/schema error counts, mapping failure rates, and unmapped error codes.
- Idempotency key hits, money/order reconciliation outcomes, and discrepancies between v1 and v2 data.
- Webhook delivery success rates, retry counts, and unacknowledged events.
- Upgrade completion status confirmed by each consumer.

Set thresholds and alerts from real SLOs; do not pick arbitrary numbers as proof of "safety". When comparing two responses, use the same canonical business data and compare **normalized values**, not raw JSON strings where field names intentionally differ.

## 7. Communication and Criteria for Ending v1 Support

Announcing a new version requires at minimum a documentation package: v1/v2 contracts; breaking-change summary; migration examples; SDK/config guides; sandbox; notice milestones and support window; error-escalation contact; and cutover verification criteria. Deprecation or sunset details can also be surfaced through docs and appropriate HTTP headers, but do not rely solely on headers to notify scheduled or infrequently updated integrations.

Short notice template (replace placeholders with approved values):

> Orders API v2 is now available at `/v2/orders`. API v1 at `/v1/orders` remains supported during the transition period. V2 replaces `orderId` with `id`, `status` with `state`, and groups `total`/`currency` under `amount`. Please test in the sandbox environment and confirm your upgrade schedule with the integration team before **[confirmation date]**. Expected end-of-support for v1 is **[agreed date]**; any schedule updates will be announced via **[contact channel]**.

Propose turning off v1 only when evidence satisfies all of the following criteria:

- No clients still require v1 within the agreed scope and observation window; any exceptions have a documented handling decision.
- Read, write, webhook, retry, reconciliation, and authorization flows on v2 are verified for every critical integration.
- Error rates, latency, consistency, and event-loss metrics meet acceptance criteria.
- Advance notice was sent on time, with support contacts and an incident response plan ready post-cutover.
- No new features or data depend on false assumptions about backward compatibility.

When scheduling v1 shutdown, seeing "zero requests for one day" may not be enough: an accounting job may run only at month-end or on rare transactions. The observation window must cover actual usage cycles.

## 8. Plan Review Exercise

Suppose v2 adds the status `PARTIALLY_REFUNDED`. A proposal suggests keeping `/v1/orders` as is, returning `status: "PARTIALLY_REFUNDED"`, and telling v1 clients "just ignore unknown values."

**Evaluate:**

1. Is the v1 contract preserved? Why or why not?
2. If the accounting system only understands `paid`, `pending`, `cancelled`, what is the business risk?
3. What design decisions and tests are needed before enabling this feature?
4. What conditions allow migrating the accounting partner to v2 and eventually retiring v1?

**Suggested solution:** The proposal is unsafe because extending an enum can break programs using closed status sets; more importantly, a refund status directly affects financial reconciliation figures. Define a truthful representation, restrict the feature to upgraded consumers, or provide a verified compatible mapping. Then test the accounting client, monetary values, webhooks, retries, and reconciliation. Only after the partner confirms the new business flow, v1 traffic has been observed across a sufficiently long cycle, and published deprecation conditions are satisfied can v1 be turned off.

## 9. Plan Template for Project Use

Lock down the versioning plan with a one-page decision record covering:

| Section | Content to record |
| --- | --- |
| Scope | Which APIs change, which endpoints stay intact, and whether webhooks/SDKs are included |
| Rationale | Which business needs require changing the contract |
| v1/v2 contracts | URIs, requests/responses, errors, statuses, units, authorization |
| Compatibility classification | List of breaking changes and how each is handled |
| Architecture | Per-version adapters, shared service and data store, feature controls |
| Consumer inventory | Owners, current versions, upgrade schedule, traffic data |
| Phased plan | Testing, rollout, acceptance gates, communication, support window |
| Measurement and rollback | Metrics, alerts, on-call owners, safe disable/reroute conditions |
| Open decisions | Unmapped statuses, unrepresentable data, uncontacted clients |
| Sign-off | Business, engineering, security, and key integration representatives |

A good plan must prove both things: **legacy clients continue executing business workflows accurately under the v1 contract**, and **new clients gain v2 capabilities along a measurable, verifiable, and recoverable path**. That is the standard for reviewing a cross-system API versioning plan.

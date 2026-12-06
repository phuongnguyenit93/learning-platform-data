# Running Versions in Parallel and Supporting Gradual Client Migration

An enterprise runs an orders API consumed by a web application, a mobile app, an ERP system, and several partners. API v1 has operated reliably, but its representation of money, pagination rules, and several workflows need redesigning. The development team wants to release v2 **without forcing every client to upgrade on the same day**.

If API v1 is altered in place, old clients may misread monetary amounts or lose the ability to create orders. If v1 is shut down the moment v2 launches, mobile apps not yet updated by users keep sending requests to endpoints that have vanished. Conversely, leaving v1 and v2 running indefinitely without governance multiplies code branches, security exposure, testing costs, and data complexity.

The solution is to **run supported contracts in parallel**, enable consumers to **migrate deliberately under control**, measure real usage evidence, and retire the old version only according to a published policy. This is not simply adding a `/v2` URL: every version must be served faithfully while honoring shared business invariants, security boundaries, and incident recovery capability.

This lesson belongs to the chapter **Contract Evolution, Versioning, and Compatibility** in module `INTEGRATION_API_FUNDAMENTALS`. The module's scope is establishing the foundation for designing APIs as contracts between systems—from HTTP request–response and data modeling to errors, security, reliability, performance, and compatibility. Accordingly, this lesson treats parallel support as **a contract, operational, data, and lifecycle governance problem**, not merely gateway routing configuration.

URIs, dates, amounts, load limits, and policies in this lesson are **learning examples**. They only become commitments when published in a concrete API contract.

## 1. Learning Objectives and Core Vocabulary

After this lesson, you will be able to:

- Distinguish **releasing a new version**, **parallel support**, **client migration**, **deprecation/end of support**, and **deployment removal**.
- Design v1/v2 with different representations while **relying on consistent business state**.
- Choose versioning via URI, header, or media type and understand the impact on caching, gateways, SDKs, and HTTP semantics.
- Organize rollout by **consumer/cohort**, track remaining traffic, and reduce upgrade risk.
- Coordinate **expand → migrate → contract** across APIs, data, events/webhooks, and background jobs.
- Govern authentication, authorization, idempotency, quotas, retries, rollbacks, and observability during parallel operation.
- Define v1 retirement criteria based on **evidence**, not merely a target calendar date.

| Concept | Meaning |
|---|---|
| **API version** | An observable set of commitments for requests, responses, errors, and behavior |
| **Parallel support / coexistence** | Multiple API versions actively served during the same period |
| **Migration** | Consumer updating calls and handling from the old contract to the new contract |
| **Compatibility window** | Period during which the server guarantees support for supported clients/contracts |
| **Canary / cohort rollout** | Moving a small consumer group onto the new version before expanding |
| **Deprecation** | Announcing a version should not be used for new integrations and will be replaced |
| **Sunset / retirement** | Milestone/policy for ending support or ceasing to serve a version |
| **Expand–migrate–contract** | Expanding support first, migrating consumers, then removing the old parts once safe |

**Running in parallel does not necessarily mean running two service clusters or two databases.** It can be one shared application hosting two HTTP adapters, or separate deployments behind a router. The choice depends on contract divergence, isolation needs, deployment capability, and operational cost.

## 2. Why You Cannot Just "Swap /v1 for /v2 and Be Done"

Suppose v1 returns:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_2048",
  "totalAmount": 250000,
  "currency": "VND",
  "status": "confirmed"
}
```

In the v1 contract, `totalAmount` is the **final amount the customer must pay**.

V2 wants a more transparent representation:

```http
GET /v2/orders/ord_2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_2048",
  "pricing": {
    "subtotalMinor": 280000,
    "discountMinor": 30000,
    "payableMinor": 250000,
    "currency": "VND"
  },
  "status": "confirmed"
}
```

Both responses describe **the same order**, but **do not share the same schema**. V1 clients must continue seeing `totalAmount: 250000`; v2 clients use `pricing.payableMinor: 250000`.

If both versions run concurrently while the underlying data changes so `totalAmount` becomes "pre-discount subtotal," v1 is still broken. **A new version does not protect old clients if shared logic underneath silently changes the meaning of old data.**

### Three Boundaries to Distinguish

1. **Contract boundary:** v1 and v2 accept/return representations and errors as committed.
2. **Domain boundary:** orders, money, permissions, and lifecycles are the shared business truth.
3. **Deployment boundary:** which route, adapter, or service implements that contract.

Avoid letting each version own a separate source of truth for amounts or order state unless you have a very explicit synchronization plan.

## 3. Target Architecture: Multiple Contract Adapters, One Consistent Domain

```mermaid
flowchart TD
    W["Web client v2"] --> R["API router / version negotiation"]
    M["Mobile client v1"] --> R
    P["Partner ERP v1"] --> R
    R --> V1["V1 HTTP adapter"]
    R --> V2["V2 HTTP adapter"]
    V1 --> D["Shared domain services / authorization"]
    V2 --> D
    D --> DB[("Canonical order state")]
    D --> O["Outbox / events"]
```

**Key idea:** API adapters handle translating **formats, fields, defaults, error mappings, and contract-specific behavior**; domain services guard business invariants, resource authorization, and transactions.

This does not mean all processing must pass through the same function. V1 and v2 may have genuinely different workflows; in that case, use explicit domain boundaries or tested use-case adapters. However, operations considered the same business action **must converge on identical final effects**.

### Two Opposite Mistakes

- **Forking the entire service into v1 and v2 and editing independently:** easily diverges pricing rules, authorization checks, and idempotency handling.
- **Forcing all v1 behavior onto new v2 logic:** v1 clients may receive errors/statuses/responses outside the old contract even though the URL still exists.

A balanced design typically sits in the middle: **share domain invariants, isolate contract-specific adaptation**, and write tests for each version.

## 4. When Is Running in Parallel Truly Necessary?

Coexistence is usually needed when:

- Mobile clients cannot upgrade simultaneously.
- ERP partners must change integrations on long release windows.
- New schemas or semantics are **incompatible** with old consumers.
- A workflow shifts from synchronous to asynchronous.
- Pagination, IDs, errors, or versioned event payloads must change.
- Data/broker/webhook migrations span multiple services.
- The system needs canarying and rollback under high risk.

**Not every change requires a new API version.** Adding an optional field with tolerant readers, adding an independent endpoint, or fixing a bug without breaking the contract can happen in the current version once verified.

Conversely, **renaming a version does not absolve security or compatibility obligations**. As long as v1 remains supported, it must uphold security and data correctness—not merely leave the route online.

## 5. Before Designing V2, Inventory the "Living Contract"

Do not start by editing a controller. Identify who calls what:

| Subject | What to Record |
|---|---|
| Web applications | Release cadence, feature-flag capability, still-cached frontend builds |
| Mobile | Still-active app versions, offline usage, realistic upgrade timeline |
| ERP / partners | Owner, technical contact, change windows, sandbox, and SLA |
| Server-to-server | Client credentials, deployment/SDK versions, scheduled jobs |
| Webhook subscribers | Event types, schema version, URL, retry/ACK, and upgrade readiness |
| Background jobs | Can jobs created under v1 still be live when v2 launches? |
| Data consumers | Exports, reports, warehouse readers, event-log replays |
| API gateways/caches | Routes, headers, cache keys, rate limits, redirects, auth proxies |
| Operations | Logs/traces, alerting, playbooks, and accountable owners |

**You cannot infer a consumer is gone just because it made zero API calls for a few days.** A partner job might run monthly, quarterly, stay offline on mobile for weeks, or trigger only during incidents.

### Minimal Inventory Record

```text
consumer: partner-erp-A
currentContract: v1
supportedEndpoints: GET orders, POST create order, POST cancel
lastConfirmedOwner: partner technical contact
expectedMigrationWindow: Q1/2027 (example)
sdkVersion: custom HTTP client
offlineOrBatchUsage: monthly reconciliation
webhookUsage: order.shipped schema 1.0
risk: high (financial reconciliation)
migrationState: planning
```

`lastSeenAt` metrics are useful, but **do not replace consumer confirmation** regarding rarely executed flows.

## 6. Choosing a Versioning Mechanism: URI, Header, or Media Type

Three common approaches:

| Approach | Illustrative Request | Benefits | Trade-offs |
|---|---|---|---|
| **URI version** | `GET /v1/orders/ord_1` | Visible in URL, easy to route/log/test | URL changes during migration; can multiply route paths |
| **Header version** | `API-Version: 2027-01-15` | URL remains stable | Clients/gateways/caches must handle the header |
| **Media type negotiation** | `Accept: application/vnd.example.order.v2+json` | Ties representation version to content negotiation | Tooling/parsers and `Vary: Accept` must be accurate |

`API-Version` in these examples is a **custom header of the hypothetical API**, not a universal standard header every system must support.

### URI Example

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
```

```http
GET /v2/orders/ord_2048 HTTP/1.1
Host: api.example.test
```

### Header Example

```http
GET /orders/ord_2048 HTTP/1.1
Host: api.example.test
API-Version: 2027-01-15
```

If responses vary by `API-Version` and an intermediary cache exists, configure `Vary: API-Version` or an equivalent cache key; never let v1 and v2 accidentally share a cached representation.

### `Accept` Header Example

```http
GET /orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/vnd.example.order.v2+json
```

The server can respond:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.order.v2+json
Vary: Accept

{"id":"ord_2048","pricing":{"payableMinor":250000,"currency":"VND"}}
```

There is no universally best versioning style. **Choose based on client needs, infrastructure, caching, gateways, documentation, and migration cost**, then apply the rule consistently.

## 7. Version Negotiation Must Specify Missing, Malformed, and Unsupported Cases

If an API uses headers/media types rather than URIs, the server must answer:

- If a client omits the version, which contract applies?
- Is there a v1 default for old-client compatibility?
- When a client requests a nonexistent version, is it explicitly rejected?
- Should it silently downgrade to the nearest version?
- Can responses be distinguished via `Content-Type` or a response header?
- How do rate limits, caches, and logs distinguish requested vs. resolved versions?

### Never Silently Downgrade

A client sends:

```http
GET /orders/ord_2048 HTTP/1.1
API-Version: 2099-01-01
```

The server **must not silently return v1** if the client expects semantics of a nonexistent version. Return an explicit contract-level error (for instance `400` with `UNSUPPORTED_API_VERSION` for custom headers). When using `Accept` with an unsupported media type, `406 Not Acceptable` can fit content negotiation. **Specific status codes depend on versioning style and contract**, not a single default across all APIs.

Example policy:

```text
URI /v1: always v1 while supported
URI /v2: always v2 while supported
No implicit redirect v1 -> v2
Unknown major version: clear 404/unsupported-version policy
Header-versioned API:
  missing version -> documented default only
  unknown version -> explicit error, not silent fallback
```

**Predictability matters more than trying to "help" clients with silent version switching.**

## 8. Version Routing Must Not Distort HTTP Semantics

Gateways often perform routing:

```mermaid
flowchart TD
  A["HTTPS request"] --> B["Authenticate connection / route"]
  B --> C{"Requested contract"}
  C -->|v1| D["V1 representation + error mapping"]
  C -->|v2| E["V2 representation + error mapping"]
  C -->|unknown| F["Unsupported version policy"]
  D --> G["Authorized domain operation"]
  E --> G
```

Watch out for:

- **Method:** a v1 create POST must not be turned directly into a GET or another method that changes effects.
- **Redirects:** `301/302/307/308` have distinct semantics; never blindly redirect an old client's POST to a v2 URL without verifying behavior.
- **Request body:** v1 schemas must be parsed/validated under v1 before mapping to domain commands.
- **Headers:** `Content-Type`, `Accept`, `Idempotency-Key`, `If-Match`, auth, and locale can affect behavior.
- **Status/errors:** v1 mapping must preserve committed error codes, not just success bodies.
- **CORS:** if frontends live on different origins, preflight and actual responses must work across each version's endpoints and headers.
- **TLS/hostnames:** both old and new versions must use proper security configurations.

Misrouting can send a "v1" request into a v2 parser, returning an inexplicable 400 to the client—or worse, producing unintended business effects.

## 9. Implementation Example: Adapters Converting Representations From a Canonical Model

A canonical order model might use:

```typescript
type Money = {
  amountMinor: number;
  currency: "VND";
};

type OrderDomain = {
  id: string;
  tenantId: string;
  status: "draft" | "confirmed" | "shipped";
  subtotal: Money;
  discount: Money;
  payable: Money;
  revision: number;
};
```

The `V1` adapter preserves the old contract:

```typescript
function serializeOrderV1(order: OrderDomain) {
  return {
    id: order.id,
    totalAmount: order.payable.amountMinor,
    currency: order.payable.currency,
    status: order.status
  };
}
```

The `V2` adapter exposes the new representation:

```typescript
function serializeOrderV2(order: OrderDomain) {
  return {
    id: order.id,
    pricing: {
      subtotalMinor: order.subtotal.amountMinor,
      discountMinor: order.discount.amountMinor,
      payableMinor: order.payable.amountMinor,
      currency: order.payable.currency
    },
    status: order.status
  };
}
```

Both draw from `order.payable`, so **v1 `totalAmount` cannot accidentally become subtotal just because v2 needs subtotal**.

### Yet Adapters Are More Than JSON Serializers

V1 and v2 can differ in:

- Request field names/interpretations, null/defaults, enums.
- Validation rules and field-level error reporting.
- Response status, `Location`, `ETag`, retry semantics.
- Pagination/cursors and default sorting.
- Permitted state transitions.
- Auth scopes and field-level filtering — **v1 must never be weakened in security**.

When two contracts differ in genuine behavior, place that logic in an **explicit use-case/policy adapter** rather than trying to force-translate JSON.

## 10. Shared Domain Does Not Mean Sharing Every Business Workflow

Suppose v1 `POST /orders` synchronously returns `201 Created` after the order is recorded, while v2 adopts `202 Accepted` for longer processing.

V1:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-ord-71

{"cartId":"cart_71"}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

V2:

```http
POST /v2/order-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-job-71

{"cartId":"cart_71","operation":"create-order"}
```

```http
HTTP/1.1 202 Accepted
Location: /v2/order-jobs/job_71
Content-Type: application/json

{"id":"job_71","status":"queued"}
```

**Never** force v1 to receive `202` or return a job URI instead of an order URI while v1 still commits to synchronous creation. If the domain can no longer maintain v1 semantics due to new architecture, you need **a genuine migration strategy**: a compatibility adapter might wait boundedly for the outcome, the v1 endpoint stays isolated, or you announce a breaking change and version migration per policy.

Longer v2 workflows require **job status, cancellation policies, idempotency, eventual outcome, and retention**. Returning a job ID alone does not make an upgrade safe.

## 11. Parallel Operation and Data: One Source of Truth or Two Data Stores?

During parallel operation, two versions may access:

1. **One canonical database/model** through adapters.
2. **One shared database undergoing schema migration**.
3. **Two separate data stores** connected by designed synchronization/reconciliation.

The first approach generally minimizes friction when business invariants match. The third may be necessary during large service splits, but increases risks:

- Double writes and state drift.
- Event ordering and consistency issues.
- Users reading inconsistent views across v1 and v2.
- Race conditions and hard data rollbacks.
- Reconciliation and access-control overhead.

**"One API version = one separate database" is not a rule.** If two stores are used, publish which is authoritative, sync latency, read-your-writes limits, and divergence-repair procedures.

## 12. Expand–Migrate–Contract at the Data Layer

For instance, the v1 database only has `total_amount`, while v2 needs `subtotal_minor`, `discount_minor`, and `payable_minor`.

**Expand step:** add new structures without removing old ones.

```sql
-- Illustrative schema migration; do not run verbatim in production.
ALTER TABLE orders
  ADD COLUMN subtotal_minor BIGINT NULL,
  ADD COLUMN discount_minor BIGINT NULL,
  ADD COLUMN payable_minor BIGINT NULL;
```

**Migrate step:** code writes the new data accurately, backfills historical records, and verifies invariants:

```text
payable_minor = subtotal_minor - discount_minor
             + taxes_or_fees_as_defined_by_domain
```

This formula is illustrative; real domains involve taxes, fees, refunds, credits, or distinct rounding rules. Never use this simplified expression to overwrite old orders without complete data.

**Contract step:** only after neither contract needs the old field/storage should you schedule dropping/renaming with a backup/restore plan.

### Why Not Drop Columns Immediately?

If a v1 instance or legacy worker is still running, it may continue reading/writing `total_amount`. Dropping the column too early crashes legacy deployments immediately and **makes application rollback impossible**.

### Dual-Write Considerations

During transition, writing both old and new fields may be necessary. Such writes require:

- **One transaction** when in the same DB and atomicity can be guaranteed.
- A **canonical source** rule if the two fields diverge.
- Resumable/idempotent backfill that verifies processed record counts.
- Divergence detection rather than silent patching.
- A rollback procedure when v2 writes data v1 cannot understand.
- Keeping dual-writes no longer than necessary.

**Dual-writes are not automatically safe:** calling two independent databases sequentially does not create a distributed transaction. Cross-system flows require outbox, CDC, sagas, or reconciliation as appropriate.

## 13. Data Compatibility Must Be Bidirectional During Mixed Rollouts

Plans often consider only: "v2 can read v1 data." Yet on rollback, **can v1 still read what v2 wrote?**

For example, v2 introduces `on_hold`, while the v1 enum only supports `draft`, `confirmed`, `shipped`.

| Situation | Risk |
|---|---|
| V1 reads records written by v1 | Baseline |
| V2 reads old records | May require defaults/backfill |
| V2 writes new records, v1 reads | V1 does not understand `on_hold` |
| V1 writes while v2 is running | V2 may expect fields v1 omits |
| Rollback after v2 writes new data | V1 may crash or misinterpret |

Possible solutions:

- Defer enabling creation of `on_hold` while v1 still serves the same resource.
- Define a safe v1 representation for the new state (only if it does not mislead business logic).
- Have v1 reject a **specific operation** with an explicit contract error instead of reporting a misleading status.
- Gate the new feature exclusively to resources/cohorts inaccessible to v1 if strictly controlled.
- Keep v2 online once v1-unreadable data exists rather than promising universal rollback.

**Rollout compatibility covers not only backward reads, but also forward/rollback reads over newly written data.**

## 14. Consumer Cohort Migration Strategy

You do not need to expose v2 to 100% of traffic simultaneously. One progression:

```mermaid
flowchart LR
    A["Internal sandbox / contract tests"] --> B["Internal clients"]
    B --> C["Pilot partner / limited tenant"]
    C --> D["Opt-in external consumers"]
    D --> E["Default for new integrations"]
    E --> F["Migrate remaining supported clients"]
    F --> G["Retire v1 by policy"]
```

Cohorts can be segmented by:

- **Client ID / OAuth application**, rather than volatile IP addresses.
- **Tenant or partner**, under explicit agreement.
- **Mobile app version** self-reported by the client; never trust this header for authentication.
- **Feature flag / capability**, when piloting a v2 feature.
- **Region**, when data and routing are properly isolated.
- **Endpoint/workflow**, as a partner might migrate GET before POST.

### Avoid Random Routing That Splits a Contract

If a gateway randomly routes 10% of `/v1` requests to v2 logic **returning the new representation**, v1 clients will intermittently get v1 JSON and v2 JSON. That is not a safe canary.

An **infrastructure canary** can route a share of requests **under the same v1 contract** to a new behavior-equivalent implementation. A **contract canary** must be **consumer opt-in** or use an adapter returning the representation matching the client's chosen version.

## 15. Sample Rollout Phases for a Partner API

An illustrative schedule set after the present date:

| Phase | Illustrative Timeframe | Primary Work | Exit Criteria |
|---|---|---|---|
| 0. Preparation | 12/2026 | V2 contract, sandbox, migration guide, SDK tests | Tests and owner sign-off |
| 1. Internal | 01/2027 | Internal services/SDKs call v2 | No critical regressions |
| 2. Pilot | 02/2027 | Selected opt-in partners | Stable SLOs, correctness, support |
| 3. Expansion | 03–04/2027 | Most new partners adopt v2 | Traffic and error budget met |
| 4. Tail Migration | 05–06/2027 | Assist partners remaining on v1 | Confirmed transition checklist |
| 5. Retirement Decision | Post-review | Evaluate sunset per policy | No critical blockers remaining |

This is **not a commitment to shut down v1 on any fixed date**. Schedules must align with legal contracts/SLAs, partner maintenance windows, active mobile versions, retention rules, and risk levels.

### Migration Status Is More Than "Done / Not Done"

A consumer may pass through states:

```text
DISCOVERED -> CONTACTED -> TESTING -> PILOT
           -> PARTIALLY_MIGRATED -> FULLY_MIGRATED
           -> VERIFIED_NO_V1_USAGE
```

If a client uses v2 for GET but stays on v1 for an infrequent webhook or batch job, it cannot yet be marked fully migrated.

## 16. Migration Guides Must Be Actionable for Consumers

A notice saying "please use `/v2`" is insufficient. Provide a **mapping table**:

| Item | V1 | V2 | Consumer Action Needed |
|---|---|---|---|
| Read order | `GET /v1/orders/{id}` | `GET /v2/orders/{id}` | Switch route on opt-in |
| Payable amount | `totalAmount` | `pricing.payableMinor` | Update field mapping, preserve unit |
| Currency | `currency` | `pricing.currency` | Update path / validate enum |
| Async create | `POST /v1/orders` returns 201 | `POST /v2/order-jobs` returns 202 | Poll job, handle final outcome |
| Error format | `{"code","message"}` | Problem Details + `code` | Parse new error contract |
| List pagination | `page` + `size` | `cursor` + `limit` | Do not convert page numbers to cursors |
| Auth | V1 scopes per policy | V2 scopes per policy | Request new scopes if needed without lowering security |
| Webhook | Event schema v1 | Event schema v2 | Update consumer, preserve proper ACK/retry |

For each change, documentation needs **before/after HTTP examples**, error codes, and edge-case conditions—not just a field-name table.

### Questions a Migration Guide Should Answer

1. Which parts of the request must the client change?
2. How do representations, optional/nullable fields, and defaults differ?
3. Did **meaning**, units, or enums change?
4. How do sync/async behavior, statuses, and resource links differ?
5. Did auth scopes or CORS policies change?
6. How do retry, idempotency, timeouts, rate limits, and pagination differ?
7. Which versions must remain supported for stored jobs/events?
8. Can the client roll back, and could rollback duplicate business operations?

**Good documentation lets consumers code and test; it does not merely announce v2 exists.**

## 17. OpenAPI and SDKs: Describe Two Contracts as Usable Products

An illustrative OpenAPI excerpt:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      deprecated: true
      summary: Read an order using the v1 contract
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string}
      responses:
        '200':
          description: V1 order representation
  /v2/orders/{orderId}:
    get:
      summary: Read an order using the v2 contract
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string}
      responses:
        '200':
          description: V2 order representation
```

This is **only an excerpt**, not a complete OpenAPI document. Production requires full response schemas, security schemes, error responses, examples, and exact constraints.

### SDK Version Differs From API Contract Version

An SDK release `3.2.0` might support both `/v1` and `/v2`. Conversely, an SDK `2.0.0` does not necessarily correspond to API v2. Publish a compatibility matrix:

| SDK | API v1 | API v2 | Notes |
|---|---|---|---|
| SDK 1.x (example) | Supported | No | For legacy clients |
| SDK 2.x (example) | Supported during transition | Supported | Explicit API version selector |
| SDK 3.x (example) | No longer supported on schedule | Supported | Only once v1 retirement is announced |

Do not silently switch the SDK default from v1 to v2 in an unannounced update, especially when semantics differ. **The API version must be selected explicitly or follow a documented default.**

## 18. Protecting V1 Clients While the Domain Continues Evolving

Continuing to support an old version does not mean freezing all internal structures. You can refactor databases, frameworks, and domain services as long as you preserve the **observable contract** for v1.

Items to re-verify after every domain change:

- `totalAmount` remains payable total, not subtotal.
- `GET /v1/orders` preserves committed sorting and pagination.
- `POST /v1/orders` still returns the right status/body/`Location`.
- `PATCH` continues respecting `If-Match` and null/omission semantics.
- Error codes and machine-readable fields stay stable.
- Tenant/ownership authorization is never relaxed.
- Retries with an old `Idempotency-Key` do not create new effects.
- V1 webhooks maintain stable event IDs across delivery retries.
- `Cache-Control`/ETag/cursors do not silently change behavior.

**Parallel operation increases regression-testing scope:** every domain change can affect both adapters.

## 19. Contract Tests Should Run as a Version Matrix

When v1 and v2 coexist, testing each endpoint in isolation is not enough.

| Consumer | API | Evidence Needed |
|---|---|---|
| Client v1 | New v1 adapter | Reads/writes and errors match contract v1 |
| Client v2 | New v2 adapter | Reads/writes and errors match contract v2 |
| Client v1 | Data written by v2 | No crashes/misreads, or explicit rejection policy |
| Client v2 | Data written by v1 | Reads valid state and defaults |
| V1 job/status | New v2 deployment | Old in-flight jobs remain pollable while committed |
| V1 webhook consumer | New producer | Event schema v1 remains valid and retry preserves ID |
| V2 webhook consumer | New producer | Schema v2 and semantics correct |
| Concurrent V1/V2 | Same resource | Preserves concurrency control, authorization, idempotency |

### Three Compatibility Layers to Test

1. **Syntax:** media-type/schema parsing, required/optional, enums, nulls, pagination shape.
2. **Semantics:** amounts, currencies, state transitions, ownership, and timestamp meaning.
3. **Behavior:** status/errors, retries, idempotency, caching, timeouts, side effects.

A "green v1 test" only proves the covered cases; add negative cases, network faults, concurrency, and rare states where risk is significant.

## 20. Consumer-Driven Contracts and Partner Sandboxes

Partners generally cannot share internal source code with the provider. The provider can supply:

- V1/v2 sandboxes sharing aligned state or equivalent datasets, with clear limits.
- OpenAPI schemas and complete **fixtures**.
- Sample contract tests covering requests, responses, and errors.
- Test datasets with draft, shipped, cancelled, and unauthorized orders.
- Test cases for retry after timeout, duplicate requests, and ETag conflicts.
- A migration checklist for partners to self-verify completion.
- Contract-change notification mechanisms and support channels.

**Sandboxes must never charge money or push unintended production webhooks.** During pilot phases, isolate test credentials, test tenants, and secrets; avoid real personal data unless necessary.

### Example Consumer Contract

```text
Consumer: ERP partner A
Given:
  Order ord_2048 belongs to partner A tenant
  subtotal = 280000 VND; discount = 30000 VND

When:
  GET /v1/orders/ord_2048

Then:
  HTTP 200
  body.totalAmount = 250000 (final payable)
  body.currency = "VND"

When:
  GET /v2/orders/ord_2048

Then:
  HTTP 200
  body.pricing.payableMinor = 250000
  body.pricing.subtotalMinor = 280000
```

This is a contract example over **one domain state**, checking that v1 and v2 never compute two different amounts.

## 21. Traffic Shadowing: Comparing Without Duplicating Side Effects

**Shadow traffic** duplicates a slice of live requests to the new implementation to compare outcomes **without returning the shadow response to users**. It can help verify read logic.

```mermaid
flowchart LR
  C["Client v1"] --> G["Gateway"]
  G --> A["V1 authoritative response"]
  G -.-> S["Shadow v2: isolated/dry-run"]
  A --> C
  S --> M["Diff metrics (redacted)"]
  A --> M
```

**Extreme hazard:** never mirror `POST /payments` or `POST /orders` to v2 and let both **execute side effects**. Shadowing is not a write-effective canary.

Safeguards:

- Only shadow **safe reads** or use verified dry-run/test isolation.
- Isolate credentials/tenants and never log secrets.
- Do not grant broader permissions solely for shadowing.
- Throttle throughput so shadow traffic does not overload DBs or downstreams.
- Compare **canonical semantic outcomes**, not byte-for-byte JSON across different schemas.
- Explicitly list which requests cannot be safely shadowed.
- Do not overlook sensitive-data leakage in diffs between representations.

### When Testing Write Behavior

Use **test tenants**, mock PSPs, synthetic transactions, or sandboxes. For production writes, shift a real cohort to v2 via opt-in; **never duplicate the same operation to execute on two implementations concurrently**.

## 22. Contract Canary Differs From Deployment Canary

Two concepts:

| Type | Goal | Safety Condition |
|---|---|---|
| **Deployment canary** | Verify a new build of a v1/v2 implementation | **Keeps the exact contract** the caller expects |
| **Contract canary** | Verify consumers using the new v2 contract | Consumers **explicitly opt into v2**, with rollback capability |
| **Shadow traffic** | Compare secondary output without affecting responses | Creates zero new business effects |
| **A/B business experiment** | Test new product behavior | Must clarify whether it changes contracts |

If a gateway routes 5% of `/v1` requests to an endpoint returning v2 JSON, that is **probabilistically breaking v1**, not a safe rollout.

### Consumer Transition Path

Consumers can enable a v2 feature flag on a small cohort, provided they:

- Pin the version **per logical operation** when workflow steps must share semantics.
- Never switch versions between retries of **an in-flight operation** unless cross-version idempotency mapping is explicitly designed.
- Support rolling back **future calls** only while already-created data/operations remain readable.
- Emit telemetry tagged by requested/resolved version, client/cohort, and outcome.
- Never flip a feature flag randomly between a **create POST** and **GET Location** when URI/job resources differ.

## 23. Idempotency and Business Identity Must Span Version Upgrades

A logical payment operation might pass through v1 then v2 because the client just upgraded or failed over:

```http
POST /v1/payments HTTP/1.1
Idempotency-Key: checkout-2048
Content-Type: application/json

{"orderId":"ord_2048","amount":250000}
```

After a timeout, client v2 sends:

```http
POST /v2/payment-intents/pi_2048/captures HTTP/1.1
Idempotency-Key: checkout-2048
Content-Type: application/json

{"amountMinor":250000,"currency":"VND"}
```

**An identical `Idempotency-Key` string alone is not enough** for two endpoints to recognize the same logical request. Request fingerprints, operation scopes, and contracts differ. If the two adapters treat them as independent operations, double capture can occur.

### Proper Protection

- Maintain stable **business operation identity** such as `paymentIntentId` or `captureOperationId` across versions.
- Enforce unique effects in the domain via business invariants.
- Distinguish **per-endpoint/version request idempotency** from **cross-endpoint business deduplication**.
- Define migration state: must an operation started in v1 be retried on **v1**, or does a version-neutral status endpoint exist?
- When outcome is unknown, use `IN_PROGRESS`/`UNKNOWN` status and reconciliation rather than switching versions to "retry" with a new key.
- Never return a cached response from another version to a client that does not accept that schema.

**Practical client rule:** keep the **same version/endpoint and same request key** across retries of an in-flight operation unless migration docs explicitly specify how to bridge operations between versions.

## 24. Concurrency: V1 and V2 Updating the Same Resource

A customer uses mobile app v1 while an operations agent uses portal v2 to edit the same order. If both versions can write:

- `If-Match`/ETags or revisions must reference the **same canonical state**.
- Concurrent domain state transitions must never violate invariants.
- The v1 adapter must not ignore new revisions simply because fields live elsewhere.
- Post-transaction events must reflect the correct version/sequence.
- Field updates must pass through the respective version's authorization and validation.
- If v1 does not understand a state created by v2, enforce a safe rejection policy rather than overwriting it.

Example:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
If-Match: "rev-18"
Content-Type: application/merge-patch+json

{"shippingAddress":{"city":"Đà Nẵng"}}
```

If v2 just committed `rev-19`, the request with `If-Match: "rev-18"` can receive:

```http
HTTP/1.1 412 Precondition Failed
ETag: "rev-19"
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/stale-resource-version",
  "title":"Resource version is no longer current",
  "status":412,
  "code":"STALE_RESOURCE_VERSION"
}
```

This example assumes both versions share the same revision scheme. If v1 and v2 ETags cover **different representations**, do not arbitrarily reuse a single strong ETag across two distinct JSON bodies. You can pair per-representation ETags with an **internal domain revision** to protect conditional updates under an explicit client contract. Strong validators must reflect representation bytes, not solely an internal domain version number.

## 25. Caching and CDNs During Parallel Operation

With URI versioning:

```text
/v1/orders/ord_2048
/v2/orders/ord_2048
```

Different URIs normally separate cache keys by URL, though Authorization, tenant, field selection, and freshness still require inspection.

With header/media-type versioning:

```http
GET /orders/ord_2048 HTTP/1.1
API-Version: 2027-01-15
```

Responses may require:

```http
HTTP/1.1 200 OK
Vary: API-Version
Cache-Control: private, no-store
Content-Type: application/json
```

**`Vary: API-Version` does not by itself make personal data safe for shared caches.** Scope cache keys and policies by permissions/tenant or avoid shared caching for sensitive responses.

### Operational Bugs to Avoid

- CDN caching a v2 response and serving it to a v1 client.
- Reusing one strong `ETag` across two byte-different representations.
- Failing to invalidate both v1 and v2 caches after a domain update.
- Caching a `301/308` redirect v1→v2 and breaking subsequent requests.
- Reusing a v1 pagination cursor on v2 despite different sort/filter semantics.
- Path-only cache keys when version selection happens in headers.
- Overwriting CORS `Vary: Origin` when adding `Vary: API-Version`.

When setting `Vary`, **merge** all request headers that affect representation selection without wiping existing `Vary` values.

## 26. Authentication and Authorization Must Not Weaken Across Branches

Supporting v1 does not permit leaving weak auth permanently enabled. Both versions must enforce:

- Token signature/expiry/issuer/audience or session rules per current policy.
- Resource, tenant, field, and action permissions.
- BOLA/IDOR protection: never allow v1 to read another tenant's ID simply because a policy update was skipped.
- Never allow **downgrading to v1** to bypass v2 scopes or validation.
- Never keep legacy admin routes open just to satisfy under-privileged partners.
- Audit logs keyed by business actor and operation, not just HTTP version.
- CORS origin allowlists and CSRF defenses when browser cookies are used.
- Never leak new personal fields into v1 responses just because the domain model acquired them.

### Fixing Security Vulnerabilities May Break Legacy Behavior

If v1 previously leaked another tenant's orders, fix it immediately for safety even if a consumer relied on that bug. Distinguish **committed compatibility** from **incorrect, insecure behavior**. Never delay patching a vulnerability in order to preserve illicit "compatibility."

### Migrating From API Keys to OAuth

An authentication migration requires:

1. Defining appropriate scopes and client credentials.
2. Provisioning new permissions before retiring old credentials.
3. Testing token expiry/refresh and `401`/`403` handling.
4. Bounding overlap windows, monitoring credential exposure, and revoking on schedule.
5. Avoiding lazily accepting both mechanisms indefinitely in ways that weaken policy.
6. Using partner notices and approved support milestones.

Versioning alone does not substitute for an authentication migration plan.

## 27. Quotas, Rate Limiting, and Performance Across Two Versions

When both v1 and v2 are live, a partner might call **the same business logic across both versions** to double effective quota if limits are counted solely per route.

Example:

```text
/v1/orders: 1,000 requests/min
/v2/orders: 1,000 requests/min
```

If counted independently, callers get 2,000 calls/minute even though backend capacity did not change. Design:

- Quotas keyed by **client/tenant/business operation** across both versions when sharing underlying resources.
- Concurrency limits/weighted cost for heavier v2 requests.
- Retry budgets that do not reset simply by changing URLs or SDKs.
- Circuit breakers and load shedding protecting the shared downstream.
- SLOs tracked per contract version and overall dependency health.
- Reserved capacity for v1 within its compatibility window so v2 traffic cannot starve v1.

**A v2 request may be costlier than a v1 request** due to expanded fields or data aggregation. Request-count rate limits may not capture true cost; measure work units where appropriate.

## 28. Webhooks and Events During Parallel Support

Integrations typically involve both **inbound API calls from partners** and **outbound webhooks from the API**. Moving GET/POST to v2 does not guarantee webhook consumers are ready.

Suppose the producer emits `order.shipped`:

- Legacy subscribers understand schema 1.0 only.
- New subscribers want schema 2.0 with extra tracking info.
- Both need a shared **event identity** so retries do not create duplicate effects.

### Per-Subscription Versioning Model

```json
{
  "subscriptionId":"sub_71",
  "endpoint":"https://partner.example.test/webhooks/orders",
  "eventTypes":["order.shipped"],
  "eventSchemaVersion":"1.0"
}
```

Another subscriber can opt into `2.0`. This **does not require REST API versions and webhook schema versions to share the same numbers**.

### Emitting Two Representations

When one domain event is serialized into v1 and v2 for two subscribers:

- Preserve the **logical event ID/source** per published semantics.
- Assign distinct **delivery IDs** per subscription/attempt.
- Never generate two **domain events** merely to serialize two JSON formats.
- If dual-delivery configurations temporarily deliver both v1 and v2 payloads to one consumer, enforce **duplicate-effect protection**.
- Verify compatibility of required fields, enums, signatures, timestamps, retries, and error ACKs.
- During changeovers, keep the canonical outbox event immutable and render subscriber-specific versions per contract.

### Avoid Resetting Event IDs When Changing Schemas

```text
Business occurrence: order ord_2048 shipped
Logical eventId: evt_8f76a6d2
Webhook v1 delivery: schema 1.0, deliveryId del_A
Webhook v2 delivery: schema 2.0, deliveryId del_B
```

This model works when the system **defines a shared event identity** across representations. If an upstream provider generates new event IDs upon republishing, consumers need an additional business identifier for deduplication. **Never infer event equivalence solely from similar payloads.**

## 29. Asynchronous Jobs Can Outlive an API Release

Suppose v1 allows creating export jobs:

```http
POST /v1/export-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: export-2048

{"format":"csv","from":"2026-11-01","to":"2026-12-01"}
```

Response:

```http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_71
Content-Type: application/json

{"id":"job_71","status":"queued"}
```

A job may run for hours. Mid-flight, v2 deploys. If `/v1/export-jobs/job_71` is deleted immediately, v1 clients cannot poll results even though the job is still running.

### Long-Lived Obligations

- Old status/resource URIs remain functional through the committed **job retention window**.
- Artifact downloads enforce authorization; a job ID is not a bearer credential.
- Completion callbacks/webhooks use the subscriber's configured schema.
- `resultExpiresAt` and expired-artifact error shapes are documented.
- Jobs created under the old contract still execute with proper fields, defaults, and units under newer workers.
- Cancellation/retry/state transitions preserve proper mappings and business invariants.
- If status URIs must migrate, provide opt-in/redirect semantics verified on old SDKs.

**Retiring API routes cannot rely on fresh request counts alone; account for previously created resources and in-flight workflows.**

## 30. Errors and Problem Details Must Be Version-Aware

V1 may return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{"code":"ORDER_NOT_CANCELLABLE","message":"Order cannot be cancelled"}
```

V2 may adopt Problem Details:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/order-not-cancellable",
  "title":"Order cannot be cancelled",
  "status":409,
  "code":"ORDER_NOT_CANCELLABLE"
}
```

Never let new exception middleware **accidentally convert all v1 errors into the v2 schema**. Legacy clients may inspect `error.code` or a specific content type.

### Error Cases Requiring Explicit Review

- Validation errors, field paths, and localization.
- `401` + `WWW-Authenticate` on expired tokens.
- `403`/`404` and resource-existence hiding policies.
- `409` business state conflicts.
- `412` ETag/`If-Match` concurrency conflicts.
- `429` and `Retry-After`.
- `503`/`504`, timeouts, and unknown outcomes.
- Unsupported/deprecated version errors.

**Do not treat all errors as interchangeable JSON**, and never convert `403` into `200` just to keep a frontend from crashing. Behavioral compatibility includes **expected error shapes** consumers handle.

## 31. Deprecation Is Not Immediate Service Shutoff

Distinguish three states:

| State | Meaning | Client Expectation |
|---|---|---|
| **Supported** | Maintained and supported per commitments | May continue normal use |
| **Deprecated but supported** | Discouraged for new integrations; migration path published | Should migrate; continues working inside compatibility window |
| **Retired / sunset** | Version no longer served per published policy | Must not depend on legacy endpoints |

**Deprecation does not automatically mean requests start failing.** During deprecation, v1 normally continues honoring its contract to give callers migration time.

### Notification Headers

HTTP provides `Deprecation`, `Sunset`, and `Link` headers for lifecycle communication. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Wed, 30 Jun 2027 00:00:00 GMT
Link: <https://api.example.test/docs/migrate-v1-to-v2>; rel="deprecation"
Cache-Control: private, no-store

{"id":"ord_2048","totalAmount":250000,"currency":"VND"}
```

Timestamps/dates in this example are **illustrative only**; real systems must emit timestamps matching official schedules and header syntax. `Deprecation` and `Sunset` do not replace **partner emails, changelogs, portals, SDK release notes, and support coordination**.

### Still Need Appropriate Timing

Mobile apps on v1 may stay un-updated on devices for months. B2B contracts may mandate long notice windows. **Sunset dates must be approved based on SLAs/legal/risk**, not assumed simply because v2 launched.

## 32. Handling Requests After Retirement Date

Once v1 is no longer served, several options exist:

- Return an explicit code like `410 Gone` **when the server knows the resource/endpoint is permanently retired** and policy applies.
- Return `404 Not Found` where routing/security policy prefers not disclosing extra information.
- Return a machine-readable error representation with a migration link, if safe.
- Keep a dedicated migration-info documentation endpoint active for an appropriate period.

Avoid using `426 Upgrade Required` as a generic "switch to v2 API" response: in HTTP, `426` governs **protocol upgrades** tied to the `Upgrade` header, not every REST major version shift.

### Never Blindly Redirect POST Requests

A retired v1 `POST /payments` must not automatically redirect to v2 POST merely to keep traffic flowing, because:

- Request schemas differ.
- Authentication/scopes differ.
- Idempotency fingerprints and operation scopes differ.
- Unit semantics may change.
- Clients may fail to follow redirects while preserving method/body.
- Duplicate payments could occur.

**Prefer clear errors and deliberate consumer migration**, unless you have a verified adapter/redirect proven to preserve semantics and safety across all supported cases.

## 33. Measuring Migration Progress With Context-Aware Data

A useful dashboard tracks:

| Metric / Dimension | Question Answered |
|---|---|
| `requests_by_api_version` | Is v1/v2 traffic rising or falling? |
| `distinct_active_clients_by_version` | How many active v1 clients remain? |
| `last_seen_version_per_client` | How long has a specific client been quiet? |
| `endpoint_usage_by_version` | Which v1 endpoints have not migrated? |
| `error_rate_by_version` | Is v2 increasing 4xx/5xx? |
| `latency_p95_p99_by_version` | How did SLOs/costs change? |
| `business_effects_by_version` | Are there duplicate or missing effects across the shared domain? |
| `idempotency_replay_by_version` | Are cross-version retries safe? |
| `webhook_subscriptions_by_schema` | Which subscribers still need v1 events? |
| `jobs_in_flight_by_contract` | Are v1 jobs still running? |
| `cursor_and_artifact_retention` | Do old resources still require routes? |
| `migration_support_incidents` | Which partners are struggling? |
| `security_policy_denials_by_version` | Are auth checks missed on any version? |

These metric names are **illustrative**. Avoid putting user IDs, raw tokens, order IDs, or webhook secrets into metric labels (high cardinality and privacy risk). Client-specific details belong in access-controlled logs/reports for legitimate support.

### Two Pitfalls When Reading Metrics

1. **Zero v1 traffic this week does not prove zero dependency:** month-end jobs and offline mobile apps exist.
2. **Rising v2 request counts do not prove migration succeeded:** clients might test v2 on GET while still paying via v1, or retry storms might inflate attempt counts.

Monitor **per use case and business outcome**, not merely raw HTTP request totals.

## 34. Criteria for Deciding When V1 Can Safely Retire

An evidence-based "go/no-go" checklist:

- Required consumers have **signed off on migration**, or a contractual basis exists to stop support.
- Remaining v1 traffic is investigated, including cron, month-end batches, and offline mobile clients.
- No active jobs/statuses/result artifacts depend on v1 within retention commitments.
- V1 webhook/event schemas are either independently supported as needed or migrated.
- Data written by v2 no longer requires v1 read/write support, or an explicit policy covers it.
- V2 passed contract, load, security, and fault-injection tests.
- Deprecation/sunset notices, guides, and partner assistance were delivered.
- Gateways, CDNs, caches, dashboards, and SDK docs are updated.
- Handling for leftover requests, error codes, and migration links is ready.
- Monitoring and incident escalation are staffed during and after retirement.
- An explicit decision governs whether **read-only legacy endpoints** stay open temporarily.

**All internally managed clients upgrading is insufficient if uncontrolled public consumers remain.** Public support policies and contractual terms determine mandatory scope.

## 35. Rollback During Parallel Operation: Easy in Routing, Hard in Data

If v2 exhibits bugs, you can pause a pilot cohort and route **new calls** back to v1. However, rollback is not always safe if:

- V2 wrote an enum/state v1 does not recognize.
- V2 created jobs whose URIs only v2 serves.
- V2 emitted new event schemas unreadable by old consumers.
- V2 mutated monetary/tax fields not automatically reversible.
- V2 initiated PSP operations—you cannot "roll back a payment" by flipping a route.
- V2 issued tokens/scopes under a new auth model.
- Backfills/dual-writes are not yet consistent.

### Two Kinds of Rollback

| Kind | Reality | Can It Execute Quickly? |
|---|---|---|
| **Traffic rollback** | New requests return to the old contract/implementation | Often yes, **if data and workflows remain compatible** |
| **State rollback** | Reversing committed domain/data changes | Difficult; may be impossible for external side effects |

**Never promise "we have a feature flag so we can roll back"** once v2 has written incompatible data or triggered irreversible side effects.

### Design Rollback Before Rollout

1. Identify schemas/states unreadable by v1.
2. Defer features producing incompatible data during early pilots if needed.
3. Prepare tested data migration/reconciliation scripts.
4. Isolate in-flight operations to finish under their originating contract.
5. Preserve outbox/event identities and business operation IDs.
6. Define automated canary abort thresholds and decision authority.
7. For security incidents, prioritize containment even when clients cannot roll back.

## 36. Fault Injection to Test Coexistence

Do not stop at testing GET 200. Inject faults at critical boundaries.

| Fault | Coexistence Risk | What Test Must Prove |
|---|---|---|
| Router chooses wrong version | V1 receives v2 JSON | Zero cross-version response leakage |
| CDN mis-caches | Wrong v1/v2 or tenant body served | Proper cache keys/`Vary` and privacy |
| V2 writes new enum | V1 misreads state | Explicit safe fallback/denial policy |
| New DB migration only partially backfilled | V1/v2 amount divergence | Invariants and reconciliation hold |
| Client retries POST while changing version | Duplicate business effect | Stable business ID prevents double commit |
| PSP timeout | Outcome unknown | Version not switched to double-charge |
| V2 crashes after DB commit | Caller retries | Accurate idempotency/outcome status |
| V1 job running during v2 deploy | Status endpoint vanishes | Compatible job/status handling |
| V1 webhook subscriber offline | Producer changes schema | V1 schema kept and retried properly |
| Consumer receives both v1/v2 events | Double ledger entry | Logical event/business deduplication |
| Legacy v1 security policy | Auth bypass via downgrade | Authorization enforced on both versions |
| Heavy v2 request load | V1 starvation | Weighted quotas/bulkheads protect capacity |
| Shortened cache TTL/quotas | Old SLO degraded | Contracts/metrics remain isolated per version |
| Rollback after v2 writes | Data unreadable by v1 | Practical canary rollback plan |

### Priority Failure Scenarios

- Lost response after a `POST` commit while the client upgrades between attempts.
- Same resource edited concurrently via v1 and v2.
- V1 client still operating with old ETags/cursors.
- Legacy SDK build that only parses v1 enums.
- Partner token scopes altered mid-rollout.
- Partner sending scheduled month-end v1 batch requests.
- V1 job completing after the planned sunset time.
- Gateway route rolling updates leaving some nodes unaware of the new version.

Each test measures **HTTP outcome, business state, permissions, effect counts, and recovery**, not merely `200` status counts.

## 37. End-to-End Migration Playbook

A concise playbook:

### Step 1 — Define Real V2 Value

Document the problems v1 cannot solve, syntax/semantic/behavioral changes, and **why a compatible in-place v1 change is impossible**.

### Step 2 — Protect Canonical Domain Invariants

Verify monetary calculations, tenant authorization, state machines, concurrency, and business uniqueness in the shared domain; avoid diverging financial logic across versions.

### Step 3 — Build API and Data Adapters

Implement explicit routing, v1/v2 request validation, response/error mapping, cache keys, and dual-read/dual-write/backfill where needed. Guarantee data written during rollout stays readable across supported boundaries.

### Step 4 — Publish Contract Artifacts

Dual-version OpenAPI specs, SDK version selector, changelog, migration guide, sandbox fixtures, error-code mappings, auth scopes, and retry rules.

### Step 5 — Matrix Testing

Old consumer/new provider, new consumer/old provider where rollout requires, concurrent v1/v2 resource edits; inject timeouts, duplicates, and external side-effect failures.

### Step 6 — Limited Pilot

Select willing consumers, enable v2 for rollback-safe use cases, monitor latency, 4xx/5xx, auth denials, state divergence, and support incidents.

### Step 7 — Migrate and Verify

Shift cohort by cohort or endpoint by endpoint, verify with partner owners, observe **zero lingering v1 dependency** across infrequent workflows, and record evidence.

### Step 8 — Announce Retirement Schedule

Publish version deprecation, realistic sunset dates, migration assistance, and post-retirement error responses. Never deduce a shutdown date solely from an early pilot passing.

### Step 9 — Contract the System

Remove legacy adapters, schemas, feature flags, and storage only after retention, job, event, and consumer obligations are settled. Maintain runbooks and observability after v1 shutdown.

## 38. Architecture Decision Matrix

| Situation | Reasonable Starting Choice | Caution |
|---|---|---|
| V2 only adds an optional response field | May stay on same version after testing | Strict decoders and privacy |
| V2 changes meaning of `totalAmount` | New version/field, parallel adapters | Never mutate v1 semantics |
| Mobile upgrades slowly | Sufficient v1/v2 overlap window | Offline requests, long-lived app releases |
| ERP runs month-end batches | Migrate by partner/use case | Do not assume v1 is unused from quiet weekly traffic |
| Sync POST becomes async job | Dedicated new endpoint/contract | Status, idempotency, job retention |
| Offset pagination shifts to cursor | Parallel endpoints/versions | Never replay v1 cursors on v2 |
| New DB column needed | Expand/backfill/dual compatibility | Rollback-data-read compatibility |
| Independent webhook versioning needed | Version per subscription/payload | Event identity, duplicate deliveries |
| Tenant-isolation vulnerability found | Patch both versions immediately | Never cite compatibility to keep a bug |
| Want to test v2 against real traffic | Opt-in pilot / safe read shadow | Never shadow side-effecting writes |
| V1 must retire due to cost | Retirement policy and migration support | Consumer, job, and event obligations |
| V2 writes data v1 cannot read | Restrict rollback or add adapter | Do not promise universal rollback |

## 39. Anti-Patterns to Avoid

| Anti-Pattern | Why It Fails | Use Instead |
|---|---|---|
| Mutating v1 behavior in place because v2 exists | Old clients still break | V1 adapter preserving old contract |
| Reusing one new serializer for all versions | V1 receives v2 schema | Version-specific representations |
| Copying entire domain logic into v2 | Business/auth logic drifts apart | Shared invariants, isolated adapters |
| Treating API version = separate DB by default | High sync/reconciliation cost | Canonical model when appropriate |
| Randomly routing v1 traffic to v2 bodies | Probabilistically breaks clients | Consumer opt-in to v2 |
| Redirecting all v1 POSTs to v2 | Changes schemas, fingerprints, effects | Explicit migration / verified adapter |
| Shadowing production payment writes | Double charges | Safe read shadowing or sandbox |
| Testing v2 only with new clients | Misses v1 and mixed rollouts | Compatibility matrix |
| Bumping `/v2` and dropping prior idempotency | Duplicate effects across retries | Business operation identity |
| Using one strong ETag across two JSON formats | Violates representation validator semantics | Per-representation ETag + domain revision |
| Caching header-versioned APIs without `Vary` | Mixes v1/v2 responses | Accurate cache key / `Vary` |
| Enforcing strict auth on v2 while relaxing v1 | Downgrade bypass | Consistent authz, immediate security fixes |
| Dropping v1 DB columns while old workers run | Destroys rollback safety | Expand–migrate–contract |
| Assuming low v1 traffic means zero users | Month-end/offline clients remain | Owner sign-off and full business cycles |
| Measuring HTTP status only, ignoring effects | Misses double payments | Domain/operation metrics |
| Marking deprecated only in OpenAPI | Partners miss updates | Notices, docs, direct outreach |
| Shutting down v1 before jobs hit retention | Clients fail polling/downloads | Job lifecycle commitments |
| Issuing fresh event IDs on v2 webhook retries | Breaks consumer deduplication | Stable logical event identity |
| Promising full rollback via feature flag | External effects/data already committed | State-aware rollback plan |
| Keeping vulnerabilities for compatibility | Ongoing security exposure | Controlled remediation |

## 40. Case Exercise

Suppose an orders API currently runs v1 and newly launches v2. V1 returns `totalAmount` as the post-discount payable amount; v2 returns `pricing.payableMinor`. Consumers include mobile clients, partner ERPs running month-end batches, and webhook subscribers using schema 1.0. Data shares one domain, and payments use a business operation ID for deduplication.

**Q1.** If v2 changes subtotal presentation, can we modify v1 `totalAmount` to return pre-discount subtotal so both versions "share code"?

**Q2.** Why is serving `/v1` and `/v2` from the same server binary still considered parallel version support?

**Q3.** A gateway randomly routes 10% of `/v1/orders` requests to return the v2 representation. Is that a safe contract canary?

**Q4.** The API version uses the `API-Version` header, while the CDN keys cache entries only by path. What is the risk and fix?

**Q5.** V2 adds status `on_hold`, while SDK v1 only knows three legacy enum values. What happens when v1 reads records written by v2?

**Q6.** V1 uses offset pagination and v2 uses cursors. Should clients pass a v2 `nextCursor` directly into v1 `page`?

**Q7.** A payment POST on v1 times out, then the user upgrades the mobile app to v2. Should the client generate a new `Idempotency-Key` and immediately send a v2 POST?

**Q8.** A partner calls v2 GET daily, yet still calls v1 for month-end reporting. Can we mark them fully migrated?

**Q9.** The backend team wants to drop the `total_amount` column immediately after deploying v2. What must be checked first?

**Q10.** V2 only passed `200 OK` happy-path tests. Why does that not prove compatibility?

**Q11.** Webhook event `evt_71` sends schema 1.0 to subscriber A and schema 2.0 to subscriber B. Should two distinct domain events with two business effects be created?

**Q12.** A relay worker retries a schema 1.0 webhook after a timeout. How should event ID vs. delivery attempt ID behave?

**Q13.** A v1 export job was created before rollout and finishes after v2 launches. What must stay protected?

**Q14.** V2 uses new token scopes. Should we disable resource authorization on v1 so legacy partners do not get errors?

**Q15.** Some users shift to v2, causing v1 p99 latency to spike because both share an overloaded DB. Can the v2 rollout be deemed successful?

**Q16.** Shadow traffic copies live v1 refund POSTs into v2. What is the danger and the safe alternative?

**Q17.** V2 returns `202 Accepted` with a job URI whereas v1 returns `201 Created` with an order URI. Can old clients reuse their existing parser without migrating?

**Q18.** One week passed with zero v1 traffic. Should we immediately sunset v1?

**Q19.** V1 returns `201` and v2 returns `202`, both committing a full capture on the same payment intent. Which layer must enforce uniqueness?

**Q20.** A flag can switch routing back from v2 to v1 after pilot, yet v2 already wrote `on_hold` states unrecognized by v1. Why can rollback fail?

**Q21.** The server wants to return `426 Upgrade Required` to all v1 clients meaning "upgrade your API version." Does that match standard HTTP semantics?

**Q22.** V1 had a cross-tenant read flaw. Fixing v1 causes an old client that exploited the bug to receive 404. Must the bug remain to preserve backward compatibility?

### Answers and Explanations

1. **No.** V1 still promises `totalAmount` is payable. Read canonical domain values and serialize separately; altering meaning breaks old clients even if the JSON schema shape matches.
2. **Because parallel operation means simultaneously serving two contracts**, not mandating two processes or databases. One binary can host both adapters.
3. **No.** Clients expecting v1 who randomly receive v2 representations will fail unpredictably. Contract canaries require opt-in or strict adherence to the requested contract.
4. **Cross-version/leakage risk.** Cache keys must incorporate version / `Vary: API-Version` along with auth/tenant boundaries; private data often should not be shared-cached.
5. **Strict decoders/switches can throw or misinterpret**, or even overwrite states incorrectly. Use safe compatibility mapping or hold incompatible features until v1 clients leave.
6. **No.** Offset and cursor pagination have incompatible semantics; clients must update pagination logic per the migration guide.
7. **No.** The first outcome is unknown. Preserve operation identity, reconcile, retry under the original contract, or use a deliberately designed cross-version lookup; a fresh key risks a double effect.
8. **No.** The partner still depends on a v1 workflow. Track migration status per endpoint/use case, not merely daily traffic.
9. Verify legacy v1 instances/workers, dual-writes, backfills, rollback readiness, job retention, and legacy database readers.
10. Missing 4xx/5xx cases, error schemas, retries, idempotency, auth, concurrent updates, caching, events/webhooks, and v1 client behavior.
11. **No.** One business occurrence can produce multiple representations/deliveries. Keep logical identity and contract-level deduplication; never create duplicate effects.
12. **Keep the same event ID** across retries; delivery IDs/timestamps/signatures can vary per attempt. Inboxes deduplicate on event identity.
13. V1 status URIs, job semantics, result retention, authorization, and event schemas must remain valid until the job finishes and retention expires.
14. **No.** Resource authorization must protect both versions; follow a scoped token migration roadmap without creating downgrade paths.
15. **No.** V2 must meet SLOs without breaking v1 SLOs; measure shared DB capacity, weighted quotas, and bulkheads.
16. Risks **double refunds/payments**, irreversible by HTTP status. Shadow only safe reads or isolated dry-runs; test writes in sandboxes or controlled pilots.
17. **No.** Sync/async lifecycles, `Location` targets, and success semantics differ; clients/SDKs must migrate.
18. **Insufficient evidence.** Check month-end batches, offline mobile usage, owner sign-off, contractual notice, pending jobs/webhooks, and support policies.
19. **The domain/business operation layer** must enforce uniqueness across versions; per-endpoint request idempotency alone is insufficient.
20. Flags only roll back **routing**, not committed data. You need forward/rollback-read strategies, data migration, or continuing v2 support.
21. **Generally no.** `426` is for HTTP protocol upgrades, not generic REST major-version migrations. Use proper retirement policies and errors.
22. **No.** Insecure behavior is not a compatibility obligation. Remediate vulnerabilities across supported versions with coordinated communication.

## 41. Pre-Launch Checklist for Running V1 and V2 in Parallel

- [ ] Clear justification exists for why v2 requires contract changes rather than merely renaming URLs.
- [ ] Inventory covers consumers, owners, mobile/offline apps, partners, webhooks, batches/jobs, and infrequent usage.
- [ ] URI/header/media-type versioning and missing/unknown version rules are explicit.
- [ ] Gateways never route v1 callers into v2 representations contrary to contract.
- [ ] V1 and v2 are documented via OpenAPI/SDKs/examples, including errors, retries, and behavior.
- [ ] Both adapters preserve distinct old/new semantics while enforcing shared domain invariants.
- [ ] Canonical data model has expand–migrate–contract, backfill, dual-write, and rollback plans.
- [ ] Verified v1 reading v2-written data and v2 reading v1-written data, including edge states.
- [ ] Policies cover new enums, nulls/defaults, currency/units, timezones, sorting, and cursors.
- [ ] Auth, scopes, tenant isolation, and field authorization are verified across both versions.
- [ ] Permissions/quotas cannot be bypassed by downgrading or hitting both v1 and v2.
- [ ] Idempotency, business operation IDs, and effect uniqueness hold across versions.
- [ ] Both versions handle `If-Match`/concurrency consistently against canonical state.
- [ ] Cache keys, `Vary`, and per-representation ETags are verified; sensitive data avoids shared caching.
- [ ] Webhook subscriptions/event schema versions migrate independently when needed while preserving event IDs across retries.
- [ ] V1-created jobs preserve status/result downloads throughout retention obligations.
- [ ] Contract tests cover syntax, semantics, behavior, and mixed consumer/provider matrices.
- [ ] Sandbox environments, SDK selectors, migration guides, and partner support are ready.
- [ ] Contract canaries apply only to opt-in consumers; side-effecting production writes are never shadowed.
- [ ] Metrics track traffic, active clients, use cases, latency/errors, effects, jobs, and webhook schemas per version.
- [ ] Traffic rollback vs. state rollback distinction is explicit; external effects are never promised reversible.
- [ ] Deprecation, `Sunset`, notices, retirement roadmap, and post-retirement behavior are published.
- [ ] V1 is never retired solely on short-term zero traffic; scheduled and offline consumers are verified.
- [ ] Go/no-go criteria, accountable owners, and incident response runbooks exist.

**Conclusion:** **Running API v1/v2 in parallel means managing change under control, not duplicating source code and hoping clients migrate on their own.** Legacy consumers must keep receiving their supported contract; new consumers need clear opt-in paths, docs, SDKs, sandboxes, and reconciliation tools. Underneath, versions must share **consistent business invariants and data**, protecting authentication/authorization, idempotency, retries, caching, jobs, and webhooks across their lifecycles. **Expand → migrate → contract** finishes only when evidence confirms supported consumers have migrated, legacy resource obligations have expired, and retirement/rollback plans are verified. Thus, APIs can evolve continuously without disrupting the systems that depend on them.

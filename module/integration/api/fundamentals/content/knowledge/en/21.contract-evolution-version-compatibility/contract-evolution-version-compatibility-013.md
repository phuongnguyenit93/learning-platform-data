# Building a Pre-Release Contract Change Checklist

## 1. Why a Successful Deployment Can Still Be a Failed API Release

A development team deploys a new release of **Shipment API**. Unit tests pass, containers start cleanly, and a quick HTTP test returns `200 OK`. Yet right after release:

- Legacy mobile apps fail to display parcel status because the API started returning `RETURNED`, which the app does not recognize.
- A partner reading `estimatedDeliveryAt` loses delivery estimates because the server replaced it with `deliveryWindow`.
- A worker expecting `POST /v1/shipments` to return `201 Created` unexpectedly receives `202 Accepted` and immediately queries a `shipmentId` that does not yet exist.
- A client retrying `429` after a short delay breaks because error changes converted `429` into `503`, which its SDK classifies differently.
- An intermediary cache continues serving shipment details after access was revoked because `Cache-Control` changed.

Those changes might look "small" inside provider code, yet they **altered the contract consumers depend on**. An API is more than runnable endpoints: it is an interface spanning **syntax, data semantics, HTTP behavior, security, fault tolerance, timing, and upgrade commitments**.

Within the **Contract Evolution, Versioning, and Compatibility** chapter of module `INTEGRATION_API_FUNDAMENTALS`, this lesson builds an actionable **release contract checklist** to apply before every release. Its goal is turning the vague question "Are there any breaking changes?" into **concrete evidence** enabling reviewers, providers, consumers, QA, and operations to decide together.

> **Guiding rule:** Never conclude a change is compatible merely because JSON still parses, OpenAPI diffs show zero red flags, or servers deploy with zero downtime. Examine **what real consumers rely upon** and whether **business postconditions** remain valid after rollout.

### 1.1. Outputs of the Checklist

A meaningful contract review produces:

1. **Change summary** comparing the currently running baseline with the release candidate.
2. **Impact scope inventory** across endpoints, requests, responses, clients, and operational behaviors.
3. **Compatibility and risk assessment** with explicit reasoning rather than a bare "safe" label.
4. **Verification evidence**, including contract tests, integration suites, and failure scenarios.
5. **Rollout and rollback plan**, plus stop/proceed thresholds.
6. **Consumer documentation**, effective dates, and migration paths where needed.
7. **Release decision**: GO, GO WITH CONDITIONS, or NO-GO with named owners.

### 1.2. Checklists Do Not Replace Engineering Judgment

Checklists prevent forgotten questions and record evidence, yet do not automatically prove an API is safe. A `PASS` entry is only trustworthy when backed by tests, spec diffs, production telemetry, or consumer sign-offs. Changes touching money, permissions, sensitive data, or consistency may warrant dedicated review even if schemas barely changed.

## 2. Running Case: Preparing a Shipment API Release

Suppose the API serves a commerce platform and carriers. The currently running version is labeled `v1.8.2`; the candidate release is `v1.9.0`. Version numbers here are **illustrative team conventions**, not a mandate that all APIs use Semantic Versioning.

### 2.1. Current Sample Requests and Responses

Client reading a shipment:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Server response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v7"
Cache-Control: private, no-store

{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "carrierId": "CAR-17",
  "estimatedDeliveryAt": "2026-11-29T10:00:00Z",
  "recipient": {
    "name": "Nguyễn An"
  }
}
```

Creating a shipment:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-5831-1

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17"
}
```

Published behavior currently returns `201 Created` with `Location` and a `shipmentId` immediately queryable under the active contract.

### 2.2. Proposed Changes in the Candidate Release

The product team proposes:

| Change ID | Proposal | Initial Note |
| --- | --- | --- |
| CH-01 | Add nullable/absent response field `trackingUrl` | Potentially compatible extension, though strict decoders and sensitive data need checking |
| CH-02 | Add enum value `RETURNED` to `status` | Can break clients using exhaustive switches |
| CH-03 | Replace `estimatedDeliveryAt` with `deliveryWindow` and drop old field | Breaking change for consumers reading the old field |
| CH-04 | Change POST from synchronous `201` to async `202` | Changes behavior and resource lifecycle; high risk |
| CH-05 | Require `warehouseId` when creating shipments | Legacy requests may be rejected |
| CH-06 | Change validation errors from `422` to `400` | Client/SDK error branching may differ |
| CH-07 | Lower collection max `limit` from 100 to 50 | Clients requesting page size 100 may fail |
| CH-08 | Enable shared caching on personalized shipment GETs | Privacy/authorization leak risk without strict isolation |
| CH-09 | Reduce server-side timeout from 20s to 5s | Increases unknown-outcome states on writes |
| CH-10 | Add endpoint `GET /v1/operations/{id}` | Useful extension, though auth and retention must be defined |

Someone looking only at schema files might spot CH-02, CH-03, and CH-05 while missing CH-04, CH-08, and CH-09. **Checklists must cover changes "outside the schema" too.**

### 2.3. Three Perspectives Required in Every Release Review

**Provider:** "How do I deploy the new routes and business rules?"

**Consumer:** "Do the assumptions inside my SDKs, mobile apps, workers, and reconciliation jobs still hold?"

**Operations & Security:** "Will tweaks to caching, retries, timeouts, scopes, or webhooks spike errors, duplicate actions, or leak data?"

One team must never unilaterally declare compatibility without looking at key consumers.

## 3. Compatibility Is Not a Simple Yes/No Binary

### 3.1. Four Practical Classification Levels

| Classification | Interpretation | Example |
| --- | --- | --- |
| **Compatible under published conditions** | Valid clients on the current contract keep working properly | Adding an independent new endpoint without changing existing ones |
| **Potentially disruptive / risky** | Additive per schema, yet depends on real client runtime behavior | Adding status enum value or response field |
| **Breaking change** | Valid existing clients can fail or misinterpret without upgrading | Renaming required field, changing path, requiring new request field |
| **Insufficient evidence** | Consumer impact, semantics, or testing remains unverified | Lowering timeout without p99 metrics or retry validation |

"Insufficient evidence" must never be forced to `PASS` merely to meet a release date. On critical systems, missing evidence is a valid **NO-GO or scope-reduction trigger**.

### 3.2. Backward and Forward Compatibility

**Backward compatibility** generally means **old consumers** continue operating properly with **new providers** within the old contract. **Forward compatibility** describes an older party accepting messages/data from a newer party under extensibility rules—such as ignoring unfamiliar response fields.

Neither guarantees the other. A new server might accept old request bodies yet still break old clients by returning a new enum. For webhooks, **new webhook providers** pushing payloads to **legacy receivers** require separate evaluation too.

### 3.3. Syntax, Semantics, and Behavior Compatibility

| Layer | Review Question | Example Breakage With Valid JSON |
| --- | --- | --- |
| **Syntax / shape** | Do field names, types, required/nullability, or media types shift? | `estimatedDeliveryAt` replaced by object |
| **Semantics** | What do fields, flags, or error codes actually mean? | `amount` shifts from VND major units to minor units |
| **Behavior** | Do HTTP methods/statuses, side effects, ordering, or retries shift? | POST `201` shifts to `202` |
| **Security** | Who can call what, view which fields, with which scopes? | New required scope added for old consumers |
| **Timing / reliability** | Timeouts, rate limits, retries, freshness? | Shorter deadline or longer cache TTL |
| **Cross-system interactions** | Webhooks, events, idempotency, callbacks? | Events emitted out of prior order |

**A diff with zero changed JSON lines can still be breaking** if the server changes field interpretation, idempotency windows, or operation durability.

### 3.4. "Additive = Non-Breaking" Holds Only Under Conditions

Adding a response field is safe **only if contract consumers tolerate extra fields**. Yet:

- Clients with strict decoders may reject unknown properties.
- Mobile apps with exhaustive enums may crash or misbranch on added values.
- A new sensitive field can alter cacheability and field permissions.
- Adding a "more reasonable" validation rule may reject previously valid requests.
- Adding a required OAuth scope changes access control, not just a string in a spec.

Therefore document the **assumptions** behind any compatibility conclusion, then confirm with consumer contract tests and telemetry.

## 4. First Checklist Step: Establish Exact Change Scope

### 4.1. Use an Explicit Baseline

Never review from memory or a single feature branch alone. Compare candidates against:

1. **Published, supported public contracts:** OpenAPI, AsyncAPI, schemas, error docs, usage rules.
2. **Actual production behavior** where it diverges from specs: document discrepancies rather than silently blessing them.
3. **All supported versions**, not solely the immediately prior release.
4. **Active consumers** and each group's realistic upgrade cadence.

In multi-region deployments, never assume every region currently runs the identical version.

### 4.2. Inventory Affected Endpoints

Minimal change table:

| Change ID | Endpoint/Event | Before | After | Suspect Consumers | Owner |
| --- | --- | --- | --- | --- | --- |
| CH-02 | `GET /v1/shipments/{id}` | `IN_TRANSIT / DELIVERED` | Adds `RETURNED` | Mobile app, WMS worker | API team |
| CH-03 | `GET /v1/shipments/{id}` | `estimatedDeliveryAt: string/null` | `deliveryWindow: object` | Partner portal | API team |
| CH-04 | `POST /v1/shipments` | `201` with ready ID | `202` with operation ID | ERP connector | Workflow team |
| CH-05 | `POST /v1/shipments` | `warehouseId` optional | Required | 3PL integrations | Domain owner |
| CH-08 | `GET /v1/shipments/{id}` | `private, no-store` | Shared cache proposed | All tenants | Security |

Writing "refactor API" in release notes is useless. Checklists require **externally observable changes** tied to owners.

### 4.3. Scope Includes Changes Invisible From Route Tables

Impacts can hide inside:

- Data contracts and serialization.
- HTTP statuses, headers, redirects, cache directives.
- Error codes, Problem Details, and error categorization.
- Pagination, filters, sorting, and defaults.
- Authentication and authorization.
- Idempotency keys, conditional updates, transactions, and event ordering.
- Async jobs, callbacks, webhooks, and delivery retries.
- Throttling, rate limits, timeouts, retries, and circuit breakers.
- SDKs/code generators, documentation examples, schema validators.
- Data retention, privacy, auditing, and deletion policies.
- Dependency failure fallbacks or stale data handling.

**Explicit scope is a prerequisite** for running the rest of the checklist.

## 5. Group A — Request Contract Checks

### 5.1. Questions to Answer

- Did routes/paths rename, restructure hierarchy, or move parameters?
- Did HTTP methods change, or did `GET`/`PUT`/`PATCH`/`POST` semantics shift?
- Did query parameters change names, required flags, defaults, bounds, encoding, or unknown-param behavior?
- Did path/query/header rules change case sensitivity, data types, or value ranges?
- Did `Content-Type` or `Accept` change? Are older media types still accepted?
- Did request bodies alter types, field names, required/nullable flags, formats, units, or lengths?
- Are previously accepted values now rejected by stricter validation?
- Do existing requests now trigger different or duplicate side effects?

### 5.2. Making an Existing Optional Request Field Required Breaks Legacy Requests

Before:

```json
{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17"
}
```

After:

```json
{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "warehouseId": "WH-03"
}
```

If the new server **requires** `warehouseId` on every request, legacy clients still sending the earlier payload fail. Safe evolution options:

1. Initially accept missing `warehouseId` and derive it **unambiguously** from an authoritative source/context when allowed.
2. Release the field as optional, document semantics, update SDKs, and announce migration.
3. Track remaining callers omitting it and assist their upgrades.
4. Make it required only in a **new contract version** or via agreed deprecation policy.

**Never hardcode a guessed default like `warehouseId=WH-DEFAULT`** if warehouse selection affects shipping fees, permissions, or operations; fabricated defaults look "compatible" on paper while corrupting real fulfillment.

### 5.3. Data Type or Unit Shifts Cause Silent Calculation Errors

Example:

```json
{"weight": 2.5}
```

If `weight` previously meant kilograms and the server switches to grams, the schema still says `number` while **semantics fracture badly**. Introduce a clearly unit-tagged field/contract and explicit conversion rather than guessing from UI labels.

Likewise, turning string `orderId` into a number strips leading zeros; turning minor-unit integers into floating-point risks rounding bugs.

### 5.4. Stricter Validation Rules

Suppose `deliveryNote` previously permitted 500 characters and shrinks to 100. Previously valid 300-character requests now fail.

Even if motivated by "hardening," this behavioral shift requires:

- Inspecting production data and consumer usage.
- Documenting new limits and error codes.
- Planning migration or following breaking-change policy.
- Never treating an OpenAPI edit as proof consumers updated automatically.

Conversely, **loosening** input limits also threatens safety and downstreams: persistence columns truncated at 100 chars will silently lose data even if ingress lets 500 through.

### 5.5. Headers and Versioning Semantics

SDKs rely on `Idempotency-Key`, `If-Match`, `Authorization`, `Accept`, `Content-Type`, and custom trace headers. Check any changes to header requirements or meaning:

| Header / Group | Release Question |
| --- | --- |
| `Authorization` | Do new schemes/credentials/scopes reject legacy clients? |
| `Idempotency-Key` | Do key scopes, TTLs, same-payload checks, and retry rules hold? |
| `If-Match` | Is a precondition newly mandatory? Are ETags still compatible? |
| `Content-Type` | Are legacy client JSON payloads still accepted? |
| `Accept` | Did default representations or media types shift? |
| Correlation/tracing | Do clients relying on documented trace headers still receive IDs? |

Even a header originally meant for diagnostics becomes part of the **contract** if consumers were guided to rely on it.

## 6. Group B — Response Contract and Data Semantics Checks

### 6.1. Review Both Schema and Semantics on Every Response

- Were any fields **deleted, renamed, or moved**?
- Did any required fields become optional, or vice versa?
- Can previously populated fields now return `null`?
- Did numbers, strings, booleans, arrays, or objects change types?
- Were new enum values, unfamiliar states, or new codes added?
- Did units, timezones, precision, rounding, or business meanings shift?
- Are collection ordering and tie-breakers still guaranteed?
- Did sensitive fields enter public representations?
- Do headers such as `ETag`, `Cache-Control`, `Location`, and `Retry-After` remain accurate?

### 6.2. Before/After Example: Changing Delivery Time Fields

Before:

```json
{
  "id": "SHP-9027",
  "estimatedDeliveryAt": "2026-11-29T10:00:00Z"
}
```

Direct replacement after:

```json
{
  "id": "SHP-9027",
  "deliveryWindow": {
    "start": "2026-11-29T08:00:00Z",
    "end": "2026-11-29T12:00:00Z"
  }
}
```

Legacy consumers reading `estimatedDeliveryAt` stop receiving a delivery estimate. Moreover, a **time window** does not equal a **single timestamp**: arbitrarily copying `start` as the old estimate misleads callers.

A transitional approach **preserves the old field with faithful semantics while introducing the new field**, provided the old field remains honestly computable. If no truthful timestamp remains, launch a new contract/version with explicit migration rather than fabricating aliases.

### 6.3. Expanding Enums Can Break Strict Consumers

Before:

```json
{"status":"IN_TRANSIT"}
```

After:

```json
{"status":"RETURNED"}
```

A client running:

```text
switch (shipment.status):
    IN_TRANSIT -> showTracking()
    DELIVERED  -> closeShipment()
    default    -> throw "Unexpected status"
```

breaks when `RETURNED` arrives. If the existing contract requires clients to **tolerate unrecognized statuses** safely, adding a value can proceed with **consumer tests** and SDK defaults. On statuses governing money or access, treating "unknown → success" is hazardous; fail safely or halt sensitive actions.

### 6.4. New Response Fields Are Not Always Free

Adding `trackingUrl` requires checking:

- Does the URL embed secrets or bearer tokens?
- Is its host allowed and safe to display to every tenant?
- Do strict clients reject unrecognized fields?
- Does payload growth harm latency, egress, or caches/CDNs?
- Does a volatile field invalidate ETags or alter cache behavior?
- Is absence represented consistently via `null`, omission, or empty strings?

Adding fields supports extensibility, yet **still needs end-to-end review** before labeling non-breaking.

### 6.5. Never Alter Semantics Silently

Changing `estimatedDeliveryAt` from "carrier ETA" to "internal ML estimate" leaves the JSON schema (`string`) intact while breaking consumers using it as a carrier SLA metric. Field contracts also cover **source authority, confidence, update triggers, time bounds, and empty-value rules**.

Instead, consider adding `estimateSource`/`asOf` and documenting differences rather than conflating two distinct sources. Weakening guarantees silently can constitute a breaking behavioral change invisible to schema diffs.

## 7. Group C — HTTP Status, Error Contract, and Retry Guidance Checks

### 7.1. Success Is Not Simply "Any 2xx"

Returning `200`, `201`, `202`, or `204` makes distinct guarantees:

| Change | Review Question |
| --- | --- |
| `201 Created` → `202 Accepted` | Does the resource exist yet? Where do clients poll operations? |
| `200 OK` → `204 No Content` | Do clients rely on a response body or ETag? |
| Dropping `Location` on `201` | Do SDKs follow `Location` to fetch the created resource? |
| `200` → `206 Partial Content` | Is this truly HTTP range content, or misusing `206` for partial business data? |
| `304 Not Modified` on conditional GET | Do clients hold valid caches? Were permissions re-verified? |
| New `301`/`307`/`308` redirects | Are client methods, bodies, auth headers, and redirect policies safe? |

In CH-04, flipping `201` to `202` **is never a minor status tweak**. `201` promises creation completed per contract; `202` merely acknowledges acceptance for processing, leaving **final outcome uncommitted**. Clients must change their entire workflow.

### 7.2. Check Every Error Category

| Group | Preserve or Publish |
| --- | --- |
| `400` / `422` | Distinguish syntax vs. semantic validation per policy; stable field-error paths and codes |
| `401` / `403` / `404` | Authentication, authorization, resource-hiding policies, and `WWW-Authenticate` where fitting |
| `409` | Business state conflicts; may consumers retry immediately? |
| `412` / `428` | Conditional requests, stale ETags, missing preconditions |
| `413` / `415` | Body-size and media-type rejections and compatible messaging |
| `429` | Caller quota/rate limits and `Retry-After` if published |
| `500` / `502` / `503` / `504` | Server/gateway/dependency failures, timeouts, and unknown-outcome warnings |

**Never auto-retry all 5xx blindly**, and never assume a write did not commit if the client receives `503` or a timeout. The initial write may have committed before the response dropped.

### 7.3. Problem Details and Stable Error Codes

Before release:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path": "/carrierId", "code": "UNKNOWN_CARRIER"}
  ]
}
```

If changed merely to `400`:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path": "/carrierId", "code": "UNKNOWN_CARRIER"}
  ]
}
```

The JSON looks nearly identical, yet consumers may branch specifically on HTTP `422`. Therefore:

1. Clarify the rationale and API error standards.
2. Check whether SDKs/clients dispatch on HTTP status, `type`, or `code`.
3. If the shift is mandatory, plan parallel versioning or migration.
4. Keep Problem Details `status` aligned with the HTTP response status.
5. Verify error bodies leak zero secrets or internal stack traces.

`violations` and `code` are **illustrative API extensions**, not required members of every Problem Details response. Error paths can follow JSON Pointer if specified; **changing path formatting** also breaks client form-error mapping.

### 7.4. `Retry-After` and Retry Semantics

Dropping a previously emitted `Retry-After: 10` header shifts SDKs from guided delays to generic exponential backoff. When introducing `Retry-After`, clarify its **meaning**: guidance on when to retry, not a guarantee that the prior attempt rolled back or that the retry will succeed.

Release checklists must review **status + error codes + retry guidance + side-effect semantics** together rather than splitting them across disconnected owners.

## 8. Group D — Authentication, Authorization, and Privacy Checks

### 8.1. Any Scope Change Impacts Integrations

Security wants to raise `GET /v1/shipments/{id}` from scope `shipments:read` to `shipments:read:sensitive`. Existing clients holding tokens valid under the prior contract start receiving `403`.

Prior to release:

- Which scopes/roles are **added, removed, or renamed**?
- How long do legacy tokens remain valid, and how are new scopes provisioned?
- Does object-level authorization still enforce tenant/carrier ownership accurately?
- Did `401`, `403`, or `404` resource-hiding rules change?
- Were webhook sender/worker privileges broadened?
- Do new responses or logs expose personal data?
- Did session lifetimes, clock skew tolerances, mTLS CAs, or API key rotations change?

**Security policies sometimes mandate urgent deployment**, yet consumer disruption remains a **release risk** requiring migration coordination and support—never assume "it's a security fix so it's compatible."

### 8.2. Field-Level Authorization When Adding Response Fields

`trackingUrl` might embed a capability token exposing recipient live location. Adding it to a general `GET` risks unauthorized disclosure.

Checklist:

| Question | Proof Needed |
| --- | --- |
| Who is authorized to see the new field? | Policy by principal, tenant, and resource |
| Is the URL shareable or expiring? | Token/signed URL design, TTL, revocation |
| Could edges/shared caches retain it? | `Cache-Control`, cache key scope, data classification |
| Does the field land in logs/analytics? | Redaction, retention, and access permissions |
| Do SDKs log or forward it implicitly? | No unintended leakage to third parties |

**Adding a field can create a security break despite looking completely "additive" in JSON.**

### 8.3. Resource-Ownership Check Compatibility

Switching `carrierId` checks from trusting the request body to querying DB assignments fixes a security bug, yet legacy callers sending events for unassigned shipments start getting rejected. Uphold **security invariants**; migrations must never weaken authorization merely to keep broken tests green.

### 8.4. Privacy, Retention, and Caching

Before increasing HTTP cache TTLs on shipment GETs:

- Does the payload contain phone numbers, addresses, tracking links, or personalized data?
- Did `Cache-Control: private, no-store` shift toward `public` or `s-maxage`?
- Does the cache key isolate every tenant/role, or is shared caching prohibited?
- When access is revoked, could CDNs/caches continue serving stale entries?
- Which browser, gateway, Redis, in-memory, and partner caches need purging?
- Do retention and deletion policies still work on cached personal data?

**Cache hit ratios must never trade away tenant isolation or access revocation.** For CH-08, without proof of shared-cache isolation, classify it **NO-GO**.

## 9. Group E — Idempotency, Concurrency, and Consistency Checks

### 9.1. An Endpoint Keeping the Same Schema Can Still Introduce Duplicate Risk

`POST /v1/shipments` accepts the exact same JSON, yet the backend moves behind an asynchronous worker. On timeout, clients retry. Verify:

- Is `Idempotency-Key` still accepted?
- Does the key travel intact through queues and workers?
- What is its scope: tenant, account, operation, or service-wide?
- Do matching key + matching payload return a compatible replay?
- Are matching key + differing payload rejected per contract?
- Did key TTL shrink below client retry/operation windows?
- Can clients look up operations by key or business ID if a response drops?
- Can worker retries execute side effects twice?

**Same POST JSON never proves zero breaking change.** Shifting commit vs. ACK boundaries alters **when resources appear and how unknown outcomes behave**.

### 9.2. ETags and Conditional Updates

If `PUT /v1/shipments/{id}` previously accepted unconditional updates and now requires:

```http
If-Match: "shipment-9027-v7"
```

legacy callers omitting the header hit `428 Precondition Required`. Requiring preconditions protects against lost updates, yet **breaks old client assumptions**. Ensure:

1. Publish how to fetch ETags via GET.
2. Explain strong comparison on `If-Match` and `412` on stale validators.
3. Update SDKs, examples, and concurrency tests.
4. Never "auto-inject" the latest server ETag into old requests—that defeats lost-update protection.
5. Provide a transition path for clients not yet sending preconditions.

### 9.3. Transaction, Ordering, and Eventual Consistency Shifts

Check when changing databases, queues, or read paths:

- After `201`/`200`, does an immediate follow-up GET still see the committed resource per contract?
- Can a newer event reach consumers ahead of an older event?
- Did versions or sequence numbers change scope or semantics?
- Did switching reads to replicas degrade read-your-writes into eventual consistency?
- Do concurrent updates still stop lost updates?
- Are events and side effects committed atomically via transactions/outbox?
- Did multi-resource updates stop being atomic?

If a new server returns `200` and persists **later** where the old contract promised durable commit, treat that **durability/consistency downgrade** as breaking rather than an internal optimization.

### 9.4. State Machine Diagram When Introducing Async Processing

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PENDING: Operation durably stored
    PENDING --> RUNNING: Worker claimed job
    RUNNING --> SUCCEEDED: Resource created
    RUNNING --> FAILED: Terminal failure
    RUNNING --> PENDING: Internal policy retry
    SUCCEEDED --> [*]
    FAILED --> [*]
```

If shipping CH-04, publish:

- Complete operation state machine (including `CANCELLED` or `EXPIRED` if applicable).
- `202` returned strictly **after durable acceptance**, not before persistence.
- `Location`/`operationId` and polling endpoint.
- Operation retention window and result deadlines.
- Intent retries, idempotency, and unknown-outcome reconciliation.
- Exactly when the primary shipment resource becomes GET-able.
- Terminal failures surfaced inside the operation resource, never hidden behind initial HTTP `202`.

### 9.5. Verify Final State When Consistency Models Change

Testing only that `202` came back is insufficient. Assert:

```text
Same intent POST + same Idempotency-Key sent twice
  -> at most one logical shipment created within committed scope
  -> operation reports consistent outcome
  -> downstream events never issue duplicate labels, balances, or side effects
```

Verifying this typically demands integration tests with real DBs, queues, and workers—not controller mocks alone.

## 10. Group F — Long-Running Operations, Webhooks, and Event Contracts

### 10.1. Webhooks Are Reverse-Direction APIs

The shipment provider acts as an **HTTP server** for inbound GET/POST and as an **HTTP sender** when pushing:

```http
POST /partner/webhooks HTTP/1.1
Content-Type: application/json
X-Webhook-Id: evt-0192
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: v1=<signature>

{
  "eventId": "evt-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027"
}
```

Webhook modifications break **partner receivers** even when Shipment API's OpenAPI file stays untouched.

### 10.2. Event/Webhook Checklist

| Change Surface | Questions |
| --- | --- |
| Event name/type | Were event types added, renamed, or removed? |
| Envelope | Did `eventId`, `eventType`, `occurredAt`, or `schemaVersion` change? |
| Data payload | Fields, nullability, enums, units, ordering? |
| Signature | Signing input/raw bytes/canonicalization, algorithm, key ID, secret rotation? |
| Replay defense | Timestamp window, stable event ID across retries, dedup TTL? |
| Delivery | At-least-once, backoff, max retry duration, ACK semantics? |
| Ordering | Per-resource sequence/version, out-of-order delivery handling? |
| Authorization | Is sender authorized for the resource/tenant/event type? |
| Failure handling | Dead letters, manual replay, reconciliation? |
| Consumer compatibility | Can old receivers parse new events and skip unsupported ones safely? |

### 10.3. Changing Signing Formats Is a Security Contract Change

If old deliveries HMAC-sign `rawBody` and new releases sign `timestamp + "." + rawBody`, old receivers reject signatures even on identical JSON bodies. Migrations should use **explicit signature versioning and bounded dual-signing windows** per contract rather than silently switching algorithms overnight.

Never retain weak algorithms or honor request-chosen signing keys purely for "compatibility."

### 10.4. Adding New Event Types

Receivers may switch exhaustively on known event types. Before introducing `shipment.returned`, ask:

- Will it be pushed to legacy receivers that do not recognize it?
- Are unknown events safely ACKed and skipped, or rejected?
- Does ignoring the event corrupt consumer business state?
- Is per-event subscription filtering available for opt-in rollout?
- Is there an event-schema versioning and evolution policy?

**Parser-safe skipping of a new event does not guarantee business safety.** If partners must halt refunds upon parcel returns, ignoring the event breaks accounting—provide reconciliation APIs or opt-in transitions.

## 11. Group G — Collection Queries, Pagination, and Large-Dataset Contracts

### 11.1. Never Treat Filter, Sort, or Default Changes as Internal

Consumers may depend on:

- Calling `GET /v1/shipments?status=IN_TRANSIT`.
- Fetching up to `limit=100` per page.
- Checkpointing `cursor` in scheduled sync jobs.
- Expecting default `createdAt desc` order.
- Stopping when `nextCursor=null`.

Altering default sorting, cursor TTLs, or filter rules can cause **skipped or duplicated records** even when requests and responses remain valid.

### 11.2. Detailed Checklist

| Aspect | Checks |
| --- | --- |
| Default sort | Did order or tie-breakers change across equal keys? |
| Filter semantics | Inclusive/exclusive bounds, timezones, case sensitivity, status mapping |
| Limit/page size | Did min/max/default change? Do old clients fail or get silently capped? |
| Cursors | Opaque formatting, expiration TTL, filter/sort binding, expiration recovery |
| Offset pagination | How do concurrent mutations produce skips/duplicates? |
| Total count | Exact, estimated, or omitted; did its definition change? |
| Empty results | How are confirmed empty sets distinguished from dependency errors? |
| Authorization | Pagination never leaks records from other tenants |
| Rate/response size | Does altering limits shift consumer latency or costs? |

### 11.3. Example: Reducing Max `limit`

Before:

```http
GET /v1/shipments?limit=100 HTTP/1.1
```

After, server caps maximum `limit=50`. Two choices produce distinct hazards:

1. **Return a validation error** for `limit=100`: existing callers break immediately.
2. **Silently clamp to 50**: callers still get `2xx`, yet clients treating `items.length < 100` as end-of-list **stop early and lose records**.

Hence Option 2 is not automatically non-breaking. Specify `hasMore`, `nextCursor`, and clamping semantics clearly.

### 11.4. Example: Changing Pagination Wrapper Fields

Before:

```json
{
  "data": [{"id":"SHP-9027"}],
  "nextCursor": "eyJvZmZzZXQiOjEwMH0",
  "hasMore": true
}
```

Renaming `nextCursor` to `nextPageToken` while dropping the old field halts pagination loops prematurely. When transitioning, emit both during migration if semantics align, or bump the contract version.

**Clients should treat cursors as opaque** and avoid parsing offsets/internals. Yet providers should still test and instrument real clients rather than assuming everyone followed that advice.

## 12. Group H — Performance, Caching, Limits, and Operational Reliability Checks

### 12.1. SLA-Breaking Changes Outside Any Schema

- Lowering timeouts from 20s to 5s.
- Shrinking max request bodies from 2 MiB to 512 KiB.
- Dropping rate limits from 100 req/s to 20 req/s.
- Adding a dependency circuit breaker converting `504` to `503`.
- Tweaking retry policy so backend retries a non-idempotent POST.
- Routing reads from primary to lagging replicas, introducing stale reads.
- Raising HTTP `max-age` from 30s to 15 minutes.
- Enabling `stale-if-error` where callers expect real-time data.
- Changing compression/streaming encoding affecting old clients or proxies.
- Adjusting concurrency/pagination caps and inflating tail latency.

Every item requires evaluation **from the consumer's viewpoint** even when URLs, JSON, and 2xx codes look untouched.

### 12.2. HTTP Caching Is Part of the Contract

Before:

```http
Cache-Control: private, no-store
ETag: "shipment-9027-v7"
```

After if changed to:

```http
Cache-Control: public, s-maxage=600
```

For personalized shipments, this risks **cross-user data leakage through shared caches** unless guarded. Do not just ask "Is it faster?"—ask:

1. Does the response include personal data or principal-scoped visibility?
2. Do cache keys isolate tenants and representations properly?
3. Once permissions are revoked, can caches keep serving old entries?
4. Do `ETag`/`304` checks verify both the selected representation and current authorization?
5. Do `max-age`/`s-maxage`/`private`/`no-store` match policy?
6. Could stale cached responses drive payments, holds, or access grants?
7. Do purge mechanisms cover browser/CDN/app caches with measured invalidation lag?

Unless Questions 1–4 are proven safe, shared caching is never just a performance optimization.

### 12.3. Timeouts and Retries: Testing Unknown Outcomes

Suppose `POST /v1/shipments` commits in the database after 6s while the API gateway times out at 5s. Clients receive `504` or connection drops and retry. Though absent from OpenAPI, this change creates **duplicate shipments** without proper idempotency.

When tightening timeouts, measure:

- `p95`/`p99` latency distribution and which calls exceed the new threshold.
- Whether backend transactions keep executing after HTTP clients disconnect.
- Whether idempotency stores and operation lookup TTLs outlast retries.
- Whether SDK/gateway/service retries stack multiplicatively.
- Whether circuit breakers/bulkheads/concurrency caps amplify transient failures.
- Whether partner SLAs are breached.

**A timeout never proves a write did not commit.** Verify this invariant on every side-effecting endpoint in the checklist.

### 12.4. Shrinking Response Payloads Can Still Break Clients

Trimming response fields to save bandwidth breaks any supported consumer reading those fields. Use opt-in sparse fields or projections with explicit schemas while preserving promised representations for existing consumers unless they opt in.

Never use "cutting egress bills" to justify dropping fields silently.

## 13. Group I — Versioning, Change Notices, and Deprecation Windows

### 13.1. Versioning Organizes Differences; It Does Not Replace Compatibility Analysis

Versioning styles include:

- URI path: `/v1/shipments`, `/v2/shipments`.
- Media type: `Accept: application/vnd.example.shipment-v2+json`, if offered.
- Provider-defined version headers.
- Event schema version inside event envelopes.
- SDK/package versions and API contract versions.

**No single versioning convention is mandatory across all REST APIs.** Regardless of mechanism, contracts must state **how versions are selected**, support lifetimes, unsupported-version handling, and parallel-support rules.

Bumping version numbers in CI **without preserving compatibility for old clients** does not prevent outages.

### 13.2. A Software Build Differs From a Contract Version

Example:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Service build** | `2026.11.27.4` | Deployed code artifact |
| **Public API contract** | `/v1/shipments` | Commitments consumers rely on |
| **OpenAPI revision** | `openapi revision r53` | Machine-readable spec snapshot |
| **SDK package** | `logistics-sdk 2.7.0` | Packaged client library |
| **Webhook schema version** | `shipment.delivered/2` | Event structure and semantics |
| **Database schema version** | Internal migrations | Backend implementation detail, not public API |

A new service build can leave the **contract unchanged**. Conversely, keeping `/v1` while altering timeouts, error codes, or business meanings still alters the contract and demands independent review.

### 13.3. Expand–Migrate–Contract Strategy

When renaming fields:

```mermaid
flowchart LR
    A["Expand: support new field, retain old field"] --> B["Publish docs + SDK migration"]
    B --> C["Migrate: consumers update and are measured"]
    C --> D["Contract: retire old field per version/policy"]
```

**Expand:** introduce the new field without breaking legacy representations when both share equivalent, truthfully computable semantics.

**Migrate:** announce changes; provide examples, contract tests, and telemetry spotting lingering callers of the old field.

**Contract:** remove the old field **only when policy permits**, under a new version or after completing deprecation for impacted consumers.

When new fields cannot map cleanly back to legacy meanings without fabrication, **fork into a new contract/version early** rather than emitting misleading aliases.

### 13.4. Deprecation vs. Sunset

Marking an endpoint **deprecated** usually leaves it operational during support windows. **Sunset** marks when the provider intends to discontinue serving or supporting a resource or version under published policy.

Checklists verify:

- When and over which channels was deprecation announced?
- Which consumers are impacted and what must they change?
- Target sunset date, timezone, and extension conditions?
- Equivalent replacement endpoints/versions?
- Guides for migrating data, credentials, and webhook subscriptions?
- How remaining legacy consumers are measured before cutoff?
- Post-cutoff error responses and support contacts?

HTTP metadata like `Deprecation` and `Sunset` assists compliant clients, yet **never assume response headers alone suffice to notify partners**. Written documentation, outreach, and transition tracking remain essential.

### 13.5. Never Remove a Version Without Knowing Who Still Calls It

Mobile apps live on devices for months because users skip updates. On-premise partner workers update quarterly. Third-party webhook receivers change slowly.

**Zero requests in 24 hours** never proves zero dependencies—especially on rare flows like refunds or disputes. Observe across meaningful business cycles, check registration tables, and contact critical consumer owners.

## 14. Group J — Documentation, OpenAPI/AsyncAPI, SDKs, and Examples

### 14.1. Never Document Only the "Happy Path"

Complete contracts cover:

- HTTP methods/paths, query/path/header params, auth, and permissions.
- Request/response schemas, required/optional/nullable flags, enums.
- Success and error HTTP statuses, Problem Details, error codes.
- **Valid payloads, boundary values, validation failures, concurrency conflicts**.
- Idempotency, retries, timeouts, unknown-outcome recovery.
- Pagination, filtering, sorting, limits.
- Conditional GET/PUT/PATCH, caching, freshness.
- Async job lifecycles, webhook signing/replays/ACKs/dedup where used.
- Compatibility/deprecation/versioning policies and auditable changelogs.

If SDKs update while docs lag, raw HTTP callers break. If OpenAPI updates ahead of backend code, specs mislead everyone. **Docs, implementation, and tests must agree.**

### 14.2. OpenAPI Diffs Help Yet Have Blind Spots

Machine-readable diffs catch:

| Easily Caught by Schema Diff | Example |
| --- | --- |
| Removed path/method | Removing `DELETE /v1/shipments/{id}` |
| Required request field added | Making `warehouseId` required |
| Response field removed | Dropping `estimatedDeliveryAt` |
| Type/nullability shift | `string` → `object`, dropping nullable |
| Enum changed | Dropping `IN_TRANSIT` or adding `RETURNED` |
| Response status/media type changed | Replacing `201` with `202` |
| Parameter constraint changed | Max `limit` cut from 100 to 50 |
| Security requirements changed | Requiring a new OAuth scope |

However, **diff tools routinely miss**:

- `shipment.status` remaining a string while business meaning changes.
- Gateway rate limits or timeouts shifting outside the spec.
- Stale cache invalidation exposing outdated views.
- Allowed/rejected state transitions undocumented in schemas.
- Same-payload idempotency retention windows.
- Validly signed webhooks changing source authority for fields.
- New code paths executing side effects twice on retries.

Pair **static diffs + behavioral contract tests + operational/consumer tests**.

### 14.3. SDKs and Codegen Surface Compatibility Bugs

Typed SDKs defining `Status { IN_TRANSIT, DELIVERED }` may:

- Throw on seeing `RETURNED`.
- Map unrecognized enums to `UNKNOWN`.
- Preserve raw strings for manual handling.

Exact behavior varies by language and generator config. When adding enums, **test all supported SDKs**, not merely a permissive JavaScript client.

Similarly, removing fields lets compiled callers keep executing while receiving `undefined`, creating **silent corruption** instead of loud errors.

### 14.4. Request Examples Must Stay Verified by Contract Tests

Legacy example:

```http
POST /v1/shipments HTTP/1.1
Content-Type: application/json

{"orderId":"ORD-5831","carrierId":"CAR-17"}
```

If updated docs quietly swap in `warehouseId` without noting whether old bodies still work, partners miss the break. Checklists verify **old examples still pass or are explicitly flagged for migration**.

### 14.5. Changelogs Must Describe Consumer Impact, Not Git Commits

Unhelpful:

```text
- Optimize fulfillment handler.
- Update shipping schema.
- Fix validation.
```

Actionable:

```text
CH-05: POST /v1/shipments is scheduled to require warehouseId.
Impact: requests omitting warehouseId will be rejected under the new contract.
Consumer action: retrieve warehouseId from the authoritative source and pass in body.
Timing: applies only to /v2 once /v1 migration finishes.
Verification: consumer-contract tests warehouse-old-request and warehouse-v2-required.
Owner contact: API Integration Team.
```

This illustrates changelog structure, not a real release notice.

## 15. Pre-Release Review Workflow: From Proposal to Decision

### 15.1. An Explicit Path

```mermaid
flowchart TD
    A["Collect change list + baseline contract"] --> B["Diff schemas, docs, and behavioral changes"]
    B --> C["Inventory consumers and impact surface"]
    C --> D["Classify compatibility + risk"]
    D --> E{"Breaking / high risk?"}
    E -->|"Yes"| F["Version/migration + security/domain review"]
    E -->|"No"| G["Contract & integration tests"]
    F --> G
    G --> H{"Evidence and acceptance gates pass?"}
    H -->|"No"| N["NO-GO / reduce scope / fix"]
    H -->|"Yes"| I["Canary/rollout with metrics"]
    I --> J{"Post-release metrics pass?"}
    J -->|"No"| K["Execute prepared stop/rollback/fallback"]
    J -->|"Yes"| L["Expand rollout + publish release"]
```

Name **decision authorities**, evidence requirements, and gate-failure actions up front. Otherwise checklists turn into rubber-stamp paperwork after deployment.

### 15.2. Four Checkpoints

| Stage | Goal | Output |
| --- | --- | --- |
| **On change proposal** | Spot breaking changes early | Change ID, impact hypothesis, owner |
| **Pre-merge / build** | Catch schema diffs and contract bugs | CI results, security/domain sign-offs |
| **Pre-production rollout** | Verify consumers, migrations, rollback, dashboards | Signed GO/NO-GO decision |
| **During / post-rollout** | Measure production impact | Canary signals, incident actions, retrospective |

Reviewing right before deploy often discovers multi-month migrations far too late. Embed the checklist inside **design review**.

### 15.3. Suggested Role Assignments

| Role | Primary Responsibility |
| --- | --- |
| API owner | Final accountability for contract changes and release plans |
| Domain owner | Verifies semantics, invariants, and business side effects |
| Security/privacy reviewer | Verifies auth, tenant isolation, sensitive data, and retention |
| QA / contract testing | Maintains old/new suites, negative cases, and evidence links |
| Consumer representative | Validates real SDK/client workflow behavior |
| SRE / operations | Reviews rollout, observability, capacity, and rollback readiness |
| Docs / SDK owner | Aligns specs, samples, changelogs, and migration guides |

Smaller teams can combine roles, provided **every duty has a real named owner**.

## 16. Ready-to-Use Release Gate Checklist

Practical checklists track **check IDs, priority levels, evidence, and verdicts** rather than bare checkboxes.

### 16.1. Evaluation Legend

| Status | Meaning |
| --- | --- |
| **PASS** | Evidence proves criterion satisfied |
| **FAIL** | Evidence shows criterion violated |
| **N/A** | Not applicable with reviewer-accepted justification |
| **PENDING** | Evidence missing or awaiting owner/consumer confirmation |

Priority tiers:

- **P0:** risk of data loss, double charging, data leaks, broken authorization, breaking critical consumers, or violating binding contracts. Any `FAIL`/`PENDING` triggers **NO-GO** unless scoped out or formally exempted under executive policy.
- **P1:** material compatibility, reliability, or performance impact controllable via migrations, canaries, and scoped rollouts. Needs mitigation plans and owners.
- **P2:** docs, ergonomics, and extra telemetry; still tracked with target dates.

These tiers are **lesson review conventions**, not mandatory standards across all organizations.

### 16.2. Core Release Gate Table

| ID | Priority | Gate Question | Minimum Evidence |
| --- | --- | --- | --- |
| R01 | P0 | Is a published supported baseline contract referenced? | Link/revision to live OpenAPI/docs |
| R02 | P0 | Are all changed endpoints/events and behavioral dimensions listed? | Owner-assigned change inventory |
| R03 | P0 | Is breaking/risky/compatible status classified per consumer? | Justified compatibility assessment |
| R04 | P0 | Are legacy requests still valid, semantically intact, or migrated? | Legacy-client fixtures, request tests |
| R05 | P0 | Are responses still safely parsed and interpreted by legacy clients? | Consumer/SDK contract tests |
| R06 | P0 | Are enums, nullability, types, and units verified? | Schema diffs and boundary tests |
| R07 | P0 | Are success/error statuses and retry guidance intact? | HTTP response matrix |
| R08 | P0 | Do scopes, auth, and object/field permissions remain strict? | Security tests and sign-off |
| R09 | P0 | Do caches/CDNs prevent cross-tenant leaks or stale revoked access? | Isolation tests, cache review |
| R10 | P0 | Do writes prevent duplicate side effects across timeouts/retries? | Idempotency + fault injection |
| R11 | P0 | Do concurrency controls stop lost updates and protect write invariants? | Concurrency tests and DB assertions |
| R12 | P0 | If turning async, are durable accept, lifecycle, and reconciliation proven? | End-to-end async tests |
| R13 | P0 | Are webhook signatures, replay defenses, auth, and business dedup compatible? | Receiver fixtures and security tests |
| R14 | P0 | Does rollback/stop strategy preserve data correctness? | Rollback rehearsal and data constraints |
| R15 | P0 | Are zero critical consumers overlooked? | Consumer registry / owner ack |
| R16 | P1 | Did pagination, filtering, sorting, or cursors change? | Pagination contract tests |
| R17 | P1 | Do rate limits, timeouts, queues, and latencies satisfy SLOs? | Load tests + baseline telemetry |
| R18 | P1 | Do `ETag`/`Cache-Control`/TTL/freshness preserve contract guarantees? | Header diffs and freshness tests |
| R19 | P1 | Are SDKs, docs, examples, and changelogs synchronized? | Artifact previews + sample checks |
| R20 | P1 | Are migration, versioning, and deprecation plans published where needed? | Timelines and consumer outreach |
| R21 | P1 | Are canaries/feature flags and abort criteria configured? | Rollout plan + dashboards |
| R22 | P1 | Do metrics separate real errors, retries, degraded states, and unknown outcomes? | Dashboards and alert rules |
| R23 | P1 | Do contract tests run across multiple client and server versions? | CI matrix results |
| R24 | P2 | Are support runbooks and incident escalation paths linked? | Runbook links and on-call owners |
| R25 | P2 | Is a post-release follow-up and migration tracking schedule set? | Follow-up owner and review cadence |

### 16.3. Avoid Rubber-Stamping the Table

For CH-02 (new enum), R05/R06 pass only once evidence shows legacy mobile/SDK builds **handle `RETURNED` safely**, or release logic withholds the enum from un-upgraded callers. For CH-08 (shared cache), R08/R09 cannot be marked `N/A` simply because caching lives in the gateway rather than the application controller.

Every `PASS` should cite at least a **test ID, CI link, or review record**, never merely "team looked at it."

## 17. Turning Checklists Into Automated CI Evidence

### 17.1. Static Diffs Are the First Gate, Not the Final Gate

Illustrative CI pipeline:

```mermaid
flowchart TD
    A["API-modifying pull request"] --> B["Validate OpenAPI/AsyncAPI/schemas"]
    B --> C["Diff against supported contracts"]
    C --> D["Classify breaking / risky / additive"]
    D --> E["Run old + new client contract tests"]
    E --> F["Behavioral, negative, integration tests"]
    F --> G["Security, concurrency, fault-injection tests"]
    G --> H["Generate release checklist with evidence links"]
    H --> I{"P0/P1 gates passed?"}
    I -->|"No"| N["Block merge/release per policy"]
    I -->|"Yes"| J["Manual review + rollout plan"]
```

Pipelines combine OpenAPI linters, schema validators, consumer-driven contract tools, and integration suites. No single tool catches every breaking change automatically.

### 17.2. Checks Worth Automating

| Check | Inputs | Expected Outcome |
| --- | --- | --- |
| OpenAPI/AsyncAPI parse & lint | Current and candidate specs | Valid spec structure, zero broken refs |
| Breaking schema diff | Supported revisions | Flags altered routes, params, fields, statuses, enums, security |
| Example validation | Sample requests/responses | JSON examples validate against corresponding contract versions |
| Legacy consumer fixtures | Payloads from prior contracts | New provider handles cleanly or flags breaking change |
| SDK deserialization | Supported SDK versions | No crashes or misparsing on new fields/enums |
| Error contract tests | `400`/`401`/`403`/`409`/`412`/`422`/`429`/`5xx` | Statuses, codes, schemas, retry metadata match |
| Authorization tests | Role/tenant/resource matrix | Zero cross-tenant leaks or privilege escalation |
| Retry/concurrency | Fault injection + DB checks | Zero duplicate effects, zero lost updates |
| Webhook receiver tests | Fixtures, signatures, duplicates | Compatible and safe sender/receiver behavior |
| Cache/freshness tests | Headers, edge mocks, simulated clocks | Cacheability and TTLs honor contracts |
| Pagination tests | Mutating collections mid-scan | Zero unexpected skips or duplicates |
| Load/performance smoke | Baseline SLOs vs. candidate build | No regressions past thresholds |

### 17.3. Illustrative Release Gate Pseudocode

```text
baseline = loadSupportedPublicContracts()
candidate = loadCandidateContracts()
changes = compareSchemasAndDeclaredBehaviors(baseline, candidate)

for change in changes:
    require(change.id)
    require(change.owner)
    require(change.compatibilityClassification)
    require(change.consumerImpactEvidence)

testResults = runContractAndIntegrationSuites(
    candidate,
    supportedConsumerVersions
)

if anyCriticalSecurityOrDataIntegrityFailure(testResults):
    return NO_GO

if anyP0CheckIsFailOrPending():
    return NO_GO

if anyBreakingChangeWithoutApprovedMigrationPlan(changes):
    return NO_GO

if not rolloutPlanHasAbortAndRecoveryCriteria():
    return NO_GO

return READY_FOR_HUMAN_RELEASE_DECISION
```

**This is illustrative logic**, not production CI tooling or a formal standard. Returning `READY_FOR_HUMAN_RELEASE_DECISION` underscores that **automation informs decisions**, never replacing human review of semantic changes, partner commitments, or data risk.

### 17.4. Test Data Must Represent Supported Consumers

Testing only new providers with new SDKs leaves blind spots. Exercise:

- **Old client → new provider**: verifies backward compatibility.
- **New client → old provider**, whenever staggered deploys let new clients hit un-upgraded regions/nodes.
- **New webhook sender → old receiver**.
- **Old sender → new receiver** when upgrading receivers.
- **Mixed backend instances** running side by side during canaries.

You do not need to support every pair forever, yet any pair reachable during rollout must be **tested or blocked by routing boundaries**.

## 18. Pre-Release Compatibility Test Matrix

### 18.1. Combination Axes

| Client / Provider | Old Provider | New Provider |
| --- | --- | --- |
| **Old Client** | Running baseline; reference benchmark | Primary backward-compatibility check |
| **New Client** | Reachable if apps/SDKs ship first or regions lag | Target steady state |

If new clients talking to old providers are unsupported, **the release plan must enforce** that new clients never ship ahead of servers or rely on feature negotiation. Writing "unsupported" in docs without rollout enforcement causes incidents.

### 18.2. Concrete Test Matrix

| ID | Scenario | Verification Focus |
| --- | --- | --- |
| CT01 | Old client GETs shipment from new provider | Legacy fields and meanings preserved |
| CT02 | New client GETs shipment from old provider | Fallback / feature negotiation matches matrix |
| CT03 | Old client POSTs without `warehouseId` | Not rejected contrary to published policy |
| CT04 | New client sends `warehouseId` | Proper auth/validation or explicit rejection on legacy version |
| CT05 | Server adds response field `trackingUrl` | Old SDK parses safely; sensitive URLs protected |
| CT06 | Server adds enum `RETURNED` | Old mobile/workers execute safe default handling |
| CT07 | `estimatedDeliveryAt` removed | Tests catch legacy clients still reading it |
| CT08 | Timestamps shift from UTC to local timezone | Clients compute accurately or block the change |
| CT09 | Monetary amounts/units change | Supported clients never miscalculate totals |
| CT10 | Default query sort shifts | Identical queries do not silently reorder beyond contract |
| CT11 | Max `limit` lowered | Clients do not drop trailing pages when server caps |
| CT12 | Cursor expires under new TTL | Clients restart/reconcile rather than falsely marking sync complete |
| CT13 | `201` shifts to `202` | Legacy clients do not equate accepted with created |
| CT14 | In-flight `202` operation | Polling, statuses, and retention follow contract |
| CT15 | POST commits before response times out | Retrying with same idempotency key creates no duplicate |
| CT16 | Same idempotency key, altered payload | Rejected rather than treated as valid replay |
| CT17 | Two concurrent PUTs share stale `If-Match` | Exactly one succeeds; loser handles `412` |
| CT18 | Newly required `If-Match` | Old clients spotted and migrated |
| CT19 | `422` changed to `400` | SDK/client error handlers pass or change is blocked |
| CT20 | Multi-field validation errors | `violations.path`/`code` preserve contracted format |
| CT21 | `429`/`503` includes `Retry-After` | Clients honor policy without retry amplification |
| CT22 | Valid legacy tokens during transition | No unexpected `401`/`403` |
| CT23 | Unauthorized tenant queries another shipment | Cannot read, mutate, or infer existence |
| CT24 | Sensitive response field added | Field-level auth and cache policies hold |
| CT25 | GET uses shared CDN caching | Zero cross-tenant or cross-principal leakage |
| CT26 | Conditional GET with stale ETag | Accurate `304`/`200` per representation and permissions |
| CT27 | Increased cache TTL | Stays within business freshness guarantees |
| CT28 | CDN and browser cache purge | Measured invalidation lag; no false instant-purge assumptions |
| CT29 | Webhook sender upgrades signing version | Old/new receivers honor migration and trust boundaries |
| CT30 | Duplicate webhook delivered inside timestamp window | Business effects execute at most once |
| CT31 | Out-of-order webhooks arrive | Stale events never overwrite newer state |
| CT32 | Webhook carries new enum/event type | Legacy consumer handles safely or is filtered out |
| CT33 | Server timeout cut from 20s to 5s | Unknown outcomes reconciled without duplicates |
| CT34 | High load with lowered rate/concurrency caps | SLOs and error contracts hold |
| CT35 | Mixed old/new backend canary nodes | Shared tokens, caches, DBs, and queues stay compatible |
| CT36 | Backend rolls back after DB migration | Old binary still reads/writes safely per plan |
| CT37 | Rollback with new-schema async jobs queued | Queued jobs neither dropped nor unparseable |
| CT38 | Rollback after emitting new webhook schemas | Recognizes already-sent events cannot be recalled |
| CT39 | Release note claims field optional | Schema and runtime do not enforce required contrary to docs |
| CT40 | Infrequent monthly-only consumer | Verified supported/migrated rather than assumed inactive |
| CT41 | Primary dependency fails with new fallback | Never converts unknown to `0`/`false`/`[]` misleadingly |
| CT42 | Clients still sending deprecated headers | Header behavior stays compatible or carries migration notice |
| CT43 | PII fields gain broader cacheability | Security/data review and revocation tests pass |
| CT44 | ETA algorithm swaps without schema edits | Behavioral tests confirm published source/meaning |
| CT45 | Webhook retry window expands from 24h to 72h | Receiver dedup retention/TTL covers extended span |
| CT46 | Two server versions share idempotency store | Internal version tags never collide keys or corrupt replies |

### 18.3. Negative Testing Is Compatibility Testing

Verify explicitly:

1. Are previously accepted requests now rejected intentionally or accidentally?
2. Do unauthorized requests sneak through due to buggy new checks?
3. Are published error codes still returned with matching statuses and paths?
4. Do boundary inputs (length, null, enums, negatives, Unicode) still parse properly?
5. Does retrying a committed write whose response dropped create duplicates?
6. Could legacy consumers misread `UNKNOWN`/`RETURNED` as **completed success**?
7. Could missing an unrecognized event break consumer business accuracy?

**A lone "200 happy path" test is never a full compatibility test.**

## 19. Rollout, Canary, Rollback, and Data Risk Management

### 19.1. Staged Rollout to Measure Impact

Illustrative progression:

1. **Shadow/traffic observation** where appropriate and safe: validate assumptions without executing shadow side effects.
2. **Internal testing** across representative clients/SDKs.
3. **Opt-in pilot** with prepared partner consumers.
4. **Percentage or cohort canary** via explicit routing/feature flags.
5. **Gradual expansion** as error rates, contract violations, latency, and data checks clear thresholds.
6. **General completion** while continuing to watch lagging consumers.

Never mirror live payment POSTs, label creations, or real webhooks via shadow traffic. Mirroring is safe solely when **guaranteed free of side effects**.

### 19.2. Canary Metrics Go Beyond HTTP 5xx

| Signal | Trigger to Halt Rollout |
| --- | --- |
| `400`/`422` spikes on legacy requests | New validation breaks old clients |
| Unexpected `401`/`403` spikes | Unplanned scope/token/auth regression |
| SDK/mobile deserialization error spikes | New responses/enums/types break callers |
| `201`/`202` anomalies and failed operations | Clients mistaking async accept for created |
| Retry / duplicate side effects | Broken idempotency creating duplicate shipments/charges |
| `409`/`412` spikes | New concurrency preconditions unhandled |
| `429`/`503`/`504` spikes, `p95`/`p99` latency jumps | Capacity, timeout, or rate-limit regressions |
| Webhook retries, dedup misses, DLQ growth | Receiver incompatibility or event-handler bugs |
| Cache staleness / tenant isolation faults | Degraded freshness or cross-tenant leaks |
| Data reconciliation mismatches | Inconsistent business records |

Define abort thresholds **ahead of the canary** using baselines, volumes, and risk tiers. One fixed percentage never fits every system; **a single severe data leak** warrants immediate halt regardless of low volume.

### 19.3. Rolling Back Code Does Not Always Roll Back Data

Example:

```text
New version:
  - writes deliveryWindow to database
  - stops populating estimatedDeliveryAt
  - emits webhook eventType=shipment.returned
  - enqueues jobs under new schema

Rolling binary back to legacy version:
  - old binary may fail reading new rows
  - emitted events cannot be recalled from consumers
  - queued new-schema jobs may become unprocessable
```

Check:

- Are DB migrations **expand-first** and readable by the old binary?
- During rollback, can old code read new records or safely ignore extra fields?
- How are queued/outbox messages carrying new schemas handled?
- Do already-emitted events/webhooks need **compensation/reconciliation** since deployment cannot unsend them?
- Do caches or key namespaces require purging/restoration on rollback?
- Can the old version interpret idempotency states created by the new version?
- Does a feature flag disable **new behavior** without deleting committed records?

**Never promise safe rollback just because CI has a "redeploy previous image" button.**

### 19.4. GO / NO-GO Criteria

Summarize release readiness clearly:

| Verdict | Criteria |
| --- | --- |
| **GO** | All P0 gates PASS, key P1 gates evidenced, rollout/rollback verified |
| **GO WITH CONDITIONS** | Remaining risks tightly scoped with owners, deadlines, opt-in cohorts, and hard stop rules; zero waived P0 safety/data flaws |
| **NO-GO** | Unmigrated breaking changes, any FAIL/PENDING P0 gate, missing data protections, or no viable recovery path |

For CH-08 (shared caching personalized shipments), without proven tenant isolation there is no "GO WITH CONDITIONS" along the lines of **testing in production on real users to see if data leaks**. Strip the risky change from the release or satisfy the security gate beforehand.

### 19.5. Post-Rollout Monitoring Continues

A consumer issuing month-end refunds will stay invisible during a two-hour canary. Post-release monitoring must cover:

- Usage share by version, SDK, and client cohort in privacy-preserving ways.
- Periodic synthetic checks on infrequent flows.
- Delayed webhook or async-worker failures.
- Business outcome comparisons and reconciliations against baselines.
- Active watching throughout migration rather than stopping when the canary turns green.

## 20. Case Study: Evaluating 10 Changes in One Candidate Release

Revisit CH-01 through CH-10 from Section 2. This is a **hypothetical decision-making drill**, not telemetry from a real system.

### 20.1. Evaluation Table

| Change | Preliminary Classification | Conditions to Ship | Hypothetical Verdict |
| --- | --- | --- | --- |
| **CH-01** add `trackingUrl` | Potentially additive; strict parser/privacy risk | Legacy SDKs ignore extra field; URL auth and caching verified | **PENDING** security + consumer tests |
| **CH-02** add `RETURNED` | Risk of breaking strict enum callers | Safe unknown handling, partner outreach or opt-in gating | **NO-GO** while old mobile fails |
| **CH-03** drop `estimatedDeliveryAt` | Clearly breaking | Keep legacy field with accurate semantics or version/migrate | **NO-GO** inside current `/v1` |
| **CH-04** sync `201` → async `202` | Breaking behavioral change | Operation API, new version/opt-in, durable accept, idempotency | **NO-GO** on unmigrated legacy route |
| **CH-05** require `warehouseId` | Breaking request change | Valid transitional derivation or new contract version | **NO-GO** in legacy `/v1` |
| **CH-06** `422` → `400` | Can break error handlers | SDK/client tests, status policy, migration plan | **PENDING** evidence |
| **CH-07** max `limit` 100 → 50 | Risks lost rows or client errors | Retain old limit or publish/version/test pagination | **PENDING** consumer tests |
| **CH-08** enable shared cache on private shipment | P0 data exposure risk | Proven tenant/role isolation or feature stripped | **NO-GO** until proven |
| **CH-09** timeout 20s → 5s | Behavioral/reliability risk | `p99` metrics, unknown-outcome, retry/idempotency, SLO proof | **PENDING** load/fault tests |
| **CH-10** add operation lookup endpoint | Potentially additive | Auth on operations, status semantics, retention, docs | **GO** once tests pass |

**Hypothetical conclusion:** Bundling all ten changes **must not be approved as a single monolithic release**. Ship verified safe increments, preserve legacy behavior for supported consumers, and route breaking shifts into well-designed new contracts/versions or opt-in flows.

### 20.2. Splitting Into Safer Release Phases

One staged approach:

**Phase A — Prepare Without Breaking Existing Contracts**

- Add `GET /v1/operations/{id}` with strict authorization and documented retention (CH-10).
- Instrument telemetry tracking clients reading `estimatedDeliveryAt`, using `limit=100`, error handling, and request latency.
- Optionally add `deliveryWindow` alongside existing fields if computable **without falsifying legacy values**.
- Release SDK updates featuring policy-compliant unknown-enum handling.
- Audit privacy/auth controls for `trackingUrl` before exposing it anywhere.

**Phase B — Consumer Opt-In and Migration**

- Launch async shipment creation under a **new contract**, rather than quietly mutating old routes.
- Update SDKs/clients for operation polling, idempotency, `202`, and terminal outcomes.
- Let partners run compatibility contract tests and opt in explicitly.
- Keep legacy paths/behavior stable throughout the published support window.

**Phase C — Controlled Retirement of Legacy Behavior**

- Monitor real migrations over a sufficient observation window.
- Reach out and assist remaining callers on legacy contracts.
- Remove deprecated fields/methods strictly per versioning/sunset policy.
- Retain rollback or recovery/reconciliation procedures for irreversible shifts.

**Not every API needs these three exact phase names.** What matters is **decoupling deploying new code from forcing every existing client onto new behavior immediately**.

### 20.3. Illustrative Non-Breaking Contract Design

Instead of changing `POST /v1/shipments`, keep the synchronous legacy contract running while offering a separate async endpoint:

```http
POST /v2/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-5831-1

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "warehouseId": "WH-03"
}
```

The new server responds:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v2/operations/OP-912
Cache-Control: no-store

{
  "operationId": "OP-912",
  "status": "PENDING",
  "statusUrl": "/v2/operations/OP-912"
}
```

The new client polls:

```http
GET /v2/operations/OP-912 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Once the worker succeeds, the server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "OP-912",
  "status": "SUCCEEDED",
  "resource": "/v2/shipments/SHP-9027"
}
```

This is a **hypothetical design**. Production specs must also specify failed/cancelled states, error schemas, retry budgets, retention, `operationId` authorization, and lost-response lookup. **Having `/v2` does not magically create idempotency**, yet cleanly isolates async lifecycle semantics from legacy sync commitments.

## 21. Gherkin Scenarios for Release Contracts

```gherkin
Feature: Preserve Shipment API contract compatibility across releases

  Scenario: Legacy client creates a shipment under supported contract
    Given the current provider supports POST /v1/shipments without warehouseId
    And a legacy client sends only orderId and carrierId
    When the candidate provider receives the request on /v1
    Then the request is not rejected solely for omitting the new field
    And the response honors published /v1 semantics

  Scenario: Legacy client receives a newly added status
    Given a supported mobile SDK
    And the provider may return shipment status RETURNED
    When mobile deserializes a response carrying status RETURNED
    Then mobile never interprets RETURNED as DELIVERED
    And handles the unsupported status safely per contract

  Scenario: Recipient data does not leak through shared cache
    Given TENANT-A owns shipment SHP-9027 containing a personal address
    And TENANT-B lacks authorization to read that shipment
    When TENANT-B calls GET shipment through a caching gateway
    Then the server never serves TENANT-A's private representation
    And caching never bypasses object-level authorization

  Scenario: Accepted async operation is not yet complete
    Given a new client calls POST /v2/shipments
    And the server durably stored the operation
    When the server returns 202 with an operationId
    Then the client does not treat the shipment as already created
    And can poll statusUrl for the terminal outcome

  Scenario: Timeout after commit does not duplicate shipments
    Given the provider committed a shipment for idempotency key K
    And the creation response dropped in transit
    When the client retries the same intent with key K
    Then the system never creates a second logical shipment
    And the client can reconcile status per contract

  Scenario: Error-mapping change is caught before release
    Given legacy clients handle validation failures via HTTP 422
    When the candidate provider returns HTTP 400 for identical violations
    Then contract tests flag the status change
    And the release is blocked pending an approved migration plan

  Scenario: Rollback evaluation with new-schema async jobs in queue
    Given the candidate persisted new-version operations in the durable queue
    And operations requests a binary rollback
    When the rollout controller checks rollback readiness
    Then the rollback plan verifies pending jobs remain processable
    And never claims safe rollback if pending jobs would drop
```

### 21.1. Scenarios Alone Do Not Prove Full Compatibility

Gherkin specifications align stakeholders on expected behavior, yet still require:

- Real runners/fixtures exercising supported consumer and provider builds.
- Non-mocked security checks protecting authorization and cache isolation.
- Queue/DB concurrency and fault-injection tests for async POSTs.
- Mixed old/new backend tests reflecting rolling deploys.
- Database and side-effect assertions rather than HTTP status checks alone.

## 22. Reusable Release Review Record Template

A concise, auditable review record might look like:

```yaml
release:
  service: INTEGRATION_API_FUNDAMENTALS-EXAMPLE-SHIPMENTS
  candidate_build: "2026.11.27.4"
  public_contracts:
    - "/v1/shipments"
    - "/v2/shipments"
  baseline_spec_revision: "r52"
  candidate_spec_revision: "r53"
  release_owner: "API Owner - assigned internally"
  decision: "NO-GO"
  decision_reason: "Unmigrated breaking changes on /v1 and P0 cache risk"

changes:
  - id: "CH-03"
    title: "Replace estimatedDeliveryAt with deliveryWindow"
    compatibility: "BREAKING"
    impacted_consumer: "Partner portal"
    mitigation: "Keep v1 or release v2 with migration"
    gate_status: "FAIL"
  - id: "CH-08"
    title: "Enable shared caching for private shipment response"
    compatibility: "SECURITY_RISK"
    impacted_consumer: "All tenants"
    mitigation: "Do not enable without isolation evidence"
    gate_status: "PENDING"

evidence:
  schema_diff: "CI artifact reference"
  old_client_tests: "CI artifact reference"
  security_review: "Review reference"
  failure_injection: "Test run reference"
  rollout_dashboard: "Dashboard reference"

owners:
  api: "Assigned API owner"
  domain: "Assigned domain owner"
  security: "Assigned security reviewer"
  operations: "Assigned SRE"

next_step:
  action: "Split release and complete migration plan"
  due_date: "Agreed by release team"
```

This is an **illustrative template** using placeholders for owners and evidence links, **not an approved sign-off record**. Real reviews populate immutable artifact IDs/URLs, test runs, release dates, consumer rosters, and confirmed decision owners.

### 22.1. What Must Be Archived for Auditability?

At minimum:

1. Immutable baseline and candidate spec identifiers or content hashes.
2. Change inventory with owners and risk classifications.
3. Consumer impact scope and affected SDK/app versions.
4. Automated test results and manual review outcomes.
5. Security and privacy sign-offs.
6. Rollout, abort, rollback, and data-reconciliation plans.
7. Final decision and approver identity.
8. Any approved exceptions: justification, owner, scope bounds, expiry, and compensating controls.

If reviewers mark `PASS` without pinning the reviewed spec revision, weeks later nobody can verify **whether the tests actually covered what shipped**.

## 23. Practice Exercise: Acting as Orders API Release Reviewer

A partner-facing Orders API team proposes a release, sending reviewers only this summary:

| Proposal | Before | After |
| --- | --- | --- |
| A | `POST /v1/orders` returns `201` with order ID | Returns `202` with job ID |
| B | `currency` enum is `VND`/`USD` | Adds `EUR` |
| C | `totalAmountMinor` is an integer | Changes to two-decimal number |
| D | `GET /v1/orders` defaults newest first | Defaults oldest first |
| E | Clients may request `limit=100` | Lowers max to 50 and clamps silently |
| F | Validation errors return `422` + `violations` | Returns `400` + `message` |
| G | Order GET cache is `private, no-store` | Enables shared CDN cache for 300s |
| H | Webhook `order.paid` HMAC signs raw body | Prepends timestamp to signing input |
| I | Endpoint requires scope `orders:write` | Switches to scope `orders:create` |
| J | New orders appear via GET right after `201` | Under `202`, orders may take 30s to appear |

**Tasks:**

1. Classify each item: compatible, risky, breaking, or insufficient evidence.
2. Map affected P0/P1 items from Section 16's gate table.
3. Design **at least two tests** for each risky or breaking item.
4. Highlight which changes risk **data loss, duplicate creation, or information disclosure**.
5. Propose a migration strategy keeping a partner on an older SDK working.
6. Draft a partner announcement covering changes, effective dates, required actions, sandbox verification, and support.
7. Propose a canary strategy and three **immediate abort** criteria.
8. Write a rollback plan covering queued async jobs or newly written schemas.
9. Identify which parts can deploy safely **without breaking current contracts** vs. requiring a version split.
10. Fill out the review record template with hypothetical verdicts and evidence links marked **explicitly as placeholders**.

### 23.1. Analysis Guide

**A/J — Sync to async shift:** transforms resource lifecycle, success meaning, and read visibility timing. Needs a new contract/version or explicit opt-in flow, durable acceptance, operation polling, idempotency, and reconciliation. Never keep returning `201` "for compatibility" if the order does not actually exist yet.

**B — Adding `EUR`:** structurally additive yet risky for strict enums, precision formatting, and payment logic. Test unknown enum tolerance, currency conversion, rounding, and market scoping.

**C — Changing monetary units/format:** extreme risk. `totalAmountMinor=850000` and `totalAmount=8500.00` can mismatch units or rounding even when representing the same value in some scales. Keeping the field name while shifting meaning miscalculates payments. Retain the old field/version and add an explicitly unit-named field in a new contract.

**D/E — Sort and limit:** pagination can skip or duplicate records when callers expect legacy sort order, defaults, or page-size termination clues. Test against mutating collections and verify full dataset coverage.

**F — Error contract:** callers often branch on `422` and parse `violations` to bind form errors. `400 + message` is incompatible; preserve legacy error shapes or version cleanly.

**G — Shared cache:** if orders hold tenant-scoped personal data, this is a **P0** risk. Do not enable without proving full authorization/cache isolation; live production users are never guinea pigs for leak detection.

**H — Webhook signing:** old receivers verifying raw bodies reject newly prefixed signatures. Coordinate signature versioning, secret rotation, replay timestamp checks, raw-bytes verification, and deduplication.

**I — Auth scopes:** existing tokens lacking the new scope get `403`; coordinate token re-issuance and migration without weakening authorization for backward compatibility.

**Verdict:** As proposed, issue **NO-GO on `/v1`** until breaking items are separated, privacy protections proven, and migrations/tests completed. Verified safe changes can proceed behind feature flags or opt-in new contracts after clearing gates, rather than shipping the bundle as a harmless "minor" update.

## 24. Common Mistakes When Building Release Checklists

| Mistake | Reality and Correct Approach |
| --- | --- |
| "OpenAPI diff showed zero breaking issues, so ship it." | Diffs miss semantics, timeouts, caching, runtime auth, and side effects |
| "New response fields are always non-breaking." | Strict decoders, exhaustive enums, PII, and cacheability introduce real risk |
| "Adding a default to a new request field keeps it non-breaking." | Bad defaults distort business intent, pricing, or permissions |
| "Changing 201 to 202 is still a success code." | Created vs. Accepted change resource existence and client workflows |
| "Changing 422 to 400 keeps the JSON intact." | Clients dispatch on HTTP status and Problem Details conventions |
| "Unit changed, yet it's still a number—no version needed." | Semantic unit shifts cause monetary losses and wrong measurements |
| "Security scope tightening doesn't need migration planning." | Security stays mandatory while still coordinating client impact |
| "Just bumping URLs to /v2 handles everything." | Still requires migration guides, docs, SDKs, tests, and support windows |
| "There's only one consumer so change it directly." | Still confirm the owner, schedule, and rollback path |
| "Green canary means every consumer is safe." | Rare batch flows and older mobile builds trigger later |
| "Rolling back the container rolls back the contract." | DBs, queues, events, caches, and external effects remain mutated |
| "2xx status proves the business action completed." | `202` is acceptance only; `200` might carry degraded states |
| "Timeout means uncommitted, retry POST freely." | Outcomes are unknown; idempotency and reconciliation are mandatory |
| "Map unknown enums to success as a fallback." | Encourages catastrophic false actions; default safely per domain |
| "Increasing cache TTL is purely a speedup." | Breaks freshness and revocation guarantees, corrupting decisions |
| "Marking PASS doesn't need linked artifacts." | Without pinned evidence, releases cannot be audited or reproduced |
| "Once deprecated, shut it down right away." | Deprecation starts a notice and migration timeline per policy |
| "One CDN purge wipes every cache everywhere." | Browser, mobile app, and downstream edge caches linger |
| "A valid webhook signature proves a fresh business event." | Replays and duplicate deliveries still require dedup and authz |
| "If it isn't in OpenAPI, it isn't part of the contract." | SLAs, errors, webhook signing, and retries are binding external expectations |

## 25. One-Page Pre-Launch Sanity Check

During final sign-off, reviewers can walk these ten questions and drill into R01–R25 wherever risk appears:

1. **What changed?** Is there an explicit diff against the supported baseline, including non-schema behavior?
2. **Who is impacted?** Are old/new clients, partners, SDKs/mobile, workers, webhook receivers, and rare flows identified?
3. **Do legacy clients still parse accurately?** Do requests, responses, enums, nullability, units, statuses, and error codes retain compatible semantics?
4. **Are data-integrity risks covered?** Are payments, reservations, idempotency, concurrency, ordering, durability, and unknown outcomes tested?
5. **Are permissions and privacy intact?** Did object-level authorization, scopes, cache isolation, signed URLs, and PII clear security review?
6. **Are extended HTTP interactions tested?** Async jobs, callbacks, webhook signing, retries, pagination, caching, and freshness?
7. **Where is the evidence?** Are schema diffs, legacy-client tests, SDK checks, and integration/fault/load/security tests linked to the exact build and spec revision?
8. **If breaking, what is the migration path?** Versions/opt-ins, notices, support timelines, deprecation/sunset dates?
9. **If rollout goes wrong, what happens?** Canaries, abort thresholds, code/data rollback or forward fixes, and DB/queue/event reconciliation?
10. **Who signs off GO/NO-GO?** Are all P0 checks green, remaining risks owned, and exceptions formally logged?

Treat this as the **final verification gate**, not a substitute for reviewing compatibility when changes are first proposed. The best checklist catches flawed designs **before code is costly to rework**.

## 26. Summary

Building a pre-release contract change checklist turns **"API compatibility"** from guesswork into an explainable, evidence-backed decision. Effective checklists span **requests, responses, schemas, semantics, HTTP statuses/errors, authorization, idempotency, concurrency, webhooks, async jobs, collections, caching, timeouts, load limits, and persisted data**—including subtle behaviors omitted from OpenAPI diffs.

Reliable releases compare against a **supported baseline**, evaluate from **real consumers' perspectives**, require **verified test evidence**, and establish explicit transition paths for breaking changes. Whenever duplicate side effects, data loss, leaked permissions, or misread outcomes remain unresolved, the right verdict is **NO-GO, scope reduction, or a separate contract version**—never rushing past risk to hit a deploy date.

Ultimately, checklists work only when backed by **clear owners, evidence-linked PASS/FAIL/PENDING verdicts, structured migrations, canaries, realistic rollbacks, and post-release monitoring**. That foundation enables APIs to evolve across generations **while integrated systems keep trusting the contract safely, consistently, and predictably**.

# Designing Integrations with Providers Having Limited Capabilities or Divergent Contracts

## 1. Your API Cannot Assume All Providers Are Identical

An e-commerce marketplace wants to provide a unified API for sellers to **create shipments, check statuses, and cancel deliveries**. Behind the scenes, the system connects to three carriers:

- **Carrier A** offers a REST API, returns shipment creation results immediately, supports idempotency keys, and sends status webhooks.
- **Carrier B** offers SOAP/XML, limits traffic to 60 requests/minute, creates shipments asynchronously only, and requires **polling** for results.
- **Carrier C** does not support cancellation after pickup, uses different status codes, and occasionally times out after having already created the shipment.

If the marketplace API simply renames Carrier A's endpoints and forces them across every carrier, the following issues arise:

1. The client calls `POST /shipments` and receives `201 Created`, yet Carrier B has only **queued the request**; the final tracking number does not exist yet.
2. The client calls `DELETE /shipments/{id}`, yet Carrier C **does not support** cancellation. Middleware returns a fake `200` to "unify the interface."
3. Carrier B returns code `E17` for both "invalid postal code" and "address outside service area"; the API turns both into `500`, causing clients to retry endlessly.
4. A request to Carrier C times out. The caller resends, creating **two shipments** and potentially double-billing.
5. Every user holds a worker thread while waiting on Carrier B, exhausting the connection pool and slowing down unrelated endpoints.

The problem is not whether JSON or XML is "better." The problem is that **systems differ in capabilities, data semantics, business states, SLAs, and reliability**.

In the **Designing APIs at Multi-System Boundaries** chapter of module `INTEGRATION_API_FUNDAMENTALS`, we learn how to build a **consistent consumer-facing API contract** without **falsely concealing** irreducible provider limitations. The lesson examines **security, reliability, performance, compatibility, and operations** in multi-system integration.

> **Principle:** Standardizing structures and interaction patterns makes APIs easier for consumers to use; **never standardize by fabricating capabilities**, such as turning "command accepted" into "completed," "unsupported" into "succeeded," or "unverified" into "does not exist."

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Build a **capability, limit, and reliability matrix** for each provider.
2. Define **public contract boundaries** and adapter/anti-corruption layer responsibilities.
3. Map fields, units, identifiers, statuses, errors, and timestamps **without losing semantics**.
4. Choose synchronous vs. asynchronous interactions matching real capabilities rather than promising fake completion.
5. Design retries, idempotency, timeouts, quotas, backpressure, and reconciliation for uncertain outcomes.
6. Protect tenants, credentials, private data, and webhooks across multiple trust domains.
7. Maintain contract tests, operational observability, and evolution strategies when a provider changes its API.

### 1.2. Scope and Assumptions

Paths like `/v1/...`, carrier names, error codes, and quotas below are **hypothetical illustrative examples** used throughout this lesson. They do not describe any real partner, are not HTTP defaults, and do not replace official documentation from providers your integration team connects to.

## 2. Start with a Differences Matrix, Not Adapter Code

### 2.1. Three Hypothetical Providers

| Dimension | Carrier A | Carrier B | Carrier C |
| --- | --- | --- | --- |
| Protocol | REST/JSON | SOAP/XML | REST/JSON |
| Shipment creation | Synchronous response upon creation | Accepts job, processes later | Synchronous, occasionally times out after commit |
| Idempotency key | Documented support | No direct support | No clear guarantee |
| Lookup by client reference | Yes | Yes, with replication lag | Yes, same-day lookup only |
| Statuses | `PICKED_UP`, `IN_TRANSIT`, `DELIVERED` | `1`, `4`, `8` with subcodes | `READY`, `ON_ROUTE`, `SIGNED`, `ISSUE` |
| Status updates | At-least-once webhooks | Poll at most every 2 minutes | Webhooks, may arrive out of order |
| Cancellation | Cancel before pickup | Submit cancel request, await confirmation | No cancellation after pickup |
| Rate limits | 600 req/min/account | 60 req/min/account | Max 8 concurrent requests |
| Security | OAuth2 client credentials | mTLS + SOAP signatures per docs | Per-account API key |
| Availability | Committed in partner contract | Scheduled maintenance windows | No specific published SLA |
| Batch support | No | Max 50 items/call | Yes, returns per-item results |

**All values in this table are illustrative** and must never be used to configure real traffic or security settings.

This matrix highlights at least three categories of differences:

- **Syntax/protocol differences:** JSON vs. XML, field names, request signing methods.
- **Semantic and capability differences:** "accepted" vs. "created," status meanings, cancellation support.
- **Operational constraints:** quotas, latency, events, retries, SLAs, security.

Writing a unified DTO while ignoring the latter two categories produces contracts that look **clean on paper yet fail in execution**.

### 2.2. Four Questions for Each Capability

For every operation like `createShipment`, `cancelShipment`, or `getTracking`, ask:

1. **Is it supported?** Is there an actual API for it, or only manual intervention?
2. **Under what conditions?** By country, item type, status, account, time window, or quota?
3. **What does the result mean?** Permanently committed, merely accepted, or awaiting reconciliation?
4. **How is it verified?** Is there an operation ID, client reference, webhook, polling endpoint, or reconciliation report?

For example, Carrier C supports cancellation **before pickup**, not afterward. Never mark `cancelSupported=true` globally for Carrier C while ignoring state conditions.

### 2.3. Evidence Sources and Confidence in the Capability Matrix

A capability can be confirmed via:

- Contracts and provider documentation applicable to the specific **account/region**.
- Sandbox contract tests or authorized integration trials.
- Provider capability/feature discovery APIs if offered.
- Operational telemetry on real limits and retry behaviors.
- Written confirmation when docs conflict or omit details.

Separate **"confirmed,"** **"assumed,"** and **"unknown."** Never assume "supports cancellation" just because an endpoint is named `cancel`; it may merely submit a deferred request.

## 3. Setting Contract Boundaries: What Is Your API Accountable For?

### 3.1. Anti-Corruption Layer Model

An **Anti-Corruption Layer (ACL)** is a boundary translation layer between your internal business model and external provider models, preventing provider-specific terminology, error codes, and statuses from leaking across all services.

```mermaid
flowchart LR
    C["Seller app / ERP / Consumer"] --> G["Public Shipping API"]
    G --> O["Shipment orchestration / policy"]
    O --> K["Domain contract + canonical model"]
    K --> A["Adapter A"]
    K --> B["Adapter B"]
    K --> D["Adapter C"]
    A --> PA["Provider A REST"]
    B --> PB["Provider B SOAP"]
    D --> PC["Provider C REST"]
    O --> J[("Operation/outbox store")]
    J --> W["Workers / reconciliation"]
    W --> A
    W --> B
    W --> D
```

**Public API:** commits to consumers on resources, requests, statuses, errors, permissions, and limits. **Orchestration/domain:** owns business decisions, provider selection, operation states, idempotency, and consistency. **Provider adapters:** translate protocols, schemas, and errors; enforce provider-specific auth/timeouts/quotas; report **well-defined semantic outcomes** back to the domain.

Do not scatter `if (carrierId == "B")` across dozens of controllers. Place provider-specific logic inside **owned, tested policies/adapters**, while ensuring orchestration remains aware of capabilities **that cannot be standardized away**.

### 3.2. Who Owns the Truth?

| Data/Behavior | Authoritative Source | What Our System Should Promise |
| --- | --- | --- |
| Tenant account and API permissions | Platform identity/authorization | Enforce access strictly per principal/tenant |
| Accepted shipment creation request | Platform durable operation store | `202` only after request is durably stored per contract |
| Carrier tracking number | Provider once confirmed | Never fabricate provider tracking IDs |
| Final carrier price/charges | Provider/pricing agreement per contract | Distinguish quote, estimate, and final charge |
| Actual delivery status | Provider, via sync/reconciliation logic | Publish `asOf`, source, and confirmation level |
| Which tenant owns an order | Platform orders domain | Never trust self-declared `tenantId` for access |
| Provider called but no response received | Operation journal + reconciliation | Allow `UNKNOWN_OUTCOME`, never return "definitively failed" |

Identifying authoritative sources prevents **"missing data → default value"** mappings. For instance, when a provider times out, `trackingStatus: "CANCELLED"` is never a valid fallback.

### 3.3. Public Contracts Must Rest on **Guaranteeable Capabilities**

The system can promise:

- To accept shipment creation requests **durably** and provide an operation ID for tracking.
- To provide normalized statuses with source, timestamp, and **unverified states** when necessary.
- Not to create two logical shipment intents from the same idempotency key within the published scope.
- Not to disclose another tenant's shipments.
- To return consistent error structures distinguishing retryable failures from cases needing reconciliation.

The system **should not promise**:

- "Every carrier creates shipments instantaneously" when some process asynchronously.
- "Every carrier supports cancellation anytime" when providers forbid it.
- "Every timeout definitively rolled back."
- "Tracking is always real-time" when one carrier only permits polling every two minutes.
- "End-to-end exactly-once" when a provider lacks idempotency and reliable lookups.

### 3.4. When Should Provider Details Be Surfaced to Consumers?

A good contract need not hide the provider completely. When capability differences affect **user decisions**, expose them selectively—for example:

```json
{
  "carrierId": "CARRIER-B",
  "capabilities": {
    "createMode": "ASYNCHRONOUS",
    "supportsCancelRequest": true,
    "trackingUpdateMode": "POLLING",
    "minTrackingRefreshSeconds": 120
  }
}
```

This structure is **illustrative**, not a mandatory standard. Flags should reflect **account, region, service level, and shipment state** where rules vary. Never expose a blanket "supported" flag if an action is valid only in certain states.

Consumers need to know "can this be cancelled?" to enable/disable a UI button; they do not need to know whether the provider uses SOAP action `VoidConsignment` or REST `DELETE` internally.

## 4. Canonical Data Models: Unifying Form While Preserving Meaning

### 4.1. A Canonical Model Is an Intentional Contract, Not a Union of Every Field

Designing a **canonical shipment model** for your domain and writing adapters to/from each provider works well. However, stuffing **every** provider-specific field into a giant DTO with hundreds of optional properties makes it hard for clients to tell which fields are actually reliable.

Sample public representation:

```json
{
  "id": "SHP-9027",
  "carrierId": "CARRIER-B",
  "providerReference": "B-CASE-7281",
  "status": "IN_TRANSIT",
  "statusSource": "CARRIER_POLL",
  "statusObservedAt": "2026-11-27T08:58:00Z",
  "tracking": {
    "trackingCode": "TRK-77102",
    "trackingUrl": null
  },
  "deliveryEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedAt": null,
    "asOf": null
  }
}
```

This is a **sample contract**, not a logistics industry standard. Field names and enums only have value when the API **clearly explains their meanings**. `statusObservedAt` must record when status was actually **observed or verified** from the source, never rewritten to "now" when copied through a cache.

### 4.2. Distinguish Canonical IDs from Provider IDs

The system should maintain at least two layers of identifiers:

| Type | Example | Ownership and Usage |
| --- | --- | --- |
| Internal shipment ID | `SHP-9027` | Resource ID in the Public API |
| Provider shipment reference | `B-CASE-7281` | Used for lookups/reconciliation with Provider B |
| Customer order reference | `ORD-5831` | Business context; requires authorization |
| Operation ID | `OP-731` | Tracks async create/cancel commands |
| Idempotency key | `ship-ord5831-attempt1` | Prevents duplicate processing within published scope/TTL |
| Webhook event ID | `evt-091` | Deduplicates a single event/delivery |

**Never use a provider ID as a tenant isolation boundary.** Two providers may both issue `12345`; one provider may issue colliding IDs across regions. Mappings need a properly scoped key like `(provider, providerAccount, region, providerReference)` linked to the internal shipment/tenant.

If Provider B only supplies a tracking ID after a delay, the API can issue an **operation ID immediately**, without fabricating a fake `providerReference` that looks confirmed.

### 4.3. Lossy Field Mapping Is a Contract Decision

| Attribute | Carrier A | Carrier B | Canonical model and what to publish |
| --- | --- | --- | --- |
| Weight | `weightGrams` integer | `weightKg` decimal | Pick grams or one clear unit; define rounding policy |
| Money | `amountMinor` integer | `amount` decimal + `currency` | Never lose unit/precision; specify rounding |
| Address | Freeform string + postal code | Mandatory province/district codes | Regional validation; never fabricate admin codes |
| ETA | Predicted timestamp | Date only | Never infer a precise timestamp from a date |
| Recipient | Full UTF-8 name | 40-character limit | Never silently truncate names causing misdelivery |
| Status | Text code | Numeric code + subtype | Map based on state and context |
| Proof of delivery | Expiring URL | Returned only on separate query | Publish availability, permissions, and expiry |

**Weight example:** 1.234 kg maps cleanly to 1,234 grams if the source gives three decimals in the right unit; yet if a provider only accepts 100-gram increments, the adapter must define **round up/down or reject** per billing rules. Never let measurement conversion silently alter charges.

**ETA example:** Provider B returns date `2026-11-29` (no time). The API must not arbitrarily turn it into `2026-11-29T00:00:00Z` and let consumers think that is an exact delivery hour. Choose a representation preserving precision:

```json
{
  "deliveryEstimate": {
    "precision": "DATE_ONLY",
    "date": "2026-11-29",
    "timezone": "Asia/Ho_Chi_Minh",
    "estimatedAt": null
  }
}
```

This is a suggested model; if the provider lacks a reliable timezone, represent it as **unknown** rather than guessing.

### 4.4. Three-Level Rule for Missing Values

Especially in aggregated responses, distinguish:

1. **Not applicable:** provider lacks the feature; e.g., proof of delivery before delivery.
2. **Not ready:** data may appear later; e.g., tracking code pending issuance.
3. **Unverifiable:** source failed or data is stale; current value is unknown.

Example:

```json
{
  "proofOfDelivery": {
    "availability": "NOT_READY",
    "url": null
  },
  "deliveryEstimate": {
    "availability": "SOURCE_UNAVAILABLE",
    "estimatedAt": null
  }
}
```

Returning `available=false` for all three cases easily tricks consumers into confusing "does not exist" with "provider is down." If the contract uses `null`/absent/error instead of an availability enum, **document semantics explicitly** and stay consistent.

### 4.5. Do Not Strip Reconciliation Data During Translation

If a provider returns a subcode indicating **damaged parcel, fee adjustment needed**, the API can normalize `status="EXCEPTION"` while retaining a **controlled, non-sensitive reason code** so consumers know what to do next. Storing raw provider payloads can aid audits under strict access control, encryption, and retention; **never dump raw provider XML/JSON into public responses**.

## 5. Status Mapping: From Multiple State Machines to One Trustworthy Contract

### 5.1. Identical Status Strings Do Not Mean Identical States

Suppose:

| Canonical status | Carrier A | Carrier B | Carrier C | Public Meaning |
| --- | --- | --- | --- | --- |
| `CREATION_PENDING` | Uncommon | Job `1` not yet finished | Unknown after timeout (unverified) | No proof shipment was created yet |
| `CREATED` | `CREATED` | Job finished + tracking ID | `READY` | Shipment exists per provider confirmation |
| `IN_TRANSIT` | `PICKED_UP/IN_TRANSIT` | `4` once carrier picks up | `ON_ROUTE` | In transit |
| `DELIVERED` | `DELIVERED` | `8` with subtype delivered | `SIGNED` only upon delivery proof | Provider confirms delivered |
| `EXCEPTION` | `DELIVERY_EXCEPTION` | `8` with subtype exception | `ISSUE` | Issue needing attention; not necessarily terminal |
| `CANCEL_REQUESTED` | Pending command if applicable | Cancel request sent | Unsupported past threshold | Requested, cancellation not yet confirmed |
| `CANCELLED` | `CANCELLED` | Final cancel confirmation | `CANCELLED` if returned | Verified cancellation |

In this table, **Carrier B's code `8` has two meanings depending on subtype**. Mapping `8 → DELIVERED` without checking the subtype would mark a failed/damaged shipment as delivered. Therefore, status mapping must not be a naive `switch(statusCode)` inspecting a single field when provider contracts specify sub-conditions.

### 5.2. Illustrative State Machine Model

```mermaid
stateDiagram-v2
    [*] --> CREATION_PENDING
    CREATION_PENDING --> CREATED: Provider confirms creation
    CREATION_PENDING --> CREATION_FAILED: Provider confirms final rejection
    CREATION_PENDING --> NEEDS_RECONCILIATION: Outcome unknown past deadline
    NEEDS_RECONCILIATION --> CREATED: Lookup confirms created
    NEEDS_RECONCILIATION --> CREATION_FAILED: Confirmed not created
    CREATED --> IN_TRANSIT: Parcel picked up
    CREATED --> CANCEL_REQUESTED: Cancel request sent
    CANCEL_REQUESTED --> CANCELLED: Provider confirms
    CANCEL_REQUESTED --> CREATED: Provider rejects cancel
    IN_TRANSIT --> EXCEPTION: Anomaly
    EXCEPTION --> IN_TRANSIT: Transit resumes
    IN_TRANSIT --> DELIVERED: Delivery confirmed
    DELIVERED --> [*]
    CANCELLED --> [*]
    CREATION_FAILED --> [*]
```

This is a **simplified illustrative state machine**, not a rigid template for every carrier. For instance, cancelling after `IN_TRANSIT` depends on policy; `DELIVERED` may occasionally be corrected due to disputes. When correction events exist, design explicit correction/compensation paths instead of silently "jumping backward."

### 5.3. Never Map Every Creation Error to `CREATION_FAILED`

Consider this failure:

```text
Send create request
Provider receives and commits shipment
Network drops before response
Caller sees timeout
```

The system **does not know** the outcome. Marking `CREATION_FAILED` and auto-retrying with a new intent risks creating a duplicate; marking `CREATED` fabricates state. Use `CREATION_PENDING`/`NEEDS_RECONCILIATION` or an equivalent state **until evidence arrives**.

### 5.4. Versioning and Event Ordering

Carrier C might deliver `DELIVERED` followed by a delayed stale `IN_TRANSIT` webhook. A naive reducer implementing "latest-arriving event wins" regresses state. You need:

- **Reliable per-resource sequence/version** if provided by the carrier.
- Timestamps with clear semantics (event time vs. delivery time); account for clock skew if used.
- State transition policies blocking invalid automatic regressions.
- Detection and reconciliation when events conflict, rather than discarding them blindly.

Never assume HTTP/webhook delivery order equals business order. When states lack simple linear ordering, evaluate the **current state + event type + source data**.

### 5.5. Mapping Tests Must Verify Semantics

```text
Given provider B returns statusCode=8, subtype=EXCEPTION
When adapter normalizes provider response
Then canonical status is EXCEPTION
And it is not DELIVERED
And reason is mapped to a documented public category
And raw provider detail remains internal with access controls
```

**Do not merely assert that the response matches JSON Schema.** The schema allows the string `DELIVERED`, yet that value is wrong for the business logic.

## 6. Handling Sync/Async Differences Directly in the Public API Design

### 6.1. Synchronous Shipment Creation Cannot Force Every Provider to Return `201`

With Carrier A, the adapter returns a tracking ID immediately upon creation. Carrier B returns only a pending job ID. There are two main public design approaches:

**Approach 1 — Standardize on asynchronous:** every create command is durably accepted and returns `202 Accepted` with an operation ID; behind the scenes, A finishes in milliseconds while B uses workers/polling. This is usually the cleanest unified contract when providers vary widely.

**Approach 2 — Conditional multi-mode:** explicitly document synchronous creation for capable providers and async operations for others via distinct operations/contracts/negotiation. This lowers latency for simple cases at the cost of extra consumer logic.

Never randomly return `201` when Carrier A is fast and `202` when B is slow **under the same contract** unless consumers are explicitly designed to handle both responses.

### 6.2. Example Public API Using an Async Command

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: shipment-order-5831
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "carrierId": "CARRIER-B",
  "serviceCode": "STANDARD",
  "recipient": {
    "name": "Nguyen An",
    "postalCode": "700000"
  }
}
```

The API returns `202` only after the **operation has been durably persisted**:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731
Cache-Control: no-store

{
  "operationId": "OP-731",
  "status": "PENDING",
  "statusUrl": "/v1/operations/OP-731"
}
```

**`202` does not guarantee the provider created the shipment.** Clients must check the operation endpoint, platform callbacks/webhooks, or both per policy. If the queue/operation store has not persisted successfully, **never return `202` just because the request passed validation**.

### 6.3. Polling Operation Status

```http
GET /v1/operations/OP-731 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

While waiting:

```json
{
  "operationId": "OP-731",
  "type": "CREATE_SHIPMENT",
  "status": "RUNNING",
  "createdAt": "2026-11-27T09:00:00Z",
  "resourceUrl": null
}
```

Upon success:

```json
{
  "operationId": "OP-731",
  "type": "CREATE_SHIPMENT",
  "status": "SUCCEEDED",
  "resourceUrl": "/v1/shipments/SHP-9027"
}
```

When the provider **confirms final rejection**:

```json
{
  "operationId": "OP-731",
  "type": "CREATE_SHIPMENT",
  "status": "FAILED",
  "error": {
    "code": "ADDRESS_NOT_SERVICEABLE",
    "message": "Address is outside the supported delivery zone."
  }
}
```

When the outcome cannot yet be verified, **never fabricate a fake `FAILED`**. Use `RECONCILING` and guide continued lookup:

```json
{
  "operationId": "OP-731",
  "status": "RECONCILING",
  "statusReason": "PROVIDER_OUTCOME_UNKNOWN"
}
```

Status and field names here are **illustrative suggestions**, requiring documented lifecycle and retention rules. `operationId` is also a resource requiring tenant-level authorization.

### 6.4. Async Operations Require Lifecycle Commitments

The contract should state:

- When `202` means **accepted durably**.
- The list of states (`PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `RECONCILING`, etc.).
- Which states are **terminal**.
- How frequently clients should poll, and whether `Retry-After`/backoff hints are provided.
- Where successful results appear, and whether GET works immediately per contract.
- Idempotency scope and how to look up results if the initial HTTP response was lost.
- Operation retention after completion and expiration semantics.
- Provider retry/reconciliation policies and how final errors are surfaced.

**Adding operation polling later cannot fix a premature `201`.** The contract must be truthful at the moment the server acknowledges.

### 6.5. Every Provider Needs the Same Boundary Guarantees

Even if Carrier A creates shipments instantly, when the public API uses `202`, the backend may finish in milliseconds while clients still follow the **operation model**. There is no reason to emit `201` sporadically just because a call happened to run fast.

Conversely, if the public API intentionally keeps synchronous `201` for certain cases, strictly scope capabilities and timeouts so responses never turn into "fake successes" for async providers.

## 7. Mapping Provider Errors to an Actionable Contract

### 7.1. Provider Errors Do Not Map 1:1 to Public HTTP Statuses

Carrier B returns code `E17` in XML, Carrier A returns `422` in JSON, and Carrier C returns `HTTP 200` with `"success": false` in the body. An adapter checking only HTTP 2xx would report fake success; mapping every `E17` to `500` turns client input errors into infrastructure failures and encourages useless retries.

Therefore, build **an error interpretation layer** using:

1. **Protocol evidence:** HTTP status, SOAP Fault, transport error.
2. **Provider code/details:** documented code, subcode, field violations.
3. **Operation context:** create/cancel/query, resource state, pre/post-commit stage.
4. **Outcome certainty:** rejected, succeeded, accepted/pending, unknown.
5. **Consumer guidance:** fix request, poll state, retry conditionally, or escalate to support.

### 7.2. Example Error Taxonomy

| Canonical code | Meaning | When to return | Consumer action |
| --- | --- | --- | --- |
| `INVALID_ADDRESS` | Malformed address | Provider or API verified address format error | Fix request |
| `ADDRESS_NOT_SERVICEABLE` | Address outside supported area | Provider confirmed per service/route | Choose another address or service |
| `UNSUPPORTED_OPERATION` | Lacks capability for action | Carrier does not allow cancel in current state | Choose another workflow |
| `STATE_CONFLICT` | Resource state forbids action | Shipment delivered, cannot cancel | Fetch latest state, do not blind-retry |
| `RATE_LIMITED` | Quota/account exceeded | Provider limit or API policy | Backoff per guidance |
| `PROVIDER_UNAVAILABLE` | Provider temporarily unresponsive | Evidence of dependency outage | Bounded conditional retry |
| `PROVIDER_OUTCOME_UNKNOWN` | Cannot verify write effect | Timeout/reset after sending request | Lookup/reconcile; avoid new intent |
| `PROVIDER_CONTRACT_MISMATCH` | Provider response violates adapter contract | Required codes/fields changed | Integration owner investigates |
| `INTERNAL_OPERATION_FAILED` | Internal system error | Verified internal failure | Support path, hide internals |

These codes are **sample conventions**, not built into HTTP, and not every code should appear directly as the status of `POST`. In async workflows, final errors may live inside the **operation result** after `202`.

### 7.3. Example Mapping Table

| Provider Evidence | Operation | Internal Classification | Appropriate Public Behavior |
| --- | --- | --- | --- |
| A returns `422`, code `INVALID_POSTAL_CODE` | Create | `INVALID_ADDRESS` | Reject with validation error per contract |
| B returns SOAP Fault `E17` + `subCode=NO_ROUTE` | Create | `ADDRESS_NOT_SERVICEABLE` | Domain error, no blind retry |
| B returns SOAP Fault `E17` + `subCode=BAD_FORMAT` | Create | `INVALID_ADDRESS` | Fix request |
| C returns `200` with `success=false, reason=ALREADY_PICKED_UP` | Cancel | `STATE_CONFLICT` | Do not report cancelled |
| B returns `429` or equivalent quota code | Query | `RATE_LIMITED` | Honor `Retry-After` if present; throttle |
| C times out **before connecting** and proved unsent | Create | Pre-send transport failure | Retry per budget/policy |
| C loses response **after sending body** | Create | `PROVIDER_OUTCOME_UNKNOWN` | Reconcile, do not conclude failed |
| B returns unknown code after upgrade | Any | `PROVIDER_CONTRACT_MISMATCH` or unknown | Preserve evidence, never fake success |

In the "timeout before connecting" row, conclude a request was **unsent** only if the client stack gives reliable proof of the failure stage. A generic `timeout` error is insufficient to distinguish pre-send from post-send.

### 7.4. Public Error Example Without Internal Leaks

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/address-not-serviceable",
  "title": "Delivery address is not serviceable",
  "status": 422,
  "code": "ADDRESS_NOT_SERVICEABLE",
  "violations": [
    {
      "path": "/recipient/postalCode",
      "code": "NOT_SERVICEABLE"
    }
  ]
}
```

`code` and `violations` are illustrative API extensions. Never pass raw SOAP Faults containing internal hostnames, provider accounts, or stack traces into responses. **Public error detail granularity is part of the contract** and must respect trust boundaries.

### 7.5. Retry Advice Cannot Be Determined by Status Alone

Suppose synchronous shipment creation returns `503`. There are at least two possibilities:

- The provider **never received the request**, so the command can safely retry under the same intent per policy.
- The provider **received and possibly created it**, yet the adapter lost the response. Uncontrolled retries risk creating duplicates.

Therefore, internal errors need **outcome certainty** and **retry class**, not just a status code:

```text
outcome = KNOWN_REJECTED | KNOWN_SUCCEEDED |
          ACCEPTED_PENDING | UNKNOWN_OUTCOME
retry   = NEVER | WITH_SAME_IDEMPOTENCY_SCOPE |
          RETRY_AFTER | RECONCILE_FIRST
```

This is an internal taxonomy; consumers should only receive guidance the API **can genuinely guarantee**. Without outcome proof, never mark `retryable=true` as if `POST` were harmless.

## 8. Quotas, Rate Limits, and Cross-System Load Resilience

### 8.1. "Provider Allows 60 req/min" Is Not Just a Number

Determine:

- Is the quota scoped by **account, API key, endpoint, IP, region, or entire organization**?
- Is it a fixed window, sliding window, token bucket, or another algorithm?
- How much burst is allowed, and is there a separate concurrent request limit?
- Does `429` include `Retry-After`? Are quota headers reliable?
- Do polling and webhook ACKs share the same quota as create calls?
- Do retried requests count against quota?
- Does quota count **attempts** or logical operations?

Documentation saying only "60 req/min" is not enough to launch 60 concurrent workers. A provider may reject a burst of 60 requests in one second even when the per-minute total stays within bounds.

### 8.2. Rate Limiters and Concurrency Limiters Solve Different Problems

| Mechanism | Protects Against | Example |
| --- | --- | --- |
| **Rate limit/token bucket** | Sending too many requests within a window | Provider B 60 req/min |
| **Concurrency limit/semaphore** | Too many in-flight requests simultaneously | Provider C max 8 concurrent connections |
| **Queue** | Short traffic spikes needing controlled delayed execution | 200 create commands arriving in seconds |
| **Backpressure/admission control** | Backlog exceeding processing capacity | Reject/defer before accepting unfulfillable work |
| **Circuit breaker** | Repeatedly calling a failing dependency | Temporarily curb traffic when failures cross threshold |
| **Bulkhead** | One provider exhausting shared resources | Dedicated pools/workers for B and C |

A TTL cache cannot replace a concurrency limiter. Nor can **immediate retries** upon `429` solve quota limits.

### 8.3. Shared Quota Across Multiple Tenants: Enforce Fairness

Suppose Provider B allows **60 requests/minute on one shared account** across 40 tenants. If one tenant submits 10,000 jobs, it can monopolize the quota and starve other tenants.

A scheduler can:

- Tag each request with **tenant, provider, operation class, and priority**.
- Enforce fairness: per-tenant queues/concurrency caps, weighted fair queuing when needed.
- Reserve quota for critical tasks like checking **unknown-outcome** statuses.
- Account for provider retries/polls inside the budget, not just public API requests.
- Expose processing status/backlog/ETA on the operation contract instead of hiding wait times.

**Never prioritize based on client-declared tenant values.** Use verified tenant identity and internal policies.

### 8.4. Illustrative Polling Budget

Provider B permits 60 requests/minute. With 1,200 active shipments, polling every 30 seconds requires:

\[
\text{Poll demand} = 1{,}200 \times \frac{60}{30}
= 2{,}400\ \text{requests/minute}
\]

This exceeds the quota **40-fold**, before counting creates/cancels. The fix cannot be "add 40 workers"; increase polling intervals, use batch/status APIs if supported, adopt webhooks if available, or negotiate higher quotas. Polling each item once every 2 hours averages 10 req/min (excluding bursts); publish freshness matching business needs.

**Values are for capacity-math illustration only.** Real polling schedules must follow provider rules and consumer latency tolerance.

### 8.5. How to Respond When Capacity Is Exhausted

Under an async Public API, requests can still be accepted if **durably persisted and processable within SLA**, even during brief provider throttling. However, if backlogs exceed bounds or SLAs cannot be met, apply **backpressure**.

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30

{
  "type": "https://api.example.test/problems/capacity-exhausted",
  "title": "Temporary capacity limit",
  "status": 503,
  "code": "CAPACITY_EXHAUSTED"
}
```

Here `503` is an **illustrative contract choice** for temporary unavailability, not mandatory for every quota case. If a specific caller exceeds their own quota, `429` usually fits better. Crucially, **never return `202` if the job was not persisted or clearly cannot be honored per contract**.

### 8.6. Cost Governance Is Part of Design

Each status check to a provider might incur per-request fees. Polling too often inflates bills; polling too rarely leaves data stale. Measure:

- Provider calls per logical operation.
- Retry attempts and associated fees.
- Poll age, status freshness, backlog.
- 429 ratio by provider/account/operation.
- Cost per completed shipment.
- Ratio of event-driven updates vs. polling.

**Optimizing request counts must not lose data or violate contracted freshness.** If slower updates are necessary, publish `asOf`/availability rather than faking real-time data.

## 9. Timeouts, Deadlines, and Fault Isolation

### 9.1. Distinguish Timeouts Across Layers

A request traverses:

```mermaid
flowchart LR
    C["Consumer timeout 8s"] --> G["Gateway timeout 6s"]
    G --> S["Shipping API deadline"]
    S --> A["Provider adapter"]
    A --> P["Provider connect/read timeout"]
    S --> D[("DB / queue")]
```

**Do not sum independent timeouts arbitrarily** or let the adapter wait 30 seconds on a provider after the gateway timed out at 6 seconds without a workflow to resolve the final outcome. Synchronous designs need a **deadline budget** leaving room for authorization, state persistence, and response delivery.

### 9.2. Deadline Allocation (Example)

Suppose total server-side deadline is 5 seconds:

| Step | Example Budget |
| --- | ---: |
| Authentication/authorization/validation | 0.3 s |
| Required DB reads/writes | 0.5 s |
| Provider call (connect + read) | 3.5 s |
| Serialization/network buffer | 0.4 s |
| Reserve | 0.3 s |

This is **not a standard formula**; budgets must reflect p95/p99 latency, queueing risk, and contracts. If a provider routinely takes 15 seconds, do not stretch timeouts past client/gateway tolerances; consider **async acceptance**.

### 9.3. Cancellation Does Not Always Cancel Provider Side Effects

When a client disconnects, the adapter may abort waiting or close the socket, yet **an already-sent provider request may still execute**. Never treat a cancellation token as a cross-system transaction rollback.

For write commands with unclear outcomes:

1. Persist the **request intent** and sent-to-provider marker per your workflow design.
2. Retain correlation/references for lookup.
3. Transition to reconciliation instead of issuing a second intent.
4. Do not release business resources as if the command never ran if doing so risks duplicates.

### 9.4. Bulkheads Stop One Provider from Paralyzing the Whole API

If Carrier C routinely holds connections open until timeout, a shared pool saturates. Isolating **concurrency budgets/worker queues** per provider or dependency group keeps A running when C degrades.

Bulkheads do not make providers completely independent: they still share databases, operation stores, network egress, CPU, and gateways. Monitor **shared resource saturation** alongside isolated limits.

### 9.5. Circuit Breakers Must Pair with Reconciliation for Writes

When Carrier C's error rate spikes, a circuit breaker can pause new commands temporarily, yet:

- Requests **already sent with unknown outcomes** still require reconciliation.
- Never auto-mark all pending operations as failed.
- While the breaker is open, the public API must return clear errors/states, never fake success.
- Half-open probes must avoid dangerous side effects; use a meaningful read/health check or a safe designed probe.

Circuit breakers manage load—**they do not replace** idempotency, permissions, or business consistency.

## 10. Retries, Idempotency, and the Post-Commit Timeout Problem

### 10.1. Retries Differ Between Reads and Writes

A properly designed HTTP `GET` has no side effects per contract; retries within budget are reasonable. `POST` creating a shipment **has side effects**; retrying without idempotency or reconciliation risks duplicate provider records.

Classification:

| Operation | When Retry Is Usually Safe | Critical Conditions |
| --- | --- | --- |
| GET tracking | On transient errors while quota permits | Deadlines, backoff, bounded load |
| POST create with provider idempotency | When resending identical key/payload within TTL | Scope, TTL, content, and replay behavior |
| POST create without provider idempotency | Only with proof unsent, or reconciliation confirms uncreated and policy permits | Never assume timeout = uncommitted |
| POST cancel | Depends on cancel semantics and state | Repeated cancels need explicit contract |
| Provider webhook delivery | Receiver must deduplicate logical events | Safe ACK only after durable receipt |
| Poll operation | Usually safely retryable within limits | Avoid quota spam; state still active |

### 10.2. Your System Still Needs Idempotency at the Public Boundary

`POST /v1/shipments` can accept `Idempotency-Key`. Logical scope:

```text
(tenantId, operationType, idempotencyKey)
    -> request fingerprint
    -> durable operation ID
    -> terminal outcome / current state
```

Same key with the same contract-normalized payload must map to **the same intent**. Same key with a different payload must be rejected per contract; never silently rebind an old key to a new order.

A unique constraint/transaction or equivalent atomic primitive must protect **two concurrent requests sharing a key**. Doing `if cache.get(key) is null then insert` is non-atomic across concurrent instances.

### 10.3. Public Idempotency Does Not Automatically Bring Provider Exactly-Once

Carrier C lacks idempotency yet supports same-day lookup by `clientReference`. The orchestrator can:

1. Persist **durable intent + internal operation ID + clientReference**.
2. Send the request with the reference per provider docs.
3. On success, save the provider ID and mark terminal.
4. On lost response, **query by reference** and reconcile before resending.
5. Past the lookup window, **do not auto-resend** if the outcome cannot be verified; route to manual reconciliation/exception workflows.

Even step 4 requires checking provider query semantics: queries may be eventually consistent, meaning "not found" within 10 seconds **does not prove it wasn't created**.

### 10.4. Dangerous Failure Sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant S as Shipping API
    participant J as Durable journal
    participant P as Provider C
    C->>S: POST shipment + Idempotency-Key K
    S->>J: Save intent OP-731
    S->>P: Create with clientReference R
    P->>P: Commit provider shipment P-1001
    P--xS: Response lost
    S->>J: Mark UNKNOWN_OUTCOME
    S-->>C: Operation state RECONCILING
    C->>S: Retry same K
    S->>J: Lookup OP-731
    J-->>S: Existing intent
    S-->>C: Same operation OP-731
    S->>P: Query clientReference R
    P-->>S: Found P-1001
    S->>J: Link provider ID, mark SUCCEEDED
```

This works **ideally when the provider supports lookup with sufficient consistency**. If queries lag, immediate "not found" is not proof of non-creation. If a provider **lacks both idempotency and reliable lookups**, limit self-recovery promises and maintain a **manual workflow**.

### 10.5. Retries Need Budgets and Backoff

Never let client, gateway, orchestration, and adapter **each retry 3 times** uncoordinatedly. One request could become \(3^4 = 81\) attempts at the provider through layered multiplication. Designate a **retry-owning layer**, total retry budgets, exponential backoff/jitter, `Retry-After` compliance, and deadline bounds.

On `429`, follow quota policies. On `503`, evaluate transient rules/circuit breakers. For writes in `UNKNOWN_OUTCOME`, prioritize **reconciliation** over ungrounded retries.

### 10.6. Avoid Duplicating Downstream Side Effects

One shipment may trigger **label printing, billing deductions, emails, and pickup scheduling**. Idempotency only on the operations table while a worker still calls the provider and prints labels twice fails to protect the whole workflow.

Enforce **dedup/idempotency at every boundary** with side effects, using reliable event IDs/operation IDs and unique constraints/state machines where suitable. Still, never claim "system-wide exactly-once" if an external provider can still execute undetectable duplicates.

## 11. Cross-System Data: Eventual Consistency, Outbox, and Reconciliation

### 11.1. No Automatic ACID Transactions Across All Providers

A local database transaction can guarantee **operation intent and outbox event** commit together, yet normally cannot wrap:

```text
BEGIN TRANSACTION
  insert internal shipment
  charge provider C
  create label at provider B
  commit across every vendor
END TRANSACTION
```

into a single ACID transaction. External providers have independent state, deadlines, retries, and failure domains. **Do not design logic as if distributed commits exist** unless a protocol genuinely supports and operates them reliably.

### 11.2. What Does the Transactional Outbox Guarantee?

Within one DB transaction, the system can execute:

```sql
BEGIN;

INSERT INTO shipment_operations
  (operation_id, tenant_id, client_reference, status)
VALUES
  (:operation_id, :tenant_id, :client_reference, 'PENDING');

INSERT INTO outbox_events
  (event_id, event_type, operation_id, payload)
VALUES
  (:event_id, 'SHIPMENT_CREATE_REQUESTED', :operation_id, :payload);

COMMIT;
```

After commit, a worker/outbox publisher forwards the message to a queue. The outbox pattern **prevents losing the intent to emit an event if the process crashes right after committing primary data**, assuming publisher/retention/retries are implemented properly.

However:

- Publishers may redeliver, so consumers need dedup/idempotency.
- Outbox does not automatically verify external provider shipment creation.
- Out-of-order events require version/sequence/state-machine guards.
- If consumers stay down too long, backlogs/retention can become incidents.

### 11.3. Sagas/Compensation Are Not Absolute Rollbacks

Ordering and shipping might follow:

```mermaid
flowchart LR
    A["Reserve inventory"] --> B["Create payment authorization"]
    B --> C["Create shipment"]
    C --> D["Confirm order"]
    C -->|"Business failure"| E["Compensate where allowed"]
    E --> F["Release reservation / void authorization"]
    F --> G["Reconcile remaining side effects"]
```

If shipment creation fails, the system **may** need to void the authorization and release inventory. Yet compensation commands can also time out or be unsupported by providers, and **cannot erase history of what occurred**. Track compensation outcomes instead of treating "compensation sent" as "compensation succeeded."

### 11.4. Reconciliation Is an Official Business Workflow

Especially when providers lack strong idempotency, reconciliation should define:

1. **Scope of operations requiring resolution:** `UNKNOWN_OUTCOME`, overdue pending items, conflicting events.
2. **Reliable lookup keys:** provider, account, region, client reference, time window, internal operation.
3. **Verification sources:** provider lookups, settlement/reconciliation files, verified webhooks, or provider support.
4. **Resolution rules:** single match → link; not found → not necessarily uncreated if indexing lags; multiple matches → incident/duplicate handling.
5. **Owner and SLA deadline:** ambiguous cases must never sit indefinitely with no accountable owner.
6. **Audit evidence:** who confirmed, when, based on which source, and any compensating actions taken.

When closing an unknown outcome, distinguish **verified "not created"** from **"lookup window expired."** The latter is never safe proof for re-sending.

### 11.5. Consumer-Facing Consistency

If the Public API returns `202` and the client runs GET immediately:

```json
{
  "operationId": "OP-731",
  "status": "PENDING",
  "shipmentId": null
}
```

that can be completely valid. Yet once `SUCCEEDED` with `shipmentId` is returned, specify **when the resource becomes GET-able**, avoiding undocumented "succeeded yet `404`" surprises.

Design **read-your-writes on the operation store** and control replica/cache reads: right after returning `202`, `GET /operations/OP-731` should not return `404` due to read-replica lag if the contract promises immediate visibility.

## 12. Webhooks, Polling, and Provider State Synchronization

### 12.1. Combining Mechanisms May Be Mandatory

| Provider | Primary Update Source | Backup Source | Risks |
| --- | --- | --- | --- |
| A | Webhook | Periodic current-state query when needed | Duplicate or lost webhooks |
| B | Quota-bound polling | Reconciliation reports/batch queries | Stale state, quota exhaustion |
| C | Webhook | Query by reference | Out-of-order webhooks, time-limited queries |

Do not force consumers to know Carriers A/B/C just to decide polling intervals if the platform promises a **unified status API**; when actual freshness varies, include **`asOf`/source/availability** and document limits.

### 12.2. Inbound Webhooks Have Two Trust Tiers

A webhook from Carrier A:

```http
POST /integrations/carrier-a/events HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Event-Id: evt-091
X-Event-Timestamp: 1795766400
X-Signature: v1=<signature>

{
  "eventId": "evt-091",
  "shipmentReference": "A-1001",
  "eventType": "shipment.delivered"
}
```

Before processing:

- Verify the signature against the **exact signing input/raw bytes and trusted key** for that provider.
- Check timestamp/replay windows if the signing contract provides freshness protection.
- Deduplicate logical events (event ID) **atomically with sufficient retention** covering retries.
- Verify the authenticated sender **is authorized** to update shipments within that account/tenant mapping.
- Apply business state machine/version checks so stale events never overwrite newer states.
- Return a success ACK only after **durable receipt per contract**; long processing can run in a worker.

**A valid signature does not guarantee an event is fresh, ordered, or authorized for arbitrary shipments.** If a carrier does not offer signatures, use an authentication mechanism fitting your trust boundaries and security policy—never rely solely on IP allowlists as absolute proof.

### 12.3. Polling Must Be Centrally Coordinated, Not Left to Every Client

When offering `GET /v1/shipments/{id}`, coordinate refreshes based on:

- Provider/account quota.
- Shipment lifecycle stage (newly created, in transit, terminal).
- Elapsed time since last update.
- Anomalies requiring reconciliation.
- Priority and freshness commitments per contract.
- Retry/backoff on provider `429`/`503`.

A `DELIVERED` shipment need not be polled as aggressively as a `CREATION_PENDING` one, yet watch for **corrections** or charge adjustments. Never treat terminal states as unconditionally immutable if contracts allow post-delivery adjustments.

### 12.4. Freshness Must Reflect Observed Source Time, Not Cache Timestamp

Example:

```json
{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "tracking": {
    "availability": "STALE",
    "lastKnownLocation": "Sorting Hub",
    "asOf": "2026-11-27T07:00:00Z"
  }
}
```

If the adapter copies this status into Redis at 09:00, **`asOf` stays 07:00**, never bumped to 09:00. Likewise, HTTP `Age: 0` does not mean the provider was just queried.

### 12.5. Conflicting Events and Polls: Verify Before Overwriting

Suppose a webhook from A reports `DELIVERED` at 09:10, yet a poll hitting A's replica returns `IN_TRANSIT` at 09:11. Never blindly obey "the poll arrived later so it's right." Compare:

1. Provider-specified event time and version.
2. Whether the polling endpoint reads authoritative state or an eventual replica.
3. Possibility of a genuine correction event.
4. Valid canonical transitions.
5. When proof is lacking, retain the verified state or move to **RECONCILING**.

**The source received last is not automatically the truest source.**

## 13. When a Provider Lacks a Capability

### 13.1. Three Responses: Reject, Valid Simulation, or Declared Partial Support

Suppose a consumer requests cancelling a shipment already in `IN_TRANSIT`. Carrier C forbids cancelling after pickup.

**Explicit rejection:**

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/operation-not-supported-in-state",
  "title": "Cancellation unavailable",
  "status": 409,
  "code": "CANCEL_NOT_SUPPORTED_IN_STATE",
  "shipmentId": "SHP-9027"
}
```

This is a `409` example for state conflict. If an operation **does not exist at all** for the chosen service, use an appropriate error type per contract; do not force every "unsupported" case onto one HTTP code.

**Valid simulation:** If a provider lacks an endpoint to update "delivery notes," yet the platform is allowed to store notes in its own domain and display them **purely inside the platform**, limited capability support works **if consumers understand it is not forwarded to the carrier**.

**Partial support:** If a provider accepts cancellation only prior to pickup, expose state-dependent capabilities instead of promising "cancellable anytime."

### 13.2. Not Every Operation Can Be Simulated

Some capabilities cannot be synthesized by an adapter:

- Cancelling a shipment locked by the provider.
- Confirming proof of delivery before the provider has data.
- Guaranteeing real-time webhooks when the provider updates in multi-hour batches.
- Guaranteeing final pricing when the provider only returns estimates.
- Guaranteeing exactly-once creation when the provider lacks idempotency or reliable lookups.

**Adapters translate protocols and semantics within the bounds of evidence; they cannot conjure non-existent capabilities.**

### 13.3. Capability Discovery Must Account for Changes Over Time

If the public API offers:

```http
GET /v1/carriers/CARRIER-C/capabilities?serviceCode=EXPRESS HTTP/1.1
Authorization: Bearer <access-token>
```

the response might state:

```json
{
  "carrierId": "CARRIER-C",
  "serviceCode": "EXPRESS",
  "cancel": {
    "supported": true,
    "allowedWhen": ["CREATED"]
  },
  "create": {
    "mode": "ASYNCHRONOUS",
    "estimatedProcessingSeconds": null
  },
  "capabilitiesVersion": "2026-11-27"
}
```

This is merely a **capability hint at verification time**; it does not guarantee a specific shipment will still be cancellable when the command runs. Permissions and states must be **re-verified at execution time**. `estimatedProcessingSeconds=null` must never be interpreted as "instant processing."

### 13.4. Fail-Fast or Queue?

When a provider is temporarily overloaded yet supports the operation, returning **accepted/pending** works if durably persisted per contract and processing can catch up. When a provider **lacks the capability**, queuing jobs indefinitely does not invent the feature. **Reject clearly or route to an approved workflow.**

## 14. Batches and Partial Success Across Providers

### 14.1. Batches Are Not Necessarily All-or-Nothing

Carrier B caps batches at 50 items; Carrier C accepts batches and returns per-item outcomes. If the public API accepts 100 shipments, you cannot pretend an atomic transaction spans both carriers.

Sample request:

```http
POST /v1/shipment-batches HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: batch-order-5831
Content-Type: application/json

{
  "items": [
    {"clientItemId":"A1","carrierId":"CARRIER-B","orderId":"ORD-5831"},
    {"clientItemId":"A2","carrierId":"CARRIER-C","orderId":"ORD-5832"}
  ]
}
```

One design returns `202` with a **batch operation ID** and processes items individually. Once outcomes emerge:

```json
{
  "batchId": "BAT-731",
  "status": "PARTIALLY_COMPLETED",
  "items": [
    {
      "clientItemId": "A1",
      "status": "SUCCEEDED",
      "shipmentId": "SHP-9027"
    },
    {
      "clientItemId": "A2",
      "status": "RECONCILING",
      "error": {
        "code": "PROVIDER_OUTCOME_UNKNOWN"
      }
    }
  ]
}
```

Status names belong to the batch contract, not HTTP codes. **HTTP `207 Multi-Status` is not an automatic fit for every JSON batch**; if chosen, verify semantics/media types and consumer support. `202` plus explicit operation results is usually easier to govern for async batches.

### 14.2. Each Item Needs an Identifier for Safe Retries

If item A1 succeeded while A2 is unclear, clients **must not retry the entire batch with a new key**, risking duplicating A1. Define:

- Batch idempotency scope by tenant + key.
- Item-level dedup/`clientItemId`.
- Terminal vs. unknown/pending per-item states.
- Whether retrying only failed items is permitted.
- Rules when one batch item targets an unauthorized tenant.
- Retention window for querying batch results.

An item in `RECONCILING` is not `FAILED` and must not be recreated by the client.

### 14.3. Batch Support Does Not Mean Infinite Throughput

If Carrier B caps batches at 50 items yet meters quota **per item** rather than per request, packing 50 items does not necessarily save quota. If metered per request, batching helps at the cost of **higher per-batch latency and blast radius**. Optimize only after knowing **how the provider meters limits and guarantees per-item outcomes**.

## 15. Failover to Another Provider: Only When Business Rules Permit

### 15.1. Failover Is Not the Same as Retrying the Same Provider

When Provider A fails, switching a shipment to C affects:

- Pricing, delivery times, service regions.
- Delivery capabilities (COD, cold chain, parcel dimensions).
- Contractual obligations to sellers or recipients.
- Tracking numbers and tracking links.
- Potential already-created state at A whose response was lost.
- Previously emitted webhooks or generated labels.

**Never auto-switch to Provider B just because A timed out.** Timeouts can happen after A created the shipment; immediate failover creates two shipments across two carriers.

### 15.2. Safer Failover Workflow

1. Verify the request **permits carrier switching** with user/order consent.
2. Check **equivalent capabilities**: region, service level, COD, constraints, rates.
3. Confirm Provider A **did not create it**, or apply verified cancel/compensation procedures.
4. Record the **decision/selection version**, failover reason, and approver/source.
5. Create a new operation on Provider B with proper idempotency/tracing.
6. Update consumers with an explicit state transition—never swap carriers silently if contracts forbid it.

If A's outcome cannot be determined, **pause switching and reconcile** instead of creating at another provider merely to preserve latency.

### 15.3. Multi-Provider Routing Needs Testable Policies

A routing policy might evaluate:

```text
eligibility = serviceRegion + packageType + merchantContract + auth
capability  = COD / cancel / pickupWindow / proofOfDelivery
health      = dependency error rate + circuit breaker + backlog
cost        = contractual price + expected retries
preference  = merchant-selected carrier + consent
```

These dimensions do not imply a single flat scoring formula; **hard constraints** (permissions, contracts, prohibited cargo) must be filtered before optimizing cost/latency.

### 15.4. When Is There No Fallback?

A mature design recognizes when **no other provider qualifies**. Then the API must report `UNAVAILABLE`/unsupported per contract with next steps, rather than picking an invalid service and shipping anyway to "protect success rates."

## 16. Security and Privacy Across Multiple Trust Domains

### 16.1. Two Authentication Hops Do Not Share One Permission Model

Flow:

```text
Seller (OAuth token)
   -> Public Shipping API (tenant + object-level authorization)
   -> Provider adapter (provider account + scopes)
   -> Carrier B (mTLS / SOAP signature)
```

The platform authenticates the seller and checks order/shipment permissions. The adapter authenticates **with Carrier B** using platform-managed accounts/credentials. **Never forward the seller's bearer token straight to a provider** unless the provider has an explicit delegated-authorization contract and is trusted to receive it.

Conversely, a provider authenticating the adapter via an API key **does not prove** the seller has permission to access another tenant's orders. These are two independent authorization boundaries.

### 16.2. Boundary Control Matrix

| Boundary | Risks | Required Controls |
| --- | --- | --- |
| Client → Public API | Invalid token, forged tenant, tampering with others' orders | Authn, object/field-level authz, input validation |
| Public API → Adapter | Passing wrong principal/tenant context | Trusted internal identity, explicit scope, reject external forwarded headers |
| Adapter → Provider | Credential leak, selecting wrong provider account | Secret manager, per-provider mTLS/OAuth/keys, account isolation |
| Provider → Webhook receiver | Spoofed signatures, replays, wrong account events | Signature/source verification, replay/dedup, business auth |
| Queue/outbox → Worker | Forged tenant context, queue poisoning | Internal auth, schema validation, operation-to-tenant lookup |
| Logs/traces → Observability | PII/secret leaks | Redaction, RBAC, retention, controlled sampling |
| Cache → Consumer | Cross-tenant leakage, stale permissions | Scoped keys, auth on read, no-store when sensitive |

**Never infer end-to-end permission correctness from a single HTTP status.** Test every boundary, including cache hits and duplicate webhooks.

### 16.3. Account/Tenant Credentials Must Never Mix

Providers may grant one platform-wide account or separate accounts per merchant. When building requests, the adapter selects accounts via a **trusted internal mapping**:

```text
verifiedTenantId
  -> merchant/providerAccount mapping (authorized)
  -> selectedProviderCredential
  -> provider-specific request
```

Never let clients send:

```json
{
  "providerAccountId": "ACCOUNT-OTHER-TENANT"
}
```

and use it directly to select credentials. If that field is allowed in the Public API, validate ownership against the tenant/domain mapping.

### 16.4. Minimize Data Sent to Providers

Carriers may need names, phone numbers, addresses, and item details. Integration teams should:

- Send **only fields genuinely required for the selected service**.
- Protect transit with TLS/mTLS per contract, without assuming HTTPS secures storage/logs.
- Know data residency/retention regions and subcontractor sharing terms.
- Avoid putting tokens, surplus payment info, or internal data into payloads.
- Maintain deletion/correction policies matching laws, contracts, and provider capabilities.
- Redact/strip PII from errors, traces, audit exports, and DLQs where unnecessary.

When a provider rejects an invalid address, public error payloads should reveal **the permitted field path and error code**, without echoing full recipient address records.

### 16.5. SSRF and User-Controlled Provider Endpoints

If the API lets customers configure arbitrary webhook URLs or provider endpoints, the server can be tricked into calling internal networks or metadata services. Enforce **anti-SSRF policies**: auth/permissions to configure, allowlists/destination controls where fitting, safe redirect/DNS resolution handling, connection-time checks, and egress isolation.

A seller-submitted URL **is never automatically an official provider**. Provider registries/adapters must rely on verified configurations, never letting requests steer bearer credentials to arbitrary servers.

### 16.6. HTTP Caching and Signed URLs

Shipment responses may contain addresses and signed tracking URLs. Evaluate:

- May shared proxies/CDNs cache it?
- Are tenant/principal/role/field projections factored in?
- What happens when URLs expire, get revoked, or are reshared?
- Can a CDN cache hit bypass authentication or signature expiry?
- Does data retention encompass caches/traces/backups?

A conservative setting for private responses:

```http
Cache-Control: private, no-store
```

Exact policies depend on data classification and contracts. `private` does not enforce authorization itself; `no-store` does not purge previously stored copies.

## 17. Provider Contract Versioning and Keeping the Public API Stable

### 17.1. Providers Can Upgrade APIs Before You Upgrade Clients

Suppose Carrier B releases SOAP v3:

- Renames `E17` to `E190`.
- Adds a new delivery status.
- Requires a warehouse zone code in requests.
- Changes signing algorithms and certificate lifetimes.
- Cuts batch limits from 50 down to 20 items.
- Changes permitted polling frequency.

This is a breaking change **between provider and adapter**, even if Public API `/v1` stays intact. Integration teams must distinguish:

1. **Provider contract version** implemented by the adapter.
2. **Internal canonical model version** if altered.
3. **Public API contract version** still supported for consumers.

Do not mechanically bump the public version just because a provider bumped theirs; conversely, do not keep the same public version if public behavior actually broke.

### 17.2. Adapters as Compatibility Buffers, Not Risk-Hiding Layers

If Carrier B changes `E17` to `E190` while both mean "address unserviceable," the adapter can map both to `ADDRESS_NOT_SERVICEABLE`, keeping the Public API stable.

If Carrier B **discontinues cancellation**, the adapter cannot fake `cancel` success. It must:

- Confirm the capability change.
- Assess affected consumer workflows.
- Update capability discovery/contracts where required.
- Provide migration paths/alternatives and notices.
- Disable/restrict the operation by state/provider without fabricating results.

### 17.3. Expand Then Cut Over

```mermaid
flowchart LR
    A["Provider announces change"] --> B["Diff capabilities + schema + behavior"]
    B --> C["Adapter vNext in sandbox"]
    C --> D["Contract + integration tests"]
    D --> E["Shadow/opt-in canary with safe traffic"]
    E --> F["Migrate provider account/region cohorts"]
    F --> G["Retire old adapter when safe"]
```

Some providers share a single endpoint across v2/v3 with a hard cutover date. Even then, ensure **pre-testing, feature flags/bounded rollbacks, and recovery plans**. Never assume rolling back a binary undoes emitted events or shipments already created on the new provider version.

### 17.4. Role of Provider-Side Contract Tests

Tests should verify:

- Proper SOAP/XML or REST/JSON request formatting per version.
- Authentication, mTLS, signatures, and key rotation.
- How the provider signals **true** completion vs. accepted/pending.
- Status/error, subtype, and version mappings.
- Retry-After, quotas, pagination, and batch partial outcomes.
- Webhook signatures/raw bodies/timestamps/replays.
- Behavior during timeouts, malformed responses, or newly appearing fields.

**Provider sandboxes rarely match production** in quotas, latency, duplicate behaviors, or eventual consistency. Pair contract tests with canaries/telemetry and confirmed docs rather than treating sandbox PASS as proof of all failure modes.

### 17.5. Do Not Break Consumers When Only Swapping Adapters

For example, moving Carrier B from REST v2 to SOAP v3 can still preserve the Public API:

```http
POST /v1/shipments
GET  /v1/operations/{operationId}
GET  /v1/shipments/{shipmentId}
```

Yet verify **statuses, bodies, idempotency, latency/timeouts, retries, quotas, and authorization** remain intact. A public field staying `string` while changing from **confirmed tracking code** to **pending job ID** is a **semantic** break even though JSON Schema didn't change.

### 17.6. Compatibility Matrix Must Cover Both Sides

| Test Pairing | Why It Is Needed |
| --- | --- |
| Old client + new Public API | Protects backward compatibility |
| New client + old Public API | Can happen during staggered rollouts |
| Old adapter + still-supported provider API | Baseline |
| New adapter + new provider API | Target |
| New webhook sender + our receiver | Ensures zero dropped events |
| Canary Public API + old worker | Tests mixed deployment/queue schemas |
| New worker + old operation records | Verifies migrations and replays |

Not every combination must be supported, yet **combinations that can occur** during rollouts require tests or routing policies that reliably block incompatible pairs.

## 18. Performance, Caching, and Total Integration Cost

### 18.1. Caching Saves Quota While Preserving Business Freshness

For Carrier B limited to polling every two minutes, the API can cache status:

```json
{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "statusSource": "CARRIER_POLL",
  "statusObservedAt": "2026-11-27T08:58:00Z",
  "freshness": "STALE"
}
```

However, never mark `freshness="FRESH"` just because **Redis was recently repopulated**. Fresh/stale thresholds must match **business requirements**, source observation time, and provider update frequency.

### 18.2. How Many Dimensions Does a Cache Key Have?

Example:

```text
shipment-tracking:
  tenant=<verifiedTenant>
  shipment=<internalShipmentId>
  provider=<providerId>
  representation=<schemaVersion>
```

This is a **key design template**—never emit real tenant names/IDs as metric labels. When responses depend on principal/role, re-run **authorization on cache hits** or skip shared caching. Never key a shared cache solely by provider tracking code if accounts can collide.

### 18.3. Never Use Cached Data for Irreversible Decisions

Showing ETA or last known location tolerates bounded staleness. However:

- Final fee calculation may need billing/currency/rounding reconciliation.
- Confirming cancellation success requires provider proof.
- Re-creating after timeout requires reliable lookup results.
- Granting view rights requires current tenant/resource assignment.

**A fast cache hit is never proof that the authoritative source verified business preconditions.**

### 18.4. Total Cost Differs from Single-Request Latency

Integration costs include:

| Cost | Signal |
| --- | --- |
| Provider API calls | Calls/operation, polling, retries |
| Integration infrastructure | Queues, workers, connection pools, Redis |
| Storage and audit | Operations/outbox, webhook inbox, retention |
| Egress/logs/tracing | Payload sizes, traces, log events |
| Manual intervention | Operations needing reconciliation/exception handling |
| Business errors | Duplicate shipments, fee adjustments, refunds |

A "retry to boost success rates" approach can **multiply costs and generate duplicates**. Optimize total cost per **accurately completed intent**, not just HTTP `202` latency.

## 19. Observability by Provider, Operation, and Cause

### 19.1. Separate Three Denominators

| Level | Unit | Question |
| --- | --- | --- |
| Public HTTP attempt | Consumer request | How many 2xx/4xx/5xx did `POST /shipments` return? |
| Logical operation | Durably persisted intent | How many create/cancel requests are pending, completed, or uncertain? |
| Provider attempt | Outbound call to partner | How many hit quotas, timeouts, SOAP Faults, or HTTP errors? |

**One logical operation can have multiple HTTP attempts and multiple provider attempts.** Never sum all three into a single "failed shipments count." Track business outcomes to know how many shipments were actually created, duplicated, or left unverified.

### 19.2. Telemetry Sample

```json
{
  "event": "provider.operation.attempt.completed",
  "timestamp": "2026-11-27T09:05:00Z",
  "operationType": "CREATE_SHIPMENT",
  "provider": "CARRIER-C",
  "adapterVersion": "adapter-c-v3",
  "resultClass": "TRANSPORT_TIMEOUT",
  "outcomeCertainty": "UNKNOWN_OUTCOME",
  "elapsedMs": 4510,
  "retryDecision": "RECONCILE_FIRST",
  "traceId": "3ab4c8e1a0d94e6aab9a448a5e33e991"
}
```

This is an **illustrative internal logging event**. Use route templates, provider aliases, and error families as **bounded-cardinality metric labels**; keep operation IDs, resource IDs, and sensitive keys inside access-controlled logs/traces as needed.

### 19.3. SLIs That Actually Reflect Integration Health

| SLI/metric | Why It Matters |
| --- | --- |
| End-to-end operation completion latency | Measures accepted to terminal, not just HTTP ingress time |
| Confirmed operation success ratio | Share of intents completed accurately |
| Unknown outcome count + max age | Unreconciled work backlog |
| Provider rate-limit ratio | Quota pressure and traffic-shaping needs |
| Provider timeout/error rate | Upstream vs. adapter degradation |
| Duplicate side-effect count | Catches double billing/double creation bugs |
| Webhook/poll lag | How stale observed statuses are |
| Status mapping mismatch count | Unexpected provider code/schema changes |
| Backlog age by provider | Whether queues can clear within SLA |
| Cross-tenant authorization violations | Privacy protection |
| Reconciliation success/time | Speed resolving ambiguous outcomes |

An API returning **100% `202 Accepted`** while workers sit stalled for hours is failing operationally if contracts require timely completion.

### 19.4. Group by Provider Without Exposing User Identities

Keep metric labels bounded:

```text
provider_class = "carrier_a" | "carrier_b" | "carrier_c"
operation = "create" | "cancel" | "query"
result_class = "success" | "timeout" | "rate_limited" | "contract_error"
region = "vn-south" | "vn-north"
```

If the system manages thousands of provider accounts, **never put provider account IDs on every metric label**. Investigate specific accounts via access-controlled logs/traces keyed by protected internal IDs.

### 19.5. Alerts Must Point to Actionable Runbooks

Examples:

- `PROVIDER_CONTRACT_MISMATCH` spikes after provider release → inspect mapping/adapter contract tests, engage integration owner.
- Provider B quota nearing exhaustion → inspect poll schedule and fairness; stop aggressive 429 retries.
- Unknown outcomes pass deadline → query provider/references, open reconciliation ticket.
- Invalid webhook signatures spike → check secret rotation and signing inputs; never disable verification.
- Cross-tenant response from cache → trigger security containment and incident workflow immediately; do not wait for TTL expiry.

**Never declare root cause from one status code.** A `503` may stem from the provider, adapter, queue, or circuit breaker policy; confirm with traces, logs, and dependency metrics.

## 20. Contract Testing Across Adapters and Failure Conditions

### 20.1. One Sandbox "Create Succeeded" Does Not Protect an Integration

A test calling Carrier A with a valid payload and receiving a tracking ID only proves the **happy path**. Protecting multi-system boundaries requires testing:

1. **Protocol syntax:** REST/JSON, SOAP/XML, headers, media types, signatures.
2. **Data semantics:** units, precision, timezones, nullability, statuses/subcodes.
3. **Limits:** quotas, concurrency, batch sizes, payload sizes, timeouts.
4. **State lifecycle:** accepted, pending, succeeded, failed, cancelled, and unknown.
5. **Security:** credentials, tenant mapping, field permissions, webhook authenticity.
6. **Reliability:** retries, duplicate deliveries, post-commit lost responses, reconciliation.
7. **Compatibility:** new provider contracts, older consumers, mixed adapter versions.
8. **Operations:** correlation, quotas, backlogs, alerts, error taxonomies.

### 20.2. Test Layering

| Layer | Appropriate Tests | What It Does Not Automatically Prove |
| --- | --- | --- |
| Mapping unit tests | Field/unit/status/error-code conversion, validation | Whether the real provider obeys its protocol |
| Adapter/provider contract tests | SOAP/REST format, auth, request/response fixtures | Production load/retry/sandbox parity |
| Orchestration integration | Durable intents, outboxes, queues, state machines, idempotency | Unannounced provider quirks |
| Consumer-driven contract | Old SDKs parsing Public API, code/error compatibility | Undeclared domain invariants |
| Failure injection | Pre/post-commit timeouts, crashes, out-of-order events | Every rare network failure |
| Performance/load | Quotas, concurrency, queue saturation, bulkheads | Pricing/permission correctness unless asserted |
| Security/privacy tests | Cross-tenant isolation, secrets, webhook replays, cache isolation | Unmodeled security threats |
| Canary/operations | Behavior on live permitted accounts/regions | Rare edge-case consumers and outages |

### 20.3. 60-Case Test Matrix

The matrix below assigns stable IDs for converting into automated tests. **Expected outcomes must bind to each provider's contract and published Public API**, rather than copying assertions blindly.

| ID | Category / Scenario | What to Prove | Level |
| --- | --- | --- | --- |
| `XS-01` | A creates shipment and returns provider ID immediately | Maps to right result/domain state without confusing with operation ID | P0 |
| `XS-02` | B accepts job only, shipment not created yet | No fake `CREATED` or `201` | P0 |
| `XS-03` | C times out after receiving body | Outcome `UNKNOWN`/reconciliation, no new intent | P0 |
| `XS-04` | Provider initially lacks reference code | `providerReference` absent/`null` per semantics | P1 |
| `XS-05` | Colliding provider references across two accounts | Mapping never cross-links shipments | P0 |
| `XS-06` | Provider returns ID with leading zeros | Not cast to number altering ID | P1 |
| `XS-07` | Weight kg → grams | Correct unit, precision, and rounding policy | P1 |
| `XS-08` | Money minor units vs. decimal | Preserves unit, currency, rounding | P0 |
| `XS-09` | Date-only ETA | Never fabricates exact timestamp | P1 |
| `XS-10` | Provider omits clear timezone | Never assumes UTC without proof | P1 |
| `XS-11` | Recipient name exceeds B's length limit | Validated/handled properly, no silent truncation | P1 |
| `XS-12` | Provider address requires district code | Never fabricates district ID or misdelivers | P0 |
| `XS-13` | B status `8` + subtype delivered | Maps to `DELIVERED` once verified | P1 |
| `XS-14` | B status `8` + subtype exception | Never maps to `DELIVERED` | P0 |
| `XS-15` | Event C `IN_TRANSIT` arrives after `DELIVERED` | State does not regress unlawfully | P0 |
| `XS-16` | Valid provider correction event | Controlled verification/correction workflow exists | P1 |
| `XS-17` | Source timeout on status GET | Never turns "unknown" into `CANCELLED` or `NOT_FOUND` | P0 |
| `XS-18` | B code `E17` + `NO_ROUTE` | Canonical `ADDRESS_NOT_SERVICEABLE` | P1 |
| `XS-19` | B code `E17` + `BAD_FORMAT` | Canonical `INVALID_ADDRESS` | P1 |
| `XS-20` | C HTTP 200 with body `success=false` | Never reports create/cancel succeeded | P0 |
| `XS-21` | Provider returns unknown error code | Never auto-maps to success; flags contract drift | P0 |
| `XS-22` | Provider returns malformed XML/JSON | Raises adapter/contract error, records no fake shipment | P1 |
| `XS-23` | Provider B returns `429` | Backoff, quota budget, no retry storm | P1 |
| `XS-24` | C concurrency max 8 | Adapter honors per-account cap | P1 |
| `XS-25` | One tenant dominates B traffic | Fairness prevents starving other tenants per policy | P1 |
| `XS-26` | 1,200 pending shipments needing polls | Poll schedule stays within quota and committed freshness | P1 |
| `XS-27` | Queue backlog hits admission limit | Proper backpressure, no fake `202` | P0 |
| `XS-28` | Worker B crashes after durable accept | Operation persists and recovers | P0 |
| `XS-29` | Outbox event delivered twice | Worker avoids duplicate side effects | P0 |
| `XS-30` | Idempotency key repeated with identical body | Same logical operation, no duplicate shipment | P0 |
| `XS-31` | Idempotency key reused with different body | Conflict per contract; never reuses wrong intent | P0 |
| `XS-32` | Two concurrent POSTs with identical key | Atomic dedup in operation store | P0 |
| `XS-33` | C commits then loses response | Lookup/reconcile before retrying new send | P0 |
| `XS-34` | C reference lookup returns empty due to lag | Never concludes definitively uncreated | P0 |
| `XS-35` | C lookup window expires | Routes to exception/manual review with owner | P0 |
| `XS-36` | Gateway times out before server response | Never claims DB/provider didn't commit | P0 |
| `XS-37` | Client cancels connection mid-provider call | State preserved for reconciliation | P0 |
| `XS-38` | C circuit breaker opens | Does not starve A/B shared capacity beyond limits | P1 |
| `XS-39` | C half-open probe | Does not create unintended shipments | P0 |
| `XS-40` | B does not support cancel in current state | Clear capability error, never reports `CANCELLED` | P0 |
| `XS-41` | B async cancel, accepted only | `CANCEL_REQUESTED`, not yet `CANCELLED` | P0 |
| `XS-42` | Two cancel commands on same shipment | State/idempotency per contract, no reckless resends | P1 |
| `XS-43` | Provider A outage, failover requested | Switches only when service/consent/capabilities match | P0 |
| `XS-44` | Provider A outcome unknown, considering C | Never creates two shipments across two carriers | P0 |
| `XS-45` | Provider B batch 50 while client sends 100 | Splits or rejects per contract without dropping items | P1 |
| `XS-46` | Batch has one failed item and one unknown | Accurate per-item partial result | P0 |
| `XS-47` | Retry batch with new key | Does not re-create succeeded items outside policy | P0 |
| `XS-48` | Forged webhook signature | Rejected, no resource updates | P0 |
| `XS-49` | Webhook replay with same event ID | Side effect not executed twice | P0 |
| `XS-50` | Valid signature but wrong provider account | Never updates another tenant/account's shipment | P0 |
| `XS-51` | Tenant B caller requests tenant A's credential | Blocked; never calls provider with account A | P0 |
| `XS-52` | Carrier API key appears in error/log | Redaction/secret handling enforced | P0 |
| `XS-53` | Shipment with PII cached at edge | Never leaks to another principal | P0 |
| `XS-54` | GET status hits stale cache | `asOf` never falsely refreshed | P1 |
| `XS-55` | Provider B upgrades status/error contract | Contract tests catch unmapped/changed semantics | P1 |
| `XS-56` | New adapter and old worker run together | Queue/job schemas compatible or routing blocks mismatch | P1 |
| `XS-57` | Provider introduces new signing algorithm | Key rotation/version migration works; verification never disabled | P0 |
| `XS-58` | HTTP `202` before operation store commits | Test blocks premature accepted response | P0 |
| `XS-59` | All HTTP 202s succeed while workers fail | Observability surfaces workflow failures regardless of HTTP status | P0 |
| `XS-60` | 503s drop after recovery yet unknown outcomes remain | Incident stays open until reconciled/owned | P0 |

### 20.4. Oracles Beyond HTTP Status Codes

For a test like `XS-33`, assert:

```text
HTTP attempts:          may be > 1
Logical operation IDs:  1 within idempotency scope
Provider creations:     1 once verified
Billing side effects:   no duplicates outside contract
Operation state:        SUCCEEDED or RECONCILING per evidence
```

Never accept a test that asserts only `HTTP 200`/`202` when it must prove **no duplicates, no lost data, and no improper permissions**.

### 20.5. Boundary Testing in Gherkin

```gherkin
Feature: Integrate carriers with divergent contracts without corrupting Public API

  Scenario: Provider B only queues shipment creation
    Given provider B returns a job reference without a tracking code yet
    And Public API commits to an asynchronous shipment creation flow
    When consumer submits a valid POST /v1/shipments
    Then API returns 202 only after the operation is durably persisted
    And does not fabricate a fake provider tracking ID
    And consumer can GET the operation to observe results

  Scenario: Provider C loses response after creating shipment
    Given provider C committed a shipment for clientReference R
    And the connection dropped before the adapter received the response
    When client retries with the same Idempotency-Key K
    Then the system returns the same logical operation
    And the adapter reconciles by reference R before retrying creation
    And does not create a second shipment due to timeout alone

  Scenario: B's status code requires inspecting subtype
    Given provider B returns statusCode 8 and subtype EXCEPTION
    When the adapter maps the response
    Then canonical status is EXCEPTION
    And status is not DELIVERED

  Scenario: Caller cannot select another tenant's provider account
    Given tenant A owns provider account PA
    And tenant B has no permission to use account PA
    When tenant B sends a request declaring providerAccountId PA
    Then API does not use credential PA to call the provider
    And no resource belonging to tenant A is modified

  Scenario: Cancellation accepted but not yet finalized
    Given provider B processes cancellations asynchronously
    When the adapter receives the cancel request ACK
    Then the operation records CANCEL_REQUESTED or equivalent state
    And the shipment is not marked CANCELLED until confirmed succeeded

  Scenario: Batch has two items with differing outcomes
    Given a batch contains item A1 created and item A2 with unknown outcome
    When consumer GETs the batch operation
    Then item A1 has status SUCCEEDED
    And item A2 remains RECONCILING
    And consumer is not instructed to retry the entire batch with a new key

  Scenario: Failover blocked while prior provider remains unverified
    Given provider A may have created the shipment before timing out
    And there is no definitive proof A did not create it
    When policy evaluates failing over to provider C
    Then the system does not create a second shipment at C
    And the operation enters reconciliation before any failover
```

These scenarios count as tested only when the runner uses **fixtures, reliable adapter fakes/provider sandboxes, fault injection, and assertions against the operation store/outbox/provider state**. Gherkin text alone does not prove production behavior.

## 21. Case Study: Integrating Carrier B with a 60 Requests/Minute Limit

### 21.1. Integration Requirements

A team needs to onboard Carrier B for 500 sellers:

- Carrier B uses SOAP and creates shipments asynchronously.
- Max 60 requests/min/account with no webhooks; polling only.
- Several status codes rely on both status code and subtype.
- Carrier B lacks official idempotency keys yet supports unique client references **per account per hypothetical docs**.
- Queries by client reference may exhibit replication lag right after creation.
- Security uses mTLS and provider-mandated message signatures.
- Integration must plug into the Public API already used for A **without breaking older SDKs**.

This is a **design exercise context**, not a description of any real carrier's behavior.

### 21.2. Do Not Start with a Synchronous `POST` Calling SOAP

An error-prone design:

```text
HTTP POST /shipments
 -> create SOAP request
 -> wait 20 seconds for provider
 -> if no response: return 500
 -> if provider accepted: return 201 and fake trackingId
```

It suffers from at least four flaws:

1. `201`/tracking ID **does not reflect true creation**.
2. Waiting 20 seconds exhausts workers during traffic peaks.
3. Returning `500` after timeout causes clients to retry while the provider may have accepted.
4. No durable intent exists to reconcile if the process crashes.

### 21.3. Proposed Design

```mermaid
sequenceDiagram
    autonumber
    participant C as ERP consumer
    participant A as Public API
    participant D as Operation DB + Outbox
    participant Q as Queue
    participant W as Carrier B Worker
    participant B as Provider B
    C->>A: POST shipment + Idempotency-Key K
    A->>A: Authenticate, authorize, validate
    A->>D: Transaction: durable intent + outbox
    D-->>A: COMMIT
    A-->>C: 202 + operation OP-731
    D->>Q: Outbox publisher delivers job
    Q->>W: Job OP-731
    W->>W: Provider-specific rate/concurrency guard
    W->>B: Signed SOAP create + reference R
    B-->>W: ACK provider job B-JOB-19
    W->>D: Store provider job ref/state
    W->>B: Poll status according to quota
    B-->>W: Created B-CASE-7281
    W->>D: Mark operation SUCCEEDED + shipment mapping
    C->>A: GET /v1/operations/OP-731
    A->>D: Read authorized operation
    D-->>A: SUCCEEDED + resource
    A-->>C: Final operation representation
```

The public `POST` does not hold an HTTP connection open waiting for the SOAP job to finish. Workers manage **quota budgets** and status polling, while the Public API promises only what the operation store and workflow can genuinely guarantee.

### 21.4. Example Adapter Translation Rules

Design pseudocode:

```text
function createShipmentAtB(operation):
    assert operation.hasVerifiedTenantAndProviderAccount()
    assert operation.hasDurableIntent()

    request = mapCanonicalToSoap(operation.payload)
    validateProviderSpecificConstraints(request)

    rateLimiter.acquire(providerAccount, "create", withinBudget)

    try:
        response = soapClient.sendSignedCreate(
            request,
            clientReference = operation.reference,
            deadline = providerCallDeadline
        )
    catch ErrorWithUncertainSendState:
        operation.markReconciliationRequired()
        return

    if response.isAcceptedJob:
        operation.recordProviderJobReference(response.jobReference)
        operation.markPending()
        return

    if response.isKnownBusinessRejection:
        operation.markFailed(mapKnownBusinessError(response))
        return

    operation.markReconciliationRequired()
```

This is **pseudocode**, not a production-ready SOAP client, transaction, or retry implementation. Real systems must guard atomic state transitions, correlation, and pre/post-send errors that client libraries may or may not distinguish.

### 21.5. What If B Suddenly Returns an Unknown Status Code?

Never automatically map unrecognized codes to `IN_TRANSIT`. A safer policy:

1. Emit `PROVIDER_CONTRACT_MISMATCH` in internal telemetry.
2. Retain the **last verified** canonical status along with its `statusObservedAt`.
3. Flag for refresh/reconciliation when state cannot be determined.
4. Do not execute state transitions with side effects until the mapping is confirmed.
5. Add fixtures/tests and ship an updated adapter version.

If the provider returns unexpected sensitive fields, do not store or echo them simply because "they appeared in the new payload."

### 21.6. Operational Capacity Analysis

Suppose 500 sellers generate 240 shipments/minute during a peak, exceeding B's 60 req/min/account quota **even without polling**. The system needs:

- One or more contractually provisioned accounts; never assume you can spin up extra accounts to bypass quotas.
- Queue/admission limits and agreed **completion time targets**.
- Fairness across sellers, prioritizing reconciliation tasks.
- Batch polling reductions if genuinely supported by the provider, without dropping contracted status updates.
- Alerts on backlog age/unknown outcomes and plans for SLA breaches.
- Never telling consumers a shipment is "created" just because it sits in a queue.

**Case study takeaway:** a unified API keeps consumer experiences consistent through **durable operations and a canonical model**, while SOAP dispatch/polling/quotas live inside adapters/workers. "Consistency" here means consistency of **contract and true state**, not forcing every provider to share identical latency or capabilities.

## 22. Exercise: Integrating Payment Providers with Divergent Contracts

### 22.1. Context

A Payment API serves marketplace apps. Two hypothetical providers:

| Attribute | Provider P | Provider Q |
| --- | --- | --- |
| Create payment | Synchronous, returns transaction ID | Asynchronous, returns job ID |
| Capture | Explicit capture operation | Auto-capture on authorization |
| Refund | Supports idempotency keys | No keys, lookup by merchant reference |
| Currency | Supports VND minor units | Supports decimal amounts with 2 decimal places |
| Statuses | `AUTHORIZED`, `CAPTURED`, `REFUNDED` | `PENDING`, `PAID`, `REVERSING`, `REVERSED` |
| Webhooks | HMAC signed, at-least-once | Callback on completion only, with retries |
| Quota | 300 req/min | 30 req/min/account |
| Refund unknown outcome | Query by transaction ID | Lookup by merchant reference may lag |

Suppose merchants want a Public API with:

```text
POST /v1/payments
GET  /v1/operations/{operationId}
GET  /v1/payments/{paymentId}
POST /v1/payments/{paymentId}/capture
POST /v1/payments/{paymentId}/refunds
```

### 22.2. Questions

1. Should `POST /payments` promise to always return payments already in `CAPTURED` state? Why or why not?
2. Provider Q auto-captures; can `POST /payments/{id}/capture` run for Q? Which capabilities should the Public API expose?
3. How could `12345` VND minor units and `123.45` decimal amounts be confused during conversion?
4. Provider P returns `AUTHORIZED` while Q returns `PAID`; can both be mapped to `PAID`?
5. When Q's refund times out after receiving the request, why is retrying with a new merchant reference dangerous?
6. If Q's reference lookup immediately returns not found, can you confirm no refund occurred?
7. How does a 30 req/min/account quota affect polling and refund reconciliation?
8. Are an operation store and outbox needed for Q? What does `202` promise?
9. Assuming Q's webhooks lack signatures, what appropriate source-verification solutions are needed?
10. If P has an outage, may a payment already `AUTHORIZED` on P be shifted to Q?
11. How will an existing consumer calling `capture` on every payment be impacted once Provider Q is added?
12. If older SDKs don't recognize `REVERSING`, what is needed before sending it over the Public API?
13. If a `PAID` webhook arrives after a `REVERSED` webhook, under what conditions must it be handled?
14. When a provider returns HTTP 200 with body `result=REJECTED`, how should the adapter evaluate it?
15. Design 15 test cases covering capabilities, monetary correctness, auth, retries, unknown outcomes, failover, and event ordering.
16. Propose 5 payment/refund-specific SLIs/alerts beyond HTTP 5xx.
17. Design a reconciliation record for an unknown-outcome refund, including owner, deadline, and references.
18. When is a new version/consumer opt-in required instead of "hiding" Q's differences under P's contract?

### 22.3. Analysis Hints

**Questions 1–2:** P and Q differ in lifecycle. Never promise captured when Q only accepted or P only authorized. Since Q auto-captures, a separate capture call may be **not applicable** or must return a contract-specific verified result; never claim a second capture occurred with no real effect.

**Questions 3–4:** Money requires currency, unit, and rounding rules. `AUTHORIZED` is uncaptured authorization, not `CAPTURED`/`PAID`. Build an expressive public state machine or version/operation-specific semantics.

**Questions 5–8:** Never retry non-idempotent refunds while outcomes are unknown. Lagging lookups do not prove no refund happened. Use durable intents, reconciliation, and quota-aware schedules; `202` only means accepted per contract.

**Questions 9–13:** Verify webhooks via an agreed, trusted mechanism with replay/dedup/business authorization. Shifting a payment that already caused side effects to another provider **is not** a simple retry; voiding/refunding/compensation may be required. Out-of-order events need sequence/state evidence; SDKs must handle new statuses safely.

**Questions 14–18:** Parse business results, not just HTTP statuses. Test matrices need negative/concurrency cases and source-of-truth assertions; payment integrity is a hard gate. When differences change public semantics, version/migrate instead of "forcing a map" in the adapter.

## 23. Error-Prone Designs

| Wrong Approach | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Copy Carrier A's DTO verbatim as the Public API | Every other provider becomes an "exception," locking consumers to A | Canonical domain model with its own contract |
| Collapse all provider statuses into `SUCCESS`/`FAILURE` | Loses pending/unknown states, drives wrong decisions | Explicit state machine and outcome certainty |
| Treat provider `HTTP 200` as business success | Body might say rejected/pending | Parse response per documented semantics |
| Return `201` when provider only accepted | Consumer assumes resource is ready | `202` + durable operation/polling when appropriate |
| Fabricate tracking ID before provider issues one | Breaks lookups and billing | Separate operation ID and provider ID |
| Assume timeout means provider didn't commit | Easy to create duplicates | Outcome unknown, lookup/reconcile |
| Auto-retry POST to non-idempotent provider | Double charges/double shipments | Same intent, provider lookup, exception workflow |
| Let clients pick provider accounts/tokens | Cross-tenant credential misuse | Trusted mapping by verified tenant |
| Truncate names/addresses to fit provider limits | Wrong delivery details | Validation or proper confirmation flow |
| Convert dates into `00:00Z` timestamps | Fabricates precision | Explicit date-only/precision fields |
| Poll every second for "real-time" | Blows quota, raises cost, gets 429s | Rate-aware schedules and `asOf` |
| One connection pool for all carriers | C failing paralyzes A and B | Dedicated bulkheads and capacity budgets |
| Assume queued job means provider created it | `202` misread as completed | Durable accept vs. terminal outcome |
| Skip durable tracking for webhook deduplication | Retries/concurrency reprocess events | Durable inbox + atomic dedup |
| Valid webhook signature means permission on any resource | Can update wrong account/tenant | Business authorization after sender verification |
| Map status only by number, ignoring subtype | `EXCEPTION` turns into `DELIVERED` | Context- and state-machine-aware mapping |
| Fail over immediately when A times out | Both providers create shipments/payments | Reconcile A before switching providers |
| Set `asOf=now` when copying cache | Turns stale data into "fake fresh" | Source observation timestamp |
| Upgrade provider API version without testing | Schemas, auth, quotas, statuses shift | Adapter contract tests + canaries |
| Count HTTP `202` as completed transaction | Workers may fail afterward | Workflow completion metrics |
| Log full SOAP envelopes with PII/secrets | Sensitive data leaks | Redaction, access control, retention |
| Echo XML Faults into public responses | Leaks accounts/hosts/stacks; breaks client parsers | Stable public error codes and internal diagnostics |
| Treat `DELETE` as always-succeeding cancellation | Provider may forbid cancelling | Capability/state-aware contract |
| Equate sandbox PASS with production SLA | Quotas, latencies, data, and concurrency differ | Combine contract, fault, load, and canary tests |

## 24. Design Checklist Before Onboarding a New Provider

### 24.1. Capability and Contract Assessment

1. **Is there a capability matrix** by provider, account, region, service level, and state?
2. **Are operations classified** as supported/conditional/unsupported/unknown?
3. **Are authoritative sources defined** for shipment/payment states, pricing, tracking, permissions, and operations?
4. **Are protocol and semantics verified** for success/accepted/pending/rejected, beyond HTTP status?
5. **Are all limits documented**—quotas, bursts, concurrency, batches, payload sizes, timeouts, retention?
6. **Are unguaranteed behaviors noted explicitly**, instead of assuming idempotency/real-time support?

### 24.2. Contract and Adapter Design

7. Does the Public API have a canonical model, versions, and **provider-agnostic** field definitions?
8. Are provider IDs, internal IDs, operation IDs, business references, and idempotency keys separated?
9. Do units/currencies/precision/timezones/rounding/encodings have verifiable mappings?
10. Are unknown/missing/not-applicable/source-unavailable modeled accurately without fake defaults?
11. Are provider statuses and subcodes mapped to a **semantically accurate state machine**?
12. Are public error codes/remediation guidance separated from internal SOAP Faults/stack traces?
13. Do clients see capability differences whenever they impact **service selection or user actions**?
14. Do provider version upgrades have adapter test/migration paths without silently breaking the Public API?

### 24.3. Reliability and Performance

15. Do async commands return `202` only after **durable accept**, with operation lookup and terminal states?
16. Do retries have owners/budgets, idempotency scopes/TTLs, and same-payload rules?
17. Are non-idempotent providers backed by lookups/reconciliation or honest guarantee limits?
18. Are post-send timeouts marked **UNKNOWN_OUTCOME** rather than fake failures?
19. Are outbox/inbox/unique constraints in place to handle duplicate events/jobs within guarantees?
20. Are quotas/rate limits, concurrency, fairness, backpressure, and bulkheads tailored per provider?
21. Are polling/webhook freshness, `asOf`, and status availability published accurately?
22. Do batches expose per-item results/idempotency rather than faking cross-provider atomicity?
23. Does failover happen only after checking capabilities, consent, and the previous source?
24. Do compensation/reconciliation exist for side effects that cannot roll back directly?

### 24.4. Security, Data, and Verification

25. Are client auth and provider auth separated, with account/credential mappings bound to verified tenants?
26. Are object-level/field-level authorizations checked on all requests, webhooks, workers, and cache hits?
27. Do credentials, SOAP signatures, mTLS, API key rotation, and secret storage obey provider contracts?
28. Is only necessary PII shared, with redaction, access controls, and retention on logs/traces/DLQs/caches?
29. Are anti-SSRF protections and egress controls active whenever destination URLs are configurable?
30. Are tests covering data/status/error mapping, old-client compatibility, post-commit timeouts, duplicate events, and out-of-order delivery?
31. Are fault/load tests covering quotas, pool saturation, provider unavailability, and queue backpressure?
32. Are metrics broken down by **HTTP attempt, logical operation, provider attempt, and business outcome**?
33. Do unknown outcomes have owners, deadlines, dashboards, and reconciliation workflows?
34. Are runbooks, canary/stop criteria, rollback/forward-fix plans, and data recovery plans ready?
35. Is test evidence tied to **contract versions, adapters, provider accounts/environments, and candidate builds**?

## 25. Summary

Designing APIs when integrating providers **with limited capabilities or divergent contracts** is not an exercise in renaming fields and translating JSON to XML. It is building a **contract boundary** between consumer needs and the verifiable capabilities of external systems: **protocols, data, states, permissions, timing, quotas, retries, consistency, and error handling**.

An **anti-corruption layer** paired with a canonical model keeps the Public API stable, yet cannot conjure capabilities a provider lacks. When a carrier only accepted, the API must say pending; when it times out after sending, say unverified; when it forbids cancelling, never report cancelled; when quotas exist, shape traffic instead of retrying endlessly. Alongside this, **durable operations, idempotency, outbox/inbox, reconciliation, capability discovery, and security boundaries** safeguard business effects across multiple systems.

Ultimately, sustainable integration is proven through **clear contracts, oracle-backed test matrices, observability over logical outcomes, controlled migrations/versioning, and owned operational processes**. A unified API achieves quality only when it **lets parties communicate consistently without hiding limits or sacrificing correctness, privacy, and business reliability**.

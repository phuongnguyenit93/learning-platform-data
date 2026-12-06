# Recording Assumptions, Constraints, and Out-of-Scope Cases

## 1. Why Defining Scope Alone Is Not Enough

Before designing endpoints, JSON structures, or HTTP status codes, both integrating sides must align on **which needs the API solves, under what conditions, and what it is not responsible for**. Writing simply "Integrate retail system with shipping carrier" leaves each team imagining a different contract:

- The retail team thinks sending a request means **the shipment was created**.
- The shipping team understands the API only **accepts the request**, with shipment issuance happening later.
- Developers assume failed timeouts can be retried freely, while the target system lacks duplicate-shipment protection.
- Operations assumes statuses arrive via webhooks, while the API team planned periodic polling.

These misunderstandings can survive even after both teams agree on a URL and an OpenAPI draft. They stem from **unverified assumptions**, **undocumented constraints**, and **ambiguity over what sits in or out of scope**.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is treated as a communication contract between systems. This contract spans request–response models, exchanged data, HTTP, errors, versioning, security, reliability, performance, and compatibility. Recording those three categories of facts is therefore foundational design work that cuts disputes across implementation, testing, and operations.

**Learning objectives:** after this lesson, you can distinguish assumptions, constraints, and out-of-scope items; establish an owner-backed tracking register; translate entries into contract terms and acceptance criteria; and handle invalidated assumptions.

## 2. Distinguishing Assumptions, Constraints, and Out-of-Scope Items

These three concepts often appear together yet play distinct roles.

| Concept | Question to Answer | Integration Example | Action Needed |
| --- | --- | --- | --- |
| **Assumption** | "What are we treating as true without sufficient verification yet?" | "Each `externalOrderId` is unique within a partner." | Record confidence level, owner, verification method, and due date |
| **Constraint / Limit** | "What mandatory condition bounds the solution or system behavior?" | "Partner allows at most 60 requests/minute." | Publish applicability scope, measurement method, and breach behavior |
| **Out of scope** | "What work or responsibility is explicitly excluded from this integration phase?" | "Phase 1 does not provide a shipment cancellation API." | State excluded capability, impact, and alternative handling |

Related concepts:

- **Requirement:** behavior or condition the solution **must satisfy**, e.g., "Clients can look up shipment status by request ID."
- **Dependency:** condition from another system, team, or decision needed to deliver, e.g., "Test-environment credentials must be provisioned." A dependency can create an assumption or constraint, while needing its own schedule tracking.
- **Risk:** likelihood of an adverse event, e.g., "If identifier keys are not unique, retries may create duplicate records." Risk is not another phrasing of an assumption: it describes **consequences if an assumption proves false**.
- **Decision:** choice approved by an authorized owner, e.g., "Phase 1 uses polling; webhooks will be evaluated in a later phase."

### One Issue Written Three Ways

Consider a shipping system receiving shipment creation requests:

> **Assumption A-01:** The retail system can supply an `externalOrderId` that is immutable and unique per partner. Not yet verified by the retail team via sample-data testing.

> **Constraint C-01:** In Phase 1, the API accepts at most 60 shipment-creation requests/minute per partner (hypothetical limit for this example); breach behavior must be confirmed prior to release.

> **Out of scope O-01:** Automated shipment cancellation after creation is excluded from Phase 1. Cancellation request handling will be agreed separately.

Once A-01 is verified, it becomes a **confirmed data requirement**. C-01 is a **constraint to design and test against**. O-01 marks the **commitment boundary**. Never blend all three into a vague line like "The system will support orders within current limits."

## 3. Gathering Facts Before Writing an Assumption Register

Effective documentation begins by asking the right people and checking evidence, rather than guessing from UI mockups or a rough brief.

| Perspective | Questions to Ask | Roles to Involve |
| --- | --- | --- |
| **Integration goal** | Which event triggers exchange? What is the measurable business outcome? | Product / business owner |
| **Data flow** | What data is sent? Who creates, owns, and edits each field? | Data owner, analyst, engineering |
| **Lifecycle** | How do "accepted," "processing," and "completed" differ? Are cancellations or reversals possible? | Process owners on both sides |
| **System boundaries** | Which system validates, stores, decides final values, and emits notifications? | Architects, integration team |
| **Security** | What are caller identities, tenant scopes, data classifications, and retention rules? | Security team and data owners |
| **Reliability** | What happens on timeouts, network drops, duplicate sends, or sync lag? | Integration team, operations |
| **Performance / ops** | Peak volumes, timeouts, rate limits, maintenance windows, and monitoring? | Operations, API provider |
| **Evolution** | How long are older clients supported? How are schema, enum, or endpoint changes announced? | API owner and consumers |

**Evidence sources** include signed-off business contracts, versioned API docs, approved sample data, integration test runs, sanitized logs, and written confirmations from owners. If an assertion rests only on "probably yes," record it as **unconfirmed**.

### Separating "Unknown" from "Unsupported"

"Not sure if the partner supports webhooks" is an **open question**—it does not mean webhooks are unsupported. "Decided not to build webhooks in Phase 1" is **out of scope**. "Webhooks only deliver to public HTTPS URLs" is a **technical constraint**, once confirmed by evidence. Labeling each accurately prevents turning unchecked guesses into promises.

## 4. Building a Verifiable Assumption Register

An assumption is useful only when it has a verification path and an accountable owner. Use an **assumption register** with at least these fields:

| Field | Meaning |
| --- | --- |
| **ID** | Unique, stable ID like `A-01` for referencing from specs and tests |
| **Statement** | Concrete, testable proposition; avoid vague claims like "system is stable" or "data is clean" |
| **Current source / evidence** | Document, test output, or person who supplied the info |
| **Confirming owner** | Role with authority to confirm true/false; distinct from the note-taker |
| **Status** | Unconfirmed, verifying, confirmed, invalidated, or superseded |
| **Confirmation deadline** | Milestone before design freeze, testing, or launch |
| **Verification method** | Data query, API probe, UI review, business sign-off, etc. |
| **Impact if false** | Required changes to schemas, HTTP, security, retries, timelines, etc. |
| **Post-verification action** | Promote to confirmed requirement/constraint, adjust scope, or log risk and mitigation |

Example assumption register for a **hypothetical** retail-and-shipping integration:

| ID | Assumption to Verify | Confirming Owner | Verification Method | Impact if False | Status |
| --- | --- | --- | --- | --- | --- |
| `A-01` | `externalOrderId` is unique within each partner | Retail data owner | Check sample data and ID generation rules | Must add another key for deduplication | Unconfirmed |
| `A-02` | Partner does not need final tracking status inside the creation response | Product owners on both sides | Align on business flow and tolerable wait time | May need to shift from async to another pattern | Verifying |
| `A-03` | All API timestamps carry timezone offsets or use UTC | Integration leads on both sides | Audit schema and historical samples | Risk of wrong pickup deadlines | Unconfirmed |
| `A-04` | Client can persist and resend idempotency keys per creation intent | Caller engineering team | Test retry behavior after disconnects | Must build alternative lookup/dedup mechanism | Unconfirmed |

**Note:** this scenario is illustrative, not real metrics or rules of an actual system. Owners must verify against target systems before promoting entries into formal requirements.

### How to Write a Good Assumption

Compare:

- **Vague:** "Order IDs are always valid."
- **Verifiable:** "Within a single `partnerId`, `externalOrderId` is a non-empty string, immutable after creation, and never reused across two distinct orders; the retail data team confirms via ID-generation rules and sample checks before design freeze."

A good assumption states **scope**, **truth conditions**, and **verification method**. Never adopt "just build it first" when an assumption affects money, personal data, access rights, or duplicate-transaction safety.

### Assumption Lifecycle

~~~text
Uncertainty discovered
          |
          v
  Log ID and impact
          |
          v
Assign owner + deadline
          |
          v
   Gather evidence
      /        \
     /          \
Confirmed    Invalidated
    |             |
    v             v
Promote to    Revise design,
confirmed     scope, and risks
req/limit         |
    \_____________/
           |
           v
   Update contract,
   tests, and decisions
~~~

Never delete entries when invalidated: keeping the history, evidence, and decisions explains why the contract evolved.

## 5. Recording Constraints with Units and Applicability Scope

Constraints may stem from source systems, providers, budgets, security policies, or operational capacity. Saying "API handles high load" does not help an integrator build a client. Specify **quantity, unit, applicability scope, timing, and breach handling**.

| Constraint Category | Examples to Clarify | Impact on API Contract |
| --- | --- | --- |
| **Functional** | Supports only creation and lookup; address edits after creation unsupported | Endpoint list, allowed state transitions |
| **Data** | Length of `externalOrderId`, `items` array bounds, currency units, date formats | Schemas, validation, error codes |
| **Traffic** | Requests/minute per tenant vs. global; are bursts allowed? | 429, `Retry-After`, backoff, queuing |
| **Timing** | Timeouts, expected processing duration, sync lag | 202, status lookup API, consistency expectations |
| **Security** | Token scopes, per-partner permissions, IP rules, allowed stored data | Security schemes, 401/403, resource-level authz |
| **Infrastructure** | Single-region deployment, dependency maintenance windows | 503 handling, maintenance schedules, fallbacks |
| **Operations** | Log or status-record retention windows | Lookup horizon, incident support, retention policies |
| **Change management** | Breaking-change notice periods and legacy version sunset windows | Versioning, deprecation, client upgrade plans |

### Writing a Testable Constraint

Instead of "API does not allow too many requests," write an illustrative clause:

> **C-02 — Rate Limit (Proposed, Awaiting Approval):** Each `partnerId` may send up to 60 requests/minute to `POST /v1/shipments`, measured over the provider's defined window. Excess requests receive `429 Too Many Requests`; the server may return `Retry-After`. Window mechanics, burst allowances, and test-environment quotas must be confirmed by both sides before signing the API contract.

This clause holds weight only after locking down **number**, **counting scope**, **measurement method**, and **API behavior**. While timelines remain unsettled, keep it in **proposed** status rather than presenting it as an approved provider guarantee.

Another example:

> **C-03 — Timestamp Convention:** `pickupAt` uses RFC 3339 date-time strings with explicit timezone offsets. Missing offsets trigger the published validation error. Both sides must confirm compatibility with the source system.

Constraints can drive concrete design choices: picking a crisp schema, documenting OpenAPI bounds, adding 429/422 tests, queuing, or client-side throttling. **Recording does not mean solved**; document impacts and follow-up implementation tasks.

## 6. Explicitly Defining What Is Out of Scope

An out-of-scope list aligns both parties on **which features or responsibilities this delivery excludes**. It is not a rug to sweep critical unresolved problems under.

Each out-of-scope item should cover four parts:

1. **Excluded feature / responsibility:** describe specifically rather than writing "advanced features."
2. **Applicability boundary:** which endpoints, phases, data, or scenarios it covers.
3. **Impact on clients and business:** what callers must do when encountering that scenario.
4. **Alternative path:** manual process, another system, candidate future phase, or decision owner.

Examples:

| ID | Out of Scope for Phase 1 | Consequence / Handling Path |
| --- | --- | --- |
| `O-01` | **Canceling shipments via API** once issued | No cancel endpoint exposed; cancellations follow an agreed manual support workflow |
| `O-02` | **Push webhooks for status changes** | Clients poll `GET /v1/shipments/{id}`; polling frequency must obey rate limits |
| `O-03` | **Syncing full historical shipments prior to launch date** | Historical backfill requires a separate migration workstream if needed |
| `O-04` | **Freight billing and financial settlement** | API covers shipment creation and tracking only; billing lives in a separate flow/contract |
| `O-05` | **Editing recipient details after intake** | Must be handled via support channels or a future phase; clients cannot assume `PATCH` exists |

**Out of scope never means skipping safety.** For instance, "no admin UI for permissions" can be out of scope, yet the API must still enforce authorization at runtime. "No billing reconciliation" does not mean skipping duplicate-request protection on shipment creation, because duplicates still break in-scope promises.

### Separating Out of Scope from Error Cases

If `DELETE /v1/shipments/{id}` is not provided, you do not need a business error contract for deleting—it is simply an **unpublished operation**. If `POST /v1/shipments/{id}/cancel` *is* published yet permits cancellation only in certain states, that is an **in-scope feature with business rules**, requiring errors like 409 when state disallows it. Never write "cancellation is out of scope" while leaving a cancel endpoint in the spec.

### Mind Shared Accountability Between Parties

Scope boundaries must clarify **who does what**: the retail system verifies user authority to initiate requests; the shipping service still authenticates and authorizes callers independently; each side accounts for its own emitted data and agreed commitments. Never write "partner is responsible for its own data" to excuse skipping mandatory contract or security checks in the API.

## 7. End-to-End Scenario: Shipment Creation and Tracking Integration

Suppose **Retail System A** needs to request shipment creation from **Shipping Service B**. The proposed Phase 1 goal is:

> When an order is ready to ship, A can ask B to accept a shipping request and later look up processing status, with error visibility and duplicate protection across flaky connections.

This is an **illustrative scenario**, not real specifications of an actual system. Numbers, endpoints, and policies below are proposals requiring confirmation in real projects.

### 7.1. Lock Down Intended Behavior Before Locking URLs

| Item | Proposed In-Scope | Needs Further Confirmation |
| --- | --- | --- |
| Create request | `POST /v1/shipments` with `externalOrderId`, recipient, and package info | Minimum required fields, sensitive data types |
| Intake response | Return `202 Accepted` with `requestId` and lookup path | Does System B truly process asynchronously? |
| Status lookup | `GET /v1/shipments/requests/{requestId}` returns processing status | State enum, request retention TTL, polling cadence |
| Authentication | Token via mutually chosen scheme | Token issuance/revocation, scopes, tenant binding |
| Deduplication | Idempotency key per shipment creation request | Matching payload rules, key TTL, conflict handling |
| Error recovery | Return HTTP status, error code, and request ID | Retryable error classes and wait intervals |

Proposing **202 Accepted** makes sense only when the API genuinely queues/processes asynchronously and offers status tracking. If B issues tracking numbers synchronously within the call, **201 Created** with `Location` pointing to the new resource fits better. Never pick status codes arbitrarily just to "ship an API."

### 7.2. Proposed Request–Response Contract Example

~~~http
POST /v1/shipments HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: partner-a-order-7842

{
  "externalOrderId": "order-7842",
  "recipient": {
    "name": "Sample Customer",
    "address": "Sample Address"
  },
  "packages": [
    {
      "weightGrams": 750
    }
  ]
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipments/requests/req-27b4
X-Request-Id: req-27b4

{
  "requestId": "req-27b4",
  "status": "QUEUED",
  "statusUrl": "/v1/shipments/requests/req-27b4"
}
~~~

Note the **illustrative** nature of these fields: `Idempotency-Key` works only if B actually implements deduplication; `weightGrams` in grams is a proposal awaiting sign-off; recipient details are personal data requiring access and retention controls under applicable policies. Production implementations require full schemas, structured addresses, and proper validation.

### 7.3. Linking Assumptions, Constraints, and Out-of-Scope Items to Design Decisions

| ID | Statement / Proposed Condition | Where to Record Once Confirmed |
| --- | --- | --- |
| `A-01` | Order ID unique per partner | Identifier rules, schema, duplicate tests |
| `A-02` | Asynchronous processing accepted | `202` spec, state lifecycle, lookup API |
| `A-04` | Client resends stable idempotency keys | Headers, key scope, retry & conflict handling |
| `C-02` | 60 requests/min/partner cap (example) | Rate limiting, 429 response, ops, load tests |
| `C-03` | Datetime with offset (proposed) | Schema and 422 validation |
| `O-01` | No shipment cancellation | Phase 1 operation catalog and support runbook |
| `O-02` | No webhooks | Polling flow, cadence limits, client docs |

**Traceability** means tracing from a clause back to design choices and tests. When `A-04` is invalidated because clients cannot persist idempotency keys, the team must update the **retry contract**, **deduplication design**, and **disconnect test cases**. Never edit one row in an assumption log while leaving OpenAPI, clients, and tests running on stale assumptions.

## 8. Turning Records into Contracts and Acceptance Criteria

An assumptions/constraints/out-of-scope register is a **decision-management artifact**. It must connect to testable technical specs rather than sitting isolated in meeting notes.

| Agreed Record | Affected Artifacts | Example Acceptance Criterion |
| --- | --- | --- |
| Unique ID rule | Request schema, unique constraints, error catalog | Same ID & intent creates no second shipment; reused ID with different intent returns published response |
| Async acceptance | Operation & response schemas, job states | 202 returns lookup ID; terminal states reflect success/failure |
| Rate limits | HTTP 429 docs, headers, ops config | Over-limit calls follow policy; clients back off cleanly |
| Per-tenant scope | Security scheme, authz, tests | Partner A token cannot read Partner B data |
| Cancellation out of scope | Endpoint catalog, business docs | No cancel op exposed; users know alternate support channel |
| Time / units | Schema, data bounds, examples | Missing offsets or invalid weight units are rejected per contract |

Example scope decision snippet ready for a scoping sign-off meeting:

~~~yaml
scopeDecision:
  id: "D-007"
  topic: "Create shipment via API"
  status: "PROPOSED"
  inScope:
    - "Accept shipment creation requests"
    - "Look up processing status via requestId"
  assumptions:
    - "A-01: externalOrderId is unique per partner"
    - "A-02: both sides accept asynchronous processing"
  constraints:
    - "C-02: rate limit awaiting approval"
  outOfScope:
    - "O-01: shipment cancellation via API"
    - "O-02: status webhooks"
  approvalsNeeded:
    - "Calling-side product owner"
    - "Receiving-side product owner"
    - "Security and operations leads for respective conditions"
~~~

This is an **illustrative tracking template**; its field names are not an HTTP or OpenAPI standard. `status: PROPOSED` signals it is not yet binding. Once approved, preserve version history and link to the matching OpenAPI spec and test suite.

### Distinguishing Acceptance Criteria from Assumptions

- **Assumption:** "System B retains request status for at least 7 days."
- **Confirmed requirement:** "B provides status lookup by `requestId` for 7 days from intake."
- **Acceptance criterion:** "For an accepted creation request, lookup by `requestId` returns outcomes throughout the committed retention window; post-retention queries follow published status codes and behavior."

The **7-day figure is merely an example**, not a real SLA. System B's owner must confirm retention duration and testing before it becomes a requirement.

## 9. Handling Invalidated Assumptions or Shifting Constraints

Change is normal in integrations: a partner lacks header support, volume spikes beyond forecasts, or access shrinks. What matters is channeling change through an explicit workflow.

1. **Log the new evidence.** Testing shows `externalOrderId` collides across two stores of the same partner; mark `A-01` invalidated and attach test proof.
2. **Assess impact.** Deduplication keys may need `storeId`; request schemas, storage, retries, and compatibility may all shift.
3. **Propose options.** Build composite key `partnerId + storeId + externalOrderId`, or use System B-issued IDs; compare complexity and risk.
4. **Get decisions from right owners.** Business approves scope, engineering confirms feasibility, security and ops review impacts in their domains.
5. **Update all linked artifacts.** Specs, OpenAPI, examples, error catalogs, test cases, integration guides, rollout plans, and decision logs.
6. **Notify consumers before changes take effect.** If active clients are impacted, follow committed versioning and compatibility policies.

Never mark an issue "resolved" when you have only noticed it. An item closes only with a **decision**, an **accountable owner**, and **implementation/verification evidence**.

### Which Assumptions Must Be Settled Before Release?

Treat an assumption as release-blocking whenever it affects:

- **Data loss or duplicate transactions:** identifiers, retries, timeouts, idempotency.
- **Security and access rights:** tenancy, personal data, authorization, credential lifetimes.
- **Business-critical data semantics:** money, units of measure, timezones, terminal statuses.
- **Mandatory operability:** incident recovery, status lookup APIs, client-enforced limits.

For low-impact assumptions, teams may accept time-boxed risk if authorized owners approve and document conditions and mitigation plans. Never disguise risk acceptance as a "confirmed fact."

## 10. Common Mistakes When Documenting Scope

| Poor Writing | Why It Is Dangerous | Better Writing |
| --- | --- | --- |
| "Data is always valid." | Omits data types, sources, rules | Specify schemas, validation rules, and confirming owner |
| "API responds fast." | No units or load conditions | State latency targets under measurable conditions if genuinely committed |
| "Supports retries." | Unclear which errors retry or whether duplicates occur | Specify timeouts, statuses, idempotency, backoff, limits |
| "Special errors not handled." | Vague, shirks safety responsibility | List unsupported errors/behaviors and fallback paths |
| "Webhooks in next phase." | Leaves current status retrieval undecided | State polling is in scope and webhooks are out of scope for Phase 1 |
| "Everyone agreed." | Impossible to trace who approved what | Record approver, doc version, date, and decision |
| "Out of scope: security." | Core security controls cannot be dropped | Separate optional admin UIs from mandatory API security checks |
| "Locked 60 req/min limit" unverified | Turns a proposal into a fake promise | Flag as proposed and assign confirming owner before release |

### Three Self-Check Questions

**Question 1:** The integration team believes any timed-out `POST` can be retried safely without duplicates, without having checked the target system. What category is this?

**Answer:** A high-risk **unconfirmed assumption**. Verify idempotency or outcome lookup before designing retries and finalizing the contract.

**Question 2:** The API allows 60 requests/min/tenant and returns 429 when exceeded. Is this a constraint or out of scope?

**Answer:** A **constraint**, since the feature works within defined bounds. Document counting scope, measurement, 429 behavior, and throttling options; the number applies only once confirmed.

**Question 3:** Phase 1 omits webhooks so clients must query status themselves. Is writing "webhooks out of scope" enough?

**Answer:** No. You must specify the **in-scope alternative flow**: lookup endpoint, statuses, polling stop conditions, rate limits, and failure handling.

## 11. Checklist for Finalizing API Contract Scope

Before engineering builds or publishes the API, verify:

- [ ] Integration goal is phrased as **verifiable business outcomes**.
- [ ] Systems, callers, receivers, and data owners are identified.
- [ ] Every key assumption has an ID, scope, evidence, confirming owner, status, and due date.
- [ ] Unknowns are separated from confirmed decisions and unsupported features.
- [ ] Constraints carry **units**, **applicability scope**, **measurement methods**, and **breach behavior**.
- [ ] Out-of-scope items name excluded features/responsibilities and valid alternative flows.
- [ ] Assumptions affecting security, data, retries, idempotency, and transaction states are settled pre-release.
- [ ] Every request–response decision maps to crisp schemas, statuses, headers, and error contracts.
- [ ] Key constraints tie to acceptance criteria or contract tests.
- [ ] Changes record approvers, decision history, and consumer notices.

## 12. Conclusion

**Assumptions** must be verified; **constraints** bound what the solution must obey; **out-of-scope items** mark committed feature and responsibility borders. Documenting all three helps teams select the right request–response patterns, schemas, HTTP codes, error policies, security, reliability, performance, and versioning. A solid entry always pairs **owner, evidence, and technical impact**, linking onward to contract docs and tests. That way, systems coordinate on verified commitments rather than what each team assumed was obvious.

**Guiding references:** RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details for HTTP APIs), OpenAPI Specification 3.1. The assumption, constraint, and out-of-scope templates and numbers in this lesson are educational examples, not mandatory rules of those standards.
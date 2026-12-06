# Establishing Contract Success Criteria and Acceptance Criteria

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**: the *provider* commits to an observable set of behaviors, and the *consumer* builds its workflow upon that promise. A contract cannot be evaluated merely by saying "the endpoint runs" or "the API returned `200`." You must know **whether the integration delivers the desired business outcome**, and **what evidence justifies accepting an API contract into production**.

This lesson belongs to the **Defining Integration Requirements and Contract Scope** chapter. It focuses on translating business goals into **measurable success criteria** and communication requirements into **verifiable acceptance criteria**. These criteria guide request–response shapes, schemas, HTTP statuses, security, reliability, performance, versioning, and final sign-off.

## 1. Distinguishing Success Outcomes from Acceptance Conditions

**Success criteria** answer: *Once the integration runs in reality, what proves the business or operational goal was achieved?*

**Acceptance criteria** answer: *Which concrete behaviors, bounds, and evidence must pass for both sides to approve an API contract or a release of it?*

The two are related yet do not substitute for one another:

| Perspective | Success Criteria | Acceptance Criteria |
| --- | --- | --- |
| Evaluation target | Outcome of the integration workflow | Observable behavior and quality of the interface |
| Core question | Did the integration solve the need? | Does the API satisfy the agreed contract? |
| When measured | Business pilots, trials, post-launch operations | Contract tests, integration sign-off, pre-release; monitored continuously in production |
| Example | Share of orders needing manual reconciliation drops below agreed threshold | Resending the same idempotency key and payload creates no extra reservation |
| Accountable parties | Process owner, product owner, integration owner | Provider and consumer jointly; QA/SRE/security verify respective areas |
| Evidence | Business KPIs, reconciliation logs, operational reports | Test results, traces/logs, HTTP captures, approved contract docs |

An API can **pass every technical test** yet fail to deliver value if it encodes flawed business logic or lacks reconciliation data. Conversely, a few happy-path test calls in staging **do not prove** an API holds up under network failures, heavy load, or older clients.

### Connecting Three Layers of Criteria

```mermaid
flowchart TD
    G["Business Goal<br/>Reduce duplicate holds and manual fixes"]
    S["Success Criteria<br/>Incident rate / processing time / coverage"]
    A["Contract Acceptance Criteria<br/>Schemas, statuses, permissions, retries, performance"]
    E["Evidence<br/>Tests, load measurements, logs, reconciliation, sign-off"]
    G --> S
    S --> A
    A --> E
    E -. "Re-validate assumptions" .-> G
```

Every criterion should have at least **one proof method** and a clear link to the requirement or risk it governs. If pass/fail evidence cannot be named, the criterion is still too vague.

## 2. Starting from Integration Needs and Scope

Suppose a **Sales** system must call a **Warehouse** API to reserve stock on purchase. Currently, staff often fix orders manually because the two systems fall out of sync. The project aims to cut those errors and ensure stock is never double-reserved when calls time out.

Before writing acceptance criteria, both sides must align on:

- **Business inputs and outputs:** sales supplies order ID, warehouse, SKU, quantity; warehouse returns reservation ID and status sufficient for sales to proceed.
- **Authoritative data systems:** warehouse owns reservation decisions; sales owns external order IDs and customer UI.
- **Behavioral boundaries:** does the API only create and query holds, or also handle payments, dispatch, release, and returns?
- **Roles and permissions:** which clients may reserve in which warehouses, and how permissions are granted and revoked.
- **Network and operational limits:** response deadlines, disconnect recovery, expected load, reconciliation, and monitoring.
- **Compatibility:** active consumers, active schema versions, upgrade rules, and deprecation timelines.

Example scope record:

| Component | Scope Decision for Example |
| --- | --- |
| **In scope** | Create reservation, read reservation status, client auth, input validation, deduplication, logs/traces, monitoring |
| **Out of scope for this version** | Payment capture, carrier selection, invoicing |
| **Dependencies** | Access to inventory data and rules governing reservable stock |
| **Assumptions to verify** | External order ID is unique per store; one request reserves at one warehouse only |
| **Decision owners** | Sales product owner confirms purchase flow; warehouse team confirms hold semantics; ops confirms thresholds and measurement |

**Putting "out of scope" in writing** avoids failing sign-off over unagreed expectations. Still, if an out-of-scope dependency could corrupt integration outcomes, record its conditions and verification responsibilities.

## 3. Writing Measurable Success Criteria

Statements like "Reliable, fast sync with no duplicates" are insufficient. Define **metric, formula/counting rule, threshold, evaluation window, data source, and owner**.

### 3.1. Success Criterion Template

> Within **[transaction scope / user cohort]**, over **[measurement window]**, **[metric and measurement method]** achieves **[threshold]**, based on **[evidence source]**, confirmed by **[approving person/team]**.

Examples (all thresholds below are **hypothetical for learning how to write criteria**, not default standards for any API):

| ID | Goal | Illustrative Success Criterion | Expected Evidence |
| --- | --- | --- | --- |
| SC-01 | Reduce manual intervention | Over a 30-day pilot, orders requiring manual edits due to reservation errors do not exceed 0.5% of total eligible orders | Cross-system reconciliation report and root-cause breakdown |
| SC-02 | Prevent duplicate holds | Zero confirmed duplicate reservation records from retries of the same valid request in verification tests; track live duplicate incidents post-launch | Repeat-send tests, data queries, incident reports |
| SC-03 | Cut operation latency | Within a defined checkout flow, p95 duration from calling reservation until client receives result under target load ≤ 800 ms | End-to-end trace correlated by request ID |
| SC-04 | Limit data drift | At daily reconciliation, ≥ 99.5% of eligible orders match reservation status across both systems before the cutoff | Business-key comparison report |

To make SC-01 genuinely measurable, clarify the **denominator**: which orders count as "eligible," and are orders canceled prior to the API call excluded? For SC-04, define what "match" means: identical status name, or identical business meaning and source version?

### 3.2. Separating Business Metrics from Technical Metrics

**Business metrics** track process impact: failed orders, reconciliation effort, manual touches, checkout conversion rates.

**Technical metrics** track interface operational quality: success rate, p95/p99 latency, downtime, timeout rates, queue backlog, rate-limit hits.

They have causal links worth verifying, yet they are not identical. For example, `99.9%` of calls returning `2xx` can still accompany high manual order fixes if responses carry wrong business states or consumers drop pages.

A useful technical metric defines its **formula**:

```text
API Success Rate =
    Evaluation-cohort requests meeting success definition
    ---------------------------------------------------- × 100%
             Total requests in evaluation cohort
```

In a contract, specify how **client validation errors**, synthetic probes, test traffic, retries, and specific routes are counted. If provider and consumer count differently, the same API produces two conflicting "availability" reports.

### 3.3. Do Not Confuse Observed Metrics with Service Agreements

- **SLI (Service Level Indicator):** measured observation such as valid requests receiving compliant responses or p95 latency.
- **SLO (Service Level Objective):** internal or cross-team target for an SLI over a measurement window.
- **SLA (Service Level Agreement):** formal agreement carrying contractual consequences/remedies if breached, when established.

A load-test acceptance criterion **does not automatically become a production SLA**. Long-term operational commitments require aligning on measurement scope, maintenance windows, incident escalation, and accountability under the proper agreement.

## 4. Turning Every Requirement into Verifiable Acceptance Criteria

Acceptance criteria should describe **preconditions, action, observable outcome, and verification method**. Avoid phrases like "API must be fast," "API must be secure," or "API handles errors well."

A practical structure is **Given–When–Then**:

```text
Given: defined environment / data / permissions / starting state
When:  client performs an action or a specific fault occurs
Then:  HTTP status, headers, body, side effects, and final state match commitment
```

Example:

> **AC-01 – Create Reservation:** Given a client authorized for warehouse `WH-HCM` and ≥ 2 allocatable units of `SKU-101`; When sending `POST /v1/reservations` with a valid body; Then the API returns `201 Created` with `Location` and `id`; storage records exactly one reservation with matching `externalOrderId` and status `reserved`.

**Observable/reconcilable side effects** matter: checking HTTP `201` alone does not prove side effects occurred properly. Where tests lack direct DB access, verify via read APIs, emitted events, or an agreed observation hook.

### 4.1. Grouping Criteria by Contract Risk

| Risk Area | Question to Answer | Example Acceptance Condition |
| --- | --- | --- |
| **Function / semantics** | What real business effect does the call create? | Reserves exact SKU, quantity, warehouse; rejects negative quantities |
| **Schema / data** | Which fields are required, and what types apply? | Missing `externalOrderId` returns validation error naming the field |
| **HTTP / status** | How do consumers distinguish outcomes? | Created returns `201`, insufficient stock returns `409` per contract, stable error body |
| **Security / authz** | Who may read/write which resources? | Client unauthorized for `WH-HCM` cannot reserve there |
| **Reliability** | Do retries/timeouts cause duplicates? | Resending same idempotency key and payload creates no second hold |
| **Performance** | What latency at what load? | p95 ≤ 350 ms at defined test load within error cap |
| **Availability / limits** | What happens under overload or dependency failure? | Returns `429` with published retry guidance; never fakes success |
| **Compatibility** | Do existing clients keep working? | Valid `v1` request shapes still execute with promised semantics |
| **Observability** | Can failures be traced? | Logs/traces carry correlation IDs without leaking tokens or sensitive data |

Not every row uses the same test method: schemas suit automated contract tests; authorization needs role- and object-level testing; performance needs controlled load environments; resilience needs fault injection and dropped-response simulation.

## 5. Sample Acceptance Criteria Suite for a Stock Reservation API

Assume both parties agree on this request–response model:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-2846

{
  "externalOrderId": "order-2846",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Response upon successful reservation:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res-9480

{
  "id": "res-9480",
  "externalOrderId": "order-2846",
  "status": "reserved",
  "warehouseId": "WH-HCM"
}
```

Domains, keys, order IDs, and thresholds here are **hypothetical data**. Real APIs may use different field names; what matters is defining semantics and observable proof.

### 5.1. Criteria and Evidence Matrix

| ID | Given / When | Then — Acceptance Result | Method / Evidence |
| --- | --- | --- | --- |
| AC-01 | Authorized, sufficient stock; valid payload | `201`, schema-valid JSON, one reservation with exact quantity; `Location` points to resource | API test + read-back verification or agreed observability check |
| AC-02 | Missing `warehouseId` or `quantity` ≤ 0 | `422 Unprocessable Content` per **this example contract**, body identifies bad field; no record created | Invalid-schema test variants |
| AC-03 | Insufficient stock for full quantity | `409 Conflict`, code `INSUFFICIENT_STOCK`; **no partial reservation created** because example uses all-or-nothing | Boundary stock tests and state inspection |
| AC-04 | Missing/malformed token | `401`; no data created | Authentication tests |
| AC-05 | Valid token lacking `WH-HCM` permission | `403`; no data created, no warehouse details leaked | Authorization matrix tests |
| AC-06 | Same `Idempotency-Key` and same body sent twice within key TTL | Only one reservation created; second call returns `201` with original `id` and result body per **example convention** | Retry test and record-count check |
| AC-07 | Same key with different body within key TTL | Returns `409 Conflict` with `IDEMPOTENCY_KEY_REUSED`; does not reuse original outcome for different payload | Mutated `quantity` test under same key |
| AC-08 | Connection dropped after server committed | Consumer can look up/recover result; retry is safe per AC-06 | Fault injection + reconciliation test |
| AC-09 | Load matching `AC-P01` in Section 6.1 | Meets p95, p99, and `5xx` bounds stated in `AC-P01` | Load test report with raw data, percentiles, and env config |
| AC-10 | Provider adds optional response field in `v1` | Compatible consumers still succeed; old field meanings unchanged | Consumer contract / regression tests |
| AC-11 | Request carries `X-Request-Id: req-test-01` accepted by gateway | Response includes normalized trace ID per contract, searchable in logs/traces; logs leak no tokens | Observability test + log inspection |

**A "Then" column alone is not sign-off ready.** Assign owners, environments, build versions, and PASS/FAIL evidence per row. For example, AC-09 stays vague until thresholds, request mix, duration, datasets, and load profiles are locked down.

### 5.2. Separating Technical Responses from Business Outcomes

HTTP statuses and business outcomes do not always match one-to-one:

| Response | Valid Conclusion | Unwarranted Inference |
| --- | --- | --- |
| `201 Created`, body `status="reserved"` | Reservation resource created; status carries schema business meaning | Does not mean payment is complete |
| `202 Accepted` | Request accepted for processing | Does not mean reservation is guaranteed to succeed |
| `409 Conflict` | Request conflicts with defined state, e.g., out of stock | Not every `409` shares the same root cause |
| `503 Service Unavailable` | Some component reported unavailability | Does not prove side effects did not occur if request reached server |
| Client timeout, no HTTP status | Result not received within client wait limit | Cannot conclude server rolled back or skipped writing |

**Acceptance criteria must address uncertain outcomes.** Documenting only happy paths leads consumers to retry blindly, cause duplicates, or misassign states.

### 5.3. Duplicate Prevention Requires Tighter Contracts

For resource-creating `POST`s, HTTP does not guarantee idempotency. Good criteria clarify:

- Scope of `Idempotency-Key` (per tenant, client, resource, or endpoint).
- Retention window for keys and outcomes; behavior after expiry.
- Behavior when a duplicate arrives while the first request is **still in flight**.
- Error returned when the same key carries a **different payload**.
- Whether retry responses preserve original resource IDs and codes.
- Reconciliation path when the first request's outcome is unknown.

Saying only "supports retries" leaves **AC-06 unverifiable**. Business criterion SC-02 becomes fragile even if a naive duplicate test passes.

## 6. Binding Performance and Reliability Criteria to Measurement Conditions

### 6.1. Never Set Latency Caps Without Context

Does "API responds in 350 ms" mean every request or the average? Measured at gateway or client? Including TLS, large payloads, cold caches, or peak traffic?

A measurable criterion, **illustrative only**, is:

> **AC-P01:** At 100 sustained requests/second for 30 minutes, payloads up to 10 line items and defined test data, in the published staging environment, **p95** duration from gateway intake to response completion ≤ 350 ms, **p99** ≤ 900 ms; `5xx` rate from in-scope components < 0.2%. Report must log sample count, duration, status distribution, and environment config.

This is a **simulated target** showing structure, not a universal performance bar. Starting measurement at the gateway omits end-user Internet latency; validating end-to-end UX requires client-side measurements too.

`p95` means roughly 95% of samples finish at or below the computed percentile threshold. Never swap averages for p95 when governing majority experience, and never claim *every* request stays under the p95 mark.

### 6.2. Availability Criteria Need Scope and Windows

Example:

> **AC-R01:** Over a 7-day pilot observation window, the ratio of eligible requests handled per the "success" definition is ≥ 99.9%, measured at the mutually agreed ingress point; reporting separates invalid requests, quota rejections, and backend errors.

To apply in practice, lock down **eligible requests**, measurement point, window, maintenance rules, and telemetry gaps. "99.9%" means little without a defined denominator and incident classification.

### 6.3. Verifying Dependency Failure Behavior

Cross-system faults happen at multiple boundaries:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as Gateway
    participant S as Warehouse Service
    participant D as Database
    C->>G: POST /v1/reservations
    G->>S: Forward request
    S->>D: Write reservation
    D-->>S: Commit succeeded
    S-->>G: 201 Created
    Note over C,G: Return path lost
    G--xC: Consumer timeout
    Note over C: Outcome unknown
    C->>G: Retry with same idempotency key
    G->>S: Forward retry
    S-->>G: Return outcome per dedup contract
    G-->>C: No second reservation created
```

This test must **verify final storage state**, not just the retry response. When networks drop responses, the initial attempt may have committed; consumers must handle "unknown outcome." If an API lacks deduplication, provide outcome lookup before retrying creates.

## 7. Organizing Tests and Sign-Off Evidence

Approving an API contract takes more than running `curl` and checking status codes. Collect evidence across testing layers.

| Test Layer | Verification Target | Typical Executors |
| --- | --- | --- |
| **Schema / contract tests** | Data types, required fields, status/headers, request–response examples | Provider and consumer |
| **Functional / integration tests** | Reservation rules, stock math, stored state, cross-system mappings | Backend/QA on both sides |
| **Security tests** | Identity, authorization matrix, cross-tenant access, bad/expired tokens | Security/QA and API owner |
| **Resilience tests** | Timeouts, retries, lost responses, failing dependencies, duplicate handling | Integration / ops teams |
| **Performance tests** | p95/p99, throughput, concurrency, error rates under defined conditions | Performance / ops teams |
| **Compatibility tests** | Existing clients against current schemas/semantics and versioning rules | Provider with consumers |
| **Business acceptance / UAT** | End-to-end business flows and pilot success criteria | Product owner / ops reps |

One criterion often spans layers. For example, `409` on insufficient stock needs contract tests for error shape, integration tests for stock math, and UAT for the retail UI error message.

### 7.1. Traceability Matrix from Goals to Evidence

```text
REQ-01  No duplicate reservations on client retries
   |
   +-- SC-02  Zero retry-induced duplicates in tests/monitoring
   |
   +-- AC-06  Same key + same payload creates no second record
   +-- AC-07  Same key + different payload yields clear error
   +-- AC-08  Lost response still allows outcome recovery
             |
             +-- TEST-R01: sequential retries
             +-- TEST-R02: concurrent retries
             +-- TEST-R03: simulated response loss post-commit
             +-- TEST-R04: key expiration per contract
```

This tree exposes **untested requirements** and **tests serving no goal**. Polished specs without traceability quickly fall out of sync when contracts change.

### 7.2. Per-Criterion Sign-Off Record Template

```yaml
id: AC-06
requirement: REQ-01
description: Resending same key and payload creates no second reservation
owner: API Provider - Inventory Team
consumer_reviewer: Sales Integration Team
environment: staging
contract_version: v1
preconditions:
  - Client authorized at WH-HCM
  - Allocatable SKU-101 stock sufficient for 2 units
steps:
  - Send POST with fixed Idempotency-Key
  - Resend identical request with same key
expected:
  - Only one corresponding reservation exists
  - Retry response follows published idempotency policy
evidence:
  - Test report and record IDs
  - Secret-scrubbed logs/traces
result: PENDING
```

This is a **recording template**, not a mandatory schema. During real execution, fill in environment, build version, timestamps, evidence links, and actual outcomes. Never mark `PASS` when tests are merely written. Where tests inspect data state, agree on observation mechanisms with the provider beforehand.

### 7.3. Managing Test Data

- Prepare deterministic datasets: warehouses, SKUs, allocatable stock, client permissions, and order IDs so tests are repeatable.
- Isolate test data from production and never put production tokens into shared reports.
- Include boundary cases: insufficient stock, zero quantity, duplicate `externalOrderId`, oversized payloads, concurrent contention on one SKU.
- For async flows, set wait deadlines, polling/read checks, and "eventual success" criteria; never rely solely on fixed `sleep` delays.
- For load and fault tests, log environment specs, instance counts, cache state, and dependencies so results stay interpretable.

## 8. Alignment and Acceptance Sign-Off Process

Criteria should be agreed upon **before implementation**, with change control and clear approvers:

1. **Lock problem and scope:** business owners confirm goals, boundaries, and dependencies.
2. **Write success criteria:** define metrics, baselines if known, targets, measurement windows, data sources, and approvers.
3. **Design an observable contract:** specify requests, responses, error codes, consistency, idempotency, security, and versioning.
4. **Write acceptance criteria:** use Given–When–Then with IDs; eliminate unmeasured adjectives like "fast," "secure," or "stable."
5. **Trace and assign:** link each criterion to requirements, risks, test cases, executors, and reviewers.
6. **Execute tests against a pinned version:** collect functional, error, security, load, and compatibility evidence.
7. **Triage deviations:** log every FAIL, assess severity, and record fixes or owner-approved exceptions.
8. **Sign off and monitor post-launch:** record approved contract/build versions, UAT results, KPI monitoring plans, and reconciliation checkpoints.

### Pre-Release Decision Gate

| Check Result | Action |
| --- | --- |
| Key criteria passed, verified evidence, right version | Eligible for acceptance/release review per process |
| Missing evidence or environment mismatches commitment | Status **unverified**; re-measure or agree on narrower scope |
| Security/authz or deduplication criteria failed | Do not claim compliance; fix and re-verify before approval |
| Business KPIs lack sufficient observation time | Separate technical sign-off from post-pilot business evaluation |
| Schema/semantics changed during acceptance | Re-assess impact, update criteria, re-run affected tests, archive versioned evidence |

**Technical acceptance** and **post-launch business goal attainment** may occur at different times. If a KPI needs 30 days of live data, it cannot be proven on launch day; teams can grant conditional rollout per process and evaluate KPIs over the agreed window.

## 9. Criterion Phrasings That Cause Misunderstandings

| Vague Phrasing | Problem | Acceptance-Ready Phrasing |
| --- | --- | --- |
| "API must respond fast." | Missing threshold, measurement point, and load. | "p95 ≤ 350 ms at gateway under 100 RPS for 30 min per saved load profile." |
| "API has no errors." | Unclear which errors or scope. | "Schema-invalid inputs return `400`/`422` per contract without creating records." |
| "Safe retries." | Ignores committed first attempts. | "Same key + payload creates no duplicate holds; verified when response drops post-commit." |
| "Backward compatible." | Fails to name consumers or changes. | "Contract tests for all registered `v1` clients PASS; existing field meanings unchanged." |
| "99.9% uptime." | Denominator, window, and exclusions unclear. | "Availability SLI ≥ 99.9% over eligible requests in 7-day test at agreed ingress." |
| "Secure." | Unclear whether testing identity or object access. | "Valid token lacking Warehouse A access receives `403`, creates nothing, leaks no Warehouse A data." |
| "Job fetches all data." | Unclear totals or live edits. | "Job exhausts cursor over test snapshot; IDs match source with zero gaps/duplicates on reconciliation." |

Above all, never accept a few `2xx` responses as proof that an integration "works." A contract can be HTTP-valid while failing on data, permissions, or business outcomes.

## 10. Self-Practice: Fixing an Incomplete Criteria Set

A project team proposes:

> "Build a stock reservation API meeting sales needs. API must be fast, secure, support retries, and work with ERP. Returning `200` counts as success."

**Identify at least five missing details** before acceptance can proceed. One possible list:

1. **Business outcome:** how is "meeting sales needs" measured—reservation success rate, manual-fix rate, or latency? What are denominator and window?
2. **Business status:** does creating a reservation return `201 Created`, `202 Accepted` for background work, or another code? Which body fields distinguish processing from reserved?
3. **Input and permission rules:** are schemas, required fields, warehouse codes, SKUs, quantities, and authorization matrices defined?
4. **What "fast" means:** measurement point, load rate, payload size, p95/p99, environment, duration, and error threshold?
5. **What "retry" means:** deduplication by key vs. business ID, post-commit timeouts, key retention TTL, same key with differing payloads?
6. **What "work with ERP" means:** which ERP endpoints, schemas/events, versions, data guarantees, and sync timings apply?
7. **Evidence and owners:** who writes tests, who signs off results, and which report gates release?

A strong criteria set turns those answers into rows with **IDs, preconditions, expected results, metrics, evidence, and approvers**, replacing subjective claims about quality.

## Key Takeaways

**Success criteria** measure how well an integration achieves its business outcomes; **acceptance criteria** verify whether the API contract and implementation behave accurately, securely, reliably, and compatibly under agreed conditions. Both require **explicit scope, metrics, evidence, and ownership**.

When building cross-system contracts, follow the chain: **business needs → success criteria → API behavior → acceptance criteria → test cases & evidence → sign-off decision → post-launch monitoring**. This keeps teams aligned, contains network risks, and proves objectively when an integration truly meets requirements.
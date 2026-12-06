# Recording Design Decisions Along with Selected Assumptions and Trade-Offs

A company runs an e-commerce platform with multiple components: sales channels submit orders to the **Order API**, **Inventory** reserves stock, **Payment** captures payments, **ERP** creates accounting documents, and **CRM** stores customer profiles. When accepting an order, the Order API team must decide whether to call Inventory synchronously before responding, or accept requests first and process asynchronously. Saying only "use a queue for scalability" leaves other teams unaware of which assumptions made that choice right, what had to be traded off, and when to revisit it.

Six months later, Inventory error rates climb, partners ask why `POST /orders` returns `202` instead of `201`, operations does not know where to look up order status, and the ERP team sees duplicate events. Original debates are forgotten, and API docs describe only the endpoints that exist. **The design decision lives in code, yet the reasoning behind it is lost.**

A **design decision record** (commonly structured as an *Architecture Decision Record* — ADR) preserves that context. At minimum, it must answer: **what problem needs solving, which facts and constraints are known, which assumptions remain unverified, what alternatives were weighed, why one option was picked, what is traded away, who owns consequences, and what signals force reconsideration**.

This lesson belongs to the **Designing APIs at Multi-System Boundaries** chapter of module **INTEGRATION_API_FUNDAMENTALS**. The module builds the foundation of APIs as communication contracts between systems—from request–response, exchange data, and HTTP to errors, versioning, compatibility, security, reliability, and performance. Here we focus on **documenting how you arrived at that contract**, rather than merely describing the final artifact.

> **Principle:** A good decision is not necessarily the one with the fewest downsides. It is the choice **best aligned with goals and constraints at a point in time**, supported by **testable assumptions**, **acknowledged trade-offs**, **owned consequences**, and **review triggers**.

All organizations, hostnames, error rates, time budgets, order volumes, and dates below are **hypothetical examples for learning**, not measurements from a real system or fixed recommendations for every API.

## 1. Why Record Reasoning Instead of Only Specifications?

An OpenAPI file might state:

```yaml
paths:
  /v1/orders:
    post:
      responses:
        "202":
          description: Request accepted for further processing
```

Yet it never answers:

- Why choose `202 Accepted` over `201 Created`?
- When Inventory is down, does the API still accept orders?
- Who owns queues, dead-letter handling, and retries?
- When a command can be delivered multiple times, how are duplicate orders prevented?
- Do clients track `status` via polling or webhooks?
- Which clients are impacted by shifting from synchronous to asynchronous?
- What evidence shows this choice improves reliability?
- When must the decision be revised or reversed?

**API specs describe the active contract; decision records explain why that contract was chosen and its consequences.** Both artifacts complement rather than replace each other.

### 1.1. One Decision Has Multiple Readers

| Reader | What They Need from the Record |
| --- | --- |
| Consumers/partners | Behavior, limits, retry duties, and migration impacts |
| API owner | Success criteria, commitment boundaries, compatibility |
| Backend engineers | Inter-service contracts, sync vs. async choices |
| Security reviewers | Trust boundaries, sensitive data, authn and authz |
| SRE/operations | Failure modes, observability, SLOs, playbooks, and owners |
| QA/contract testers | Assumptions needing validation and acceptance criteria |
| Product/business owners | Impact on user experience and business correctness |
| Future maintainers | Why code avoided a seemingly simpler approach |

An ADR should be **concise enough to read in one review session**, yet specific enough that readers need not track down the original authors for critical rationale.

### 1.2. When Should You Write a Dedicated Record?

Write an ADR if a decision exhibits at least one trait:

- Changes a **public contract**: HTTP statuses, representations, error codes, event schemas, pagination, or versions.
- Impacts **multiple teams**, responsibility boundaries, or deployment sequences.
- Involves major trade-offs in latency, availability, consistency, data integrity, or cost.
- Creates **hard-to-reverse commitments**: ID models, systems of record, protocols, data ownership.
- Affects security/compliance: token propagation, PII, auditing, access controls.
- Depends on **unverified assumptions** or an external service.
- Sparked multi-option debate where re-litigating without context must be avoided.

No separate ADR is needed for variable names, comments, or formatting changes that preserve behavior and contracts. Yet **"small line count" does not equal small impact**: flipping `totalAmount` from number to string or dropping `Idempotency-Key` can be a major decision.

## 2. Running Example: Creating Orders Across Multiple Systems

Suppose a sales channel calls:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 729d8e21-5fc0-4a2a-813c-400a4e467ab0

{
  "externalOrderId": "web-1042",
  "customerId": "cus_203",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2}
  ]
}
```

To **confirm the order can proceed**, Order Service needs Inventory to verify stock availability. Payment and ERP run downstream steps afterward. There are at least two designs:

**Option A — synchronous:**

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order API
    participant I as Inventory
    C->>O: POST /orders
    O->>I: Reserve stock (sync)
    I-->>O: Reserved / rejected
    O-->>C: 201 Created or appropriate error
```

**Option B — asynchronous acceptance:**

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order API
    participant Q as Durable queue
    participant W as Order worker
    participant I as Inventory
    C->>O: POST /orders + idempotency key
    O->>Q: Persist accepted command / outbox
    O-->>C: 202 Accepted + operation URI
    Q-->>W: Deliver command (may repeat)
    W->>I: Reserve stock
    I-->>W: Reservation result
    W->>W: Update operation outcome
    C->>O: GET /operations/{id}
    O-->>C: pending/succeeded/failed
```

Both designs can make sense. A is simpler for clients and surfaces outcomes immediately, yet binds request latency and availability to Inventory. B isolates transient outages, yet requires **operation resources, states, retention, idempotency, retries, queue monitoring, and deferred failure handling**.

The ADR explains **why A or B was chosen in this specific context**.

### 2.1. Boundaries and Data Ownership

| Concept | Hypothetical System of Record | Risk If Undocumented |
| --- | --- | --- |
| Orders | Orders | ERP and Orders mint two unmapped IDs |
| Stock and reservations | Inventory | Orders deducts local counts causing stock drift |
| Payments | Payment | Client gets `success` before money settles |
| Customer profiles | CRM or Customer Service | PII duplicated uncontrollably |
| Command admission | Orders/queue | `202` returned before command is durably stored |
| Processing state | Orders operation store | Clients lose outcome visibility after timeouts |

This is a **sample assignment** for thinking through boundaries, not a universal template. Real ADRs must name **actual organizational owners**, including who owns schema/event updates and incident response.

## 3. Distinguish Facts, Constraints, Assumptions, and Opinions

The easiest way an ADR misleads readers is presenting **unverified beliefs as facts**. Classify every premise:

| Category | Example Statement | Required Action |
| --- | --- | --- |
| **Verified fact** | "Under a 7-day load test, Inventory p95 was 450 ms at X RPS" | Cite source, timestamp, environment, and method |
| **Hard constraint** | "Orders must never commit when the token lacks tenant permissions" | Link owner/policy and tests |
| **Business requirement** | "Consumers need order acknowledgment within 300 ms at p95" | Record approver, scope, and SLA/SLO |
| **Assumption** | "Queue can absorb 10× peak load" | Flag unverified; schedule load test |
| **Judgment/opinion** | "Polling is easier to integrate than webhooks for current clients" | Cite survey basis and counter-arguments |
| **Decision** | "Select `202` + operation resource for v2" | Record status, date, and approvers |
| **Open question** | "How long must operation results be retained?" | Assign owner, due date, and unresolved impact |

**An assumption may sound reasonable without being proof.** Document each `assumption` with confidence, verification deadline, and blast radius if wrong, instead of hiding it inside "we all know that..."

### 3.1. Example of Rewriting a Premise

Weak:

> Inventory always responds fast, so synchronous calls won't hurt latency.

Better:

> **ASSUMPTION-INV-01:** Under expected traffic, Inventory reservation p95 stays ≤ 250 ms across 99% of 15-minute windows. No peak load test run yet. If false, `POST /orders` risks breaching its 700 ms budget; SRE and Inventory team will benchmark in a production-like staging setup before rollout sign-off.

The strength here is **observable metrics**, **test method**, **risk**, and **owner**. You do not need this exact ID syntax; what matters is traceability.

### 3.2. Constraints Are Not Solutions

"Never store payment card numbers in Orders" is a **constraint**. "Call Payment API over mTLS" is a **design option** addressing certain security goals. Mixing them causes teams to reject valid alternatives (workload identity tokens, gateways, network segmentation, etc.) that could satisfy the same constraint under policy.

Separate **what must never be violated** from **how you chose to satisfy it**.

## 4. Structure Template for a Decision Record

An ADR need not have a rigid length, yet for multi-system APIs should cover:

| Section | Content to Record |
| --- | --- |
| **ID and Title** | E.g. `ADR-014: Asynchronous Order Creation Acceptance`; avoid vague titles |
| **Status** | Proposed / Accepted / Superseded / Rejected or equivalent |
| **Date and Owners** | Decision date, owner, reviewers/approvers |
| **Scope** | Impacted APIs/versions/operations/systems/tenants/consumer groups |
| **Context** | Problem, actors, current state, failure scenarios |
| **Goals and Non-Goals** | What is optimized vs. explicitly out of scope |
| **Facts and Constraints** | Measurements, regulations, supported existing contracts |
| **Assumptions** | IDs, confidence levels, verification methods, deadlines |
| **Options Considered** | Chosen option and **rejected options**, described fairly |
| **Evaluation Criteria** | Latency, availability, consistency, UX, security, cost, complexity |
| **Decision and Rationale** | What was chosen, why, and under which conditions |
| **Trade-Offs and Consequences** | Benefits, downsides, residual risks, new responsibilities |
| **API Contract Impact** | Statuses, schemas, errors, versions, retries, idempotency, docs |
| **Verification** | Benchmarks, contract tests, threat reviews, rollout gates |
| **Observability and Review Triggers** | Metrics, thresholds, owner, reassessment schedule |
| **References** | OpenAPI revisions, tickets, test runs, related ADRs |

Do not copy an entire OpenAPI spec into the ADR when a versioned contract artifact exists. Instead, **highlight key deltas and link the exact spec revision**. Likewise, never write "see Slack" when key reasoning sits in ephemeral chats people lose access to.

### 4.1. ADR Lifecycle

```mermaid
flowchart LR
    P["Proposed<br/>under review"]
    A["Accepted<br/>approved"]
    X["Superseded<br/>replaced"]
    R["Rejected<br/>not chosen"]
    P -->|"Review + evidence"| A
    P -->|"Fails criteria"| R
    A -->|"Context shifts + new ADR"| X
```

**Rejected** does not mean wasted effort: it documents why options failed, preventing repeating identical debates under identical premises. When an Accepted decision ceases to fit, **write a new ADR and mark the old one Superseded** rather than rewriting history to look infallible.

### 4.2. One Decision, Not an Endless Meeting

"Design the entire e-commerce platform" is too broad for one ADR. Split into reviewable decisions:

- `ADR-014`: Sync vs. async `POST /orders`.
- `ADR-015`: Idempotency strategy for create operations.
- `ADR-016`: System of record for reservations and ordering.
- `ADR-017`: Webhooks vs. polling for completion updates.
- `ADR-018`: External consumer versioning policy.

Related ADRs can cross-link, **must not silently contradict one another without a superseding decision**, and must declare dependencies prior to implementation.

## 5. Write Falsifiable Assumptions

Assumptions matter most when **the future is uncertain**. If assumptions later shift without having been recorded, teams judge past choices as "obviously wrong from the start" even when sound under prior conditions.

### 5.1. Assumption Register

| ID | Sample Problem Assumption | Initial Confidence | How to Verify | If False |
| --- | --- | --- | --- | --- |
| ASS-01 | Inventory p95 ≤250 ms at 100 RPS | Low | Load test and per-dependency telemetry | Sync breaches latency budget |
| ASS-02 | 90% of consumers accept `202` + polling | Medium | Partner surveys and SDK trials | Higher integration/migration cost |
| ASS-03 | Queue supports durable writes and crash replay | Medium | Fault injection tests, verify storage semantics | `202` risks dropping commands |
| ASS-04 | Consumers retry timeouts with identical keys | Medium | Consumer contract tests | Duplicate orders without idempotency |
| ASS-05 | Immediate stock confirmation at intake isn't required | Low | Product/business sign-off | Pending UX rejected by buyers |
| ASS-06 | Inventory API safely handles duplicate reservations | Unknown | Clarify API contract and test | Queue retries double-deduct stock |
| ASS-07 | Operation outcomes can be retained 7 days | Low | Legal, cost, and retry history review | Cannot reconcile older requests |
| ASS-08 | Peak create rate <500/s | Medium | Forecast analysis and load tests | Queue backlog grows, completion SLO fails |

All rates, latencies, and durations above are **synthetic placeholders** illustrating format. In real ADRs, any "Medium" row must cite **sources, evaluators, dates, and steps to raise/lower confidence**.

### 5.2. Modeling an Assumption with Full Lifecycle

```yaml
id: ASS-03
statement: >
  Acknowledging command acceptance happens only after the
  command or outbox record is durably persisted.
status: to-verify
confidence: medium
owner: Orders team
validation:
  method: "Kill process post-commit pre-enqueue and post-enqueue pre-ack"
  environment: "staging with production-equivalent storage/queue"
  passCriteria: >
    Zero acknowledged commands lost; duplicate deliveries
    create zero duplicate business operations.
reviewBy: "Before canary phase"
ifFalse:
  action: "Block 202 in production; finish outbox/recovery"
```

This is a **suggested documentation schema**, not a queue configuration file. Owners and pass criteria must be real; never treat "filling out the table" as completing verification.

### 5.3. Not Every Assumption Is Verified by a Benchmark

- "Consumers accept polling" is a **UX and partner contract** question requiring partner/user confirmation.
- "Queue never drops commands" is a **durability and fault-injection** question, unmeasurable via p95 throughput alone.
- "No PII leaked" requires **data-flow reviews, privacy classification, and security tests**.
- "SLOs fit" requires observation across representative traffic windows, not light smoke tests.
- "Eventual consistency is fine" requires defining **maximum lag or acceptable UX behavior**, never just "eventual works."

Pair each assumption with the **matching verification method**.

### 5.4. Facts Expire Over Time

Measurements from three months ago at 50 RPS cannot prove readiness for 500 RPS today. Record:

```text
Evidence ID: LOAD-INV-2026-11-12
Build: inventory-service build 2026.11.12
Environment: staging, 4 instances, equivalent sizing
Dataset: 100k synthetic SKUs, 100 RPS, 30 minutes
Observed: p50, p95, p99, errors, saturation, timeouts
Limitations: lacks production peak-hour lock contention
Valid until/review trigger: DB/index changes or load >150 RPS
```

Never fill in measurements not yet executed. **Leave unmeasured Evidence IDs as `pending`** to avoid false certainty.

## 6. Establish Decision Criteria Before Picking an Option

Once a team falls in love with queues, they tend to pick "scalability" as the top criterion and award queues full marks. Better to lock **goals and priorities before scoring options**, involving business and operations stakeholders.

### 6.1. Separate Hard Constraints from Optimization Goals

**Hard constraints:**

- Never create two orders when a client retries the same logical operation per policy.
- Never write orders or deduct inventory across wrong tenants.
- Never report `succeeded` without required reservation confirmation.
- Every accepted request's status must remain reconcilable within the committed window.
- Currently supported v1 contracts must not silently break.

**Quality attributes (optimization goals):**

- Low acknowledgment latency.
- High request admission rate during dependency jitter.
- Acceptable completion delay.
- Minimal integration friction for clients.
- Straightforward observability and error recovery.
- Reasonable infrastructure and operational staffing costs.

An option failing a hard constraint **cannot "make up points"** by being faster or cheaper.

### 6.2. Comparison Matrix Without Hiding Downsides

| Criterion | A: Sync Reserve then `201` | B: `202` + queue + operation resource | Notes |
| --- | --- | --- | --- |
| Client simplicity | Strong: one request, early outcome | Weaker: polling/webhooks, pending state | Depends on consumer |
| Ack latency | Coupled to Inventory | Potentially short after durable accept | Do not confuse with completion latency |
| Dependency outage | Requests time out/fail quickly | Buffers short outages if queue capacity permits | Requires backlog bounds |
| Consistency at response | Reservation confirmed before `201` | Incomplete at `202` | Totally different semantics |
| Retry complexity | Client retries + server idempotency | Client, workers, and queue must all be idempotent | B is not "auto exactly-once" |
| Operational burden | Fewer worker/queue states | Adds DLQs, retries, monitoring, state machines | Cost of decoupling |
| Failure recovery | Handle partial failures along call chain | Handle partial failures via async workflow | Distributed failures remain |
| Migration impact | Easier to preserve v1 contract | Breaking if swapping `201` for `202` | Likely requires v2 |
| Peak scaling | Bounded by upstream concurrency | Queue buffers spikes without adding free capacity | Needs capacity planning |
| Audit/observability | Direct request trace | Needs correlation across jobs/events | Both need safe logs/traces |

Never write "B beats A everywhere" or "A is always simple." Sync can involve messy saga compensations; async fits cleanly when business workflows naturally include pending states. **Trade-off soundness depends on actual requirements.**

### 6.3. Weighted Scoring: Helpful Yet Prone to False Precision

A 1–5 scale can structure discussion:

| Criterion | Sample Weight | A | B |
| --- | ---: | ---: | ---: |
| Ack latency | 25% | 2 | 4 |
| Resilience during Inventory faults | 25% | 2 | 4 |
| Consumer simplicity | 20% | 5 | 2 |
| Operations | 15% | 4 | 2 |
| Completion predictability | 15% | 4 | 3 |
| **Illustrative Total** | **100%** | **3.20** | **3.15** |

Score A: \(0.25\times2+0.25\times2+0.20\times5+0.15\times4+0.15\times4=3.20\). Score B: \(0.25\times4+0.25\times4+0.20\times2+0.15\times2+0.15\times3=3.15\).

**Note:** these are rough discussion estimates; a **0.05** gap falls well inside subjective weight and score noise. Real ADRs should preserve reproducible formulas and inputs so totals stay accurate if criteria shift.

Total scores never override acceptance tests or hard constraints. While figures rely on unverified assumptions, label scores **estimates** sensitive to weights. Teams might pick **A** if synchronous response guarantees dominate, or **B** if admission availability and ack latency dominate once queue durability is proven.

### 6.4. Sensitivity Analysis to Spot Dominant Criteria

Ask:

- If Inventory p95 climbs from 250 to 900 ms, does the decision flip?
- If 60% of consumers cannot support polling/webhooks, is B still viable?
- If queues fill up during a 10-minute outage, does B truly preserve availability?
- If queue/worker ops cost doubles, which choice still makes sense?
- If business rules require confirming stock before saying "order created," is `202` acceptable?

A high-quality decision records **which variables could invert the conclusion** instead of merely stating "B is optimal."

## 7. Describe Trade-Offs via Observable Consequences

A "trade-off" is not generic boilerplate like "pro: scalable, con: complex." State **what is gained, what is lost, and who bears the consequences**.

### 7.1. Trade-Off Pattern

```text
Decision: Return 202 after durable command persistence; reserve stock asynchronously.
Gained: Removes Inventory wait from ack latency; buffers brief Inventory slowdowns.
Lost: No immediate reservation outcome; clients must handle pending states and reconcile.
Risks: Queue backlogs, duplicate deliveries, stranded tasks, stale operation statuses.
Impacted: Consumer v2, Orders workers, Inventory, SRE, support team.
Mitigations: Idempotent workers, outbox, bounded backlog, DLQ, status endpoint, runbook.
Measures: ack p95, completion p95/p99, oldest backlog age, duplicate-prevention rate.
Reversal trigger: Completion SLO breached or consumer adoption misses targets.
```

### 7.2. Dimensions to Check in Multi-System Integrations

| Dimension | Typical Trade-Off |
| --- | --- |
| **Latency** | Sync calls slow responses yet yield immediate outcomes; async splits ack from completion |
| **Reliability** | Queues reduce temporal coupling yet raise message recovery complexity |
| **Consistency** | Eventual consistency demands intermediate states, reconciliation, and clear UX |
| **Compatibility** | Changing statuses/schemas/retries breaks clients regardless of cleaner backends |
| **Security** | Forwarding user tokens across services risks leaks; workload identity reduces that yet needs explicit delegation audits |
| **Observability** | Async demands trace context, operation IDs, and temporal correlation |
| **Cost** | Queues, workers, storage, DLQs, monitoring, and support all carry real costs |
| **Evolvability** | Canonical models prevent coupling yet require owned adapters/mappings |
| **Operations** | Retries and backpressure add resilience yet can overload systems if misconfigured |
| **Partner burden** | Polling/webhooks shift work onto consumers and lengthen onboarding |

### 7.3. Never Use "Exactly-Once" Labels Instead of Explanations

Message brokers vary in delivery and processing semantics. Even when infrastructure advertises "exactly-once," **cross-service/cross-DB business side effects** still need idempotency, transaction boundaries, deduplication, and reconciliation.

Write specifically:

> Workers may receive the same command multiple times; Orders uses unique business operation IDs and idempotent state transitions to guard order creation. Inventory reservations pass a stable key where Inventory supports it; otherwise reconciliation/compensation handles duplicates.

That is actionable and testable, unlike "we use Kafka/RabbitMQ so it's exactly-once."

## 8. Complete Sample Record: ADR-014

The example below represents a **hypothetical approved lesson decision**, not a real company's product or architecture.

### 8.1. Title, Scope, Decision Makers

```yaml
id: ADR-014
title: "V2 Order Creation via Durable Acceptance and Asynchronous Processing"
status: Accepted
decisionDate: "2026-11-27"
owner: "Orders API owner (illustrative role)"
reviewers:
  - "Inventory owner"
  - "SRE owner"
  - "Security reviewer"
  - "Consumer integration representative"
scope:
  api: "Orders API"
  contract: "POST /v2/orders, GET /v2/operations/{operationId}"
  affects:
    - "Orders service"
    - "Inventory service"
    - "Consumer v2"
  excludes:
    - "Payment card processing flows"
    - "Changes to supported /v1/orders contracts"
```

### 8.2. Context and Problem Statement

V1 returns `201` once Orders receives an Inventory reservation outcome. Periodically, Inventory suffers transient errors or latency spikes, forcing sales channels to wait or retry. For v2, business stakeholders accept separate **received** and **confirmed/rejected** states provided consumers get clear status visibility.

Goals:

- Confirm **durable acceptance** within published ack latency budgets.
- Never lose accepted commands, even on crashes right after `202`.
- Never create duplicate orders/reservations on retries or message redeliveries.
- Expose clear contracts telling consumers when commands are pending, succeeded, or failed.
- Keep v1 operational through its published support window.

Non-goals:

- Does not promise instant completion after `202`.
- Does not change Inventory's SLA without separate agreement.
- Does not resolve all Payment/ERP partial failures in this single decision.

### 8.3. Constraints and Assumptions

**Constraints:**

- Every accepted command exposes a permission-checked operation ID.
- Never return `202` before durable acceptance commits.
- Consumer bearer tokens must never persist raw in queue payloads; workers use policy-scoped service/workload identities.
- All terminal states carry explicit semantics, with stable error codes on failures.
- V1 must never silently switch `201` to `202`.

**Unverified assumptions:** queue/outbox durability, 500 create/s peak load, consumer acceptance of polling, and Inventory idempotent reservations. All must be verified prior to production rollout (see `ASS-03/05/06/08`); never infer verification from the ADR's Accepted status.

### 8.4. Options Considered

**A. Fully synchronous.** Keep `201` after successful reserve. Simple for clients, yet request latency and failure modes couple directly to Inventory; post-commit timeouts still require idempotency/reconciliation.

**B. Durable accept + async worker (selected).** `202` after durable command/outbox commit, dispatch via queue, worker executes, operation resource exposes status. Adds state machines, retention, backpressure, DLQs, and consumer migration.

**C. Fire-and-forget without persisted state.** Return `202` right after best-effort enqueue with no operation resource. Rejected because **accepted commands lack reconcilable/recoverable state** and consumers lack outcome visibility.

**D. Keep v1 synchronous and add optional `Prefer: respond-async` on the same endpoint.** Viable if contracts specify exact negotiation, yet multiplies response variants, caching rules, and client edge cases; deferred to avoid ambiguity on v1.

### 8.5. Decision

> For **`POST /v2/orders`**, the server authenticates/authorizes and validates input, then persists an **operation resource** and durable command/outbox record inside an appropriate transaction boundary. Only after durable acceptance is confirmed does the server return **`202 Accepted`** with `Location: /v2/operations/{operationId}`. Workers execute Inventory calls compatibly with at-least-once delivery and idempotency. Consumers use GET operation or approved callbacks for final outcomes; `202` does not mean the order is confirmed.

"Appropriate transaction" must be implemented and tested: if queue and database lack shared transactions, use a **transactional outbox or evidenced durability protocol** to prevent "returned `202` yet command lost." Never write "ensures durability" without naming the mechanism.

### 8.6. Expected HTTP Contract

```http
POST /v2/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: d668f1c2-33d7-40e9-8aaa-c01f476390a3

{
  "externalOrderId": "web-2042",
  "customerId": "cus_203",
  "items": [{"sku":"SKU-ABC123","quantity":2}]
}
```

```http
HTTP/1.1 202 Accepted
Location: /v2/operations/op_9420
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_9420",
  "status": "pending",
  "statusUrl": "/v2/operations/op_9420"
}
```

```http
GET /v2/operations/op_9420 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_9420",
  "status": "succeeded",
  "resource": {
    "type": "order",
    "id": "ord_2042",
    "url": "/v2/orders/ord_2042"
  }
}
```

`GET /operations/{id}` returns `200` because it **reads the operation resource**; JSON `status` carries the workflow state. Failed operations may still return `200` on GET operation with a stable error descriptor; once expired past retention, return `404` or `410` per policy. Document all statuses thoroughly in OpenAPI and contract tests.

### 8.7. Positive, Negative Consequences, and Residual Risks

**Positive:** ack no longer waits on Inventory reservation; consumers gain a trackable operation URL; work survives worker crashes when durability assumptions hold.

**Accepted trade-offs:** introduces a pending state into user experience; total order creation duration may increase; consumers must implement polling/backoff or webhooks; operations require storage and retention; SRE operates queues and DLQs.

**Residual risks:** non-idempotent Inventory APIs, queue growth during prolonged outages, two different keys targeting the same business order ID, stranded states, worker crashes post-side-effect pre-ack. The ADR does not pretend to eliminate all of these—it **assigns mitigations and rollout gates** to each.

### 8.8. Acceptance / Rollout Gates

| Gate | Illustrative Test Target | Role Owner |
| --- | --- | --- |
| Durable acceptance | Kill/crash pre- and post-commit: zero accepted commands lost | Orders/SRE |
| Idempotency | Client retries + duplicate queue deliveries create no extra orders | Orders/Inventory |
| State machine | Pending → succeeded/failed; no unalerted permanently stuck states | Orders |
| Security | Tenant A cannot view Tenant B's operations/orders | Security/Orders |
| Consumer | Reference SDK handles `202`, polling, retries/backoff, outcomes | Integration team |
| Queue capacity | Peak-load backlog/oldest age stays within agreed bounds | SRE |
| Compatibility | V1 obeys old contract; v2 has dedicated OpenAPI/guides | API owner |
| Operational playbook | DLQ/reconciliation/incident owners clearly defined | Operations |

These are **measurable gates**, not claims that tests already ran. Until mandatory gates pass, "Accepted" design status never implies "Released."

### 8.9. Review Triggers

- Ack p95 exceeds product-approved targets across a meaningful window.
- Operation completion p99 climbs or oldest backlog age breaches budget.
- Accepted commands lack terminal outcomes past operational limits.
- Consumer adoption/polling costs exceed support budgets.
- Inventory API changes to support fast, stable synchronous reservations.
- Queue/operation storage or on-call burden exceeds approved thresholds.

**ADR review triggers prompt re-evaluation**; they do not blindly roll back architecture on transient metric blips. Emergency actions belong to incident/change management with data-safety verification.

### 8.10. Summary of the Sample ADR

The ADR connected **context → assumptions → alternatives → decision → contract impacts → risks → tests → review triggers**. That is an actionable decision record; keeping only "picked queue because better" leaves future maintainers unable to defend or revise the choice.

## 9. Documenting Idempotency and Retry Decisions Separately

An "async" decision is unsafe without explicit duplicate handling. Idempotency often warrants **its own ADR** because it spans API contracts, databases, queues, and downstream services.

### 9.1. Questions an Idempotency ADR Must Answer

| Question | Example Design Options |
| --- | --- |
| What defines operation identity? | `(tenant, endpoint/operation, idempotencyKey)` |
| Key scope? | Per caller/tenant vs. global; per API version vs. cross-version |
| Request fingerprint? | Canonical fields/semantics vs. raw bytes; normalization rules |
| Retention? | E.g., 48 hours or 7 days based on business retry windows |
| Replay behavior? | Return saved outcome, headers, and status per policy |
| Same key, different payload? | `409 IDEMPOTENCY_KEY_CONFLICT`, zero new side effects |
| Concurrent same-key requests? | Claim atomically; one executes, others wait/replay/in-progress |
| Downstream duplicate deliveries? | Reservation/event consumers enforce independent idempotency |
| After retention expires? | Key reusable vs. consumer must reconcile via business ID |
| Distinguish retries from new orders? | Roles of fresh keys vs. external business IDs |

Never write just "use an idempotency key." **Timed-out requests may have committed**, keys differ from business uniqueness, and queues redeliver messages.

### 9.2. Sample Rationale Snippet in an ADR

```text
ADR-015 — Using Idempotency-Key on POST /v2/orders
Status: Proposed
Decision candidate:
  Persist operation outcome keyed by tenant + logical operation + key,
  verifying canonical fingerprint before re-accepting.
Assumptions:
  Clients reuse the same key across all retries of one logical attempt.
  Canonical input sets follow stable rules across supported versions.
Benefits:
  Enables recovery from lost responses without duplicating orders.
Trade-offs:
  Requires storage/retention, atomic concurrency claims, replay schemas, cleanup.
Rejected option:
  Relying solely on externalOrderId uniqueness and returning 409 on every retry,
  because clients would not retrieve the original attempt's outcome.
Risk:
  Schema migrations altering fingerprints could reject legitimate retries as conflicts.
Validation:
  Same key/same payload, same key/different payload,
  timeout-after-commit, concurrent same-key, worker redelivery.
```

Alternatives include client-pre-generated operation IDs or business deduplication keys; evaluate against partner contracts and risks rather than copying one template everywhere.

### 9.3. Outcome Retention Boundaries

Suppose the server retains idempotency outcomes for **48 hours** while a consumer's offline device stays disconnected **72 hours**. Retrying after 72 hours with the old key looks like a brand-new request and risks creating a second order unless business uniqueness blocks it. This is a **retention assumption risk**, requiring:

- Data on consumers' maximum retry windows.
- Key expiry policies and post-expiry reconciliation instructions.
- Storage/cost sizing against throughput.
- Contract migration notes if retention changes.

**48 hours is an example**, not an HTTP or idempotency standard. Good decisions record **why that duration suffices** and when to revisit it.

## 10. Documenting Data Ownership and Consistency Decisions

An API can succeed at HTTP yet fail business correctness if two systems **simultaneously claim authoritative ownership**. For example, Orders and ERP both store `paymentStatus` yet update at different times.

### 10.1. System-of-Record Decision

```yaml
id: ADR-016
title: "Inventory Is the System of Record for Stock Reservations"
status: Proposed
decision:
  authority: "Inventory owns reservation state"
  ordersResponsibilities:
    - "Store returned reservationId"
    - "Store linked operation state"
    - "Never compute or deduct stock availability locally"
alternatives:
  - "Orders caches stock locally and deducts directly"
  - "Shared database where Orders writes reservation rows directly"
consequences:
  positive:
    - "Single clear ownership boundary; prevents dual stock deductions"
  negative:
    - "Adds runtime dependency and requires reconciliation when messages fail"
assumptions:
  - "Inventory provides explicit reservation identities and semantics"
  - "Reservation outcomes remain queryable/replayable across retries"
verification:
  - "Contract test for duplicate reservations"
  - "Fault injection between Orders updates and Inventory"
```

This is a **data governance decision**, not permission for multiple services to share a database. Real owners, protocols, and transaction boundaries require alignment among affected teams.

### 10.2. Strong Consistency vs. Eventual Consistency

| Option | Pros | Costs / Risks | What to Record in ADR |
| --- | --- | --- | --- |
| Read-after-write in one database | Easy to observe fresh writes on that source | Tighter coupling/latency at scale | Transaction scope, isolation, read paths |
| Sync query to authoritative source before responding | Response reflects live state at call time | Coupled to authoritative availability/latency | Timeout/error semantics |
| Eventual consistency via events | Cuts temporal coupling, distributes data | Stale reads, event reordering, replays | Freshness bounds, transitions, reconciliation |
| Snapshots/materialized views | Fast queries, shields source systems | Staleness lag and refresh overhead | Snapshot timestamps, staleness indicators |

"Eventual consistency" does not mean **data updates within 1 second automatically**. If a freshness SLO is required, state exact numbers and measurement methods. Without a bound, inform clients **stale data is possible** and design workflows never depending on unpromised ordering.

### 10.3. Order State Across Services

Illustrative operation state machine:

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> processing
    processing --> succeeded: reservation confirmed
    processing --> failed: permanent business rejection
    processing --> pending: retryable dependency error
    pending --> expired: policy-specific deadline
    succeeded --> [*]
    failed --> [*]
    expired --> [*]
```

This is a **conceptual state machine**, not a production spec: in real implementations, transitions like `processing → pending` require attempt/backoff bounds so they never loop infinitely. Likewise, `expired` never permits deleting operations without reconciling side effects.

ADRs should state:

- Which states are terminal and how long they persist.
- Who mutates states, ordering, and concurrency controls.
- When to retry, permanently fail, or escalate to manual review.
- How stranded operations are detected and recovered.
- How consumers interpret and display `pending`, `failed`, and `succeeded`.
- Tenant/consumer permissions to view states.

### 10.4. Partial Failures Are a Design Fact, Not a Rare Edge Case

A workflow can encounter:

```text
Orders: command accepted
Inventory: reserve succeeded
Orders: worker crashed before recording result
Queue: message redelivered
Inventory: duplicate request received
```

An ADR saying only "the queue guarantees processing" while ignoring this sequence leaves double-reservation bugs open. Decide:

- Does Inventory reservation support idempotency keys or lookups by business operation ID?
- Can Orders reconcile succeeded-yet-unrecorded results?
- Which system coordinates compensation when reserve succeeds yet payment fails?
- Without cross-system rollback, what exact recovery applies?

**Do not label every async workflow a saga automatically.** If choosing a saga, specify orchestration/choreography, compensating actions, failure semantics, and irreversible states.

## 11. Documenting Security Decisions at Trust Boundaries

Multi-system ADRs should specify **which identities** cross each boundary—often a major trade-off hidden inside "service A calls B" arrows.

### 11.1. Common Identity Options

| Option | When to Consider | Risks to Document |
| --- | --- | --- |
| Forward user access token | When downstream is a resource server with matching audience/delegation | Wrong token audience, queue/log exposure, overly broad scopes |
| OAuth token exchange/delegation | When a service calls another on user's behalf with narrowed scopes | Token service infrastructure, actor/scope mapping complexity |
| Service/workload identity | M2M operations within bounded service privileges | Must pass/audit original actor context separately; avoid broad privileges |
| Workload mTLS | Authenticate connections/identities via certificates | Cert lifecycles, rotation, permission mapping |
| Partner API keys | Simple M2M integrations where policy allows | Easily copied keys, weaker rotation/scoping/audits if misused |

Never assume forwarding client access tokens to every downstream service is safe. Tokens may be scoped strictly to **Order API's audience**, not Inventory. Especially **never embed raw bearer tokens, client secrets, or API keys inside queue payloads or event logs** for workers to reuse hours later.

### 11.2. Sample Identity Decision in an ADR

```text
Decision candidate: Workers use workload identity scoped to reserveStock;
raw client access tokens are never stored in durable commands.
Authenticated user identity: persist minimal actor reference per policy;
server checks permissions at intake and re-verifies required conditions at execution.
Assumption: Inventory accepts service authorization bound to tenant/context.
Trade-off: Simplifies secret lifecycles in queues, yet requires
"on behalf of" auditing and anti-confused-deputy guards.
Mitigation: Least-privilege scopes, tenant binding, key rotation, object-level authz.
Verification: Cross-tenant tests, replays, stale authorization, token expiry.
```

**Permissions at intake** and **permissions when executing an hour later** can diverge. The ADR must state semantics: should an accepted operation finish if the user's permissions are revoked mid-flight? That depends on business/compliance rules, with no one-size-fits-all answer.

### 11.3. Audits Are Not Debug Logs

To prove who ordered what, audit records may capture actor, action, target, timestamp, outcome, and correlation per policy. They require stricter retention, integrity, and access controls than application logs. Avoid "just log full request bodies for debugging," which leaks PII and tokens.

Document **why the audit event model was chosen** and who controls access—never just "turn on verbose logging."

### 11.4. Security Assumptions Can Invalidate Options

Suppose an integration expects partners to hold a **client secret**, yet the real caller is a public mobile app unable to protect secrets. That is not a minor trade-off, but a **broken architectural premise**: switch to another flow (e.g., authorization code + PKCE or a backend intermediary per threat model).

If an option breaks a security constraint, never compensate with performance points.

## 12. Documenting API Contract and Compatibility Impacts

Many ADRs say only "move to event-driven" without detailing **what consumers observe**. For API design, concrete impact analysis is mandatory.

### 12.1. Decision Impact Table

| Contract Surface | Before (illustrative v1) | After (proposed v2) | Impact on Consumers |
| --- | --- | --- | --- |
| `POST /orders` status | `201 Created` once order exists | `202 Accepted` once durable command stored | **Breaking** on same version; split to v2 |
| Success body | `OrderResponse` | `OperationResponse` with pending status | SDKs/parsers need updated models |
| `Location` | Order URI | Operation URI | Consumers must not assume it points to an order |
| Follow-up | GET order | GET operation, then GET order on success | Adds polling/UX states |
| Retries | Idempotency on create order | Idempotency on accepted command/outcome | Needs fingerprint/retention rules |
| Error responses | v1 4xx/5xx | Immediate 4xx rejections; async job failures post-`202` | Separate intake rejections from async outcomes |
| Timeouts | Outcome may have committed | Accepted/unknown depending on timeout point | Must reconcile, never mint fresh keys |
| Versioning | v1 | v2 alongside supported v1 per policy | SDK and doc migrations |
| Security | Caller token to Orders | Token at ingress, separate worker identity | No tokens persisted in queues |
| Observability | Request trace | Request + async operation correlation | Support needs operation IDs |

Even when a backend choice leaves public wire contracts untouched, explicitly record **"no change"** and how tests prove it stays transparent to consumers.

### 12.2. Distinguish Acknowledgment from Completion

`202 Accepted` indicates only that the request was accepted for processing and has not completed per published semantics. **It does not mean server processing succeeded.** In this lesson, the decision **adds a specific commitment** to persist commands durably before returning `202`; that is an API contract/implementation choice, not an automatic HTTP guarantee.

Clients used to `201` + order ID must change from:

```text
POST -> 201 + order ID -> display created
```

to:

```text
POST -> 202 + operation ID -> pending
  -> GET /operations/{id} with backoff
  -> succeeded: fetch order ID
  -> failed: read business error and next steps
```

The ADR must clarify "pending" UX: the order was received for processing, **not yet confirmed**. Changing meaning without updating consumer UIs makes false promises to buyers.

### 12.3. Versioning Is a Tool, Not an Automatic Excuse

You can use `/v2/orders`, media-type versioning, or version headers depending on routing, caching, SDKs, partner adoption, and v1 support policies. Adding v2 still requires migration plans, concurrent v1/v2 support, and cross-version idempotency/business uniqueness if sharing an order store.

**Never spin up v2 just to dodge explaining breaking changes**; document what changed, why, and how consumers migrate.

### 12.4. Event Schemas and Unknown Fields

When notifying completion via webhooks, document whether clients use polling, webhooks, or both:

- Polling: client-driven, easy retries, increases GET traffic and outcome-detection latency.
- Webhooks: near-real-time notifications, yet receivers need public endpoints, auth/signatures, dedup, retries, and out-of-order handling.
- Both: flexible, yet increases operational load and duplicate notification handling.

Design webhooks to be **at-least-once compatible**: event IDs, signature checks, timestamp/replay guards, and idempotent consumers. When renaming or retyping event fields, version and run consumer-driven contract tests; never assume adding enum values is non-breaking.

## 13. Documenting Timeout, Retry, Load, and Operational Budgets

Clean architecture diagrams rarely show **latencies, load limits, or retry budgets**. ADRs should quantify parameters with units and cite sources.

### 13.1. Latency Budget for a Synchronous Chain

Suppose Option A's end-to-end latency breaks down as:

```text
Ingress/gateway              ~ 20 ms
Auth + validation            ~ 30 ms
Orders database              ~ 40 ms
Inventory reserve            ~ 250 ms (assumed)
Serialization + network      ~ 20 ms
--------------------------------------
Typical estimated total      ~ 360 ms
```

This is **not an exact p95 calculation**. Summing component p95s does not yield end-to-end p95 due to distributions, correlations, and parallelism. Use **illustrative budgets to spot dominant dependencies**, then **measure end-to-end p95/p99** under real load.

### 13.2. Impact of Simultaneous Retries

If 1,000 requests/s encounter Inventory errors and each retries three times, upstream load surges dramatically:

```text
1,000 logical requests/s
* (1 initial attempt + up to 3 retries)
= up to 4,000 dependency attempts/s
```

This figure is a **simplified ceiling** ignoring backoff, jitter, early successes, retry budgets, timeouts, and concurrency. It illustrates **retry storm** risk rather than forecasting exact traffic.

ADRs must specify:

- Retryable vs. non-retryable errors (e.g., 4xx validation errors normally never retry).
- Max attempts, exponential backoff/jitter, and overall deadlines.
- Circuit breakers/bulkheads where needed.
- Idempotency prior to retrying to prevent duplicate side effects.
- How overload/queue buildup is detected.
- Retry ownership boundaries across client, gateway, service, and worker—avoiding layered attempt multiplication.

### 13.3. Backlogs in Asynchronous Options

Suppose incoming creates hit **500 commands/s** while workers sustain **400 commands/s**:

\[
\Delta B = \lambda-\mu=500-400=100\ \text{commands/s}.
\]

Without admission control, after 1 hour the backlog reaches roughly:

\[
B(3600)\approx100\times3600=360{,}000\ \text{commands}.
\]

This assumes constant arrival/service rates, no retries/priorities/other consumers, and unbounded queues. It **proves queues do not create processing capacity**. ADRs must define:

- Backlog bounds by count, bytes, and command age.
- Full-capacity responses: `429`/`503`/backpressure per API contract instead of endless `202`s.
- Completion SLOs and autoscaling triggers.
- DLQ/retry/poison-message handling.
- TTL/retention and reconciliation of accepted commands.

### 13.4. Record Uncertainty Alongside Numbers

Never write:

> Using a queue guarantees 99.99% availability.

Write instead:

> **Hypothesis:** A durable queue decouples the ack path from Inventory availability, reducing `POST` errors during brief outages. End-to-end availability is unmeasured yet; acks still depend on auth, Orders DB/outbox, and queue admission. SRE will track 5xx rates, durable-accept success, backlogs, and completion rates during canary. Do not claim 99.99% without defined SLOs, windows, and measurements.

Separate **acknowledgment availability** from **business completion rate**. Accepting 99.9% of commands while completing only 70% is not a reliable system regardless of `202` success rates.

## 14. Defend Decisions with Evidence—and State Its Limits

Credible ADRs combine **measurements**, **tests**, **consumer interviews**, **security reviews**, **legal mandates**, and **operational rationale**. Technical choices need not wait on months-long research, yet must clearly separate existing proof from missing proof.

### 14.1. What Is an Evidence Register?

| Evidence ID | Type | What to Record | Limitations |
| --- | --- | --- | --- |
| EVD-001 | Load test | Build, RPS, concurrency, dataset, p50/p95/p99, error rates, duration | Staging never matches production identically |
| EVD-002 | Fault injection | Worker kills, network timeouts, retries, duplicate deliveries | Cannot exhaustively cover every crash |
| EVD-003 | Consumer feedback | Which consumers accept polling/webhooks, SDK versions | Partner sample may skew |
| EVD-004 | Security review | Threats, credential scopes, token/tenant isolation | Reviews do not prove zero vulnerabilities |
| EVD-005 | Operations cost | Queue/storage/ingestion/alert/support effort | Pricing and traffic can shift |
| EVD-006 | Incident analysis | Past Inventory timeouts, backlogs, recovery history | Past outages don't predict every future outage |
| EVD-007 | Contract verification | Provider/consumer tests and schema diffs | Doesn't prove full business semantics |

Cite **immutable versioned artifacts, hashes, or run IDs** whenever tools permit; avoid linking live dashboards whose metrics expire in weeks.

### 14.2. Never Attach Fake Precision to Estimates

Claiming "Option B cuts latency by 63.7%" from one 10-request test is meaningless. Write:

```text
Hypothesis: B reduces ack p95 vs. A when Inventory runs slow.
Evidence: pending controlled load test at 100/300/500 RPS.
Metric: ingress ack latency p95/p99; completed operations p95/p99 separately.
Pass criteria: defined by product/SRE prior to execution.
Limitations: staging topology differs from production; client WAN unsimulated.
Decision confidence before test: medium-low.
```

Never pick thresholds retroactively after seeing numbers just to let your favorite option "pass." If acceptance criteria change, document why and who approved.

### 14.3. Distinguish Supportive Tests from Counter-Example Checks

A stress test showing queues survive worker kills is valuable, yet **does not prove full retry semantics** across varying broker redelivery, database commit, and downstream side-effect timings.

A thorough ADR includes a **failure matrix**:

```text
F1. Crash before durable acceptance -> no 202, client may retry.
F2. Crash post-DB/outbox commit pre-202 -> client times out; retry same key retrieves outcome.
F3. Crash post-202 pre-enqueue -> outbox recovery enqueues command.
F4. Worker crash pre-Inventory side effect -> message redelivered.
F5. Worker crash post-Inventory success pre-local state update -> dedup/reconciliation.
F6. Operation succeeded yet notification fails -> polling still retrieves outcome.
F7. Consumer retries webhook delivery -> zero duplicate side effects.
F8. Storage/queue full -> API halts admission per policy, no fake 202.
```

**This is a proposed test list**, not a claim Option B meets these guarantees prior to implementation and testing.

## 15. Decisions Need Accountable Owners, Not Just Authors

An architect-signed ADR omitting who operates queues, fields support tickets, or handles incidents misses the core of multi-system design.

### 15.1. Implementation Responsibility Table

| Work Item | Sample Accountable Owner | Collaborators |
| --- | --- | --- |
| OpenAPI v2 and migration guide | Orders API owner | SDK/consumer teams |
| Idempotency outcome store | Orders backend | Database/SRE |
| Outbox/queues and retry policies | Orders backend/SRE per split | Platform team |
| Inventory reservation semantics | Inventory owner | Orders |
| Tenant authz and workload identity | Security/Orders | IAM/platform |
| Operation status & retention | Orders backend | Product, legal/data governance |
| Completion metrics, backlog alerts | SRE | Orders/Inventory |
| Consumer migration | Integration owner | Partners/SDK owners |
| Business sign-off on pending UX | Product owner | CS/support |
| Partial-failure reconciliation | Domain owner | Orders, Inventory, Payment |

In real projects, assign **one clear accountable person or team per row**, never "all relevant teams" where nobody acts.

### 15.2. RACI Is a Tool, Not the Goal

Use Responsible/Accountable/Consulted/Informed where helpful, avoiding:

- Multiple **Accountables** on one item with no tie-breaker.
- Skipping security reviewers until after locking token flows.
- Handing queues/retention to SRE only after launch.
- Notifying consumers only once responses change and SDKs break.

Record **who is consulted beforehand**, **who approves**, **who verifies**, and **who goes on-call**.

### 15.3. Record Legitimate Dissent

A decision may pass even while consumer teams worry about polling. Never erase objections to fake unanimous consensus. Record:

```text
Dissent: Partner Integration team notes polling complicates SDKs
and risks GET traffic spikes.
Resolution: Add operation status endpoint with Retry-After/backoff guidance,
sample SDKs, and pilot gates. If pilot fails acceptance,
decision returns to review before public rollout.
```

Document **resolution conditions** instead of personalities or blame. Preserving balanced perspectives helps future readers understand why a non-unanimous choice made sense.

## 16. Lifecycle: Approved, Implemented, Evaluated, and Superseded

### 16.1. "Accepted" Differs from "Implemented"

An architecturally approved proposal might not yet be:

- Deployed across all services.
- Enabled for all tenants.
- Published in OpenAPI v2 and matching SDKs.
- Passing load/fault-injection tests.
- Migrated across consumers.

Track two separate statuses:

```yaml
decisionStatus: Accepted
implementationStatus: Pilot
rollout:
  enabledFor: "Approved pilot consumer cohort"
  nextGate: "Contract tests + backlog/recovery tests"
  rollbackPlan: "Disable v2 admission; never delete pending accepted operations"
```

Sharing one status for both decision and deployment tricks operators into assuming work is live merely because the ADR passed review.

### 16.2. When to Update an Existing ADR vs. Write a New One?

**Safe to append to the existing ADR:**

- Links to test runs and fresh measurements.
- Implementation status, assignees, follow-up tasks.
- Typos or wording clarifications preserving meaning.
- Re-review dates and assumption verification results.

**Create a new ADR with explicit history when:**

- Reversing the chosen option.
- Changing `202`/operation contracts to synchronous `201`.
- Moving systems of record from Inventory to Orders.
- Altering ID/key retention policies affecting consumers.
- Changing auth protocols or trust boundaries in security-relevant ways.
- Shifting thresholds/constraints enough to invalidate initial approval conditions.

Old decisions are not "wrong so delete them"; they are useful history. Link `supersededBy: ADR-028` bidirectionally so readers trace **how assumptions evolved**.

### 16.3. Review Triggers Need Actions and Owners

```yaml
reviewTriggers:
  - signal: "operation_oldest_age exceeds agreed threshold"
    owner: "Orders SRE"
    action: "Evaluate capacity/backlogs; revisit async admission"
  - signal: "consumer migration blocked"
    owner: "Integration owner"
    action: "Review version support and alternative interfaces"
  - signal: "security policy changes for delegated operations"
    owner: "Security reviewer"
    action: "Re-threat-model worker identity and audit context"
```

Fill in exact numeric thresholds once product/SRE measure and agree—avoid vague alerts like "too slow" that never fire deterministically.

### 16.4. Rollback Is Not Undoing Everything

Once v2 accepts commands and writes operations to the DB, "disabling the v2 route" cannot safely wipe pending operations or stock holds. ADRs must specify:

1. Halting **new command intake** per policy.
2. Continuing to process or reconcile **already-accepted commands**.
3. Keeping the status endpoint available throughout committed retention.
4. Preserving historical data and idempotency outcomes.
5. Notifying consumers and handling overdue pendings.

Rehearse rollback plans against **live in-flight data**, not just "redeploy old binary."

## 17. Keep ADRs Aligned with Code, OpenAPI, and Tests

Once Accepted, all artifacts must tell one coherent story:

```mermaid
flowchart TD
    A["ADR: choice, assumptions, trade-offs"]
    O["OpenAPI: paths/statuses/schemas/errors/security"]
    I["Implementation: server/worker/outbox"]
    T["Tests: provider/consumer/fault/load"]
    D["Docs: migration/onboarding/runbooks"]
    M["Metrics: outcomes, latency, backlogs"]
    A --> O
    A --> I
    A --> T
    A --> D
    A --> M
    O <--> T
    I <--> T
    M -->|"review evidence"| A
```

### 17.1. Link Requirements to Verification

| Decision Requirement | Contract Evidence | Proving Test |
| --- | --- | --- |
| `202` only after durable accept | OpenAPI v2 + command durability semantics | Kill process around outbox/ack |
| Operations queryable | `GET /operations/{id}` response/status schema | POST→GET, pending→terminal |
| Zero duplicate orders | Idempotency contract | Retry/duplicate/concurrency tests |
| Tenant A cannot read operation B | Security policy | Cross-tenant negative tests |
| No tokens stored in queues | Threat model/data classification | Secret scan in queues/logs |
| Inventory failures surfaced | Error/state transition model | Timeout/permanent failure fault injection |
| V1 stays unbroken | Pinned OpenAPI v1 | Consumer contract regressions |
| Backlog stays within budget | SLO/capacity criteria | Load soak, saturation, admission tests |

When tests fail, distinguish **implementation bugs**, **broken assumptions**, and **outdated decisions**. Never weaken acceptance tests just to fit buggy code if doing so violates approved goals.

### 17.2. One Contract Change Can Require Multiple Test Types

For shifting `POST` from `201` to `202`:

- **Schema diffs** catch status/response shifts.
- **Provider contract tests** check `202`, `Location`, error payloads, and durable acceptance.
- **Consumer contract tests** prove SDKs handle `pending`/polling.
- **Fault injection** proves zero accepted commands are lost.
- **Security tests** verify operation resources stay tenant-isolated.
- **Performance/load tests** prove ack and completion budgets.
- **Observability tests** verify trace/operation IDs span requests and workers.

**Running only one test category leaves trade-offs unprotected.**

### 17.3. Match Evidence Rigor to Lifecycle Status

| Status | Minimum Reasonable Evidence |
| --- | --- |
| Proposed | Problem, options, assumptions, verification plan |
| Accepted | Rationale, owners, hard constraints, review/rollout gates |
| Implementing | Artifact IDs, test coverage, rollout plan, migration dependencies |
| Pilot | Test results, telemetry, consumer feedback, incident notes |
| Production | Contract release link, operational runbooks, alerts, ownership |
| Superseded | Replacement ADR, reason for change, migration status, effective date |

These are **governance suggestions**, not rigid bureaucracy. Small teams can use a single Markdown file and PR reviews; large orgs integrate tickets and approvals. What matters is **trustworthy information and traceability**, not paperwork volume.

## 18. Anti-Patterns That Make ADRs Useless

### 18.1. "We Chose X Because X Is Best"

Missing criteria, environment context, alternatives, and trade-offs. Readers never learn "best for whom, and under what conditions."

**Fix:** document Options A/B/C, hard constraints, weighted criteria if useful, and reversal conditions.

### 18.2. Treating Assumptions as Proven Requirements

"Inventory is always available" with zero SLOs or measurements.

**Fix:** assign assumption IDs, confidence, sources, owners, review dates, and contingency plans.

### 18.3. Listing Generic Cons with No Owners

"Async is more complex" without assigning queue backlogs, DLQs, and reconciliation.

**Fix:** convert every major downside into **risk + mitigation + owner + test/metric**.

### 18.4. Diagrams Omitting Failure Paths

Showing only request → queue → success while hiding post-commit crashes, retries, duplicates, and worker timeouts.

**Fix:** add failure matrices, state machines, and recovery semantics. Never draw an "error handling" arrow without specifying behavior.

### 18.5. Copying Whole OpenAPI Specs into the ADR

Hundreds of lines of endpoint schemas without explaining why `202` was picked or its consumer impact.

**Fix:** summarize critical contract deltas, rationale, and link the versioned OpenAPI artifact.

### 18.6. Decisions Without Review Conditions

An architecture chosen last year remains unquestioned even after 20× load growth, consumer shifts, and updated SLAs.

**Fix:** record signals/thresholds/owners; open a superseding ADR when context shifts.

### 18.7. "The ADR Is Locked, So We Cannot Change It"

ADRs do not prohibit change—they provide **a rational basis for controlled evolution** once premises expire.

**Fix:** mark old records Superseded and link replacements, preserving decision history.

### 18.8. Excluding Consumers from Discussions

Backend picks async for operational ease while SDKs lack polling support and partners reject pending UX.

**Fix:** capture consumer inventories, feedback, constraints, and pilot gates; added client effort is part of the trade-off.

### 18.9. Changing HTTP Statuses Yet Calling It an Internal Refactor

V1 switches `201` to `202` while docs call it a "performance optimization."

**Fix:** classify breaking changes, version/migrate properly; keep v1 contract tests running.

### 18.10. Ignoring Operational Integration Costs

Picking queues to trim ack latency while forgetting budgets for monitoring, replays, DLQs, incidents, retention, and support.

**Fix:** estimate total cost of ownership, peak capacity, and on-call ownership.

### 18.11. Saving Meeting Notes Instead of Decisions

"Nov 27: discussed several ideas, will revisit." No chosen option, owner, deadline, or status.

**Fix:** if unresolved, mark `Proposed` with open questions; if resolved, record explicit `Accepted` decision and rationale.

### 18.12. "Assumptions" That Are Really Wishful Thinking

"Consumers won't retry too much," "errors are rare," "no sensitive data."

**Fix:** attach verification methods or uncertainty ratings to every claim; security/compliance claims never pass on unverified promises.

## 19. Copyable Markdown ADR Template

The template below is standalone Markdown—requiring no specialized ADR tooling. **Bracketed placeholders are prompts to fill out, never left intact on publication.**

```markdown
# ADR-[ID]: [Short decision title stating the choice]

- Status: Proposed | Accepted | Rejected | Superseded
- Decision date: [YYYY-MM-DD or TBD]
- Owner: [accountable team/role]
- Reviewers: [API consumer, SRE, security, domain owners]
- Scope: [API versions, operations, systems, tenants]
- Related: [OpenAPI revision, tickets, ADRs, evidence IDs]

## Context and Problem
[Situation, pain points, failure modes, impacted partners]

## Goals and Non-Goals
- Must: [hard measurable/testable constraints]
- Should: [optimization goals]
- Non-goal: [explicitly excluded concerns]

## Facts and Assumptions
| ID | Statement | Type | Source/Confidence | Test/Owner |
| --- | --- | --- | --- | --- |
| A1 | ... | Fact/Assumption | ... | ... |

## Options Considered
- A: [approach, pros, cons]
- B: [approach, pros, cons]
- C: [if applicable]

## Criteria and Trade-Offs
| Criterion | A | B | Weight/Priority and Rationale |
| --- | --- | --- | --- |
| Latency | ... | ... | ... |
| Reliability | ... | ... | ... |
| Consumer impact | ... | ... | ... |
| Security/compliance | ... | ... | Hard constraint |
| Complexity/cost | ... | ... | ... |

## Decision
[What was chosen, where it applies, effective date, why. Explicitly note rejected options.]

## API Contract Impact
- Request/response, HTTP statuses, error codes
- Schemas/events, versioning, consumer migration
- Identity/authorization, tenant scope, idempotency
- Consistency, retries, timeouts, delivery semantics

## Consequences and Residual Risks
| Consequence/Risk | Mitigation | Owner | Test/Metric |
| --- | --- | --- | --- |
| ... | ... | ... | ... |

## Verification and Rollout Plan
- Available evidence: [IDs, limitations]
- Missing tests/gates: [...]
- Canary/pilot/rollback: [...]
- Backward-compatibility plan: [...]

## Review or Supersede Conditions
- Trigger: [observable signal]
- Review owner: [...]
- Next review date: [...]
- Superseded by: [if applicable]
```

### 19.1. Templates Lose Value If "TBD" Lingers Forever

`TBD` fits while an ADR is **Proposed**, yet an Accepted high-risk protocol ADR must never leave idempotency retention, queue durability, or cross-tenant permissions ownerless.

Where data is still missing, write:

```text
Open question: Minimum operation retention duration?
Impact: Cannot publish consumer reconciliation SLA.
Owner: API Product + Data Governance.
Due: Before partner pilot.
Release gate: Block public v2 launch.
```

That is actionable, unlike an unowned `TBD` cell sitting forever.

### 19.2. Integrating into Pull Requests / Code Reviews

When changing designs:

1. Open a Proposed ADR alongside the API contract delta.
2. Reviewers pinpoint unverified assumptions and risks.
3. Record Accepted or Rejected with rationale, keeping rejected options visible.
4. Link CI/schema diffs and tests to `ADR-ID`/`requirement-ID` where tooling supports.
5. Merge code and track `implementationStatus` separately.
6. Upon rollout completion, link live test evidence and operational signals.

Having an ADR never lets a pull request skip security reviews or contract checks. **Decision reviews and code/behavior reviews reinforce each other.**

## 20. Stress-Testing Decisions with Hard Review Questions

Effective ADR reviews look past typos to test whether decisions survive when **key assumptions break** and **multiple system boundaries fail simultaneously**.

### 20.1. Goals and Options Questions

- Whose problem are we solving, and was it measured?
- Are any hard constraints disguised inside "faster, simpler" goals?
- Was "do nothing" evaluated as a baseline?
- Is at least one viable alternative presented fairly?
- Does this choice shrink server work merely by pushing complexity onto consumers?
- Why are latency, availability, and cost weighted in these proportions?
- Could a rejected option become superior if one assumption shifts?

### 20.2. Data and Failure Mode Questions

- Are systems of record and ownership clear for every resource/state?
- If a request times out **after commit**, what does the client know and do?
- If a message redelivers, can the action execute twice?
- If two services touch the same business ID concurrently, where is uniqueness enforced?
- If step one commits and step two fails, is there reconciliation/compensation?
- When data is stale, do consumers see timestamp/freshness semantics?
- Is there a recovery path for operations "stuck pending forever"?

### 20.3. Security and Contract Questions

- Do tokens hold valid audiences/scopes across system boundaries?
- Do backends verify tenant/resource permissions **at execution time**?
- Can PII/secrets leak via bodies, queues, logs, error details, or webhooks?
- Do older clients understand `202`/`201`, `Location`, and error contracts?
- When schemas/enums/fields change, which version or migration path is promised?
- If one service masks existence via `404`, do sibling services align semantics?
- Are there offline clients unable to upgrade simultaneously?

### 20.4. Operations and Ownership Questions

- Who owns backlogs, DLQs, retries, failed operations, alerts, and support?
- Are separate SLAs/SLOs defined for **ack** and **completion**?
- Under which load/environment were evidence figures measured, and with what caveats?
- If rollout halts mid-way, what happens to accepted/pending data?
- During queue/collector/dependency outages, are backpressure caps active?
- Does someone have authority to **halt rollout** when a gate fails?
- Who receives breaking-change notices, and are migration docs ready?

### 20.5. A 30-Minute "Decision Stress-Test" Format

A compact review structure:

1. **5 min — Problem framing.** Author outlines the problem and hard constraints without jumping straight to the favored solution.
2. **5 min — Alternatives.** Each option lists one concrete benefit and one concrete downside.
3. **10 min — Failure scenarios.** Reviewers pick 2–3 scenarios: timeout after commit, duplicate delivery, cross-tenant access, full queue.
4. **5 min — Evidence gaps.** Record unverified assumptions, owners, and release gates.
5. **5 min — Decision.** Accepted / Rejected / needs further validation, with rationale and review date.

This is a **suggested format**, not a strict rule. High-risk changes deserve ample time for threat modeling, load/fault injection, and consumer reviews rather than rushing to meet a "30-minute" timer.

## 21. Quality-Gate Matrix for Decision Record Completeness

ADRs can undergo **quality gates** much like API contracts. These checks verify not just "file has headings," but whether the document reliably **guides design and execution** with concrete evidence.

### 21.1. Context, Assumptions, and Options

| ID | Condition / Scenario Checked | Expected Outcome |
| --- | --- | --- |
| ADR-QA-01 | ADR lacks problem statement and consumer impact | Review refuses approval despite having a solution |
| ADR-QA-02 | Has title yet omits API/version scope | Must list impacted operations and systems |
| ADR-QA-03 | Unsourced claim "Inventory is always fast" | Reclassified as assumption with validation plan |
| ADR-QA-04 | Cites p95 without load/environment/date | Evidence flagged insufficient for conclusions |
| ADR-QA-05 | Assumption lacks owner and review trigger | Rejected as basis for critical choices |
| ADR-QA-06 | Security requirement treated as soft-score item | Hard constraints separated explicitly |
| ADR-QA-07 | Lists only a single option | Requires comparison against baseline or alternative |
| ADR-QA-08 | Option rejected merely as "not good" | Requires criteria/assumption-backed rationale |
| ADR-QA-09 | Scoring matrix sums do not match math | Caught and corrected before approval |
| ADR-QA-10 | Two options score nearly identically | Notes uncertainty/sensitivity without inflating precision |
| ADR-QA-11 | Non-goals omitted | Scope clarified to prevent wrong expectations |
| ADR-QA-12 | Product demands fast ack without mentioning completion | Separates both metrics and UX semantics |

### 21.2. HTTP Contract, Data, Security, and Compatibility

| ID | Condition / Scenario Checked | Expected Outcome |
| --- | --- | --- |
| ADR-QA-13 | Switching v1 `201` to `202` on same endpoint | Flagged as breaking change requiring migration |
| ADR-QA-14 | `202` returned before durable command persistence | Violates durable-accept constraint in sample ADR |
| ADR-QA-15 | `Location` points to operation while SDK expects order URL | Consumer contract tests catch mismatch |
| ADR-QA-16 | Operation status omits terminal failure | Contract/state machine expanded |
| ADR-QA-17 | Operation result retention undefined | Owner assigned, gated before release |
| ADR-QA-18 | Worker receives duplicate messages | Idempotency/reconciliation designed and tested |
| ADR-QA-19 | Retry reuses key with differing payload | Fingerprint conflict behavior prevents side effects |
| ADR-QA-20 | Client switches versions mid-retry of same command | Policy covers key/version pinning or cross-version reconciliation |
| ADR-QA-21 | Same external ID, different keys, concurrent requests | Business uniqueness protects scope |
| ADR-QA-22 | Inventory reserves then Orders crashes | Recovery avoids double-reserve and reconciles |
| ADR-QA-23 | Data system of record unspecified | Write authority and ownership finalized |
| ADR-QA-24 | Eventual consistency lacks freshness semantics | Bounds/UX/reconciliation documented |
| ADR-QA-25 | User token stored inside slow worker queue | Blocked by security review; requires redesign |
| ADR-QA-26 | Valid token from tenant B reads tenant A operation | Object-level authorization tests catch flaw |
| ADR-QA-27 | Resource PII copied uncontrollably to logs/webhooks | Data-flow/privacy review and test gates block |
| ADR-QA-28 | Response schema change crashes generated legacy SDKs | Consumer contracts and version migrations |
| ADR-QA-29 | Webhook callback delivered twice | Event ID/dedup/retry policy documented |
| ADR-QA-30 | Moving system of record to another service | New/superseding ADR plus data migration |

### 21.3. Trade-Offs, Operations, Deployment, and History

| ID | Condition / Scenario Checked | Expected Outcome |
| --- | --- | --- |
| ADR-QA-31 | Queue backlog grows 100 commands/s continuously | Capacity budgets and backpressure calculated/tested |
| ADR-QA-32 | Multi-layer retries amplify traffic | Max attempts/owners/retry budgets designed |
| ADR-QA-33 | Only ack benchmarked while completion unmeasured | Never claims full business availability |
| ADR-QA-34 | Log pipeline drops partial records | Never infers "no commit" from absent logs |
| ADR-QA-35 | Worker queue has DLQ with no owner | Owner/runbook/alerts added |
| ADR-QA-36 | ADR Accepted while implementation missing | Rollout status tracked separately, never claimed live |
| ADR-QA-37 | Accepted commands stay pending during rollback | Drain/reconcile plan preserves work instead of deleting |
| ADR-QA-38 | Assumption fails during canary | Review trigger fires; clear rollout decision |
| ADR-QA-39 | Evidence links expiring live dashboards | Archived artifacts/snapshots or limitations noted |
| ADR-QA-40 | Consumer objection deleted from record | Fair dissent and resolution terms preserved |
| ADR-QA-41 | Old ADR edited into a brand-new decision | Creates revision/new ADR with explicit supersede link |
| ADR-QA-42 | Security/SRE omitted from review | Approval/ownership process enforced before release |
| ADR-QA-43 | Implementation tests fail while ADR reads "PASS" | Accepted decision separated from tested implementation |
| ADR-QA-44 | Schema diff misses semantic shift | Domain invariant/consumer tests added |
| ADR-QA-45 | Backlog cap lacks admission HTTP status | API contract/HTTP errors updated |
| ADR-QA-46 | Idempotency retention shorter than offline window | Consumer impact and reconciliation reviewed |
| ADR-QA-47 | Cost estimate omits queues, storage, support | TCO and operational burden added |
| ADR-QA-48 | Decision lacks measurable review triggers | Metrics/owners/thresholds or review dates added |
| ADR-QA-49 | Release alters v1 behavior despite ADR scoping v2 | V1 regression tests catch leak |
| ADR-QA-50 | ADR links unpinned mutable OpenAPI draft | Link pinned to versioned artifact/revision |
| ADR-QA-51 | Service trusts stale auth context indefinitely | Delegated execution/revalidation policy locked |
| ADR-QA-52 | DLQ message exposes secrets from raw payload | Rejected; data minimization/secret handling designed |
| ADR-QA-53 | End-to-end p95 claimed by summing component p95s | Disallowed; measure end-to-end |
| ADR-QA-54 | Full queue keeps returning `202` | Gate blocks; admission/backpressure required |
| ADR-QA-55 | Chosen option violates hard constraint | Cannot win via high soft scores |

These checks represent **lesson-based design quality assessments**, not test execution results or mandatory rules of any specific ADR tool. Several demand human review, consumer feedback, or fault/load testing rather than full linter automation.

### 21.4. ADR Maturity Rubric

| Level | Characteristics | Limitations |
| --- | --- | --- |
| **0 — No rationale** | Code only, or "use queue" | Successors lack reasoning |
| **1 — Decision stated** | Choice and brief context | Assumptions and trade-offs unknown |
| **2 — Comparison recorded** | Alternatives, trade-offs, owners | May lack evidence/tests |
| **3 — Verifiable** | Assumptions, gates, contract impacts, risk mitigations | Must execute/measure across rollout |
| **4 — Operable and evolvable** | Evidence, monitoring, review triggers, supersede history | Must stay maintained as context evolves |

Level 4 does not mean flawless architecture or zero risk. It means **others have sufficient information to evaluate, build, test, and evolve the decision responsibly**.

## 22. Acceptance Criteria in Given–When–Then Form

The criteria below clarify that **a well-written decision** and **a system executing that decision properly** require distinct verifications.

```text
AC-ADR-01 — Clear problem and boundaries
Given an API change impacting Orders, Inventory, and external consumers
When  the ADR enters review
Then  it states the problem, goals, non-goals, and impacted API versions
And   each critical system-boundary owner is identified
And   no solution is presented before explaining why change is needed

AC-ADR-02 — Testable assumptions
Given the ADR depends on Inventory p95 and queue durability assumptions
When  reviewers inspect assumptions
Then  each lists confidence, source, or unverified status
And   specifies measurement/test method, owner, and impact if false
And   unverified critical gates are never marked PASS prematurely

AC-ADR-03 — Fair comparison of options
Given sync, async, and fire-and-forget options exist
When  the team finalizes design
Then  hard constraints are verified before soft scoring
And   each option lists concrete benefits, limits, and failure modes
And   rejected options include reasons tied to goals/risks
And   the decision states clear conditions that would alter the choice

AC-ADR-04 — Never silently change v1
Given v1 promises POST /orders returns 201 once the order exists
When  the team selects v2 returning 202 for durable acceptance
Then  the ADR marks this as a breaking contract change for SDKs/consumers
And   OpenAPI v1 preserves legacy behavior per support commitment
And   v2 has dedicated contracts, migration guides, and consumer tests

AC-ADR-05 — 202 never hides lost commands
Given v2 promises 202 only after durable acceptance
When  workers/brokers/processes crash at defined fault points
Then  every acknowledged command remains processable/reconcilable
And   any case returning 202 yet losing data fails immediately
And   implementation evidence links back to the ADR

AC-ADR-06 — Retries and duplicates are guarded
Given a logical create operation with idempotency key K
When  clients retry after timeouts and workers receive duplicate deliveries
Then  only one business order is created per contract
And   the original outcome remains queryable within retention policy
And   reusing K with differing payloads behaves predictably per conflict rules
And   both Inventory and Orders boundaries have matching mitigations

AC-ADR-07 — Security across system boundaries
Given Orders receives a user access token and workers process later
When  durable commands persist and dispatch to Inventory
Then  raw access tokens never sit in queues or logs
And   worker identities carry tenant/scope limits per policy
And   delegated actor/audit semantics are explicitly decided
And   cross-tenant negative tests run prior to release

AC-ADR-08 — Observable asynchronous states
Given v2 returns an operation ID instead of an immediate order ID
When  consumers GET /operations/{id} post-ack
Then  states reflect pending/succeeded/failed per state machine
And   each state has explicit meaning, access controls, and retention
And   stranded operations have alerts and reconciliation owners
And   logs/traces are never the sole way to determine commit state

AC-ADR-09 — Uninflated evidence
Given staging benchmarks show better ack p95
When  the ADR cites benefits
Then  environment, load, dataset, and limitations are disclosed
And   completion p95 or production availability is never claimed proven
      without matching measurements
And   pending SLO thresholds carry owners and release gates

AC-ADR-10 — Rollbacks never drop accepted operations
Given a v2 canary holds persisted pending operations
When  the team halts rollout due to backlog growth
Then  new command intake stops per policy
And   already-accepted commands still process or reconcile
And   status endpoints and idempotency records stay available per commitments
And   pending state is never wiped merely to roll back code

AC-ADR-11 — Decisions have lifecycles and owners
Given ADR-014 is Accepted yet not deployed to production
When  someone reads its status
Then  decisionStatus and implementationStatus are clearly distinct
And   owners exist for migration, monitoring, and failure recovery
And   review triggers assign accountable owners and observable criteria

AC-ADR-12 — Superseding preserves decision history
Given ADR-014's load or consumer assumptions no longer hold
When  the team adopts a new approach
Then  a new ADR records why and cites updated evidence
And   ADR-014 is marked Superseded linking to its replacement
And   migration and rollback for the new choice are reviewed
And   old rationale is never erased or backdated to hide changes

AC-ADR-13 — Integrators never have to guess
Given partners read the ADR and OpenAPI v2
When  implementing POST + polling + retries
Then  they know what 202 means, when orders exist, and how to handle timeouts
And   status/error codes and freshness semantics match documentation
And   partners never need access to internal logs or DBs to discover outcomes

AC-ADR-14 — Trade-offs measured in pilot
Given async was chosen for ack latency and outage buffering
When  running the approved pilot traffic
Then  ack latency, completion latency, backlog age, and failure rates are measured
And   consumer feedback and operational costs are recorded
And   release gates separate Accepted design from PASS pilot outcomes
And   failing gates trigger explicit review/stop actions by owners
```

## 23. Practical Scenarios with Solution Guidance

### Scenario A — Picking a Queue Because "Microservices Must Be Async"

A team proposes replacing all HTTP calls with an event broker citing "loose coupling," with no SLOs or business outcomes described.

**Guidance:** Restate the problem and goals. Compare sync A, async B, and hybrid C; capture temporal coupling and queue/duplicate/backlog risks. **Never pick technology purely because an architecture is fashionable.** Treat simplicity and operational cost as concrete evaluation criteria.

### Scenario B — Returning `202` with No Operation Resource

The API accepts requests and returns `202`, yet clients cannot tell whether jobs succeeded, failed, or dropped.

**Guidance:** The ADR must specify an **outcome observation mechanism**: an operation resource, properly designed webhooks, or business-reference lookups. `202` does not define status endpoints, retention, or callbacks automatically; all are explicit contract choices.

### Scenario C — "We Know Peak Load Is 500 RPS"

The figure comes from a business plan untested against sale-event spikes, unclear whether counting HTTP requests vs. commands or including retries.

**Guidance:** Classify as an assumption/forecast, not a fact. Record forecast origin, burst profile, retry amplification, load test plan, and admission/backpressure gates if real capacity falls short.

### Scenario D — Option B Wins by 0.05 so B Is Obviously Chosen

A soft-score matrix puts B slightly ahead of A after weights were tuned by preference.

**Guidance:** Scores are directional tools only. Check hard constraints, weight sensitivity, evidence, and consumer impact. When gaps fall within uncertainty noise, note that **scoring shows no decisive winner**; rely on pilots or agreed tie-breaking criteria.

### Scenario E — Consumers Cannot Upgrade Together

Backend flips v1 from `201` to `202`, assuming partners will upgrade SDKs next week.

**Guidance:** This breaks the API contract. Maintain v1 across its support window, introduce v2/separate profiles with migration guides, and check consumer inventories plus offline clients. The ADR must document dual-support and migration trade-offs.

### Scenario F — "No Commands Lost Because We Use a Broker"

API returns `202` after writing the Orders DB, yet queue publishing runs outside the transaction and processes can crash pre-enqueue.

**Guidance:** Record that failure window in the ADR, adopt transactional outboxes or proven durability mechanisms, and inject faults between DB commit and enqueue. Reject `202` whenever commands lack guaranteed recovery.

### Scenario G — Workers Reserve Stock Twice

The broker redelivers a message after Inventory reserved successfully yet before Orders recorded the outcome.

**Guidance:** Require reservation idempotency/business operation identity and reconciliation; message ACKs never replace business transactions. Document duplicate-prevention ownership at **each system boundary**.

### Scenario H — Calling Inventory with a Queued User Token

A worker pulls a command three hours later; the token expired and the queue persisted a secret.

**Guidance:** Review trust boundaries; never store raw access tokens. Use workload/service authorization or approved delegated token flows, store minimal actor context, enforce execution-time authorization, and evaluate expiry/revocation/audience.

### Scenario I — Both Orders and Inventory Store `availableQuantity`

Orders updates a local copy for fast UI reads while Inventory keeps the master count; both get treated as authoritative.

**Guidance:** The ADR must name **one source of truth** and clarify whether Orders holds an eventually consistent projection/cache. Specify freshness, refresh/reconciliation, write privileges, and conflict rules. Never leave local copies masquerading as a "second source of truth."

### Scenario J — Claiming Latency Budgets by Summing p95s

An author adds three dependencies' p95 latencies and concludes that sum equals end-to-end p95.

**Guidance:** Summing p95s does not prove end-to-end distribution. Use sums solely for rough budgets; measure end-to-end under realistic concurrency/load, factoring call correlation, retries, and tail latencies.

### Scenario K — Nobody Owns the DLQ

The ADR says "failed messages route to a dead-letter queue," without defining who inspects, replays, or handles manual resolution.

**Guidance:** Assign owners, alerts, retry caps, retention, runbooks, and permissions. Make "stranded operations never get dropped" an explicit acceptance criterion and test.

### Scenario L — Queue Full Yet API Keeps Returning `202`

Workers drain 400/s while intake sustains 500/s for hours, growing backlogs unboundedly.

**Guidance:** Document capacity math and explicit admission policies (bounded queues, `429`/`503`, or published degradation). Monitor oldest message age, drain time, and completion SLOs. `202` is an operational promise, not a rug to sweep overload under.

### Scenario M — Payment Fails After Stock Reservation

Orders reserved inventory, Payment declines, yet the ADR covers only the happy path.

**Guidance:** Define state transitions, compensation/reservation release, reconciliation owners, and idempotency; if Payment sits out of scope, link the dependency to its ADR rather than claiming end-to-end workflow safety.

### Scenario N — "Absent Logs Prove No Commit Happened"

A client times out, success logs got sampled away, yet the database holds a created order.

**Guidance:** Logs are incomplete diagnostic signals; reconcile using operation/idempotency status and authoritative stores. ADRs must note observability limits and explicit retry contracts.

### Scenario O — Old Assumptions Fail Yet the Decision Never Updates

A year later, all consumers support webhooks, Inventory changed architecture, and product demands 99% completion under 2 seconds, yet the ADR still cites outdated benchmarks.

**Guidance:** Review triggers fired. Author a superseding ADR with fresh evidence explaining why trade-offs shifted plus migration/rollback plans. Keep the old ADR for historical context without rewriting dates.

### Scenario P — Security Reviewer Invited Post-Deployment

A new worker uses a service account permitted to reserve stock across every tenant with zero actor auditing.

**Guidance:** Treat as a security blocker. Run authorization reviews enforcing least privilege, tenant binding, delegated context, and cross-tenant tests. ADRs cannot pass release gates before permission checks complete.

### Scenario Q — "Accepted" Confused with "Shipped"

The ADR passed architectural review while lacking status endpoints, SDK tests, or queue monitoring; product announces launch readiness.

**Guidance:** Separate **decision status** from **implementation/rollout status**. Accepted means direction chosen; Released requires passing contract, fault-recovery, consumer-migration, and monitoring gates.

### Scenario R — Decision Record Is Just Meeting Minutes

The doc lists attendees, date, and six opinions without stating **what was chosen** or who approved it.

**Guidance:** If still debating, mark `Proposed` with owners/deadlines and open questions. Once decided, write a clear `Decision` section, alternatives/rationale, and concrete consequences; link meeting notes only as secondary context.

### Scenario S — Changing Permissions Labeled an "API Optimization"

A team replaces user-scoped authz with broad service credentials to save token-verification hops, increasing cross-tenant risk.

**Guidance:** That alters trust boundaries and security, not just performance. Capture hard constraints, threat models, least-privilege scopes, and audit semantics—never offset security regressions with latency points.

### Scenario T — ADR Has No Way Back

After a canary leaves 1,000 pending operations, the team wants to roll back by dropping v2 tables and redeploying v1.

**Guidance:** Stop new intake first, finish/reconcile already-accepted operations, and preserve status/retention commitments. Review data migrations/backward compatibility; code rollbacks must never erase incomplete business state.

## 24. Checklist Before Finalizing a Cross-System API Decision

1. **Problem:** Are the concrete pain point, affected parties, and urgency clear?
2. **Scope:** Are APIs, versions, operations, consumers, and system boundaries listed?
3. **Goals:** Are hard constraints separated from soft optimization goals?
4. **Non-goals:** Are excluded concerns declared explicitly?
5. **Facts:** Do numbers/observations cite sources, dates, environments, and versions?
6. **Assumptions:** Do uncertain premises carry IDs, confidence levels, and verification plans?
7. **If assumptions fail:** Are fallback actions and owners defined?
8. **Options:** Are baselines and realistic alternatives included?
9. **Fairness:** Does each option state genuine benefits, costs, and risks?
10. **Criteria:** Do priorities incorporate business, operations, and security—not just author bias?
11. **Math:** Are latency/capacity/cost calculations explicit with units and sound formulas?
12. **Sensitivity:** Is it clear which variables could invert the decision?
13. **Decision:** Does a clear statement cover what, where, when, and who approved?
14. **Rejection rationale:** Are rejected options explained traceably?
15. **Data ownership:** Are systems of record and read/write authorities settled?
16. **Consistency:** Are strong/eventual consistency, freshness/staleness, and reconciliation detailed?
17. **Side effects:** Do post-commit timeouts, partial failures, and duplicates have recovery paths?
18. **Idempotency:** Are key scope, fingerprint, retention, replay, and cross-version rules decided?
19. **Concurrency:** Are races and business uniqueness protected?
20. **Retries:** Are owners, max attempts, backoff, jitter, deadlines, and amplification accounted for?
21. **Admission:** Do queues/workers/dependencies enforce capacity bounds and backpressure?
22. **Async outcomes:** Are operation states, terminal statuses, polling/webhooks, and retention contracted?
23. **Security:** Are identities, token audiences, scopes, tenant/resource authz, and secrets reviewed?
24. **Privacy:** Does PII enter queues/logs/audits/events only when justified and authorized?
25. **HTTP contracts:** Are impacted methods/paths/statuses/headers/errors/bodies detailed?
26. **Schemas/versions:** Do breaking changes have migration plans and legacy client support?
27. **Consumers:** Were integration/partner teams consulted, checking SDK capabilities and acceptance tests?
28. **Reliability:** Are error budgets, completion/ack SLOs, DLQs, and incident runbooks assigned?
29. **Operational cost:** Are queue/storage/indexing, support, and on-call efforts estimated?
30. **Evidence:** Are load, fault injection, contract tests, and privacy/security reviews clearly tracked?
31. **Release gates:** Are mandatory pass criteria defined before canary/public rollout?
32. **Rollout:** Are pilots, canaries, stop criteria, and pending-operation rollbacks planned?
33. **Observability:** Do logs/metrics/traces correlate cleanly without relying on raw payloads as truth?
34. **Ownership:** Does every risk, task, and system have an accountable owner?
35. **Dissent:** Are legitimate concerns and their resolution terms preserved?
36. **Lifecycle:** Are Proposed/Accepted/Implemented/Superseded kept distinct?
37. **Links:** Does the ADR link versioned OpenAPI, test evidence, docs, and runbooks?
38. **Review triggers:** Are measurable metrics, thresholds, owners, and review dates set?
39. **History:** Are superseded ADRs preserved rather than erasing old rationale?
40. **Usability:** Could a new joiner read the ADR and explain **why it was chosen, what was traded off, and when to revisit it**?

## 25. Self-Assessment Exercise for Your Team's Decisions

Pick one integration decision your team uses—such as "Order API calls Inventory synchronously," "Kafka for events," "202 for job creation," "API keys for partners," or "CRM is customer system of record." No full live system is required; construct a realistic scenario.

**Step 1 — State the current decision in one sentence.** Describe concrete behavior/contract, not just technology names.

**Step 2 — List at least three assumptions.** For each, describe consequences if false; separate assumptions from measured facts.

**Step 3 — Compare two distinct options.** Evaluate across at least four criteria including consumer impact, reliability, security, and operational cost; never score hard constraints with points.

**Step 4 — Write one cross-system boundary failure scenario.** E.g., post-commit timeout, duplicate event, or wrong tenant. Specify tests and recovery ownership.

**Step 5 — Document the contract delta.** If changing the choice, what shifts in statuses, schemas, headers, errors, or retention? Are versioning or migrations required?

**Step 6 — Lock status and review triggers.** Without sufficient evidence, mark Proposed with owners and deadlines. If finalized, mark Accepted with pilot/release gates.

### 25.1. Self-Assessment Rubric

| Criterion | Passing Standard |
| --- | --- |
| Problem clarity | Readers understand why the decision is necessary |
| Explicit assumptions | Unverified premises include verification methods |
| Alternatives | Options are compared fairly |
| Trade-offs | Negative consequences and owners are explicitly accepted |
| Contract awareness | API/consumer/versioning impacts are clear |
| Failure readiness | Recovery, idempotency, and distributed fault tests exist |
| Security/privacy | Trust boundaries and sensitive data are reviewed |
| Operational follow-through | Evidence, SLOs/alerts, gates, and review triggers exist |

Every exercise need not pick async, queues, or any specific tool. **Quality rests on transparency and testability of reasoning**, not option names.

## Remember

**Recording design decisions means preserving "why" and "at what cost" alongside "what was chosen."** In multi-system APIs, an ostensibly internal choice can alter HTTP statuses, exchange payloads, retry behavior, systems of record, tenant permissions, operational expenses, and partner duties. ADRs align teams on a shared contract and stop debates from resetting to zero whenever people or traffic change.

Start from **problems, goals, hard constraints, and evidence**; isolate **unverified assumptions**; compare **viable alternatives** across latency, reliability, consistency, security, consumer impact, and operations. When finalizing, document **rationale, trade-offs, owners, API contract deltas, failure modes, validation gates, rollout/rollback plans, and review triggers**. Never shy away from preserving rejected options or legitimate dissent.

Good decisions are not immutable: **when assumptions, data, or contracts shift, recorded reasoning lets you re-evaluate objectively**, write superseding decisions, and migrate cleanly. The ultimate goal is not churning out ADRs, but making **API decisions that are explainable, verifiable, operable, and evolvable without breaking cross-system commitments**.

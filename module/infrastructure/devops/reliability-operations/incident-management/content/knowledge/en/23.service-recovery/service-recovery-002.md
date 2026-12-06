# Distinguishing Service Resumption from Full Functional Restoration

## Learning Objectives

After this lesson, learners can:

- Distinguish **alive process**, **instance ready to receive traffic**, **working API path**, **partial service availability**, and **full restoration of all in-scope service capabilities**.
- Explain why `up` signals, readiness probes, HTTP 2xx, successful deployments, or normal CPU are **insufficient** to prove users can complete business journeys.
- Build a **capability matrix** by journey, region, customer type, version, and dependency; clearly mark capabilities as **healthy, degraded, disabled, unverified**, or **at data risk**.
- Select end-to-end verification checks for synchronous flows, asynchronous flows, and low-traffic features; define **business SLIs, safety conditions, outcome maturity, and stability windows**.
- Design a **progressive re-enable** workflow for features disabled via feature flags, circuit breakers, or after rollback, validating compatibility, idempotency, capacity, and rollback triggers.
- Coordinate verification in **Incident Command**, communicate honestly when "the service is back up but incomplete," hand off backlogs, write blameless postmortems, and improve runbooks/drills.

## 1. An Endpoint Returning Is Not the Same as the Service Returning

Suppose a commerce platform suffers an outage. The on-call team rolls back an update and observes:

- Kubernetes pods transition to `Ready`, and the gateway returns HTTP 200/202 for almost everything.
- The product catalog opens, and the login API works.
- New orders are accepted, but the **CONFIRMED** state arrives slowly because order workers have not caught up.
- The **refund** feature remains disabled via a feature flag to prevent duplicate transactions.
- **Invoice generation** is back online, yet the queue is long and many customers cannot download files on time.

You can say **"part of the service is back online."** You cannot say **"all functionality is restored"** while critical journeys remain blocked or data obligations remain unsafe.

This is the core focus of the **Service Recovery** chapter in **DEVOPS_INCIDENT_MANAGEMENT**. During an incident, restoring technical capacity is a necessary step, but declaring recovery requires evaluating **what users can actually accomplish** alongside correctness, stability, and backlog resolution.

> **Principle:** Never substitute a single "service up" metric for verifying a **checklist of capabilities**. Only declare the scope of recovery that evidence actually supports.

### 1.1. Multiple Levels of Recovery Can Exist Simultaneously

| Level | Verification Question | Typical Signal | What Cannot Be Inferred Yet |
| --- | --- | --- | --- |
| **Liveness** | Is the process running and responding to internal checks? | Liveness probe / heartbeat | Whether the instance can serve real requests |
| **Readiness** | Is the instance permitted to receive traffic per probe policy? | Readiness probe, endpoints / service discovery | That every dependency or feature is healthy |
| **API / transport availability** | Are route requests processed and returning responses? | Edge success, latency, timeouts | That HTTP 202 completed the async task |
| **Core journey available** | Are core capabilities yielding on-time user outcomes? | Checkout completion, successful user sessions | That other features like refund/export are enabled |
| **Degraded functional mode** | Some journeys work while others remain restricted or off | Capability matrix, feature flags, fallbacks | That **full functionality** has been reached |
| **Full functional restoration** | All declared in-scope features meet defined service and safety criteria | Feature/cohort business SLIs, end-to-end checks, audits | That postmortem work is complete |
| **Operational closure** | Incident handed off/closed per policy, with monitoring and backlog owners | IC decision, communication, action log | That all long-term improvements are deployed |

These labels are a **learning model**, not a mandatory status taxonomy for every organization. Some teams only use "mitigated," "monitoring," and "resolved." What matters is communicating the **actual operational meaning**, not just status names.

### 1.2. "Full Restoration" Must Have a Defined Scope

"Full functionality" does not necessarily require zero minor bugs anywhere in the system. It means **all journeys and service attributes within the committed recovery scope** meet defined/approved criteria: availability, performance, data correctness, security, and key cohort experience.

If a low-priority feature remains intentionally off, the organization may decide **core service recovered with known degradation** per policy; however, it must not simultaneously declare "full functionality restored" as though that feature were working.

Distinguish **scope promised to users**, **core functions**, **secondary functions**, and **non-negotiable constraints** (e.g., no double charges, no data leaks, no corrupted orders). Never shrink scope after seeing metrics just to make declaring recovery easier.

## 2. Why Infrastructure Metrics Often Create False Recovery Signals

### 2.1. Liveness, Readiness, and Dependency Health

A liveness probe primarily tells you whether a process is alive or deadlocked badly enough to restart. Readiness indicates whether the instance **under configured probe logic** should receive traffic. Both are often implemented simply—for example, returning 200 whenever the HTTP server listens.

Consequently, a system can be:

- Pod Ready, yet unable to reach the payment provider.
- `GET /health` returning 200 while the **refund flag** is still OFF.
- API returning 202 because it enqueued work, even though consumers crashed.
- Service showing normal CPU and RAM while blocked on DB locks or connection pools.
- Deployment reporting `Available` while an enterprise-only code path fails on schema errors.
- Synthetic "load homepage" passing while "place order → confirm → download invoice" fails.

Use layered checks appropriately: **simple liveness, semantically clear readiness, sensible dependency checks, and separate user journey SLIs**. Avoid stuffing every dependency into liveness (causing cascading restarts when an external provider slows), and never treat readiness 200 as proof that all capabilities are healthy.

### 2.2. Synchronous Success Differs from Asynchronous Outcomes

```mermaid
sequenceDiagram
    participant U as User
    participant A as Checkout API
    participant Q as Queue
    participant W as Order Worker
    participant P as Payment Provider
    participant D as Order DB
    U->>A: POST /checkout
    A->>D: Save order PENDING
    A->>Q: Publish order.created
    A-->>U: 202 Accepted
    Note over U,A: Ingestion phase works
    Q->>W: Deliver order.created
    W->>P: Verify payment outcome
    P-->>W: Provider result
    W->>D: Commit final state
    Note over U,D: Succeeds only when final state is on time and safe
```

In this flow, HTTP 202 shows **the request was accepted under the API contract**, not that the job processed, payment was safe, or the user received the final state. Nor does a broker ACK automatically equal a database commit.

Separate **technical success per hop** from **business success per logical operation**. Correlation IDs and trace IDs help trace execution paths, but verified business state is what answers "is this capability actually working?"

### 2.3. "Zero Errors" May Mean Nobody Can Use the Feature

Suppose the "Refund" button is hidden via a feature flag. The refund endpoint logs **0 requests** and **0 errors** over 30 minutes. This cannot prove refunds are healthy; users are **not even allowed to start the journey**.

Observe all of the following:

1. **Feature availability:** whether the button/route/capability is enabled for the intended audience.
2. **Demand or intent:** whether eligible users can attempt the action or are blocked before a request occurs.
3. **Success rate over eligible attempts:** valid numerator and denominator.
4. **Completion latency and final state:** evaluated only once outcomes mature.
5. **Safe synthetic/integration checks** for features lacking real traffic.

Never convert a missing series (*no data*) into "0 errors and 100% success." **No evidence of activity** is **unverified**, not recovered.

## 3. Mapping Capabilities That Need Recovery

### 3.1. Classify by User Journey, Not Just Service Name

One system may span multiple containers for a single journey, or a single service may host multiple independent features. Start from the **capabilities** users rely on:

| Group | Journey / Capability | Illustrative Criticality | Healthy Condition |
| --- | --- | --- | --- |
| **Access** | Login, session refresh, authorization | Core | Login and authorized resource access succeed without over-granting access |
| **Discovery** | Search / browse catalog | Core depending on service | Accurate, sufficiently fresh results within target latency |
| **Transaction** | Checkout, payment, and order confirmation | Core | On-time final state; no lost or duplicate charges |
| **Post-transaction** | Order cancellation, refund, status lookup | Critical to user obligations | Requests properly accepted and final outcomes reconcilable |
| **Documents** | Invoice generation / download | Critical depending on legal/business rules | Valid file, accessible, no data leaks, ready on time |
| **Notifications** | Email/SMS/push order updates | Contract-dependent | Delivery states match contract, no duplicate/misdirected sends |
| **Administration** | Admin and support operations | Critical during recovery | Permissions, audits, and repair/reconciliation workflows work |

"Critical" is not absolute. Invoice generation may be **mandatory** in one business line and auxiliary in another. During an incident, the IC and business owner confirm **which features fall within the decision scope**, rather than downgrading criticality just to close the incident.

### 3.2. Capability Status Matrix

Use distinct statuses so "enabled" is never confused with "verified":

| Status | Clear Meaning | Required Evidence |
| --- | --- | --- |
| **HEALTHY** | Capability enabled for evaluated scope, meets user targets safely | End-to-end SLI/synthetic, mature outcomes, audit |
| **DEGRADED** | Usable, but slower or more limited than committed | Latency or low completion; affected cohorts described |
| **DISABLED** | Intentionally turned off to protect system/data | Feature flag/routing verified effective |
| **FAILED** | Capability path errors out or cannot complete | Error rates, timeouts, bad business outcomes |
| **UNKNOWN** | Insufficient traffic, data, coverage, or trusted checks | Low sample, missing telemetry, synthetic not run |
| **RECOVERING** | Improving, but missing one or more gates | Business SLI rising while backlog/unknowns remain |

A feature can be **HEALTHY** in region B, **DISABLED** in region A, and **UNKNOWN** on legacy mobile apps. Therefore, the matrix needs **cohort/scope** dimensions, not a single global state.

Example snapshot after rollback:

| Capability | Region A – Web | Region A – Legacy App | Region B | Notes |
| --- | --- | --- | --- | --- |
| Login | HEALTHY | HEALTHY | HEALTHY | Auth SLI has sufficient samples |
| Checkout → confirmed | RECOVERING | DEGRADED | HEALTHY | Legacy app has separate timeout behavior |
| Refund | DISABLED | DISABLED | HEALTHY | Flag protecting against duplicate charges in A |
| Invoice generation/download | DEGRADED | UNKNOWN | HEALTHY | High queue age; legacy app unverified |
| Order tracking | HEALTHY | HEALTHY | HEALTHY | Reads work; does not prove final states are right |

Reading this table, you can state **login is back online**, but you cannot claim **full functionality in region A**.

### 3.3. Verify Capabilities Along Dependency Chains

```mermaid
flowchart LR
    U[User journey] --> G[Gateway / Auth]
    G --> O[Order API]
    O --> DB[(Order DB)]
    O --> Q[[Event Queue]]
    Q --> W[Order Worker]
    W --> P[Payment Provider]
    W --> F[Invoice Renderer]
    F --> S[(Object Storage)]
    W --> N[Notification]
    P --> DB
```

A "gateway 200" check verifies only one segment of this graph. Confirming full functionality requires verifying **branches covered by the functional contract** along the true execution path and final state. Simply seeing a dependency marked "UP" does not guarantee every operation through it works; a provider can return 200 on its status endpoint while rate-limiting refunds.

You do not need to test every possible combination of inputs in production. Instead, design a **risk-based feature coverage matrix**, prioritizing critical paths, previously impacted cohorts, and side-effect paths, while explicitly noting unverified areas.

## 4. Turning the Capability Matrix into Verification Conditions

### 4.1. Every Feature Needs a True Definition of Success

Each entry should specify:

- **Capability ID and owner:** `checkout-confirm`, `refund`, `invoice-download`.
- **Scope:** region / tenant / client version / payment method / role.
- **Entry condition:** user is authorized/eligible to initiate the action.
- **Business success:** accurate, verified final state within deadline.
- **SLI and windows:** numerator, denominator, deadline, audit source, outcome maturity.
- **Verification coverage:** real-user metrics, synthetic checks, canary, feature-flag effectiveness.
- **Safety invariants:** no duplicate charges, wrong permissions, or lost orders/invoices.
- **Backlog / residual:** older work completed or owned under an approved plan.

For instance, **invoice generation success** is not "worker logged complete" if the PDF was saved under the wrong tenant or cannot be downloaded. Verify file accuracy, object storage/permissions, download API, and readiness time.

### 4.2. Three Non-Interchangeable Gate Categories

| Gate Category | Example | Role |
| --- | --- | --- |
| **Functional gate** | Refund enabled, business flow finishes on time, mobile client works | Confirms capability is delivered |
| **Performance / stability gate** | Success rate and end-to-end p95 meet thresholds over mature windows | Prevents declaring from a brief rebound |
| **Safety / data gate** | No duplicate charges, no cross-tenant access, unknowns have a process | Never trade correctness for speed |

Add a **coverage / observability gate**: measurements are trustworthy enough to verify the gates above. **A re-enabled feature with no evaluation data** is "enabled, not yet verified"—not HEALTHY.

### 4.3. Illustrative Per-Feature Conditions Table

The thresholds below are **for learning only**, not default SLOs:

| Feature | True Business Success | Example Threshold | Safety Gate |
| --- | --- | --- | --- |
| Checkout | Logical order reaches CONFIRMED within 2-minute deadline | ≥ 99.0% across 2 mature windows | No duplicate payments/orders |
| Refund | Valid refund request reconciled with provider/ledger within 5 minutes | ≥ 99.0% across 2 mature windows | No over-refunds / duplicate refunds |
| Invoice | Valid file, downloadable within 3 minutes | ≥ 98.5% across 2 mature windows | No cross-tenant invoice exposure |
| Search | Valid query returns scoped results within target latency | Per defined SLO | No unauthorized data returned |
| Notification | Delivery state matches contract, no misdirected sends | Per user journey commitment | No duplicate sensitive notifications |

Specifically for **refund**, "provider returned accepted" may only be the start of the workflow. The 5-minute completion deadline is a hypothetical case assumption, not real-world settlement latency across payment networks. Production definitions must match provider contracts and customer expectations.

### 4.4. Sample Size and Denominator Definitions

**The unit of measurement must be a logical operation**, not HTTP retries or broker deliveries. If each refund retries three times, attempt count is 3, while the user had only **one** refund intent.

A system whose feature flag disabled refunds may log **0 refund API requests** because the UI button is hidden. With zero attempts, **you cannot treat 0/0 completion as 100%**, nor fabricate a denominator from checkout traffic. Use feature **availability state** and/or safe synthetic checks to establish availability.

If refund intents are independently tracked at the UI/entrypoint and the route returns `503`, those intents belong in the denominator **when the SLI contract defines it that way**. Do not conflate "no user demand" with "users prevented from acting."

## 5. Ways Capabilities Can Degrade

### 5.1. Read-Only Mode and Write Loss

A service may allow users to **view** data while disabling **writes/mutations** to protect consistency—for example:

- Order history page loads (read path healthy).
- Creating or canceling orders is disabled (write path unrecovered).
- Reads from replicas may be **stale**, even when the API returns 200.

Hence, "database up" does not prove full functionality. Check read paths, write paths, permissions, and data freshness. Never run write tests against real production data without authorized test transactions and safe cleanup/reconciliation.

### 5.2. Working Fallbacks with Non-Equivalent Quality

A circuit breaker may fail over to stale cache or stripped-down search results:

- Requests return very fast, yet serve **stale** data.
- Users view products without seeing current inventory.
- Notifications deliver slowly via fallback channels or drop some channels.
- Backup payment routing supports only a subset of methods.

This can be a **sensible degraded mode to limit blast radius**, but it does not mean full functionality meets commitments. Specify *what quality was lost* and *which user groups are affected*.

### 5.3. Feature Flags / Circuit Breakers Still in Protective Mode

While protecting the system, teams may turn off refunds, pause export jobs, restrict payments to existing customers, or set low rate limits. Even after core services recover, these flags may stay **OFF**.

A recovery runbook must include a **list of controls currently altering capability state**, including owner, reason, scope, current status, re-enable criteria, compatibility checks, review date, and user impact. Without a "disabled features ledger," the IC can easily misread quiet error dashboards.

### 5.4. System Accepts Requests While Backlog Masks Failure

Once workers restart, queues consume and ACK messages; however:

- New jobs finish while older jobs stay stuck.
- Consumers keep retrying a poison message that blocks a partition.
- Messages land in the DLQ; ready backlog drops while business work remains unfinished.
- DB state updates, yet webhooks/notifications never arrive.
- Renderer generates files, yet object storage permissions are wrong.

Measure **end-to-end time** and final states while monitoring both *new operations* and *legacy pending*. Older affected customers may still experience disruption even as new flows succeed; recovery updates must address both.

### 5.5. External Dependency Claims "Healthy" While Business Contract Is Broken

A provider's status page may say operational while merchant-specific rate limits, webhooks, callbacks, or rare endpoints still fail. Teams need evidence at the **actual integration boundary**: response classes, latency, callback delivery, and reconciled final outcomes—not external status banners alone.

## 6. Controlled Recovery State Map

### 6.1. Transitioning States Without Conflating Them

```mermaid
flowchart TD
    A[Incident: multiple capabilities failing] --> B[Mitigation takes effect]
    B --> C[Technical transport/API works]
    C --> D[Core journeys verified]
    D --> E{Do all in-scope capabilities pass gates?}
    E -- Not yet --> F[DEGRADED: list DISABLED / FAILED / UNKNOWN]
    F --> G[Restore one capability at a time with guardrails]
    G --> E
    E -- Pass --> H[Check safety, backlog, data reconciliation]
    H --> I{Sufficient stability and coverage?}
    I -- Not yet --> F
    I -- Pass --> J[Full functionality restored within scope]
    J --> K[IC confirms, communicates, monitors]
```

This is a **verification workflow**, not the sole technical state machine. During a severe incident, returning temporarily to degraded mode after re-enabling features may be necessary to prevent side effects. A `rollback` may also remove a newly released feature; establish the **committed post-rollback capability scope**.

### 6.2. Progressive Feature Re-Enablement

When re-enabling a feature turned off during mitigation, a safe sequence typically includes:

1. **Verify the original disable reason is resolved or guarded:** dependency healthy, schema bug fixed, capacity headroom available.
2. **Check backlog and compatibility:** queued messages, idempotency records, migrations, DB schema, provider state, client versions.
3. **Prepare rapid rollback:** flag/circuit breaker can return to safe state immediately; clear owner and stop thresholds.
4. **Test on authorized test data:** synthetic checks or test tenants without real financial/data impact.
5. **Enable for a narrow scope:** canary/sticky cohort, observable region/tenant with safety boundaries.
6. **Monitor actual outcomes:** business SLI, latency, security/data errors, duplicate events, and downstream saturation—not just 2xx counts.
7. **Expand progressively** once stable, auditing `T_apply`, `T_effective`, and outcomes.
8. **Verify final scope:** every critical cohort under contract is served; any remaining restricted flags are documented/resolved.

**Do not assume a fixed canary progression** (1%, 10%, 50%) suits every system. For side-effecting operations, assess safety first—never test with "one real refund" just to check a newly flipped toggle.

### 6.3. Restoring "Core" Before "Full"

Where data risks persist, the IC may decide to:

- Re-enable **new orders** within a verified safe scope.
- Keep **refunds** DISABLED until idempotency/provider data is reconciled.
- Keep **invoicing** DEGRADED with wait-time notices.
- Announce **core checkout restored, with post-transaction capabilities restricted**.

This is transparent and operationally sound. What is wrong is applying the **"full functionality restored"** label while the capability matrix still contains DISABLED, DEGRADED, or UNKNOWN entries within the declared scope.

## 7. Verifying Functionality with Multi-Layer Testing

### 7.1. Match the Tool to the Question

| Method | What It Checks Well | Limitations |
| --- | --- | --- |
| Health / readiness probe | Process/instance readiness per probe logic | Does not cover real journeys or side effects |
| API contract / smoke test | Route, auth, schema, basic response | HTTP success may miss business outcomes |
| Synthetic end-to-end | Whether a test journey can complete | Covers only chosen paths, regions/roles, and inputs |
| Real-user / business SLI | Real outcomes over large, mature cohorts | Requires clear numerator/denominator; has ingest delay |
| Distributed traces | Slow/failing hops across services | Subject to sampling/dropped spans; not system-wide error rates |
| Business ledger / audit | Final state, idempotency reconciliation | Queries require authorization and load limits; eventual consistency |
| Feature flag / config audit | Which cohorts actually have feature enabled/disabled | Flag ON does not prove flow succeeds |
| Support reports | Uncovers failure paths missed by instrumentation | Reporting bias and delay |

A strong strategy combines: **availability configuration + meaningful synthetics + real-user SLIs + final-state sources**. If any link is missing, report **incomplete coverage**.

### 7.2. End-to-End Checks Must Cover Distinct Paths

A "login and view dashboard" test does not verify state-mutating workflows. For transactional systems, consider:

- **Read path:** login, read permissions, freshness, and accuracy.
- **Write path:** creating an authorized test operation, accurate state write, no duplicates.
- **Async completion:** enqueue → consume → commit → visible to user.
- **Callback / webhook:** valid callback verification, rejecting spoofed data, no duplicate processing.
- **Failure / idempotency path:** duplicate requests with the same key/operation cause no duplicate side effects (run only in safe test environments).
- **Permissions / tenant isolation:** users access only their own data; fallback does not relax authorization.
- **Compatibility:** supported client/API versions and queued messages from earlier versions.

In production, synthetics should use **test tenants** and paths engineered not to trigger real payments or real user notifications, honoring permissions, quotas, and cleanup. Never inject faults into an active production incident just to prove a feature recovered.

### 7.3. Low-Traffic Capabilities

Zero refund requests in a window does not prove refunds are healthy. You can:

- Verify feature flags/permissions and endpoint routing.
- Run authorized synthetics in a sandbox or provider test mode if integration permits.
- Keep the capability at **UNKNOWN/UNVERIFIED** until sufficient evidence exists.
- Extend the observation window according to traffic and business needs.
- State "verified via synthetic check" rather than claiming "100% real-user success" when real traffic was absent.

Never manufacture real customer transactions merely to reach an arbitrary sample size.

## 8. Functional SLIs and Illustrative Queries

### 8.1. Correct Logical Units and Evaluation Windows

For end-to-end checkout within 2 minutes:

```text
Checkout on-time SLI
  = logical checkouts safely CONFIRMED within 2 minutes
    / eligible logical checkouts started in mature cohort

Example: 994 / 1,000 = 99.4%
```

For invoices within 3 minutes:

```text
Invoice ready-and-downloadable SLI
  = eligible requests with valid, downloadable file within 3 minutes
    / mature eligible invoice operations

Example: 247 / 250 = 98.8%
```

Track **unknown** outcomes separately; never drop them from the denominator just to boost percentages. "File created" does not equal "file downloadable"; check ACLs, object storage consistency, and mapping to the business operation.

### 8.2. PromQL Captures Only One Slice

The following metric/label names are **illustrative assumptions** and are not guaranteed to exist in any system. Verify metric types, units, coverage, and sampling before putting them into real runbooks.

Checkout HTTP 5xx by region:

```promql
sum by (region) (
  rate(http_server_requests_total{
    service="checkout-api", route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(http_server_requests_total{
      service="checkout-api", route="/checkout"
    }[5m])
  ),
  1e-6
)
```

This is a **transport SLI**, not on-time checkout. If the 5xx series is absent, the division may yield no series; never read missing series as 0 when denominator or telemetry is missing.

Refund integration error percentage by provider, useful only for isolating dependencies:

```promql
sum by (provider, region) (
  rate(payment_refund_requests_total{
    outcome="error"
  }[5m])
)
/
clamp_min(
  sum by (provider, region) (
    rate(payment_refund_requests_total[5m])
  ),
  1e-6
)
```

When the refund feature is DISABLED, **zero outbound requests** may occur; this ratio cannot prove recovery. Use feature availability state plus appropriate synthetic/ledger checks.

Queue age for invoices:

```promql
max by (region) (
  invoice_queue_oldest_ready_age_seconds{
    queue="invoice-jobs"
  }
)
```

Ready queue age **excludes** in-flight and DLQ jobs in many brokers. Check business end-to-end latency and outstanding operations separately.

Feature flag enabled state gauge per cohort, if emitted by the system:

```promql
min by (region, feature, cohort) (
  service_feature_enabled{
    service="order-platform"
  }
)
```

This gauge only verifies **enabled configuration**, not actual request impact; cross-check with flag evaluation logs and instance versions/routing. Never attach correlation IDs or user IDs as Prometheus labels due to high cardinality.

### 8.3. Measuring Business Outcomes by Logical Operation

A hypothetical schema has `order_operations` storing one row per logical order, `invoice_operations` per invoice request, and `refund_operations` per refund intent.

Illustrative cohort-bounded **PostgreSQL-style SQL**—not a command to run blindly in production:

```sql
-- Read only cohorts mature by at least 2 minutes as of :as_of_utc.
-- Parameters are bound; never concatenate client strings.
SELECT
  COUNT(*) AS eligible_checkouts,
  COUNT(*) FILTER (
    WHERE final_state = 'CONFIRMED'
      AND confirmed_at IS NOT NULL
      AND confirmed_at <= started_at + INTERVAL '2 minutes'
  ) AS confirmed_on_time,
  COUNT(*) FILTER (
    WHERE outcome_class = 'UNKNOWN'
  ) AS unknown_outcomes
FROM order_operations
WHERE region = 'region-A'
  AND started_at >= :start_utc
  AND started_at < :end_utc
  AND started_at <= :as_of_utc - INTERVAL '2 minutes';
```

**Semantic requirement:** `outcome_class='UNKNOWN'` must **not overlap** with the on-time group; late completions are known not-on-time even if their current state is CONFIRMED. For reconcilable reporting, enforce constraints so **on-time / known not-on-time / unknown** are mutually exclusive. If audits are missing during the incident, use logical bounds instead of counting unknowns as successes.

Queries require indexes, data bounds, and access control; a full table scan on orders during DB overload can worsen an incident. Never paste payment data or PII into public channels during analysis.

## 9. Backlog Recovery and Data Correctness

### 9.1. New-Flow Recovery Differs from Old Backlog Processing

Once workers restart, **new orders** may complete on time while older orders remain:

- `PENDING` or actively retrying.
- Confirmed by the payment provider but not synced to the DB.
- Written to the DB without notifications sent.
- Sitting in the DLQ due to legacy schema incompatibility with new workers.
- Processed multiple times due to message redelivery or replay.

Teams must separate **recovery for new journeys** from **reconciliation of impacted operations**. If policy permits declaring recovered with owned residual work, updates must state this explicitly; **never claim all business obligations are fulfilled**.

### 9.2. Backlog Control Table

| Work Category | Indicator | Criteria Before Handoff / Closure |
| --- | --- | --- |
| Ready queue | Depth and oldest ready age increasing | Rate and age controlled, capacity headroom present |
| In-flight | Workers holding jobs long without committing | Heartbeats/timeouts active and investigation owner assigned |
| Scheduled / retry | Delayed retries, rising attempt counts | Retry budget, backoff, and side-effect limits enforced |
| DLQ | Messages routed to error branch | Triaged and owned; no bulk blind replay |
| Orphan operations | Missing final state transitions | Reconciled against ledger/audit with clear escalation |
| Unknown payment outcome | Caller timed out while provider may have committed | No blind re-charges; idempotency verified |
| Legacy client/tenant cohort | Branch still failing despite good global average | Cohort gates met, remediation plan or degraded notice in place |

### 9.3. Backlog Drain Estimates Must State Assumptions

Suppose a backlog of **1,200 invoice jobs** exists when workers become healthy; new arrivals are **250/min**, and successful completions reach **350/min**. Assuming these are **non-duplicated logical operations**, steady throughput, and negligible DLQ/requeue churn:

```text
Net backlog drain rate = 350 - 250 = 100 jobs/min
Estimated drain time   = 1,200 / 100 = 12 minutes
```

This is an **estimate under assumptions**, not a promise. Throughput can drop due to job mix, DB bottlenecks, or rate limits; retries and oldest age can fluctuate. Track actual completions, in-flight, DLQ, job age, and final states. If ready queue depth drops because errors move to the DLQ, that is **not** functional restoration.

### 9.4. Risks When Re-Enabling Data Processing

During an incident, re-enabling a refund handler or replaying invoice events can cause side effects. Before running:

1. Identify *operation ID*, event ID, idempotency key, and key scope.
2. Reconcile committed states in the DB/provider before retrying.
3. Verify compatibility between older messages and new consumers/schemas.
4. Test on a safe cohort, throttle rates, and monitor duplicates.
5. Ensure authorization, audit trails, owners, stop conditions, and rollback/reconciliation plans.
6. Never use "full functional recovery criteria" as an excuse to **rush re-enabling an unsafe feature**.

**Data safety is a hard gate**, never a metric to trade off for a few percentage points of completion.

## 10. Hypothetical Case Study: API Healthy While Refunds and Invoices Remain Unrecovered

> **All metrics, SLIs, timestamps, names, and decisions in this section are fictional for learning the workflow.** Thresholds do not represent universal standards or recommended production configs.

### 10.1. Defining Full Functionality Before Investigation

An order management platform has three critical in-scope journeys:

- **Checkout:** logical order reaches CONFIRMED within **2 minutes**, zero duplicate charges.
- **Refund:** valid refund requests reconciled with provider/ledger within **5 minutes** per hypothetical contract.
- **Invoice:** accurate invoice generated, authorized, and downloadable within **3 minutes**.

Prior to the incident, the team and business owner agreed on **illustrative recovery gates**:

| Feature | Required On-Time Rate | Stability | Non-Negotiable Constraints |
| --- | --- | --- | --- |
| Checkout | ≥ 99.0% | Two consecutive mature 10-minute cohorts | No duplicate payments/orders |
| Refund | ≥ 99.0% | Two consecutive mature 10-minute cohorts | No duplicate or wrong-amount refunds |
| Invoice | ≥ 98.5% | Two consecutive mature 10-minute cohorts | Correct tenant file and downloadable |
| All | Critical cohort gates, adequate telemetry coverage | Under representative load, no regressions | Pending/unknowns owned per policy |

**Disabled features** never count as passing due to lack of requests. If any capability is intentionally disabled or unverified, overall status is at most **degraded/partial** unless scope was transparently adjusted under policy.

### 10.2. Timeline Across Recovery Levels

| Hypothetical Time | What Happened | Status That Can Be Declared |
| --- | --- | --- |
| 13:40–13:50 | All three features at baseline, telemetry healthy | Normal |
| 14:02 | New worker configuration fails event processing; refunds disabled to protect payment state | Incident begins with candidate trigger |
| 14:05 | Checkout completion drops, invoice queue age rises | T0 user impact |
| 14:09 | Business SLI alert fires; IC opens bridge and assigns roles | Investigating |
| 14:16 | Worker rollback effective, API pods Ready | Mitigation applied |
| 14:20 | Gateway 2xx/202 near **99.9%**; login/catalog healthy | Technical service back up |
| 14:25 | Checkout workers recovering, yet backlog remains and refund flag OFF | Partially recovering |
| 14:35 | New checkouts near gate; invoices still late, refunds not yet re-enabled | Core checkout better, **not full functional** |
| 14:42 | Payment SME verifies idempotency/ledger; limited refund canary enabled | Verifying re-enable |
| 14:50 | Refunds opened to full scope with guardrails; outcomes maturing | Partial recovery |
| 15:00 | Invoice capacity improved after downstream check; backlog draining | Still cannot declare full |
| 15:10–15:20 | First verification window | Not yet two windows |
| 15:20–15:30 | Second window | Must wait for 5-min refund deadline + ingest |
| 15:37 | Both windows mature, audits and backlogs verified | Basis to propose full functionality |
| 15:40 | IC confirms full functional restoration per illustrative gates | Fully restored within scope |
| After 15:40 | Monitoring and residual work handed off | Monitoring, post-incident review |

Each timestamp is **hypothetical**. If telemetry lag exceeded 2 minutes or the refund provider confirmed slower than assumed, **15:37 would be insufficient** and the decision must shift later. Never use deploy/rollback time as the user restoration timestamp.

### 10.3. Data Table with Consistent Units and Clear Denominators

Each cell shows **on-time successful logical operations / eligible mature logical operations**. All windows are 10 minutes, though each feature has different volume; denominators do not represent the exact same user group:

| Phase / Window | Checkout (n=1,000) | Refund (n=125) | Invoice (n=250) |
| --- | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 995 / 1,000 = **99.5%** | 124 / 125 = **99.2%** | 248 / 250 = **99.2%** |
| Incident 14:10–14:20 | 780 / 1,000 = **78.0%** | **DISABLED**, do not infer success from 0 requests | 152 / 250 = **60.8%** |
| API up 14:20–14:30 | 930 / 1,000 = **93.0%** | **DISABLED**, never treat as 100% | 190 / 250 = **76.0%** |
| Partial 14:50–15:00 | 992 / 1,000 = **99.2%** | 123 / 125 = **98.4%** | 245 / 250 = **98.0%** |
| Verify 1, 15:10–15:20 | 994 / 1,000 = **99.4%** | 124 / 125 = **99.2%** | 248 / 250 = **99.2%** |
| Verify 2, 15:20–15:30 | 993 / 1,000 = **99.3%** | 124 / 125 = **99.2%** | 247 / 250 = **98.8%** |

In the two windows where refunds were **DISABLED**, this example assumes the UI blocked initiating refunds, leaving zero valid requests to compute a rate. The DISABLED feature flag state and customer journey check **are sufficient to establish the capability is unavailable**; never interpret zero errors as health. If rejected refund intents are tracked independently, analyze them under availability SLI definitions rather than excluding them from impact.

**Conclusions from the table:**

1. At 14:20, the gateway was healthy, yet checkout was only 93.0%, refunds were off, and invoices were 76.0%: **partially back online, not fully recovered**.
2. During 14:50–15:00, checkout cleared the 99% gate, while refunds (**98.4%**) missed 99% and invoices (**98.0%**) missed 98.5%; status remained **partial/degraded**.
3. Both verification windows met checkout ≥ 99%, refund ≥ 99%, and invoice ≥ 98.5%, demonstrating **rate gates** passed for each capability within scope.
4. **Other gates** still require checks: unknown outcomes, duplicate refunds, invoice permissions, backlog, canary/stable/client versions, sampling, and flag states.
5. Full restoration is confirmed by the IC **after** both final cohorts mature and data is verified—not automatically at 15:30.

No single denominator represents all features with one "service health %" score. Averaging across 1,000 checkouts, 125 refunds, and 250 invoices hides severe degradation in refunds.

### 10.4. Checking Calculations and Avoiding Misreads

During the partial phase:

```text
Checkout = 992 / 1000 = 99.2%  (passes rate gate)
Refund   = 123 / 125  = 98.4%  (fails 99.0% rate gate)
Invoice  = 245 / 250  = 98.0%  (fails 98.5% rate gate)

=> CANNOT declare full functionality.
```

Two verification windows:

```text
Verify 1: Checkout 99.4% ; Refund 99.2% ; Invoice 99.2%
Verify 2: Checkout 99.3% ; Refund 99.2% ; Invoice 98.8%

=> Rate gates pass across two windows if data is complete and semantically valid.
=> Must still verify safety, backlog, stability, and feature coverage.
```

**Statistical note:** Refunds have 125 operations in 10 minutes. Even though 124/125 > 99%, that rate carries sampling variance; sample requirements, representativeness, and stability windows must follow service risk and SLOs. Never use a small sample to claim all refund variants are healthy, especially if rare refund types or older clients take different routes.

### 10.5. Capability Matrix at Key Milestones

| Capability | 14:20 – API Ready | 15:07 – Partial | 15:40 – Hypothetical Full |
| --- | --- | --- | --- |
| Checkout | DEGRADED: 93% on-time | HEALTHY in measured window, continuing monitoring | HEALTHY |
| Refund | DISABLED | DEGRADED: 98.4%; re-enabled | HEALTHY and reconciled |
| Invoice | DEGRADED: 76%; queue growing | DEGRADED: 98%; backlog remains | HEALTHY; queue/safety gates pass |
| Core user identity | HEALTHY | HEALTHY | HEALTHY |
| Data correctness | UNKNOWN: under review | Not all unknown outcomes verified | Meets policy audit/handoff criteria |

These statuses are **conclusions based on illustrative gates and hypothetical data**. If unknown refunds or cross-tenant invoices remain, hard safety gates fail and the IC **must not declare full restoration** even if percentages pass. Even when older pending items are handed off with owners per policy, updates must state that some customers still have pending tasks rather than claiming "no remaining impact."

### 10.6. Why Not Re-Enable Refunds as Soon as the API Is Ready?

Refunds carry monetary side effects. When a refund request times out, the provider may **have already received and processed it** even if the caller saw no response. Re-enabling handlers and replaying refund jobs with new idempotency keys risks multiple refunds.

In this hypothetical case, the payment SME first:

- Reconciles pending refund intents against the provider/ledger.
- Verifies idempotency keys, duplicate handling, and webhook/event schemas.
- Checks feature flag/routing for target cohorts and permissions.
- Uses safe checks or sandboxes per provider contract.
- Enables a guarded canary tracking duplicate counts, errors, throughput, and state consistency.
- Expands only after outcomes mature, rather than waiting for widespread errors to turn it back off.

**Reasonable trade-off:** refunds return slightly later while preventing financial loss or data corruption. Communication must note that refunds remain temporarily restricted rather than hiding behind "service operational."

### 10.7. Status Updates Matched to Actual Recovery

**14:21 – Service accepting requests again, not yet full:**

> Core APIs are now accepting requests again, though some orders are not yet confirming on time. Refund functionality in region A remains temporarily restricted to protect transaction consistency, and invoice generation is still delayed. The team is draining backlogs, verifying business outcomes, and confirming safety conditions before re-enabling each capability.

**14:56 – Capabilities recovering:**

> Checkout completion rates have improved across monitored cohorts. Refunds have been re-enabled under close monitoring but have not yet met full verification thresholds, and invoicing still experiences elevated latency. The Incident Commander continues coordinating backlog processing and tracking transactions with unknown outcomes.

**15:40 – Full restoration per case policy:**

> Checkout, refund, and invoicing journeys within the affected scope have met verified service and safety criteria across observation windows. Remaining items requiring follow-up have assigned owners and workflows; we are continuing post-recovery monitoring and will provide updates if signs of recurrence appear.

Never include PII, order/refund IDs, or internal trace payloads in public updates. When evidence is incomplete, say "recovering" or "core capabilities restored with restriction X" instead of "fully back to normal."

## 11. Runbook for Confirming Full Functional Restoration

### 11.1. A "Functional Contract" Tied to Recovery Gates

The following YAML is **training material**, not a configuration to copy verbatim:

```yaml
service: order-platform
purpose: "TRAINING_EXAMPLE_ONLY"
recovery_scope:
  region: region-A
  capabilities:
    - checkout_confirm
    - refund
    - invoice_download
  cohorts:
    - web
    - mobile_supported
measurement:
  unit: logical_business_operation
  time_source: event_time_utc
  require_mature_outcomes: true
  validate_denominator: true
gates:
  checkout_confirm:
    on_time_success_min: "99.0%"
    deadline: "2 minutes"
    safety: "no duplicate charge/order"
  refund:
    on_time_success_min: "99.0%"
    deadline: "5 minutes"
    safety: "ledger/provider reconciled; no duplicate refund"
  invoice_download:
    on_time_success_min: "98.5%"
    deadline: "3 minutes"
    safety: "correct tenant and document"
  stability:
    windows: "2 consecutive mature 10-minute cohorts"
  observability:
    required: "fresh business SLIs and audit or safe alternatives"
  residual:
    required: "queue/DLQ/unknown have owners and safe plan"
release:
  order: "dependency -> feature canary -> scope expansion"
  stop_on: "data correctness violation, SLI regression, unsafe load"
  approver: "Incident Commander under local policy"
  after_full: "enhanced monitoring + residual handoff"
```

In production, define **in-scope capabilities**, criticality levels, specific thresholds, who is authorized to change them, and sufficient evidence for each gate. These artifacts do not supersede payment, security, or legal compliance policies.

### 11.2. Checklist Before Marking a Feature HEALTHY

- [ ] Feature flag/routing is **actually enabled** for the target cohort, not just `deploy succeeded`.
- [ ] Necessary dependencies verified along the live request path.
- [ ] Semantically accurate, on-time end-to-end success observed.
- [ ] Business SLI has valid counts/denominator, mature outcomes, and trusted sources.
- [ ] If low traffic, appropriate synthetics/tests passed; unverified scope explicitly documented.
- [ ] Access permissions, data accuracy, idempotency, and final states verified.
- [ ] No downstream capacity risk, retry storm, or duplicate side-effect risk present.
- [ ] Relevant queues/in-flight/DLQ/unknowns are controlled and owned.
- [ ] Canaries, versions, regions, and tenants/roles evaluated across intended scope.
- [ ] Evidence links or incident log snapshots recorded with sign-off per procedure.

### 11.3. Checklist Before Declaring "Full Functionality Restored"

- [ ] **All** in-scope capabilities are HEALTHY, with no unaddressed DISABLED/DEGRADED/FAILED/UNKNOWN items under policy.
- [ ] Zero requests / zero errors on a disabled feature is not treated as proof of success.
- [ ] Two or more stability windows (if required by runbook) have passed deadline and ingest lag.
- [ ] End-to-end user journeys—not just health probes or HTTP 2xx—verified.
- [ ] Hard safety gates for payments, authorization, and data integrity all pass.
- [ ] No critical segment is masked by global averages.
- [ ] Legacy pending, retries, DLQs, and unknown outcomes have valid dispositions or handoffs.
- [ ] Traffic/capacity is representative—not healthy only under 90% load shedding.
- [ ] Telemetry coverage and semantic correctness are trustworthy.
- [ ] Feature owners, payment/DB SMEs, and the Incident Commander agree on scope, decision, and communication.
- [ ] Post-recovery monitoring plan and incident reopen conditions are clear.

An organization may declare **"core service recovered, known degradation remains"** before all items above pass. In that case, **never use the "full functionality" label**, and keep the capability status table visible in relevant operational channels.

## 12. Decisions and Responsibilities in Incident Command

| Role | What to Verify or Decide |
| --- | --- |
| **Incident Commander (IC)** | Locks functional scope, severity, user-impact priority, approves re-enablement and recovery status |
| **Functional / Business owner** | Confirms core journeys, acceptable thresholds, and capabilities lost under fallback |
| **Investigator / SRE** | Gathers SLIs, cohorts, traces, configs; separates technical health from business outcomes |
| **Remediation lead** | Re-enables features one by one with rollback, guardrails, and load controls |
| **Payment / Data SME** | Reconciles unknowns/duplicates, verifies idempotency, data, and legacy transactions |
| **Communications lead** | Accurately states restored features, restricted features, residual impact, and plans |
| **Scribe** | Maintains capability matrix, `T_effective` timestamps, evidence, and residual owners |

### 12.1. Recognizing Two Coordination Failures

**Failure A – Everyone watches only their own service dashboard.** The API owner reports "100% green endpoints," the worker owner reports "queue draining," yet nobody checks refunds. The IC needs a **cross-functional journey matrix**, not isolated per-service reports.

**Failure B – Re-enabling everything at once to shorten the incident.** If refunds, invoices, and notifications all turn on together, downstream systems may overload abruptly, metrics blur together, and data accuracy remains unverified. The IC should coordinate **in order of risk and capacity**, except where well-grounded emergency mitigation requires parallel actions.

### 12.2. When Is Extended Degraded Mode Acceptable?

It can be reasonable when non-essential features stay off to keep checkout and payments safe. However, you must:

- Record the **missing capability**, affected cohorts, and start time.
- State **support obligations / alternative workarounds** if any.
- Assign an owner, re-evaluation deadline, re-enable criteria, and escalation path for new issues.
- Communicate clearly; never say "100% recovered" while restrictions persist.
- Never violate hard security, financial, or legal constraints.

Closing an incident in degraded mode can be valid **if organizational policy permits and residual impact is accepted**; this is an **operational decision**, distinct from claiming "full functionality has returned."

## 13. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Equating Pod Ready with full recovery | Misses async business paths | Measure business SLIs and capability matrix |
| Rolling all endpoints into one availability % | Masks small cohorts or rare features | Segment by feature/cohort and sample count |
| Treating a disabled feature as "0 errors" | False health report from 0 demand/attempts | Track DISABLED status explicitly |
| Calling fallback full functionality | Ignores degraded quality or staleness | Document degraded mode and user impact |
| Re-enabling refunds as soon as API is up | Risk of duplicate refunds / unknown outcomes | Idempotency, ledger reconciliation, guarded canary |
| Treating queue ACK as business success | Jobs may not have committed or may have corrupted data | Audit final states and end-to-end checks |
| Ignoring legacy clients/versions | Cohorts continue failing despite healthy aggregate | Matrix across supported cohorts |
| Concluding from 1 synthetic pass | Fails to represent load distribution or permissions | Combine synthetics with business telemetry |
| Not waiting for mature outcomes | Misreads async workflow success | Use started_at cohorts and deadline/ingest lag |
| Scaling up unconditionally to drain backlog | Downstream saturation | Capacity headroom, retry budgets, and guardrails |
| Clearing backlog with blind replays | Duplicate side effects, corrupted data | Classify, enforce idempotency, rate limit |
| Announcing only "service operational" | Users still hit disabled features | Communicate specific capabilities and states |
| Assuming recovered means postmortem is done | Misses long-term improvements | Separate closure from follow-up ownership |

## 14. Blameless Postmortems and Recovery Capability Improvements

A postmortem must separate **technical restoration** from **final functional restoration**, along with the gap between them. Rather than blaming "on-call closed the incident too early," ask:

- Why did health checks/alerts focus on gateway 2xx without showing refunds/invoices were disabled?
- Why did the runbook omit a list of **protective flags** and their re-enable criteria?
- Were low-traffic features overlooked due to lack of real-user samples?
- Were any data obligations or unknown outcomes left unowned?
- Why did invoicing take so long to recover after workers came back? Were there capacity, queue age, or compatibility issues?
- Which backpressure, isolation, or canary mechanisms were missing?
- Did degraded-mode communications accurately convey impact to users?

### 14.1. Incident Summary and Functional Gap Template

```text
Incident / service / business owner:
Affected user journeys, cohorts, baseline, SLI contract:
T0 impact / T_detect / T_mitigate / T_technical_up:
T_core_journey_restored / T_full_functional_restored / T_close:
Capability matrix at each milestone:
Restricted feature flags / circuit breakers and reasons:
Unhealthy async dependencies / stages:
Business outcomes, denominator, maturity, source quality:
Pending / backlog / DLQ / unknown and reconciliation plan:
Canary re-enablements and side effects / guardrails:
User communications and degraded-mode details:
Open causal questions:
Action items, owners, validation criteria, game days:
```

This is an **information template**, not a configuration command. These timestamps measure "time from API up to full functionality" separately from detection and mitigation times. Never force every incident into a **single root cause** when multi-layer components produced distinct impacts.

### 14.2. Evidence-Linked Improvement Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Readiness does not reflect user flow | User journey SLIs and synthetics testing write/async paths | Game day: API 202 green while worker paused |
| Refunds stay OFF after rollback | Feature restriction ledger + re-enable runbook | Drill coordinating feature re-enable with owner/guardrails |
| Invoice queue lingers too long | Queue age & completion SLI alerts; capacity planning | Staging load test measuring safe drain duration |
| Zero traffic on rare features | Test tenants/synthetics checking state and execution permissions | Drill restoring low-usage capabilities |
| Legacy clients keep failing | Segmented dashboards for supported versions | Canary test with affected legacy mobile cohort |
| Many unknown payments | Clear idempotency, reconciliation, and audit | Timeout-after-commit test without duplicates |
| Updates only state "up" | Degraded-mode templates naming capabilities/impact | Exercise drafting partial vs. full recovery updates |
| Forgotten feature effective time | `T_apply`/`T_effective` instrumentation for flags | Verify active config logs at workers/routes |

### 14.3. Game Day: "API Green, Feature Still Broken"

A guarded drill in sandbox/staging:

1. Keep API and health checks returning normal success.
2. Slow an asynchronous worker to build a simulated invoice backlog.
3. Disable refunds via feature flag and verify UI synthetics detect unavailability.
4. Give on-call a dashboard showing only gateway 2xx; challenge them to uncover business impact.
5. Build a per-cohort capability matrix and define safety gates.
6. Bring workers back while leaving a batch of legacy jobs pending; require distinguishing technical up from functional recovery.
7. Re-enable refunds using safe procedures without executing real charges/refunds.
8. Declare full functionality only after mature outcome windows, audits, and reconciliation; draft accurate status updates.
9. Review gaps in telemetry, ownership/approvals, runbooks, and alerts.

Never inject faults or execute real payments/refunds in production without explicit authorization; drills must have stop switches and rollback plans.

## 15. Self-Check Exercises

**Exercise 1 – Readiness green.** 100% of pods are Ready and gateway 2xx is 99.9%, yet the refund flag remains OFF. Can full functionality be declared?

**Hint:** No, because an in-scope capability is still DISABLED. You may state API paths are operating while refunds remain restricted. Check the per-capability matrix and gates.

**Exercise 2 – Zero traffic.** The refund endpoint has 0 requests and 0 errors since the feature was disabled. Does that mean refunds are at 100%?

**Hint:** No. There is no denominator to compute success, and the feature is off. Check availability state, safe synthetics, and user journey entrypoints.

**Exercise 3 – Core vs. full.** Checkout reaches 99.5% on-time, while invoices are at 92% when invoicing is within the committed recovery scope. What is the accurate status?

**Hint:** Core checkout may be healthy; overall service remains DEGRADED/PARTIAL, not full. Document the failing feature, owner, and plan rather than claiming "fully back to normal."

**Exercise 4 – Per-feature rates.** With thresholds checkout ≥ 99.0%, refund ≥ 99.0%, invoice ≥ 98.5%, a partial cohort has checkout 992/1000, refund 123/125, and invoice 245/250. Which features fail?

**Hint:** Checkout 99.2% passes; refund 98.4% and invoice 98.0% fail. Do not average the three rates and declare full restoration.

**Exercise 5 – Immature outcomes.** Refunds take up to 5 minutes to confirm. At 15:30, can you assert all operations started in 15:20–15:30 finished on time?

**Hint:** Not yet. Operations near 15:30 have deadlines up to ~15:35, plus ingestion delay. Conclude only after the cohort ages out and sources are verified.

**Exercise 6 – Re-enabling too fast.** Someone proposes turning on the refund handler and replaying all DLQ messages once the API is Ready. What must be checked?

**Hint:** Idempotency, provider/ledger states, event schemas, duplicate handling, capacity, authorization, owners, guarded canary, and stop plan. Never bulk-replay as a test.

**Exercise 7 – Read path healthy, write path broken.** The order dashboard displays normally, yet new orders cannot be created. Is this full functionality?

**Hint:** No. The read path is only one capability; verify the write journey, final states, permissions, and business outcomes.

**Exercise 8 – Ready queue drops.** Invoice ready backlog drops from 500 to 0, yet DLQ rises by 400 and downloadable invoices stay flat. Has the invoice capability recovered?

**Hint:** No. Ready queue drops do not prove files were created properly. Check final states and triage the DLQ; never replay just to clear dashboards.

**Exercise 9 – Backlog estimate.** Backlog is 1,200 jobs, arrivals 250/min, completions 350/min. Assuming steady rates and no requeues, roughly how long to drain?

**Hint:** 350 − 250 = 100 jobs/min; roughly **12 minutes**. Monitor throughput variance, job mix, and final states.

**Exercise 10 – Rare feature.** Zero user refunds occurred across two observation windows, though a synthetic test passed in the provider sandbox. Can you assert real users hit 99%?

**Hint:** No. You can state the feature is enabled and conditional synthetic checks passed; lacking real-user samples, describe the limitation, monitor as traffic returns, and follow approved policy.

**Exercise 11 – Non-equivalent fallback.** Search returns 200 using stale cache with 24-hour-old data when users need live inventory. Can it be marked HEALTHY?

**Hint:** Not if freshness is part of the contract; mark DEGRADED and state the limitation. High 200 rates do not guarantee information accuracy.

**Exercise 12 – Residual handoff.** All new capabilities work, yet 30 customer invoices remain pending. When can the incident close?

**Hint:** Depends on policy. If handoff is allowed, assign an owner, deadline, support channel, and accepted risk, and **never claim all invoices are done**. If policy requires zero pending before recovery, keep the incident in recovering status.

**Exercise 13 – Communication.** Rewrite "Service is completely back" when checkout is healthy, refunds are disabled, and invoices remain slow.

**Hint:** "Checkout journeys have returned to stable operation. Refunds remain temporarily restricted to protect transaction consistency, and invoice generation is currently delayed. The team continues restoring these two capabilities and monitoring remaining backlog."

**Exercise 14 – Full evidence.** Both cohorts pass SLI thresholds, yet an audit reveals duplicate refunds on three transactions. Can full restoration be declared?

**Hint:** No. A hard safety gate failed despite passing completion rates. The IC must contain the risk, reconcile, and confirm no recurrence before concluding.

---

**Key Takeaway:** **Service resumption** is necessary but insufficient. Live processes, Ready pods, HTTP 2xx, and a few smoke tests show **technical segments** are up; **full functional restoration** requires all declared in-scope journeys to operate accurately, on time, safely, and with adequate evidence across all critical cohorts. When capabilities remain DISABLED, DEGRADED, or UNKNOWN, state **partial recovery** clearly and proceed with controlled re-enablement. Incident Command confirms recovery via a capability matrix, business SLIs, safety gates, and backlog resolution; gaps in alerts, runbooks, and coordination become action items in blameless postmortems.

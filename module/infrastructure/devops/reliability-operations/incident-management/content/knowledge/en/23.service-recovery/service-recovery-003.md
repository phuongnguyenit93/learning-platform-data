# Verifying Business Journeys and Critical User Roles

## Learning Objectives

After this lesson, learners can:

- Distinguish **a service ready to accept requests**, **an active endpoint**, and **a technical call returning success** from **a business journey completing on time for the right user role**.
- Build a **journey × role × cohort matrix** so buyers, sellers, support agents, finance/admin teams, and impacted edge segments are never overlooked.
- Verify both **authorized execution** (*positive authorization*) and **denial of unauthorized access** (*negative authorization*), including tenant/organization boundaries, data scope, and sensitive action permissions.
- Select safe verification evidence: **logical-operation business SLIs, final states, audits, end-to-end synthetics, traces/logs, feature flags, and async reconciliation**, understanding each source's limits.
- Define recovery gates per journey and role, mature outcome windows, data freshness, safety invariants, backlog handling, and recovery/closure criteria.
- Coordinate recovery verification in **Incident Command**, communicate accurately when only some roles/features are healthy, and improve runbooks, blameless postmortems, and response drills.

## 1. Why Verify from Each Role's Perspective?

A transaction platform might report **99.9% HTTP 2xx** after a rollback while different user groups face distinct failures:

- **Buyers** create orders and get tracking numbers, yet never see orders reach confirmed status.
- **Sellers** log in successfully, yet confirming an order returns `403 Forbidden` because the gateway parses a role claim incorrectly.
- **Support agents** view ticket lists, yet cannot perform valid support actions within their granted scope.
- **Finance analysts** still pull payment reports normally, yet their success does not prove seller workflows recovered.

An aggregate service dashboard can let **high buyer traffic** mask severe error rates among sellers or support agents. If the Incident Commander sees green gateway charts and declares "full service recovery," the team risks missing both business impact and authorization failures.

In the **Service Recovery** chapter of **DEVOPS_INCIDENT_MANAGEMENT**, the goal is to verify outcomes after detection, severity triage, investigation, and mitigation: **who needs to do what, how reliably it succeeds, whether data is accurate and safe, and what remains restricted?**

> **Core Principle:** A service is not "recovered for everyone" merely because it recovered for **one** user group. Moreover, permitting more actions is not always better: **allowing unauthorized access is a safety failure**, not a success.

### 1.1. Why Familiar Metrics Are Not Enough

| Healthy-Looking Signal | What It Actually Checks | What Still Needs Verification |
| --- | --- | --- |
| Liveness/readiness passes | Process and instance satisfy health probe logic | Whether journeys have right permissions, data, and timeliness |
| Gateway returns 200/202 | One HTTP hop succeeded | Final state of checkout, invoicing, callbacks, delivery |
| `up == 1` | A target was scraped successfully | User impact and correctness across roles |
| CPU/DB latency normalizes | Some resource pressure eased | Whether previously impacted customers finished or reconciled |
| Admin user can log in | Auth path for one role works | Other roles, execution rights, and tenant isolation |
| No `403`s on dashboard | No 403s recorded in that view | Whether features are off, role has no traffic, or metrics dropped |
| Synthetic buyer checkout passes | One path, account, and cohort work | Seller/support/finance, legacy clients, other tenants, failure paths |

### 1.2. Distinguishing Technical, Functional, and Role-Based Recovery

| Verification Level | Question | Example |
| --- | --- | --- |
| **Infrastructure / service up** | Are processes, gateways, connections, and probes working? | Pods Ready and API responding |
| **Feature available** | Is the feature enabled for the right cohorts and routes? | Seller confirm button no longer flag-disabled |
| **Role can use feature** | Can an authorized principal perform a valid operation? | Seller in shop A confirms order A |
| **Role is correctly restricted** | Are unauthorized principals blocked at every boundary? | Seller in shop B cannot view/edit shop A orders |
| **Business outcome achieved** | Is the final state accurate, on time, and audited? | Order transitions appropriately to CONFIRMED/READY |
| **Operational recovery** | Are critical cohorts stable and backlogs handled? | Role/cohort gates pass; residual work has owners |

Do not conflate "role can use" and "role is correctly restricted": **false deny** blocks legitimate users; **false allow** risks unauthorized data exposure or tampering. Both are critical during recovery verification.

## 2. Concepts to Distinguish: User, Identity, Role, Permission, Policy

### 2.1. Who Is the "User" in a Journey?

A **role** is a system bundle of responsibilities/permissions; a **user** or service account is a specific principal that may hold multiple roles. Systems also track:

- **Actor:** the principal sending the request.
- **Subject / resource:** order, invoice, account, or report the actor targets.
- **Action:** read, create, edit, approve, refund, export report.
- **Context:** tenant/organization, region, order status, device, time, authentication level, risk flags.
- **Policy decision:** allow or deny per RBAC/ABAC and business rules.
- **Business outcome:** whether the action executed and committed properly.

One principal may act as both **buyer** and **seller**, yet each request must establish **which role and tenant context** applies. Never infer roles from email names, URLs, or unverified client-supplied claims.

### 2.2. Separating Authentication from Authorization

| Layer | Meaning | Recovery Failure Modes |
| --- | --- | --- |
| **Authentication (AuthN)** | Verifies who the principal is | SSO/token refresh broken; MFA fails; expired sessions |
| **Authorization (AuthZ)** | Determines what actor can do on which resource | Valid seller gets 403; support views wrong tenant; finance granted refund power |
| **Business validation** | Checks transaction rules beyond permissions | Canceled order cannot be confirmed; refund exceeds balance |
| **Workflow execution** | Processes task and commits final state | API returns 202 while worker stalls; webhook delayed |
| **Audit / reconciliation** | Verifies who did what to which object, and final result | Mutation without audit or duplicate side effects |

On an HTTP API, `401` usually indicates missing or invalid credentials, while `403` indicates an authenticated principal lacking permission, depending on contract. **Do not lump all 4xx into service errors**, nor treat every 403 as "healthy because security is blocking."

- **Expected denial:** seller from shop B tries to access shop A's order and is denied per policy. This is **correct**.
- **Unexpected denial (false deny):** seller from shop A authorized to confirm order A gets rejected. This is a **functional failure**.
- **Unexpected allow (false allow):** seller from shop B views or edits shop A's order. This is a **correctness/safety violation**, even with HTTP 200.

### 2.3. Authorization Has Multiple Layers and Latency

A valid journey may traverse:

```mermaid
flowchart LR
    U[Actor with role and tenant] --> I[IdP / SSO / MFA]
    I --> G[Gateway / session policy]
    G --> A[Application AuthZ]
    A --> D[(Resource ownership / tenant checks)]
    D --> W[Business workflow]
    W --> E[(Audit and final state)]
```

Successful user login does not prove API authorization works. Gateway pass-through does not prove application/data layers checked resource ownership. **Success must hold at every responsible layer**; never disable AuthZ at any layer during emergency recovery just to "let users through."

Common traps after rollout or rollback:

- Claims inside older access tokens reflect pre-change **role mappings**.
- Cached roles or permissions with unexpired TTLs cause old and new tokens to behave differently.
- Gateway, backend, and workers run **different policy versions**.
- Tenant ID / organization context gets dropped across queues or callbacks.
- Support sessions require **step-up authentication / MFA** for sensitive actions while basic reads still work.
- Service-to-service identities hold system privileges distinct from end-user rights; never use a service account to "proxy" all roles during testing.

Therefore, recovery testing should include **pre-existing tokens**, **fresh logins/sessions**, required **MFA/step-up flows**, and all supported client versions.

## 3. From Service to a Journey × Role × Cohort Matrix

### 3.1. Defining a Business Journey

A **journey** is more than an endpoint name. It includes:

1. **Eligible initiator** and tenant/role context.
2. **Entrypoint:** UI, API, mobile app, webhook, or job scheduler.
3. **Valid steps** and required permissions.
4. **Final state** or user-visible result.
5. **Deadline** per user experience or business contract.
6. **Safety guarantees:** integrity, authorization, idempotency, and audit.
7. **Valid error path:** clear feedback when denied for missing permissions or business rules.

For instance, "seller confirms dispatch" does not stop at `POST /orders/{id}/dispatch` returning 200. It may require verifying the order belongs to the shop, actor authorization, valid order status, single event recording, synced `DISPATCHED` state, and timely visibility to the buyer.

### 3.2. Matrix of Responsibilities, Permissions, and Expected Outcomes

| Role | Journey That Must Work | Positive Check: Allowed | Negative Check: Must Be Denied |
| --- | --- | --- | --- |
| **Buyer** | Create order, pay, view own order status | Creates valid logical order, sees confirmation on time | Cannot read/edit another buyer's order or cross-tenant invoices |
| **Seller** | View shop orders, confirm packing/dispatch | Confirms/dispatches valid order in assigned shop | Cannot dispatch another shop's order or alter payment outcome |
| **Support agent** | Lookup/update tickets within granted scope | Updates ticket with proper scope and audit; stays within limits | Cannot open out-of-scope tenant data or issue unauthorized refunds |
| **Finance analyst** | View reconciliation reports and settlement status | Reads reports for right org and authorized timeframe | Cannot edit orders or issue refunds with read-only permissions |
| **Privileged operator** | Service recovery / reconciliation per granted authority | Uses approved tools with audit and least privilege | Cannot bypass financial controls or tenant boundaries using admin rights |

These are **illustrative permission models**; real products must follow approved policies. A "support" role **does not automatically** access every customer, and "operator" **does not mean** unlimited privileges.

### 3.3. Adding Dimensions to Catch Segments Hidden in Averages

A role might work on web yet fail on legacy mobile; or work for tenant A yet fail for tenant B. Verification matrices should consider:

| Dimension | Segment Examples | Risk If Ignored |
| --- | --- | --- |
| **Role / permission bundle** | Buyer, seller, scoped support, read-only finance | High-traffic flows hide permission errors on rarer roles |
| **Tenant / organization** | Shop A/Shop B, large/small orgs | Cross-tenant leaks, wrong ownership |
| **Region / zone** | Region A, B | Regional Auth gateway/IdP cache or queue failures |
| **Client / session age** | Web, legacy mobile, new token, cached token | Outdated claims/SDKs/versions |
| **Feature state** | On, canary, disabled, fallback | 0 errors because feature is turned off |
| **Operation type** | Read, write, async callback, privileged action | One healthy route does not prove others work |
| **Business condition** | New, canceled, refunded, pending orders | Skipped validation or broken state transitions |
| **Integration** | Payment method, partner, SSO provider | Provider-specific failures, mismatched webhooks |

**You cannot test every combination** during an incident. Prioritize by **impact, data risk, failure history, and affected cohorts**, while explicitly recording **unverified** intersections. Financial actions and permission errors require hard gates even at low volume.

### 3.4. Verification Status Matrix

| Status | Meaning | Action |
| --- | --- | --- |
| **HEALTHY** | Sufficient evidence that journey is on time and safe in evaluated scope | Eligible for recovery gate consideration |
| **DEGRADED** | Action works but slower or more limited than committed | State impact, continue mitigation |
| **FAILED** | Authorized user cannot complete valid action | Investigate error path and outcome |
| **DISABLED** | Feature/role access intentionally disabled as safeguard | Do not use "no errors" to claim recovered |
| **UNVERIFIED** | Too few samples, missing source, key path untested | Gather safe evidence; log uncertainty |
| **UNSAFE** | Evidence of unauthorized access, wrong tenant, duplicate charges/refunds | Contain impact per runbook; hard gate fails |
| **RECOVERING** | Metrics improving, but windows or backlog incomplete | Monitor and reconcile |

A journey may be **HEALTHY for buyer web in region B** while **FAILED for seller mobile in region A**. Never update overall service status from a single cell.

## 4. Defining Recovery Gates per Journey and Role

### 4.1. Tie Final Outcomes to Service Deadlines

Each row of the matrix needs **predefined success criteria**, for example:

| Role and Journey | Final Success | Training Deadline | Evidence Source |
| --- | --- | --- | --- |
| Buyer → checkout | Logical order safely confirmed and visible to buyer | 2 minutes | Order ledger + UI/API state |
| Seller → confirm dispatch | Shop order transitions to `DISPATCHED` once, visible to buyer | 5 minutes | Audit + order state + seller response |
| Support → update case | Scoped case reflects valid state/audit, visible per contract | 3 minutes | Ticket ledger + audit trail |
| Finance → view reconciliation report | Org-scoped report, sufficiently fresh, read-only, opens within latency target | 1 minute | Report query/synthetic + access audit |

Deadlines are **hypothetical for learning**, not universal SaaS/marketplace SLAs. For capabilities outside existing SLIs, the IC and business owner must **document grounded interim criteria with an approver**, never shifting thresholds after seeing numbers just to "pass."

### 4.2. Numerator, Denominator, and Authorization Errors

A business SLI for seller confirmation could be defined as:

```text
seller_dispatch_on_time_sli
  = valid authorized seller logical dispatch intents
    recording accurate final state within 5 minutes
  / valid authorized seller logical dispatch intents
    mature at least 5 minutes for evaluation
```

Specifically:

- One **logical intent** may trigger multiple HTTP retries or event deliveries; do not count them as multiple users.
- **Erroneous 403s on valid intents** count as failures under the journey definition—never drop them from the denominator because the request "never reached the handler."
- **Correct 403s against unauthorized actors** are expected negative test outcomes—**never include them in the positive success SLI denominator**.
- Intents rejected by **valid business rules** (e.g., order already canceled) can be valid application outcomes per predefined SLI rules; separate system errors from valid business rejections.
- A UI-disabled journey may emit zero HTTP requests. Measure **ability to start the journey** and availability rather than inferring 100% success from an empty denominator.
- If outcomes remain unknown due to slow audit/ingest, categorize **unknown** separately; never drop from the denominator or mark as success.

### 4.3. Bound Formulas When Unknowns Remain

In a cohort of **250 eligible mature logical seller dispatch intents**:

- 247 are verified on-time successes.
- 2 are verified failures to meet deadline.
- 1 has an unknown final state.

When categories are mutually exclusive and the denominator is reliable:

```text
Lower bound = 247 / 250       = 98.8%
Upper bound = (247 + 1) / 250 = 99.2%

Valid SLI interval: [98.8%, 99.2%]
```

This is a **logical bound**, not a statistical confidence interval. If the gate requires **≥ 98.5%**, the lower bound passes the rate gate, **yet** the single unknown still requires reconciliation and a separate safety gate. If the target is ≥ 99.0%, you cannot declare pass or fail because the interval straddles the threshold; gather more data or follow insufficient-evidence policy.

### 4.4. Hard Safety Gates Cannot Be Offset by High Rates

A scenario with 99.9% successful checkouts where an audit finds one seller accessing another shop's orders **cannot be declared safely recovered** based on success rate alone. Common invariants to verify:

- **Tenant isolation:** actors cannot read/modify out-of-scope data.
- **Least privilege:** read-only roles cannot mutate; support uses only approved rights.
- **Separation of duties:** sensitive workflows preserve multi-step approvals where policy requires.
- **Idempotency / data integrity:** no duplicate orders/refunds/payments or corrupted state transitions.
- **Auditability:** critical actions are accurately logged without audit loss beyond rules.
- **Security posture:** never "fix" 403 errors by disabling policy checks or running all tests with admin tokens.

Seeing no unauthorized access in a handful of synthetic tests **does not absolutely prove** zero security bugs exist. Combine audits, policy tests, blast-radius controls, monitoring, and security owner sign-off scaled to real risk.

## 5. Safely Verifying Positive and Negative Paths

### 5.1. Minimum Test Scenarios per Role

| Hypothetical Persona | Positive Test | Negative Test | Must Not Be Skipped |
| --- | --- | --- | --- |
| Buyer-A | Create and view Buyer-A's order | Cannot read/edit Buyer-B's order | Payment state and invoice access |
| Seller-ShopA | Confirm valid ShopA order | Blocked from confirming ShopB order | Single state transition |
| Support-Scoped | Update assigned in-scope ticket | Cannot read out-of-scope tickets or issue unauthorized refunds | Audit / step-up MFA if policy requires |
| Finance-ReadOnly | Open OrgA report | Cannot mutate settlements or view OrgB | Data freshness and sensitive data handling |

**Negative** checks use test resources in separate test tenants and controlled test accounts; never probe real customer orders or access unauthorized data. Tests may use **synthetic test tenants**, isolated fixtures, mock data, and approved controls.

### 5.2. Verify Both UI Behavior and API Behavior

If the UI hides the refund button while the API still accepts `POST /refund` from an under-privileged token, the UI is not a trustworthy security boundary. Conversely, the API might deny properly while the UI still exposes buttons to invalid roles, causing broken UX; verify both layers within scope.

Never use one role's UI behavior alone to conclude the API enforces restrictions. Test security boundaries at the **backend/resource access layer** in authorized environments alongside audits. Never put real payloads or account passwords into incident docs or reports.

### 5.3. Old Sessions, New Sessions, and Mid-Flight Role Changes

After fixing role mapping, verify:

1. Fresh logins with right roles via SSO/OIDC/SAML per contract.
2. Pre-incident sessions/tokens, especially when tokens embed older claims.
3. Token refresh/revocation and when policy/cache changes take effect.
4. Users switching tenants/organizations under the same account.
5. Step-up MFA for sensitive operations; never disable MFA as a "workaround."
6. Principal-to-resource ownership preservation across workers/queues.

If forcing sign-outs or token refreshes is needed to apply new permissions, treat it as a **user-impacting change** requiring notification and risk review—never wipe all production sessions blindly.

## 6. Asynchronous Journeys: API 202 Is the Start, Not the Finish

### 6.1. Seller Dispatch via Worker Example

```mermaid
sequenceDiagram
    participant S as Seller-ShopA
    participant G as Gateway/AuthZ
    participant O as Order API
    participant Q as Queue
    participant W as Fulfillment Worker
    participant D as Order DB/Audit
    participant B as Buyer
    S->>G: Dispatch order in ShopA
    G->>O: Authenticated principal + scope
    O->>D: Check ownership / valid state
    O->>Q: Publish dispatch intent + operation ID
    O-->>S: 202 Accepted
    Q->>W: Deliver event
    W->>D: Update final state once
    D-->>S: DISPATCHED state available for lookup
    D-->>B: Order status updated
    Note over S,B: Journey passes only when business outcome is accurate and safe
```

If gateway handlers strip role context while workers write to the DB using a service account, the system risks **authorization bypass**. A worker receiving an event does not prove the original actor had permission. Safe architecture preserves and protects actor/tenant/authorization context across async boundaries per contract, re-checking required business invariants at execution time.

### 6.2. Measuring Both Technical and Business Outcomes

| Indicator | What It Answers | Limitation |
| --- | --- | --- |
| Dispatch API HTTP status | Was request accepted/rejected by route? | 202 is not final state |
| Classified AuthN/AuthZ outcomes | Are valid users allowed and unauthorized users blocked? | Must separate expected denials from false denies |
| Broker delivery / ACK | Was event transported/received? | ACK does not prove DB commit |
| Processing duration / queue age | Where is work slowing down? | Worker duration excludes full journey |
| Logical dispatch state | Did order validly reach DISPATCHED on time? | Must verify ownership and audit |
| Buyer visibility | Does buyer see updated order status? | May lag due to cache/notification path |
| DLQ / unknown outcomes | Did any events fail or lack results? | Ready queue dropping does not prove completion |

Similarly for payments/refunds, caller timeouts **do not prove the provider missed the transaction**. Never replay with a new idempotency key just to "raise test pass rates."

## 7. Selecting Evidence Sources and Assessing Reliability

### 7.1. Each Source Supports Part of the Conclusion

| Source | Useful For Checking | Limitation |
| --- | --- | --- |
| **Business ledger and audit** | Final logical operation, principal/role/resource, status, timing | Eventual consistency, query permissions, missing audits on failure |
| **Real-user SLI** | Live-traffic rate/latency per role/cohort | Needs entrypoint denominator and mature outcomes |
| **Synthetic end-to-end** | Specific role journey with safe fixtures | Single test cannot represent all clients/tenants/loads |
| **Gateway / AuthZ logs** | 401/403, policy decisions, role claim versions, effective times | Expected denials and false denies share 403 |
| **Distributed traces** | Hop linkage, permission checks, queues, timeouts | Sampling, dropped spans, context propagation |
| **Feature / config audit** | Where flags, policy versions, rollouts took effect | Config ON does not prove business success |
| **Support / user reports** | Catching low-traffic cohorts, UI bugs, missed flows | Delay and reporting bias |
| **Security monitoring** | Policy violations, anomalous access, privilege changes | Silence does not prove absence of issues |

**Do not treat multiple sources as independent** if they share the same collector or stream. If the business-state dashboard pulls from an event collector currently dropping events, verify against an independent ledger/audit source before declaring recovery.

### 7.2. Telemetry Needs Labels Without High Cardinality

Instrumentation best practices distinguish:

- **Low-cardinality metrics:** `service`, `route`, `role_class`, `region`, `client_version_group`, `outcome_category`.
- **Controlled high-cardinality trace/log fields:** `correlation_id`, `logical_operation_id`, `tenant_ref` where privacy policy allows; never use these as Prometheus labels.
- **Authorization audits:** policy version, decision, and reason category; never log tokens, secrets, PII, or full sensitive claims into broadly accessible stores.

A broad role class helps dashboards yet can mask distinct **permission bundles** inside that class. Investigating a specific permission failure requires granular, access-controlled audit/trace records.

### 7.3. Never Confuse "No Data" with "Healthy"

A low-traffic finance role may generate zero requests in a window; if a metric tracks `errors_total`, the `role=finance` series may not exist. That **does not prove finance works**. Check feature accessibility, telemetry health, and contract-compliant synthetics. Without enough evidence, keep status **UNVERIFIED**.

If verification relies solely on sandbox synthetics, state **"test path verified"** and note live-traffic risk remains; never turn synthetic passes into "100% finance real-user success."

## 8. Illustrative Metric Queries for Verifying Roles and Journeys

The queries below assume matching instrumentation and schemas. **Metric/label names are not universal defaults.** Verify semantics, intent definitions, sampling, role/class labels, and data sources before use.

### 8.1. HTTP Error Rate by Role: Technical Signal Only

```promql
sum by (region, role_class, route) (
  rate(http_server_requests_total{
    service="order-api",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, role_class, route) (
    rate(http_server_requests_total{
      service="order-api"
    }[5m])
  ),
  1e-6
)
```

A policy regression can cause **403 false denies** without raising 5xx errors. This ratio **cannot** confirm seller/support recovery. If the numerator series is missing, the division may return **no series** instead of 0; check denominator and coverage.

### 8.2. 403 Rate by Role: Distinguish Valid Denials from False Denies

```promql
sum by (region, role_class, route) (
  rate(http_server_requests_total{
    service="order-api",
    status_code="403"
  }[5m])
)
```

**Never label all 403s as incident errors**: they may reflect proper blocking of unauthorized calls. Measuring **false denies** requires cross-referencing **legitimate intents** and policy/resource scopes. Instrumentation can emit approved outcome categories—such as `policy_decision=deny` + `test_expected=allow` strictly within test tenants—without exposing real user identifiers in metrics.

### 8.3. Rate of Operations Reaching Final Outcomes

```promql
60 * sum by (region, role_class, journey) (
  rate(business_operations_finalized_total{
    outcome="on_time_success"
  }[5m])
)
```

This counter assumes each logical operation increments **once** upon final state. It measures completion rate by **completion time**, not directly success rate by **start-time cohort**. If operations complete late due to backlog or retries, reconcile against the mature started-at set; never divide rates from mismatched cohorts and call it a business SLI.

### 8.4. Queue Lag and Observability Loss

```promql
max by (region, journey) (
  business_queue_oldest_ready_age_seconds{
    service="order-worker"
  }
)
```

```promql
absent_over_time(
  authz_policy_decisions_total{
    service="order-api", region="region-A"
  }[10m]
)
```

Ready queue age misses in-flight/DLQ items in many brokers. `absent_over_time` only detects **zero samples matching the selector**, not why: targets could be down, metrics uninitialized, or traffic absent. Cross-check target health, heartbeats, role coverage, and independent audit logs.

### 8.5. Illustrative SQL for Success by Role and Started-At Cohort

Assume business audit table `business_operations` has **one row per logical operation**, with authenticated role captured at initiation, containing `eligible`, `on_time_verified`, `outcome_status`, `started_at`, and `deadline_at`. PostgreSQL-style query—**not for direct production execution**:

```sql
-- :window_start, :window_end, :as_of_time are bound parameters.
-- Tracks operations that have passed their deadline with reconciled outcomes.
SELECT
    role_class,
    journey,
    COUNT(*) AS eligible_operations,
    COUNT(*) FILTER (
        WHERE on_time_verified = TRUE
    ) AS verified_on_time,
    COUNT(*) FILTER (
        WHERE outcome_status = 'UNKNOWN'
    ) AS unknown_outcomes
FROM business_operations
WHERE tenant_scope = :authorized_test_or_approved_scope
  AND eligible = TRUE
  AND started_at >= :window_start
  AND started_at < :window_end
  AND deadline_at <= :as_of_time
GROUP BY role_class, journey
ORDER BY role_class, journey;
```

**Mandatory assumptions:** `on_time_verified=TRUE` and `outcome_status='UNKNOWN'` are **disjoint**, the table does not double-count retries, scope is authorized, and ingress recording did not drop inputs. Operations completing **after deadline** are known not-on-time, not unknown.

Production queries must use least privilege, indexes, narrow scopes/windows, load caps, access audits, and zero PII output. Where data is missing or delayed, report uncertainty bounds instead of exact percentages.

## 9. Verification Workflow in Incident Command

### Step 1. Lock User Impact and Critical Roles

The IC documents **who is impacted, which journeys fail, in what scope, and estimated T0**. Severity follows impact and policy, not merely p95 or HTTP errors. An issue "only" affecting a low-traffic role can still be severe if it blocks the sole staff authorized for financial reconciliation or exposes data.

### Step 2. Map Journeys and Permissions

With the business owner, security/identity owner, and service SMEs (as needed), build a role × journey × tenant × client/region matrix. Record **entrypoints, expected allows, expected denies, and final states**. Never use an admin account as a proxy for seller or support.

### Step 3. Lock Recovery Gates and Measurement Sources

For each critical journey: define logical intents, business SLI thresholds, deadlines, maturity windows, audit sources, security hard gates, and backlog/reconciliation rules. Without an existing runbook, log interim criteria with an approver—never lower thresholds after viewing results.

### Step 4. Assess Data Sources and Segmentation

Check sample counts, missing outcomes, ingest lag, sampling, role labels, policy versions, and whether denied operations are captured at the **entrypoint before AuthZ rejects them**. Dashboards recording only post-AuthZ requests can miss 100% of false denies.

### Step 5. Execute Safe Positive and Negative Tests

Prefer fixtures/test tenants and mock accounts holding appropriate roles—never privileged bypasses. Test not only request success, but also **permissions and target objects**, final states, and audits. Positive paths must yield business outcomes; negative paths must deny as expected **with zero side effects**.

### Step 6. Compare New Flow, Legacy Flow, and Versions/Sessions

After rollback or feature flag fixes, test new traffic, pending operations, retries, callbacks, DLQs, pre-change tokens/sessions, legacy web/mobile clients, and other roles. If clients require session refreshes to pick up new claims, document impact and communication channels.

### Step 7. Distinguish "Recovering" from "Recovered"

If seller cohorts recover while support still suffers false denies or finance lacks sufficient evidence, you **cannot declare full recovery** for the committed scope. Every critical role must pass recovery gates over mature windows; hard safety gates are non-negotiable.

### Step 8. Record Decisions, Residual Risk, and Monitoring Plan

The IC consolidates cell statuses, records `T_apply`/`T_effective`/`T_recovered`, evidence sources, guardrails, UNVERIFIED cells, owned pending/unknowns, and reopen triggers. The Communications lead announces restored versus restricted parts; the scribe maintains a unified timeline.

```mermaid
flowchart TD
    A[User journey or role degraded] --> B[IC locks impact and role x journey matrix]
    B --> C[Select positive + negative checks and business SLIs]
    C --> D[Check coverage, samples, sessions, tenants, safety]
    D --> E[Mitigation / fix with owner and guardrails]
    E --> F[Safe tests and observe real-user outcomes]
    F --> G{False allow, wrong tenant, duplicate charge?}
    G -- Yes --> H[Stop, isolate, resolve safely per runbook]
    H --> E
    G -- No --> I[Evaluate each role/cohort, mature outcomes, backlog]
    I --> J{All in-scope gates pass?}
    J -- No --> K[Mark DEGRADED/FAILED/UNVERIFIED, keep working]
    K --> D
    J -- Yes --> L[IC confirms, communicates, and monitors]
```

## 10. Hypothetical Case Study: Buyers Recover While Sellers and Support Still Get Denied

> **All service names, timestamps, thresholds, and figures in this case are hypothetical for learning verification.** Do not treat them as real organizational SLOs, severities, or policies.

### 10.1. Technical Context

A marketplace has four main roles:

- **Buyer** places orders, expecting `CONFIRMED` within 2 minutes.
- **Seller** confirms processing/dispatch for own shop's orders within 5 minutes.
- **Support** updates assigned tickets within 3 minutes.
- **Finance read-only** opens org-scoped, sufficiently fresh settlement reports within 1 minute.

Simplified architecture:

```mermaid
flowchart LR
    U[Buyer / Seller / Support / Finance] --> G[Gateway + Identity Policy]
    G --> O[Order / Ticket / Report APIs]
    O --> Q[[Order Event Queue]]
    Q --> W[Order Worker]
    W --> D[(Business DB + Audit)]
    O --> D
    G -. authz events .-> T[Telemetry]
    W -. job outcomes .-> T
    D --> R[Business reconciliation]
```

**Two concurrent developments** caused impact:

- **14:02:** A gateway policy mapping change altered how seller and support claims were parsed. Many **legitimate** actions returned 403, while finance read permissions remained unaffected. This is the direct candidate mechanism for false denies.
- **14:06:** A worker rebalance/capacity drop slowed order completion; buyer checkout SLI fell. This is a **distinct** mechanism from seller/support false denies.

Two failures can coexist. Rolling back only the worker and seeing buyers recover risks closing the incident prematurely while sellers and support remain locked out.

### 10.2. Timeline and Permissible Conclusions

| Hypothetical Time | Fact | Grounded Interpretation |
| --- | --- | --- |
| 13:40–13:50 | Role baselines meet illustrative SLIs | Comparison baseline |
| 14:02 | New gateway claim mapping policy takes effect | Candidate trigger for false denies |
| 14:04 | Authorized sellers/support start hitting 403s | **Earliest T0** of user impact |
| 14:06 | Order worker throughput drops, buyer pending rises | Separate impact branch |
| 14:11 | Role/business SLI alert fires; IC opens bridge | T_detect; later than T0 |
| 14:15 | Investigator checks AuthZ logs against valid intents; finance read-only stays healthy | Separates false denies from expected denials |
| 14:20 | IC approves and executes worker pool restoration per runbook | Mitigation for buyer flow |
| 14:25 | Buyer completion improves; seller/support still failing | **Partial recovery**, not full |
| 14:40 | Gateway policy rollback/fix effective for new sessions | Separate AuthZ remediation |
| 14:45–14:55 | Seller/support improve, yet older sessions retain stale claims | Recovery gates not yet met |
| 14:56 | Controlled refresh/revocation executed; MFA intact | Resolves policy cache aftermath |
| 15:00–15:10 | First verification window by role | Must wait for mature outcomes |
| 15:10–15:20 | Second verification window | Must wait up to 5 min + ingest |
| 15:27 | Mature ledger/audit and synthetic results verified; queue/DLQ and permissions checked | Basis to propose recovered |
| 15:29 | IC confirms within declared scope and announces | Hypothetical T_recovered |
| After 15:29 | Monitoring, owned reconciliation of legacy tasks, postmortem | Does not mean all root-cause actions are done |

**T0 is 14:04** because sellers/support were affected before buyers. When reporting impact duration per role, buyer T0 can be noted separately around 14:06. Never default T0 to the 14:11 alert or the 14:02 change timestamp.

### 10.3. Illustrative Recovery Gates and Metrics

Gates **assumed for this training case** require at least **two consecutive 10-minute cohorts** past deadline and ingest lag:

| Role / Journey | On-Time Gate (Hypothetical) | Illustrative 10-Min Denominator | Safety Condition |
| --- | ---: | ---: | --- |
| Buyer checkout | ≥ 99.0% | 1,000 logical intents | No duplicate orders/payments |
| Seller dispatch | ≥ 98.5% | 250 logical intents | Only act on own shop's orders |
| Support case update | ≥ 98.0% | 100 logical intents | Correct scope and audit |
| Finance report read | ≥ 98.0% | 50 logical intents | No cross-org access / no mutations |

The finance sample of 50 per 10 minutes is small; supplement the rate with approved synthetics, role/tenant checks, and an **evidence completeness** rule. A 49/50 = 98% result does not guarantee all report variants or peak loads are healthy.

Each cell below is **verified on-time logical operations / eligible mature logical operations**. Do not count HTTP retries as multiple intents; any UNKNOWNs (if present) must be tracked separately rather than dropped:

| Phase / Window | Buyer n=1,000 | Seller n=250 | Support n=100 | Finance n=50 |
| --- | ---: | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 995/1,000 = **99.5%** | 249/250 = **99.6%** | 99/100 = **99.0%** | 49/50 = **98.0%** |
| Incident 14:10–14:20 | 835/1,000 = **83.5%** | 145/250 = **58.0%** | 68/100 = **68.0%** | 49/50 = **98.0%** |
| Post-worker fix 14:25–14:35 | 992/1,000 = **99.2%** | 178/250 = **71.2%** | 74/100 = **74.0%** | 49/50 = **98.0%** |
| Post-policy fix 14:45–14:55 | 994/1,000 = **99.4%** | 243/250 = **97.2%** | 97/100 = **97.0%** | 49/50 = **98.0%** |
| Verify 1: 15:00–15:10 | 994/1,000 = **99.4%** | 248/250 = **99.2%** | 99/100 = **99.0%** | 50/50 = **100.0%** |
| Verify 2: 15:10–15:20 | 995/1,000 = **99.5%** | 247/250 = **98.8%** | 99/100 = **99.0%** | 49/50 = **98.0%** |

Key calculations:

```text
After worker fix:
  Buyer  = 992 / 1000 = 99.2% >= 99.0%  (passes rate gate)
  Seller = 178 / 250  = 71.2% < 98.5%   (fails)
  Support=  74 / 100  = 74.0% < 98.0%   (fails)

After policy fix, before old sessions stabilized:
  Seller = 243 / 250 = 97.2% < 98.5%
  Support=  97 / 100 = 97.0% < 98.0%

Verify 2:
  Buyer  = 995/1000 = 99.5%
  Seller = 247/250  = 98.8%
  Support=  99/100  = 99.0%
  Finance=  49/50   = 98.0%

=> All RATE gates pass in Verify 1 and Verify 2.
=> Must still verify negative AuthZ paths, audits, backlog,
   telemetry sources, session/token coverage, and sensitive rights.
```

**Why not declare "recovered" at 14:25?** Buyers were near normal, yet sellers and support still hit widespread false denies. **Why not declare at 15:20?** Seller dispatch has a 5-minute deadline, meaning intents near 15:20 mature near 15:25 plus ingest/audit lag; 15:27 was when reconciled data was ready in this case.

### 10.4. Measure Both Sides of Permissions, Not Just Success

The team runs tests **in authorized mock tenants**:

| Test | Expected Behavior | Gate Type |
| --- | --- | --- |
| Seller-ShopA dispatches valid ShopA order | Allowed, single DISPATCHED state and audit | Positive / functional |
| Seller-ShopB dispatches ShopA order | Denied, zero mutations, zero data leak | Negative / security |
| Support-Scoped updates in-scope ticket | Allowed, valid state and audit | Positive / functional |
| Support-Scoped views out-of-scope ticket | Properly denied, zero PII leak | Negative / security |
| Finance-ReadOnly views OrgA report | Allowed, sufficiently fresh report | Positive / functional |
| Finance-ReadOnly submits settlement mutation | Denied, zero side effects | Negative / security |
| Buyer-A views Buyer-B order | Denied, zero order/invoice leak | Negative / security |
| Pre-rollback session | Follows approved refresh/revocation workflow | Compatibility / security |

Negative tests must fail properly. If an "unauthorized" test returns 200 and mutates data, it is a **critical safety failure**—never mark HEALTHY just because real-user rates exceed thresholds.

### 10.5. Interpret Data Within Scope Without Forcing a Single Root Cause

Hypothetical evidence:

- Gateway role/claim mapping changed before seller/support false denies; AuthZ decision logs showed 403s on valid intents.
- Worker throughput dropped before buyer completion fell; queue age and pending counts climbed.
- After fixing workers, buyer success jumped while seller/support stayed low—consistent with **two distinct failure paths**.
- After fixing policy, seller/support improved while older tokens retained stale claims, requiring policy-compliant refresh/revocation.
- Finance read-only kept meeting its SLI; this serves as a **useful comparison cohort for some hypotheses**, though it does not prove the entire identity stack is healthy.

**Do not claim** gateway rollback caused or cured the buyer issue, since worker throughput degradation differs from false denies. Postmortems should examine underlying causes of rebalancing, policy compatibility, cache TTLs, and why aggregate alerts missed role-specific failures.

### 10.6. Document Residual Operations Clearly

At 15:27, the hypothetical case had 22 buyer orders from the outage window that completed late, 5 seller dispatch intents needing event reconciliation, and 3 support tickets awaiting final status—each with an owner and approved plan. These counts **must not be added to Verify 1/2 cohorts as new operations**; they belong to the earlier impacted group.

If policy requires clearing all pending items before recovery, the IC keeps the incident open. If **recovered with residual work** is permitted under verified ownership and safety, updates must note the backlog rather than claiming "every order processed on time."

### 10.7. Communicating by Role

**14:27 — Partial recovery:**

> New buyer orders in region A have begun confirming on time again following processing capacity restoration. However, some sellers still encounter errors confirming order dispatches, and support agents remain blocked from valid actions. The team is inspecting policy/session behavior while reconciling legacy transactions; full service recovery has not been confirmed.

**14:58 — Permissions stabilizing:**

> Authorization rules have been adjusted, and seller and support completion rates are improving. Some older login sessions still require refresh under policy. We are continuing end-to-end journey checks—including verifying unauthorized actions remain blocked—before declaring full restoration.

**15:29 — Confirmed within declared scope:**

> Critical journeys for buyers, sellers, support agents, and finance teams have met verification criteria across observation windows. We verified authorization correctness within approved scope and have an active reconciliation plan for remaining backlog items. The Incident Commander confirms recovery within the affected scope and maintains enhanced monitoring.

Never put tenant IDs, tokens, order IDs, or sensitive permission details into public notices. Technical reports may include detailed evidence under appropriate access controls.

## 11. Incident Command Meeting Execution Checklist

| IC Role | Responsibility |
| --- | --- |
| **Incident Commander** | Locks user impact and role/journey scope, approves mitigations, confirms recovery gates |
| **Business / Functional SME** | Defines true journey success and critical roles; verifies business outcomes |
| **Identity / Security SME** | Verifies AuthN/AuthZ, tenant isolation, false denies/allows, session/claim propagation |
| **Service / Operations SME** | Measures gateway, workers, DB/brokers, applies technical fixes per guarded runbook |
| **Data / Payment SME** | Reconciles side effects, unknown outcomes, ledgers, idempotency |
| **Communications lead** | Clearly differentiates healthy roles/features from restricted cohorts |
| **Scribe / Timeline owner** | Logs policy/config effective times, per-role results, security gates, and residual owners |

One person may cover multiple roles in a small team, provided **who approves changes** and **who owns data/permission correctness** are explicit. Read-only checks can run in parallel, while worker and auth policy changes require IC coordination to maintain timeline clarity and prevent overlapping side effects.

### 11.1. Quick Questions Before Declaring Recovered

1. **Who can use the service again?** Buyers, sellers, support, finance, and other critical groups?
2. **Which actions work?** How are final states, deadlines, ownership, and audits looking?
3. **Who is still blocked?** Are any roles/clients/tenants getting 401/403 or seeing DISABLED features?
4. **Who is still properly blocked?** Did negative tests and tenant boundaries pass?
5. **Do old and new sessions differ?** Claims, MFA, token refresh, cache TTLs?
6. **Are measurement sources reliable?** Entrypoint denominators, counts, sampling, outcome maturity?
7. **How much backlog remains?** Do DLQs, pending, late outcomes, and unknowns have owners?
8. **Does stability hold under representative load?** Not just one synthetic pass.
9. **Do hard gates pass?** Zero data leaks, duplicate charges, or unauthorized mutations?
10. **Who approves and what is communicated?** Are evidence, timeline, and reopen triggers documented?

## 12. Role-Based Verification Runbook Template

The YAML below is a **training template** to help teams turn these lessons into checklists; never deploy directly without reviewing permissions, SLOs, and policies:

```yaml
service: marketplace-order
purpose: "TRAINING_EXAMPLE_ONLY"
recovery_scope:
  region: "region-A"
  roles: ["buyer", "seller", "support_scoped", "finance_read_only"]
  critical_journeys:
    - buyer_checkout_confirm
    - seller_dispatch
    - support_case_update
    - finance_report_read
measurement:
  logical_operation_id_required: true
  eligible_denominator: "started-at cohort and authorized intents"
  maturity: "deadline + verified ingestion delay"
  role_at_start: "verified principal/tenant context"
  missing_outcome: "UNKNOWN; do not drop from denominator"
business_gates:
  buyer_checkout_confirm: {min_on_time: "99.0%", deadline: "2 min"}
  seller_dispatch: {min_on_time: "98.5%", deadline: "5 min"}
  support_case_update: {min_on_time: "98.0%", deadline: "3 min"}
  finance_report_read: {min_on_time: "98.0%", deadline: "1 min"}
  stability_windows: "2 consecutive mature 10-min cohorts"
security_gates:
  tenant_isolation: "approved positive and negative checks pass"
  false_allow: "no observed unauthorized mutation/exposure"
  sensitive_workflows: "MFA, approval, least privilege remain active"
data_gates:
  idempotency: "no new duplicate side effects detected"
  residual_operations: "reconciled or owned under policy"
  audit: "available and verified for sensitive operations"
evidence:
  - "business ledger with counts per role and journey"
  - "authz decision audit and policy versions"
  - "synthetic checks in approved test tenants"
  - "worker, queue, payment and session metrics"
decision:
  approver: "Incident Commander under local policy"
  if_not_passed: "DEGRADED/UNVERIFIED/UNSAFE with assigned owner"
  after_recovery: "monitoring, residual handoff and postmortem"
```

All thresholds, deadlines, and criteria are **hypothetical**. Using **zero observed false allows** must cite test scope and audit sources—never claiming absolute proof against every possible security bug.

## 13. Common Traps in Role Verification

| Mistake | Consequence | Proper Check |
| --- | --- | --- |
| Testing with admin account and calling seller healthy | Admin may bypass AuthZ, hiding false denies | Test using actual seller role and tenant scope |
| Testing only login, skipping sensitive actions | AuthN passes while AuthZ/workflow fails | Positive path through final state and audit |
| Counting all `403`s as system errors | Mixes proper denials with false errors | Match against policy/resource expectations |
| Treating `403 == 0` as healthy | Feature may be off or unauthorized access allowed | Availability + positive/negative tests |
| Fixing 403s by disabling policies | Creates false allows or data breaches | Keep least privilege, fix mapping/propagation |
| Looking only at service-wide rates | Buyer traffic masks seller/support failures | Segment by role × journey × cohort |
| Skipping cross-tenant tests | Shop A data may leak to Shop B | Negative tests on separate test-tenant resources |
| Ignoring pre-fix sessions | Stale tokens fail even when new logins pass | Test old/new sessions, refresh/revocation |
| Counting HTTP retries as business intents | Skews success rates | Logical operation IDs, started-at cohorts |
| Treating `202` or queue ACK as success | Workers/final states incomplete | Ledger and end-to-end checks |
| Concluding from a single synthetic pass | Misses load or client/role variations | Combine real-user SLIs, audits, and coverage |
| Treating 0 errors while DISABLED as pass | False recovery | Track disabled/unverified explicitly |
| Replaying jobs to "test" without reconciling | Duplicate orders/refunds, side effects | Idempotency, policy, safe runbooks |
| Declaring recovered before outcomes mature | New cohorts miss deadlines | Wait for window + ingest lag |
| Ignoring false allows due to high business success | Data leaks/bad permissions despite high throughput | Enforce hard security/data gates |

## 14. Blameless Postmortems and Runbook Improvements

### 14.1. Analyzing Two Impact Branches and Role Blind Spots

Post-incident, never write "engineer changed the wrong policy so sellers failed" as the sole explanation. Describe **system mechanisms and contributing conditions**:

- Why could a gateway release change claim schemas without catching **seller/support positive path** failures?
- Why did tests focus on buyer/admin and lack **role-specific regression tests**?
- Why did 5xx metrics miss 403 false denies on valid intents?
- Why did concurrent worker throughput drops obscure multi-root-cause analysis?
- Why did older sessions retain stale claims without a runbook check for cache TTL/revocation?
- Why were role contexts missing from audit trails or correlation IDs across queues?
- During recovery, did the IC have a role × journey matrix and owners for unverified cells?
- Were hard security gates on tenant isolation and least privilege checked prior to recovery notices?

### 14.2. Postmortem Record Template

```text
Incident / user journey / severity:
T0 per role, T_detect, T_mitigate, T_recovered:
Role / tenant / region / client affected:
Entry intents, positive/negative authorization contracts:
Business SLI numerator/denominator, maturity, sample sizes:
Policy version / token/session compatibility / T_effective:
Worker/queue/dependency statuses and final states:
Hypotheses, disconfirmations, and concurrent changes:
Security hard gates, audit scope, unknown outcomes:
Capability x role matrix at recovery milestones:
IC decisions, residual owners, communications:
Action items, test coverage, runbooks, game days:
```

### 14.3. Verifiable Improvement Actions

| Finding | Improvement | Verification Method |
| --- | --- | --- |
| Global 5xx hides seller/support false denies | Role/journey business SLIs and alerts with entrypoint denominators | Game day returning erroneous 403s to sellers; alert must fire |
| Tests heavily skewed to login/admin | Positive/negative synthetics using role/tenant test accounts | Regression suite run pre-rollout and post-rollback |
| Claim schema changes leave stale tokens | IdP/gateway/service contract tests; token TTL/refresh runbook | Drill testing old vs. new sessions across policy versions |
| Missing unauthorized access checks | Security audits + negative paths, tenant isolation validation | Cross-tenant denial tests with zero side effects |
| API 202 green despite slow orders | End-to-end completion by logical operations | Drill pausing workers after enqueue |
| Unowned pending work | Reconciliation playbook by operation ID, state, and idempotency | Game day safely handling duplicate/missing events |
| Missing recovery matrix | Capability × role × cohort gate in incident templates | Two-independent-fault exercise measuring decision quality |
| Sampling drops low-traffic cohorts | Synthetics + heartbeat/coverage + confidence bounds | Telemetry-loss drill verifying impacted cohort detection |
| Updates say only "service up" | Role/feature-specific update templates with residual impact | Exercise drafting partial vs. full recovery notices |

### 14.4. Game Day Without Harming Live Data

A safe drill in sandbox or an approved environment:

1. Keep health probes and buyer APIs normal; break seller claim mapping to trigger **false denies** in a test tenant.
2. Slow order workers on mock data so buyer success drops **on the business SLI**.
3. Give the team an aggregate dashboard with low 5xx; challenge them to spot seller/support failures via the role matrix.
4. Require separate hypotheses for policy and workers without forcing a "single root cause."
5. Restore workers first; require announcing "buyers improved, sellers still failing" rather than recovered.
6. Fix policy, verify **old/new sessions** and positive/negative tenant checks.
7. Inject one mock unknown refund/dispatch outcome to practice reconciling without blind replays.
8. Confirm recovery only once every role passes gates over mature windows and security hard gates clear.
9. Record timeline, communications, action items, and owners in the runbook.

Never access unauthorized data or inject faults in production without explicit authorization, scope, guardrails, stop plans, and rollback.

## 15. On-Call Checklist: Verification Before Declaring Recovery

- [ ] Impact described **by role and journey**, not just service/HTTP status.
- [ ] Identified **buyer/seller/support/finance** or actual critical roles per product policy.
- [ ] Built journey × role × tenant/region/client/feature-state matrix; marked cells lacking evidence.
- [ ] Separated **authentication** from **authorization**, false deny from expected deny/false allow.
- [ ] Positive tests used right role, right resource, and verified final business state.
- [ ] Negative tests verified tenant boundaries, least privilege, and zero side effects.
- [ ] Sensitive actions retained appropriate MFA/approvals/audits.
- [ ] Checked pre-existing logins/sessions, new sessions, claim mapping, policy versions, and token refresh.
- [ ] Numerator/denominator track **logical intents**, including valid intents wrongly denied.
- [ ] Business outcomes matured past deadlines, sources are fresh, and independent verification applied where needed.
- [ ] Checked async workflows: queues, workers, final states, retries/DLQ/unknowns.
- [ ] Low-traffic features not marked HEALTHY from 0 requests / 0 errors.
- [ ] Zero hard security/data gates violated or left unassessed per rules.
- [ ] Critical roles/cohorts passed targets across agreed stability windows.
- [ ] Residual operations have owners, deadlines, risk levels, and reconciliation/handoff channels.
- [ ] IC recorded T0 by role, `T_effective` of changes, `T_recovered`, and evidence sources.
- [ ] Communications accurately distinguish healthy roles from restricted roles, plans, and reopen triggers.
- [ ] Gaps transferred to runbooks, tests, alerts, and blameless postmortems.

## 16. Practice Exercises and Suggested Answers

**Exercise 1 — API green, sellers failing.** Gateway shows 99.9% HTTP 2xx, yet authorized sellers receive 403s when confirming orders. Can the marketplace be declared fully recovered?

**Hint:** No. Transport aggregates miss false denies. Verify legitimate seller intents at entrypoint, role claims, AuthZ policy, seller business SLI, and final states; report degraded/partial.

**Exercise 2 — Expected denial or incident?** A ShopB seller attempts to access a ShopA order and gets 403. Should this count as a seller failure in the positive success SLI?

**Hint:** No, if policy correctly denies it and the SLI tracks only **legitimate authorized intents**. Record this as a passing negative authorization check; verify zero side effects or data leaks.

**Exercise 3 — Authorized user denied.** A ShopA seller submits a valid confirm action for a ShopA order and gets 403. What failure type is this?

**Hint:** **False deny**. It belongs in the valid-intent denominator and counts as failing on-time completion under the journey SLI; check claim/permission mapping and policy effective time.

**Exercise 4 — HTTP 200 but wrong tenant.** A support account views another tenant's ticket without permission. Can recovery be declared if the success rate is 99.9%?

**Hint:** No. This is a **false allow** and potential tenant isolation breach. The hard security gate fails; contain safely, investigate, and follow security incident workflows.

**Exercise 5 — Two-step recovery.** Buyers rise from 83.5% to 99.2% after a worker fix, while sellers remain at 71.2% and support at 74%. What is the right status?

**Hint:** **Partial recovery**. Buyers pass the hypothetical rate gate, while sellers/support remain unhealthy; the IC continues the incident and resolves AuthZ rather than masking low-traffic roles under an average.

**Exercise 6 — Calculating cohort rates.** Post-policy fix, sellers have 243 successes out of 250 intents and support has 97 out of 100. Against 98.5% and 98.0% gates, do they pass?

**Hint:** Seller **97.2%**, support **97.0%**—both **fail**. Beyond rates, also check role/session coverage and negative tests.

**Exercise 7 — Interval with unknowns.** Out of 250 mature dispatch intents: 247 on-time, 2 known failed, 1 unknown. Calculate the SLI interval and evaluate a 98.5% gate.

**Hint:** Lower 247/250 = 98.8%; upper 248/250 = 99.2%. The rate gate **passes on the lower bound**, yet the unknown still requires reconciliation and a separate safety gate.

**Exercise 8 — Old tokens.** New seller logins work while old tokens still get denied. Has the service recovered for all sellers?

**Hint:** No. Check token cache/TTL, policy-compliant refresh/revocation, active session mix, and UX impact. Never disable MFA or mask failures with admin tokens.

**Exercise 9 — Low-traffic finance.** 49/50 finance report reads succeed in 10 minutes. Does that prove all finance permissions are healthy at peak load?

**Hint:** Insufficient from a single cohort with unknown coverage. Add positive/negative role checks, report freshness/tenant scope, safe synthetics, additional windows, and risk-based capacity checks.

**Exercise 10 — API 202 for sellers.** Seller dispatch returns 202, yet orders do not transition to DISPATCHED within 5 minutes. Is it a business success?

**Hint:** No. Measure end-to-end state transitions/audits, queue/workers, and notifications if contracted; 202 is only acceptance.

**Exercise 11 — Immature window.** Seller dispatch deadline is 5 minutes. At 15:20, can you finalize outcomes for intents starting up to 15:20?

**Hint:** No. Wait until at least 15:25 plus ingest lag; monitor dangerous guardrails continuously while waiting. In the case study, the team had enough data around 15:27.

**Exercise 12 — Clearing backlog via replay.** Five legacy dispatch intents have unknown status. Someone proposes replaying them all with new operation IDs to "make sure they run." Is this safe?

**Hint:** No. Check state/audit, idempotency, original actor permissions, and side effects; replay only in controlled fashion per runbook/owner if contract permits.

**Exercise 13 — Testing with admin.** QA uses a super-admin token to verify seller and support routes. Why is this test insufficient?

**Hint:** Admin may bypass seller/support AuthZ checks. Test using principals with proper roles/scopes and negative cross-tenant checks on safe test data. Never use elevated privileges to represent other roles.

**Exercise 14 — Communication.** Rewrite "Everything is back to normal" when buyers are healthy, sellers hit false denies, and support lacks samples.

**Hint:** "Buyer ordering journeys have improved and met technical/business criteria within monitored scope. Some seller actions still experience improper permission rejections, and support agent flows are undergoing additional verification. The service is not yet fully recovered; the team continues remediation and will share progress updates."

**Exercise 15 — Single or multiple root causes?** Worker restoration fixed buyers, and policy fixes restored sellers/support. What should you avoid concluding?

**Hint:** Do not merge both fixes into "one fix cured everything." Document two timelines/mechanisms, contributing factors, and per-role results; keep postmortems blameless.

---

**Key Takeaway:** **Verifying business journeys and critical user roles** requires more than a "service up" dashboard. You must know **who is authorized to perform which actions on which data**, whether they complete on time, and whether **unauthorized actors remain properly blocked**. A **journey × role × cohort** matrix, logical-operation business outcomes, positive/negative authorization tests, old/new session verification, async state checks, and hard safety gates give the Incident Commander solid grounds to declare meaningful recovery. When any cohort suffers false denies, tenant boundaries appear unsafe, or evidence is lacking, communicate **partial recovery / verifying** and keep working; lessons learned feed back into runbooks, alerts, drills, and blameless postmortems.

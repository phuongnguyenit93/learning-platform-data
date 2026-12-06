# Verifying Recovery from the User Perspective Instead of Only Resources

An incident prevented users from completing payments. After on-call rolled back a deployment, CPU dropped from 95% to 35%, the database connection pool returned to normal, and infrastructure dashboards turned green. The IC declared recovery. Yet customers still saw orders stuck in “processing,” order history loaded slowly in one region, and earlier timed-out transactions remained unreconciled. The system had **cleared overload on some resources**, yet the user journey had not returned to normal.

That gap separates **resource recovery** from **user recovery**. CPU, memory, connection pools, queue depth, and replica counts explain technical state. They never prove users can finish what they came to do. Confirming recovery requires checking **end-to-end journeys, business outcomes, completion deadlines, previously affected cohorts, data integrity, and remaining backlog**, then observing long enough to catch recurrences.

This lesson belongs to the **Performance Incidents** chapter in **DEVOPS_INCIDENT_MANAGEMENT**. The module builds end-to-end service incident capabilities across detection, impact classification, Incident Command, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and response drills.

**After this lesson, you will be able to:**

1. Distinguish **stable infrastructure, ready services, successful requests, and completed business journeys**.
2. Build recovery criteria from **SLIs/SLOs, logical outcomes, user journeys, and deadlines**, not solely CPU or HTTP statuses.
3. Combine **Real User Monitoring (RUM), synthetic probes, canary transactions, logs, traces, and business ledgers** for independent verification.
4. Check **cohorts, regions, tenants, client versions, payment methods, and low-traffic segments**, preventing aggregates from hiding impact.
5. Design verifiable **Monitoring windows, recovery evidence packs, Resolved decisions, communications, and postmortems**.

## 1. What Does Recovery Mean from the User's Perspective?

A service can return HTTP 200 and still fail user intent. For example:

- The checkout page loads 200 yet the confirm button fails to submit.
- The API returns 202 Accepted yet workers never process the order.
- The payment API reports success yet order history lags or webhooks never arrive.
- Product pages load fast yet display stale prices or wrong inventory.
- Users log in successfully yet cannot access their tenant's data.
- A transaction charges the card while the client times out and retries.

Therefore, **recovery** must be defined around expected user outcomes, within a deadline, and honoring business contracts.

### 1.1. Four Status Layers

| Layer | Question | Example Evidence | Insufficient to Conclude Recovery |
|---|---|---|---|
| **Resource health** | Are resources still saturated? | CPU, memory, DB pool, locks, queues, network. | Lower CPU or Ready pods. |
| **Service health** | Do endpoints/dependencies honor contracts? | API success/errors, latency, dependency checks. | A `/health` endpoint returning 200. |
| **User journey health** | Can users complete tasks end-to-end? | Login → search → checkout → order confirmation. | One intermediate request succeeding. |
| **Business/data correctness** | Are final outcomes accurate, unique, and recorded? | Order ledger, payment reconciliation, authz, inventory. | 2xx responses or silent alerts. |

These layers relate closely yet **do not substitute for one another**. Resource health often recovers before user journeys; user journeys may rely on fallbacks while minor dependencies stay degraded; data may require reconciliation after request paths stabilize.

### 1.2. Define “Recovered” Before Incidents Happen

A recovery contract should answer:

1. **Who is the user/subject?** End users, tenants, API partners, internal operators, or internal consumers?
2. **What are they trying to finish?** Product search, order creation, payment, report access, webhook delivery?
3. **What counts as success?** One response, a committed transaction, or a visible final state?
4. **Within what timeframe?** Deadlines, SLOs, or business-acceptable latency.
5. **Which segments must be verified?** Regions, client versions, tenants, payment methods, routes, or priority tiers.
6. **How is data accuracy proven?** No duplicates, no gaps, accurate permissions, bounded staleness.
7. **What stability window is needed?** Duration, sample count, or full processing/refresh/queue cycles.

Not every service has a single SLO. Multiple SLIs may cover **availability, latency, correctness, freshness, and completion**. Thresholds must follow service contracts and impact policies rather than treating article examples as production standards.

## 2. Request Success Does Not Equal Business Success

A request can return 200 while the journey breaks on the next step. Conversely, a request can time out even after upstream commits. Define **counted units** unambiguously.

| Quantity | Unit | Example | Trap |
|---|---|---|---|
| **HTTP request** | One request at one endpoint. | `GET /checkout/status` returns 200. | One transaction can emit many requests. |
| **Attempt** | One concrete call, possibly a retry. | Second payment call after timeout. | Higher attempts do not mean higher logical demand. |
| **Logical operation** | One unique business intent. | One payment intent for order O-123. | Never double-count retries as new orders. |
| **Accepted operation** | System accepted responsibility per contract. | API returns 202 and writes durable job. | Not yet final success. |
| **Completed operation** | Task reached a defined terminal state. | Order confirmed and payment reconciled. | May have finished past deadline. |
| **On-time success** | Logical operation succeeding before deadline. | Order confirmed within 10 seconds. | Never count late successes as on-time. |
| **User-visible success** | User sees and can act on the outcome. | History page displays the new order. | Backend committed while UI/cache/webhooks lag. |

### 2.1. Example: 202 API with Stalled Queue

An endpoint accepts 1,000 jobs/s returning 202 for all. Workers finish only 700 jobs/s. With no other boundary changes, backlog grows ~**300 jobs/s**. HTTP success is 100%, yet business completion lags behind demand.

### 2.2. Example: Client Timeout After Transaction Commit

~~~text
1. Client sends order creation request with logical_operation_id = O-123.
2. Server records order and payment provider captures funds.
3. Network drops response; client observes timeout.
4. Client retries.
5. Without idempotency, the system risks duplicate orders or charges.
~~~

Here, client failure does not prove business failure. Recovery requires **status inquiry, stable idempotency references, and reconciliation**. Never tell users to resubmit an operation in an unknown state.

## 3. Use the User Journey as the Unit of Verification

A user journey links the steps users must complete along with dependencies and state transitions.

~~~mermaid
flowchart LR
    A["Open app"] --> B["Log in"]
    B --> C["Search product"]
    C --> D["View details / price"]
    D --> E["Create checkout"]
    E --> F["Confirm payment"]
    F --> G["Order recorded"]
    G --> H["User sees confirmation"]
~~~

If an incident affects only recommendations, the journey may complete via fallback content. If it affects payment status or order recording, the core journey remains broken even if product pages load fast.

### 3.1. Per-Step Completion Conditions

| Step | User-Visible Success Condition | Required Telemetry |
|---|---|---|
| **Open app** | Initial content and session load cleanly. | RUM page/app startup, JS/native errors, synthetics. |
| **Log in** | Authentication succeeds; session/token valid. | Auth outcomes, latency, MFA results, permission errors. |
| **Search** | Query- and permission-accurate results within deadline. | Search logical requests, result counts, p95/p99, zero-result context. |
| **View details** | Version- and freshness-compliant data. | Product detail completion, stale age, cache/origin. |
| **Create checkout** | Logical order intent durably recorded. | Accepted operations, order reference, idempotency. |
| **Pay** | Deterministic, accurate payment outcome. | Provider reference, success/failure/pending, reconciliation. |
| **Record order** | Valid order state transition. | Business events/ledger, duplicate/missing checks. |
| **Confirm** | User sees final state or contract-compliant processing status. | UI/RUM, read-after-write, notification/webhook delivery. |

### 3.2. Journeys Can Branch

Not all users follow one identical path. Some use guest checkout, others signed-in accounts; some payment methods trigger 3DS redirects; some orders process asynchronously. Test **representative journeys** across risky branches rather than relying on a single synthetic path.

### 3.3. Journey Integrity Outweighs Minor Dependency Availability

Recommendations may stay broken while checkout runs cleanly on a product-approved fallback. Provided user journeys and data remain accurate, the service can **recover in degraded mode** within stated scope. Incident status must clearly list remaining degraded features, owners, and restoration deadlines rather than claiming every component is normal.

## 4. User-Centric SLIs and SLOs

An SLI (Service Level Indicator) measures a service dimension; an SLO (Service Level Objective) sets its target over a window. Solid SLIs define **events, good/bad rules, denominators, scope, windows, and data sources**.

### 4.1. Availability by Logical Outcome

One formulation:

\[
\text{Availability SLI}=
\frac{\text{Eligible logical operations succeeding}}
{\text{Eligible logical operations finalized}}
\]

Yet while operations sit pending, this denominator hides current impact. Track **pending/unknown counts, deadline misses, and accepted backlog** separately. Never assume an unresolved operation succeeded just because no failure logged yet.

### 4.2. On-Time Completion

\[
\text{On-time success ratio}=
\frac{\text{Logical operations succeeding before deadline}}
{\text{Logical operations due in cohort}}
\]

This prevents counting late completions as on-time wins. Specify **when the deadline clock starts** (e.g., `accepted_at`, user click, or provider handoff) and how valid cancellations are handled.

### 4.3. Latency SLIs

Measure latency at:

- **User-perceived E2E duration:** from user action start to visible result.
- **Server-side logical operation duration:** full business execution, including async steps if covered by contract.
- **Request latency:** single endpoint or hop.
- **Queue wait / dependency wait / processing time:** diagnostic breakdowns.

Never substitute enqueue response latency for E2E latency. Keep **consistent cohorts, outcome semantics, and bucket schemas** for percentiles; never average per-pod p95s.

### 4.4. Freshness and Correctness

For displayed or synchronized data:

- **Freshness:** data age and propagation lag from source update to user-visible state.
- **Correctness:** do states, prices, stock, and permissions match the source of truth and invariants?
- **Completeness:** does every accepted logical operation reach a final outcome or managed pending state?
- **Uniqueness:** zero unintended duplicate side effects beyond policy.

A fast page displaying wrong data is not recovery. A committed order missing from user order history still means an incomplete user journey.

## 5. Building Recovery SLIs with Clear Denominators

Before using any chart to decide Resolved, specify:

1. **Numerator:** exact success condition.
2. **Denominator:** requests, attempts, logical operations, or user sessions?
3. **Eligibility:** which operations count vs excluded and why.
4. **Time window:** rolling 5 minutes, `accepted_at` cohort, or both?
5. **Outcome finality:** how pending/unknown items are treated.
6. **Segmentation:** route, region, tenant, client version, method, priority.
7. **Data source:** RUM, synthetic, server events, ledgers, or provider reports.
8. **Coverage:** sample rates, telemetry gaps, and zero-traffic handling.

### 5.1. Example of a Flawed Denominator

In 5 minutes:

- 10,000 new logical operations are accepted.
- 8,000 operations from the prior window finish.
- 9,000 HTTP requests return 2xx, including retries and polling.

Dividing 8,000 completions by 10,000 new operations yields 80%, yet **is not the completion rate of the 10,000 cohort**. Part of the 8,000 belonged to earlier windows; part of the 10,000 remains pending.

For cohort measurement, link each logical operation to `accepted_at`, `deadline`, and final outcome. Before the cohort matures past its deadline, report **provisional/pending** rather than a misleading final ratio.

### 5.2. Pending Items Must Never Disappear from Reports

A dashboard tracking only final successes/failures drops all pending operations. During incidents, surging pending counts may represent the biggest user harm. Add:

- Pending count and **oldest pending age**.
- Accepted operations past deadline without final states.
- Unknown outcomes needing reconciliation.
- Expired/cancelled items per contract.
- Queues/DLQs and deferred work.

### 5.3. Never Merge Rejected and Failed Operations

Requests rejected by admission control **before acceptance** differ from accepted logical operations that fail mid-processing. Both affect users yet differ in semantics and remedies. Report **rejected demand**, accepted pending, and final failures separately.

## 6. Evidence Sources: RUM, Synthetics, Server Telemetry, and Business Data

No single telemetry source suffices in every incident. Combining independent sources guards against “false greens.”

| Source | Measures | Strengths | Limitations |
|---|---|---|---|
| **RUM (Real User Monitoring)** | Real browser/app experience: loads, interactions, errors, navigation. | Captures real devices, networks, and cohorts. | Sampling, ad blockers, offline users, privacy, coverage gaps. |
| **Synthetic probes** | Scheduled simulated journeys by region/device. | Runs even at low user traffic; enables clean before/after comparisons. | Narrow scenarios, test accounts/data, misses full traffic diversity. |
| **Server metrics/logs** | Endpoints, workers, queues, retries, errors. | High operational detail and volume. | Can miss client/network/UI issues or async outcomes. |
| **Distributed traces** | Timing and dependencies across spans. | Isolates bottlenecks, retries, critical paths. | Sampling, context propagation, async trace linking. |
| **Business ledgers/events** | Order/payment/job states and accuracy. | Authoritative proof of business results. | Ingestion lag, strict access controls, reconciliation delays. |
| **Provider/partner telemetry** | External status/quotas/delivery. | Independent dependency check. | Never the sole source of truth for user outcomes. |
| **Support/customer reports** | Real-world failures on specific cohorts/devices/flows. | Catches blind spots and rare impacts. | Sampling bias, reporting delay, non-standard descriptions. |

### 6.1. RUM: Observing Real Behavior

RUM can track:

- Navigation/page loads, Largest Contentful Paint, or relevant UI metrics.
- Interaction latency, form submissions, client-side exceptions.
- API call outcomes and wait times.
- Outcomes of **business interactions** once the UI displays final state.
- Region, browser/app version, device class, and network type within policy.

Design RUM with **privacy-by-design**: never capture passwords, payment tokens, sensitive form inputs, or unnecessary raw PII. Use pseudonymous/session references under retention and access controls; keep raw session IDs out of metric labels.

### 6.2. Synthetics: Probing Journeys Actively

A synthetic probe might run:

1. Log in using a managed test account.
2. Open critical pages/routes.
3. Search a test catalog item.
4. Create a sandbox transaction or side-effect-free test action.
5. Verify final state via API, UI, and ledger.
6. Clean up test data per policy.

A probe hitting only `GET /healthz` proves nothing about checkout completion. Synthetics must **mirror real journeys and permissions** safely without creating unintended live orders or real charges.

### 6.3. Server Traces and Logical Correlation

Traces should connect:

- User journey/request reference.
- Logical operation ID.
- Per-retry attempt ID.
- Gateway, service, DB, queue, and vendor spans.
- Final outcome and deadline.

Spans do not all need raw user IDs. Use access-controlled references with proper sampling and retention. One sampled passing trace never proves fleet health; pair with aggregate metrics and coverage checks.

### 6.4. Business Ledgers and Reconciliation

For payments and orders, verify:

- Every logical order holds one valid state.
- Payment provider references match order references.
- Zero duplicate charges or unmanaged unknown transactions.
- Inventory/reservation states match invariants.
- User-visible history/notifications reflect accurate outcomes.

If providers update with lag, enforce **reconciliation protocols** and explicit freshness windows. Never claim “zero duplicates” merely because duplicate alerts stayed silent.

## 7. Cohort Verification: Aggregates Hide Still-Broken Groups

A system can show 99.9% overall success while **one region, tenant, or client version fails 40% of the time**. At 0.1% of traffic, that group vanishes inside global aggregates.

### 7.1. Segmentation Dimensions to Check

| Dimension | Example | Why Needed |
|---|---|---|
| **Region / AZ / POP** | Region A recovered while region B still has DNS/network errors. | Routing/failover separates regional outcomes. |
| **Tenant / customer tier** | Enterprise tenant or isolated quota pool. | Fairness and criticality differ. |
| **Client version / device** | Mobile v5.2 still broken while web recovered. | Client caches, SDKs, flags, and network stacks differ. |
| **Route / operation type** | Checkout passes while refunds or order history fail. | Endpoints rely on different dependencies and semantics. |
| **Payment method / provider** | Cards work while bank redirects stall pending. | Quotas and callback paths differ. |
| **Priority class** | Core transactions pass while background reports backlog. | Degraded modes intentionally defer some classes. |
| **New vs returning users** | Cached sessions work while new logins fail. | Warm caches/sessions can mask fresh-user failures. |
| **Data cohort** | Orders created mid-incident still lacking final status. | Historical vs new transactions behave differently. |

Avoid putting every dimension combination onto every metric; cardinality explodes. Use **business-meaningful dimensions**, hierarchical dashboards, access-controlled logs/traces, and warehouse cohort analysis.

### 7.2. Comparing Before/During/After Across Identical Cohorts

Example:

| Client Cohort | Pre-Incident | During Incident | Post-Rollback |
|---|---:|---:|---:|
| Web, region A | 99.95% | 99.2% | 99.94% |
| Mobile v5.2, region A | 99.9% | 72% | 73% |
| Mobile v5.1, region A | 99.9% | 99.4% | 99.9% |
| Web, region B | 99.9% | 98.8% | 99.8% |

Global aggregates can pass thresholds while **mobile v5.2 remains broken**. Check whether that cohort still sends traffic or was rerouted. If zero samples exist, label **no-data/insufficient coverage**, never 100%.

### 7.3. Prioritizing Cohorts by Risk

Prioritize verification for cohorts that:

1. Showed clear impact or still fire alerts.
2. Carry high business criticality or data/security risk.
3. Received distinct changes (deploys, client versions, regional failover, flags).
4. Have small sample volume yet high business value/impact.
5. Take paths outside the default synthetic probe.

If a key customer tenant sends few requests, **traffic share must never be the sole priority rule**. Severity and recovery criteria must weigh value and risk per impact policy.

## 8. Coverage, Sampling, and “No Data” Is Not Success

### 8.1. Four States of a Signal

| State | Meaning | Display Convention |
|---|---|---|
| **Healthy with sufficient samples** | Adequate traffic/probes and outcomes meet thresholds. | Green per SLI definition. |
| **Unhealthy** | Sufficient samples or concrete evidence show SLI breach. | Red/impacted; retain in incident scope. |
| **Insufficient samples** | Data exists yet too sparse for statistical confidence. | Yellow/unknown; run synthetics or wait for cohort. |
| **No data / telemetry unavailable** | Zero samples or exporter/collection failure. | Unknown/gray; never auto-turn green. |

### 8.2. Sampling Can Hide Rare Failures

If RUM samples 1% of sessions, small cohorts vanish. If trace sampling favors fast successful paths, error traces drop out. Check:

- Sampling rate and strategy (head-based vs tail-based).
- Priority retention for error/slow traces.
- Unsampled aggregate counters for total event counts.
- Whether collectors/agents dropped telemetry mid-incident.
- Whether client ad blockers or offline states skew RUM coverage.

Never compute overall availability from sampled trace counts without correcting for and understanding sampling semantics.

### 8.3. Synthetics Also Have Blind Spots

One probe in one region with one test account and one payment method cannot represent every user journey. Run probes **across key regions and critical routes**, paired with RUM, server metrics, and ledgers. Balance probe frequency against load and side-effect risk using controlled sandboxes and cleanup.

### 8.4. Verify Independent Telemetry Paths

When every dashboard turns green, ask:

- Is live user traffic or synthetic probing actually executing?
- Are collectors scraping and ingesting normally?
- Were alerts silenced or rules modified mid-incident?
- Was traffic routed away to another region?
- Did pod restarts reset counters?
- Do dashboards read from the same failing service or an independent source?

**Zero alerts does not mean zero errors**—especially when telemetry pipelines share the overloaded database, cache, or network.

## 9. Monitoring Windows: How Long Proves Stability?

One green snapshot right after rollback is never enough. Require a **meaningful observation window** matched to traffic and service processing cycles.

### 9.1. Factors Determining Window Length

- **SLO window:** does the SLI evaluate over 5 minutes, 30 minutes, 1 hour, or daily?
- **Traffic volume:** are enough representative requests/transactions flowing?
- **Business cycles:** are there periodic peaks, batches, settlements, webhooks, or expiries?
- **Queue draining:** does backlog need minutes or hours to clear?
- **Cache/refresh TTLs:** must at least one refresh/expiration cycle pass?
- **Dependency behavior:** do providers enforce quota windows or recovery cooldowns?
- **Change propagation:** how long until deploys/flags/routes reach all regions and clients?
- **Data reconciliation:** how long is ledger/provider ingestion lag?

No single minute count fits every service. Windows should be **pre-defined in SLOs/runbooks**, or justified explicitly by the IC and service owner during the incident.

### 9.2. Continuous Windows vs Discrete Cycles

Some SLIs require continuous rolling windows; async tasks need observation across **a complete processing cycle**. Criteria may require all of:

- At least one continuous window meeting SLIs.
- Minimum logical operations or representative synthetic probes.
- One meaningful batch/refresh/settlement run.
- Zero critical cohorts left unknown/pending past deadline.

Never wait on high traffic volume before acting on verified correctness/security risks; equally, never conclude health from one lucky synthetic run.

### 9.3. During Low-Traffic Hours

If an incident hits at peak yet Monitoring falls during off-peak hours:

- Run safe synthetic journeys across key regions and routes.
- Verify capacity/headroom via approved load tests or controlled canaries.
- Inspect backlog and queue draining, not just fresh traffic.
- Observe across a representative business cycle or record explicit evidence limits.

Off-peak traffic yields tiny p95 samples alongside warm caches and empty queues; **it never proves the system survives peak**. Never inject synthetic load onto live production without approvals, bounds, and rollbacks.

## 10. Separating Impact End, Recovered Decision, Public Update, and Close

Conflating milestones distorts post-incident metrics:

| Milestone | Definition |
|---|---|
| **Impact start** | Earliest evidence-backed timestamp when users/SLIs suffered impact. |
| **Detected** | When alerts, user reports, or operators noticed the incident. |
| **Declared** | When the incident formally mobilized under severity/process rules. |
| **Mitigation started** | When impact-reducing changes began executing. |
| **Impact end** | Last evidence-backed timestamp of user impact under chosen definition. |
| **Recovered decision** | When the IC confirms recovery criteria pass and logs timestamp/scope. |
| **Public update** | When external/user recovery notice goes out. |
| **Closed** | When coordination ends and action items hand off. |

Impact end and recovered decision can differ. For instance, the last affected operation finishes at 10:02 while the IC waits through a stability window until 10:20 to confirm, and public notice goes out at 10:25. Never fold communication/admin lag into downtime once user impact ended—equally, never **backdate impact end ahead of evidence**.

### 10.1. Duration Formulas

\[
\text{Detection delay}=\text{Detected}-\text{Impact start}
\]

\[
\text{Time to mitigation}=\text{Mitigation started}-\text{Detected}
\]

\[
\text{Impact duration}=\text{Impact end}-\text{Impact start}
\]

\[
\text{Time to recovery decision}=\text{Recovered decision}-\text{Impact start}
\]

Use consistent timezones and conventions. Mark estimated `impact_start` values clearly with their source. Never fudge timestamps to hit MTTR targets.

## 11. When Is It Not Yet Safe to Declare Resolved?

| Signal | Why Insufficient | What to Verify Instead |
|---|---|---|
| CPU, memory, pools green. | User journey may still fail at another dependency. | E2E/RUM/synthetics and business outcomes. |
| HTTP 2xx rate recovered. | May be 202s, cached replies, or intermediate endpoints. | Logical operation final states. |
| p95 fell sharply. | Slow requests may be rejected or timed out outside histograms. | Rejected demand, pending, cohorts, deadlines. |
| Queue depth hit 0. | Jobs may have moved to DLQ/dropped or scrapes stopped. | Accepted ledger, DLQ, expired, final outcomes. |
| Retry rate hit 0. | Clients abandoned, traffic rerouted, or endpoint unreachable. | Logical demand, coverage, user reports. |
| One synthetic probe passed. | One route/region/account omits other branches. | Probe matrix and cohort RUM. |
| Aggregate success meets SLO. | A small critical tenant/region/version still fails. | Critical segments and sample counts. |
| Provider reports operational. | Callbacks, settlement, or ledgers may still lag or mismatch. | Reconciliation and user-visible states. |
| Feature flag re-enabled. | Feature may still fail or overload at peak. | Canary, E2E, dependency headroom. |
| Zero new alerts. | Alerts silenced, telemetry down, or thresholds flawed. | Rule state, scrape health, independent probes. |
| User reports dropped. | Users stopped trying or support backlogs lag. | RUM, logical demand, support trends, business data. |
| Only a “small” backlog remains. | May hold critical overdue transactions. | Age, priority, data owner, SLA. |

**Resolved is an evidence-based decision**, never an automatic state transition when an alert stops firing. If an acceptable degraded scope remains per policy, document scope, owner, deadline, and follow-up explicitly.

## 12. Recovery State Model and IC Decisions

A practical state machine:

~~~mermaid
stateDiagram-v2
    [*] --> RESPONDING
    RESPONDING --> MITIGATING: Action executed
    MITIGATING --> RESPONDING: Impact persists / mitigation insufficient
    MITIGATING --> MONITORING: Initial user + data guards pass
    MONITORING --> RESPONDING: Recurrence or new cohort impacted
    MONITORING --> RESOLVED: Full recovery evidence met
    RESOLVED --> RESPONDING: Recurrence / reopened per policy
    RESOLVED --> CLOSED: Handoff and action items
    CLOSED --> [*]
~~~

Organizations may name states differently; what matters is separating **mitigating, verifying, recovered, and closed coordination**.

### 12.1. RESPONDING

- Verify impact, declare severity, assign roles.
- Identify affected user journeys/cohorts.
- Gather evidence and bottleneck hypotheses.
- Pick safe containment without waiting for complete RCA.

### 12.2. MITIGATING

- Execute approved changes.
- Measure user outcomes and resource/dependency signals.
- Identify side effects: rejected/deferred demand, stale data, backlogs.
- Roll back or adjust if guards worsen.

### 12.3. MONITORING

- Core user journeys show initial recovery.
- Observe continuously across representative windows and cohorts.
- Verify queues/unknowns/data correctness and dependency cycles.
- Keep named watcher and return-to-RESPONDING triggers.

### 12.4. RESOLVED

IC confirms:

- User impact within scope ended, or residual gaps have policy-compliant states/owners/follow-ups.
- Core user journeys succeed on time.
- Previously affected cohorts carry verification evidence.
- Data correctness/reconciliation passes guards.
- Dependency and resource headroom hold steady.
- Monitoring window/business cycle is representative.
- Timestamp, source, approver, and residual risks logged.

### 12.5. CLOSED

Bridge/incident coordination ends, action items carry owners/deadlines, comms are updated, and postmortems scheduled. **Closed never means every follow-up is finished**, yet no follow-up may lack an owner.

## 13. Recovery Evidence Pack: Gathering Proof for Decisions

The IC should never ask vaguely “are dashboards green?” Request an evidence pack detailing **scope, metric definitions, time windows, cohorts, sample counts, sources, and verifiers**.

| Evidence Group | Required Contents | Typical Owner |
|---|---|---|
| **User impact** | RUM, synthetics, support reports, previously failing journeys/regions/clients. | Product/observability. |
| **Logical outcomes** | Accepted, completed, on-time success, final failure, pending/unknown, rejected. | Application/business owner. |
| **Latency and errors** | E2E p50/p95/p99, deadline misses, client errors, request errors per route/cohort. | Service/observability. |
| **Dependency path** | Trace spans, DB/vendor/cache/queue health and saturation. | Technical Lead/SMEs. |
| **Data correctness** | Ledgers, payment/order reconciliation, duplicates, gaps, freshness. | Data/payment owner. |
| **Backlog** | Oldest age, count/bytes, DLQ, retry/deferred work, drain ETA. | Queue/async owner. |
| **Capacity/headroom** | Resource limits, concurrency, dependency quotas, failover reserve. | SRE/platform/DB. |
| **Coverage** | Sample counts, sampling rates, probe locations, telemetry health, no-data cohorts. | Observability owner. |
| **Change history** | Rollbacks, feature flags, routing, configs, mitigation actions. | Scribe/Technical Lead. |
| **Decision** | Scope, state, `recovered_at`, residual risks, approver, next action. | Incident Commander. |

### 13.1. Sample Recovery Evidence Record

~~~yaml
incident_id: INC-USER-RECOVERY-042
decision: MONITORING
evaluated_at: '2026-12-01T10:20:00+07:00'
scope:
  journeys:
    - checkout
    - order_confirmation
  regions:
    - region-a
    - region-b
  client_cohorts:
    - web-current
    - mobile-supported
evidence:
  user_e2e:
    source: rum_and_synthetic
    window_minutes: 20
    sample_count: 12400
    status: within_recovery_guard
  logical_outcomes:
    source: business_ledger
    cohort: accepted_during_incident
    pending_over_deadline: 0
    status: verified
  payment_reconciliation:
    source: provider_reference_and_internal_ledger
    unknown_outcomes: 0
    duplicate_suspected: 0
    status: verified
  dependency:
    db_pool_wait: within_guard
    provider_errors: within_guard
  coverage:
    synthetic_regions: 2
    no_data_critical_cohorts: 0
residual:
  degraded_features:
    - recommendation
  owner: product-service-owner
  due_at: '2026-12-01T12:00:00+07:00'
decision_owner: incident_commander
next_review_at: '2026-12-01T10:40:00+07:00'
~~~

This is an **illustrative example**, not a mandatory schema. Replace `within_recovery_guard` with defined metrics and thresholds. Never log `unknown_outcomes: 0` if reconciliation lacks full coverage or ingestion lag has not elapsed.

### 13.2. Recording When Evidence Remains Incomplete

~~~text
State: MONITORING (provisional)
Verified:
- Region A web checkout meets SLO over 15-minute window.
- DB pool wait and payment 5xx returned to baseline.

Unverified:
- Region B mobile v5.2 lacks sufficient samples.
- 42 accepted operations still pending; 7 already past deadline.
- Provider ledger ingestion lags by ~10 minutes.

Decision:
- Not yet Resolved.
- Data owner reconciling the 42 operations.
- Mobile owner running safe region B synthetic probe.
- IC re-evaluates at 10:40.
~~~

Explicitly logging unknowns lets incoming responders pick up seamlessly rather than trusting a green chart hiding unfinished work.

## 14. Illustrative PromQL for User Recovery

Metrics below use **hypothetical names** to illustrate dashboard construction. Verify actual instrumentation, units, labels, counter semantics, and sampling before adopting.

### 14.1. Accepted Logical Operations and Final Successes

~~~promql
# Newly accepted logical operations:
sum by (service, region, operation_type) (
  rate(logical_operations_accepted_total[5m])
)

# Final successful logical operations:
sum by (service, region, operation_type) (
  rate(logical_operations_final_total{outcome="success"}[5m])
)

# Final failed logical operations:
sum by (service, region, operation_type) (
  rate(logical_operations_final_total{outcome="failure"}[5m])
)

# Currently pending logical operations:
sum by (service, region, operation_type) (
  logical_operations_pending
)
~~~

Accepted and final outcomes often belong to different cohorts in short windows. **Never divide these two rates directly as an exact success ratio** when backlog or cross-window completion exists. Use cohort ledgers or properly defined SLIs.

### 14.2. Deadline Misses and Pending Age

~~~promql
# Logical operations past deadline yet still not final:
sum by (service, region, operation_type) (
  logical_operations_overdue_pending
)

# Age of oldest pending operation:
max by (service, region, operation_type) (
  logical_operation_oldest_pending_age_seconds
)

# Deadline-miss ratio over agreed logical outcome denominator:
sum by (service, region, operation_type) (
  rate(logical_operations_deadline_missed_total[5m])
)
/
clamp_min(
  sum by (service, region, operation_type) (
    rate(logical_operations_deadline_evaluated_total[5m])
  ),
  0.000001
)
~~~

Pending age and overdue gauges must continue updating even without new incoming requests. `deadline_missed` counters must increment **once per logical operation**, not per retry. A zero denominator must display no-data, never 0% misses.

### 14.3. User Journey Latency by Cohort

~~~promql
histogram_quantile(
  0.95,
  sum by (le, journey, region, client_version) (
    rate(user_journey_duration_seconds_bucket[5m])
  )
)

# Journey sample count in the same window:
sum by (journey, region, client_version) (
  increase(user_journey_completed_total[5m])
)
~~~

This histogram must capture **user journey completion**, not single endpoint calls. If instrumented client-side with sampling, percentiles reflect sampled data—display sample counts and RUM coverage alongside. Never average p95s across versions.

### 14.4. Rejected Demand and Business Correctness

~~~promql
# Requests rejected before acceptance:
sum by (service, region, reason, priority) (
  rate(logical_operations_rejected_total[5m])
)

# Transactions awaiting reconciliation:
sum by (service, region, outcome_class) (
  business_operations_reconciliation_pending
)

# Confirmed duplicates/mismatches detected by business validation:
sum by (service, region, validation_type) (
  rate(business_integrity_violations_total[5m])
)
~~~

Correctness metrics must record **confirmed events**, avoiding noisy alarms from unverified suspicions. Likewise, **zero violation events** means something only when reconciliation pipelines and telemetry coverage are active.

### 14.5. Resource Metrics Are Diagnostics, Not Recovery Verdicts

~~~promql
sum by (service, region) (
  rate(container_cpu_usage_seconds_total[5m])
)

sum by (service, dependency) (
  connection_pool_pending_acquires
)

max by (service, queue) (
  queue_oldest_pending_age_seconds
)
~~~

CPU usage, pool pending, and queue age reveal **technical conditions**. They inform the evidence pack without replacing user journeys and business ledgers.

## 15. Cohort Recovery SQL by Logical Operation

**PostgreSQL** syntax examples using hypothetical tables:

- `logical_operations`: `operation_id`, `accepted_at`, `deadline_at`, `completed_at`, `region`, `client_version`, `journey`, `final_status`.
- `operation_events`: `operation_id`, `event_at`, `event_type`, `source_reference`.

### 15.1. Computing On-Time Success by Accepted Cohort

~~~sql
WITH cohort AS (
    SELECT
        operation_id,
        region,
        client_version,
        journey,
        accepted_at,
        deadline_at,
        completed_at,
        final_status
    FROM logical_operations
    WHERE accepted_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
      AND accepted_at <  TIMESTAMPTZ '2026-12-01 09:15:00+07'
),
classified AS (
    SELECT
        *,
        CASE
          WHEN final_status = 'success'
           AND completed_at <= deadline_at
            THEN 'on_time_success'
          WHEN final_status = 'success'
           AND completed_at > deadline_at
            THEN 'late_success'
          WHEN final_status = 'failure'
            THEN 'final_failure'
          WHEN deadline_at < CURRENT_TIMESTAMP
            THEN 'overdue_pending'
          ELSE 'pending_within_deadline'
        END AS recovery_outcome
    FROM cohort
)
SELECT
    region,
    client_version,
    journey,
    COUNT(*) AS logical_operations,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'on_time_success'
    ) AS on_time_successes,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'late_success'
    ) AS late_successes,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'final_failure'
    ) AS final_failures,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'overdue_pending'
    ) AS overdue_pending,
    COUNT(*) FILTER (
      WHERE recovery_outcome = 'pending_within_deadline'
    ) AS pending_within_deadline
FROM classified
GROUP BY region, client_version, journey
ORDER BY region, client_version, journey;
~~~

**Interpretation limits:**

1. Let the cohort mature past its deadline and ingestion lag; otherwise pending counts stay provisional.
2. When an operation has multiple attempts, `logical_operations` must hold **one unique row** per `operation_id`; never join raw attempts prior to classification.
3. Valid cancellations and ineligible operations need explicit rules rather than silent exclusion.
4. Keep consistent timezones/conventions; `completed_at` means final business completion, not API response time.
5. Enforce access controls on detailed tables; report aggregates without exposing raw customer/payment IDs.

### 15.2. Inspecting Accepted Operations Lacking Final Outcomes

~~~sql
SELECT
    region,
    journey,
    COUNT(*) AS pending_count,
    COUNT(*) FILTER (
      WHERE deadline_at < CURRENT_TIMESTAMP
    ) AS overdue_count,
    MAX(
      EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - accepted_at))
    ) AS oldest_pending_age_seconds
FROM logical_operations
WHERE final_status IN ('pending', 'unknown')
GROUP BY region, journey
ORDER BY overdue_count DESC, oldest_pending_age_seconds DESC;
~~~

Run against a **complete, reliably updated ledger**. If rows appear only after workers finish, accepted operations get missed. Check ingestion lag and durable acceptance logging.

### 15.3. Reconciling Payment and Order Outcomes

~~~sql
SELECT
    o.region,
    COUNT(*) AS orders_in_cohort,
    COUNT(*) FILTER (
      WHERE p.payment_status = 'confirmed'
        AND o.order_status = 'confirmed'
    ) AS consistent_confirmed,
    COUNT(*) FILTER (
      WHERE p.payment_status = 'confirmed'
        AND o.order_status <> 'confirmed'
    ) AS payment_confirmed_order_not_confirmed,
    COUNT(*) FILTER (
      WHERE p.payment_status IN ('unknown', 'pending')
    ) AS payment_unknown_or_pending
FROM orders o
LEFT JOIN payment_ledger p
  ON p.logical_order_id = o.logical_order_id
WHERE o.created_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
  AND o.created_at <  TIMESTAMPTZ '2026-12-01 09:15:00+07'
GROUP BY o.region;
~~~

This is a skeleton query; handle orders with **multiple payment attempts/refunds**, multiple ledger rows, provider reconciliation lag, and other valid states. Never paste this join directly without normalizing cardinality and business rules, as 1:N joins double-count orders.

## 16. Reading Latency, Percentiles, and Tails When Confirming Recovery

### 16.1. p50 Can Look Great While a Group Suffers

Suppose 90% of journeys finish in 300 ms, 8% in 2 seconds, and 2% time out after 10 seconds. p50 looks healthy while **2% timeouts** hit thousands of users per minute. Inspect:

- p50/p90/p95/p99 alongside errors/timeouts/deadline misses.
- Histograms and sample counts per cohort.
- In-flight requests, pending operations, and client cancellations.
- User impact on critical journeys, not just average endpoints.

### 16.2. Percentiles Are Not Averages

Never compute global p95 by averaging regional or pod p95s. Merge compatible histogram buckets first or use full distribution data. Normalize schemas if histograms differ.

### 16.3. Timeout Censoring and Survivor Bias

Timed-out requests often drop out of completed histograms. If only successes record latency, dropping slow requests makes p95 **fall falsely**. Record timeout/deadline events and measure **time-to-final-outcome** per logical operation.

### 16.4. Client-Side Latency Differs from Server Latency

A server finishes in 100 ms while users wait 2 seconds across DNS, TLS, mobile networks, JS startup, or rendering. For web/mobile UX incidents, server spans alone miss the story. RUM measures **from user devices**, while synthetics probe representative networks/regions.

### 16.5. Watch Out for Clock Skew

Client and server clocks drift. For durations, prefer **monotonic clocks** within the same process/session or clearly scoped trace timings. Across systems, preserve UTC/offset-aware timestamps, ingestion times, and clock-uncertainty notes—never blindly subtract client and server wall clocks.

## 17. Traps Creating False Recovery Signals

| Surface Signal | Why Potentially False | Additional Verification |
|---|---|---|
| **CPU and memory dropped.** | Traffic rerouted, rejected, or users abandoned. | Logical demand, rejected requests, RUM, goodput. |
| **HTTP 2xx hit 99.99%.** | 202 enqueues, `/health`, or cached replies prove no final journey. | Business ledgers and user-visible completion. |
| **p95 lower than before.** | Timeouts/rejections omitted from histogram. | Deadline misses, errors, pending, in-flight. |
| **Queue depth hit 0.** | Jobs dropped, moved to DLQ, or scrapes broke. | Accepted ledger, DLQ, expired, completed outcomes. |
| **Retry rate hit 0.** | Clients quit, traffic dropped, or endpoint unreachable. | New logical demand, coverage, synthetics. |
| **Provider status green.** | Callbacks, settlement, or reconciliation lag behind. | Provider references and internal ledgers. |
| **One synthetic probe passed.** | Covers one route, account, region, or method. | Probe matrix and cohort RUM. |
| **Aggregate SLI meets target.** | Small critical cohort still broken. | Segments, sample counts, impact policy. |
| **No alerts firing.** | Silenced alerts, dead telemetry, bad thresholds. | Rule states, scrape health, independent probes. |
| **User reports slowed.** | Users gave up or support queues lag. | RUM, logical demand, support trends, business data. |
| **Feature flag re-enabled.** | Traffic still light or regression awaits peak. | Canary, E2E, dependency headroom. |
| **Low resource utilization.** | Blocked by network, quotas, or permissions. | Full journey and external dependencies. |
| **No duplicate alerts.** | Reconciliation hasn't run or ingestion lags. | Coverage, source ledgers, pending/unknown counts. |
| **Zero traffic in failed region.** | Traffic routed away rather than region fixed. | Routing state and controlled synthetic probes. |

### 17.1. Proving “Zero Remaining Affected Users” with Evidence

You cannot always instrument every individual user directly. Combine:

- Per-cohort RUM and client errors.
- Synthetics across key regions/routes.
- Logical operations accepted and final outcomes.
- Support/customer reports with lag noted.
- Error/latency metrics and routing/traffic shares.
- Data ledgers, reconciliation, and pending operations.

Where coverage has gaps, state **verified scope and unverified limits** rather than extrapolating one cohort to the entire user base.

## 18. End-to-End Scenario: Green Resources While Users Still Fail

**Hypothetical scenario:** A new checkout release slows payment processing. The DB and payment provider overload intermittently; many clients time out. The team rolls back, and CPU plus DB pools return to normal. Yet accepted logical operations sit pending, mobile v5.2 fails to render order status, and one region lags on callbacks.

Figures below are an **illustrative case study**, not universal thresholds or real production data.

### 18.1. Before, During, and After Rollback

| Metric | Baseline | During Incident | Post-Rollback 09:20 | Post User/Data Fix 10:00 |
|---|---:|---:|---:|---:|
| **New logical checkouts/s** | 300 | 320 | 300 | 300 |
| **HTTP request success** | 99.9% | 94% | 99.95% | 99.95% |
| **Logical on-time success** | 99.7% | 72% | 83% | 99.6% |
| **Pending/unknown operations** | 12 | 2,400 | 1,850 | 18 (within deadline) |
| **Mobile v5.2 journey success** | 99.8% | 61% | 61% | 99.4% |
| **Web journey success** | 99.8% | 78% | 99.6% | 99.7% |
| **DB pool pending** | 2 | 0 | 0 | 0 |
| **App CPU** | 48% | 95% | 35% | 42% |
| **Payment reconciliation** | Normal | Unknown outcomes present | Processing | Passes guard; 18 pending within deadline |
| **Region A synthetic checkout** | Pass | Fail | Pass | Pass |
| **Region B synthetic mobile journey** | Pass | Fail | Fail | Pass |

**How to read:**

- Post-rollback, DB pool pending hits 0, CPU drops to 35%, and HTTP success hits 99.95%. Yet **logical on-time success is only 83%**, 1,850 items stay pending/unknown, and mobile v5.2 journey success sits at 61%.
- Rollback restored **resources/service paths** initially, yet user journeys and data outcomes remained broken.
- Only after clearing callbacks/pending work, fixing client state, and verifying reconciliation do mobile and region B pass guards—opening Monitoring/Resolved.
- The 18 pending operations in the final column remain **within deadline**; keep watching them without counting them as final successes prematurely.

### 18.2. Timeline

| Time (UTC+07:00) | Event | Evidence / Assessment at That Moment |
|---|---|---|
| **08:55** | Stable baseline. | Web/mobile RUM, logical ledger, payment reconciliation, synthetics all pass. |
| **09:00** | Rolled out new checkout version to one cohort. | Change marker; no incident evidence yet. |
| **09:02** | Client timeouts and payment latency rise. | Estimated impact start from RUM/traces. |
| **09:05** | Logical success and payment error alerts fire. | Detected; on-call verifies cohorts. |
| **09:08** | IC declares provisional SEV2, opens bridge. | App, payment, mobile, data, comms, scribe roles assigned. |
| **09:12** | Traces reveal slow payment calls and client retries; unknown outcomes climb. | Data risk present; do not tell users to pay again. |
| **09:16** | Checkout rollback approved and executed. | App CPU/DB pool drop, yet pending operations persist. |
| **09:20** | Resources green, HTTP success 99.95%; IC holds RESPONDING/MITIGATING. | Mobile v5.2 and pending ledger fail guards. |
| **09:25** | Data owner begins reconciliation via stable references; mobile owner reproduces UI bug. | Split data and client workstreams. |
| **09:35** | Some unknowns resolved; region B callbacks still lag. | Insufficient coverage; do not enter Monitoring. |
| **09:42** | Client state fix shipped via canary; callback backlog drops. | Verify per cohort rather than rolling out immediately. |
| **09:50** | Web/mobile synthetics pass in A/B; reconciliation nearly complete. | Monitoring candidate; in-deadline pending logged separately. |
| **09:55** | IC enters MONITORING for 20-minute window. | Watch user E2E, logical outcomes, callbacks, data. |
| **10:15** | Cohorts meet SLIs, zero overdue unknowns; 18 pending remain within deadline. | Initial evidence strong; finish required observation window. |
| **10:15–10:35** | No recurrence; pending items finish on time, ledger consistent. | Data/payment owners confirm. |
| **10:35** | IC confirms RESOLVED across verified scope. | Recovered decision with evidence and timestamp. |
| **10:40** | Communications Lead updates users. | Public notice timestamp distinct from `recovered_at`. |
| **10:50** | Bridge closes; action items handed off. | Closed; postmortem proceeds. |

### 18.3. Why Not Resolve at 09:20?

Rollback fixed part of the **technical trigger**, yet left unresolved:

- 1,850 pending/unknown logical operations.
- Broken order-status rendering on mobile v5.2.
- Delayed callbacks in region B.
- Unreconciled transactions lacking duplicate/accuracy proof.

Resolving solely on CPU and DB pools would have hidden **residual user harm**. Keep the incident or linked workstreams open until user/data scope clears policy guards.

### 18.4. Calculating Timestamps

- Impact start 09:02; detected 09:05 → **3-minute detection delay**.
- Declared 09:08 → detection to declare **3 minutes**.
- Rollback 09:16; resource improvement observed 09:20.
- Monitoring 09:55–10:35 → **40 minutes**.
- Impact start to recovered decision: 09:02–10:35 = **93 minutes** per scenario convention.
- Public update 10:40 and Closed 10:50 are separate milestones.

**Resource recovery time** here preceded **user/business recovery time**. When reporting MTTR, specify whether metrics measure `impact_end` or `recovered_decision` without mixing milestones.

## 19. Communicating When Resources Stabilize Yet UX Remains Broken

Messaging must separate **technical mitigation** from **full journey confirmation**. Never announce “restored” solely because a rollback finished.

### 19.1. Initial Update

> **09:10 — Investigating.** Some users are encountering errors or delays completing payments and viewing order status. Engineering is checking both transaction processing and status delivery to the app. If a transaction lacks a final status, please check your current orders before retrying. Next update at 09:25.

### 19.2. Post-Rollback Update

> **09:22 — Mitigated, Verifying.** We rolled back to the prior service version and key infrastructure metrics have stabilized. Earlier transactions still require verification, and we are checking order-status rendering in the app. Full recovery is not yet confirmed. Next update at 09:40.

### 19.3. Monitoring Update

> **09:58 — Monitoring Recovery.** Ordering and payment journeys are operating steadily across verified cohorts. Engineering continues reconciling transactions from the incident window and confirming status display across affected app versions.

### 19.4. Resolved Update

> **10:40 — Resolved.** Affected ordering and payment journeys passed end-to-end verification and returned to steady operation at 10:35. Transactions from the incident window have been reconciled per procedure. We are continuing improvements for earlier detection and recovery.

Never expose raw transaction IDs, payment references, user details, or unconfirmed causes. If a cohort remains unverified, state the exact **verified scope** and next steps rather than overclaiming.

## 20. Blameless Postmortem: Why Did the Team Think It Was Recovered?

Strong postmortems do not stop at “dashboard was wrong” or “on-call closed early.” Examine **what the system measured, how recovery was defined, which data went missing, what evidence drove decisions, and which guards need strengthening**.

### 20.1. Post-Incident Questions

1. **User impact:** which journeys, users, regions, tenants, and client versions suffered?
2. **Impact timeline:** which sources proved `impact_start`/`impact_end`; did any cohort lag later?
3. **Resource vs user:** why was resource health treated as a proxy for user recovery?
4. **SLI definitions:** were numerators, denominators, eligibility, deadlines, and pending semantics clear?
5. **Async outcomes:** were 202s, queues, webhooks, callbacks, and payment ledgers tracked to final state?
6. **Coverage:** did RUM/synthetics/traces miss regions/clients/routes or introduce sampling bias?
7. **Correctness:** were duplicates, gaps, staleness, and authorization checked against sources of truth?
8. **Monitoring window:** did samples and business cycles adequately represent live operation?
9. **Communication:** did updates distinguish mitigating, monitoring, and resolved?
10. **Decision ownership:** who signed off on data, technical, business, and IC states?
11. **Tooling:** did dashboards distinguish no-data/unknown states rather than turning green?
12. **Prevention:** do action items have owners, deadlines, acceptance tests, and game days?

### 20.2. Describing Causes via System Conditions

Weak conclusion:

> “The IC closed the incident too early without checking the mobile dashboard.”

More useful conclusion:

> “The recovery dashboard aggregated resource health and HTTP 2xx without logical operation outcomes, mobile client journeys, or reconciliation status. Post-rollback, CPU and DB pools returned to baseline, flipping global signals green. Pending payment operations and mobile v5.2 remained broken yet sat outside the recovery gate. Runbooks did not require cohort checks or business ledger sign-off before Resolved.”

This explains **the conditions making the decision look reasonable with incomplete data**, enabling concrete fixes to instrumentation and gates.

### 20.3. Acceptance-Testable Action Items

| Gap | Action | Illustrative Owner | Acceptance Criteria |
|---|---|---|---|
| Resource-only health view. | Recovery dashboard with user journeys, logical outcomes, pending. | Observability owner | Game day with green resources yet failed journey blocks Resolved. |
| HTTP 2xx used as success. | Define SLIs on logical completion/on-time outcomes. | Service owner | 202 Accepted with failed worker registers accurately on business SLI. |
| Mobile cohort hidden. | RUM/synthetics per critical client version and region. | Mobile/observability | Fault in one version alerts even when aggregates stay green. |
| Payment unknowns lacked guards. | Ledger reconciliation and overdue-pending alerts. | Payment/data owners | Timeout post-charge never misclassifies as fail/success automatically. |
| No-data rendered green. | Separate healthy, unhealthy, insufficient, no-data states. | Monitoring owner | Killing telemetry in test flips dashboard to unknown. |
| Arbitrary Monitoring windows. | Define recovery windows by SLO, volume, business cycles. | SRE/service owners | Runbooks specify duration, sample, and coverage rules. |
| Synthetics checked only `/health`. | Add safe regional checkout/order-status journeys. | Reliability owner | Synthetics catch callback/UI breaks post-200 API. |
| Premature Resolved comms. | Separate templates for mitigating, monitoring, resolved. | Communications Lead | Residual-impact drill avoids claiming platform-wide health. |
| Missing `impact_end` evidence. | Log `impact_start`/`end`, `recovered_decision`, `public_update` separately. | Scribe/IC | Timeline passes audit with sources and timezones. |
| Late data-owner involvement. | Require data/payment sign-off in recovery evidence pack. | Incident program owner | Unknown-payment drills cannot Resolve pre-reconciliation. |

Every action item requires **a ticket, specific owner, deadline, priority, acceptance test, and completion evidence**. Never mark work done after adding a chart without rehearsing decisions against it.

## 21. Game Day: Proving User Recovery, Not Just Resource Recovery

### 21.1. Drill Scenarios

| Round | Safe Fault Injection | What to Prove |
|---|---|---|
| **HTTP 200, UI fails** | Mock API returns 200 missing required client field. | RUM/synthetic journeys catch user-facing break. |
| **202 accepted, worker stuck** | Sandbox accepts jobs without executing. | Pending/oldest age and logical SLIs reject 202 as final success. |
| **Payment timeout post-commit** | Mock payment commits then drops reply. | Unknown outcomes, idempotency, reconciliation prevent double-charges. |
| **Mobile cohort regression** | Only test client version hits render/state bug. | Segment alert fires despite high aggregate success. |
| **Region failover** | Shift synthetic traffic to cold-cache/session test region. | Regional journeys and data freshness verified. |
| **Telemetry outage** | Halt sandbox collector or scrape. | No-data shows unknown, never green. |
| **Slow dependency** | Slow one isolated dependency. | Resource vs E2E diverge; recovery gate refuses CPU-only proof. |
| **Queue backlog** | Worker throughput below test arrivals. | Oldest age, accepted pending, drain plans. |
| **Provider callback lag** | Delay mock callbacks after payment commit. | Ledgers and user-visible statuses reconcile. |
| **False recovery** | Rollback turns CPU green yet leaves UI/async cohort broken. | IC holds RESPONDING/MONITORING rather than Resolved. |
| **Recovery window** | Recover then inject mid-window recurrence. | Returns to RESPONDING and resets window per policy. |
| **Final verification** | Restore all test branches. | Complete evidence pack, comms, postmortem, handoff. |

### 21.2. Game-Day Sequence

1. **Define journey and impact contract:** logical operations, deadlines, success/failure/pending rules, cohorts.
2. **Capture baseline:** resource metrics, RUM, synthetics, business ledger, queues, dependency health.
3. **Inject bounded faults:** one fault branch at a time to preserve diagnostic clarity.
4. **Observe detection:** which alerts fired, in what order, and which cohorts were missed?
5. **Declare and assign roles:** IC, Technical Lead, data/payment owners, mobile/web owners, Comms, Scribe.
6. **Mitigate:** execute rollbacks/flags/traffic controls per action cards.
7. **Create intentional false greens:** stabilize resources while breaking UI/async cohorts; confirm recovery gates block Resolved.
8. **Monitor:** verify samples, regions, clients, logical outcomes, async cycles.
9. **Resolve:** IC logs scope, timestamp, sources, residual risks.
10. **Postmortem:** convert gaps into acceptance-tested action items.

### 21.3. Passing Criteria

- Team distinguishes **resource, service, user-journey, and business/data recovery**.
- SLIs specify numerators, denominators, deadlines, and pending semantics.
- RUM, synthetics, traces, and ledgers serve their exact roles.
- No-data and insufficient samples never render healthy.
- Critical cohorts/regions/client versions verified.
- Unknown payments/orders reconciled before declaring accuracy.
- Recovery windows cover samples and business cycles.
- IC decides Resolved from the evidence pack; comms align with state.

Never trigger real charges, production data loss, heavy load, or production telemetry shutdowns without explicit approval, isolation, and recovery plans.

## 22. Runbook for User-Perspective Recovery Verification

~~~text
1. DEFINE SCOPE
   Impacted journeys, users, regions, tenants, clients, operations.

2. DEFINE SUCCESS
   Logical operation final state, deadline, freshness and correctness.

3. CHECK RESOURCE / SERVICE
   CPU, memory, DB, queue, dependency, endpoint errors and latency.

4. CHECK USER EVIDENCE
   RUM, synthetic journey, client errors, support reports.

5. CHECK BUSINESS OUTCOMES
   Accepted/completed/rejected/pending/unknown and ledger reconciliation.

6. SEGMENT
   Region, client version, route, tenant, payment method, priority.

7. CHECK COVERAGE
   Sample counts, sampling rate, scrape health, no-data and traffic routing.

8. CHECK BACKLOG
   Oldest age, DLQ, deferred jobs, callback/webhook and deadline misses.

9. DECIDE STATE
   RESPONDING / MITIGATING / MONITORING / RESOLVED with IC evidence.

10. MONITOR
    Window, business cycle, cohort owner, recurrence trigger and next update.

11. COMMUNICATE
    State, impacted journey, safe workaround and update time.

12. CLOSE / LEARN
    Impact end, recovered decision, public update, action owners and postmortem.
~~~

### Incident Commander Checklist

- [ ] Explicitly listed affected **journeys and logical operations**?
- [ ] Defined success as **final business outcomes** rather than request responses?
- [ ] Set deadlines and classifications for **late, pending, unknown, and rejected** work?
- [ ] Confirmed **RUM/synthetics** validate UX alongside green resource/service metrics?
- [ ] Verified **all critical regions, client versions, routes, tenants, and payment methods**?
- [ ] Verified sample counts, sampling rates, and telemetry coverage?
- [ ] Marked no-data/insufficient samples unknown rather than green?
- [ ] Checked async queues, callbacks, webhooks, ledgers, and reconciliation?
- [ ] Assigned owners and plans for overdue pending/unknown items?
- [ ] Checked duplicates, gaps, staleness, authorization, and data correctness?
- [ ] Sized Monitoring windows to SLOs, traffic, and TTL/batch/provider cycles?
- [ ] Identified safe synthetics/canaries if off-peak traffic is low?
- [ ] Publicly disclosed impact of degraded features or rejected/deferred demand?
- [ ] Logged `impact_end`, `recovered_decision`, `public_update`, and `closed` separately?
- [ ] Obtained Technical/Data/Business confirmations and evidence sources?
- [ ] Kept communications strictly within verified recovery scope?
- [ ] Backed action items with owners, deadlines, and acceptance tests?

## 23. Common Mistakes

| Mistake | Why Wrong | Fix |
|---|---|---|
| **Green CPU = healthy users.** | Journeys can still fail in clients, queues, callbacks, or providers. | E2E, logical outcomes, ledgers. |
| **HTTP 2xx = business success.** | 202 is only acceptance; 200 can be intermediate. | Final operation states and deadlines. |
| **Lower request p95 = recovery.** | Timeouts/rejections vanish from histograms. | Deadline misses, rejected demand, pending, RUM. |
| **Aggregate SLI represents everyone.** | Small critical cohorts get hidden. | Segment by region/client/tenant/route. |
| **One synthetic probe passing suffices.** | One path/account/region misses other branches. | Probe matrix and RUM. |
| **Zero alerts = zero errors.** | Telemetry may be dead or rules silenced. | No-data states and independent checks. |
| **Queue depth = 0 means done.** | Jobs may be DLQ/dropped or ledger incomplete. | Final business outcomes and reconciliation. |
| **Zero retries = healthy.** | Users may have quit or traffic stopped arriving. | Logical demand and coverage. |
| **Provider operational = all transactions done.** | Callbacks, settlement, or ledgers may still lag. | Reconciliation and user-visible state. |
| **5 minutes of Monitoring is enough.** | May miss TTL, batch, settlement cycles, or samples. | Window grounded in business cycle and SLO. |
| **Zero traffic in failed region = recovered.** | Routing simply moved traffic elsewhere. | Synthetic/route verification and coverage. |
| **Small pending count is harmless.** | One critical transaction may already be overdue or unknown. | Priority/age/deadlines and owners. |
| **Declare Resolved first, reconcile later.** | Can hide duplicates or missing outcomes. | Data guards pre-decision or explicit scoped follow-up. |
| **Combine `impact_end` with `public_update`.** | Communication lag is not downtime; `impact_end` needs evidence. | Separate timestamps and clear conventions. |
| **Postmortem blames IC for closing early.** | Ignores missing SLIs, dashboards, and recovery contracts. | Strengthen system guards, tests, and ownership. |

## 24. Self-Check Exercises and Answers

### Exercise 1 — Resource vs User Recovery

CPU drops from 95% to 30% and DB pool pending hits 0, yet RUM checkout success is 80% and 1,000 orders stay pending. Can we mark Resolved?

**Answer:** **No.** Resource recovery is only partial. Verify logical outcomes, user journeys, pending/unknown items, deadlines, and reconciliation.

### Exercise 2 — HTTP 202

The API returns 202 for 10,000 jobs while workers have finished 8,000. Can we report 100% business availability?

**Answer:** **No.** 202 proves contract acceptance, not final completion. Measure completed/on-time/pending counts and backlog.

### Exercise 3 — Cohort Completion

In a 5-minute window, 1,000 new operations arrive and 900 complete, yet 300 completions belong to earlier cohorts. Did the new cohort achieve 90%?

**Answer:** **No.** Join completions to the exact logical operations accepted in that 5-minute window; the 300 older completions do not belong in the new cohort's numerator.

### Exercise 4 — Overdue Pending

There are 500 pending operations, 40 past deadline. What must the recovery gate record?

**Answer:** 500 pending, **40 overdue pending**, oldest age, and an owner/plan—never count pending as success. Classify unknowns separately if external outcomes remain unresolved.

### Exercise 5 — Broken Mobile Cohort

Aggregate success is 99.95%, yet mobile v5.2 sits at 61% while still receiving traffic. Is the incident Resolved?

**Answer:** **No** if that cohort falls within scope/impact policy. Fix/mitigate, verify user journeys, and state scope clearly.

### Exercise 6 — No Data

Region B dashboards show zero samples post-failover and 0% error rate. Can region B be declared healthy?

**Answer:** **No.** That is no-data/unknown. Inspect routing, telemetry, and run controlled synthetic probes.

### Exercise 7 — Synthetic Health Check

A `GET /healthz` probe returns 200 while checkout payment journeys fail. What does the probe prove?

**Answer:** Only that the health endpoint responded per contract—nothing about checkout. Run safe synthetic journeys covering business steps and final state verification.

### Exercise 8 — Provider Timeout

Client payment times out while the provider may have captured funds. Is telling users to click pay again immediately right?

**Answer:** **No.** Verify status via stable reference/idempotency and reconciliation first to prevent double-charging.

### Exercise 9 — Lower p95 After Rate Limiting

Rate limiting cuts admitted-request p95 by 70%, yet 30% of logical demand is rejected. Can we claim 70% service recovery?

**Answer:** **No.** Report accepted/rejected demand, goodput, deadlines, and user impact. That is containment/mitigation, not a recovery percentage derived from p95.

### Exercise 10 — Pending vs Final Failure

An accepted operation has not yet been finished by workers with 2 minutes remaining before deadline. Count it as a final failure?

**Answer:** **No.** It is within-deadline pending. If it passes deadline without a final state, classify as overdue pending per SLI rather than inventing a confirmed failure.

### Exercise 11 — Monitoring Window

Cache TTL is 10 minutes; post-warm-up dashboards stay green for 3 minutes. Enough to prove stampedes won't recur?

**Answer:** **Insufficient** for checking a 10-minute expiration cycle. Observe across a representative cycle or approved controlled test/synthetic while also checking correctness.

### Exercise 12 — Percentiles

Region A p95 = 100 ms, region B p95 = 2 seconds. Can we average them to 1.05 seconds for system-wide p95?

**Answer:** **No.** Percentiles do not average like means. Merge compatible histogram buckets or full distribution samples.

### Exercise 13 — Sampling

RUM samples 1% and logs zero mobile v5.2 errors in 5 minutes. Can we conclude errors are gone?

**Answer:** **No.** Samples may simply be absent or missed by sampling. Check sample counts, sampling rules, client telemetry, and synthetic probes.

### Exercise 14 — Queue Depth Equal to 0

Main queue depth is 0, yet the DLQ holds 2,000 jobs and the order ledger shows 500 unfinalized orders. Recovered?

**Answer:** **No.** Handle the DLQ and logical outcomes; an empty main queue proves nothing about final business completion.

### Exercise 15 — Resource Recovery Time

CPU normalized at 09:20 while user journeys recovered at 10:35. Which timestamp records the recovered decision?

**Answer:** Under user/business recovery evidence and policy, **10:35** in this scenario. Log resource recovery at 09:20 separately without equating them.

### Exercise 16 — Impact Duration

Impact start 09:02, recovered decision 10:35. What is the elapsed duration?

**Answer:** **93 minutes**. If actual `impact_end` is verified earlier, log actual `impact_end` and `recovered_decision` separately per convention without altering timestamps arbitrarily.

### Exercise 17 — Provider Operational

Payment provider reports operational, yet the internal ledger holds 75 unknown outcomes from callback lag. Can we close the incident?

**Answer:** **Not yet** if those outcomes sit in scope and remain unmanaged. Reconcile them with an owner, deadline, and user-visible statuses.

### Exercise 18 — One Probe Passes, One Region Fails

Synthetic checkout passes in region A yet fails in region B while aggregate success still meets SLO. How should the recovery gate act?

**Answer:** Segment by region, verify whether B sits within scope/impact policy, and continue fixing or explicitly document residual impact. Never let aggregates hide region B.

### Exercise 19 — Degraded Feature

Checkout is stable while recommendations remain disabled per policy for the next 2 hours. Can we mark Resolved?

**Answer:** Potentially **within checkout scope** if policy allows and the residual degraded feature has an owner, deadline, and communications. If incident policy requires full restoration before closing, keep an open state or linked follow-up.

### Exercise 20 — Recovery Evidence

List at least five types of evidence required before an IC confirms Resolved on a payment incident.

**Answer example:** (1) Regional/client RUM and synthetic checkout + order confirmation; (2) logical operations on-time/final outcomes; (3) payment-provider/internal-ledger reconciliation checking unknowns/duplicates; (4) pending queues/oldest age/DLQs; (5) dependency/resource headroom; (6) sample coverage/no-data checks; (7) representative monitoring window; (8) data/business owner + Technical Lead sign-off with IC logging scope/timestamp.

## 25. Conclusion

**Recovery matters only when users can complete their intended journeys, on time, and with accurate results.** CPU, memory, DB pools, queues, and replica counts are vital technical signals, yet never replace logical business outcomes, RUM, synthetic journeys, cohort coverage, and data reconciliation. A 2xx endpoint may merely have queued work; a timed-out request may already have committed; a green dashboard may reflect only surviving traffic.

To verify reliably, define **user journeys, SLIs/SLOs, numerators/denominators, deadlines, pending semantics, freshness/correctness, and monitoring windows** before incidents strike. During response, combine RUM, synthetics, traces, server events, and business ledgers; segment across regions, tenants, client versions, routes, and transaction types; separate healthy, unhealthy, insufficient samples, and no-data. The IC uses the recovery evidence pack to drive Monitoring/Resolved decisions, logs `impact_end` and `recovered_decision` separately, partners with data/business owners, and communicates exact verified scope.

Blameless postmortems, runbooks, and game days turn gaps into **user-centered SLIs, journey probes, reconciliation guards, cohort dashboards, no-data alerts, and recovery acceptance tests**. That way, teams do more than calm infrastructure—they prove customers are genuinely served again.

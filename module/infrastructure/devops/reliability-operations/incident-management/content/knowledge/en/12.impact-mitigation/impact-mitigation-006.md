# Applying Graceful Degradation to Protect Core Business Flows

When a service starts overloading or an external dependency becomes unstable, trying to keep every feature running normally can bring down the entire system. **Graceful degradation** means proactively narrowing, slowing, or pausing less essential capabilities to **protect core business flows** for a defined period. For example, an e-commerce site can stop product recommendations and real-time loyalty point updates so customers can still view prices, check inventory, and complete valid orders.

In the **Impact Mitigation** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module, graceful degradation is a response decision coordinated by *Incident Command*: detecting and classifying incidents, limiting impact, verifying recovery, communicating degraded features, then investigating causes and improving runbooks through blameless postmortems and drills. **Successful degradation does not mean the root cause is fixed**, nor does it mean every request must return HTTP 200.

**After this lesson, learners will be able to:**

1. Identify core business flows and distinguish mandatory parts from reducible parts.
2. Design degraded operating modes, fallback behaviors, and clear entry/exit criteria.
3. Choose measures such as skipping optional features, serving safe alternative results, limiting load, or queuing non-urgent work.
4. Protect transaction correctness, authentication, data, and user entitlements while operating partially.
5. Measure real impact, coordinate in Incident Command, communicate clearly, and restore features in stages.

## 1. What Is Graceful Degradation?

**Graceful degradation** is a system's ability to keep delivering a **smaller, predefined, reliable set of features** when the full normal experience cannot be sustained. Unlike letting requests time out randomly, this approach gives users a designed outcome: for instance, showing the product page without recommendations, or notifying them a report will run once resources recover.

A degraded mode is considered **controlled** when it satisfies these characteristics:

- **Clear business objective:** explicitly states which flows must stay operational and which are temporarily reduced.
- **Defined boundary:** identifies affected users, tenants, regions, APIs, or job classes.
- **Correct behavior:** dependency failures do not turn into fake success messages, dropped requests, or bypassed safety controls.
- **Activation and stop conditions:** who decides, based on which signals, and for how long.
- **Observability:** measures usage of degraded mode, core flow quality, and accumulated processing debt.
- **Communication and recovery path:** users/support know what is missing; on-call knows re-enable conditions.

### Comparing System States

| State | Meaning | Example |
|---|---|---|
| **Normal** | All functions operate per commitment | Viewing products, ordering, recommendations, loyalty points, reporting all work |
| **Intentional degradation** | Secondary features limited; core functions stay accurate and safe | Recommendations off; slower report updates; checkout remains valid |
| **Controlled pause** | An essential flow cannot run safely, so it rejects with explanation | Pausing new transactions when charge status cannot be verified |
| **Uncontrolled outage** | Failures cascade, requests time out or return bad data with no clear guarantee | All requests hang because recommendation service exhausts thread pools |
| **Recovery** | Degraded flows return to acceptable bounds; backlog handled/controlled | Re-enabling features via canary, queues drained, data reconciled |

A system can be **intentionally degraded** and still count as missing its full SLO. Incident reports must reflect this: "orders succeeded" does not erase the fact that loyalty history viewing was unavailable.

## 2. Identifying Business Flows That Must Be Protected

Before incidents occur, product, engineering, and operations teams should agree on **critical user journeys** and which dependencies are mandatory. During an incident, the IC uses that map to prioritize impact reduction—never assume a feature that looks "secondary" to engineers is also secondary to customers.

### Classification by Consequence of Losing Functionality

| Category | Identifying Question | E-Commerce Example | Incident Handling Direction |
|---|---|---|---|
| **Safety and correctness mandatory** | If skipped, could data/permissions/transactions break or cause harm? | Authentication, access control, totals calculation, inventory, duplicate-charge prevention | Keep full guarantees; if unable to run safely, reject or pause the related flow |
| **Core business flow** | Can users achieve their main goal without this flow? | Viewing accurate prices, adding to cart, ordering, knowing payment outcome | Prioritize processing capacity; limit external load and non-essential parts |
| **Experience enhancement** | Does short-term removal preserve the main business outcome? | Product recommendations, UI effects, personalization, secondary images | Disable under control or serve tested fallback results |
| **Asynchronous / non-urgent** | Can it be delayed without breaking business commitments or losing data? | Internal report aggregation, behavioral analytics, promotional emails | Slow down, pause, or buffer into bounded durable queues |

**Classification depends on context.** A reporting tool might be secondary in an online store yet be the core product of an analytics SaaS. Fraud checks that look like an auxiliary service may still be a **mandatory safety precondition** for payments. Validate with stakeholders who understand business rules, compliance, and service commitments.

### Dependency Map: Where to Cut?

Suppose a purchase flow calls several services synchronously:

```mermaid
flowchart TD
    U["Customer opens checkout"] --> A["Checkout API"]
    A --> P["Mandatory pricing and promotions"]
    A --> I["Inventory check"]
    A --> PAY["Payment confirmation"]
    A -. "Optional" .-> R["Cross-sell recommendations"]
    A -. "Non-urgent" .-> E["Analytics / marketing events"]
    P --> DB[("Pricing data")]
    I --> DB2[("Inventory data")]
    PAY --> PG["Payment Gateway"]
```

In this example, you can drop recommendation calls and deprioritize analytics if that branch does not affect order data. You cannot simply skip inventory checks or return "paid" when the gateway has not reported a result. **Core flows must preserve business semantics**, even when UI and surrounding features are stripped back.

## 3. Pre-Designing Degradation Modes

Waiting until a system breaks to invent degradation forces on-call engineers to patch code in a rush. Good designs have several **pre-tested operating modes**, each specifying enabled/disabled features, priority levels, side effects, and how to return to normal.

| Illustrative Mode | When Considered | Flows Still Provided | Reduced/Disabled Features | What to Measure |
|---|---|---|---|---|
| **Normal** | System healthy | Full user journey | None | Normal SLIs/SLOs and headroom |
| **Degraded-L1** | Optional dependencies slow or resources tightening | Search, pricing, cart, safe checkout | Recommendations, effects, real-time stats | Core flow success, p95, dependency errors |
| **Degraded-L2** | Overload threatens cascading failure | Prioritize cart view, valid order confirmation | Background reports, non-urgent jobs; rate-limit some requests | DB load, queue backlog/age, intentional rejections |
| **Protect-Integrity** | Cannot prove correctness of writes/transactions | Verified read flows or status notices | Temporarily block risky write paths, pause new payments if needed | Unknown-state transactions, reconciliation, safe re-open |
| **Restore** | Cause contained, capacity has headroom | Core functions stable | Gradually re-enable secondary features | Recurrence errors, load spikes, backlog drain |

These labels are **design patterns**, not industry standards. Never jump automatically from L1 to L2 based on a fixed CPU number across every system. Decisions should rely on **user impact, resource saturation, error signals, degradation speed, and data risk**, using criteria validated through testing.

### Important Rules When Switching Modes

1. Each mode needs a **single clear source of state**, audited, to prevent people from toggling conflicting flags.
2. Define **precedence and dependencies across flags**; e.g., if backend disables recommendations, UI flags must not keep trying to fetch them.
3. Have a **safe default path** when configuration is unreachable; never default to "skip checks" for security or transactions.
4. Prevent oscillation (*flapping*): re-enabling usually needs stronger stability evidence than entering degradation.
5. Address already-started tasks: switching modes does not automatically cancel in-flight requests or revert written data.

## 4. Mechanisms to Keep Core Flows Alive

### 4.1. Cutting Optional Dependency Paths

Disable recommendations, metadata enrichment, real-time analytics, or cosmetic calculations via feature flags, circuit breakers, or route changes if the **OFF path is verified**. Turning something off only helps when it actually stops requests to the failing dependency and reduces held resources.

Example: product pages return trusted price and stock info while hiding the recommendation box. Do not merely hide a UI component if the backend still waits on the recommendation service; and never let a UI toggle off accidentally mean "skip price verification" on the backend.

### 4.2. Meaningful Fallbacks Without Fake Results

A **fallback** returns an alternative result when a primary dependency is unavailable. Safety levels vary widely:

| Need | Acceptable Fallback If Tested | Dangerous Fallback |
|---|---|---|
| Product recommendations | Empty list or publishable popular items | Blocking the entire product page until recommendations recover |
| Secondary product images | Clearly labeled default/placeholder image | Substituting a different product's image and misleading customers |
| Internal reports | Snapshot labeled **"data as of..."**, if business allows | Presenting stale data as real-time information |
| Order lookup | Return "updating" when trusted info is absent, with retry lookup | Claiming an order is complete without confirmation |
| Payments | Show unknown status, query via idempotency key/reconciliation | Defaulting to "success" or retrying uncontrollably on gateway timeout |
| Authorization | Enforce designed safe mode and access policy | Bypassing authentication/authorization to reduce errors |

Cached data is valid as fallback **only when** business rules permit it, provenance is clear, access controls hold, and users know freshness. Never use expired pricing, inventory, or credit-limit data to confirm transactions unless specifically designed and verified.

### 4.3. Protecting Resources via Prioritization and Load Shedding

When capacity cannot serve all demand, the system can:

- Enforce per-work-class concurrency limits/quotas (*bulkheads*) so one request type cannot exhaust the entire pool.
- Rate-limit by tenant, API, or priority class to preserve fairness and stop a *noisy neighbor*.
- Reject excess requests early (*load shedding*) rather than letting everything queue and time out in a cascade.
- Throttle or pause non-urgent background jobs, reserving resource budgets for critical transactions.
- Bound retries, use backoff with jitter, end-to-end deadlines, and circuit breakers so failing dependencies do not amplify load.

**Intentional rejection is still part of graceful degradation** when responses are accurate and recoverable. For HTTP APIs, per designed semantics and contracts, use `429 Too Many Requests` for rate limits or `503 Service Unavailable` when temporarily unable to serve, with `Retry-After` when an appropriate retry interval is known. Do not promise an exact retry time if it cannot be honored; avoid unbounded retries causing load storms.

### 4.4. Deferring Non-Urgent Work with Durable Queues

Some functions can shift from synchronous execution to **accept and process later**, if business rules allow and the system was built for it. Clearly distinguish:

- **Accepted:** work record durably stored with an identifier and status lookup path.
- **Pending:** not yet finished; users should not receive a final success confirmation.
- **Completed:** business effect executed and verified per contract.

If an API returns `202 Accepted`, it must accurately mean the request was accepted for processing—**not that the business result succeeded**. If the queue is non-durable or at capacity, do not accept requests only to drop them. Require **depth/age bounds, retention policies, idempotency, tracking/reconciliation, replay mechanisms, and user notifications**.

Report jobs can wait, whereas operations expected to confirm immediately—like inventory locking or charging money—cannot simply turn into "we'll do it later" without changing the business contract and transaction design.

## 5. Why Shedding Secondary Load Helps Keep Core Flows Alive

Suppose a cluster handles roughly **100 processing capacity units per second** for a measured workload. During peak traffic, core business flows require 72 units, while live recommendations and analytics use 38 units. Total demand of 110 exceeds capacity of 100:

\[
\text{Requested load} = 72 + 38 = 110 > 100.
\]

If design allows dropping all 38 units from non-essential features, total load becomes 72, leaving a hypothetical 28-unit margin. This is only an **illustrative model**. In reality:

- Not all requests carry equal CPU/IO/DB cost; the bottleneck may sit in a database or downstream quota.
- A disabled feature may still leave residual jobs, retries, or connections.
- Load does not drop instantaneously due to in-flight requests, backlogs, and unstabilized caches.
- Freed resources might sit in an isolated pool that does **not** relieve the core flow's bottleneck.

Therefore, measure **actual resources at the bottleneck** alongside before/after business outcomes. The goal is not a prettier CPU graph, but fewer errors and lower wait times on the protected flow.

### When Safe Reduction Is Not Possible

If the core flow is corrupting data or payment states cannot be verified, prioritize **stopping hard-to-reverse impact** over maintaining throughput. Temporarily reject writes or switch to a verified read-only mode, communicate the restriction clearly, and continue safe recovery. *Graceful degradation* includes the right to transparently say **"cannot perform safely yet."**

## 6. Designing Activation, Stop, and Re-enable Mechanisms

Never let a single chart dictate overall product state. A sound signal set combines **real user impact + system saturation + trend**, interpreted by an accountable owner.

| Signal | Suggested Action | Further Checks Needed |
|---|---|---|
| Page p95 rises, Recommendation API times out | Dropping recommendation branch may help browse/order flows | Is core flow isolated, or do other calls still hit the broken dependency? |
| DB connections near limit, backlog rising | Lower concurrency, pause heavy reports | Will this expire tasks or hurt inventory/order checks? |
| Checkout fails while analytics load climbs | Prioritize checkout, stop non-urgent analytics | Are mandatory business events lost, or only marketing events stopped? |
| Duplicate transaction writes start appearing | Isolate harmful write/retry path, business escalation | Need third-party status lookup and reconciliation before reopening |
| Load recovers and errors drop over a window | Consider partial re-enabling | Are backlogs, cold caches, or periodic long-cycle errors still lurking? |

### Entry/Exit Thresholds and Anti-Flapping

For each degradation mode, specify:

1. **Entry criteria:** meaningful SLIs and resource bounds, severity, and confirmation duration.
2. **Minimum hold or observation window:** avoid rapid flapping on noise; never rigidly delay when data is being corrupted.
3. **Exit criteria:** require stable healthy signals, headroom, and verified backlog and correctness.
4. **Stop/rollback threshold:** if degradation itself breaks core flows, halt and pick another option.
5. **Control authority:** when transitions can be automatic vs. requiring IC confirmation or business approval per process.

A policy can use asymmetric thresholds—**degrade fast** and **recover slower** (*hysteresis*)—to prevent oscillation. No default percentage threshold fits every service: derive them from SLOs, representative load, and testing.

## 7. Pseudocode: Enriching a Product Page with Safe Fallback

The following example illustrates **non-essential product recommendations** only; it is not production code. Components `flags`, `bulkhead`, `recommender`, and `metrics` are assumed available.

```python
async def get_product_page(request, catalog, recommender, flags, bulkhead, metrics):
    # Mandatory path: return only when pricing and product data are valid.
    product = await catalog.get_verified_product(request.product_id)

    # Degraded branch: recommendations can be absent while the page stays accurate.
    recommendations = []
    degraded = not flags.evaluate(
        "recommendations.enabled",
        context={"tenant": request.tenant_id},
        default=False,  # Safe only because recommendations are optional.
    )

    if not degraded:
        acquired = await bulkhead.try_acquire(timeout_ms=5)
        if acquired:
            try:
                recommendations = await recommender.find(
                    product.id,
                    timeout_ms=100,  # Illustrative threshold.
                )
            except RecommendationUnavailable:
                degraded = True
            finally:
                bulkhead.release()
        else:
            degraded = True

    if degraded:
        metrics.increment("product_page_degraded", tags={"reason": "recommendation"})

    return {
        "product": product,
        "recommendations": recommendations,
        "recommendations_available": not degraded,
    }
```

Key point: requests only return success when **mandatory product data** is verified; the recommendation branch can be omitted. Real applications must handle timeouts/cancellation, circuit breakers, specific error states, guaranteed slot release on exceptions, and concurrency testing. Above all, never apply `except` and return success for pricing, authorization, or financial transactions.

Do not rely on example code as a substitute for end-to-end deadlines. A flow making multiple synchronous dependency calls should budget time and limit retries; if every hop waits the user's entire timeout, the "fallback" may arrive too late to matter.

## 8. Incident Command Workflow When Activating Degraded Mode

```mermaid
flowchart TD
    A["Detect user impact"] --> B["Identify core flow, bottleneck, and reducible features"]
    B --> C["Choose degradation mode / intended scope"]
    C --> D{"Is degradation path safe for data and permissions?"}
    D -->|Unclear / No| E["Consult specialists; intentionally reject or switch option"]
    E --> C
    D -->|Yes| F["IC locks owner, stop criteria, notice"]
    F --> G["Activate with audit; bound scope when appropriate"]
    G --> H["Measure effectiveness, core flow, downstream load, data, backlog"]
    H --> I{"Has core flow recovered safely?"}
    I -->|Not yet| J["Stop/revert when safe or degrade further"]
    J --> C
    I -->|Yes| K["Monitor stability; record service as degraded"]
    K --> L["Fix root cause, reopen in steps, drain backlog"]
```

### Step 1 — Measure Impact and Set Priorities

The IC confirms affected users, broken journeys, severity per organizational scale, and worsening trend. The *Technical lead* maps dependency paths, saturated resources, and how a secondary feature may be propagating failure. If the cause is uncertain, record it as a **hypothesis** rather than a conclusion.

**Response objectives must be measurable**, e.g.: "Keep valid order confirmation rate within acceptable service bounds and prevent duplicate transactions, even while recommendations stay off." Avoid vague goals like "reduce CPU."

### Step 2 — Choose Mode and Verify Safety

For each measure, ask:

- What exact impact is being cut? Is the secondary feature truly decoupled from the bottleneck?
- Which customer groups and features will degrade? Do UI, API contracts, or support need updates?
- Do data, access rights, billing, fraud checks, and mandatory events stay accurate?
- If moving work to a queue, is there durable storage, age bounds, tracking IDs, and replay?
- Is there a safe backout path, and what are the risks of re-enabling?
- What evidence will prove core functions recovered?

**Pre-planned degradation** is usually far more reliable than patching a new code branch mid-incident. If the OFF path is untested or coupling is unclear, treat it as a risky change—add checks or choose a verified isolation measure.

### Step 3 — Assign Roles, Record, and Execute

The **Incident Commander** coordinates decisions, priorities, review checkpoints, and communications. The **Technical lead/on-call** verifies the mode, deploys changes, monitors metrics, and prepares backout. The **Communications lead** announces user impact and the next update time. Involve business/data/security representatives whenever an action can alter transaction outcomes or legal obligations.

Record **old mode, new mode, related flags/rules, scope, operator, reason, timestamp, expected result, and stop conditions**. Avoid multiple people toggling different rules simultaneously, making impact attribution impossible.

### Step 4 — Verify Both Technical State and User Experience

Measure across three layers:

1. **Config changed:** mode/flag/quota reflects the new value.
2. **Behavior changed:** actual requests bypass the secondary path, concurrency and retries drop, non-urgent work defers as designed.
3. **Users protected:** core journey completion rate, latency, errors, data correctness, and intentional rejection volume are all visible.

Seeing only "Degraded-L1 ON" in config is not enough to declare mitigation succeeded. If 5xx drops because the system silently skips payment confirmation or deletes queued requests, that is **not** recovery.

### Step 5 — Monitor, Hand Off, Restore, and Fix Permanently

Observe over a window matching the failure mode, especially with caches, backlogs, or hourly accumulation bugs. Communicate features that remain off. After the cause is resolved, headroom exists, and residual consequences are handled, **re-enable in controlled stages** instead of all at once. Remove temporary measures when safe and monitor post-restoration results.

## 9. End-to-End Example: Peak Sales Event

**Hypothetical context:** An e-commerce website sees heavy traffic during a promotion. The Recommendation API and loyalty points pipeline slow down. Product API calls Recommendation synchronously; loyalty workers contend with checkout for database connections. Users start timing out on product pages and orders.

Metrics below are **illustrative only**; do not use them as SLO or SEV thresholds for real systems.

| Time | Observation | Decision and Evidence |
|---|---|---|
| 20:01 | Product page p95 rises to 5s; checkout 5xx hits 9%; DB pool near full | IC opens incident, prioritizes product viewing and valid order creation |
| 20:05 | Traces show requests waiting on Recommendation; loyalty workers increasing connections | Identifies two secondary loads to cut/defer; confirms payment outcome does not depend on them |
| 20:08 | Activates Degraded-L1 mode: skips recommendation calls on backend | Reduces secondary requests; renders core product content |
| 20:10 | Temporarily lowers loyalty worker concurrency after confirming source events are durably stored | Protects pool; loyalty backlog grows under control |
| 20:15 | Product p95 drops to 750 ms; checkout 5xx drops to 0.4%; verifies prices, stock, transactions accurate | Confirms core flow recovery; secondary features remain degraded |
| 20:24 | Loyalty backlog grows further but projected within retention limits | Announces delayed loyalty point updates; tracks processing deadline |
| Post-stabilization | Fixes timeouts/retries, separates pools, optimizes workers; load tests, re-enables in stages | Eliminates propagation mechanism and safely exits degraded mode |

### Why Not "Turn Off Loyalty Points Completely"?

If loyalty points are a committed entitlement, delaying immediate display **must not lose customer entitlements**. Deferring *calculation and display* is valid only when source transaction events are durably stored with deduplication keys, replay, and reconciliation. If the loyalty system participates directly in computing order totals or applying pre-checkout discounts, that part is **not something you can arbitrarily defer**.

### What Should Be Communicated to Users?

Example: "Product recommendations are temporarily unavailable. Ordering and checkout continue to operate normally; loyalty point updates may be delayed. We are monitoring and will notify you once full processing completes." Use this message only if you **verified** core flows genuinely work; if checkout still fails, report actual status truthfully.

## 10. Other Contexts and Business Boundaries

| Context | What Can Degrade If Design Allows | What Must Be Protected | Common Mistake |
|---|---|---|---|
| **Ride-hailing app** | Rich maps, secondary ETAs, destination suggestions | Trip confirmation, required safety checks/location, accurate status and fare | Returning wrong fare or pickup while reporting success |
| **Content platform** | Personalization, thumbnails, non-urgent push notifications | Content access rights, streaming/downloading authorized assets | Cache fallback leaking another tenant's content |
| **Analytics SaaS** | Low-priority reports, real-time chart refresh | Committed core queries, data policies, access permissions | Showing stale snapshots as live data |
| **Banking/payments** | Non-essential reports/analytics or UI widgets | Account state, transaction limits, auth, deduplication, reconciliation | Skipping business verification to reduce timeouts |
| **Notification system** | Deferring marketing emails, throttling digest frequency | Security alerts or mandatory contractual notifications with priority | Sharing quotas so marketing delays urgent alerts |
| **Ticketing/inventory** | Recommendations, auxiliary filters, stats updates | Seat locking, oversell prevention, truthful booking results | Allowing bookings when inventory state is unreliable |

**Business accuracy matters more than appearing "still up."** An app returning HTTP 200 to confirm unverified transactions can cause far greater harm than returning an intentional error and letting users check status later.

## 11. Measuring the Effectiveness of Degradation Mode

To tell whether a measure reduces harm, dashboards should separate **intentional degradation** from **unintended errors**. Simply dropping rejected traffic from the denominator can make success rates look better while customers still fail to achieve their goals.

| Metric Group | Question | Example Signals |
|---|---|---|
| **Core flow** | Are users achieving key goals? | Successful order rate, accurate payment outcomes, p95 latency |
| **Degradation scope** | How many users/features are incomplete? | Fallback request count, load-shedding rate, affected tenants/regions |
| **Resources** | Was the bottleneck truly relieved? | Connection pools, in-flight, CPU, queue age, retries, downstream saturation |
| **Correctness** | Is any data/transaction lost, duplicated, or corrupted? | Order reconciliation, unknown payment states, replay duplicates |
| **Work debt** | Can deferred work still complete later? | Backlog depth/age, DLQ, catch-up duration, overdue rate |
| **Recovery** | Is re-enabling safe without load spikes? | Errors during canary re-enable, headroom, backlog drain rate |

Metrics should tag region/API/degraded mode at reasonable cardinality without putting PII into logs or labels. Slicing across cohorts helps spot unfair impact—such as small tenants being heavily throttled while large tenants consume the entire quota.

### Distinguishing Four Milestones

1. **Mode activated:** degradation configuration has been applied.
2. **Impact mitigated:** overall harm has demonstrably dropped, though missing features or queues may remain.
3. **Core service recovered:** primary business flows and data meet acceptance criteria over an appropriate observation window.
4. **Fully restored / permanent fix:** full functionality is safely reopened, backlog is cleared, and root causes plus preventive controls are tracked/verified per process.

Do not use one blanket "resolved" label if internal tooling defines distinctions; in communications, state what is **working**, what is **not yet working**, and remaining risks.

## 12. Sample Runbook for Activating Graceful Degradation

This YAML template is an **illustrative decision log/framework**, not directly executable config. Every threshold and operational path for a real system must be tested and populated for actual infrastructure.

```yaml
incident_id: "INC-EXAMPLE-406"
service: "shopping-platform"
requested_mode: "Degraded-L1"
previous_mode: "Normal"
impact:
  symptoms: "Product p95 rising, checkout 5xx rising"
  critical_journeys:
    - "View products and reliable pricing"
    - "Valid ordering and checkout"
  suspected_cause: "Recommendation timeouts, loyalty workers contending for DB pool"
decision:
  incident_commander: "On-duty IC"
  technical_owner: "On-call Shopping"
  communications_owner: "Communications lead"
  rationale: "Free resources for Product and Checkout"
activation:
  scope: "Production; per evaluated region and tenant"
  changes:
    - "Skip Recommendation calls on backend"
    - "Reduce loyalty worker concurrency"
  prerequisites:
    - "Recommendation-free branch tested"
    - "Loyalty events durably stored"
    - "Queue backlog/age limits monitored"
  previous_values: "Save revision, flags, quotas before changing"
expected_effect:
  - "Reduce waiting requests and DB connections"
  - "Product and Checkout recover per SLIs"
validation:
  - "Measure fallback usage and actual requests to Recommendation"
  - "Verify pricing, inventory, order state, and payments"
  - "Monitor 5xx, p95, DB pool, backlog, and DLQ"
  - "Reconcile loyalty events for zero loss or duplication"
stop_conditions:
  - "Checkout worsens or erroneous transactions appear"
  - "Backlog approaches retention limit"
  - "Load shifts to another component and causes failures"
failure_response: "Halt further changes; assess safe rollback or deeper protection mode"
residual_risk:
  - "No product recommendations"
  - "Loyalty points update slowly"
review: "At checkpoints agreed by IC and shift handoff"
restoration:
  prerequisites:
    - "Root cause contained/verified"
    - "Core flow stable with headroom and bounded backlog"
  approach: "Re-enable features in small scope, ramping step by step"
follow_up:
  - "Fix timeouts/retries, test failure modes"
  - "Improve quotas/bulkheads and backlog alerts"
  - "Update runbook, postmortem, and drills"
```

Real runbooks should point to flag/quota controls, dashboards, authorized operators, rollback procedures, config propagation times, and shift handoff instructions. Never place tokens or secrets inside lesson text or runbooks.

## 13. Communicating While the Service Is Degraded

Effective updates must be **honest about current service levels**, rather than just saying "load reduced." For users, describe affected functionality and actions they can take; internally, include suspected cause, evidence, and monitoring thresholds.

Sample internal update:

> "Ordering and checkout are experiencing high latency due to elevated dependency load. On-call has activated degraded mode: temporarily disabling recommendations and throttling non-urgent loyalty processing. We are verifying order completion rates and reconciling transactions; full recovery is not yet declared. Next update at the Incident Commander's checkpoint."

Once evidence is gathered:

> "Product viewing, ordering, and payment flows have returned to acceptable bounds during the current observation window. Product recommendations remain paused and loyalty points may update more slowly. The team continues monitoring backlog and will announce when these features reopen."

Never offer unfounded ETAs. If degraded conditions affect customer commitments or entitlements, coordinate with business/support teams for accurate messaging per organizational policy.

## 14. Full Restoration After Stabilization

Transitioning from degraded mode back to normal is itself a risky change. Re-enabling Recommendation and loyalty workers simultaneously can re-exhaust resources; draining backlog too aggressively can knock down a recovering database.

Suggested process:

1. **Verify failure mechanism is controlled:** fixed timeouts/retries, separated pools, verified capacity expansion, or architectural adjustments per investigation findings.
2. **Assess remaining consequences:** queue volume, indeterminate transactions, stale caches, delayed notices, periodic recurring errors.
3. **Restore in order:** accelerate backlog drain under safe quotas, reopen low-risk features for a traffic slice, observe, then expand.
4. **Enforce clear stop criteria:** if core flows degrade, resources cross limits, or data anomalies appear, halt ramp-up and return to a verified protection mode.
5. **Confirm final state:** core flows and previously degraded functions meet expectations, deferred tasks are processed/reconciled, users are updated.
6. **Close the improvement loop:** write a blameless postmortem, assign preventive action items with owners, update runbooks, and rehearse mode switching.

A prolonged degraded mode can become **operational debt**: lost features, growing backlogs, or subsequent shifts not knowing why a flag is OFF. Therefore, every measure needs an owner, review checkpoint, and removal criteria.

## 15. Common Mistakes

| Mistake | Why Harmful | Right Practice |
|---|---|---|
| "Graceful degradation means returning HTTP 200 at all costs." | Falsely confirms transactions or hides true impact | Return success only when business outcomes succeed; otherwise respond truthfully |
| "Any secondary service can be turned off." | May bypass security, fraud checks, or mandatory pricing | Classify features with business owners and verify the OFF path |
| "Hiding the UI reduces backend load." | Background calls/jobs still run and contend for resources | Block where load originates; verify via traces/metrics |
| "Just put it in a queue." | Queues can drop, fill, expire TTL, or replay duplicates | Accept only with durable storage; monitor backlog, idempotency, reconciliation |
| "Any cached response beats an error." | Can serve wrong prices, stock, permissions, or stale data | Use only authorized snapshots and label freshness when required |
| "CPU dropped so users recovered." | Checkout can still fail, be blocked, or corrupt data | Measure business outcomes, not just infrastructure |
| "Once green, turn everything back on at once." | Load spike causes recurrence and disrupts pending work | Restore in stages with stop gates and downstream monitoring |
| "Degraded mode is technical—no need to inform anyone." | Users don't know capabilities are missing or slow | IC coordinates communications, notes scope and update checkpoints |

## 16. Scenario Exercises

**Scenario A — Which feature to cut?** Product API is slow because Recommendation holds most waiting requests; meanwhile inventory checks also share database resources. A team member proposes dropping both recommendations and inventory checks to guarantee fast page loads.

*Hint:* You can disable recommendations if a safe fallback exists. Never drop inventory checks if doing so causes invalid order confirmations or overselling; isolate resources, tune load, or temporarily reject transactions when stock cannot be verified.

**Scenario B — Is async deferral valid?** A report export API can take several minutes. On-call wants to return `202 Accepted` and process asynchronously, but the queue lives only in RAM and disappears if workers restart.

*Hint:* Conditions are not met. Returning accepted requires durable intake, tracking IDs and lookup, queue limits, deduplication, and failure policies. Without those, rate-limit or reject cleanly instead of promising work that gets lost.

**Scenario C — Can "pretty" metrics be trusted?** After disabling recommendations, HTTP 5xx drops from 10% to 1%, yet 40% of checkout requests receive "try again later." The product team proposes closing the incident because HTTP errors dropped.

*Hint:* Cannot declare core flow recovery. Measure checkout completion rate, classify rate-limited requests, inspect backlog/in-flight transactions, and communicate actual degradation levels.

**Scenario D — Is reopening safe?** After an hour of stability, 500k non-urgent jobs sit in backlog. On-call plans to start all consumers simultaneously to clear it fast and enable recommendations for 100% of customers.

*Hint:* Likely to cause a load spike on DB and dependencies. Verify capacity, raise concurrency by thresholds, watch queue age/errors, and canary features. Declare full recovery only once pending data/jobs meet commitments and features run stably.

## 17. On-Call Shift Checklist

**Before degrading features**

- [ ] Identify core business flows, secondary features, and non-negotiable security and correctness rules.
- [ ] Measure impact, bottlenecks, affected user groups, and load trends.
- [ ] Verify OFF/fallback/quota/queue branches are tested and create no invalid states.
- [ ] Choose scope, decision-maker, operator, stop thresholds, backout plan, and success signals.
- [ ] Prepare user messaging about disabled/slowed features and an update checkpoint.

**After activation**

- [ ] Verify mode/rules took effect on live requests and jobs.
- [ ] Check core transactions, latency, errors, downstream load, and data correctness.
- [ ] Measure rejected requests, fallback usage, backlog/DLQ, and task age.
- [ ] Log decision, residual impact, owner, and re-evaluation time.
- [ ] After fixing the bug, reopen under control, clear backlog, and update runbook/postmortem/drills.

## Takeaways

**Graceful degradation preserves the business integrity of core flows when sacrificing non-essential experience or capacity.** Measures must be prepared beforehand with safe load-limiting/fallback mechanisms, verified with real evidence, and communicated clearly. Critical flows must stay accurate on pricing, permissions, data, and transaction outcomes; when those guarantees cannot hold, intentional rejection can be safer than false success.

In Incident Command, choose features to degrade by **business impact**, verify no new failures emerge, watch both users and resources, restore step by step, and drain backlog thoroughly. Blameless postmortems and drills should turn degradation modes into well-tested response tools rather than emergency improvisations nobody understands.

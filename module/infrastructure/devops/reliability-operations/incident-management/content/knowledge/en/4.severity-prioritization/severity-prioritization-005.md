# Assessing Affected Users, Customers, Regions, and Services

When an alert fires, saying "checkout has 10% errors" is still not enough for an Incident Commander (IC) to judge severity. You need to know **10% of whom**, on **which journey**, over **what timeframe**, in **which regions**, how many **customers/organizations** are impacted, and which **dependent services** suffered real consequences. An infrastructure service failing does not mean every user of every calling service is affected; conversely, a small global error rate can hide a customer group experiencing complete disruption.

This lesson belongs to the **Severity and Prioritization** chapter in the **DEVOPS_INCIDENT_MANAGEMENT** module, supporting detection, classification, Incident Command coordination, investigation and mitigation, recovery verification, urgent communication, blameless postmortems, and runbook improvement. Its focus is **quantifying and verifying blast radius** from four angles: users, customers/organizations, regions, and services.

> **Principle:** Count **subjects actually experiencing consequences**, tied to **business journeys** and **observable evidence**; clearly separate "confirmed affected", "potentially affected", and "verified unaffected". Never infer user count solely from failed requests or unhealthy pods.

The illustrative `SEV1–SEV4` codes and figures in this lesson serve only to guide assessment methodology—**they are not standard severity thresholds for all organizations**. Official rules must fit your products, contracts, data types, SLOs, and published decision authorities.

## 1. Blast Radius Is Not a Single Number

### 1.1. Four Angles and Their Respective Questions

| Impact Dimension | Common Units | Questions to Answer | Example Measurement Distortion |
|---|---|---|---|
| **Users** | Unique users, sessions, journeys, valid attempts | How many people cannot finish tasks, are delayed, or get wrong outcomes? | 5 retries by one person counted as 5 people |
| **Customers / organizations** | Paid accounts, enterprises, tenants, partners | How many customers are affected, which suffer total outage, are there special obligations? | 1 tenant counted as 1 person even though it has thousands of users |
| **Regions** | User regions, countries, business zones, infra regions | Where is impact concentrated, what % of that region is hit, and can traffic fail over? | Using data center location instead of user location |
| **Services** | Services, APIs, dependent journeys, infra components | Which service failed directly, which actually harms users, and which are merely at risk? | Marking every service on the dependency map as "down" |

An incident can raise error rates across 12 services while disrupting only **one** customer-facing journey; equally, **one** broken database can completely block several core journeys. Therefore, report **all four dimensions**, avoiding using service counts as a proxy for user experience.

### 1.2. Distinguishing "Affected" Sets

| Set | Operational Definition | Example |
|---|---|---|
| **Confirmed affected** | Evidence shows real users/customers/journeys failed, exceeded latency threshold, or got wrong results | 850 unique users had at least one checkout attempt fail due to system errors |
| **Potentially affected** | May suffer harm due to being in the failing region, on a buggy version, or crossing a risky path, not individually verified | 4,000 users on an app version with a faulty feature flag |
| **Verified unaffected** | Appropriate check excludes impact within a clear boundary | Web payment flow in Region B passed synthetics and business metrics are stable |
| **Unknown** | No observability or insufficient coverage to conclude | Offline app sends no telemetry; one region lost logs |

Never treat the **potentially affected** set as **confirmed**; nor report `unknown = 0`. In communications, you can write: "Confirmed 850 users experiencing errors; up to 4,000 users in scope requiring verification." Always document the conditions and method for estimating "up to".

### 1.3. Severity Ties to Consequences, Priority Ties to Action

Affected entity count is a major input to **severity**, yet must combine with **consequence type** (unavailability, latency, data corruption/exposure/loss), **journey criticality**, **duration**, and **recoverability**. One tenant holding essential data being miswritten may warrant very high escalation despite having only a few users.

**Priority** expresses action urgency: a bug currently hitting 0.2% of users that is about to auto-rollout to 100% may require **halting the rollout immediately**, even while current severity still describes the observed scope. The IC should record both decisions and rationales separately.

## 2. Measuring Affected Users: Choosing the Right Denominator

### 2.1. Pick the Unit Based on the Question Answered

Suppose a customer clicks "Pay" three times because the first two timed out and the third succeeded. Different metrics show:

- **Failed requests:** Could be two or more failed requests, depending on internal retries.
- **Failed checkout attempts:** Could be two failed attempts, if each attempt is defined as a separate unit.
- **Users experiencing at least one error:** **One** user.
- **Users unable to complete payment:** Could be **zero**, if they ultimately finished within an acceptable timeframe.
- **Users experiencing delay/inconvenience:** Still **one** user, having had to retry and wait.

Hence it helps to separate at least three metrics:

1. **Affected users:** Count of unique user identifiers experiencing at least one defined consequence in the window.
2. **Blocked users:** Count of users failing to complete the journey within a useful timeframe, per agreed criteria.
3. **Affected journey attempts:** Count of eligible journey attempts experiencing failure, threshold-breaching latency, or wrong outcomes.

In unauthenticated products, sessions, session IDs, or permitted anonymous identifiers may be used, but document limits: one user on multiple devices can be counted multiple times, and multiple users sharing a device can merge. **Never claim unique-person accuracy when measuring only by session.**

### 2.2. Formulas with Clear Conditions

For journey `J`, window `T`, and eligible user population `U(J,T)`:

```text
Affected users =
  COUNT(DISTINCT user_id)
  over users with >= 1 valid consequence event in J, T

Affected user rate (%) =
  100 × unique affected users
      / unique users with an opportunity to perform J in T

Affected attempt rate (%) =
  100 × affected journey attempts
      / total eligible journey attempts in T
```

These two percentages are not interchangeable. One user generating 50 retries contributes **one** to the user numerator yet **many** to the attempt numerator. Likewise, the denominator "opportunity to perform the journey" must be defined practically: usually users who started or were eligible for `J` in the window, not every account ever registered.

**Do not use total MAU, total accounts, or total site-wide requests as the default denominator** for a short-lived journey fault. If an outage blocks users from opening the app before telemetry fires, eligible users may be undercounted; supplement with synthetics, edge logs, or support reports.

### 2.3. Choosing Time Windows and Baselines

A 5-minute rate aids early detection; 30 minutes shows sustained impact; 24-hour stats can blur a short yet severe outage. For each measurement, store:

- Estimated actual start time and the metric's **observation window**.
- Cohort included in denominator, exclusion rules (bots, tests, valid input errors), ingestion lag, and last update time.
- Comparison against **matching baseline** by hour/day/region when the journey has a natural failure rate.
- Missing data status: did the incident itself drop logs or telemetry for the affected group?
- Confidence: direct measurement, sample estimate, or based on user reports.

If 1,000 payment attempts fail, separate **system errors** from valid business declines. Never count valid declines as production errors.

### 2.4. When Users Blocked Early Are Unobservable

A login page failing to load may prevent users from ever generating a `journey_id`. Counting only sessions reaching the API will misreport the impact rate. Combine evidence from **synthetic journeys**, edge/CDN hit counts, saved RUM, app telemetry, customer support, and typical entry-traffic baselines. State an estimated range and unverified portion, e.g.:

> "Confirmed 620 login sessions failing at the edge; estimated additional 150–400 sessions not reaching the API based on baseline traffic. Unique user count undetermined due to missing identity at edge."

Estimated ranges must state method and source; never polish them into fake precision.

## 3. Assessing Affected Customers / Organizations / Tenants

### 3.1. Clarifying the Word "Customer"

In B2C systems, a "customer" may simply be an end user. In B2B/SaaS, **a customer** is usually an organization or **tenant**, spanning from a handful to thousands of users, multiple operating regions, and multiple service agreements. In integration platforms, a "customer" may also be an API partner.

The runbook should define a **stable customer identifier** suited to the business model. Never add user counts and organization counts into a single metric because the units differ.

| Customer Metric | Purpose | Example |
|---|---|---|
| **Affected tenants count** | Organizational scope experiencing consequences | 18/500 tenants had at least one incident-related failed transaction |
| **Affected user rate within tenant** | Detects one customer suffering total outage | 100% of Tenant A's login-eligible users cannot log in |
| **Affected transaction rate within tenant** | Captures impact on high-volume customers | 72% of Tenant B's orders fail, though global rate is only 1.1% |
| **Key customer or special obligations** | Assesses consequences per contracts, business cutoffs, data types | A partner must finish reconciliation before settlement close |
| **Revenue/transaction concentration** | Adds business context where permitted data is available | 3 affected tenants account for a large share of transactions |

A "key customer" label must follow **predefined criteria** per business policy, not the seniority of whoever escalated the alert. Journey criticality and obligations can drive high severity even with a small tenant count, yet the IC still needs evidence.

### 3.2. Two Slices per Tenant

To prevent distortion, record both during triage:

- **Absolute impact:** 120 unique users in Tenant A experienced errors.
- **Relative impact within tenant:** 120/130 eligible users in Tenant A affected, or ~92.3%.

Compare with Tenant B having 300/20,000 users affected (1.5%). Tenant B has more users hitting errors in absolute numbers, whereas Tenant A lost nearly the entire journey. Both cases must be evaluated under the same criteria accounting for obligations and consequences.

### 3.3. Aggregating Tenants Properly

One organization may own several tenants, or one tenant may have multiple environments; customer hierarchy must be defined beforehand. If counting "legal entity customers", roll tenants up to organizations using the mapping valid at incident time. Without a reliable mapping, report honestly as **affected tenants**, rather than calling it unique organizations.

In multi-tenant data, never post customer lists, contract numbers, or sensitive info in public incident channels. Use aggregates or access-controlled reference IDs.

## 4. Assessing Regions: Whose Geography and Which System?

### 4.1. Distinguish at Least Four Kinds of "Region"

| Region Type | Meaning | When to Use |
|---|---|---|
| **User region** | Geography/market where users operate, per permitted data with adequate confidence | Communicating real impact and customer support |
| **Infrastructure region (cloud region/AZ)** | Where compute, databases, or serving networks are failing | Root cause investigation, failover, and containment |
| **Routing / edge region** | CDN/POP/load balancer point receiving requests | Path analysis, not necessarily where users reside |
| **Business / contractual region** | Market group, operating unit, or territory per commitments | Determining enterprise impact and notification obligations |

For example, users in Singapore connect via a Tokyo POP to a database in Sydney. A Sydney cloud-region incident does not mean only Australian users are affected. Conversely, error rates at the Tokyo POP can affect multiple countries. Every chart should state **which region attribute** it uses.

If user location cannot be reliably or lawfully determined, use `unknown_region`. Never infer personal addresses from data unnecessary for triage.

### 4.2. Always Report Both Within-Region Rate and Global Rate

A healthy global metric can mask a region that is nearly completely down. Example:

| User-Serving Region | Eligible Checkout Attempts | System Errors | Within-Region Error Rate |
|---|---:|---:|---:|
| East | 8,000 | 2,400 | 30.0% |
| West | 12,000 | 240 | 2.0% |
| Central | 5,000 | 50 | 1.0% |
| **Total** | **25,000** | **2,690** | **10.76%** |

While the global rate is `2,690 / 25,000 = 10.76%`, the East region alone has **30%** failed attempts. If one tenant accounts for most East traffic, slice further by tenant. Never take a **simple average** of 30%, 2%, and 1% (= 11%) to infer the global rate: always divide total numerator by total denominator under the same definition. Here the simple average happens to look close by coincidence, yet it is mathematically invalid.

On dashboards, display **numerator, denominator, rate, sample size, and update timestamp**. A region with 1/1 error in 5 minutes is 100%, yet far weaker evidence than 2,400/8,000 errors; examine absolute numbers, telemetry, and customer impact too.

### 4.3. Counting Unique Users Across Regions

Users may travel, fail over to backup regions, or log in across multiple devices; one tenant can also operate across multiple regions. **Never sum per-region DISTINCT counts to get a global DISTINCT count.**

In the example above, suppose confirmed affected users by region are 900, 150, and 40 respectively. The sum of slices is `900 + 150 + 40 = 1,090` region-level counts. If checking by ID shows **40 people were counted in exactly two regions** and none in all three, global unique users equal `1,090 - 40 = 1,050`. If three-way overlaps exist, compute the **set union** by ID or use a valid cardinality method—never just subtract overlap counts once.

Similarly, if 35, 12, and 3 tenants are affected across three regions, the sum is 50 region-level counts; if 5 tenants appear in exactly two regions and none in three, unique affected tenants equal **45**, not 50.

**Rule:** Regional numbers help detection and coordination; **global unique counts must be computed directly over identified sets or via estimation with stated margin of error**.

### 4.4. Transitional Regions and Failover Scenarios

During failover, request volume in the origin region can drop to zero and error rates look better simply because traffic shifted away. Verify **whether user tasks actually succeed in the target region**, whether the target has enough capacity, whether data synced accurately, and whether any cohort was stranded by routing.

With CDN caches or queues, backend recovery in a region does not prove users receive accurate content. For cross-border impacts or sensitive data, follow data and contract workflows; never infer specific obligations solely from region codes.

## 5. Assessing Affected Services: From Dependency Graph to Journeys

### 5.1. Distinguishing "Failing Service" from "Impact-Causing Service"

For Incident Command, a service status table should have at least three labels:

- **Directly impaired:** Evidence shows the service fails its own technical or business criteria.
- **Confirmed downstream impact:** Another service/journey shows proven failures or degradation due to dependency.
- **At risk:** Depends on a failing component yet shows no proven impact yet thanks to caching, fallback paths, traffic limits, or mitigations.

For example, a timing-out payment processor may break checkout, while the catalog page still serves from cache unaffected. Do not list the catalog page as "down" just because it shares deep underlying infrastructure.

### 5.2. Mapping Dependencies and Divergence Points

```mermaid
flowchart LR
    U["Shopper"] --> W["Web/Mobile"]
    W --> C["Checkout API"]
    W --> S["Search/Catalog"]
    C --> O["Order Service"]
    C --> P["Payment Orchestrator"]
    C --> I["Inventory Service"]
    P --> G["External Payment Gateway"]
    O --> D["Orders Database"]
    I --> Q["Inventory Database"]
    G -. "Timeouts can propagate back to checkout" .-> C
```

This graph is an illustrative dependency map. From it, investigators verify:

1. **Which edges are active?** Do circuit breakers, caching, fallbacks, or retries alter the path?
2. **Which service is truly failing?** Not just "reachable", are actual requests/tasks failing?
3. **Which journeys traverse the broken path?** Checkout may fail while catalog browsing stays healthy.
4. **Is there data impact?** Do checkout retries create duplicate orders, or do timeouts occur after the payment provider already debited funds?
5. **What traffic and scope traverse that path?** Only canary, specific tenants, or an entire region?

A service with many callers does not necessarily have a huge blast radius if a fallback handles most traffic. Conversely, a small dependency on the **critical path** of login or payment can carry huge consequences.

### 5.3. Estimating Blast Radius Before Telemetry Is Sufficient

Suppose payment orchestrator errors hit 60% of requests to one endpoint, yet only 35% of checkout attempts use that endpoint. **Assuming** traffic distributes relatively evenly and each attempt hits the endpoint at most once, an initial estimate is:

```text
Share of checkout attempts at risk of failure
≈ share of checkouts using dependency × dependency error rate
≈ 35% × 60% = 21%
```

**21% is a conditional estimate, not confirmed impact.** Retries, fallbacks, uneven customer cohorts, excluded requests, and non-fatal secondary failures can make the actual rate differ markedly. Once journey outcomes are available, prefer direct numbers over multiplicative assumptions.

Never add `60% + 35%`; never multiply arbitrary percentages when events are correlated. If a shared dependency serves multiple journeys, deduplicate user/journey sets to avoid double-counting across services.

### 5.4. Evidence-Backed Service Table for the IC

| Component | Technical Observation | Impact State | User Evidence |
|---|---|---|---|
| Payment Orchestrator | Timeouts rising in East region | Directly impaired | 2,400/8,000 checkout attempts failed in region |
| Checkout API | Many requests receive payment dependency errors | Confirmed downstream impact | Checkout journey fails when completing payment |
| Order Service | API healthy, risk of pending orders | At risk; data check needed | Duplicate orders not yet confirmed; backlog reconciling |
| Search Service | Queries and synthetics stable | No impact observed | Users still search successfully |
| Notification Service | Queue lag slightly elevated | Verifying | No evidence notifications delayed past business cutoff |

The "impact state" field updates with evidence: `at risk` may shift to `confirmed impacted` upon finding pending transactions, or to `verified unaffected` after sufficiently reliable checks.

## 6. Integrated Example: Cross-Checking Four Dimensions in One Incident

Suppose a new payment orchestrator release causes checkout errors over 10 minutes. Illustrative data has retries deduplicated at the journey-attempt level; user/tenant counts are computed by ID across regions:

| Metric | Result | Interpretation |
|---|---:|---|
| Eligible checkout attempts | 25,000 | Denominator for attempt rate |
| Checkout attempts failed due to system | 2,690 | **10.76%** of attempts affected |
| Unique users with eligible checkout | 11,000 | Denominator for user rate |
| Unique users hitting at least one error | 1,050 | **~9.55%** of eligible users |
| Tenants with checkout transactions in window | 250 | Active organizational denominator in journey |
| Tenants confirmed with at least one error | 45 | **18%** of active tenants affected |
| Highest regional error rate | 30% in East region | Must not be obscured by global average |
| Directly impaired service | Payment Orchestrator | Dependency timeouts observed |
| Confirmed impacted journey | Checkout | Users cannot complete payment |
| Services facing follow-on risk | Order/Notification | Check pending/duplicate orders and delayed notices |

Note `1,050 / 11,000 × 100% ≈ 9.55%` differs from `2,690 / 25,000 × 100% = 10.76%` because one user can make multiple attempts. Having 45 tenants affected does not prove all users of all 45 tenants failed. Measure within-organization rates for each critical tenant.

Summary for the IC:

> **09:20 ICT — Checkout Error Response Active**
>
> **Confirmed:** 2,690/25,000 checkout attempts failed over 10 minutes (10.76%), affecting 1,050/11,000 unique users with eligible attempts (~9.55%) and 45/250 active tenants (18%). East region has the highest error rate: 2,400/8,000 (30%).
>
> **Services:** Payment Orchestrator directly impaired; checkout impacted; order data and notification states not yet fully verified.
>
> **Observation limits:** Count of users completely blocked after retries not yet confirmed; users losing telemetry before hitting APIs unverified.
>
> **Actions:** IC coordinating rollback, payment team verifying transaction recovery, Order owner reconciling pending/duplicate orders, comms lead updating per runbook.

Severity is assigned per **organizational rules** considering user impact, payment journey, duration, data, and customer obligations; a fixed level cannot be concluded solely from the rates above. Rollback priority may be more urgent than root cause investigation while errors persist.

## 7. Blast-Radius Measurement Triage Workflow

### 7.1. Steps in the Initial Assessment

```mermaid
flowchart TD
    A["Receive alert or user report"] --> B["Identify journey, time window, and evidence"]
    B --> C["Measure failed attempts and unique users"]
    C --> D["Slice by tenant/customer, user region, platform"]
    D --> E["Cross-check service map and verify downstream impact"]
    E --> F["Record confirmed, potential, unknown, and confidence"]
    F --> G["IC sets provisional severity, chooses mitigation action"]
    G --> H["Mitigate, re-observe, and verify recovery"]
    H --> I{"Is scope or consequence still changing?"}
    I -->|"Yes"| B
    I -->|"No"| J["Update comms, preserve timeline, and postmortem"]
```

**Step 1 — Pick the journey:** Replace "Redis error" with "login hanging for users whose sessions load from Redis"; specify impact dimension (unavailable, slow, wrong outcome), start time, and reporter.

**Step 2 — Measure absolutes and rates:** Eligible attempt count, system error count, unique user count, and per-slice rates. Use identical windows or explicitly state differing windows.

**Step 3 — Slice by customer and geography:** See which tenants are totally impacted, which regions deviate sharply from baseline, and which regions lack data.

**Step 4 — Verify dependencies:** Combine traces, metrics, and journey statuses. Separate directly impaired, downstream impacted, at-risk, or verified unaffected services.

**Step 5 — Lock provisional evidence:** IC confirms estimated scope, severity per policy, confidence, and unknowns; assigns update owners and conditions. If signs of data loss or exposure appear, trigger the dedicated branch without waiting for full user counts.

**Step 6 — Mitigate and monitor:** After rollback/traffic cut/failover, re-measure **users actually completing the journey**, not just service health. Verify queues/backlogs, correctness, and residual impact per runbook.

### 7.2. Illustrative SQL Query for Accurate Counting

Suppose a normalized event table has **one row per eligible checkout attempt**, containing journey, user, tenant, user-region IDs, timestamp, and a service-scope failure flag. Illustrative SQL:

```sql
WITH eligible AS (
    SELECT
        journey_id,
        user_id,
        tenant_id,
        user_region,
        system_failure
    FROM checkout_journey_events
    WHERE occurred_at >= :window_start
      AND occurred_at < :window_end
      AND is_eligible = TRUE
)
SELECT
    user_region,
    COUNT(DISTINCT journey_id) AS eligible_attempts,
    COUNT(DISTINCT CASE
        WHEN system_failure = TRUE THEN journey_id
    END) AS failed_attempts,
    COUNT(DISTINCT user_id) AS eligible_users,
    COUNT(DISTINCT CASE
        WHEN system_failure = TRUE THEN user_id
    END) AS affected_users,
    COUNT(DISTINCT CASE
        WHEN system_failure = TRUE THEN tenant_id
    END) AS affected_tenants
FROM eligible
GROUP BY user_region;
```

This is a **data-reading pattern**, not a production-ready query. Before running it, verify the event model: if an attempt emits multiple rows/statuses, normalize to final outcome or flag defined consequences before counting; if `user_id` is `NULL`, `COUNT(DISTINCT ...)` skips those entries; if users change regions, the sum of per-region `affected_users` **does not equal** the global unique count.

To compute global uniques, run an additional `COUNT(DISTINCT user_id)` **without `GROUP BY user_region`**, using the same filters and window. If IDs are unstable or sampled, state the error margin/range instead of claiming exactness.

### 7.3. Structured Incident Record Template

```yaml
incident_id: INC-SCOPE-EXAMPLE
state: investigating
journey: checkout
window: "09:10-09:20 ICT"
scope:
  attempt_based:
    eligible: 25000
    failed_due_to_system: 2690
    failure_percent: 10.76
  user_based:
    eligible_unique: 11000
    confirmed_affected_unique: 1050
    affected_percent: 9.55
    identity_method: "distinct stable user_id across regions"
  customer_based:
    active_tenants: 250
    affected_tenants_unique: 45
  worst_region:
    user_region: "East"
    eligible_attempts: 8000
    failed_attempts: 2400
    failure_percent: 30.0
services:
  directly_impaired: [payment-orchestrator]
  confirmed_downstream: [checkout-api]
  at_risk: [order-service, notification-service]
confidence: medium
unknowns:
  - "Count of users completely blocked after retries"
  - "Scope of users failing to send telemetry"
  - "Pending or duplicate order statuses"
next_action: "Controlled rollback and transaction reconciliation"
next_review: "After verifying checkout success rate"
```

This template only **illustrates fields to distinguish**. In practice, save query/dashboard snapshots, data timestamps, owners, and config version numbers used during classification. Never share raw user/tenant identifiers in broad channels unnecessarily.

## 8. Six Scenarios Where Scope Is Easily Misjudged

### Scenario A — Small Region Completely Down

One region accounts for 1.5% of international traffic. Over 20 minutes, 98% of eligible login sessions in that region fail; globally ~98.5% of sessions still succeed.

**Assessment:** Record that region as **near-total outage**, along with unique users and tenants in the region; do not lower severity because global success is high. If this region serves critical contracts or tasks, evaluate specific consequences. **Recovery verification** must rely on real/synthetic login sessions inside that region, not only global charts.

### Scenario B — One Tenant Affected, Thousands of Users

One large enterprise tenant has 4,500 active users; 4,200 cannot use the app. Remaining tenants are stable. A dashboard reading "1/900 tenants failing" looks tiny.

**Assessment:** Record both 1/900 tenants and **4,200/4,500 users** within the affected tenant; examine functional impact, commitments, and business deadlines. Never equate a small tenant count with low severity.

### Scenario C — Alerts Across Many Services, Experience Unharmed

A cache cluster fails, causing 15 services to alert on rising miss rates. Services fall back to origin data; end-to-end telemetry and synthetic journeys stay within thresholds, with no evidence of wrong data.

**Assessment:** 15 services show infra signals, yet **15 services are not confirmed harming users**. Record database load risk and monitor capacity. Severity reflects observed impact; priority for overload prevention may be high if fallback approaches capacity limits.

### Scenario D — Retries Artificially Inflate Failed Requests

30,000 requests fail over 5 minutes, yet most come from 150 users auto-retrying hundreds of times. About 120 eventually succeed, while 30 fail to finish before timeout/cutoff.

**Assessment:** Report separately **failed requests**, **150 users experiencing errors**, **30 blocked users**, and wait time for the other 120. Never report "30,000 users affected". Check whether the retry storm is cascading errors to other services.

### Scenario E — Telemetry Loss in the Failing Region

After a network outage, measured traffic in Region A drops near zero and its error rate abruptly becomes "0%" because requests no longer reach the backend. User-side synthetics still fail, and support reports loss of access.

**Assessment:** The backend denominator shrank due to **loss of visibility**, not service health. Mark Region A as incompletely quantified impact, estimate via edge data, synthetics, and baseline, assign an owner to restore telemetry, and maintain escalation based on user evidence.

### Scenario F — Failover Succeeded, Users Still Have Pending Orders

Primary database in Region A fails; service switches to Region B in 3 minutes and HTTP 5xx returns to baseline. However, 800 orders accepted before failover remain unconfirmed in status, with some already charged.

**Assessment:** Technical availability largely recovered, yet **business impact persists**. Report user/tenant counts tied to the 800 orders by ID after reconciliation—do not assume 800 distinct users. Verify full recovery only when orders, funds, and statuses are confirmed or covered by approved residual handling.

## 9. Confidence, Error Margins, and Reporting Under Missing Data

### 9.1. Common Sources of Bias

| Bias Source | Manifestation | Mitigation |
|---|---|---|
| **Retries and request fan-out** | One journey creates dozens of requests; impact rate looks inflated | Count by journey ID and user ID; keep request metrics for separate investigation |
| **Changing identifiers** | One user spanning two regions/devices is counted multiple times | Use permitted stable IDs, deduplicate cross-region; state anonymous limits |
| **Missing telemetry** | Failing region loses logs; error rate drops artificially | Check freshness/volume, cross-check edge, synthetics, and support |
| **Sampling and ingestion lag** | One cohort is under-logged; figures update late | Note sampling, measurement time, confidence intervals/estimates when needed |
| **Wrong denominator** | Error rate over all APIs instead of checkout attempts | Define eligible journeys; reasonably exclude test/bot traffic |
| **Customer overlap across tenants/regions** | Summing slices yields wrong organization count | Count unique legal entities/tenants properly; never sum sliced DISTINCTs |
| **Special contracts/cohorts** | Full outage of one partner gets diluted | Report both within-group rate and business significance |
| **Dependencies with fallback** | Assuming all downstream is "down" | Verify user outcomes and actual fallback state |

### 9.2. Attaching Confidence to Conclusions

Illustrative confidence levels:

- **High:** Clear sample definition, direct measurement, consistent independent sources, full slicing, no major observation gaps.
- **Medium:** Some estimation or minor missing samples, yet sufficient basis for provisional decisions.
- **Low / undetermined:** Missing telemetry, large margin of error, lacking IDs, or only unrepresentative reports; requires a verifier and update checkpoint.

Confidence **does not replace severity**. A potentially severe outage with low confidence needs investigation and may warrant conservative provisional classification—never automatic SEV4. Likewise, never present estimated figures as confirmed user counts.

### 9.3. Structured, Verifiable Communication

A concise report should follow the order: **journey → timeframe → users → customers → regions → services → consequences → unknowns → actions → next update**.

Example:

> "From 14:02 to 14:17 ICT, mobile login in the East region was disrupted. Confirmed 1,100 unique users encountered errors out of 4,000 eligible regional users (27.5%), spanning 23 tenants. Other regions show no evidence of impact in current telemetry; log loss rate along one edge path is under verification. Login API is directly impaired; the token-consuming reporting service is at risk but unconfirmed. On-call rolled back; IC will update once synthetics and login success rate stabilize."

This style helps stakeholders understand **who is affected and what evidence supports the conclusion**, rather than reading only a SEV code or a list of broken hosts.

## 10. Verifying Recovery Along Each Dimension

After mitigation, verify using **the exact same journey, slices, and units** used during classification:

| Dimension | Conditions to Check | Evidence |
|---|---|---|
| **Users** | Blocked users can complete the journey; new errors fall back to baseline | End-to-end journey SLI, RUM, synthetics, verification reports |
| **Customers** | Affected tenants operate properly; no cohort remains in total outage | Per-tenant SLI and business confirmation with key cohorts |
| **Regions** | Each affected region recovered and has sufficient observed traffic | User-region SLI, edge health, volume, post-failover checks |
| **Services** | Dependencies and downstreams recovered or operate safely on fallback | Service traces/metrics, circuit breaker, backlog, and data states |
| **Correctness** | No wrong/duplicate transactions; pending data reconciled or under approved remediation | Transaction ID reconciliation, invariant checks |
| **Stability monitoring** | No recurrence within the runbook observation window | Multi-window dashboards, error budget, and timeline |

Recovery of a global dashboard is insufficient to close an incident if **one region, one tenant, or one journey remains heavily impacted**. Nor is a "green" service proof that transactions stayed accurate after retries/failover. If policy allows transferring residual consequences to long-term tasks, specify owners, deadlines, and closure criteria.

## 11. Drills, Postmortems, and Runbook Improvement

### 11.1. Suggested Tabletop Exercise

Give the response team four artifacts: request-level metrics, journey-level metrics, a tenant list, and a dependency map. For the first 10 minutes, provide only aggregate request counts. Then introduce "many users in one region cannot connect", followed finally by evidence that "some pending orders may have been charged".

Participants must:

1. Identify **which denominator is wrong** when using requests as a proxy for users.
2. Separate **confirmed / potential / unknown** and name tests to narrow each set.
3. Compute **global unique counts** when users/tenants span multiple regions.
4. Distinguish **directly impaired services** from **merely at-risk dependencies**.
5. Propose justified severity, harm-prevention action priority, owners, and update cadence.
6. Define evidence proving recovery in the affected region and transaction correctness.

Divergent answers signal where the runbook needs clearer definitions—not individual error.

### 11.2. Questions for a Blameless Postmortem

- Why did dashboards show only global error rate without **within-tenant/region rates**?
- Were stable IDs available to **deduplicate retries and count unique users**, or only requests?
- Did routing/failover cause **loss of visibility** into the failing cohort?
- Did the service dependency map mark **fallbacks** and the user journeys passing through them?
- When the IC stated "1,000 customers affected", was "customer" defined as user, tenant, or account?
- Did the timeline preserve **measurement windows, sources, timestamps, confidence, and decision makers**?
- Did the "recovered" conclusion verify the hardest-hit cohorts and residual transactions?

Turn findings into work with **owners and acceptance criteria**: add journey IDs, expand tenant/region slicing, monitor telemetry freshness, build dashboards merging edge/RUM/business events, annotate dependency graphs with fallbacks, improve reconciliation, and run response drills.

## 12. Pre-Lock Checklist for Scope and Severity

- [ ] Clearly described the **user journey** and consequences: incomplete, slow, corrupt data, or security risk.
- [ ] Stated **time window, denominator, eligibility criteria, measurement source, baseline, and telemetry limits**.
- [ ] Separated **unique users**, **journey attempts**, and **failed requests** in their proper units.
- [ ] Defined "**customer**" as user, account, tenant, organization, or partner; deduplicated counts properly.
- [ ] Sliced by **user region, platform, tenant**, reporting both global and within-group rates.
- [ ] Avoided summing **DISTINCT** counts across regions/tenants to infer global uniques.
- [ ] Distinguished **cloud region, edge region, and user region**, avoiding geographic misinterpretation.
- [ ] Categorized services as **directly impaired, confirmed downstream impacted, at risk, or verified unaffected**.
- [ ] Maintained **confirmed, potentially affected, verified unaffected, unknown** lists and confidence levels.
- [ ] Recorded **consequence-based severity**, **action priority**, IC/owners, and re-evaluation checkpoints.
- [ ] Verified recovery across **the hardest-hit cohorts**, including backlogs and data correctness.
- [ ] Preserved classification rationale in the timeline and postmortem to improve runbooks and monitoring.

**Key takeaway:** Blast radius is **the set of users and business operations truly impacted**, viewed across multiple slices. Counting users accurately, defining customers clearly, separating user geography from deployment regions, and verifying impact along the service graph will help the IC classify accurately, mitigate in time, communicate transparently, and verify recovery with evidence.

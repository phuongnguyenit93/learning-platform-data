# Reconciling Status Across Regions, Customers, and Versions

## Learning Objectives

After this lesson, learners can:

- Explain why **service-wide recovery status** can hide a degraded region, customer segment, or version; distinguish aggregate checks from **multi-dimensional intersection** checks.
- Build a **region × customer cohort/tenant tier × version/feature exposure** matrix paired with business journeys, roles, and verification sources; avoid comparing cohorts with non-equivalent load or traits.
- Define **logical-operation business SLIs**, numerators/denominators, deadlines, effective configuration timestamps, and mature outcome windows; identify risks from traffic mix, retries, missing telemetry, and small samples.
- Compute **weighted rates** and per-group deltas, recognize **Simpson's paradox**, and interpret canary–stable or before–after comparisons accounting for controls, spillover, and confounders.
- Set **impact-scoped recovery gates** covering data correctness/freshness, feature availability, and safety; assess HEALTHY, DEGRADED, UNKNOWN, DISABLED, or RECOVERING without equating HTTP 2xx with user success.
- Reconcile states after rollbacks, traffic shifts, failovers, feature flags, and staged rollouts in **Incident Command**; communicate restored versus unrecovered portions, hand off pending transactions, write blameless postmortems, and improve runbooks/game days.

## 1. Why Compare Across Regions, Customers, and Versions?

An incident in the checkout service is mitigated. The dashboard shows a service-wide completion rate of **99.44%**, clearing an illustrative recovery threshold of **99.0%**. Pods are `Ready`, 5xx counts are low, and CPU is normal. The Incident Commander might be tempted to declare "recovered."

Yet slicing by **region A**, **enterprise customers**, and **version v5.1** reveals only **84.0%** of logical checkouts completed on time. Because this slice makes up a small share of overall traffic, it disappears inside the aggregate dashboard. Region B, standard customers, and stable v5.0 look nearly normal.

In the **Service Recovery** chapter of **DEVOPS_INCIDENT_MANAGEMENT**, the team's job goes beyond turning a graph from red to green. Teams must confirm affected users **actually complete their journeys** per commitments across critical regions, customer tiers, versions, and roles—while protecting data, handling backlogs, and communicating exact recovery scope.

> **Principle:** A high aggregate metric does not prove every segment is healthy. Conversely, one small failing segment does not automatically mean every region is broken. **Recovery status must always be tied to scope, journey, time, and evidence sources.**

### 1.1. Questions That Must Be Answered

1. **Where?** Which region, zone, POP, site, route, or dependency cluster serves the user journey?
2. **Who?** Which tenant/tier, organization, role, or client group is affected? Are low-traffic critical customers impacted?
3. **Which version?** Which app/client version, API version, worker build, database schema, feature flag, or config is **actually effective** for each logical operation?
4. **Doing what?** Checkout, refund, login, invoice generation, search, or status lookup?
5. **What final outcome?** On-time success, late, failed, unknown outcome, stale/wrong data, or wrong permissions?
6. **When?** Pre-incident, during impact, post-mitigation, and after outcomes have matured?
7. **Is measurement trustworthy?** Do denominators, sample sizes, sampling, clock/ingest lag, retries, and cohort assignments preserve consistent semantics?

Not every service requires the exact same dimensions. Choose dimensions tied to **failure mechanisms and impact**, avoiding thousands of meaningless buckets that get marked "zero errors" simply for lacking samples.

## 2. Distinguishing Infrastructure Scope, User Scope, and Data Scope

### 2.1. One Region Involves Multiple Paths

| Dimension | Example | What to Watch |
| --- | --- | --- |
| **Ingress region** | Edge receives checkout in A | Requests may call backends in region B |
| **Execution region** | Order API actually runs in B | Client region headers do not guarantee execution location |
| **Data home region** | Tenant order ledger lives in A | Users routed to B still depend on DB A |
| **Dependency region** | Payment adapter calls provider in a dedicated region | API failover does not relocate payment providers |
| **Read region** | App reads status from nearest replica | Writer is healthy while local replica lags |
| **Recovery region** | Traffic shifted A → B for mitigation | B may saturate; cohort mix and latency shift |

When saying "region A is healthy," specify **which region**: ingress, execution, data home, or dependency. A single user journey can cross multiple regions; record at least **primary and dependency paths** in incident notes.

### 2.2. "Customer" Is More Than an ID

Useful cohorts include:

- **Tenant tier:** enterprise/standard/free or segments with distinct SLOs.
- **Business type:** recurring orders, bulk orders, multi-approval workflows.
- **Role:** buyer, seller, support, finance; one org holds multiple roles.
- **Client / channel:** web, iOS, Android, partner SDK, supported legacy versions.
- **Dependency / provider:** payment method, shipping partner, IdP, webhook integration.
- **Config / exposure:** feature flags, canary assignment, rollout waves.
- **Affected cohort:** defined using **attributes known prior to outcome**, never selecting only users who failed.

Never put raw tenant IDs, user IDs, emails, order IDs, or correlation IDs into Prometheus labels due to **cardinality, privacy, and cost**. Aggregate metrics should use controlled classifications; use access-controlled audits, logs, and traces per policy when investigating specific customers.

### 2.3. "Version" Is a Vector, Not a Single Tag

A single transaction may span:

| Component | Varying Version / Config | Risk |
| --- | --- | --- |
| Browser / app / SDK | v2.3, v2.4 | Older clients use different contracts and cache policies |
| Gateway / edge | Build g7, rule r12 | Headers/routing/auth vary by region |
| API | Stable v5.0, canary v5.1 | Only some cohorts hit new code |
| Async worker | Worker w14 or w15 | Jobs created by v5.0 may be processed by w15 |
| Database / schema | Migration m42 | App rollback does not automatically roll back data |
| Feature flag | Flag ON/OFF, policy revision | Same binary version behaves differently |
| Config / dependency | Retries, timeouts, region targets, pools | Both on v5.1, yet A and B differ in config |

Thus, "a bug in version v5.1" may actually be an **interaction between v5.1 and region A configuration applied to enterprise tenants**. Inferring mechanism requires inspecting **binary versions, effective configs, and dependency paths**, not just release names on dashboards.

### 2.4. At Which Timestamp Should Version Be Recorded?

A **logical checkout** initiated at 09:12 on API v5.1 might finish at 09:15 via worker v5.0 after a rollback, then have its status read by web client v3.4. Labeling the entire transaction with "version running at completion" shifts labels and creates the illusion that the new version stopped failing.

Record separately:

- `entry_version_at_start`: version accepting the initial logical intent.
- `cohort_assignment_at_start`: grouping rule frozen before knowing the outcome.
- `feature_exposure_at_start` and **effective configuration**, where relevant to hypotheses.
- `worker_version_at_processing` and `read_path_version_at_observation`.
- `T_apply` and `T_effective` of changes; in-flight requests may straddle transitions.

In before–after comparisons, explicitly define whether grouping uses **version at initiation** or **version processing the suspected hop**. Never silently change definitions between windows.

## 3. Building a Status Matrix to Avoid Missing Intersections

### 3.1. Multi-Dimensional Matrix Model

```mermaid
flowchart TD
    J[Journey: checkout -> confirm] --> R{Affected regions}
    R --> A[Region A]
    R --> B[Region B]
    A --> T1{Tenant tier}
    B --> T2{Tenant tier}
    T1 --> AE[Enterprise A]
    T1 --> AS[Standard A]
    T2 --> BE[Enterprise B]
    T2 --> BS[Standard B]
    AE --> V1[v5.0 stable / v5.1 canary]
    AS --> V2[v5.0 stable / v5.1 canary]
    BE --> V3[v5.0 stable / v5.1 canary]
    BS --> V4[v5.0 stable / v5.1 canary]
    V1 --> E[Compare business SLI, safety, and sample sizes]
    V2 --> E
    V3 --> E
    V4 --> E
```

Each **cell** is an intersection: e.g., `region=A, tier=enterprise, entry_version=v5.1`. Add role, payment method, or client version if evidence indicates they affect the same journey. The goal is not an exhaustive Cartesian product in every outage, but **covering affected groups, reasonable controls, and high-risk segments**.

### 3.2. Statuses Must Separate Outcomes from Evidence Quality

| Cell Status | Operational Meaning | Required Evidence |
| --- | --- | --- |
| **HEALTHY** | User journey meets gates over mature cohorts safely | Count/denominator, outcomes, stability, hard gates |
| **DEGRADED** | Produces outcomes, yet below threshold or slower than committed | SLI/latency, impact scope |
| **FAILED** | Critical journey cannot complete | Errors, timeouts, business states |
| **RECOVERING** | Metrics improving, yet windows or impact incomplete | Trend, backlog, data safety |
| **DISABLED** | Feature/route intentionally disabled for protection | Effective feature flag/routing and user impact |
| **UNKNOWN / UNVERIFIED** | Small sample, missing data source, or untested path | Coverage, freshness, reason evidence lacks |
| **UNSAFE** | Evidence of permission, data/state, or dangerous side-effect faults | Audits, security/data escalation |

A cell with **zero traffic** must never default to HEALTHY for having zero errors; it needs safe synthetics or **UNVERIFIED** status. A cell with high completion rates yet showing **unauthorized access or duplicate charges** still **fails hard safety gates**.

### 3.3. Operational Control Table Template

| Region | Tenant / Tier | Exposure | Journey | Status | Reason and Next Action |
| --- | --- | --- | --- | --- | --- |
| A | Enterprise | v5.1 + flag X | Checkout confirmation | DEGRADED | Only 84%; inspect status read path |
| A | Enterprise | v5.0 stable | Checkout confirmation | HEALTHY | Meets threshold; watch shared dependencies |
| A | Standard | v5.1 | Checkout confirmation | HEALTHY | Control: same region, different tier |
| B | Enterprise | v5.1 | Checkout confirmation | HEALTHY | Control: same tier/version, different region |
| B | Standard | v5.0 | Checkout confirmation | HEALTHY | Baseline control; does not prove all paths healthy |
| A | Enterprise | Mobile legacy | Invoice download | UNVERIFIED | Insufficient synthetic/real-user samples |

This table is illustrative. **Status is a property of a journey within a scope during a window**, not a permanent label on a tenant or release. Save snapshots with timestamps and reasons whenever results change.

## 4. Logical-Operation SLIs Instead of Aggregate HTTP Rates

### 4.1. Define Success Before Looking at Dashboards

Example checkout journey: a valid logical order confirms at the canonical source and **buyers see CONFIRMED within 2 minutes** of initiation. HTTP `202 Accepted` or broker ACKs are **not enough**.

```text
End-to-end on-time checkout SLI per cell
  = eligible logical checkouts verified CONFIRMED
    and visible on time
    / eligible logical checkouts initiated in cohort,
      mature at least 2 minutes for evaluation

Example cell A / Enterprise / v5.1:
  168 / 200 = 84.0%
```

Numerators and denominators must rely on **logical operation IDs**, never counting each retry as a new order. If outcomes are unclear due to audit/ingest failures, record **UNKNOWN** rather than dropping them from the denominator to boost percentages. If business rules validly reject an order (e.g., "out of stock"), separate **valid business outcomes** from **service failures** per approved SLI rules.

### 4.2. Outcome Maturity Time

With a 2-minute deadline, evaluating the entire **09:35–09:45** started cohort requires waiting until at least **09:47**; if audit ingestion lags up to 2 minutes in a hypothetical system, finalizing may wait until **09:49**. While waiting, track leading signals to catch risks, yet **never treat immature orders as final recovery rates**.

Record:

- `T0`: user journeys begin deviating from baseline.
- `T_detect`: alerts/on-call detect the issue.
- `T_decide / T_apply / T_effective`: decision, execution, and when traffic **actually** sees the change.
- `T_window_end`, `T_mature`, `T_evaluate`: cohort close, past deadline/ingest, evaluation.
- `T_recovered`: IC confirms per agreed criteria.

If a version rolls back at 09:21, operations started earlier may finish after 09:21. Never blame all errors at 09:22 on the new binary just by looking at "current deployment version."

### 4.3. Per-Group SLIs Need Denominators and Confidence

Reports should include at minimum:

| Attribute | Why Needed |
| --- | --- |
| Eligible logical operations set | Avoids mixing retries, synthetics with real users, or wrong record types |
| Cohort frozen at start time | Prevents outcome-biased grouping |
| Numerator, denominator, and UNKNOWN count | Evaluates rates without hiding missingness |
| Source and event time | Clarifies origin and avoids event vs. ingest confusion |
| Deadline and maturity | Prevents premature pass/fail flags |
| Client/API/worker/config exposure | Prevents mislabeling versions |
| Traffic/load and request mix | Enables equivalent comparisons when inferring causes |
| Business/data safety | Prevents overlooking duplicates or permission leaks |
| Measurement quality and sample size | Prevents treating 1/1 or no-data as cohort-wide health |

For low-traffic groups—such as major enterprises running one rare action per hour—1/1 success **does not prove** stability at peak. Use approved synthetics, wider windows, or keep UNVERIFIED with policy-tracked risk; never generate real transactions just to inflate samples.

## 5. The Math of Reconciliation: Aggregate Rates Can Mislead

### 5.1. True Overall Rates Divide Total Numerator by Total Denominator

Suppose **hypothetical data** from a 10-minute window:

| Group | On-Time Successes | Total Operations | Rate |
| --- | ---: | ---: | ---: |
| Region A, affected cohort | 120 | 200 | **60.0%** |
| Region B, remaining cohort | 9,790 | 9,800 | **≈ 99.90%** |
| Overall | **9,910** | **10,000** | **99.10%** |

The aggregate **99.10%** clears a hypothetical **99.0%** threshold even while one user group succeeds only **60%** of the time. The flaw is not in the arithmetic 9,910 / 10,000: it is **mathematically sound aggregation that is insufficient for impact-based recovery decisions**.

Taking the unweighted mean of 60.0% and 99.90% yields ~79.95%, which **is not the service-wide rate** when volumes differ. Reports must show **both the weighted rate** and the status of **critical segments**.

### 5.2. Simpson's Paradox: Same Direction Within Groups, Reversed When Pooled

Another conceptual example, **not real data**:

| Region | Canary Success | Stable Success | Within-Region Comparison |
| --- | ---: | ---: | --- |
| A – harder workload | 81/90 = **90.0%** | 8/10 = **80.0%** | Canary higher |
| B – easier workload | 10/10 = **100.0%** | 85/90 = **94.44%** | Canary higher |
| **Combined regions** | 91/100 = **91.0%** | 93/100 = **93.0%** | Canary lower |

Within **each region**, canary outperforms stable; yet pooled together, canary looks **worse** because 90% of canary traffic ran in harder region A while stable concentrated in easier region B. This is a form of **Simpson's paradox**: pooled conclusions can reverse once group structure is examined.

**Do not conclude from this example that canary actually improves the system.** Small samples, non-random assignment, and differing request mixes also play roles; the arithmetic simply shows why **weights and confounders** matter. Evaluating release impact requires comparable cohorts, aligned timeframes, clear version exposure, controlled shared dependencies, and sufficient samples.

### 5.3. Before–After Deltas, Canary–Stable Deltas, and Difference-in-Differences

Suppose within the same region and tenant tier, canary success falls from 99.4% to 92.0%, while stable shifts from 99.5% to 98.8%:

```text
Canary before -> after: 92.0 - 99.4 = -7.4 percentage points
Stable before -> after: 98.8 - 99.5 = -0.7 percentage points

Difference-in-differences (descriptive)
  = (-7.4) - (-0.7)
  = -6.7 percentage points
```

This is a **difference between two observed shifts**, not a guaranteed causal estimate. Deeper interpretation requires checking assumptions: **parallel trends absent intervention, stable cohorts, no cohort-specific concurrent changes, and zero spillover**. In distributed systems, canary and stable often share DBs, queues, and providers; canary failures sometimes degrade stable too.

### 5.4. Interpret "No Difference" Carefully as Well

Canary and stable degrading equally could stem from:

- A shared dependency failing regardless of code.
- Canary overloading a shared DB, dragging stable down too.
- Rollout leaking into stable due to mislabeled versions or gateway flags.
- Both groups sharing a buggy SDK or new backend worker.
- Metrics losing labels, shifting sampling, or having tiny samples.
- Traffic mix shifts masking real differences.

Equal error rates alone never exonerate a new release. Check **mechanisms, actual exposure scope, and independent sources**.

## 6. A Reusable Reconciliation Method

### Step 1. Confirm User Impact and Non-Skippable Groups

In Incident Command, start with: **"Who cannot complete which journey, and since when?"** Record policy severity, affected logical operations, functional/latency/data impact, and high-risk orgs/regions/roles. Never pick a region just because the team's default dashboard points there.

### Step 2. Trace the Actual Path of a Logical Operation

Map ingress → API → queue/worker → DB/ledger → read model → client, noting region, tenant home, binary version, flag revision, and dependencies. Across regions, check failover behavior and data residency/isolation rules; never reroute customers cross-region without guaranteeing data constraints.

### Step 3. Select Small, Discriminating Grouping Dimensions

At minimum inspect:

- Affected region vs. unaffected region.
- Affected tier/tenant/role vs. comparable control cohort.
- Stable/canary or relevant versions/clients/flag exposures.
- Core journeys/routes; never mix checkout with catalog browsing.

If a cell has few samples yet high risk, **never skip it**; mark UNVERIFIED, run safe synthetics, and assign an owner to verify.

### Step 4. Lock Cohort and SLI Definitions

Define logical operations, started-at cohorts, on-time success, unknowns, and valid exclusions before reading numbers. Reconcile denominators across ingress/audit/ledger if pipelines dropped events. Record config **at actual exposure** plus versions at downstream hops if they differ.

### Step 5. Measure Baseline and Incident Windows

Find sensible baselines matched by hour, weekday, load, and route—without delaying mitigation for a "perfect" baseline. Compare **within-region** (canary vs. stable in A), **within-tier** (enterprise A vs. B), **within-version** (v5.1 in A vs. B), and **within-journey**; never compare A-v5.1 directly against B-v5.0 alone to judge a release.

### Step 6. Evaluate Biases and Competing Hypotheses

Write falsifiable predictions:

- **Bug unique to v5.1:** v5.1 in both A/B or related tiers degrades similarly on the same code path.
- **Region A wide issue:** both stable and canary in A degrade regardless of tier.
- **Enterprise-specific rule:** enterprise across both regions suffers unless policy is A-only.
- **Interaction A × enterprise × v5.1:** specifically this cell degrades while neighboring cells stay healthy.
- **Faulty telemetry:** independent audit/sources show no drop; only dashboard queries skew.

Multiple hypotheses may be true; prioritize checks by **discriminating power, impact, time, and safety**.

### Step 7. Apply Controlled Mitigation and Record Effective Time

The IC may roll back, toggle flags, restrict cohorts, or shift traffic with guardrails—auditing owners, scope, rollback, and guardrails. **Never delay safe mitigation during major user impact just to preserve a clean experiment.** If multiple changes occur together, explicitly note that individual effects cannot be isolated.

### Step 8. Evaluate Every Critical Cell Post-Intervention

Check:

- Outcomes matured past deadlines and ingest lag.
- Success/error/latency per cell and total sample counts.
- No hidden disabled features; data freshness and authorization gates pass.
- Backlogs, retries/DLQs, legacy pending operations, and unknowns.
- Spillover to other regions or shared dependency saturation.
- Stability across representative windows/loads—not just during reduced traffic.

### Step 9. Declare Status Within Verified Scope

If A-enterprise-v5.1 remains unhealthy, never say "full service recovered." Report "checkout stable across most regions; enterprise cohort in region A on v5.1 remains degraded" with verified numbers and update cadence. Once all **critical scope gates** pass, the IC confirms per policy and hands off owned backlog.

```mermaid
flowchart TD
    A[User journey degrades] --> B[Lock region x tenant x version and T0]
    B --> C[Define logical SLI, counts, denominator, cohort]
    C --> D[Compare baseline, canary/stable, affected/unaffected]
    D --> E{Data trustworthy and comparisons equivalent?}
    E -- No --> F[Mark UNVERIFIED, seek independent source]
    F --> D
    E -- Yes --> G[Form falsifiable hypotheses]
    G --> H[IC selects safe mitigation with guardrails]
    H --> I[Measure after T_effective across mature windows]
    I --> J{All critical cell, safety, and data gates pass?}
    J -- Not yet --> K[DEGRADED/RECOVERING, fix remaining cohorts]
    K --> G
    J -- Pass --> L[IC confirms recovered within scope, monitors, hands off]
```

## 7. Reconciling After Failover, Routing, Rollback, and Feature Flags

### 7.1. Failover Does Not Mean Every Region Recovered

When shifting traffic from A to B, monitor concurrently:

| Group | Before | After | Question |
| --- | --- | --- | --- |
| Customers originally in A, now served in B | A degraded | B receiving | Does B have capacity and data access rights for A's customers? |
| Customers originally in B | B healthy | B takes added traffic | Is spillover degrading B under the new load? |
| Tenants whose data lives in A | Read/write in A | Possibly cross-region | What happens to RPO/RTO, residency, consistency, and latency? |
| Legacy clients/sessions | Old A endpoints | DNS cache / sticky sessions may persist | Are some cohorts still pinned to A? |
| Async jobs | Workers in A | Workers in B may process A's jobs | Are versions/schemas/idempotency compatible? |

Never judge solely by `new_requests_success_B` while **A customers fail to reach B due to DNS TTLs or session pinning**. Track the **original affected cohort** and true execution paths. Cross-region shifts must obey permissions, compliance, replication safety, and capacity guardrails.

### 7.2. Canary Rollback: Older Binaries May Face Newer State

Rolling back API v5.1 to v5.0 may restore HTTP while leaving:

- Unreverted or non-safely-revertible database migrations/schemas.
- Queued messages emitted by v5.1 consumed by v5.0 workers.
- v5.1 clients still running on user devices.
- Region A feature flags still enabling newer behavior.
- Caches/sessions holding newer config despite older pod binaries.

Measure **version exposure at every hop** and compatibility rather than assuming "v5.1 is gone" from deployment lists. Never replay payment messages merely to test a rollback.

### 7.3. Feature Flags: Assignment vs. Effective State

A flag may be ON for `enterprise region A` and OFF in B, or cached per user for several minutes. Record:

- Flag name, revision, rule, segment, and exposure percentage.
- Actual flag evaluation inside requests/operations, not just console settings.
- Rule precedence, tenant overrides, session stickiness.
- `T_effective` per region/pod/client where applicable.
- Whether rolling back the flag affects in-flight operations or only new ones.

In reconciliation, distinguish **those actually receiving the change** from **those assigned to the cohort**; slow propagation separates the two. State clearly which lens you use so denominators stay honest.

### 7.4. Backup Regions Can Have Different Telemetry

Prometheus scrape labels, log pipelines, tracing sample rates, OTEL collectors, clock sync, and retention can differ between A and B. Fewer logged errors in one region **does not guarantee** better health if sampling is lower or series are missing. Compare semantically consistent business ledgers/ingress and audits; note non-comparable gaps.

## 8. Illustrative Queries: From Dashboards to Cohort Evidence

**All metrics, labels, tables, and queries below are illustrative.** Real systems must verify names, units, sampling policies, permissions, indexes, and load safety before running, especially during incidents. Never run large full scans or overly broad log queries.

### 8.1. HTTP 5xx by Region, Tier, and Version

```promql
# Assumed labels: region, tenant_tier, api_version.
# This is an HTTP SLI; it DOES NOT replace the checkout business SLI.
sum by (region, tenant_tier, api_version) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, tenant_tier, api_version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

A missing 5xx series can cause **no series** output rather than 0%; inspect denominators and telemetry freshness. `api_version` must reflect **the version actually handling requests**, not the latest regional deployment. `tenant_tier` must be a low-cardinality category without leaking data.

### 8.2. Track Request Counts, Not Only Ratios

```promql
sum by (region, tenant_tier, api_version) (
  increase(http_server_requests_total{
    service="checkout-api",
    route="/checkout"
  }[10m])
)
```

This estimates **HTTP request counts** from counters over the window, not logical checkouts: retries multiply requests per operation. Use business audits or per-operation deduplicated counters for recovery SLIs.

### 8.3. Checking the Gap Between Logical Arrivals and Retry Amplification

```promql
# Assumes each logical checkout increments once at entrypoint.
sum by (region, tenant_tier) (
  rate(checkout_logical_started_total[5m])
)
```

```promql
# Assumes outbound attempts are instrumented by dependency.
sum by (region, tenant_tier, dependency) (
  rate(checkout_dependency_attempts_total[5m])
)
```

When retries spike, total HTTP requests or dependency attempts surge while logical operations stay **flat**. Never mistake rising raw request counts for "more customers" or restored intake capacity.

### 8.4. Started-At Cohort Query from Business Audits

Assume `checkout_journey_audit` holds **one row per logical checkout**, with start-time attributes validated/frozen and verified audit outcomes:

```sql
-- PostgreSQL-like; parameters must be bound.
-- :window_start, :window_end, :as_of_time, :allowed_scope
-- Assumes fixed 2-minute deadline and 2-minute ingest safety margin.
SELECT
    entry_region,
    tenant_tier_at_start,
    api_version_at_start,
    COUNT(*) AS eligible_logical_checkouts,
    COUNT(*) FILTER (
      WHERE business_outcome = 'VERIFIED_ON_TIME_SUCCESS'
    ) AS verified_on_time,
    COUNT(*) FILTER (
      WHERE business_outcome = 'UNKNOWN'
    ) AS unknown_outcomes
FROM checkout_journey_audit
WHERE approved_scope = :allowed_scope
  AND is_eligible = TRUE
  AND started_at >= :window_start
  AND started_at < :window_end
  AND started_at <= :as_of_time
                    - INTERVAL '2 minutes'
                    - INTERVAL '2 minutes'
GROUP BY entry_region, tenant_tier_at_start, api_version_at_start
ORDER BY entry_region, tenant_tier_at_start, api_version_at_start;
```

Strict assumptions of this hypothetical schema:

- `business_outcome` is **deadline-evaluated audit status**, not current order state updated after deadline.
- `VERIFIED_ON_TIME_SUCCESS` and `UNKNOWN` are **mutually exclusive**; known late/failed stays out of the numerator.
- `entry_region` is assigned at intent initiation and **does not automatically equal** execution region; add actual execution fields if verifying failover.
- `api_version_at_start` does not prove workers/read paths ran the same version; audit multi-hop versions separately.
- `approved_scope` is authorization-checked, never trusted raw from clients.
- Audit denominators must be independent and complete; dropped ingress records undercount "eligible."
- Queries may need pre-computed materialized aggregates to avoid overloading DBs.

Subtracting an extra 2 minutes for ingestion is an **illustrative time buffer**. Real systems require **high watermark / audit completeness** evidence rather than assuming fixed buffers handle all delayed records.

### 8.5. Single Verification Table Instead of Dozens of Charts

A reproducible result record should include:

```text
incident / user_journey / source / time_window:
region_at_entry, execution_region, data_home_region:
tenant_tier, role_class, client_version, assignment:
api_version_at_start, worker_version, feature_flag_revision:
T_apply / T_effective / outcome_deadline / audit_mature_at:
eligible_count / verified_on_time / known_not_on_time / unknown:
SLI rate or logical bounds when UNKNOWN exists:
business data correctness, freshness, authorized accessibility:
shared dependencies, queue/backlog, retry, DLQ:
quality: sampler/coverage/clock/ingest lag:
state: HEALTHY/DEGRADED/UNKNOWN/RECOVERING/UNSAFE:
owner, evidence link, decision, next review:
```

You do not need per-user granularity in a shared dashboard. Capture enough to **reconcile the right questions**, restrict log/trace access properly, and keep metric cardinality low.

## 9. Hypothetical Case Study: A Small Intersection Masked by Service-Wide Rates

> **All release names, timestamps, configs, sample sizes, thresholds, and decisions in this case are hypothetical for training.** Do not treat them as production SLOs, canary policies, or ready-made configuration recommendations.

### 9.1. Journey and Recovery Bounds

A checkout system serves two regions **A and B**, two customer tiers **Enterprise and Standard**, and two API releases **v5.0 stable and v5.1 canary**. Version tags alone reveal nothing about client or worker versions without separate audits.

Measured journey: an eligible **logical checkout** records canonical `CONFIRMED` and **becomes visible to the user within 2 minutes**. Data conditions:

- Zero duplicate payments/charges or lost orders.
- Zero cross-tenant state exposure or broken read permissions.
- Read-model freshness complies with the 2-minute confirmation contract.
- Legacy pending/unknowns reconciled or handled under policy.
- Example recovery gates: **each critical cell ≥ 99.0% across two consecutive mature 10-minute started-at cohorts**, trustworthy telemetry, policy-compliant sample sizes, and passing safety gates.

These deadlines, thresholds, and sample sizes are **training examples**. Real organizations define which cohorts are critical, what sample sizes suffice, and whether incidents may close with residual operations.

### 9.2. Architecture Capable of Three-Way Interaction

```mermaid
flowchart LR
    U[Buyer: A/B, Enterprise/Standard] --> G[Region-aware Gateway]
    G --> C[Checkout API v5.0 / v5.1]
    C --> W[(Canonical Order Writer)]
    W --> Q[[Order Events]]
    Q --> K[Order Worker]
    K --> W
    W --> R[(Region-specific Read Model)]
    R --> S[Order Status API]
    S --> U
    F[Feature flag rule by region/tier/version] -.-> C
    F -.-> S
```

A new rule `status_read_path_v2` targets **region A + Enterprise tenants + v5.1**. Due to a hypothetical configuration mismatch, the status read path for this intersection queries a read model lagging behind post-checkout revisions. Orders still write safely to the canonical writer, yet many users do not see `CONFIRMED` within 2 minutes. This is a **freshness / user-visibility failure**, not automatically a payment error.

Neighboring groups take different read paths:

- **A + Enterprise + v5.0:** stable binary does not activate the new path.
- **A + Standard + v5.1:** rule excludes Standard.
- **B + Enterprise + v5.1:** runs v5.1, yet region B's config uses a sufficiently fresh read model.

This is a **region × tier × version/config** three-way interaction—neither "all customers in A fail" nor "all of v5.1 fails."

### 9.3. Timeline Tied to True Effective Time and Impact

| Hypothetical UTC Time | Event | Valid Conclusion |
| --- | --- | --- |
| 08:40–08:50 | All cohorts stable near baseline | Comparison window |
| 09:02 | Rule v5.1 for Enterprise in A takes effect | Candidate change, not automatic proof |
| 09:04 | User-visible checkout completion degrades at intersection | **T0 user impact** |
| 09:07 | SLI variance alert and support tickets arrive, though aggregate stays above illustrative recovery gate | T_detect; after T0 |
| 09:10 | IC opens bridge, assigns region/tier/version and read-path checks | Coordination |
| 09:10–09:20 | Incident window per cell | Cannot finalize before maturity |
| 09:14 | Compares A Enterprise v5.1 against three neighboring cohorts; inspects config versions | Interaction hypothesis prioritized |
| 09:18 | IC approves routing affected cell's read path back to verified route with capacity guardrails | Mitigation decision |
| 09:21 | Flag evaluation confirms new route effective for new operations | T_effective |
| 09:25–09:35 | Verify cohort 1 | Wait 2-min deadline + ingest |
| 09:35–09:45 | Verify cohort 2 | Do not close at 09:45 |
| 09:49 | Both cohorts mature, audits ingested; safety, queues, and capacity verified | Grounds to consider recovery |
| 09:52 | IC confirms recovered within scope per hypothetical policy | T_recovered |
| After 09:52 | Monitor older flows, review config/read model | Monitoring and postmortem |

At 09:14, **full results for the window ending at 09:20 do not exist yet**. The team uses pre-09:14 mature signals, traces, and flag evaluations to prioritize hypotheses; the full 09:10–09:20 table is finalized only **after 09:24** with the hypothetical ingest margin. Never insert retrospective full-window tables into a timeline at moments when the team could not yet know them.

### 9.4. Hypothetical Data Across Eight Intersections

The table below assumes relatively steady volume per cell across all three windows, sufficient samples per **case policy**, and all cohorts past the 2-minute deadline and reconciled. **Each cell shows confirmed-and-visible-on-time / eligible logical checkouts**—not HTTP requests. Numbers are intentionally chosen so one poor cell hides inside the overall sum.

| Region | Tier | API at Start | n/window | Incident 09:10–09:20 | Verify 1 09:25–09:35 | Verify 2 09:35–09:45 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| **A** | **Enterprise** | **v5.1** | **200** | **168/200 = 84.0%** | **198/200 = 99.0%** | **199/200 = 99.5%** |
| A | Enterprise | v5.0 | 300 | 298/300 = 99.33% | 298/300 = 99.33% | 299/300 = 99.67% |
| A | Standard | v5.1 | 800 | 797/800 = 99.63% | 797/800 = 99.63% | 798/800 = 99.75% |
| A | Standard | v5.0 | 1,700 | 1,695/1,700 = 99.71% | 1,696/1,700 = 99.76% | 1,696/1,700 = 99.76% |
| B | Enterprise | v5.1 | 500 | 498/500 = 99.60% | 498/500 = 99.60% | 498/500 = 99.60% |
| B | Enterprise | v5.0 | 500 | 498/500 = 99.60% | 499/500 = 99.80% | 498/500 = 99.60% |
| B | Standard | v5.1 | 2,000 | 1,996/2,000 = 99.80% | 1,996/2,000 = 99.80% | 1,997/2,000 = 99.85% |
| B | Standard | v5.0 | 4,000 | 3,994/4,000 = 99.85% | 3,994/4,000 = 99.85% | 3,995/4,000 = 99.88% |
| **Total** | — | — | **10,000** | **9,944/10,000 = 99.44%** | **9,976/10,000 = 99.76%** | **9,980/10,000 = 99.80%** |

**Interpreting the figures:**

1. **Incident total 99.44%** still clears the hypothetical 99.0% aggregate gate, yet **A–Enterprise–v5.1 is 84.0%**; full service recovery cannot be declared.
2. Within **region A + Enterprise**, stable v5.0 hits 99.33% while v5.1 sits at 84.0%; this points toward exposure/version without proving a binary bug alone.
3. Within **region A + v5.1**, Standard hits 99.63%; Enterprise experiences a stark difference.
4. Within **Enterprise + v5.1**, region B hits 99.60%; regional factors or regional config matter.
5. Verify 1 and Verify 2 show **all eight cells passing ≥ 99.0%** on the hypothetical data, with the largest jump in the previously failing cell.
6. Results **support** the three-way rule/read-path interaction hypothesis, without proving every concurrent change was harmless or all legacy data is resolved.

Double-check the totals transparently:

```text
Incident successes:
  168 + 298 + 797 + 1695 + 498 + 498 + 1996 + 3994
= 9,944 out of 10,000 = 99.44%

Verify 1 successes:
  198 + 298 + 797 + 1696 + 498 + 499 + 1996 + 3994
= 9,976 out of 10,000 = 99.76%

Verify 2 successes:
  199 + 299 + 798 + 1696 + 498 + 498 + 1997 + 3995
= 9,980 out of 10,000 = 99.80%
```

**Never** cite the aggregate +0.32 percentage point gain from incident to Verify 1 instead of the **+15.0 percentage point** recovery in A–Enterprise–v5.1. Segmentation shows **who** recovered, while the aggregate gives only the weighted traffic picture.

**Incident detection thresholds** and **recovery confirmation thresholds** need not match: an alert can trigger on baseline drift, rate of drop, or critical segment SLIs, whereas recovery requires multiple mature windows and hard gates. Never claim the 09:07 alert was a false positive just because the aggregate exceeded 99.0%.

### 9.5. Passing SLIs Are Not Enough: Remaining Gates to Check

At 09:49, the IC and SMEs verify:

- **Correctness:** canonical order ledger matches payment outcomes; zero new duplicate charges or misstated orders.
- **Freshness:** A–Enterprise–v5.1 read path reflects source revisions within budget—not just 200 or replica "connected."
- **Accessibility:** authorized buyers view their own orders while unauthorized actors stay blocked; web/clients and existing sessions checked appropriately.
- **Capacity / Spillover:** returning the read path to the prior route does not overload other sources/regions under normal load.
- **Backlog:** pre-`T_effective` orders, pending/unknown/late outcomes, and DLQs are triaged, reconciled, or handed off with owners.
- **Telemetry:** no sampling shifts, missing denominators, or collector drops artificially inflating 99%.
- **Multi-hop versions:** flag and read route took effect for new/in-flight requests per contract—not merely toggled in a console.

The hypothetical case declares recovered only after these policy conditions pass. One duplicate payment or cross-tenant leak **fails the hard safety gate**, even with all eight cells above 99%.

### 9.6. Do Any Cohorts Still Need Monitoring Post-Recovery?

Suppose **12 logical orders** initiated during the incident finished late and **3 operations** had display discrepancies needing support reconciliation. These belong to the **pre-mitigation cohort** and must not be added to the 10,000 operations in Verify 1/2.

If policy permits recovery with owned residual work, the team logs the list, risk level, reconciliation schedule, and support path. If policy demands **zero unknowns** prior to recovery, the IC defers confirmation. **Never alter SLIs or mark unknowns as successes** just to hit a deadline.

### 9.7. Communicating Accurately to Affected Groups

**09:13 — Investigating:**

> Some checkouts in region A are not displaying timely confirmation statuses, concentrated among enterprise customers on a newly deployed release path. The system continues accepting many requests successfully, though service-wide metrics do not fully reflect this segment's impact. The Incident Commander is coordinating checks on versions, regional configurations, and data read paths.

**09:24 — Mitigated, recovery not yet confirmed:**

> The team has routed the affected group's status read path back to a safely verified route. Status visibility indicators are improving; we are continuing to reconcile order outcomes, access permissions, and other segments before confirming recovery. Transactions initiated prior to this change remain tracked separately.

**09:52 — Confirmed per hypothetical policy:**

> Checkout journeys within the affected scope have met completion and timely confirmation display criteria across full observation windows. Data and access checks within approved scope detected no new errors; remaining backlog has been resolved or handed off responsibly. We continue post-recovery monitoring and will update if signs of recurrence appear.

Never expose tenant IDs, order IDs, financial details, or sensitive configs in public updates. While evidence is incomplete, say **"recovering"** rather than **"everything is back to normal."**

## 10. Specific Biases Common in Three-Way Comparisons

### 10.1. Aggregating Along One Dimension Hides Interactions

Comparing only A vs. B dilutes A's Enterprise v5.1 effect under thousands of Standard stable requests. Comparing only v5.1 vs. v5.0 globally lets v5.1 in B make the release look fine. Comparing only Enterprise vs. Standard lets Enterprise in B mask Enterprise in A. **The technically meaningful intersection** is the unit that must be checked.

### 10.2. Labeling Historical Transactions with Current Versions

During rollouts/rollbacks, one operation crosses multiple builds. If dashboards join business events with **current pod versions**, pre-rollback failures get misattributed to the stable post-rollback group. Capture version/config snapshots at entrypoints and log processing hops separately alongside event time.

### 10.3. Selective Missing Data

If collectors drop traces specifically in A–Enterprise–v5.1 due to long timeouts, dashboards retain only fast healthy requests—artificially raising SLIs. Measure coverage/drops/ingest lag and an independent business audit source.

### 10.4. Cohort Drift from Routing or Session Stickiness

An Enterprise user failing over to B may still carry a "region A" signup tag. Comparing A/B fails unless **original region** and **execution region** are both tracked. Similarly, a 10% canary slider in the console does not equal 10% of actual operations if stickiness or caches intervene.

### 10.5. Traffic Mix Shifts Creating False "Health"

If 90% of region A customers are load-shed leaving light requests in B, aggregate rates look better even though A users **cannot even start journeys**. Measure rejected intents, offered logical load, entrypoint availability, and unserved users.

### 10.6. Tiny Groups Producing Extreme Rates

A group with 1/1 success looks like 100%, yet proves nothing under representative load. Report counts, approved confidence intervals if applicable, synthetic coverage, and UNVERIFIED status. **Never equate "0 recorded errors" with "sufficient proof of zero errors."**

### 10.7. Shared Dependencies Causing Spillover

Canary in A can overload a shared DB, slowing stable too. Scaling canary down helps both, so never conclude stable is a completely independent control or exonerate canary. Track shared dependencies alongside attempts/logical operation, pool wait, and queue age.

### 10.8. Version/Tenant Semantic Drift in Async Flows

Workers process orders minutes after the API. Tenant tiers may change, session roles refresh, or clients differ. Use **logical intent** snapshots for impact attribution, adding processing attributes to diagnose mechanisms. Never infer initiating actor rights from a context-free worker log `role`.

### 10.9. Unaligned Clocks and Windows

Region A UTC drift and slow region B log ingestion can invert timelines if plotted together without normalizing event/ingest time. With a 2-minute deadline, wait for both regions' windows to mature rather than comparing mature A against pending B.

### 10.10. Clean Technical Metrics with Unsafe Data or Roles

A canary fixing latency while leaking another tenant's orders cannot be marked recovered. Never substitute admin-token tests for properly scoped buyer or seller positive/negative tests.

## 11. Incident Command: Coordinating Investigation, Decisions, and Communications

| Role | Responsibility |
| --- | --- |
| **Incident Commander (IC)** | Locks impact/severity, affected scopes, recovery gates, mitigation decisions, and recovery status |
| **Business / Functional owner** | Defines critical journeys, customer cohorts, and true success criteria |
| **Investigator / SRE** | Builds matrices and controls, analyzes rates/denominators, inspects version exposure and traffic mix |
| **Regional / Infrastructure SME** | Explains ingress/execution/data regions, failover, capacity, and routing |
| **Release / Feature SME** | Confirms true binary/config/flag revisions, rollback/propagation, client/session compatibility |
| **Data / Payment / Security SME** | Reconciles state, replication, idempotency, tenant isolation, and authorized access |
| **Remediation lead** | Executes authorized changes with guardrails, effective times, and rollback |
| **Communications lead** | Reports status by affected cohort, limits, and next steps |
| **Scribe / Timeline owner** | Maintains cohort matrix, actions, evidence sources, uncertainties, and residual owners |

In small teams, one person covers multiple roles, yet **evidence sources, decision-makers, and safety owners** must remain clear. Never force teams to wait for every comparison when severity is high; the IC may apply controlled rollback or throttling first and note causal attribution limits.

### 11.1. Five Questions to Ask Immediately on an Incident Bridge

1. The aggregate is green—**which subgroup is still red** when sliced by region/tier/version?
2. Do compared cohorts share equivalent **journeys, deadlines, request mixes, exposures, and data**?
3. Have we observed **versions/flags actually effective** on live operations, or only deployment completion?
4. Are low-sample, zero-traffic, or missing-telemetry cohorts marked **UNVERIFIED**, or plotted as 100%?
5. Before declaring recovered, do we have **hard safety/data gates**, residual owners, and two mature windows?

### 11.2. Prioritize Recovery Over Optimizing Charts

Keeping a "stable" group as a control can leave users failing longer. **Never delay emergency mitigation** just to preserve an A/B test. When intervening across multiple regions at once is safest, log each change, scope, and effective time without claiming isolated attribution.

Teams must still verify post-intervention outcomes per user journey and critical cohort. Turning off a feature entirely in A might drop route error rates, yet it **does not** mean the feature in A recovered.

## 12. Reusable "Region × Tenant × Version" Runbook Template

This YAML is **training material**, not a production config or universal policy:

```yaml
service: checkout-platform
purpose: TRAINING_ONLY
journey: "Logical checkout -> visible CONFIRMED"
scope:
  regions: ["A", "B"]
  tenant_tiers: ["enterprise", "standard"]
  api_versions: ["v5.0", "v5.1"]
  other_dimensions_if_relevant: ["client", "role", "feature_flag"]
cohort_contract:
  unit: logical_checkout
  assignment: "frozen at intent start"
  region_field: "entry region, plus actual execution region"
  version_field: "entry API version, plus worker/read path version"
  exclude: "only policy-approved non-eligible operations"
measurement:
  success: "correctly CONFIRMED and visible to authorized buyer"
  deadline: "2 minutes"
  denominator: "eligible started-at operations already mature"
  unknown: "separate, not silently removed"
  evidence:
    - business_ledger
    - user_visible_status_audit
    - ingress_and_exposure_logs
    - read_model_watermark
  data_quality: "coverage, event time, ingest lag, stable labels"
gates:
  each_critical_cell:
    min_on_time: "99.0%"
    mature_windows: "2 consecutive 10-minute cohorts"
    sample_requirements: "service-specific approved rule"
  safety:
    - "no new duplicate charge or incorrect order state"
    - "authorized user sees own order only"
    - "unknown payment outcomes safely reconciled"
  stability:
    - "no spillover to other cohorts or dependencies"
    - "healthy under representative offered load"
  residual:
    - "old pending, retries and DLQ reconciled or owned by policy"
    - "no false recovered from disabled features or no data"
actions:
  approver: "Incident Commander under local policy"
  change_log: "who, what, where, when effective, rollback"
  if_failed: "DEGRADED / RECOVERING / UNVERIFIED with owner"
  if_passed: "recovered in explicitly verified scope"
  after_recovery: "enhanced monitoring and postmortem"
```

Values like 99.0%, two 10-minute windows, version tags, and paths are **illustrative only**. Real systems may have cohort-specific SLOs/latencies, low-sample limits, and non-negotiable regulatory rules. Good runbooks specify **owners and evidence sources**, not just rollback commands.

## 13. Blameless Postmortems: Capture Both Aggregate and Exceptions

A postmortem stating only "service returned to 99% after rollback" omits **who** kept failing and why detection lagged. Document the data available at decision time, metrics inspected, regional/tenant configs, and investigative limits.

### 13.1. Postmortem Record Template

```text
Incident / severity / user journey:
T0 per cohort, T_detect, T_mitigate, T_recovered:
Affected/unaffected regions, tenant tiers, versions:
Ingress/execution/data-home regions and shared dependencies:
Binary version, feature/config rules and T_effective:
Logical operation SLI, numerator, denominator, maturity:
Combined rate and per-cell rate; sample sizes, unknown:
Baseline, controls, traffic mix, possible Simpson effect:
Data correctness/freshness, role/tenant safety gates:
Rollout/rollback/failover actions, owner and guardrails:
Backlog, unknown outcomes and residual follow-up:
Evidence supporting and weakening hypotheses:
Communication snapshots and limitations:
Action items, owners, validation and game day:
```

Never write "on-call misread numbers and closed early" as the sole conclusion. Specify **default dashboards showed only aggregates**, release labels omitted flag/region tiers, and incident templates lacked critical-cell gates. Those drive **observability and process fixes** rather than individual blame.

### 13.2. Verifiable Improvement Actions

| Observed Gap | Improvement | Verification Check |
| --- | --- | --- |
| Aggregate hides small customer cohort | Region×tier×version SLI dashboard with counts/denominators; alert critical cells | Game day breaks a small cell while aggregate stays green |
| Actual request version unknown | Instrument actual API/worker/read-path versions and flag evaluations | Canary+rollback drill verifying per-hop labels |
| Comparing unmatched request mixes | Cohort assignment and workload/region dependency notes in runbooks | Simpson's paradox drill with unbalanced samples |
| API 202 green while read model stale | User-visible confirmation SLI, CDC watermarks, and ledger | Pause read model in one region; verify cohort alert |
| Failover spills load onto B | Regional headroom, traffic-shift guardrails, capacity plans | Staging failover test with representative load |
| Tenant tier mutates mid-operation | Frozen-at-start dimensions in business audits | Integration test changing tier while job is pending |
| Collector drops during errors | No-data/coverage/ingest lag alerts + independent audit source | Collector-loss drill confirming cohort impact remains visible |
| Disabled feature fakes low 5xx | Feature availability + rejected-intent SLI dashboards | Game day disabling feature and measuring impact |
| Unowned post-rollback backlog | Logical-operation residual reconciliation checklist | Late/unknown jobs and DLQ drill without blind replays |

### 13.3. Three-Dimensional Game Day

A safe drill in sandbox or an authorized environment:

1. Configure two regions, two tenant tiers, and two API releases with **intentionally skewed traffic weights**.
2. Keep global HTTP success high while making **A–Enterprise–v5.1** return stale order statuses after 202.
3. Give the team only the aggregate dashboard initially; challenge them to uncover the masked cohort.
4. Require recording baselines, counts/denominators, business SLI sources, and per-cohort T0.
5. Include same-region stable and region B same-tier canary cohorts to practice falsification.
6. Keep one client session pinned to an old flag post-change to check actual exposure.
7. Execute scoped mitigation per runbook with data correctness, capacity, and rollback guardrails.
8. Require waiting for two mature outcome windows and reconciling old pending items before declaring recovery.
9. Include one low-traffic cell and one collector no-data event to practice UNVERIFIED status.
10. Draft stakeholder updates stating exact scope, results, and uncertainties; assign action item owners.

**Never** inject unauthorized production faults, execute real payments, route across regions violating data policies, or replay events lacking idempotency just to gather metrics.

## 14. On-Call Checklist Before Confirming Multi-Region / Multi-Cohort Recovery

- [ ] Defined journeys and **business outcomes**, not just HTTP 2xx or readiness.
- [ ] Segmented by **region/tier/version** aligned with hypotheses and impact.
- [ ] Distinguished ingress region, execution region, data home, and dependency regions.
- [ ] Recorded **actual version/feature exposure**, not merely latest release.
- [ ] Cohorts assigned by **pre-outcome attributes** snapshotted at initiation.
- [ ] Numerators/denominators use logical operations without counting retries as new customers.
- [ ] Captured sample sizes, unknowns, telemetry quality, and event/ingest timestamps.
- [ ] Used equivalent baselines/controls or documented limits when unavailable.
- [ ] Compared within-region, within-tier, within-version, and critical intersections.
- [ ] Aggregate rates are **weighted** and never mask sub-threshold cells.
- [ ] Zero-traffic or missing-data groups marked **UNVERIFIED**, not healthy.
- [ ] Checked for Simpson's paradox, traffic mix shifts, cohort drift, and shared-dependency spillover.
- [ ] Every change has an owner, scope, `T_apply`, `T_effective`, guardrails, and rollback.
- [ ] No success declared from cohorts short of deadlines/ingest lag.
- [ ] Verified legacy versions/flags/sessions, older worker jobs, and post-rollback compatibility.
- [ ] Zero duplicate payments/orders, permission bugs, out-of-budget staleness, or unsafe side effects.
- [ ] Checked load shedding, traffic shifts, and backup region headroom.
- [ ] Both new journeys and legacy pending/backlog/DLQ/unknowns have evidence or policy-compliant owners.
- [ ] Critical cells passed recovery gates across approved stability windows.
- [ ] IC confirmed status and communicated **verified recovered scope versus remaining impacted cohorts**.
- [ ] Scheduled post-recovery monitoring, reopen triggers, and blameless postmortem.

## 15. Self-Check Exercises and Suggested Answers

**Exercise 1 – Healthy total, red cohort.** Region A has 120/200 successful operations; region B has 9,790/9,800. What is the service-wide rate, and can recovery be declared from the total alone?

**Hint:** Total = (120 + 9,790) / (200 + 9,800) = **99.10%**. You cannot declare full-scope recovery while region A sits at 60.0%, unless policy approves a narrower declared scope with clear restrictions.

**Exercise 2 – Never average rates arbitrarily.** Using Exercise 1's numbers, is the unweighted average of 60.0% and ~99.90% a valid overall SLI?

**Hint:** No. Overall SLIs divide **total successes by total eligible logical operations**; unweighted means ignore traffic volume differences.

**Exercise 3 – Three-way intersection.** Only A–Enterprise–v5.1 degrades; A–Enterprise–v5.0, A–Standard–v5.1, and B–Enterprise–v5.1 are healthy. What makes the most sense to inspect?

**Hint:** Configuration/feature rules or read paths interacting across **region A × Enterprise × v5.1**. A general v5.1 binary bug is not proven; inspect actual flag evaluation, dependencies, and source/read-model freshness.

**Exercise 4 – Simpson's paradox.** In A, canary 81/90 > stable 8/10; in B, canary 10/10 > stable 85/90; yet combined canary 91/100 < stable 93/100. Why?

**Hint:** Unequal traffic distribution: canary skewed toward harder A while stable skewed toward easier B. Compare within equivalent groups rather than judging releases from pooled totals.

**Exercise 5 – Measuring improvement on the right group.** In the main case, A–Enterprise–v5.1 rose from 168/200 to 198/200. How many percentage points did it gain?

**Hint:** From 84.0% to 99.0%, a gain of **15.0 percentage points**—far larger than the **0.32 percentage point** move in the aggregate (99.44% → 99.76%).

**Exercise 6 – Verifying totals.** Sum the eight Verify 2 successes: 199, 299, 798, 1,696, 498, 498, 1,997, 3,995.

**Hint:** Total **9,980/10,000 = 99.80%**. More importantly, every critical cell cleared the illustrative 99.0% gate; hard data/security gates still require separate checks.

**Exercise 7 – Immature window.** Checkout deadline is 2 minutes and verified ingest lag is 2 minutes. Can the 09:35–09:45 cohort be finalized at 09:45?

**Hint:** No. Operations near 09:45 mature at 09:47 and audits complete around 09:49. Dangerous guardrails require continuous monitoring without waiting to finalize rates.

**Exercise 8 – Version changing mid-journey.** Checkout starts on v5.1, yet finishes post-rollback on a v5.0 worker. Which version should label the whole operation?

**Hint:** For **entry exposure** comparisons, record v5.1 at start while also recording **worker version v5.0** at processing. Never overwrite every hop with one single label.

**Exercise 9 – 10% flag does not equal 10% exposure.** Console shows 10% canary, yet request traces show 5%. Name three causes to check.

**Hint:** Stickiness/session caching, rule precedence/tenant overrides, replication/propagation lag, regional routing, or denominator mismatches (logical operations vs. requests).

**Exercise 10 – Stable fails too.** Both canary and stable in region A time out. Is there enough evidence to exonerate the new version?

**Hint:** Not yet. Canary might overload a shared dependency causing spillover to stable, or both share a new worker/config. Inspect calls/operation, dependency metrics, and actual exposure.

**Exercise 11 – Region post-failover.** Region A customers shift to B; B's success climbs while served A volume plunges because DNS cache points to A. Have A customers recovered?

**Hint:** Cannot conclude from B's success. Track the original affected cohort, ingress reachability, DNS/session behavior, and ability to start journeys. Traffic blocked from reaching B must never become "0 errors."

**Exercise 12 – Missing telemetry.** Cell A–Enterprise–v5.1 loses logs/metrics for 8 minutes, so dashboards show 0 errors. Can it be marked HEALTHY?

**Hint:** No. No-data is not zero. Check coverage, collector drops, independent audit sources, and safe synthetics; mark UNVERIFIED if evidence lacks.

**Exercise 13 – Disabled feature.** A tenant's refund route logs 0 requests and 0 errors because its flag is OFF. Is this functional recovery?

**Hint:** No. The capability is DISABLED; measure ability to initiate intents and contract outcomes rather than calling 0/0 100% success.

**Exercise 14 – Business and security.** All eight checkout cells hit 99.0%, yet a synthetic check shows Buyer-B viewing Buyer-A's order. Can recovery be declared?

**Hint:** No. Tenant isolation is a hard safety gate. Contain impact and inspect audits and data access risks; high rates never excuse permission breaches.

**Exercise 15 – Unknowns must not vanish.** A cohort has 200 logical operations: 198 verified successes, 1 known failure, and 1 UNKNOWN. What is the logical on-time success interval?

**Hint:** Lower = 198/200 = **99.0%**, upper = 199/200 = **99.5%**. These are logical bounds, not a confidence interval. The unknown still requires reconciliation and a separate safety gate.

**Exercise 16 – Single-endpoint trap.** Checkout API 202 is near 100%, yet A-canary order confirmation displays late. What SLI should be added?

**Hint:** Logical checkouts accurately confirmed and **visible to users on time**, segmented by region/tier/version, with sample counts, maturity time, ledger source, and user-visible audits.

**Exercise 17 – Inferring from rollback.** The IC rolls back v5.1 at the same moment CDC read models catch up. Success rises. Can all improvement be credited to the rollback?

**Hint:** No. Two concurrent changes/events occurred; contributions cannot be isolated without controls or mechanism checks. Log `T_effective`, watermarks, cohorts, and uncertainty; prioritize safe recovery.

**Exercise 18 – Communication.** Fix "All regions are completely back to normal" when only A–Enterprise–v5.1 remains below threshold.

**Hint:** "Most checkout journeys are operating at target service levels. A subset of enterprise customers in region A on the v5.1 path still experience delayed confirmations; the team is applying scoped mitigation and monitoring business data before confirming full recovery."

**Exercise 19 – Postmortem.** Propose two action items preventing missed small intersections and mislabeled versions next time.

**Hint:** Add region×tier×actual-exposure business SLI dashboards/alerts with numerators/denominators/unknowns and no-data coverage; instrument actual entry API + worker/read-path versions and flag revisions with `T_effective`, validated via a rollout–rollback game day.

---

**Key Takeaway:** **Reconciling status across regions, customers, and versions** prevents declaring recovery from a single aggregate number. Use a **region × cohort × actual version/flag exposure** matrix, measure **logical user journeys** over mature windows, inspect **numerators/denominators and low-sample cells**, and account for traffic mix, Simpson's paradox, shared dependencies, failover, and cohort drift. Following mitigation, the Incident Commander verifies every critical segment alongside **hard data and access gates**, never masking UNKNOWNs or DISABLED capabilities. Remaining constraints must be communicated, handed off, and captured in runbooks, drills, and blameless postmortems.

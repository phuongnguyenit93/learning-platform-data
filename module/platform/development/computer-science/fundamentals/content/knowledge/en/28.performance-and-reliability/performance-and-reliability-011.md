# Service Quality Goals and Reliability vs. Cost Trade-offs

A system can run the right algorithms and still fail to serve users on time: logins fail under server overload, learning progress pages respond sluggishly, or freshly saved data vanishes after an outage. Building reliable software therefore demands more than “writing code with fewer bugs”: you must **define the quality level users truly need, measure it, and invest appropriately given costs and risks**.

In computer science, this challenge bridges algorithmic complexity, data structures, operating systems, networking, databases, and distributed systems. Algorithms affect processing time as data scales; processes wait on CPU or I/O; networks drop packets; databases experience lock contention; and dependencies turn localized faults into widespread disruptions. Decisions to add hosts, introduce caches, or deploy redundancy must rest on **service quality goals** and real-world impact.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **reliability**, **availability**, **data durability**, **correctness**, and **performance**.
2. Explain the roles of **SLI (Service Level Indicator)**, **SLO (Service Level Objective)**, and **SLA (Service Level Agreement)**.
3. Write an SLI with an unambiguous numerator, denominator, measurement boundary, eligibility rules, and time window.
4. Calculate target attainment, **error budgets**, and **burn rates** under stated assumptions.
5. Analyze how dependencies, redundancy, backups, recovery, and queues affect reliability.
6. Evaluate trade-offs among **infrastructure cost, operational effort, performance, complexity, and outage risk**.
7. Plan service quality improvements grounded in user experience and measurement evidence.

## 2. Understanding “reliability” and “service quality”

**Reliability** describes a system's ability to perform its intended functions properly under stated conditions and over a specified period. It typically encompasses multiple attributes:

| Attribute | Question to answer | Example |
| --- | --- | --- |
| **Availability** | Can users use the feature when needed? | Can they open lessons and submit work right when accessing? |
| **Correctness** | Do outputs and state satisfy specifications? | Are submissions saved to the right account and scored accurately? |
| **Latency** | How long does one request take? | Does progress load in under 500 ms? |
| **Throughput** | How much work completes over time? | How many progress-save requests complete per second? |
| **Durability** | Does acknowledged saved data survive failures? | Are confirmed submissions preserved if a server crashes? |
| **Recoverability** | After a fault, how fast can service resume and how much data might be lost? | Restoring service within a 30-minute target with data loss inside allowed bounds? |

These attributes are related yet distinct. An API returning HTTP `200` very fast can still be **wrong** if it exposes another account's progress. A multi-region replicated database boosts availability yet does not by itself prevent data loss from accidental deletion or buggy overwrites.

**Service quality** in this lesson refers to how well a system satisfies committed user-facing properties. In computer networking, “QoS” can also refer to traffic prioritization/routing techniques; the two contexts are related but must not be conflated.

### 2.1. Available for whom, and for which features?

Saying “the system has 99.9% uptime” is too vague. Ask:

- Does that cover the homepage, login, lesson reading, or assignment submission?
- Does it include users across all network regions and devices?
- Does extreme slowness count as unavailable?
- Does a running system returning corrupted data count as successful?
- Is it measured server-side, from user locations, or via synthetic probes?

For example, a summary analytics dashboard might tolerate updating a few minutes late, whereas **submission confirmation** must verify correctness, authorization, and durable writes before reporting success. Different critical journeys often warrant **different targets**.

## 3. SLI, SLO, and SLA: what to measure, target, and promise

These three concepts are used together yet serve distinct roles.

| Concept | Meaning | Illustrative example |
| --- | --- | --- |
| **SLI — Service Level Indicator** | Quantitative metric of observed quality | Fraction of valid submission requests succeeding under 500 ms |
| **SLO — Service Level Objective** | Target set for an SLI over a defined window | At least 99.9% of valid requests meet the criteria over a 28-day window |
| **SLA — Service Level Agreement** | Formal agreement with users; may define scope, exclusions, and consequences of breach | Contract specifying availability levels and service credits if breached |

**An SLI is a measurement; an SLO is a desired threshold; an SLA is a binding agreement with terms.** An organization can maintain internal SLOs without external SLAs. Never assume financial credits or legal obligations merely because someone set a 99.9% SLO.

### 3.1. Good-request ratio SLI

Suppose `POST /api/submissions` lets learners submit assignments. We can define:

- **Valid requests:** requests within the measured service scope, potentially separating bad user inputs from server faults. Exclusion rules must be written upfront, applied consistently, and auditable.
- **Good requests:** valid requests processed accurately, durably persisted per contract, with end-to-end response under **500 ms**.
- **Measurement window:** 28 days, per specified timezone or rolling window.
- **SLI:** ratio of good requests to total valid requests.

\[
\mathrm{SLI}=\frac{\text{good requests}}{\text{total valid requests}}\times 100\%.
\]

A request taking 3 seconds—even if it eventually succeeds—is **not a good request** if the threshold is 500 ms. A fast request that fails is also not a good request.

An SLI definition must settle edge questions: are client-side timeouts recorded; which denominator holds gateway overload rejections; which `4xx` codes stem from invalid user input; what happens when telemetry drops; do retries count as separate requests? Filtering out failures carelessly makes charts pretty while users suffer.

### 3.2. Example SLI calculation and SLO evaluation

Over a hypothetical 28-day window, there are **500,000 valid requests**. Among them:

- 280 requests fail to complete per contract;
- 150 requests complete accurately yet exceed 500 ms;
- the two groups do not overlap in this example.

Bad requests equal `280 + 150 = 430`. Good requests equal `499,570`:

\[
\mathrm{SLI}=\frac{499\,570}{500\,000}\times100\%
           =99.914\%.
\]

If the SLO is **≥ 99.9% good requests**, this example **meets the SLO for that window**. However, meeting a past SLO does not guarantee meeting future ones; monitor trends, impacted user segments, and infrastructure risks.

### 3.3. Component SLIs vs. user-journey SLIs

CPU health, running pod counts, or DB connection status are valuable **diagnostic metrics**. Yet they rarely tell you directly whether a learner could complete their task.

For example, the server logs “success” while mobile clients hit network timeouts; measuring strictly on the server misses real experience. Ideal SLIs align with **user journeys**, backed by component metrics to diagnose root causes. *Synthetic monitoring* helps cover low-frequency paths, provided its test conditions are documented clearly.

## 4. Choosing meaningful SLOs rather than chasing nines

99%, 99.9%, and 99.99% look numerically close, yet their error budgets differ dramatically. Moving from 99.9% to 99.99% **cuts allowable failure rates to one-tenth**.

### 4.1. Translating time-based targets to downtime

If an SLO is defined by **uptime fraction** over a hypothetical 30-day month = 43,200 minutes, maximum allowed unavailability is:

\[
T_{\mathrm{allowed\ downtime}}
=(1-\text{availability target})\times T_{\mathrm{window}}.
\]

| Time-based availability target | Downtime ratio | Equivalent in 30 days |
| --- | ---: | ---: |
| 99% | 1% | 432 minutes = 7 hours 12 minutes |
| 99.9% | 0.1% | 43.2 minutes |
| 99.95% | 0.05% | 21.6 minutes |
| 99.99% | 0.01% | 4.32 minutes |

This table illustrates **time-based SLOs** and does not translate directly to request-ratio SLOs. An outage during zero traffic affects few requests; a brief outage at peak hours can ruin huge numbers of requests. Always preserve the **SLI's exact units and definition** when computing budgets.

Calendar months span 28–31 days. For a 28-day rolling window, compute time budgets on 28 days rather than using the 30-day table when accuracy matters.

### 4.2. Questions for selecting an SLO

1. **What consequences do users face?** A lost submission differs from a slow summary chart.
2. **How critical is timing?** One hour down during online exams hurts far more than during off-peak hours.
3. **What is the current baseline?** Is there enough historical data to set achievable targets and spot anomalies?
4. **Are there legal or product mandates?** Identify hard mandates before optimizing costs.
5. **What does an extra “nine” require?** Standby hosts, independent availability zones, data replication, recovery drills, on-call rotation, and engineering effort?
6. **Does an aggregate target mask disadvantaged cohorts?** Per-region or per-journey SLIs/SLOs may be needed to catch localized network failures.

An SLO should be **high enough to protect vital experiences**, without reflexively demanding 100% everywhere. A 100% request-ratio SLO leaves zero error budget; without exceptions and verifiable engineering capability, it leads to unrealistic operational decisions.

## 5. Error budgets: controlled allowance for failures

For a good-request-ratio SLO, the **error budget** is the maximum number of bad requests permitted within a window while still meeting the SLO.

At a `99.9%` target, allowed bad fraction is:

\[
1-0.999=0.001=0.1\%.
\]

With 500,000 valid requests:

\[
B_{\mathrm{allowed}}
=500\,000\times0.001=500\ \text{bad requests}.
\]

In Section 3's example, 430 bad requests occurred, so:

\[
B_{\mathrm{remaining}}=500-430=70;
\qquad
\text{fraction consumed}=430/500=86\%.
\]

With fixed request counts at calculation time, 70 requests remain. Under **rolling windows** or ongoing traffic, denominator and volume shift continuously; budgets must recalculate dynamically. Unused budget from last month cannot be “banked” unless policy explicitly defines it.

### 5.1. An error budget is not a license to break things

Error budgets exist to **facilitate trade-offs between change velocity and accepted risk**, not to say “we are allowed to fail 500 requests.”

When budget is plentiful, teams can ship features and run controlled changes. When errors spike or budget runs low, teams slow releases, pause risky changes, and prioritize recovery testing, bottleneck fixes, or root-cause repairs.

Incident response must weigh **severity**, not merely bad-request counts. A data leak or misgraded exam score demands urgent security/correctness intervention even if only a few requests were affected and budget remains healthy.

### 5.2. Error budget consumption speed — burn rate

**Burn rate** measures how fast budget is consumed relative to an even pace across the target window. For request-ratio SLOs:

\[
\text{burn rate}
=\frac{\text{observed bad request rate}}
       {1-\text{SLO as a ratio}}.
\]

For a 99.9% SLO, allowed bad rate is 0.1%. If over a short interval the observed bad rate is 0.5%:

\[
\text{burn rate}=\frac{0.5\%}{0.1\%}=5.
\]

**Burn rate = 5** means over this observation window budget is burning 5x faster than a steady traffic-proportional pace. If similar rates and conditions persist across the entire window, the full budget will exhaust much sooner. That is a **conditional estimate**, not a certainty once traffic and request mixes shift.

### 5.3. Multi-window alerting

A severe 5-minute outage can burn huge budget quickly; mild chronic degradation over days can drain budget without tripping instant spike alerts. Consequently, teams often monitor burn rates across **short and long windows** with thresholds tuned to their SLOs and traffic. Never copy generic numeric thresholds blindly without validating against real data and false-alarm rates.

When designing alerts, define: measurement window, sampling rules, minimum sample floor, who is paged, expected response, and deduplication. Good alerts lead to concrete action rather than noisy “CPU high” pings detached from users.

## 6. Multi-component availability and limits of redundancy

A user journey may traverse UI, API, auth service, database, and file storage. When **all** components are required for success, a failure in any component can fail the journey.

### 6.1. Serial dependencies

In a simple model of three components with availabilities `A_1, A_2, A_3` and **independent failure assumptions**, joint availability is:

\[
A_{\mathrm{serial}}=A_1A_2A_3.
\]

If each component is 99.9% available:

\[
A_{\mathrm{serial}}=0.999^3\approx 99.7003\%.
\]

This shows how adding mandatory dependencies lowers end-to-end availability. **In real systems, failures correlate**: shared power, network zones, bad deployments, or misconfigurations. When independence fails, simple multiplication is unreliable. Conversely, caches, fallbacks, or graceful degradation can let primary journeys succeed even when a component degrades.

### 6.2. Parallel redundancy

If two replicas each have 99% availability, both can serve requests, and failover **succeeds cleanly**, an independent-failure model yields:

\[
A_{\mathrm{parallel}}
=1-(1-0.99)^2
=99.99\%.
\]

This is an **idealized model**. In reality, two replicas in the same zone can lose power together; load balancers can fail; replicated data lags; failover takes time or drops user sessions. Never treat this formula as a guarantee that “two machines give 99.99%.”

### 6.3. What do multi-level redundancies cost?

| Measure | Potential gain | Associated costs and risks |
| --- | --- | --- |
| Multiple app instances | Survives single process/host failure and shares load | Extra infra, config, load balancing, coordinated rollouts |
| Multiple availability zones | Survives specific zone infrastructure failures | Cross-zone data transfer, consistency control, connectivity, cost |
| Database replication | Improves read capacity, recovery, or role failover | Replication lag, leader election, failover ops, stale-read risk |
| Durable queues | Absorbs load spikes, decouples async work | Ops overhead, backlogs, retries, duplicates, delayed completion |
| Caches | Cuts dependency load and read latency | Cache invalidation, stale data, RAM cost, consistency impact |
| Circuit breakers & load limits | Limits overload propagation, fast controlled failure | Some requests rejected or degraded |
| Backups & restore drills | Recovers data after corruption or accidental deletion | Storage, restore time, integrity & access checks |

**Replication does not replace backups.** If a buggy delete replicates to every replica, every replica loses the record. Isolated backups with retention policies and practiced restores address different failure classes than live replication.

## 7. RTO, RPO, and data reliability

**RTO (Recovery Time Objective)** is the maximum acceptable time to restore service after an outage. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, typically expressed as time backward from the failure to the most recent recovery point.

For example, a submission system with:

- **RTO = 60 minutes:** must restore functionality within a one-hour target under defined outage scenarios.
- **RPO = 5 minutes:** aims to lose no more than the updates produced in the 5 minutes preceding failure, per the applicable recovery model.

A 60-minute RTO **does not guarantee all data is preserved**; a 5-minute RPO **does not guarantee fast recovery**. Daily snapshots alone cannot meet a 5-minute RPO. Lowering RPO may require continuous write-ahead logs, suitable replication, and tested restores—while weighing corruption propagation and write-ack durability.

### 7.1. RTO and RPO must be verified

An untested recovery plan can fail due to missing permissions, stale docs, lost encryption keys, insufficient network bandwidth, or broken state consistency steps. Drill at least essential scenarios:

1. One app instance loses connectivity.
2. Primary DB becomes unavailable.
3. Critical data is deleted or miswritten.
4. A bad deployment causes widespread errors.
5. Storage fills up or connections to a critical dependency exhaust.

For each drill, measure **actual recovery time** and **lost/unreadable data volume**; compare against RTO/RPO, document slow steps, and refine runbooks. For personal data, uphold access controls and privacy rules throughout recovery.

## 8. Trading reliability against cost: more than server bills

Raising reliability usually increases cost across multiple dimensions:

- **Resource costs:** servers, storage, bandwidth, standby capacity, regions, monitoring services.
- **Development costs:** error handling, migrations, contract tests, backward compatibility, automation.
- **Operational costs:** monitoring, on-call rotations, recovery drills, config maintenance, incident investigation.
- **Complexity costs:** more components introduce deployment bugs, correlated failures, and harder debugging.
- **Opportunity costs:** effort spent on reliability cannot simultaneously build new features.

Conversely, **under-investing** carries costs too: lost transactions, lost study time, swamped support teams, user churn, corrupted data, disrupted exams, and legal exposure. Compare **total lifecycle cost and expected loss**, not just the rental fee of one extra server.

### 8.1. Simple cost–risk model

A mental framework:

\[
C_{\mathrm{expected\ total}}
=C_{\mathrm{prevention}}
+C_{\mathrm{operations}}
+\mathbb{E}[C_{\mathrm{incidents}}].
\]

Where `\mathbb{E}[C_{\mathrm{incidents}}]` is **expected** incident loss over the evaluation period. This model does not replace severe-risk review: data loss or breaches carry hard-to-price harm, and mandatory obligations cannot be “bought off” by accepting lower spend.

Illustrative annual example:

| Assumption | Current | Redundancy option |
| --- | ---: | ---: |
| Related infra and ops cost | 120 million VND | 180 million VND |
| Expected downtime per scenario | 100 minutes/year | 40 minutes/year |
| Estimated loss per downtime minute | 1 million VND | 1 million VND |
| Total modeled cost | 220 million VND | 220 million VND |

Under these **stated assumptions**, both options share the same total modeled cost. Numbers alone do not settle the choice: expected outage time has uncertainty, exam or data impacts may differ, and adding redundancy introduces new operational risks. Consider worst-case scenarios, risk appetite, and mandatory commitments.

### 8.2. Marginal returns and sensible stopping points

The useful question is not “can we reach 100%?”, but **“how much vital experience does the next investment improve, and which risks does it eliminate?”**.

Initial investments—such as adding restore tests, fixing infinite retries, or adding right indexes—can boost reliability cheaply. Later steps like active-active multi-region architectures cost vastly more and demand complex consistency handling. Marginal returns generally diminish, though no universal curve fits all systems; measure and compare each option.

Before raising an SLO, evaluate:

1. **User impact:** users affected, critical journeys, outage timing.
2. **Real evidence:** past incidents, frequent causes, measured recovery times, load data.
3. **Change cost:** resources, engineering effort, integration, ops, testing, training.
4. **Introduced risks:** does the new design create single points of failure or data complexity?
5. **Reversibility:** can it roll out incrementally, be observed, and roll back?
6. **Review triggers:** load thresholds, incident counts, error budget burn, or shifting product needs.

## 9. Real-world case study: designing an SLO for assignment submission

Suppose a learning platform must protect **submitting work and receiving persistence confirmation**. Reporting success before durable persistence is a functional defect; speed alone cannot make it successful.

### 9.1. Illustrative quality specification

This is a **hypothetical learning scenario**, not live metrics from a real service.

| Target element | Illustrative specification |
| --- | --- |
| Journey | Authenticated learner submits a valid assignment |
| “Good” condition | Submission durably persisted per contract, accurate ack returned, response in ≤ 500 ms |
| Denominator | All eligible valid submission requests per published rules |
| Window | Rolling 28 days |
| SLO | At least 99.9% “good” requests |
| Supporting metrics | Server errors, timeouts, p50/p95/p99, arrival rate, successful saves, DB health |
| Correctness constraints | Never ack uncommitted submissions; never save submissions under another account |

Setting this target does not mean all endpoints need identical SLOs. Lesson recommendations can tolerate cached results or temporary skips; submission persistence cannot casually trade correctness for low latency.

### 9.2. Computing error budget and prioritizing

With 500,000 valid requests in the window and a 99.9% goal, the budget is **500 bad requests**. If 430 bad requests have occurred, **86% of the budget is spent**. The team might consider:

- Freezing high-risk releases while investigating save failures.
- Correlating slow requests with CPU, connection pool waits, DB queries, and network.
- Prioritizing common culprits like overly tight timeouts, expensive queries, and unbounded retries.
- Focusing tests on exactly-once submission acks when networks drop between commit and response delivery.
- Setting burn-rate alerts ahead of peak events like assignment deadlines or exams.

These actions are risk-management suggestions, not rigid mandates triggered solely by hitting 86%. Final calls depend on severity, remaining window time, and team policy.

### 9.3. Comparing three improvement options

Suppose most failures stem from DB overload during simultaneous submissions.

| Option | Potential gains | Trade-offs and conditions |
| --- | --- | --- |
| **A. Tune queries, indexes, and connection pool** | Cuts service time and resource-wait errors; few new components | Requires accurate diagnosis and large-data testing; indexes raise write cost |
| **B. Add app instances and load limits** | Distributes app work, prevents single-process overload; rejects early when capped | Does not relieve DB bottlenecks if DB is primary limit; needs retry-friendly responses |
| **C. Durable queue and async processing** | Smooths traffic peaks, decouples heavy backend work from request | Requires changing ack semantics to “accepted” before DB commit; adds backlog, retries, idempotency, observability |

If the product demands **durable save confirmation within ≤ 500 ms**, Option C does not automatically satisfy that contract merely by replying once a queue accepts the event. A two-state UX (“accepted” then “completed”) is possible, yet changing API contracts requires agreement and redefining the SLI/SLO.

Never throw more app servers at a long-locking bad query. Confirm the bottleneck first, test a small change, and measure before/after under equivalent load and data across both success rates and tail latency.

### 9.4. Decision flow

```mermaid
flowchart TD
    A[Select critical user journey] --> B[Define SLI with clear boundaries]
    B --> C[Set SLO from user needs and real data]
    C --> D[Measure quality and error budget]
    D --> E{SLO at risk of breach?}
    E -- No --> F[Develop safely and monitor]
    E -- Yes --> G[Investigate incidents and impacting components]
    G --> H[Compare options on benefit, cost, risk]
    H --> I[Test small change and verify]
    I --> D
    F --> D
```

The crux is the feedback loop: **specify → measure → diagnose → improve → re-measure**. Pretty dashboards matter only after repeated validation; they never substitute for users actually completing essential tasks.

## 10. Tracking and verifying SLOs in practice

### 10.1. Metrics to collect

A useful dashboard for `POST /api/submissions` could include:

- Total **valid** requests in the window and requests excluded per published rules.
- Counts of good requests, failures, and slow-but-successful requests.
- Current SLI, target SLO, used/remaining error budget, short/long-window burn rates.
- Arrival rate, completion throughput, and error rate.
- Latency p50/p95/p99, DB wait times, and dependencies.
- Incident duration/magnitude, impacted users, and recovery times.

**Never average p95s across instances** to estimate overall p95. Merge distributions/histograms properly across hosts, then compute percentiles on the merged dataset. Ratio SLIs aggregate accurately by **summing numerators and denominators** across non-overlapping cohorts before dividing.

### 10.2. Python error-budget calculation example

The code below evaluates a **fixed request dataset**, using agreed hypothetical SLO and denominators:

```python
from decimal import Decimal, ROUND_FLOOR

def slo_report(total, bad, target="0.999"):
    if not isinstance(total, int) or not isinstance(bad, int):
        raise TypeError("total and bad must be integers")
    if total <= 0 or not (0 <= bad <= total):
        raise ValueError("invalid request counts")

    goal = Decimal(target)
    if not Decimal("0") < goal < Decimal("1"):
        raise ValueError("target must be strictly between 0 and 1")

    total_d = Decimal(total)
    good = total - bad
    actual = Decimal(good) / total_d
    allowance = Decimal("1") - goal
    budget = int(
        (total_d * allowance).to_integral_value(rounding=ROUND_FLOOR)
    )
    remaining = budget - bad
    used = Decimal(bad) / Decimal(budget) if budget else None

    return {
        "sli_percent": actual * 100,
        "meets_slo": actual >= goal,
        "allowed_bad_requests": budget,
        "remaining_requests": remaining,
        "budget_fraction_used": used,
    }

report = slo_report(total=500_000, bad=430, target="0.999")
print(report)

# sli_percent: 99.91400...
# meets_slo: True
# allowed_bad_requests: 500
# remaining_requests: 70
# budget_fraction_used: 0.86
```

Using `Decimal` avoids binary floating-point rounding artifacts when computing budgets. On very small denominators, allowed bad requests can round down to 0, making `budget_fraction_used` return `None` here. That does not make the SLI unmeasurable—just that zero bad requests fit inside that tiny sample's allowance. For rolling windows, recalculate continuously over live sample counts.

### 10.3. Verifying SLO instrumentation with real scenarios

Before trusting a metric:

1. Send a fast, successful valid request; verify it increments both numerator and denominator.
2. Trigger a valid request returning a server error; verify it increments denominator without numerator.
3. Trigger a valid request succeeding slower than the threshold; verify it counts as “bad.”
4. Send invalid inputs and verify exclusion rules match the spec.
5. Test timeouts, cancellations, and unlogged failures to verify counting does not mask outages.
6. Simulate a minor fault in staging to confirm alerts, runbooks, and recovery steps work.

Run scenarios in test environments under controlled procedures, avoiding private data exposure or unintended disruption.

## 11. Common mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Setting 99.99% SLO for every feature | Overspends on minor paths while neglecting critical journeys | Classify journeys by user impact |
| Measuring host uptime instead of UX | Host stays up while APIs time out or return wrong data | Define SLIs close to user actions |
| Treating 200 OK as always good | May be wrong, slow, or acked before saving | Measure contractual correctness and latency bounds |
| Omitting denominators and scope | Arbitrary exclusions create fake rosy SLIs | Publish measurement rules, boundaries, windows, counting |
| Changing SLOs without history | Breaks trend comparisons and decision trails | Version SLI/SLO specs with effective dates |
| Using downtime tables for request SLOs | Mixes incompatible measurement units | Compute budgets strictly per SLI definition |
| Assuming replicas equal backups | Corrupt writes or accidental deletes replicate everywhere | Keep isolated backups and drill restores |
| Assuming infrastructure failures are independent | Overestimates redundancy protection | Account for shared failure domains, deploys, auth, network |
| Simply buying more servers | May stay stuck on DB bottlenecks or logic bugs | Trace and diagnose root causes before optimizing |
| Treating error budgets as permission for incidents | Ignores severe correctness and security flaws | Weigh correctness, security, and impact, not just ratios |
| Reporting hardware bills without ops cost | Artificially understates total cost | Include infra, engineering, ops, and outage loss |
| Never running recovery drills | RTO/RPO stay unproven promises | Test restores and measure real timings |
| Raising SLOs out of vanity | Adds complexity without real user benefit | Base decisions on data, needs, and marginal value |

## 12. Practice exercises

### Exercise 1 — Computing SLI, error budget, and burn rate

An API has a **99.95% good-request SLO over 28 days**. Within the window, there are 800,000 valid requests; 120 processing errors and 180 slow-but-successful requests (non-overlapping).

1. Compute good requests, SLI, and maximum allowed bad requests.
2. Determine whether the SLO is met, remaining budget, and percentage consumed.
3. If over one hour the bad-request rate hits 0.2%, what is the burn rate vs. the 99.95% target?
4. Why does that single hour not prove the 28-day SLO will definitely fail?

**Reference answer:** bad requests `120 + 180 = 300`, good `799,700`, SLI `799700/800000 × 100% = 99.9625%`. Budget `800000 × 0.0005 = 400`, remaining `100`, consumed `75%`. Hourly burn rate `0.2% / 0.05% = 4`. Window outcome still depends on traffic, errors at other times, and rolling window shifts.

### Exercise 2 — Comparing time-based targets

A service is evaluated on **availability time percentage** over a 30-day window.

1. Convert 99.9% and 99.99% targets into allowed downtime minutes.
2. If an outage lasts 20 minutes, which target can still be met assuming no other downtime?
3. If a feature is down for 10 minutes during near-zero traffic, can that duration directly convert into a failed-request percentage? Why or why not?

**Reference answer:** 99.9% allows 43.2 minutes/30 days; 99.99% allows 4.32 minutes/30 days. A 20-minute outage fits within 99.9% but breaks 99.99%. You cannot derive request failure rates from minutes alone without knowing traffic patterns and counting rules.

### Exercise 3 — Investing in higher reliability

A learning platform currently operates in one infrastructure region. A team proposes adding a second region.

1. List at least three outage types a second region helps mitigate and three it **may not** prevent.
2. Explain why two regions can still fail together from a single bad rollout or misconfiguration.
3. List added costs for infra, data transfer, consistency, on-call staffing, and drills.
4. Write a failover and RTO/RPO verification plan detailing inputs, success criteria, and how to handle data divergence.
5. State when this investment pays off based on submission-journey impact rather than technology checklists.

### Exercise 4 — Designing SLOs for two distinct features

A platform has two features: **recording exam scores** and **recommending the next lesson**.

1. Propose separate SLIs/SLOs for each feature, explicitly defining success.
2. List correctness/security constraints that cannot be sacrificed for lower latency.
3. Explain which feature can serve cached or degraded results while still helping users.
4. Design a minimal dashboard showing success rate, latency percentiles, error budget, and data health.
5. Write a brief decision record: context, choice, cost, risks, and review triggers.

## 13. Pre-approval checklist for quality targets and investments

- [ ] Selected critical user journeys to protect and ranked importance.
- [ ] Defined SLIs by measured event, numerator, denominator, window, units, and scope.
- [ ] Distinguished correctness, latency, availability, durability, and recoverability.
- [ ] Grounded SLOs in user needs, baseline data, and accepted risk.
- [ ] Separated internal SLOs from contractual SLAs if applicable.
- [ ] Computed error budgets matching the SLI type with clear response policies when errors rise.
- [ ] Evaluated shared failure domains, serial dependencies, and limits of redundancy.
- [ ] Defined RTO/RPO where data and services require recovery.
- [ ] Tested recovery end-to-end rather than merely storing backups or writing runbooks.
- [ ] Compared total cost including infra, engineering, ops, and outage impact.
- [ ] Planned before/after measurement, incremental rollout, and review triggers.
- [ ] Treated security and correctness constraints as non-negotiable invariants.

**Key takeaway:** Service quality targets are valuable only when tied to user journeys, backed by verifiable measurements, and weighed against cost. **SLIs** report observed state, **SLOs** set target levels, **error budgets** balance innovation velocity against risk, and **SLAs** formalize external commitments where applicable. Strong reliability is not having the most servers; it is providing appropriate guarantees with understood, measurable, actively managed limits and trade-offs.

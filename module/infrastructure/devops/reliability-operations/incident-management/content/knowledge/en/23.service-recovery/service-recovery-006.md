# Phased Traffic Recovery and Monitoring Anomalous Signals

## Learning Objectives

After this lesson, learners can:

- Explain why **returning traffic to 100% as soon as APIs turn green** can re-trigger an incident; distinguish infrastructure restoration, processing capacity restoration, and user traffic recovery.
- Design a **stepped traffic ramp plan** specifying scope, rates, cohorts, observation windows, advance/hold/stop/rollback conditions, approvers, and safe fallback paths.
- Select and combine **leading signals** (saturation, queue age, retries, dependencies, pool wait) with **outcome signals** (business SLI, user latency, correctness, accessibility) rather than letting one green chart make the call.
- Establish baselines and detect anomalies by region, tenant tier, route, version, canary/stable, and time of day; understand limits of static thresholds, aggregate rates, small samples, and missing data.
- Control load-increase risks: autoscaling lag, connection pools, cache cold starts, retry storms, queue backlogs, session stickiness, shared dependencies, cross-region spillover, and idempotency.
- Coordinate changes in **Incident Command**, log `T_apply`/`T_effective`, monitor each step, execute guardrail-driven rollbacks, and communicate status accurately.
- Feed findings into runbooks, dashboards, alerts, blameless postmortems, and game days to strengthen **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Recover Traffic in Stages?

A payment service suffered database overload. The team shed most requests, shifted partial traffic to a backup region, throttled retries, and restarted workers. Within minutes, the API returns 2xx, pods are `Ready`, and CPU is low. Shifting all traffic back immediately risks:

- DB connection pools fail to scale fast enough; query queues back up and p99 latency spikes.
- Cold caches send read traffic directly to the primary DB.
- Workers have not drained old backlogs; new traffic pushes oldest message age sharply upward.
- Client and gateway retries multiply request counts, creating a **retry storm**.
- The backup region holds existing sessions while the primary region receives new load, creating unbalanced pressure.
- An external dependency lacks capacity headroom even though its status page says operational.

**A green API at low load** proves only partial current capacity. Traffic recovery is a load change across the entire dependency graph; every step must prove the system absorbs added traffic **without degrading user outcomes, data, or safety**.

In the **Service Recovery** chapter of **DEVOPS_INCIDENT_MANAGEMENT**, teams separate milestones:

1. **Mitigation effective:** protections like load shedding, circuit breakers, route shifts, or rollbacks are active.
2. **Technical capacity stable at limited load:** service accepts and processes traffic within current bounds.
3. **Partial traffic recovery:** gradually increasing users/operations along verified paths.
4. **Full in-scope traffic recovery:** representative load served across agreed windows and gates.
5. **Incident closure / handoff:** IC logs decisions, communicates, and hands off remaining backlog to owners.

> **Principle:** Every traffic increase is a risky operational change. Advance only once current-step evidence matures, headroom and guardrails pass, and rollback paths remain ready.

### 1.1. Comparing Load-Reduction and Recovery Mechanisms

| Mechanism | Effect During Incident | What to Check Before Restoring |
| --- | --- | --- |
| **Load shedding / admission control** | Rejects or limits requests to protect the system | Offered load, rejected logical intents, capacity to absorb load |
| **Rate limit** | Caps rate per user/tenant/key | Quotas, bursts, fairness, customer impact |
| **Circuit breaker** | Stops calling failing dependency | Whether dependency is healthy on real journeys; safe half-open probes |
| **Traffic shifting / failover** | Routes requests to another region/cluster | Capacity, data locality, replication, routing, session behavior |
| **Rollback** | Reverts code/config to prior state | Schema/message compatibility, flags, client and worker versions |
| **Feature disable / degraded mode** | Turns off one feature to protect core journeys | Re-enable criteria, data integrity, restricted user cohorts |
| **Queue pause / backpressure** | Throttles producers/consumers to protect downstream | Backlog, oldest age, drain rate, retries/DLQs, side effects |

Mechanisms often work together. Never turn everything back on simultaneously just because an aggregate dashboard is green; know which controls limited traffic and **which share of demand is actually served**.

### 1.2. Traffic Ramping Differs from Deployment Ramping

- **Deployment ramp:** increasing how many instances/versions or regions run new code.
- **Traffic ramp:** increasing the share of logical requests/users routed to a path, region, pool, or feature.
- **Capacity ramp:** increasing workers, concurrency, connections, or compute resources.
- **Feature ramp:** enabling a capability for progressively wider cohorts.

These four can happen together yet **are not equivalent**. Raising worker concurrency can overload a DB even with flat traffic; raising traffic weight might not raise request counts if total demand falls. Runbooks must state **which quantity is changing and where effective impact is measured**.

## 2. Designing a Ramp Plan Before Making Changes

### 2.1. Define Objectives and Scope

Before raising traffic, the IC and remediation lead must answer:

- **Which path is recovering?** Region, cluster, route, API version, worker pool, feature, or dependency?
- **Which cohort moves next?** Canary cohort, tenant tier, client, region, or share of logical operations.
- **Where is traffic currently?** Backup region, stable pool, queues, retry buffers, or load-shed?
- **What is this step testing?** Capacity, freshness, user journeys, dependencies, or expanding service?
- **What is the total expected load?** New traffic + backlog drain + retries + background jobs + synthetics.
- **Can we stop and revert?** Who holds authority, how fast does it execute, and what happens to in-flight sessions/jobs?
- **What are the hard safety gates?** No lost/duplicate payments, no tenant leaks, no corrupted writes, no retry storms.

Never say "increase 10%" without specifying **10% of total traffic**, 10% of current traffic, 10% of tenants, or 10% of instances. Percentages and denominators must appear explicitly in the change log.

### 2.2. Choosing the Right Ramp Unit

| Unit | When Useful | Pitfalls |
| --- | --- | --- |
| **Traffic percentage** | L7 routing, weighted targets, canaries | DNS/cache/session stickiness skews actual share vs. config |
| **Cohort / tenant allowlist** | Test customers, low-risk or owned groups | One enterprise tenant can exceed thousands of small tenants |
| **Region / zone** | Failover recovery or data locality | Shifting regions can trigger spillover and cross-region latency |
| **Logical operations/sec** | Admission control, worker capacity | Retries must not count as logical demand |
| **Worker concurrency** | Queue draining or async processing | Higher concurrency can saturate DBs or providers |
| **Feature exposure** | Re-enabling disabled features | Flag ON does not prove good outcomes |

Units can be combined—for example, "5% of logical checkout intents for web-standard cohort in region A on v5.1, keeping enterprise on stable." Ensure **stable, auditable assignment**.

### 2.3. Defining Ramp Steps

An illustrative ramp schedule:

| Step | Target Traffic Share | Verification Focus |
| --- | ---: | --- |
| 0 | 0% on newly restored path | Baseline/health probes and test tenants |
| 1 | 1% | Verify routes, auth, data paths, and guardrails |
| 2 | 5% | Check early errors, retries, pools, and tail latency |
| 3 | 10% | Confirm user SLIs and steady background load |
| 4 | 25% | Evaluate queues, dependencies, caches, and capacity |
| 5 | 50% | Test behavior under substantial load |
| 6 | 75% | Check near-normal load and spillover |
| 7 | 100% | Verify full in-scope traffic; retain enhanced monitoring |

These are **not mandatory percentages**. A service might need 0.1% then 1%, or larger jumps if risk is low and routing is reliable. Financial flows, critical data, or fragile dependencies call for smaller steps and tighter safety checks. Step sizing must reflect **risk, capacity, sample size, and rollback speed**—not habit.

### 2.4. Rules for Advance, Hold, Stop, and Rollback

| Decision | When | Action |
| --- | --- | --- |
| **ADVANCE** | All current-step gates pass, cohort mature, no unexplained anomalies | Increase by exactly one step; log `T_apply`/`T_effective` |
| **HOLD** | Insufficient samples, telemetry lag, unclear trend, or oscillating dependency | Hold current level, collect evidence, do not increase |
| **STOP / ABORT** | Guardrail breached or dangerous signal appears | Halt ramp, isolate cohort/feature, or stop ramping |
| **ROLLBACK** | Adverse impact linked to new step, safe fallback exists and policy permits | Revert traffic to prior level; verify effect and fallout |
| **RE-PLAN** | Root cause/assumptions shifted, or capacity/data insufficient | Update plan, owners, gates, and restart criteria |

**Never treat HOLD as failure.** When evidence is thin, holding steady is usually safer than pushing higher. When data/security hard gates trigger, mitigate immediately per policy without waiting for SLI windows.

## 3. Setting Recovery Gates Before Every Step

### 3.1. Signals to Track

| Signal Group | Examples | Role in Decisions |
| --- | --- | --- |
| **User / business outcome** | Logical completion, checkout on-time, refund outcome, login journey | Proves users can accomplish tasks |
| **Error / availability** | 5xx, timeouts, rejected requests, circuit opens | Catches early errors by route/region |
| **Latency / tail** | p50/p95/p99, deadline breaches, tail by route/region | Catches UX degradation before timeouts spike |
| **Saturation / headroom** | CPU, memory, DB pool wait, file descriptors, thread pools | Gauges headroom for the next step |
| **Queue / backlog** | Ready/in-flight/DLQ, oldest age, drain rate | Detects stuck older work or growing backlogs |
| **Retry / amplification** | Retry attempts/logical operation, timeout retries, redeliveries | Identifies self-amplifying load |
| **Dependency** | Provider errors/latency, DNS, connections, rate limits | Monitors external/downstream paths |
| **Data correctness / freshness** | Duplicates, unknown outcomes, ledger reconciliation, CDC lag | Protects business state |
| **Security / access** | Unauthorized access, false denies, tenant isolation | Hard safety gate |
| **Observability quality** | Scrape health, missing series, ingest lag, sampling/drops | Determines whether conclusions are trustworthy |

Not every metric serves as a gate for every service. Pick **signals tied to the incident mechanism** and user journeys, plus core protective guardrails.

### 3.2. Leading Signals vs. Outcome Signals

- **Leading / early signals:** rising CPU/pool wait, climbing queue oldest age, rising retries/logical operation, worsening dependency p99, memory pressure. These warn before user SLIs drop sharply.
- **Lagging / outcome signals:** failed checkouts, unconfirmed orders past deadline, user timeouts, refund unknowns, rising support tickets. These show impact reaching users.
- **Safety signals:** duplicate side effects, unauthorized access, state mismatches, data loss. A single finding can halt a step even while average completion looks high.

Safe ramping neither waits for massive user harm to stop, nor rolls back over a minor CPU uptick if headroom remains, SLIs hold, and load-scaled thresholds allow it. Know **how leading signals map to outcomes** using baselines, load tests, incident history, and policy.

### 3.3. Illustrative Recovery Gates

| Gate | Example Condition | Action If Breached |
| --- | --- | --- |
| Business completion | ≥ 99.0% logical operations finish on time in mature cohort | HOLD/STOP, inspect failing segment |
| Error rate | Does not exceed guardrail vs. approved baseline/threshold | HOLD/STOP |
| p99 latency | Within SLO/guardrail for critical routes | HOLD, inspect tail and dependencies |
| DB pool wait | Below safety cap, not steadily climbing | Do not raise concurrency/traffic |
| Queue oldest age | Within budget; drain rate ≥ arrival rate when draining | Hold or throttle producers/workers |
| Retry amplification | No abnormal growth per logical operation | Cap retries, backoff, check timeouts |
| Capacity headroom | Enough reserve for bursts, failover, and background work | Do not advance to next step |
| Data correctness | Zero dangerous duplicates/mismatches detected | STOP and follow data incident policy |
| Authorization | Zero false allows; positive/negative checks pass | STOP, engage security procedures |
| Telemetry | Sufficient coverage, freshness, samples, and independent source | HOLD/UNVERIFIED |

Specific numbers must come from SLOs, load profiles, and approved policies. **Never rely on one generic CPU rule** (like `< 70%`) as sufficient: low CPU can mean traffic never reached the service while the DB or provider is choked.

### 3.4. Gates Can Evolve Across Ramp Steps

At 1%, the goal may be verifying routes, TLS, AuthZ, data paths, and zero side effects. At 25%, capacity, queues, and dependencies matter more. At 75–100%, representative load, autoscaling, failover headroom, and zero spillover must be proven.

| Step | Additional Focus |
| --- | --- |
| 1–5% | Actual routing, right cohorts, positive/negative auth, basic correctness |
| 10–25% | Tail latency, retries, DB pools, caches, queue age, downstream rate limits |
| 50–75% | Load profile, autoscaling lag, cross-region capacity, backlog drain |
| 100% | Normal offered load, bursts, failover headroom, business SLIs, enhanced monitoring |

Never relax data/security checks at small steps. **One corrupted transaction or data leak at 1% is still a safety incident**, never dismissible due to small samples.

## 4. Establishing Baselines and Detecting Anomalies

### 4.1. Baselines Must Match Workload Type

A meaningful baseline matches:

- Same route/journey and logical operation unit.
- Same region/tenant tier/client/version where these affect behavior.
- Same time of day or load cycle (weekday, peak hours, batch windows).
- Same traffic mix, payload sizes, request complexity, and dependencies.
- Same feature flag states, cache warmness, autoscaling, and data freshness.
- Same metric semantics, sampling, histogram buckets, and telemetry pipeline.

Never compare p99 of 100 light canary requests against p99 of 100,000 heavy-payload stable requests and declare canary faster. Without a comparable baseline, state **uncertainty** and lean on SLOs/guardrails and independent checks.

### 4.2. Static Thresholds Help, Yet Are Insufficient

An alert like `p99 > 800 ms` is intuitive, yet can:

- Page falsely on routes with legitimately higher latency.
- Miss regressions where normal baseline is 80 ms and spikes to 500 ms.
- Overlook slow enterprise cohorts hidden inside low aggregate averages.
- Fail to distinguish a 10-second burst from a sustained upward trend.
- Go silent when series drop or sample sizes shrink.

Combine **SLO thresholds**, segmented baselines, trends, volumes, and hard safety rules. Never change thresholds mid-incident just to make dashboards green; any adjustment requires an owner, rationale, scope, and audit.

### 4.3. Compare Both Ratios and Absolute Deltas

Suppose baseline p99 is 100 ms and post-ramp is 200 ms: a 2× jump. Or baseline p99 is 2 seconds and post-ramp is 2.1 seconds: a 5% increase. Ratios spotlight the first case, yet the second may already violate an absolute SLO. Report all of:

- Absolute value and SLO.
- Absolute delta vs. baseline.
- Relative change vs. baseline.
- Counts/volume and time interval.
- Whether segments/windows are comparable.

### 4.4. Robust Baselines and Variance

For noisy metrics, median and median absolute deviation (MAD) resist outliers better than mean/standard deviation. Conceptual illustration:

```text
median = median(x1, x2, ..., xn)
MAD = median(|xi - median|)

An anomalous reading may be flagged when:
  |x_current - median_baseline| > k × MAD

k must be tuned/validated against data, seasonality, and false-positive cost.
Never use this formula in place of SLOs or hard safety gates.
```

If MAD = 0 from flat metrics or tiny samples, handle separately rather than dividing by zero or flagging every jitter as an outage. For rates with small denominators, inspect raw counts and appropriate statistical bounds rather than raw z-scores.

### 4.5. Anomaly Detection Requires Verifying Data Existence

- **No data:** series has zero samples; could be no traffic, lost target, or changed labels.
- **Zero:** valid samples measured an actual value of 0.
- **Stale:** last value frozen because scraping/ingestion stopped.
- **Dropped / sampled:** only a fraction of events recorded.
- **Delayed:** outcomes still before deadline or awaiting ingestion.

Never turn `absent` into `0 errors` without checking heartbeats, target health, denominators, and pipelines. When telemetry is untrustworthy, **HOLD** or use an approved alternate verification source.

## 5. Controlling Load During Traffic Increases

### 5.1. Capacity Is Not Just a CPU Number

A service can bottleneck on:

- **DB connection pools:** max connections, wait times, locks, transaction durations.
- **Thread / worker pools:** active workers, queueing, event-loop lag, blocked threads.
- **Memory / GC:** heap pressure, allocation rates, pause times, cache footprints.
- **Network / file descriptors:** connection churn, socket exhaustion, DNS/TLS handshakes.
- **Downstream quotas:** payment provider rate limits, API quotas, database IOPS.
- **Storage:** IOPS, throughput, object-store request rates, KMS limits.
- **Shared infrastructure:** service mesh, NAT gateways, secrets/identity providers, logging pipelines.

Watch **the actual bottleneck** and headroom. Doubling traffic does not necessarily double CPU; retries, cache misses, payloads, and lock contention drive non-linear load growth.

### 5.2. Autoscaling Has Lag

Autoscalers take time to:

1. Collect metrics and evaluate scaling policies.
2. Request scheduler capacity.
3. Pull images, start containers, warm up runtimes.
4. Connect to dependencies, open pools, register readiness.
5. Reach actual steady throughput.

Ramping traffic faster than scaling converges overloads the service **before** new instances help. Never equate desired replicas with ready serving capacity. Track `desired`, `scheduled`, `ready`, `serving`, and measured throughput separately.

### 5.3. Cache Cold Starts and Stampedes

When routing returns to a recovering region, caches may be cold. Simultaneous cache misses slam the DB; synchronized TTL expirations can trigger another cache stampede.

Mitigations include bounded warm-up, request coalescing, TTL jitter, stale-while-revalidate if contract permits, rate-limiting cache misses, and freshness checks. **Never prewarm the entire keyspace** with a massive query against a weakened DB.

### 5.4. Backlog and New Traffic Together

If workers drain backlog while handling live arrivals, capacity must cover **arrivals + backlog + retries**. Suppose a queue holds 12,000 jobs, workers complete 400/min, and new arrivals hit 300/min:

```text
Net drain = completions - new arrivals
          = 400 - 300 = 100 jobs/min

Estimated drain time = 12,000 / 100 = 120 minutes
```

This estimate assumes stable throughput, consistent job mix, zero retries/requeues, and steady dependency load. Ready queue depth dropping because items move to DLQ or in-flight is not successful drain; verify final states and oldest age.

### 5.5. Retry Storms and Load Amplification

One logical request can generate multiple attempts:

```text
Retry amplification
  = total dependency attempts
    / logical operations initiated

Example: 1,000 logical checkouts trigger 2,800 attempts:
  amplification = 2.8 attempts/logical operation
```

On timeouts, uncoordinated retries across client, gateway, and worker can generate more load than original user demand. Guardrails require:

- Exponential backoff with jitter and attempt caps.
- Shared retry budgets per dependency/logical operation.
- Idempotency keys for side effects.
- Overall deadlines and per-hop timeouts.
- Circuit breakers/backpressure distinguishing retryable from permanent errors.
- Avoiding uncoordinated multi-layer retries.

During traffic ramps, track **attempts/logical operation**, not just raw request rate. Climbing retry amplification is an early stop signal even before error rates surge.

### 5.6. Connection Draining and Session Affinity

Traffic shifts affect long-lived connections, WebSockets, gRPC streams, sticky sessions, and in-flight jobs. Terminating instances abruptly while shifting routes:

- Cuts off active user actions.
- Triggers non-idempotent retry duplicates.
- Pins sessions to the old region despite updated weights.
- Splits old and new requests across mismatched policies/configs.

Use connection draining with sensible deadlines, monitor active sessions/in-flight jobs, enforce retries/idempotency, and verify effective routing rather than control-plane settings alone.

## 6. Safely Increasing Cross-Region Traffic

### 6.1. Before Shifting Traffic Back to the Primary Region

Verify:

- Writer/replicas and data homes are consistent per policy.
- Primary region has enough compute, DB, network, cache, and dependency headroom.
- DNS/L7/mesh routing propagation is observed from required entrypoints.
- Session stickiness, connection draining, and active requests are handled.
- Async workers can process messages originating in the backup region or other versions.
- Zero split-brain or conflicting multi-region writes exist.
- Safe fallback to the backup region remains possible without losing committed operations.

### 6.2. Never Add Load to the Target If the Source Is Unsafe

A shift plan should record **source region, target region, current share, desired share, actual share, capacity, and data consistency**. If region B receives 70% new traffic while still carrying its own legacy sessions and queues, headroom may run short even while A looks worse.

Measure not only "A's errors falling," but also **B suffering zero spillover degradation**. Set guardrails on both sender and receiver; if B breaches, halt or revert per policy.

### 6.3. Actual Traffic Routing Can Diverge from Weighted Config

Factors skewing real splits:

- DNS TTLs and resolver caches.
- Session affinity / sticky cookies.
- Connection reuse and long-lived streams.
- Client retries and endpoint caches.
- Geo-routing and private network paths.
- Tenant allowlists/overrides and flag propagation.

Compare **actual requests/logical operations by target** against configured weights. If control plane says 10% while 40% hits target, you are not at 10%. Pause ramping until the discrepancy is understood and controlled.

## 7. Multi-Layer, Multi-Window Anomaly Monitoring

### 7.1. Decision-Oriented Dashboards

A recovery dashboard should answer:

1. **User impact:** logical journeys succeeded/late/failed/unknown by cohort.
2. **Traffic exposure:** offered, admitted, rejected, actual route share.
3. **Latency:** p50/p95/p99, deadline breaches, tail by route/region.
4. **Capacity:** resource headroom, pool wait, autoscaler desired vs. ready.
5. **Queue:** arrival/completion rates, ready/in-flight/DLQ, oldest age.
6. **Retry / dependency:** attempts per logical operation, provider rate limits, breaker states.
7. **Data / security:** duplicates/mismatches, freshness lag, false allows/denies.
8. **Telemetry confidence:** sample counts, missing series, collector drops, ingest delay.
9. **Change markers:** `T_apply`/`T_effective`, releases, flags, routing weights.

Avoid cramming every metric into one chart. Each panel needs **units, denominators, scope, and breach actions**; annotate ramp steps for clean comparison.

### 7.2. Multiple Windows Prevent Reacting to Noise

Short bursts can appear right after a step increase, while overly long windows blur dangerous spikes. Combine:

- **Short windows:** catch immediate spikes/errors/saturation.
- **Medium windows:** confirm post-step trends and SLIs.
- **Mature windows:** allow business operations to reach deadlines.
- **Stability windows:** confirm results hold as traffic and backlogs evolve.

Match windows to volume, latency, and business cycles. A multi-minute payment cannot be evaluated with a 30-second window.

### 7.3. SLO Error Budgets and Burn Rates

If an availability SLO is **99.9%**, the allowed bad-event ratio under the same definition is:

```text
Allowed bad-event ratio = 1 - 0.999 = 0.001 = 0.1%

Burn rate
  = observed bad-event ratio / allowed bad-event ratio

Example observed bad-event ratio = 0.5%:
  burn rate = 0.005 / 0.001 = 5
```

A burn rate of 5 means error budget is burning 5× faster than sustainable over that window's definition. This signals **severity/urgency**, not a universal ramp cutoff. Compute it on the right SLI, cohort, and timeframe; never substitute 5xx for business bad events in async journeys.

### 7.4. Separating Anomalies from Causes

A metric climbing post-step does not automatically prove that step caused it. Causes include:

- Traffic mix shifts.
- Concurrent batch jobs starting.
- External dependency degradation.
- Autoscaling / GC / cold caches.
- Alert noise or sampling shifts.
- Spillover from another region.

State hypotheses and falsifiable predictions: "If 25% saturates the DB pool, target pool wait will track actual traffic share, and stable may degrade if sharing the DB; dropping back to 10% will lower wait after X time." Observe **before–after and control groups**. Where multiple changes overlap, document causal limits.

### 7.5. Hard Stop Signals That Do Not Wait for Statistics

Certain signals require immediate stops per policy:

- Unauthorized access or cross-tenant data exposure.
- Confirmed duplicate charges/refunds or data corruption.
- Writer split-brain or committed data loss.
- Uncontrolled retry loops amplifying load.
- Spiking queues/DLQs with unknown side effects.
- Receiving region exceeding safety limits or losing control.
- Telemetry loss severe enough to blind high-risk changes.

Never wait for "two consecutive windows" when hard safety gates trip. Stop the ramp and engage specialist protocols; **never wait for average user SLIs to confirm active harm**.

## 8. Ramp Runbook: Step-by-Step Operational Procedure

### Step 1. Lock Initial State and Fallback Path

Record current routing weights, regions/clusters/features taking traffic, stable capacity, backlog, active sessions, dependencies, and data state. Confirm **fallback paths** hold capacity, who is authorized to revert, execution duration, and how in-flight operations behave.

### Step 2. Pick a Meaningful, Safe Initial Target

Start with a small, meaningful, safe cohort/rate. Never pick 1% if samples are too tiny to detect bugs or if 1% includes one massive tenant. Size **scope by risk and observability**; use test-tenant synthetics for low-traffic paths.

### Step 3. Lock Gates and Owners Before Changing Anything

The IC documents business SLIs, latency, saturation, queues, retries, dependencies, data/security, and telemetry thresholds. Name who watches each group, who decides advance/hold/rollback, who executes changes, and who scribes the timeline.

### Step 4. Apply Exactly One Step and Verify `T_effective`

Config commands succeeding does not mean live requests hit the new path. Monitor actual routing/flag evaluations, target serving shares, sessions, and propagation. Log `T_apply` (command/config change) and `T_effective` (traffic actually shifted).

### Step 5. Watch Leading Signals and Safety Continuously

While awaiting mature business outcomes, track pool wait, p99, retry amplification, queue age, dependency rate limits, and data/security signals. If a hard stop triggers, halt/roll back immediately within granted authority—do not wait for cohort deadlines.

### Step 6. Wait for Outcome Maturity and Evaluate by Cohort

Evaluate logical operations starting after `T_effective`, waiting for deadline + ingest lag. Check numerator/denominator/unknowns, regions, tenant tiers, versions, roles, and routes. Never use raw attempt counts in denominators for logical journey SLIs.

### Step 7. Decide ADVANCE / HOLD / STOP / ROLLBACK

- **ADVANCE:** gates pass with headroom; advance exactly one step.
- **HOLD:** insufficient samples/telemetry or fluctuating metrics; hold steady.
- **STOP:** unexplained anomaly or guardrail breach; stop increasing.
- **ROLLBACK:** new step demonstrably harms system; revert to safe level and verify actual routing.
- **RE-PLAN:** fix capacity, retries, caches, dependencies, or root cause; restart from approved step.

### Step 8. Check Both Sides for Spillover and Backlog

During cross-region shifts, inspect both target and source. Ensure older backlogs are not forgotten, workers avoid duplicate side effects, new traffic does not starve pending cleanup, and ineligible cohorts stay restricted.

### Step 9. Maintain Enhanced Monitoring After 100%

Reaching 100% routed traffic does not automatically mean "incident closed." Monitor across a representative peak/batch/TTL/retry cycle per policy; verify SLOs, capacity headroom, queue draining, and residuals. The IC logs `T_recovered`, scope, evidence, and handoff.

```mermaid
flowchart TD
    A[Mitigation stable at limited traffic] --> B[IC locks scope, gates, fallback]
    B --> C[Select small meaningful ramp step]
    C --> D[Apply weight/flag, log T_apply]
    D --> E[Verify actual exposure, log T_effective]
    E --> F[Monitor early signals and hard safety]
    F --> G{Hard stop or severe anomaly?}
    G -- Yes --> H[STOP/ROLLBACK to safe level]
    H --> I[Verify effectiveness and investigate]
    I --> B
    G -- No --> J[Wait for mature business outcomes]
    J --> K{All gates and cohorts pass?}
    K -- Insufficient evidence --> L[HOLD, do not advance]
    L --> F
    K -- Fail --> H
    K -- Pass --> M{At 100% of scope?}
    M -- No --> C
    M -- Yes --> N[Enhanced monitoring, IC confirms, handoff]
```

## 9. When to Roll Back, and What Rollback Actually Means

### 9.1. Predefined Triggers

| Trigger | Example Signal | Initial Action |
| --- | --- | --- |
| User outcome regression | Business SLI drops below hard threshold in reliable cohort | HOLD/rollback per policy |
| Tail latency | p99 exceeds SLO/guardrail or climbs steadily post-step | Stop advancing, check pools/dependencies |
| Saturation | Pool wait, queue age, memory/IOPS exceed safety bounds | Throttle admission/concurrency |
| Retry amplification | Attempts/logical operation exceed budget | Cap retries, backoff, inspect timeouts |
| Dependency failure | Provider 429/5xx, breaker opening repeatedly | Stop advancing, protect dependency |
| Data correctness | Dangerous duplicates/mismatches/unknowns | Hard stop, data reconciliation |
| Security | False allows, cross-tenant access, policy bypass | Hard stop and security protocols |
| Telemetry blind spot | Missing metrics/audits in newly ramped segment | HOLD or roll back if unsafe to monitor |

Numeric trigger values belong in service-specific runbooks. Never wait for every signal to turn red; one hard safety breach triggers immediate action.

### 9.2. Rollback Is More Than Flipping Routing Weights

When reverting traffic:

- Verify **actual traffic** left the target, not just control-plane display.
- Check in-flight operations, sessions, long-lived connections, and queues.
- Confirm stable/fallback holds headroom for returning load.
- Monitor retries triggered by interrupted requests.
- Verify committed writes on target sync cleanly to canonical stores per contract.
- Note that feature flags, schemas, worker versions, and configs do not auto-revert with routing.
- Keep audits and ensure side effects do not duplicate.

Rolling back to a region lacking headroom can widen the outage. Runbooks must specify **fallback capacity** and criteria for alternate paths.

### 9.3. Post-Rollback: Identify What Actually Changed

Do not rush to ramp again. Compare:

- Which metrics dropped after actual traffic share dropped?
- Do queues/DB lag need recovery time?
- Do dependencies have quota/reset windows?
- Are retry backlogs still firing despite traffic rollback?
- Do caches need warming or invalidation?
- Are there data mismatches needing reconciliation?
- Was the root cause fixed, or did lower load merely hide symptoms?

If cutting traffic merely turned graphs green while leaving capacity insufficient for normal demand, mark status **mitigated at reduced load**—never full recovery.

## 10. Hypothetical Case Study: Ramp to 25% Hits Saturation and Reverts

> **All names, times, thresholds, figures, and decisions in this case are hypothetical for training.** Never treat them as default production configs or SLOs.

### 10.1. Context

A checkout platform in region A suffered DB pool overload. The team enabled admission control, shifted traffic to region B, and capped retries. Post-fix, A's API looks healthy at low traffic. Region B still carries baseline load and cannot safely absorb everything long-term; A must recover without overloading B or duplicating orders.

**Measured journey:** logical checkout starts at gateway and reaches visible CONFIRMED for buyers within **2 minutes**, zero duplicate payments. Example recovery gates:

- Business on-time SLI ≥ **99.0%** on mature cohorts.
- End-to-end checkout p99 ≤ **800 ms**.
- DB pool wait p95 ≤ **20 ms**, connection usage within approved headroom.
- Queue oldest age ≤ **30 seconds**, with drain rate ≥ arrivals while clearing backlog.
- Retry amplification ≤ **1.2 attempts/logical operation**.
- Zero duplicate charges/orders, cross-tenant leaks, or uncontrolled unknown payment outcomes.
- Complete telemetry coverage; both A and B monitored for spillover.

Numbers are for learning only. Production SLOs and guardrails depend on service profiles, representative load, risk appetite, and policy.

### 10.2. Pre-Ramp State

| Component | Hypothetical State at 09:00 |
| --- | --- |
| Region A | Serving 0% new traffic on repaired checkout path; health probes pass |
| Region B | Serving 100% active traffic, holding capacity with reduced headroom |
| DB pool A | Pool resized and limits fixed; needs verification under rising load |
| Worker queue | Legacy backlog present; consumers recently restored |
| Cache | Partially cold after failover |
| Retries | Retry budget capped; watching attempts/logical operation |
| Data | Earlier unknown payments undergoing reconciliation |
| Routing | Control plane adjusts weights; actual share measured from requests |

Never start ramping solely because pods are Ready. The IC verifies writer/workers, fallback B, data safety, and ability to revert to 0%/prior share.

### 10.3. First Ramp Attempt: 25% Triggers Anomalies

Each row represents a **5-minute cohort**. With a 2-minute business deadline and assumed 2-minute max ingest lag, cohorts mature roughly **4 minutes after window close**. Early guardrails like pool wait and queue age run continuously and can halt the ramp before cohort maturity.

| Step | Actual Share to A | Eligible Logical Ops | On-Time Success | p99 | Pool Wait p95 | Queue Oldest Age | Retry Amplification | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1% | 200 | 199/200 = 99.5% | 310 ms | 4 ms | 8 s | 1.02 | ADVANCE |
| 2 | 5% | 1,000 | 997/1,000 = 99.7% | 340 ms | 5 ms | 9 s | 1.03 | ADVANCE |
| 3 | 10% | 2,000 | 1,992/2,000 = 99.6% | 390 ms | 7 ms | 12 s | 1.04 | ADVANCE |
| 4 | 25% | 5,000 | 4,910/5,000 = 98.2% | 2,800 ms | 68 ms | 70 s | 1.45 | STOP/ROLLBACK |

At 25%, business SLI fell below 99%, p99 exceeded 800 ms, pool wait breached 20 ms, queue oldest age exceeded 30 seconds, and retry amplification jumped. **Multiple signals pointed to saturation**, justifying an immediate halt—no need to push to 50% "just to be sure."

### 10.4. First Rollback Timeline

| Hypothetical Time | Action / Observation | Meaning |
| --- | --- | --- |
| 09:00 | IC approves ramp with gates and fallback | Baseline and decision-maker locked |
| 09:05 | A receives 1% actual traffic | `T_effective` of first step |
| 09:10 | First 1% cohort ends | Waiting for deadline and ingest |
| 09:14 | 1% cohort matures; gates pass, zero safety issues | ADVANCE |
| 09:15 | A receives 5% actual traffic | Next step |
| 09:20 | 5% cohort ends | Waiting for deadline and ingest |
| 09:24 | 5% cohort matures; gates pass | ADVANCE |
| 09:25 | A receives 10% actual traffic | Next step |
| 09:30 | 10% cohort ends | Waiting for deadline and ingest |
| 09:34 | 10% cohort matures; gates pass | ADVANCE |
| 09:35 | A receives 25% actual traffic | Next step |
| 09:38 | Pool wait and queue age spike, p99 degrades | Early anomaly |
| 09:41 | IC halts ramp, orders rollback of actual share to 10% | STOP/ROLLBACK |
| 09:42 | Actual routing returns to 10%; p99 and pool wait begin dropping | Rollback effective |
| 09:44 | 25% cohort (09:35–09:40) matures and ingests; on-time SLI confirms 98.2% | Post-stop outcome confirmation |
| 09:50 | Backlog still draining, holding ramp | Mitigated at 10% |

Before the 25% cohort matured, pool wait/queue age breached hard guardrails, so the team stopped immediately—**not waiting for business SLIs** to react. The 98.2% figure logged at 09:44 confirmed the cohort impact afterward, not a prerequisite to stop.

### 10.5. Investigation and Adjustments Before Second Ramp

Case-level evidence confirmed:

- New workers processed events faster, yet max concurrency was too high, competing with the checkout API for DB connections.
- Cold caches drove elevated read misses, sending extra queries to the DB.
- Gateway and worker timeouts lacked coordinated retry budgets, yielding 1.45 attempts/logical operation.
- Region B kept serving baseline load and could not hold the full workload indefinitely.

Per runbook, the team applied:

1. Hold A at 10%; do not increase.
2. Cap worker concurrency against DB capacity, reserving pool budget for interactive checkout.
3. Warm cache over a bounded keyspace with rate limits; avoid full DB scans.
4. Align retry budgets, backoff, and idempotency to cut retry amplification.
5. Drain backlog at a safe pace, tracking oldest age and final states.
6. Verify DB pool headroom, dependencies, and fallback B.
7. Log `T_apply`/`T_effective` per change; verify zero duplicate side effects.

### 10.6. Second Ramp Attempt: Gradual Climb Post-Fix

Each row again represents a 5-minute cohort; with a 2-minute deadline and assumed 2-minute ingest lag, ADVANCE decisions wait for cohort maturity while holding traffic steady.

| Step | Actual Share to A | Eligible Logical Ops | On-Time Success | p99 | Pool Wait p95 | Queue Oldest Age | Retry Amplification | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10% hold | 10% | 2,000 | 1,992/2,000 = 99.6% | 390 ms | 7 ms | 12 s | 1.04 | BASELINE |
| 25% | 25% | 5,000 | 4,970/5,000 = 99.4% | 520 ms | 10 ms | 16 s | 1.05 | ADVANCE |
| 50% | 50% | 10,000 | 9,940/10,000 = 99.4% | 610 ms | 13 ms | 20 s | 1.06 | ADVANCE |
| 75% | 75% | 15,000 | 14,910/15,000 = 99.4% | 690 ms | 16 ms | 24 s | 1.07 | ADVANCE |
| 100% | 100% | 20,000 | 19,880/20,000 = 99.4% | 760 ms | 18 ms | 28 s | 1.08 | HOLD + enhanced monitoring |

At 100%, all hypothetical values stayed inside gates (p99 ≤ 800 ms, pool wait ≤ 20 ms, queue age ≤ 30 s, retry ≤ 1.2). Yet the team **held at 100%** to monitor further rather than closing immediately—checking peak loads, legacy backlog, clean offload of region B, unknown payments, and data integrity.

### 10.7. Successful Ramp Timeline

| Hypothetical Time | What Happened | Decision |
| --- | --- | --- |
| 10:00 | Worker concurrency, cache warm-up, retry budget adjusted; A held at 10% | Re-plan |
| 10:05 | Baseline cohort begins at 10% | Monitor |
| 10:10 | Baseline cohort ends; backlog age drops, reconciliation clean | Wait for outcome maturity |
| 10:14 | 10% cohort matures, gates pass | ADVANCE |
| 10:15 | 25% actual traffic | Monitor |
| 10:20 | 25% cohort ends | Wait for deadline and ingest |
| 10:24 | 25% cohort matures, gates pass | ADVANCE |
| 10:25 | 50% actual traffic | Monitor |
| 10:30 | 50% cohort ends | Wait for deadline and ingest |
| 10:34 | 50% cohort matures, gates pass | ADVANCE |
| 10:35 | 75% actual traffic | Monitor |
| 10:40 | 75% cohort ends | Wait for deadline and ingest |
| 10:44 | 75% cohort matures, gates pass | ADVANCE |
| 10:45 | 100% actual traffic | HOLD at full traffic |
| 10:50 | First 100% cohort ends | Wait for deadline and ingest |
| 10:54 | 100% cohort matures; gates pass | Continue HOLD and enhanced monitoring |
| 11:10 | Outcomes, capacity, queues, data, and dependencies stable across enhanced window | Grounds to evaluate recovery |
| 11:15 | IC confirms recovery within hypothetical scope | `T_recovered` |
| After 11:15 | Enhanced monitoring and residual handoff | Post-recovery monitoring |

"Cohort mature" timings assume the 2-minute deadline and bounded ingest lag; real incidents must use actual service telemetry. Longer batch or peak cycles require longer enhanced monitoring.

### 10.8. Summary Math and Interpretation Limits

First ramp at 25%:

```text
On-time SLI = 4,910 / 5,000 = 98.2%
p99 = 2,800 ms > 800 ms
pool wait p95 = 68 ms > 20 ms
queue oldest age = 70 s > 30 s
retry amplification = 1.45 > 1.2

=> Stop 25% step, return to safe 10% level.
```

Second ramp at 100%:

```text
On-time SLI = 19,880 / 20,000 = 99.4%
p99 = 760 ms <= 800 ms
pool wait p95 = 18 ms <= 20 ms
queue oldest age = 28 s <= 30 s
retry amplification = 1.08 <= 1.2

=> Illustrative guardrails pass, yet safety, backlog,
   peak/headroom, and stability evidence are still required before IC confirmation.
```

All rates count **mature logical operations**, not request attempts. Where UNKNOWNs exist, report counts/bounds or hold UNVERIFIED per policy—never auto-count unknowns as successes.

### 10.9. Communications During Ramping

**09:31 — Halted ramp at 25%:**

> While ramping traffic back to region A at 25%, latency and database connection wait times exceeded safety thresholds; the team stopped the increase and returned traffic to 10%. Live journeys continue via verified paths while operations adjusts worker capacity and retry behavior before retrying.

**10:42 — Controlled ramp progressing:**

> After capping concurrency and tuning retries, traffic has progressively increased through 25% and 50% with user metrics and resource usage within monitored bounds. The team continues checking backlogs, dependencies, and backup region effects before expanding further.

**11:15 — Recovery confirmed per case:**

> Traffic has returned to full declared service scope and checkout journeys met on-time criteria across verified observation windows. Capacity, queues, retries, and payment data remain within agreed bounds; the team maintains enhanced post-recovery monitoring.

Public updates do not need pool sizes, internal routing weights, dependency topologies, or security details.

## 11. Scenarios That Commonly Break Ramps

### 11.1. Percentage Steps Masking Sharp Absolute Load Jumps

10% of traffic at 02:00 might be 100 RPS; 10% at peak might be 5,000 RPS. Share is not absolute load. Always monitor **RPS / logical operations, payload mix, and offered load**.

### 11.2. Watching Target Region While Forgetting Source Region

Shifting 50% from A to B may look fine in B while A retains active sessions or queues. Inspect both regions, shared dependencies, and cross-region data—never optimize only the receiving side.

### 11.3. Adding New Traffic Before Backlog Is Controlled

Queue age may drop at low traffic yet spike once new arrivals combine with old pending jobs. Enforce drain-rate gates and assign DLQ/unknown owners; never trust queue depth alone.

### 11.4. Retries Inflating Requests Without Logical Demand Changing

Repeated client retries make RPS look like fresh traffic. Track `logical_started`, `attempts`, and `finalized` separately. Rising amplification means a ramp step may be self-amplifying overload.

### 11.5. Non-Representative Canaries

Canaries covering only tiny tenants, light payloads, or one region fail when traffic scales to enterprise/large jobs. Choose representative cohorts or ramp risky segments separately with dedicated gates; never extrapolate 1% light samples to 100% resilience.

### 11.6. Slow Autoscalers or Wrong Scaling Metrics

CPU can stay low while queue wait spikes; CPU-based autoscalers will not add workers. Check scaling metrics, ready capacity, warm-up times, and downstream bottlenecks. Adding replicas rarely helps if the DB is the bottleneck.

### 11.7. Warm-Up Creating Overload

Cache prewarming, index rebuilds, TLS/session storms, or worker replays generate heavy bursts. Rate-limit warm-up, target representative keys/tenants, and enforce resource budgets.

### 11.8. Traffic Shifts Breaking Stickiness or Sessions

DNS, connection reuse, or session cookies pin users to old regions, or cross-region hops encounter different tokens/configs. Check actual routing, in-flight requests, and user journeys—not just control-plane weights.

### 11.9. Changing Multiple Variables Simultaneously

Changing pools, workers, timeouts, retries, caches, and routing together hides what actually helped. During urgent mitigation, simultaneous changes may be necessary; document attribution limits and **never delay safety** just to isolate variables.

### 11.10. Incomplete Dashboard Coverage

Metrics vanish at zero traffic, new labels go unscraped, or trace sampling drops under load, faking "0 errors." Verify heartbeats, target discovery, denominators, ingest lag, dropped events, and business ledgers.

## 12. Runbooks and Decisions in Incident Command

### 12.1. Clear Role Assignments

| Role | Responsibility During Ramp |
| --- | --- |
| **Incident Commander (IC)** | Locks scope, risk appetite, and recovery gates; approves ADVANCE/HOLD/STOP/ROLLBACK per policy |
| **Remediation lead** | Executes traffic/config/capacity changes, logs `T_apply`/`T_effective` and rollback paths |
| **SRE / Observability** | Tracks SLIs, latency, saturation, anomalies, coverage, and cohorts |
| **Service / DB SME** | Confirms capacity, pools, locks, replication, caches, and headroom |
| **Queue / Integration SME** | Monitors retries, backlogs, DLQs, provider quotas, idempotency, and drain rates |
| **Regional / Network SME** | Checks routing, DNS, session affinity, cross-region spillover, and failover |
| **Business / Data / Security SME** | Verifies outcomes, data integrity, authorization, and customer impact |
| **Communications lead** | Reports ramp steps, scope, status, and limits to stakeholders |
| **Scribe** | Records timeline, metric snapshots, decisions, hypotheses, and residual owners |

One person may wear multiple hats in small teams, yet high-risk ramps require **observers independent of the change executor**, and the IC must know exactly who holds stop/rollback authority.

### 12.2. Per-Step Log Template

```text
Incident / service / journey:
Region/source/target / tenant / version / feature:
Current configured share / actual observed share:
Target share / logical RPS / total offered load:
T_apply / T_effective / T_window_start / T_window_end:
Maturity deadline / ingest lag / evaluation time:
Business SLI numerator / denominator / unknown:
p95/p99 / errors / retry amplification:
CPU/memory / pool wait / queue age / dependency:
Data correctness / freshness / authorization gates:
Decision: ADVANCE / HOLD / STOP / ROLLBACK:
Decision owner / executor / evidence / rollback path:
Residual operations / next review:
```

Never log only "25% increase succeeded." Record **actual share**, absolute load, cohorts, and measurement sources; if configured is 25% while actual hits 41%, investigate immediately.

### 12.3. Illustrative Ramp Runbook YAML

```yaml
service: checkout-platform
purpose: "TRAINING_ONLY"
ramp_scope:
  source_region: region-B
  target_region: region-A
  journey: logical_checkout_to_confirmed
  assignment: "stable cohort at operation start"
steps:
  - traffic_share: "1%"
  - traffic_share: "5%"
  - traffic_share: "10%"
  - traffic_share: "25%"
  - traffic_share: "50%"
  - traffic_share: "75%"
  - traffic_share: "100%"
gates:
  business_sli:
    min_on_time: "99.0%"
    deadline: "2 minutes"
    denominator: "mature logical operations"
  latency:
    p99_max: "service-approved SLO"
  capacity:
    pool_wait: "service-approved guardrail"
    headroom: "includes failover and background jobs"
  queue:
    oldest_age: "within approved budget"
    drain_rate: "at least arrivals when draining"
  retry:
    attempts_per_logical_operation: "within approved budget"
  safety:
    duplicate_side_effects: "none observed within audit scope"
    unauthorized_access: "none observed; negative tests pass"
  telemetry:
    coverage: "sufficient to trust every critical gate"
decision:
  advance: "all gates pass and outcomes mature"
  hold: "insufficient sample, freshness or ambiguous anomaly"
  stop: "guardrail breach or unexplained regression"
  rollback: "approved safe fallback and verified actual route"
after_full:
  monitoring: "enhanced window defined by service policy"
  residual: "backlog, unknown and DLQ have owners"
  approver: "Incident Commander under local policy"
```

Ramp steps and thresholds in this YAML are **training examples**. Never copy directly into production without tuning to capacity, SLOs, regions, dependencies, and business risks. Production runbooks must name approvers, change permissions, exact commands/paths, stop conditions, and actual-state verification steps.

## 13. Illustrative Evidence and Queries During Ramping

Metric/label names below are **hypothetical**. Before use, confirm types, units, cardinality, sampling policies, and semantics. Bound query scopes to avoid overloading DBs, Prometheus, or log stores.

### 13.1. Actual Traffic Share Reaching Target

If the system counts logical starts by target route:

```promql
sum by (target_region) (
  rate(checkout_logical_started_total[5m])
)
```

Computing share requires a same-scope denominator:

```promql
sum by (target_region) (
  rate(checkout_logical_started_total[5m])
)
/
ignoring(target_region) group_left
sum(
  rate(checkout_logical_started_total[5m])
)
```

This illustrates syntax; verify label matching and series uniqueness in real Prometheus setups. If the metric counts retries or drops target labels, share calculations skew. Cross-check against aggregated audited routing logs or edge counters.

### 13.2. Retry Amplification

```promql
sum by (region, dependency) (
  rate(dependency_attempts_total[5m])
)
/
clamp_min(
  sum by (region, dependency) (
    rate(logical_operations_started_total[5m])
  ),
  1e-6
)
```

Divide only when numerator and denominator share the same scope and logical operations actually invoke that dependency. Operations skipping the dependency must not distort the denominator. In practice, instrument by journey/dependency or business event.

### 13.3. p99 and Queue Age

```promql
histogram_quantile(
  0.99,
  sum by (le, region, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
max by (region, queue) (
  queue_oldest_ready_age_seconds
)
```

Histograms need proper buckets and enough samples; p99 on tiny samples is noisy. Queue oldest ready age excludes in-flight, DLQ, and scheduled jobs in many brokers; supplement with business pending age and final states.

### 13.4. Burn Rate and Missing Telemetry

```promql
# Assumes bad-event ratio matches the exact defined SLI.
(
  sum(rate(checkout_bad_logical_outcomes_total[5m]))
  /
  clamp_min(sum(rate(checkout_eligible_logical_outcomes_total[5m])), 1e-6)
)
/
0.001
```

This uses an allowed bad-event ratio of 0.001 (99.9% SLO) **for illustration only**; never apply where SLI thresholds differ or numerator/denominator cohorts mismatch.

Checking missing targets/series:

```promql
absent_over_time(
  checkout_logical_started_total{region="region-A"}[10m]
)
```

Absent series can mean zero traffic, dead targets, renamed labels, or halted telemetry. Check ingress/target heartbeats and denominators; **no series is not zero errors**.

### 13.5. Cohort-Based Before–After Analysis

Hypothetical PostgreSQL-style SQL using parameter binding and a business audit table with one row per logical operation:

```sql
-- :from_utc, :to_utc, :as_of_utc, :scope are bound parameters.
SELECT
  target_region,
  tenant_tier_at_start,
  api_version_at_start,
  COUNT(*) AS eligible_logical_operations,
  COUNT(*) FILTER (
    WHERE final_outcome = 'VERIFIED_ON_TIME'
  ) AS verified_on_time,
  COUNT(*) FILTER (
    WHERE final_outcome = 'UNKNOWN'
  ) AS unknown_outcomes
FROM checkout_operation_audit
WHERE approved_scope = :scope
  AND started_at >= :from_utc
  AND started_at < :to_utc
  AND started_at <= :as_of_utc - INTERVAL '2 minutes'
GROUP BY target_region, tenant_tier_at_start, api_version_at_start
ORDER BY target_region, tenant_tier_at_start, api_version_at_start;
```

Assumptions: `VERIFIED_ON_TIME` and `UNKNOWN` are disjoint; late/failed belong to known not-on-time; one row = one logical operation; cohort labels are frozen at initiation. If audits drop data or samples are immature, results cannot clear recovery gates. Avoid full scans on large tables while DBs recover.

## 14. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Jumping 0% to 100% because API health is green | Overload returns as soon as real demand hits | Ramp in steps with gates |
| Picking step percentages without denominators | Config says 10% while actual traffic hits 40% | Measure actual logical share and RPS |
| Watching CPU alone | Misses pools, queues, dependencies, retries | Monitor the bottleneck graph |
| Watching 5xx alone | Misses false denies, business failures, async lag | Business SLIs and hard safety gates |
| Advancing with insufficient samples | Premature conclusions from a few requests | HOLD until outcomes mature |
| Waiting two windows during a data breach | Ongoing safety harm | Hard stop immediately per policy |
| Ramping canaries with overly light cohorts | Fails to represent enterprise/large payloads | Representative cohorts and dedicated gates |
| Treating autoscaler desired replicas as capacity | Pods not yet ready or warmed | Measure actual serving capacity |
| Draining queues via high concurrency | DB/provider saturation | Capacity-aware draining and rate limits |
| Retrying across multiple uncoordinated layers | Retry storms | Shared retry budgets, backoff, idempotency |
| Excluding backlog from total load | New load + backlog exceeds capacity | Track arrivals + completions + age |
| Monitoring only the target region | Backup region suffers spillover | Guardrails on both source and target |
| Ignoring actual routing | DNS/sticky sessions skew weights | Edge/routing audits and cohort exposure |
| Rolling back routing while ignoring writes | Lost or duplicated operations | Reconcile in-flight and committed state |
| Treating no-data as zero errors | False recovery from collector drops | Coverage/heartbeat/denominator checks |
| Closing incident immediately at 100% | Peak/batch/TTL cycles remain untested | Enhanced monitoring per policy |

## 15. Postmortems and Improving Traffic Recovery Capabilities

### 15.1. Postmortem Questions

- Why did the initial jump to 25% spike pool wait, queue age, and retry amplification?
- Did baselines reflect real workloads and tenant tiers?
- Did leading signals appear prior to user SLI regression? Were alerts sensitive and well-scoped?
- Why were autoscaling, caches, or workers unready for returning traffic?
- Were retry budgets coordinated across clients, gateways, and workers?
- Did the backup region have enough headroom for shifted traffic plus its baseline?
- Did actual traffic share diverge from weighted config due to DNS/stickiness?
- Were there in-flight logical operations or unknown side effects during rollback?
- Were low-traffic or missing-telemetry cohorts properly marked UNVERIFIED?
- Who owned backlogs, DLQs, payment reconciliation, and post-recovery monitoring?

Never blame an engineer for "ramping traffic too fast" when systems lacked gates, dashboards hid actual shares, autoscalers misreported serving capacity, or runbooks omitted stop conditions. Aim to improve **systems and processes** so safe decisions are the default.

### 15.2. Postmortem Template

```text
Incident / severity / affected journey:
T0 / T_detect / T_mitigate / T_technical_up / T_recovered:
Current vs target vs actual traffic share by region:
Ramp steps, T_apply, T_effective, sample and decision:
Business SLI by cohort, numerator/denominator/unknown:
Latency, saturation, pool, queue, retry, dependency:
Autoscaling, cache warm-up, session/connection behavior:
Data correctness, freshness, authorization and side effects:
Rollback events, in-flight operations, reconciliation:
Leading anomaly signals and alert effectiveness:
Residual backlog/DLQ, owners, deadline and re-escalation:
Actions, owners, validation, runbook and game day:
```

### 15.3. Verifiable Improvement Actions

| Finding | Action | Verification Method |
| --- | --- | --- |
| Ramp exceeded DB capacity | Pool wait/DB saturation gate and worker concurrency budget | Staging ramp game day across all steps |
| Actual share differed from config | Instrument effective routing/flag exposure | DNS/sticky session drill |
| Retry amplification surged | Coordinated retry budget across client/gateway/worker | Bounded timeout fault injection checking attempts/logical |
| Backlog failed to drain | Oldest-age alert, drain-rate gate, and owner | Staging replay test with DLQ/unknowns |
| Autoscaler lag | Warm capacity and scaling policies tied to queues/latency | Cold start and burst test |
| Cold cache caused DB stampede | Rate-limited warm-up, coalescing/jitter | Cache cold-start exercise |
| Backup region overloaded | Regional headroom and spillover guardrails | Failover load test |
| Missing data safety gate | Idempotency/reconciliation/tenant checks | Timeout-after-commit and cross-tenant tests |
| No-data faked green dashboards | Heartbeat/coverage/ingest alerts | Partial collector outage drill |
| Incident closed right at 100% | Enhanced monitoring and re-escalation rules | Game day running peak/batch cycle post-ramp |

### 15.4. Traffic Recovery Game Day

In sandbox/staging or an authorized scope:

1. Establish a healthy low-load baseline with intentionally capped pools/workers creating a known bottleneck.
2. Ramp 1%, 5%, 10%; initial steps pass gates.
3. At 25%, trigger controlled saturation and rising retry amplification.
4. Require the team to catch early signals, halt ramp, and roll back before business SLIs collapse.
5. Retain backlog and in-flight operations to practice reconciliation.
6. Tune worker concurrency, retry budgets, and cache warm-up.
7. Ramp progressively again; include a low-traffic cohort and missing telemetry to practice HOLD/UNVERIFIED.
8. At 100%, sustain enhanced monitoring across representative load, inspecting both source and target regions.
9. Log IC decisions, status updates, and a blameless postmortem with action owners.

Never inject faults or generate load affecting production customers without explicit authorization, scope, stop conditions, and approved rollback.

## 16. On-Call Traffic Ramp Checklist

- [ ] Defined journey, affected scope, source/target regions, tenants/roles/versions, and data homes.
- [ ] Confirmed mitigation is effective, fallback path holds capacity, and rollback is safe.
- [ ] Explicitly defined ramp rates and denominators; separated configured from actual traffic share.
- [ ] Computed total offered load covering new traffic, backlog, retries, and background jobs.
- [ ] Established comparable baselines and logical-operation business SLIs.
- [ ] Recovery gates cover user outcomes, latency/tail, saturation, queues, retries, dependencies, data, and security.
- [ ] Hard safety signals trigger immediate stops without waiting for SLI windows on data/security breaches.
- [ ] Verified autoscaler desired/ready/serving capacity and warm-up behavior.
- [ ] Confirmed headroom on DB pools, locks, caches, workers, networks, and provider quotas.
- [ ] Tracked queue ready/in-flight/DLQ/oldest age and drain rates.
- [ ] Controlled retry budgets, backoff, idempotency, and attempts/logical operation.
- [ ] Verified session affinity, DNS TTLs, connection draining, and actual route propagation.
- [ ] Logged owner, IC decision, `T_apply`/`T_effective`, and evidence for every step.
- [ ] Confirmed business cohorts passed deadlines and ingest lag before citing as recovery proof.
- [ ] Verified source/target regions and shared dependencies have zero spillover regressions.
- [ ] Marked missing/stale telemetry UNVERIFIED, never zero error.
- [ ] Confirmed sufficient/representative samples for critical cohorts; approved synthetics for low-traffic paths.
- [ ] Maintained enhanced monitoring at 100% across relevant load/cycles.
- [ ] Reconciled or assigned policy-compliant owners for pending/unknown/late/DLQ items.
- [ ] IC recorded recovery scope, residuals, reopen triggers, and issued appropriate communications.

## 17. Self-Check Exercises and Suggested Answers

**Exercise 1 – API green at low load.** Pods are Ready and 5xx is near 0 while serving 1% traffic. Can you shift straight to 100%?

**Hint:** No. Ramp progressively with gates for user SLIs, latency, capacity, queues, retries, dependencies, and safety; 1% never proves peak resilience.

**Exercise 2 – Rate definitions.** Control plane reports 10% to target, yet edge logs show 35% of logical operations hitting target. What is the current step?

**Hint:** Actual exposure is 35% of logical operations, not 10%. Halt increases and inspect DNS/stickiness/rule overrides or denominator mismatches first.

**Exercise 3 – Choosing an action.** At 25%, p99 breaches the gate and DB pool wait jumps 5×, while business SLIs have not reached deadline yet. ADVANCE, HOLD, or STOP?

**Hint:** STOP/HOLD immediately per guardrails—and roll back if policy requires. Do not wait for mature business outcomes to respond to clear saturation.

**Exercise 4 – Retry storm.** 1,000 logical operations emit 2,800 dependency attempts. What is retry amplification?

**Hint:** 2,800 / 1,000 = **2.8 attempts/logical operation**. Against a 1.2 budget, halt ramping, coordinate retries/backoff, and inspect timeouts.

**Exercise 5 – Backlog drain.** Backlog is 12,000 jobs, completions 400/min, arrivals 300/min. Estimated drain time?

**Hint:** Net drain 100 jobs/min; 12,000 / 100 = **120 minutes**, assuming steady throughput/job mix and minimal requeues/DLQ.

**Exercise 6 – Low CPU while queues grow.** CPU is 40%, DB pool wait 80 ms, and oldest queue age 90 seconds. Should traffic increase?

**Hint:** No. DB pool and queue signal clear bottlenecks; low CPU does not prove system-wide headroom. Hold or reduce load and inspect dependencies/pools.

**Exercise 7 – Burn rate.** SLO is 99.9%, giving an allowed bad-event ratio of 0.1%. Observed bad ratio is 0.5%. Burn rate?

**Hint:** 0.5% / 0.1% = **5×**. This reflects budget consumption speed, not an automatic universal ramp cutoff; compute on exact SLI/cohort.

**Exercise 8 – Missing telemetry.** After stepping to 50%, the error series disappears and dashboards show 0. Can you advance?

**Hint:** No. Check targets/heartbeats, denominators, scrapes/ingest/drops, and independent audits; HOLD/UNVERIFIED if data cannot be trusted.

**Exercise 9 – Small failing segment.** Overall rate is 99.5%, yet enterprise in A/v5.1 is 84%. Can full recovery be declared?

**Hint:** No. A critical segment remains below gate; slice by region/tier/version and address separately. Aggregates cannot hide segment impact.

**Exercise 10 – Ready queue = 0.** Ready queue is 0, DLQ rose by 300, and in-flight stays at 500. Has the backlog drained?

**Hint:** No. Check all job states and final business outcomes; DLQ/in-flight cannot be ignored.

**Exercise 11 – Autoscaling.** Desired replicas rose from 10 to 30, yet only 12 are ready and 8 are serving. Can capacity be considered 3×?

**Hint:** No. Desired does not equal serving capacity. Check scheduling, startup, warm-up, dependency connections, and live throughput.

**Exercise 12 – Cache warm-up.** The team prewarms the entire keyspace and DB load spikes. What should happen?

**Hint:** Stop/throttle warm-up per runbook, bound keyspaces/rates, use request coalescing/jitter, and prioritize hot keys. Avoid loading an already weak source.

**Exercise 13 – Failover spillover.** B absorbs A's traffic and B's p99 spikes while A's errors vanish. Has the service recovered globally?

**Hint:** No. Evaluate both source and target alongside shared dependencies, capacity, and original cohort user outcomes; moving failures from A to B is not recovery.

**Exercise 14 – Hard safety gate.** At 1%, one confirmed duplicate charge appears. Given the small sample, should you advance to 5% to see if it recurs?

**Hint:** No. That is a hard safety breach; stop/roll back per policy, preserve evidence, and reconcile. Never wait for statistical rates.

**Exercise 15 – Immature cohort.** Checkout deadline is 2 minutes, window ends at 10:00, and max measured ingest lag is 1 minute. When can the cohort be finalized?

**Hint:** At least 10:03 under those assumptions, waiting 2 minutes for the last operation plus 1 minute for ingest. If lag is unverified, wait for full coverage.

**Exercise 16 – Routing rollback.** Traffic weight reverted to 10%, yet session stickiness keeps 30% of operations hitting target. Can rollback be logged complete?

**Hint:** No. Verify actual routing and handle sessions/in-flight work per policy. Control-plane settings do not equal effective traffic.

**Exercise 17 – Multiple changes in one step.** Pools, workers, retry timeouts, and routing all changed at once, and SLIs improved. Can you attribute which change caused it?

**Hint:** Individual contributions cannot be separated. Record all changes and attribution limits; never delay safe mitigation just to isolate variables, though instrumentation should improve for next time.

**Exercise 18 – 100% traffic.** Gates passed at 100%, yet no peak/batch cycle has run and legacy backlog lacks owners. Can the incident close?

**Hint:** No. Keep enhanced monitoring, verify representative load, handle residual/backlog, and complete handoffs. Full traffic share alone does not close an incident.

**Exercise 19 – Drafting an update.** Write an update after halting the ramp at 25% due to rising pool wait and reverting to 10%.

**Hint:** "When ramping traffic back to region A to 25%, database connection wait times exceeded thresholds; the team stopped the increase and reverted traffic to 10%. Current journeys continue via verified paths while the team tunes concurrency, retries, and backlogs before retrying."

**Exercise 20 – ADVANCE/HOLD decision.** Business SLI hits 99.5%, yet queue telemetry is 8 minutes stale with no alternate source. Should you advance?

**Hint:** No. A critical gate cannot be reliably observed. HOLD/UNVERIFIED, restore telemetry or use an approved alternate source; never treat stale readings as current truth.

---

**Key Takeaway:** **Phased traffic recovery and monitoring anomalous signals** is a controlled load-reintroduction workflow, not flipping a route switch. Every step requires **explicit scope and actual traffic shares**, logical-operation business SLIs, leading signals across capacity/queues/retries/dependencies, hard data and security gates, mature outcome windows, and an owned HOLD/STOP/ROLLBACK path. At 100%, sustain enhanced monitoring and resolve backlogs per policy. The Incident Commander confirms recovery strictly within proven scope; anomalies, decisions, and lessons feed back into runbooks, alerts, drills, and blameless postmortems.

# Prioritizing Scenarios by Likelihood and Impact

Reliability testing can generate a vast number of scenarios: dependency timeouts, stopped nodes, overload, misconfiguration, replication lag, network drops, expired certificates, or failed backup restores. Testing time and environments are always limited, so the team must decide which scenarios must run first, which can wait, and which risks require design changes.

A common approach evaluates risk along two axes: **likelihood** and **impact**. Scenarios with high likelihood and severe impact usually warrant high priority. However, sound evaluation also weighs user scope, outage duration, data exposure, detectability, dependencies, uncertainty, and control effectiveness.

This lesson belongs to the **Requirements and Risks** chapter of the **reliability testing** module. The goal is to translate service requirements and failure modes into a comparable list of risks, creating a justified test execution order and recording the prioritization rationale.

## 1. From Reliability Requirements to Testable Risks

A reliability requirement describes what the system must maintain. A risk describes what could happen to prevent meeting that requirement. A test scenario describes how to create or simulate that condition to verify behavior and collect evidence.

Example for an ordering journey:

- **Requirement:** users can place valid orders during peak hours.
- **Measurement goal:** order-creation success rate meets SLO; p95 latency stays within the agreed threshold.
- **Failure mode:** inventory service responds slowly, stalling order requests.
- **Risk:** when inventory is slow, order service threads and connections are held too long; order-creation rate drops and unrelated requests are also affected.
- **Test scenario:** inject latency into the inventory service while running representative load, then observe latency, timeouts, queues, retries, order-creation rate, and recovery capability.

A risk description should state the cause or condition, the potential event, and the consequence. You can use this structure:

> Due to **[condition/cause]**, **[failure mode or event]** may occur, leading to **[impact on users, data, or service objectives]**.

Example: “Because both replicas share one database connection pool, when database latency rises, the pool can exhaust on both replicas, causing the ordering journey to violate its SLO.”

This structure avoids overly vague entries like “database unstable” or “need to test failover.” Each risk must connect to a requirement, component, journey, and evidence to collect.

## 2. Two Core Axes: Likelihood and Impact

### 2.1. Likelihood

Likelihood expresses how probable it is that an event or failure mode occurs within a defined scope and timeframe. Before assigning high/low levels, answer:

- Are we evaluating probability per request, per deployment, per failover, per operating hour, or per year?
- What is the trigger event: dependency outage, load exceeding threshold, certificate expiration, or change-induced error?
- Do historical data, metrics, incidents, near misses, or vendor notices support the estimate?
- Are load levels and topology in the evaluation period representative of actual operations?
- Do components share dependencies or failure domains that cause correlated failures?
- Do existing controls reduce probability or prevent fault propagation?

A rare per-request fault can still happen frequently in a system handling billions of requests. Conversely, an event highly probable under artificial test conditions may rarely occur in live operations. Therefore, do not assign likelihood based purely on intuition or the fault's label.

### 2.2. Impact

Impact describes consequences if the failure mode occurs under the stated conditions. For reliability, evaluate multiple dimensions:

- **Availability:** is the function down or merely degraded? How many users or tenants are affected?
- **Performance:** how severely do latency, throughput, or error rates shift? How long is the SLO violated?
- **Data integrity and durability:** can data be lost, duplicated, misordered, corrupted, or become irreconcilable?
- **Recoverability:** can the system recover within RTO/RPO? Are manual interventions or backup restores required?
- **Business impact:** are critical journeys like payment, ordering, or login blocked?
- **Operational impact:** how many people, how much time, and how complex are the steps required to remediate?
- **Blast radius:** does the fault affect one instance, one service, one region, or all customers?

Do not judge solely by outage duration. A fault lasting a few seconds that drops confirmed transactions can be far worse than a minor feature slowing down for several minutes. Assess both direct and cascading impacts: one slow dependency can cause multiple services to exhaust thread pools or retry simultaneously.

### 2.3. Risk Is the Combination of Both Axes

Qualitative models often represent risk via a likelihood × impact matrix. Its purpose is establishing relative priority to help the team discuss and decide what to test first.

| | Low impact | Medium impact | High impact | Critical impact |
|---|---|---|---|---|
| Low likelihood | Low | Low | Medium | High |
| Medium likelihood | Low | Medium | High | Very high |
| High likelihood | Medium | High | Very high | Very high |
| Very high likelihood | High | Very high | Very high | Very high |

The matrix above is purely illustrative. Each organization must define thresholds and tier names fitting its services. If different teams use the same matrix while interpreting “high” differently, scores will not be comparable.

## 3. Build Clearly Defined Scoring Scales

You can use a 1–5 scale for likelihood and impact. The key is defining behavioral criteria or frequency ranges for each level before scoring.

### 3.1. Example Likelihood Scale

The table below illustrates one way to define expected frequency over 12 months. Thresholds should be tuned to system type, exposure, and real data.

| Score | Level | Illustrative interpretation |
|---:|---|---|
| 1 | Very low | No precedent in observed scope; trigger condition unlikely to arise |
| 2 | Low | Possible but rare; appears only under uncommon combinations of conditions |
| 3 | Medium | Similar events occurred previously or plausible under routine operating conditions |
| 4 | High | Occurs repeatedly, warning signals exist, or recorded multiple times |
| 5 | Very high | Happening frequently or nearly certain once stated conditions arise |

When using numeric thresholds, specify the denominator and timeframe. For instance, “once in 12 months” differs from “once per million requests.” Do not convert between per-request probability and annual probability without knowing request volume or exposure over the period.

### 3.2. Example Impact Scale

| Score | Level | Illustrative interpretation |
|---:|---|---|
| 1 | Negligible | Brief degradation of secondary feature; barely noticeable to users; data unaffected |
| 2 | Minor | Small group experiences transient slowness or errors; simple workaround exists |
| 3 | Moderate | A critical journey degrades; SLO may be breached; operational intervention needed |
| 4 | High | Many users or core functions disrupted; large backlog or complex recovery |
| 5 | Critical | Widespread outage, loss or corruption of key data, RTO/RPO breached, or critical business cannot complete |

When a failure mode spans multiple impact dimensions, record each dimension separately. You can take the highest impact score as the overall impact so a critical consequence is not “diluted” by low scores on other dimensions. If an organization applies weights, record weights and rationale explicitly.

### 3.3. Composite Risk Score

A simple ranking method is:

\[
Risk\ Score = Likelihood\ Score \times Impact\ Score
\]

With a 1–5 scale, scores range from 1 to 25. For example:

- Likelihood 4, impact 5 → score 20.
- Likelihood 2, impact 5 → score 10.
- Likelihood 4, impact 2 → score 8.

Scores help structure discussion, yet are neither mathematical probabilities nor exact loss forecasts. Qualitative likelihood and impact levels are ordinal scales; multiplying two ordinal scores does not turn them into exact quantitative measurements. Two risks sharing a score of 12 can differ fundamentally: one frequent with moderate effects, the other rare with catastrophic consequences.

Always retain both component scores, the risk description, and the scoring rationale. Never store only a single number.

## 4. When Data Exists, Assess Probability and Expected Loss

With sufficiently reliable data, teams can quantify likelihood rather than relying solely on qualitative scales.

For example, if an incident type happens 4 times across 2 million requests, observed frequency is 2 incidents per million requests. Before relying on that number, check:

- Did the two million requests share the same type, load profile, and configuration?
- Was each incident independent of other requests?
- Did major changes occur during data collection?
- Did the system capture all incidents, or did some go undetected?
- Is future exposure comparable to the observed period?

When period probability and loss cost can be estimated, you can compute **expected loss**:

\[
Expected\ Loss = P(Event\ in\ Period) \times Impact\ Cost
\]

For instance, if annual incident probability is 10% and estimated cost per occurrence is 100,000 currency units, expected loss under the simple model is 10,000 units/year.

Expected loss helps compare investment options or estimate control benefits. However, never use it as the sole criterion. A low-probability event causing unrecoverable data loss or violating a mandatory requirement still demands handling according to severity and organizational risk policy.

### 4.1. Distinguish Event Frequency from Impact Probability

A dependency might time out repeatedly while retries or caches hide it from users. When assessing risk, separate:

- **Trigger frequency:** how often the trigger condition occurs, e.g., dependency timeout.
- **Conditional failure probability:** probability that the condition causes a function or SLO breach, e.g., probability a timeout makes an order request fail.
- **Impact given failure:** impact if the journey actually fails, e.g., blocked orders or data requiring reconciliation.

Conceptually:

\[
P(User\ Impact) = P(Trigger) \times P(User\ Impact \mid Trigger)
\]

This is a conditional-probability decomposition. Do not assume factors are independent without evidence. One trigger can hit many requests at once, creating correlated or common-cause failures.

## 5. Evaluate Impact Against SLIs/SLOs, RTO/RPO, and User Scope

Impact must tie back to service requirements so it can be tested and verified.

| Perspective | Assessment question | Evidence to collect |
|---|---|---|
| Availability | Can users complete the journey? | Success rate, affected users/requests, outage duration |
| Latency | Does latency exceed SLO? | p50/p95/p99, timeouts, dependency wait times |
| Data integrity | Are there duplicate writes, lost records, wrong order, or wrong values? | Reconciliation, audit logs, business invariants, transaction IDs |
| RTO | Does service recovery exceed allowed time? | Timestamps of impact start and service restored |
| RPO | Does potential data loss exceed limit? | Latest recoverable transaction, checkpoints, logs/offsets |
| Blast radius | How many tenants, regions, or functions are impacted? | Traffic distribution, topology, deployment regions, and fault scope |
| Operations | How long and which steps does operations need? | Incident timeline, runbook, manual step count, recovery dependencies |

For example, an incident might touch only 2% of requests yet all 2% are confirmed payment transactions. Data impact can be severe despite a small failed-request rate. Conversely, a latency spike on a non-critical lookup might hit many requests yet have a workaround and zero data loss.

Hence, never let a single error-rate percentage represent overall impact. Evaluate request type, business value, data, and recoverability.

## 6. Factors That Adjust Prioritization Order

Likelihood and impact set the baseline, yet test ordering also depends on these factors.

### 6.1. Journey Criticality

Login, payment, order creation, transaction persistence, or core data processing typically warrant earlier testing than auxiliary features. Identify which journeys tie to SLO commitments, revenue, critical data, or essential operations.

### 6.2. Blast Radius and Failure Domains

A fault affecting a single instance may have low impact if failover works. A fault in DNS, identity provider, database, or control plane can hit multiple services. Prioritize shared points of failure and cascading-failure risks.

### 6.3. Detectability and Observability

A failure mode may have minor impact when caught early, yet turn severe if monitoring misses it or fails to page the right owner. Evaluate time to detect, telemetry coverage, diagnostic clarity, and alert reliability.

### 6.4. Recoverability

A fault can have huge impact if it cannot recover within RTO/RPO. Backup restore, failover, replication lag, and reconciliation scenarios deserve priority when data durability or recovery time is critical.

### 6.5. Recent Changes and Novelty

A component that recently underwent architectural change, version upgrade, region migration, schema change, or dependency swap can carry risks unreflected in history. A track record of “never failed before” is not proof a new change is safe.

### 6.6. Uncertainty

A risk scored medium likelihood yet resting on unverified assumptions may need early testing to shrink uncertainty. Record assessment confidence: high when backed by strong data and clear topology; medium when data is limited; low when mostly based on assumptions.

### 6.7. Cost and Test Feasibility

A high-risk scenario may require a dedicated environment or heavy setup. That affects scheduling, not the underlying risk level. Separate two decisions:

- Risk priority: how urgently verification is needed and why.
- Test readiness: ready to run now, needs environment setup, or needs further design.

If it cannot run immediately, log preparation as a tracked task with an owner and deadline.

## 7. Risk-Based Scenario Prioritization Workflow

A workflow you can apply to a module or service:

1. **Gather requirements:** list SLIs/SLOs, RTO/RPO, critical journeys, data invariants, and business bounds.
2. **Enumerate failure modes:** use architecture, dependency graphs, incident history, near misses, recent changes, and discussions with operations.
3. **Write risks as cause – event – consequence:** each entry needs scope and occurrence conditions.
4. **Estimate likelihood:** define time window or denominator, consult historical data, and mark confidence level.
5. **Assess impact:** review availability, latency, integrity, durability, RTO/RPO, blast radius, and user journeys.
6. **Score and rank:** apply the agreed matrix; keep likelihood, impact, and rationale separate.
7. **Apply supplemental priority rules:** elevate priority for severe data impact, mandatory requirements, shared failure domains, or high uncertainty.
8. **Convert risks into scenarios:** describe initial state, fault injection, load, observations, pass criteria, stop conditions, and recovery.
9. **Schedule by readiness:** prioritize runnable high-risk tests safely; schedule setup tasks for critical scenarios missing prerequisites.
10. **Update after testing:** use evidence to revise likelihood, impact, assumptions, and priority order.

Do not treat the risk list as static documentation. As topology, traffic, dependencies, SLOs, or usage patterns shift, likelihood and impact shift too.

## 8. Example Prioritization Matrix for an Ordering Service

Suppose the team evaluates four scenarios on a 1–5 likelihood and impact scale. Scores below merely illustrate relative ranking.

| Scenario | Likelihood | Impact | Score | Confidence | Primary rationale |
|---|---:|---:|---:|---|---|
| Inventory service times out at peak | 4 | 4 | 16 | High | Timeouts already seen in telemetry; can stall ordering journey |
| One replica stops, survivor takes full load | 3 | 4 | 12 | Medium | No evidence yet under high load; risk of cascading saturation |
| Database backup fails to restore | 2 | 5 | 10 | Low | Rare yet can breach RPO and lose data; no recent drill |
| Lookup page cache cleared | 4 | 2 | 8 | High | Plausible during deploy; function recovers after warm-up |

Sorting strictly by product score puts inventory timeout first. Yet the backup-restore scenario carries critical impact and low confidence. The team may choose to test restore capability early to reduce uncertainty despite its lower composite score. That is why descriptions and supplemental criteria matter alongside numeric sorting.

### 8.1. Choosing Execution Order

An illustrative execution order:

1. **Inventory timeout:** high likelihood and direct impact on ordering journey; easy to simulate via dependency simulator.
2. **Replica failover under load:** checks correlated failure risk when load shifts to the remaining replica.
3. **Database restore:** very high impact and lacks recent evidence; requires preparing an isolated restore environment.
4. **Cache warm-up:** high likelihood but lower impact; can run during a performance test pass or after a deployment change.

Order can shift with release schedules, architectural changes, peak seasons, and environment readiness. Ahead of a database migration, restore and consistency scenarios may need to move up.

## 9. From Risk Register to Test Cases

Maintain a risk register to track assessments and decisions. Each entry needs at minimum:

| Field | Content |
|---|---|
| Risk ID | Unique identifier |
| Requirement / SLO | Related requirement or service objective |
| Failure mode | How the system can fail |
| Cause / trigger | Root cause or triggering condition |
| Consequence | Impact on users, data, and operations |
| Likelihood | Score, timeframe, and data basis |
| Impact | Per-dimension scores and rationale |
| Confidence | Confidence level of the assessment |
| Existing controls | Timeouts, retries, failover, backups, alerts, or current mitigations |
| Risk owner | Person accountable for tracking |
| Test scenario | Corresponding verification scenario |
| Status / evidence | Status, outcome, evidence links, and review date |

Example risk register entry:

~~~yaml
risk_id: REL-ORDER-004
requirement: Order creation meets availability and latency SLO
failure_mode: Inventory dependency becomes slow
cause_or_trigger:
  - Traffic peak
  - Inventory database saturation
consequence:
  - Order API latency exceeds SLO
  - Request threads and connection pool become saturated
likelihood:
  score: 4
  basis: Repeated timeout signals in recent telemetry
  horizon: next_12_months
impact:
  score: 4
  dimensions:
    availability: high
    performance: high
    data_integrity: medium
confidence: high
existing_controls:
  - Dependency timeout
  - Bounded retry
  - Circuit breaker
test_scenario: inventory-timeout-under-peak-load
priority: high
owner: order-platform-team
review_trigger:
  - Inventory architecture changes
  - Traffic profile changes materially
~~~

Once a risk is identified, turn it into an executable test case. Example:

~~~yaml
scenario: inventory-timeout-under-peak-load
objective: Verify order flow remains within approved degraded-mode behavior
preconditions:
  - Baseline order SLI and latency are recorded
  - Inventory dependency simulator is available
  - Test traffic is isolated
injection:
  target: inventory-simulator
  fault: latency-and-timeout
  duration: 5m
  traffic_profile: representative-peak
observations:
  - order_success_rate
  - order_latency_p95
  - dependency_timeout_rate
  - retry_count
  - circuit_breaker_state
  - thread_pool_usage
  - connection_pool_usage
acceptance:
  - Critical order flow follows the approved SLO or degraded-mode target
  - Retry remains bounded
  - No duplicate order is created
  - Service returns to baseline after dependency recovery
stop_conditions:
  - Test traffic affects unrelated tenants
  - Error rate exceeds the agreed test threshold
  - Duplicate order or data inconsistency is detected
evidence:
  - Metrics, logs, traces, configuration, timestamps, reconciliation
~~~

The risk register explains why testing is needed. The test case explains how to test and what passes. Both artifacts should link via Risk ID or scenario name so test results keep risk assessments up to date.

## 10. Post-Test: Assess Residual Risk

When a scenario passes, never automatically zero out likelihood or impact. Test results only supply evidence for the tested conditions, configuration, load, and scope.

Distinguish:

- **Inherent risk:** risk level before accounting for existing controls.
- **Residual risk:** risk remaining after considering controls and verification evidence.
- **Control effectiveness:** whether controls worked as designed under test conditions.
- **Evidence gap:** what remains untested, unobserved, or backed by insufficient data.

For example, a circuit breaker performing well in a dependency-timeout test reduces retry-storm risk. Yet if failover was not tested when both replicas share that dependency, common-cause risk remains. Similarly, backup jobs reporting success do not lower data-loss risk until restore and reconciliation evidence exists.

After each test cycle:

1. Record pass/fail outcomes and tested conditions.
2. Identify which controls were verified.
3. Update likelihood or impact when evidence genuinely alters the assessment.
4. Log residual risks and untested areas.
5. Create improvement actions, owners, and due dates.
6. Re-evaluate priority after major changes or new incidents.

A risk that could not be tested yet must still be tracked. Never mark it “resolved” simply because the scenario could not run in the current sprint.

## 11. Common Prioritization Mistakes

- **Using only multiplied scores:** two risks with identical scores can carry wildly different consequences; inspect likelihood, impact, and description separately.
- **Omitting timeframes:** “high” likelihood is meaningless without specifying per request, per deployment, or per year.
- **Relying solely on incident history:** faults that never happened yet can still carry massive impact, especially after architecture or dependency changes.
- **Looking only at availability:** ignores data loss, duplicate writes, misordering, and recoverability.
- **Ignoring blast radius:** a shared dependency can degrade many services simultaneously.
- **Assuming independent failures:** two replicas sharing a control plane or config service can fail together.
- **Ignoring assessment confidence:** a likelihood score built on weak data must not be presented as certainty.
- **Confusing risk priority with ease of testing:** an easy-to-run scenario is not automatically more important than a hard-to-run scenario with severe consequences.
- **Failing to update after changes:** shifts in traffic, topology, SLOs, versions, and dependencies alter risk rankings.
- **Ignoring open incidents or near misses:** signals that stopped short of an outage can still show rising likelihood.
- **Zeroing out risk after one passing test:** results hold validity only within the verified scope and conditions.

## 12. Reliability Testing Scenario Prioritization Checklist

- [ ] Every risk links to a requirement, SLI/SLO, RTO/RPO, or critical journey.
- [ ] Failure mode, cause/trigger, and consequence are clearly described.
- [ ] Likelihood includes a timeframe or denominator and data basis.
- [ ] Impact is evaluated across availability, performance, data integrity, recoverability, and blast radius.
- [ ] Scoring scales and risk matrix are consistently defined.
- [ ] Likelihood and impact scores are stored separately alongside rationale.
- [ ] Assessment confidence and unverified assumptions are recorded.
- [ ] Shared dependencies, correlated failures, and common causes are examined.
- [ ] Risks with severe data impact or RTO/RPO breaches receive dedicated attention.
- [ ] Each priority risk has a test scenario, pass criteria, and required evidence.
- [ ] Risk priority is kept distinct from test readiness.
- [ ] Risk owners and review schedules are defined.
- [ ] Test results update residual risk and evidence gaps.

## 13. Key Takeaways

Prioritizing scenarios by likelihood and impact helps teams focus effort on failure modes capable of violating reliability requirements. Likelihood must attach to a timeframe or exposure level; impact must reflect user journeys, SLIs/SLOs, data, RTO/RPO, and propagation scope.

Matrices and scores are decision-support tools. They must be paired with supporting data, confidence levels, assumptions, dependencies, and test evidence. After every run, teams update residual risks and re-adjust priorities whenever operating conditions change.

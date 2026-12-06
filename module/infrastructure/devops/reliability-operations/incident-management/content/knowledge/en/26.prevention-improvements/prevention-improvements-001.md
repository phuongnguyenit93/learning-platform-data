# Classifying Prevention, Mitigation, and Detection Improvements

After a payment incident, an engineering team may generate a long list: raise timeouts, add replicas, build dashboards, rewrite runbooks, run drills, upgrade the database, and ask on-call engineers to pay closer attention. Six months later, a similar dependency failure strikes again. This time alerts fire sooner, yet retries still amplify load and many transactions remain in an unknown state. The old action list may be closed, yet **the risk exposed by the incident was never properly addressed**.

For post-incident improvements to work, actions must be classified by **the objective they change**:

1. **Prevention (prevent recurrence):** reduce the likelihood that incident-causing conditions arise, or eliminate the underlying cause or vulnerability.
2. **Mitigation / containment (reduce impact):** limit the scope, duration, propagation, or consequences when a failure still occurs.
3. **Detection (improve observability):** shorten the time to notice, localize, and confirm abnormal signals before impact spreads.

These three objectives complement one another rather than replacing one another. A great dashboard does not prevent a dependency from failing; a circuit breaker does not necessarily prevent the initial fault; upgrading a dependency does not guarantee on-call detects quickly when one region still fails. A reliable improvement program must **coordinate all three layers, tying each action to a specific risk, owner, acceptance criteria, and effectiveness evidence**.

This lesson belongs to the **Prevention and Improvements** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, Incident Command, investigation, mitigation, and recovery verification through emergency communication, blameless postmortems, runbook improvements, and response drills.

**After this lesson, you can:**

1. Distinguish actions that **prevent causes/recurrence**, **reduce blast radius/consequences**, and **detect early/verify accurately**.
2. Turn postmortem findings into concrete, verifiable actions rather than slogans or individual reminders.
3. Prioritize a backlog by risk, expected risk reduction, scope of impact, evidence confidence, cost, and time to implement.
4. Assign an owner, deadline, dependencies, acceptance criteria, and effectiveness measures to each action.
5. Evaluate improvement effectiveness through game days, change validation, recurrence signals, and operational outcomes.

## 1. Three Post-Incident Improvement Objectives

An incident typically involves multiple layers of causes and multiple improvement opportunities. Ask three distinct questions:

- **How can we make incident-causing conditions less likely to appear?**
- **If it still happens, how can fewer users, data, or services be affected?**
- **If impact still occurs, how can we know sooner and understand it accurately?**

| Objective | Core Question | Desired Outcome | Examples |
|---|---|---|---|
| **Prevention** | Can we eliminate or reduce trigger/vulnerability probability? | Fewer incidents with the same mechanism. | Fix transaction/query regressions; validate configs pre-rollout; eliminate unbounded retries. |
| **Mitigation** | When faults occur, can we bound blast radius and consequences? | Smaller impact, easier recovery. | Bulkheads, tenant isolation, bounded queues, failover, graceful degradation. |
| **Detection** | Which signals show users are being affected? | Fast detection and localization, fewer false/no-data greens. | Journey SLIs, overdue-pending alerts, regional synthetic probes. |

### 1.1. Example of One Incident with Three Action Layers

**Incident:** a payment dependency slows down. Clients and services retry without a budget, driving up call volume and exhausting the connection pool. Alerts rely only on CPU and fire late; users hit timeouts and do not know whether their transaction was captured.

| Layer | Action | What It Changes |
|---|---|---|
| **Prevention** | Classify retryable errors, propagate deadlines, enforce retry budgets and idempotency keys. | Reduces likelihood of retry storms and duplicate side effects. |
| **Mitigation** | Outbound concurrency caps, payment bulkheads, admission control, degraded checkout state. | Bounds call volume and isolates the failing dependency. |
| **Detection** | Alert on logical payment outcomes, provider latency/429s, unknown transactions, and pool wait. | Detects both business impact and bottlenecks early. |

No single action in this table guarantees incidents will never happen. The goal is to **lower probability, limit consequences, and shrink blind time**.

### 1.2. Classifying by Primary Objective and Secondary Benefits

One action can support multiple objectives. For example, a canary rollout can limit blast radius (mitigation) while enabling early regression detection (detection). When entering it into the backlog, record:

- **Primary objective:** the main goal the action must achieve.
- **Secondary benefit:** additional benefits, if any.
- **Risk mechanism:** which risk is affected.
- **Evidence:** how we know the action is effective.

Do not force everything into a single label if it obscures meaning. However, there must be **one primary objective and clear acceptance criteria** to avoid "do-everything" action items.

## 2. Distinguishing Triggers, Contributing Conditions, Latent Weaknesses, and Impact

Postmortems often highlight an event close in time to the incident, yet improvements must look at the whole system.

| Element | Meaning | Example in an Overload Incident |
|---|---|---|
| **Trigger** | Specific initiating event. | Payment provider latency spikes or a deploy alters a timeout. |
| **Contributing condition** | Condition making the incident easier to trigger or worse. | Multi-layer retries, shared connection pool, missing deadlines. |
| **Latent weakness** | Long-standing weakness without prior obvious impact. | No per-dependency concurrency cap; runbook checks only CPU. |
| **Propagation path** | How faults spread across components. | Timeout → retry → outbound calls surge → pool exhausted → checkout timeout. |
| **Impact** | Consequences for users, data, or services. | Pending transactions, duplicate risk, incomplete checkouts. |
| **Recovery gap** | Condition making recovery slow or hard to confirm. | Missing payment reconciliation and unknown-outcome dashboard. |

### 2.1. Why Fixing Only the Trigger Is Rarely Enough

If a provider slowed due to a rare outage, the team might simply ask the provider to improve availability. Yet the system still has unbounded retries and no bulkheads. When another dependency slows down, the same amplification mechanism will recur.

A good improvement asks:

1. Can we reduce trigger probability?
2. Which contributing conditions can we eliminate?
3. Can we add guardrails for latent weaknesses?
4. Can we cut the propagation path?
5. Can we limit business consequences?
6. Can we detect and recover sooner?

### 2.2. Do Not Turn Postmortems into Lists of People Who Must "Be More Careful"

Actions such as "on-call must pay closer attention," "developers must test more thoroughly," or "everyone must follow the process" usually lack enforcement mechanisms and are hard to measure. When skills need improvement, tie them to **targeted training, drills, observed competence, and completion conditions**. At the same time, fix guardrails, tooling, reviews, rollouts, and decision authority so operators can do the right thing under pressure.

## 3. Taxonomy: Prevention

Prevention lowers incident probability by **eliminating causes, reducing defects introduced into the system, or blocking hazardous conditions from becoming production state**.

| Prevention Category | Mechanism | Examples |
|---|---|---|
| **Design/architecture** | Remove single points of failure, reduce coupling, design idempotency and isolation. | Bulkheads by design, bounded concurrency, durable state machines. |
| **Code/logic correctness** | Fix logic producing faults or invalid states. | Fix transaction boundaries, races, retry classification, timeout propagation. |
| **Configuration guard** | Prevent unsafe configs from being applied. | Validate pool sizes, timeouts, TTLs, and retry budgets pre-deploy. |
| **Change safety** | Reduce probability of change-induced regressions. | Canaries, progressive delivery, automated rollback, compatibility checks. |
| **Capacity engineering** | Reduce overload risk under expected workloads. | Mix-representative load tests, headroom policies, quota models, hot-partition tests. |
| **Dependency resilience** | Reduce reliance on or bound external faults. | Contract tests, timeout budgets, circuit breakers, approved fallbacks. |
| **Data correctness** | Prevent duplicates, missing records, stale reads, cross-tenant leaks. | Idempotency, version guards, authorization-aware cache keys. |
| **Operational design** | Make operational actions harder to get wrong. | Safe defaults, guarded runbook commands, context-rich change approvals. |

### 3.1. Prevention Does Not Mean "Never Fails"

A service cannot eliminate every provider, hardware, network, or human fault. Prevention should focus on **controllable mechanisms**:

- Eliminate unbounded retries.
- Block configs that exceed quotas.
- Block partially compatible deploys from corrupting schemas.
- Prevent queues from growing unboundedly.
- Prevent one tenant from consuming all worker capacity.
- Prevent one operation from creating duplicate side effects.

### 3.2. Acceptance Criteria Example

Weak action:

> "Improve retry logic."

Verifiable action:

> "Every logical payment operation carries the same idempotency key across attempts; only errors classified as transient are retried; total attempts and elapsed retry time never exceed the request deadline budget. Integration tests simulating timeouts after provider capture must produce exactly one payment effect and allow querying the final outcome."

Specific acceptance criteria tell reviewers **what changes and what evidence proves it**.

## 4. Taxonomy: Mitigation / Containment

Mitigation assumes faults can still happen. Its goal is to **cut propagation paths, limit blast radius, protect critical parts, and keep consequences reversible/recoverable**.

| Mitigation Category | Mechanism | Examples |
|---|---|---|
| **Bulkhead/isolation** | Partition shared resources with bounds by dependency/tenant/priority. | Separate pools for payments and recommendations. |
| **Admission/rate/concurrency control** | Reject accepting more than safe capacity. | Max in-flight payment calls; tenant quotas. |
| **Backpressure/bounded queue** | Signal upstream to slow down; cap unbounded backlogs. | Queue max age/size and producer pauses. |
| **Graceful degradation** | Disable or throttle secondary features, keep core journeys. | Drop recommendations during DB overload. |
| **Circuit breaker/fail fast** | Stop calling a failing dependency for a controlled period. | Payment provider breaker and recovery probes. |
| **Fault isolation/segmentation** | Restrict faults from crossing regions, shards, tenants, or workloads. | Region isolation, per-tenant concurrency. |
| **Failover/traffic shift** | Shift traffic away from failing components/regions if target has capacity. | Route to a warm standby region. |
| **Data safety/reconciliation** | Minimize side effects and manage unknown states. | Idempotency, pending states, reconciliation queues. |
| **Rollback/feature disable** | Return system to a safe config/version. | Roll back a query regression, toggle a scoped feature flag. |
| **Recovery reserve** | Reserve capacity for the control plane and recovery operations. | Reserved capacity for health, admin, rollback, and telemetry. |

### 4.1. How Mitigation Differs from Prevention

A circuit breaker usually does not stop the provider from failing. It **reduces ongoing calls to the provider once failures begin**. That is mitigation. Adding contract tests and timeout policies to prevent misconfigured calls is prevention. Alerting when the breaker opens and user journeys fail is detection.

### 4.2. Do Not Create Mitigations That Cause New Failures

- Rate limits cut load yet reject legitimate users; include fairness and user messaging.
- Stale fallbacks preserve latency yet risk wrong data; enforce freshness contracts.
- Failovers shift load onto cold standby regions; verify capacity and warm-up.
- Pausing batches protects checkout yet builds overdue backlogs; assign a drain owner.
- Circuit breakers can stay open too long; configure half-open policies and safe probes.

Every mitigation needs **guardrails for secondary consequences**, not just metrics for the initial bottleneck.

## 5. Taxonomy: Detection

Detection reduces **the time from when impact starts until the team notices, classifies, and localizes the problem**.

| Detection Category | Goal | Examples |
|---|---|---|
| **User-facing SLI/SLO** | Detect failing user experiences and business outcomes. | Checkout on-time success, login journey latency. |
| **Golden signals** | Detect latency, traffic, errors, saturation. | Request latency, 5xx, queue age, pool pending. |
| **Dependency signals** | Detect shared component degradation. | Provider 429s, DB lock waits, cache misses/origin fetches. |
| **Data integrity signals** | Detect duplicates, missing records, mismatches, or staleness. | Payment reconciliation lag, order-state mismatches. |
| **Synthetic/RUM** | Check journeys proactively and in real user sessions. | Region probes, client errors, mobile version cohorts. |
| **Change correlation** | Link signals to deploys, configs, flags, or traffic shifts. | Release markers, config audits, feature flag changes. |
| **Coverage/telemetry health** | Detect when dashboards are blind. | Scrape gaps, no-data alerts, collector failures. |
| **Runbook/triage readiness** | Help responders interpret signals and act. | Alert annotations, owners, links, first checks. |

### 5.1. Good Detection Must Be Actionable

An alert saying "CPU > 80%" may be useful, yet it omits:

- Related service/journey and user impact.
- Specific resource, node, or region.
- Rate of increase and sustained duration.
- Owner/routing and runbook.
- No-data or scrape-failure conditions.
- Verification steps before scaling or shedding.

A more helpful alert might state:

> "Checkout on-time success in region A below SLO for 5 minutes; 320 logical operations exceeded deadline, payment provider p95 is elevated, and pool pending is high. Inspect the payment dependency dashboard and runbook INC-PAYMENT-04."

### 5.2. Detection Is More Than Alerts

Detection also encompasses:

- User reports and support channels with triage and correlation.
- Periodic synthetic journeys.
- Reconciliation catching unknown outcomes.
- Post-deploy change monitoring.
- Game days and chaos experiments exposing blind spots.
- Dashboard coverage indicators showing when evidence is missing.

An alert with no owner, no action, or no testing in drills is **a signal that has not yet been turned into detection capability**.

## 6. Comparing the Three Layers Across the Incident Lifecycle

~~~mermaid
flowchart LR
    A["Before incident"] --> B["Trigger / failure"]
    B --> C["Impact propagation"]
    C --> D["Detection / response"]
    D --> E["Recovery"]
    E --> F["Learning"]
    F --> A
    A1["PREVENTION: reduce probability"] -.-> A
    B1["MITIGATION: limit blast radius"] -.-> C
    D1["DETECTION: notice and localize early"] -.-> D
    F1["Actions with owner + evidence"] -.-> F
~~~

| Review Question | Prevention | Mitigation | Detection |
|---|---|---|---|
| Why could the incident occur? | Eliminate triggers/weaknesses. | Does not necessarily alter triggers. | Catch signals before large impact. |
| Why did it spread? | Lower likelihood of amplifying conditions. | Cut propagation paths and isolate. | Identify blast radius and dependencies. |
| Why did impact last? | Reduce likelihood of similar faults. | Preserve recovery paths, failover/fallback. | Reduce MTTD and diagnosis time. |
| Why were consequences hard to verify? | Design durable/idempotent states. | Bounded reconciliation/fallbacks. | Business-outcome telemetry and data alerts. |

### 6.1. One Postmortem, Many Actions Across Three Layers

**Finding:** a queue worker processes slowly; the queue is unbounded, the autoscaler spins up workers even though the DB is saturated; alerts watch only queue depth, lacking oldest age or logical completion.

- **Prevention:** optimize queries holding long transactions; run load tests under dependency saturation; add dependency-aware autoscaling guards.
- **Mitigation:** bounded queues, per-dependency concurrency caps, pause batches, and priority classes.
- **Detection:** alert on queue oldest age, DB pool pending, on-time logical completion, and rejected/deferred demand.

All three groups must work together. Adding alerts alone still lets queues grow; bounding queues alone may reject users silently; optimizing one query still allows another provider to saturate the worker pool.

## 7. Classifying Corrective, Preventive, Detective, and Recovery Actions

Some organizations label actions corrective, preventive, detective, or recovery. These map cleanly to the three core objectives:

| Action Label | Meaning | Closest Layer |
|---|---|---|
| **Corrective** | Fix a confirmed defect or condition. | Often Prevention; sometimes restores baseline. |
| **Preventive** | Prevent similar conditions from arising. | Prevention. |
| **Detective** | Detect events/impacts and alert. | Detection. |
| **Mitigative/containment** | Limit impact when faults occur. | Mitigation. |
| **Recovery/resilience** | Safely restore services and data. | Mitigation and recovery capability; detection verifies. |

Do not confuse **corrective actions** with "quick incident fixes." For example, a rollback is mitigation/recovery for the current incident; fixing the regression and adding compatibility tests is prevention for next time.

### 7.1. Classification Examples

| Action | Primary Class | Secondary Benefit |
|---|---|---|
| Fix bug holding DB transactions too long. | Prevention | Cuts latency and capacity pressure. |
| Add DB pool concurrency cap. | Mitigation | Exposes saturation via rejection metrics. |
| Add alert for overdue payment operations. | Detection | Speeds up triage and reconciliation. |
| Add idempotency for payment retries. | Prevention | Limits duplicate impact when retries occur. |
| Add payment bulkhead. | Mitigation | Isolates dependency failures. |
| Add canary + automated rollback. | Prevention/change safety | Early detection during rollout, mitigation via rollback. |
| Add regional synthetic checkout. | Detection | Verifies recovery. |
| Rewrite runbook with safe commands. | Mitigation readiness | Faster detection/triage. |
| Rehearse incident command. | Operational resilience | Detection/response/mitigation. |

### 7.2. Multi-Objective Actions

Suppose an action "canary release with automatic rollback" is created:

- Primary: **prevention/change safety** because it lowers the chance a regression hits all users.
- Secondary: **detection** because canary cohorts provide early signals.
- Secondary: **mitigation** because automated rollback bounds blast radius.

Acceptance criteria should verify **canary coverage, detection thresholds, rollback triggers, rollback time, and user impact**, rather than merely saying "canary enabled."

## 8. Classifying Actions by Control Layer

Beyond prevention/mitigation/detection, identify the **control layer** each action modifies. This avoids having every action item end up as "add an alert" or "update docs."

| Layer | Question | Example Actions |
|---|---|---|
| **Product/business policy** | What risk, freshness, priority, and degraded modes are acceptable? | Define payment-pending workflows, feature priority under overload. |
| **Architecture** | Are failures isolated or free to propagate? | Bulkheads, cell/region isolation, durable queues. |
| **Application/code** | Does logic create retries, races, duplicates, or invalid state? | Idempotency, timeout propagation, transaction fixes. |
| **Configuration/platform** | Can configs exceed limits or be misapplied? | Config validation, quota guards, safe defaults. |
| **Deployment/change** | Can regressions spread before detection? | Canaries, progressive rollouts, automated rollbacks. |
| **Observability** | Can on-call see user impact and dependency signals? | SLIs, RUM, traces, no-data alerts. |
| **Operational process** | Does the team know decision rights and safe execution? | Incident roles, change approvals, runbooks. |
| **People/capability** | Does the team have required hands-on skills? | Game days, incident command drills, pair on-call. |

### 8.1. Do Not Let One Control Layer Substitute for All Others

Writing a runbook is necessary, yet does not replace **safe automation** if manual commands are error-prone. Adding monitoring helps, yet does not replace **capacity guards**. Training is essential, yet does not replace **designs that make dangerous operations harder**.

A mature postmortem usually combines:

- **Engineering controls:** systems automatically prevent or bound hazardous behavior.
- **Operational controls:** operators have suitable procedures, permissions, and tools.
- **Detection controls:** signals verify effectiveness and catch when guards fail.
- **Learning controls:** game days, reviews, and metrics confirm controls stay effective.

## 9. From Finding to Executable Action Item

A postmortem finding is often a description or hypothesis. An action item must translate it into a **specific, verifiable change**.

### 9.1. Conversion Flow

~~~mermaid
flowchart TD
    A["Incident evidence"] --> B["Finding / contributing condition"]
    B --> C["Risk statement"]
    C --> D["Choose objective: prevention / mitigation / detection"]
    D --> E["Design one or more actions"]
    E --> F["Owner + priority + due date + dependencies"]
    F --> G["Acceptance criteria + effectiveness measure"]
    G --> H["Implement / review / test"]
    H --> I["Verify in production or controlled exercise"]
    I --> J{"Risk reduced and guard works?"}
    J -->|"No"| E
    J -->|"Yes"| K["Close with evidence and monitor"]
~~~

### 9.2. Writing a Risk Statement

A strong risk statement follows this structure:

> **When** [condition/trigger], **due to** [weakness/contributing condition], **[failure/propagation]** **can occur**, **resulting in** [user/business impact], **within scope** [service/cohort/dependency].

Example:

> When payment provider latency rises, services may retry simultaneously across client, gateway, and worker due to lacking a shared retry budget; outbound attempts surge, exhausting checkout's connection pool and leaving many unknown transactions for customers in region A.

The risk statement guides choosing the right actions:

- Prevention: propagate deadlines, classify retryable errors, and enforce an end-to-end retry budget.
- Mitigation: payment bulkheads and outbound concurrency caps.
- Detection: alerts on retry amplification, unknown payment outcomes, and checkout on-time SLI.

### 9.3. Good Action Item Template

An action item should contain:

1. **Title:** verb + specific change.
2. **Risk/finding link:** incident, finding, and evidence.
3. **Primary objective:** prevention, mitigation, or detection.
4. **Scope:** service, route, dependency, region, cohort.
5. **Owner:** one person coordinating through acceptance.
6. **Contributors/reviewers:** supporting teams and technical/business approvers.
7. **Priority/due date:** ordering and completion milestone.
8. **Dependencies:** prerequisite tasks, vendors, migrations, approvals.
9. **Acceptance criteria:** testable conditions.
10. **Effectiveness measure:** signal proving risk dropped post-deployment.
11. **Rollback/operational impact:** what to do if the change degrades the system.
12. **Evidence link:** tests, dashboards, PRs, game days, change records.

### 9.4. Comparing Wording

| Vague / Hard to Verify | Specific / Verifiable |
|---|---|
| "Optimize the database." | "Add index for identified query Q; verify execution plan on representative data; query p95 below threshold X at workload mix Y without exceeding write latency guards." |
| "Improve alerts." | "Alert on overdue logical payment operations by region/provider; includes owner, runbook, and game-day test firing within N minutes of deadline breach." |
| "Train on-call." | "Run drills for two dependency-timeout and payment-unknown scenarios; all shifts triage, preserve idempotency, and escalate per rubric." |
| "Add retries." | "Retry only approved transient errors, max N attempts within deadline budget, exponential backoff with jitter and idempotency; tests prove attempts stay within budget on provider 429s." |
| "Scale the system." | "Add image-processing worker capacity after proving DB/vendor headroom; canary 10% traffic and measure goodput/queue age." |
| "Improve monitoring." | "Dashboard shows RUM checkout success, on-time logical outcomes, pending age, payment unknown counts, and sample coverage by region/client." |

## 10. Prioritizing the Improvement Backlog by Risk

Post-incidents may yield dozens of findings, yet capacity is finite. Prioritization must rely on **residual risk and expected risk reduction**, not merely ease or who proposed it.

### 10.1. Evaluation Factors

| Factor | Question |
|---|---|
| **Severity/impact** | If it recurs, what is the consequence to users, data, safety, compliance, or revenue? |
| **Likelihood/exposure** | How often do the conditions occur? Do many services/tenants depend on it? |
| **Blast radius** | How many regions, services, tenants, or transactions could be hit? |
| **Detectability** | If it recurs, will the team catch it before major impact? |
| **Recurrence evidence** | How often has the same mechanism occurred, or have there been near misses? |
| **Risk reduction** | How much does the action cut probability, severity, or impact duration? |
| **Confidence** | How strong is evidence that the action addresses the right mechanism? |
| **Time to benefit** | How soon is a guard active in production? |
| **Cost/complexity** | Engineering effort, operational burden, migration risk, vendor dependency. |
| **Reversibility** | Can it roll out and roll back safely and incrementally? |

### 10.2. Qualitative Priority Matrix

| | Low Likelihood/Exposure | Medium Likelihood/Exposure | High Likelihood/Exposure |
|---|---|---|---|
| **Severe Impact** | Consider minimal guard and testing. | High priority, needs owner and concrete milestone. | Urgent priority, evaluate immediate containment. |
| **Significant Impact** | Plan according to capacity. | Place in prioritized backlog. | High priority, reduce exposure. |
| **Low Impact** | Monitor or deliberately accept. | Balance cost vs. benefit. | Address if cheap; watch for cumulative risk. |

Matrices only aid discussion; **safety, security, data integrity, or legal obligations** may demand high priority even at low likelihood. Never use average scores to downplay severe risks.

### 10.3. Risk Scores Are Comparison Tools, Not Truth

An internal model might use:

\[
R = I \times L \times E
\]

Where \(I\) is impact, \(L\) is likelihood, and \(E\) is exposure/extent on agreed scales. Detectability or control effectiveness may be added if defined explicitly.

Do not add or mix ordinal scales as if they were exact probabilities. A risk score of 60 does not prove double the risk of 30. Use scores for **relative ranking**, then review with evidence, business context, and domain experts.

### 10.4. Estimating Action Risk Reduction

A simple conceptual check:

\[
\text{Expected risk reduction}
\approx
\text{Current risk}
\times
\text{Control effectiveness}
\times
\text{Implementation confidence}
\]

These factors are **decision-support estimates**, not measured probabilities unless backed by data. Actions with high theoretical benefit yet low confidence may need a spike, prototype, or game day before full commitment.

### 10.5. Prioritizing by Time-to-Risk-Reduction

Some small actions reduce risk right away:

- Lower retry budgets in guarded configuration.
- Add alerts for overdue logical operations.
- Pause a known load-driving batch during peak hours.
- Update runbooks to check user journeys and no-data.

Meanwhile, re-architecting a payment workflow may take months. Build a **layered roadmap**: short-term containment, medium-term guards, long-term architectural prevention. Never use temporary measures as an excuse to postpone root fixes indefinitely.

## 11. Urgency Levels and Action Types

Not every action must finish before the next deploy. Segment by **residual risk, recurrence likelihood, and time needed to cut exposure**.

| Level | When Appropriate | Expectation |
|---|---|---|
| **Immediate containment** | Risk is active, may recur immediately, or continues causing impact. | Apply safe guard during incident/shift; assign owner and review. |
| **Urgent corrective** | Severe finding, verified mechanism, major consequences on recurrence. | Prioritized plan, near-term deadline, clear acceptance. |
| **Planned systemic improvement** | Architectural, data-model, capacity, or automation change needing coordination. | Roadmap, milestones, risk controls, and interim mitigation. |
| **Operational hardening** | Runbooks, alerts, ownership, training, game days. | Completed on schedule, competence measured, reviewed periodically. |
| **Accepted residual risk** | Cost exceeds benefit, or risk sits within accepted tolerance. | Authorized acceptor, rationale, expiry/review date, and reopen triggers. |

### 11.1. Do Not Let "Accepted Risk" Become a Graveyard for Actions

Risk acceptance requires:

- An approver authorized by policy.
- Description of the risk and remaining scope.
- Rationale for deferring/not acting and existing controls.
- Review date or expiry date.
- Reopen triggers when recurrence, traffic, business criticality, or threats shift.

"No time right now" is not a complete risk acceptance.

## 12. Ownership: One Person Accountable Through Evidence

An action item may involve multiple teams, yet it must have **one accountable owner**. The owner need not write every line of code; they coordinate, unblock dependencies, update status, and ensure acceptance criteria are verified.

| Role | Responsibility |
|---|---|
| **Accountable owner** | End-to-end accountability for the action, due date, and evidence. |
| **Implementer/contributor** | Executes technical or operational work. |
| **Reviewer** | Reviews design, safety, correctness, and compatibility. |
| **Business/data approver** | Approves changes affecting priority, freshness, transactions, customer contracts, or data integrity. |
| **Verifier** | Confirms acceptance/effectiveness via tests, metrics, or game days. |
| **Risk owner** | Accepts residual risk if deferred or unaddressed. |

### 12.1. Avoid Collective Owners

"Platform team" or "all service owners" is not clear enough without a single coordinator. Record one named accountable owner, then list contributor teams. When an owner changes roles or goes on leave, **formally hand over ownership with confirmation** instead of leaving orphaned tickets.

### 12.2. Owner Does Not Mean Person Who Caused the Error

Assign actions to the group capable of changing the system or controlling the risk—never assign punitive responsibility to an individual involved in the incident. Blamelessness does not erase accountability; it clarifies **who is accountable for moving a change to a verifiable state**, within the organization's and tooling's bounds.

## 13. Acceptance Criteria and Effectiveness Measures

These two criterion types answer two different questions:

- **Acceptance criteria:** was the change implemented correctly and did it meet technical/business specs?
- **Effectiveness measure:** post-deployment, did real risk drop and does the guard work under representative conditions?

| Type | Example | Timing |
|---|---|---|
| **Implementation complete** | Code/config/alert/runbook merged/deployed/published. | During execution. |
| **Functional acceptance** | Tests prove retry budget stays within deadline and idempotency prevents duplicates. | Prior to/at release. |
| **Operational acceptance** | Alert routes to the right on-call; runbook has permissions and responders can execute it. | Drill or production validation. |
| **Effectiveness** | In a game day, provider latency rises while outbound calls stay in budget and checkout meets SLO. | Post-rollout/drill and ongoing observation. |
| **Sustained effectiveness** | Guard continues working across releases, peak cycles, and owner handoffs. | Periodic review cycles. |

### 13.1. Writing Observable Acceptance Criteria

Template:

> Under **[test condition]**, the system must **[desired behavior]** within **[scope/bounds]**, while **[side effect/risk]** stays within **[guard]**. Evidence is **[test/metric/game day]** confirmed by **[verifier]**.

Example:

> When the payment provider returns 429 or times out, the service sends at most 3 attempts per logical operation within an 8-second deadline; the same idempotency key persists across attempts; outbound concurrency stays within budget; logical payment outcome moves to pending/unknown when undetermined. Integration tests and a game day must prove zero duplicate charges and unknown-outcome alerts fire within 2 minutes.

### 13.2. Avoid Criteria Lacking Thresholds or Scope

Statements like "better latency," "faster alerts," "no recurrence," or "clearer runbook" are insufficient. Include:

- Thresholds/targets or qualitative rubric criteria.
- Scope across services, routes, cohorts, environments, and workloads.
- Denominators, sample counts, and time windows.
- Verifier.
- Next steps if tests fail.

Never invent a production threshold just to put a number in a ticket. Thresholds must come from approved SLOs, contracts, baselines, or capacity tests.

## 14. Measuring Effectiveness: Leading and Lagging Indicators

An action should not be judged solely by repeat incident counts, because rare incidents may not recur for months. Combine **leading indicators** (guards working) with **lagging indicators** (real outcomes).

| Layer | Leading Indicators | Lagging Indicators |
|---|---|---|
| **Prevention** | Canary deploy share; config validation pass rate; retry budget coverage; invariant tests. | Recurrence rate; change-induced incident rate; duplicate/missing transactions. |
| **Mitigation** | Bulkhead coverage; bounded queues; failover readiness; tested feature fallbacks. | Blast radius; affected users/transactions; duration; data loss/duplicates. |
| **Detection** | SLI coverage; passing alert tests; synthetic coverage; telemetry availability. | MTTD; time-to-triage; time-to-diagnosis; incident duration. |
| **Recovery** | Reconciliation automation; recovery evidence pack completeness; passing game days. | Time to user recovery; overdue pending items; post-incident backlog. |
| **Operational learning** | Action item age/owner coverage; runbook exercise completion. | Repeated findings; stale actions; unresolved residual risk. |

### 14.1. Recurrence Rate

One trackable metric:

\[
\text{Recurrence rate}=
\frac{\text{Incidents with same failure mechanism in period}}
{\text{Total incidents in period}}
\]

However, "same failure mechanism" must be defined via reviewed taxonomy/root-cause tags. Never lump every HTTP 500 incident into one category. When incident counts are small, report **counts and confidence/context** rather than interpreting tiny fluctuations as firm trends.

### 14.2. MTTD and Time-to-Diagnosis

\[
\text{MTTD}=\text{Detected time}-\text{Impact start}
\]

\[
\text{Time to diagnosis}=\text{Diagnosis confirmed}-\text{Detected time}
\]

MTTD is meaningful only if impact start is estimated consistently and telemetry has sufficient coverage. Good detection cuts MTTD yet does not automatically cut time-to-diagnosis if alerts fail to localize the bottleneck. Track **signal quality, false positives, false negatives, and no-data** separately.

### 14.3. Blast Radius and Impact Duration

Measure by:

- Affected tenants, regions, routes, or users.
- Failed, late, or unknown logical operations.
- Downstream/dependent services impacted.
- Duration from first impact to impact end.
- Operations requiring reconciliation.

A mitigation action may not reduce incident counts yet cut **affected users and duration**. That remains a valuable improvement.

### 14.4. Do Not Optimize One Metric by Breaking Another

Examples:

- Raising alert thresholds cuts false positives yet increases false negatives/MTTD.
- Aggressive rate limiting lowers accepted-request latency yet spikes rejected demand.
- Stale fallbacks improve p95 yet degrade freshness/correctness.
- Adding replicas lowers per-pod CPU yet raises DB contention.

Every effectiveness review must check **trade-offs and guardrails**, rather than rewarding a single isolated metric.

## 15. Workflow for Managing Action Items from Postmortem to Closure

~~~mermaid
flowchart TD
    A["Postmortem findings"] --> B["Risk statement + evidence"]
    B --> C["Deduplicate / link existing work"]
    C --> D["Classify objective and control layer"]
    D --> E["Prioritize by residual risk"]
    E --> F["Assign owner, due date, dependencies"]
    F --> G["Define acceptance + effectiveness"]
    G --> H["Implement / review / test"]
    H --> I["Deploy with change safety"]
    I --> J["Verify in production or controlled exercise"]
    J --> K{"Evidence meets criteria?"}
    K -->|"No"| L["Rework / escalate / accept residual risk formally"]
    L --> G
    K -->|"Yes"| M["Close with evidence"]
    M --> N["Review sustained effectiveness"]
~~~

### 15.1. Action Item States

A workflow can include:

| State | Meaning | Entry Condition |
|---|---|---|
| **Proposed** | Finding turned into a proposal. | Initial risk statement and evidence. |
| **Triaged** | Objective, scope, and priority classified. | Risk owner and priority assigned. |
| **Planned** | Owner, deadline, dependencies, and acceptance defined. | Included in capacity plan. |
| **In progress** | Active work underway. | Progress and blockers updated. |
| **Implemented** | Change deployed. | Implementation evidence recorded. |
| **Verifying** | Testing/evaluating effectiveness. | Tests/game day/production observation active. |
| **Done** | Acceptance and required verification passed. | Verifier confirmed and evidence stored. |
| **Accepted risk** | Deferred/unaddressed by authorized decision. | Rationale, approver, and review/expiry recorded. |
| **Cancelled/merged** | No longer needed separately or replaced. | Link to replacement action and rationale. |

Never move **Implemented → Done** merely because a PR merged. Detection actions require proving alerts fire and route to owners; mitigations require drills or controlled tests showing blast radius is bounded.

### 15.2. Deduplicate Without Losing Provenance

Multiple postmortems may generate the same action, such as adding an overdue-payment alert. Consolidate them into one shared epic/task, while preserving links to **every incident and finding** so scope and risk rationale remain visible. If the shared task slips, all incident owners can still see their residual risk.

### 15.3. Dependencies and Blockers

Explicitly record when an action depends on:

- Data migrations or schema compatibility.
- Vendor features or contracts.
- Security, legal, or product approvals.
- Platform capacity or release windows.
- Instrumentation/telemetry rollouts.
- Another team changing an API or contract.

Every blocker needs an **owner and next review**, not just a "blocked" tag. If delays elevate risk, escalate or deploy an approved interim mitigation.

## 16. Backlog Management and Preventing Overdue Actions

### 16.1. Review Cadence

A practical management cadence:

- **Immediately post-postmortem:** confirm findings, risk statements, and immediate containment.
- **Weekly:** review urgent actions, blockers, overdue items, and residual risk.
- **Monthly:** review systemic improvements, recurrence, effectiveness metrics, and capacity.
- **Quarterly or post-major-change:** verify controls still work, owners remain valid, and runbooks/game days stay current.

Cadence should match the organization; what matters is that action items **do not vanish after the postmortem meeting**.

### 16.2. Do Not Use Ticket Closure Count as a Quality KPI

Measuring only "90% of action items closed" incentivizes easy tasks and doc rewrites while ignoring major architectural risks. Combine:

- Risk-weighted overdue actions.
- Share of actions with owners and acceptance criteria.
- Count of actions with verified effectiveness.
- Recurrence and blast-radius trends.
- Expired accepted risks awaiting review.
- Actions reopened or failing acceptance.

### 16.3. Breaking Down Large Actions

An action like "re-architect the entire payment system" is hard to track. Split it into:

1. **Containment:** retry budgets and outbound caps.
2. **Detection:** unknown-outcome SLIs and alerts.
3. **Data safety:** reconciliation and idempotency coverage.
4. **Architecture:** payment state machine and isolation.
5. **Validation:** game days for provider timeouts and partial failures.

Keep one parent risk/epic so parts stay coordinated and temporary containment is never mistaken for the root fix.

## 17. Designing Prevention/Mitigation/Detection by Failure Mechanism

### 17.1. Retry Storm / Dependency Overload

| Layer | Suggested Actions | Verification |
|---|---|---|
| **Prevention** | Retry classification, end-to-end deadlines, budgets, exponential backoff/jitter, idempotency. | Test 429/timeout/partial commit; attempts/logical op stay within budget. |
| **Mitigation** | Bulkheads, outbound concurrency caps, circuit breakers, admission control, degraded fallbacks. | Slow-provider game day; core flow keeps SLO, provider calls capped. |
| **Detection** | Attempts/logical operation, provider p95/429s, unknown outcomes, pool pending, user journey SLIs. | Inject latency; alert reaches right owner before large blast radius. |

### 17.2. Database Saturation / Lock Contention

| Layer | Suggested Actions | Verification |
|---|---|---|
| **Prevention** | Query/index/transaction fixes, schema migration checks, workload-mix load tests. | Benchmark on representative data; query p95/locks and correctness meet guards. |
| **Mitigation** | DB connection budgets, per-workload pools, priorities, pause batches, shed expensive reads. | Inject lock contention; checkout retains capacity and secondary backlogs are managed. |
| **Detection** | Pool wait, lock wait, oldest transaction, logical completion/deadline, DB saturation. | Game day detects DB bottleneck even when app CPU is low. |

### 17.3. Cache Stampede / Hot Shard

| Layer | Suggested Actions | Verification |
|---|---|---|
| **Prevention** | TTL jitter within freshness contracts, key canonicalization, invalidation/version guards. | Test synchronized expiry and invalidation races. |
| **Mitigation** | Single-flight, origin budgets, bounded stale serving, hot-key isolation, targeted warm-up. | Hot-key burst does not generate duplicate origin calls beyond budget. |
| **Detection** | Per-layer hit/miss/bypass, origin fetches/misses, per-shard ops, evictions, user latency. | Inject hot shard; alerts are not masked by aggregates. |

### 17.4. Queue Backlog / Worker Starvation

| Layer | Suggested Actions | Verification |
|---|---|---|
| **Prevention** | Idempotent jobs, bounded work, fair scheduling, dependency-aware autoscaling. | Load test producer/worker mismatch and duplicate delivery. |
| **Mitigation** | Backpressure, queue bounds, priority classes, pause low-priority jobs. | Burst past capacity; oldest age stays guarded and core queues progress. |
| **Detection** | Queue age, accepted/completed/rejected rates, DLQ, deadline misses, worker wait states. | Inject stuck worker; alert fires before critical deadlines breach. |

### 17.5. Deployment / Config Regression

| Layer | Suggested Actions | Verification |
|---|---|---|
| **Prevention** | Contract/compatibility tests, config validation, safe defaults, progressive delivery. | Invalid configs blocked; canary prevents full-fleet spread. |
| **Mitigation** | Automated rollback, feature flags, traffic shifting, rollback playbooks. | Inject regression in canary; rollback completes within guard. |
| **Detection** | Change markers, canary cohort SLIs, error/latency/business outcomes. | Alerts link accurately to releases and routes. |

### 17.6. Data Corruption / Duplicates / Unknown Outcomes

| Layer | Suggested Actions | Verification |
|---|---|---|
| **Prevention** | Idempotency, transaction boundaries, version/CAS guards, schema validation. | Fault injection between commit and response; zero duplicates. |
| **Mitigation** | Quarantine, reconciliation queues, compensating workflows, controlled manual review. | Unknown outcomes are tracked with intact audit trails. |
| **Detection** | Ledger mismatches, duplicate side effects, overdue pending items, freshness/access violations. | Inject missing callbacks/duplicate events; alerts and reconciliation catch them. |

These tables are starting points. Each service must map to **real failure modes, data contracts, and dependency topologies**, rather than copying checklists blindly without verification.

## 18. Illustrative PromQL for Tracking Effectiveness

Metric names below are hypothetical. Verify instrumentation, labels, counter semantics, sampling, and denominators before use.

### 18.1. Recurrence and Incident Outcomes

~~~promql
# Incidents by mechanism and severity:
sum by (failure_mechanism, severity) (
  increase(incidents_declared_total[30d])
)

# User-impacting logical operations:
sum by (service, journey) (
  increase(logical_operations_user_impact_total[30d])
)

# Median incident detection delay (if histogram is instrumented):
histogram_quantile(
  0.50,
  sum by (le, service) (
    rate(incident_detection_delay_seconds_bucket[30d])
  )
)
~~~

Do not use free-form labels like incident titles or raw customer names. `failure_mechanism` must come from a governed taxonomy, or recurrence data fragments across inconsistent strings.

### 18.2. Action Backlog and Verification

~~~promql
# Overdue action items by objective:
sum by (objective, priority, owner_team) (
  action_items_overdue
)

# Action items implemented yet not verified:
sum by (objective, service) (
  action_items{state="verifying"}
)

# Ratio of action items with acceptance evidence:
sum by (objective) (
  action_items{acceptance_evidence="present"}
)
/
clamp_min(
  sum by (objective) (
    action_items{state=~"implemented|verifying|done"}
  ),
  0.000001
)
~~~

These series can be exported from an issue tracker or reporting pipeline. Avoid high-cardinality individual-owner labels unless needed; organizational dashboards can aggregate by team and link to the task system.

### 18.3. Detection Coverage and No-Data

~~~promql
# Successful synthetic journey probes by region:
sum by (journey, region) (
  rate(synthetic_journey_checks_total{outcome="success"}[5m])
)

# Total probe outcomes:
sum by (journey, region) (
  rate(synthetic_journey_checks_total[5m])
)

# Telemetry ingestion lag:
max by (collector, region) (
  telemetry_ingestion_lag_seconds
)
~~~

A region lacking probe samples must show **unknown/no-data**, never defaulting to 100% success. Set dedicated alerts for probe schedule or collector failures.

### 18.4. Mitigation Effectiveness

~~~promql
# Average logical attempts per operation, if counters share scope:
sum by (service, dependency) (
  rate(dependency_attempts_total[5m])
)
/
clamp_min(
  sum by (service, dependency) (
    rate(logical_dependency_operations_total[5m])
  ),
  0.000001
)

# Rejected demand:
sum by (service, reason, priority) (
  rate(admission_rejections_total[5m])
)

# User-visible on-time outcomes:
sum by (service, journey) (
  rate(user_journey_on_time_success_total[5m])
)
~~~

The attempts/operation ratio is meaningful only if both counters cover the same dependency and cohort and each logical operation is counted once. Monitor alongside **goodput, rejected demand, and deadline misses** so you do not call a mitigation effective merely because it cut attempts.

## 19. SQL for Analyzing Improvement Backlogs and Recurrence

Queries below use PostgreSQL syntax and a **hypothetical schema**. They illustrate how to analyze action items and incident findings; map to your actual issue tracker or data warehouse with proper access controls and governed taxonomy.

Assume:

- `improvement_actions`: `action_id, incident_id, finding_id, title, objective, control_layer, priority, state, owner_team, created_at, due_at, completed_at, verified_at, accepted_risk_until`.
- `incident_findings`: `finding_id, incident_id, failure_mechanism, impact_class, region, recurrence_group`.
- `incidents`: `incident_id, declared_at, impact_start_at, impact_end_at, service, severity, status`.

### 19.1. Overdue Action Items by Objective and Priority

~~~sql
SELECT
    objective,
    priority,
    owner_team,
    COUNT(*) AS overdue_actions,
    MIN(due_at) AS oldest_due_at,
    MAX(CURRENT_DATE - due_at::date) AS max_days_overdue
FROM improvement_actions
WHERE state NOT IN ('done', 'cancelled', 'merged', 'accepted_risk')
  AND due_at < CURRENT_TIMESTAMP
GROUP BY objective, priority, owner_team
ORDER BY
    CASE priority
      WHEN 'critical' THEN 1
      WHEN 'high' THEN 2
      WHEN 'medium' THEN 3
      ELSE 4
    END,
    max_days_overdue DESC;
~~~

Queries must standardize timezones, due-date semantics, and `blocked` handling. Blocked actions do not vanish from overdue reports; surface blockers and owners separately.

### 19.2. Verified Action Rate by Objective

~~~sql
SELECT
    objective,
    COUNT(*) FILTER (
      WHERE state IN ('implemented', 'verifying', 'done')
    ) AS implemented_or_later,
    COUNT(*) FILTER (
      WHERE state = 'done'
        AND verified_at IS NOT NULL
    ) AS verified_done,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE state = 'done'
          AND verified_at IS NOT NULL
      )
      / NULLIF(
          COUNT(*) FILTER (
            WHERE state IN ('implemented', 'verifying', 'done')
          ),
          0
        ),
      1
    ) AS verified_pct
FROM improvement_actions
GROUP BY objective
ORDER BY objective;
~~~

This represents the **share among actions that reached `implemented` or later**, not all proposed actions. Even with `verified_at` populated, evidence links and acceptance results are still required; a timestamp alone does not prove effectiveness.

### 19.3. Recurrence by Failure Mechanism

~~~sql
SELECT
    f.failure_mechanism,
    COUNT(DISTINCT i.incident_id) AS incident_count,
    COUNT(DISTINCT f.recurrence_group) AS recurrence_groups,
    MIN(i.impact_start_at) AS first_impact_in_period,
    MAX(i.impact_start_at) AS latest_impact_in_period,
    COUNT(DISTINCT i.incident_id) FILTER (
      WHERE i.severity IN ('SEV1', 'SEV2')
    ) AS high_severity_incidents
FROM incidents i
JOIN incident_findings f
  ON f.incident_id = i.incident_id
WHERE i.impact_start_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
  AND i.impact_start_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
GROUP BY f.failure_mechanism
ORDER BY high_severity_incidents DESC, incident_count DESC;
~~~

Recurrence is meaningful only when the taxonomy is consistent and findings are reviewed. An incident with multiple findings can appear in multiple groups; never sum across mechanism rows and call it the module's unique incident total.

### 19.4. Expiring Accepted Risks

~~~sql
SELECT
    action_id,
    title,
    objective,
    priority,
    owner_team,
    accepted_risk_until
FROM improvement_actions
WHERE state = 'accepted_risk'
  AND accepted_risk_until IS NOT NULL
  AND accepted_risk_until <= CURRENT_TIMESTAMP + INTERVAL '30 days'
ORDER BY accepted_risk_until;
~~~

Accepted risks lacking an expiry/review date must be pulled into review rather than lingering indefinitely without oversight.

## 20. Structured Action Register Template

An action register connects **finding → risk → objective → implementation → verification → effectiveness**.

~~~yaml
action_id: ACT-PAY-042
title: 'Bound payment retries by deadline and logical operation'
source:
  incident_id: INC-PAY-184
  finding_id: FIND-07
  evidence:
    - 'Provider timeout increased attempts 4.2x per logical operation'
    - 'Unknown payment outcomes rose in region-a'
risk:
  statement: >-
    When the provider slows down, multi-layer retries can amplify calls,
    exhaust connection pools, and create undetermined transactions.
  failure_mechanism: dependency_retry_amplification
  residual_impact: 'Checkout timeouts, pending payments, and duplicate risk'
classification:
  primary_objective: prevention
  secondary_objectives:
    - mitigation
    - detection
  control_layer:
    - application
    - dependency
    - observability
priority: high
owner:
  accountable: 'Payment service owner'
  contributors:
    - 'API platform'
    - 'SRE'
  verifier: 'Reliability lead'
approval:
  business: 'Payment product owner'
  security_data: 'Data owner when changing state/retention'
due_at: '2026-12-15'
dependencies:
  - 'Provider error classification contract'
  - 'Logical operation idempotency support'
acceptance:
  - 'Retries apply only to classified transient errors'
  - 'Attempts and elapsed retry time stay within budget'
  - 'Idempotency reference stays stable across attempts'
  - 'Unknown outcome has state and reconciliation path'
effectiveness:
  - 'Provider timeout/429 game day produces no retry amplification beyond budget'
  - 'Zero duplicate payment effects occur'
  - 'Unknown outcomes are detected within approved thresholds'
rollback:
  - 'Feature/config can be disabled by scope if error classification is wrong'
state: planned
evidence_links:
  implementation: ''
  tests: ''
  game_day: ''
  production_review: ''
review_at: '2027-01-15'
~~~

This is a work-management template, not a runtime config file. Never store secrets, payment tokens, or customer data in an action register. Evidence links must point to access-controlled systems with appropriate retention.

## 21. Case Study: Classifying Actions After a Retry Storm Incident

### 21.1. Context and Evidence

A payment provider slowed down for 12 minutes. Both the service and gateway retried; some 429 errors were treated as immediately retryable transient errors. Payment API latency climbed, outbound connection pools exhausted, and checkout on-time success fell. Some transactions were captured before responses timed out; users did not know their final status.

**Hypothetical impact:**

| Signal | Baseline | During Incident |
|---|---:|---:|
| Logical payment operations/s | 250 | 270 |
| Provider attempts/s | 260 | 1,080 |
| Attempts/logical operation | ~1.04 | ~4.0 |
| Checkout on-time success | 99.7% | 82% |
| Unknown payment outcomes | 3 | 640 |
| Outbound pool pending | 2 | 180 |
| MTTD from user impact | — | 6 minutes |
| Time to diagnosis from detection | — | 14 minutes |

Numbers are **illustrative**; counters must share scope and count logical operations once. A 4x jump in attempts evidences retry amplification, yet does not prove the provider was the sole root cause.

### 21.2. Findings

1. Client, gateway, and worker had separate retry policies with no end-to-end budget.
2. HTTP 429 was retried immediately, ignoring `Retry-After`.
3. Payment calls lacked a dedicated bulkhead separate from recommendations/other dependencies.
4. Timeout after capture lacked automated status inquiry by stable reference.
5. Dashboards watched HTTP error rates and CPU, missing attempts/logical operation and unknown payment outcomes.
6. Synthetic probes only hit health endpoints rather than testing a sandbox payment journey.

### 21.3. Action Register Classified by Three Objectives

| Finding | Prevention | Mitigation | Detection |
|---|---|---|---|
| Multi-layer retries without budget. | Unified retry policy by logical deadline, transient classification, jitter, and idempotency. | Outbound concurrency cap and retry budget guard. | Attempts/logical operation and provider 429 alerts. |
| Immediate 429 retries. | Honor `Retry-After`, backoff, and jitter. | Circuit breaker/rate limiter per provider quota. | Alerts on 429 rate, `Retry-After` compliance, and retry bursts. |
| Payment shares pool. | Design dependency isolation. | Dedicated bulkhead and admission control. | Per-dependency pool pending and checkout SLI. |
| Unmanaged unknown outcomes. | Stable operation/reference and idempotent state machine. | Reconciliation queue, status inquiry, quarantine. | Overdue unknown-outcome alert and ledger mismatches. |
| Dashboard lacks business impact. | Standardize logical operation events. | Recovery evidence pack for payment journey. | On-time success, pending age, RUM/synthetic payment flow. |
| Synthetics hit health endpoint only. | Design contract tests for payment sandbox. | Scoped canary transactions in sandbox. | Probe failure alerts by region and journey. |

### 21.4. Prioritizing by Time-to-Risk-Reduction

| Phase | Action | Rationale |
|---|---|---|
| **Immediate** | Honor `429`/`Retry-After`, cap outbound attempts, and add an unknown-outcome runbook. | Cuts retry amplification and guides responders safely. |
| **Short-term** | Alert on attempts/logical op, pool pending, and overdue unknown outcomes. | Shortens detection and triage. |
| **Short-term** | Payment bulkhead and concurrency budget. | Isolates provider failure from other checkout workers. |
| **Medium-term** | Idempotent payment state machine and automated reconciliation. | Prevents duplicates/loss and manages post-timeout state. |
| **Medium-term** | End-to-end retry/deadline contract across client/gateway/worker. | Eliminates conflicting policies. |
| **Long-term** | Capacity/failure testing covering provider quotas, partial responses, and regional failover. | Verifies resilience under realistic workloads. |

### 21.5. Acceptance and Effectiveness

- Integration tests simulate **429s, pre-commit timeouts, post-capture timeouts, and duplicate callbacks**.
- Each logical operation stays within the approved retry budget; idempotency reference remains constant.
- Provider calls stay bounded within concurrency/rate budgets.
- Unknown outcomes have states, owners, deadlines, and reconciliation.
- Sandbox synthetic journeys run across selected regions/routes without creating real charges.
- Game day proves checkout can still determine status; dashboards detect attempt amplification and unknown outcomes.
- Post-rollout, review across multiple peak cycles: zero duplicate effects, zero overdue unknowns, and no SLO regressions beyond guardrails.

Do not close actions simply because retry code merged. Require **partial-failure tests, game days, and production evidence** confirming prevention, mitigation, and detection together.

## 22. Building a Time-Layered Improvement Roadmap

A roadmap can span three horizons:

| Horizon | Goal | Action Types | Examples |
|---|---|---|---|
| **0–7 days: Contain** | Cut current exposure, improve response readiness. | Mitigation + detection quick wins. | Retry caps, unknown-outcome alerts, safe runbooks, peak batch pauses per policy. |
| **1–6 weeks: Harden** | Fix verified weaknesses and strengthen guards. | Prevention + mitigation. | Idempotency, bulkheads, bounded queues, config validation, canaries. |
| **1–3+ months: Systemic** | Durable architectural and process changes. | Prevention + sustained detection. | State machines, dependency isolation, SLI platform, automated reconciliation, capacity modeling. |

Timeframes are **planning examples**, not fixed deadlines. Safety/security risks may demand immediate action; complex migrations require milestones and interim controls.

### 22.1. Dependency-Aware Roadmap

When an action requires multiple teams:

1. Lock in the risk owner and sponsor.
2. Split milestones along independently completable dependencies.
3. Document interim mitigations while waiting.
4. Define compatible contracts, APIs, and schemas.
5. Set review checkpoints and escalation conditions.
6. Verify the end-to-end flow after integration.

### 22.2. A Roadmap Is Not a Pile of Disconnected Projects

Tie every initiative back to **failure mechanisms and incident evidence**. If a project does not reduce the identified risk, revisit its scope. A platform upgrade may carry general value, yet it must demonstrate which failure mode it improves and how that will be measured.

## 23. Reviewing Control Effectiveness After Closure

An action item can pass acceptance at rollout yet lose effectiveness later:

- Alerts have labels or thresholds altered after a refactor.
- Runbooks point to deleted dashboards.
- New feature flags override old guards.
- Owners/teams rotate and nobody reviews accepted risks.
- Traffic mix shifts, invalidating capacity assumptions.
- A new dependency introduces a different propagation path.

Therefore, distinguish **closing an action** from **sustaining a control**.

### 23.1. Control Reviews

Periodically or after major changes, ask:

1. Does the control still exist and remain enabled across the right scope?
2. Is there telemetry proving the control is active?
3. Are there bypass paths or configuration drift?
4. Are there new false positives, false negatives, or side effects?
5. Are owners and escalation routes still accurate?
6. Do runbooks and tests still match the current implementation?
7. Did the most recent game day test the right failure mechanism?
8. Did residual risk shift due to traffic, dependencies, or business criticality?

### 23.2. Control Inventory

A service can maintain a control inventory:

| Control | Objective | Owner | Evidence | Review Cadence |
|---|---|---|---|---|
| Payment retry budget | Prevention | Payment owner | Integration tests, attempts/op metric | After every retry/client change |
| Payment bulkhead | Mitigation | Platform owner | Concurrency dashboard, fault tests | Quarterly / major config change |
| Unknown payment alert | Detection | On-call/observability | Alert tests and reconciliation lag | Monthly |
| Recovery runbook | Operational readiness | Incident program owner | Game days / incident reviews | Post-incident and quarterly |
| Payment reconciliation | Data safety/recovery | Data owner | Ledger audits and exception reports | Per settlement cycle |

### 23.3. Drift Detection

Controls should be automatically checked where appropriate:

- Config retry attempts do not exceed policy.
- Pool/concurrency limits do not exceed dependency budgets.
- Required alerts exist and route to valid receivers.
- Synthetic schedules are not disabled past allowed windows.
- Degraded-mode feature flags carry expiries.
- Accepted risks are not past review dates.

Do not build an inventory system more complex than the controls themselves without an owner. Start with the most critical, highest-risk controls.

## 24. Game Days: Verifying All Three Improvement Layers

A strong game day does more than inject a fault to see if an alert fires. It checks whether **prevention blocks hazardous conditions, mitigation bounds impact, detection catches accurately, and operators can execute**.

### 24.1. Scenarios by Objective

| Failure Mechanism | Prevention Test | Mitigation Test | Detection Test |
|---|---|---|---|
| **Retry storm** | Verify config/client stays within retry budget. | Inject provider latency/429s; measure outbound caps and bulkheads. | Alert on attempts/logical op, unknown outcomes, and user SLI. |
| **DB saturation** | Check query plans, transactions, and load profile. | Inject lock/pool pressure; pause batches and preserve core flow. | DB pool/lock alerts and on-time logical completion. |
| **Cache stampede** | Test TTL jitter, key/version validation. | Inject hot-key expiry; measure single-flight/origin budgets. | Per-shard ops, origin fetches/misses, and user latency. |
| **Queue backlog** | Check bounded queues and idempotent jobs. | Spike producer rate; test backpressure/priorities. | Oldest age, overdue jobs, DLQ, and completion SLI. |
| **Bad deployment** | Pre-rollout contract/config validation. | Inject regression into canary; bounded rollback. | Canary cohort SLI and change correlation. |
| **Data inconsistency** | Test transaction/idempotency/version guards. | Quarantine/reconciliation/compensation. | Ledger mismatches and unknown-outcome alerts. |

### 24.2. Game Day Procedure

1. Pick an incident/failure mechanism and define sandbox/canary scope.
2. Record baseline user SLIs, dependency health, capacity, and data invariants.
3. Confirm participants, stop authority, rollback, and blast-radius limits.
4. Check prevention guards before injecting faults.
5. Inject a controlled fault, logging event time and expected signals.
6. Observe detection: which alerts fire, how fast, and whether owner/runbook are right.
7. Observe mitigation: blast radius, rejected/deferred demand, core flow, and data correctness.
8. Run recovery, verify reconciliation, and restore normal state.
9. Collect evidence, log false assumptions, and open new action items.
10. Re-evaluate acceptance/effectiveness; never treat a passing game day as proof all production conditions are safe.

### 24.3. Success Criteria

- Fault injection stays within scope and can be stopped/rolled back.
- Prevention tests block targeted unsafe configs or behaviors.
- Mitigation bounds resource, user, and data impact within guards.
- Detection fires accurate signals to the right owner within target time.
- Runbooks are executable within the drill window.
- Participants distinguish triggers, contributing conditions, and downstream symptoms.
- Evidence is archived and new action items get owners, priorities, and acceptance criteria.

## 25. Runbook for Classifying and Managing Post-Incident Actions

~~~text
1. CAPTURE FINDING
   Record evidence, timeline, impact, trigger and contributing conditions.

2. WRITE RISK STATEMENT
   What condition can lead to failure/propagation/user impact?

3. CLASSIFY PRIMARY OBJECTIVE
   PREVENTION: reduce likelihood / eliminate weakness.
   MITIGATION: limit blast radius / consequences.
   DETECTION: shorten recognition / localization.

4. MAP CONTROL LAYER
   Product, architecture, code, config, deployment,
   observability, operations, capability.

5. DESIGN ACTION
   Specify concrete change, scope, risk link and secondary benefits.

6. PRIORITIZE
   Impact, likelihood, exposure, recurrence, risk reduction,
   confidence, cost and time-to-benefit.

7. ASSIGN
   Accountable owner, contributors, reviewer, approver,
   verifier, due date and dependencies.

8. DEFINE ACCEPTANCE
   Testable behavior, threshold, scope, sample/window,
   effectiveness measure and rollback.

9. IMPLEMENT
   Review, test, safe rollout, update runbook/telemetry.

10. VERIFY
    Tests, game day or production evidence; check trade-offs.

11. CLOSE WITH EVIDENCE
    Link PR/tests/dashboard/game day, verifier and residual risk.

12. REVIEW SUSTAINED CONTROL
    Owner, drift, recurrence, effectiveness and review date.
~~~

### Postmortem Facilitator Checklist

- [ ] Finding has concrete evidence and impact?
- [ ] Trigger, contributing condition, latent weakness, and propagation path separated?
- [ ] Action has a primary objective: prevention, mitigation, or detection?
- [ ] Mapped to the appropriate control layer?
- [ ] Action changes a system mechanism rather than merely asking individuals to "be more careful"?
- [ ] Includes risk statement, scope, and incident/finding links?
- [ ] Priority grounded in risk reduction, recurrence, confidence, and time-to-benefit?
- [ ] Has one accountable owner, contributors, reviewer, and verifier?
- [ ] Has due date, dependencies, blockers, and next review?
- [ ] Acceptance criteria are observable/testable?
- [ ] Effectiveness measures combine leading and lagging signals?
- [ ] Side effects and rollback checked?
- [ ] Game day/controlled test proves the control works?
- [ ] Evidence archived and action not closed solely on merge/deploy?
- [ ] Residual risk has approver, rationale, and expiry/review date?

## 26. Common Mistakes in Post-Incident Improvements

| Mistake | Why It Falls Short | Better Practice |
|---|---|---|
| **Adding dashboards only.** | Better detection while cause/impact paths remain intact. | Classify prevention and mitigation too. |
| **Fixing only the trigger.** | Contributing conditions can still amplify other faults. | Fix propagation paths and latent weaknesses. |
| **Every action is "add an alert."** | Cuts neither probability nor blast radius. | Ask questions for all three objectives separately. |
| **"On-call needs to be more careful."** | Lacks mechanism, acceptance, or guards. | Improve safe defaults, tooling, permissions, and verified training. |
| **Closing tickets when PRs merge.** | Unproven runtime or operational effectiveness. | `Verifying` state, game days, and production evidence. |
| **Prioritizing easy tasks.** | Major risks get delayed. | Risk-weighted prioritization and residual risk reviews. |
| **No single accountable owner.** | Work fragments with nobody accountable at the end. | One owner, explicit contributors. |
| **Due dates without capacity.** | Actions stall or close superficially. | Tie to roadmaps, sponsors, and escalations. |
| **Accepted risks without expiry.** | Risks get forgotten and unreviewed when conditions shift. | Approver, rationale, review/expiry date. |
| **Measuring recurrence only.** | Rare incidents not appearing yet do not prove strong guards. | Leading indicators + lagging outcomes + game days. |
| **Optimizing MTTD with overly sensitive alerts.** | False positives and alert fatigue spike. | Signal quality, precision/coverage, and actionability. |
| **Lumping all HTTP 500s as one root cause.** | Taxonomy loses meaning; recurrence data skews. | Reviewed failure mechanisms backed by evidence. |
| **Game days lacking rollback.** | Experiments can cause real impact and be hard to stop. | Scope, abort conditions, owner, safe environment. |
| **Temporary mitigations become permanent.** | Residual risk becomes invisible. | Parent risk, expiry, and systemic roadmap. |
| **Counting closed action items.** | Encourages closing easy work without measuring risk reduction. | Measure verified effectiveness and recurrence/blast radius. |

## 27. Self-Check Exercises and Answers

### Exercise 1 — Classifying an Alert

After an incident, the team adds an alert when payment provider p95 exceeds threshold. Is this prevention, mitigation, or detection?

**Answer:** **Detection** is the primary objective. The alert neither stops provider slowdowns nor bounds impact; add retry budgets/bulkheads for prevention/mitigation.

### Exercise 2 — Circuit Breaker

The team adds a circuit breaker to stop calling a failing dependency. Which layer does this belong to?

**Answer:** **Mitigation**, because it cuts calls and limits propagation once the dependency fails. Contract tests/config validation can serve as supplemental prevention.

### Exercise 3 — Fixing a Query Regression

After a DB saturation incident, the team optimizes a query holding long transactions. How is it classified?

**Answer:** Primarily **Prevention**, as it reduces the condition causing saturation; it may simultaneously increase capacity headroom.

### Exercise 4 — Synthetic Checkout

The team builds a sandbox synthetic checkout per region to test the user journey. What is the primary objective?

**Answer:** **Detection** and recovery verification. It detects broken journeys, yet does not prevent incidents on its own.

### Exercise 5 — One Finding, Three Actions

Provider timeouts trigger a retry storm. Name one action per layer.

**Sample answer:** Prevention: retry budget/deadline/idempotency; Mitigation: outbound concurrency cap/bulkhead; Detection: attempts per logical operation, provider 429, and unknown-outcome alerts.

### Exercise 6 — Vague Action

Is "improve monitoring" ready for the backlog?

**Answer:** **No.** Specify signal, scope, denominator, threshold, owner, alert route, runbook, and acceptance test.

### Exercise 7 — Risk Statement

Write a risk statement for an unbounded queue when workers slow down due to the DB.

**Sample answer:** When DB latency rises, worker throughput drops while producers keep enqueueing unboundedly; backlogs and memory grow, jobs breach deadlines, and the service may lose processing capacity. Scope is queue X and DB-dependent logical jobs.

### Exercise 8 — Ownership

An action is assigned to "Platform team" without a coordinator. What is the management risk?

**Answer:** Nobody is accountable end-to-end; dependencies and deadlines can be dropped. Assign one accountable owner, list contributors, and name a verifier.

### Exercise 9 — Acceptance or Effectiveness?

A PR merged and unit tests passed. Can the action be marked Done?

**Answer:** **Not if the action requires operational/effectiveness verification.** Integration tests, rollout, game days, or production evidence are needed per acceptance criteria.

### Exercise 10 — Prioritization

One bug has low likelihood yet can lose payment data; a minor UI bug recurs often. Should the UI bug take priority due to higher recurrence?

**Answer:** Do not prioritize by recurrence alone. Severe data impact may demand higher priority under risk policy despite low likelihood. Weigh severity, exposure, and obligations.

### Exercise 11 — Risk Scores

One team scores a risk 80 and another scores 40. Can you conclude the first risk is twice as big?

**Answer:** **No.** Ordinal/estimated scores provide relative ranking on an internal scale, not exact probabilities or losses without a validated quantitative model.

### Exercise 12 — Leading vs. Lagging

Canary deployment share rose from 20% to 95%, yet change-induced incidents did not fall. What do those two metrics represent?

**Answer:** Canary coverage is a **leading indicator**; incidents are a **lagging indicator**. Inspect canary signals, thresholds, traffic representativeness, and rollback behavior—not just whether canary is enabled.

### Exercise 13 — MTTD

An alert fires faster, yet false positives jumped 10x. Can we conclude detection improved?

**Answer:** **Not yet.** Evaluate precision, false negatives, alert fatigue, actionability, and user impact; MTTD alone is insufficient.

### Exercise 14 — Merging Findings

Three postmortems all propose an overdue-payment alert. Can they merge into one shared action?

**Answer:** **Yes**, provided links to all three incidents/findings, scopes, and residual risks are kept. The shared owner must track blockers and priority.

### Exercise 15 — Accepted Risk

An action is deferred indefinitely due to lack of capacity and labeled "accepted risk" with no approver or review date. Is this valid?

**Answer:** **Incomplete.** It requires an authorized approver, rationale, scope, existing controls, and an expiry/review date.

### Exercise 16 — Mitigation Side Effects

A rate limit keeps the DB healthy yet rejects 50% of checkout requests. Did the mitigation succeed?

**Answer:** Containment may have cut DB impact, yet rejected demand, fairness, and business outcomes must be evaluated. You cannot declare the overall risk solved.

### Exercise 17 — Game Day

A game day only confirmed an alert fired, without testing mitigation or recovery. Were all three layers verified?

**Answer:** **No.** Detection was partially tested; prevention guards and mitigation blast-radius/recovery behavior still need testing.

### Exercise 18 — Recurrence

During the quarter, zero incidents of the same failure mechanism occurred, yet nobody tested the new guard in a drill. Can we claim absolute prevention effectiveness?

**Answer:** **No.** Zero recurrence in a period is limited lagging evidence; verify leading indicators, tests/game days, and check whether traffic exposure was sufficient.

### Exercise 19 — Secondary Objectives

A canary rollout catches regressions early and rolls back before spreading. How should the primary objective be recorded?

**Sample answer:** Primary is prevention/change safety or mitigation depending on the risk statement; secondary benefits are detection and blast-radius reduction. Define criteria for each benefit.

### Exercise 20 — Closing an Action

A retry-budget action deployed and integration tests passed, yet no provider-timeout game day ran and attempts/logical operation has not been measured. Can it close Done?

**Answer:** Under the defined acceptance criteria, **no**. Move to `Verifying`, run the game day/controlled test, and verify the metric in scope. If un-verifiable, the risk owner must decide and record residual risk.

## 28. Conclusion

**Post-incident improvements must be classified by the risk they change.** Prevention reduces trigger likelihood or eliminates weaknesses; mitigation bounds blast radius and consequences; detection shortens the time to notice, localize, and verify. A strong postmortem usually yields actions across all three layers rather than merely adding alerts or rewriting docs.

For actions to deliver value, connect **evidence → finding → risk statement → objective → control layer → owner → acceptance → effectiveness**. Prioritize by impact, likelihood, exposure, recurrence, confidence, and time-to-risk-reduction. Assign one accountable owner, log dependencies and residual risk, and never mark Done just because code merged. Use leading indicators, lagging outcomes, game days, and periodic reviews to ensure controls stay effective across future releases.

A mature improvement program never promises incidents will never happen. It proves the system is **less likely to repeat known failure mechanisms, able to isolate and shrink impact when faults occur, and faster to detect with trustworthy evidence**. That is how postmortems become durable operational capability rather than a short-lived ticket list.

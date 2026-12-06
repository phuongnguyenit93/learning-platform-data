# Recording the Status of Fixes, Workarounds, and Residual Risks

Once the system is serving users again, the question **"Is the incident fixed?"** often cannot be answered honestly with a single word "yes". Sometimes on-call has only rolled back a faulty version; the database stays stable only because report jobs are throttled; a feature flag remains OFF; a few uncertain transactions are still being reconciled; and the long-term fix has not yet deployed. If the record simply says "Resolved" without clarifying **what is fixed, what is temporarily shielding the system, and what risks remain**, the next shift may accidentally remove a safeguard and trigger a recurrence.

In the **Incident Closure** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module, this skill connects detection, impact severity classification, *Incident Command* coordination, investigation, and mitigation to recovery verification, emergency communications, blameless postmortems, runbook improvements, and drills. The goal is for all parties to understand **the real state of the system at closure**, know who is accountable for unfinished items, and have enough evidence to continue safely after Incident Command ends.

**Key takeaway:** *Service recovery* is the outcome for users; a *fix* is a change targeting the failure mechanism; a *workaround/temporary mitigation* is a way to reduce impact while the underlying condition may still exist; *residual risk* is the likelihood and consequence that may still materialize. These four concepts are related, yet **none can substitute for another**.

## Learning Objectives

After this lesson, learners can:

1. Distinguish permanent fixes, partial fixes, mitigations, workarounds, compensating changes, and residual risks.
2. Accurately record proposed, implemented, applied, verified, monitored, and removed states for each change.
3. Maintain a temporary mitigation inventory with before–after values, owners, review deadlines, removal preconditions, and safe fallback if removal fails.
4. Describe residual risks by scenario, exposure, user/data scope, detection signals, safeguards, risk acceptor, and escalation conditions.
5. Use technical and business evidence to verify status; avoid claiming "fixed" merely upon issuing a command or without testing.
6. Hand off information and communicate recovery levels honestly and consistently before closing an incident.

## 1. Why Record Three Separate Status Categories?

A checkout incident may go through the following sequence:

1. A new release causes a retry storm that overloads the database.
2. On-call rolls back to the old release and lowers report worker concurrency.
3. Valid checkout recovers, while the report queue continues accumulating jobs.
4. Engineering prepares a retry-budget fix; the fix has only passed staging, not deployed to production.
5. Data from timed-out transactions is being reconciled and not yet fully confirmed.

At this point:

- **Core flow recovery:** may be verified.
- **Rollback:** applied and effective, yet not necessarily a *permanent fix*.
- **Report worker limit:** remains an active temporary mitigation.
- **Retry fix:** not yet in production, cannot be marked "fixed in prod".
- **Recurrence risk and backlog:** still present, requiring owners and alerts.

Recording a single generic `FIXED` status obscures all of these conditions. A trustworthy record should manage **three linked registers**:

| Register | Answers the Question | Tracked Items | Example |
|---|---|---|---|
| **Fix & change ledger** | Which change addresses the failure mechanism, how far along is it, and how was it verified? | Code, config, schema, data correction, infra, long-term controls | Retry budget fix merged, rollout pending |
| **Mitigation inventory** | What is currently keeping the service safe that needs monitoring/removal? | Flag OFF, traffic shift, lowered quota, paused worker, manual guard | Report concurrency throttled |
| **Residual risk register** | What could still happen, who is affected, and who manages it? | Recurrence risk, uncertain data, backlog, DR gap, monitoring blind spot | Backlog may miss deadline if traffic spikes |

One item can link across multiple registers: a feature flag OFF is a mitigation; it may create a risk of missing recommendation functionality and have an action item to improve retries; however, **do not duplicate inconsistent status across multiple separate tickets**. Maintain IDs, links, and one designated source of truth per item.

## 2. Terminology: Mitigation, Fix, and Recovery Are Not Synonymous

| Term | Working Definition | What Has Been Proven | What Still Needs Checking |
|---|---|---|---|
| **Mitigation** | Action lowering current impact or blocking error spread | One harm vector reduced per metrics/SLIs | Does underlying bug remain, side effects, removal conditions |
| **Workaround** | Alternative operating mode to continue serving under abnormal conditions | Alternative path achieves acceptable service level | Sustainability, customer obligations, cost, and new risks |
| **Partial fix** | Fix resolving only a subset of failure conditions/variants | Tested scenarios improved | Other variants, tenants, regions, older versions |
| **Permanent fix candidate** | Solution expected to eliminate or control the long-term root mechanism | Suitable design, code, or tests exist | Production rollout and operational evidence |
| **Fix verified in production** | Fix applied to intended scope and verified under representative load/scenarios | Effective against defined acceptance criteria and guardrails | Regression tracking, behavior under unseen load/conditions |
| **Restoration** | User features/journeys meet recovery criteria | End-to-end outcome and data safety within verified scope | Root cause not necessarily eliminated |
| **Rollback** | Reverting code/config to a prior state to reduce errors | Reverted behavior genuinely took effect | Data, schema, queues, external side effects do not auto-revert |
| **Residual risk** | Adverse scenario still likely to occur after current controls | Exposure, consequence, signal, and owner described | Whether risk is accepted, further reduced, or response must continue |

The word "permanent" should be used cautiously: a verified fix may eliminate a **known failure mechanism**, not prove the service will never have a similar incident. When root cause remains a hypothesis, record `candidate fix` and evidence scope rather than prematurely promoting it to "root cause fixed".

### Mapping Incident Status Against Fix Status

| Situation | Can Incident Command Close? | How to Record Honestly? |
|---|---|---|
| Core flow stable via rollback; bug still in new release | Possible, depending on policy and risk | "Service restored on previous release; fix for v2 pending" |
| Fix merged but not deployed | Do not use this as grounds to auto-close | "Fix merged, not in production"; closure must rely on actual outcomes |
| Feature flag disables non-essential feature for bounded time | Possible if approved by business | "Core recovered; recommendations degraded, flag OFF, owner & review date" |
| Queue nearing TTL and losing accepted entitlements | Usually unsafe to close | "Residual impact active; escalation/mitigation required" |
| Security/authorization issue still permits unauthorized access | Never close merely by creating a follow-up | "Safety guardrail not met; contain and escalate" |
| Production fix verified; architectural follow-ups remain open | Usually allowed per policy | "Fix verified; long-term prevention tracked in follow-up" |

**Closing active response** and **completing long-term remediation** can be two separate milestones. Yet an actively harmful or uncontrolled risk cannot become "post-incident work" simply by changing a ticket's status.

## 3. State Model for a Fix

A fix's state should reflect **evidence**, not the implementer's subjective confidence.

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Implementing: Fix approach selected
    Implementing --> ReadyForValidation: Code/config/data change ready
    ReadyForValidation --> ValidatedPreProd: Tests pass within clear scope
    ValidatedPreProd --> RollingOut: Controlled rollout begins
    RollingOut --> AppliedInProd: Evidence change actually applied
    AppliedInProd --> VerifiedInProd: SLIs and safety guardrails pass
    VerifiedInProd --> Monitoring: Watch for regressions and delayed effects
    Monitoring --> Sustained: Stable results over chosen window
    RollingOut --> Halted: Stop condition hit
    AppliedInProd --> Halted: Stop condition hit
    Halted --> Reassess: Assess safe rollback/roll-forward
    Reassess --> Implementing: Adjust fix approach
```

This diagram is **illustrative**; organizations are not required to use these exact state names. An emergency patch may be deployed before completing all pre-production tests, provided **missing test coverage and risk acceptance decisions** are clearly recorded. Never mark `VerifiedInProd` just because CI is green or the deploy controller reports success.

### Six Questions to Verify a Fix

1. **Target:** which failure mechanism does the fix address, and is the root-cause hypothesis solid?
2. **Artifact:** which commit, image digest, config revision, migration ID, or data change?
3. **Scope:** where in production is it applied—which regions/clusters/tenants—and have any old clients or background workers not received it?
4. **Effectiveness:** do live traffic, runtime config, logs/traces, and data state show the fix path executing?
5. **Outcome:** do user journeys, SLIs, errors/retries, and guardrails meet targets?
6. **Regression:** are there side effects on other regions/cohorts, when load shifts, or when mitigations are removed?

Only when the relevant points are answered should you record "verified" with **explicit context and observation window**.

### Sample Fix Status Table

| ID | Failure Mechanism / Target | Artifact & Scope | True Status | Evidence | Next Step and Owner |
|---|---|---|---|---|---|
| FIX-01 | Reduce retry amplification on Inventory | Linked commit/digest; staging | Validated pre-prod | Timeout + load tests pass criteria | Production canary, Checkout owner |
| FIX-02 | Reduce reporting transaction locks | Query/index revision on one shard | Applied, validation pending | DB query QPS dropped, peak sample missing | Check business SLI and lock waits |
| FIX-03 | Recover verified corrupt records | Data correction plan, restricted reconciliation list | Proposed/awaiting approval | Inventoried IDs and source outcomes | Data owner evaluates side effects |

These examples do not represent a real system. Production values must come from change logs, deploy systems, and reliable telemetry; never leave `owner`, `evidence`, or `next review` blank while impact persists.

## 4. Different Fix Types Require Different Evidence

### 4.1. Code and Deployment

- Record immutable **commit SHA, image digest, or build ID**, not mutable tags like `latest`.
- Record before–after releases/revisions, canary percentage, target regions, deploy time, and when traffic actually shifted.
- Verify readiness **and serving**, especially for multi-region rollouts, older client versions, or workers on separate schedules.
- Cross-check SLIs per operation, retry attempts, business completions, and downstream capacity.
- Check whether rollback remains feasible if schema/data changed.

**CI passed** and **deployment succeeded** are process evidence, **not substitutes for production effectiveness verification**.

### 4.2. Configuration, Feature Flags, and Service Mesh

Config changes are fast yet may **propagate unevenly** due to caching, client-side evaluation, sidecars, policy precedence, or controller reconciliation loops overwriting them.

Record:

1. Config key/path/rule and scope.
2. Before value, after value, revision, and approver.
3. How real runtime behavior was verified, e.g., before/after request volume to the dependency.
4. TTL/timebox, change permissions, and removal procedure.
5. Risk of removal causing thundering-herd load or exposing unfixed bugs.

A flag left OFF after an incident needs **a rationale and review date**. If the flag is still blocking an unrecovered dependency, do not flip it back ON just to clear a checklist.

### 4.3. Data or Schema Fixes

This category is **hard to reverse**. Record separately:

- Record scope and verification list source; protect sensitive data.
- Migration version and compatibility matrix between old/new code.
- Modified records, transaction state, and checkpoints.
- Before–after reconciliation, third-party side-effect checks.
- Backup/restore plan aligned with RPO/RTO and safeguards against overwriting valid transactions.
- If compensating actions are needed, explicitly note they are **not automatic rollbacks**.

Rolling back code does not undo issued invoices, captured payments, or committed records. A data-fix script exiting with code 0 does not prove data is right; inspect business outcomes and exceptions.

### 4.4. Infrastructure and Topology Changes

For database failovers, region routing, cache resharding, or scaling replicas, verify:

- Writer/leader ownership and fencing mechanisms for stateful writes.
- Replication lag, data freshness, idempotency, quotas, and shared services.
- Desired/Ready/Serving replicas, network routes, long-lived sessions, and lingering traffic.
- Peak load capacity, cold caches, and rollback/failback readiness.

A new region serving traffic successfully does not mean **the old region is safe for failback**, especially if new writes already landed on the standby region.

## 5. Mitigation Inventory: Every Workaround Must Have a Lifecycle

Temporary mitigations keep the service afloat, but if forgotten they become **unowned operational debt**: a lowered quota rejects customers; a paused job misses reporting deadlines; a routing workaround increases cross-region cost and latency.

### 5.1. Minimum Fields

| Field | Content | Rationale |
|---|---|---|
| **ID and mitigation type** | MIT-01, feature flag/traffic shift/pause/concurrency limit | Exact traceability |
| **Activation reason** | Hypothesis and impact being mitigated | Know when it is no longer needed |
| **Scope** | Service, operation, region, tenant, queue, cluster | Avoid removing in the wrong place |
| **Status** | Active, partially active, planned removal, safely removed | Avoid confusing config request with live behavior |
| **Before–after values** | Replicas, flag, quota, retry, route, concurrency | Reference baseline for reviewing restoration |
| **Effectiveness evidence** | User SLIs, workload, downstream, data | Avoid keeping ineffective workarounds |
| **Known side effects** | User rejections, queue age, data freshness | Make trade-offs explicit |
| **Owner and decision authority** | Direct monitor, removal approver | Prevent running overrides without ownership |
| **Timebox/review milestone** | Scheduled review point, not necessarily auto-expiry | Prevent workarounds from persisting indefinitely |
| **Removal preconditions** | Verified fix, headroom, data safety, canary and window | Avoid re-enabling too early |
| **Removal steps and stop path** | Drain, staged resume, rollback/roll-forward, escalation | Avoid triggering a second incident |
| **Links** | Incident, fix, risk, runbook, dashboard, and tickets | Keep status consistent |

### 5.2. Lifecycle of a Workaround

```mermaid
flowchart LR
    A["Proposed"] --> B["Activated and effective"]
    B --> C["Monitored / ongoing side effects"]
    C --> D{"Removal preconditions met?"}
    D -->|Not yet| E["Maintain with timebox, review and update risks"]
    E --> C
    D -->|Yes| F["Staged removal with stop thresholds"]
    F --> G{"Core flow + data remain safe?"}
    G -->|Yes| H["Removed and verified; close MIT"]
    G -->|No| I["Halt removal, adjust/restore guard safely"]
    I --> C
```

When urgent containment is needed to stop data corruption, emergency mitigation can be activated before full evaluation; **fill in the record and owner immediately once the system is safe**.

### 5.3. Inventory Template for Common Mitigations

| Mitigation | What to Watch While Active | Reference Removal Preconditions | Risk of Rushed Removal |
|---|---|---|---|
| **Feature flag OFF** | Degradation level, lingering backend calls, data/event impact | Dependency/fix healthy, canary ON, SLIs pass | Retries/timeouts recur, required data lost |
| **Tightened rate limit/load shedding** | Rejected/original requests, tenant fairness, retries, downstream saturation | Headroom exists, step up quota with guardrails | Burst traffic causes second outage |
| **Lowered worker concurrency / paused job** | Queue oldest age, TTL, DLQ, SLA, and ACKs/leases | Safe capacity, backlog/drain plan, idempotency | Duplicate jobs, expired retention, overloaded writer |
| **Traffic shifted off region/revision** | Target region, cost/quota, old sessions, data consistency | Source region and data verified, failback runbook | Split-brain, cold cache, dropped connections |
| **Tightened retry budget** | Transient error rate, business success, downstream QPS | Bottleneck fixed, controlled policy loosening | Retry storm |
| **Forced circuit breaker OPEN** | Rejections, valid/invalid fallback, user flow, probes | Upstream recovered and half-open probes pass | Extended block drops features; hasty close triggers surge |
| **Scaled-up replicas** | CPU, Ready/Serving, DB connections, quota, cost | Load baseline and headroom sufficient, safe drain | Killing in-flight jobs or re-creating bottleneck |
| **Manual operational intervention** | Who runs it, cadence, audit, human error potential | Automated/standard path proven safe | Loss of control across shift handoff |

Note: "restoring the old config" is **not always the right choice**. If the pre-incident config caused the failure, removing the workaround must move to a **new safe target state**, not necessarily back to all pre-incident values.

## 6. Residual Risk: Describe a Scenario, Not a Generic Label

A line reading "RISK: Medium" does not tell on-call what to do if trouble returns. **Residual risk** should be written as a **scenario with trigger conditions and consequences**:

> "If report workers remain throttled while report generation traffic spikes, message age could exceed completion deadlines before the fix deploys, causing customers to receive delayed reports; oldest queue age alerts are active and the owner can raise throughput within safe DB quotas."

Sentence pattern:

**If** [trigger condition] **then** [adverse event] **may cause** [impact] **on** [affected target], **due to** [control gap/limitation], **currently mitigated by** [mitigation], **monitored via** [signal], **with response at** [threshold] **by** [owner].

### 6.1. Minimum Risk Profile

| Field | Required Content |
|---|---|
| **ID, source** | RISK-01 linked to relevant incident/fix/MIT |
| **Trigger scenario** | Traffic returning to peak, vendor failure, cache TTL expiry, rising replica lag |
| **Impact scope** | Features, users, tenants, regions, data, or obligations |
| **Consequence** | Latency, rejection, lost/duplicate data, security, DR, financial |
| **Current exposure** | Frequency or condition system currently faces; record UNKNOWN if unmeasured |
| **Likelihood and impact severity** | Per policy scale, with assumptions/confidence |
| **Active controls** | Workarounds, quotas, guardrails, monitoring, runbooks |
| **Unverifiable aspects** | Missing client telemetry, late callbacks, untested peak load |
| **Detection signals/escalation criteria** | SLIs, queue age, replication lag, duplicate detectors, 429/503 |
| **Owner and acceptor** | Day-to-day manager, risk approver per policy |
| **Review/mitigation deadline** | Review date/milestone, tasks, and acceptance criteria |
| **Contingency plan if triggered** | Harm containment, rollback/roll-forward, notice, reopen incident |

### 6.2. Do Not Use Scores as an Excuse to Ignore Severe Risks

A *likelihood × impact* matrix helps **prioritize**, yet numeric scores never override safety constraints. Risks of duplicate charges, cross-tenant data leaks, authorization bypasses, or dual writers may be **unacceptable** even at low observed frequency. Always follow organizational security, legal, data, and business obligations.

Qualitative example table:

| Consequence / Likelihood | Low | Medium | High |
|---|---|---|---|
| **Low, easily reversible** | Can monitor with owner | Consider further reduction | Prioritize near-term fix |
| **Significant consequence** | Needs controls and proper approval | Usually needs concrete plan before closure | Likely not ready to close |
| **Severe/hard to reverse** | Do not auto-accept; specialist review | Prioritize containment/escalation | Do not defer to administrative follow-up |

This is **not** an official policy matrix. Thresholds and approval authorities are determined by each organization; if undefined, record that formal approval is missing instead of self-marking "risk accepted".

### 6.3. Distinguishing Managed Risks from Unknowns

- **Known and controlled:** evidenced, current controls effective, owner and reaction thresholds defined.
- **Known but not yet controlled:** scenario and impact understood, but mitigation/monitoring insufficient.
- **Unknown exposure:** lacks data to assess exposure or unable to bound affected scope.
- **Accepted residual:** risk approved **by proper authority**, with specific time limits and bounds.

**UNKNOWN is not PASS**, nor does it automatically become `ACCEPTED` at shift change. Missing telemetry for severe side effects requires gathering evidence, keeping guards active, or escalating before deciding closure.

## 7. Linking All Three Registers into One Actionable Record

Instead of a flat checklist reading "fix pending, flag OFF, risk medium", link them:

```mermaid
flowchart TD
    I["Incident INC-EXAMPLE"] --> F["FIX-01: cap retries on Inventory"]
    I --> M["MIT-01: Recommendation flag OFF"]
    I --> R["RISK-01: retry storm recurs if flag enabled"]
    I --> Q["RISK-02: report backlog misses deadline"]
    F -. "Removal precondition" .-> M
    M -. "Currently reduces exposure" .-> R
    Q --> W["MIT-02: report concurrency limit"]
    F --> V["Test, deploy, production SLI evidence"]
    M --> X["Owner, review_at, restore steps"]
    R --> Y["Trigger, impact, acceptance, alert"]
    Q --> Y
```

**One risk may be controlled by multiple safeguards**, and one mitigation may introduce **new risks**. For example, pausing consumers protects the DB yet grows backlog, whereas re-enabling 100% of consumers at once may trigger a load surge. The record must help the team choose **the least harmful option in the current state**.

### Status Relationships the Record Should Answer

1. Which MIT is kept active because which FIX is not yet verified?
2. If the FIX deploys successfully, which MIT is considered for removal first, and in what order?
3. Removing a MIT could re-trigger which RISK, and which metric detects it early?
4. Which RISK remains **even after** the fix deploys, such as transactions requiring reconciliation?
5. Who has authority to mark a risk accepted or close a residual item?
6. If closure is approved, who owns the state once the IC disbands coordination?

## 8. Evidencing and Timestamping Every Status

One of the most common mistakes is letting **a status true at 10:00 but no longer true at 14:00** remain in reports and handoffs.

### 8.1. Source and Timestamp Fields

| Field | Usage |
|---|---|
| `observed_at` | When metric/event was measured; includes timezone |
| `recorded_at` | When operator logged it in the record |
| `effective_at` | When behavior change was verified |
| `verified_at` | Timestamp/window close meeting acceptance criteria |
| `as_of` | Which snapshot the status applies to |
| `source` | Dashboard/query link, trace, audit, deploy, or ledger |
| `scope` | Regions/clusters/tenants/operations/revisions covered by evidence |
| `confidence` | Confirmed, estimated, unknown per clear definitions |

Prefer ISO 8601 timestamps with timezones, e.g., `2026-11-20T09:24:00Z`. Use one standard format across the record and separate event-time from ingestion-time when logs, webhooks, or queues lag.

**"Verified in production" must specify scope and observation window.** A healthy 2% traffic canary does not prove all tenants and regions are healthy, nor does it prove a peak-only bug is gone.

### 8.2. Checking Runtime State Instead of Config Tables Alone

| Action | Config Evidence | Effectiveness Evidence | Business Evidence |
|---|---|---|---|
| Code rollback | Old deploy revision/digest | Real requests/workers running that revision | Valid completions and accurate data |
| Flag OFF | Flag store revision OFF | Calls to blocked branch stopped | Core flow accurate, secondary feature degraded per commitment |
| Lower concurrency | Worker config/desired replicas | In-flight, dequeue, DB QPS actually dropped | Checkout improves, backlog safe |
| Region shift | New routing weight | RPS, connections, and writer at source/target | Users in both regions receive accurate outcomes |
| Scale replicas | Desired count | Ready/Serving and traffic distribution | Completed transactions rise, downstream not overloaded |
| Data repair | Script/job reported completed | Post-update records/ledger reconciled | No remaining business discrepancy or new side effects |

A pretty dashboard on a service drained of traffic is not proof of user recovery; measure **where traffic lands and the original-request denominator**. Likewise, shrinking queue depth can come from TTL expiry or DLQ moves, not necessarily successful completion.

## 9. Evaluating Closure Conditions When the Fix Is Incomplete

There is no universal rule requiring every long-term fix to deploy before closing an incident. Process depends on incident type, risk, and organizational authority. However, to end **active response** responsibly, distinguish:

- **Verified recovery:** users complete critical journeys accurately; errors and capacity within acceptable bounds.
- **Correctness and safety:** no data/security invariants actively broken or uncontrolled hazards remaining.
- **Workaround sustainability:** maintainable within allowed duration, with consequences and costs assessed.
- **Residual risk:** has owner, trigger conditions, detection thresholds, and properly authorized acceptance.
- **Long-term fix plan:** fix ticket with scope, owner, deadline, acceptance criteria, and completion dependencies.
- **Handoff and communications:** next shift, support, and stakeholders know exactly what is still not operating normally.

### Conceptual Decision Flow

```mermaid
flowchart TD
    A["Response reduced impact"] --> B["Verify user outcomes, safety, and downstream"]
    B --> C{"Severe ongoing impact / broken invariants?"}
    C -->|Yes| D["Keep response active, contain harm, escalate"]
    C -->|No| E["Inventory FIX + MIT + RISK"]
    E --> F{"Every active MIT has owner, timebox, and restore plan?"}
    F -->|No| G["Add owner/runbook or continue response"]
    F -->|Yes| H{"Residual risks bounded and properly approved?"}
    H -->|No/Unknown| I["Gather evidence, contain, or request decision"]
    H -->|Yes| J["Lock snapshot, hand off, announce"]
    J --> K["IC/authorized delegate decides closure"]
    K --> L["Monitor risks, validate fix, remove MIT safely"]
    G --> E
    I --> E
```

If a mitigation still delays a contractual entitlement and approaches deadline, you cannot simply write "risk accepted" without approval to close. If there are signs of duplicate charges or broken authorization, prioritize containment, reconciliation, and proper security/business procedures.

### What Does "Risk Acceptance" Require?

At minimum, identify: **authorized acceptor, reviewed evidence, scope boundaries, expiration timebox, breach detection conditions, and who owns further reduction**. An on-call engineer feeling recurrence likelihood is low does not mean business, data, or security stakeholders have accepted the risk.

## 10. Incident Command: From Emergency Change to Accountable Handoff

### 10.1. Roles and Decision Authority

| Role | Fix Status | Temporary Mitigations | Residual Risk |
|---|---|---|---|
| **Incident Commander** | Confirm response targets/closure criteria | Inventory active changes and accountable owners | Decide or escalate acceptance per policy; finalize closure |
| **Technical Lead / on-call** | Provide build, config, scope, deploy & SLI evidence | Actively control, test restoration, verify consequences | Define technical details, triggers, alerts, response capability |
| **Data / Security Owner** | Verify data fixes, permissions, writers, consistency | Assess stateful/data-changing mitigations | Evaluate inviolable invariants and approval authority |
| **Product / Business Owner** | Lock business success criteria | Assess slow/disabled features, deadlines, entitlements | Evaluate consequences and approve trade-offs within authority |
| **Communications Lead** | Accurately phrase "fix unverified/verified" | Announce still-degraded features | Communicate confirmed risks/limits without speculation |
| **Scribe / Incident Recorder** | Save evidence links and timeline | Compile MIT inventory and review dates | Maintain risk register, decisions, approvers, and versions |

One person may cover multiple roles in small teams, yet **never skip designating who holds risk-acceptance authority** and who assumes accountability once the IC leaves the channel.

### 10.2. Pre-Closure Review

A brief walkthrough:

1. **Technical lead:** "Which versions are services running? Which fixes have production evidence? Which are only candidate fixes?"
2. **On-call/SRE:** "Which flags, quotas, routes, workers, or breakers differ from baseline? Which mitigations are intentionally kept?"
3. **Data/Domain owner:** "Are there unknown transactions, missing/duplicate events, replication lag, overdue jobs, or anomalous access?"
4. **Product/Business:** "Is the degraded functionality within acceptable limits and what support do customers need?"
5. **Communications:** "Does the resolved announcement accurately reflect what is verified vs. unrecovered?"
6. **IC:** "Does every fix/MIT/risk have an owner, evidence, review date, and breach response? Are exceptions approved?"
7. **Scribe:** Record snapshot version, timestamps, confirmers, and follow-up tickets.

Crucial point: **before the IC concludes coordination, accountability must not vanish along with the bridge call**.

## 11. End-to-End Scenario: Checkout Recovers While Retry Fix Is Not Yet in Production

**Hypothetical context:** An e-commerce platform has Checkout API, Recommendation API, Report workers, and a shared database. After a release, Recommendation slows down causing Checkout to retry excessively, while report workers contend for DB connections. The Incident Commander coordinates a rollback and throttles background load. Core ordering recovers, but the long-term retry fix is still in testing.

Timestamps and numbers below are **illustrative only**, not universal metrics, SLOs, or thresholds.

### 11.1. Observed Milestones

| UTC Time | Event and Evidence | Status Interpretation |
|---|---|---|
| 09:03 | Checkout valid completion drops, p95 and timeouts rise | Incident causing active impact |
| 09:06 | Alert fires; on-call verifies and opens incident | Detection/triage |
| 09:10 | Traces show Recommendation timeouts + rising retries | Technical hypothesis, sole cause not yet proven |
| 09:12 | IC approves checkout v2 rollback and temporarily throttles report concurrency | Mitigation action decided |
| 09:16 | New requests mostly hit v1; report QPS drops; DB headroom recovers | Mitigation effective |
| 09:24 | Valid checkout completion and latency meet locked thresholds; data checked | Core flow verified recovered |
| 09:32 | Report queue has 18,000 jobs, retention sufficient per current assessment | MIT active with managed side effects |
| 09:41 | Retry budget fix passes code review and staging tests | Fix candidate, **not** production verified |
| 10:00 | Data owner reconciles pending checkouts within defined scope | Data gate evidenced as of snapshot |
| 10:15 | IC reviews FIX/MIT/RISK, owners accept remaining items | Closure may be considered per policy if other gates pass |

### 11.2. Fix Ledger at 10:15 Snapshot

| ID | True Status | Evidence | Should Not Say | Next |
|---|---|---|---|---|
| FIX-01: rollback v2 → v1 | Applied & user recovery verified within measured scope | Deploy revision, route RPS, checkout SLI | "v2 bug permanently fixed" | Keep v1, monitor SLO, maintain rollback window |
| FIX-02: retry budget for v2 | Validated in staging; production rollout pending | Code review, retry storm test | "Fixed in production" | Canary v2, measure attempts/original, errors, and data |
| FIX-03: reduce long-term DB contention | Investigation/action item proposed | Traces/DB lock baseline | "Database optimized" | Profile, load test, evaluate pool/quota isolation |

### 11.3. Active Mitigation Inventory

| ID | Active State | Consequence/Guardrail | Owner and Removal Preconditions |
|---|---|---|---|
| MIT-01: route to v1 | New traffic on v1; v2 isolated | Watch old sessions, schema compatibility, v1 SLIs | Checkout owner; re-canary v2 after FIX-02 verified |
| MIT-02: report concurrency throttled | Queue accumulates jobs while DB stabilizes | Oldest age, TTL, DLQ, overdue reports | Reporting owner; step up when DB has headroom |
| MIT-03: Recommendation optional path OFF | Recommendations hidden in some flows | No required data lost, price checks intact | Product owner; staged cohort enable once upstream healthy |

### 11.4. Residual Risks

| RISK | Scenario | Impact | Controls and Owner | Decision |
|---|---|---|---|---|
| RISK-01 | v2 re-enabled before retry policy verified | Retry storm, checkout outage | Freeze v2 rollout, canary gate, attempts/original alert; Checkout owner | Do not remove MIT-01 until gate passes |
| RISK-02 | Report backlog grows faster than drain capacity | Reports miss deadlines, customer complaints | Queue age/TTL alert, throttle producers if needed, safe DB quota; Reporting owner | Accept only within approved limits |
| RISK-03 | Pending checkouts receive late callbacks | Uncertain transaction states, duplicate retry risk | Idempotency IDs, reconciliation, support; Payment owner | Must assess risk and approve per policy |
| RISK-04 | Recommendation re-enabled while upstream unhealthy | Higher checkout latency/fan-out | Flag OFF, monitoring, staged enable; Product owner | Review at locked window |

**Nuance:** Healthy checkout does not mean the platform is back to 100% functionality. One organization may allow closing Incident Command **with managed/accepted residuals**; another requires full restoration. Mandatory rule: the record **must not mark FIX-02 verified**, hide the backlog, or leave uncontrolled data risk.

### 11.5. Appropriate Closing Message

> "The core ordering flow has been verified recovered after reverting to a stable revision and limiting background load. Some recommendation and report processing features remain in controlled degraded mode. The long-term retry fix is undergoing release validation and is not yet fully deployed to production. Backlogs and transactions under reconciliation have dedicated owners, monitoring, and escalation conditions. Active coordination closure will be decided per closure policy once mandatory gates are verified."

Never write "incident completely fixed" when the root cause remains unpatched or protective measures still carry the load.

## 12. Tricky Case: Payment Timeouts and Data Fixes That Do Not Simply Undo

A Payment worker sent charge requests to the gateway and timed out before receiving responses; consumers then retried. Responders stopped retries and put uncertain transactions into `pending reconciliation`. Code using idempotency keys has been written, but provider validation is not yet complete.

**Record the three registers as follows:**

- **FIX:** Idempotency fix is in candidate/under-validation status; not claimed end-to-end effective in production.
- **MIT:** Retries paused for the uncertain transaction cohort; includes owner, count, timeout, and alternative lookup/reconciliation workflow.
- **RISK:** Charges may have succeeded while internal state is unsynced; risk of duplicate charges if unprotected retries occur, carrying financial and user-entitlement impact.

Do **not** close this scenario by marking all pending as failed, ACKing messages, or reverting code while ignoring committed side effects. Classify by transaction ID/idempotency key, ledger, and provider response; compensating actions like refunds must be approved and reconciled. If transactions are **still being duplicated uncontrollably**, that is an active safety hazard, not a normal residual to file as a ticket.

### Verification Evidence to Record

| Question | Reliable Evidence | Gaps to State Explicitly |
|---|---|---|
| Did the gateway charge the customer? | Transaction ID lookup and provider events/ledger | Response timeout does not prove failure |
| Are there duplicate transactions? | Idempotency audit, vendor and internal ledger reconciliation | Client logs may miss late callbacks |
| Have retries genuinely stopped? | Attempts per logical operation, worker dequeue, effective policy | Disabling retries at one layer may leave other layers active |
| Is the fix safe? | Failure injection tests, sandbox and production canary per contract | Staging tests may not cover all vendor conditions |
| Can it close? | Risk controlled, transactions free of ongoing harm, proper owner/deadline/approval | No generic baseline replaces payment policy |

## 13. Tricky Case: Database Failover and Actions That Cannot Be "Undone"

Following a region A outage, the database writer was promoted to region B. Apps in B serve well, yet A has not finished syncing data for failback. The team plans to close the incident and write "rollback available".

That wording is **dangerous** because:

- Failback is not merely flipping DNS or a load balancer.
- Post-promotion, B may have accepted new writes that A lacks.
- Writer ownership, fencing, and replication must be verified before switching roles.
- Degraded DR posture creates major risk if region B subsequently fails.

A safer record:

| Item | Status |
|---|---|
| **FIX/infra change** | Failover to B effective and write path verified within measured scope |
| **MIT** | B serving as temporary or long-term primary per decision; routing/writer ownership config recorded |
| **RISK** | Reduced redundancy until DR is restored; RPO/RTO dependent on replica state |
| **Safety conditions** | Writer fencing, replication, data correctness, failback via stateful runbook |
| **Owner** | Data Platform/DBA, IC, or risk-accepting role per policy |

Active response can close once B serves safely and DR risk is assessed/approved with proper authority, depending on process. **Never** close on HTTP 200 alone if split-brain risk exists or authorized writer ownership is undetermined.

## 14. Special Case: A Workaround Kept Active Too Long

Suppose after a search cluster incident, the team disables indexing and serves stale data. Users can search, 5xx nearly vanishes, so a team member assumes "service is back to normal".

Days later, freshness breaches contract; users cannot find new data. **The original workaround has turned into a new source of impact.**

To prevent this:

1. Every active MIT has a **review milestone**, without auto-enabling if the system remains unsafe.
2. Dedicated **feature-degradation alerts** exist, e.g., index age, data freshness, queue oldest age.
3. Next-shift ownership and a staged restoration path are defined.
4. Escalation criteria trigger when time limits or customer entitlements are threatened.
5. If the measure must become long-term, perform **design/policy review and proper notices**, rather than letting an ad-hoc override live forever invisibly.

A workaround can be an effective temporary measure, yet **it must never silently become permanent merely because nobody removed it**.

## 15. YAML Runbook Template: FIX / MIT / RISK Record at Closure

The template below is an **illustrative decision-logging framework**, not an automated config file for an incident platform. Values, severity levels, and authorities must match actual SLOs, processes, regulations/standards, and production state. Never copy example numbers into real incident reports.

```yaml
incident:
  id: "INC-EXAMPLE-2403"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Incident Closure"
  title: "Checkout errors, Recommendation and Reporting load shedding"
  severity: "Per internal SEV policy"
  phase: "closure_review"
  as_of: "2026-11-20T10:15:00Z"
  record_version: 1
  decision_owner: "Incident Commander or authorized delegate"
  state:
    core_journey: "RECOVERED_WITH_EVIDENCE"
    full_restoration: "PENDING"
    closure_approval: "NOT_YET_APPROVED"
  evidence:
    - "Link dashboard valid checkout completions/original attempts"
    - "Link access-controlled transaction reconciliation"
    - "Link deployment/feature-flag/change audit"

fixes:
  - id: "FIX-01"
    objective: "Isolate faulty checkout v2 revision causing error load"
    mechanism: "Rollback traffic to revision v1"
    artifact: "Reference image digest and deployment revision"
    scope: "Verified production region"
    status: "VERIFIED_MITIGATION_NOT_ROOT_FIX"
    applied_at: "Timestamp with timezone"
    verified_at: "Post-rollout SLI milestone and window"
    evidence:
      - "Runtime routing to v1"
      - "Valid checkout completions, p95, data guardrails"
    owner: "Checkout On-call"
    next_action: "Keep v1 safe until retry fix is verified"

  - id: "FIX-02"
    objective: "Cap retry amplification in checkout v2"
    mechanism: "Retry budget, backoff/jitter, deadline, and idempotency"
    artifact: "Commit/image digest/test links"
    scope: "Staging; production rollout not yet executed"
    status: "VALIDATED_PREPROD_NOT_DEPLOYED"
    evidence:
      - "Dependency failure tests and staging load tests"
    owner: "Checkout Team"
    next_action: "Production canary, observe attempts/original and business SLIs"
    due_at: "Date committed via change ticket"
    acceptance:
      - "Fix running in target production scope"
      - "Retries do not amplify dependency under failure injection"
      - "No duplicate or missing side effects introduced"

mitigations:
  - id: "MIT-01"
    type: "worker_concurrency_limit"
    scope: "Production report consumer"
    reason: "Reduce DB connection contention with checkout"
    before: "Pre-incident concurrency value and revision"
    current: "Lower quota per tested runbook"
    status: "ACTIVE_VERIFIED"
    evidence: "Actual dequeue/DB QPS and checkout SLI"
    business_impact: "Reports may complete slowly"
    safeguards:
      - "Queue durability and oldest age"
      - "Retention, DLQ, deadlines, and idempotency"
    owner: "Reporting On-call"
    review_at: "Milestone set by IC and at every shift handoff"
    restore_preconditions:
      - "Database has sufficient headroom under current load"
      - "Backlog and deadlines inventoried"
    restore_steps:
      - "Increase concurrency in steps"
      - "Measure DB, user SLI, queue age, duplicates/missing"
      - "Halt expansion if downstream saturation rises dangerously"
    linked_risks: ["RISK-01"]

  - id: "MIT-02"
    type: "feature_flag"
    scope: "Recommendation path, production"
    before: "enabled=true in verified scope"
    current: "enabled=false; runtime behavior confirmed"
    status: "ACTIVE_VERIFIED"
    business_impact: "Product recommendations temporarily hidden"
    owner: "Product API On-call"
    review_at: "Review milestone based on Recommendation health"
    restore_preconditions:
      - "Dependency and circuit/retry policy safe"
      - "Canary and data correctness meet criteria"
    linked_risks: ["RISK-02"]

residual_risks:
  - id: "RISK-01"
    scenario: "Report backlog exceeds deadline under reduced quota"
    scope: "Customers who requested exports"
    impact: "Delayed reports or missed commitments"
    exposure: "Backlog exists, oldest age measured"
    controls: ["MIT-01", "Queue age alert", "Prioritize jobs by deadline"]
    detection: "Oldest message age, DLQ, and report completion"
    escalation: "Per specific approved SLA/retention thresholds"
    treatment: "REDUCE_AND_MONITOR"
    owner: "Reporting Owner"
    acceptance:
      status: "PENDING_OR_APPROVED_PER_POLICY"
      authorized_by: "Authorized role/person name, never assumed"
      as_of: "Decision timestamp"
      expires_at: "Approval expiration milestone"
    mitigation_link: "MIT-01"
    action_link: "Backlog drain ticket"

  - id: "RISK-02"
    scenario: "Re-enabling Recommendation before retry fix is verified causes recurrence"
    scope: "Product/Checkout shared capacity"
    impact: "Checkout latency, failure rate, and DB overload"
    controls: ["MIT-02", "Canary gate", "Retry budget"]
    detection: "Attempts/original, DB pool, valid completions"
    escalation: "Halt canary, keep protection, and page on-call"
    treatment: "AVOID_UNTIL_FIX_VERIFIED"
    owner: "Checkout Technical Owner"
    acceptance:
      status: "NOT_ACCEPTED_TO_REMOVE_GUARD"
    fix_link: "FIX-02"

closure_handoff:
  required_gates:
    - "User journeys verified recovered per scope"
    - "Data/transactions and access control safe"
    - "Each active MIT has owner, review, and restore plan"
    - "Residual risks have decision by proper authority"
    - "Monitoring and communications active"
  final_decision: "PENDING_IC_APPROVAL"
  communications: "Message reflects core recovered and degraded scope"
  follow_up:
    - "Deploy/test FIX-02"
    - "Drain reporting backlog and remove MIT in controlled steps"
    - "Blameless postmortem, update runbooks/drills"
  amendment_policy: "Record version and rationale when new evidence appears"
```

**Safety note:** Never record tokens, secrets, card numbers, customer emails, or sensitive transaction IDs in shared records. Use access-controlled links and aggregate numbers; investigate individual transactions in appropriate tools. Status names in the YAML are **illustrative** and must map to the organization's official enums/statuses.

## 16. Structural Check Before Proposing Closure

The Python pseudocode below illustrates **information completeness** only; it does not automatically approve risk or close an incident:

```python
def check_closure_handoff(record):
    blockers = []

    if record["user_recovery_evidence"] is None:
        blockers.append("Missing verified user outcome evidence")

    if not record["data_safety_verified"]:
        blockers.append("Data safety is not verified")

    for mit in record["active_mitigations"]:
        required = ("owner", "review_at", "restore_plan", "guardrails")
        missing = [key for key in required if not mit.get(key)]
        if missing:
            blockers.append(f"{mit['id']}: missing {', '.join(missing)}")

    for risk in record["residual_risks"]:
        required = ("owner", "scenario", "detection", "escalation")
        missing = [key for key in required if not risk.get(key)]
        if missing:
            blockers.append(f"{risk['id']}: missing {', '.join(missing)}")

        # An automated check cannot decide who holds authority.
        if risk.get("requires_approval") and not risk.get("approval_evidence"):
            blockers.append(f"{risk['id']}: approval not evidenced")

    return {
        "ready_for_human_review": len(blockers) == 0,
        "blockers": blockers,
    }
```

`ready_for_human_review=true` **does not mean "safe to close"**. Input data may be wrong, risk levels unacceptable, and data/security invariants still violated. Closure decisions still rest on evidence, policy, and authorized humans; automation only catches blank critical fields.

## 17. Communications: Avoiding Four Types of Overstatement

### 17.1. "Completely Fixed"

If only rolled back with a candidate fix not yet in production, say:

> "The service has been restored by reverting to a stable version. A fix for the failure mechanism has been prepared and is undergoing verification prior to broad rollout. We continue monitoring metrics and will only lift protective measures once safety conditions are met."

### 17.2. "All Features Operating Normally"

If recommendations or reporting remain degraded:

> "The core ordering flow has recovered and been verified within our current monitoring scope. Some reports may arrive with delay due to temporary processing limits. Our team is monitoring the backlog and will restore capacity in stages as downstream headroom permits."

### 17.3. "No Remaining Risk"

If accepted risks or insufficient evidence remain:

> "Ongoing impacts have been contained within the verified scope. Certain peak-load conditions and late-arriving data continue to be monitored with clear ownership and escalation criteria."

Do not expose unnecessary sensitive internal details, yet do not conceal remaining customer impact either.

### 17.4. "Rolled Back So Data Was Reverted"

If committed transactions or external side effects occurred:

> "The application has returned to a stable version. Operations initiated prior to the version switch are being reconciled separately; rolling back code does not automatically undo executed transactions."

Adjust these statements based on **real evidence and notification policies**. Do not forecast ETAs or promise permanent fixes without basis.

## 18. Post-Closure Handoff and Living Status Management

### 18.1. From Incident Command to Standing Owners

Before disbanding IC, the FIX/MIT/RISK registers must enter **the tracking system that standing teams actually use**. Chat threads scroll away and responders rotate off shift; links and owners must never depend on personal memory.

At minimum, the handoff should state:

- **What is the system currently running?** Actual release/config/routing/worker mode.
- **What remains unfixed?** Which fixes are pending and when they will be reviewed.
- **Active measures:** current values, rationale, and side effects.
- **Known risks:** triggers, impact, acceptor, escalation thresholds.
- **Re-check conditions:** `review_at`, vendor dependencies, surviving peak, batches, queue retention.
- **Intervention path:** who has change authority, runbooks, guardrails, and how to page on recurrence.

### 18.2. Truth Evolves Over Time

A closure record is a **snapshot** at a specific moment. Later, FIX-02 may advance from `ValidatedPreProd` to `VerifiedInProd`; MIT-02 may be removed; RISK-01 may subside once backlog drains. Update living tracking sources **without silently rewriting history**:

1. Keep the `as_of`/version of the closure decision.
2. Log timestamps, changes, evidence, approvers, and linked IDs.
3. When closing a risk or MIT, attach **evidence of removal preconditions and post-removal verification**.
4. If new harm or data loss is discovered, trigger on-call/Incident Command per policy—do not just reopen a ticket administratively.
5. Incorporate material new facts into the postmortem via amendment, preserving historical conclusions.

### 18.3. Intentionally Promoting an MIT to a Long-Term Control When Appropriate

Sometimes a temporary mitigation reveals a sound architectural control, such as isolating report and checkout connection pools or enforcing shared retry budgets. To keep it, **transition status deliberately**: design, testing, owner, SLO, monitoring, cost, documentation, and acceptance. Never leave an ad-hoc override running simply because "it seems okay".

## 19. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Marking "Fixed" when PR merely merged | Production still broken, on-call drops guards early | Separate merged, deployed, effective, and verified |
| Treating rollback as a permanent fix | Buggy release remains, underlying bug unaddressed | Record rollback as mitigation, create separate fix candidate |
| Omitting before/after config values | Unknown what mode the system is in | Store revisions, scope, and actual effect |
| Workarounds lacking owner and review date | Flag OFF/paused worker persists forever | MIT inventory with reviews, restore plan, and escalation |
| Removing all workarounds together after closure | Retry storm, cache misses, backlog burst | Staged removal with guardrails and stop thresholds |
| Reporting only a risk color "Medium" | Unknown trigger, impact, acceptor | Describe scenario, exposure, owner, and detection |
| Marking UNKNOWN as ACCEPTED | Hides missing telemetry or data invariants | Gather evidence and obtain authorized approval |
| Moving actively corrupting data into routine follow-ups | Harm continues once IC disbands | Contain harm/reconcile/escalate before closure |
| Measuring only HTTP 200 and CPU | Hides rejections, pending items, duplicate transactions | Measure original journeys and data outcomes |
| Ignoring fix impact on other regions | Failover target may overload, other tenants fail | Monitor cross-region/tenant/downstream |
| Writing "risk accepted" without an approver | Risk is not actually authorized | Attach decision, bounds, expiry, and authority |
| Assuming code rollback reverts data | External side effects remain intact | Reconcile, correct/compensate per business rules |
| Not updating status after closure | Living tracker and snapshot conflict | Versioning, audit trail, and linked updates |
| Closing alerts for quietness then closing incident | Loss of recurrence detection | Verify alert routes and residual risk monitors |

## 20. Practice Exercises

**Scenario A — PR merged; can it be marked fixed?** A bug causing checkout timeouts was fixed on main and tested in staging, yet production still runs the old revision. The owner wants to mark `FIX-01=RESOLVED`.

*Hint:* Record exact status `validated pre-prod`, production pending. If checkout is healthy via rollback, report **core recovered via rollback**, not that the bug is verified in production. Assign a rollout/canary owner and guardrails.

**Scenario B — Indefinite feature flag OFF.** Recommendations were disabled during an incident. A month later someone wants to flip it back on to restore features without knowing why it was off or whether the dependency is healthy.

*Hint:* The MIT lacks owner, `review_at`, removal preconditions, and evidence sources. Do not blindly flip ON. Verify cause and capacity, test on a small cohort, measure latency/fan-out, and keep stop thresholds. Update the inventory before changing anything.

**Scenario C — Growing report queue.** Lowering concurrency stabilized checkout. Queue holds 150,000 report jobs; producers add 400 jobs/sec, consumers safely handle 600 jobs/sec once reopened.

*Hint:* Net capacity is roughly 200 jobs/sec; theoretical backlog drain time is \(150{,}000/200=750\) seconds if load and rate remain constant. Check oldest age, retention, SLA, DLQ, and database quota. Only mark accepted residual if capacity, owner, and policy approval exist.

**Scenario D — Local scale-out works while DB hits ceiling.** After adding pods, app CPU drops and latency temporarily improves, yet DB connections climb from 60% to 96% of safe budget. Someone wants to mark "FIX verified".

*Hint:* Downstream guardrail failed. Halt further scaling, inspect connection budgets, retries, valid completed transactions, and recurrence risk. Status must reflect **localized relief without end-to-end stability**.

**Scenario E — Payment workers paused retries with 40 unknown transactions.** No duplicate charges appear in app logs; vendor callbacks have not all arrived.

*Hint:* Never mark risk "0%" or all failed. Record unknown risk with reconciliation owner, vendor/ledger sources, and rules blocking blind retries; check whether harm is ongoing or safely isolated and approved per policy.

**Scenario F — Post-closure writer failback.** Region B became the new primary, and A recovered. The team wants to flip routing back to A via an Undo button to "remove the workaround".

*Hint:* Stateful failback is not a simple config revert. Requires writer ownership, fencing, replication, RPO, schema checks, and a dedicated runbook. Keep B safe if preconditions are unmet; record DR residual risk and owner.

**Scenario G — "Medium" risk without a trigger.** Ticket states "Risk of recurrence: Medium" with no monitor, owner, or alert.

*Hint:* Not yet a usable risk register entry. Rewrite as *if–then–impact*, attach scope and signals, reduction plan, approver, and expiration. If a severe risk cannot be monitored, consider holding off on closure.

**Scenario H — Checkout restored while recommendations remain off.** IC prepares to send "All features fully restored" even though the Recommendation flag is still OFF.

*Hint:* Must distinguish core recovered from fully restored. Messaging should note recommendations remain degraded and how they are tracked. Close under accepted residual policy if appropriate, without claiming full functionality is normal.

**Scenario I — Post-closure discovery that fix retries cause duplicates.** A fix was marked `verified in production` after canary, yet a day later reconciliation uncovers duplicate records in an edge case.

*Hint:* Update the record with a new version and new evidence; protect data, assess safe rollback/roll-forward, and trigger response per policy. Never delete the old VERIFIED label from history as if it was never tested within canary scope; document evidence limits and the new event.

## 21. Closure and Handoff Checklist

**Fixes**

- [ ] Each FIX has target/failure mechanism, artifact, release/config revision, scope, and owner.
- [ ] Distinguishes `proposed / pre-prod validated / deployed / effective / verified / monitored`.
- [ ] Production evidence matches scope, user SLIs, and safety guardrails.
- [ ] Data/schema fixes have reconciliation and reversibility assessment.
- [ ] Incomplete fixes have tickets, deadlines, test/rollout plans, and acceptance criteria.

**Temporary Mitigations**

- [ ] Full inventory of active feature flags, routing, rate/concurrency limits, paused jobs, retries, breakers, and manual interventions.
- [ ] Recorded before–after values, deployment locations, effective times, and accepted side effects.
- [ ] Each MIT has owner, review date, monitor, removal preconditions, and runbook with guardrails.
- [ ] Mitigations removed in stages without creating load bursts or dropping accepted work.
- [ ] Do not automatically revert to prior state if it can recreate the bug or break data compatibility.

**Residual Risks**

- [ ] Described trigger scenario, consequence, affected subjects, and exposure/confidence level.
- [ ] Linked related mitigations, detection signals, escalation thresholds, and owner.
- [ ] Data, security, writer ownership, and legal obligations evaluated by proper authority.
- [ ] Accepted risks record approver, bounds, expiration, and re-evaluation conditions.
- [ ] Never mark UNKNOWN as PASS or push ongoing harmful impacts into routine tickets.

**Closure, Communications, and Follow-Up**

- [ ] IC or authorized delegate confirmed user recovery, data safety, technical stability, and closure gates.
- [ ] FIX/MIT/RISK records use `as_of` snapshots, source links, and versioning.
- [ ] All remaining work assigned in live tracking systems with owners/deadlines and escalation paths.
- [ ] Alerts/monitoring active; next shift knows conditions to re-activate incident response.
- [ ] Internal and customer notices accurately state recovered features, degraded parts, and unverified items.
- [ ] Blameless postmortem, runbook updates, and drills assigned owners.

## Takeaways

**Closing an incident responsibly does not require pretending everything is permanently fixed.** It requires an honest, evidence-backed final record: **which state each fix is in, which temporary measures remain active, and which risks persist along with their accountable owners**. A merged release is not a production-verified fix; a rollback restoring core flow does not revert data; an effective OFF feature flag still needs removal preconditions; a residual risk cannot just be a green/yellow/red color.

In Incident Command, anchor **every conclusion to scope, timestamps, sources, owners, and next steps**. Only conclude coordination when ongoing impact and safety invariants are controlled per policy, every workaround has a lifecycle, residual risks are managed, and communications are accurate. After closure, tracking FIX/MIT/RISK continues through standing owners, blameless postmortems, runbooks, and drills—so the incident genuinely leaves behind a more operable and reliable system.

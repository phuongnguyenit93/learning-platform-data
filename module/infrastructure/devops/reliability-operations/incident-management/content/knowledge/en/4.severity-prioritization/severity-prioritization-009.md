# Avoiding Downgrades Merely Because Temporary Mitigation Is in Place

An incident can drop from 40% failed requests to 1% after operations reroutes traffic, disables a feature, or executes a rollback. That is a sign of **initial mitigation effect**, not automatic proof that the incident is no longer severe. One customer cohort may still be blocked, previously miswritten data may remain unhandled, fallback capacity may be nearing overload, or the temporary measure may hold for only a few hours. If the Incident Commander (IC) downgrades severity the moment charts turn "green", the response team risks releasing resources prematurely and letting the incident recur with worse consequences.

This lesson belongs to the **Severity and Prioritization** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, connecting impact assessment with Incident Command, investigation and mitigation, recovery verification, emergency communication, blameless postmortems, runbook updates, and response drills.

> **Principle:** **Measure deployed ≠ impact ended ≠ data accurate ≠ eligible for closure or downgrade.** Any severity downgrade, where policy allows, must rest on positive evidence of user impact, stability, residual risk, and recovery criteria, approved by an accountable role.

The `SEV1–SEV4` and `P0–P3` levels here **illustrate reasoning only**, not universal thresholds. Some organizations retain an incident's peak severity label across its entire lifecycle and update only `state` or `current_impact`; others allow `current_severity` to drop once criteria are met. Follow your unit's policy while preserving **peak severity** and all decisions.

## 1. Clearly Separating Temporary Measures from True Recovery

### 1.1. Incident Lifecycle Milestones Are Not Interchangeable

| Concept | Question to Answer | Example | What Is **Not Yet Proven** |
|---|---|---|---|
| **Containment** | Is the path causing new harm blocked? | Stop corrupt write job, close public access, halt rollout | Old data fixed, users recovered |
| **Mitigation** | How has the measure reduced ongoing impact? | Shift traffic, enable fallback cache, shed load, roll back | All journeys are accurate and stable |
| **Recovery** | With what evidence have service and business returned to acceptable levels? | Payments succeed, data matches, queues process safely | All long-term issues completely eliminated |
| **Monitoring** | Do recovery conditions hold across relevant load cycles/peaks? | Watch previously failing cohorts, backup region capacity | Incident cannot recur in the future |
| **Resolution** | Are closure criteria met, with decisions on residual consequences? | IC verifies checklist, hands off owned remediation | Root cause fixed if policy allows closing beforehand |

A rollback can serve as both **containment** (stopping new buggy code from creating errors) and **mitigation** (cutting timeouts), yet it is not **data recovery** if wrong transactions occurred while the buggy code ran.

### 1.2. Technical Command Success Does Not Guarantee Business Effect

Separate at least three classes of evidence:

1. **Action completed:** Control plane confirms execution, e.g., `rollout paused`.
2. **Technical signal improved:** Service metrics move favorably, e.g., `5xx` drops.
3. **User and business outcome restored:** Users complete journeys accurately and on time; no unassessed data consequences remain.

With only evidence (1), do not announce "successfully mitigated". With (1) and (2), write "mitigation deployed and technical signals improving; **verifying user impact**".

An API call returning `202 Accepted` while queues are jammed is a classic example: the API accepts requests cleanly, yet users still receive no final outcome.

### 1.3. Severity, Priority, and State Must Be Managed Separately

- **Severity (SEV):** Seriousness of incident consequences per policy, considering scope, duration, journeys, data, obligations, and reversibility.
- **Priority (P):** Which action is most urgent right now based on cost of delay.
- **State:** Lifecycle stage such as investigating, mitigating, monitoring, or resolved.
- **Confidence:** Reliability of impact/recovery assessment.
- **Peak severity:** Highest severity recorded in incident history.

An incident may remain `SEV1` while transitioning to `monitoring`, and root-cause investigation can carry lower priority than earlier data-loss prevention. Never automatically switch `SEV1 → SEV3` just because `state=mitigating`.

## 2. Why Temporary Mitigation Easily Creates False Safety

### 2.1. "Green Signals" Are Not Enough

| Post-Mitigation Signal | Premature Interpretation | What Else Must Be Checked |
|---|---|---|
| `5xx` drops near 0 | "No users are failing anymore" | Did traffic drop/lose visibility; what about end-to-end journeys and client timeouts? |
| Pods/VMs healthy | "Service recovered" | Are business functions and data accurate; are queues draining? |
| Rollback finished | "Bad code no longer causes harm" | Were prior corrupt writes made, is schema compatible, do retries duplicate? |
| Failed over to Region B | "All of Region A can use it again" | Can Region A users actually connect, does Region B have capacity, is data synced? |
| Fallback cache enabled | "Journey is normal" | Is cached data stale, are permissions and results accurate? |
| Rate limiting succeeded | "Demand is handled" | Are rate-limited/shed users blocked from essential tasks? |
| No new support tickets | "Impact ended" | Are users unable to submit reports; is support sample representative? |
| No new wrong transactions seen | "No data consequences left" | Reconciled entire error window, downstream systems, and residual records? |

**Missing metrics** must be recorded as `unknown`, never `0`. A 0 error rate when request count is also 0 means **no sample to conclude**, not 100% success.

### 2.2. Dropped Traffic Can Vanish from the Denominator

Suppose pre-failover there were **10,000 eligible checkout attempts**, with **3,000 failing** due to system errors: error rate `3,000/10,000 = 30%`.

Post-failover, backend logs **8,000 attempts**, with **7,920 succeeding**: observed success rate is `7,920/8,000 = 99%`. However, 2,000 attempts relative to the earlier baseline load no longer appear in backend telemetry. **You cannot infer** all 2,000 failed, nor claim their users recovered; demand may have shifted over time or requests may be blocked upstream of the backend.

Responders must cross-check **edge logs, synthetics, RUM, transaction events, same-hour baseline traffic, and regions**. Without sufficient evidence, state:

> "Of 8,000 observed checkout attempts post-failover, 99% succeeded. Traffic coverage relative to pre-incident baseline is not yet verified; cannot yet conclude all users recovered."

### 2.3. Mitigation Often Shifts the Form of Harm

Examples:

- Shifting from **API errors** to **slow processing** due to queue buildup.
- Shifting from **outage** to **wrong or stale outcomes** when serving fallback cache.
- Shifting from **broad errors** to **total outage for a cohort excluded from routing**.
- Shifting from **active corrupt write path** to **residual wrong data** after halting the job.
- Shifting from **public link** to **revoked link**, while unknown whether data was already copied.
- Shifting from **overloaded primary infra** to **capacity-exhausted backup region**, about to recur.

Therefore, every measure must be evaluated against **full success criteria of the user journey**: availability, timeliness, and data accuracy.

## 3. Categorizing Measures Commonly Mistaken for Recovery

### 3.1. Failover and Using Backup Infrastructure

Failover can restore availability early yet introduce new risks: replica lag, lower capacity, missing session keys, split writes, or third-party systems not supporting the new region.

Check:

1. **Routing:** Actual traffic from old regions/tenants reaches the new target; no cohort stranded by DNS/CDN/edge.
2. **Backup capacity:** Compute, connection pools, quotas, network, and dependencies have headroom for real traffic and expected peaks.
3. **Data:** Sync point, actual RPO, transaction consistency, idempotency, and split-brain risk.
4. **End-to-end:** Real journeys in the previously failing region meet quality—not just health checks in the new region.
5. **Durability:** Are there auto-failback triggers, TTLs, or dependency paths that could expire the mitigation?

**Appropriate conclusion:** "Shifted traffic and observed checkout recovery in verified cohorts; maintaining SEV per policy until capacity, transactions, and unobserved regions are confirmed."

### 3.2. Code Rollback or Disabling Feature Flags

Rollback stops the newly deployed buggy code, yet does not automatically:

- Undo already written data;
- Restore incompatible schemas/formats;
- Cancel scheduled jobs or queued messages;
- Clean caches/projections holding bad results;
- Ensure old clients or canaries stopped running buggy code;
- Restore journeys users missed past deadlines.

Post-rollback, verify **the version actually serving**, feature flag state, data flows, and transactions executed during the error window. Even with automated rollback, verify outcomes independently.

### 3.3. Rate Limiting, Load Shedding, and Degraded Mode

Throttling traffic can save core systems from crashing, yet rejected requests **remain user impact**. If disabling report exports, search, uploads, or payments keeps the homepage healthy, measure the disabled journeys separately.

| Change Made | Why SEV Cannot Be Lowered Yet | What Must Be Proven |
|---|---|---|
| Blocking a low-traffic tenant group | That group may lose an essential journey | **Within-group** error rate, obligations, and workarounds |
| Serving cached data instead of live data | Data may be stale/wrong; updates lost | Freshness, accuracy, supported operation scope |
| Capping transactions per minute | Business deadlines may be missed | End-to-end throughput, backlog age, timely completions |
| Pausing secondary features | Consequences may be smaller if truly non-critical | SLO/contract terms, cohort impact, user confirmation |
| Returning "processing" status | Task completion not yet proven | Final outcome, business timeouts, retry/idempotency |

A degraded mode that was pre-designed, tested, and policy-permitted **can** support reassessing impact—provided real harm truly dropped to appropriate thresholds, not merely because dashboards log fewer errors.

### 3.4. Third-Party Bypass or Manual Operations

Using a secondary payment gateway, manual report export, or compensating jobs can satisfy urgent needs. Yet these paths often carry:

- Limited throughput and operator dependency;
- Differences in formats/business rules;
- Risk of losing audit trails, idempotency, or access controls;
- Risk of duplicate processing when the primary path returns;
- Customer coordination overhead and limited lifespan.

If a workaround requires users to follow impractical steps or violates security, do not call it "fully recovered". Record **who is served**, **who stays blocked**, **which outcomes are verified**, and **until when the workaround holds**.

## 4. Mandatory Conditions to Review Before Downgrading Severity

### 4.1. Five Recovery Verification Gates

A checklist can use five condition groups. Mark each `PASS / FAIL / UNKNOWN / NOT_APPLICABLE` with source, timestamp, and owner; `UNKNOWN` must never count as `PASS`.

| Gate | Core Question | Evidence |
|---|---|---|
| **G1 — User impact** | Do affected cohorts actually complete journeys within acceptable thresholds? | Journey SLI, multi-region synthetics, RUM, business events |
| **G2 — Correctness & residual impact** | No new data errors; transactions in incident window reconciled or covered by authorized residual plan? | Transaction IDs, invariants, reconciliation, data owners |
| **G3 — Mitigation stability** | Will the measure hold across relevant load, retries, queues, duration, and shift handoffs? | Capacity, backlog, dependencies, health, monitoring results |
| **G4 — Observability coverage & exceptions** | Do previously failing tenants/regions/channels have sufficient telemetry; no hidden blocked cohort? | Sliced dashboards, edge, synthetics, freshness checks |
| **G5 — Process & authority** | Has an authorized role checked severity policy; are open tasks, comms, and next review clear? | Decision log, runbook, sign-off, handoff |

**Depending on policy, not every gate is a hard blocker for incident closure.** For instance, long-term remediation may move to a controlled backlog without keeping an incident open forever. However, **log residual items and approval decisions**—never treat moving a ticket as proof data is accurate.

### 4.2. Downgrade Criteria Must Rest on Outcomes, Not Actions

| Insufficient | Stronger |
|---|---|
| "Shifted 80% of traffic" | "In previously failing cohorts, journey completion meets target, traffic is fully observed, and no cohort is stranded" |
| "Running on backup region" | "Backup region handles real load with adequate margin and consistent data across observation window" |
| "Disabled buggy feature" | "No new corrupt data generated, records from error window checked, and residual risk handled per procedure" |
| "Support stopped getting tickets" | "Synthetics/RUM and business outcomes confirm affected customer cohorts can use the service" |
| "Rollback succeeded, HTTP 200" | "Checkout, payments, and order states accurate; queues/backlogs and retries cause no new harm" |
| "Closed public bucket" | "Unauthorized access path closed and prior exposure scope/risk assessed by security per policy" |

### 4.3. Distinguishing Downgrade from State Transition

Two illustrative policy models:

**Model A — Peak-fixed incident severity:** A `SEV1` incident moves from `mitigating` to `monitoring` and `resolved`, yet its label stays `SEV1` for historical reporting. Current impact uses a separate field, e.g., `current_impact=reduced`.

**Model B — Dynamic severity:** After G1–G5 pass per policy, the IC may change `current_severity=SEV1` to `SEV2/SEV3`, while preserving `peak_severity=SEV1` and the decision history.

Do not use Model B if your organization defines SEV as fixed peak impact; nor force Model A onto a system where responders rely on current-impact labels to coordinate. In both models, **"mitigation initiated" is insufficient evidence**.

### 4.4. Be Conservative Without Holding High Levels Indefinitely

Avoiding premature downgrades **does not mean holding high SEV forever**, even once strong evidence proves the issue is narrowly contained with no major remaining harm. Keeping levels artificially high wastes resources, skews communication, and causes fatigue.

Reasonable calls are:

- **Hold** when recovery evidence is insufficient or significant risk persists.
- **Upgrade** if mitigation fails/spreads, new data errors emerge, or consequences grow.
- **Downgrade or move to monitoring** when policy-compliant evidence suffices, approved by an authorized role, preserving history.
- **Close per runbook** once resolution criteria are met and open tasks are resolved or handed off under control.

## 5. Testing the Durability of Temporary Solutions

### 5.1. Mitigations Can Expire

Every temporary solution should have a "risk profile":

1. **Time applied and executor**.
2. **Conditions required to keep working:** Feature flags, quotas, tokens, infrastructure, partner agreement, staffing.
3. **Expiry or risk milestones:** Token expiration, cache TTL, scheduled auto-rollback, Region B hitting load threshold, job scheduler rerun.
4. **Quality parameters traded off:** Latency, data freshness, throughput, disabled features, cost.
5. **Re-escalation triggers:** Rising backlog, errors in new cohorts, stale data past threshold, failover reverting automatically.
6. **Fallback plan:** What to do if the workaround fails; who has authority to change, is safe rollback available?

When a measure has only minutes left to hold and no follow-up plan exists, do not treat impact as sustainably resolved even if the system looks green right now.

### 5.2. Backup Capacity Example

A system normally peaks at **12,000 requests/minute**. Primary region fails; backup region handles **7,000 requests/minute** well, yet is only verified operationally up to **8,000 requests/minute** before latency spikes sharply. In the 10 minutes after failover, traffic sits at 6,500 requests/minute with very low `5xx`.

This proves **mitigation works at current load**, not that the backup can survive 12,000 requests/minute. Potential capacity gap is `12,000 - 8,000 = 4,000 requests/minute` relative to peak reference. Still, do not assume that gap equals guaranteed failed requests; caching, autoscaling, or load shifts may help.

Decision: maintain conservative assessment against peak consequences, verify scaling capability, prepare controlled load shedding, and plan primary restoration. If downgrading, require proof that **actually affected cohorts recovered** and recurrence risk is managed per policy.

### 5.3. Guarding Against Cumulative Lag and Late-Surfacing Bugs

Post-mitigation, some impacts surface only over time:

- Queues keep accumulating even while ingress APIs succeed.
- Customers discover missing files only when report-submission hour arrives.
- End-of-day reconciliation batches uncover wrong amounts or inventory.
- Cache TTL expiration exposes an unfixed dependency.
- Shift handoff drops manual steps keeping a workaround alive.
- Third-party partners route traffic back to the broken path due to DNS/config TTL.

Stability cannot be concluded from a few low-load minutes. Observation windows must be set by runbooks around **load cycles, business rhythms, data windows, and recurrence conditions**.

## 6. Incident Commander Decision Structure

### 6.1. Decision Loop After Each Mitigation Action

```mermaid
flowchart TD
    A["Mitigation measure executed"] --> B["Check action success and end-to-end impact"]
    B --> C{"Users, tenants, or journeys still blocked?"}
    C -->|"Yes"| D["Hold/upgrade per consequences; continue mitigation"]
    C -->|"Unknown"| E["Hold provisional level; add visibility and owner"]
    C -->|"None seen, verified"| F["Check correctness, backlog, data, and security"]
    F --> G{"Residual harm or material uncertainty?"}
    G -->|"Yes / unclear"| E
    G -->|"No, per policy"| H["Check mitigation durability and recurrence triggers"]
    H --> I{"Observation window and downgrade criteria met?"}
    I -->|"Not yet"| E
    I -->|"Met"| J["IC or authorized role decides state/SEV"]
    J --> K["Preserve peak severity, evidence, comms, and next review"]
    D --> B
    E --> B
```

This diagram is a discussion aid, not a substitute for unit policy. For security, safety, and sensitive data, dedicated workflows may specify different approvers or containment/recovery conditions.

### 6.2. "No Change" Decisions Also Need Rationale

A valid call can be **`NO_CHANGE`**:

> "10:24 ICT — Hold SEV2. Rollback applied and backend `5xx` dropped, yet Tenant A synthetics still fail, payment queue has backlog, and 90 pending transactions remain unreconciled. Insufficient recovery evidence; IC requests re-verification after payment team delivers reconciliation results."

Without logging why the level held, an incoming shift looking at green charts may downgrade by intuition.

### 6.3. Role Assignments

| Role | Responsibility in Downgrade Decisions |
|---|---|
| **IC** | Maintain severity/state, demand evidence, decide or seek authorized approval, communicate, and set review checkpoints |
| **Technical lead / on-call** | Prove mitigation actually executed, assess risks and sustainability |
| **Impact / observability owner** | Verify journey SLIs, regions/tenants, sample coverage, freshness, and hidden measurement blind spots |
| **Data / business owner** | Check business outcomes, data, deadlines, pending/duplicate transactions, and acceptance conditions |
| **Security / privacy owner** | Check exposure risk, permissions, audits, and decisions per dedicated workflow |
| **Comms / scribe** | Maintain timeline, note remaining impact and next checkpoint, keep channels aligned |

One person may wear multiple hats in a small incident, yet **who assesses** and **who approves** must remain clear. Never downgrade merely because engineers want to end shifts or face pressure to report "recovered".

### 6.4. Review Timing Must Track Risk Windows

Do not apply "downgrade after 15 green minutes" as a blanket rule. Check:

- Is an important batch about to run?
- When is the next expected traffic peak?
- How long before retries/backlogs cause wrong outcomes?
- When do temporary tokens/caches/routes expire?
- Does a key customer have a reporting or payment cutoff inside the incident window?

If a risk window has not passed, you can transition to owned monitoring **without assuming enough evidence exists to downgrade severity**.

## 7. Seven Operational Scenarios for Decision Practice

### Scenario A — Rollback Succeeded, Yet Payment Data Backlog Remains

**Initial:** 40% of checkout attempts failing; on-call classifies severely per policy.

**Mitigation:** App rollback brings HTTP 5xx down near baseline within 5 minutes.

**Missing evidence:** 320 `pending` orders exist, some requests timed out after the gateway accepted payment; unknown whether double charges occurred.

**Decision:** Do not downgrade based on `5xx` alone. IC assigns payment/Order teams to reconcile IDs, verify idempotency, and separate confirmed wrong transactions from suspected ones.

**Next criteria:** End-to-end checkout succeeds in previously failing cohorts with no new errors; 320 transactions reconciled or covered by approved residual handling; watch for recurrence.

### Scenario B — Failover to Backup Region, Zero Errors Yet Low Capacity

**Initial:** Region A stopped serving logins; users blocked for 12 minutes.

**Mitigation:** Switched to Region B and login synthetics pass. Region B currently uses 88% of verified off-peak capacity, with peak hours approaching.

**Residual risk:** Region B may overload; session-state replication not fully confirmed; some tenants still hit stale DNS.

**Decision:** Hold level/monitoring per policy until all cohorts, projected peak load, and data consistency are verified. Never log "globally recovered" from a few synthetics.

**Next criteria:** Verify Region A tenant routing, adequate capacity margin, end-to-end latency, and a plan to sustain or safely fail back to primary.

### Scenario C — Load Shedding Saves 95% of Traffic, 5% Customers Stay Blocked

**Initial:** Overload breaks multiple APIs.

**Mitigation:** Rate-limit traffic from one tenant group so core systems recover; global success rate rises to 99%.

**Remaining impact:** The rate-limited group contains a partner unable to finish a critical task before deadline.

**Decision:** Do not downgrade from global metrics; report separately the cohort failure rate, obligations, and safe workaround feasibility. Mitigation works **for the majority**, yet the incident **is not recovered for all critical cohorts**.

**Next criteria:** Partner can complete before deadline or business owner approves alternatives; check capacity to restore traffic.

### Scenario D — Fallback Cache Serves Stale Data

**Initial:** Catalog database cannot serve requests; shopping page fails.

**Mitigation:** Enable cache; pages return HTTP 200 and response times improve.

**Remaining impact:** Stale inventory causes some unfulfillable orders or prices drifting outside business tolerance.

**Decision:** Never treat HTTP 200 as recovery if outcomes are wrong. Hold/upgrade severity per correctness harm; check freshness, affected order scope, and cache-invalidation steps.

**Next criteria:** Data satisfies invariants, orders in the error window are inspected, and origin/write paths recover.

### Scenario E — Faulty Access Revoked, Exposure Risk Unassessed

**Initial:** Sensitive file was readable without authorization for 25 minutes; unknown if anyone accessed it.

**Mitigation:** Security closes public access and confirms new access attempts fail.

**Residual impact:** Partial audit gap exists, and whether CDN/partner copies remain is unverified.

**Decision:** Revoking access proves containment; **it does not prove zero past exposure**. Security incident continues per dedicated workflow; do not auto-downgrade because public access closed.

**Next criteria:** Security owner evaluates access likelihood/scope, log coverage, handling duties, and state/open risk decisions per policy.

### Scenario F — Manual Workaround Works Yet Lacks Throughput

**Initial:** Automated partner reporting job died. 900 report sets must ship by end of day.

**Mitigation:** Engineering writes a manual export script handling 50 sets/hour, with 4 hours left before deadline.

**Assessment:** Hypothetical max throughput is `50 × 4 = 200 sets`, insufficient for **900 sets** if none are processed yet and no extra channel exists. The workaround works locally yet misses overall demand.

**Decision:** Do not downgrade because a script exists. IC gets business owner to confirm how many reports are actually due, whether priorities/deadlines vary, alternative channels, and faster recovery options.

**Next criteria:** Actual reports confirmed received by recipients before cutoff, data completeness/accuracy, and backlog plan.

### Scenario G — Temporary Measure Good Enough, Evidence Supports Reducing Impact

**Initial:** A recommendation service degraded for 20 minutes; users could still buy, though the recommendations widget was blank.

**Mitigation:** Enabled pre-designed static recommendations fallback. Multi-channel synthetics and RUM confirm users navigate, find products, and complete purchases. Business owner confirms static recommendations meet acceptable temporary quality with no sensitive data or wrong transactions; fallback has capacity for expected load.

**Assessment:** This case **can warrant lowering current impact or moving to monitoring** per policy, supported by evidence of reduced harm and durability—not merely enabling a fallback.

**Decision:** IC logs evidence, remaining degradation, historical peak, and root-cause fix plan. If the organization keeps incident severity fixed, update state/current impact rather than changing the `SEV` label.

Scenario G avoids the extreme of "never downgrade while using a workaround". The right rule is **never downgrade solely because a temporary measure was deployed**.

## 8. Illustrative Incident Timeline

Suppose illustrative policy permits tracking current severity and peak:

| Time ICT | Observations & Decisions | State / Next Steps |
|---|---|---|
| **10:02** | 3,600/12,000 checkout attempts failed in 10 minutes (30%); IC declares hypothetical `SEV1` per policy | Investigating; prioritize containment |
| **10:10** | Release rollback succeeded; backend `5xx` dropped sharply | **Hold SEV1**; no user-journey confirmation yet |
| **10:18** | Checkout synthetics improve, yet 250 transactions pending and mobile telemetry lags | **Hold SEV1**; payment owner reconciles, mobile restores visibility |
| **10:35** | Affected groups complete checkout; backlog drops to 30 unreconciled transactions | Keep assessing consequences; owner handles remainder |
| **10:50** | 30 transactions reconciled or have approved handling decisions; system stable across applicable observation window | IC considers monitoring/lowering current impact **if policy allows**, keeping peak SEV1 |
| **11:20** | Recovery criteria met and root cause work handed off | Resolved per runbook; schedule postmortem |

Numbers and times are hypothetical. They **do not define** minimum minutes before downgrading. What matters is **the type of evidence** at each milestone: 10:10 had only action success and technical metrics; 10:50 added business outcomes and residual checks.

**Never alter historical peak severity**, even after current impact drops. A past SEV1 remains vital for statistics, learning, and reporting.

## 9. Runbook Template to Prevent Premature Downgrades

### 9.1. Required Fields After Mitigation

YAML template for training only, not an automated policy or production config:

```yaml
incident_id: INC-MITIGATION-GATE-EXAMPLE
service: checkout
state: mitigating

classification:
  severity_current: SEV1
  severity_peak: SEV1
  severity_confidence: medium
  policy_mode: "dynamic-current-and-peak"

mitigation:
  action: "Roll back release and shift partial traffic"
  started_at: "10:07 ICT"
  completed_at: "10:10 ICT"
  action_verified: true
  technical_metrics_improved: true
  user_outcome_restored: false
  expires_or_risk_window: "Evaluate at next peak load"
  capacity_margin_verified: false

recovery_gates:
  user_journey:
    status: partial
    evidence: "Web synthetic PASS, mobile lacks sufficient samples"
  correctness:
    status: unknown
    evidence: "250 pending transactions need reconciliation"
  stability:
    status: pending
    evidence: "Has not passed runbook observation window"
  affected_groups:
    status: partial
    evidence: "East tenants lack complete telemetry"
  authorized_review:
    status: pending
    owner: "incident-commander"

severity_decision:
  type: no_change
  reason: "Insufficient evidence of business and data recovery"
  decided_by: "incident-commander"
  decision_at: "10:18 ICT"
  next_review: "After reconciliation and mobile verification"
```

`user_outcome_restored: false` here signals **criteria not yet verified**, not necessarily that every user is still failing. A well-designed tracker can use `unknown` to prevent misreading; the aim is never flipping `unknown` to `pass`.

### 9.2. Decision-Gate Pseudocode

```text
mitigation = verify_action_and_observed_effect()
impact = measure_affected_user_journeys_and_groups()
data = verify_correctness_and_residual_work()
stability = assess_capacity_expiry_backlog_and_recurrence()
coverage = verify_telemetry_completeness()

if mitigation.action_only or any_critical_evidence_unknown:
    keep_provisional_incident_level_as_policy_requires()
    assign_owner_and_next_review()
else if confirmed_impact_worsens_or_mitigation_fails:
    escalate_and_reassess_severity()
else if impact.restored and data.acceptable and
        stability.acceptable and coverage.sufficient:
    request_authorized_state_or_severity_review()
    preserve_peak_severity_and_full_timeline()
else:
    maintain_appropriate_incident_response_and_monitor()

communicate_confirmed_effects_remaining_risks_and_next_step()
```

Pseudocode explains principles—**it does not replace policy criteria or IC authority**. In incidents with security, irreversible data, or safety risks, decisions must coordinate with dedicated workflows.

### 9.3. Sample "No-Downgrade" Decision Log

> **Decision D-04 — 10:18 ICT — NO_CHANGE (SEV1)**
>
> **New evidence:** Rollback succeeded, backend `5xx` dropped, web checkout synthetic PASS at two points.
>
> **Unmet criteria:** East mobile lacks sufficient telemetry; 250 pending transactions unreconciled; backup region capacity unproven through peak load.
>
> **Rationale:** Technical mitigation effect observed, yet business recovery and sustainability remain unconfirmed; downgrading now would misrepresent remaining risk and consequences.
>
> **Owners:** Impact lead checks mobile; payment owner reconciles; capacity owner verifies backup.
>
> **Revisit:** Upon completing assigned checks or if level-changing evidence emerges.

A `NO_CHANGE` record carries equal weight to an upgrade/downgrade record: it proves the IC **examined** new data and deliberately chose to hold the level with rationale.

## 10. Communicating Mitigation Without Prematurely Declaring Recovery

### 10.1. Use Wording Reflecting True Certainty

| Avoid Writing | Write Instead |
|---|---|
| "Resolved, severity lowered" right after rollback | "Rolled back and observing improved technical signals; verifying user journeys and data consequences before changing classification" |
| "No customers affected anymore" because global error rate dropped | "Observed error rate dropped; verifying user/tenant scope, unexcluding cohorts lacking telemetry" |
| "Data is safe" after closing permissions | "Unauthorized access path closed; assessing prior exposure scope per security workflow" |
| "System operating normally" while features are disabled | "Service partially recovered in degraded mode; some features remain unavailable" |
| "Temporary script is enough" when short on throughput | "Manual path running for partial volume; addressing capacity limit and backlog" |

### 10.2. Post-Mitigation Internal Update Template

> **10:21 ICT — Checkout: Partially Mitigated, Verifying**
>
> - **Measure:** Release rollback completed at 10:10; backend `5xx` dropped.
> - **Confirmed:** East web synthetics pass; new checkout errors declining in eligible measured set.
> - **Unconfirmed:** East mobile lacks full telemetry; 250 pending transactions reconciling; backup capacity through peak untested.
> - **Severity:** Holding SEV1 per illustrative policy until user, data, and stability recovery evidence arrives.
> - **Actions:** On-call running end-to-end checks; payment owner reconciling; capacity owner checking backup.
> - **Next checkpoint:** Upon verification results or immediately upon recurrence signals.

External updates must be tailored to users: state **which functions are recovering and which remain affected**, without expecting them to interpret internal SEV scales. When sensitive data, money, or contractual obligations are at risk, clear conclusions through authorized owners first.

### 10.3. When Impact Drop Is Evidenced, Still State What Remains

Instead of "SEV1 is gone", write:

> "Payment journey impact dropped and is verified by synthetics and business data in previously failing cohorts. We continue running through the backup region and monitoring capacity. IC updated classification/state per policy; historical peak severity is preserved. Root-cause work items have dedicated owners."

**Never treat a severity downgrade as proof the incident is completely resolved.** Valid temporary mitigations and long-term remediation may still remain, provided state, risk, and ownership are explicit.

## 11. Handoff and Monitoring When Mitigation Persists

### 11.1. Shift Handoff

A workaround spanning shifts must document:

- **Current state:** Verified user impact, remaining degradation, severity/state/peak.
- **How the workaround operates:** Traffic routes, feature flags, quotas, scripts, schedules, permissions, and dependencies.
- **Validity limits:** TTLs, expiration timestamps, load ceilings, tokens, manual upkeep actions.
- **Re-escalation triggers:** Per-region/tenant SLIs, queue age, new corrupt data, capacity drop, faulty access path reopening.
- **Restoration path:** Conditions to return to standard architecture, correctness checks, rollback plan.
- **Owners and milestones:** Who is on call, who may modify, when to review, notification channels.
- **Residual consequences:** Records/transactions to fix, business obligations, reconciliation tasks, and data-owner contacts.

If a manual task must repeat every 30 minutes with no shift taker, that is **mitigation-loss risk** and must be logged before moving to monitoring/downgrading.

### 11.2. Track Metrics Reflecting Actual Impact

A post-mitigation dashboard should include at least:

| Group | What to Monitor | Why |
|---|---|---|
| **User journey** | Completion rate, p95/p99, timeouts, accurate outcomes | Gauges real impact instead of servers alone |
| **Affected slices** | Region, tenant, web/mobile, version, backup path | Prevents hiding concentrated faults |
| **Mitigation health** | Route/flag/worker/script still active, TTLs, fallback errors | Catches failing mitigation paths early |
| **Capacity** | Load, queue age, saturation, quotas on backup infra | Detects sustainability limits |
| **Data correctness** | Reconciliation, duplicate/pending transactions, lost/wrong records, audits | Catches residual or new consequences |
| **Observability quality** | Freshness, sample volume, ingestion lag, coverage | Prevents declaring recovery from "no data" |

When presenting metrics, state **denominator, window, source, and confidence**. A 100% success rate across 2 requests cannot represent a tenant of thousands of users.

## 12. Blameless Postmortems and Drills

### 12.1. Postmortem Questions

- Why did on-call treat "rolled back" or "`5xx` dropped" as sufficient reason to downgrade severity?
- Did dashboards separate **request-level** from **user journey / business outcome**?
- Was any user group dropped from samples after failover/load shedding unnoticed?
- Did the runbook specify **G1–G5 criteria**, measurement coverage, and approvers?
- Did the team check fallback durability, peak-hour capacity, and expiration milestones?
- Were residual data consequences identified, reconciled, and handed off with clear ownership?
- Did downgrading strip needed resources, allowing the incident to recur?
- Did the timeline preserve **current impact, peak severity, hold decisions, and unknowns**?
- Did communications claim "recovered" before user/business confirmation?

Postmortems must uncover **organizational and technical conditions** behind hasty calls—never blame individuals. Owned improvements with acceptance criteria include: sliced dashboards, business SLIs, downgrade gates, TTL/capacity alerts, mitigation report templates, restore tests, and drills.

### 12.2. Tabletop Exercise You Can Run

**Round 1 — Mitigation just deployed:** Show screens with rollback successful and `5xx` falling; ask team to decide SEV/state now. Assess open unknowns.

**Round 2 — Observability gap found:** Reveal 20% of traffic no longer hits backend after reroute. Team must separate recovered users from requests lost from samples.

**Round 3 — Data consequences:** 120 pending transactions surface; team must arrange reconciliation, data owner, and communications.

**Round 4 — Fallback risk:** Backup region nears saturation ahead of peak load; require re-escalation triggers, owners, and contingency plan.

**Round 5 — Recovery evidence arrives:** Journeys and data meet policy thresholds with sufficient capacity across the check window. Team discusses moving to monitoring/lowering current impact while keeping peak severity.

Grade on **evidence rigor, ability to distinguish mitigation from recovery, action safety, review speed, and communication transparency**, not pressure to pick one specific SEV label.

## 13. Pre-Downgrade Checklist After Mitigation

- [ ] Distinguished **containment, mitigation, recovery, monitoring, and resolution**.
- [ ] Evidenced both **measure deployed** and **actual user impact reduced**; did not use action success as outcome.
- [ ] Checked **end-to-end journeys**, not just `5xx`, health checks, or pod status.
- [ ] Sliced by **region, tenant, platform, and hardest-hit cohorts**.
- [ ] Verified **sample volume, telemetry freshness, and visibility-loss risks** post-reroute/failover.
- [ ] Checked **data correctness, pending/duplicate transactions, queue backlog, and downstream impact**.
- [ ] Temporary measure has **owner, capacity limits, expiry milestone, and re-escalation trigger**.
- [ ] Evidenced **stability across full runbook window**, not a single passing synthetic check.
- [ ] Assessed **hard-to-reverse consequences, business obligations, safety, and exposure risks** where relevant.
- [ ] Verified **G1–G5** or equivalent policy criteria; `UNKNOWN` not treated as `PASS`.
- [ ] **Authorized decision maker** decided hold/upgrade/downgrade or state shift, logging old/new, rationale, and time.
- [ ] **Peak severity and timeline** preserved; separated action priority from incident severity.
- [ ] Updated **communications, handoffs, residual tasks, and next review checkpoint**.

**Key takeaway:** Good mitigation is an important milestone, not a recovery certificate. Consider downgrading severity or transitioning state only with evidence that **users can complete their tasks, outcomes are accurate, residual harms are properly handled, and the measure holds across the relevant operational window**. While key unknowns persist, keep a justified conservative decision, assign verification, and update promptly as new evidence arrives.

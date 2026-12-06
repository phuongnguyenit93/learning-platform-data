# Creating a Situation Report and Immediate Response Objectives

## Learning Objectives

After this lesson, learners will be able to:

1. Draft a concise **incident situation report (SITREP)** with timestamps, evidence sources, and confidence levels so the entire team shares one understanding of the situation.
2. Separate **observations**, **confirmed impact**, **estimates**, **hypotheses**, and **unknowns**, avoiding turning technical speculation into official statements.
3. Select and announce **immediate response objectives** in priority order: data/user safety, containing spread, mitigating impact, and verifying recovery.
4. Translate objectives into tasks with accountable owners, expected outputs, risk guardrails, and next review checkpoints.
5. Update the SITREP when new evidence arrives, severity changes, mitigation proves ineffective, or Incident Command hands off.

This lesson belongs to the **Response Coordination** chapter of **DEVOPS_INCIDENT_MANAGEMENT**: building service incident management capability from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills. During coordination, an accurate summary enables the commander to decide what needs to happen **right now** without waiting for answers to every question.

> **Core Principle:** A SITREP describes **the known situation at a point in time** and the next action objectives. It must be updated as understanding evolves; it is neither a final root-cause declaration nor a premature promise of recovery time.

## 1. What Is a SITREP and Why Is It Needed?

A **situation report (SITREP)** is a short, structured summary of an incident's state at a defined timestamp. It serves as the shared "snapshot" that the Incident Commander (IC), Operations Lead, Communications Lead, technical specialists, on-call managers, and supporting teams can read to know:

- **Which services/users are impacted?** Scope, symptoms, severity, and evidence-backed trends.
- **What do we know, and what don't we know?** Data sources, freshness of facts, and hypotheses awaiting verification.
- **What is the current response status?** Severity, lifecycle state, active mitigations, risks, or bottlenecks.
- **What must be achieved in the next interval?** Expected outcomes, owners, stop conditions, and review checkpoints.
- **When and where will the next update appear?** Update schedule, coordination channel, and canonical incident record.

A strong SITREP reduces the time new arrivals spend asking for catch-up, keeps teams from acting on conflicting assumptions, and supplies consistent facts for internal updates, customer messaging, and the postmortem.

### 1.1. Distinguishing Related Documents

| Document | Function | How It Differs from a SITREP |
| --- | --- | --- |
| **Monitoring alert** | Notifies of a threshold breach or anomaly | Only a signal; lacks full user impact and response intent. |
| **Incident declaration notice** | Records that the organization activated response; issues incident ID, initial severity, channel, and IC | The starting milestone; the SITREP continues evolving throughout response. |
| **SITREP** | Captures the current picture, states objectives, and sets next steps | Short, decision-oriented, carries an effective timestamp (`as_of`). |
| **Timeline/decision log** | Stores events, actions, and decisions with timestamps and authors | Detailed and chronological; the SITREP summarizes from these facts and links back to the timeline. |
| **Technical investigation notes** | Stores logs, traces, tests, and hypothesis analysis | May be long and deep; the SITREP elevates only findings that affect decisions. |
| **Customer notice / status page** | Updates external audiences on impact and progress | Crafted from verified, approved facts; minimal internal detail, protects sensitive data. |
| **Postmortem** | Reconstructs the entire incident, analyzes contributing conditions, and tracks improvements | Written post-incident with consolidated evidence; does not replace real-time coordination. |

The SITREP may be pinned in the Incident Command channel, stored in the incident-management tool, or shown in the "Current status" section of the incident record. **Only one current version counts as the canonical summary for a given incident**; prior versions are retained with timestamps to reconstruct how understanding evolved.

## 2. Evidence Sources and Confidence Levels

A SITREP must be brief without being vague. Before writing, identify **what the metric measures**, **where**, **over what time window**, and **which source confirms it**.

### 2.1. Sources Commonly Cross-Checked

| Source | Useful Information | Limitations to Remember |
| --- | --- | --- |
| Metrics/APM | Error rate, latency, throughput, saturation, backlog, trends by region/version | May lag, be sampled, or lose telemetry when monitoring components fail. |
| Synthetic checks | Ability to complete critical flows like login/checkout | Covers only the scenarios and locations simulated by the test. |
| Logs/traces | Specific errors, request paths, dependencies, temporal correlations | Log samples do not automatically represent all users; may contain sensitive data. |
| Support/customer tickets | Signs of real user impact, affected segments | Ticket count does not equal affected user count; reports lag. |
| Deployment/change logs | Timing and scope of system changes | Temporal correlation **does not prove** a change caused the incident. |
| Runbooks, SLOs, incident history | Activation conditions, quality thresholds, authorized mitigations | Verify the applicable version; the current incident may differ from past ones. |

**Check freshness:** "5xx is at 18%" can be wrong if the dashboard shows data last updated 10 minutes ago. Write "18% in window 09:09–09:14 ICT, source dashboard X, checked at 09:15." For percentage impacts, state the denominator: requests, transactions, or users; never assume they are equivalent.

### 2.2. Labeling Facts, Estimates, and Hypotheses

A simple practice is grouping every key statement into five categories:

| Label | Meaning | Good Example |
| --- | --- | --- |
| **CONFIRMED** | Observable evidence from a reliable source matching the claim's scope | "Synthetic checkout in Singapore failed 8/10 runs between 09:10–09:15 ICT." |
| **ESTIMATED** | Inferred from data samples or calculations with margin of error/incomplete coverage | "Estimated 10–15% of APAC checkout requests failing based on available telemetry." |
| **HYPOTHESIS** | Explanation awaiting verification | "May be related to routing change at 09:05; unverified." |
| **UNKNOWN** | Question lacking sufficient evidence to conclude | "Unknown whether any transactions committed twice." |
| **DECIDED / IN PROGRESS** | Decision or action, not a causal fact | "IC approved isolating traffic from region A; Ops executing." |

Never use absolute phrasing like "definitely caused by DB," "all customers affected," or "fully recovered" when evidence only covers a narrow scope. You can explicitly state that an estimate has low confidence and **immediately assign someone to clarify it**, rather than ignoring the impact altogether.

### 2.3. Timestamps Must Specify Type and Timezone

At minimum, distinguish:

- **`started_at`:** when impact began (may only be an estimate).
- **`detected_at`:** when the signal was detected.
- **`declared_at`:** when the incident was formally activated.
- **`observed_window`:** the data range described, e.g., 09:09–09:14.
- **`as_of`:** when the state in the SITREP is considered current.
- **`next_update_at`:** committed timestamp for publishing the next update.

Store ISO 8601 timestamps with offsets or UTC in systems; display **ICT (UTC+07:00)** for responders in Vietnam. Never replace `declared_at` with impact start time, and do not treat `as_of` as the measurement timestamp for every metric listed below it.

## 3. A SITREP Structure Short Enough to Scan Quickly

An effective template answers **Situation – Actions – Objectives – Risks – Next Update**. The first summary may miss metrics; writing **unknown** with an owner to fill the gap beats waiting for perfection.

| Component | Required Question | Illustrative Example |
| --- | --- | --- |
| **Identifier and timestamp** | Which incident is this? When is this summary valid? | `INC-20260416-0042; as of 09:16 ICT` |
| **Severity and state** | What priority and lifecycle stage is it in? | `SEV-2 (provisional), INVESTIGATING` |
| **Current impact** | Which users/services/regions are affected, and how badly? | "APAC checkout failing heavily; estimated 12–18% request errors." |
| **Evidence and trend** | Where is data from, over what window, and is it rising/falling/unknown? | "Gateway 5xx rose 09:09–09:15; synthetic checkout failing." |
| **Unknowns / hypotheses** | What critical gaps remain? | "Have not verified impact on transaction integrity." |
| **Current measures** | What was done, is underway, and what is observed? | "Ops paused rollout, checking rollback readiness." |
| **Immediate objectives** | What priority outcomes must be met in the next review window? | "Stop additional failed requests; verify data safety." |
| **Owners and dependencies** | Who is accountable? What decisions/specialists are pending? | "Ops @payments-oncall; waiting on DB to verify idempotency." |
| **Risks, update checkpoint, links** | What must not be done? When does the next update arrive? | "Do not replay before proving safety; next update 09:26." |

You do not have to force every situation into exactly nine lines. **Clarity and usefulness for decision-making** matter more than filling out every box. Still, omitting the incident ID, impact, accountable owner, or next update time makes the summary hard to act on.

### 3.1. First SITREP Template When Cause Is Unknown

```text
[SITREP] INC-20260416-0042 | as of 09:16 ICT (UTC+07:00)
Severity: SEV-2 (provisional) | State: INVESTIGATING
Known impact: APAC checkout errors elevated; users may fail to complete payment.
Facts: Gateway 5xx ~16% of requests in 09:11–09:15 ICT;
       synthetic checkout failing at 2 probe locations (dashboard: <link>).
Trend: Above baseline; insufficient data to conclude decline.
Unknown: Affected customer count; whether timed-out requests committed on backend.
Hypothesis (unverified): Routing change near error onset.
In progress: Ops paused rollout; DB on-call checking transaction write states.
Objective P1: Prevent impact expansion and safeguard transaction integrity.
Objective P2: Select controlled error-reduction option and re-measure checkout.
Owners: IC @ic-oncall; Ops @payments-primary; DB @db-oncall.
Risk/temporary prohibition: Do not replay transactions before verifying idempotency.
Decision needed: Shift traffic/roll back per runbook after risk assessment?
Next update: before 09:26 ICT | Timeline: <incident record link>
```

Early on, facts may be sparse. If error rate or affected customers cannot yet be measured, write "not yet quantified" and state the next verification source. Never fabricate numbers just to make a template look "complete."

### 3.2. Three Layers of Detail by Audience

The same incident may require three levels of detail:

1. **One-line attention call:** "INC-…: APAC checkout errors rising, evaluating mitigation; IC @…, next update 09:26."
2. **8–15 line coordination SITREP:** impact, evidence, objectives, owners, risks, and next checkpoint.
3. **Incident/timeline page for traceability:** graphs, safely redacted logs, decisions, actions, executors, and measurements.

Do not copy hundreds of log lines into the main update. Provide a link and a one-sentence interpretation so the commander can decide; deep technical notes stay in investigation logs with appropriate access controls.

## 4. How Do Immediate Objectives Differ from Technical Tasks?

An **objective** describes a **desired state** of the system or user experience. An **action/task** is what an individual or team does to reach that state. A **hypothesis** is an explanation to test. **Verification criteria** are the evidence permitting conclusion that the objective was met.

Example:

| Type | Phrasing | Issue or Value |
| --- | --- | --- |
| Hypothesis | "Errors may be from the connection pool change." | Insufficient to serve as an objective. |
| Action | "Roll back the Payment API release." | Just one option; if rollback does not reduce errors, the objective remains unmet. |
| Vague objective | "Fix the bug as fast as possible." | Impossible to verify or assign clear accountability. |
| **Good objective** | "Reduce checkout failure rate to an acceptable operational threshold and verify the payment flow is safe." | States user-facing outcome and safety constraint. |
| **Verification evidence** | "Error rate, synthetic checkout, and transaction processing state meet recovery criteria over the defined observation window." | Supports progress decisions and state transitions. |

Therefore, the IC should ask **"What outcome do we need in the next interval?"** before asking **"Who will run which command?"**. Multiple actions can serve a single objective, and actions must change when evidence shows they are ineffective.

### 4.1. Priority Order Under Uncertainty

A commonly helpful priority order in service incident management:

1. **Protect user safety and data integrity:** prevent data loss, exposure, or duplicate processing; prioritize security/legal requirements when applicable.
2. **Contain spread:** halt risky rollouts, isolate unstable components, or preserve safe fallback paths where authorized.
3. **Reduce user impact:** restore a minimal working path using failover, capacity, traffic shifting, or rollback if risks are acceptable.
4. **Verify recovery:** measure real user traffic and functional tests, check backlogs/side effects, and avoid declaring recovery when errors only dipped temporarily.
5. **Maintain communications:** state what is known, update checkpoints, and criteria for reprioritizing.

This is a **thinking framework**, not a substitute for runbooks or approval authorities. Systems with physical safety, information security, or financial transaction requirements may mandate halting operations immediately to preserve evidence or integrity, even if that slows down reducing 5xx errors.

### 4.2. How to Write an Actionable Objective

An immediate objective should include:

- **Outcome:** which function or impact level needs to change, e.g., "stop new failed transactions" or "restore authentication capability."
- **Scope:** which service, flow, region, or user group.
- **Verification indicators:** metrics, synthetics, data checks, or user confirmations, plus observation duration.
- **Owner:** one accountable lead synthesizing results; additional executors may be assigned.
- **Review window:** when to check progress and decide next steps.
- **Safety guardrails:** conditions that must not be violated and when to stop or escalate.

Full example:

```text
[OBJECTIVE O1] INC-20260416-0042
Outcome: Stop further increase in APAC checkout failures without causing
         duplicate transaction processing.
Priority: P0 – protect users and data.
Owner: Ops Lead @payments-primary.
Evidence: Error rate by region, synthetic checkout, and transaction/idempotency
          state checks.
Actions under consideration: Pause rollout; evaluate controlled rollback.
Guardrail: Do not replay or alter transaction data before verification and
           approval per runbook.
Review checkpoint: 09:25 ICT; notify IC immediately upon signs of data loss/duplication.
```

Labels like `P0`/`O1` are only **objective ordering within one incident**, not changes to overall system severity. Time windows, metric thresholds, and action authorities must follow organizational policy; timestamps here are examples, not universal SLAs.

## 5. From SITREP to Decision: The Incident Commander's Short Loop

A SITREP is not paperwork written "just for process." It feeds the **current decision**, then absorbs feedback from action results to refresh the picture.

```mermaid
flowchart TD
    A["Gather evidence: impact, metrics, reports, changes"] --> B["Publish timestamped SITREP: known / unknown"]
    B --> C["Identify risks, priority objectives, and safety guardrails"]
    C --> D["IC assigns owners and authorizes permitted actions"]
    D --> E["Ops/SMEs execute, re-measure, and log timeline"]
    E --> F{"Objectives met or major situation shift?"}
    F -- "Met" --> G["Verify sustained stability, transition objectives or state"]
    F -- "Not yet or new risk" --> H["Adjust priorities / options / escalation"]
    H --> B
    G --> B
```

### Step 1 — Gather Minimal Facts and Lock Scope

Operations Lead and SMEs answer quickly:

- Which critical user flows are broken? In which regions, segments, or versions?
- What are the sources, observation windows, and baselines for metrics? Are they corroborated by independent sources?
- Are there signs of data loss, duplication, unauthorized access, or legal impact?
- Do currently running measures introduce new risks or mutual dependencies?
- Which **ID, severity, and commander** are recorded for the incident in the management system?

In a major incident, the IC does not need to query every log personally. The IC delegates consolidation to owners and challenges data lacking reliability.

### Step 2 — Publish the First Situation Report

The IC or delegated Scribe posts the SITREP in the primary coordination channel with the ID and `as_of` timestamp. Comms uses verified items to prepare stakeholder updates. If the IC is handling too many streams, delegate SITREP maintenance, while **the IC retains responsibility for locking objectives and response priorities**.

### Step 3 — Pick Very Few Critical Objectives

For the immediate response cycle, focus on **one to three clear objectives**, avoiding assigning 12 equal-priority tasks. Objectives can run in parallel with distinct owners—for example: (1) protect data, (2) reduce user errors, (3) verify scope. Do not let root-cause investigation consume all capacity when safe mitigations exist.

### Step 4 — Turn Objectives into Verifiable Actions

Example:

| Objective | Specific Action | Owner | Report-Back Data |
| --- | --- | --- | --- |
| Stop error growth | Pause active rollout per policy; assess rollback feasibility | Release/Ops | Stop timestamp, version/scope, post-change error rate. |
| Protect payment integrity | Check whether timed-out requests correspond to committed transactions | DB/Payments SME | Reconciliation sample, scope caveats, replay risk. |
| Reduce user failures | Propose traffic shift or controlled rollback | Ops, decided per runbook/IC | Risks, measurement window, post-intervention success rate. |
| Keep messaging aligned | Draft impact update and next update time | Comms | Approved internal/external notice, publication locations. |

When an action requires approval, record **who holds authority** and the expected response time. The IC coordination role does not automatically bypass approval workflows for data edits, security, or high-risk changes.

### Step 5 — Set Review Checkpoints and Pivot Conditions

Update on the runbook cadence, but when impact widens or critical risks surface, **notify immediately** without waiting for scheduled intervals. At each review checkpoint, every owner reports:

- What was tried or deployed, when, and on what scope?
- What are the measured results compared to baseline or objective?
- What remains unknown? Are there conflicting facts?
- Continue, stop, revert, or switch options?
- What IC decision or additional mobilization is needed?

The IC then locks in the refreshed SITREP and next-cycle objectives. Previous versions stay archived to support the timeline and post-incident learning.

## 6. Prioritizing Among Competing Options

During an incident, the "fastest" action is not always safe. Use a brief evaluation table to avoid rushing:

| Criterion | Question When Evaluating an Option |
| --- | --- |
| **Impact reduction benefit** | Does this option fix the broken user flow? What scope does it cover? |
| **Data/safety risk** | Could it cause data loss, duplication, exposure, longer outage, or canceled transactions? |
| **Reversibility** | If it fails, can it be rolled back or stopped quickly and safely? |
| **Evidence confidence** | Is the decision backed by measurements and verified docs, or unproven hypotheses? |
| **Time and dependencies** | How long to execute and verify? What permissions, people, or tools are blocking it? |
| **Team capacity impact** | Does it require concurrent multi-team changes, risk conflicts, or overload the IC? |

Example: with checkout errors and suspected duplicate transaction risk, **immediately replaying the queue** might boost success metrics while creating double charges. Data safety must set guardrails first; Ops/DB verify idempotency, reconciliation mechanisms, and approvals before considering replay. Returning controlled errors briefly can be safer than an operation leaving data in an unrecoverable state.

### 6.1. Objectives Should Not Be "Hard-Coded" to One Measure

Error-prone phrasing:

> "Objective: roll back the new release within 5 minutes."

This describes a **task** and implicitly assumes rollback will definitely work. Clearer phrasing:

> "Objective: return the checkout flow to a state where transactions complete safely; Ops evaluates rollback, traffic shifting, or isolating the failing component, reporting the lowest-risk option and verification method to the IC."

If rollback fails to cut errors, the objective remains intact; the team can pivot options without losing direction.

### 6.2. Avoid Inventing Artificial Deadlines

Setting a **review point** differs from promising **time to recovery (ETA)**. When lacking grounds, say "Next update before 09:26" instead of "Service will be back at 09:26." Review points maintain rhythm without pressuring premature claims.

Objectives may use quantitative criteria, provided thresholds come from real SLOs/runbooks and reliable metrics. Never apply a blanket "5xx below 1% for 5 minutes" across every system. Transactional services may require end-to-end verification, backlog checks, data reconciliation, and extended observation before declaring recovery.

## 7. End-to-End Scenario: Checkout Errors and Suspected Duplicate Processing

Assume an e-commerce platform serving multiple regions via Checkout API, Payments Service, and a callback queue. At 09:09 ICT, APAC error rates spike. A rollout recently occurred, though causality is unverified. Timestamps, numbers, role tags, and incident IDs below **are training examples**, not universal operational standards.

### 7.1. Observed Events

| Time (ICT) | Fact or Action | How to Reflect in SITREP |
| --- | --- | --- |
| **09:09** | Gateway 5xx jumps from ~0.4% baseline into the 15–20% range during initial observation window. | "Errors elevated per dashboard"; cite source, window, do not conclude cause. |
| **09:11** | APAC synthetic checkout fails repeatedly; support receives reports of incomplete payments. | Evidence of user-facing functional impact; exact affected user count unknown. |
| **09:12** | Incident declared `INC-20260416-0042`, provisional `SEV-2`; interim IC accepted. | Attach ID, severity, timestamp, and canonical coordination channel. |
| **09:16** | Dashboard shows ~16% 5xx in 09:11–09:15; unknown whether timed-out transactions committed on backend. | Separate known impact from unverified data risk. |
| **09:18** | Ops halts new rollout; DB checks idempotency and reconciles transactions. | Two tasks with distinct owners, objectives, and safety guardrails. |
| **09:23** | DB confirms a sample of timed-out requests committed successfully; retry boundaries must be checked to prevent double charges. | Data safety priority rises; replay remains blocked. |
| **09:27** | Controlled rollback executed after assessment; 5xx drops to ~5%, but denominator needs verification and backlog is unclear. | Improved, **not yet proven fully recovered**. |
| **09:39** | After observation, synthetic checkout passes and errors meet runbook threshold; reconciliation team finishes required checks. | Ops proposes recovery confirmation; IC evaluates against all criteria. |

The SITREP must evolve as facts evolve. At 09:16, the big question is **whether data is being lost or duplicated**; by 09:27, the objective shifts from finding a mitigation to **verifying stability and handling residual consequences**.

### 7.2. Round-One Summary

```text
[SITREP #1] INC-20260416-0042 | as of 09:16 ICT
Severity: SEV-2 (provisional) | State: INVESTIGATING
Impact: APAC checkout errors elevated; customer impact confirmed via synthetic
        and tickets, exact user count not yet quantified.
Evidence: 5xx ~16% of requests 09:11–09:15 ICT, dashboard <link>.
Known unknown: Requests may time out while payment commits; not yet reconciled.
Hypothesis: Possibly related to routing change, unproven.
Objective 1: Protect transaction integrity; prevent unsafe retry/replay.
  Owner: @db-oncall + @payments-primary | Review: 09:23.
Objective 2: Contain spread and select error-reduction option.
  Owner: @ops-lead | Review: 09:25.
In progress: Pausing rollout; checking idempotency and rollback preconditions.
Risk/guardrail: Do not batch-replay before safety verification and approval.
Next update: 09:26 ICT or immediately if impact/risk changes.
Incident timeline: <link>
```

It avoids asserting causality despite a recent deployment, while providing **two parallel objectives with clear owners**.

### 7.3. Update After Executing Mitigation

```text
[SITREP #2] INC-20260416-0042 | as of 09:28 ICT
Severity: SEV-2 | State: MITIGATING / MONITORING (per tool state)
Impact: APAC checkout still seeing errors; 5xx rate declining.
Evidence: Dashboard 09:25–09:27 shows ~5% 5xx post-rollback;
          synthetics improving, insufficient window to verify recovery.
Completed: Rollout halted; controlled rollback 09:24–09:26 per IC decision.
Still unknown: Callback backlog state and scope of timed-out committed transactions.
Decision: Hold backlog replay until safety checks complete.
Objective 1 (continuing): Reconcile transaction integrity, owner @db-oncall,
                        report back before 09:35.
Objective 2 (refocused): Verify checkout stability per runbook,
                         owner @ops-lead, measure all affected regions.
Risks: Temporary dip may mask lingering errors; watch backlog closely.
Next update: 09:38 ICT or immediately if impact resurges.
Timeline: <link>
```

If tooling defines `MITIGATING` or `MONITORING` states, choose **one current official state** per internal convention; the line above shows two possibilities to illustrate the phase transition and should not appear as "MITIGATING / MONITORING" in an actual publication.

### 7.4. Comparing Objectives and Outcomes After Each Cycle

| Objective | Evidence Needed to Evaluate | Conclusion at 09:28 | Next Step |
| --- | --- | --- | --- |
| Reduce checkout failures | Regional error rate, synthetics, baseline comparison | **Improved, insufficiently verified** | Monitor across runbook window. |
| Keep transactions safe | Transaction reconciliation, duplicate signs, retry/replay conditions | **Incomplete** | Hold replay; DB continues checks. |
| Prevent impact spread | Error request scope, traffic/rollout changes, related regions | **Progress** after rollback | Ops verifies active regions and versions. |
| Update stakeholders | Current SITREP and approved messaging | **Ready for progress update**, not ready for closure | Comms reports improvement without promising completion time. |

From here, the IC sets the monitoring cadence, confirms ongoing owners, and decides when state may transition to "recovered/resolved" per policy. **"Error rate dropped" does not equal "recovered"** if checkout still fails for some segments or transaction risks persist.

## 8. Keeping the SITREP Consistent Across Channels and Responders

### 8.1. One Canonical Source, Audience-Appropriate Versions

The technical SITREP can carry component names, hypotheses, internal tools, and rollback steps. The Communications Lead extracts **confirmed** portions to draft updates for CS, management, partners, and customers.

An operations-oriented internal notice:

```text
[INTERNAL UPDATE] INC-20260416-0042 | 09:28 ICT
APAC checkout still experiences errors, though error rates are declining
following mitigation. The team is verifying stability and pending transaction
status. Full recovery time is not yet confirmed.
Coordination point: <incident channel>; next update: 09:38 ICT.
```

A customer-facing notice might read:

```text
We are addressing an issue where some payment transactions are not completing
in certain regions. Systems are showing signs of improvement; we continue to
monitor and verify transaction processing outcomes. We will share further
progress in our next update.
```

Customer templates are used only once verified and approved per communications workflow. Never disclose internal account names, security hypotheses, private dashboard URLs, or metrics unsuitable for external audiences. Depending on policy, messaging may also require safe user guidance—such as avoiding retrying transactions of uncertain status—which must be confirmed by business/domain teams first.

### 8.2. When Two Evidence Sources Disagree

For instance, APM reports error rates dropped while synthetic checkout in one region still fails. Do not "average them out" to look consistent. Write:

```text
[CONFLICTING EVIDENCE] as of 09:32 ICT
APM Gateway: 5xx dropped across APAC (09:28–09:31 window).
Synthetic Singapore: checkout still failing 4/5 runs at 09:30–09:32.
Not concluding recovery. Owner @ops-lead checking segmentation, routing,
and telemetry lag; reporting back at 09:36 ICT.
```

One source may measure gateway-layer requests while the other measures the full user journey. Discrepancy creates **a verification task**, not a reason to discard inconvenient data.

### 8.3. Severity Changes or Loss of Metric Accuracy

When wider impact is found, the IC updates severity **per organizational definitions**, recording rationale and timestamp. The next SITREP must reflect the new level and associated actions. When metrics go missing or monitoring breaks, record "telemetry incomplete since…" and find substitute signals; never infer "no errors" from "no data."

### 8.4. Update Cadence and Which Version Is Current

The primary channel should maintain **a single link pointing to the latest SITREP**. On every release:

1. Include incident ID, version number, or `as_of` timestamp.
2. Highlight major changes since last version: rising/falling impact, new facts, decisions, changed objectives, new risks.
3. Reset owners and update checkpoints.
4. Keep prior versions in the timeline; avoid silently editing published conclusions.
5. Sync with Communications Lead so customers do not see conflicting states.

If no new facts emerge by the update checkpoint, still post **"no new verified changes; actions A/B continuing; next update…"**. Prolonged silence makes it hard for stakeholders to tell active investigation from lost coordination.

## 9. IC Handoffs, Changing Objectives, and Decisions Under Pressure

### 9.1. Handoffs Must Carry the Current Situation Picture

When changing IC or Ops Lead, the SITREP is an entry point but insufficient alone. Handoffs should state:

- ID, severity, state, impact scope, and trend.
- Primary data sources and remaining unknowns.
- **Open objectives**, owners, in-flight actions, and decision deadlines.
- Locked-in decisions, rollback/stop guardrails, and unclosed risks.
- Update schedule, active role roster, and paged responders who have not yet ACKed.
- Links to timeline, tools, coordination bridge, and restricted communications per permissions.

The incoming responder must confirm understanding of state and access rights; the outgoing person or interim coordinator retains accountability until handoff takes effect. Never just post "@B taking over" and leave the channel.

### 9.2. Objectives Must Change When Assumptions Are Disproven

If the initial objective was "reduce checkout failures via rollback," and data shows rollback did not improve things, **do not keep repeating rollbacks just to check off an action item**. The IC returns to the root objective "safely reduce impact," logs the contradicting evidence, picks another hypothesis/option, and sets a re-measurement checkpoint. The timeline records why the approach changed.

### 9.3. Incidents Spanning Multiple Shifts

For incidents lasting hours or days, objectives can be structured by time horizon:

| Horizon | Example Objective | Accountability |
| --- | --- | --- |
| **Immediate** | Contain spread, protect data, keep a safe service path | Active IC and Ops, continuously evaluated. |
| **Next update cycle** | Measure mitigation effectiveness, rule out key risks | Owners report on cadence, IC adjusts. |
| **Once more stable** | Process backlog safely, verify sustained stability, plan handoff | Ops/SMEs and incoming shift. |
| **Post-recovery** | Reconstruct timeline, analyze contributing conditions, finalize action items | Postmortem team and improvement owners. |

Never prioritize long-term postmortem goals above protecting users while impact continues. Nor forget post-incident work: assign clear owners/tickets after state transitions.

## 10. Structured Templates for Automation and Traceability

Organizations may use incident-management tools, bots, or ticket templates to populate SITREPs. Below is an **illustrative operational YAML example**; it is **not** lesson metadata and does not force every system to use identical field names.

```yaml
incident_id: INC-20260416-0042
sitrep_version: 2
as_of: "2026-04-16T09:28:00+07:00"
severity: SEV-2
state: MITIGATING
impact:
  summary: "Subset of APAC checkout still failing to complete"
  estimated_scope: "Affected customer count not yet quantified"
  data_window: "2026-04-16T09:25:00+07:00/2026-04-16T09:27:00+07:00"
  source: "Gateway metrics and synthetic checkout"
  trend: improving
facts:
  - "Gateway 5xx decreased after controlled rollback"
  - "Synthetic checkout improving, still requires verification per runbook"
hypotheses:
  - description: "Routing change may be related"
    status: unverified
unknowns:
  - "Integrity of timed-out transactions"
  - "Whether callback backlog requires manual reconciliation"
objectives:
  - id: O1
    outcome: "Verify transactions are not duplicated before replay"
    owner: db-oncall
    review_at: "2026-04-16T09:35:00+07:00"
    guardrail: "Do not replay without safety confirmation"
  - id: O2
    outcome: "Verify checkout stability across all affected regions"
    owner: ops-lead
    review_at: "2026-04-16T09:38:00+07:00"
next_update_at: "2026-04-16T09:38:00+07:00"
coordination_url: "<internal channel>"
timeline_url: "<incident record>"
```

In real deployments, ensure owners are resolved per organizational mechanisms, pull data from authoritative sources, store accurate timestamps, and enforce read/write permissions. Auto-population does not exempt the IC from reviewing wording: bots can pull metrics from the wrong region, wrong window, or stale telemetry.

### 10.1. Quality Checks for a SITREP

Lightweight checks can be built into the publishing workflow:

- **Consistency:** incident ID, severity, and state match the latest incident record.
- **Timing:** valid `as_of` and `next_update_at`; metric sources state their windows.
- **Impact:** every percentage states its unit and scope, avoiding "20% of customers" when only 20% of requests were measured.
- **Fact status:** unproven causes do not appear as conclusions.
- **Actionability:** at least one open objective has an owner and evaluation criteria.
- **Safety:** material risks and required approvals are explicit; no sensitive data leaked.
- **Traceability:** major decisions link to timeline; older versions are not deleted from history.

If tooling flags a SITREP as "stale" due to a missed update deadline, treat it as a prompt to verify with the owner—**never auto-generate metrics or conclusions**.

## 11. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing only "investigating, ETA unknown" | Other responders lack scope, owners, or active steps | Add impact, evidence, objectives, owners, and update checkpoint. |
| Copying raw logs and every hypothesis | IC gets flooded, hard to spot needed decisions | Summarize 1–2 key findings and link to deep investigation notes. |
| Treating dipping errors as full recovery | Customers keep hitting bugs; backlog or side effects missed | Verify end-to-end flows and data against runbook criteria. |
| Measuring request errors and reporting customer percentage | Inaccurate scope and eroded trust in updates | Specify requests/transactions/users, window, region, and measurement limits. |
| Using the update checkpoint as recovery ETA | Creates unfounded expectations and rushes actions | Commit to the **next update time**; provide ETA only with sound basis. |
| Listing dozens of tasks without priority outcomes | Team stays busy without knowing what matters most | Choose a few outcome-based objectives with owners, guardrails, and review points. |
| Putting everything in SITREP without updating timeline | Incomplete audit trail for handoffs/postmortems | Put detailed decisions and actions in the canonical record; SITREP links there. |
| Editing old SITREPs to hide wrong conclusions | Hard to reconstruct understanding over time | Publish a new version noting what changed and why. |
| Publishing a hypothesis externally as root cause | Misleads audiences, creates comms risk, biases investigation | Separate CONFIRMED/ESTIMATED/HYPOTHESIS and coordinate with Comms. |
| Setting objectives without data safety checks | Cuts visible errors while causing data loss/duplication | State guardrails clearly and run safety checks before irreversible actions. |

## 12. Pre-Publication and Update Checklist

**Can someone just coming on shift understand what to do next from the current SITREP?**

- [ ] Includes **incident ID**, current severity, state, and `as_of` timestamp with timezone.
- [ ] States impact on services, user journeys, scope, and verifiable magnitude.
- [ ] Metrics cite source, observation window, unit/denominator; flags delayed or insufficient telemetry.
- [ ] Separates verified facts from estimates, hypotheses, and unknowns.
- [ ] Records active measures, owners, and observed results without confusing tasks with objectives.
- [ ] Lists **a few priority objectives** aimed at user/system outcomes.
- [ ] Each objective has an owner, verification evidence, review checkpoint, and risks/guardrails.
- [ ] Decisions awaiting approvers are explicit; IC is not assumed to hold every authority.
- [ ] Includes next update time and publishing owner.
- [ ] Links coordination channel, dashboards, and timeline matching the canonical incident ID.
- [ ] Comms receives the current version so audiences hear one consistent message.
- [ ] New versions highlight major deltas from prior ones; history is preserved for the postmortem.

## 13. Practice Exercises

### Exercise A — From Scattered Facts to SITREP

You receive these lines at 14:08 ICT:

- "Auth API failing a lot!"
- "Grafana shows 5xx ~9%, EU region, 14:02–14:07 window."
- "Synthetic login in Frankfurt failed 7/10 attempts."
- "There was a deploy at 14:00; must be the deploy."
- "Don't know if mobile is affected."
- "Incident declared `INC-20260416-0081`, provisional SEV-2, IC @sre-primary."

**Prompt:** Write a SITREP of at most 12 lines stating impact, sources, unknowns, two priority objectives, proposed owners, safety guardrails, and next update checkpoint. Do not assume the deployment is the cause.

*Suggested answer:* Summarize EU Auth API 5xx ~9% (unit: requests, window 14:02–14:07), Frankfurt synthetic login failing 7/10; mobile impact and cause unknown. Priority objectives are protecting a safe login path and reducing EU errors; task Ops with checking controlled isolation/rollback options and SME with verifying impact by client/region. Set a report-back time and stop conditions if an option widens impact. Do not invent recovery thresholds.

### Exercise B — Separating Objectives from Actions

Given three statements:

1. "Restart the entire Auth API right now."
2. "Restore normal login capability in EU, verified on synthetics and real traffic."
3. "Errors may be from an exhausted connection pool."

**Prompt:** Label each as *action*, *objective*, or *hypothesis*; add one risk to evaluate before executing statement 1.

*Suggested answer:* Statement 1 is an action; statement 2 is an objective; statement 3 is a hypothesis. A simultaneous restart can reduce capacity, wipe state, or widen failures. Check the runbook, availability impact, and safe phased execution options first.

### Exercise C — When Evidence Conflicts

At 09:30 dashboards show 5xx below alert thresholds across all regions, yet CS continues receiving reports of payments being charged while the UI reports failure. Ops wants to close the incident.

**Prompt:** Propose a SITREP statement and IC decision.

*Suggested answer:* Record that **gateway 5xx improved per metrics** while user experience and transaction state show inconsistency; **recovery not yet confirmed**. Task payments/DB owners to reconcile data, check end-to-end flows and transaction states, and reassess severity if data risk rises; maintain communications and set the next review checkpoint. Do not rely on cleared alerts as the sole closure criterion.

### Exercise D — Team Drill

Split into IC, Ops, Communications Lead, and Scribe. The facilitator injects three information packets a few minutes apart: (1) rising error alert, (2) new technical hypothesis, (3) evidence of falling errors alongside suspected backlog issues. After each packet, the team must:

1. Issue an updated SITREP within one short page and state what changed.
2. Select up to three immediate objectives with owners and verification criteria.
3. Make a decision or assign a task with a report-back checkpoint.
4. Log key decisions in the timeline and provide material for Comms.

Observers evaluate whether a new arrival can tell **current situation**, **which causes are still hypotheses**, **priority targets**, **who is accountable**, and **when the next review occurs**.

### Self-Check Questions

1. Why does a SITREP need an `as_of` timestamp distinct from `detected_at` and `declared_at`?
2. What is missing from "5xx dropped to 2%" before an IC can decide recovery is complete?
3. What is the difference between an objective, a technical action, and a hypothesis?
4. When a fast error-reduction option risks data loss, how should objectives and guardrails be framed?
5. If dashboards and customer reports conflict, should you pick one as the "single source of truth" to close the incident?
6. When an update checkpoint arrives without new findings, what should the team communicate?
7. What must be preserved so SITREPs support handoffs and blameless postmortems?

**Expected outcome:** Learners can construct a **verifiable current situation picture** while announcing short-term objectives **aimed at safely reducing impact**, with clear owners, evaluation evidence, and update cadences. The SITREP thus becomes Incident Command's decision-making tool rather than a passive bulletin.

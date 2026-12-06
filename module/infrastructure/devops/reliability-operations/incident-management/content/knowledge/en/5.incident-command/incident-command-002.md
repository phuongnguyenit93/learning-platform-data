# The Technical Lead and Change Executor Roles

During a critical service incident, knowing *what needs to be done* and *actually modifying the system* are two related yet distinct responsibilities. The **Technical Lead (TL)** guides the investigation, proposes mitigation options, and defines verification methods. The **Change Executor** (or Operator) acts on the system within the agreed scope, safety conditions, and granted access permissions. Both roles operate under the coordination cadence of the **Incident Commander (IC)** to restore service in a controlled manner.

This lesson belongs to the **Incident Command** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module covers service incident management from detection, impact classification, Incident Command, investigation, mitigation, recovery verification, and emergency communications to blameless postmortems, runbook improvements, and drills. The material below focuses on technical responsibilities and change operations during response. Access provisioning, emergency change approvals, and SEV classification must follow each organization's specific policies.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the responsibilities of the IC, TL, change executor, and emergency change approver.
2. Turn a technical hypothesis into a mitigation plan with scope, owner, abort conditions, fallback plan, and verification criteria.
3. Execute changes safely during an active incident, particularly rollbacks, feature flags, traffic shifts, and operations with data-impact risk.
4. Report progress, handle disagreements, coordinate across multiple teams, hand off shifts, and provide evidence for postmortems.
5. Recognize when to halt an operation or escalate because it exceeds permission boundaries, risk limits, or observed data.

## 1. Three Layers of Responsibility in Incident Command

Suppose the payment API begins returning widespread errors after a deployment. Multiple engineers may be in the response channel, but the team must clearly answer:

- **IC:** "Which impact do we prioritize restoring first, who is doing what, when is the next update, and to whom do we escalate?"
- **TL:** "What directions does the evidence point to, which option reduces impact most safely, and how do we know it worked?"
- **Change Executor:** "What are the exact commands and steps, do I have the necessary permissions and approvals, what condition forces me to stop, and how will I confirm the outcome?"

**The TL holds technical domain accountability for the chosen approach**, while **the change executor is accountable for accurate execution and reporting actual outcomes**. Both roles may fall on one individual in a minor incident, yet the two decision types must still be separated. If policy mandates independent approval or two-person verification, it must never be skipped simply because one person is wearing multiple hats.

| Role | Primary responsibility focus | What does not automatically come with it |
| --- | --- | --- |
| **Incident Commander (IC)** | Coordination cadence, role assignment, work prioritization, escalations, incident status, and overall communication. | Does not automatically hold domain authority for every change or production permissions. |
| **Technical Lead (TL)** | Evaluating data, organizing investigation, comparing mitigation options, making recommendations, and defining verification criteria. | Not automatically exempt from change management policy, access controls, or security procedures. |
| **Change Executor / Operator** | Preparing, verifying preconditions, executing the assigned change, watching safety signals, halting/rolling back per procedure, and recording evidence. | Cannot unilaterally expand scope, alter the objective, or continue when safety conditions no longer hold. |
| **Approver / system owner / risk owner** | Approving changes required by process, especially high-impact or potentially data-losing operations. | Does not automatically execute directly or replace IC coordination. |
| **Communications Lead / Scribe** | Verified stakeholder updates; recording timeline, decision makers, actions, results, and evidence links. | Cannot unilaterally interpret hypotheses as confirmed causes. |

Authority to **recommend**, **approve**, **execute**, and **verify effectiveness** must remain distinct. Organizations may combine some roles when staffing is lean, but mandatory independent controls should not be merged.

## 2. Technical Lead: Guiding Investigation and Mitigation

The TL is the technical focal point helping the IC make evidence-based coordination decisions. This includes organizing specialists for relevant components, assigning hypotheses, evaluating options, and defining how recovery will be recognized. The TL need not be the most senior or highest-ranking engineer; what matters is understanding the architecture well enough, knowing how to pull in the right specialists, and synthesizing information under pressure.

### 2.1. Creating a Shared Technical Picture

In the first few minutes, the TL should summarize:

| Question | Example helpful answer |
| --- | --- |
| **Observed impact?** | 18% of checkout requests return 5xx; p95 latency rose from 450 ms to 4.2 seconds. |
| **Scope?** | Only the new API version in region A; region B has not shown the same symptom yet. |
| **Timing?** | Symptoms started at 14:06, about three minutes after a configuration change. |
| **Data sources?** | Error-rate dashboard by version, request traces, secret-free logs, customer support reports. |
| **Unknowns?** | Is the new configuration the cause or merely coincidental in time? Are any transactions being processed twice? |
| **Immediate objective?** | Return checkout to stable transaction capability; root cause identification not required yet. |

Temporal correlation **is insufficient to prove causality**. The TL must clearly separate what has been measured, what remains a hypothesis, and what evidence could disprove that hypothesis.

### 2.2. Splitting Investigation into Independent Tracks

For example, when checkout is failing:

- **Application track:** compare running versions, configs, logs, and traces of failing requests.
- **Dependency track:** database state, payment provider, DNS, queues, or network.
- **User experience track:** actual transaction success rate, stuck orders, retry behavior, and impact by customer segment.

Each track has **one owner**, a question to answer, evidence sources, and a reporting time. If two tracks need to modify the same resource, the TL must coordinate so one track does not corrupt the other's signal.

The TL should also periodically narrow priorities: if a high-probability safe mitigation exists, deep investigation should be delegated to a subset of the team, avoiding prolonging the incident to "find the exact bug" before protecting users.

### 2.3. Comparing Mitigation Options

During an incident, **mitigation** aims to reduce current impact; a **permanent fix** aims to eliminate the long-term cause. They may overlap, though not necessarily. The TL should compare options by:

1. **Expected impact:** how much error reduction, which function is restored, which user groups remain affected?
2. **Execution and verification time:** how long to try, how long until metrics reflect the effect?
3. **Blast radius:** single instance, one availability zone, one region, or the entire system?
4. **Reversibility:** cleanly reversible via a clear operation, or does it involve data loss / irreversible steps?
5. **Data and security risk:** duplicate transactions, lost events, state drift, data exposure, lost audit logs?
6. **Prerequisites:** access permissions, cross-service dependencies, migration state, emergency change approval?
7. **Verification signals:** charts, logs, traces, health checks, synthetic transactions, or user confirmation?

| Example option | Potential benefit | Risks to check |
| --- | --- | --- |
| Disable **feature flag** for new feature | Rapidly reduces blast radius if the flag is well-designed. | Does the flag affect in-flight transactions, already written data, or legacy code paths? |
| **Roll back** release | Returns to a previously stable version. | Are schemas, migrations, message formats, caches, and data backward-compatible? |
| Shift/reduce **traffic** | Isolates a failing region or version. | Does the backup region have capacity, acceptable data lag, quota headroom, and session handling? |
| **Scale up replicas** | Can relieve application overload. | If the bottleneck is the database or a downstream API, adding replicas may worsen contention. |
| **Restart** component | Can clear transient bad state. | Loses investigative evidence, risks thundering herd, drops connections, or increases load. |
| Data **failover** | Can restore availability when primary is down. | RPO/RTO, replication lag, split-brain, consistency, and approval authority. |

There is no rule that "rollback is always safe" or "restart is always fast." The TL must evaluate based on actual architecture and system state.

## 3. Change Executor: Ensuring Accurate, Controlled, and Auditable Changes

The change executor is someone with permissions and skills to operate on the relevant system: SRE/on-call, application engineer, database operator, network operator, or platform administrator. During an incident, the executor does not merely "run commands"; they must verify safe inputs, adhere to the agreed scope, observe consequences, and report actual outcomes.

### 3.1. Pre-Change: Plan Readback

The executor needs to know at minimum:

- **Incident and objective:** what impact the change reduces, incident ID, and coordination channel?
- **Change target:** environment, cluster, account, region, namespace, service, version, instance count, and traffic scope?
- **Specific action:** which runbook, source and target version/config, step order?
- **Permissions and approvals:** who authorized the action, is an independent approver required, are credentials valid?
- **Risks and boundaries:** could the operation cause data loss, duplicate processing, cache inconsistency, or additional downtime?
- **Abort conditions:** which degrading metric triggers halting rollout or reverting; who holds stop authority?
- **Verification and rollback:** who measures, where, re-evaluation timestamp, and how to revert to the prior state?

Example *readback* confirmation before execution:

> "I will roll back only the `checkout-api` deployment in region A from release r42 to r41 per the linked runbook. No changes to region B. Confirmed migration compatibility and approval from the change approver. I will check rollout status, 5xx, p95, and test transactions, and halt if error rate or failed transactions increase. TL, confirm scope?"

Readbacks catch mistaken clusters, regions, releases, or targets. They are especially valuable on crowded calls where operations have similar names.

### 3.2. During Change: One Owner Controls Each Resource

Operating principles:

1. **Record pre-change state:** current revision/config, metric baseline, change link, execution timestamp.
2. **Verify the exact environment:** especially when terminals hold multiple contexts, clusters, accounts, or namespaces.
3. **Limit scope:** prefer canary, single region, or traffic slice where architecture supports it; never change every component simultaneously.
4. **Announce start and completion of each step:** prevent other groups from operating on the same resource concurrently.
5. **Read actual outcomes:** verify exit status, rollout/health state, telemetry, and business errors; command completion does not guarantee a healthy service.
6. **Stop at thresholds:** if results are unexpected, scope is wrong, or permissions are exceeded, stop further changes and report immediately to TL/IC.
7. **Leave an audit trail:** actor, timestamp, change artifact, approval record, outcome, dashboard, and rollback if performed.

For high-risk changes, apply peer check / two-person verification if required by procedure—especially for deletions, data edits, failovers, or cross-region operations.

### 3.3. Post-Change: Verify Independently of Command Exit Status

A message like "deploy successful" only proves the tool finished the requested operation. The team must also confirm:

- **Infrastructure:** pods/instances ready, health checks, connections, resources, restart errors.
- **Service health:** error rate, latency (p95/p99), throughput, queue lag, saturation.
- **Business journeys:** login, payment, ordering, data read/write, ability to complete new transactions.
- **Side effects:** accumulated backlog, stuck orders, duplicates, retry storms, unsynced data, impact on other regions.
- **Recovery durability:** metrics stay stable over an observation period matching the service and incident closure criteria.

The executor reports **what was done and observed**; the TL interprets whether evidence suffices to recommend a status transition to the IC.

## 4. Coordination Flow from Recommendation to Change

~~~mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant TL as Technical Lead
    participant AP as Approver (if required)
    participant OP as Change Executor
    participant MO as Monitoring/Validation
    IC->>TL: Set impact-reduction objective and checkpoint
    TL->>TL: Analyze symptoms, hypotheses, options
    TL->>IC: Recommendation + impact + risks + verification time
    IC->>AP: Coordinate approval request per policy
    AP-->>IC: Approve/reject or request additions
    IC->>OP: Confirm execution priority and approved scope
    TL->>OP: Technical plan, abort conditions, rollback
    OP-->>TL: Readback target, version, permissions, safety conditions
    TL-->>OP: Technical confirmation
    OP->>OP: Execute change with audit trail
    OP->>MO: Check rollout and metrics
    MO-->>TL: Observed results + residual risks
    TL-->>IC: Recommend continue/revert/monitor
    IC->>IC: Update status and communicate
~~~

This illustrates a responsibility structure, not a mandatory serial wait chain for every SEV level. In some organizations, the TL may directly coordinate pre-authorized actions while the IC holds major decisions. Conversely, high-risk changes may require specialized approval authorities. The core point is **never bypass authority and never leave the executor guessing intent**.

### Sample Change Decision Record (Logged in Incident Record)

~~~yaml
incident: INC-042
observed_impact: "Checkout 5xx 18%, p95 4.2s in region-a"
hypothesis: "Incident correlates with release r42; root cause not concluded"
goal: "Reduce checkout errors and confirm working transactions"
proposal: "Roll back checkout-api region-a from r42 to r41"
technical_lead: "Application TL"
executor: "On-call with region-a deployment permissions"
approval: "Change approver per emergency process"
preconditions:
  - "Confirm region, namespace, revisions r42/r41"
  - "Verify schema and data compatibility with r41"
  - "Record baseline and prepare rollback of the operation"
guardrails:
  - "Do not touch region-b"
  - "Halt rollout if errors/impact increase"
  - "Do not run data migrations in this step"
success_criteria:
  - "5xx and p95 return to agreed operational thresholds"
  - "New test transactions complete cleanly"
verification_time: "14:25"
fallback: "Stop change, report to IC/TL, evaluate alternative options"
evidence: "Links to dashboard, change ticket, timeline"
~~~

This is an **illustrative recording template**, not a direct deployment configuration. Never store passwords, access tokens, customer data, or secret connection strings in the incident record.

## 5. Safe Change Process During Response

The workflow can be expressed as: **observe → choose → preflight → approve → execute → verify → proceed, revert, or pivot**.

~~~mermaid
flowchart TD
    A["TL proposes change and evidence"] --> B{"Sufficient scope, permissions, risk assessment, and verification plan?"}
    B -- "No" --> C["Gather missing facts or escalate"]
    C --> B
    B -- "Yes" --> D{"Policy-required approval obtained?"}
    D -- "No" --> E["Wait/coordinate approver or pick option within existing authority"]
    E --> D
    D -- "Yes" --> F["Executor readback, record baseline, verify target"]
    F --> G["Execute within bounded scope"]
    G --> H{"Result matches expectations and guardrails hold?"}
    H -- "No" --> I["Halt/revert per runbook, notify TL and IC"]
    I --> A
    H -- "Yes" --> J["Verify metrics and business flows"]
    J --> K{"Recovery criteria met?"}
    K -- "No" --> A
    K -- "Yes" --> L["TL reports evidence, IC organizes monitoring phase"]
~~~

### 5.1. Pre-Change Checks (*Preflight*)

A good preflight is specific enough for the executor to read back in 30–60 seconds:

| Check | Question to confirm |
| --- | --- |
| **Target** | Exact production account, cluster, region, namespace, service, resource, version? |
| **Change scope** | What is changing? Which components must absolutely remain untouched? |
| **Concurrent changes** | Is anyone else modifying the same system or rolling out? Is a process freeze or lock active? |
| **Compatibility** | Is the older version compatible with current schemas, protocols, messages, and newly written data? |
| **Authority** | Does the operator hold access? Are approver, ticket, and emergency change record in place? |
| **Risk/abort** | What are the risks and abort thresholds? What happens if interrupted mid-flight? |
| **Fallback** | Do we have the previous config, rollback path, and required data recovery capability? |
| **Evidence** | Which dashboard, alert, or synthetic check proves the outcome? Who is watching? |

If preflight is unclear for an operation capable of causing data loss, system-wide routing shifts, or cutting data feeds, **claiming "it is an emergency" is never a valid reason to skip risk evaluation**. The TL must engage specialists and authorized approvers to decide on a safe action.

### 5.2. Executing Changes in Small Batches

Where the system supports it, choose the smallest change increment capable of producing a verification signal. For example, restore config on one instance group before updating the whole cluster, or shift a fraction of traffic before shifting an entire region. Batching may not fit every incident: consistency-sensitive failovers or data incidents may require dedicated atomic procedures. The TL owns the technical design; the Operator follows the agreed scope.

To avoid two people modifying the same object:

- Assign **one primary operator per resource being changed**; other operators may assist by observing or preparing.
- Announce clearly when each step starts, finishes, and fails.
- Never expand to other resources solely because they show similar errors.
- Never "try a second command" if the first may still be processing asynchronously; check actual state first.
- Never retry an operation without knowing whether it is **idempotent** (safe to repeat without side effects).

### 5.3. Abort / Revert Criteria

Stop conditions should be defined **before execution**, for example:

- Errors or latency rise past agreed thresholds after each step.
- Data write errors, duplicate transactions, replication lag, or inconsistency signals appear.
- Results differ sharply from expectations, the action hits the wrong region, or permissions/approvals become invalid.
- Tooling errors mid-flight, final state is indeterminate, or observability is lost.

At that point, the executor must **halt further rollout**, notify TL/IC, and execute the authorized stop/revert procedure. In scenarios where reverting is itself dangerous, escalate to pick a safe direction; "roll back immediately on error" is not a universal rule.

## 6. Extra Caution with Data Changes, Failover, and Security

Not all response operations carry equal risk. The TL and executor must recognize cases requiring special controls:

**Databases and migrations.** Rolling back an application does not automatically roll back a schema; data structures written by the new version may be unreadable by the old version. Deleting data, editing production tables directly, or replaying events can create business discrepancies. Engage the DBA/data owner, verify backups or tested recovery plans, and obtain corresponding approvals. Recovering quickly never automatically authorizes accepting data loss.

**Failover and traffic shifting.** Know which data source is authoritative, replication lag, RPO/RTO, read/write routing, and split-brain risks. Switching to a backup region without guaranteeing consistency can worsen the outage. These terms and thresholds must have values established by the team.

**Queues and retries.** As a service recovers, accumulated backlog can trigger secondary overload. Reprocessing messages requires accounting for at-least-once delivery, deduplication, idempotency keys, and duplicate transaction risks.

**Security and access permissions.** If signs of intrusion or data leakage appear, the TL must coordinate with Security Incident Response. Operators use audited emergency access mechanisms if granted; never share accounts, disable audit logs, or paste secrets into chat channels. Never delete investigative evidence without evaluation by the appropriate lead.

**Vendor communication.** An outage in an external system may require vendor escalation. The TL confirms technical facts and dependency bounds; the IC coordinates priorities, contacts, and stakeholder updates. Never promise recovery times based on guesses.

## 7. Collaborating and Updating in the Command Channel

The TL should update the IC on the agreed cadence, briefly yet thoroughly enough to support decisions. A useful template:

~~~text
IMPACT: 18% of checkout returning 5xx in region-a; other regions stable.
OBSERVATION: Errors began alongside release r42; traces show DB timeouts.
HYPOTHESIS: New connection pool config may be causing connection storm; unverified.
OPTION: Roll back r42 -> r41 in region-a; signal expected after rollout.
RISK: Need to confirm r41 schema/data compatibility.
AUTHORITY/APPROVAL: Change approver [role] must confirm before execution.
OWNERS: TL verifies compatibility; Operator executes and reports rollout;
        metrics watcher checks 5xx/p95 and live transactions.
CHECKPOINT: 14:25.
ASK FOR IC: Confirm rollback priority and coordinate approver.
~~~

Roles respond using **closed-loop communication**: the issuer states scope and objective; the recipient **repeats it back** (readback); the issuer **confirms**; and the executor later reports actual results. This method reduces confusion when many people speak at once.

### Sample Dialogue

~~~text
IC: Prioritize reducing payment errors. TL, what is the lowest-risk option right now?
TL: Data shows high errors in region-a after release r42. I propose rolling back
    only region-a, first confirming schema compatibility and approval.
IC: Agreed on prioritizing evaluation of that option. Who is the executor?
Operator: I have deployment permissions for region-a. I will verify current revision,
          approval, and runbook; will act only after TL confirms preflight.
TL: Correct, do not touch region-b. Metrics to watch are 5xx, p95,
    completed orders, and transaction discrepancies.
Operator: Understood, I will announce start time and outcomes after each step.
IC: Communications, update current impact level without stating root cause.
~~~

If the operator discovers an incorrect scope or unfeasible plan, they must **state the blocker explicitly**, never silently run an alternative command. The TL is responsible for adjusting the plan and notifying the IC if it alters priorities or recovery time.

## 8. Illustrative Scenario: Controlled Rollback for the Checkout API

*Hypothetical scenario for role practice; metrics, personnel, timestamps, and criteria are illustrative only and do not replace real thresholds.*

### Context

At **14:06**, the HTTP 5xx rate at the region A checkout endpoint jumps from **0.3% to 18%**; p95 latency rises from **450 ms to 4.2 seconds**. Release `r42`, containing connection pool changes, was deployed at 14:03. Region B and read APIs show no similar errors. The payment system requires preventing duplicate transactions.

The IC has declared the incident, set up the response channel, chosen the objective *restore region A checkout capability*, and assigned TL, Operator, metrics watcher, and Communications/Scribe.

| Time | TL decisions/assessments | Operator actions/records | Significance |
| --- | --- | --- | --- |
| **14:09** | Pulls dashboards by version, region, timeout traces; assigns one track to inspect DB dependencies. | Read-only checks only: revision, replica count, rollout status, recent changes. | Separates facts from hypotheses. |
| **14:12** | Proposes rolling back only region A to r41; requests verifying schema and transaction compatibility. | Checks runbook, permissions, namespace, target version, observability, and stop plan. | Establishes scope and safety conditions. |
| **14:15** | Summarizes risks for IC, clarifies unknowns; approver approves per process. | Reads back plan, waits for recorded approval; records metric baseline. | Separates technical judgment, approval authority, execution. |
| **14:17** | Confirms start conditions, assigns monitoring of 5xx/p95 and success rate. | Executes rollback strictly in region A, logs time, change ticket, rollout status. | Single change owner, timeline maintained. |
| **14:23** | Compares before/after: 5xx down to 0.8%, p95 600 ms; requests live transaction check. | Reports rollout complete, provides log/metric links, does not self-declare resolved. | Command success differs from service recovery. |
| **14:30** | Receives passing test transaction results and no duplicates within checked scope; recommends continued monitoring. | Maintains stable state, helps check backlog/queues and region B. | Must watch for side effects. |
| **14:42** | Confirms recovery signals stable per agreed criteria; informs IC incident can transition to resolved when conditions met. | Saves change evidence, current version, remaining issues, and handoff. | IC closes incident based on combined evidence. |

After recovery, the team **still must not definitively conclude** the connection pool was the root cause solely because the rollback helped. The postmortem must inspect the r42 diff, DB saturation, retry behavior, traces, and controlled testing.

### If the Option Does Not Work

Suppose at 14:23 the error rate **is still 18%** or worse:

1. The Operator reports the exact result, confirms region/version, and halts rollout to any other region.
2. The TL verifies whether the rollback actually moved all target instances to r41 and whether delayed effects exist due to connection draining/caching.
3. The TL re-evaluates hypotheses, pivoting priority tracks to DB, payment provider, or anomalous traffic; avoids repeating the same action without basis.
4. The IC coordinates new owners and deadlines and updates stakeholders on cadence; further actions require new scope and approval if the plan changes significantly.

A failed change still yields useful information if executed within bounds and thoroughly observed. It is not a reason to blame the operator.

## 9. Scenario Matrix and Responsibility Decisions

The cases below help distinguish who should do what. They are reference guidelines; formal organizational policy takes precedence.

| Scenario | TL | Operator | IC / approver |
| --- | --- | --- | --- |
| Alerts rise with unclear scope | Identifies signals to investigate, metrics, and reliability. | Gathers read-only data, confirms current state. | IC classifies impact and summons required people. |
| Two competing hypotheses | Splits tracks, defines tests that discriminate hypotheses. | Collects requested evidence, avoids uncoordinated changes. | IC decides cadence, priorities, and escalations. |
| Rollback proposed | Verifies compatibility, expected impact, success criteria. | Preflight, readback, executes on exact target, monitors. | IC coordinates priority; approver authorizes if needed. |
| Operator spots wrong production target | Re-evaluates change direction and scope. | **Stops before running**, reports discrepancy. | IC updates plan if timeline is impacted. |
| Metrics worsen after change | Analyzes, recommends halt/revert/pivot. | Halts expansion, executes approved fallback if safe. | IC makes coordination decisions, escalates if needed. |
| Direct production data fix needed | Engages DBA/data owner; assesses data loss, recoverability. | Does not run unapproved scripts; logs accuracy and audit trail. | Risk-acceptance/approval authority decides; IC coordinates. |
| Service appears recovered | Confirms via technical and business checks, reviews residual impact. | Provides final state, evidence, and cleanup items. | IC confirms response status and communications. |

## 10. Shift Handoff and Preserving Technical Context

When the TL or Operator changes shifts, **the handoff must explicitly cover in-flight operation states**, preventing the incoming responder from "re-running just to be sure" on an action whose completion status is unknown.

**TL handoff:** verified symptoms, impact, hypotheses and supporting/refuting evidence, investigation tracks, priority objectives, pending decisions, residual risks, recovery metrics/criteria, and next update time.

**Operator handoff:** environment/target, prior and current revisions/configs, issued commands, asynchronous progress, results, approvals, locks/change freezes, available fallback, unresolved issues, and active observers.

Short channel template:

~~~text
INCIDENT: [ID] | Current SEV: [...] | IC: [...]
Outgoing TL -> Incoming TL: [...]
Outgoing Operator -> Incoming Operator: [...]
CURRENT IMPACT: [...]
VERIFIED / HYPOTHESES: [...]
EXECUTED CHANGES: [target, version, time, ticket, result]
IN-FLIGHT OPERATIONS: [who controls, status, waiting on what]
VALID APPROVALS: [...]
GUARDRAILS / RISKS / FALLBACK: [...]
VERIFICATION METRICS / NEXT CHECKPOINT: [...]
LINKS TO DASHBOARDS, LOGS, AND TIMELINE: [...]
CONFIRMATION: "I assume the TL/Operator role as of [time]".
~~~

The IC must clearly know who accepted the role, who still holds active operations, and when coordination loops resume. Never hand off production execution authority by sending tokens or sharing accounts.

## 11. Post-Incident: Technical Data for a Blameless Postmortem

Once service stabilizes, the TL and Operator provide evidence so the team finds **systemic conditions** leading to the incident and prevention opportunities—not individuals to blame:

- **Timestamped timeline:** detection time, hypotheses, changes, approvals, impact, metric shifts, and recovery confirmation time.
- **Evidence:** dashboards, scrubbed traces/logs, revisions, config diffs, related events, and test transaction results.
- **Decisions under uncertainty:** why rollback/flag/failover was chosen; what data existed, what was missing; what forced pivots.
- **Response friction:** missing permissions, outdated runbooks, deployments lacking safe rollback, blind dashboards, missing transaction tests, unstaffed dependencies.
- **Verifiable improvement actions:** adding guardrails, canaries, circuit breakers, auto-detection, target-verification scripts, emergency approval paths, game days/drills, and runbook updates.

For instance, replace "Operator rolled back slowly" with "What confirmations does the emergency process require and why did they take 10 minutes; can we pre-stage preflight checks and automate target validation?" This framing creates the foundation for system improvement and faster future recovery.

## 12. Common Operational Mistakes

| Common mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| TL debugs every component while coordinating every executor | Misses disagreements, increases bottlenecks, lacks synthesized evidence. | Split investigation tracks with owners and checkpoints; TL focuses on synthesis. |
| Operator runs a command from a vague "roll back now" | Unclear target, version, approval, guardrails, and fallback plan. | Read back a concrete change plan before execution. |
| Multiple people edit the same resource concurrently | Noisy observability signals, conflicting changes, hard to revert. | One operator controls each resource; announce actions in channel. |
| Declaring root cause immediately upon spotting a recent release | Anchoring bias; overlooks dependencies or concurrent failures. | Record hypotheses and disproving evidence explicitly; update when wrong. |
| Scaling replicas when the bottleneck is the DB | Increases connection load, worsening dependency strain. | Check saturation and dependency limits before scaling. |
| Rolling back with incompatible schema | Older version cannot read/write new data properly. | TL/DBA confirm compatibility and recovery path prior to action. |
| Re-running commands without knowing idempotency | Creates duplicate orders/transactions or config drift. | Confirm actual state and idempotency before retrying. |
| Concluding "done" from exit code 0 | Misses user impact, queues, and background errors. | Verify metrics and business flows across an observation window. |
| Missing timeline and approvals | Cannot reconstruct history; hard to learn from the incident. | Record incident ID, owner, change, approver, timestamp, evidence. |
| Pressing on after spotting wrong cluster or lost permissions | Expands blast radius and violates control boundaries. | Halt action, report blocker clearly, and escalate. |

## 13. Practical Checklists

### For the Technical Lead

- [ ] I have separated **observations**, **hypotheses**, and **verified conclusions**.
- [ ] I know user impact, system scope, and immediate recovery objective.
- [ ] Every investigation track or option has an owner and checkpoint time.
- [ ] I have compared benefits, blast radius, reversibility, data consistency, and security risks.
- [ ] The change plan includes target, version, preconditions, guardrails, fallback, and success signals.
- [ ] I have identified required approvals and supported the IC in escalating if out of bounds.
- [ ] The executor read back the exact plan and has independent observability sources.
- [ ] I evaluated outcomes via metrics and business testing, including side effects.
- [ ] I provided the IC with recommendations stating confidence level and update timestamp.
- [ ] I saved evidence and handed off unresolved work.

### For the Change Executor / Operator

- [ ] I know the exact incident ID, environment, account, region, namespace, resource, version.
- [ ] I checked required permissions and approvals without sharing credentials.
- [ ] I reviewed the runbook, compatibility conditions, execution order, and rollback/abort plan.
- [ ] I announced and read back the scope before running.
- [ ] I know who else is operating on the system to avoid overlapping changes.
- [ ] I recorded prior state, start time, step outcomes, and change link.
- [ ] I watch metrics/health and stop if guardrails are violated.
- [ ] I do not unilaterally expand scope or repeat commands with unknown side effects.
- [ ] I reported actual results, anomalies, and residual risks to TL/IC.
- [ ] I prepared full state and evidence for handoff.

## 14. Drill Self-Check Exercises

**Exercise A — Who decides?** Checkout fails after a release; the IC demands fast recovery, the TL thinks rollback is needed, and the operator discovers the old release is incompatible with an applied migration. Should the operator roll back immediately?

*Suggested answer:* No. The operator reports the blocker and halts; the TL and data owner evaluate risks and alternative options, while the IC coordinates priorities and approvers. Urgency does not eliminate data-safety requirements.

**Exercise B — Errors stopped, yet not recovered?** Rollback succeeds, 5xx drops to 0.2%, but the order processing queue keeps growing. What should the TL report?

*Suggested answer:* The service shows signs of improvement, but business recovery evidence is not yet sufficient. Check queue lag, unprocessed orders, success rate, duplicates, and stability duration; inform the IC to keep an appropriate status until criteria are met.

**Exercise C — Two operators acting at once.** One person is executing a failover while another plans to restart connections to "speed things up." What should be done?

*Suggested answer:* Clarify the single owner, halt the second operation until failover status and consistency risks are known. The TL coordinates technical steps; the IC updates priorities and escalations.

After a drill, the team should record readback duration, approval confirmation, wrong-target catches, telemetry lag, and handoff readiness; use these findings to update runbooks and safety tooling.

## Key Takeaways

**The TL turns data and hypotheses into a verifiable technical plan. The Change Executor turns an authorized plan into an accurate, bounded, and evidenced operation. The IC maintains coordination cadence and decides response priorities.** Separating these three responsibilities helps the team recover faster within controlled bounds, lowers emergency change risks, and leaves a reliable timeline for a blameless postmortem.

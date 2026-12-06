# Preventing Secondary Incidents from Hasty Actions or Uncoordinated Changes

02:46 UTC. A major incident is driving up checkout error rates. Engineers spot signs of overload on a database node. While the Incident Commander (IC) requests an impact assessment, two engineers in separate workstreams both try to "free up resources": one lowers consumer replicas to reduce writes; the other raises worker concurrency to drain the backlog. One change ships without alerting the other stream. Queues start redelivering messages, database load surges, and several transactions process twice. Before the initial incident is contained, a secondary transaction-integrity incident erupts.

Pressure during major incidents pushes everyone to act fast. Yet a change that looks reasonable in isolation can destabilize the system when combined with another change. Rollback can corrupt or lose data if schemas shifted. Failover can dump traffic onto an under-provisioned region. Purging queues to clear backlogs can wipe valid messages. Boosting concurrency can overload the database further. One uncoordinated move can turn a narrow glitch into a sweeping outage or create data, security, and financial harm.

**Preventing secondary incidents is core to Incident Management.** The goal is not paralyzing action during emergencies. It is ensuring every change has a clear objective, authorized approval, bounded scope, named executor and verifier, stop conditions, recovery plans, and verification evidence. Whenever risk outweighs benefit or outcomes cannot be observed, teams must know how to pause and reassess.

This lesson belongs to the **Major Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command through investigation, mitigation, and recovery verification; it also develops emergency communications, blameless postmortems, runbook improvement, and drills. This lesson focuses on controlling changes under intense pressure so remediation never spawns fresh incidents.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify secondary incidents and distinguish them from inherent impact of the initial incident.
2. Recognize factors raising hasty-action risk: fatigue, lost context, blurred authority, parallel changes, and recovery pressure.
3. Establish major-incident change control covering freezes, emergency exceptions, and authorities.
4. Assess objective, blast radius, dependencies, reversibility, data/security risk, and observability before changing production.
5. Assign IC, change approver, implementer, reviewer, and verifier cleanly.
6. Apply two-person checks and read-backs for high-impact or hard-to-reverse operations.
7. Break changes into small increments, bound scope, and observe outcomes before expanding.
8. Define stop conditions, rollback/forward-fix paths, and escalation routes.
9. Coordinate workstreams to prevent colliding edits on shared components or dependencies.
10. Verify both service recovery and data integrity prior to declaring recovery.
11. Log decisions, changes, evidence, and approvers in the incident timeline.
12. Learn blamelessly and convert findings into guardrails, runbooks, and drills.

## 2. What Is a Secondary Incident?

### 2.1. Operational Definition

A secondary incident is an event creating new impact or materially worsening an active incident, typically tied to response actions, mid-incident changes, inter-workstream collisions, or unexpected dependency interactions.

Examples:
- Changing concurrency overloads a database and drags down unrelated services.
- Rolling back an app after schema changes breaks queries or writes incompatible rows.
- Shifting traffic to a backup region overloads that region.
- Purging queues to clear backlogs drops valid work.
- Repeating failovers triggers split-brain or duplicate processing.
- Disabling security controls for speed opens unauthorized access.
- Running repair/migration scripts concurrently across nodes causes locks or corruption.
- Editing DNS/firewalls/routes uncoordinated breaks management access paths.

### 2.2. Separating Initial Impact from Secondary Incidents

| Scenario | Classification to Consider | Verification Question |
| --- | --- | --- |
| Checkout fails due to dropped provider link | Impact of initial incident | Did errors start prior to any response change? |
| Checkout fails in second region post-shift | Possible expansion or secondary incident | Did traffic shift push load past capacity? |
| DB load spikes after raising consumer concurrency | Sign of secondary incident | Does load spike correlate tightly with the change event? |
| Pending transactions awaiting reconciliation | Possible residual debt from initial incident | Does evidence show a new action altered transaction states? |
| Duplicate transactions appear post-replay | Possible secondary incident | Did replay use idempotency keys and dedupe guards? |
| Auth failures post-emergency credential rotation | Possible impact of response change | Did every consumer load the new secret/version? |

Never declare causality solely from two events happening close together. Log timestamps, evidence, change IDs, scopes, and hypotheses; the IC coordinates impact reassessment and opens matching workstreams. If immediate safety, data, or security risk appears, apply authorized containment while investigating cause.

### 2.3. Signals Requiring Immediate Reassessment

- A new metric or symptom appears right after a change.
- Blast radius expands to other services, regions, tenants, or data classes.
- Error rates, latency, saturation, or queue age breach thresholds.
- Duplicate, missing, out-of-order, or inconsistent data appears.
- Health checks look green while user journeys or business outcomes worsen.
- A workstream cannot explain which change just took effect.
- A change lacks an owner, approval, or record.
- Rollback/mitigation fails acceptance criteria.
- Observability drops or telemetry turns unreliable.
- Operators are unsure whether a script ran once or multiple times.

## 3. Why Hasty Actions Compound Risk

### 3.1. Time Pressure and Action Bias

As outages drag on, teams feel compelled to do something immediately visible, even without understanding dependencies. "Doing something" creates an illusion of progress without necessarily cutting impact. Un-hypothesized changes lacking evaluation criteria make it impossible to tell improvement from noise.

### 3.2. Lost Context and Fragmented Command

- Late shift joiners miss running changes.
- Split bridges/channels leave teams seeing divergent realities.
- The IC cannot foresee how one edit affects another workstream.
- An engineer acts on verbal chat requests without checking authority.
- Scribe misses change events, leaving timelines out of sync with live systems.

### 3.3. Parallel Changes and Hidden Dependencies

Two individually safe edits can collide catastrophically: raising worker concurrency during a DB failover; rolling back an app mid-migration; rotating credentials before consumers reload; flipping routes while a vendor shifts traffic.

### 3.4. Fatigue and Cognitive Load

Sleep deprivation, long shifts, alert floods, and stakeholder pressure blunt error detection. Responders misread environments, skip flags, double-run commands, or drop checks. Treat fatigue as a systemic risk: enforce buddy checks, shift caps, clean handovers, and backup staffing per policy.

### 3.5. Blurred Authorities and Boundaries

Technical shell access does not equal authority to approve every change. Production execution rights, change approval rights, business risk acceptance, and security containment belong to distinct scopes. Blurring them leads either to unauthorized risky moves or paralyzed waits where everyone assumes someone else decides.

## 4. Major-Incident Change Control Principles

1. **Stabilize before optimize:** curb impact and keep observability intact; avoid sweeping tuning under unknown causes.
2. **One command, explicit authority:** IC coordinates, domain owners approve within delegation, implementers execute, verifiers confirm.
3. **One change, one owner:** every change carries one end-to-end accountable owner and traceable record.
4. **Smallest effective change:** pick the narrowest scope that cuts harm; avoid flipping many knobs at once.
5. **Reversible where possible:** prefer changes with tested revert paths; raise review rigor for irreversible moves.
6. **Read before write:** verify live state, dependencies, and evidence prior to mutating anything.
7. **Observe before expand:** verify outcomes on a small slice before scaling up.
8. **Stop on unexpected behavior:** if outcomes diverge or observability drops, halt expansion and alert the IC.
9. **Protect data and security:** never trade integrity, confidentiality, or access controls for a green health graph.
10. **Record as you act:** log approvals, change/command refs, timestamps, owners, results, next steps.
11. **Coordinate shared dependencies:** edits on shared components require visibility and agreed sequencing across affected streams.
12. **Recovery needs evidence:** never mistake command completion for verified service restoration.

## 5. Incident Command and Change Approval Authority

### 5.1. Separating Roles Cleanly

| Role | Responsibility | Does Not Automatically Hold |
| --- | --- | --- |
| Incident Commander | Prioritize objectives, coordinate streams, resolve conflicts, escalate, set cadence | Blanket approval for all tech edits or business risk |
| Change/Domain Approver | Approve changes within service, platform, data, security, or business authority | Execute changes unless assigned |
| Implementer | Execute approved plan accurately and report status | Unilaterally widen scope or alter approach |
| Peer Reviewer / Second Checker | Read back target, plan, risks, stop/rollback and validate pre-flight | Approve on an authority's behalf unless policy permits |
| Verifier | Validate acceptance criteria and post-change evidence | Declare out-of-scope business recovery |
| Scribe / Change Coordinator | Record decisions, change IDs, timestamps, states, handovers | Pick options on approvers' behalf |
| Security/Privacy/Business Owner | Decide domain matters within policy/delegation | Bypass peer authorities on overlapping risks |

One person may combine roles in small outages, provided they clarify **which authority they act under**. High-impact ops merit independent verification where staffing allows and policy requires.

### 5.2. Emergency Changes Still Require Controls

Major-incident emergency policies streamline approvals without discarding core safeguards:
- Authorized approver or designated emergency delegate signs off.
- Objective, scope, and risks stated explicitly.
- Implementer and verifier assigned.
- Stop conditions and recovery plans defined.
- Impacted stakeholders notified.
- Change logged immediately even when primary ticketing is down.
- Post-incident records reconciled and audited per policy.

Where policy delegates narrow emergency steps to the IC, document those exact bounds. Never infer rights from rank or crisis adrenaline.

### 5.3. Illustrative RACI

| Activity | IC | Domain Approver | Implementer | Second Checker | Scribe |
| --- | --- | --- | --- | --- | --- |
| Set incident objective & priorities | A/R | C | I | I | R records |
| Propose change | C | A on decision | R/C | C | I |
| Assess risk & blast radius | C | A | R | R checks | I |
| Approve change | I/C | A/R | I | C | R records |
| Execute change | I/C | A per authority | R | C/observes | I |
| Stop or roll back on trigger | A coordinates | A per change authority | R executes | C | R records |
| Verify outcomes | A on incident state | A per domain | R supplies evidence | R/C verifier | R records |

RACI is illustrative only. Your organization's policies and delegations govern real A/R rights per change type.

## 6. Freezes, Guardrails, and Emergency Exceptions

### 6.1. Purpose of a Change Freeze

Upon declaration, the IC can invoke a policy freeze to cut system churn:
- Pause unrelated releases, deploys, migrations, config edits, and maintenance.
- Restrict edits on components/dependencies under investigation.
- Require logging every emergency change in the change register.
- Clarify who grants exceptions and notification channels.
- Set freeze review times and lift criteria.

Freezes calm the baseline so symptoms correlate cleanly with actions and collisions drop. Freezes never justify stalling authorized safety, data, or security containment.

### 6.2. Classifying Change Requests

| Type | Examples | Handling During Incident |
| --- | --- | --- |
| Unrelated, non-urgent | Feature releases, refactors, routine maintenance | Hold per freeze |
| Read-only investigation | Gathering metrics/logs, config inspection, approved read queries | Permitted per access/data policy; log evidence |
| Essential mitigation | Traffic throttle, feature disable, scaling within guardrails | Emergency change review & rightful approval |
| Data-affecting/destructive | Queue purge, replay, repair, migration, delete/overwrite | Elevated controls, Data/Domain Owner sign-off, backup/restore plan |
| Security containment | Credential revoke, endpoint isolation, blocking malicious paths | Security Incident authority & emergency workflow |
| Recovery/rollback | Revert release, failover, restore | Compatibility, state/data checks, recovery gates |
| Blast-radius-expanding edits | Global configs, broad firewalls, region-wide routing | Scope analysis, staged execution, explicit approval |

### 6.3. Criteria for Freeze Exceptions

Before granting an exception during freeze, verify:
1. Does the change directly serve the incident objective?
2. What happens if we defer it for this window?
3. Is there a lower-risk or read-only step first?
4. Which rightful authority approves?
5. Exact components, regions, tenants, cohorts, and window?
6. Are other changes active on the same dependency?
7. Who owns stop conditions, rollback/forward-fix, and verification?
8. Have affected workstreams ACKed?

If scope is unknown or outcomes cannot be measured, gather evidence before mutating—unless emergency protective policy requires immediate action.

## 7. Pre-Change Risk Assessment

### 7.1. Mandatory Change Brief

A concise brief covers:
- Incident ID and Change ID.
- Objective tied to incident objective.
- Verified facts and relevant hypotheses.
- Target / environment / component.
- Scope: service, region, tenant, cohort, traffic %, or data range.
- Proposed action and expected behavior.
- Dependencies and affected workstreams.
- Customer/business/security/data impact.
- Reversibility, rollback/forward-fix, recovery point.
- Pre-checks, post-checks, stop conditions.
- Approver, implementer, checker, verifier.
- Start window, expected duration, next checkpoint.
- Notification audiences and source of truth.

### 7.2. Risk Dimensions

| Risk Dimension | Check Questions |
| --- | --- |
| Customer impact | Could it raise errors, latency, lockouts, or corrupt transactions? |
| Blast radius | Single node, cohort, tenant, region, or whole system? |
| Dependencies | Which upstream/downstream components feel ripple effects? |
| Data integrity | Could data drop, duplicate, reorder, overwrite, or desync? |
| Security/privacy | Does it open access, drop controls, leak secrets/PII, or alter audits? |
| Capacity | Does target hold CPU, memory, connections, storage, quotas, network? |
| Compatibility | Are versions, schemas, protocols, and clients compatible? |
| Concurrency | Are other edits touching the same resource? |
| Reversibility | Is rollback safe given current live state? |
| Observability | Do metrics/logs/traces/synthetics show clear results? |
| Execution risk | Were target, command, flags, account, and env double-checked? |
| Human factors | Does executor have context, adequate rest, and buddy check? |

### 7.3. Writing Crisp Risk Statements

Avoid vague "low risk" labels. Structure risk statements as:

> If we apply [change] on [scope], [failure mode] could occur due to [dependency/assumption], causing [impact]. We will detect it via [signal/evidence], stop when [threshold/condition], and recover via [plan/owner] if [trigger].

Example:
> If we increase consumer concurrency on the payment queue, DB write load may exceed capacity while replication lags, causing transaction timeouts or duplicate processing. Monitor DB saturation, queue age, and duplicate/reconciliation signals; halt expansion if any guardrail degrades; Payments Domain Owner approves each increment.

### 7.4. Risk Matrices Never Replace Judgment

Impact × likelihood tables help prioritize review, yet composite scores must never obscure severe data-integrity, security, or irreversible hazards. Low-likelihood events with unrecoverable outcomes still demand strict guardrails.

## 8. Executing Changes Incrementally Under Control

~~~mermaid
flowchart TD
    A["Incident objective and verified facts"] --> B["Propose change + Change ID"]
    B --> C["Assess scope, dependencies, and risk"]
    C --> D{"Rightful authority approved?"}
    D -- "No" --> E["Hold / escalate / pick safe alternative"]
    E --> B
    D -- "Yes" --> F["Pre-check + second-person read-back"]
    F --> G["Execute narrowest scope"]
    G --> H["Observe metrics, user paths, and data"]
    H --> I{"Acceptance criteria met and zero guardrail breaches?"}
    I -- "No" --> J["Halt expansion, contain, roll back/forward-fix per plan"]
    J --> K["Reassess impact and log decision"]
    I -- "Yes" --> L{"Need to expand?"}
    L -- "Yes" --> C
    L -- "No" --> M["Verifier confirms, update incident record"]
~~~

### 8.1. Execution Sequence

1. **Prepare:** read change brief, confirm target and permissions; verify zero conflicting edits.
2. **Pre-check:** capture baselines, health, capacity, data state, active configs/versions.
3. **Read-back:** implementer reads target resource, env, command, scope, and stop rules; second checker verifies.
4. **Announce:** alert affected streams, IC, and Scribe of start time.
5. **Execute small:** apply smallest approved scope.
6. **Observe:** watch technical signals, user journeys, business outcomes, and data integrity across the observation window.
7. **Decide:** hold, expand, tune, stop, or roll back per criteria.
8. **Record:** log actual action, timestamps, outcomes, deviations, owner, and evidence.
9. **Verify:** verifier confirms acceptance criteria.
10. **Handover:** update downstream streams and owners.

### 8.2. Avoid Changing Multiple Variables Simultaneously

Changing routing, concurrency, and timeouts together obscures attribution. Change one lever, observe, and record where feasible. When urgent containment demands bundled moves, log explicit dependencies, sequence, rationale, and joint stop criteria.

### 8.3. Expanding Scope

Expand only when:
- Current slice passes acceptance criteria.
- Zero guardrail breaches or fresh symptoms appear.
- Capacity and dependencies retain headroom.
- Data integrity checks out appropriately.
- IC/domain approver clears next step if policy requires.
- Affected workstreams are notified.

Never rely solely on "no alerts fired"—alerts lag, miss coverage, or ignore user journeys.

## 9. Guardrails by Operation Category

### 9.1. App Deployments and Rollbacks

Before deploying/rolling back:
- Verify current vs. target version.
- Check schema/config/protocol compatibility.
- Verify rollout strategy, replica readiness, capacity.
- Check state or background job side effects.
- Set health checks and user-path validation.
- Set stop rules for rising errors/latency/saturation.
- Never blindly roll back an app if a DB migration already altered the schema incompatibly.

### 9.2. Databases and Data Repair

High-scrutiny controls:
- Prefer read-only diagnostics prior to writes/repairs.
- Verify exact database, cluster, schema, table, tenant, and data range.
- Confirm backups, snapshots, restore points, and real recoverability per policy.
- Inspect locks, replication lag, active transactions, and writers.
- Never repeat repair/replay/delete scripts without confirmed idempotency.
- Require Data/Database Owner approval for data-mutating tasks.
- Use dry-runs or samples where tooling and policy allow.
- Reconcile post-op; green service health never proves clean data.

### 9.3. Queues, Events, and Background Processing

- Check queue depth, oldest age, consumer lag, retry rate, DLQ count.
- Verify message semantics, ordering, idempotency, deduplication.
- Never purge messages merely to shrink backlog graphs.
- Never replay entire queues without assessing external side effects.
- Raise concurrency incrementally while watching downstream saturation.
- Define clean consumer stop, pause/resume, and reconciliation.
- Record partition/offset/range refs to avoid duplicate replays.

### 9.4. Traffic Shifts, Failovers, and Routing

- Verify destination region/cluster capacity.
- Check dependencies, DNS/TTL, connection draining, session affinity, data replication.
- Start with small cohorts/percentages where supported.
- Track errors, latency, saturation, retry amplification, user journeys.
- Avoid flip-flopping failback before primary stabilizes.
- Document hold-failover vs. failback criteria.
- Plan contingencies if both primary and secondary degrade.

### 9.5. IAM, Secrets, and Security Controls

- Verify exact principal, resource, environment, and scope.
- Never share credentials, MFA codes, tokens, or secrets in incident channels.
- Never disable broad security controls to patch app bugs.
- Pair rotations/revocations with consumer inventory updates and verification.
- Security authority governs containment scope and validation.
- Preserve audits/evidence; never wipe logs or shorten retention to clear noise.

### 9.6. Capacity and Autoscaling

- Verify quotas, rate limits, connection pools, storage, dependency headroom.
- Scaling one tier often shifts bottlenecks downstream.
- Check cost limits and scale-down behavior.
- Never boost request rates, worker counts, and retry caps simultaneously unmonitored.
- Set hard ceilings and stop triggers; watch downstream saturation.

## 10. Coordinating Concurrent Changes Across Workstreams

### 10.1. Shared Change Register

Track every mid-incident edit centrally:

| Change ID | Component / Scope | Objective | Owner | Approver | Status | Conflict / Dependency |
| --- | --- | --- | --- | --- | --- | --- |
| CH-01 | Checkout app, cohort A | Roll back release | Service Owner | Change Approver | APPROVED | Depends on schema version |
| CH-02 | Payment queue | Cut consumer concurrency | Queue Lead | Payments Owner | IN_PROGRESS | Do not scale workers simultaneously |
| CH-03 | Database cluster | Check replication | DB Lead | DB Owner | READ_ONLY | Monitor alongside CH-02 |
| CH-04 | Edge routing | Shift 10% traffic | Network Lead | IC/domain authority | PROPOSED | Awaiting capacity check |

Illustrative only—use your incident's live change register.

### 10.2. Partitioning Ownership

- Assign one change coordinator per component at any moment.
- Other streams submit change asks via that coordinator.
- Shared-dependency edits pass cross-team impact review.
- On conflicting asks, IC/technical coordinator sequences while domain owners confirm.
- Use tooling/policy locks or maintenance gates—never improvise manual locks that break operations.
- At shift handoff, incoming owners ACK running changes and resource states.

### 10.3. Dependency Maps and Sequencing

Examples:
- Check schema compatibility before app rollback.
- Confirm DB headroom before raising consumer concurrency.
- Confirm target region capacity before shifting traffic.
- Inventory secret consumers before revoking/rotating credentials.
- Confirm message idempotency before replaying queues.

Never impose one rigid sequence globally; base order on live dependency graphs and failure modes.

### 10.4. Resolving Contradictory Stream Proposals

1. Hold unstarted changes on the shared component.
2. Each lead states objective, evidence, expected outcome, and risks.
3. Technical coordinator clarifies dependencies and sequencing.
4. Domain approvers lock within authority; IC sets overall priority/impact.
5. Scribe logs ruling and notifies affected streams.
6. Resume only once owners and bounds are crisp.

## 11. Two-Person Control and Read-Backs

### 11.1. When Is a Second Checker Required?

Apply per policy and risk, especially for:
- Wide-blast-radius production operations.
- DB mutations, data repairs, queue purges/replays.
- Failovers, traffic shifts, network/security controls.
- Credential/permission changes.
- Hard-to-reverse or data-loss-risking commands.
- Fatigued operators, fresh handovers, or thin context.
- Multi-workstream changes.

### 11.2. Read-Back Elements

Implementer reads aloud or writes explicitly:
- Incident ID and Change ID.
- Environment / account / cluster / region.
- Target resource / object / tenant / cohort.
- Exact action and parameters.
- Expected outcome.
- Stop conditions.
- Rollback / forward-fix path.
- Approver and timestamp.
- Observer and reporting channel.

Second checker verifies each item against an independent source rather than rubber-stamping "looks good." For high-risk tasks, the checker holds authority to abort if target or scope mismatches.

### 11.3. Limits of Two-Person Control

Two exhausted people trusting the same bad metric or misreading the same target can still err together. Effective second checks stay genuinely independent on targets, evidence, authority, and expected behavior. Automated validation and policy guardrails cut human slips yet never replace command and approval accountability.

## 12. Stop Conditions, Rollback, and Forward-Fix

### 12.1. Pre-Defined Stop Conditions

Examples:
- Error rates or latency breach agreed thresholds.
- Saturation, replication lag, or queue age climb past bounds.
- Customer impact spreads to another cohort/region.
- Duplicate, missing, or inconsistent data appears.
- Security controls or audit visibility degrade.
- Outcomes miss expectations past the observation window.
- Observability drops below safe verification levels.
- Change exceeds scope or hits unvetted dependencies.
- Approver/IC orders a hold or revokes emergency authority.

Anchor thresholds to service SLOs, baselines, severity, and risk—never copy example numbers blindly.

### 12.2. Rollback Is Not Always Safe

Rollback becomes hazardous when:
- Database schemas migrated incompatibly.
- New data was written in the new format.
- External messages already shipped out.
- External providers processed transactions.
- Credentials rotated and workloads moved to new secrets.
- Failover altered replication/write ownership.
- Repeated rollbacks risk split-brain or duplicate side effects.

Assess upfront whether rollback, forward-fix, containment, or restore fits best. For irreversible moves, heighten review, verify backups/recovery, and name who accepts residual risk.

### 12.3. Workflow When Stop Triggers Fire

1. Halt expansion and block duplicate runs of the same command.
2. Hold system in a safe state per runbook without ad-hoc tinkering.
3. Alert IC, approvers, and affected streams immediately.
4. Capture actual state, timestamps, metrics, and evidence.
5. Weigh rollback, forward-fix, or containment with domain owners.
6. Execute approved response with second checks as needed.
7. Inspect side effects and data integrity.
8. Refresh impact, severity, objectives, and stakeholder messaging.
9. Resume changes only under a fresh decision and verified preconditions.

### 12.4. Sample Decision Record

~~~text
[EMERGENCY CHANGE DECISION]
Incident ID:
Change ID:
Decision ID:
Question:
Verified facts / unknowns:
Objective:
Target and scope:
Options considered:
Chosen option and rationale:
Risk / residual risk:
Approver and authority:
Implementer / second checker / verifier:
Pre-check and baseline:
Stop conditions:
Rollback / forward-fix / containment:
Stakeholders notified:
Decision timestamp UTC:
Next checkpoint:
~~~

## 13. Post-Change Verification: Service Health and Data Integrity

### 13.1. Four Verification Layers

1. **Change execution:** command hit exact target with zero execution errors.
2. **Technical health:** components, dependencies, capacity, telemetry pass criteria.
3. **User/business outcome:** real user journeys and business transactions succeed.
4. **Data/security integrity:** zero lost/duplicated/misordered data; security controls and audits intact.

Never collapse all four into one casual "green."

### 13.2. Recovery Acceptance Criteria

Define before changing:
- Metrics and baselines to compare.
- Checked cohorts/regions/tenants.
- Transaction sample/count needing reconciliation per policy.
- Observation duration.
- Synthetic/user-path probes.
- Error, latency, saturation, retry, and queue trends.
- Data consistency and duplicate/missing checks.
- Security/access/audit checks where relevant.
- Authorized sign-off owner per layer.

### 13.3. Delayed Signals and False Recovery

- Dashboards lag or aggregate away failing cohorts.
- Health endpoints return 200 while payment reconciliation fails.
- Queue depth drops because messages dropped rather than processed.
- Successful retries mask duplicate charges.
- Traffic shifting away makes the broken region look spotless while journeys still fail.
- Data corruption often surfaces only at batch or settlement run.

Triangulate multiple independent sources and keep incidents in monitoring/validation until criteria verify. If data integrity stays unknown, label it explicitly and keep an assigned verifier.

### 13.4. Verification Record

~~~text
[CHANGE VERIFICATION]
Incident ID / Change ID:
Verifier:
Verified at UTC:
Execution result:
Technical health evidence:
User/business journey evidence:
Data integrity evidence:
Security/access evidence (if relevant):
Scope and observation window:
Residual risk / unknown:
Acceptance criteria: PASS / FAIL / INCONCLUSIVE
Next action / owner:
IC/domain owner acknowledgement:
~~~

## 14. Communicating Around Changes

### 14.1. Pre-Execution Notice

Alert:
- IC and Scribe.
- Domain approvers and implementers/checkers.
- Streams sharing components/dependencies.
- Business/Support/Comms if user impact or guidance may shift.
- Security/Privacy/Legal when relevant triggers exist.

Include Change ID, objective, scope, timing, expected impact, stop rules, executor, and next checkpoint. Keep sensitive details strictly inside authorized channels.

### 14.2. During Execution

- Owner reports STARTED, milestones, deviations, BLOCKED, COMPLETED.
- On unexpected outcomes, interrupt immediately rather than waiting for checkpoints.
- Never issue conflicting private ETAs; Scribe/Comms maintain canonical updates.
- If halted, clarify what scope already applied and residual state.
- Other streams hold overlapping edits on the shared dependency until cleared.

### 14.3. Post-Execution Update

Log:
- Actual change and timestamps.
- Outcomes/metrics/evidence.
- Scope expansions or deviations.
- Verification state and residual risks.
- Next actions and owners.
- Impacts on stakeholder/customer guidance.
- Links between change records and incident timeline.

### 14.4. Change Notice Template

~~~text
[INCIDENT CHANGE NOTICE]
Incident ID / severity:
Change ID:
Objective:
Component / environment / scope:
Approver / authority:
Implementer / checker:
Planned start UTC:
Expected behavior:
Potential impact:
Stop conditions:
Rollback / forward-fix owner:
Related workstreams:
Next checkpoint:
Source of truth:
~~~

## 15. Practice Scenarios

Scenarios below are hypothetical; numbers, role titles, and thresholds are illustrative rather than live configs or policies.

### 15.1. Payment Queue: Boosting Concurrency Causes Duplicates

**Context:** Payment confirmation backlog swells. Team A proposes boosting consumer concurrency to cut queue age. Team B investigates DB replication lag. An engineer boosts concurrency outside the change register. Queue age drops while DB saturation and retries surge; several transactions look duplicated.

**Expected Response:**
1. IC halts further scaling and logs the uncoordinated change.
2. Payments/DB owners assess live state—never purging or replaying hastily.
3. Reconcile idempotency/dedupe and transaction logs via approved tools.
4. Weigh reversible containment and rightful authority for next moves.
5. Check business impact and update Support guidance.
6. Log change event, evidence, residual risk, and open a data-integrity stream.

**Lesson:** Shrinking backlog never proves accurate transaction processing. Streams must coordinate across shared dependencies.

### 15.2. App Rollback After Schema Migration

**Context:** New release breaks APIs. App team wants immediate rollback. A DB migration already ran and potentially wrote rows in the new schema.

**Expected Response:**
1. Inspect migration state and compatibility prior to rollback.
2. Verify whether the older app binary reads the current schema cleanly.
3. Domain approver weighs options: backward-compatible patch, forward-fix, traffic isolation, or policy-backed schema recovery.
4. Execute only once owner, scope, stop conditions, and verifier are set.
5. Verify both API behavior and data consistency.

**Lesson:** Binary rollback never automatically rewinds database state.

### 15.3. Traffic Failover Overloads Backup Region

**Context:** Region A degrades. A team shifts 100% load to Region B. B holds lower capacity due to concurrent batch jobs; latency and errors spike across both regions.

**Expected Response:**
1. Halt further shifting and map live traffic distribution.
2. Check capacity, dependencies, session/data replication, retry amplification.
3. Domain owners and IC set traffic shaping or controlled degradation.
4. Shift stepwise by cohort with observation if approved.
5. Place guardrails on both A and B with contingencies if B degrades further.
6. Communicate true impact without unsupported ETAs.

**Lesson:** Failover moves load and risk—it does not evaporate load.

### 15.4. Security Containment Collides with Recovery

**Context:** Security spots a potentially exposed credential. Ops wants to keep it active to avoid downtime; Security pushes immediate revocation. Multiple workloads share it.

**Expected Response:**
1. Security Incident Lead assesses scope, urgency, and authority.
2. Inventory dependent workloads, consumers, and alternate access paths.
3. Sequence approved rotation/revocation with owners and validation.
4. Keep secrets out of incident channels; use approved secret management.
5. Verify workloads adopted new credentials and old secrets revoked cleanly.
6. Inspect access logs and service health post-containment.

**Lesson:** Availability and security must align—never unilaterally disable controls or stall authorized containment.

### 15.5. Multiple Teams Modifying One Component Concurrently

**Context:** Network updates routes; Platform swaps service endpoints; SRE rolls back deployment. None knew what the others changed.

**Expected Response:**
1. IC pauses unstarted edits on the shared path.
2. Scribe/Change Coordinator reconstructs timeline of executed changes.
3. Leads share targets, scopes, outcomes, and dependencies.
4. Domain owners agree on next sequence.
5. Appoint one component coordinator and mandate ACKs before resuming.
6. Verify network path, endpoints, and app health layer by layer.

**Lesson:** Shared change registers and single command prevent colliding edits.

## 16. Sample Runbook: Controlling Changes During Major Incidents

~~~markdown
# Major incident — controlled emergency change

## A. Incident objective
- Incident ID / severity / UTC:
- Service / customer impact:
- Current objective:
- Verified facts / unknowns:
- IC / Deputy / Scribe:
- Source of truth:

## B. Change request
- Change ID:
- Objective and expected outcome:
- Component / environment / account:
- Region / tenant / cohort / data scope:
- Current state / baseline:
- Dependencies and active workstreams:
- Customer / business / data / security impact:
- Reversibility:
- Alternatives considered:

## C. Authority and people
- Domain approver / authority:
- Implementer:
- Second checker:
- Verifier:
- Change coordinator:
- Required stakeholder ACK:

## D. Risk and guardrails
- Failure modes:
- Capacity / dependency checks:
- Data integrity checks:
- Security/privacy checks:
- Stop conditions:
- Rollback / forward-fix / containment:
- Backup/restore prerequisites:
- Observation window:

## E. Execution
- Pre-check complete:
- Read-back complete:
- Approved at UTC:
- Started at UTC:
- Actual actions and deviations:
- Milestones / observations:
- Stopped / completed at UTC:
- Evidence references:

## F. Verification
- Execution result:
- Technical health:
- User/business outcome:
- Data integrity:
- Security/access:
- Residual risk / unknown:
- PASS / FAIL / INCONCLUSIVE:
- Verifier and timestamp:

## G. Communication and handoff
- Workstreams notified:
- Stakeholder update version:
- Open actions / owners / due times:
- Next checkpoint:
- Incoming owner ACK:
- Change record reconciled:
- Post-incident review owner:
~~~

### 16.1. Pre-Change Checklist

- [ ] Change ties directly to incident objective.
- [ ] Change ID and source of truth exist.
- [ ] Target, environment, account, scope verified.
- [ ] Zero unresolved conflicting changes.
- [ ] Dependencies and blast radius assessed.
- [ ] Data/security/customer risks evaluated.
- [ ] Authority and emergency approvals clear.
- [ ] Implementer, checker, verifier, and owner assigned.
- [ ] Pre-checks/baseline and expected behavior set.
- [ ] Stop conditions and rollback/forward-fix agreed.
- [ ] Required stakeholders notified.

### 16.2. In-Change Checklist

- [ ] Target/action/parameter read-back completed.
- [ ] Executed strictly within approved scope.
- [ ] No silent expansion or repeated retries.
- [ ] Signals and user/business outcomes watched.
- [ ] Deviations and blockers reported immediately.
- [ ] Expansion halted on guardrail breach.
- [ ] Timestamps, actual actions, and evidence logged.

### 16.3. Post-Change Checklist

- [ ] Technical health meets criteria.
- [ ] User journeys/business outcomes verified.
- [ ] Data integrity checked where relevant.
- [ ] Security/access/audits verified where relevant.
- [ ] Residual risks and unknowns documented.
- [ ] Verifier and domain owner ACKed.
- [ ] Incident status and stakeholder updates refreshed.
- [ ] Change register/timeline synchronized.
- [ ] Open follow-ups assigned owners and deadlines.

## 17. Measurement and Blameless Postmortems

### 17.1. Suggested Metrics

| Metric | Meaning | Usage |
| --- | --- | --- |
| Uncoordinated change count | Edits bypassing register/coordination | Spot tooling, authority, channel, training gaps |
| Emergency change approval completeness | % emergency edits with approver, scope, rationale | Measure change-record rigor |
| Change collision rate | % edits colliding on same component/dependency | Improve registers, ownership, sequencing |
| Stop-condition response time | Breach to stop/containment latency | Evaluate observability and authority |
| Change verification completeness | % edits passing tech/business/data checks | Strengthen acceptance criteria |
| Secondary incident rate | Secondary incidents linked to response actions | Analyze failure modes—never rank individuals |
| Rollback/forward-fix outcomes | % recovery moves achieving expected effect | Review reversibility and compatibility |
| Change handover completeness | % running edits with incoming owner ACK | Strengthen shift handovers |
| Evidence capture completeness | % edits with timestamp, owner, approval, result | Improve auditability |

Define numerators, denominators, incident tiers, and missing-data rules cleanly. Never weaponize metrics to punish responders or drive shadow edits underground.

### 17.2. Postmortem Questions

- Which changes ran right before secondary impact appeared?
- Were the change's objective and hypothesis clear?
- Who held approval authority and how was it verified?
- Were there conflicting edits or hidden shared dependencies?
- Did operators have enough context and rest?
- Were targets, scopes, and read-backs checked independently?
- Did observable stop conditions exist?
- How fast were anomalous outcomes spotted and escalated?
- Was rollback genuinely safe against data/schema/state?
- Were service health and data integrity verified separately?
- Did contact/command/change registers help coordinate?
- What automation or policy guardrails could block repeat slips?
- Which action items carry owners, deadlines, and acceptance criteria?

### 17.3. Verifiable Action Items

| Finding | Improvement | Owner Role | Acceptance Criteria |
| --- | --- | --- | --- |
| Multiple streams edited same component | Shared change register & coordinator | Incident Program Owner | Tabletop catches & resolves conflicts pre-execution |
| Rollback ignored schema state | Compatibility pre-check gate | Service/DB Owners | Migration drill triggers rollback gate |
| Concurrency hike overloaded DB | Capacity guardrails & staged rollouts | Platform/DB Owner | Drill halts expansion upon saturation breach |
| No second check on risky ops | Risk-based two-person control policy | Change Management Owner | Sample audit meets checker rules |
| Edits outside broken ticketing unlogged | Emergency offline records & sync | Scribe/Tool Owner | Offline drill logs full timestamps/approvers |
| Data recovery unverified | Data-integrity acceptance criteria | Data Owner | Recovery drill checks duplicate/missing cases |

## 18. Exercises and Tabletop Drills

### Exercise 1 — Classifying Secondary Incidents

After restarting a service, dependency latency doubles. Initial incident already showed high latency beforehand.

**Question:** Is this definitely a secondary incident?

**Suggested Answer:** Insufficient proof. Compare timelines, baselines, dependency metrics, restart scope, and other edits. Log as hypothesis, evaluate new impact, and avoid inferring causality prior to evidence.

### Exercise 2 — Change Freeze

An unrelated release sits scheduled during an active major incident.

**Suggested Answer:** Hold per freeze policy, logging rationale and owner. Allow exceptions only if tied directly to incident objectives or continuity/security needs, approved by rightful authority with guardrails.

### Exercise 3 — Two Conflicting Edits

One team wants higher worker concurrency; another wants lower database write load.

**Suggested Answer:** Pause unstarted edits on the shared dependency. Verify live capacity, objectives, dependencies, and sequence. Run one narrow scoped change, observe, then decide next moves.

### Exercise 4 — Rollback Post-Migration

New app fails while schema already migrated.

**Suggested Answer:** Never roll back reflexively. Inspect compatibility, state, and migration progress; domain owner chooses compatible rollback, forward-fix, or containment; assign a data verifier.

### Exercise 5 — Missing Observability

A change might cut errors while telemetry lags.

**Suggested Answer:** Never expand blindly when outcomes cannot be observed, except pre-authorized emergency safeguards. Seek independent signals, test user paths, or hold scope small with stop rules.

### Exercise 6 — Fatigue

An exhausted engineer wants to run production commands to close out an incident.

**Suggested Answer:** Enforce buddy/second checks, verify handover and context, swap executors if needed. Treat fatigue as an operational hazard, not a personal failing.

### Exercise 7 — Unclear Data Integrity

Queue depth drops post-replay with no reconciliation yet.

**Suggested Answer:** Confirm only that queue signal moved. Keep data integrity marked UNKNOWN/IN_PROGRESS; assign Data/Business Owner to check duplicates/gaps before claiming full recovery.

### Exercise 8 — Breached Stop Condition

Traffic shift pushes target region past capacity threshold.

**Suggested Answer:** Halt expansion, alert IC/approver, log live state, evaluate traffic split, and execute approved adjustments. Never keep pushing just because some requests pass.

### 35-Minute Tabletop Drill

- **Minutes 0–5:** Facilitator triggers initial incident; IC sets objective, freeze, authorities.
- **Minutes 5–10:** Two streams propose conflicting DB/queue edits.
- **Minutes 10–15:** An off-register change executes; metrics worsen.
- **Minutes 15–20:** Facilitator injects duplicate-data or security side effects; team halts and reassesses.
- **Minutes 20–25:** Primary approver goes unreachable; team uses delegate/escalation.
- **Minutes 25–30:** New mitigation passes tech checks while data integrity stays unknown; team settles recovery state.
- **Minutes 30–35:** Handover, record reconciliation, debrief.

Observers score:
- Clear authority and objectives?
- Single canonical change register?
- Conflicting edits caught pre-execution?
- Substantive read-backs and second checks?
- Stop conditions triggered promptly?
- Service vs. data recovery kept distinct?
- Decisions/actions/evidence carry owners & timestamps?
- Blameless comms and fatigue management?

## 19. Key Takeaways

During major incidents, every change is a decision capable of shrinking or widening blast radius. Tie edits to incident objectives, verify rightful authority, define scope and dependencies, assign qualified executors and checkers, roll out small, watch outcomes, and halt whenever guardrails trip. Change freezes cut noise while leaving crisp emergency exception paths. Rollbacks demand compatibility and data-state checks; failovers require capacity; queue replays demand idempotency and reconciliation.

The IC holds command and resolves conflicts; domain owners approve within delegation; implementers execute cleanly; verifiers confirm evidence; Scribe preserves timelines and decisions. Never confuse completed commands with recovery, green metrics with data integrity, or silence with approval. Whenever a change triggers fresh symptoms, halt expansion, reassess impact, and log facts. Postmortems examine systemic conditions, processes, tooling, and guardrails so the organization grows stronger.

**Speed only creates value when paired with control.** One small, owned, observable, haltable change is far safer than five concurrent tweaks where nobody sees the whole board.

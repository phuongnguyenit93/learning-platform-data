# Recording Timelines, Root Causes, and Preventive Measures

## 1. Why Do Deployment Incidents Require Timelines and Root Cause Analysis?

A single release can pass through builds, approvals, rollouts, health checks, traffic shifts, database migrations, and multiple dependencies. When errors occur, information is often scattered across CI/CD, Kubernetes, cloud control planes, load balancers, application logs, metrics, traces, databases, and operator chats.

Recording only "deployed at 10:00, errored at 10:05, rolled back at 10:10" leaves investigators without answers to:

- Which exact artifact and configuration were actually deployed?
- When did traffic start reaching the new version, and at what ratio?
- Did health checks detect failures or keep reporting healthy?
- Did the first impacted request occur before or after traffic shifting?
- What changed in databases, queues, or caches during that window?
- Which signal drove the rollback decision, and who executed it?
- What underlying condition allowed the incident to happen, and which control failed to stop it?

A timeline is an ordered record of key events. Root cause analysis connects those events into an evidence-backed explanation. Preventive measures translate findings into changes with owners, due dates, and verification methods.

In this module, investigations focus on Recreate, Rolling Update, Blue-Green, and Canary on Kubernetes or cloud. Consider downtime, capacity, routing, health checks, data compatibility, and rollback capability.

## 2. Distinguishing Symptom, Trigger, Root Cause, and Contributing Factor

Do not label everything visible on a dashboard as a root cause.

| Concept | Meaning | Example |
| --- | --- | --- |
| Symptom | Observable effect seen by users or systems | 5xx rises to 12%, p95 increases |
| Trigger | Event close to incident onset | 25% of traffic shifted to the new release |
| Root cause | Underlying technical condition or missing control enabling the failure | Candidate uses an oversized default connection pool, exhausting database connections under real load |
| Contributing factor | Factor increasing probability or severity of impact | Canary gate only checks Pod Ready, without tracking database saturation |
| Detection gap | Reason the system failed to detect early or alert accurately | Alerts use service-wide averages, masking candidate failures |
| Recovery gap | Factor making recovery slower or riskier | Blue pool was scaled to 0 before the rollback window ended |

An incident can have multiple root causes and contributing factors. A root cause should explain mechanisms supported by evidence, not a generic label like "human error," "bad deploy," or "lack of monitoring."

For instance, "engineer clicked deploy" describes an action, not why one action was allowed to disrupt production. Examine how approvals, guardrails, blast radius, validation, and rollback capability were designed.

## 3. Incident Lifecycle and Coordination Roles

A deployment investigation typically follows these phases:

1. **Detect:** spotted via alerts, SLOs, customer reports, or synthetic tests.
2. **Declare:** confirm incident, severity, service, and incident commander.
3. **Stabilize:** reduce impact, halt promotion, or shift traffic to a safe version.
4. **Preserve evidence:** save timelines, deployment revisions, logs, metrics, traces, and resource states.
5. **Diagnose:** form and test hypotheses using data.
6. **Recover:** restore functionality, verify business outcomes and backlogs.
7. **Review:** write a blameless postmortem, align on causes and impact scope.
8. **Prevent:** create action items, track execution, and verify effectiveness.

Roles may be combined on small teams, but responsibilities must remain clear:

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinates, prioritizes, decides or confirms containment/rollback |
| Operations lead | Executes runtime, traffic, and recovery actions |
| Technical investigator | Gathers evidence, tests hypotheses, and builds the timeline |
| Communications lead | Updates stakeholders on an established cadence |
| Scribe | Records decisions, timestamps, actors, and outcomes |
| Service owner | Confirms business behavior, compatibility, and corrective actions |

Do not let multiple people modify production concurrently without logging actions. Every action requires an owner, objective, and observed outcome.

## 4. Collecting Timelines: Timestamps, Sources, and Reliability

### 4.1. Use UTC and Preserve Both Event Time and Observed Time

Each event should capture:

- `event_time`: when the source states the action occurred.
- `observed_at`: when the investigative system received or recorded the event.
- `source`: system producing the evidence.
- `actor`: user, workload identity, or controller.
- `correlation_id`: ties requests, deployments, or incidents together.
- `confidence`: confidence level if timestamps are inferred or imprecise.

Synchronize clocks across runners, cluster nodes, cloud workloads, databases, and log collectors via trusted time sources. Clock skew can make logs from two systems appear out of order.

If a source records only minute precision or events arrive delayed, do not fabricate millisecond precision. Keep original precision and mark estimated windows.

### 4.2. Distinguish Event Time from Ingestion Time

For example, application logs may buffer 90 seconds before shipping to a collector. Ingestion timestamp is not when the request occurred. Use event timestamps to build chronology, while noting ingestion delays to understand data limits.

### 4.3. Evidence Sources to Inspect

| Source | Information to Extract |
| --- | --- |
| Change/PR system | Change ID, reviews, approvals, commit SHA |
| CI/CD | Pipeline/job ID, artifact digest, tests, deploy start/end |
| GitOps controller | Source revision, reconcile/sync, health, and drift |
| Kubernetes API audit | Actor, verb, resource, namespace, request ID, result |
| Kubernetes events | Scheduling, probe failures, restarts, evictions, rollouts |
| Cloud audit | API action, principal, resource, region, result |
| Load balancer/ingress | Target health, traffic weights, request distribution, drain |
| Application logs | Exceptions, error codes, release IDs, request IDs |
| Metrics | Error rates, latency, saturation, throughput, SLOs |
| Distributed traces | Dependency call sequences, timing, error propagation |
| Database | Connections, locks, query latency, migrations, schema versions |
| Queue/event system | Backlog, oldest age, retries, DLQ, consumer lag |
| Customer support | Timing and impacted user groups |

Do not collect only easily accessible sources. Select sources capable of confirming or refuting specific hypotheses.

## 5. Building a Deployment Timeline

The timeline should capture events meaningful to the incident, not every log line. At minimum include:

- Pre-release state and release ID.
- Change/PR approval and artifact digest.
- Deployment start, each rollout step, and traffic shift timestamps.
- Health/readiness/synthetic results.
- First metric breaching guardrails and first failing request.
- Alerts, customer reports, and incident declaration.
- Pause, rollback, scaling, or traffic-shift decisions.
- Recovery timestamp and business flow verification.

### 5.1. Timeline Template

| UTC | Event | Source | Actor | Evidence/Outcome |
| --- | --- | --- | --- | --- |
| 09:42:10 | PR approved for production | SCM | approver-17 | commit SHA, approval ID |
| 09:48:32 | Artifact build completed | CI | pipeline-882 | image digest |
| 10:00:04 | Canary started at 5% | deploy controller | release-bot | deployment ID, weight |
| 10:03:15 | Candidate p95 exceeded baseline | metrics | alert manager | dashboard/query |
| 10:04:02 | 5xx alert firing | monitoring | alert manager | alert ID |
| 10:05:20 | Promotion paused | release controller | on-call | rollout state |
| 10:07:40 | Traffic shifted to stable | load balancer | on-call | before/after weight |
| 10:11:05 | Smoke tests and business flows passed | synthetic | verifier | test run ID |

These entries are illustrative examples. Real timelines must cite evidence from the incident under investigation.

### 5.2. Record Decisions and Rationale

"Rolled back at 10:07" is insufficient. Record:

- Who proposed and who decided.
- Which signal triggered the decision.
- Scope: one region, one service, one route, or the entire fleet.
- Target version and pre/post traffic/resources.
- Whether consumers, queues, or background jobs were paused.
- Post-action outcome and next verification step.

### 5.3. Never Alter Raw Evidence

Retain raw logs/events per retention policy. The timeline is a summary referencing raw sources. If timestamp errors or new findings emerge, add annotations or revisions; never overwrite original evidence.

## 6. Analyzing Timelines by Deployment Strategy

### 6.1. Recreate

Recreate stops the old group, then creates the new group. The timeline must clarify:

- When endpoints stopped serving.
- Termination/shutdown duration of the old group.
- Provisioning, bootstrapping, and startup duration of the new group.
- First passing readiness/health check.
- When the load balancer registered new targets.
- When the first request succeeded.
- When rollback or recreation of the old group occurred if needed.

Investigating downtime requires separating wait times for provisioning, startup, migrations, and routing. If errors happen only while zero healthy targets exist, causes likely tie to sequencing/capacity. If targets are healthy yet requests still fail, inspect application/dependency behavior.

### 6.2. Rolling Update

Rolling Update replaces instances in batches; old and new versions may coexist. The timeline must record:

- Desired/available/updated replicas over time.
- `maxSurge`, `maxUnavailable`, and rollout strategy.
- Which Pods/instances belong to which release.
- Readiness/liveness/startup probe transitions.
- PDB, scheduling, resource pressure, and evictions.
- Traffic distribution across versions.
- When the old version stopped receiving traffic.

If errors begin as new instance ratios rise, check old/new compatibility, shared databases/caches/sessions, and dependencies. If Pods are Ready yet return 5xx, readiness may not reflect real serving capability.

### 6.3. Blue-Green

Two groups run in parallel, often sharing databases or dependencies. The timeline must record:

- Blue/Green release identities and capacities.
- When Green provisioning/bootstrapping/warm-up finished.
- Health/synthetic checks prior to taking traffic.
- Traffic weights before/after each cutover.
- Sticky sessions, long-lived connections, and draining.
- Database/schema/cache/event writes during coexistence.
- When Blue was scaled down or retired.

If rollback fails, check whether Blue stayed warm with sufficient capacity; whether schemas or data written by Green are compatible with Blue code; and whether connections/sessions drained.

### 6.4. Canary

Canary shifts a portion of traffic to the candidate before expanding. The timeline must record:

- Configured weights and actual request counts per version.
- Sample sizes and observation durations at each step.
- Baselines, candidate metrics, and guardrails.
- Pause/HOLD/ABORT/Promotion events.
- Cohorts/tenants/regions or routes receiving the candidate.
- Whether event producers emitted new payloads to all downstream consumers.

If canary misses a bug, check whether samples were representative, whether traffic actually reached candidate, whether metrics were aggregated with stable, and whether failures only trigger under specific loads or business flows.

## 7. Preserving Evidence During Remediation

Stabilizing service comes first, yet certain evidence disappears after restarts, scale-downs, or rollbacks. Where possible, capture prior to acting without delaying containment:

- Release IDs, image digests, config revisions, and deployment controller states.
- Replica/instance lists with versions and zones.
- Traffic weights, backend target health, and connection states.
- Logs, traces, alert payloads, and metric query windows.
- Database migration/schema versions and connection metrics.
- Queue backlogs, consumer offsets/checkpoints, retries, and DLQs.
- Audit events for manual/automated actions.
- Resource snapshots or diffs when applicable.

Do not capture/log secrets or unnecessary customer data. Reference access-controlled evidence stores and retain raw data per policy.

### 7.1. Evidence Bundle

An incident bundle might look like:

~~~text
incident/
  incident-record.md
  timeline.csv
  change-and-approval.json
  deployment-metadata.json
  rollout-events.json
  traffic-before-after.json
  metric-queries.md
  trace-and-log-references.md
  database-and-queue-state.md
  audit-event-references.md
  recovery-verification.md
~~~

This is a suggested structure. Store files in your organization's approved incident/evidence system; never spin up ad-hoc storage holding sensitive data.

## 8. From Timeline to Root Cause Hypotheses

After building the timeline, write testable hypotheses. Each hypothesis should state:

1. **Claim:** what is believed to have happened.
2. **Evidence:** which logs, metrics, traces, audits, or states support it.
3. **Counter-evidence:** what data could refute it.
4. **Test:** which query or experiment distinguishes this hypothesis from others.
5. **Conclusion:** confirmed, rejected, or unresolved.

Examples:

| Hypothesis | Evidence to Look For | How to Refute |
| --- | --- | --- |
| Candidate exhausts DB connections | Connection counts climb with candidate requests; pool waits climb | Connection counts stay flat and errors precede candidate traffic |
| Readiness probe too shallow | Pod Ready yet dependency calls fail | Probe verifies dependencies and synthetic tests still pass |
| Canary sample unrepresentative | Candidate receives only lightweight GETs | Candidate traffic mix matches production and errors still do not reproduce |
| Migration breaks compatibility | Old code fails after schema change | Pre/post schemas are compatible and errors precede migration |
| Load balancer retains old targets | Traffic keeps hitting Blue post-cutover | Access logs confirm all new requests hit Green |

Never accept a hypothesis simply because it fits the initial narrative. Keep competing hypotheses active until evidence separates them.

## 9. Root Cause Analysis: 5 Whys, Fishbone, and Causal Graphs

### 9.1. 5 Whys

5 Whys traces from symptoms down to deeper systemic conditions. Exactly five questions are unnecessary; stop once you reach controllable mechanisms backed by evidence.

Example:

1. Why did requests time out? Because the candidate waited too long for DB connections.
2. Why did the pool run out of connections? Because each candidate instance opened a larger pool than production sizing.
3. Why did the oversized setting enter the release? Because new chart values were not validated against max replica counts.
4. Why didn't CI catch it? Because tests ran only a single instance against a small dataset.
5. Why didn't canary stop earlier? Because gates tracked CPU and service-wide 5xx, missing per-release DB pool wait.

Conclusions may reveal multiple missing controls: capacity models, test topologies, and canary signals. Never conclude "deployer forgot to check" if the process lacked required evidence or guardrails.

### 9.2. Fishbone / Ishikawa

Group causes across branches:

- **Code:** logic, dependency versions, concurrency, timeouts.
- **Configuration:** env vars, resource limits, pool sizes, feature flags.
- **Data:** schemas, migrations, cache/session formats, event contracts.
- **Infrastructure:** capacity, network, DNS, load balancers, quotas.
- **Deployment process:** sequencing, rollout policies, approvals, health gates.
- **Observability:** metric aggregation, sampling, alert delays, missing labels.
- **People/coordination:** ownership, handoffs, runbooks, incident communication.

Fishbone expands your search space; it does not by itself prove which branch is root cause.

### 9.3. Causal Graphs

Mapping causal links avoids treating every consecutive event as a direct cause:

~~~mermaid
flowchart TD
    A[Candidate config increases DB pool per instance] --> B[Aggregate DB connections exceed safe capacity]
    B --> C[Connection wait and request timeout rise]
    C --> D[5xx and p95 breach]
    E[Canary gate lacks per-version DB saturation] --> F[Promotion continues]
    F --> G[More traffic reaches candidate]
    G --> B
    H[Stable group retained] --> I[Rollback can restore service]
~~~

In this example, pool config is the overload mechanism; missing per-version metrics widened blast radius; retaining stable capacity enabled recovery. Validate every edge with evidence rather than relying solely on diagrams.

## 10. Evaluating How Controls Performed

Investigations do not stop at "what was the bug in code?" Inspect your defensive layers:

| Control Layer | Investigative Question |
| --- | --- |
| Pre-deploy validation | Were exact artifacts, configs, and migrations tested? |
| Approval | Were approvals bound to exact digests, environments, and scopes? |
| Capacity | Was headroom/quota sufficient for the rollout strategy? |
| Readiness | Did probes reflect genuine traffic-serving capability? |
| Traffic control | Could traffic be paused, shifted, and rolled back independently? |
| Observability | Did metrics/logs/traces distinguish releases and cohorts? |
| Compatibility | Could old/new code read/write schemas and events together? |
| Rollback | Were old targets healthy, sufficiently sized, and data-compatible? |
| Access control | Who could modify runtime outside pipelines? |
| Recovery verification | Were business flows verified post-rollback? |

A control may exist on paper yet fail during an incident. Document whether policies were configured, executed, emitted signals, and influenced decisions.

## 11. Common Failure Patterns by Deployment Strategy

### 11.1. Recreate

| Symptom | Investigation Direction |
| --- | --- |
| Downtime longer than expected | Provisioning time, image pulls, startup, migrations, and target registration |
| Zero healthy endpoints | Stop/start sequencing, readiness, and load balancer health |
| Slow rollback | Old images, quotas, bootstrapping, database compatibility |
| Service boots yet requests fail | Config/dependency drift and smoke tests |

### 11.2. Rolling Update

| Symptom | Investigation Direction |
| --- | --- |
| Errors rise at a certain rollout percentage | Version skew, shared data, and dependency compatibility |
| Capacity drops during rollout | `maxUnavailable`, `maxSurge`, PDB, and scheduling |
| Pods Ready yet requests fail | Readiness probes and dependency health |
| Rollout hangs | Image pull, startup, probes, quotas, or unavailable replicas |

### 11.3. Blue-Green

| Symptom | Investigation Direction |
| --- | --- |
| Green healthy yet errors post-cutover | Traffic mix, configs, dependencies, and data compatibility |
| Rolling back to Blue still fails | New schema/data writes, sessions/caches, connections, and capacity |
| Traffic fails to match weights | Sticky sessions, connection reuse, DNS caches, or listener rules |
| Unusual cost spikes | Overlap duration, autoscaling, and un-retired standby pools |

### 11.4. Canary

| Symptom | Investigation Direction |
| --- | --- |
| Canary passes yet fails at 100% | Sample size, workload mix, saturation, and nonlinear capacity |
| Metrics fail to reflect candidate | Missing release labels or service-wide aggregation hiding bugs |
| Candidate gets insufficient traffic | Routing rules, cohort selection, sticky sessions |
| Downstream events fail despite green HTTP canary | Event producers not canaried independently or incompatible consumer schemas |

## 12. Distinguishing Technical Causes from Contributing Factors

A balanced analysis clearly states:

- The direct technical failure mechanism.
- Why that change bypassed validation.
- Why the rollout permitted errors to spread.
- Why monitoring missed or alerted late.
- Why rollback took long or became unsafe.
- Which factors worsened impact without directly causing the failure.

For example: a schema migration drops an old column, preventing Blue from reading data after Green rolls back. The root cause of the rollback failure is a migration breaking compatibility within the rollback window. Missing old-code/new-schema integration tests and missing migration gates are contributing factors. Whoever ran the migration is an actor in the timeline, not a complete explanation.

## 13. Assessing Blast Radius and Impact Severity

Quantify scope with data:

- Impact start/end timestamps.
- Count of affected requests, users, tenants, or transactions.
- Regions, zones, clusters, namespaces, and services.
- Release IDs, versions, image digests, and config revisions.
- Candidate traffic share over time.
- Counts of errors, timeouts, retries, duplicates, or message backlogs.
- Corrupt/lost data, side effects, and transactions requiring reconciliation.
- Breached SLOs/SLIs and recovery duration.

Separate error onset time, detection time, incident declaration time, and recovery time. These intervals measure detection latency and recovery latency.

### 13.1. Example Incident Metrics

| Metric | Definition/Meaning |
| --- | --- |
| Time to Detect | From first evidenced error to alert/awareness |
| Time to Acknowledge | From alert to responsible responder acknowledgment |
| Time to Mitigate | From impact onset to impact containment |
| Time to Recover | Until service and business flows return to acceptable levels |
| Change Failure Rate | Proportion of changes causing degradation/incident/rollback per org definition |
| Rollback Duration | Time from decision to verified rollback completion |

Standardize metric definitions before comparing across services or releases.

## 14. Analyzing Data Compatibility and Rollback

Application rollback does not automatically undo databases, queues, caches, or external side effects. In your investigation, establish:

- Did migrations run before or after new code received traffic?
- Did the new schema remain compatible with old code?
- Did new code write fields/events/cache formats unreadable by old code?
- Did queues receive events published by the new producer?
- Are messages in flight or retrying?
- Which payments, emails, shipments, or external API side effects occurred?
- Is replay, compensation, or roll-forward required?

### 14.1. Expand-Contract

A rollout-safe migration typically splits into:

1. Expand schema additively.
2. Deploy code reading/writing compatibly with both old and new structures.
3. Backfill with checkpoints and verification.
4. Switch read paths once data is ready.
5. Stop old writes once zero old code remains.
6. Contract/drop old structures after the rollback window closes.

If the contract step runs before verifying compatibility, rolling back code can worsen the incident. Never run destructive down migrations merely to match an old binary.

### 14.2. Events and Background Jobs

Record event IDs, producer releases, schema versions, consumer versions, attempts, checkpoints, DLQs, and side-effect references. Do not bulk-replay before checking idempotency and business states. Already successful events may have committed side effects even if subsequent invocations timed out.

## 15. Turning Conclusions into Preventive Measures

Each action item requires:

- **Finding:** specific evidence-backed discovery.
- **Action:** concrete change to implement.
- **Owner:** accountable individual/team.
- **Due date:** deadline.
- **Priority:** ranked by risk and impact.
- **Verification:** how to prove the action works.
- **Status:** open, in progress, blocked, or done.
- **Link:** PR, ticket, test, dashboard, or policy.

Effective actions modify a mechanism, control, or detection capability. Examples:

| Finding | Concrete Action | Verification |
| --- | --- | --- |
| Canary measures only service-wide 5xx | Add error/latency/DB saturation by release ID | Fault injection on candidate triggers gate HOLD/ABORT |
| Readiness checks only process liveness | Add bounded-timeout synthetic dependency checks | Dependency test failure marks target NotReady |
| Rollback lost capacity | Retain minimum stable capacity through rollback window | Rollback drill under load meets RTO |
| Migration dropped column early | Add compatibility checks and defer contract migration | Old binary tests pass on new schema |
| Unclear who shifted traffic | Attach actor, deployment ID, and before/after weights to audits | Every traffic shift emits a queryable audit event |

### 15.1. Prioritizing by Control Hierarchy

Order of priority:

1. Eliminate the failure condition if possible.
2. Design fault-tolerant systems and bound blast radius.
3. Automatically block releases when conditions fail.
4. Improve detection and alerting.
5. Improve runbooks, training, and coordination.

Training and reminders help, yet cannot substitute for verifiable technical guardrails.

### 15.2. Action Items to Avoid

Items like "be more careful," "monitor more closely," or "review better" lack specificity. Convert them into:

- Which metric/query will be added?
- Which gate will block the rollout?
- Which owner updates the policy?
- Which test reproduces the failure condition?
- What evidence proves the change took effect?

## 16. Measuring Corrective Action Effectiveness

Close an action item only upon verification evidence, never simply when a PR merges or a ticket moves to Done.

Examples:

- Test candidate under low DB connection limits and confirm the rollout gate halts.
- Drill Blue-Green rollback after Green writes new data.
- Verify alerts detect canary errors within target latency.
- Verify manual traffic shifts generate audit events with actor and deployment ID.
- Run old-consumer/new-provider contract tests in CI.
- Measure recovery time after preserving stable capacity.

Distinguish:

- **Implementation complete:** the change is deployed into the system.
- **Control verified:** tests or drills prove the control operates.
- **Outcome effective:** over a representative operating window, risks or metrics measurably improved.

An action can be implemented yet ineffective. Keep monitoring status until sufficient evidence exists.

## 17. Writing Blameless Postmortems

Postmortems focus on systems, conditions, and decisions within the context of that moment. Avoid blaming individuals by asking:

- What information and tools did responders have at the time?
- What actions did the system permit or encourage?
- Which guardrails existed and why didn't they block?
- Which signals were visible, missing, or obscured?
- Did processes support sound decisions under incident pressure?

Blameless does not mean skipping accountability. Still record exact actors and actions in timelines; analyze actions alongside context, permissions, available information, and system design.

Share postmortems with teams owning related dependencies. The goal is lowering recurrence probability and cutting detection/recovery time, not compiling a list of personal mistakes.

## 18. Postmortem Template

~~~markdown
# Incident: [service] - [short impact]

## Summary
- Incident ID:
- Start / end (UTC):
- Severity:
- Services and environments:
- Customer/business impact:

## Detection and response
- Detection source:
- Time to detect:
- Time to mitigate:
- Time to recover:
- Incident commander:

## Deployment context
- Change / PR:
- Commit SHA:
- Artifact digest:
- Release IDs:
- Strategy: Recreate / Rolling / Blue-Green / Canary
- Traffic and capacity changes:
- Database/config revisions:

## Timeline
| UTC | Event | Source | Actor | Evidence |
| --- | --- | --- | --- | --- |

## Root cause and contributing factors
- Confirmed mechanism:
- Supporting evidence:
- Counter-evidence considered:
- Contributing factors:
- Detection/recovery gaps:

## Recovery and data integrity
- Mitigation / rollback:
- Data and event reconciliation:
- Business verification:

## Corrective actions
| Action | Owner | Priority | Due date | Verification | Status |
| --- | --- | --- | --- | --- | --- |

## What went well / what was difficult

## Follow-up review date
~~~

This template is a working framework. Drop irrelevant items or expand needed details, but never omit impact, timeline, evidence, root cause, and corrective actions.

## 19. Runbook: Building Timelines and RCA for Deployment Incidents

### While the Incident Is Active

1. Record incident ID, severity, service, and incident commander.
2. Confirm symptoms and impact scope using SLIs/business signals.
3. Halt promotion if the release is still ramping.
4. Capture release IDs, artifact digests, configs, traffic weights, and health states.
5. Select containment/rollback per data compatibility and runbook.
6. Log every decision, actor, timestamp, scope, and outcome.
7. Verify business flows post-recovery.

### After Stabilization

1. Gather raw evidence from CI/CD, cloud/Kubernetes, LBs, apps, DBs, and queues.
2. Normalize the timeline to UTC, preserving sources and confidence.
3. Identify first bad event, first user impact, detection, and mitigation.
4. Form competing hypotheses and seek counter-evidence.
5. Confirm root causes, contributing factors, and detection/recovery gaps.
6. Inspect compatibility, side effects, and data integrity.
7. Write a blameless postmortem.
8. Create action items with owners, due dates, and verification.
9. Track until controls are verified.

### When Evidence Is Missing

Explicitly note which sources were unavailable, whether retention expired, or whether correlation IDs failed to propagate. Never fabricate timestamps or actors. Create action items to improve telemetry/auditing if missing evidence slowed investigation.

## 20. Lab Exercise: Investigating a Canary Incident Causing Database Failure

**Context:** Orders API runs v2.7.4. Release v2.8.0 rolls out via Canary: 5%, 25%, 50%, 100%. At 25%, p95 and 5xx spike; database connection waits rise as well. Operations pauses promotion and shifts traffic back to stable. An additive database migration ran prior to the release.

### Part A – Build the Timeline

1. Collect PR approval, commit SHA, artifact digest, and deployment ID.
2. Capture canary start time and each traffic step.
3. Capture request counts/errors/latency by release ID.
4. Capture database connection counts, pool waits, and query latency.
5. Record alerts, pause, rollback, and business verification.

**Deliverable:** timeline with UTC, sources, actors, and evidence links.

### Part B – Test Hypotheses

1. Hypothesis: candidate increased per-instance connection pool size.
2. Compare configs between v2.7.4 and v2.8.0.
3. Check max instance counts and total connection budget.
4. Compare candidate vs. stable requests via traces.
5. Check whether readiness/canary gates track per-version DB saturation.
6. Seek counter-evidence before concluding.

**Deliverable:** evidence-backed root cause, contributing factors, and detection gaps.

### Part C – Verify Recovery and Data Compatibility

1. Confirm traffic returned to stable and candidate takes zero new requests.
2. Verify the additive migration kept the old schema intact.
3. Check events/jobs emitted or side effects committed during the canary window.
4. Verify order/payment/shipment states and backlogs.
5. Record any compensation/reconciliation actions taken.

**Deliverable:** recovery verification and data disposition.

### Part D – Create Prevention Actions

1. Propose bounding connection pools against total replica capacity.
2. Add per-release-ID DB pool wait/saturation metrics to the canary gate.
3. Add load tests matching production-like topology.
4. Add regression tests for config and rollout capacity.
5. Drill rollback following additive migrations.
6. Assign owners, priorities, due dates, and verification per action.

**Completion criteria:** learners build a sourced timeline; distinguish symptom, trigger, root cause, and contributing factor; prove the failure mechanism; verify rollback/data compatibility; and create verifiable action items.

## 21. Timeline, RCA, and Prevention Checklist

### Timeline and Evidence

- [ ] Incident ID, severity, service, and environment are clear.
- [ ] Timestamps use UTC and include sources.
- [ ] Event time is distinguished from ingestion time.
- [ ] Includes PR/commit, artifact digest, deployment ID, and release ID.
- [ ] Includes traffic, health, metrics, traces, and audit events.
- [ ] Clearly records actors, decisions, scope, and outcomes.
- [ ] Raw evidence is preserved intact and referenced.

### Root Cause Analysis

- [ ] Symptom, trigger, root cause, and contributing factors are distinguished.
- [ ] Hypotheses include supporting and refuting evidence.
- [ ] Validation, approval, capacity, health, routing, and observability layers are reviewed.
- [ ] Strategy-specific failure modes are analyzed.
- [ ] Databases, caches, events, queues, and external side effects are checked.
- [ ] Root cause describes mechanisms rather than blaming individuals.

### Recovery and Prevention

- [ ] Rollback/containment includes pre/post evidence.
- [ ] Business flows and data integrity are verified.
- [ ] Actions have owners, priorities, due dates, and verification.
- [ ] Actions modify guardrails/detection/recovery, not just reminders.
- [ ] Controls are tested or drilled.
- [ ] Outcomes are monitored after implementing actions.
- [ ] Postmortem is shared with a scheduled follow-up review.

**Key takeaway:** timelines show what happened and in what order; RCA explains the mechanism with evidence; corrective actions alter the system to reduce likelihood or impact of future incidents. Capture rollouts, traffic, health, data compatibility, and rollback, and close actions only once controls are verified.

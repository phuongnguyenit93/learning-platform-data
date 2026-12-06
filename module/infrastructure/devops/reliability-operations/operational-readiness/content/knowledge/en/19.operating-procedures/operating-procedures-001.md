# Distinguishing Runbooks from Playbooks

When an alert fires during production on-call, the operator needs to know what to do next. Some situations only require executing a defined procedure: checking replica status, verifying disk space, running a read-only command, or restarting a worker under allowed conditions. Other situations are broad with an unknown cause: multiple services degrade simultaneously, users cannot complete transactions, an external dependency is flaky, or data shows signs of corruption. The second type of situation requires coordinating multiple roles, collecting evidence, making impact-based decisions, and adjusting actions as new information emerges.

A **Runbook** is a guide for executing a specific operational task according to defined steps, conditions, and expected results. A **Playbook** is a guide for coordinating the response to a situation or group of situations, including how to assess impact, assign roles, make decisions, select handling branches, and coordinate multiple procedures. A runbook helps execute a single operation accurately and safely; a playbook helps a team handle a complex situation with many possible developments.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, properly distinguishing and designing these two document types is part of preparing runbooks, incident response, and production handover. The module focuses on ownership, SLI/SLO, system capacity, alerting, operating procedures, and Operational Readiness Review (ORR). Therefore, operational documentation must help on-call engineers identify the right situation, execute controlled steps, know when to escalate, and provide evidence confirming service recovery.

## 1. Differences in Purpose and Usage

The two document types can link to each other, but they answer different questions.

| Criterion | Runbook | Playbook |
|---|---|---|
| Goal | Execute a specific operation/procedure accurately and repeatably | Coordinate the handling of a situation with multiple steps and decisions |
| Primary question | "How is this operation performed, and under what conditions?" | "How should this situation be assessed, coordinated, and resolved?" |
| Scope | Narrow, with relatively clear inputs and outputs | Broader, spanning multiple systems, roles, or handling branches |
| Structure | Preconditions, steps, expected result, verification, rollback | Trigger, severity, roles, assessment, decision points, workstreams, communication, recovery |
| Flexibility | Typically sequential, with clear conditions | Has decision branches and adapts based on evidence |
| Audience | Operator, on-call, DBA, platform engineer, or task executor | Incident Commander, service owner, on-call, domain owner, and stakeholders |
| Outcome | An operation completed or a technical state verified | Situation coordinated, impact controlled, and service recovered |
| Examples | Check replica lag; drain a node; rotate a certificate | Handle widespread degradation; respond to a database outage; coordinate data corruption |

They should not be distinguished merely by length. A runbook can span multiple pages if the operation is complex; a playbook can be short if the situation has few branches. The key criterion is whether the reader needs to execute a defined procedure or coordinate a response to a situation with multiple possibilities.

### 1.1. Quick Examples

**Runbook:** "How to verify and handle a stalled queue consumer." The document specifies the dashboard to open, consumer status to check, conditions under which a restart is permitted, how to verify offsets, and how to avoid duplicate replay.

**Playbook:** "Handling slow or incomplete order creation transactions." The document starts from user impact, triages errors across API/database/payment provider/message broker, designates an Incident Commander, selects mitigation branches, coordinates communications, and confirms backlog processing.

In the second playbook, responders may open the "Check database connection pool" runbook or the "Recover consumer" runbook. The playbook guides which procedures to choose and coordinates them in the proper order.

## 2. When Should You Write a Runbook?

Write a runbook when an operational task can be described as relatively stable steps and must be executed safely and consistently.

Suitable indicators:

- The task is performed repeatedly by multiple people or across on-call shifts.
- Preconditions, permissions, and expected results are clear.
- Step order matters; missing a step can cause errors.
- Specific commands, queries, dashboards, or tools must be used.
- Pre- and post-operation checks are needed to avoid side effects.
- A rollback or stop procedure exists if the result differs from expectations.
- New team members need to execute it without relying on an expert's memory.

Examples:

- Checking the health and readiness of a service.
- Verifying database replica lag and replication status.
- Draining a worker node before maintenance.
- Rotating a credential following an approved procedure.
- Increasing consumer concurrency within capacity limits.
- Reprocessing a failed message after identifying the cause and idempotency.
- Verifying the latest backup and restore test results.
- Granting or revoking access permissions per IAM procedures.

### 2.1. When a Runbook Is Not the Only Choice

If the task requires the executor to assess business risk independently, coordinate multiple teams, or choose among several recovery strategies, a list of commands alone is insufficient. Create a playbook to guide decisions, then link to runbooks for individual specific operations.

If a process is fully automated and requires no operator intervention, design documentation, contracts, and monitoring guides may be needed instead of a long runbook for an operation humans do not perform. However, runbooks are still needed for automation failures, rollbacks, or manual mode.

## 3. When Should You Write a Playbook?

Write a playbook when a situation can evolve in multiple directions, affects multiple teams, or requires decisions based on impact and evidence.

Suitable indicators:

- The initial cause is unclear.
- Multiple failure modes exhibit the same symptom.
- Multiple services or dependencies may be involved.
- Roles need to be assigned: Incident Commander, technical lead, communications lead, or domain owner.
- Decisions are required regarding severity, scope, mitigation, and escalation.
- Multiple handling options exist with different trade-offs.
- Stakeholders or users need updates at defined milestones.
- The situation may be prolonged and require shift handoffs.

Examples:

- Critical API degradation across multiple regions.
- Database primary outage or abnormal replication.
- Payment provider timeouts leaving transactions in an unknown state.
- Suspected data corruption or data loss.
- Rapid queue backlog growth after a release.
- Security incident affecting credentials or access permissions.
- Loss of an availability zone or a platform dependency.
- Sharp rise in SLO burn rate risking an SLA/SLO breach.

### 3.1. A Playbook Is Not a Rigid Script for Every Case

A playbook should define decision points and the information to collect, rather than assuming the cause upfront. For example, a "database outage" could result from a network partition, storage failure, credential expiry, failed failover, or connection exhaustion. The playbook helps triage and delegate work; each branch can invoke a specific runbook.

## 4. How the Two Document Types Work Together

In real operations, a playbook typically orchestrates multiple runbooks. An alert can link directly to a runbook for a simple task or link to a playbook when the scope is unclear.

```mermaid
flowchart TD
    A[Alert or operator report] --> B{Known, bounded task?}
    B -->|Yes| C[Open the relevant runbook]
    B -->|No / broad impact| D[Start the incident playbook]
    D --> E[Assess impact and assign roles]
    E --> F[Identify likely workstreams]
    F --> G[Runbook: inspect application]
    F --> H[Runbook: inspect database]
    F --> I[Runbook: inspect dependency]
    G --> J[Evidence and decision review]
    H --> J
    I --> J
    J --> K{Mitigation selected?}
    K -->|No| F
    K -->|Yes| L[Execute approved runbook]
    L --> M[Verify SLI and business recovery]
    M --> N[Close, hand off and record follow-ups]
```

### 4.1. Typical Document Flow

1. An alert detects a condition requiring attention.
2. The on-call engineer reads the alert summary and determines whether this is a standalone operation or a situation requiring coordination.
3. If the scope is narrow, open the corresponding runbook and proceed according to preconditions.
4. If the impact is broad or the cause is unclear, activate the playbook.
5. The playbook defines severity, Incident Commander, workstreams, and update cadence.
6. Teams use runbooks to gather evidence or execute mitigation.
7. The Incident Commander synthesizes results, selects an option, and monitors impact.
8. The team verifies that SLI/SLO, data, and backlog have recovered.
9. The playbook guides incident closure, handoff, and follow-up creation.

### 4.2. Avoiding Content Duplication

Do not copy the full set of database commands into every playbook that might involve a database. Place the technical operation in a single runbook with an owner and version; the playbook only describes when to invoke the runbook, what inputs to provide, and how to use the result to make a decision.

If a playbook contains a specialized step that appears in only one scenario, it can be described directly. However, procedures with side effects, specific permissions, or dedicated checks should have their own specialized runbooks.

## 5. Structure of a Good Runbook

A runbook must be clear enough for any qualified person to execute the task, even if they are not the author. Each step needs an action, conditions, expected result, and instructions on what to do when the result differs from expectations.

### 5.1. Recommended Sections

| Section | Content |
|---|---|
| Title/ID | Name and stable identifier of the procedure |
| Purpose | What problem the task resolves |
| Scope | Service, environment, resource, and applicable cases |
| Owner | Responsible team, reviewer, and contact path |
| Trigger | Which alert, ticket, maintenance schedule, or request leads to the runbook |
| Preconditions | Required permissions, approvals, system state, backups, and tools |
| Risk/impact | Side effects, downtime, data, or dependencies that may be affected |
| Procedure | Sequential steps, commands/queries, and expected results |
| Decision/stop points | Conditions to stop, not proceed, or escalate |
| Rollback/recovery | How to revert or handle an incomplete state |
| Verification | Metrics, SLIs, logs, or business invariants confirming the result |
| Evidence | Information to record in the change/incident record |
| References | Dashboards, architecture, playbooks, and related documents |
| Maintenance | Version, review date, and next check schedule |

### 5.2. Writing Verifiable Steps

A well-structured step includes:

1. **Purpose:** what needs to be verified.
2. **Condition:** when to execute and what permissions are required.
3. **Action:** the specific command, query, or action.
4. **Expected result:** what values/states are normal.
5. **If different:** where to stop, what to collect, and whom to call.

Unclear example: "Check the database and increase the pool if needed."

Better example: "Open the pool dashboard for the affected service and region. Compare active, idle, pending acquire, and timeouts against the baseline. If pending increases while database CPU/lock wait is already high, do not increase the pool; switch to the database saturation runbook and escalate to DBA. Only change the pool limit when the database has headroom and the change is approved."

### 5.3. Distinguishing Read-Only from Mutating Operations

Clearly mark read-only steps versus steps with side effects. Steps involving restarts, failovers, scaling, replays, data fixes, credential revocation, or network policy changes must state the corresponding permissions and approvals.

Do not include a dangerous command in a runbook without documenting:

- The environment and resource to confirm.
- Blast radius.
- Conditions under which running is permitted.
- Pre- and post-execution checks.
- How to stop or revert.
- Who has approval authority if required.

Do not use vague placeholders like `PROD_CLUSTER` without showing how to verify the context. A command valid in staging can cause severe consequences if the on-call engineer runs it in production or the wrong region by mistake.

## 6. Structure of a Good Playbook

A playbook needs to help a team organize a response to a situation, even when the cause is not yet known. It must define assessment methods, roles, workstreams, decision points, and closure criteria.

### 6.1. Recommended Sections

| Section | Content |
|---|---|
| Scenario/ID | Situation, scope, and playbook identifier |
| Purpose | Outcome to achieve when handling the situation |
| Activation criteria | Triggers, severity, or activation indicators |
| Initial assessment | Questions to assess impact and urgency |
| Roles | Incident Commander, technical lead, communications lead, service/domain owners |
| Workstreams | Parallel investigation or mitigation tracks |
| Decision points | Conditions for selecting branches, continuing, rolling back, or escalating |
| Communications | Who updates whom, via which channels, and at what cadence |
| Mitigation options | Choices, trade-offs, and limits |
| Linked runbooks | Specific procedures invoked in each branch |
| Recovery criteria | SLI/SLO, correctness, backlog, and dependencies requiring recovery |
| Handoff/closure | Shift handoff, incident closure, and follow-ups |
| Evidence/timeline | Decisions, data, and timestamps to preserve |
| Maintenance | Owner, version, exercises, and review date |

### 6.2. Defining Triggers and Scope

A playbook should not activate merely because a single metric crosses a threshold without appropriate criteria. Explicitly state triggers from alerts, SLI/SLO, user reports, security events, or Incident Commander decisions.

Initial scope may be inaccurate. The playbook should require updating the scope as new evidence arrives: affected services, regions, tenants, operations, versions, dependencies, and time windows.

### 6.3. Clear Role Assignment

Common roles include:

- **Incident Commander (IC):** coordinates, sets priorities, manages the decision log, and prevents multiple teams from issuing conflicting directions.
- **Technical Lead:** coordinates technical investigation and proposes mitigations.
- **Service Owner:** accountable for service behavior and SLIs.
- **Domain/Data Owner:** assesses correctness and business/data impact.
- **Communications Lead:** updates stakeholders and issues notifications per policy.
- **Scribe/Recorder:** logs timeline, evidence, decisions, and action items.
- **On-call/Operators:** execute assigned runbooks and report results.

For small incidents, one person may hold multiple roles. As impact grows, separate roles so the coordinator is not pulled into executing a single technical operation.

### 6.4. Workstreams and Decision Points

A playbook should enable parallel investigation while maintaining synchronization points. For example, during a database outage:

- One group checks connectivity and failover state.
- One group checks application errors, pools, and timeouts.
- One group verifies replication, backups, and data integrity.
- The IC synthesizes evidence before choosing failover, traffic reduction, or degraded mode.

Do not allow teams to independently execute multiple potentially conflicting changes. Actions affecting the same resource must have a single clear owner/approver.

## 7. Comparison Across Scenarios

| Scenario | Suitable Runbook | Suitable Playbook |
|---|---|---|
| Expiring certificate | Verify certificate, rotate, and check chain | Respond to widespread TLS outage if rotation fails |
| Queue backlog | Inspect consumer, partition, lag, and scale within limits | Coordinate backlog delaying workflows across multiple services |
| Database | Check replica lag, connection pool, or backup | Handle database outage, failover, and data verification |
| Release | Roll back a deployment under approved conditions | Coordinate release-induced incident affecting multiple services/regions |
| Security | Revoke a credential per procedure | Respond to suspected credential compromise across multiple systems |
| Data integrity | Run a defined reconciliation query | Coordinate investigation and remediation of corrupted data across domains |

A situation may require both. For example, a database outage playbook may invoke a replication check runbook, a failover runbook, a traffic-shifting runbook, and a post-failover data verification runbook.

## 8. Example Runbook: Inspecting and Handling a Stalled Consumer

### 8.1. Purpose

Determine why a consumer group is not processing messages and safely restore processing without creating duplicate side effects or overloading downstream dependencies.

### 8.2. Triggers and Preconditions

Triggers may include a consumer unavailable alert, a processing rate of 0 while the arrival rate is greater than 0, or oldest message age exceeding the deadline.

Before taking action:

- Confirm the environment, cluster, topic/queue, and consumer group.
- Confirm owner and access permissions.
- Open dashboards for backlog, worker health, DLQ, and downstream capacity.
- Check whether messages are currently in-flight or transactions are active.
- Check recent release/config changes near the stall time.

### 8.3. Steps

1. Check consumer group membership and the number of active consumers.
2. Compare arrival rate, processing rate, queue depth, and oldest message age.
3. Inspect worker logs by error class, partition, and release version.
4. Check whether dependencies such as the database/provider are timing out or rate-limiting.
5. If workers crash due to a known error and downstream is healthy, restart via the approved orchestration mechanism.
6. If a poison message causes repeated consumer stops, identify the message and apply the quarantine/DLQ procedure; do not skip business-critical messages without owner approval.
7. If concurrency needs to be increased, check partition count, ordering requirements, and downstream headroom first.
8. Monitor consumer group rebalance, processing rate, and backlog drain.
9. Verify messages are processed correctly, there are no duplicate side effects, and the completion SLI recovers.

### 8.4. Stop Conditions

Stop actions and escalate if message commit state cannot be determined, the DLQ contains critical data, increasing concurrency saturates downstream, or duplicates/invariant violations appear.

### 8.5. Results to Record

Record queue/group, partition, timestamp, worker version, confirmed cause, action taken, count of processed/retried/DLQ messages, and recovery evidence. If this is part of a larger incident, update the playbook/incident record rather than only closing the consumer ticket.

## 9. Example Playbook: Widespread Service Degradation

### 9.1. Goal and Triggers

The playbook activates when the SLI of a critical service degrades significantly, multiple operations fail, or impact spreads across multiple regions/tenants. Triggers may come from Critical/High alerts, reports from multiple customers, or an on-call decision per policy.

The goal is to reduce user impact, determine scope, select safe mitigation, maintain updates, and verify recovery.

### 9.2. Phase 1 — Confirm and Assess Impact

1. Confirm the alert/symptom using the SLI dashboard and check telemetry freshness.
2. Identify affected services, operations, regions, tenant classes, and versions.
3. Determine start time and degradation magnitude relative to baseline/SLO.
4. Check correctness/data loss/security signals; hard invariants must take priority.
5. Trigger the appropriate incident severity and designate an IC if thresholds are exceeded.
6. Create an incident timeline and coordination channel.

### 9.3. Phase 2 — Organize Parallel Investigation

The IC assigns workstreams:

- Application: error class, traces, threads/GC, and release changes.
- Data: query latency, locks, replication, connections, and correctness.
- Dependency: provider status, timeouts, quotas, and circuit breakers.
- Platform/network: nodes, DNS, TLS, routing, and capacity.
- Business: workflow completion, pending/unknown transactions, and customer impact.

Each team reports back evidence, scope, and recommendations. Do not execute failover, replay, or rollback solely on an unverified hypothesis if the action can cause major side effects.

### 9.4. Phase 3 — Select Mitigation

Depending on evidence, options may include:

- Pausing rollout or rolling back a release if regression correlation is clear and schema/data are compatible.
- Disabling a feature flag or switching to degraded mode.
- Reducing producer rate or throttling non-essential workloads.
- Shifting traffic away from a failing region/instance if health and data consistency permit.
- Failing over a dependency per runbook if conditions are confirmed.
- Pausing jobs/batches exhausting resources.
- Triggering data reconciliation procedures if business state is uncertain.

The IC records the decision, approver, risks, and stop conditions. Each specific operation is executed using its corresponding runbook.

### 9.5. Phase 4 — Verify Recovery

Do not rely solely on an alert transitioning to resolved. Verify:

- Availability, latency, completion, and correctness SLIs.
- Error rate by operation/region/tenant.
- Queue backlog and oldest age.
- Database/replica/dependency health.
- Pending/unknown transactions and reconciliation.
- Secondary side effects caused by mitigation such as retry storms or reconnect storms.
- Signals over a sufficiently long observation window after changes.

### 9.6. Phase 5 — Closure and Handoff

The IC confirms impact is controlled, stakeholders are updated, action items have owners/deadlines, and incoming shifts know the status. A post-incident review is scheduled per policy; playbooks/runbooks are updated if missing or outdated steps were discovered.

## 10. How to Write Decision Points in a Playbook

A good decision point explicitly states the required evidence, the decision maker, and the action branches.

Examples:

| Decision Question | Required Evidence | Handling Branch |
|---|---|---|
| Is the release causing a regression? | Canary vs. stable SLI, release timeline, trace/error fingerprint | If strongly correlated and rollback-compatible: pause/rollback; if unclear: hold and investigate |
| Can the database fail over safely? | Primary/replica state, replication lag, quorum/consistency, backup/recovery state | Fail over only per runbook and approval; if data is inconsistent, escalate to DBA/domain owner |
| Should worker concurrency be increased? | Arrival/processing rate, downstream headroom, partition/order constraints | Increase stepwise within budget or hold limits and throttle producer |
| Can messages be replayed? | Commit state, idempotency key, DLQ reason, downstream side effects | Bounded replay if idempotent; if state is unknown, reconcile first |
| Can the incident be closed? | SLI, correctness, backlog, customer impact, and mitigation stability | Close when recovery criteria are met; otherwise continue incident or hand off |

Do not write "rollback if needed" without specifying who decides, what evidence to inspect, and which compatibility conditions must be met.

## 11. Permissions, Approvals, and Automation Boundaries

Runbooks and playbooks must clarify who is authorized to perform each action. An on-call engineer may be permitted to restart a worker but not to fail over a database or modify a ledger. The Incident Commander coordinates but does not necessarily have technical permissions to execute every operation.

Action classification:

- **Read-only:** viewing metrics, logs, traces, resource states, or running inspection queries.
- **Low-risk reversible:** pausing a consumer, reducing traffic, or toggling off a re-enableable feature flag, if pre-approved.
- **High-impact:** failover, schema changes, large-scale replays, data fixes, credential rotation/revocation, or network policy changes.
- **Irreversible/compensating:** deleting data, sending irreversible transactions/notifications, or altering business state.

For high-impact actions, documents must state the approver, preconditions, blast radius, verification method, and recovery plan. Do not automate an operation solely because a script can be written; automation requires least privilege, auditing, guardrails, and a stop mechanism.

## 12. Document Linking and Metadata

To help on-call engineers find the right document, use stable IDs and an ownership-backed catalog.

A catalog may store:

| Field | Meaning |
|---|---|
| `document_id` | Stable ID of the runbook/playbook |
| `document_type` | `runbook` or `playbook` |
| `title` | Document title |
| `service/domain` | Applicable scope |
| `owner` | Responsible team |
| `trigger/alert_ids` | Alerts or situations leading to the document |
| `severity` | Applicable severity level, if any |
| `related_documents` | Linked documents |
| `version` | Content version |
| `last_reviewed` | Date of most recent review |
| `next_review` | Next scheduled review milestone |
| `approval` | Approver person/role if required |

Alerts can link to a runbook for specific tasks or to a playbook for broad incidents. Documents should link bidirectionally when relationships are clear: playbooks point to runbooks; runbooks state which situations/alerts may require activating a playbook.

Do not use personal URLs, local files, or links without on-call access permissions. Verify RBAC and links using an actual on-call account.

## 13. Version Management and Document Lifecycle

Runbooks and playbooks are operational assets that become outdated when systems, permissions, or dependencies change.

### 13.1. Events Triggering a Review

- Changes to architecture, topology, or dependencies.
- Changes to alert thresholds, metrics, dashboards, or SLOs.
- Changes to release, migration, rollback, or recovery mechanisms.
- Changes to owners, on-call schedules, or escalation policies.
- Changes to access permissions, secret management, or security policies.
- Incidents or game days uncovering missing or confusing steps.
- Tooling or command syntax changes.

### 13.2. Periodic Review

Every document needs an owner and a review cycle based on risk level. Documents used in Critical incidents must be checked more frequently than rarely used procedures. Reviews are not just proofreading text; they must verify that dashboards, links, permissions, commands, outputs, and rollbacks still work.

### 13.3. Do Not Silently Rewrite History

Maintain versions or change history so responders know which instructions were used at the time of an incident. If a dangerous operation changes, announce it and retire the old version; do not allow two versions with differing content to both be discoverable via alerts.

## 14. Testing Runbooks and Playbooks

Documentation is only valuable when users can execute it.

### 14.1. Testing Runbooks

- Verify links and access permissions.
- Run read-only steps and confirm expected outputs.
- Rehearse operations with side effects in an appropriate environment.
- Check preconditions and stop conditions.
- Verify rollback/recovery procedures.
- Measure execution time and identify ambiguous steps.
- Have someone other than the author execute it to test clarity.

### 14.2. Testing Playbooks

- Tabletop exercises with a scenario and time-based information injects.
- Test severity activation, IC designation, and role assignment.
- Evaluate how workstreams report evidence and synthesize decisions.
- Rehearse communications and shift handoffs.
- Test decision points when the initial hypothesis is wrong.
- Verify recovery criteria and incident closure procedures.
- Record time to detect, confirm, mitigate, and recover.

### 14.3. Game Days and Fault Injection

Game days can test both runbooks and playbooks in a controlled environment. They require defined scope, safety guardrails, a facilitator, stop conditions, and a plan to restore the environment. Do not cause real production outages without approval and a user-protection plan.

## 15. Measuring Operational Documentation Quality

Do not measure only the number of runbooks/playbooks created. Measure their usability and effectiveness.

Metrics to track:

- Percentage of critical alerts with an appropriate runbook/playbook.
- Percentage of documents with a valid owner and current review date.
- Percentage of links/dashboards/commands verified.
- Percentage of runbooks completed during drills without asking the author.
- Time from alert to scope identification.
- Time from root cause identification to mitigation.
- Number of times documentation led to an incorrect or unsafe action.
- Number of outdated steps discovered post-incident.
- Percentage of post-incident review action items updated into documentation.

Do not use MTTR alone to judge documentation quality. Severity, complexity, and dependencies vary. Combine quantitative data with responder feedback and drill results.

## 16. Runbook Template

```yaml
document:
  id: RB-DB-POOL-001
  type: runbook
  title: "Inspect and handle database connection pool saturation"
  service: order-api
  owner: order-platform
  trigger:
    alert_ids:
      - DB-POOL-001
  scope:
    environments: [production]
    operations: [database_access]
  preconditions:
    - "Confirm correct cluster, region, and service"
    - "Read-only access to inspect pool and database"
    - "Approval prior to changing pool settings or restarting"
  steps:
    - id: inspect-pool
      action: "Inspect active, idle, pending, and acquire timeouts"
      expected: "Values can be compared against baseline"
      on_unexpected: "Continue inspecting DB sessions and lock waits"
    - id: inspect-database
      action: "Inspect CPU, active sessions, query latency, and lock waits"
      expected: "Database has headroom per capacity budget"
      on_unexpected: "Do not increase pool; escalate to database-oncall"
  stop_conditions:
    - "Unable to identify blocker or transaction owner"
    - "Database is already saturated"
    - "Action requiring approval has not been approved"
  recovery_verification:
    - "Pending acquire and timeouts return to normal thresholds"
    - "API SLI recovers"
  evidence:
    - "Alert ID, time range, and dashboard snapshot/reference"
    - "Action, actor, approval, and result"
```

This template illustrates structure, not an executable configuration. Actual commands and thresholds must come from approved systems, capacity budgets, and policies.

## 17. Playbook Template

```yaml
document:
  id: PB-SERVICE-DEGRADATION-001
  type: playbook
  title: "Coordinate response to widespread service degradation"
  owner: reliability-operations
  activation:
    signals:
      - "Critical SLI breach"
      - "Multiple critical operations degraded"
      - "Confirmed data/security invariant violation"
  initial_assessment:
    questions:
      - "Which users and workflows are affected?"
      - "What is the scope by region, tenant, version, and dependency?"
      - "Is there data loss, correctness, or security risk?"
  roles:
    incident_commander: "[on-call role]"
    technical_lead: "[service/platform role]"
    communications_lead: "[communications role]"
    scribe: "[incident recorder]"
  workstreams:
    - name: application
      runbooks: ["[application diagnostics runbook]"]
    - name: data
      runbooks: ["[database and reconciliation runbooks]"]
    - name: dependency
      runbooks: ["[provider/dependency runbooks]"]
  decisions:
    - question: "Release regression confirmed?"
      evidence: "Canary/stable SLI, release timeline, error fingerprint"
      actions: [pause_rollout, rollback_if_compatible, continue_investigation]
    - question: "Can traffic be failed over safely?"
      evidence: "Health, consistency, replication and capacity"
      actions: [approved_failover, degraded_mode, escalate]
  recovery_criteria:
    - "Critical SLI returns within approved range"
    - "Business correctness and backlog are verified"
    - "No secondary saturation from mitigation"
  closure:
    - "Stakeholders updated"
    - "Decision log and timeline complete"
    - "Follow-up owners and due dates assigned"
```

This template shows how a playbook coordinates roles and decision points while delegating specific operations to runbooks. Role names, triggers, actions, and recovery criteria must be tailored to the actual service.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling every document a runbook | Situational docs lack coordination and decision points | Classify by specific task vs. multi-branch situation |
| Playbook is just a list of commands | Lacks impact assessment, roles, or decisions | Add activation, roles, workstreams, and recovery criteria |
| Runbook just says "check" | Responders do not know what to look at or what is abnormal | Specify dashboard/query, expected result, and next step |
| Missing preconditions | Commands run in the wrong environment or without approval | Verify scope, permissions, and state before operating |
| Not separating read-only from side effects | Risk of unintended state changes | Mark risks, approvals, and rollbacks |
| Playbook assumes root cause upfront | Investigation gets misdirected when initial guess is wrong | Use evidence-based decision points |
| Copying commands across many docs | Versions diverge and become hard to maintain | Use dedicated runbooks linked from playbooks |
| No Incident Commander | Multiple teams issue conflicting instructions | Define roles and escalation by severity |
| No recovery criteria | Incident closed before users/data have recovered | Verify SLIs, correctness, and backlog |
| Documentation never rehearsed | Outdated steps surface only during real incidents | Run tabletops, game days, and post-incident reviews |
| No owner/version | Docs go stale and no one takes responsibility | Use a catalog, review cycle, and change history |

## 19. ORR Checklist for Runbooks and Playbooks

Reviewers need to confirm:

1. Critical alerts and situations have appropriate operational documentation.
2. Runbooks are used for specific operations; playbooks are used for situations requiring coordination and decisions.
3. Every document has an ID, owner, scope, version, and review date.
4. Runbooks have triggers, preconditions, steps, expected results, stop conditions, and verification.
5. Actions with side effects clearly state permissions, approvals, blast radius, and recovery methods.
6. Playbooks have activation criteria, initial assessment, severity, roles, and communications.
7. Playbooks have workstreams, decision points, linked runbooks, and recovery criteria.
8. Service owner, domain owner, dependency owner, and on-call are defined.
9. Dashboards, alerts, runbooks, and playbook links open with on-call permissions.
10. Methods exist to record evidence, decision logs, timelines, and handoffs.
11. Runbooks have been trial-executed by someone other than the author.
12. Playbooks have undergone tabletop/game day exercises covering key branches.
13. A process exists to update documentation after releases, architecture changes, and incident reviews.
14. Automated actions have guardrails, auditing, and a stop mechanism.

Release-blocking gaps include: critical production operations lacking safe instructions; Critical situations lacking a playbook or coordinator; missing owners/approvals for high-impact actions; missing recovery verification criteria; or documentation not tested using an on-call account. Exceptions require an authorized risk acceptor, compensating controls, and an expiration date.

## 20. Completion Criteria

An operational documentation set is ready for ORR when an on-call responder can answer:

- Is this a specific operation or a situation requiring coordination?
- Should I open a runbook or activate a playbook?
- Do I have the right permissions and scope before executing?
- What result proves each step succeeded?
- When must I stop and call the owner/approver?
- How does the playbook assign roles and synthesize evidence?
- Which runbook is invoked on each branch?
- Which SLIs, data, and backlogs must recover before closure?
- Who is responsible for updating documentation after changes or incidents?

Runbooks and playbooks complement each other: runbooks make specific operations repeatable and controlled; playbooks help teams organize disciplined responses to complex and uncertain situations. When both are linked to alerts, dashboards, owners, permissions, and recovery evidence, teams can respond to production incidents more consistently and demonstrate operational capability in ORR.

# Synchronizing Incident Management Tools with Work Management Systems

Incident management and work management serve two distinct purposes, yet they must connect seamlessly within the same workflow. An incident system helps responders establish severity, command, recovery state, impact, and timelines. A work management system turns required follow-ups into work items with owners, deadlines, dependencies, priorities, and progress tracking. If the two systems are out of sync, action items can be forgotten after an incident closes; if synchronization is poorly controlled, a task status change could accidentally close an incident, or a stale update could overwrite a new decision from the Incident Commander.

This lesson belongs to the **Tools and Automation** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides the design of integrations between incident management and work management systems such as Jira, ServiceNow, Azure DevOps, Linear, or internal tools. The focus is on entity modeling, linking incidents/tasks/problems/changes/postmortem actions, field-level sources of truth, status/severity/priority mapping, ownership and SLAs, one-way vs. bidirectional sync, webhooks/APIs/polling, idempotency, retries, conflict resolution, access control, auditing, and integration operations.

> **Principle:** An incident is the coordination record for active response; a work item is a commitment to execute an action. Link them to preserve context and accountability, but do not merge their two states into one. Every field needs an authoritative source, every sync requires correlation/idempotency, and every integration failure must be visible, retried, or queued for handling.

Tool names, fields, statuses, SLAs, and payloads in this lesson are training examples. Jira, ServiceNow, Azure DevOps, Linear, and internal platforms have different API models, permissions, and workflows. Do not apply sample configurations directly to production; verify schemas, connectors, permissions, change policies, and owners for each system.

## 1. Why Integrate Incident Management with Work Management?

During an incident, the team can generate several types of actions:

- Immediate mitigation to restore service;
- Root-cause investigation or hypothesis verification;
- Data, configuration, code, or infrastructure fixes;
- Tracking residual risk after the service stabilizes;
- Writing postmortems and executing corrective/preventive actions;
- Improving alerts, runbooks, tests, capacity, or processes;
- Creating problem/change requests or compliance tasks.

Incident systems are typically optimized for response speed, severity, timelines, command, and communications. Work management systems are typically optimized for backlogs, assignments, sprints/projects, dependencies, estimates, due dates, approvals, and progress reporting.

Proper integration ensures that: every action item has a trackable work item; owners and deadlines are not lost when an incident moves to resolved; management has visibility into the remediation backlog and overdue items; responders can jump from an incident to a task and back; postmortem action completion rates are measurable; and incident-related changes go through the change workflow.

Not every alert or timeline note warrants a task. Create work items only for work that needs an owner, an expected outcome, and ongoing tracking beyond the immediate moment.

## 2. Distinguishing Entities Before Designing Mappings

| Entity | Purpose | Example |
|---|---|---|
| **Incident** | Coordinates response to an event causing or risking disruption | Checkout SEV2 |
| **Task/Work item** | An action with an assignee and expected outcome | Increase database capacity |
| **Bug/Defect** | Product or technical flaw requiring a fix | Retry handler creates duplicates |
| **Problem** | Root-cause investigation or group of recurring incidents | Connection pool exhaustion |
| **Change request** | Controlled modification to production | Increase connection limit |
| **Postmortem action** | Post-incident improvement action | Add alert for queue age |
| **Epic/Initiative** | Groups multiple work items under a larger objective | Reliability improvement Q1 |
| **Release/Deployment** | Release package containing changes | Checkout API v3.8 |

One incident can link to multiple tasks, problems, changes, and postmortem actions. One task can link to multiple incidents if it represents shared remediation, but the relationship must be explicitly recorded without duplicating work solely to give every incident a separate task.

## 3. Choosing a Linking Model

### 3.1. Is the Incident a Parent or Just a Reference?

| Model | Organization | Best suited when |
|---|---|---|
| **Incident as parent** | Incident acts as parent/container for tasks | Work system clearly supports parent-child relationships |
| **Linked records** | Incident and work item are independent entities connected via relations/references | Both systems have separate workflows and permissions |
| **Incident project/epic** | Creates a project/epic for a major incident with tasks underneath | Prolonged incidents spanning multiple teams/workstreams |

Do not force an incident into a "bug" issue type if the work system's workflow cannot properly represent severity, commander, and incident state. Similarly, do not use an epic in place of an incident if dedicated timelines, paging, impact tracking, and audits are required.

### 3.2. Relationships Must Be Explicitly Represented

A relation may include:

- `caused_by` — incident is linked to a defect/problem;
- `mitigated_by` — task/change contributed to reducing impact;
- `remediated_by` — work item addresses the underlying cause;
- `follow_up` — remaining work after the incident;
- `documents` — work item holds analysis/evidence;
- `duplicates` — duplicate task that was merged;
- `blocks` / `blocked_by` — dependency between work items.

Relation names depend on the system; keep semantics consistent within the integration layer.

### 3.3. One Incident Has Many Tasks, Not One Task per Alert

For instance, a database incident may have tasks for platform, application, data, security, and customer communications. A new alert with the same underlying cause can be appended to the existing incident without spinning up an entirely new set of projects/tasks.

## 4. Defining Source of Truth Per Field

This is the most critical decision in bidirectional integrations. Never let two systems overwrite the same field without clear precedence rules.

| Field | Recommended source | Rule |
|---|---|---|
| Incident severity | Incident system / IC | Work system only displays or receives a snapshot |
| Incident state | Incident system / IC | Do not auto-close an incident when a task completes |
| Commander | Incident system | May map to assignee/watchers, but does not replace incident owner |
| Incident impact/scope | Incident system | Work item references the related scope |
| Work item status | Work management system / task owner | Synced back to incident as progress |
| Work item assignee | Work management system / team owner | Does not automatically change commander |
| Due date | Work management system, per SLA/policy | Incident only displays deadline and overdue status |
| Work priority | Work management system | Do not directly infer incident severity |
| Postmortem action acceptance | Incident/problem governance | Work item status is progress evidence, not approval |
| Change approval | Change management system | Task completion does not replace approval |
| Resolution summary | Incident system | Work item can provide implementation notes |

The source of truth can vary per field. Document this mapping in an integration contract and manage its versions.

### 4.1. Do Not Equate Severity and Priority

Severity describes the impact of an incident; task priority describes the execution order of work in a backlog. A SEV1 incident can generate tasks with different priorities depending on deadlines, dependencies, and effort; a high-priority task may be unrelated to any active incident.

### 4.2. Do Not Equate Incident State and Task Status

Incident `RESOLVED` does not mean all remediation tasks are `DONE`. Task `DONE` does not mean the incident is `RESOLVED`. Postmortem actions can span weeks after the service has stabilized.

## 5. Status Mapping Between the Two Systems

### 5.1. Separate State Machines

Example incident state machine:

```text
TRIGGERED -> ACKNOWLEDGED -> INVESTIGATING
          -> MITIGATING -> MONITORING -> RESOLVED
                                  \-> REOPENED
```

Example work item state machine:

```text
BACKLOG -> READY -> IN_PROGRESS -> IN_REVIEW -> DONE
                    \-> BLOCKED
                    \-> CANCELLED
```

Never directly map `RESOLVED = DONE`. An incident can be resolved while tasks remain open; a completed task may only be part of a mitigation.

### 5.2. Mapping Should Be a Semantic Projection

| Incident event/state | Work system action | Notes |
|---|---|---|
| Incident declared | Create linked work item if concrete action exists | Do not create empty tasks |
| Mitigation assigned | Create task with owner and target | Link incident ID |
| Incident monitoring | Update context/impact on related tasks | Tasks continue following their own workflow |
| Incident resolved | Append resolution reference | Do not auto-close tasks |
| Postmortem approved | Create corrective actions | With owner/deadline |
| Task blocked | Send progress signal back to incident/problem record | Do not automatically alter incident severity |
| Task done | Record completion evidence/link | Do not automatically conclude root cause is fixed |
| Incident reopened | Notify and link existing work items | Reassess scope; do not unconditionally create duplicates |

### 5.3. State Mapping Must Support Non-Equivalent States

Some work systems lack `MONITORING` or `REOPENED` states. Use custom fields or relation metadata instead of forcing them into `IN_PROGRESS` without recording the reason.

## 6. Severity, Priority, SLA, and Deadlines

### 6.1. Intentional Mapping

Policies can suggest initial priority or due dates for tasks created from incidents based on: incident severity at creation time; system business criticality; residual risk level; work item type; regulatory/customer commitments; dependencies and required effort; and change windows and release cadence.

Mapping only sets initial values. Task owners/managers may adjust them per policy; every change must record actor and reason.

### 6.2. Do Not Blindly Copy Deadlines

A SEV1 incident does not mean every postmortem action must be completed within an hour. Separate: mitigation deadline during the incident; corrective action deadline; task response/triage SLA; due date by risk/priority; and legal/customer deadlines if applicable.

### 6.3. Escalation When Tasks Are Overdue

Overdue rules should distinguish active-incident tasks from follow-up tasks. For active-incident tasks, escalation can go back to the IC/lead. For postmortem actions, escalate via the action owner, manager, or risk owner. Do not page on-call responders whenever a backlog task is overdue unless policy explicitly requires it.

## 7. Ownership and Assignment

### 7.1. Separating Roles

| Role | Responsibility |
|---|---|
| **Incident Commander** | Coordinates the incident, decides severity/state, and sets response priorities |
| **Incident lead/technical lead** | Analyzes and coordinates mitigation |
| **Work item assignee** | Executes the specific work |
| **Work item owner/team lead** | Accountable for progress and resources |
| **Data/business owner** | Accepts business/risk outcomes |
| **Change approver** | Approves production changes |
| **Problem manager** | Coordinates systemic root-cause investigation and long-term remediation |

One person may hold multiple roles, but the record must explicitly reflect which role is being performed.

### 7.2. Avoiding Unassigned Work Items

If a work item is created automatically without an identified assignee, assign it to the owning team/queue with a triage due date per policy. Do not randomly assign it to the on-call responder if they are not responsible for executing the remediation.

### 7.3. Ownership Handoff

When a task transfers between teams or assignees, synchronization must preserve the history of assigner/recipient, timestamp, reason, and acceptance if required by process. Changing an assignee in the work system alone must never silently change the Incident Commander.

## 8. Creating Work Items from Incidents and Postmortems

### 8.1. When to Create a Task

Create a task when there is: a specific action; verifiable acceptance outcome; an owner or owning team; a deadline/target; dependencies or approvals; and evidence or an incident link.

Do not create tasks for every temporary investigation question without a clear deliverable. Record hypotheses in the incident timeline; convert them to tasks once trackable work is identified.

### 8.2. Minimum Work Item Content

An incident-linked task should contain:

- Action- and outcome-oriented title;
- Incident ID and incident link;
- Problem/postmortem reference if applicable;
- Impact/risk to be reduced;
- Verifiable acceptance criteria;
- Owner/team, priority, due date;
- Dependencies and change requirements;
- Evidence/implementation links;
- Update cadence or escalation rule.

Good title example: "Add idempotency check to payment capture retry". Vague titles like "Fix incident" are insufficient for delegating work.

### 8.3. Converting Postmortem Actions into Backlog Items

Postmortem actions should be categorized as: Prevent recurrence, Reduce blast radius, Improve detection, Improve response, Improve recovery, Improve data integrity, or Improve communication/governance.

Each action includes expected outcome, owner, due date, priority/risk, verification method, and incident reference. Do not create a generic "improve reliability" task as a substitute for concrete actions.

## 9. One-Way or Bidirectional?

### 9.1. One-Way Sync

For example: the incident system creates a task in the work system and subsequently only receives status/progress updates back.

Pros: fewer conflicts, clear ownership, easy auditing. Cons: some updates in the work system may need manual updates or a separate flow.

### 9.2. Bidirectional Sync

Allows updating selected fields on both sides. Use only when there is: a per-field source of truth; clear conflict resolution; `version`/`updated_at`/actor tracking; idempotency and loop prevention; auditing and ownership; and thorough testing for stale updates, duplicate webhooks, and partial failures.

Do not enable bidirectional sync for all fields by default. Select a small set of fields with clear semantics.

### 9.3. Field Ownership Matrix

| Field | Incident → Work | Work → Incident |
|---|---|---|
| Incident ID/link | Create/set | Read-only reference |
| Incident severity | Set snapshot | Do not write back |
| Incident state | Set context | Do not write back |
| Task status | Do not manage after create | Sync progress |
| Task assignee | May suggest team | Sync assignee if per policy |
| Task due date | May propose | Sync confirmed deadline |
| Acceptance evidence | May link | Append completion reference |
| Resolution summary | Read-only context | Do not auto-edit incident resolution |

### 9.4. Preventing Sync Loops

If the incident system updates a work item, the resulting webhook from the work system must not trigger an identical update back. Use integration actor IDs, source system tags, event IDs, idempotency keys, and field-level diffs. Ignore events emitted by the integration itself if the payload/version has not changed, while still recording audit logs per policy.

## 10. Integration Architecture

### 10.1. Direct API/Webhooks

Suitable when volume is low or integration needs are simple. Requires authentication, schema validation, rate limits, timeouts, retries, idempotency, and an error queue.

### 10.2. Event Bus/Integration Service

Suitable when connecting multiple incident/work systems, requiring decoupling, durable buffering, centralized mapping/versioning, and observability. Requires operating consumers, DLQs, replays, ordering, and a schema registry.

### 10.3. iPaaS/No-Code Workflows

Suitable for quickly connecting SaaS tools. Requires workflow versioning, secret management, owners, environment separation, testing, error branches, retries, and auditing. Incident-critical workflows should not be built by a single person without a review process.

### 10.4. Reference Architecture

```mermaid
flowchart LR
    I["Incident system"] --> O["Outbox / integration gateway"]
    O --> Q["Durable queue"]
    Q --> M["Mapping + policy service"]
    M --> W["Work management API"]
    W --> H["Webhook / event stream"]
    H --> C["Correlation + idempotency"]
    C --> M
    M --> I
    M --> A["Audit / metrics / DLQ"]
```

The integration gateway maintains synchronized mappings and state. Both the incident and work systems remain the authoritative data sources for the fields they own.

## 11. Data Contract and Field Mapping

### 11.1. Mappings Must Be Versioned

Illustrative mapping contract:

```yaml
mapping_version: incident-work-v1

entities:
  incident:
    external_type: incident
    key: incident_id
  work_item:
    external_type: task
    key: work_item_id

links:
  - relation: follow_up
    from: incident.incident_id
    to: work_item.work_item_id

field_ownership:
  incident.severity: incident_system
  incident.state: incident_system
  work_item.status: work_system
  work_item.assignee: work_system
  work_item.due_date: work_system

status_projection:
  incident.RESOLVED: append_resolution_reference
  work_item.BLOCKED: append_progress_event
  work_item.DONE: append_completion_evidence

controls:
  idempotency_required: true
  preserve_source_event_id: true
  audit_all_mutations: true
```

This is an illustrative configuration. Real schemas must validate field types, required/optional attributes, enums, relations, permissions, and version compatibility.

### 11.2. Explicitly Storing Bidirectional Mappings

Maintain a link registry table containing: internal incident ID, external work item ID, relation type, source system, mapping version, `created_at`, `last_synced_at`, `last_source_event_id`, sync state, and error. Do not rely solely on titles or URLs to relocate records.

### 11.3. Custom Fields and Taxonomy

Define fields such as incident ID, severity snapshot, affected service, postmortem reference, corrective action type, and risk. Avoid creating too many overlapping custom fields; maintain a controlled vocabulary and an owner for the taxonomy.

## 12. Idempotency, Retries, and Duplicate Handling

### 12.1. Task Creation Must Be Idempotent

Webhooks can be resent; API timeouts can happen after a task has been created. Before retrying a creation call, query by external correlation key or idempotency key. A key can combine `incident ID + action ID + work system project/tenant`.

Never use the task title as a unique key; two separate actions can share the same title with different scopes.

### 12.2. Bounded Retries with Backoff

Network errors/429/5xx can be retried with exponential backoff and jitter within a retry budget. Validation/permission/schema errors generally should not be retried continuously; route them to a DLQ or integration error queue for owner resolution.

### 12.3. Duplicate Resolution

If a duplicate has already been created:

1. Preserve audit logs and external IDs;
2. Identify the canonical record;
3. Check which task already has comments/assignments/progress;
4. Merge/close the duplicate according to permissions;
5. Update the link registry;
6. Record in the incident timeline and notify affected owners.

Never silently delete duplicates, as this can erase history and assignments.

## 13. Conflict Resolution and Stale Updates

### 13.1. Version-Aware Updates

Each event/update should carry source version, `updated_at`, actor, and source system. If an update arrives that is older than the already-processed version, ignore it or send it to a conflict queue per policy. Timestamps alone may be insufficient when clock skew or eventual consistency exists.

### 13.2. Field-Level Merge

If incident state is owned by the incident system and task status is owned by the work system, update the two fields independently. Do not use last-write-wins across the entire record.

### 13.3. Conflicts Affecting Governance Require Human Review

For example: the work system marks a task `DONE` before acceptance criteria are confirmed by a verifier; a task is closed as a duplicate while the incident still requires remediation; an incident is reopened after the task was archived. The integration should record the conflict and require owner confirmation rather than guessing.

### 13.4. Auditing Conflicts

Store before/after values, source, actor, timestamp, mapping version, applied rule, and resolution decision. If a system cannot supply actor/version, narrow the scope of bidirectional sync.

## 14. Webhooks, Polling, and Event Delivery

### 14.1. Webhooks

Webhooks reduce latency, but they can duplicate, arrive out of order, or time out. Verify signatures/OAuth/mTLS, check event ID, schema version, timestamp, replay protection, and payload size. Acknowledge quickly after durable storage; process mapping asynchronously.

### 14.2. Polling/Reconciliation

Polling can catch missed events or webhook failures. Use `updated_since`/cursor/sequence if supported by the API, with reasonable page sizes and rate limits. Do not poll the entire backlog too frequently.

### 14.3. Hybrid

Use webhooks for near-real-time updates and periodic polling to reconcile. Record the last successful cursor, lag, and number of checked records. During a webhook outage, polling must be able to catch up without generating duplicates.

### 14.4. Ordering and Deletion

Do not assume events always arrive in order. Use version guards. When a task is deleted/archived, record a tombstone/reference and handle according to policy; do not automatically delete the incident link or lose evidence.

## 15. Security, Privacy, and Permission Mapping

### 15.1. Least Privilege

Integration identities should only hold necessary permissions: creating tasks, updating permitted fields, adding relations/comments, or reading statuses. Do not grant a shared admin token across both incident and work systems.

### 15.2. Permission Mismatches

A responder may view an incident without having access to a specific task/project; conversely, a task might contain customer data that should not be shared in an incident channel. Check audience/roles when generating links and avoid copying sensitive content into systems with broader access.

### 15.3. Data Minimization

Only sync incident ID, summary, service, severity snapshot, approved impact summary, action, acceptance criteria, and references. Do not copy raw logs, secrets, customer payloads, or the full timeline into the backlog.

### 15.4. Auditing and Token Lifecycle

Log integration actor, token identity/reference, action, target, timestamp, result, and request ID. Keep secrets in a vault/secret manager; enforce rotation, expiry, revocation, and alerts prior to credential expiration.

## 16. Change Management and Task Execution

A work item may require a production change. A `DONE` task does not mean the change has been approved or successfully deployed.

Workflows should link: work item to change request; change request to approver/risk/maintenance window; change request to deployment ID; deployment to runtime version/evidence; incident to mitigation/result; and post-change validation to task acceptance.

If a change is rolled back, the work item must reflect the outcome and the incident record must receive the evidence. Do not automatically close a task just because a pipeline reports success if runtime validation has not passed.

## 17. Postmortem Action Lifecycle

### 17.1. From Finding to Verified Completion

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted
    Proposed --> Rejected
    Accepted --> Ready
    Ready --> InProgress
    InProgress --> Blocked
    Blocked --> InProgress
    InProgress --> Implemented
    Implemented --> Verified
    Implemented --> Rework
    Rework --> InProgress
    Verified --> [*]
```

State names may differ in your work system. Always distinguish `implementation complete` from `verified effective`.

### 17.2. Acceptance Criteria

For example, the action "Add alert when CDC lag exceeds threshold" requires: rule under version control; tested alert firing/resolved states; accurate team routing; valid runbook link; tabletop or controlled test proving on-call receipt; owner confirmation; and evidence attached to the work item.

### 17.3. Measure Effectiveness, Not Just Task DONE Counts

Track recurrence, detection time, blast radius, recovery time, data integrity findings, and alert precision after an action is verified. A task marked done that fails to reduce risk needs review.

## 18. Failure Handling and Integration Operations

| Failure | Consequence | Handling |
|---|---|---|
| Incident API unavailable | Missing source context | Buffer in outbox, retry, keep incident ID |
| Work system API unavailable | Task not created/updated | Durable queue, DLQ, retry, and visible pending state |
| Duplicate webhook | Duplicate tasks/comments created | Event ID/idempotency registry |
| Schema drift | Mapping fails or fields dropped | Contract validation, version pinning, quarantine |
| Permission revoked | Sync rejected | Credential alert, owner, and controlled rotation |
| Rate limit | Backlog grows | Backoff, concurrency control, priority queue |
| Partial success | Task created but link registry not saved | Reconcile by idempotency/correlation key |
| Conflicting update | Field overwritten | Field ownership, version guard, conflict queue |
| Task archived/deleted | Broken link | Tombstone, archive reference, link health |
| Integration loop | Endless updates between both systems | Source event ID, integration actor, no-op detection |
| Audit sink unavailable | Changes untraceable | Durable spool, alert, and restrict sensitive mutations |

All pending/error states must be visible on an integration dashboard. Never let task creation fail silently during an active incident.

## 19. Synchronization Troubleshooting Runbook

### 19.1. Operational Procedure

1. Identify incident ID, action ID, and external work item ID.
2. Check integration health, credentials, rate limits, and queue lag.
3. Verify the source of truth for the mismatched field.
4. Look up event ID/idempotency key to check whether it was already processed.
5. Inspect error class: transient, validation, permission, conflict, or permanent.
6. Fix mapping/permissions/schema under change control if needed.
7. Safely replay events from DLQ or reconcile via polling.
8. Verify link registry, field values, relations, and audits.
9. Notify owners if tasks/assignments/deadlines changed.
10. Update the incident timeline and close the integration error once verified.

### 19.2. Stop Conditions

Pause sync when detecting incorrect field source of truth, rising duplicate mutations, broken mapping versions, token compromise, permission leaks, sync loops, or inability to write audit logs. Retain events in the durable queue/DLQ and switch to the defined manual workflow.

### 19.3. Manual Fallback

When the integration is unavailable, create work items using an approved template, record external IDs in the incident record, and mark sync state as `manual` along with actor and timestamp. When integration recovers, reconcile to prevent duplicates. Manual fallbacks require auditing just like automation.

## 20. Integration Evaluation Metrics

| Metric | Meaning | Interpretation |
|---|---|---|
| **Work item creation latency** | From action accepted to task created | Distinguish active incident vs. follow-up |
| **Link coverage** | Percentage of action items with valid work items/references | Do not create empty tasks to inflate ratio |
| **Sync success rate** | Percentage of events properly applied | Separate successful retries from errors |
| **Sync lag** | Delay from event → target update | Monitor by system/priority |
| **Duplicate work item rate** | Duplicate tasks caused by retries/wrong correlation | Classify root causes |
| **Conflict rate** | Conflicting field updates | Assess source-of-truth design |
| **Overdue remediation rate** | Overdue actions | Segment by risk/owner |
| **Verified action rate** | Actions verified for effectiveness | Different from task status `DONE` |
| **Integration error age** | Duration sync errors remain unresolved | Requires escalation and owner |
| **Postmortem action closure** | Percentage of corrective actions completed/verified | Track recurrence and risk reduction |

Do not optimize sync success by ignoring failed events. Measure completeness, correctness, timeliness, and traceability together.

## 21. Example Payload Creating a Work Item from an Incident

Illustrative JSON:

```json
{
  "event_id": "evt-action-204",
  "event_type": "INCIDENT_ACTION_ACCEPTED",
  "incident_id": "INC-2026-EXAMPLE-042",
  "action_id": "ACT-017",
  "mapping_version": "incident-work-v1",
  "source_system": "incident-management",
  "occurred_at": "2026-12-01T11:30:00Z",
  "work_item": {
    "type": "task",
    "title": "Add idempotency guard to payment capture retry",
    "description": "Prevent duplicate capture when provider response is uncertain.",
    "priority": "high",
    "owning_team": "payments-platform",
    "due_at": "2026-12-08T17:00:00Z",
    "acceptance_criteria": [
      "Same business intent cannot create a second capture",
      "Provider reconciliation is recorded",
      "Retry behavior is covered by tests"
    ]
  },
  "links": [
    {
      "relation": "follow_up",
      "target": "INC-2026-EXAMPLE-042"
    }
  ],
  "idempotency_key": "INC-2026-EXAMPLE-042:ACT-017:work-system"
}
```

Real payloads must authenticate callers, validate enums, escape text, check project/team permissions, and contain no raw logs, secrets, or customer payloads.

## 22. Eight Practice Scenarios

### Scenario A — Incident Resolved While Remediation Task Remains Open

**Observation:** Service is stable, but the action to fix the retry handler has not yet been deployed.

**Handling:** Keep the incident resolved per policy, keep the task open with owner/deadline and risk; remediation dashboard shows residual work.

### Scenario B — Task DONE Before Acceptance Is Verified

**Observation:** Developer closes the task after merging code, without production validation.

**Handling:** Map status to `implemented`, not `verified`; require a verifier/evidence before closing the corrective action.

### Scenario C — Resent Webhook Creates Duplicate Task

**Observation:** Work API created the task, but the response timed out; retry creates a second copy.

**Handling:** Query by idempotency key/correlation; pick the canonical record, preserve audit logs, and dispose of the duplicate per permissions.

### Scenario D — Work Item Priority Higher Than Incident Severity

**Observation:** A security remediation task is set to highest priority in the backlog even though the initial incident was SEV3.

**Handling:** Keep the two taxonomies separate; do not infer incident severity from task priority.

### Scenario E — Work System Overwrites Incident State

**Observation:** Bidirectional sync maps task `Done` to incident `Resolved`.

**Handling:** Halt the faulty rule; restore incident state from the authoritative source; switch to field ownership mapping and audit.

### Scenario F — Permission Mismatch

**Observation:** Integration bot creates a task in a public project with a description containing a sensitive impact summary.

**Handling:** Restrict access, redact, evaluate exposure per policy, fix project mapping and token scope.

### Scenario G — Work System Unavailable During SEV1 Incident

**Observation:** Task API is down; action items need immediate tracking.

**Handling:** Use the manual fallback template inside the incident record, retain action IDs, and reconcile later; do not delay mitigation just because tasks cannot be created.

### Scenario H — Postmortem Action Overdue and Incident Recurs

**Observation:** Corrective action was blocked for weeks; the same failure recurs.

**Handling:** Escalate to owner/risk manager, link the new incident to the old problem/action, and reassess priority and governance effectiveness.

## 23. Drills and Postmortems

### 23.1. Six Tabletop Exercises

**Exercise A — Creating tasks during an active incident.** The team identifies which actions require tasks, owners, deadlines, relations, and acceptance criteria.

**Exercise B — Incident resolved, remediation unfinished.** The team proves incident state and task state remain separate and residual risk has an owner.

**Exercise C — Duplicate webhooks and stale updates.** The team uses idempotency keys, version guards, and conflict queues to prevent duplicate tasks or overwrites.

**Exercise D — Work system unavailable.** The team operates the manual fallback, stores external references, and reconciles once the system recovers.

**Exercise E — Task DONE without proven effectiveness.** The team designs verification gates and recurrence/risk-reduction metrics.

**Exercise F — Incorrect access permissions.** The team handles data minimization, project permissions, token rotation, and auditing.

### 23.2. Postmortem Questions

- Were incident actions converted into sufficiently concrete work items?
- Was a per-field source of truth defined?
- Were severity and priority conflated?
- Was incident state altered by task status?
- Did tasks have owners, acceptance criteria, deadlines, and dependencies?
- Were duplicate webhooks/partial successes handled idempotently?
- Did conflicts/stale updates have version guards?
- Did work item permissions match incident data classifications?
- Was manual fallback audited and reconciled?
- Were `DONE` postmortem actions verified?
- Did overdue actions have escalation and a risk owner?
- Did integration health/lag/errors have dashboards and alerts?

Improvement actions require owners, deadlines, and acceptance criteria: mapping contract versioning, idempotency registry, field ownership matrix, task templates, manual fallback, access reviews, conflict dashboards, verified-action gates, and remediation governance. Focus on system and process design, not blaming individuals.

## 24. Implementation Checklist

- [ ] Distinguish incident, task, bug, problem, change, postmortem action, and epic.
- [ ] Select parent/link/project model suited to both workflows.
- [ ] Relations have clear semantics and link registry holds external IDs.
- [ ] Source of truth is defined per field.
- [ ] Incident severity is separated from work item priority.
- [ ] Incident state is separated from task status.
- [ ] Status mapping supports non-equivalent states and never auto-closes incidents.
- [ ] Tasks include action, acceptance criteria, owner/team, deadline, and incident reference.
- [ ] Postmortem actions have verification criteria and a risk owner.
- [ ] Assignments/handoffs log actor, timestamp, and acceptance.
- [ ] One-way vs. bidirectional sync is chosen intentionally.
- [ ] Idempotency, retry/backoff, event ordering, and loop prevention are implemented.
- [ ] Conflict resolution uses field ownership/version guards.
- [ ] Webhooks have a polling/reconciliation fallback.
- [ ] DLQ/error queues have owners, dashboards, and replay runbooks.
- [ ] Integration identities use least privilege, secret rotation, and auditing.
- [ ] Data minimization and project permissions protect incident context.
- [ ] Change approvals/deployment evidence are properly linked across the lifecycle.
- [ ] Manual fallback works when either system is unavailable.
- [ ] Metrics measure sync lag, duplicates, conflicts, overdue items, and verified actions.
- [ ] Contract tests, failure injection, tabletops, and canary rollouts are in place.
- [ ] Postmortem actions are tracked until effectiveness is verified.

**Remember:** Good integration turns incident decisions and lessons into work with an owner, deadline, and proof of completion. Keep incidents and tasks as distinct entities, define a per-field source of truth, synchronize with idempotency/versioning/auditing, and track corrective actions until effectiveness is verified. An incident may be resolved while remediation remains open; a task may be `DONE` while the incident is still under investigation.

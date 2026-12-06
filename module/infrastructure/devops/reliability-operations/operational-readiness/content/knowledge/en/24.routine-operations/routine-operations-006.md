# Controlling High-Impact Administrative or Data Modification Operations

An operational action may consist of just a single configuration change command, a data update statement, or an access permission adjustment, yet its consequences can affect the entire service. Accidentally deleting records, widening a policy too broadly, shifting traffic to the wrong region, running an incompatible migration, or granting administrative rights to the wrong person can cause outages, data loss, and expand incident scope.

Controlling high-impact administrative or data modification operations is the process of ensuring a change is well understood, has an owner, is assessed and approved at the appropriate level, is executed within a bounded scope, has before/after evidence, and has a viable recovery plan. The process must define who requests, who reviews, who approves, who executes, who verifies, and which conditions mandate stopping. For data, you must know the exact target record set, the authoritative data source, consistency requirements, and how to reconcile afterward.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, the ability to control high-risk operations is part of pre-production readiness. This module evaluates operational readiness from ownership, SLI/SLO, and system capacity to alerting, runbooks, and incident response. Therefore, the service must demonstrate that administrative and data modification operations can be performed safely under both normal and emergency conditions, with auditing and a way to verify impact on business journeys. The Operational Readiness Review (ORR) must examine procedures, permissions, tooling, drill evidence, and recoverability.

## 1. Identifying High-Impact Operations

### 1.1. Categories of operations requiring control

An operation requires strict control when it can significantly affect availability, integrity, security, access permissions, or business obligations. Examples:

- Modifying IAM roles, permissions, policies, group memberships, or service identities.
- Modifying network routes, firewall rules, DNS, certificates, ingress, or traffic steering.
- Editing production configuration, feature flags, secret references, or load-limiting parameters.
- Running database migrations, bulk updates/deletes, transaction state fixes, or data backfills.
- Changing replication, failover, retention, backup policies, or storage lifecycles.
- Replaying queues, redriving DLQs, adjusting consumer offsets, or rerunning batches.
- Deleting resources, revoking credentials, rotating keys, or changing trust boundaries.
- Executing actions that may affect multiple tenants, regions, accounts, or customer journeys.

Not every operation requires the same level of approval. Restarting an instance per an approved runbook may be a routine operation; changing permissions on an entire production account or updating millions of transaction states requires higher risk evaluation and independent control.

### 1.2. Distinguishing routine operations, planned changes, and emergency changes

| Type | Characteristics | Primary controls |
|---|---|---|
| Routine operation | Repetitive, well-understood impact, has clear runbook and limits | Appropriate role, checklist, logs, and post-operation verification |
| Planned high-impact change | Planned with time for assessment and coordination | Change record, risk assessment, approval, window, rollback, and communication |
| Emergency change | Requires rapid action to reduce incident impact or security risk | Clear trigger, bounded emergency access, decision logging, and post-use review |
| Data correction | Fixing corrupted or inconsistent data | Identify authoritative source, target set, dry-run, business approval, audit, and reconciliation |

A frequently repeated operation with high impact still must be managed as a standardized procedure. Familiarity does not shrink blast radius. If an emergency change becomes recurring, convert it into a planned procedure or improve system design.

### 1.3. Assessing impact and blast radius

Before executing, determine:

- Affected components, environments, regions, tenants, and user groups.
- Maximum number of resources or records that could change.
- Related business journeys and SLIs/SLOs.
- Potential impact on data, money, access permissions, or audits.
- Dependent and downstream systems receiving impact.
- Potential for irreversible side effects.
- Detection time and recovery time if the change is wrong.

Blast radius must be described with concrete scope. “Update the orders table” is not clear enough; specify filter predicates, estimated record count, which tenants/partitions, which time range, and which downstream systems will receive events.

### 1.4. Risk matrix

Risk can be assessed by impact level and likelihood of error:

| Impact | Examples | Suggested controls |
|---|---|---|
| Low | Changing a dashboard or metadata with no user impact | Peer review and basic verification |
| Medium | Changing a service configuration with fast rollback | Change record, owner approval, canary, and monitoring |
| High | Changing IAM, routing, schema, or scoped production data | Two-person check, independent approval, dry-run, backup/recovery, and checkpoints |
| Very high | Bulk delete/update, financial data modification, system-wide permissions, or broad failover | Appropriate business/security approval, dual control, batch limits, auto-stop, and reconciliation |

This matrix is a guide; the organization must map it to its change policy and severity model. If impact cannot be determined or scope cannot be estimated, raise the assessment tier and require more evidence before proceeding.

## 2. Identifying Owners, Approvers, and Executors

### 2.1. Minimum roles

A high-risk operation requires distinguishing these responsibilities:

- **Requester:** states the need, objective, scope, and desired timing.
- **Service/Data Owner:** confirms business impact, authoritative data source, and acceptance conditions.
- **Technical Reviewer:** inspects the approach, script, query, configuration, limits, and recoverability.
- **Approver:** authorizes per risk tier and policy.
- **Executor:** executes the exact approved version.
- **Verifier:** confirms outcomes independently or via a defined checklist.
- **Incident Commander/Change Coordinator:** coordinates when the operation is part of an incident or large change window.

For minor operations, one person may hold multiple roles. For high-impact changes, the script author should not be the sole reviewer and verifier of their own script’s results.

### 2.2. Separation of duties and the four-eyes principle

Separation of duties reduces the risk of one person requesting, approving, executing, and verifying a change alone. The four-eyes principle requires at least a second person to inspect key details before action.

Independent checks should focus on:

- Business objective and rationale.
- Resource/data scope and filter predicates.
- Command, script, migration, or policy diff.
- Expected number of affected records/resources.
- Stop conditions and rollback/compensation method.
- Execution window, notifications, and monitoring on-call.

Do not treat a rubber-stamp approval as a review. Reviewers need enough context and time to understand exactly what the action will do.

### 2.3. Risk-based approvals

Approvals may come from the service owner, data owner, security, platform, database owner, or business owner depending on change type. Fixing transaction data may require business/data owner confirmation of semantics; IAM changes require security/IAM owner; broad network changes require platform/network owner.

Document who holds approval authority, when multiple approvers are required, and who substitutes when the primary is absent. Never infer approval simply because a senior person participated in chat.

### 2.4. Execution permissions and duration

Executors receive only the permissions needed for the task, scoped to the exact resource and environment. Prefer JIT access, short-lived roles, or pipeline identities over standing admin privileges. Grants must reference the change/incident ID, scope, reason, and expiry.

If break-glass is required, follow triggers, exception approvals, auditing, and post-use reviews. Emergency access does not waive logging actions or checking for residual permissions afterward.

## 3. Preparing the Change Record and Execution Plan

### 3.1. Contents of a change request

A change record for a high-risk operation should include:

1. Objective and business/technical rationale.
2. Service, environment, region, tenant, and resource/data scope.
3. Expected impact and maximum blast radius.
4. Owner, reviewer, approver, executor, and verifier.
5. Reviewed version of script/config/migration.
6. Preconditions and pre-run checks.
7. Dry-run output and expected target counts.
8. Backup/snapshot/recovery point and verification method.
9. Timing, sequence, checkpoints, and stop conditions.
10. Rollback or compensation plan.
11. Monitoring, notifications, and escalation.
12. Post-change verification, reconciliation, and closure criteria.

### 3.2. Describing changes by behavior

Descriptions should state before and after states. For example: “Set status to `CANCELLED` for reservations expired prior to timestamp T that have no payment capture and are not in dispute.” That description is clearer than “clean up old reservations.”

For IAM or config, state before/after permissions/parameters, which resources change, and expected impact. For database migrations, state schema/data transformations and how old/new consumers interact during transition.

### 3.3. Execution window and coordination

Pick timing suited to load, dependencies, batch schedules, and support availability. Confirm on-call staff, approvers, service owners, and relevant stakeholders. Avoid running major changes concurrently with releases, backups, settlements, or load-increasing activities without coordination plans.

A maintenance window does not automatically make an operation safe. If a change can cause data loss or widen permissions, full controls still apply.

### 3.4. Freezes and competing changes

Before executing, check whether deployments, migrations, batches, or other admin operations touch the same resources. When necessary, impose a change freeze or lock per process to avoid conflicting changes.

If production state differs from assumptions in the change record, stop and re-evaluate. Never proceed merely because the change window has opened.

## 4. Preflight and Dry-Run

### 4.1. Verifying the right environment and identity

Before running, confirm account/project/cluster/database, region, namespace, tenant, and endpoint. Display the current context using read-only tools; verify executor identity and granted roles. Pay special attention because a terminal may point to production instead of staging or the wrong region.

Do not rely on tab titles or shell prompts to identify environments. Use explicit context/identity checks and cross-check before impactful actions.

### 4.2. Checking preconditions

Preflight must confirm:

- Services and dependencies are in an appropriate state.
- No conflicting incidents/changes exist.
- Backups/snapshots or recovery points meet requirements.
- Replication, queues, and data pipelines are in an understood state.
- Scripts/configs/migrations match approved versions and checksums if applicable.
- Execution permissions are valid and accurately scoped.
- Sufficient capacity, quota, disk, and time exist for the operation.
- Monitoring/alerts are active and observers are ready.

If a critical precondition fails, do not run. Document the reason and escalate to the owner for a decision.

### 4.3. Dry-run and preview

A dry-run must simulate or display impact scope without creating side effects. For data changes, identify record counts, business keys, and status cohorts that will change. For policies/configs, inspect before/after diffs and effective permissions. For infrastructure, review plans or previews from the configuration management tool.

A dry-run is valuable only when it shares the exact logic, filters, and inputs of the actual execution. If a script branches differently between dry-run and apply, reviewers must understand those differences.

### 4.4. Checking counts and limits

Set an expected count or maximum affected count. If dry-run results exceed the threshold, stop for re-review. Operations can be split into small batches capped by record count, time, or resources per batch.

Do not use arbitrary `LIMIT` clauses to reduce scope without stable ordering and business rules. For batch processing, checkpoints are needed to track what completed and what remains.

### 4.5. Peer-reviewing scripts and queries

Reviewers check:

- `WHERE` clauses/selectors are sufficiently strict and do not omit tenant/region filters.
- Joins cannot multiply rows or update unintended records.
- Nulls, time zones, enums, rounding, and boundary conditions are handled.
- Scripts can be rerun safely.
- Before/after logging and audit references exist.
- Appropriate timeouts, batch sizes, locks, and concurrency controls exist.
- Mechanisms exist to stop and resume from checkpoints.

Never approve solely from a filename or verbal explanation; review the exact versioned executable content.

## 5. Controlling Production Data Modifications

### 5.1. Identifying the authoritative data source

Before modifying data, identify the system of record for the entity or business state. A record may be replicated to caches, search indexes, data warehouses, or providers. Fixing a replica does not fix an inaccurate source; fixing the authoritative source may require emitting events to update replicas.

Document:

- Authoritative table/collection or API.
- Business keys and tenant/partition scope.
- Fields allowed to change and target values.
- Downstream systems requiring synchronization.
- Audit and retention requirements.
- How records in racing/competing states are handled.

### 5.2. Dry-run via read-only queries

Prior to a data update, run read-only queries to inspect the target set. Illustrative example:

```sql
-- Determine expected count and scope of affected records.
SELECT status, COUNT(*) AS affected_count
FROM <approved_read_view>
WHERE tenant_id = :tenant_id
  AND created_at < :cutoff_time
  AND status = 'EXPIRED'
  AND payment_state = 'NOT_CAPTURED'
GROUP BY status;

-- Sample business keys for reviewer verification.
SELECT business_id, status, payment_state, updated_at
FROM <approved_read_view>
WHERE tenant_id = :tenant_id
  AND created_at < :cutoff_time
  AND status = 'EXPIRED'
  AND payment_state = 'NOT_CAPTURED'
ORDER BY business_id
FETCH FIRST 20 ROWS ONLY;
```

View names, syntax, and predicates are illustrative only. In practice, use verified schemas, bounded time ranges, and read-only permissions. Reviewers must confirm the target set aligns with business rules before approving the change.

### 5.3. Transactions and scope limits

Where the database supports appropriate transactions, use transactions so related updates commit or roll back together. For large datasets, one giant transaction can hold locks, create replication lag, or bloat logs; instead, batch by key/range with checkpoints and reconciliation.

Never assume all side effects sit inside the database transaction. Triggers, event publishing, webhooks, payment calls, or cache invalidations may occur outside the transaction. Understand the ordering and recovery mechanism of each side effect.

### 5.4. Optimistic concurrency and concurrent state changes

While preparing a fix, a record may be updated by another user or worker. Use versions, `updated_at`, state preconditions, or compare-and-set to avoid overwriting newer updates. If state no longer matches the dry-run, stop or route the record to an exception list.

Never use a stale snapshot list of IDs for bulk updates without rechecking current state. Production data can change between preview and execution.

### 5.5. Idempotency and rerunnability

A data correction may be interrupted mid-run. Design the operation to know which batches completed and allow rerunning without duplicating side effects. Use change IDs, operation IDs, checkpoints, or appropriate audit tables.

Idempotency must be anchored on business keys and target state, not merely on having the same script name. If rerunning can re-emit events or re-call providers, verify idempotency for every downstream operation.

### 5.6. Batches, rates, and locks

For large operations, choose batch sizes based on database load, lock duration, replication, and allowed window. Watch transaction logs, deadlocks, replication lag, connection pools, and application latency. Enforce rate limits and checkpoints; halt when defined thresholds are breached.

Avoid running multiple jobs modifying the same table/partition concurrently without clear partitioning or locking. Coordinate via one owner so two batches never process overlapping data.

### 5.7. Before/after audits and reconciliation

Record change ID, executor, timestamp, filter predicates, expected/actual counts, business key references, before/after values per policy, and outcome. For sensitive data, store hashes/references or protected audit records rather than copying full payloads.

Afterward, reconcile counts, invariants, and downstream states. For example, total updated reservations must match events to emit; payment states must reconcile with the provider; replicas/search indexes must synchronize.

## 6. Controlling Configuration, IAM, and Infrastructure Changes

### 6.1. Configuration changes

For production configuration, review diffs, defaults, environment precedence, and feature flags. Check impacts on timeouts, retries, capacity, security, and dependencies. Use version control or configuration management with history; avoid unrecorded direct edits when policy mandates pipeline changes.

Roll out via canary or small cohorts where possible. Monitor SLI/SLO, saturation, and error rates before expanding. Maintain a way to revert to the previous config version and confirm rollback does not introduce incompatibilities.

### 6.2. IAM and access policies

Permission changes require inspecting effective permissions, inheritance, wildcards, service identities, impersonation, and audit-modification rights. Check which users/workloads gain or lose permissions. Broad permissions require security/IAM owner review and independent approval.

Do not remove permissions used by essential workloads without mapping dependencies. For credential rotation or revocation, provide an overlap/migration plan if supported by the platform.

### 6.3. Network, DNS, and traffic steering

Firewall, route, DNS, certificate, or load balancer changes can impact multiple services. Identify source/destination, protocol, region, TTL, cache behavior, and propagation delays. Use staged rollouts, health checks, and rollback plans. Never conclude DNS updated everywhere based on a single resolver.

### 6.4. Infrastructure-as-code and previews

For IaC, review plans/diffs prior to apply. Check resource replacements, deletions, permission widening, public exposure, state drift, and dependency order. If the plan differs from expectations, stop and verify state. Never apply a stale plan after production changed without refreshing/reviewing.

### 6.5. Schemas and migrations

Migrations require a compatibility plan for old and new producers/consumers. Prefer expand-and-contract for rolling deployments: add compatible structures, deploy new readers, switch writers, verify, and only then remove old structures. Destructive migrations require backup/recovery evidence, maintenance coordination, and appropriate approvals.

## 7. Controlled Execution and Checkpoints

### 7.1. Go/no-go confirmation

Right before running, the executor and verifier confirm:

- Correct change ID, environment, and artifact version.
- Approval remains valid and required owners are available.
- Preconditions, backups, and dry-runs passed.
- No incidents or competing changes invalidate assumptions.
- Monitoring, stop conditions, and rollback paths are ready.
- Execution scope and timing still match the change record.

If any material discrepancy from approved content exists, re-evaluate rather than unilaterally proceeding.

### 7.2. Canary and staged execution

Divide operations into observable and recoverable scopes. For example, modify a small resource group, one partition, or one data batch first; verify outcomes before expanding. Choose a canary that is representative yet limits blast radius.

A canary is meaningless if the initial cohort fails to represent other data types/tenants/regions. Define selection criteria and expansion rules before starting.

### 7.3. Checkpoints and stop conditions

Place checkpoints after each stage: counts processed, errors, latency, locks, replication lag, SLIs, and invariants. Stop when:

- Actual counts deviate sharply from preview or exceed maximum affected count.
- Error rate/latency or error budget breaches thresholds.
- Replication lag, queue age, or database load exceeds limits.
- Records outside criteria or in racing states appear.
- Auditing/logging stops working.
- Wrong environment, artifact, or permission scope is detected.
- Approver/owner withdraws approval or a new incident emerges.

Stop conditions should be quantitative wherever possible. For instance, “stop if replication lag exceeds threshold X for Y minutes” is better than “stop if the database looks slow.”

### 7.4. Monitoring during execution

Have one person monitor the change and another monitor service health when risk warrants. Watch SLI/SLO, error rates, latency, saturation, queues, database locks, replication, provider errors, and business metrics. Keep an open channel with the approver and incident commander.

Do not watch script logs alone. An operation may finish yet cause downstream errors minutes later or slowly build a backlog.

### 7.5. Recording progress

Each checkpoint must log timestamp, processed count, status, evidence links, continue/stop decision, and confirmer. If interrupted, others must know which batches committed, which remain, and how to resume safely.

## 8. Rollback, Restore, and Compensation

### 8.1. Distinguishing rollback and compensation

- **Rollback:** reverting configuration or technical state to a prior version/state when supported by the platform.
- **Restore:** recovering data from backups/snapshots or point-in-time recovery.
- **Compensation:** executing a compensating business action to resolve side effects that already occurred and cannot be directly undone.
- **Forward fix:** deploying a new change to correct current state when rollback is unsafe or infeasible.

Not every operation can be rolled back. A sent email, captured payment, or emitted webhook cannot be “undone” by restoring a database. Compensation and reconciliation procedures are required.

### 8.2. Defining rollback triggers before execution

Plans must specify rollback trigger conditions, decision authority, estimated duration, impact, and post-rollback verification. If rollback risks losing new data or breaking schema compatibility, document limits and alternatives clearly.

### 8.3. Backups do not replace recovery plans

Having a backup does not prove recoverability. You need the latest backup time, retention, encryption, access permissions, restore duration, RPO, and restore test results. For continuously changing data, identify transactions/events post-backup requiring replay or reconciliation.

### 8.4. Compensation for data and side effects

For business transactions, compensation requires business owner approval and auditing. For example, if a reservation was wrongly cancelled, a new reservation may be needed; if a payment was captured, follow refund procedures; if a notification was sent, send a correction notice rather than erasing history.

Never run bulk compensation without determining actual states at providers and downstream systems.

### 8.5. Verifying recoverability before go

For high-risk operations, reviewers must confirm the recovery path is viable under current conditions: backups are accessible, restore permissions are ready, owners are present, and recovery time is acceptable. If no reversal exists, elevate approval tiers and require staged rollouts/dual control or a forward-fix plan.

## 9. Post-Change Verification

### 9.1. Comparing before and after states

Verify resource/config/data state using identical definitions and scope. For data changes, compare expected vs. actual counts; verify changed records meet criteria and none outside scope were touched. For IAM, compare effective permissions. For infrastructure, compare desired state and actual state.

### 9.2. Checking SLIs/SLOs and business journeys

Evaluate availability, errors, latency, saturation, and business journey completion. A change may cause zero technical errors while corrupting business state. Run appropriate synthetic/business validation, check downstream events, and reconcile.

### 9.3. Reconciliation and exceptions

List records that failed to update, updated partially, conflicted, or had unknown outcomes. Every exception needs an owner, reason, priority, deadline, and closure method. Never hide mismatches to make aggregate numbers look right.

### 9.4. Confirming audits and permissions

Verify logs show who executed, when, under which permissions, which change ID, and which counts/resources were impacted. Revoke JIT grants, sessions, tokens, or temporary permissions once the task ends. If the audit pipeline was disrupted, record the gap and follow evidence preservation procedures.

### 9.5. Post-change observation window

Choose a monitoring window suited to the change type and system behavior. A migration may require watching through a batch cycle; a DNS change requires propagation/cache time; a data correction requires waiting for consumers and reconciliation to finish. Close the change only once verification criteria pass or exceptions are accepted by the owner.

## 10. Emergency Operations During Incidents

### 10.1. Triggers and exception scope

Emergency operations apply only when waiting for normal procedures would worsen damage or prolong a severe incident, and triggers are defined by policy. Record incident ID, objective, resource scope, action, activator, and permission duration.

### 10.2. Retaining essential controls

Even in emergencies, maintain:

- Identity verification and minimum feasible permissions.
- Recording decisions and rationale for bypassing normal approval steps where policy allows.
- Two-person verification when conditions allow.
- Bounding scope, duration, and target counts.
- Monitoring actions and enforcing stop conditions.
- Notifying owner/security/incident commander via backup channels.
- Revoking permissions and conducting post-use review after stabilization.

If a control must be bypassed because an approval system is down, document compensating controls and the post-event reviewer. Never treat urgency as justification to abandon all auditing.

### 10.3. Post-use review

After an emergency change, reconcile actual actions against objectives, scope, and evidence; confirm permissions were revoked; verify data/SLIs; evaluate unintended impacts; and assign action items. If the action failed or residual permissions remain, treat it as a finding with an owner and deadline.

## 11. Sample Operation Control Workflow

A general workflow can be depicted as follows:

```mermaid
flowchart TD
    A[Propose operation] --> B[Classify impact and blast radius]
    B --> C[Assign owner, reviewer, approver, executor]
    C --> D[Prepare change record and recovery plan]
    D --> E[Preflight and dry-run]
    E --> F{Scope and preconditions pass?}
    F -- No --> G[Stop, revise plan, or reject]
    F -- Yes --> H[Approval and go/no-go check]
    H --> I[Execute canary/batch with checkpoints]
    I --> J{Stop condition or deviation?}
    J -- Yes --> K[Pause, rollback/restore/compensate, and escalate]
    J -- No --> L[Verify SLI, data, and downstream]
    L --> M{Results pass?}
    M -- No --> K
    M -- Yes --> N[Revoke access, audit, and close change]
    N --> O[Post-change review and action items]
```

### 11.1. Sample change record

```yaml
high_impact_operation:
  change_id: <change-id>
  service: <service-name>
  operation_type: <admin-config-data-iam-infrastructure>
  environment: <environment>
  owner: <service-or-data-owner>
  requester: <person-or-team>
  reviewer: <independent-reviewer>
  approver: <authorized-approver>
  executor: <authorized-executor>
  verifier: <independent-verifier>
  objective: <expected-business-or-technical-outcome>
  scope:
    resources: <resource-scope>
    tenant_region_partition: <scope>
    expected_affected_count: <count-or-range>
    maximum_affected_count: <limit>
  preconditions:
    - <backup-and-health-check>
    - <no-conflicting-change>
  dry_run_evidence: <evidence-reference>
  recovery:
    method: <rollback-restore-compensation-forward-fix>
    trigger: <measurable-stop-condition>
    owner: <recovery-owner>
  execution:
    window: <approved-window>
    checkpoints: <checkpoint-reference>
    monitoring: <dashboard-reference>
  verification:
    sli: <service-and-business-sli>
    reconciliation: <procedure-reference>
  audit: <change-record-and-log-reference>
```

This template is an illustrative structure. Do not insert secrets, personal data, or production payloads into change records unnecessarily; use evidence references with appropriate access controls.

## 12. Example: Fixing Expired Reservation States

Suppose Order service has a set of expired reservations still stuck in `HELD` status. A prior job failure prevented inventory release from running. Operations must fix the state so inventory can be resold, yet some reservations may involve payments or disputes.

### 12.1. Defining business rules

Data owner and service owner confirm that only reservations with `expires_at` before cutoff, not yet converted into an order, lacking payment capture, and not in dispute are eligible. Payment status must be verified against the authoritative source/provider reference if uncertain.

### 12.2. Previewing scope

Reviewer inspects read-only queries scoped by tenant and cutoff. Dry-run returns counts per status, a sample of business keys, and an exception list. If counts exceed change record thresholds or unexpected statuses appear, stop to investigate.

### 12.3. Approval and batched execution

The change record designates data owner, independent reviewer, approver, and executor. Update permissions are granted via JIT for the required scope. Execution processes small batches, checks version/state preconditions before updating, and logs checkpoints under the change ID.

### 12.4. Checking side effects

Each updated reservation must reliably emit an inventory-release event. Events carry idempotency keys so consumers do not release stock twice on retries. If the database commits yet publishing is uncertain, an outbox/reconciliation process identifies pending events.

### 12.5. Verification and reconciliation

Compare expected/actual counts, verify reservation states, inventory availability, order/payment states, and event processing. Records with unknown payment or disputes are held for manual review rather than forced into transition.

### 12.6. Closing the change

The independent verifier confirms invariants, SLIs, and downstream states. The executor revokes JIT permissions. The change record stores evidence, counts, exceptions, and an action item to fix the underlying job. This example shows data corrections must preserve business rules rather than merely flipping a column to clear dashboard alerts.

## 13. Monitoring and Alerting for High-Risk Operations

### 13.1. Audit and change telemetry

Monitor:

- Change requests, approvals, and executor identities.
- Resource/data scope and affected object counts.
- Start time, checkpoints, pauses, resumes, and completion.
- Permission grants/revokes and session/token lifecycles.
- Dry-run vs. actual outcomes.
- Error counts, retries, rollbacks/compensations, and reconciliation mismatches.

### 13.2. Service health

During and after execution, watch availability, error rates, latency, saturation, database locks, replication lag, queue age, consumer errors, and business journey completion. Tailor alerts to the operation type, not merely CPU or process health.

### 13.3. Anomaly alerts

Alerts may fire when:

- A change runs outside its window or lacks matching record/approval.
- Record/resource counts exceed maximum affected count.
- IAM permissions widen beyond approved scope.
- Sensitive data deletes/updates fall outside expected patterns.
- Error rates, latency, lock waits, or replication lag cross stop thresholds.
- Audit events fail to log or log pipelines break.
- JIT permissions expire while sessions/credentials stay active.
- Reconciliation mismatches or downstream backlogs grow post-change.

Each alert needs an owner, severity, runbook, and contact path to the approver/incident commander. Never create an alert without a recipient.

## 14. Evidence for Operational Readiness Review

| Item | Evidence to prepare | Verification method |
|---|---|---|
| Operation inventory | List of high-impact admin/data change operations | Service owner confirms scope and criticality |
| Risk classification | Impact, likelihood, and blast radius matrix | Tabletop a high-risk operation and verify approval level |
| Ownership/SoD | Requester, owner, reviewer, approver, executor, verifier | Inspect a sample change record and separation of duties |
| Access control | Roles, JIT grants, expiry, audits, and emergency path | Test workflow and verify effective permissions/revocation |
| Change record | Objective, scope, preconditions, window, stop, and recovery | Another person reviews and reconstructs the plan from the record |
| Dry-run | Query/plan previews, expected counts, and samples | Compare against business rules and maximum affected count |
| Data safety | Source of truth, backups, transactions, idempotency, and reconciliation | Rehearse data correction in a representative environment |
| Execution control | Canary, batches, checkpoints, and stop conditions | Test with limits and verify pause/resume |
| Recovery | Rollback/restore/compensation and recovery owner | Recovery/compensation exercise suited to change type |
| Verification | SLIs/SLOs, business invariants, and downstream states | Compare before/after state and run journey tests |
| Audit/observability | Audit trails, alerts, and change telemetry | Reconstruct who did what, when, and with what impact |
| Emergency operation | Triggers, exception approvals, and post-use reviews | Tabletop emergency change and inspect post-event review |

### 14.1. Readiness criteria

High-impact operation controls are ready when:

- High-risk operations are identified and classified by impact/blast radius.
- Appropriate owners, reviewers, approvers, executors, and verifiers exist.
- Execution permissions enforce least privilege, JIT/expiry, and auditing.
- Change records specify objective, scope, preconditions, window, and stop conditions.
- Scripts/queries/configs/plans are reviewed; dry-runs confirm expected scope.
- Backup/recovery paths or compensation are understood and verified.
- Data corrections identify sources of truth, idempotency, concurrency, and reconciliation.
- Execution uses canaries/batches/checkpoints and supports safe pausing.
- Monitoring tracks SLIs/SLOs and business invariants during/after changes.
- Post-change verification, audits, permission revocation, and action tracking exist.
- Emergency exceptions have triggers, evidence, and post-use reviews.
- On-call staff can use runbooks without depending on the operation’s author.

If the exact affected dataset/resources cannot be known or no acceptable recovery path exists, there is insufficient basis to approve a high-risk operation.

## 15. Pre-Execution Checklist

### Scope and responsibilities

- [ ] Objective and before/after states are clearly described.
- [ ] Environment, region, tenant, resource, and data scope are verified.
- [ ] Blast radius and maximum affected count are defined.
- [ ] Owner, reviewer, approver, executor, and verifier are assigned.
- [ ] Approval matches risk level and avoids policy-violating self-approval.

### Preflight and data safety

- [ ] Correct account/context/identity and artifact version.
- [ ] Preconditions, health, dependencies, and conflicting changes checked.
- [ ] Dry-run/preview has been reviewed.
- [ ] Expected counts and samples match business rules.
- [ ] Source of truth, backups/recovery points, and retention confirmed.
- [ ] Transactions, idempotency, concurrency, and batching strategy understood.

### Execution and recovery

- [ ] Change window, communication, and observer are in place.
- [ ] Canary/batches, checkpoints, and quantitative stop conditions exist.
- [ ] Rollback/restore/compensation or forward-fix plan exists.
- [ ] Dashboards/alerts and escalation paths are ready.
- [ ] Plans exist for partial completion and safe resumption.

### Post-change

- [ ] Actual counts and before/after states are reconciled.
- [ ] SLIs/SLOs and business journeys are verified.
- [ ] Downstream events, queues, and related data are reconciled.
- [ ] Audit evidence is stored properly without leaking secrets.
- [ ] JIT permissions/sessions/tokens have been revoked.
- [ ] Exceptions and action items have owners/deadlines.
- [ ] Change closes only after the verifier confirms criteria.

## 16. Common Mistakes

**Running commands directly because the task looks simple.** A short command can affect millions of records. Assess blast radius and dry-run first.

**Not verifying environment/context.** A terminal or console may point to an unexpected production target. Verify account, region, namespace, and identity right before acting.

**Using a preview query different from the execution query.** Divergent logic invalidates the dry-run. Use identical predicates and reviewed artifacts.

**Omitting a maximum affected count.** A bad filter can widen scope unexpectedly. Set thresholds and stop if exceeded.

**One person writes, approves, runs, and verifies.** Lacks independent oversight. Enforce separation of duties by risk.

**Assuming transactions cover all side effects.** Events, webhooks, and provider calls may sit outside transactions. Use outboxes, idempotency, and reconciliation.

**Equating backups with rollback.** Backups may be stale, unrestorable, or omit external side effects. Verify restores and compensation.

**Running all batches at once.** Can cause locks, replication lag, and outages. Use batching, rate limits, checkpoints, and stop thresholds.

**Ignoring concurrent state changes.** Data may mutate after the dry-run. Use version/state preconditions and handle conflicts.

**Closing changes when scripts return exit code 0.** Script exit status does not prove business invariants or downstream states are valid. Verify SLIs and reconciliation.

**Failing to revoke temporary permissions.** JIT grants/sessions can outlive the change. Verify effective access and token/session lifecycles.

**Skipping post-use review on emergency changes.** Exceptions can become permanent bypasses. Log evidence, review, and convert recurring needs into standard procedures.

## 17. Sustaining Controls Across the Service Lifecycle

The catalog of high-risk operations evolves alongside architecture, schemas, permissions, providers, and business workflows. Service owners, data owners, and platform/security owners must review runbooks upon migrations, new tenants/regions, IAM changes, admin tool changes, or incidents. Every new operation must be classified, assigned an owner, and backed by evidence before entering on-call procedures.

Periodically rehearse a data correction, an IAM/config change, and a recovery operation. Drills should test dry-runs, approvals, execution boundaries, stop conditions, rollback/compensation, auditing, and independent verification. Measure execution times, expected vs. actual variances, stop triggers, and handoff quality. After drills or incidents, update checklists and track action items until effectiveness is verified.

Service owners are accountable for service impact; data owners confirm semantics and sources of truth; technical reviewers inspect plans; approvers authorize per policy; executors run exact artifacts; verifiers confirm outcomes; operations/incident leads coordinate during risk or incidents; security/IAM owners oversee permissions and audits. Service records must specify backups and escalation paths for each role.

A high-impact administrative or data modification operation should be considered complete only when actual scope matches approved scope, service and data states are verified, downstream side effects are reconciled, temporary access is revoked, and evidence is stored. When these steps are standardized and rehearsed before production, the organization can execute necessary operational work while maintaining control, traceability, and recoverability.

# Preparing Rollback Plans for System-Modifying Operations

Every operation that can modify production state requires a response plan for when outcomes differ from expectations. A deployment command might apply the wrong configuration, a migration might break backward compatibility with old code, a firewall change might lock out administrative access, or a delete operation might wipe data needed for recovery. If a team only thinks about rollback after an incident begins, it may discover that the old artifact can no longer deploy, data changed irreversibly, or nobody has permissions to run the recovery steps.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operating procedures must enable on-call staff to assess readiness, control changes, and recover safely on failure. This lesson explains how to prepare a rollback plan before executing risky operations: classifying reversibility, defining a safe target state, selecting rollback/restore/forward-fix/compensation, capturing baselines and checkpoints, defining triggers and stop authority, sequencing recovery, verifying data and service health post-recovery, and preserving evidence for Operational Readiness Review (ORR).

## 1. Rollback Is Part of the Operation Plan

Rollback is not a single universal command applied to every change. It is a pre-designed plan to bring the system back to a pre-defined state within known data and impact boundaries. For some operations, rollback means reverting an artifact version; for others, it requires restoring configuration, replaying data, running compensating transactions, or moving forward with a fix.

Before starting, the executor must answer:

- Which components, data, and dependencies will the operation modify?
- What current state counts as a safe point?
- Is the change fully reversible or only compensatable at the business level?
- What new transactions or side effects could occur after the backup point?
- What conditions force the team to stop or initiate recovery?
- Who holds decision authority and who can execute each step?
- How long does it take to revert, verify, and reopen traffic?
- What evidence proves the system returned to an acceptable state?

A good plan must be specific enough for another on-call engineer to execute without guessing the change author's intent.

### 1.1. Distinguishing Recovery Strategies

| Strategy | Meaning | When Appropriate |
|---|---|---|
| **Rollback** | Return a component or configuration to a previous version/state. | Change still has a tested reversal path, e.g., deploying an older artifact or reverting config. |
| **Restore** | Recover data or resources from backups/snapshots/recovery points. | Data was deleted, corrupted, or must return to a saved point. |
| **Point-in-time recovery (PITR)** | Recover to a specific timestamp/transaction position using backups and logs. | Need a point right before the fault while preserving valid subsequent transactions if possible. |
| **Forward-fix** | Release a new change to correct current state. | Rollback is unsafe or schema/data already advanced past backward compatibility. |
| **Compensation** | Execute business actions offsetting committed side effects. | Emails, payments, shipments, or external transactions already executed by other systems. |
| **Rebuild/replay** | Regenerate caches, projections, or read models from the system of record/event log. | Derived data is reproducible and the source of truth remains intact. |

Strategies can be combined. For instance, rolling back an application, keeping an expanded schema, replaying events into the old consumer, and compensating specific payment requests. Avoid calling all of those cases a "database rollback."

### 1.2. Rollback Does Not Equal Complete Restoration

Reverting a container image to an older version does not automatically reverse database migrations, delete emitted messages, recall sent emails, or undo partner transactions. Identify the exact boundary controlled by rollback. Components outside that boundary need dedicated plans and corresponding owners.

## 2. Classifying Operations by Reversibility

Before choosing a strategy, classify each step of the change. A major change often comprises multiple operations with varying reversibility.

| Operation Type | Example | Typical Reversibility | What to Prepare |
|---|---|---|---|
| Artifact change | Deploy new image/package. | Can redeploy old artifact if still compatible. | Keep digest, manifest, registry access, and compatibility range. |
| Configuration change | Change timeout, endpoint, feature flag. | Usually reversible to prior revision. | Save effective config, secret references, and precedence order. |
| Infrastructure change | Modify firewall, route, instance type, autoscaling. | Can revert IaC or apply prior config. | Save plan/state, backup access paths, and dependencies. |
| Schema expansion | Add nullable column, table, or index. | Usually safe to retain without rolling back. | Verify compatibility with old code and lock/storage impact. |
| Schema contract | Drop column, change type, drop index/constraint. | Difficult or irreversible. | Execute only after compatibility gate; prepare forward-fix/restore. |
| Data update | Bulk update or backfill. | Reversible if old values and mappings are preserved. | Snapshots, before-images, transaction boundaries, and reconciliation. |
| Data deletion | Delete records/objects. | Recoverable only if backups/versioning exist. | Backup/PITR, retention, legal hold, and new-transaction replay plan. |
| External side effect | Charge payment, send email, webhook. | Often cannot be directly recalled. | Idempotency, provider references, and compensation. |
| Identity/security change | Rotate key, revoke credential, change policy. | May be unsafe to revert if old secret was exposed. | Recovery credentials, key lifecycle, and break-glass procedure. |
| Queue/stream change | Reset offset, replay events, change schema. | Replayable if retention and checkpoints suffice. | Offsets, event IDs, idempotency, and duplicate controls. |

### 2.1. Reversibility Matrix

For each step, record one of these statuses:

- **Reversible:** exact prior state can be restored via a tested operation.
- **Conditionally reversible:** reversible if conditions hold, e.g., no new transactions yet or required logs remain intact.
- **Compensatable:** history cannot be undone identically, but offsetting transactions and reconciliation can resolve state.
- **Irreversible:** no safe reversal exists; avoid, minimize scope, or obtain explicit risk acceptance prior to running.

Do not label an operation reversible solely because an "Undo" button or `revert` command exists. Specify the exact data and side effects that command fails to cover.

### 2.2. Identifying Points of No Return

Certain steps create states incompatible with prior versions—such as a contract migration dropping old fields, key rotation invalidating old credentials, or a partner processing a payment. Mark these points clearly in the change plan.

If an irreversible step exists, add a separate gate: verify backup/recovery, obtain data owner approval, obtain business owner acceptance, verify preconditions, and prepare forward recovery. Never bundle an irreversible step into the same unpaused batch with reversible operations.

## 3. Defining Target State for Rollback

"Returning to the previous state" must be described using verifiable attributes. Otherwise, a team might revert an artifact while leaving configuration, data, or dependencies in the new state.

### 3.1. Components of a Safe State

Depending on the change, target state may include:

- Artifact/version/digest of applications, workers, and jobs.
- Configuration revision and critical effective values.
- Feature flags and runtime switches.
- Infrastructure/IaC revision, network policies, and scaling parameters.
- Database schema version and data checkpoints.
- Queue/stream offsets, consumer groups, and backlog state.
- Secret/certificate/key versions and access permissions.
- DNS/service discovery/load balancer routing.
- Dependency versions, endpoints, and quotas.
- SLIs/SLOs, business invariants, and transaction states.

Not every layer needs to revert to its prior revision. Sometimes keeping newly rotated credentials or an expanded schema is safer. Define targets per layer instead of blindly restoring entire snapshots.

### 3.2. Pre-Change Baseline

Record pre-change state for comparison:

| Group | Suggested Baseline |
|---|---|
| Release | Release ID, source commit, artifact digest, replica count. |
| Configuration | Config revision, feature flags, secret/key references, effective config. |
| Infrastructure | IaC commit, resource inventory, network/route policies, capacity. |
| Database | Schema version, migration history, row counts/aggregates, backup ID, LSN/GTID if applicable. |
| Async processing | Queue depth/age, consumer offsets, DLQ count, oldest event age. |
| Service health | Availability, latency, error rate, saturation, dependency health. |
| Business | Transaction counts, state distributions, reconciliation totals, critical workflow outcomes. |

Baselines must include timestamp/timezone, environment, scope, source, and collector. If the system continues serving traffic, the baseline serves as a reference point rather than an absolute state to restore; distinguish valid transactions occurring afterward.

### 3.3. Checkpoints and Recovery Points

A checkpoint shows how far progress has modified state; a recovery point shows to what point data can be restored. These two concepts must be linked.

For example, checkpoints may include migration version, batch ID, last committed key, event offset, or transaction sequence. Recovery points may be backup IDs, snapshot IDs, or PITR timestamps. When halting, responders must know which batches committed, which are indeterminate, and which recovery point covers those changes.

## 4. Choosing Protection Mechanisms Before Acting

A rollback plan must rely on a genuinely usable recovery point. A backup file or snapshot status `completed` alone does not prove a restore will succeed.

### 4.1. Mechanisms by Asset Type

| Asset | Protection/Rollback Mechanism | Required Verification |
|---|---|---|
| Application artifact | Retain immutable artifacts, release manifests, and prior deployment revisions. | Pull/deploy exact digest and verify runtime compatibility. |
| Configuration | Versioned config, IaC commits, snapshot metadata, or policy exports. | Can apply old revision and inspect effective state. |
| Infrastructure | IaC state/plans, resource snapshots, config backups, and backup access paths. | Revert does not accidentally delete stateful resources/data. |
| Database | Native backups, snapshots, PITR, transaction logs, and suitable schema/data exports. | Restore/decrypt, integrity, log chain continuity, and RPO/RTO. |
| Object/file storage | Versioning, immutable backups, manifests/checksums, and retention. | Can restore object/version and access permissions. |
| Queue/stream | Retention, offsets/checkpoints, archives, or replay sources. | Replay avoids duplicates and preserves required ordering. |
| Secret/key | Key versions, recovery access, rotation records, and policy escrow. | Restore path has decrypt rights; never restore compromised secrets. |
| External system | Provider references, idempotency keys, audits, and compensation procedures. | Look up status and execute controlled compensation. |

### 4.2. Backups Must Have Suitable Scope and Consistency

Select full backups, incrementals, snapshots, database-native backups, or PITR based on data type and recovery goals. Verify whether snapshots are application-consistent or merely crash-consistent. For distributed databases or multi-volume setups, ensure consistent capture points or post-restore reconciliation procedures.

### 4.3. Verifying Restore Capability

Before high-risk operations:

1. Confirm backup ID, timestamp, location, retention, and scope.
2. Check backup catalog and transaction log chain if using PITR.
3. Confirm key/decrypt permissions and restore identity.
4. Check storage capacity, network, and recovery environment.
5. Perform a test restore or reference a valid recent restore rehearsal.
6. Run integrity, consistency, and business invariant checks.
7. Measure recovery time against RTO and data point against RPO.
8. Explicitly document limitations or untested dependencies.

If a test restore cannot run prior to the change, assess the risk and obtain an authorized decision. For deletions, irreversible data migrations, or critical services, never rely on a backup lacking adequate recovery evidence.

### 4.4. Protecting Recovery Copies

Backup/recovery copies need appropriate access controls, encryption, retention, and isolation. Credentials used to execute a change should not be able to arbitrarily delete or shorten retention on all backups. Verify separation of duties across backup writers, restore operators, vault administrators, and key administrators.

## 5. Designing Triggers and Stop Conditions

The plan must define upfront when to continue, when to pause, and when to initiate rollback/recovery. Waiting until the entire system fails wastes critical time or crosses points of no return.

### 5.1. Rollback Trigger Categories

- Health/readiness checks fail or replicas repeatedly crash.
- Error rate, latency, or availability breach guardrails/SLOs.
- Dependency timeouts, quotas, or circuit breakers spike abnormally.
- Data integrity, checksums, invariants, or reconciliation drift outside tolerance.
- Migration/schema compatibility checks fail.
- Queue age, consumer lag, retries, or DLQs breach thresholds.
- Capacity headroom is insufficient or disk/WAL/connections near exhaustion.
- Security controls disabled, credentials exposed, or unauthorized policy changes detected.
- Operation exceeds max duration or remaining recovery buffer shrinks too far.
- Telemetry/checkpoint loss prevents determining actual state.

### 5.2. Triggers Must Be Measurable

Never write "roll back if system becomes unstable." Define:

- Metrics/logs/events and data sources.
- Scope: service, route, region, database, tenant, or batch.
- Thresholds, sustained duration, and baseline.
- Severity and decision owner.
- Immediate action: pause, stop, isolate, roll back, or escalate to incident.
- Conditions permitting resume or reopening traffic.

Illustrative example: "Halt next wave if checkout error ratio exceeds 2% for 5 minutes or p95 latency exceeds 900 ms continuously for 5 minutes; Incident Commander decides application rollback after confirming migration state." These figures are not default thresholds for other services.

### 5.3. Distinguishing Pause, Abort, and Rollback

| Action | Purpose | Example |
|---|---|---|
| Pause | Temporarily halt change expansion to observe or address conditions. | Hold rollout at canary; stop creating new batches. |
| Abort | Terminate the current operation via a safe mechanism. | Cancel uncommitted job or stop scheduler. |
| Rollback | Return component to a prior target. | Deploy old artifact or apply prior config revision. |
| Restore/recovery | Recover data/resources or advance to a consistent state. | PITR database and replay valid transactions. |
| Forward-fix | Proceed with a new fix when rollback is unsafe. | Patch code to work with current schema. |

Never terminate processes or kill queries arbitrarily before knowing transaction/commit state. Runbooks must clarify how to pause schedulers, drain workers, cancel queries, roll back transactions, and verify state.

## 6. Sequencing Recovery and Dependencies

Recovery order matters. If database schema is incompatible with old application code, deploying the old code first can cause write errors. If traffic reopens before queue consumers or dependencies stabilize, backlogs can immediately rebuild.

### 6.1. Mapping Dependencies

Identify:

- Producers/consumers and event schemas.
- Applications/APIs with database schemas and stored procedures.
- Services with secrets, certificates, identity providers, and KMS.
- DNS, load balancers, ingress, firewalls, and service discovery.
- Caches, search indexes, read models, and data pipelines.
- External providers: payment, email, identity, fulfillment.
- Schedulers, crons, workers, and workflow engines.

### 6.2. Defining Rollback Sequence

Build a step-by-step table with pre/post conditions and dependencies. Example for an application release with an expand migration:

1. Hold traffic at a safe level or pause the failing workflow.
2. Pause background jobs/consumers that could write incompatible data.
3. Verify current schema remains backward-compatible with the old artifact.
4. Deploy the old artifact using its approved immutable digest.
5. Apply compatible config/flags while keeping valid credentials intact.
6. Check database, queues, caches, and dependencies.
7. Run smoke tests and business reconciliation.
8. Resume workers/consumers in dependency order.
9. Gradually reopen traffic and monitor SLIs/SLOs.

This is an example only. A network change may require restoring an admin path before rolling back a firewall; a database change may require PITR and replay before deploying the application. Sequence must follow actual system dependencies.

### 6.3. Avoid Mechanical Reverse-Order Rollback

Simply reversing a deployment checklist does not guarantee safe recovery. Some steps cannot be reversed, some depend on other steps, and some should remain in place. For each step, mark `undo`, `retain`, `compensate`, or `forward-fix`, along with transition criteria to the next step.

## 7. Handling Data and Transactions Created After the Recovery Point

Restoring data to a point before the change can drop valid transactions created afterward. This is one of the highest risks in any rollback plan.

### 7.1. Example of Losing Recent Data

Suppose a database backup ran at 01:00. The change started at 02:00, customers placed orders until 02:30, and corruption was detected at 02:35. Restoring the full 01:00 backup wipes valid orders placed after 01:00 unless capture/replay exists.

Before restoring, determine:

- Exact recovery point and transaction position.
- Valid transactions occurring after the recovery point.
- Whether they can be replayed from transaction logs, event logs, or a system of record.
- Whether selective restoration is possible instead of full restore.
- External side effects already committed and required compensations.
- Which data owner confirms post-recovery reconciliation.

### 7.2. Strategies to Preserve Recent Data

- **PITR to the right timestamp:** choose a point right before the fault, then replay valid transactions if possible.
- **Capture/replay:** capture events/transactions post-recovery point and replay in order with idempotency.
- **Selective restore:** restore specific tables/partitions/records if engine and application safely support it.
- **Forward-fix:** keep current state and repair corrupted data via controlled migration/corrections.
- **Compensation:** issue offsetting transactions for side effects that cannot be removed from external systems.

Not every database supports clean selective restore or replay. Test the strategy at equivalent schema and volume before relying on it.

### 7.3. Checkpoints and Idempotency During Replay

Replays must preserve event IDs/idempotency keys, offsets/sequences, and committed checkpoints. Consumers must guard against duplicates. If it is unclear whether a batch committed, reconcile before replaying; never replay blindly.

### 7.4. Systems of Record and Reconciliation

After restore/rollback, compare against the system of record and reconciliation sources. For monetary transactions, reconcile by currency and status; never sum across different currencies. For orders/inventory, verify state transitions, reservations, and shipments. For identity, verify accounts, permissions, and audit history.

## 8. Rollback Approaches by Operation Category

### 8.1. Application Releases

Prepare the old artifact, immutable digest, deployment manifest, config revision, and schema compatibility range. After redeploying, verify all replicas/workers, smoke tests, SLIs/SLOs, and queues. Never assume application rollback automatically reverses migrations.

### 8.2. Configuration/IaC Changes

Save prior revisions, effective state, plans/diffs, and resource dependencies. Revert via the authoritative configuration source; confirm runtime reloaded without overrides from environment variables or secret managers. For network/identity changes, preserve break-glass access paths to prevent self-lockout.

### 8.3. Database/Schema Migrations

Determine whether the migration is transactional, check schema compatibility, data backfill state, and points of no return. With expand-and-contract, application rollback usually works during the expand phase, while the expanded schema should stay if old code tolerates it. Contract steps require forward recovery or an approved restore plan.

### 8.4. Bulk Data Updates/Deletions

Save before-images, backups/PITR, predicates, affected row counts, batch IDs, and checkpoints. For reversible updates, retain prior values sufficient for restoration. For deletions, verify retention/versioning and how new transactions are preserved. Run validation and reconciliation after reversal.

### 8.5. Network/Security Policies

Save current policies, rule ordering, dependencies, and backup management paths. Ensure rollback does not widen privileges or re-enable compromised credentials. When rolling back a security patch due to regression, establish compensating controls and a replacement deadline.

### 8.6. Secret/Certificate/Key Rotations

Never restore an old secret if it was exposed or revoked. Identify valid versions, overlap windows, client reload behavior, and trust chains. Retain old decryption keys for historical data throughout backup retention; never delete old keys before checking dependencies.

### 8.7. Queue/Stream/Consumer Changes

Save consumer group offsets, schema versions, retention, and DLQ states. Pause consumers when needed; determine which events processed and which side effects occurred. Replay in batches using checkpoints, idempotency, and rate limits.

### 8.8. Managed Service/Provider Changes

Verify provider rollback capabilities, maintenance windows, snapshots/backups, API versions, region dependencies, and SLAs. Some managed services forbid major-version downgrades; in those cases, migrate to a fresh instance or restore/rebuild.

## 9. Preparing Executors, Permissions, and Coordination Channels

A plan only helps if authorized people know how to execute it when an incident strikes.

### 9.1. Role Assignments

| Role | Responsibility in Recovery |
|---|---|
| Change owner | Prepares plan, scope, targets, and pre-change evidence. |
| Operator | Executes approved steps and records outcomes. |
| Service owner | Accountable for readiness and service state. |
| Incident commander/change decision owner | Decides pause, rollback, restore, or forward-fix within authority. |
| Data owner | Decides on data, systems of record, replay, and reconciliation. |
| Security owner | Assesses security risk, credentials, keys, and compensating controls. |
| Dependency owner | Supports recovery of upstream/downstream systems. |
| Communications lead | Updates internal teams/users per approved plan. |

One person may cover multiple roles in smaller systems, yet approving destructive actions or accepting residual risk must honor separation of duties.

### 9.2. Verifying Access Permissions Pre-Change

- Can the deployment identity pull the target artifact and update workloads?
- Does the restore identity hold permissions to read backups and decrypt with the right keys?
- Can operators access consoles/clusters/databases if SSO or primary networks fail?
- Are break-glass credentials secured and tested?
- Are temporary permissions time-bound and audited?
- Is a second approver available for delete/restore/credential changes when policy requires?

Never store passwords, private keys, or tokens in runbooks. Reference only secret managers and secure access retrieval procedures.

### 9.3. Coordination and Notification Channels

Change plans must specify the incident bridge/channel, status updater, reporting cadence, escalation path, and notification templates. If changes impact users or partners, establish upfront who may send external notices and which wording is pre-approved.

## 10. Rehearsing and Testing Rollback Plans

An untested plan can hide missing steps, insufficient permissions, or flawed time estimates. Rehearsals validate both technical procedures and team coordination.

### 10.1. Rehearsal Levels

- **Tabletop:** walk through steps and decisions using scenarios; suitable for testing ownership, triggers, and escalation.
- **Dry-run:** execute validation, plans, or non-mutating commands where tools support it.
- **Restore rehearsal:** restore backups into an isolated environment, verifying integrity and application behavior.
- **Staging rollback:** run deploy/rollback under production-like configuration.
- **Game day/fault injection:** inject controlled faults to verify triggers, stops, and recovery.

### 10.2. Scenarios Worth Testing

- Target artifact fails to pull or digest mismatches.
- Config rollback fails to propagate to some replicas.
- Migration partially completes and old code is incompatible.
- Restore requires an old key version or cross-region KMS endpoint.
- Backup lacks transaction logs or restore exceeds RTO.
- Queue holds new-version events unparseable by old consumers.
- Firewall rollback breaks primary management connectivity.
- External payment side effect succeeded despite request timeout.
- Primary operator is unavailable and break-glass is required.
- Telemetry drops mid-change, making actual state unreadable.

### 10.3. Measuring Recovery Time

Measure separately:

- Time to detect: from condition onset to awareness.
- Time to decide: from awareness to rollback/recovery decision.
- Time to execute: duration of technical steps.
- Time to validate: time to verify runtime, data, and business flows.
- Time to restore traffic: time to reopen traffic safely.

Total duration must be compared against RTO/change window. If a restore takes 90 minutes while the change plan allocates 30 minutes, the plan fails its target. Reduce recovery time, change strategy, or obtain explicit acceptance of residual risk.

### 10.4. Rehearsal Pass Criteria

- Participants locate targets and the right runbooks.
- Triggers and decision authority are understood consistently.
- Artifacts/configs/data recover within target times.
- No unintended destructive steps occur.
- Checkpoints and evidence clearly show state after each step.
- Smoke tests and business reconciliation pass.
- Gaps are logged with owners and due dates.

## 11. Example Rollback Plan for a Release with Migration

Suppose Order Service prepares a new release. The release adds a `fulfillment_state` column, backfills data from legacy states, and shifts some workers to event schema version 4. The plan must preserve the ability to revert to the prior application version during initial rollout.

### 11.1. Step Classification

| Step | Change | Reversibility | Plan |
|---|---|---|---|
| 1 | Add nullable column and new index. | Reversible/conditionally reversible. | Can keep expanded schema; drop only after a separate gate. |
| 2 | Deploy new application reading old/new fields. | Reversible. | Deploy old artifact if schema remains backward-compatible. |
| 3 | Backfill `fulfillment_state`. | Conditional. | Checkpoint by key range; keep mapping/old value or forward-fix. |
| 4 | Worker emits version 4 events. | Compensatable/conditionally reversible. | Pause worker; old consumer resumes only once event compatibility is confirmed. |
| 5 | Contract old field. | Difficult/irreversible. | Do not run in the same change window; requires separate approval and recovery plan. |

### 11.2. Triggers and Gates

- Halt rollout if workflow error rate rises above guardrail.
- Pause backfill if affected row counts or invariants mismatch.
- Stop workers if DLQ/consumer lag grows due to schema version 4.
- Do not roll back the application if schema already contracted and old code requires the dropped field.
- Never reopen full traffic while reconciliation or smoke tests fail.

### 11.3. Rollback Sequence

1. Incident Commander confirms rollback trigger and opens an incident record.
2. Hold traffic or pause the failing workflow; pause related backfill/workers.
3. Record batch ID, last committed key, consumer offset, and schema version.
4. Inspect migration history and actual schema; confirm old column still exists.
5. Deploy old artifact by immutable digest.
6. Apply compatible config/feature flags; retain valid credentials.
7. Verify database reads/writes, queue schemas, and consumer compatibility.
8. Reconcile backfilled records; keep new field untouched unless necessary.
9. Run smoke tests and workflow tests in controlled traffic/environment.
10. Resume workers, reopen traffic gradually, and monitor SLIs/SLOs.

### 11.4. If the Contract Step Already Ran

If the old field was dropped, do not immediately attempt deploying the old artifact. Hold traffic safely, evaluate a forward-fix supporting the current schema, or perform restore/PITR plus valid transaction replay. The Data Owner decides data handling; the Service Owner confirms runtime compatibility; the Incident Commander coordinates the decision.

## 12. Rollback Plan Template

A rollback plan should be part of the change record and detailed enough for another person to execute. The template below illustrates key fields:

```yaml
change:
  id: CHG-OPS-006
  service: order-service
  environment: production
  owner: order-service-owner
  operator: release-oncall
  decision_owner: incident-commander
  scope:
    components:
      - application
      - configuration
      - database-schema
      - async-worker
    expected_duration_minutes: 45

baseline:
  release_id: order-2026.12.01.4
  artifact_digest: sha256:current-approved-digest
  config_revision: order-prod-config-83
  schema_version: 52
  backup_id: order-db-before-change
  recovery_point: "2026-12-01T01:00:00Z"
  consumer_offset_reference: order-events-checkpoint-981

rollback_target:
  release_id: order-2026.11.28.2
  artifact_digest: sha256:previous-approved-digest
  config_revision: order-prod-config-81
  schema_compatibility: "52 is backward-compatible with target release"
  feature_flags:
    new_fulfillment_flow: false

triggers:
  - signal: order_error_ratio
    condition: "> 2% for 5m"
    action: pause_and_assess
  - signal: data_invariant_failures
    condition: "> 0 critical violations"
    action: stop_and_escalate

steps:
  - order: 1
    action: pause_backfill_and_worker
    owner: data-platform-oncall
    verification: no_new_batch_or_event_is_started
  - order: 2
    action: verify_schema_compatibility
    owner: database-oncall
    verification: old_application_read_write_test
  - order: 3
    action: deploy_previous_artifact
    owner: release-oncall
    verification: all_replicas_match_target_digest
  - order: 4
    action: validate_data_and_business_flow
    owner: service-owner
    verification: reconciliation_and_smoke_test_pass

recovery:
  strategy: application_rollback_keep_expanded_schema
  restore_required: false
  forward_fix_fallback: true
  rto_minutes: 60
  rpo: "no committed order event loss"

approval:
  change_approved: true
  data_owner: approved
  service_owner: approved
  reviewed_at: "2026-12-01"
```

This is a structural example, not an executable script. Digests, schema compatibility, thresholds, owners, backup references, and RTO/RPO must come from real systems. Never place secret values, tokens, or personal data in change records.

## 13. Evidence Required for ORR and Change Approval

| Category | Evidence | What Reviewers Must Verify |
|---|---|---|
| Change scope | Change record, components, dependencies, and blast radius. | Scope is understood and approved. |
| Reversibility | Matrix of reversible/conditional/compensatable/irreversible steps. | Irreversible operations are not falsely assumed rollback-safe. |
| Baseline | Pre-change artifact, config, schema, data, queue, and SLIs. | Pre-change state exists for comparison. |
| Recovery copy | Backup/snapshot/PITR ID, timestamp, keys, and retention. | Recovery point exists and is suitable. |
| Restore readiness | Restore tests, integrity, consistency, and RTO/RPO. | Actual restoration works. |
| Rollback target | Immutable digest, config revision, and compatibility matrix. | Target is deployable and compatible. |
| Trigger/stop | Metrics, thresholds, hold duration, owner, and action. | Clear rules for when to pause/roll back. |
| Step sequence | Runbook, dependency order, operators, and verification. | Execution sequence is safe and actionable. |
| Data recovery | Checkpoints, transaction positions, replay/compensation. | Valid transactions after recovery point are handled. |
| Access | IAM/RBAC, break-glass, restore identity, and approvals. | Responders hold needed rights with audit trails. |
| Rehearsal | Tabletop/dry-run/restore/game day records. | Plan has been rehearsed. |
| Validation | Smoke tests, SLIs/SLOs, data invariants, and reconciliation. | Post-recovery state meets criteria. |
| Handover | Residual risks, owners, findings, and communication records. | Remaining work has accountable owners. |

Evidence must include source, timestamp/timezone, environment, change ID, asset/digest, executor, reviewer, and limitations. Never attach secrets or sensitive data dumps; use metadata, aggregates, or masked samples.

## 14. Acceptance Criteria for Rollback Plans

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| `RBP-REV-01` | Every change step is classified by reversibility with a matching plan. | Reversibility matrix and change plan. |
| `RBP-BASE-02` | Pre-change baselines and checkpoints are retrievable. | Release/config/schema/data/queue baseline records. |
| `RBP-TGT-03` | Rollback target is identified and remains available. | Artifact digest, config revision, and registry/reference checks. |
| `RBP-DATA-04` | Backups/recovery points fit requirements, with verified keys and restore paths. | Backup inventory, restore rehearsals, and integrity evidence. |
| `RBP-TRG-05` | Triggers and stop criteria are measurable, with owners and escalations. | Alerts/queries, threshold rationale, and runbook. |
| `RBP-SEQ-06` | Rollback sequence accounts for dependencies and compatibility. | Dependency map and step-by-step procedure. |
| `RBP-ASYNC-07` | Queues, events, replays, and external side effects have defined handling. | Offsets/checkpoints, idempotency, and compensation plan. |
| `RBP-ACCESS-08` | Operators hold proper access; break-glass and approvals work. | Access reviews, tests, and audit records. |
| `RBP-TEST-09` | Plan was rehearsed at a level commensurate with risk. | Tabletop/dry-run/restore/game day results. |
| `RBP-VAL-10` | Post-recovery smoke tests, SLIs/SLOs, and data reconciliation exist. | Validation reports and owner sign-off. |
| `RBP-OPS-11` | Owners, communications, residual risks, and handovers are defined. | Change records, incident contacts, and follow-up lists. |

Thresholds, RTO/RPO, and rehearsal depth must reflect criticality, SLOs, data sensitivity, and organizational policy. Do not copy illustrative values from this guide as generic configuration. A change is ready only when its plan fits the actual artifacts, data, dependencies, and production environment.

## 15. Common Mistakes

**Writing only "roll back by deploying previous version."** May miss config, schema, workers, queues, and side effects. List all modified components.

**Confusing rollback with restore.** Redeploying code does not recover deleted data. Pick the right mechanism per asset.

**Relying on untested backups.** Backups can lack logs, keys, or catalogs. Verify restore paths and integrity.

**Failing to save pre-change artifact/config revisions.** Unknown exact target or old config changed. Save immutable references and effective state.

**Mechanically reversing all steps.** Dependencies and points of no return may dictate a different order. Build dependency maps and gates.

**Rolling back the application after schema contraction.** Old code may fail to read/write. Verify compatibility and points of no return.

**Restoring the entire database without preserving new transactions.** Risks losing valid orders/payments. Use PITR, capture/replay, or controlled forward-fix.

**Ignoring external side effects.** Payments, emails, or webhooks do not vanish upon rollback. Use provider references and compensation.

**Not checking recovery permissions.** During an incident, operators lack rights to decrypt or deploy targets. Test access pre-change.

**Vague triggers or missing decision makers.** Teams argue during outages. Define thresholds, owners, and escalations upfront.

**Leaving no recovery buffer.** Change windows expire before verification finishes. Estimate and rehearse total recovery time.

**Never testing the plan.** Runbooks may miss steps or rely on deprecated commands. Rehearse and update after every trial.

## 16. Pre-Execution Practical Checklist

- [ ] Change record states goal, scope, owner, operator, and decision owner.
- [ ] Dependencies and blast radius are mapped.
- [ ] Every step is classified as reversible, conditionally reversible, compensatable, or irreversible.
- [ ] Points of no return are marked with separate approvals.
- [ ] Baselines for artifacts, config, infrastructure, schema, data, queues, and business state are recorded.
- [ ] Rollback target has an immutable reference and remains available.
- [ ] Appropriate backups/snapshots/PITR exist with verified keys, retention, and restore paths.
- [ ] Checkpoints, transaction boundaries, and commit-state inspection methods are clear.
- [ ] Trigger/stop criteria include metrics, thresholds, durations, owners, and actions.
- [ ] Rollback sequence addresses dependencies, schema compatibility, and side effects.
- [ ] A strategy exists to preserve valid transactions after the recovery point.
- [ ] Queue/event replay defines offsets, idempotency, rate limits, and checkpoints.
- [ ] External side effects have provider references and compensation procedures.
- [ ] Operators hold deploy/restore/decrypt permissions; break-glass is tested.
- [ ] Communication channels, escalations, and status updaters are identified.
- [ ] Risk-appropriate rehearsals completed or gaps explicitly accepted by authority.
- [ ] Estimated rollback, validation, and traffic recovery fit target timelines.
- [ ] Post-recovery smoke tests, SLIs/SLOs, integrity checks, and business reconciliation exist.
- [ ] Evidence, residual risks, and handover owners are defined.

A rollback plan is ready when the team knows exactly which changes are reversible, which targets to restore, which data and side effects to preserve or compensate, which conditions force a halt, and who holds decision authority. The plan must be validated via appropriate rehearsals, linked to traceable baselines/checkpoints, and conclude with both technical and business verification. This enables on-call staff to recover in a controlled manner and hand off clear status when a system-modifying operation encounters issues.

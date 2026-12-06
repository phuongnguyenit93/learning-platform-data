# Preparing Recovery Plans and Rollback-Ready Versions

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, deployment delivers artifacts, configuration, and related changes into the target environment, then verifies that the service operates properly. Before modifying production, teams must know how to return the service to a safe state if the new version causes failures. This requires keeping a rollback-ready version on hand, verifying compatibility, protecting data, and clearly defining who is authorized to execute recovery.

A rollback plan that merely states "redeploy the previous version" is not enough. The prior version may be incompatible with a new database schema, altered configuration, in-flight queue messages, or newly written data formats. The old artifact might also have been purged from the registry or banned due to a security vulnerability. Recovery must be designed as part of the release itself, complete with triggers, step-by-step procedures, evidence, and verification criteria.

This lesson focuses on preparing recovery plans before deployment, choosing a stable version, preserving required artifacts and configuration, assessing data compatibility, checking backup/restore readiness, and structuring runbooks so teams can respond within target timelines.

After this lesson, learners can:

- Identify the latest known-good version and preserve sufficient artifacts to redeploy it.
- Distinguish between application, configuration, infrastructure, traffic, and data recovery.
- Assess compatibility between the old version and current schema/data.
- Determine when rollback is appropriate versus when roll-forward or other mitigations are required.
- Prepare backups, restores, RTO, RPO, and recovery runbooks.
- Define owners, execution authority, triggers, and post-recovery verification criteria.

## 1. Why Prepare Recovery Before Deployment?

Deployments can fail at many layers. An artifact may contain bugs; configuration may point to the wrong service; infrastructure may lack resources; a migration may break data compatibility; traffic may shift too quickly; or an external dependency may fail under new load.

If teams only start planning rollback after an incident hits, they must hunt down old artifacts, identify prior config, inspect schemas, locate access credentials, and improvise commands while users are impacted. Those steps lengthen recovery time and increase the risk of operator mistakes.

Preparing ahead answers critical questions:

- Which version is currently considered stable?
- Does that artifact still exist and can its digest be verified?
- Can that version run against the current schema, data, and configuration?
- How can traffic be shifted back to the old version?
- If data recovery is required, which backup is used and has restore been tested?
- Who holds authority to halt rollout, roll back, or trigger emergency procedures?
- Which criteria prove the service has returned to a safe state?

A solid recovery plan reduces decision time. Rather than inventing fixes under pressure, on-call responders follow a tested runbook with known bounds for every action.

## 2. Identifying the Scope Requiring Recovery

Not every incident requires reverting the entire system. Identify which change layer caused the failure and the affected blast radius.

| Layer | Example changes | Possible recovery actions |
|---|---|---|
| Application | Binary, container image, package | Redeploy known-good artifact |
| Configuration | Timeouts, endpoints, feature flags | Restore prior config revision or fix values |
| Infrastructure | Replicas, network policies, storage classes, instance types | Revert IaC or apply known-good infra state |
| Traffic | Routes, backend weights, DNS, load balancers | Shift traffic back to stable backends |
| Data | Schemas, migrations, business records | Restore, run safe reverse migration, or roll-forward |
| Secrets and identity | Credentials, certificates, IAM bindings | Restore valid references, rotate, or re-grant access |
| Dependencies | Message brokers, caches, databases, external APIs | Switch endpoints, shed load, failover, or recover dependency |

Application recovery does not equate to data recovery. If the new version only introduced a UI display bug while data remains intact, rolling back the image may suffice. If a migration deleted or transformed data, bringing the old image back may worsen failures.

A release record should bind all changed layers to a single deployment ID so operators see everything altered in a release. During recovery, evaluate the entire set of related changes rather than looking only at the application version.

## 3. Identifying a Rollback-Ready Known-Good Version

A rollback target is a verified release capable of serving the service under current compatibility conditions. It is usually the release immediately preceding the one being deployed, though not always the previous sequential version number.

For instance, version `4.2.0` might have been the most recent release, yet harbor a late-discovered bug. If `4.1.3` was the last version confirmed stable and compatible with current data, `4.1.3` may be the better rollback target.

To select a rollback target, check:

1. **Operational status:** the version ran stably and met health criteria in an appropriate environment.
2. **Data compatibility:** can the version read and write the current schema and data?
3. **Configuration compatibility:** is the prior config revision still valid for that version?
4. **Infrastructure compatibility:** do the runtime, APIs, network, and dependencies still support the old version?
5. **Security:** does the artifact have critical vulnerabilities or has it been revoked?
6. **Retrievability:** is the image/package still in the registry, and can its digest and signature be verified?
7. **Operational readiness:** are runbooks, access permissions, and required dependencies still ready?

Never assume an old version is automatically safe. A rollback target must be reviewed and approved before release, especially when data or security policies have changed.

## 4. Preserving Artifacts, Configuration, and Release Evidence

To redeploy a stable version, teams must preserve the exact released artifact. Tags can be moved or overwritten; always store the immutable digest or checksum in the release record.

Minimum evidence to retain:

| Component | Evidence to preserve |
|---|---|
| Artifact | Name, version, digest/checksum, registry location, signature |
| Source | Repository, commit ID, tag, or revision |
| Build | Pipeline run ID, toolchain, dependency locks, and provenance |
| Configuration | Config revision, secret references, feature flag states |
| Infrastructure | IaC revision, cluster/region, manifests, or resource versions |
| Traffic | Route revisions, backend weights, DNS/load balancer settings |
| Data | Migration version, backup reference, schema version |
| Verification | Test reports, health checks, SLI/SLO metrics, and release outcomes |
| Decisions | Approvers, timestamps, rollback target, and runbook version |

Never store secret values in release records. Store only secret references and version IDs from the secret or credential provider.

A recovery manifest can look like this:

~~~yaml
recovery:
  service: orders-api
  current_release:
    version: "4.2.0"
    image: registry.example/orders-api
    digest: "sha256:current..."
    config_revision: "orders-prod-118"
  rollback_target:
    version: "4.1.3"
    image: registry.example/orders-api
    digest: "sha256:known-good..."
    config_revision: "orders-prod-113"
  compatibility:
    schema_min: 17
    schema_max: 19
    current_schema: 18
    rollback_supported: true
  data_recovery:
    backup_reference: "orders-prod-backup-2026-12-02T08"
    restore_tested_at: "2026-11-28"
  runbook: "orders-api-production-recovery-v5"
~~~

This is an illustrative example. Real fields must reflect your actual system. Set `rollback_supported` to `true` only after verifying compatibility, not merely because the old artifact still exists.

Deploy container images by digest. For packages or binaries, verify matching checksums and signatures. Retain artifacts long enough to satisfy retention policies, fault-detection windows, and audit rules.

## 5. Assessing Application-to-Data Compatibility

This is one of the most critical checks when preparing rollback. Older application versions may not understand new schemas or may misprocess data written by the new version.

Three common schema change categories:

- **Backward-compatible:** adding nullable columns or new tables that the old version can ignore.
- **Incompatible:** renaming columns, dropping fields, changing data types, or changing semantics of data still needed by the old version.
- **Data transformations:** converting formats or updating records under new logic; even without schema changes, the old version might misinterpret modified data.

Before release, determine whether old and new versions can coexist during rollout. In rolling deployments, both versions may run side by side for minutes or longer. Schemas and internal APIs must support that transition window.

### 5.1. Expand–Contract to Preserve Rollback Capability

The expand–contract pattern phases schema changes into multiple steps:

1. **Expand:** add new structures without removing old structures.
2. **Deploy compatible code:** deploy application code compatible with reading/writing both old and new structures.
3. **Migrate data:** convert or backfill data in controlled batches.
4. **Verify:** check integrity and confirm no old version still depends on the old structure.
5. **Contract:** remove old structures only in a subsequent release.

For example, when renaming `customer_name` to `display_name`, do not drop the old column in the first release. Add `display_name`, update the app to read the new column while temporarily dual-writing both, backfill historical data, verify, and drop `customer_name` only once no old version needs it.

### 5.2. Down-Migrations Are Not Always Safe

A migration may lack an exact inverse. Merging two fields into one may lose information needed to split them again. Deleting or lossily normalizing data prevents schema rollback from recreating prior data.

In these cases, you may need to:

- Roll forward with a corrective migration.
- Use temporary compatibility tables or columns.
- Restore data from backups or point-in-time recovery.
- Run reconciliation or business data-repair jobs.
- Disable a single feature via a feature flag while keeping everything else running.

Plans must explicitly state which steps are reversible, which require forward fixes, and which require data restoration.

## 6. Backups, Restores, and RTO/RPO Targets

Backups are valuable only when they can be restored and post-restore data meets requirements. A backup file sitting in storage does not prove a team can restore it during an incident.

Two standard targets:

- **RTO (Recovery Time Objective):** the maximum target time to restore service operation after an incident.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed as a time interval of data.

For example, a service with a 30-minute RTO and 5-minute RPO needs recovery procedures capable of restoring operation within 30 minutes while bounding data loss to at most 5 minutes as defined by the business. Actual achievable targets depend on system architecture, backup frequency, transaction logs, replication, and restore workflows.

| Method | Purpose | What to verify |
|---|---|---|
| Snapshot | Captures storage/database state at a point in time | Consistency and capture timestamp |
| Full backup | Stores complete dataset periodically | Restore duration and storage capacity |
| Incremental backup | Stores changes since the prior backup | Dependency chain and restore ordering |
| Transaction log backup | Enables recovery to a specific timestamp | Log continuity and replayability |
| Replication | Maintains a copy on another system | Replication lag and risk of replicating logic errors |
| Point-in-time recovery | Restores to an exact timestamp | Pinpointing the moment before corruption |

Replication does not replace backups. If an accidental deletion or corrupted write occurs, replication dutifully copies that error to replicas. Combine immutable backups, delete protections, and restore drills.

Before releases with high-risk data changes, confirm the latest backup, its data scope, accessibility, estimated restore time, and responsible owner. For critical systems, run periodic restore tests in isolated environments.

## 7. Choosing Rollback, Roll-Forward, or Mitigation

Rollback returns the system to a prior version or configuration. Roll-forward deploys a new change to fix a defect in the current version. Mitigations include toggling feature flags, throttling traffic, switching backends, or pausing a business flow.

| Scenario | Typical appropriate action | Condition |
|---|---|---|
| Bug in new app; schema remains compatible | Roll back artifact | Old version can read/write current data |
| Bad new configuration | Restore prior config revision or fix value | Old config still matches current runtime |
| Isolated bug in a single new feature | Toggle off feature flag or narrow scope | Can disable without breaking other flows |
| Destructive migration already ran | Evaluate roll-forward or data restore | Pure code rollback may be unsafe |
| Old version has a critical vulnerability | Roll forward or deploy patched build | Do not revert to a revoked artifact |
| Unstable new infrastructure | Revert IaC or shift traffic to stable environment | Old resources still exist and data is synced |
| External dependency outage | Failover, circuit breaker, or load shedding | Fallback dependency has been tested |

Base the decision on root cause, blast radius, compatibility, and urgency. Do not trigger automatic rollback on brief metric noise without sufficient evidence; equally, do not press forward with rollout when severe failure signals persist.

A rollback target must be known-good, permitted to run, and compatible with current state. If the old version carries vulnerabilities or has been revoked, rolling forward to a verified fix is usually the right choice.

## 8. Preparing Traffic and Rollout Strategies for Recovery

Recovery plans must specify how traffic shifts, because bringing up an old artifact does not guarantee users automatically route to it.

| Strategy | How it supports recovery | What to prepare |
|---|---|---|
| Rolling | Halt rollout midway and replace already-updated instances | Side-by-side compatibility, connection draining, and readiness |
| Blue-green | Shift traffic back to the preserved blue environment | Old environment kept alive; compatible data and sessions |
| Canary | Drop traffic weight to 0% for the faulty version | Versioned routing, per-version metrics, and stop thresholds |
| Recreate | Stop new version, then start stable version | Acceptable downtime and ready old artifact |
| Feature flag | Turn off faulty feature without replacing entire artifact | Fast toggle, audit log, and isolation from faulty code |

In blue-green deployments, keeping the old environment alive briefly after traffic cutover enables fast recovery. Do not tear down the old environment until the verification window finishes and shared-data compatibility is assured.

In canary deployments, predefine stop thresholds, observation windows, and maximum traffic shares. When errors occur, the control plane must stop ramping traffic, update routes, and verify the data plane applied the change. Remember that long-lived connections, session affinity, and DNS caches can keep traffic from shifting instantaneously.

## 9. Defining Recovery Triggers

A runbook must state exact conditions for halting a rollout or initiating recovery. Triggers should rely on measurable signals and thresholds aligned with SLOs.

Example signals:

- Error rate exceeds threshold across the observation window.
- p95 or p99 latency breaches SLO continuously.
- Successful transaction rate drops noticeably.
- Health or readiness checks fail across multiple instances.
- Database connection pools saturate or queue backlogs spike abnormally.
- Data discrepancies, lost transactions, or business invariant violations occur.
- Security alerts indicate compromised credentials or artifacts.
- A critical dependency becomes unresponsive with no available failover.

Distinguish transient blips from systemic failures. Thresholds should consider duration, minimum request volume, and baselines. For severe data corruption or security breaches, do not wait out a full observation window before halting rollout.

A recovery decision flow may look like this:

~~~mermaid
flowchart TD
    A["Start rollout"] --> B["Monitor health, SLIs, and business metrics"]
    B --> C{"Error signals exceed threshold?"}
    C -->|No| D{"Observation window complete?"}
    D -->|No| B
    D -->|Yes| E["Continue rollout per plan"]
    C -->|Yes| F["Halt traffic expansion"]
    F --> G["Identify blast radius and change layer"]
    G --> H{"Known-good version compatible?"}
    H -->|Yes| I["Roll back artifact/config/traffic"]
    H -->|No| J{"Mitigable via flag or traffic shift?"}
    J -->|Yes| K["Disable feature or shift traffic"]
    J -->|No| L["Evaluate roll-forward or data recovery"]
    I --> M["Verify service and data"]
    K --> M
    L --> M
    M --> N{"Recovery criteria met?"}
    N -->|Yes| O["Document and close recovery"]
    N -->|No| P["Escalate incident response"]
~~~

Agree on stop conditions and decision authorities before release. In some setups, automation can pause a canary automatically; data rollbacks or high-impact actions may still require human approval.

## 10. What Should a Recovery Runbook Contain?

A runbook is an actionable operational guide during an incident. It must be specific enough that on-call staff never have to guess commands, targets, or step order.

A runbook should cover:

1. **Scope:** service, environment, region, and related dependencies.
2. **Triggers:** metric thresholds, business failures, security alerts, or incident commander decisions.
3. **Rollback target:** version, artifact digest, config revision, and release record.
4. **Pre-execution checks:** current schema, executed migrations, traffic state, backups, and dependencies.
5. **Execution authority:** roles permitted to halt rollout, shift traffic, roll back, or restore.
6. **Operational steps:** platform-specific commands or actions, ordered with stop criteria.
7. **Verification steps:** readiness, smoke tests, metrics, business flows, and data consistency.
8. **Fallback if recovery fails:** roll-forward, failover, restore, or escalation.
9. **Contacts:** service owner, on-call, database owner, platform, and security.
10. **Evidence:** where to record logs, events, timestamps, and actors.

Never write a runbook saying only "roll back to previous version." Specify the exact digest of the previous version, its paired configuration, whether traffic routing must change, which migrations ran, and what confirms completion.

Example runbook outline:

~~~text
Service: orders-api
Environment: production
Trigger: error rate > agreed threshold for the observation window
Known-good release: 4.1.3
Artifact digest: sha256:known-good...
Config revision: orders-prod-113

Pre-check:
- Confirm current release and schema version.
- Confirm known-good artifact is available and signature is valid.
- Confirm rollback compatibility and traffic target.
- Check whether any destructive migration has run.

Actions:
- Pause rollout.
- Reduce traffic to the new version.
- Deploy the approved known-good digest.
- Apply the compatible config revision.
- Wait for readiness and drain old connections.

Verification:
- Run smoke tests.
- Check error rate and latency.
- Verify critical business transactions.
- Check data integrity and queue backlog.

Escalation:
- If schema is incompatible, stop code rollback and contact database owner.
- If data integrity is uncertain, preserve evidence and invoke data recovery procedure.
~~~

This is an illustrative template, not runnable commands. Test real runbooks against the target platform and service.

## 11. Distinguishing Application Recovery from Data Recovery

Application recovery is usually much faster than data recovery. Bringing up an old image takes minutes; restoring a database can take much longer and may discard transactions created after the backup point.

Before choosing an option, classify the data:

- **Stateless or regenerable data:** caches, build artifacts, or temporary data that can be rebuilt.
- **Replayable state:** events or messages with logs and offsets allowing replay.
- **Critical business data:** orders, payments, accounts, and transactions that must be preserved.
- **Configuration data:** schema versions, feature flags, policies, and migration state.
- **Derived data:** indexes, materialized views, or caches rebuildable from authoritative sources.

If the new app wrote data in a format the old version still reads, code rollback may be safe. If the format changed, you need a compatible migration or roll-forward. If data is corrupted, identify the exact scope of affected records before restoring or running a correction job.

Never restore an entire database just to fix an application bug if a forward fix can resolve it without losing valid transactions. Point-in-time recovery returns the database to before the incident, yet legitimate transactions recorded afterward may also be lost. Any restore decision requires the data owner and business stakeholder.

## 12. Rehearsing Recovery Plans

A recovery plan is trustworthy only after being tested under realistic conditions. Reading a runbook or checking that an artifact exists does not prove rollback will succeed.

Rehearsal tiers:

- **Tabletop exercise:** the team walks through a scenario to clarify decisions, implementers, dependencies, and required data.
- **Restore test:** restore a backup into an isolated environment, verifying duration and integrity.
- **Rollback rehearsal:** deploy the new version and roll back to the known-good version in staging.
- **Traffic failback test:** verify shifting traffic back to old backends and draining connections.
- **Failure injection:** simulate readiness, dependency, or metric failures to test rollout stop triggers.
- **Game day:** coordinated incident drill across development, platform, database, and security teams.

Record each rehearsal:

- Start and end timestamps.
- Versions and digests used.
- Whether runbook steps executed accurately.
- Actual recovery time versus RTO.
- Actual recovery point versus RPO.
- Any steps missing permissions or information.
- Discovered issues and remediation actions.

If a rollback rehearsal fails, do not consider the plan ready simply because documentation is complete. Fix the runbook, improve compatibility, or tighten release gates before going to production.

## 13. Example: Rolling Back Orders API After a Migration Change

Suppose Orders API `4.2.0` adds `display_name` to gradually replace `customer_name`. In this release, the migration adds the new column while keeping the old column. The new app reads `display_name` when populated and continues supporting `customer_name` during transition.

Before release, the team:

- Saved the `4.1.3` image digest and verified its signature.
- Recorded the `4.1.3` config revision.
- Tested that `4.1.3` can still read/write the schema after the expand step.
- Confirmed the migration did not drop the old column.
- Rehearsed rolling back `4.2.0` to `4.1.3` in staging.
- Checked backups and documented the runbook.

At 10% canary, the API error rate spikes due to a null-handling bug in `4.2.0`. The database schema remains compatible with `4.1.3`, and no destructive migration has run.

Operations halts the rollout, shifts traffic off `4.2.0`, deploys the `4.1.3` image digest with its verified configuration, and runs smoke tests. Once error rates and latency return to baseline, the team checks transactions and queue backlogs. The `display_name` column stays in place because it does not break the old version; schema contraction is deferred to a later release after confirming no old app still depends on `customer_name`.

Had `4.2.0` already dropped `customer_name` or transformed data irreversibly, rolling back to `4.1.3` might be unsafe. In that case, the team would roll forward with a compatible patch or execute data recovery approved by the data owner.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Writing only "revert to previous version" | Unknown exact artifact and configuration | Record version, digest, config revision, and release ID |
| Keeping tags but not preserving artifacts | Unable to retrieve old contents | Enforce registry retention and verify digests |
| Assuming code rollback restores the database | Old version may fail on the new schema | Test compatibility and use expand-contract |
| Never testing backup restores | Discovering broken backups during an outage | Run periodic restore drills |
| Restoring all data without scoping | Risks losing valid transactions | Determine scope, PITR, and involve data owner |
| Rolling back to an artifact with a known vulnerability | Reintroduces security risk to production | Choose a safe build or roll forward |
| Failing to preserve old configuration | Old app runs with incompatible new config | Store config revisions and test per version |
| Shifting traffic without connection draining | In-flight requests get dropped | Enforce graceful shutdown and connection draining |
| Unclear decision-maker | Delays recovery during incidents | Assign roles and authority upfront |
| Skipping verification after rollback | Pipeline reports green while business flows fail | Run smoke tests, metric checks, and data integrity checks |
| Runbook exists only on paper | On-call cannot execute it under pressure | Rehearse and update from findings |

## 15. Pre-Deployment Recovery Readiness Checklist

### Versions and Artifacts

- [ ] Rollback target is identified and approved.
- [ ] Old artifact still exists in the registry or repository.
- [ ] Digest/checksum and signature are verified.
- [ ] Source commit, build run, and provenance are traceable.
- [ ] Artifact is not revoked and has no unresolved critical vulnerabilities.

### Configuration and Infrastructure

- [ ] Config revision compatible with the rollback target is preserved.
- [ ] Required secret references and identities remain valid.
- [ ] Infrastructure and runtime still support the old version.
- [ ] Routes, load balancers, and traffic policies can shift back to stable backends.
- [ ] Connection draining and session handling plans are ready.

### Data

- [ ] Current schema is compatible with the rollback version.
- [ ] Migrations are classified as reversible or roll-forward-only.
- [ ] Latest backup and transaction logs are accessible.
- [ ] Restore has been tested within an appropriate timeframe.
- [ ] RTO, RPO, and data loss impact are defined.
- [ ] Data owner approval process is clear if restore or data correction is needed.

### Process and People

- [ ] Rollout stop triggers and recovery conditions are defined.
- [ ] Runbook specifies exact steps, targets, permissions, and verification criteria.
- [ ] Individuals authorized to halt rollout and trigger rollback are assigned.
- [ ] Application, database, platform, and security owners are reachable.
- [ ] Plan has been rehearsed or backed by appropriate test evidence.
- [ ] Release record stores artifact, config, migration, backup reference, and runbook version.

## 16. Conclusion

Recovery plans must be prepared before deployment, starting from identifying a stable version, keeping immutable artifacts, saving compatible configuration, and assessing data changes. Application rollback is safe only when the old version can operate on the current system state; otherwise, teams must consider roll-forward, toggling features, or following a dedicated data recovery process.

A reliable plan includes clear triggers, assigned owners, concrete runbooks, restorable backups, RTO/RPO targets, and post-recovery verification criteria. When these steps are rehearsed and linked to the release record, teams respond faster, eliminate guesswork, and protect both data integrity and service continuity when a deployment goes wrong.

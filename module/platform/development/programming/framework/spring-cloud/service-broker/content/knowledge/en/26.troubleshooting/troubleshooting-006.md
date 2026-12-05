# Package Update Fails While Instance Is Still in Use

A service instance may still be serving applications when an operations team requests a package update: upgrading an engine version, applying a security patch, replacing a runtime package, updating an extension, or switching to a new provider configuration. This operation is more complex than updating metadata because the resource has active consumers, connections, transactions, and data that must be protected. If the provider rejects the update because the instance is in use, the broker must pinpoint the blocking condition, preserve current state, and guide a safe upgrade workflow.

In `SPRING_CLOUD_SERVICE_BROKER`, it is important to distinguish a service plan change under the Open Service Broker API from a package/version upgrade at the provider. Changing a plan is a service configuration change requested by the platform via the update endpoint; upgrading a package is a technical operation that can occur inside the provider even when the plan does not change. Both may appear in the same workflow, yet they have different preconditions, risks, and rollback options.

## 1. Identifying the Exact Type of Update Failing

Before acting, determine what the request is asking to change. The word "package" can refer to several different artifacts.

| Change Type | Example | Responsible Component |
|---|---|---|
| Service plan update | Switching from `standard` plan to `production` plan | Broker and OSB update workflow |
| Provider engine upgrade | PostgreSQL 15 to PostgreSQL 16 | Provider adapter and infrastructure service |
| Security patch | Updating a minor/patch version of a database engine | Provider maintenance workflow |
| Extension/package update | Upgrading a PostgreSQL extension or Redis plugin | Provider or package-management engine |
| Runtime image update | Replacing the image of a broker-managed workload | Provider/container platform |
| Broker software deployment | Upgrading the service broker itself | Broker deployment team; not a service instance update |

Do not treat all cases as a plan `PATCH`. For instance, the `standard` plan may stay unchanged while the provider needs an engine upgrade to patch a CVE. Conversely, a plan change may only adjust quotas or limits without installing a new package.

## 2. Describing Symptoms and Impact

Common symptoms include:

- OSB update returns an error because the provider reports the instance has active connections or transactions.
- The provider job moves to `FAILED` because it cannot stop the engine or acquire a maintenance lock.
- The update runs too long because consumers do not close sessions.
- The new package is partially installed, but the service cannot restart yet.
- The provider rejects the upgrade due to insufficient capacity, quota, or an unsupported source version.
- The instance still serves traffic while the broker records the operation as failed.
- Some bindings keep connecting while others fail due to changed endpoints, protocols, or authentication.
- Retrying `PATCH` spawns multiple upgrade jobs or leaves instance state ambiguous.

Before modifying state, record the instance ID, service ID, plan ID, request fingerprint, broker operation ID, provider job ID, provider resource ID, failure timestamp, and source/target package versions. Do not put passwords, tokens, or sensitive payloads into tickets or logs.

## 3. Verifying Whether the Instance Is Actually in Use

An "instance is in use" message does not always mean an application is actively sending requests. A provider may treat several kinds of activity as active resource usage.

| Indicator | How to Check | Impact on Update |
|---|---|---|
| Active client connections | Connection count, session list, pool metrics | May require draining or waiting for sessions to finish |
| Long-running transactions | Transaction age, lock waits, query duration | Migration/restart may be blocked or cause rollbacks |
| Prepared statements/session state | Engine-specific session metadata | Restart may drop consumer session state |
| Background jobs | Schedulers, replication, backups, vacuum, compaction | May need to wait for jobs to complete |
| Active bindings | Binding records and provider principals | Identifies which consumers to notify or coordinate with |
| Shared service instance | List of spaces/apps using the same instance | Cannot coordinate with only a single consumer group |
| Replication/failover | Replica lag, cluster membership, failover state | Upgrade requires proper ordering and quorum |

An active binding does not always mean open connections exist. An application may be bound while idle; conversely, a consumer may connect using credentials shared outside bindings that the broker cannot observe directly. Therefore, combine broker records with provider telemetry.

## 4. Distinguishing Bindings, Connections, and Dependencies

The broker typically stores binding IDs, principal IDs, and secret references. The provider observes real connections/sessions. These two views complement each other:

- Bindings tell you which consumers have been authorized to use the service.
- Connections tell you which clients are connected at the time of inspection.
- Transactions/jobs tell you which workloads are executing operations that could be disrupted.
- Dependency maps tell you which applications or services will experience downtime if the instance restarts.

Do not automatically unbind all consumers just to make an update succeed. Unbinding can revoke credentials and break application connectivity when the real cause is simply a long transaction waiting to finish.

## 5. Gathering Evidence Before Retrying

A failed update needs enough data for classification. Collect:

1. OSB request: method, endpoint, query, API version, and normalized fields; redact sensitive data.
2. Broker operation: ID, state, attempt count, request fingerprint, and start/end timestamps.
3. Provider operation: job ID, raw status, error code, and provider request ID.
4. Instance state: state stored by the broker and resource state observed by the provider.
5. Consumer usage: active connections, transactions, bindings, and maintenance dependencies.
6. Package metadata: source version, target version, compatibility range, and release notes.
7. Capacity: storage, memory, CPU, quota, replica lag, and maintenance locks.
8. Timeline: when the provider accepted the update, started maintenance, failed, and whether partial changes were applied.

If the provider timed out after accepting the request, the outcome is `UNKNOWN` until a job/resource lookup confirms it. Do not send a new update command immediately just because the broker missed the response.

## 6. Checking Source and Target Package Compatibility

An update can fail because the source version is not on a supported upgrade path. Some providers require stepping through intermediate versions or running pre-upgrade migrations.

Check:

- Whether current and target engine versions fall within the provider's supported upgrade matrix.
- Whether a minor version upgrade is needed before a major version upgrade.
- Whether extensions, plugins, drivers, or stored procedures are compatible.
- Which protocol/client versions consumers use.
- Whether authentication, TLS, ciphers, endpoints, or certificates change.
- Whether data formats or system catalogs change.
- Whether a snapshot/backup is required before updating.
- Whether a package can be downgraded after data formats have been migrated.

Do not assume a higher package version is always backward compatible. A major upgrade can alter data directories, SQL behavior, wire protocols, or extension ABIs. Review provider/engine release notes and compatibility matrices before permitting the update.

## 7. Checking the Provider Condition Blocking the Update

Providers typically return a specific error code or precondition. Classify it instead of merely storing a generic "instance in use" message.

| Error Category | Symptom | Handling |
|---|---|---|
| Active connection | Provider requires zero sessions | Identify clients, schedule drain, or use rolling upgrade if supported |
| Active transaction/lock | Long transaction or DDL lock exists | Find owner, confirm safety, then wait or handle per runbook |
| Maintenance already running | Another operation holds the maintenance lock | Track the active operation; do not launch a second job |
| Unsupported source version | Current version cannot upgrade directly | Upgrade via supported intermediate steps |
| Insufficient capacity | Insufficient disk, memory, quota, or replicas | Increase capacity or safely free resources |
| Backup prerequisite | No valid snapshot/backup exists | Create and verify backup before proceeding |
| Replication lag | Replicas out of sync | Wait for lag to drop below safe threshold or handle per provider |
| Extension incompatibility | Dependent package incompatible | Update extensions in order or hold current package |
| Permission denied | Provider account lacks maintenance permissions | Fix role/service account following least privilege |
| Provider transient failure | 429, 5xx, or timeout | Retry with backoff after checking side effects |

Store raw provider codes in a controlled internal field for diagnostics; return a safe, stable `description` to the OSB platform. Never expose raw stack traces or sensitive account details.

## 8. Checking the OSB Update Request and Capabilities

The OSB API uses `PATCH` service instance to request an update. The broker must inspect `service_id`, `plan_id` if changed, `parameters`, `context`, and `previous_values` per the request contract. Requests may ask for asynchronous processing with `accepts_incomplete=true`.

Before calling the provider:

- Verify the service instance exists and belongs to the right tenant/owner context.
- Verify the service/plan supports the requested update type.
- Check the `plan_updateable` capability when changing plans per the catalog contract.
- Validate `parameters` against the target plan's schema.
- Use `previous_values` as prior state info to validate transitions when sent.
- Verify the instance is not in `provisioning`, `deprovisioning`, `deleting`, or another `update`.
- Verify the maintenance/package target complies with allowed policy.

Do not treat `plan_updateable` as proof that every package upgrade is allowed. That capability relates to OSB plan updates; provider package upgrades may be a separate maintenance workflow published and policy-controlled by the broker.

## 9. Distinguishing Plan Changes from Package Upgrades in OSB

Both activities may share internal update logic, yet they must not be conflated:

| Characteristic | Service Plan Update | Package/Provider Version Upgrade |
|---|---|---|
| Goal | Change quota, tier, features, or SLA | Change engine/runtime/extension version |
| Request source | Platform calls OSB `PATCH` | Operator, maintenance policy, or broker-supported update workflow |
| Primary checks | `plan_updateable`, plan schema, transition rules | Compatibility, backup, maintenance window, active workload |
| Side effects | Config/quota changes; may require resize | May restart, migrate data, or fail over |
| Rollback | Can revert to old plan if provider allows | May not be downgradable after data migration |
| Outcome | Instance runs on the new plan | Instance runs the verified new package version |

If the broker uses OSB `PATCH` to perform package upgrades via `maintenance_info` or defined `parameters`, record the target version and request context explicitly. If package upgrades are separate operator tasks, do not disguise them as plan changes or synthesize an OSB request from unauthorized data.

## 10. Choosing an Upgrade Strategy When the Instance Has Active Workloads

Not every package update requires stopping all consumers. Depending on provider capabilities, you can choose:

| Strategy | How It Works | When Appropriate |
|---|---|---|
| In-place maintenance | Stops/restarts the same instance to update the package | Provider supports single node only or workload tolerates downtime |
| Rolling upgrade | Upgrades one node/replica at a time in a cluster | Replication and topology support traffic shifting |
| Blue-green replacement | Creates new instance/package, syncs data, switches endpoints, retires old | Need minimal risk and traffic cutover is feasible |
| Online patch | Updates components without requiring a full restart | Explicitly supported by provider/engine |
| Deferred maintenance | Marks pending and waits for maintenance window | Workload is busy or customer selects a schedule |

The broker should not pick a strategy based solely on current connection counts. It must know whether the provider supports rolling/online upgrades, whether data can be migrated, and whether consumers can reconnect/retry.

## 11. Safe Consumer Drain Procedure

If the provider requires zero active sessions, follow a drain plan:

1. Identify all bindings/consumers that can access the instance.
2. Announce the maintenance window and expected duration.
3. Verify applications support connection retries, graceful close, and connection pool refresh.
4. Stop accepting new workload at consumers or shift traffic to another instance/replica.
5. Wait for in-flight requests and transactions to finish.
6. Confirm connection count drops below the provider's required threshold.
7. Execute the update within the agreed maintenance window.
8. Verify service endpoints, health, and package version.
9. Allow consumers to reconnect in batches and monitor errors.
10. Restore full traffic after verification succeeds.

Do not blindly kill sessions or terminate transactions without understanding the impact. A transaction may be committing critical data; forced termination can trigger rollbacks, retries, or application failures.

## 12. Maintenance Windows and Multi-Consumer Coordination

If an instance is shared across multiple applications or spaces, one consumer may be ready while another is still busy. The broker needs a maintenance policy with clear owners, timing, and state.

Information to track:

- Maintenance request ID and target package version.
- Requesting actor and tenant scope.
- List of affected consumers/bindings.
- Scheduled maintenance window.
- Drain start time and deadline.
- Provider job status and rollout steps.
- Verification outcome and traffic restoration timestamp.

If a consumer cannot stop within the chosen window, decide whether to defer, switch to a rolling strategy, or obtain owner sign-off for downtime. Never silently proceed with an update that breaks a consumer's SLA.

## 13. Handling Asynchronous Updates

Package upgrades can take significant time due to backups, migrations, restarts, failovers, and data verification. If performed via OSB `PATCH` and the platform sends `accepts_incomplete=true`, the broker can return `202 Accepted` with an operation ID after durably persisting the operation.

Typical flow:

1. Receive `PATCH` and authenticate the request.
2. Create the operation record with request fingerprint and target package version.
3. Validate instance/plan/capabilities and maintenance policy.
4. Persist `ACCEPTED`/`QUEUED` state before returning 202.
5. Worker checks consumer usage and provider preconditions.
6. Call provider update with an idempotency key.
7. Save the provider job ID and poll/handle callbacks.
8. When the provider reports completion, verify package version, health, replication, and data state.
9. Transition the operation to `SUCCEEDED` or `FAILED`.
10. Report status via `last_operation`.

If the broker can only process asynchronously while the request does not accept async, return the appropriate OSB error, typically `422` with error `AsyncRequired`. Do not return 202 before the operation is durably saved.

## 14. Tracking the Update State Machine

An internal state machine helps distinguish precondition blocks from failures during the upgrade itself:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> BLOCKED_IN_USE: consumer/transaction active
    BLOCKED_IN_USE --> VALIDATING: usage drained or window opened
    VALIDATING --> BACKUP
    BACKUP --> UPGRADING
    UPGRADING --> VERIFYING
    VERIFYING --> SUCCEEDED
    UPGRADING --> RECOVERING: provider failure/partial update
    VERIFYING --> RECOVERING: version or health mismatch
    RECOVERING --> FAILED: recovery cannot restore service
    RECOVERING --> VERIFYING: repair/retry succeeded
    VALIDATING --> FAILED: permanent precondition failure
~~~

This state machine is a suggested internal model. OSB `last_operation` only publishes protocol states such as `in progress`, `succeeded`, or `failed`; do not return `BLOCKED_IN_USE` or `UPGRADING` directly if they are not valid OSB values. The `description` can explain that the operation is waiting for a maintenance window or consumer drain.

Do not leave operations `in progress` indefinitely. Establish deadlines, alerts, and a conclusion policy when a provider job can no longer be queried.

## 15. Reading and Classifying Provider Errors

When a provider update fails, record:

- Provider job ID and raw provider state.
- Stable provider error code.
- Failed step: precheck, backup, package install, restart, migration, failover, or verification.
- Source/target package versions.
- Resource health before and after the error.
- Whether the operation produced partial side effects.
- Whether the provider supports retry, resume, rollback, or cancel.

Example internal error mapping:

| Provider Error | Broker Classification | Action |
|---|---|---|
| `ACTIVE_SESSIONS` | `BLOCKED_IN_USE` | Drain or reschedule |
| `TRANSACTION_TIMEOUT` | `RETRYABLE_AFTER_DRAIN` | Identify transaction owner |
| `VERSION_PATH_UNSUPPORTED` | `PERMANENT_PRECONDITION` | Choose intermediate upgrade path |
| `DISK_CAPACITY_LOW` | `CAPACITY_BLOCKED` | Increase capacity or safely free space |
| `BACKUP_FAILED` | `SAFE_TO_RETRY_AFTER_REPAIR` | Do not start package migration |
| `PACKAGE_INSTALL_FAILED` | `PARTIAL_UPDATE_UNKNOWN` | Inspect package/resource state |
| `RESTART_TIMEOUT` | `RECOVERING` | Verify provider process and health |
| `DATA_MIGRATION_FAILED` | `RECOVERY_REQUIRED` | Halt rollout and evaluate backup/restore |
| `RATE_LIMITED` | `TRANSIENT` | Back off and respect `Retry-After` |

Do not collapse every provider error into the same 500 exception. The broker must separate retryable errors, precondition waits, permanent config errors, and errors that may have altered resources.

## 16. If the Package Was Partially Installed

This is a high-risk situation. The provider may have:

- Downloaded the new package without activating it.
- Replaced binaries without restarting the engine.
- Restarted one cluster replica while others remain un-upgraded.
- Run schema/data migrations partway through.
- Failed over primary to a new node whose health checks are still unstable.

In that case, the broker must not record the instance as still wholly on the old version or fully on the new version without verification. Mark internal state as needing recovery/reconciliation, block competing updates, and query the provider per node/step.

If the provider supports resuming the job, continue the same job using the idempotency key. If not, follow the provider's recovery runbook. Do not re-run package installers or migration scripts blindly without knowing how far the previous step committed.

## 17. Rollback and Forward Recovery

Package rollback is not always safe. Some engines do not support downgrading after data directories or catalogs have been migrated. Therefore distinguish:

- **Application/client rollback:** revert consumers to a prior driver or application version.
- **Package rollback:** reinstall the old engine/package; do this only if the provider supports it and data is compatible.
- **Restore from backup:** restore data from a snapshot/PITR; may lose changes made after the backup timestamp.
- **Forward recovery:** fix the error on the current version, resume migration, or complete the rollout.

Before updating, identify the recovery plan and test that backups are restorable. For irreversible migrations, prefer forward recovery per provider guidance rather than attempting a downgrade.

If a provider update already modified data, do not automatically restore an old snapshot, as valid transactions committed between backup and restore could be lost. Restore decisions require clear ownership, RPO/RTO targets, and data-loss assessment.

## 18. Keeping Broker State Consistent with Provider State

The broker should track `desired_package_version` and `observed_package_version` separately:

| Field | Meaning |
|---|---|
| `desired_package_version` | Version requested by the operation |
| `observed_package_version` | Version confirmed running by the provider |
| `operation_id` | OSB update operation |
| `provider_job_id` | Provider job executing the upgrade |
| `update_phase` | Current workflow step |
| `maintenance_window` | Selected maintenance window |
| `last_verified_at` | Timestamp of latest version/health check |
| `recovery_state` | Handling status when a partial failure occurs |

Do not update `observed_package_version` solely because a request was sent. Update it only after the provider confirms and the broker verifies the instance actually runs the target version. If the broker restarts mid-flight, the new worker reads the desired version and provider job ID to continue.

## 19. Reconciliation After Errors or Restarts

Reconciliation compares broker state against the real resource:

1. Read non-terminal operations and `desired_package_version`.
2. Query the provider job using `provider_job_id`.
3. Query the actual instance/package version.
4. Check cluster health, replica status, connection acceptance, and migration state.
5. Compare against the target version and provider maintenance state.
6. If the job is still running, keep polling.
7. If the job failed prior to side effects, allow retry per policy.
8. If the package changed partially, switch to the recovery workflow and block duplicate updates.
9. If the provider finished while the broker failed to commit, complete the operation based on provider evidence.
10. Record audit logs and metrics for the reconciliation outcome.

Do not rely on broker database state as sole proof when the provider reported an error or a process crashed. Provider resource state is the authoritative observation needed to confirm real side effects.

## 20. Precondition Check Example in Spring

Separate instance usage inspection from the OSB controller:

~~~java
public Mono<UpdateDecision> validatePackageUpdate(
        ServiceInstance instance,
        PackageTarget target) {

    return usageClient.inspect(instance.providerResourceId())
            .flatMap(usage -> {
                if (!target.isSupportedFrom(instance.observedPackageVersion())) {
                    return Mono.just(UpdateDecision.rejected(
                            "Unsupported package upgrade path"));
                }

                if (usage.hasBlockingTransactions()) {
                    return Mono.just(UpdateDecision.waitForMaintenance(
                            "Active transactions must finish"));
                }

                if (usage.activeConnections() > target.maxConnectionsDuringUpgrade()) {
                    return Mono.just(UpdateDecision.waitForDrain(
                            "Too many active connections"));
                }

                return providerClient.checkUpgradePreconditions(
                                instance.providerResourceId(), target)
                        .map(PreconditionResult::toDecision);
            });
}
~~~

This is illustrative pseudocode. Connection thresholds and transaction criteria must come from provider capabilities or defined policies rather than hardcoding one threshold across all engines. Precondition checks are point-in-time; usage can change right after the check, so the provider must still perform final validation when starting the update.

## 21. Asynchronous Update Handling Example

The application service can create the operation first and let the worker run it:

~~~java
public Mono<UpdateResult> requestUpdate(UpdateCommand command) {
    return instanceRepository.findForUpdate(command.instanceId())
            .switchIfEmpty(Mono.error(new InstanceNotFoundException()))
            .flatMap(instance -> operationRepository
                    .findActive(instance.id(), OperationType.UPDATE)
                    .switchIfEmpty(Mono.defer(() ->
                            operationRepository.createAccepted(
                                    instance.id(),
                                    command.requestFingerprint(),
                                    command.targetPackageVersion()))))
            .map(operation -> UpdateResult.accepted(operation.id()));
}
~~~

This snippet only illustrates creating/looking up an operation; a real implementation needs a unique constraint or lock so two concurrent requests do not create two updates. The OSB adapter returns 202 only after the operation-writing transaction commits and the request actually accepts async.

Worker execution:

~~~java
public Mono<Void> executePackageUpdate(UpdateOperation operation) {
    return providerClient.startOrResumeUpgrade(
                    operation.providerResourceId(),
                    operation.targetVersion(),
                    operation.idempotencyKey())
            .flatMap(job -> operationRepository.saveProviderJob(
                    operation.id(), job.id()))
            .then(providerPoller.awaitCompletion(operation.id()))
            .then(providerClient.verifyPackageVersion(
                    operation.providerResourceId(),
                    operation.targetVersion()))
            .flatMap(verification -> operationRepository.complete(
                    operation.id(), verification));
}
~~~

In practice, handle timeouts after provider acceptance, retries, leases, callbacks, error classification, and recovery when a provider job already exists. Never keep a database transaction open while polling the provider.

## 22. Returning the Right OSB Status for the Update Result

If the update runs synchronously and completes, the broker returns a successful OSB update response. If accepted asynchronously, return 202 with an operation ID. The platform polls `last_operation`; this endpoint returns HTTP 200 with state `in progress`, `succeeded`, or `failed`.

A provider error caused by the instance being in use can be handled in two ways:

- If the condition can clear on its own and policy allows waiting, keep the async operation `in progress` and describe that it is waiting for consumer drain/maintenance window.
- If the request cannot proceed and no waiting/retry mechanism is acceptable, end the operation as `failed` with a safe description and actionable guidance.

Do not leave an operation `in progress` forever just because active connections exist. Enforce deadlines, cancellation/recovery policies, and alerts. Do not return `succeeded` when the provider only accepted the update or the package has not been verified.

## 23. Things to Avoid When an Update Fails

- Do not retry `PATCH` repeatedly before knowing whether the previous provider job caused side effects.
- Do not delete bindings just to lower the active connection count.
- Do not terminate transactions or sessions without evaluating data impact.
- Do not update the observed package version before provider confirmation.
- Do not mark an operation `failed` if the provider is still executing a job the broker has not queried yet.
- Do not roll back a major engine package if the provider does not support downgrades.
- Do not restore a backup without confirming RPO and acceptable data loss.
- Do not open concurrent maintenance windows for multiple updates on the same instance.
- Do not overlook consumers in shared spaces or credentials used outside known bindings.
- Do not log passwords, tokens, raw provider responses containing secrets, or full connection strings.

## 24. Ordered Troubleshooting Runbook

| Step | Action | Expected Outcome |
|---|---|---|
| 1. Identify | Identify update type, instance, source/target version | Do not confuse plan updates with package upgrades |
| 2. Freeze duplicate | Block competing update operations on the instance | Avoid spawning multiple provider jobs |
| 3. Capture evidence | Save broker/provider operation IDs, error codes, and timeline | Trace the full workflow end-to-end |
| 4. Inspect usage | Check bindings, active connections, transactions, and jobs | Know the exact blocking condition |
| 5. Validate target | Check compatibility, backups, capacity, and upgrade path | Know whether the update can proceed safely |
| 6. Choose window | Drain consumers or pick rolling/online/deferred strategy | Have a plan to minimize impact |
| 7. Resume/repair | Resume job, fix preconditions, or recover per provider | Avoid repeating side effects blindly |
| 8. Verify | Check version, health, replication, and consumer reconnects | Confirm the service truly works |
| 9. Reconcile | Update broker observed state and terminal operation | Broker and provider state align |
| 10. Close incident | Document root cause, downtime, and preventive actions | Capture data to improve processes |

## 25. Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Instance has no active consumers | Update can start when other preconditions pass |
| Idle connections exist, provider allows online upgrade | Adapter does not falsely block based on raw connection count |
| Long transaction blocked by provider | Operation waits or fails per policy; never auto-kills transaction |
| Another maintenance job is running | Does not create a competing update job |
| Unsupported source version | Rejected before provider side effects |
| Missing backup prerequisite | Does not start package migration |
| Provider times out after accepting job | Looks up job/idempotency key before retrying |
| Package partially installed | Transitions to recovery/reconciliation; never reports success |
| Provider finishes while broker restarts | New worker verifies version and completes operation |
| One consumer fails to reconnect | Rollout is not marked complete until resolved |
| Multiple bindings across spaces | All affected consumers are included in the maintenance plan |
| Duplicate update request | Continues the same operation; does not create duplicate jobs |
| Rollback unsupported | Uses forward recovery or approved restore |
| Plan update vs. package upgrade | Each flow enforces its own capabilities and policies |

## 26. Prevention Checklist

- [ ] Separate plan updates, provider package upgrades, and broker deployments.
- [ ] Store source version and desired target version.
- [ ] Maintain compatibility matrices and supported upgrade paths.
- [ ] Verify backup/restore before changes carrying data risk.
- [ ] Monitor bindings, connections, transactions, replication, and background jobs.
- [ ] Establish maintenance windows and consumer notification procedures.
- [ ] Support rolling/online upgrades where the provider permits.
- [ ] Maintain idempotency keys, an operation store, and provider job mappings.
- [ ] Enforce timeouts, retry policies, and partial-update recovery.
- [ ] Verify package version, health, and consumer reconnection before reporting success.
- [ ] Implement reconciliation after restarts or provider timeouts.
- [ ] Maintain audits, metrics, and alerts for blocked or prolonged operations.

## 27. Implementation Sequence for a Service Broker

To handle package updates while an instance is in use, implement in this sequence:

1. Standardize the update model to distinguish plan changes from package maintenance.
2. Persist owner, binding, and consumer context to determine blast radius.
3. Integrate provider usage inspection for connections, transactions, replication, and maintenance state.
4. Validate compatibility, backups, capacity, and maintenance policy before side effects.
5. Design async operations with idempotency, provider job IDs, checkpoints, and deadlines.
6. Support consumer draining or rolling/blue-green strategies where the provider allows.
7. Handle partial updates via recovery workflows; never auto-downgrade when unsupported.
8. Verify observed package version and service health before completion.
9. Synchronize broker state, OSB `last_operation`, and provider state.
10. Test active workloads, timeouts, retries, restarts, partial migrations, and consumer reconnection.

A failed update while an instance is in use should not trigger blind retries or revocation of consumer access. The broker must identify the update type, pinpoint exactly what blocks the provider, protect existing data and connections, and proceed within an appropriate maintenance window or upgrade strategy. When operation state, provider jobs, and observed package versions are tracked separately and reconciled, the broker can recover in a controlled manner without reporting false success or losing track of active resources.

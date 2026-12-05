# Broker Recovery and Post-Incident Resource Reconciliation

## Why Is Service Broker Recovery Complex?

A service broker manages a lifecycle spanning multiple systems: the platform calls the OSB API, the broker persists instances/bindings/operations, workers call providers to create or modify resources, and the broker returns results to the platform. These components do not participate in a single transaction. When the broker database fails, a Pod is lost, a provider goes down, or the network partitions, state between the broker and provider can fall out of sync.

For example, the broker created a database on the provider but did not yet write `provider_resource_id` into its internal database. After restoring the database from an older backup, the broker may not know that database already exists. If a worker reruns provisioning with a new identifier, the system can create a duplicate database. The reverse is equally dangerous: the broker database marks an instance `READY` while the provider lost the resource due to a separate incident.

With `SPRING_CLOUD_SERVICE_BROKER`, recovery must preserve three kinds of truth:

- **Platform intent:** which service instances or bindings the platform requested and what outcome it expects.
- **Broker ledger:** which operations the broker accepted, which steps executed, and which mappings to provider resources were saved.
- **Provider reality:** the actual resources, credentials, policies, and states currently existing in the service-provisioning system.

The OSB API treats the platform as the lifecycle-level source of truth for service instances and bindings. The broker must retain sufficient data to fulfill platform requests and reconcile with providers. The OSB API does not provide a standard endpoint for a broker to list all platform instances; therefore the broker cannot assume it can rebuild all intent merely by calling the platform. Operation ledgers, backups, and stable identifiers are the foundation of recovery.

## Recovery Objectives and Invariants to Protect

Before designing a runbook, define the Recovery Time Objective (RTO) and Recovery Point Objective (RPO):

- **RTO:** the maximum acceptable time for the broker to return to service.
- **RPO:** the maximum amount of data loss measured in time, such as at most 5 minutes of operation metadata.

The broker's RPO must be evaluated alongside provider recoverability. If the broker database can lose 5 minutes of data while provider side effects continue occurring, resources may exist that were created after the backup timestamp and lack mappings in the broker.

Several invariants should be protected in all situations:

1. Never trigger new side effects while the outcome of a prior operation on the same resource remains indeterminate.
2. Any retried operation must reuse the stored operation ID and provider idempotency key.
3. Never delete a provider resource without verifying ownership and linkage to a specific instance/binding.
4. Never mark an instance `READY` merely because the broker process started or the internal database was restored.
5. Never mark an operation `SUCCEEDED` before required results and mappings are durably persisted.
6. Never reissue old credentials if the broker cannot verify they remain valid and secure.
7. Every reconciliation decision must have an audit record, operation reference, and verification result.

These invariants matter more than bringing every endpoint back to HTTP `200` as quickly as possible. During recovery, the broker may pause certain mutations to avoid corrupting resources.

## Recovery Data Architecture

The broker should store operational state in durable storage independent of Pod memory. At minimum, retain these data groups:

| Data | Contents to Retain | Recovery Purpose |
|---|---|---|
| Service instance ledger | `instance_id`, service/plan ID, provider resource ID, state, revision. | Locate provider resources belonging to an instance. |
| Binding ledger | `binding_id`, `instance_id`, consumer reference, provider credential/resource reference, state. | Revoke or recreate bindings for the exact consumer. |
| Operation ledger | operation ID, operation type, request fingerprint, state, step/checkpoint, provider job ID. | Know how far an operation progressed. |
| Idempotency ledger | Stable key, request identity, provider result or resource reference. | Safe retry after timeouts/restarts. |
| Outbox/inbox | Events to send and messages received/processed. | Recover jobs without loss or uncontrolled duplication. |
| Audit log | Actor, timestamp, action, before/after states, cleanup decisions. | Investigate and prove recovery actions. |
| Secret references | Secret store ID, version, rotation metadata. | Restore secret access without storing plaintext secrets in the DB. |

Backups must include the database as well as metadata needed to decrypt or access the secret store. Backing up the DB without encryption keys, secret references, or corresponding provider account configurations may be insufficient to restore service.

Example operation ledger structure:

```text
broker_operation
----------------
operation_id
resource_type
resource_id
operation_type
request_fingerprint
provider_name
provider_account_ref
provider_idempotency_key
provider_job_id
provider_resource_id
state
current_step
completed_steps
attempt_count
next_retry_at
lease_owner
lease_until
fencing_token
created_at
updated_at
completed_at
```

This is an illustrative internal model. Never store plaintext passwords or tokens inside operation records. Identifiers and checkpoints must suffice for a worker to determine the exact same intent after a restart or database restore.

## Distinguishing Sources of State

Do not collapse broker and provider state into a single field. The broker needs to know both what it recorded and what the provider confirms.

| Broker Ledger | Provider Lookup | Interpretation | Remediation |
|---|---|---|---|
| Instance `READY` | Resource exists and matches | Both sides consistent. | Continue serving per policy. |
| Instance `PROVISIONING` | Resource already exists, config matches | Provider finished, but broker has not saved terminal state. | Verify ownership, then persist mapping/state. |
| Instance `READY` | Resource does not exist | Broker may hold stale state after provider failure or out-of-band deletion. | Move to remediation state; block new bindings to missing resource. |
| No mapping | Resource carries broker marker | Likely a side effect after backup or an operation lost its mapping. | Verify marker, tenant, and operation before adopting mapping. |
| Binding `BOUND` | Credential/relation missing | Binding is no longer functional in reality. | Revoke/mark invalid and require rebinding per workflow. |
| Binding `UNBINDING` | Credential already revoked | Provider already completed partial cleanup. | Record completed step and finish remaining cleanup. |
| Overdue `IN_PROGRESS` operation | Provider job still running | Provider is still processing. | Continue polling job; do not start a duplicate operation. |
| Overdue `IN_PROGRESS` operation | Job/resource not found | May not have run or provider no longer holds trace. | Look up via idempotency key/marker; if evidence is insufficient, require intervention. |

Not every provider supports lookups by idempotency key or tag. Provider adapters must declare their lookup capabilities, how ownership is verified, and confidence level of results. If a resource cannot be proven to belong to the broker, never automatically adopt or delete it.

## Overall Post-Incident Recovery Workflow

A runbook can be divided into the following phases:

```mermaid
flowchart TD
    A["Incident detected"] --> B["Activate recovery mode"]
    B --> C["Fence old workers and prevent split brain"]
    C --> D["Restore DB, queue, and secret access"]
    D --> E["Verify ledger/outbox integrity"]
    E --> F["Reconcile operations with provider"]
    F --> G{"Can state be verified?"}
    G -->|"Yes"| H["Persist verified mapping and state"]
    G -->|"No"| I["Keep RECONCILIATION_REQUIRED"]
    H --> J["Run readiness checks and smoke tests"]
    I --> J
    J --> K["Reopen admission by operation type"]
    K --> L["Monitor backlog and drift"]
```

### Phase 1: Containment and Data Protection

1. Identify scope: a Pod, node, database, queue, provider, or entire region.
2. Record start time, potentially impacted operations, and involved provider accounts.
3. If operation outcomes are uncertain, pause admission for affected mutations.
4. Prevent old workers from continuing to write data if failing over to another database instance.
5. Preserve logs, events, backup metadata, and provider request IDs before cleanup.

Never purge queues or operation records to "clean up" the system before understanding state. Those messages and checkpoints may be the only evidence for recovering resources.

### Phase 2: Fencing Workers and Preventing Split Brain

When a broker runs multiple replicas, ensure only one set of workers is allowed to process operations on the same resource after a region switch or database restore.

- Use distributed leases/locks and monotonically increasing fencing tokens.
- Stop workers in the old region before starting workers in the new region.
- Verify queue consumer groups and database write permissions.
- Do not let two clusters accept OSB requests for the same broker identity without an explicitly designed active-active architecture.
- Ensure idempotency keys remain identical after failover.

DNS failover or Deployment scaling does not automatically prevent split brain. If two regions process the same operation concurrently, an older worker can write late results and overwrite newer state. Fencing tokens or database version checks reject writes from workers that lost ownership.

### Phase 3: Restoring the Database and Queue

Restore the database using tested backup/PITR procedures:

1. Select a backup and restore point aligned with RPO.
2. Restore into an isolated database/cluster.
3. Verify schema version, row counts, and key constraints.
4. Verify integrity across operation, instance, binding, idempotency, and outbox links.
5. Verify secret references and encryption keys are accessible.
6. Enable writes only for the properly fenced broker deployment.

Queues must be handled alongside the database. With a transactional outbox, unpublished events can be republished. For messages already published but unacknowledged by workers, queues may redeliver them. Both cases require idempotent workers and terminal-state checks before provider calls.

Do not replay the entire queue immediately if the provider is degraded or lacks quota. Batch replays, cap concurrency, and prioritize operations by risk and backlog age.

## Recovery After Broker Database Data Loss

A database restore may roll back to a timestamp before certain provider side effects occurred. This case demands the most careful reconciliation.

Example:

1. Backup taken at 10:00.
2. Provision `inst-100` starts at 10:02.
3. Provider creates database at 10:03.
4. Broker saves mapping at 10:04.
5. Broker database fails at 10:05.
6. Restored from the 10:00 backup.

After restore, the broker has neither the operation nor the `inst-100` mapping, yet the provider database still exists. Never run a fresh provision with a different operation ID. First search for the resource using deterministic names, tags/markers, or provider idempotency keys recorded outside the database if available.

If the broker lost the idempotency key due to point-in-time rollback, rely on other traces such as provider job IDs, audit logs, immutable event stores, or resource markers. This is why maintaining an operation journal and low-RPO backups—and optionally storing copies of audit/outbox logs in independent storage—is essential.

### Reconciling Unmapped Resources

A provider resource missing a mapping in the broker database may be:

- A valid side effect whose mapping was lost during restore.
- A resource created by a user outside the broker.
- A resource belonging to another broker or another tenant.
- An orphaned resource from an earlier incident.

Handling workflow:

1. List resources under the provider accounts/projects managed by the broker.
2. Filter by broker tags/labels, naming conventions, or ownership markers.
3. Cross-reference `instance_id`, `operation_id`, tenant, and creation timestamp where available.
4. Inspect actual configuration against the expected service plan.
5. With sufficient evidence, recreate the mapping with an audit event citing the recovery source.
6. Without sufficient evidence, move to a review list; do not automatically delete or claim ownership.

Never treat a resource name alone as proof of ownership. Names can collide, be reused, or be created manually by users.

## Recovery After a Provider Outage

When a provider API is unreachable while the broker database remains healthy, the broker must protect in-flight operations and avoid triggering a retry storm.

1. Keep indeterminate operations in internal state `IN_PROGRESS` or `RECONCILIATION_REQUIRED` depending on verifiability.
2. Honor timeouts, retry budgets, backoff, jitter, and `Retry-After` when the provider throttles.
3. Never change the provider idempotency key when retrying the same operation.
4. Cap concurrency/rate so the broker does not flood the provider with the entire backlog upon recovery.
5. Verify provider health before reopening new admission.
6. Process older operations in defined order and priority, avoiding starvation of deprovision/cleanup tasks.

A provider outage does not mean the broker must immediately mark every operation `FAILED`. If the broker already returned `202 Accepted`, the platform will continue polling `last_operation`; the broker should maintain consistent state and transition to a terminal state only upon confirmed outcomes or deadline/policy requirements.

## Recovering Operations and Outbox Events

Each operation should be classified after recovery:

| Group | Indicator | Action |
|---|---|---|
| Not started | `PENDING`, no provider request reference. | Re-enqueue if the request intent is still valid. |
| Provider processing | Has provider job ID and job is still active. | Resume polling provider job; do not create a new job. |
| Provider finished, broker not persisted | Resource/job exists and is verifiable. | Persist provider result and update instance/binding. |
| Provider failed, no side effect | Terminal response confirming no resource was created. | Mark operation failed and store error. |
| Partial side effect | Some steps succeeded, others did not. | Resume workflow or compensate from checkpoint. |
| Indeterminate outcome | Timeout, lost provider history, no marker. | Keep reconciliation required and mandate controlled decision. |
| Terminal operation | Broker record shows succeeded/failed and mapping is persisted. | Do not rerun side effects; treat message redeliveries as duplicates. |

Outbox events may be replayed after a restore. Before acting, workers must read the latest operation record, verify state, and check the fencing token. Older events must never regress state or overwrite newer outcomes.

## Reconciling Service Instances and Bindings

### Service Instances

Instance reconciliation should check:

- `instance_id`, `service_id`, `plan_id`, and tenant/platform references.
- Provider resource ID, account/project, and ownership markers.
- Provider state, desired configuration, and revision.
- Latest operation, in-flight operations, and checkpoints.
- Whether existing bindings depend on the instance.

If the broker shows an instance `READY` while the provider resource is missing, disallow new bindings. Open an incident or remediation state, then determine whether to recreate, restore from provider backups, or notify the platform that the instance is no longer usable.

If the provider resource exists while the broker ledger lacks the instance, adopt it only when proven to belong to a broker operation and platform intent can be established. Otherwise, keep it as an orphan candidate for review.

### Service Bindings

Binding reconciliation must verify specific credentials/roles/grants:

- Does the binding ID exist in the broker ledger?
- Does the provider credential or role exist and remain valid?
- Is the secret reference accessible?
- Does the consumer reference match the saved app/route/volume context?
- Is the binding `BOUND`, `UNBINDING`, `FAILED`, or due for rotation?

Never recover by copying old passwords from logs or generating new credentials and overwriting Secrets without a rotation procedure. If credentials were exposed or the secret store lost keys, run a controlled rotation, update consumers per policy, and revoke old credentials after verification.

## Safe, Repeatable Reconciliation

Reconciliation is not a command to "force everything to match the database." It is a process of comparing desired state, broker ledger, and provider reality, then applying evidence-backed actions.

A reconciliation cycle:

1. Select resources/operations to inspect by state and record age.
2. Read the broker ledger and snapshot revision.
3. Query the provider by verified ID or marker.
4. Compare state and configuration.
5. Classify drift: missing, orphan candidate, partial, stale credential, or operation still running.
6. Prefer non-destructive actions first: update mappings, resume polling, create cleanup tasks, or queue for review.
7. Execute mutations with idempotency keys and fencing.
8. Persist outcomes, actor/reason, and provider evidence.
9. Re-check to confirm state has converged.

Reconciliation must be idempotent: rerunning the same pass must not create extra resources, credentials, or unintended delete requests. Every action needs revision/ownership preconditions to avoid acting on stale snapshots.

### Drift Classification

| Drift | Example | Initial Safe Action |
|---|---|---|
| Missing provider resource | Broker `READY`, provider cannot find resource. | Block new bindings, verify provider account, and inspect backups. |
| Unmapped provider resource | Provider has resource with broker marker, DB lacks mapping. | Verify ownership/operation before adopting. |
| Partial provisioning | Database exists, but role/network policy is missing. | Resume missing steps or compensate. |
| Stale binding | Ledger `BOUND`, credentials already revoked. | Flag for rebind/rotation and notify via operational channels. |
| Pending deletion | Broker `DEPROVISIONING`, provider still holds resource. | Continue cleanup by verified resource ID. |
| Unknown ownership | Matching resource name, mismatched marker. | Do not auto-adopt or delete; route to review. |

## Recovery Workflow for Spring Cloud Service Broker

Inside a Spring application, the following components can be organized:

- `RecoveryModeService`: toggles admission-restriction modes and defines allowed operation types.
- `OperationRepository`: queries non-terminal or overdue operations.
- `OutboxRepository`: replays incomplete events after checking operation state.
- `ProviderAdapter`: looks up resources/jobs and checks ownership per provider.
- `InstanceReconciliationService`: compares broker instances against provider resources.
- `BindingReconciliationService`: checks credentials, roles, grants, and Secret references.
- `RecoveryCoordinator`: orchestrates batching, concurrency, checkpoints, and auditing.
- `FencingService`: issues tokens/leases so only valid workers persist outcomes.

Pseudocode example:

```java
public Mono<ReconciliationResult> reconcile(OperationSnapshot snapshot) {
    return fencingService.verifyCurrentOwner(
                    snapshot.resourceId(), snapshot.fencingToken())
            .then(operationRepository.reload(snapshot.operationId()))
            .flatMap(current -> {
                if (current.isTerminal()) {
                    return Mono.just(ReconciliationResult.alreadyCompleted());
                }

                return providerAdapter.inspect(current)
                        .flatMap(evidence -> recoveryPolicy.classify(current, evidence))
                        .flatMap(decision -> recoveryCoordinator.apply(
                                current, decision));
            });
}
```

This is domain-level pseudocode, not a fixed Spring Cloud Open Service Broker API. `OperationSnapshot`, `ReconciliationResult`, `ProviderEvidence`, and policies are internal types. Real implementations must handle timeouts, provider errors, stale revisions, transactions, lease renewals, and auditing. Never hold a database transaction open while calling a provider.

### Recovery Modes

A practical operational pattern defines explicit modes:

| Mode | Behavior |
|---|---|
| `NORMAL` | Accepts and processes operations under normal quotas. |
| `READ_ONLY_RECOVERY` | Allows catalog/status and queries; pauses unsafe mutations. |
| `RECONCILING` | Only recovery workers run under bounded batch sizes and concurrency. |
| `LIMITED_ADMISSION` | Selectively accepts new operations once core data is stabilized. |
| `NORMAL_AFTER_RECOVERY` | Reopens all capabilities after smoke tests and operational sign-off. |

Modes should be stored in durable orchestration configuration or a control plane, not only in a single Pod's memory. If each replica holds an independent recovery mode, one Pod might accept provisions while another rejects mutations.

## Example Runbook: Recovering After a Broker Database Rollback Restore

Suppose the broker database was restored to a backup from 15 minutes ago, while the provider kept running and may have created or deleted resources during the lost window.

### Step 1: Isolate Mutations

- Enable `READ_ONLY_RECOVERY` or restrict mutation endpoints.
- Stop old workers and confirm their fencing tokens are invalidated.
- Keep platform polling endpoints up if the broker has sufficient data to return status; otherwise return transient contract errors and hold the incident open.

### Step 2: Restore and Verify the Ledger

- Restore the DB from backup/PITR.
- Verify instance/binding/operation/outbox counts and constraints.
- Verify secret store, encryption keys, and provider credentials.
- Determine the exact time window of potential data loss.

### Step 3: Collect Provider Evidence

- List resources carrying broker tags/markers in the relevant accounts/projects.
- Look up operations/jobs by idempotency key where supported by the provider.
- Cross-check resource IDs, tenants, plans, and creation timestamps.
- Never delete a resource merely because it lacks a mapping in the restored DB.

### Step 4: Classify and Recover

- Recreate mappings for verified resources.
- Resume in-flight operations using the same keys.
- Create cleanup tasks for verified partial resources.
- Route resources with unclear ownership to review.
- Do not mark instances `READY` until they pass provider health/readiness checks.

### Step 5: Reopen in a Controlled Manner

- Run catalog smoke tests and instance/operation queries.
- Run test provision/bind in a test tenant if permitted.
- Monitor queue age, provider 429/5xx rates, DB pools, and reconciliation backlogs.
- Transition from `RECONCILING` to `LIMITED_ADMISSION`, then `NORMAL` once criteria are met.
- Archive the post-incident record and manually handled operations/resources.

## Protecting Backups, Restores, and Secrets

Broker backups can contain sensitive data or metadata sufficient to act against providers. Be sure to:

- Encrypt backups and restrict restore permissions.
- Store backups in a different failure domain from the primary database.
- Test decryption and key access during recovery drills.
- Back up operation ledgers, outboxes, idempotency keys, and audits per chosen RPO.
- Manage secrets in a secret manager; keep only references/versions in the database.
- Rotate credentials if keys or the secret store are suspected compromised.
- Audit restore actions, resource remappings, and manual cleanups.
- Enforce retention and backup deletion procedures per data policy.

Never export the entire database or backups onto personal laptops for investigation. Use a controlled, encrypted recovery environment with restricted access.

## Disaster Recovery Testing

A recovery plan is trustworthy only after rehearsals. Test at least:

| Scenario | Outcome to Verify |
|---|---|
| Broker Pod crashes between provider call and persist | Operation is recovered via key/marker; no duplicate resource is created. |
| Database failover | API/workers reconnect cleanly with no split brain. |
| Restore from older backup/PITR | Provider resources created after the backup are detected and safely remapped. |
| Queue redelivery | Terminal operations do not re-invoke the provider. |
| Prolonged provider outage | Retries are bounded, queues do not grow unboundedly, and operations are not misclassified. |
| Secret store outage | Broker never issues fake credentials or unverified stale secrets. |
| Lost binding credentials | Binding is detected as stale and undergoes controlled rotation/rebind. |
| Two workers claim the same operation | Leases/fencing prevent the old worker from overwriting state. |
| Region failover | Only one region holds mutation authority for the same broker identity. |
| Partial cleanup | Reconciliation resumes from checkpoint without deleting unowned resources. |

Measure actual recovery time against RTO and potential operation loss against RPO. A recovery drill that tests only database restoration without verifying provider resources and secret access is incomplete.

## Observability During and After Recovery

Track recovery-specific metrics:

- Counts of `IN_PROGRESS`, `RECONCILIATION_REQUIRED`, and `CLEANUP_REQUIRED` operations.
- Age of the oldest non-terminal operation.
- Number of unmapped provider resources.
- Instance/binding drift counts by category.
- Operations adopted, retried, compensated, or handled manually.
- Queue depth, oldest message age, retries, and dead-letter counts.
- Provider lookup latency, 429/5xx counts, and quota usage.
- DB restore timestamp, replication lag, and connection pool waits.
- Secret lookup/rotation failures.
- Time spent in each recovery mode and time to reach RTO.

Structured logs should carry `operation_id`, `instance_id`, `binding_id`, provider resource ID, tenant reference, fencing token, and reconciliation decision. Never use these dynamic IDs as high-cardinality metric labels; use controlled logs/traces instead. Never log secrets or raw credentials.

## Recovery and Reconciliation Checklist

1. Defined RTO/RPO for the API, database, queue, and operation processing.
2. Backups include instances, bindings, operations, idempotency records, outboxes, and required audit metadata.
3. Secret references and encryption keys are independently recoverable.
4. A shared recovery mode exists across replicas.
5. Old workers are fenced before new workers accept mutations.
6. Provider adapters can look up resources/jobs and verify ownership.
7. Operation retries reuse operation IDs and stable idempotency keys.
8. Outbox/queue replays check terminal operation status and fencing tokens.
9. Unmapped resources are never auto-adopted or auto-deleted without verification.
10. `READY` instances are backed by provider evidence.
11. Binding credentials are verified; lost or suspected-exposed secrets are rotated.
12. Partial side effects are resolved via checkpoints, compensation, and reconciliation.
13. Admission reopens only after smoke tests and readiness criteria pass.
14. Recovery drills measure RTO/RPO and produce post-incident records.

## Conclusion

Service broker recovery is the process of returning the broker ledger, operations, bindings, and provider resources to a provably consistent state. After a crash or database restore, never assume the state inside a backup fully reflects side effects that already occurred at providers. Fence old workers, restore operations/outboxes, query providers by ID or marker, verify ownership, and only then persist mappings, retry, or clean up. With Spring Cloud Service Broker, a durable operation ledger, stable idempotency keys, recovery modes, and audited reconciliation bring the broker back into service safely without creating duplicate resources or mistakenly deleting another tenant's resources.

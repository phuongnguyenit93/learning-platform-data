# Data Retention, Backup, and Deletion Policies by Service Requirements

When the platform requests deprovisioning a service instance, the service broker must handle both the infrastructure resources and the data contained within them. Deleting a database, cache, or object storage is not as simple as calling a provider's delete API and marking the instance complete. The broker needs to know which data must be deleted, which data is retained under contract, whether a backup is required before deletion, how long backups persist, and how to prove deletion requests were fulfilled.

In the **SPRING_CLOUD_SERVICE_BROKER** module, data retention and deletion policies are part of the service lifecycle under the Open Service Broker API (OSB API). Policies must be defined by service, plan, tenant, and applicable obligations; enforced consistently during deprovisioning; and auditable, traceable, and recoverable when providers process asynchronously.

This lesson covers how to design retention, backup, and deletion policies; structure the reclamation workflow; handle backups, replicas, secrets, and metadata; and apply implementation principles in Spring Cloud Open Service Broker.

## 1. Deprovision as the end of the resource lifecycle

In the OSB API, the platform asks the broker to reclaim a service instance via the deprovision operation. For API v2, the endpoint has the form:

~~~http
DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}&accepts_incomplete=true
~~~

The platform sends the instance identifier along with service and plan information per the contract. The broker looks up the instance state, checks reclamation preconditions, and orchestrates deleting resources at the provider.

A deprovision workflow may include:

1. Confirming the instance exists and belongs to the corresponding service and plan.
2. Checking the current state and any running operations.
3. Confirming bindings have been handled according to platform and broker workflows.
4. Evaluating backup, retention, legal hold, and deletion policies.
5. Revoking credentials, access permissions, and auxiliary resources.
6. Deleting or scheduling deletion of the primary resource at the provider.
7. Handling snapshots, replicas, backups, and derived data per policy.
8. Confirming outcomes, recording operational evidence, and updating instance state.

Deprovision does not mean merely deleting a record in the broker's database. The broker must orchestrate the actual resources and track results until reaching the state committed in the service contract.

### Distinguishing unbind and deprovision

Unbind revokes a specific binding, typically including a user, credentials, roles, or access permissions granted to an application. Deprovision reclaims the service instance and resources managed by that instance.

These operations are related but differ in scope:

| Operation | Scope | Example |
|---|---|---|
| Unbind | One consumer/binding | Revoke the application user and its credentials |
| Deprovision | Entire service instance | Delete the database and associated resources |
| Retention | Data kept per duration/policy | Keep encrypted snapshots for 7 days if permitted by contract |
| Purge | Delete data from managed storage locations | Delete expired snapshots, replicas, and temporary copies on schedule |

The platform usually executes unbind before deprovision. The broker still needs to check binding state in its data store to avoid deleting an instance while unrevoked access permissions remain. Exact behavior and error codes must adhere to the OSB API version and the integrated platform.

## 2. Designing data policies by service and plan

You should not apply the same retention policy to every service. Transactional databases, ephemeral caches, object storage, and message brokers have different data characteristics.

A policy must clearly answer:

- Which data belongs to the service instance?
- Upon deprovision, is data deleted immediately, retained for a period, or backed up first?
- Are backups created automatically or only when requested by the user?
- Which key encrypts backups and who has restore permissions?
- How long is the backup retention period and when does purging happen?
- Are there exceptions for legal holds, incident investigations, or retention obligations?
- After deletion, does data still exist in any replicas, logs, caches, exports, or backups?
- Can users request early deletion or download a copy before reclamation?

An internal policy could be described as follows:

~~~yaml
retention:
  policy-id: postgres-standard-v2
  on-deprovision:
    backup-before-delete: true
    backup-required: false
    backup-retention-days: 7
    delete-primary-resource: true
    delete-replicas: true
    purge-temporary-exports: true
    revoke-bindings: true
    legal-hold-supported: true
  backup:
    encryption-required: true
    customer-managed-key: optional
    restore-after-deprovision: restricted
~~~

This is an illustrative configuration for a broker application, not a standard OSB API schema. Field names, durations, and behaviors must be tailored to the service contract, organizational policies, providers, and applicable legal obligations.

### Policies must be transparent to users

If a plan retains backups for 7 days after reclamation, this information must be published in service documentation or an appropriate admin interface. Users need to know:

- Whether backups are created.
- How long backups are kept.
- Whether storage costs apply.
- Who is allowed to request a restore.
- When data is permanently purged based on provider capabilities.
- Which data may be retained for legal or operational obligations.

Never silently retain copies of data indefinitely after deprovision. If retention exists, it must have a clear purpose, duration, access controls, and purge mechanism.

## 3. Classifying data before deletion

A service instance often holds multiple types of data across different systems. To delete accurately, the broker needs a data inventory and must identify the responsible source.

| Data group | Examples | Handling to consider |
|---|---|---|
| Primary data | Database rows, objects, messages | Delete or retain per published policy |
| Auxiliary resources | Volumes, replicas, shards, queues | Delete with the instance or via separate workflow |
| Bindings and secrets | Usernames, passwords, tokens, certificates | Revoke permissions and delete secrets per policy |
| Backups and snapshots | Database dumps, volume snapshots | Retain per retention or purge |
| Temporary data | Exports, staging files, temporary volumes | Delete once operation finishes or TTL expires |
| Broker metadata | Instance ID, plan, provider resource ID, operation | Retain minimally for auditing and reconciliation |
| Logs and audits | Events, access logs, operation history | Apply separate retention, avoid storing sensitive payloads |
| Derived data | Caches, search indexes, analytics copies | Identify owner and issue appropriate deletion requests |

Not all data in this table is stored directly by the broker. The broker must know which system owns each data type and which adapter is responsible for issuing deletions.

### Separating business data from operational metadata

After deleting a database, the broker may still need to keep a tombstone or minimal record to:

- Recognize retried deprovision requests.
- Avoid recreating resources when processing stale retries.
- Reconcile with the provider when deletion outcomes are unclear.
- Prove the operation completed.
- Support auditing within allowed retention periods.

A tombstone must not contain business data or credentials. Store only identifiers, states, fingerprints, timestamps, and references required under metadata retention policy.

## 4. Backing up before deprovision

Backing up before deletion can enable recovery if a user accidentally deprovisions or needs to migrate data. However, not every service should automatically create a backup before deprovisioning.

Cases where a backup is useful:

- The database stores critical data and the plan specifies a recovery window.
- The user opted into an export request before reclamation.
- A provider migration workflow requires a consistent snapshot.
- The service contract mandates retaining a copy for a specified period.

Cases where automatic backups should not be created:

- Caches or ephemeral data that can be regenerated.
- The user requested immediate data deletion with no retention obligation.
- Backing up would copy sensitive data beyond authorized boundaries.
- The provider does not support consistent snapshots or cannot adequately protect the copy.

Policies should distinguish **backup-before-delete** from **backup-required**. A policy might allow creating a backup if chosen by the user without making it mandatory. If backup is mandatory, deprovisioning must proceed only after the backup completes and is verified, unless an approved exception process exists.

### Backups must be consistent

For databases, a volume-level snapshot does not necessarily produce an application-consistent backup. Checkpoints, flushes, transaction logs, or database/provider-supported snapshot mechanisms may be needed.

For object storage, specify the set of objects, versions, multipart uploads, and metadata to back up.

For message brokers, consider queues, topics, offsets, consumer state, and message retention. Backing up broker configuration does not mean all messages have been backed up.

Backup records should store:

| Attribute | Purpose |
|---|---|
| backupId | Backup identifier |
| instanceId | Source service instance |
| providerBackupId | Snapshot/backup ID at the provider |
| createdAt | Creation timestamp |
| expiresAt | Expiration timestamp |
| encryptionKeyRef | Reference to encryption key |
| checksum/verification | Integrity verification result |
| state | CREATING, AVAILABLE, FAILED, EXPIRED, or internal state |
| retentionPolicyId | Policy governing retention duration |

Do not store encryption keys or secrets directly in the backup record. Store only a reference to the key management system.

## 5. Retention, legal holds, and deletion rights

Retention is the period data is kept for a defined purpose. A legal hold is a temporary state preventing deletion of specific data due to legal obligations or evidence preservation requirements.

These two concepts should be modeled separately:

- **Retention period**: standard retention duration, e.g., backups expire after 7 days.
- **Legal hold**: an exception with scope, reason, approver, and start/end timestamps.
- **Deletion request**: deletion request from the data subject or authorized party under contract.
- **Purge schedule**: schedule for deleting expired data.
- **Retention exception**: justified, controlled exception with a review date.

A legal hold record might include:

~~~json
{
  "hold_id": "hold-2026-0042",
  "resource_id": "provider-resource-123",
  "scope": ["primary-data", "backup"],
  "reason_code": "legal-preservation",
  "approved_by": "compliance-role",
  "created_at": "2026-11-27T09:00:00Z",
  "review_at": "2027-01-27T09:00:00Z",
  "state": "ACTIVE"
}
~~~

This example illustrates metadata only. Do not put investigation details, personal data, or sensitive information into the reason field when a reason code suffices.

Legal holds must have a specific scope. A hold on backups does not necessarily need to block revoking network endpoints or revoking credentials. Conversely, copies covered by a hold must not be deleted merely because the service instance was deprovisioned.

When receiving a deletion request, the broker must check mandatory retention obligations and contractual policies. If data must be retained, limit scope and duration, record the reason, notify per procedure, and review periodically. Never use legal holds as a way to keep data indefinitely without an accountable owner.

## 6. Soft delete and hard delete

Soft delete typically marks a resource or record as deprovisioned while retaining certain data for an allowed period. Hard delete (purge) removes data from managed storage according to system capabilities.

The two phases can be separated:

1. **Deprovision**: stop serving the service instance, revoke access, and delete or disable the primary resource.
2. **Purge**: delete expired backups, snapshots, replicas, exports, and metadata according to the retention schedule.

Do not treat soft delete as fulfilling a deletion request if users were promised data would be permanently deleted immediately. Conversely, if policy defines a recovery window, clearly explain that data remains retained during that window and who has permission to restore.

Some providers do not physically erase immediately upon receiving a delete API call. They may mark the resource as deleting, wait for a background job, or retain snapshots under their own policy. The broker must distinguish between request acceptance and confirmed data purge.

### Cryptographic erasure

If data is encrypted with a key dedicated to each instance or data group, destroying the key can render remaining storage data undecryptable. This is a supporting technique for data erasure, though it is meaningful only when:

- Every copy requiring erasure is encrypted with keys within controlled scope.
- No plaintext copies or secondary keys exist that could recover the data.
- Keys are not backed up or replicated outside policy.
- The key management system confirms key destruction.
- The workflow produces evidence and an audit trail.

Cryptographic erasure does not replace deleting resources, metadata, plaintext copies, and provider-managed copies outside that key's scope.

## 7. Building the deprovision workflow with a state machine

Data deletion often involves multiple steps and can run asynchronously. The broker should persist per-step progress instead of using a single `deleted` flag.

An internal state machine could look like:

~~~mermaid
stateDiagram-v2
    [*] --> DEPROVISION_REQUESTED
    DEPROVISION_REQUESTED --> VALIDATING
    VALIDATING --> BLOCKED: binding/hold/policy conflict
    VALIDATING --> BACKUP_PENDING: backup required
    VALIDATING --> DELETE_PENDING: no backup required
    BACKUP_PENDING --> DELETE_PENDING: backup verified
    BACKUP_PENDING --> FAILED: backup failed
    DELETE_PENDING --> PROVIDER_DELETING
    PROVIDER_DELETING --> RESOURCE_DELETED: provider confirms
    PROVIDER_DELETING --> UNKNOWN: timeout/uncertain result
    UNKNOWN --> PROVIDER_DELETING: reconciliation
    RESOURCE_DELETED --> RETENTION_PENDING
    RETENTION_PENDING --> PURGE_PENDING: retention expired
    PURGE_PENDING --> COMPLETED: all required purge confirmed
    BLOCKED --> VALIDATING: condition resolved
~~~

These states are an internal model, not mandatory OSB API enums. The broker maps them to synchronous or asynchronous responses and last operation states per the contract.

### Execution steps

**Step 1: Lock the instance and create the operation**

Create a stable deprovision operation, recording the instance ID, request fingerprint, policy version, and start time. Block new updates or binds while the instance is deprovisioning.

**Step 2: Check bindings and access permissions**

Identify remaining bindings, revoke credentials, or require the platform to complete unbinds per contract. Revoke permissions directly at the provider if policy requires.

**Step 3: Evaluate retention and backups**

Read the policy applicable to the instance, check legal holds, and decide whether a backup is needed. If backup is mandatory, wait for the provider to confirm the backup is ready and verify integrity.

**Step 4: Delete the primary resource**

Call the provider adapter to delete the resource. If the provider returns an operation ID, store it and track progress. On timeout, do not assume the operation failed; transition to an unknown state and reconcile.

**Step 5: Handle auxiliary data**

Delete replicas, volumes, temporary exports, credentials, secrets, caches, and auxiliary resources following the dependency graph. Do not delete backups still within their retention period or under legal hold.

**Step 6: Record results and schedule purge**

Once the primary resource is confirmed deleted, save the tombstone, operation outcome, and purge schedule. Purging remaining backups and data can run in a separate worker.

**Step 7: Complete and record audit**

When contractual deprovision conditions are met, return the outcome to the platform. Retain required evidence for the audit period without keeping business data requested to be deleted.

## 8. Asynchronous processing in deprovision

Providers may need time to delete large databases, release volumes, or remove snapshots. If the OSB client allows asynchronous operations, the broker can accept the request, return an operation ID, and let the platform poll last operation.

An operation record may include:

| Attribute | Purpose |
|---|---|
| operationId | Deprovision operation identifier |
| instanceId | Instance being deprovisioned |
| policyVersion | Applied retention/deletion policy version |
| currentStep | Currently executing step |
| providerOperationId | Delete task ID at the provider |
| backupId | Backup created if required by policy |
| legalHoldState | Hold state at processing time |
| state | Overall state |
| startedAt, updatedAt | Update timestamps |
| failureCode | Sanitized error code |

Asynchronous flow:

1. Persist the instance in `DEPROVISIONING` state and create the operation.
2. Write an outbox event in the same transaction.
3. Return the async response per contract if accepted by the request.
4. Worker executes each step according to policy.
5. Worker saves a checkpoint after each side effect.
6. Last operation returns in-progress, succeeded, or failed state.
7. Reconciliation takes over stuck operations or indeterminate provider results.

If the client does not accept async while the provider cannot complete synchronously, the broker must return an error per the applicable OSB API rules. Do not return success merely because the delete command was pushed to a queue.

## 9. Idempotency and recovery when deletion is interrupted

The platform may resend DELETE due to timeouts or lost responses. Deprovision must be idempotent: the same instance and same reclamation request must not trigger dangerous multiple side effects.

Rules to apply:

- Same instance already `DEPROVISIONING`: return the existing operation.
- Instance already deprovisioned: handle duplicates per OSB API idempotent semantics and broker state.
- Instance missing while provider resource still exists: run reconciliation via external reference if ownership evidence is sufficient.
- Same instance ID but request incompatible with the current record: do not delete a different resource.
- Provider timeout after delete command: query resource or operation state before resending.
- Backup created but resource delete failed: retain backup per policy and continue processing or clean up once final outcome is determined.

Do not use deletion of the internal instance record as the sole indicator that the resource is gone. Keep a tombstone long enough to recognize retries and avoid recreating resources from stale requests.

### Transactional outbox and dependency graph

If deletion requires multiple steps, the broker can persist tasks according to dependencies:

~~~mermaid
flowchart TD
    Start["Deprovision operation"] --> Revoke["Revoke bindings/credentials"]
    Revoke --> Backup{"Backup required?"}
    Backup -->|Yes| Snapshot["Create and verify backup"]
    Backup -->|No| Delete["Delete primary resource"]
    Snapshot --> Delete
    Delete --> Replica["Delete replicas and auxiliary volumes"]
    Replica --> Secret["Delete secrets and temporary exports"]
    Secret --> Retention["Schedule backup purge per policy"]
    Retention --> Audit["Record audit and complete operation"]
~~~

Each step needs its own state, retry policy, and idempotency key. A completed step should not re-execute in a way that creates extra backups or deletes another instance's resources.

## 10. Protecting backups, secrets, and retained data

Data retained after deprovision still requires the same protection as active data.

- Encrypt backups in transit and at rest.
- Restrict restore permissions by tenant, service role, and approval workflow.
- Use dedicated keys or proper key scoping to prevent cross-tenant access.
- Audit backup creation, reading, restoration, export, and purge operations.
- Never store passwords or secrets in backup metadata, logs, or operation errors.
- Set TTLs and lifecycle rules on object storage holding backups.
- Review access permissions of provider support accounts and service accounts.
- Delete old credentials and revoke tokens once bindings or instances are deprovisioned.
- Ensure backups are periodically test-restored if committed in the service offering.

If a user requests data deletion, the broker must check both backups and copies. Deleting the primary copy while leaving unmanaged exports or indefinite snapshots fails to meet the published policy.

## 11. Modeling DeprovisionPolicy in Java

An internal model can represent retention choices:

~~~java
public record DeprovisionPolicy(
    boolean createBackupBeforeDelete,
    boolean backupRequired,
    Duration backupRetention,
    boolean deleteReplicas,
    boolean revokeBindings,
    boolean purgeTemporaryExports,
    boolean legalHoldSupported
) {
    public DeprovisionPolicy {
        if (backupRequired && !createBackupBeforeDelete) {
            throw new IllegalArgumentException(
                "Required backup must be enabled");
        }

        if (backupRetention != null
                && backupRetention.isNegative()) {
            throw new IllegalArgumentException(
                "Backup retention cannot be negative");
        }
    }
}
~~~

This model illustrates policy configuration, not a built-in type in Spring Cloud Open Service Broker. In a real system, validate policy modification permissions, time units, defaults, when retention starts, and how older policy versions are handled.

A coordinating service may be structured as:

~~~java
@Service
public class DeprovisionCoordinator {

    private final InstanceRepository instances;
    private final DeprovisionPolicyRepository policies;
    private final BackupService backups;
    private final ProviderAdapter provider;
    private final OperationRepository operations;
    private final LegalHoldService legalHolds;

    public DeprovisionCoordinator(
            InstanceRepository instances,
            DeprovisionPolicyRepository policies,
            BackupService backups,
            ProviderAdapter provider,
            OperationRepository operations,
            LegalHoldService legalHolds) {
        this.instances = instances;
        this.policies = policies;
        this.backups = backups;
        this.provider = provider;
        this.operations = operations;
        this.legalHolds = legalHolds;
    }

    public Mono<DeprovisionResult> deprovision(
            String instanceId,
            boolean asyncAccepted) {

        return instances.findForUpdate(instanceId)
            .switchIfEmpty(Mono.error(
                new ServiceInstanceNotFoundException(instanceId)))
            .flatMap(instance ->
                policies.findFor(instance)
                    .flatMap(policy ->
                        legalHolds.check(instance)
                            .flatMap(hold ->
                                validateBindingsAndPolicy(instance, hold)
                                    .then(startOperation(
                                        instance, policy, asyncAccepted))
                            )
                    )
            );
    }

    private Mono<Void> validateBindingsAndPolicy(
            ServiceInstance instance,
            LegalHold hold) {
        if (hold.blocksResourceDeletion()) {
            return Mono.error(
                new DeprovisionBlockedByLegalHoldException());
        }
        return bindingService.ensureBindingsRevoked(instance);
    }

    private Mono<DeprovisionResult> startOperation(
            ServiceInstance instance,
            DeprovisionPolicy policy,
            boolean asyncAccepted) {
        // Reserve instance, persist operation/outbox,
        // then execute or enqueue the workflow.
        return operations.startDeprovision(
            instance, policy, asyncAccepted);
    }
}
~~~

This is a skeleton illustrating responsibility boundaries; repositories, services, and exceptions are application abstractions. The legal hold check in the example merely illustrates a policy that can block resource deletion. In practice, a hold may apply only to specific data or backups; the broker must evaluate hold scope before deciding which steps are allowed to proceed.

Do not keep database transactions open while creating backups or calling providers. Reserve the instance and write the operation/outbox in a short transaction, then let workers execute long-running steps.

## 12. Testing retention and deletion policies

Testing must prove that data is retained or deleted according to policy, and that deprovision operations can retry and recover.

| Case | Expected outcome |
|---|---|
| Plan does not require backup | No extra backup created outside policy |
| Optional backup enabled | Backup created per selection and policy |
| Mandatory backup fails | Primary resource is not deleted if policy requires backup first |
| Backup succeeds | Persists backup ID, expiration, and verification state |
| Legal hold blocks resource | Deletion steps within hold scope are not executed |
| Legal hold applies only to backup | Resources outside hold scope are processed per policy |
| Unbind incomplete | Instance is not deprovisioned in a way leaving active credentials |
| Provider delete times out | Retains indeterminate state and reconciles |
| Retry same deprovision | Returns existing operation or completed result |
| Backup retention expires | Creates purge task and confirms result |
| Leftover replica or export | Reconciliation detects and handles it |
| Broker restarts mid-workflow | Worker resumes from durable checkpoint |
| Tenant A requests restore | Cannot access tenant B's backup |
| Purge completes | Retains only audit metadata permitted under retention |

Besides unit tests for the policy evaluator, integration tests are needed with a provider sandbox or test doubles simulating backups, deletions, timeouts, and eventual consistency. Verify provider call counts, operation states, backup expirations, access permissions, and audit events.

Periodic restore tests confirm backups are actually usable. A backup marked `AVAILABLE` that cannot be restored fails to meet recovery objectives.

## 13. Common mistakes

**Deleting broker records before deleting provider resources.** If the provider rejects or times out, the broker loses the details needed to continue reclamation. Keep state and tombstones until the outcome is determined.

**Automatically creating backups for every service.** Caches, ephemeral data, or immediate deletion requests may be incompatible with creating copies. Rely on the service/plan policy and published terms.

**Retaining backups indefinitely.** Backups need clear retention periods, access controls, costs, and purge schedules.

**Assuming deleting the primary resource deletes all data.** Replicas, snapshots, exports, logs, caches, and secrets may still exist. Maintain an inventory and dependency graph.

**Treating timeouts as deletion failures.** The provider may have deleted the resource while the response was lost. Reconcile before resending commands or completing the operation.

**Using legal holds to block every operation.** Holds have scope. Revoking credentials or network access may still be required even when a backup must be kept.

**Deleting secrets without revoking permissions at the provider.** Deleting a secret in the broker's store does not automatically invalidate credentials provisioned at the provider. Permissions must be revoked or disabled at the source.

**Reporting completion before data is processed as committed.** Distinguish accepting deprovision, deleting the primary resource, and purging backups per retention. OSB responses and service documentation must accurately reflect completion scope.

## 14. Implementation principles in Spring Cloud Service Broker

In a Spring Cloud Open Service Broker application, the deprovision handler should route requests to a coordinator managing policies and state machines. Policies are determined by service/plan and the version applied to the instance; avoid reading new configuration and retroactively applying it to older instances if doing so alters existing retention commitments.

Durably persist operations, policy versions, backup references, legal hold state, and checkpoints. Separate provider adapters for backup, delete, credential revocation, and purge. Use outbox/workers for long-running steps, idempotency for retries, and reconciliation when providers return indeterminate results. Keep minimal tombstones and audit metadata within permitted retention periods to recognize duplicate requests and prove processing status.

The catalog describes service capabilities, while data retention and deletion policies should be documented in plan descriptions and appropriate service agreements. During deprovisioning, the broker must enforce the published policy accurately: revoke access, handle primary resources, manage backups, and purge auxiliary data on schedule. A clear workflow lets the platform know when an instance has been deprovisioned and helps users understand how their data is retained, restored, or deleted.

# Destroy key permission

**Destroy key permission** is the permission allowing a principal to initiate or execute the key material destruction workflow. This is a very high-impact permission because once key material is irreversibly destroyed, data encrypted with that key may no longer be decryptable and the system may lose the ability to verify or process historical data.

In a key management system, destroy permissions must be controlled separately from key usage permissions, disable, revoke, retire, schedule deletion, and cancel deletion permissions. Someone with application administration permissions or key usage permissions does not implicitly hold permission to destroy keys. The destruction decision must be based on the requester's identity, specific key scope, dependencies, retention, legal holds, provider state, independent approvals, and audit evidence.

This lesson explains how to design authorization for key destruction operations in KMS/HSM and self-managed systems: role separation, least privilege, maker-checker, quorum, context-based policies, dependency checks, delayed deletion workflows, race-condition prevention, and negative authorization testing.

## 1. Objectives and scope

After this lesson, the reader should be able to:

- Explain why destroying a key is a special permission with a large blast radius.
- Distinguish destroy from disable, revoke, retire, schedule deletion, cancel deletion, and deleting metadata.
- Model authorization decisions by principal, resource, action, context, and policy.
- Design default deny, least privilege, and permissions by key version/purpose/tenant.
- Separate requester, approver, and executor.
- Apply maker-checker, dual control, or quorum with independent identities.
- Check dependencies, retention, backup, restore, legal holds, and historical data readability before allowing destruction.
- Understand differing semantics across KMS, HSM, and self-managed key stores.
- Use pending deletion/grace periods and cancel permissions as supplementary controls.
- Prevent TOCTOU, stale approvals, alias substitution, and races between writers and destroy workflows.
- Record audit evidence and build tests for both allow and deny paths.

The primary scope is cryptographic key destruction permissions in organizational environments. Specific APIs, permission names, and states depend on the KMS/HSM/provider. Sample policies in this lesson are conceptual models, not policies to copy verbatim to every cloud.

## 2. What is destroy key permission?

Destroy key permission is the permission allowing a principal to request, approve, or execute an operation that renders key material no longer usable according to provider semantics.

This permission can apply to:

- A DEK used to encrypt data.
- A KEK used to wrap/unwrap DEKs.
- A signing private key.
- A MAC/HMAC key.
- A key used for key agreement or derivation.
- A recovery key or backup protection key.
- A specific key version within a logical key.
- An entire key object and its associated versions.

All of these permissions should not be represented by a generic permission like `admin` or `manage-key`. A principal may need permission to view metadata, disable a key, or schedule deletion without being allowed to purge key material.

### Authorization questions

Before permitting destruction, the policy must answer:

1. Who is making the request?
2. Does that person have an authenticated identity and appropriate role?
3. Which key, which version, and belonging to which tenant and environment?
4. Is the requested action request, approve, schedule, cancel, or execute?
5. What state is the key currently in?
6. Is any data or backup still dependent on it?
7. Are there retention, legal hold, or recovery requirements?
8. Are sufficient independent approvals present and still valid?
9. Is the dependency snapshot still fresh at execution time?
10. Does the provider confirm the exact key ID/version and state?

A request is valid only when every mandatory condition is satisfied. Missing data or unknown state must result in denial or pausing the workflow per policy.

## 3. Distinguishing destroy, disable, revoke, and delete

Frequently confused operations:

| Operation | Impact | Recoverability |
|---|---|---|
| Disable | Prevents certain operations from using the key | Can be re-enabled if allowed by provider/policy |
| Suspend | Temporarily pauses the key per administrative state | Can be resumed if not revoked/compromised |
| Revoke | Causes credentials/certificates/key authorizations to no longer be accepted | Usually requires re-issuance or re-registration |
| Retire | Stops using the key for new operations, retaining historical read access if permitted by policy | Can retain restricted decrypt/verify |
| Schedule deletion | Places the key into pending-deletion state per provider | May allow cancel permissions during grace period |
| Destroy | Destroys key material per provider semantics | Normally irreversible |
| Delete metadata | Deletes management records or aliases | Does not guarantee key material has been destroyed |

Disabling a key is not synonymous with destroying a key. Deleting an alias or database record likewise does not prove key material was erased from the HSM, replicas, or backups.

Permission to request destruction may differ from permission to execute destruction. Permission to schedule deletion may also differ from permission to finalize/purge. Policy design must map accurately to each provider action.

## 4. Why does destroy need dedicated permission?

Destroying a key can cause irreversible data loss. If an attacker or operator holds overly broad permissions, they could:

- Destroy a KEK, making large numbers of DEKs impossible to unwrap.
- Destroy a DEK, making tenant data impossible to decrypt.
- Destroy a private key needed to decrypt archives or verify legacy workflows.
- Destroy a backup protection key, losing disaster recovery capability.
- Destroy a signing key before completing evidence archival and migration.
- Destroy another tenant's key due to alias or scope confusion.
- Destroy a key currently used by applications to create new data.
- Destroy the ability to investigate incidents or satisfy legal holds.

Therefore, destroy permission must have a narrower scope than standard administration, an independent approval workflow, and re-verification immediately before execution at the provider.

## 5. Authorization model: principal, resource, action, and context

An authorization decision can be modeled as follows:

~~~~mermaid
flowchart TD
    P[Principal and identity]
    R[Resource: key ID and version]
    A[Action: request / approve / execute]
    C[Context: tenant, env, purpose, state]
    L[Lifecycle and dependency gates]
    Q[Approval and quorum]
    D{Policy decision}
    ALLOW[Allow exact action]
    DENY[Deny and audit]
    P --> D
    R --> D
    A --> D
    C --> D
    L --> D
    Q --> D
    D -->|All conditions pass| ALLOW
    D -->|Any condition fails| DENY
~~~~

### Principal

The principal is the user, workload, service account, or automation performing the action. Identity must be authenticated via an appropriate mechanism and tied to a specific organization/team/tenant.

Do not use self-submitted display names or email text in the request as proof of identity. Obtain the principal ID from an authenticated identity provider or security context.

### Resource

The resource must be precisely identified, typically including:

- Provider/account/project.
- Immutable key ID.
- Key version or generation.
- Tenant/namespace.
- Environment.
- Key purpose and algorithm.
- Resource owner.

Do not use a mutable-target alias as the sole object of approval. If a request starts from an alias, resolve it to an immutable key ID/version, record the result, and verify the alias has not changed before execution.

### Action

Separate the actions:

- `key.destroy.request`
- `key.destroy.approve`
- `key.destroy.schedule`
- `key.destroy.cancel`
- `key.destroy.execute`
- `key.destroy.audit.read`

The names above are illustrative actions. In a real provider, use permission/action names from official documentation and map them to internal policies.

### Context

Context can include tenant, environment, purpose, classification, state, reason, change ticket, timestamp, source network, workload attestation, and dependency status.

Do not rely on caller-supplied context if it can be obtained from inventory or an authoritative system.

## 6. Default deny and least privilege

Destroy policies must default to deny. Grant permission only when the principal holds the right role, the resource falls within assigned scope, and all additional conditions are satisfied.

Principles:

- Do not grant destroy through routine `Developer`, `ApplicationAdmin`, or `KeyUser` roles.
- Do not use wildcard resources for production destroy permissions.
- Separate metadata read permissions from reading key material.
- Separate encrypt/decrypt/sign permissions from destroy permissions.
- Grant permissions by key ID/version, tenant, and environment.
- Restrict permissions by time or approval request when appropriate.
- Use explicit deny for production, root, CA, recovery, and backup keys unless using a specialized workflow.
- Do not allow broad inherited permissions from cloud admin groups without corresponding guardrails.
- Periodically review principals and roles holding destroy permissions.

### Conceptual policy example

~~~~yaml
policy:
  default: deny
  actions:
    key.destroy.request:
      allow:
        roles:
          - KeyLifecycleOperator
        resource_scope:
          - approved-key-inventory
        conditions:
          - key_state_is_retired
          - dependencies_cleared
          - retention_cleared
          - no_legal_hold
    key.destroy.approve:
      allow:
        roles:
          - KeyCustodian
          - SecurityApprover
        conditions:
          - approver_is_not_requester
          - approval_is_bound_to_exact_key_version
    key.destroy.execute:
      allow:
        roles:
          - KeyDestructionExecutor
        conditions:
          - quorum_approved
          - approval_not_expired
          - dependency_snapshot_unchanged
          - provider_key_id_matches
          - deletion_window_elapsed
~~~~

This is an illustrative policy for discussing structure. It is not the IAM syntax of a specific provider. When implementing, translate conditions into the corresponding resource policy, IAM policy, key policy, approval workflow, and application controls.

## 7. Separating permissions by stage

A single principal should not self-request, self-approve, and self-execute destruction.

| Role | Responsibilities | Permissions to grant |
|---|---|---|
| Key owner | Confirm purpose, dependencies, and retention | View metadata, request destroy |
| Key lifecycle operator | Prepare inventory and workflow | Create request, schedule per policy |
| Security approver | Assess risk and policy | Approve/reject |
| Data owner | Confirm data no longer needs the key | Approve dependency/retention clearance |
| Key custodian | Control custody and ceremonies | Participate in quorum or confirm |
| Destruction executor | Execute operation at provider | Execute exact approved request |
| Auditor | Inspect evidence | Read audit, no destroy permissions |
| Break-glass operator | Handle emergencies | Temporary, bounded permissions with special audit |

Roles may be combined in small organizations, yet keys with a large blast radius should preserve clear separation of duties. One person should not be both requester and approver for the same request.

## 8. Maker-checker, dual control, and quorum

**Maker-checker** requires the person creating a request to differ from the person checking/approving it.

**Dual control** requires multiple people to participate together before a sensitive operation is allowed to proceed.

**Quorum** requires a sufficient number of valid approvals from a permitted group.

A workflow may require:

- 1 requester who is the key owner or lifecycle operator.
- 1 security approver.
- 1 data owner confirming dependency and retention clearance.
- 1 separate executor.
- For platform-level keys, 2-of-3 or 3-of-5 custodians.

The number of approvers must reflect blast radius and governance requirements. Two accounts controlled by the same person do not create genuine independence.

### Independence controls

- Approvers must have individual identities and appropriate MFA.
- Approvals must bind to the exact key ID/version, action, reason, and request ID.
- Disallow reusing approvals for another key or another destroy attempt.
- Approvals have expiration and become invalid if the dependency snapshot changes.
- Executors cannot modify the contents of an approved request.
- Changing the key target or execution time requires a new approval.
- Quorum must be verified from integrity-protected approval records.

Do not treat an “approved” comment in a ticket as sufficiently strong approval if the system does not authenticate the actor, contents, and timestamp.

## 9. Keys requiring special controls

Not every key shares the same blast radius.

| Key type | Impact if destroyed improperly | Additional controls |
|---|---|---|
| Per-object DEK | Loss of object data | Check objects/versions/backups |
| Tenant DEK | Loss of a tenant's data | Data owner and tenant dependency scan |
| KEK | Cannot unwrap many DEKs | Rewrap inventory, backups, and recovery tests |
| Root/master key | Can impact the entire system | Quorum, independent recovery, explicit deny |
| Signing private key | Cannot generate new signatures; may impact historical workflows | Retain public key and evidence, check purpose |
| Decryption private key | Cannot decrypt historical ciphertexts | Archive/recipient usage and restore dependencies |
| HMAC key | Cannot generate/verify MACs under old policy | Migrate signers/verifiers and retain evidence |
| CA key | Impacts certificate issuance/revocation and trust ecosystem | CA ceremony, PKI migration, trust-anchor plan |
| Backup/recovery key | Loss of restore capability | DR owner, restore tests, and escrow dependencies |

Public keys usually do not need confidentiality and may still need to be kept after the private key is destroyed. However, destroying a private key is safe only after accounting for all historical operations, data needing decryption, and evidence needing verification.

## 10. Dependency gate before allowing destroy

Authorization should not check roles alone. It must check whether the key still has dependencies.

Dependencies to inspect:

- Active ciphertexts and object versions.
- Wrapped DEKs/EDKs depending on a KEK.
- Databases, object storage, file archives, and message payloads.
- Backups, snapshots, replicas, WAL/CDC, and DR copies.
- Offline archives, legal holds, and retention periods.
- Key escrow, recovery packages, and disaster recovery procedures.
- Signatures, MACs, or certificate evidence needing verification.
- Consumers/services still calling operations with the key.
- Derived keys or key material reproducible from another secret/seed.
- Caches, memory dumps, exports, and key copies outside the provider.

### Dependency graph

~~~~mermaid
flowchart TD
    K[KEK-v1]
    D1[Wrapped DEK A]
    D2[Wrapped DEK B]
    D3[Recovery package]
    C1[Ciphertext A]
    C2[Ciphertext B]
    B[Backup archive]
    K --> D1 --> C1
    K --> D2 --> C2
    K --> D3 --> B
    D1 --> B
    D2 --> B
~~~~

If the KEK is still needed to unwrap any DEK in the graph, destroying the KEK can render data unrecoverable. If a DEK is still needed to decrypt objects or backups, destroying the DEK is likewise unsafe.

A dependency scan must have coverage and freshness. “No dependencies found” is valid only when the inventory covers every region, archive, backup, tenant, and consumer in scope.

## 11. Retention, legal hold, and data owner approval

Before destroying a key, confirm dependent data has passed retention or been handled under a valid decision.

Conditions to verify:

- Retention period has ended.
- No legal hold, litigation hold, or investigation hold exists.
- Data owner confirms no remaining read/restore need.
- Backups and archives have been processed.
- Copies in other regions have been reviewed.
- No contractual restore or archival obligations remain.
- Destruction decision has an owner and evidence.

Legal holds must be checked against an authoritative retention/compliance management system, not merely a checkbox submitted by the requester. If hold status is unreachable or unknown, deny destruction until a clear result is obtained.

Do not allow the key owner to certify on behalf of the data owner when they lack authority over the data.

## 12. Key lifecycle state and eligibility for destruction

A lifecycle model may include:

~~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DISABLED: Stop new operations
    DISABLED --> RETIRED: No new use
    RETIRED --> DESTROY_REQUESTED: Request with evidence
    DESTROY_REQUESTED --> APPROVED: Independent approval
    APPROVED --> PENDING_DELETION: Provider schedule
    PENDING_DELETION --> CANCELLED: Authorized cancel
    CANCELLED --> RETIRED
    PENDING_DELETION --> DESTROYED: Provider finalizes
    DESTROYED --> [*]
    DESTROY_REQUESTED --> REJECTED: Gate fails
    REJECTED --> RETIRED
~~~~

This is a conceptual state machine. Providers may use different state names, such as enabled/disabled/pending deletion/destroyed, or execute dedicated ceremonies in an HSM.

A key should normally enter a destruction workflow only when:

- Creating new data with it is no longer allowed.
- Consumers have migrated to another key or been decommissioned.
- Dependency scan is complete.
- Retention and legal holds are resolved.
- Backup/restore requirements are met.
- Approvals/quorum remain valid.
- Key ID/version and provider state match the request.
- No active incident or hold blocks the operation.

Do not rely on `DISABLED` state alone to conclude a key can be destroyed. A disabled key may still be needed to decrypt/unwrap historical data.

## 13. Schedule deletion and grace period

Some KMS platforms allow scheduling deletion with a waiting period. During this window, the key enters pending-deletion state and the provider may permit cancellation.

A grace period is a useful safeguard, but does not replace pre-schedule authorization. An erroneous request can still disrupt workloads during the waiting window.

Control separately:

- Permission to schedule deletion.
- Permission to cancel deletion.
- Permission to change deletion dates if supported by the provider.
- Permission to finalize/purge if the provider has a separate action.
- Permission to view pending-deletion state.
- Permission to edit aliases or key policies during the waiting window.

Do not assume every provider has the same waiting period or cancellation capability. Some HSMs require quorum/ceremonies; some key management services use pending deletion; some self-managed systems may delete immediately upon command acceptance.

### Cancel deletion is also a sensitive permission

Cancellation can restore a key to active state or keep it usable. Grant only to roles responsible for recovery, requiring justification and auditing. Never allow requesters to repeatedly cancel and reschedule to evade controls.

## 14. Policies by tenant, environment, and purpose

In multi-tenant systems, resource scope must bind the tenant. Do not use a tenant-supplied key alias to infer permissions.

Examples:

| Context | Rule |
|---|---|
| Development key | May use simpler workflows while still maintaining owner and audit |
| Staging key | Restrict executor and dependencies by environment |
| Production tenant DEK | Requires tenant data owner and dependency clearance |
| Shared KEK | Requires platform owner, security approver, and rewrap evidence |
| Root/recovery key | Explicit deny by default, quorum, and independent ceremony |
| CA/signing key | Dedicated PKI/signing governance, archive and public evidence verification |

Policies must determine environment from the resource registry/provider metadata, not merely from caller-supplied tags. If a key has a tenant tag mismatching inventory or provider, deny and investigate.

Keys shared across multiple tenants have a large blast radius. Do not allow a single tenant admin to destroy a shared key without platform administration authority and proper approvals.

## 15. Permissions at KMS, HSM, and application

Destroy permissions can be enforced across multiple layers:

- IAM identity policies.
- Resource/key policies.
- Organization policies or guardrails.
- KMS grants and role assignments.
- HSM partitions, slots, quorum, or operator roles.
- Application workflows and approval services.
- Network boundaries, workload identities, and device attestation.

These layers complement one another. Application approval is insufficient if a principal still has permission to call the destroy API directly outside the workflow. Conversely, IAM deny does not replace dependency reviews and data owner approvals.

### Separating control plane and data plane

The data plane performs encrypt/decrypt/sign/verify/wrap/unwrap. The control plane manages key metadata, policies, versions, disabling, scheduling deletion, and destruction.

An application may be granted `Encrypt` or `Decrypt` without permission for `ScheduleDeletion`. An operator managing key metadata may view state without being able to export key material or perform cryptographic operations.

Do not assign overly broad control-plane administration roles to runtime workloads.

## 16. Example resource-scoped policy

The following conceptual policy allows an executor to destroy a specific key version only after the request is approved and dependency clearance remains fresh:

~~~~yaml
version: 1
resource:
  provider: kms-prod
  keyId: key-tenant-42-data
  keyVersion: version-7
  tenant: tenant-42
actions:
  - key.destroy.execute
effect: allow
conditions:
  principalRole: KeyDestructionExecutor
  requestState: APPROVED
  approvalQuorum: 2
  requesterDifferentFromExecutor: true
  dependencySnapshotFresh: true
  retentionCleared: true
  legalHold: false
  providerState: PENDING_DELETION
  exactKeyVersionMatch: true
~~~~

This policy illustrates the conditions. In practice, quorum and dependency evidence are typically verified by a workflow service, while KMS/IAM enforces only part of the action. Ensure no alternate API path allows principals to bypass the approval service.

## 17. Approvals must bind to an immutable request

An approval should not merely say “approved to destroy key.” It must bind to the exact request contents.

An approval record should contain:

- Unique request ID.
- Provider/account/project.
- Immutable key ID and version.
- Tenant, environment, and purpose.
- Approved action.
- Reason and change/incident reference.
- Dependency snapshot ID and creation timestamp.
- Retention/legal hold check results.
- Requester and approvers.
- Quorum requirement and result.
- Approval timestamp and expiration.
- Scheduled deletion time.
- Integrity signature or audit reference.

If key ID, version, dependency snapshot, or action changes, old approvals must become invalid. Never transfer a staging key approval to a production key simply by changing the resource field in the request.

## 18. Preventing TOCTOU and stale dependencies

TOCTOU (time-of-check to time-of-use) occurs when conditions hold true at check time but change before the destroy operation actually runs.

Example:

1. Workflow checks that the key has no dependencies.
2. An old service continues creating new ciphertexts using the key.
3. Approval is signed.
4. Executor executes destroy based on the stale scan result.
5. Newly created data cannot be decrypted.

Countermeasures:

- Close permissions to create new data before the final dependency scan.
- Transition the key to retired/disabled state per operational policy.
- Record inventory revision or dependency snapshot ID.
- Use compare-and-set to verify state version.
- Recheck legal holds and retention immediately before execution.
- Verify provider key ID/version have not changed.
- Lock or serialize destruction workflows per resource.
- Invalidate approvals if new dependencies appear or state changes.
- Perform post-operation reconciliation.

Never rely on a dependency report generated many days before execution.

## 19. Java 17: policy gate before destroy

The following example models an authorization gate. It only evaluates metadata and approvals; it does not call a KMS/HSM and does not execute destruction.

~~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class KeyDestroyAuthorization {
    public enum KeyState {
        ACTIVE,
        DISABLED,
        RETIRED,
        PENDING_DELETION,
        DESTROYED
    }

    public record KeyFacts(
            String provider,
            String keyId,
            String keyVersion,
            String tenantId,
            KeyState state,
            Instant deletionEligibleAt,
            boolean dependenciesCleared,
            boolean retentionCleared,
            boolean legalHold,
            String inventoryRevision
    ) {
        public KeyFacts {
            Objects.requireNonNull(provider);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(keyVersion);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(state);
            Objects.requireNonNull(deletionEligibleAt);
            Objects.requireNonNull(inventoryRevision);
        }
    }

    public record DestroyRequest(
            String requestId,
            String requesterId,
            String provider,
            String keyId,
            String keyVersion,
            String tenantId,
            String inventoryRevision,
            Set<String> approverIds,
            Instant approvedAt,
            Instant approvalExpiresAt
    ) {
        public DestroyRequest {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(requesterId);
            Objects.requireNonNull(provider);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(keyVersion);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(inventoryRevision);
            approverIds = Set.copyOf(approverIds);
            Objects.requireNonNull(approvedAt);
            Objects.requireNonNull(approvalExpiresAt);
        }
    }

    private KeyDestroyAuthorization() {
    }

    public static void authorizeExecute(
            String executorId,
            Set<String> executorRoles,
            KeyFacts key,
            DestroyRequest request,
            Instant now
    ) {
        Objects.requireNonNull(executorId);
        Objects.requireNonNull(executorRoles);
        Objects.requireNonNull(key);
        Objects.requireNonNull(request);
        Objects.requireNonNull(now);

        if (!executorRoles.contains("KeyDestructionExecutor")) {
            throw new SecurityException("Executor role is required");
        }

        if (executorId.equals(request.requesterId())
                || request.approverIds().contains(executorId)) {
            throw new SecurityException(
                    "Requester, approver and executor must be separated"
            );
        }

        if (request.approverIds().size() < 2
                || request.approverIds().contains(request.requesterId())) {
            throw new SecurityException("Independent approval quorum is missing");
        }

        if (now.isBefore(request.approvedAt())
                || !now.isBefore(request.approvalExpiresAt())) {
            throw new SecurityException("Approval is not currently valid");
        }

        if (!key.provider().equals(request.provider())
                || !key.keyId().equals(request.keyId())
                || !key.keyVersion().equals(request.keyVersion())
                || !key.tenantId().equals(request.tenantId())) {
            throw new SecurityException("Key resource does not match request");
        }

        if (!key.inventoryRevision().equals(request.inventoryRevision())) {
            throw new SecurityException("Dependency inventory has changed");
        }

        if (key.state() != KeyState.PENDING_DELETION) {
            throw new SecurityException(
                    "Key must be pending deletion before final execution"
            );
        }

        if (now.isBefore(key.deletionEligibleAt())) {
            throw new SecurityException("Provider deletion window has not elapsed");
        }

        if (!key.dependenciesCleared()
                || !key.retentionCleared()
                || key.legalHold()) {
            throw new SecurityException("Key destruction gates are not satisfied");
        }
    }
}
~~~~

This is an illustrative policy gate, not a production authorization engine. `approverIds` is only metadata in the example; real systems must verify signatures/identities/roles of each approval, quorum per policy, and approver independence. Read authoritative state from the provider and inventory immediately before execution; never trust client-submitted `KeyFacts`. After the gate passes, the provider adapter must still verify exact key ID/version and API permissions.

## 20. Controlled destroy workflow

~~~~mermaid
sequenceDiagram
    participant O as Key owner
    participant W as Workflow service
    participant D as Dependency inventory
    participant A as Independent approvers
    participant E as Executor
    participant K as KMS/HSM
    O->>W: Request destroy exact key version
    W->>D: Check dependencies and retention
    D-->>W: Snapshot and revision
    W->>A: Submit immutable request
    A-->>W: Approve / reject with identity
    W->>W: Verify quorum and expiry
    W->>E: Authorize execution
    E->>D: Recheck snapshot and holds
    D-->>E: Current status
    E->>K: Schedule/finalize per provider policy
    K-->>E: Provider state and operation ID
    E->>W: Record result and evidence
~~~~

Operational steps:

1. **Inventory:** identify key ID/version, owner, purpose, provider, and consumers.
2. **Retire:** stop creating new data with the key; migrate consumers to another key.
3. **Dependency scan:** scan ciphertexts, wrapped DEKs, backups, archives, DR, and legal holds.
4. **Request:** requester creates an immutable request with justification and evidence.
5. **Approval:** independent approvers confirm per quorum.
6. **Schedule:** executor schedules deletion if the provider supports a grace period.
7. **Wait/recheck:** during waiting, monitor new dependencies, holds, and provider state.
8. **Execute:** execute final action when all conditions and policies permit.
9. **Verify:** re-read provider state and verify the key is no longer usable per semantics.
10. **Audit:** record operation ID, actors, approvals, timestamps, and outcomes.

Do not treat a successful API submission as proof the key has been destroyed. Providers may return pending deletion or operation accepted status. Track until final state per provider documentation.

## 21. Emergency destroy and break-glass

Compromise incidents may require emergency disable/revoke, yet not every incident should immediately destroy a key. Destroying a key can destroy forensic data or recoverability.

Distinguish:

- **Containment:** disable key, block permissions, isolate workloads, or revoke credentials.
- **Revocation:** cause certificates/credentials to no longer be accepted.
- **Emergency destruction:** destroy key material when required by incident policy and dependencies/impact have been assessed at an emergency level.
- **Forensic preservation:** retain metadata, audits, and evidence needed for investigation without continuing to allow key operations.

Break-glass policy requires:

- Special identity, strong MFA, and controlled access device/path.
- Emergency approval or quorum proportional to incident severity.
- Short permission duration.
- Exact key/provider/account scope.
- Independent audit recording and immediate post-operation notification.
- Mandatory post-incident review.
- Never using break-glass to bypass legal holds or retain permanent broad access.

When a key is compromised, typically block operations first and investigate impact. Immediate destruction is appropriate only with an explicit incident decision and once consequences for ciphertexts, backups, and recovery have been evaluated.

## 22. Auditing and evidence

Auditing for key destruction must answer who requested, who approved, who executed, which key was affected, and what evidence demonstrates the workflow was valid.

Fields to store:

- Request ID and provider operation ID.
- Provider/account/project and immutable key ID/version.
- Tenant, environment, purpose, and key owner.
- Actor ID, role, and authentication context.
- Action: request, approve, reject, schedule, cancel, execute.
- Justification, ticket/incident/change reference.
- Dependency snapshot ID/revision.
- Retention and legal hold check results.
- Approval identities, quorum, and timestamps.
- Provider response/state and completion timestamp.
- Post-destroy verification results.
- Exceptions, break-glass, and post-incident reviews.

Do not write raw key material, secret values, PINs, or tokens into audits. Logs must be protected from modification/deletion by the principals holding destroy permissions. For critical keys, forward audit events to an independent system or immutable log store.

## 23. Monitoring and alerting

Signals to monitor:

- New principals granted destroy permissions.
- Wildcard policies or explicit denies being modified.
- Destroy requests for production/root/KEK/CA/recovery keys.
- Requests lacking dependency snapshots or approval quorum.
- Approvals created by the requester or executor.
- One principal scheduling many keys within a short window.
- Alias/key version changes after approval.
- Pending deletions approaching finalization time.
- Unusual or repeated deletion cancellations.
- Provider state out of sync with workflow.
- Repeatedly denied destroy requests.
- Destroy operations outside expected change windows or source networks.

Alerts should be sent to security/key custodians by severity, not solely to the requester. Maintain mechanisms to detect policy changes that escalate destroy permissions before any specific key is affected.

## 24. Testing authorization for destroy

Do not test only the happy path. Most of the value of destroy permissions lies in correctly denying invalid cases.

| Test | Condition | Expected outcome |
|---|---|---|
| Authorized request | Right owner, key retired, dependencies cleared | Allow creating request |
| Runtime role | Workload only has Encrypt/Decrypt | Deny destroy |
| Developer role | Principal lacks destroy role | Deny |
| Wildcard scope | Request targets all keys | Deny |
| Wrong tenant | Key belongs to another tenant | Deny |
| Alias substitution | Alias switches key after approval | Deny and require new approval |
| Wrong key version | Version mismatches request | Deny |
| Active key | Key still creates new data | Deny |
| Dependency exists | Remaining ciphertexts/backups/wrapped DEKs | Deny |
| Legal hold | Hold active | Deny |
| Stale snapshot | Inventory revision changed | Deny |
| Missing quorum | Insufficient approvers | Deny |
| Self approval | Requester self-approves | Deny |
| Executor is approver | Executor is in approval set | Deny per separation policy |
| Expired approval | Approval expired | Deny |
| Reused approval | Approval already used for another request | Deny |
| Provider mismatch | Provider/key ID mismatch | Deny |
| Pending deletion | Grace period not elapsed | Do not finalize |
| Break-glass | Lacking emergency identity/approval | Deny |
| Audit unavailable | Cannot write mandatory audit | Fail closed per policy |
| Provider timeout | Operation state unclear | Reconcile before retrying |
| Duplicate execution | Retry same operation ID | Idempotent, no unintended action |

### Race condition tests

- Create new dependencies immediately after approval.
- Change alias between request and execution.
- Change key policy or provider state before finalization.
- Two executors executing the same request simultaneously.
- Cancel and finalize occurring concurrently.
- Inventory service timing out or returning stale snapshots.
- Provider receiving the request while the response is lost.

The expected outcome is that the workflow detects the inconsistent state, halts the operation, or reconciles by operation ID. Never blindly retry a destructive command after a timeout.

## 25. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Bundling destroy into admin role | Many principals hold key destruction permissions | Separate actions and roles |
| Letting requester self-approve | Lacks independent control | Maker-checker/quorum |
| Checking only key disabled | May lose historical decryption capability | Dependency and retention gates |
| Approval bound only to alias | Alias can point to another key | Bind immutable key ID/version |
| Approvals without expiration | Can be reused after context changes | Expiry and invalidation |
| Stale dependency scan | TOCTOU and loss of new data | Snapshot revision and recheck |
| Deleting metadata only | Key material still exists | Use provider destruction workflow |
| No cancel role | Cannot resolve mistaken scheduled deletion | Separate cancel permission |
| Logs containing key bytes | Audits become a leakage source | Log metadata only |
| Non-idempotent destroy retries | Can cause undefined states | Operation ID and reconciliation |
| Permanent break-glass | Bypasses separation of duties | TTL, post-review, and permission revocation |
| Skipping backup/DR checks | Unable to restore data | System-wide dependency inventory |

## 26. Practical scenarios

### Scenario A: Destroying a tenant DEK

A tenant requests data deletion after retention ends. The tenant's DEK was used for many object versions and backups.

The key owner creates a destroy request, the data owner confirms retention and legal holds, and the dependency service inspects object stores, replicas, backups, and archives. Security approvers approve the request, and the executor schedules deletion. After the grace period, the workflow verifies the snapshot is unchanged and provider key version matches before finalizing.

If even one backup has a legal hold, the request must be denied or paused. Never destroy simply because primary data was deleted.

### Scenario B: Destroying a KEK after rewrap

An old KEK has been replaced with a new KEK. Before destroying the old KEK, the system must prove every retained wrapped DEK has been rewrapped, including backups, snapshots, archives, and DR.

Checking only the live database while missing offline archives can make old data unrecoverable. The dependency snapshot must cover the entire retention domain with restore test evidence.

### Scenario C: Signing private key past cryptoperiod

A signing key is no longer used for new signatures. The system migrated signers to a new key and retained the old public key to verify historical signatures.

Destroying the old private key may be appropriate after verifying there is no remaining need to re-sign or decrypt with that private key, archive evidence is preserved, and policy approves. Public keys/certificates and audit data may still need retention.

### Scenario D: Operator attempts to destroy a key via direct API

An operator with schedule-deletion permission calls the provider API directly without creating a workflow request. If only the approval service checks while IAM still permits direct API calls, the workflow can be bypassed.

The solution is restricting provider permissions to the workflow executor, using resource policies/guardrails, recording independent audits, and testing direct call paths as well.

## 27. Implementation checklist

### Policy and identity

- [ ] Destroy is a distinct action, not bundled into general admin permissions.
- [ ] Default deny and resource scope use immutable key ID/version.
- [ ] Principals are authenticated and have clear owners.
- [ ] Requester, approver, and executor are separated.
- [ ] Quorum relies on independent identities.
- [ ] Approvals bind to immutable requests and have expiration.
- [ ] Break-glass has scope, TTL, and post-review.

### Dependencies and lifecycle

- [ ] Key is retired or in an eligible state.
- [ ] No new operations depend on the key.
- [ ] Ciphertexts, DEKs, KEKs, backups, and archives are inventoried.
- [ ] Retention and legal holds are checked.
- [ ] Data owner confirms dependency clearance.
- [ ] Dependency snapshot remains fresh at execution.
- [ ] Provider key ID/version matches the request.

### Provider and operations

- [ ] Distinguish schedule, cancel, finalize, and destroy.
- [ ] Understand grace periods and provider-specific semantics.
- [ ] IAM does not allow bypassing workflows.
- [ ] Operation IDs and timeout reconciliation exist.
- [ ] Audits are stored independently without containing key material.
- [ ] Alerts exist for policy changes and pending deletions.
- [ ] Negative tests cover self-approval, wrong tenant, and stale snapshots.
- [ ] Recovery/cancel procedures exist if supported by provider and within window.

## 28. Self-check questions

**1. What is destroy key permission?**

Permission to request or execute operations that destroy key material per policy and provider semantics.

**2. Why does destroy need dedicated permission?**

Because the operation can irreversibly eliminate the ability to decrypt, unwrap, sign, or recover data.

**3. Does disabling a key equal destroying a key?**

No. Disabling normally blocks operations while key material remains and may be re-enabled if allowed by policy/provider.

**4. Does deleting an alias prove key material was destroyed?**

No. An alias is metadata/reference; provider destruction state must be verified.

**5. What does default deny mean?**

All destroy actions are denied unless an explicit allow policy exists and every mandatory condition is satisfied.

**6. Why separate requester, approver, and executor?**

So no single person can initiate, approve, and execute a high-impact operation alone.

**7. Does quorum always guarantee dual control?**

No if multiple accounts are controlled by the same person or identities are not independent.

**8. What details must an approval bind to?**

Request ID, immutable key ID/version, provider, tenant, action, justification, dependency snapshot, and expiration.

**9. Why should an alias not be the sole resource in an approval?**

Aliases can switch targets; approvals must bind to an immutable key ID/version.

**10. What does a dependency gate inspect?**

Ciphertexts, wrapped DEKs, backups, archives, DR, legal holds, retention, and consumers still using the key.

**11. Why might a disabled key still not be destroyed?**

It may still be needed to decrypt/unwrap or recover historical data.

**12. How does schedule deletion differ from destroy?**

Schedule deletion places a key into pending-deletion state; destroy is the final destruction state per provider.

**13. Does a grace period replace approval?**

No. A grace period is only an additional safeguard after a request has been authorized.

**14. Who should hold cancel deletion permission?**

A designated recovery/custodian role with dedicated scope and auditing.

**15. What is TOCTOU in a destroy workflow?**

Dependencies or key state changing after checking but before destruction executes.

**16. How to reduce TOCTOU?**

Use immutable resource IDs, snapshot revisions, compare-and-set, and recheck immediately before execution.

**17. Should a KEK be destroyed immediately after creating a new KEK?**

No. All retained DEKs must be rewrapped and backups/archives/DR handled first.

**18. Does destroying a signing private key require keeping the public key?**

It may be necessary to keep the public key/certificate and evidence to verify historical signatures.

**19. When a provider times out after a destroy command, should you retry immediately?**

No. Reconcile the operation ID and provider state before retrying.

**20. What should destroy audits avoid logging?**

Do not log raw key material, secret values, PINs, or tokens; log only required metadata and evidence.

## 29. References

- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management: lifecycle, usage period, protection, and destruction.
- NIST SP 800-53 Rev. 5 — Security and Privacy Controls: access enforcement, separation of duties, least privilege, and auditing.
- NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization: distinguishing key destruction/crypto erase from media sanitization.
- ISO/IEC 27001 and ISO/IEC 27002 — access control, asset management, and key management.
- IAM, key policy, deletion scheduling, pending deletion, cancel, and purge documentation of the KMS in deployment.
- HSM documentation on key lifecycle, operator roles, quorum, dual control, and destruction ceremonies.
- Internal documentation on data retention, legal holds, backup, recovery, and incident response.

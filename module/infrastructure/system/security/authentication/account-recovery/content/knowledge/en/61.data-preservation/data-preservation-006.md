# Handling orphaned records

## 1. What is an orphaned record in account recovery?

An **orphaned record** is a record that still exists but no longer has a valid link to the parent object, owner, or entity it depends on according to the data model. In an account system, this might be a document pointing to an unrecognized account ID, an uploaded file without corresponding metadata, or a recovery task referencing a case removed from the processing flow.

However, not every unresolvable link is a true orphaned record. A locked account, an account hidden by authorization, or an account not yet visible in a read replica may still exist in the authoritative data source.

In account recovery, mishandling orphaned records has two opposite consequences:

- Accidentally deleting legitimate user data while the user lacks sign-in capability.
- Misassigning an old account's data to someone else, causing a data leak or account takeover incident.

The goal of handling is not to force every record to have an `ownerId` at all costs. The goal is to determine the true state, preserve data within permitted scope, and repair links only when there is sufficiently strong basis regarding ownership and execution authority.

## 2. Distinguishing orphaned records from temporarily inaccessible records

A distributed system has many reasons why a reference temporarily fails to resolve:

| Situation | Can we immediately conclude it is orphaned? | Action required |
|---|---|---|
| Account service timeout | No | Record as undetermined, re-check authoritative source |
| Account missing from search index | No | Reconcile against authoritative account store |
| Caller receives access-denied error | No | Do not interpret authorization failure as non-existence |
| Account locked or undergoing recovery | No | Keep link and apply access policy |
| Old account ID has a valid merge mapping | Not necessarily | Inspect historical relationship and current permissions |
| Authoritative source confirms reference is no longer valid | Possibly | Classify root cause and prepare remediation plan |
| Record is in an incomplete transaction or job | Insufficient basis | Check job status and expected consistency window |

An API returning `404` to users to limit account enumeration may also mask lack of access rights. Internal reconciliation jobs must not treat that response alone as conclusive proof that the owner was deleted.

Verification tasks need appropriate permissions and data sources to distinguish states per policy. That does not mean the task is permitted to disclose account existence to the recovery requester.

## 3. Common forms of broken links

### 3.1. Data-relationship orphans

A `document.owner_account_id` row points to an account ID that no longer has a valid record or historical relationship. If parent and child reside in the same database, referential constraints can reduce this risk, but they do not automatically solve the entire lifecycle of soft deletes, archives, or data migrations.

### 3.2. Object-storage orphans

A file was written to object storage, but the transaction creating metadata failed. Or metadata remains while the file was deleted, moved, or became inaccessible. The two cases require different handling; missing metadata does not mean the file may be freely assigned to the first requester.

### 3.3. Business-level orphans

A record has a valid foreign key, but no longer has a valid business context. For example, a verification request still points to an account even though the recovery round has ended, or a sharing permission still relies on a revoked membership.

### 3.4. Intentional historical references

An audit event may retain the account ID of an actor that was deleted or merged. If the history model allows this and has a valid interpretation, this is not a bug requiring rewriting the actor to an active account.

### 3.5. Data that can no longer be decrypted

The record and owner may still exist while the decryption key is no longer available. This is a cryptographic availability issue, not necessarily a broken ownership link. Fixing `ownerId` or resetting a password does not automatically restore data encrypted with a lost key.

Classification must specify the type of broken relationship. Using a single `orphan=true` flag for all cases easily leads to overly broad remediation operations.

## 4. Why can recovery expose this issue?

A properly designed recovery flow typically restores authentication capability for **the same stable account identifier**, rather than creating a new user and copying data over. If the system accidentally creates a new account ID, old data can appear ownerless even though the user only changed their sign-in method.

Other contributing causes include:

- Migrating from one identity provider to another with incomplete mappings.
- Account merges failing partway through.
- Deleting an account while auxiliary services have not finished processing.
- Data imports succeeding only partially.
- Retrying resource creation without creating the link or creating duplicate links.
- Old jobs continuing to run after account state changed.
- Cleanup tasks checking existence against the wrong source.

For example, A loses an MFA phone and after recovery is assigned identifier A2. A job looking for records owned by A does not find A in the current account list and prepares to delete them. The root cause is an improperly changed identifier or missing migration mapping, not evidence that the data no longer needs to be kept.

## 5. First principle: never infer ownership from mutable attributes

Do not assign an orphaned record to a new account merely because of a matching email, phone number, display name, or filename. Those attributes can be changed, shared, reassigned, or known by others.

An old email now controlled by a new person does not prove that person owns data created by the prior account. Similarly, a file whose name contains a username is not sufficient proof to grant read access.

Bases that may need to be combined include:

- Verified stable account ID per recovery workflow.
- Migration or merge relationships recorded by an authoritative system.
- Approved data migration manifest, version, and scope.
- Appropriately protected resource creation history and ownership links.
- Identity verification results and authority over the involved accounts.
- Approval from the right authoritative principal if data belongs to an organization.

Not every system has all of these sources. When basis is lacking, the outcome may be that reassignment is not yet possible. Keeping data in a policy-controlled state is usually preferable to misassigning it just to reduce orphan counts.

## 6. Data preservation and access rights are separate matters

**Preservation** means protecting the ability to handle data properly within permitted time bounds. It does not mean opening data to the recovery requester, nor keeping everything indefinitely.

A suspected ownerless record can be logically quarantined: hidden from the new user, excluded from potentially destructive automated actions, while remaining inspectable by authorized teams.

| Measure | Purpose | What it does NOT automatically grant |
|---|---|---|
| Flag for investigation | Prevent treating data as normally valid | Does not grant permission to view content |
| Pause cleanup within time limit | Avoid deletion before verification | Does not override authoritative retention policies |
| Restrict visibility and sharing | Reduce data exposure risk | Does not prove the requester is the owner |
| Retain manifests and references | Preserve traceability | Does not turn manifests into access tokens |
| Separate investigation and repair rights | Reduce self-decision and self-assignment | Does not make every repair require broad system-wide privileges |

A quarantine state should have a reason, start time, accountable person or service, and re-evaluation time. A quarantine flag without a lifecycle easily turns into an abandoned data store.

If there are holds, deletions, or other processing restrictions, resolve them per applicable data policy. Repair tasks must not independently decide that a recovery target may override all such boundaries.

## 7. Cataloging and reconciling from authoritative sources

A detection pass should produce **candidates** for review, rather than modifying ownership inside the same search query.

Minimal candidate details might include:

```text
candidateId
resourceType
resourceReference
tenantReference
originalOwnerReference
observedRelationshipVersion
detectedAt
detectionRuleVersion
authoritativeLookupResult
possibleCause
relatedOperationReferences
nextReviewAt
```

There is no need to copy full document content, identity documents, or authentication secrets into this catalog. Sensitive references must also be protected by tenant scope and duty.

Reconciliation may check:

1. Do the record and observed relationship version still exist?
2. Does the principal exist in the authoritative account store?
3. Is there a tombstone, archive state, or valid migration relationship?
4. Is there an incomplete create, delete, merge, or migration job?
5. Does a temporary consistency boundary explain this state?
6. Is the data on hold or pending deletion per a valid decision?

Reconciliation task privileges should suffice to read required state without inherently holding permission to transfer data. Scoping scans by tenant or partition reduces the blast radius of a configuration error.

## 8. Using explicit states instead of immediate repair or deletion

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> Suspected: Signs of broken link detected
    Suspected --> Unresolved: Unable to verify source
    Unresolved --> Suspected: More data arrives or scheduled check due
    Suspected --> Explained: Valid relationship or transient state
    Suspected --> Confirmed: Broken relationship confirmed
    Confirmed --> Preserved: Quarantine and hold per policy
    Preserved --> RepairPlanned: Valid basis and repair plan exist
    RepairPlanned --> Repaired: Controlled change committed
    RepairPlanned --> Preserved: Conditions changed or insufficient authority
    Preserved --> DispositionPlanned: Eligible for final disposition
    DispositionPlanned --> Disposed: Executed within permitted scope
    Explained --> [*]
    Repaired --> [*]
    Disposed --> [*]
```

`Unresolved` differs from `Confirmed`: timeouts or service failures must not jump straight to deleting data. `RepairPlanned` also differs from `Repaired`: an approved proposal does not prove the change committed.

`Disposed` may mean deletion, anonymization, or another final disposition per policy. State names do not themselves define deletion authority; specific permissions and preconditions must be checked separately.

## 9. When may a link be reassigned?

A repair plan must explicitly specify both source and target of the relationship, rather than merely saying "fix missing owner."

Common required preconditions:

- Resource is identified by stable identifier and exact tenant.
- Basis exists for ownership or valid migration relationship.
- Proposing user or service has authority over the exact scope to repair.
- Target account exists, has an appropriate status, and is permitted to receive that data type.
- No deletion decision, restriction, or conflict blocks the operation.
- Impact on sharing, access rights, and related data has been assessed.
- Resource version and plan still match at write time.
- Outcomes can be recorded and failures handled within execution boundaries.

Successful recovery of a target account does not make every record with a matching email eligible for reassignment. Relationship must be proven per resource scope under policy, especially when data originates from an organization or is shared with others.

When an account received a new ID due to a migration bug, a verified mapping can support batch repair. However, the batch must be bounded by a manifest, not a query updating every owner sharing an email.

## 10. Repair manifests and pre-write verification

A manifest specifies exactly which relationships will change. It helps approvers understand scope and prevents workers from expanding work on their own during execution.

```text
repairOperationId
caseReference
tenantReference
sourcePrincipalReference
targetPrincipalReference
resourceReferences
expectedRelationshipVersions
evidenceReferences
authorizationReference
approvalReferences
policyVersion
manifestDigest
createdAt
expiresAt
```

Values in the manifest must come from server-verified data. The digest helps bind reviewed content to executed content; it does not by itself prove ownership or authority.

If resources are added, targets changed, or relationship types altered, scope and approval must be re-evaluated per policy. Do not keep an old approval while swapping the underlying resource list.

Before writing, confirm current account status, permissions, and relationship version. A resource legitimately modified by someone else after the manifest was created should not be overwritten to force it back onto an old plan.

## 11. Conditional writes, idempotency, and concurrent work

A repair attempt may be retried after a timeout. Two workers might also observe the same candidate. You must prevent one resource from being assigned to two targets or transferred repeatedly.

Mechanisms can include local locks, optimistic concurrency, uniqueness constraints for active tasks, and per-step idempotency. The mechanism must align with actual data boundaries.

The following pseudocode illustrates a repair step within the same database:

```java
RepairResult repairOwner(RepairCommand command,
                         AuthenticatedActor actor) {
    return transaction.run(() -> {
        RepairManifest manifest = manifests.loadForExecution(command.manifestId());
        permissions.requireRepairAuthority(actor, manifest);
        require(manifest.isExecutableAt(clock.now()));
        require(manifest.matches(command));

        RepairResult previous = repairs.findResult(command.stepKey());
        if (previous != null) {
            require(previous.matchesManifestDigest(manifest.digest()));
            return previous;
        }

        Resource resource = resources.loadForUpdate(command.resourceId());
        require(resource.tenantId().equals(manifest.tenantId()));
        require(resource.ownerReference().equals(manifest.sourcePrincipal()));
        require(resource.relationshipVersion() == command.expectedVersion());

        Principal target = principals.loadCurrent(manifest.targetPrincipal());
        policy.requireAllowedDestination(resource, target, manifest);
        evidence.requireConfirmedLineage(resource, target, manifest);
        restrictions.requireNoBlockingDecision(resource, target);

        resource.changeOwnerReference(target.id());
        RepairResult result = repairs.recordApplied(command, resource.newVersion());
        outbox.recordRepairApplied(manifest, resource, result, actor);
        return result;
    });
}
```

This is a control model, not complete production code. Constraints or atomic mechanisms are needed to ensure two requests cannot both pass the `previous` check. If permissions and account state reside in another service, a local transaction cannot automatically prevent a concurrent security change in that service.

With a conditional update statement, check the count of rows actually updated. Zero rows can indicate a version conflict, changed state, or target no longer eligible; do not treat it as success.

Do not hold transactions open while waiting for user identity verification or reviewer approval. Those steps belong to preparation; the write point re-checks required preconditions via appropriate expirations and versions.

## 12. Files, indexes, caches, and auxiliary services

Fixing links in one table does not guarantee consistency everywhere. Object storage, search indexes, caches, sharing services, and analytics systems may hold different references.

A plan must distinguish:

- **Authoritative source:** where true ownership relationships are decided.
- **Derived projections:** data that can be rebuilt from that source.
- **External effects:** changes that must be confirmed in other systems.

Do not fix ownership in a search index and assume access control is now correct. Content-serving endpoints must verify permissions via authoritative mechanisms; indexes can assist search but must not become an authorization bypass.

For object storage, bucket names, prefixes, or filenames can aid reconciliation but do not replace metadata and access policies. If owner metadata changes while an old sharing URL still grants download access, that access path must be evaluated and handled separately.

If a job spans multiple services, step orchestration, durable events, and outcome confirmation may be needed. Do not mark the whole job `REPAIRED` merely upon enqueueing cache or sharing updates if the plan requires confirming those effects before completion.

## 13. Authentication data and encryption keys require separate handling

A recovery token record without a valid account should not be reassigned to another account just to "preserve data." Credentials have specific purposes, subjects, and expirations; reassigning them can turn an old secret into new access authority.

Groups requiring strict control include:

- Password reset tokens, recovery tokens, and single-use codes.
- Recovery codes and trusted device records.
- MFA or passkey credentials and associated metadata.
- Refresh tokens, sessions, and API keys.
- Data encryption keys or references to protected keys.

For unlinked or out-of-purpose tokens, handling may be invalidation and re-issuance through an authorized flow rather than transferring as-is. Ensure a token from an old recovery round cannot apply to a new account or processing round.

For encrypted data, logical ownership and decryption authority must be evaluated separately. Without a valid key-recovery path, fixing metadata does not recreate a lost key. Do not solve this by using a shared key or copying keys from another account to bypass the security model.

If the product has a pre-designed key-recovery mechanism, using it requires proper basis, authority, and audit. Do not write key material or decryption secrets into repair manifests.

## 14. Deleted or merged parent objects

### 14.1. Locked or disabled parent

This state usually does not erase ownership relationships. Data still has an owner, though access is restricted. Do not transfer data to another account merely to help a user evade a lock state.

### 14.2. Merged parent

Inspect the merge plan, historical mappings, and per-component state. An old source relationship may be intentionally preserved for audit, or represent a missing migration step. These two cases require two different actions.

Do not run a query replacing all old account IDs with the target ID, because historical actor and current owner can be two relationships with different meanings.

### 14.3. Parent deleted by valid decision

Remaining records may be data awaiting policy-driven processing, limited-retention historical data, or a cleanup bug. Data type and original decision must be identified before choosing to keep, delete, or repair links.

If the same email is used to register a new account, the new account does not automatically inherit the old principal's data. Internal identifiers and history must prevent reuse of contact attributes from becoming an unauthorized data recovery path.

## 15. Cleanup occurs only after classification and decision

A rule like "delete if owner not found within 24 hours" can destroy data during an account service outage or when a migration takes longer than expected. Waiting periods must be based on actual lifecycles and policies, not just an implementation-convenient constant.

Before final disposition, verify:

1. Classification is confirmed and not based solely on a transient source.
2. No valid recovery, merge, or repair holds this scope.
3. Retention or deletion decision matches the data type.
4. Resource scope is explicitly listed, with state and versions still matching.
5. Impacts on replicas, files, and auxiliary systems are identified.
6. Execution authority and outcome recording meet requirements.

If policy requires recoverability before permanent deletion, verify that such a mechanism actually exists with an appropriate window. Do not claim recoverability simply because the system generally has backups; backups may not cover the specific resource or support single-item restore.

Final disposition also needs idempotency and per-part status. For example, deleting metadata while leaving the file behind must not be reported as all data having vanished.

## 16. Audit, post-repair reconciliation, and compensation

Audit should record the broken relationship type, verification basis, manifest, actor, tenant scope, before-and-after versions, and per-step outcomes. There is no need to copy document content or authentication secrets to prove the relationship was repaired.

Distinguishable events include:

```text
ORPHAN_CANDIDATE_DETECTED
ORPHAN_STATUS_CONFIRMED
RESOURCE_PRESERVATION_STARTED
OWNERSHIP_REPAIR_AUTHORIZED
OWNERSHIP_REPAIR_APPLIED
OWNERSHIP_REPAIR_CONFLICTED
OWNERSHIP_REPAIR_COMPENSATED
RESOURCE_DISPOSITION_COMPLETED
```

After repair, reconcile key invariants: resources do not have two current owners outside permitted models, tenants did not change out of scope, read permissions are not broader than planned, derived references reach required states, and inappropriate tokens were not reactivated.

If misassignment is detected, do not run a broad rollback forcing every record back to old values. Resources may have been legitimately updated after the repair. Corrective action must inspect versions, blast radius, current permissions, and options to restrict access when needed.

Audit records both the initial repair and the corrective action, without deleting history to make it appear no mistake ever happened. If data was viewed by someone else, restoring the owner does not automatically revoke knowledge or copies already downloaded.

## 17. Composite scenario: migration leaves missing links

A user loses an MFA device and completes recovery for account A. Previously, the system migrated to a new identity provider. Some documents still reference the old migration identifier, so the user does not see those documents after signing in.

An appropriate workflow may proceed as follows:

1. Support verifies the user is accessing the right account A after recovery, rather than creating a new account merely because documents are missing.
2. Reconciliation inspects authoritative account sources and migration manifests, not just the search index.
3. Affected documents are placed on a review list and protected from automated cleanup within permitted time bounds.
4. The system confirms the relationship between the old identifier and A, checking tenant and permissions for each document group.
5. A repair manifest lists resources and relationship versions; documents belonging to other organizations are not pulled in automatically.
6. Workers apply conditional writes, save outcomes and durable events, then update necessary projections.
7. Reconciliation confirms proper access rights and releases temporary hold states when eligible.

Suppose a document legitimately changes owners between steps 5 and 6. The worker must report a conflict for that document rather than forcing a reassignment from the stale manifest. Repaired and pending documents are recorded separately so the whole batch is not marked complete.

Suppose instead there is only a matching email with no migration basis or authority over the old account. The system lacks eligibility to reassign the documents. Additional verification or a different data-disposition decision per policy may be needed; urgent support needs must not bypass ownership evidence.

## 18. Design mistakes to avoid

| Mistake | Consequence | Appropriate control |
|---|---|---|
| Treating timeout as non-existent owner | Erroneous data deletion or transfer | Maintain undetermined state and reconcile against authoritative source |
| Reassigning owner solely on email match | Data leak when email changes hands | Use stable identifiers and relationship basis |
| Recovery always creates a new account ID | Breaking links to old resources | Keep identifier or use controlled migration |
| Replacing all old IDs with target ID | Corrupting historical actors and relationship semantics | Classify each type of reference |
| Treating quarantine as granting view permission | Requester reads unverified data | Separate preservation from authorization |
| Fixing database while ignoring sharing URLs | Old access paths still leak data | Check impact across all permission-enforcing points |
| Reassigning recovery tokens like ordinary data | Old secrets grant authority to new principals | Handle credentials by dedicated purpose and lifecycle |
| Retries modifying an already-changed resource | Overwriting valid changes or assigning two targets | Versions, conditional writes, and idempotency |
| Quarantine without review deadline | Accumulating abandoned data | Assign accountable owner and handling lifecycle |
| Bulk rollback without checking state | Corrupting post-repair data | Scoped remediation plan and re-verification |

Safe handling of orphaned records starts by verifying whether a link is genuinely broken, then keeping data and access rights within separate boundaries. In account recovery, a link should be restored only when there is solid basis regarding principal, resource, and authority; making data reappear must never come at the cost of putting someone else's data into the wrong account.

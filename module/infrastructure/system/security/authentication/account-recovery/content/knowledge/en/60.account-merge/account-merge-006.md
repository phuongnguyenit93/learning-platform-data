# Merge rollback strategy — Account merge rollback strategy

## 1. Why does account merging require a dedicated rollback strategy?

During recovery, users may create a new account because they cannot access their old account. After verification, the system may support merging data so the user can continue using a unified account. However, mistakenly merging two accounts or merging at an attacker's request can leak data, transfer ownership, and alter login paths for both accounts.

**Merge rollback strategy** is the plan to return the system to a safe state when a merge must be cancelled or reversed. The plan must specify which changes can be reversed, which require compensation, which new data must be preserved, and when full automatic undo is impossible.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the objective is not merely restoring data rows. Identity boundaries, access privileges, passwords, MFA, passkeys, single-use tokens, and issued sessions must be protected. A rollback that succeeds on data yet resurrects a revoked session remains an unsafe outcome.

### End-to-end example

Suppose:

- Account **A** is the old account being recovered.
- Account **B** is the new account the requester wants to continue using.
- Operation **M** transfers some permitted data from A to B, then places A into merged status.

After M completes, the system discovers the evidence linking A to B is invalid. In the meantime, B created a new record and read part of the data originally belonging to A.

Flipping `owner_id` of all data from B back to A is not a valid strategy: it may misroute B's new record to A, fails to address active sessions, and cannot make someone who read the data forget it.

## 2. Distinguishing three error-handling mechanisms

| Mechanism | When applicable? | What can be guaranteed within appropriate scope |
|---|---|---|
| Transaction rollback | Transaction not yet committed and changes reside within the same transaction scope | Cancels uncommitted changes of that transaction |
| Post-commit compensation | Changes persisted or multiple systems executed partially | Executes new actions to reverse or neutralize defined effects |
| Coordinated recovery | Complex generated data, conflicts, or non-reversible effects | Moves accounts to a safe state and handles pieces per workflow |

A database transaction cannot unsend an email, undo a file download by a user, or automatically restore state across every other service. Once beyond transaction scope, "rollback" is typically a sequence of conditional compensating actions.

Do not confuse the following operations with merge rollback:

- **Unlinking a login:** may remove only one sign-in method without separating transferred data.
- **Deleting the target account:** may destroy both original data and new data of that account.
- **Switching the canonical account:** may change only a normalization pointer without restoring privileges or data provenance.
- **Restoring the entire database from backup:** may wipe out valid changes made by many unrelated users.

The strategy must specify which state the system intends to restore and within what bounds, rather than calling every corrective action "undo."

## 3. Defining the target safe state

After rolling back M, objectives typically include:

1. A and B are no longer treated as the same identity merely because M existed.
2. Data transferred by M is returned or quarantined according to recorded provenance.
3. Data created independently by B does not automatically move to A.
4. Potentially affected sessions and recovery rights are invalidated or re-evaluated.
5. No password, MFA, passkey, or contact channel is reactivated solely by restoring an old snapshot.
6. Relevant systems receive the new state and do not replay the old merge job.
7. History clearly reflects the merge operation, rollback reason, and step-by-step outcomes.

A safe state is not necessarily byte-for-byte identical to pre-merge. For example, consumed tokens and revoked sessions must remain invalid even if a pre-merge snapshot recorded them as active.

If unauthorized access already occurred, data rollback is only part of the response. Appropriate incident response actions must be considered, such as restricting access, scoping exposed data, and notifying per applicable procedures. Do not present rollback as proof that security impact has been erased.

## 4. Designing rollback capability before starting the merge

Preparation must happen before operation M. Once data has been moved without recording provenance, it is hard to determine whether a record on B originally belonged to A or was created by B earlier.

A merge plan may contain:

```text
mergeOperationId
sourceAccountId
targetAccountId
tenantBoundary
sourceAccountVersion
targetAccountVersion
policyVersion
approvalReferences
createdAt
rollbackEligibleUntil
affectedResourcesManifest
expectedChanges
compensationPlanVersion
```

`affectedResourcesManifest` describes which resources actually fell within the merge scope and how they were handled. Operation ID M must be attached to related changes or change logs so traceability is preserved.

Necessary information may include previous owner, before-and-after versions, protected snapshot references, resource links, and execution step states. Do not store passwords, recovery codes, raw tokens, or MFA secrets in the manifest just to make rollback convenient.

A snapshot can aid recovery, yet it also creates another copy of sensitive data. Access must be restricted, protected at rest, and given an appropriate retention period. After the plan expires, do not retain copies indefinitely just because they are labeled "rollback backup."

### A rollback window does not guarantee full reversibility

`rollbackEligibleUntil` may serve as the limit permitting automatic rollback under policy. It does not prove every change within that window is reversible. If data has been modified or a subsequent merge occurred, the system may still need to route to coordinated handling.

Conversely, expiration of the automatic window does not mean abandoning an incident. The system can continue supporting investigation and manual recovery under proper authority, with limits clearly communicated.

## 5. Classifying effects to select compensation

| Effect type | Illustrative approach | What to avoid |
|---|---|---|
| Ownership change of a record | Return to previous owner if version and provenance still match | Moving all records currently owned by B to A |
| Copying A's data to B | Identify copies created by M, revoke read access or handle copies per plan | Deleting resources merely because contents look similar |
| Profile merge | Restore per field with provenance and conflict checks | Overwriting the entire profile from an old snapshot |
| Transferring or unioning privileges | Recompute privileges from authoritative source and remove privileges created by M | Retaining combined A and B privileges after separation |
| Routing A to B | Disable mapping or update state by version | Letting old alias continue bypassing source account checks |
| Sessions and recovery rights | Revoke or require re-authentication per impact scope | Reactivating sessions from backup |
| Emails or notifications sent | Send corrections when needed and retain history | Assuming all sent communications can be recalled |
| Jobs in other services | Compensate via dedicated contract, tracking step outcomes | Treating a local commit as system-wide completion |
| Data already read or downloaded by others | Restrict further access and handle incident | Claiming external copies or knowledge have been erased |

Sensitive privileges such as tenant admin roles or organizational representation rights should not be transferred solely from merging user profiles. If policy permits a specific privilege transfer, the rollback plan must specify how to identify and remove that exact transferred privilege.

## 6. State model for merge and rollback operations

An illustrative model:

```mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> Applying: Begin merge
    Applying --> Committed: Merge steps completed
    Applying --> Compensating: Failure after partial changes
    Committed --> RollbackRequested: Rollback requested
    RollbackRequested --> Compensating: Eligible and writes restricted
    RollbackRequested --> RecoveryRequired: Conflicts or investigation needed
    Compensating --> Restored: Recovery invariants satisfied
    Compensating --> RecoveryRequired: Unable to compensate fully
```

If an uncommitted transaction fails, its state may be cancelled without a compensation chain. The diagram above focuses on cases where durable effects already exist.

`Restored` must have an explicit definition of satisfied invariants. If services remain unhandled or data is quarantined, do not report complete rollback solely because the accounts table was updated.

`RecoveryRequired` is a state for coordinating further handling, not permission for the system to reopen both A and B into guessed states. It must clearly establish which accounts and features remain restricted and who is authorized to proceed.

## 7. Rollback sequence after a merge has committed

### Step 1: Authenticate the request and rollback authority

A rollback request may come from a user, an administrator, or an investigation outcome. The initiator must hold authority matching both the data scope and security impact.

Do not use the caller's current control over B as the sole proof that they have authority to decide A's state. If the rollback reason involves identity spoofing, apply verification flows and separation of duties per policy rather than mechanically reusing disputed grounds.

### Step 2: Read the plan and determine actual effects

Read record M, the manifest, and step results. Distinguish resources planned for transfer from resources actually transferred. A step dispatched via a queue might not have run yet; a step reporting timeout might already have committed at the target service.

If state is unknown, query by operation ID before re-sending or compensating. Do not treat a missing response as proof no change occurred.

### Step 3: Restrict writes and stop stale jobs from continuing

Set appropriate state so sensitive write paths stop mutating the resource set during separation. The restriction scope should match the operation rather than locking unrelated accounts by default.

Workers and write paths must check the operation's version or fencing token. Merely cancelling a job in the queue UI is insufficient, because a worker may already have dequeued and started running it.

### Step 4: Handle affected sessions and recovery rights

Invalidate or restrict capabilities that could permit cross-access between A and B. Identify which sessions, tokens, and recovery rights were created by M or relied on mappings created by M.

You cannot merely flip data and let current sessions continue with stale cached permissions. Access paths must recognize current account state and security version per system design.

### Step 5: Compensate data by provenance and version

Execute each defined action with preconditions and persisted results. If a resource changed unexpectedly, do not blindly overwrite; route the resource to the conflict resolution branch.

### Step 6: Synchronize services and verify invariants

Confirm account mappings, permissions, data read access, and pending tasks align with the restored state. Track steps requiring confirmation from other services before considering the process complete.

### Step 7: Reopen usage rights based on fresh basis

Return A or B to login-enabled status only after safety conditions are satisfied. When needed, the user must re-verify and set up factors through a controlled recovery flow.

Record results, notify appropriately, and lift operation restrictions within the defined scope. Do not mark the process complete if capabilities remain that can access the wrong data.

## 8. Preserving new data and resolving conflicts

Suppose M transferred document `document-10` from A to B. Afterward, B modified the document's content. Rollback faces at least two distinct questions:

1. Who has ownership or read access to the document after separation?
2. Which content edits are kept, quarantined, or restored?

Restoring the owner does not automatically answer the content question. If the editor has not been established as legitimate for A, do not automatically apply those edits to A's data. Conversely, deleting all new edits can also destroy valid data.

A mechanism may use the original copy, post-merge version, and change history to classify:

```text
Only owner changed by M, no subsequent edits
    → owner can be returned under defined conditions

Content modified after M
    → version handling or conflict quarantine required

New resource created independently by B
    → do not automatically move to A

Resource deleted or transferred onward elsewhere
    → inspect history and handle per resource type
```

For records with parent–child relationships, rolling back individual rows independently can create broken links. Dependency order and integrity rules must be determined. Comments, attachments, or sharing permissions may need handling alongside the root resource.

If B has subsequently merged into C, do not apply a plan reversing M as though B were still in the state right after M. The system must detect this dependency and process under a new plan or escalate to coordinated recovery.

## 9. Conditional update illustration

Suppose the system stores a journal for resources whose owner changed:

```text
mergeOperationId = M
resourceId = document-10
previousOwnerId = A
appliedOwnerId = B
versionAfterMerge = 8
```

An illustrative update for the case with no post-merge edits:

```sql
UPDATE document
SET owner_account_id = :previous_owner_id,
    version = version + 1
WHERE document_id = :resource_id
  AND owner_account_id = :applied_owner_id
  AND version = :version_after_merge;
```

Parameters must be drawn from the scope-verified operation journal, never taken directly from the client to arbitrarily switch owners. Beyond the illustrative conditions, production systems must apply tenant constraints and appropriate authorization checks.

If affected rows equals 0, do not conclude the resource is already restored. It may have been processed in a prior run, changed version, changed owner, or no longer exist. Read the stored step result and current state to classify.

Within the same appropriate transaction, persist the compensation step outcome alongside the resource change. Updating the owner first and marking completion in a separate operation risks leaving retries to mishandle things if the application stops between steps.

This SQL does not by itself resolve content history, resource relationships, caches, or permissions in other services. It illustrates the principle: reverse a change only when current conditions still match the plan's assumptions.

## 10. Idempotency and concurrency control

A compensation step requires a stable identifier, for example:

```text
(rollbackOperationId, compensationStepId, resourceId)
```

When receiving the same step again, the system must know whether it has not run, succeeded, or has an unknown outcome. Do not grant extra permissions, duplicate copies, or flip ownership back and forth merely because a job was redelivered.

An illustrative handling skeleton:

```text
compensate(step):
    verify operation, scope, and fencing version
    if step already succeeded:
        return recorded result

    begin appropriate transaction:
        check or lock operation state
        check step not yet processed
        check resource preconditions
        apply conditional compensating change
        write step result and outbox event
    commit
```

Operations on A and B must follow consistent lock ordering or version control mechanisms. They must also prevent another workflow from continuing to merge, alter permissions, or recover accounts on the same scope without detecting the active operation.

An expired worker lease does not prove the old worker stopped. If the system uses leases to pick a worker, add a mechanism making old workers' commands rejected, such as checking a fencing version at the data write layer.

For resources owned by other services, the target service must accept the operation ID and enforce its own retry contract. Without support for compensation or outcome lookup, full automatic rollback cannot be promised by an external orchestrator.

## 11. Passwords, MFA, passkeys, and tokens are not ordinary profile data

### Do not mechanically restore secrets or invalidated states

Suppose before M there was an unused recovery token. After M the token was consumed or revoked. When rolling back A's data, that token must not return to usable status merely because an old snapshot recorded `unused`.

The same principle applies to recovery codes, password reset links, and factor enrollment grants. Consumption or revocation history is a security constraint, not a field to rewind arbitrarily.

### Do not implicitly merge or reverse factor bindings

Passwords, MFA, and passkey credentials must have explicit subjects and scopes. Profile rollback does not automatically permit migrating credentials from B to A or reactivating a revoked factor.

If the strategy uses snapshots to restore server-side credential records, verify whether that credential is still permitted for use. Regaining a record does not prove the secret remains safe. For passkeys, the system cannot retrieve the device's private key solely by restoring server records; do not design rollback around that assumption.

When a takeover-driven merge is suspected, independently verified recovery or factor re-enrollment may be required. Do not use the very factor added through the disputed merge operation to prove authority to reopen both accounts.

### Security versions must not move backward

If a security epoch or security version is used to invalidate sessions, enforce the rule of incrementing versions on sensitive state changes. Do not restore old values from snapshots, as doing so could make prior sessions match acceptance criteria again.

Likewise, rollback does not refresh expiration of approvals or tokens. Granting fresh authority requires going through a fresh policy decision with its own basis and expiration.

## 12. Account mappings, sessions, and caches

Some systems merge by keeping A and adding a mapping `A → B`. This is an identity change that can affect every service reading the mapping, not just the profile UI.

During rollback, examine:

- Do endpoints still automatically redirect from A to B?
- How are sessions carrying subject A or B being interpreted?
- Do precomputed permissions or caches contain the union of both accounts' permissions?
- Do already-issued tokens or links rely on the old mapping?
- Could an old worker recreate the mapping after rollback?

Do not alter the subject of an issued token by mutating profile data and treating the token as having switched identity. Authentication and authorization paths must detect tokens or sessions no longer matching current state.

Clearing a cache is an operational step, not proof that every access point has applied the new state. Sensitive actions should check authoritative state sources or security versions per system design. Until it can be confirmed a component blocks legacy access, retain appropriate restrictions rather than declaring a completely safe rollback.

## 13. External effects and limits of rollback

A merge operation may trigger emails, support tool updates, search indexes, billing systems, or permissions in other services. Each effect must be classified as reversible, compensatable, or post-facto mitigation only.

For instance, revoking read access to a file in the primary service does not delete copies already downloaded. Sending a correction email does not reliably recall the prior email. Reassigning owner in the application does not automatically adjust a transaction already recorded by a billing system.

For effects with independent transactional or business semantics, execute adjustment actions per that system's contract. Do not erase transaction history to make a data snapshot look like pre-merge.

An outbox helps reliably emit compensation requests from the source. It does not guarantee the target service will always accept or complete them. The orchestrator must track outcomes, perform bounded retries per workflow, and transition unresolved errors into an explicit state.

User notifications must reflect real limits: within what scope data was separated, which accounts remain restricted, and what verification steps come next. Avoid "fully restored" messaging while still awaiting confirmation from other systems.

## 14. Logs and criteria to declare completion

History must link the original merge operation with the rollback request, approver, reason, compensation plan, and step-by-step results.

Illustrative events:

```text
ACCOUNT_MERGE_COMMITTED
MERGE_ROLLBACK_REQUESTED
MERGE_WRITES_RESTRICTED
MERGE_COMPENSATION_STEP_COMPLETED
MERGE_COMPENSATION_CONFLICT_DETECTED
MERGE_SECURITY_ACCESS_REVOKED
MERGE_ROLLBACK_COMPLETED
MERGE_MANUAL_RECOVERY_REQUIRED
```

Do not log raw tokens, passwords, or identity documents into events. References to sensitive data require proper access control; the rollback journal itself must also be protected because it describes relationships between accounts.

Before declaring completion, the system needs grounds for committed invariants, such as:

- Identity mappings created by M have been disabled or replaced with the correct state.
- All resources within automatic scope have been restored or handled per plan, with no undeclared conflicts.
- Independent new data was neither misrouted nor lost.
- Affected permissions, sessions, and tokens no longer permit out-of-scope access.
- Old workers cannot reapply the merge command with an invalidated version.
- External effects required by completion criteria have been confirmed.

If policy permits ending a phase with quarantined resources, status and reports must state that scope explicitly. Do not mark a step "succeeded" to hide parts that could not be rolled back.

## 15. Scenarios requiring explicit design

The following scenarios illustrate desired behavior, not reports of executed system tests:

| Scenario | Appropriate behavior |
|---|---|
| Pre-commit failure within one transaction | Cancel uncommitted changes within transaction scope |
| One service transferred data, another has not run | Use step-by-step results to compensate or continue coordinated handling |
| Old merge worker runs during rollback | Command blocked by current state or fencing version |
| Compensation job delivered twice | Return stored result; do not flip owner a second time |
| Resource modified post-merge | Detect conflict; do not overwrite blindly |
| B created new data post-merge | Preserve proper provenance; do not auto-return new data to A |
| B subsequently merged into C | Detect dependency and require an appropriate recovery plan |
| Used token appears unused in snapshot | Preserve invalidated status; disallow replay |
| Old session still cached in another service | Retain necessary access restrictions and confirm invalidation mechanism |
| Someone already downloaded A's data via B | Handle data exposure scope; do not claim consequences are erased |
| Insufficient journal remaining to determine origin | Do not guess how to split; route to coordinated recovery |

The biggest mistake is treating rollback as reverse-copying every field from a snapshot. Account merging changes both data and trust relationships; the rollback strategy must handle both together, preserving valid new data without resurrecting invalidated permissions.

An executable plan starts from a pre-merge manifest, tracks provenance during merge, and defines boundaries upfront. When errors are discovered, the system must prioritize a safe access state, perform conditional compensation, and accurately report which parts were restored.

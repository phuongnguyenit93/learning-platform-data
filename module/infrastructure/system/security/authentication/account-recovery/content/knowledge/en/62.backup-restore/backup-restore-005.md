# Restore replay protection

## 1. Why can a restore revive old access privileges?

A backup records a state that existed in the past. When bringing that state back into the system, changes occurring after the backup timestamp can disappear from the restored data. For ordinary data, this might mean losing an edit. For security data, it can mean reviving a revoked privilege.

For example, a recovery token is created at 09:00, included in a backup at 09:02, and used at 09:05. If that backup is restored at 09:08, the `usedAt` flag may revert to empty. The token is still within its validity period, so a checker looking only at restored data could accept it a second time.

**Restore replay protection** is the set of mechanisms preventing restoration of old state from causing old commands, tokens, evidence, or access privileges to be reused unintentionally. This mechanism must protect against both executing a duplicate restore command and re-triggering security side effects after restoration.

In account recovery, the critical requirement is: restoring data must not automatically restore the validity of every session, authentication factor, approval decision, and recovery link that once existed in that data.

## 2. Types of replay to distinguish

| Replay type | Example | Risk |
| --- | --- | --- |
| Repeated restore command | Operator resends the same request after a timeout | Applying a snapshot twice or overwriting newer data |
| Rollback of one-time state | A used token becomes unused again | Performing recovery an additional time |
| Restoring old sessions | Revoked sessions or refresh tokens reappear | Holders of old sessions regain access |
| Restoring old credentials | Changed password hash or MFA reverts to an old version | Previously compromised secrets are accepted on login |
| Replaying background work | Old queue, outbox, or jobs get read again | Resending links, executing decisions, or changing state again |
| Replaying approvals | An old approval looks unused again | Permitting an operation no longer matching content or timing |

These types are related but are not solved by a single shared flag. Idempotency of the restore command does not automatically stop old tokens from being reused. Revoking sessions after restore also does not automatically stop new logins using a restored old password.

## 3. Backup signatures and encryption are not enough to prevent rollback

A backup with a valid signature can prove its contents match what the holder of the signing key produced. Encryption can protect the confidentiality of the backup. Neither by itself proves it is the current security state or a safe state to activate.

An old snapshot can still have a valid signature while containing unused tokens, unrevoked sessions, and privileges deleted afterward. Picking the newest copy visible in a directory is also not an adequate control if the listing or metadata can be rolled back with the system.

Restore must additionally answer:

- Which snapshot and which object versions are authorized for use?
- What scope is being restored, into which environment?
- Which security changes after the snapshot must remain in force?
- Which source provides current state that restore must not overwrite?
- Which conditions must be met before reopening data reads, login, and sensitive operations?

The snapshot's hash or signature is one input to the decision, not the entire decision.

## 4. Establish security invariants before designing

A design can start from the following invariants:

1. Tokens or evidence from an old security context must not automatically become valid in the new context.
2. Active revocations are not lost merely because an old data store is restored.
3. No new privileges are issued based on unreconciled old credentials or approvals.
4. Restore commands bind to a specific snapshot, environment, scope, and plan.
5. A processing retry does not automatically produce another business state change.
6. Old jobs must be checked where side effects execute, not only in the orchestrator.
7. When mandatory security state cannot be verified, the system does not reopen related operations.

These invariants help avoid a solution that only handles tokens in the recovery table while overlooking refresh tokens, link-sending jobs, or rolled-back passwords.

## 5. Separate the restore domain from anti-rollback state

If used flags, revocation lists, security version numbers, and business data all sit in the same snapshot and get restored together, everything can travel back to the past. The system needs an anti-rollback state source with a boundary distinct from the restored scope.

This source may be a control plane, a security state store, or a service with suitable independent protections. What matters is not the technology name, but the contract:

- Restoring application data must not automatically downgrade state in this source.
- Write access is restricted and audited.
- Incident handling for this source itself is explicitly defined.
- Components issuing and checking privileges actually consult that state.

| State | Purpose | Risk if restored together with old data |
| --- | --- | --- |
| Restore operation registry | Identify commands received, running, or completed | The same command may be treated as new |
| Current security generation | Distinguish old privileges from currently accepted context | Old tokens match the context again |
| Credential or revocation authority | Keep replacement and revocation decisions in force | Old secrets can be reused |
| Fencing state | Prevent old workers from continuing to cause side effects | Pre-restore workers still write data |

An "external" store that is restored simultaneously from the same point without additional controls does not create anti-rollback capability. Both operational procedures and operator permissions must be considered, not just server placement.

If no trustworthy current state source remains, an authorized security re-establishment procedure with explicit scope and controls is required. Never default to treating the oldest readable state as correct.

## 6. Security generations to invalidate old privileges

A commonly useful technique is binding short-lived credentials to a **security generation** managed by a trusted source. Before reopening the system after restore, create or activate a new generation for the affected scope.

For example, a token or session record can reference:

```text
subjectReference
purpose
audience
securityGeneration
issuedAt
expiresAt
tokenIdentifier
```

The server accepts it only when the privilege's generation matches the current generation for the exact scope, in addition to other checks such as signature, purpose, expiration, and one-time state.

Two representations must be distinguished:

- **Monotonic generation number:** must be guaranteed never to be downgraded or reused on restore.
- **Fresh, non-reused generation identifier:** can be equality-matched against the active generation; no ordering comparison is needed on the identifier.

Do not increment a number stored solely in the newly restored database and assume rollback protection is achieved. That value could collide with a generation already used after the snapshot. The managing source must guarantee old contexts are never reactivated unintentionally.

Generations can apply at the service, tenant, or account level depending on restore scope and architecture. Narrow scope reduces disruption but requires accurate check routing. Broad scope is simpler but may force many users to log in again. This is an architectural choice that must be decided upfront.

## 7. Generations do not replace all checks

A new generation rejects old sessions or tokens if every verification point checks it properly. It does not automatically make restored credential data accurate.

Suppose a user changed their password from P1 to P2 after the snapshot. The snapshot contains P1's hash. After restore, if the login service still checks P1 and then issues tokens under the new generation, someone knowing P1 can still log in. A new generation only protects against old tokens, not against issuing new tokens on invalid grounds.

Therefore, separate:

1. **Checking issued privileges:** may existing tokens, sessions, and proofs continue to be used?
2. **Checking grounds for new issuance:** which passwords, authentication factors, account states, and approvals are trusted right now?

Before allowing logins or new recoveries, the system must reconcile credentials against the current authoritative source, apply security changes recorded after the snapshot, or require re-verification through a defined secure workflow.

Do not use an old factor suspected of rollback as the sole proof to reactivate an account. For MFA/passkeys and other factors, determine which were revoked or replaced; do not automatically turn every record from backup into an active enrollment.

## 8. One-time tokens: must protect against both rollback and races

A recovery token must check at least purpose, audience, expiration, security context, and consumption state. After restore, the verifier must also know whether consumption state was rolled back into the past.

Options may include:

- Invalidating all tokens belonging to old generations in the affected scope.
- Maintaining a consumption ledger or revocation state that is anti-rollback by design.
- Combining both approaches if selective scope and reconciliation capability are needed.

Token expiration is a bounding layer, not a substitute for this mechanism. A restored token may still be unexpired. Time must be evaluated from a trusted current time source, not from a clock or time state pulled back to the snapshot timestamp.

Pseudocode illustrating check conditions:

```java
RecoveryResult consumeRecoveryToken(TokenInput input) {
    ValidatedToken token = tokenValidator.verifyFormatAndAuthenticity(input);
    SecurityContext context = securityAuthority.requireCurrentContext(token.scope());

    require(context.allowsRecoveryExecution());
    require(token.generation().equals(context.generation()));
    require(token.hasExpectedPurposeAndAudience());
    require(token.isValidAt(trustedClock.now()));

    return transaction.run(() -> {
        RecoveryRecord record = recoveryRecords.lock(token.reference());
        require(record.matches(token));
        require(record.isUnused());
        require(record.caseVersion() == token.expectedCaseVersion());

        // Execution mechanism must ensure context has not been fenced or replaced.
        executionFence.requireCurrentAtCommit(context);
        record.markConsumed(trustedClock.now());
        RecoveryResult result = recovery.applyAuthorizedTransition(record);
        outbox.recordTokenConsumedAndTransition(record, result);
        return result;
    });
}
```

This is a control model, not complete implementation code. Reading the context before the transaction and comparing once does not by itself prevent races against generation changes. Fencing or an atomic decision point aligned with where side effects take place is needed.

Similarly, token consumption and recovery state transitions must be coordinated safely. If using a consumption ledger in a different service, design reservation states, retries, and unknown outcomes; never assume two data stores share a single transaction.

## 9. Restore commands must be scoped and idempotent

The restore command itself is a privileged operation. A valid request must be bound to:

```text
restoreOperationId
requestingActorReference
targetEnvironment
targetScope
backupObjectReference
backupObjectVersion
snapshotDigest
restorePlanDigest
approvalReferences
expectedControlPlaneVersion
createdAt
expiresAt
```

Do not use only a filename like `latest-backup` because the underlying object can change. Identify the actual snapshot version that was inspected and approved.

Idempotency requires a key and content fingerprint. If the same operation ID is resent with a different snapshot or scope, the system must reject the conflict. If the command has already completed, return the stored status per the caller's permissions instead of executing again.

An operation left in a running state after a worker failure should be resumed or reconciled under the same workflow. Never delete the operation record and recreate it to bypass duplicate checks.

The operation ledger must sit outside state that the command itself can roll back, or have equivalent protection. If restoring erases the record that a command already ran, deduplication loses its basis.

## 10. Close gates, fence old workers, and reopen in phases

During restoration, users and old workers must not continue executing operations on state being replaced. Write paths, token issuance paths, and sensitive side-effecting consumers may need to be closed.

An illustrative flow:

```mermaid
flowchart TD
    A[Receive and record authorized restore command] --> B[Close gates and fence affected scope]
    B --> C[Stop or isolate workers, queues, and privilege issuers]
    C --> D[Restore identified snapshot into controlled zone]
    D --> E[Reconcile credentials, revocations, and current security state]
    E --> F[Establish new generation and execution constraints]
    F --> G[Classify restored jobs, outbox, and approvals]
    G --> H{Ready for activation?}
    H -->|Not yet| I[Keep restricted and resolve unknowns]
    H -->|Ready| J[Reopen for confirmed scope]
```

Control gates should not be merely a flag inside the database being restored. If the snapshot sets that flag back to `OPEN`, the system could reopen before reconciliation completes. The control plane or deployment mechanism must retain appropriate independent activation authority.

Fencing is stronger than sending a "please stop" notification. An old worker may be disconnected, miss the message, or hold commands in memory. Destinations accepting writes or executing side effects must reject stale execution contexts per the designed mechanism.

If the system uses generation or revocation caches, handle cache lag before reopening. Emitting an invalidation event does not guarantee every validator has applied it; activation criteria must reflect the consistency level the system requires.

## 11. Do not replay queues, outboxes, and old jobs blindly

A snapshot may contain an outbox event sent after backup time but not yet marked sent in that snapshot. On restore, a relay could resend it. Separate queues can also hold old commands while the database reverts to a different state.

Each job must be classified by purpose:

| Job | How to evaluate after restore |
| --- | --- |
| Rebuild a search index | Can rerun if it only builds projections and does not expand privileges |
| Send email containing recovery link | Do not auto-resend old secrets; check purpose, generation, and case status |
| Execute approval to replace MFA | Re-verify proposal, permissions, expiration, and current context |
| Revoke session | Avoid letting old replays overwrite or weaken newer revocation state |
| Migrate account data | Reconcile outcomes and idempotency step by step |

A consumer should not trust a command simply because it came from an internal queue. Commands need scope, version, security context, and information for the executor to verify current state.

Pre-restore events may still need to be retained for audit. Retaining for investigation does not mean feeding them back into business consumers to execute side effects again. Replay for analysis and replay for execution must have a clear boundary.

Error or dead-letter queues also require attention. An operator pushing all old messages back into a queue after restore can reactivate disabled operations even if the main path was protected.

## 12. Approvals and identity proofing evidence after restore

An approval may have been used, expired, or no longer match the proposal contents. An old snapshot can make those states vanish.

Before reusing an approval or proofing result, the system must confirm:

- Correct case, target account, and purpose.
- Correct proposal version and content digest.
- Expiration and usage state still valid per current source.
- Reviewer had authority at decision time per policy.
- No newer rejection, hold, or revocation applies.
- Evidence can still be trusted after the incident that led to restore.

If unable to confirm, it may be necessary to cancel pending recovery rounds and restart with an authorized verification flow. Never infer "approved in backup" means a new token may be issued now.

In particular, issuing a new token in the new generation based on a rolled-back old approval is still an issuance flaw. Token replay protection at endpoints does not fix this flaw if the token issuer trusted invalid grounds.

## 13. Credentials, keys, and revocation state

A restore plan must inventory which security data types actually reside in the backup:

- Password hashes and password change metadata.
- MFA/passkey enrollments and active state.
- Sessions, refresh tokens, and trusted device info.
- Recovery codes, recovery tokens, and consumption state.
- Signing key references, decryption keys, and key invalidation state.
- Roles, memberships, and privilege revocation decisions.

If an old signing key reappears or key trust state is rolled back, the system can accept tokens current policy no longer permits. Key acceptance state must be reconciled against an authoritative source; reading a key from backup is not a reason to activate it.

Not every restore requires rotating all keys. Decisions depend on incident scope, key exposure risk, and policy. What is mandatory by design is never automatically reversing active revocation or replacement decisions.

For user credentials, it may be necessary to keep current security data outside the business restore scope, reapply trusted change history, or place accounts into a re-verification-required state. Each option has its own limits and data requirements; no single generation flag replaces every step.

## 14. Two consecutive restores and rollback of the protection mechanism itself

Suppose the first restore transitions from generation G7 to G8. Later, another restore occurs from an even older snapshot. If the workflow takes the generation in the snapshot and adds one, it could recreate G7 or G8 which were already used.

The generation management source must prevent unintended reuse. For monotonic numbers, ensure new values exceed the watermark already accepted in the anti-rollback source. For fresh generation identifiers, ensure uniqueness and accept only the currently active identifier for that scope.

Similarly, the operation ledger, revocation state, and fencing must not be downgraded when restoring the control plane. Restoring those components must address a distinct trust domain and recoverability model, not mechanically copy the business data mechanism.

If current authoritative sources are lost or conflicting, the right state may be ineligible to reopen yet. Privileges and contexts must be re-established through authorized procedures, rather than arbitrarily picking a copy and claiming all revocations remain intact.

## 15. Timeline illustrating a revived token

| Time | Event | Related state |
| --- | --- | --- |
| T0 | Token R issued under G7 | Token unused, valid expiration |
| T1 | Snapshot S created | Snapshot contains unused R |
| T2 | R consumed, password changed | R no longer usable; old credential replaced |
| T3 | System suffers outage | Needs data restore from S |
| T4 | Restored within closed scope | Database may again contain unused R and old credential |
| T5 | Security reconciled, G8 established | R under G7 rejected; new login grounds also handled |
| T6 | Reopened after meeting conditions | Only current privileges and grounds accepted |

If only G8 is added at T5 while ignoring the old credential, someone knowing the old password can log in and obtain a new token under G8. If only the credential is fixed while ignoring token R, someone holding R can rerun recovery. Both old-privilege verification paths and new-privilege issuance paths must be protected.

If a worker from before T3 still holds an MFA-change command in memory, that command's generation or fence must be checked where side effects execute. Closing the UI at T4 does not automatically stop that worker.

## 16. Audit and post-restore reconciliation

Audits must distinguish the restore command, execution attempts, and the moment a new security context is activated. Illustrative events include:

```text
RESTORE_COMMAND_ACCEPTED
RESTORE_SCOPE_FENCED
RESTORE_SNAPSHOT_APPLIED
RESTORE_SECURITY_RECONCILIATION_RECORDED
SECURITY_GENERATION_ACTIVATED
RESTORE_WORK_ITEM_QUARANTINED
RESTORE_SCOPE_REOPENED
STALE_SECURITY_CONTEXT_REJECTED
```

Useful fields include operation reference, snapshot reference and version, target scope, authoritative actor, approval reference, old and new generations, component-level results, and remaining unknown states.

Never log raw tokens, recovery codes, cookies, or credential secrets in audit records. Event identifiers and plan references must not be usable as access grants.

Reconciliation can verify that old tokens are rejected by context, no issuance paths use unconfirmed security data, old jobs are classified, and revocation states are enforced where required. A report that a snapshot unpacked cleanly does not prove any of these.

Rejections of stale contexts may spike immediately after restore due to legitimate client or worker retries. This is a signal to observe in context, not automatic proof of an attack. Expected retries must be distinguished from deliberate replay patterns.

## 17. Limitations that must be explicitly designed

Replay protection relies on assumptions that must be controlled in operations:

- All sensitive privilege verification points enforce generations or an equivalent mechanism.
- The control plane and revocation sources are not rolled back with the data domain without a dedicated procedure.
- Caches and long-lived connections are handled within acceptable lag bounds.
- Workers, consumers, and external services have execution boundaries sufficient to block old contexts.
- Time, policies, and credential data are reconciled before granting new privileges.
- Side effects that occurred before gate closure are identified and handled separately.

A fence cannot undo a side effect committed beforehand. If an email containing a secret was already sent or data was already downloaded, respond to the actual impact rather than just incrementing the generation.

Similarly, do not promise "exactly once" across an entire multi-system restore just because an idempotency key exists. The design must describe durable states, retryable steps, how results are determined, and which parts require reconciliation when responses are lost.

## 18. Common mistakes

| Mistake | Why dangerous? | Appropriate design direction |
| --- | --- | --- |
| Signed backup activated immediately | Integrity does not prove latest security state | Reconcile state and control activation |
| `usedAt` flag inside snapshot treated as sufficient | Restore can erase the used state | New generation or anti-rollback consumption ledger |
| Only waiting for token expiration | Recovery tokens may still be unexpired | Check context, purpose, and consumption state |
| Incrementing generation inside the restored database | Can reuse contexts that were once valid | Managing source outside rollback scope |
| Revoking sessions while trusting old passwords | Attackers log in fresh and obtain new privileges | Reconcile issuance grounds, not only issued tokens |
| Gate-open flag inside the snapshot | Restore can automatically reopen the system too early | Control gates at an appropriate independent boundary |
| Stopping workers via notification | Workers missing the message still cause side effects | Fencing checked at the execution point |
| Requeuing the entire old outbox | Old commands and links execute again | Classify jobs, check context and idempotency |
| Old approval issuing a new G token | Valid new token issued on invalid grounds | Re-verify approval version, state, and authority |
| Restore registry also rolled back | Same command accepted again as new | Protect operation state outside its rollback domain |

Restore replay protection must preserve the distinction between past data and currently accepted privileges. In account recovery, a safe restore must protect old tokens, new-privilege issuance grounds, and pending jobs, then reopen only scopes reconciled against the current security context.

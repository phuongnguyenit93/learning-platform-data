# Distributed lock strategy

## 1. Why does recovery need to coordinate concurrent operations?

An account recovery request can be processed by multiple instances or workers. A user might open two tabs, a client might retry after a timeout, and a queue might deliver the same command multiple times. At the same time, a support agent might cancel the case or another system might revoke that account's sessions.

If operations are not coordinated, two requests may both see an unused token and both change the credential. An old worker may also keep writing after a new worker has taken over the work.

**Distributed lock strategy** is how to choose the scope, management location, and lifecycle of exclusive execution rights across different processes. In account recovery, this strategy must serve invariants such as using an execution grant only once, not overwriting a new credential with an old command, and not ignoring valid cancellations or revocations.

A lock does not by itself prove the caller is the account owner. Nor does it make an expired token valid. A lock is only one component of concurrency design, alongside authorization, transactions, versioning, and idempotency.

## 2. Start from invariants, not from a locking service

Before choosing technology, determine which races truly must not both succeed.

| Scenario | Invariant to protect |
|---|---|
| Two requests use the same recovery token | A single-use grant does not produce two out-of-scope changes |
| Two cases change the same factor | Final outcome is not overwritten by a stale command violating policy |
| Execution competes with cancellation | Clear decision point exists for whether the command is still permitted |
| Worker loses lease and keeps running | Worker without authority must not write outside contract |
| Retry after credential already changed | Return old operation result or reconcile; do not execute again |
| Merge or migration competes with recovery | Operations remain bound to correct subject, scope, and version |

Not all work on the same account must share the same long-lived lock. Status display, sending notifications, and updating projections can have separate mechanisms. However, operations affecting the same security invariant must meet at an authoritative control point.

For instance, locking by token only prevents two requests from using the same token if the mechanism is enforced properly. It does not prevent two different tokens from two cases from both changing a password. If policy requires serializing both, token scope is too narrow.

## 3. Distinguish layers of control

| Mechanism | Primarily solves | Does not solve by itself |
|---|---|---|
| Lock | Limits concurrent operations within a given scope and lifecycle | Caller permissions or token validity |
| Transaction | Atomicity within supported data boundaries | Effects across all external services |
| Conditional update or CAS | Writes only when version or state still matches | Whether the approval has the right content |
| Idempotency | Identifies the same command to avoid creating extra effects | Two different commands conflicting |
| One-time consumption | Ensures a grant is used per rules | All races on the same account |
| Fencing | Prevents old execution contexts from writing per receiver contract | Automatically revoking an already-committed effect |

A safe implementation usually combines multiple layers. For instance, a distributed lease reduces two workers processing the same job; a transaction at the credential service still checks account version, consumes the grant, and stores the operation result atomically.

A lease should not be treated as a reason to drop conditions at the write path. Disconnections, paused processes, or renewal failures can make the assumption "only one worker is running" false.

## 4. Choose an authoritative decision point

If credential changes, execution grant consumption, and operation storage reside in the same database, row locks or conditional updates are usually the direct way to protect the commit point.

In that model, multiple application instances are still coordinated through the same data source. Adding a separate distributed lock service is not necessarily required just because the application has multiple instances.

If the workflow spans multiple services, a lease may be used to coordinate workers, but each effect-owning service must enforce the contract on its own side. Holding a lock in the coordinator does not create a transaction spanning the identity service, session service, and notification provider.

An easy-to-follow division is:

```text
Work coordination:
    lease or job claim authority

Credential change decision:
    transaction, version, and execution authority at the credential-owning service

Next-step coordination:
    identified operations, durable events, and reconcilable results
```

Each layer needs clear responsibilities. If the coordination lock is only an operational optimization, losing the lock must not break correctness at the credential layer. If a lock is a mandatory safety condition, the system must reject the operation when holding the lock cannot be proven per contract.

## 5. Lock scope and identifiers

Locks should bind to stable invariant resources or domains, not mutable attributes like email or display name.

An illustrative identifier format:

```text
environment / authority-domain / resource-kind / stable-subject-reference
```

Parts must be resolved server-side from authoritative data. Do not allow clients to arbitrarily pick a different lock key to bypass the lock protecting the same resource.

### 5.1. Locking by account or security subject

Appropriate when recovery actions can affect the same credential, security version, or session set. It helps different types of operations meet at the same guard.

However, do not use tenant as the sole scope if credentials are shared identity-wide. A person belonging to tenants A and B could have two different cases affecting the same underlying credential. Two locks `A/account` and `B/account` will not exclude each other if they actually need to protect the same object.

### 5.2. Locking by case or operation

Appropriate to prevent two workers from concurrently processing one step of a case. It does not replace locks or conditions at the final resource if different cases can conflict.

### 5.3. Tenant-wide or system-wide locks

Overly broad scope can allow an attacked account to bottleneck recovery for many users. Only use when the invariant truly sits at that scope and operational impact has been evaluated. Do not lock an entire tenant just because constructing the key is easier.

## 6. Lock ownership and conditional release

A lease-style lock needs to identify the ownership turn, not just hold a boolean `locked=true`.

Illustrative handle:

```text
lockReference
ownerToken
fencingToken
acquiredAt
leaseDeadline
boundOperationReference
```

`ownerToken` distinguishes lock-holding turns. It can be an unpredictable system-generated value and appropriately protected if it can be used to renew or release the lock. Do not use a fixed worker name for every acquisition.

Release must atomically verify that current ownership still matches `ownerToken`. A split read-then-delete sequence can unfold as follows:

1. Worker A reads that it is still the owner.
2. A's lease expires and worker B acquires a new lock.
3. A sends delete, accidentally deleting B's lock.

Thus, a conditional release operation at the lock manager is required, not `get`, in-app comparison, and arbitrary `delete`. Renewal must also have corresponding ownership verification.

A worker receiving a failed release response should not force-delete to "clean up the lock." The failure may be evidence that ownership has changed.

## 7. An expired lease does not mean the worker stopped

A lease is a time-bounded lock hold. A process can pause, lose network connectivity, or run slower than expected. Meanwhile, the lock source may let another worker take over.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lease manager
    participant B as Worker B
    participant S as Credential writer
    A->>L: Acquire lease turn 41
    Note over A: Paused or disconnected
    L-->>B: Grant new turn after old lease expires
    B->>S: Send command with new turn
    Note over A: Resumes running unaware of lost lease
    A->>S: Send stale command
    S-->>A: Block if old context is no longer accepted
```

If the write path cannot verify current execution authority, both A and B can write. The lock source showing only one owner at any moment does not prove only one process is causing effects.

Workers should stop work when they learn a lease is lost, but that is cooperative behavior. To guard against slow workers or lost notifications, controls are needed at the write receiver.

Do not rely solely on a worker's local clock as proof of a lease. Processes can observe inaccurate time or be delayed between checking and writing. The contract must define where validity is decided and at what point.

## 8. Fencing tokens: benefits and limits

Fencing typically uses an execution generation or sequence number issued by an authoritative source. The write path retains the accepted watermark and rejects lower contexts using an appropriate atomic mechanism.

For example, after the write path has accepted turn 42, a command from turn 41 must not be permitted to overwrite the new outcome. The turn number is not user authorization; authorization and content verification must still be performed.

A fencing token is only useful when:

- Issued under a contract guaranteeing the required ordering or generation.
- Bound to the right resource domain.
- Not unintentionally reused after incidents or restores.
- Checked by the effect-performing party alongside the protected change.
- Backed by clear rules for repeated commands within the same turn.

Merely checking "not less than seen watermark" has an important limitation: if turn 42 was just issued but has not yet reached the write path, that writer may not yet know to reject 41. This mechanism does not automatically ensure every command from 41 is blocked at the exact instant the lease expires.

If the requirement is that old authority invalidation takes effect when a new turn is issued or at a specific commit point, sufficiently strong coordination is needed: for instance, the write path participates in activating the new execution authority, or execution authority is managed alongside an authoritative guard at the write path. Do not claim stronger guarantees than the protocol actually provides.

Even with matching tokens, arbitrary payloads must not all be allowed to rewrite freely. Repeated commands must match the bound operation and digest; multiple actions within the same turn require a separate contract.

## 9. Keep locked sections short and bounded

Do not hold locks while users read instructions, enter OTPs, provide documents, or wait for reviewers. These steps can take long durations and do not fit an exclusive section on an account.

A design typically separates:

1. Gather evidence and create a decision with scope, expiration, and version.
2. Prepare resource-intensive data without yet writing effects.
3. Enter a short decision section, recheck current conditions, and commit.
4. Dispatch subsequent steps via an appropriate durable mechanism.

For example, computing a new credential value can be prepared before taking a row lock, but the result must be bound to the verified command. Do not allow a sensitive parameter to change after computing the digest while still using the old approval.

If external services must be called inside a protected section, latency and failure modes must be understood. Keeping a transaction open while waiting on multiple network calls can cause contention and deadlocks. Constrained execution grants or a durable operation may be needed instead of extending a lock.

Long leases reduce renewal frequency but slow takeover when a worker dies. Short leases reduce wait time but increase the chance of losing the lease during normal processing. There is no single fixed duration suitable for every flow; base it on the workload and mechanisms blocking old workers.

## 10. Combine locks with token consumption and idempotency

Idempotency helps identify the same command. Locks help coordinate competing commands. Both must be bound to real authority and resources.

An operation result should indicate the tenant or authority domain, subject, action type, content digest, and command identifier. The same idempotency key with a different target or payload must be rejected as a conflict.

For single-use tokens, consumption and corresponding effects must be stored within the same atomic boundary, or use a protocol with explicit states if they reside in different places.

Do not implement it this way:

```text
Acquire distributed lock
Read unused token
Call password change service
Mark token used
Release lock
```

That sequence still leaves a gap if the password change committed and the response was lost, or if the lease expired before marking the token. A distributed lock does not turn separate steps into a transaction.

A good contract for the credential service can accept an identified operation, check execution authority, change the credential, and store a queryable result. On retry, the coordinator queries the old operation instead of issuing a new grant.

## 11. Example commit point in the same database

The following pseudocode illustrates the case where the account guard, execution grant, credential, and operation share a single transaction boundary. External authorization sources must be converted into appropriate contracts or checked with mechanisms strong enough for actual requirements.

```java
RecoveryResult executeRecovery(PreparedRecoveryCommand command,
                               AuthenticatedActor actor) {
    requestValidation.requireStructurallyValid(command);
    authorization.requireAllowedRequest(actor, command);

    return transaction.run(() -> {
        SecurityGuard guard = guards.lockForUpdate(command.securitySubject());
        authorization.requireCurrentAuthority(actor, guard, command);

        OperationResult previous = operations.findBoundResult(
            command.operationId());
        if (previous != null) {
            require(previous.matchesActorScopeAndDigest(actor, command));
            return previous.result();
        }

        require(guard.version() == command.expectedSecurityVersion());
        require(guard.allowsRecoveryAction(command.action()));

        ExecutionGrant grant = grants.lockForUpdate(command.grantReference());
        grant.requireBoundTo(command, actor);
        grant.requireUnusedAndUnexpired(clock.now());
        grant.requireCurrentAuthorizationUnderContract(guard);

        grant.consume(clock.now());
        credentials.applyPreparedChange(command);
        guard.advanceSecurityVersion();

        RecoveryResult result = operations.recordCommitted(command, guard.version());
        outbox.appendCredentialChangedAndRequiredEffects(command, result);
        return result;
    });
}
```

In the example, competing requests meet at the security subject's guard. Once the first request commits, the second request sees the operation already has a result or the version has changed. Another token cannot automatically bypass the version check just because it has a new idempotency key.

A uniqueness constraint in the operation store is still necessary for the command identifier. Other write paths must adhere to the same guard or equivalent conditions; a legacy support endpoint bypassing this mechanism can break the invariant.

If credentials reside in another service, do not copy the pseudocode and assume a local transaction spans network calls. Place the decision point at the executing service or design a cross-service operation protocol with clear outcomes and errors.

## 12. Cancellation, revocation, and permission changes competing with execution

A request may be cancelled after a worker has picked up the job. Checking `cancelled=false` at the beginning and executing seconds later does not automatically guarantee cancellation takes effect at the commit point.

Authoritative ordering between cancellation and execution must be defined. If the same guard and transaction boundary manage both, one operation serializes first and the other observes that result. If across different services, a coordination mechanism meeting the desired semantics is needed.

Distinguish:

- Cancellation effective before the decision point: command is not executed.
- Cancellation after the change committed: cannot claim no change happened; a subsequent security action may be needed.
- Ordering unknown due to timeout: reconcile the operation instead of guessing.

A worker's lease is not an approval and does not extend grants. A worker still holding a lock must still reject an expired grant or an actor whose authority is no longer accepted per contract.

Conversely, losing a lease after commit does not make the credential revert to its old value. The operation result must be preserved so the party taking over knows what occurred.

## 13. Multi-resource locking and avoiding deadlocks

Some flows such as merge, migration, or relationship transfer can involve two accounts. If worker A holds lock X and waits for Y while worker B holds Y and waits for X, the system can deadlock.

One strategy is defining a stable lock order based on canonical identifiers that every execution path follows. Do not rely on source or target roles to decide order because two commands can reverse direction.

```text
resolve authoritative resource references
    → sort by a stable total order
    → acquire in that order
    → validate all current conditions
    → commit or release according to the contract
```

Ordering must consider related lock types or tables if a transaction uses multiple guards. Sorting only two account IDs while services acquire secondary locks in reverse order can still create deadlocks.

Lock timeouts and deadlock detection help recover from stuck situations; they do not replace ordering design. When retrying an aborted transaction, keep the same command identity and recheck state; do not automatically issue a new execution grant.

Across multiple services without a shared atomic lock, acquiring multiple leases sequentially can cause partial locking. Clear release procedures, expirations, and execution conditions are needed, or adjust the model so one place owns the overall decision per an appropriate contract.

## 14. Timeouts and network errors do not prove a lock or effect was lost

An acquire timeout may mean the request was not processed or the lock source granted it and the response was lost. A renewal timeout may leave the worker unsure whether the lease remains valid. A timeout while writing credentials may occur after commit.

| Observed error | What must not be assumed immediately |
|---|---|
| No acquire response | Definitely no lock turn was granted |
| Renewal has no response | Lease is definitely still valid |
| Unable to release | Can delete any lock on the resource |
| Credential change timed out | Credential definitely did not change |
| Worker died | All prior effects rolled back |

Lock and operation APIs should use identifiers to look up or resolve unknown states per contract. If mandatory execution authority cannot be confirmed, the worker stops the sensitive step; do not extend a lease by guessing.

Retries should include backoff, jitter, time limits, and checks on business grant expiration. Continuing to wait for a lock does not grant proof or approval extra usable time.

Do not ask the user to create a new token just to bypass an unknown operation error. If the old command may have committed, creating a new command immediately can cause the system to perform unintended extra changes.

## 15. Availability and protection against lock abuse

An attacker may try to occupy the lock region of a victim's account with many invalid requests. If every request takes the lock before checking basic data, the lock becomes a denial-of-service tool.

Appropriate checks should run before the exclusive region: format, request scope, rate limits, and verifications possible without side effects. At the write point, recheck conditions needing current freshness; pre-checks do not replace final checks.

Do not hold locks while sending emails or waiting for users. Limiting attempts, queue lengths, and concurrency per subject or required domain helps prevent one hot account from congesting the entire service.

Messages to clients should also avoid leaking sensitive internal state. A response revealing exactly that an account has an active recovery in another tenant can assist enumeration. Pending or retry statuses can be returned appropriately without exposing unauthorized details.

If the lease service temporarily fails, handling depends on its defined role. If the lease is the sole safety condition required by the contract, do not execute without confirmation. If the lease only reduces duplication and the commit point remains independently protected, an alternative path is only valid when explicitly designed and bounded, not an ad-hoc fallback that drops locking.

## 16. Observability and auditing execution authority

Useful metrics include lock wait time, timeout rate, lease loss count, fencing rejections, version conflicts, and operations with unknown outcomes. View them within appropriate operational scopes, avoiding putting emails or account IDs into widely readable metric labels.

Auditing a sensitive operation should connect case, operation, actor, security subject, guard version, and commit result. A lease turn or fencing token reference may be included if needed for investigation, but do not log secret `ownerToken` values if they enable lock control.

Distinguishable events:

```text
RECOVERY_WORK_CLAIMED
RECOVERY_LEASE_LOST
RECOVERY_STALE_EXECUTION_REJECTED
RECOVERY_SECURITY_VERSION_CONFLICTED
RECOVERY_OPERATION_COMMITTED
RECOVERY_OPERATION_RESULT_RECONCILED
```

A successful acquire event does not prove credential change succeeded. A lease expiration event also does not prove no effect occurred. The result at the credential-owning party is the basis for whether a change committed.

Reconciliation should find stuck jobs, invalid leases, and operations with results unknown to the coordinator. It must not skip approvals or reopen tokens just to make displayed statuses look cleaner.

## 17. Combined scenario: old worker returns after losing lease

A user loses their MFA phone and completes verification steps. The coordinator creates operation R, bound to the MFA re-enrollment action and the account's security version 12.

Worker A acquires a lease to process R and then pauses. The lease expires and worker B takes over. B sends the same operation to the credential service. This service verifies permissions, locks the account guard, consumes the grant, writes the change, and stores R's result with the new security version.

A resumes and resends R. The credential service confirms the request still has permission to receive the result, verifies matching content, and returns the stored result. It does not re-enroll MFA again just because the request came from a different worker.

If A brings a different command based on security version 12, the current guard detects the version no longer matches. The command must be re-evaluated per workflow, not overwrite B's outcome.

If the design also uses fencing tokens, the write path enforces that token's contract to block stale contexts. Yet correctness does not rely solely on A recognizing it lost the lease; the commit point still maintains durable constraints.

If the response to B is lost after commit, the coordinator looks up R. It does not issue a new grant and does not restore the unused status of the original grant simply because a timeout occurred.

## 18. Common lock strategy mistakes

| Mistake | Consequence | Appropriate design direction |
|---|---|---|
| Lock by token but ignore account conflicts | Two different tokens both change credential | Guard by the true invariant domain |
| Use only an in-instance mutex | Other instances still write concurrently | Coordinate via shared data source or contract |
| Treat expired lease as stopped worker | Old worker keeps causing effects | Control at write path and fence per contract |
| Release by read-then-delete | Deletes lock of newer owner turn | Atomic release conditioned on ownership |
| Log fencing token only | Fails to stop stale commands | Validate alongside write at executing party |
| Treat fencing watermark as instant global revocation | False confidence when writer has not seen new turn | Define and enforce authority activation boundaries |
| Hold lock while user enters OTP | Causes contention and denial-of-service vector | Separate preparation from short decision section |
| Distributed lock replaces transaction | Leaves gap between credential change and grant consumption | Atomic coordination or clear operation protocol |
| Retry always creates a new operation | Creates multiple effects from one intent | Preserve command identity and query results |
| Tenant lock protects identity-wide credential | Two tenants can still affect the same resource | Lock by authoritative subject scope |

A lock strategy in recovery must protect the right resource and decision point while tolerating expired leases, slow workers, and lost responses. Coordination locks help reduce contention; execution authority, versioning, single-use consumption, and durable operation results form the complete mechanism to change passwords, MFA, or passkeys safely.

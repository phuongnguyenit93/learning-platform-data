# Locks Not Released When a Process Crashes

Locks protect shared resources by limiting how many processes may execute an operation at the same time. However, a lock-holding process can crash, be killed, lose connectivity, or hang before calling release. If the lock remains in the lock management system, other processes may wait until timeout or remain blocked indefinitely. If the system releases the lock too early, the old process may resume running and operate concurrently with the new owner.

Therefore, lock testing does not merely verify that normal processes can acquire and release locks. It must prove that locks are reclaimed after a crash within defined bounds, that old owners cannot continue writing after their rights expire, and that the system preserves data integrity during failover or network partitions.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, within the scope of reliability, concurrency, and contention testing. It focuses on locks left behind when a process dies, leases, heartbeats, fencing tokens, recovery, and SLI/SLO evidence.

## 1. What happens when a lock-holding process dies

A typical flow looks like:

1. Process A requests a lock for resource R.
2. The lock manager confirms A as the owner.
3. A performs operations on R.
4. A releases the lock.
5. Process B can acquire and proceed.

If A dies between step 2 and step 4, the lock may still exist. B cannot know whether A crashed or is merely slow, disconnected, or paused. In distributed systems, there is no general way to reliably distinguish a crashed process from a live process that is unreachable. Therefore, a locking mechanism needs verifiable expiration or revocation rules.

Possible outcomes:

- **Lock leak:** the lock is never released and has no effective expiry; the resource is blocked long-term.
- **Orphaned lock:** the lock record still exists, yet its owner is no longer active.
- **Long-held lock:** the process is alive but holds the lock longer than expected due to deadlock, I/O, or slow dependencies.
- **Premature expiry:** the lease expires while the old owner is still executing its operation.
- **Split ownership:** both old and new owners believe they hold operational authority.
- **Stale write:** the old owner continues writing after lease expiry and after newer data has been updated by another owner.

Lock leaks primarily cause liveness issues (the system fails to make progress). Split ownership and stale writes threaten safety (corrupted data or duplicate operations). A sound design must satisfy both.

## 2. Distinguishing lock types and behavior on process death

Not all lock types share the same lifecycle. Before designing tests, determine where the lock lives and which system is responsible for reclaiming it.

| Lock type | Owner/authority | On process crash | Risks to test |
|---|---|---|---|
| OS file lock | Kernel on host | Usually released by kernel when file descriptor/process closes | Live process on another host, file locks over network filesystems, and filesystem crash behavior |
| Database transaction lock | Database session/transaction | Usually released when connection/transaction ends or times out | Hung connections, long idle transactions, session leaks |
| Database advisory lock | Database session or transaction depending on type | Depends on session/transaction semantics; live connection can keep holding lock | Connection pool reusing connections while session-bound locks remain attached |
| Distributed lock record | Redis, coordination service, or database | Can persist until explicit release or TTL expiration | Lock leaks, expiry, and old owner continuing execution |
| Lease/ephemeral node | Coordination service granting timed or session-bound rights | Expires when session/lease is determined lost | Detection delay, renewal failure, and failover |
| In-process mutex | Memory of a single process | Vanishes when process exits | Does not protect resources shared across multiple processes |

Do not infer behavior from library names. Read the semantics of the specific implementation in use: is the lock bound to a connection/session, does TTL auto-renew, which clock drives lease expiry, and do writes verify ownership?

## 3. How lock leaks differ from deadlocks and lock contention

All three phenomena can appear as requests waiting on locks, but investigation differs:

- **Lock leak:** the owner has died or can no longer release, yet the record/lease still blocks others.
- **Deadlock:** two or more processes hold a set of locks and wait for locks held by each other, forming a wait cycle.
- **Contention:** multiple processes compete for the same lock; the owner remains valid and can eventually release it.

| Symptom | Lock leak | Deadlock | Normal contention |
|---|---|---|---|
| Owner process | May no longer exist | Owners still exist | Owner exists |
| Lock age | Often grows abnormally | Grows until deadlock is detected | Consistent with critical section duration or load |
| Waiter count | Grows with no progress | Grows on locks in the cycle | May be high yet makes progress |
| Recovery | Expiry/revoke/reconcile | Cycle detection and rollback/abort | Fair scheduling or load reduction |
| Evidence | Owner ID, heartbeat/session, lease state | Wait-for graph, stack/transaction state | Wait time, queue depth, and throughput |

Never automatically delete a lock simply because it is "old." A legitimate operation may run longer than usual. Verify owner, lease/heartbeat, fencing generation, and resource state before revoking.

## 4. Explicit release and why it is not enough

The `try/finally` pattern ensures release along normal exit paths:

```java
Lock lock = lockClient.lock(resourceKey);
boolean acquired = false;
try {
    acquired = lock.tryLock(waitTime, leaseTime);
    if (!acquired) {
        return Result.lockUnavailable();
    }
    updateResource(resourceKey);
} finally {
    if (acquired) {
        lock.unlock();
    }
}
```

`finally` handles exceptions and returns in a running flow. It is not guaranteed to run when a process receives `kill -9`, loses host power, suffers a runtime crash, kernel panic, or hard container termination. Shutdown hooks are not an absolute guarantee either; a shutdown hook may fail to run or fail to finish before the deadline.

Consequently, distributed systems need revocation mechanisms independent of whether the owner executes an unlock command. TTL/leases can resolve locks lingering after a crash, but extra safeguards are required so the old owner cannot continue operating after the lease expires.

## 5. TTL and leases: reclaiming locks after owner disappearance

**TTL (time to live)** caps how long a lock record is retained. A **lease** represents time-bounded ownership; the owner must renew it to keep holding authority. If renewal fails before the deadline, the owner must treat authority as lost and stop protected operations.

A lease typically has:

- Resource key: the protected resource.
- Owner identity: the instance/process/session holding the lease.
- Lease duration: ownership validity period.
- Expiry/deadline: timestamp when rights expire per the authority's clock.
- Renewal protocol: how the owner extends the lease before expiry.
- Generation/fencing token: sequential ownership number distinguishing old and new owners.

Leases should be issued and checked by an authority with clear semantics. Clients should not decide a lease is still valid solely from a local clock, as clock drift, long pauses, or network delays can cause two parties to disagree on expiry.

Fixed TTL alone does not automatically solve correctness. If TTL is too long, lock leaks block resources too long. If TTL is too short, a valid owner can lose its lease during a GC pause or dependency stall. When the old owner resumes after expiry, a new owner may already have started operating.

## 6. Heartbeats and lease renewal

Heartbeats inform the lock manager that the owner is still alive and intends to keep holding the lease. Renewals must finish before lease expiry, with sufficient margin for network jitter and scheduling delays.

A typical policy includes:

- Lease duration long enough to tolerate several delayed heartbeats.
- Heartbeat interval shorter than lease duration by a measured margin.
- Renewal timeout smaller than remaining lease time.
- Bounded retries with jitter, never infinite retries.
- Owner transitions to `LOST` state when it cannot prove renewal succeeded.
- Protected operations check the fencing token or ownership at commit time.

For example, a 30-second lease duration with an 8-second heartbeat interval is illustrative only. Choose values based on latency distribution, GC pauses, network behavior, scheduler delays, and failure detection targets. Avoid placing intervals too close to expiry.

Crucially, a successful heartbeat does not mean business operations are safe. An owner can pause right after a heartbeat, let the lease expire, let a new owner take over, and then resume. A fencing token at the resource is the final line of defense.

## 7. Fencing tokens prevent old owners from writing after lease expiry

When granting a new lease, the lock authority issues a monotonically increasing token (monotonic fencing token). Every write to the resource must include this token. The resource accepts only tokens greater than or equal to the generation recorded per protocol; older tokens are rejected.

Example:

1. Process A acquires a lease with token 41.
2. A pauses and fails to renew; the lease expires.
3. Process B acquires a new lease with token 42.
4. B writes data with token 42; the resource records generation 42.
5. A resumes and attempts to write with token 41.
6. The resource rejects A's operation because token 41 is stale.

If only TTL exists without resource-side token verification, step 6 can overwrite newer data. Fencing must be enforced where side effects can be protected, such as conditional database updates, storage gateways, or the service owning the resource.

Illustrative SQL example:

```sql
UPDATE protected_resource
SET value = :new_value,
    fencing_token = :token
WHERE resource_id = :id
  AND fencing_token <= :token;
```

In practice, verify affected row count, transaction isolation, and token uniqueness. Do not allow clients to pick tokens themselves. Tokens must be issued by the authority and must not regress across failover/recovery. If the authority can restore a counter to a lower value, fencing no longer protects properly.

## 8. Owner identity, compare-and-delete, and safe unlock

Never delete a lock solely by resource key. An old process may send a delayed unlock after its lease expired and B acquired the lock. If the unlock does not verify owner identity, A can delete B's lock.

Each acquisition needs a random owner token or unique operation identity. Unlock must be atomic: delete only if the current owner token matches the caller's token. With fenced leases, check generation as well.

Pseudocode:

```text
acquire(resource):
    owner = random_unique_token()
    lease = lock_authority.try_acquire(resource, owner, duration)
    if lease.granted:
        return Lease(owner, lease.fencing_token, lease.expires_at)
    return NOT_ACQUIRED

release(resource, lease):
    lock_authority.delete_if_owner_matches(
        resource,
        lease.owner,
        lease.fencing_token
    )
```

Compare-and-delete must execute atomically at the lock authority. If unlock fails due to network timeout, the caller must not assume the lock was deleted or issue an unconditioned delete. Record the indeterminate result and let lease expiry/reconciliation handle it.

## 9. Crashes between steps and ambiguous states

A process can crash at any point in the lifecycle. Design and tests must cover every window:

| Crash point | Potential leftover state | Behavior to verify |
|---|---|---|
| Before acquire | No lock | Other processes acquire normally |
| After acquire, before starting work | Lock/lease exists | Lease expires or is safely released |
| Inside critical section | Lock exists; data may be partial | Transaction rolls back or operation recovery is clear |
| After commit, before unlock | Side effect completed; lock still exists | Lease auto-reclaims; retries do not duplicate side effects |
| Unlock sent but response lost | Unclear if lock was deleted | Check owner/lease state; do not accidentally delete new owner's lock |
| After expiry, old owner resumes | New owner may already hold lock | Fencing blocks stale operations |
| Lock authority failover | Lock state/counter may shift | No duplicate owner issued or token regression |

Specifically, "did not receive unlock response" does not mean "unlock failed." The authority may have processed it while the response was lost. This is an ambiguous outcome. APIs and runbooks should support querying status by owner token or letting the lease expire naturally, rather than sending a blind release that could affect a new owner.

## 10. Crash recovery: more than just deleting the lock

Reclaiming the lock lets the system continue, but the old owner's work may not yet be properly resolved. If a process dies mid-way through a sequence of side effects, determine whether the operation committed or not.

Supporting mechanisms:

- **Database transactions:** keep data changes and operation state in a single transaction when in the same database.
- **Idempotency keys:** retrying the same intent does not create a second side effect.
- **Durable operation records:** store `PENDING`, `IN_PROGRESS`, `COMPLETED`, or `REQUIRES_REVIEW` so recovery knows the state.
- **Transactional outbox/inbox:** tie business writes to durable event emission/consumption.
- **Checkpoints:** record sufficient progress to resume or safely replay work.
- **Reconciliation:** compare resources and ledgers to resolve ambiguous states.
- **Compensation:** execute business-level compensating actions when external side effects cannot roll back.

Do not simply delete an orphaned lock and let another worker rerun the job from scratch. The old worker might have completed the side effect before crashing; rerunning without idempotency can create duplicate transactions.

## 11. Analyzing clocks, pauses, and network partitions

Leases depend on time and the ability to communicate with the authority. The following conditions must be tested:

- Clock drift between client and lock manager.
- Long garbage collection pauses or process suspension.
- CPU starvation preventing heartbeats from being scheduled on time.
- Network partitions isolating the owner from the lock manager while still allowing access to the resource.
- Latency spikes causing renewal responses to arrive after the client already treated the lease as expired.
- Lock manager failover losing sessions or requiring lease state recovery.

A disconnected client is not necessarily dead. If the system automatically grants the lock to B after timeout, A may still be running on the other side of the network. Therefore, the owner must fail closed when it cannot prove its lease is still valid; the resource must enforce fencing to guard against stale owners.

Do not rely on local wall-clocks to compare expiry across multiple machines. Use authority-managed deadlines, monotonic clocks for in-process durations, and tokens/versions to determine write rights.

## 12. Designing a reliability test for lock leaks

Verifiable hypothesis:

> When a lock-holding process is killed or disconnected, the lease is reclaimed within defined bounds; another process can proceed; the old owner cannot produce side effects after losing ownership; and resource state is neither duplicated nor corrupted.

Before testing, define:

- Lock implementation and authority.
- Resource key and lock scope.
- Owner identity, lease duration, heartbeat interval, and retry policy.
- Whether fencing tokens are verified by the resource.
- What side effects occur inside the critical section.
- Authoritative source for reconciliation.
- RTO/lock recovery objective and stop conditions.

Test steps:

1. Create an isolated test resource and record its initial state.
2. Process A acquires the lock; save owner ID, fencing token, and lease metadata.
3. Verify A is inside the critical section and holds ownership.
4. Inject crash or network partition at the chosen point.
5. Process B attempts to acquire; record wait duration and lease acquisition timestamp.
6. Verify the old lease expired/revoked per policy.
7. If possible, resume A after B acquires the lock.
8. Verify the resource rejects any write carrying the old fencing token.
9. Reconcile operation records and side effects to ensure zero loss or duplication.
10. Repeat across different crash windows and concurrent workloads.

Do not verify only that the lock record disappeared. Prove that new ownership is granted safely and the old owner can no longer corrupt the resource.

## 13. Fault injection matrix

| Scenario | Injection method | Expected outcome |
|---|---|---|
| Kill right after acquire | Hard-stop process A after authority grants lease | Lease expires; B acquires lock within recovery objective |
| Kill mid-critical-section | Stop A midway through operations | Transaction rollback or operation record enables safe recovery |
| Kill after commit before release | Stop A after commit | B acquires lock after expiry; retries do not duplicate side effects |
| Lost unlock response | Let authority process unlock but drop response | Caller does not accidentally delete new owner's lock; state is verified |
| Network partition | Block A from lock manager while keeping A's access to resource | A fails closed; fencing blocks stale writes |
| GC/process pause | Pause A longer than lease duration | A cannot keep writing with old token upon resume |
| Delayed renewal response | Delay renewal response | Owner handles uncertain lease state safely |
| Lock manager failover | Restart/failover authority | Leases are not double-granted; fencing tokens do not regress |
| Clock skew | Induce clock offset in test environment | Expiry decisions rely on authority; no double ownership |
| Late unlock by old owner | A sends release after B acquired | Compare-and-delete does not delete B's lease |
| Burst contention | Multiple workers acquire same key simultaneously | Single valid owner; wait times and fairness stay within limits |

Faults must be verified by independent logs/events. If a kill command misses the target PID/container or network rules fail to create a partition, the test does not prove the failure mode.

## 14. Measuring reclaim time and forward progress

Clearly define timestamps:

- `lock_acquired`: authority confirms owner A.
- `owner_failure_injected`: crash/partition/pause begins.
- `lease_expired_or_revoked`: authority confirms A's rights are no longer valid.
- `new_owner_acquired`: B receives the new token.
- `resource_operation_resumed`: B successfully executes a valid operation.
- `invariants_verified`: data is reconciled with zero stale writes.

You can measure:

\[
T_{reclaim} = t_{lease\_expired\_or\_revoked} - t_{owner\_failure\_injected}
\]

\[
T_{recovery} = t_{resource\_operation\_resumed} - t_{owner\_failure\_injected}
\]

`T_reclaim` measures how long it takes to revoke old rights; `T_recovery` measures how long until the system can resume operating. These two timestamps differ because B must still acquire the lock, recover operation state, and check dependencies.

If the goal is measuring user-visible recovery, also measure the time until business journeys meet SLOs. Do not use lock-record disappearance alone as a proxy for full RTO.

## 15. Metrics and SLI/SLO for lock lifecycle

| Group | Metric | Meaning |
|---|---|---|
| Ownership | Active locks, owner count, lock age, lease remaining | Are any locks held too long or owned by multiple parties simultaneously? |
| Renewal | Heartbeat success/failure, renewal latency, missed renewals | Are owners renewing on time? |
| Contention | Acquire wait time, waiter count, timeout/reject count | How long do workers wait and are they progressing? |
| Recovery | Orphan lock count, reclaim duration, time to next owner | How fast are locks reclaimed and work resumed? |
| Safety | Stale fencing rejections, concurrent owner violations, duplicate side effects | Are old owners blocked and is data safe? |
| Authority | Failover duration, session expiry, token monotonicity | Does the lock manager recover properly? |
| Workload | Throughput, success/error rate, p95/p99 operation latency | Do locks degrade journey SLIs? |

SLOs must define scope and denominators. Illustrative example: 99.9% of crashed-owner leases are reclaimed within 45 seconds; no two fencing generations are ever accepted concurrently for one resource; p99 acquire wait stays below threshold under approved workload. Actual numbers must reflect lease duration, failure detection, and business deadlines.

Do not track only active lock counts. A long-lived lock may be legitimate; combine age, owner heartbeat, lease state, waiter count, and progress. Avoid high-cardinality raw resource keys or owner IDs as metric labels; use sampled logs/events or aggregate by resource type.

## 16. Practical example: worker handling a task with side effects

Suppose multiple workers pull the same job from a queue. A lock on `job_id` ensures only one worker processes it at a time. Worker A acquires the lock and calls an external service to create a shipment. The service creates the shipment, but the response is lost; A then crashes before updating the job to `COMPLETED` and releasing the lock.

A safe design needs:

- A time-bounded lease so the lock does not block the job forever.
- An owner token so release deletes only A's own lock.
- A fencing token so the old worker cannot write after B takes ownership.
- An idempotency key stable per job/operation when calling the shipment service.
- A durable operation record storing status and provider reference.
- Recovery/reconciliation so B queries the already-created shipment before retrying.

Test scenario: kill A after the provider creates the shipment but before local commit. Wait for the lease to expire, then let B acquire and continue processing. B must query by idempotency key/provider reference, detect that the shipment already exists, and complete the local state without creating a second shipment. Afterward, resume A if possible; every operation from A carrying the old fencing token must be rejected.

Verifying only that B acquires the lock is insufficient. Check that the provider has exactly one shipment, the job ends in a valid final state, and there are no stale updates from A.

## 17. Stop conditions and safety

Lock tests can impact shared resources. Before running, constrain resource keys, tenants, worker counts, fault durations, and permitted dependencies.

Stop conditions can include:
- Detecting two owners concurrently executing irreversible side effects.
- Fencing not being enforced at the resource.
- Operations risking data loss or creating real transactions outside test scope.
- Lock authority losing quorum or showing token regression.
- Waiters/queues exceeding safe thresholds.
- Fault injector hitting the wrong process or environment.
- Inability to identify an authoritative source for reconciliation.

When stopping, terminate faults per runbook, preserve lock/lease timelines and operation evidence, allow valid owners within test scope to recover, and reconcile resources. Never manually delete lock records in production to "free" a resource without verifying owner and fencing; doing so can create split ownership.

## 18. Lock recovery test plan template

```yaml
lock_recovery_experiment:
  experiment_id: worker-lock-owner-crash-01
  resource:
    type: job
    key_scope: isolated_test_job_id
  lock:
    authority: approved_lock_manager
    lease_duration: approved_duration
    heartbeat_interval: approved_interval
    owner_token: unique_per_acquire
    fencing_token: monotonic_from_authority
    release: compare_and_delete
  workload:
    concurrent_workers: approved_count
    operation_id: stable_idempotency_key
  fault:
    type:
      - process_kill_after_acquire
      - pause_owner_past_lease
      - delayed_unlock_response
    fault_id: lock-owner-crash-01
  measurements:
    - lease_reclaim_duration
    - time_to_next_owner
    - acquire_wait_time
    - heartbeat_renewal_failures
    - stale_fencing_rejections
    - duplicate_side_effect_count
    - final_resource_invariant
  acceptance:
    one_valid_owner_at_a_time: true
    old_owner_write_rejected: true
    orphan_reclaimed_within_slo: true
    no_duplicate_or_lost_operation: true
  stop_conditions:
    - concurrent_irreversible_side_effect
    - fencing_not_enforced
    - out_of_scope_resource_impact
```

Replace `approved_*` values with approved lock configurations and limits. This template is not a default production configuration.

## 19. PASS, FAIL, and INCONCLUSIVE

**PASS** when:
- Faults are verified at the exact point in the lock lifecycle.
- Old leases/locks are reclaimed within the recovery objective.
- The new owner acquires and resumes work within bounds.
- The old owner cannot write or release the new owner's lock.
- Fencing tokens increase monotonically and are enforced by the resource.
- No side effects are lost or duplicated; final invariants hold.
- Related SLIs/SLOs, lock reclaim times, and RTO meet targets.

**FAIL** when:
- A lock leak blocks resources beyond the deadline.
- Two owners are both accepted for one critical section.
- An old owner writes after lease expiry or deletes the new owner's lock.
- Fencing tokens regress or are not checked.
- Crash/retry causes lost or duplicate side effects.
- The system fails to recover within RTO or waiters/queues make no progress.

**INCONCLUSIVE** when:
- The fault injector failed to create the intended crash/partition/pause.
- Owner/lease/fencing evidence cannot be collected.
- The resource provides no authoritative source for reconciliation.
- The workload fails to reach configured concurrency or telemetry is lost.
- The test stops due to safety conditions before outcomes can be verified.

Do not conclude PASS simply because the lock record vanished. Prove that the new owner can make progress and the old owner can no longer cause side effects.

## 20. Common mistakes

- **Using only `finally` to unlock.** Does not execute on hard process kills or host loss.
- **Having no TTL/lease.** Orphaned locks can block resources indefinitely.
- **Setting TTL too short.** Valid owners can lose leases during pauses or network delays.
- **Setting TTL too long.** Crash recovery time exceeds targets.
- **Treating heartbeat success as sufficient.** An owner can pause right after heartbeat and resume after expiry.
- **Omitting fencing tokens.** Old owners can write after a new owner acquires the lock.
- **Unlocking solely by resource key.** Old owners can delete a new owner's lock.
- **Using local clocks to decide expiry.** Clock skew causes owners to disagree.
- **Manually deleting locks by age.** May revoke legitimate active locks.
- **Checking only lock state without reconciling side effects.** Jobs may have partially run or completed before crashing.
- **Treating unlock timeouts as unlock failures.** The authority may have processed the release while the response was lost.
- **Not testing old-owner resume.** Misses the most dangerous lease expiry scenario.

Locks not being released when a process crashes are a liveness failure mode, yet fixing it cannot be as simple as deleting a lock after a delay. Leases and heartbeats reclaim rights; owner tokens ensure releases affect only the rightful owner; fencing tokens prevent old processes from continuing to write; operation records, idempotency, and reconciliation protect side effects during mid-flight crashes. Reliability tests must check both reclaim time and final invariants, especially when an old owner resumes after ownership has moved to a new process.

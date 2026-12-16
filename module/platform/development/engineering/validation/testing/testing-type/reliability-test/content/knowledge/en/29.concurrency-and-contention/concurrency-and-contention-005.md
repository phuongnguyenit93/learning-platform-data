# Lease or Distributed Lock Expiring Before Task Completion

## Objective

A worker may acquire a distributed lock, begin processing a long task, and then pause temporarily due to garbage collection, scheduler pauses, network partitions, or slow dependencies. While the worker is unaware it has lost authority, the lease can expire. Another worker acquires a new lease and begins processing the same resource. When the old worker resumes, both workers may simultaneously produce side effects or write data out of order.

Leases allow ownership to expire automatically if the holder can no longer renew. Distributed locks help processes coordinate so only one party enters a protected critical section. However, lease expiration does not automatically stop an old process, nor does it prevent an in-flight request already sent to a database or external system from completing. Therefore, systems must protect both ownership and the target resource being modified.

This lesson belongs to the **Concurrency and Contention** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It explains the difference between locks and leases, why leases expire while tasks are still running, stale holders, lease renewal, fencing tokens, idempotency, and protecting operations at target resources. Learners will understand how to design a lease state machine, select TTL and renewal policies, test race conditions, observe stale operations, and prove that a holder that has lost ownership cannot corrupt newer state.

## 1. How do distributed locks and leases differ?

A distributed lock is a mechanism coordinating multiple processes or hosts to restrict concurrent access to a resource or critical section. A client acquires the lock before executing an operation and releases it after completing.

A lease is time-bounded ownership. A holder is considered authorized only while the lease remains valid per the system's issuance and renewal mechanism. If the holder fails to renew before expiry, ownership can be granted to another client.

| Concept | Meaning | Problem to address |
|---|---|---|
| Lock | Permission to enter a protected execution region | Deadlocks, crashed holders, unreleased locks |
| Lease | Time-bounded ownership | Expiry, renewal failures, stale holders |
| Lease holder | Process currently holding rights under a lease | May pause and later resume execution |
| Lease expiry | Point at which ownership authority lapses | Old holder may not notice |
| Fencing token | Ordered token allowing resources to reject stale holders | Target resource must check tokens on incoming operations |
| Idempotency key | Key identifying a single logical operation | Prevents retries or duplicate processing from repeating effects |

An unbounded lock can be held forever if a process dies before releasing. Leases reduce the risk of permanently stuck locks, yet introduce a new problem: an old holder can keep running after the lease has been granted to a new holder.

### A lease is not a kill switch for a process

When a lease expires:
- The lock service can grant authority to another client.
- The old holder may still be executing on the CPU.
- A paused thread may wake up minutes later.
- A request already dispatched to a database may still commit.
- An external API call may complete even after the caller timed out.
- The old holder may never receive a lease-lost notification.

Therefore, never assume lease expiry automatically terminates a critical section across all systems. The target resource must have a way to detect and reject operations coming from stale holders.

## 2. Scenario: lease expires while a task is unfinished

Suppose two workers process a summary report for customer A. Worker W1 acquires a 30-second lease and starts reading data and computing results. W1 then experiences a 40-second pause due to process suspension.

Meanwhile:
1. W1's lease expires.
2. Worker W2 acquires a new lease for the same customer A.
3. W2 finishes and writes the new version of results.
4. W1 resumes running with stale data.
5. W1 overwrites W2's results if storage does not check ownership.

Timeline:

~~~text
Time            W1                         Lease service             W2
----            --                         -------------             --
t0              Acquire lease ------------- Grant token 41
t1              Start processing
t2              Process pauses
t3                                         Lease 41 expires
t4                                         Grant token 42 ----------- Acquire
t5                                                                    Process
t6                                                                    Commit new result
t7              W1 resumes
t8              Send write with token 41
t9                                         Resource rejects stale token
~~~

If the resource does not verify the fencing token or version, W1 can write after W2 and regress state back to old results. This is a stale write.

### What makes this bug hard to detect?

- Both W1 and W2 log that they acquired the lock successfully at different times.
- The lock service only knows the current lease, without controlling all already-sent requests.
- W1 may never receive a lease-expired event.
- Dashboards only show lock acquisition counts, missing two overlapping effects.
- W1's write can be syntactically and transactionally valid while wrong in business ordering.

Tests must observe the lease service, the holders, and the target resource together. A successful lock acquisition alone does not prove subsequent operations still hold authority.

## 3. Why leases expire before work completes

Lease expiry typically results from a pause or delay exceeding the TTL or renewal margin.

### Process and runtime pauses

- Stop-the-world garbage collection.
- Process suspension or container freeze.
- CPU starvation or scheduler delays.
- VM pauses or host overload.
- Lease-holding thread deadlocking.
- Event loop blocked by a long synchronous task.

### Network and coordination

- Network partition between holder and lock service.
- Packet loss or latency spikes.
- Exhausted connection pool preventing heartbeats from being sent.
- Lock service overload or failover.
- DNS/service discovery pointing to a stale endpoint.
- Expired authentication tokens causing renewal rejections.

### Workload and dependencies

- Actual task takes longer than estimated.
- Database lock waits or slow queries.
- External API failing to respond.
- Queue backlog causing a worker to hold rights too long.
- A retry step stretching past the lease duration.
- Slow data cleanup or flushing.

### Clocks and time measurement

- Nodes having skewed wall clocks.
- Sudden clock adjustments.
- Lock service and client interpreting expiry differently.
- Client computing remaining time with an unsuitable timestamp.

Not every lease system relies on client clocks. Many use server-side expiry or consensus time semantics. Understand the real implementation before concluding whether clock skew can trigger early or late expiry.

## 4. States of a lease holder

A holder should manage ownership with an explicit state machine. Do not store only a boolean such as `locked=true`, because a boolean cannot express pending renewal, lost lease, or unconfirmed release.

Reference state model:

~~~text
UNOWNED
   |
   v
ACQUIRING
   |
   v
ACTIVE
   |
   +------> RENEWING ------> ACTIVE
   |             |
   |             +---------> LOST
   |
   +------> RELEASING -----> RELEASED
   |
   +------> EXPIRED
                  |
                  v
                 LOST
~~~

Meanings:
- **UNOWNED:** no ownership held.
- **ACQUIRING:** requesting a lease.
- **ACTIVE:** lease confirmed valid.
- **RENEWING:** extending the lease, awaiting fresh confirmation.
- **RELEASING:** releasing the lease.
- **RELEASED:** released successfully.
- **EXPIRED:** lease expired according to the authoritative source.
- **LOST:** holder is no longer permitted to perform protected operations.

### State transition rules

- Start protected operations only after acquisition is confirmed.
- A pending renewal does not mean the lease has been extended.
- If renewal cannot be confirmed within the safe window, transition to `LOST` or a state forbidden from writing.
- Once the lease is lost, do not start new operations.
- In-flight operations must be cancelled if safe, or blocked at the target resource via fencing.
- Release frees the current lease only if owner/token matches; an old holder must not delete a new holder's lease.
- Never transition from `LOST` back to `ACTIVE` merely because the network recovers; acquire a fresh lease with a new token.

The state machine must be tested on every transition edge, especially under timeouts and late responses.

## 5. Choosing TTL and renewal interval

TTL is the lease validity period. The renewal interval is how long the holder waits before requesting the next extension. Too short a TTL makes renewals sensitive to jitter and pauses; too long a TTL increases wait time before a new worker can take over.

### Factors to account for

- Possible runtime pause durations.
- Network latency and tail latency to the lock service.
- Lock service failover time.
- Scheduler delay.
- Processing time of the heartbeat thread.
- Renewal retry policy.
- Safety margin before expiry.
- Maximum acceptable time to detect a dead holder.

Do not rely only on average latency. Renewals must survive tail latency and several retries per reliability requirements.

### Renewing before expiry

With a 30-second TTL, you can renew at a cycle shorter than the TTL, provided sufficient margin remains for multiple attempts and response handling. Avoid scheduling renewals right next to expiry.

A policy should specify:
- When to start renewing.
- Retry count and backoff.
- Confirmation deadline.
- Minimum safety margin before expiry.
- Behavior upon renewal timeout.
- Whether read-only work may continue or everything must stop.
- How to cancel or hand off running tasks.

TTL and renewal intervals must be validated via fault injection. Never pick an arbitrarily huge TTL just to hide pause or renewal bugs.

## 6. Using monotonic clocks and understanding time sources

Measure in-process durations using a monotonic clock when the runtime provides one. A monotonic clock advances strictly with elapsed time and does not jump backward when the wall clock is adjusted. Wall clocks are useful for calendar timestamps, yet unsuitable for safely calculating durations when system clocks may change.

### Distinguishing time types

- **Wall-clock timestamp:** calendar time such as UTC timestamp.
- **Monotonic time:** forward-only counter measuring elapsed duration within one process/host.
- **Lease service expiry:** authoritative point or deadline per the lock service implementation.
- **Client safety deadline:** internal deadline a holder uses to stop operations proactively before rights might expire.

Do not compare monotonic timestamps across two hosts, as each host has its own origin. Do not assume wall-clock timestamps across two hosts are perfectly synchronized.

### Client-side safety margin

A client can proactively stop operations before projected expiry to lower stale-action risk. Margins should account for:
- Clock uncertainty if the client uses timestamps.
- Network delay.
- Runtime pauses.
- Scheduling jitter.
- Time needed to stop or cancel operations.

A client-side safety margin is an extra layer of defense. It does not replace fencing at the target resource because a process can pause longer than any assumption.

## 7. Fencing tokens stop stale holders from writing data

A fencing token is a monotonically increasing number assigned on each new ownership grant. Every time a lease is granted, the holder receives a new token. The target resource stores the highest accepted token and rejects operations carrying older tokens.

Example:
- W1 receives token 41.
- W1's lease expires.
- W2 receives token 42.
- Resource receives W2's operation and records token 42.
- W1 wakes up and sends an operation with token 41.
- Resource rejects it because 41 is smaller than the latest token 42.

### The resource must verify fencing

Issuing tokens from the lock service alone is insufficient. The target database, storage, or service must check the token within the same atomic boundary as the protected operation.

Pseudo flow:

~~~text
BEGIN TRANSACTION

current_token = read_fence(resource_id)

IF request.token < current_token:
    REJECT stale holder

IF request.token > current_token:
    persist new fence token

apply protected update

COMMIT
~~~

In real implementations, reading the token, updating the token, and applying the business update must be protected by a transaction, compare-and-swap, or equivalent mechanism. Updating the token separately and performing the business write in another transaction still leaves a race condition.

### Tokens must be globally ordered within the resource scope

Tokens should be generated by an authority capable of issuing monotonic values per resource or lock scope. Do not use random UUIDs if the resource needs to compare old versus new tokens. Do not use client timestamps as fencing tokens if clocks can skew or regress.

If token 42 is granted yet the holder has sent no operations, the resource might not yet know token 42 exists. When W1 sends token 41 before W2's first operation, the resource may not yet have evidence that token 42 was issued. Therefore, fencing designs must ensure new tokens are published or that resources can validate current tokens. A common pattern binds tokens to a coordinator-issued epoch/sequence checked via proper synchronization; verify exact semantics with the lock service and storage in use.

### Fencing does not replace idempotency

Fencing blocks old holders once the resource knows a newer token. It does not eliminate duplicate requests from the same valid holder or retries of the same logical task. Use idempotency keys/operation IDs to guard against duplicate effects.

## 8. Checking tokens and business updates atomically

A common mistake is checking a fencing token in application code and then sending a separate write command to the database. Between those two steps, the lease can expire and a new holder can acquire ownership.

Avoid this pattern:

~~~text
if lock_service.says_owner(token):
    database.write(data)
~~~

This is a check-then-act race. Authority can change after the check and before the write.

### Implementation approaches

- Database stores the fencing token per resource and checks it inside the write transaction.
- Conditional update requires the token to be no smaller than the stored token.
- Stored procedure performs token validation and business update in one transaction.
- Resource service acts as the single write gateway and validates tokens on all requests.
- Use a transaction/consensus boundary if locks and data live in the same supporting system.

If the target resource cannot check fencing tokens, use an alternative mechanism such as version/CAS, idempotency, a single-writer queue, or a transaction coordinator. An external distributed lock alone cannot ensure safety for a resource that does not participate in validation.

## 9. Lease renewal and handling renewal failures

Renewal must be treated as a transaction with a clear outcome. Sending a renewal request does not mean renewal succeeded.

### Possible outcomes

- **Renew confirmed:** server confirms the lease was extended.
- **Renew rejected:** lease already expired, owner/token mismatch, or authority was revoked.
- **Renew timeout:** client does not know whether the server processed the request.
- **Renew response delayed:** response arrives after the client already transitioned to `LOST`.
- **Lock service unavailable:** unable to confirm ownership.

### Safety rules

- Treat renewal as successful only upon contract-compliant confirmation.
- Do not continue protected writes when a renewal timeout passes the safe deadline.
- Do not allow stale responses to revive an already lost lease.
- Check owner ID and fencing token on release/renew.
- When the lease is lost, cancel cancellable work; the resource must still reject stale writes.
- When reacquiring, obtain a fresh token and re-verify task state before continuing.
- Do not retry side effects with unknown outcomes without idempotency/reconciliation.

### Late renewal responses

A renewal response can arrive late after the holder transitioned to `LOST`. The state machine must discard responses that are no longer valid per generation/request ID. Otherwise, a delayed callback could transition state back to `ACTIVE` even though the lease was granted to another holder.

## 10. Lease expiry and cancellation of long tasks

When a lease is lost, the system must decide whether running work stops, finishes non-side-effect parts, or hands off.

### Cancellation is not always immediate

- A thread may not check cancellation signals.
- Native calls or database queries may not abort immediately.
- External APIs may already have received the request.
- A batch may have partially committed.
- The process may be paused and unable to read signals.

Hence, cancellation is best-effort. Fencing and idempotency remain necessary at boundaries producing side effects.

### Splitting tasks into checkpoints

For long tasks, split into small units:
1. Read current checkpoint/version.
2. Confirm lease/token is still valid.
3. Process a bounded batch.
4. Commit results along with fencing token and idempotency key.
5. Write checkpoint.
6. Verify authority before the next batch.

If the lease is lost between batches, the new holder can resume from the durable checkpoint. Never write a checkpoint before effects have committed if doing so could lose work.

### Non-splittable tasks

For a long operation that cannot be checkpointed:
- Use resource-side fencing.
- Set timeouts on dependencies.
- Attach an idempotency key to the operation.
- Persist in-progress state and final outcomes.
- Provide status lookup after timeouts.
- Provide compensation for multi-step operations.
- Define what happens when a lease is lost mid-operation.

Never claim a task has stopped merely because a worker logged `cancellation requested`.

## 11. Lock scope, resource identity, and ownership

A lock must protect the right resource. If the key is too broad, unrelated tasks serialize; if the key is too narrow, two tasks can concurrently modify a shared invariant.

Examples:
- Lock by customer ID if all changes for a customer must serialize.
- Lock by account ID for balance operations.
- Lock by job ID if only one worker may process a job.
- Lock by partition if data is partitioned.

### Questions to resolve

- What is the resource ID and does it have a canonical form?
- Does lock scope include tenant/region?
- Must multiple resources be locked simultaneously?
- If multiple locks are needed, does acquisition order prevent deadlocks?
- Is the lease owner identified by process ID, instance ID, or attempt ID?
- Does a deployment restart preserve an old identity?
- Does release require matching token/owner?
- Does the target resource store tokens at the same scope?

Owner identity should not be just a hostname if multiple processes share a host or hostnames are reused. Each acquisition attempt needs an identity unique enough for logging and verification.

## 12. Lease expiry, fencing, and distributed lock services

Lock services may rely on database transactions, coordination services, or consensus systems. Semantics differ:
- Leases may be managed via server-side TTL.
- Locks may be session-bound and auto-released on session close.
- A coordination service may issue sequential nodes or revisions.
- Database advisory locks may exist per connection/session.
- A lock library may use a key-value store with TTL.

Do not assume every lock implementation provides fencing tokens. If tokens are absent, assess equivalent mechanisms and stale-holder risks.

### Points to verify

- Is acquisition atomic?
- Can two clients both receive success?
- Where is lease expiry determined?
- Do renew and release check owner/token?
- Does coordinator failover preserve token monotonicity?
- Can restoring from backup cause tokens to regress?
- Can lock keys be reused after cleanup?
- Under which consistency policy are network partitions handled?
- Are metrics available for lease age, renewals, and lost events?

If a lock service is restored from an old snapshot and sequence tokens regress, fencing may stop protecting correctly. Verify generation/epoch durability and restore behavior.

## 13. Designing test cases for lease expiry on unfinished tasks

Each test should define:
- Resource and lock key.
- Current holder.
- TTL and renewal interval.
- Side effects produced by the task.
- Expected fencing token.
- Fault point.
- Expected result.
- Evidence at both lock service and target resource.

### Sample test case: old holder wakes up after expiry

**ID:** LEASE-STALE-HOLDER-01

**Objective:** prove an old worker cannot write after lease expiry and after a new worker acquired authority.

**Preconditions:**
- Two independent workers.
- Lock/lease service and target resource.
- Each acquisition receives a monotonically increasing fencing token.
- Resource checks tokens within transactions.
- Operation IDs exist to detect duplicates.
- Test data has versions and expected state.

**Execution:**
1. W1 acquires lease for resource R and receives token 41.
2. W1 starts the task without committing yet.
3. Pause W1 longer than TTL or block renewals.
4. Wait for the lease to expire per the lock service.
5. W2 acquires lease for R and receives token 42.
6. W2 writes result with token 42.
7. Resume W1.
8. W1 attempts to write result with token 41.
9. Resource must reject the stale token.
10. Read back data and verify W2's result remains intact.
11. Check logs, audits, and metrics showing W1 lost ownership.

**Pass criteria:**
- W1 cannot perform a protected write after token 42 is recognized by the resource.
- W2 creates exactly one business effect.
- No stale overwrite occurs.
- Tokens and owners are recorded in evidence.
- Lease and operation states are traceable.
- W1's task is cancelled or marked lost per state machine.

### Additional test cases

| Scenario | Condition setup | Expected outcome |
|---|---|---|
| Renewal timeout | Block renew responses | Holder stops protected writes once safe window expires |
| Late renew response | Delay stale response | `LOST` state does not revert to `ACTIVE` |
| GC/runtime pause | Pause process past TTL | Stale operation blocked by fencing |
| Network partition | Isolate holder from lock service | No unauthorized writes occur |
| Coordinator failover | Restart/failover lock service | Tokens do not regress |
| Concurrent acquisition | Two clients acquire same key | Only one acquisition succeeds |
| Release from old holder | Old holder releases after new token granted | Does not delete new lease |
| Long task | Task exceeds TTL while renewing normally | Renews properly or checkpoints safely |
| External side effect | Timeout after provider already executed | Idempotency/reconciliation prevents double effects |
| Token rollback | Restore test coordinator state | Detects or prevents token reuse/regression |
| Unfenced resource | Send stale request via another write path | Test catches bypass path |
| Client restart | Restart while task is in-progress | New acquisition resumes from checkpoint |

## 14. Measuring and observing lease lifecycles

Do not log only "lock acquired" and "lock released." Monitor the full lifecycle and rejected operations.

### Suggested metrics

- Lock acquisition success/failure.
- Acquisition wait duration.
- Active lease count.
- Lease age and remaining time if reliably measurable.
- Renewal attempts/successes/failures/timeouts.
- Lease lost/expired count.
- Fencing rejection count.
- Stale operation attempt count.
- Protected operation duration.
- Task cancellations requested/completed.
- In-progress task age.
- Duplicate/idempotency hits.
- Resource version and last accepted fencing generation.

Do not place high-cardinality raw resource IDs, owner IDs, or operation IDs in metric labels. Use logs/traces to investigate specific resources.

### Required logs

- Experiment ID and Run ID.
- Redacted or normalized resource/lock key.
- Owner ID and acquisition attempt ID.
- Fencing token/epoch.
- Acquire, renew, expiry, lost, and release timestamps.
- Request/operation ID.
- Protected resource and outcome.
- Error/timeout class.
- Task checkpoint.
- Cancellation state.
- Resource-side accepted token.

### Timelines and clocks

Record event time and ingestion time. Use monotonic durations in-process when measuring tasks and renewals; record UTC timestamps to correlate across systems. If hosts have clock offsets, store estimated offsets. Token/generation order provides stronger evidence of ownership ordering than wall-clock timestamps.

## 15. Pass/fail criteria

Criteria must be defined prior to the run and linked to the protected invariants.

| Group | Pass condition | Fail condition |
|---|---|---|
| Exclusive acquisition | Only one valid lease per scope per contract | Two clients both confirmed as owners |
| Expiry | Lease expires per defined semantics | Old holder treated as owner indefinitely |
| Renewal | Extension confirmed before safe deadline | Client keeps writing after renewal timeout |
| Fencing | Resource rejects stale tokens | Stale holder overwrites newer data |
| Atomicity | Token check and protected update share atomic boundary | Check-then-act race permits stale write |
| Idempotency | Retries of same operation create no double effect | Duplicate side effects |
| Cancellation | Lease loss reflects in task state | Task continues initiating unauthorized effects |
| Recovery | New holder resumes from valid checkpoint | Lost or unsafely reprocessed batch |
| Observability | Acquire/renew/lost/token/reject are traceable | Unable to identify who wrote and with which token |
| Fairness/availability | Waiters progress per policy | Starvation or unbounded lock contention |

A lease expiry while a task is still running is not automatically a failure if the old holder is prevented from causing effects after losing ownership and the task is properly resumed/compensated. Failure occurs when the system permits two holders to apply conflicting updates or leaves final state indeterminate.

## 16. Common mistakes

**Assuming lease expiry stops the old process.** Processes can resume after pauses. Protect resources with fencing.

**Checking only the lock service.** The lock service issues authority, not barriers against already-sent requests. Validate tokens at the target resource.

**Using check-then-act.** Leases can expire between checking and writing. Token validation and updates must be atomic.

**Relying on a boolean `locked`.** Fails to distinguish pending renewal, lost, expired, and late responses. Use a state machine.

**Renewing too close to expiry.** A latency spike or scheduler delay can cause lease loss. Set margins from tail latency and test them.

**Using wall clocks for durations.** Clocks can jump or skew. Use monotonic clocks in-process and authority time per lease service semantics.

**Using UUIDs as fencing tokens.** UUIDs carry no old/new ordering. Use monotonic generations issued by an appropriate authority.

**Assuming fencing alone prevents duplicates.** A valid holder can still retry the same operation. Use idempotency keys.

**Releasing without checking owner/token.** An old holder can delete a new lease. Releases must be conditional on acquisition identity.

**Testing only short tasks.** Failures often surface when pauses or dependency delays exceed TTL. Test tasks exceeding lease length and renewal failures.

**Not checking bypass write paths.** Another API might write to storage without checking tokens. Protect every write path.

**Treating cancellation as instantaneous.** In-flight requests or external side effects can still finish. Combine fencing, idempotency, and reconciliation.

**Failing to preserve tokens across failover/restore.** Tokens may regress after restore, allowing stale holders. Test monotonicity across recovery.

## 17. Lease implementation and testing checklist

### Design

- [ ] Resource and lock scope are precisely defined.
- [ ] Lock/lease semantics and expiry authority are documented.
- [ ] TTL, renewal interval, and safety margins are derived from tail latency.
- [ ] State machine includes `ACTIVE`, `RENEWING`, `LOST`, `EXPIRED`, and `RELEASED`.
- [ ] Late responses cannot revive an already lost lease.
- [ ] Fencing tokens are monotonically ordered with clear scope.
- [ ] Target resource validates tokens inside the same transaction as business updates.
- [ ] Idempotency keys protect retries and duplicate effects.
- [ ] Release/renew check owner and acquisition identity.
- [ ] Long-running tasks have checkpointing or recovery policies.
- [ ] All protected write paths are guarded.
- [ ] Tokens/epochs remain safe across coordinator failover and restore.

### Testing

- [ ] Pause holder longer than TTL and resume.
- [ ] Block or delay renewals.
- [ ] Delay renewal responses to test state races.
- [ ] Create network partition between holder and lock service.
- [ ] Trigger concurrent acquisitions on the same resource.
- [ ] Test old holder releasing after new holder acquires.
- [ ] Attempt stale writes across every API/resource path.
- [ ] Verify fencing tokens do not regress after failover/restore.
- [ ] Test duplicates/retries and external side-effect timeouts.
- [ ] Test long tasks with checkpoints and resume.
- [ ] Verify cancellation and reconciliation.

### Evidence

- [ ] Experiment ID, Run ID, resource, owner, and operation IDs are traceable.
- [ ] Acquire/renew/expiry/lost/release timeline is saved.
- [ ] Fencing token for each acquisition is recorded.
- [ ] Resource-side accepted/rejected tokens are verified.
- [ ] Zero stale overwrites or duplicate business effects.
- [ ] Task checkpoints and final states are reconciled.
- [ ] Metrics exist for renewals, lost leases, and fencing rejections.
- [ ] Clock quality and time sources are documented.
- [ ] Acceptance criteria and test limitations are reported.

Lease or distributed lock expiration before task completion is a normal occurrence in distributed systems; reliability depends on how the system handles the old holder after expiry. When the lease lifecycle uses an explicit state machine, renewals include safety margins, fencing tokens are atomically checked by the resource, and tasks incorporate appropriate idempotency or checkpoints, a new worker can take over without stale writes or duplicate side effects from the old worker.

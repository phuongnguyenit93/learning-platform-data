# Allocation transfer — Safe Resource Allocation Transfer

## 1. Objectives and scope

In the **Resource Allocation** chapter, an allocation transfer is the business operation of moving a portion of allocated quota from one object to another. For example: moving 8 units of quota from project A to project B, transferring allocated slots between two teams, or shifting part of a resource usage budget between departments.

Within business-logic security, the question to solve is: **who is allowed to transfer, how much can be transferred, from where to where, in what state, and how can a single transfer intent produce only one effect?** A syntactically valid request can still break the system if it exceeds permissions at the source, drives the available amount negative, bypasses approval, or executes twice.

After this lesson, learners can:

- Model invariants that conserve quota and resources currently in use.
- Verify permissions on both the source and destination objects.
- Design the transfer request lifecycle and bind approvals to the exact content.
- Execute two-sided updates in a transaction, handling contention and retries.
- Distinguish request idempotency from the uniqueness of a business effect.
- Build test cases for abuse scenarios against the allocation transfer flow.

The examples in this lesson use two allocations belonging to the **same tenant, same resource pool, same resource type, and same unit of measure**. Transfers across independent administrative domains are analyzed separately because they cannot implicitly share a single transaction.

## 2. Transferring allocation differs from moving running resources

An allocation can be modeled using the following quantities:

| Quantity | Meaning |
| --- | --- |
| `quota` | Total quota granted to the object |
| `used` | Portion already consumed by running jobs |
| `reserved` | Portion reserved for jobs but not yet converted into active usage |
| `outboundHeld` | Portion temporarily held for incomplete outbound transfer requests, if the system supports pre-holds |
| `free` | Portion remaining that can be used or transferred |

With separately counted, non-overlapping resource sets:

```text
free = quota - used - reserved - outboundHeld
```

`reserved` here represents reservations for jobs. `outboundHeld` is a hold for a transfer transaction. If the data model already includes outbound transfer holds in a shared reservation field, do not subtract the same hold a second time.

An allocation transfer only changes the `quota` of the two parties. It does not automatically move workloads, data, billing, or ownership of already-created resources. Lowering quota below the amount currently in use requires a separate resource revocation or migration operation with corresponding safety conditions.

Example pool with a total quota of 100 units:

| Object | Quota | Used | Reserved for jobs | Outbound held | Free |
| --- | ---: | ---: | ---: | ---: | ---: |
| Project A | 60 | 45 | 5 | 0 | 10 |
| Project B | 40 | 35 | 0 | 0 | 5 |

Transferring 8 units from A to B produces:

```text
quota(A): 60 → 52
quota(B): 40 → 48
free(A):  10 → 2
used(A):  45 → 45
total quota: 100 → 100
```

Transferring 12 units must be rejected even though A has a quota of 60, because only 10 units are uncommitted. Checking `amount <= quota` is insufficient.

Quantities must use the same standard unit. Storage can be stored in bytes, duration in an integer unit, or exact decimals with a defined scale. Do not use binary floating-point numbers for calculations that require exact conservation; also check bounds to prevent overflow when adding quota on the receiving side.

## 3. Invariants that must hold after every commit

### 3.1. Conservation of allocated quantity

For a transfer amount `q`:

```text
q > 0
sourceId != destinationId
source.quota'      = source.quota - q
destination.quota' = destination.quota + q
source.quota' + destination.quota'
    = source.quota + destination.quota
```

If the pool consists solely of granted allocations, their total quota does not change across a transfer. If the pool has an unallocated portion, the full equation is:

```text
pool.capacity = pool.unallocated + SUM(allocation.quota)
```

Transferring between two allocations does not alter `pool.unallocated`. Allocating more from the pool or returning quota to the pool are distinct operations and must be recorded separately to avoid turning the transfer endpoint into a way to self-increase total quota.

### 3.2. Do not take the committed portion

In a model without pre-holds for transfers:

```text
source.quota - q >= source.used + source.reserved
```

If pre-holds exist, every post-update quota must still cover active usage, job reservations, and active outbound transfer holds. Do not only check `quota >= 0`; a positive quota that is lower than the resources currently in use is still invalid.

### 3.3. Do not cross business boundaries

Source and destination must satisfy the constraints permitted by business rules:

- Same tenant and same pool in this lesson's model.
- Same resource type, unit of measure, and usage terms.
- Active, transferable, and not locked or suspended from allocation.
- Does not exceed receiving caps, minimum retained quota, or periodic transfer limits, if those rules exist.

Do not add CPU quota to storage quota just because both have a `quantity` field. Likewise, promotional quota cannot implicitly be converted into paid quota with a longer expiration. Quota type, expiration, and origin may be part of the resource identity that must be preserved.

### 3.4. A request is executed at most once

For a given `transferId`:

```text
number of committed transfer effects <= 1
```

The completion record, both quota changes, and the business audit trail must all reflect a single outcome. There must never be a `COMPLETED` state when the receiver has not been credited, or a quota addition that cannot be traced back to a corresponding transfer.

### 3.5. Permissions and approvals must still be valid at execution time

Permission to create a request does not equate to permission to execute immediately. The approved content must be the exact content used when updating quotas. If the amount, source, destination, or policy-affecting attributes change, the old approval must not be reused.

## 4. Checking permissions on both source and destination

A common mistake is checking whether the caller has permission on the destination and then trusting `sourceAllocationId` from the request. An attacker can pick another team's project as the source and transfer quota into a project they manage. The reverse also carries risk: permission to reduce quota at the source does not necessarily allow granting quota into a project barred from receiving.

The backend must obtain the caller's identity from the authentication context and load objects within the verified tenant scope. Do not use client-supplied `actorId`, `tenantId`, `role`, `approvedBy`, or `status` as the basis for authorization.

Example separation of permissions:

| Action | Sample permission condition |
| --- | --- |
| Create request | Allowed to propose transfers from the source and propose grants into the destination |
| Approve | Has approval authority for the corresponding resource scope and transfer amount |
| Execute | Allowed to execute the specific transfer; both allocations still qualify at commit time |
| Cancel | Allowed to cancel in the current state; cannot cancel an already-completed transfer |
| Read result | Allowed to view the transfer or the related administrative scope |

Permission names are illustrative only. Within an organization, a pool administrator might be allowed to transfer between projects without being a member of each project. What matters is that policy explicitly defines the basis for both sides, rather than assuming a generic endpoint permission covers every object.

When returning the result of a previously executed request, current read permission must still be verified. A leaked idempotency key must not become a ticket to access another tenant's or user's results.

Permissions at request creation time may differ from permissions at execution time. If permissions are stored in the same database, coordinate checks with policy versions or appropriate locks. If permissions come from another service, define the decision's validity window and how it is invalidated; a transaction on quota does not automatically address permission revocation in an external system.

## 5. Request and approval lifecycle

### 5.1. Valid states

A lifecycle may include:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit for approval
    DRAFT --> APPROVED: Policy allows auto-approval
    PENDING_APPROVAL --> APPROVED: Sufficient valid approvals
    PENDING_APPROVAL --> REJECTED: Reject
    DRAFT --> CANCELLED: Cancel
    PENDING_APPROVAL --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel before execution
    PENDING_APPROVAL --> EXPIRED: Expired
    APPROVED --> EXPIRED: Expired
    APPROVED --> COMPLETED: Atomic transfer
    COMPLETED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The auto-approval branch is decided by the backend via policy. The client must not pass `requiresApproval=false` to choose this branch.

The execution endpoint must verify the `APPROVED` state and related approval conditions. Do not treat hiding a button in the UI as state enforcement. Direct API calls, reordered requests, or legacy endpoints must all encounter the same rules.

### 5.2. Binding approval to content

A request should contain fields such as:

```text
transferId, tenantId, poolId
sourceAllocationId, destinationAllocationId
resourceType, unit, amount
revision, policyVersion, expiresAt
requestedBy, state
```

Approval must bind to `transferId` and `revision`, or an equivalent canonical content representation. Fields affecting the approval decision must be immutable once submitted for approval.

Attack example:

1. Submit a request to transfer 2 units from A to B.
2. Obtain approval for revision 1.
3. Call the API to edit the amount to 20 units or change the destination to C.
4. Call the execute API with the approval from revision 1.

The backend must reject step 3 for a submitted request, or create a new revision and invalidate the prior approval. Do not merely check an `approved=true` field.

If a rule prevents creators from self-approving, check the actual identity on the server. Having an additional role does not negate separation-of-duties constraints. Approval thresholds based on daily total transfer volume must also be calculated across the relevant scope and controlled concurrently; evaluating each request in isolation allows splitting to bypass aggregate limits.

### 5.3. Being approved does not guarantee sufficient quota remains

Between approval and execution, new jobs may have consumed the free portion. Therefore, approval is a policy authorization; it does not by itself create a quota hold.

In a model without pre-holds, execution must recompute free capacity under a synchronization mechanism. If insufficient, do not change quotas and do not mark `COMPLETED`. The request may remain in `APPROVED` for a subsequent attempt if policy permits and it has not expired. Whether retries are allowed or a new request is required must be explicitly specified.

If an approval is revoked concurrently with execution, the two operations must contend on the same request state or revision. If execution wins and commits before cancellation takes effect, the cancel operation must respond that the transfer is already completed; never return cancellation success for an effect that has already committed.

## 6. Two-sided updates in a single transaction

### 6.1. Exploitable implementations

The following example is unsafe if the two saves are independent transactions:

```java
// Illustrative example of an incorrect approach.
if (source.getFree() >= amount) {
    source.setQuota(source.getQuota() - amount);
    allocationRepository.save(source);       // May have already committed.

    destination.setQuota(destination.getQuota() + amount);
    allocationRepository.save(destination);  // May fail or lose connection.
}
```

If the second save fails after the first commits, total quota shrinks. If the order is reversed and the destination is credited first, a subsequent failure can inflate total quota. If the ORM defers writes, specific behavior differs, yet the lack of clear transaction boundaries still fails to guarantee atomicity.

Even when placing the whole block in a single transaction, read-then-check operations can still race without locking or version control. Two transactions can both read `free=10`, both allow transferring 8, and then update based on stale data. Depending on how writes are issued, the system can drive free capacity negative or lose one subtraction while both destinations get credited.

An in-process Java mutex is also insufficient when multiple instances, workers, or other write paths exist.

### 6.2. Minimal execution model

The example below uses Java-like pseudocode with these conventions:

- Both allocations and the transfer request reside in the same transactional database.
- `lock...` methods acquire write locks and hold them until the transaction ends.
- All operations that increment `used`, increment `reserved`, change quota, or alter object state coordinate via the same locking mechanism or equivalent conflict control.
- This flow **does not yet use transfer pre-holds**; pre-holds are added in section 8.
- `execute` takes the request identifier and expected revision; amount, source, and destination are read from the approved request.

```java
// Pseudocode: transaction, authorization, and repository APIs must be implemented.
ExecuteResult executeTransfer(ExecuteCommand command, Principal principal) {
    AuthContext auth = authenticateAndResolveTenant(principal);
    validateExecuteCommand(command);

    return transaction.required(() -> {
        RequestScope scope = new RequestScope(
            auth.tenantId(), auth.actorId(), "EXECUTE_ALLOCATION_TRANSFER"
        );
        String fingerprint = canonicalFingerprint(
            command.transferId(), command.expectedRevision()
        );

        RequestRecord request = requests.claimOrLock(
            scope, command.idempotencyKey(), fingerprint
        );
        request.requireSameFingerprint(fingerprint);

        if (request.isCompleted()) {
            authorization.requireCanReadResult(auth, request.transferId());
            return request.storedResult();
        }

        Transfer transfer = transfers.lockByTenantAndId(
            auth.tenantId(), command.transferId()
        );
        authorization.requireCanAccessTransfer(auth, transfer);

        // A different key still must not cause the same transfer to run a second time.
        if (transfer.isCompleted()) {
            authorization.requireCanReadResult(auth, transfer.id());
            ExecuteResult result = transfer.originalResult();
            requests.complete(request, result);
            return result;
        }

        transfer.requireRevision(command.expectedRevision());
        transfer.requireApprovedAndNotExpired(transaction.currentTime());
        approvals.requireValidForCurrentRevision(transfer);

        // All transfers acquire allocation locks in the same stable order.
        AllocationPair pair = allocations.lockPairInStableOrder(
            transfer.tenantId(), transfer.poolId(),
            transfer.sourceId(), transfer.destinationId()
        );
        Allocation source = pair.source();
        Allocation destination = pair.destination();

        authorization.requireCanExecute(auth, transfer, source, destination);
        policy.requireCompatibleAndActive(source, destination, transfer);
        policy.requireCurrentLimits(transfer, source, destination);

        Quantity amount = transfer.amount();
        requirePositive(amount);
        requireDifferentAllocations(source, destination);
        require(source.freeWithoutTransferHolds().isAtLeast(amount));

        Quantity sourceAfter = source.quota().subtractExact(amount);
        Quantity destinationAfter = destination.quota().addExact(amount);
        policy.requireAllowedQuotaAfterTransfer(
            source, sourceAfter, destination, destinationAfter
        );

        allocations.setQuota(source, sourceAfter);
        allocations.setQuota(destination, destinationAfter);

        // A unique effect record per transferId.
        movements.insertUniqueTransferEffect(transfer, amount);
        ExecuteResult result = transfer.completeWithResult(
            sourceAfter, destinationAfter, transaction.currentTime()
        );
        transfers.save(transfer);
        outbox.addUniqueTransferCompletedEvent(transfer, result);
        requests.complete(request, result);
        return result;
    });
}
```

Return success only after the transaction has committed. Exceptions in exact arithmetic, policy checks, movement recording, or state updates must roll back every change in this transaction.

`claimOrLock` must rely on a database unique constraint and a wait or conflict-handling mechanism. A "SELECT does not find key, then INSERT" pattern without a unique constraint still lets two requests both claim to be the first request.

The check functions in the example should not make long network calls while holding locks. If an external decision is needed, define how to prepare the decision beforehand, bind it to the data, and verify its validity at execution time. A separate service call does not create a shared transaction.

### 6.3. Lock ordering and related write paths

When A transfers to B and B transfers to A concurrently, locking in "source then destination" order can cause deadlocks. Define a stable order—such as by `(tenantId, poolId, allocationId)`—and acquire locks in that order regardless of transfer direction.

This ordering must be part of a broader convention: lock ordering across requests, transfers, allocations, policy counters, or pools must be consistent across related flows. Simply sorting the two allocations does not prevent deadlocks with another flow acquiring lock types in the reverse order. When the database reports a deadlock or conflict requiring retry, re-run **the entire transaction** with the same intent and idempotency controls.

In particular, workload creation flows must also recompute free capacity under a coordinated mechanism. Locking transfers does not stop another allocation endpoint from increasing `used` based on a stale snapshot.

Example where A has 10 units free, and two transfers T1 and T2 both want to transfer 8:

| Step | T1 | T2 |
| --- | --- | --- |
| 1 | Locks A and T1's destination | Waits for lock on A |
| 2 | Reads free = 10, transfers 8, commits | Continues waiting |
| 3 | Completed | Re-reads free = 2 |
| 4 | — | Rejects transferring 8, does not credit destination |

If optimistic locking is applied, every update must check the version; a conflict on either side must roll back both sides, then re-read and re-evaluate. Never retry only the conflicted side's update statement with precomputed values.

If performing only a conditional subtraction such as `free >= amount` at the source, a transaction is still required to tie it to the addition at the destination, movement recording, and request completion.

### 6.4. Storage constraints as an additional layer of defense

| Data | Constraints to consider |
| --- | --- |
| Allocation | Non-negative quantities; quota sufficient to cover committed portions on the same record |
| Transfer | Positive amount; source distinct from destination; state within allowed set |
| Object relationships | Composite foreign keys or equivalent checks so allocations cannot be referenced outside the tenant and pool |
| Request idempotency | Unique on the chosen scope and key |
| Movement | Unique on the transfer's effect identifier |
| Outbox | Unique event identifier for the corresponding completion |

Not every rule can be expressed by a single-row `CHECK`. Conserving totals across multiple allocations or enforcing daily transfer limits requires appropriate transactions, counters, or control mechanisms. Database constraints also do not replace object-level authorization checks.

## 7. Idempotency: handling retries and timeouts

### 7.1. Two distinct layers of identifiers

`Idempotency-Key` represents an invocation that may be retried. `transferId` represents a specific business request. Both are needed because they solve different scenarios:

- Client resends the same create command after a timeout: the key returns the already-created request, avoiding spawning two transfers.
- Client calls execute twice with two different keys: the state and unique effect of `transferId` must still prevent transferring twice.
- Client genuinely wants to create two distinct requests with the same payload: the system can allow this if policy permits; it should not implicitly merge them solely because payloads match.

On create, the fingerprint must cover canonicalized content such as source, destination, amount, unit, and business-affecting attributes. On execute in the example, the fingerprint covers `transferId` and expected revision. Key scope also binds tenant, caller, and operation type. Do not hash raw JSON verbatim if two equivalent representations could produce different meanings in comparison.

### 7.2. Response rules

| Scenario | Expected handling |
| --- | --- |
| Same key, same payload, previous attempt committed | Check read permission, then return stored result |
| Same key, different payload | Reject due to key conflict, do not execute new payload |
| Same key, first request still running | Wait with a bound or return in-progress status per API contract |
| Two different keys execute the same transfer | Only one effect; the other call receives the original result or an already-completed response |
| Connection lost after commit | Resent request finds the stored result, does not transfer again |
| Transaction rolls back before commit | No effect; may be re-run after re-reading current conditions |

The pseudocode in section 6 stores the success result in the same business transaction. If the transaction fails, the newly claimed record in that transaction also rolls back. This is a simple contract: uncommitted failures can be re-evaluated on a subsequent call. If failures must also be remembered so the same result is always returned, design the request lifecycle and failure-persisting transaction explicitly; do not assume the pattern above already does so.

The stored result should contain `transferId`, state, and response data from the original execution. Current quotas may have changed due to subsequent operations; do not read current quotas and present them as the snapshot of the previous transfer.

If storing a `PROCESSING` state in a separate transaction to support long-running operations, provide worker-crash recovery, owner identification, and prevention of two workers taking over simultaneously. Never delete an in-progress record merely because of a timeout and allow re-execution without reconciling the actual effect.

Key retention duration must match the retry window. Once a create-request key expires, the same payload may create a new request; if the contract requires an external reference to create at most one transfer across its business lifecycle, add a separate constraint on that reference. Time-limited idempotency does not by itself provide permanent uniqueness.

## 8. When quota must be held before completion

Some workflows need to guarantee the source still retains enough quota while awaiting the next step. In that case, a hold tied to the transfer can be created. Holding must occur atomically after checking free capacity, not merely by adding a flag to the request.

Suppose the transfer amount is `q` and total current outbound holds are `H`:

| Operation | Source quota | Total source holds | Destination quota |
| --- | --- | --- | --- |
| Create hold | Unchanged | `H + q` | Unchanged |
| Complete from that hold | Decrease by `q` | Decrease by `q` | Increase by `q` |
| Cancel or expire before completion | Unchanged | Decrease by `q` | Unchanged |

On completion, **the exact hold belonging to the transfer** must be consumed alongside subtracting source quota and adding destination quota. With an existing hold, free capacity after transfer is:

```text
free' = (quota - q) - used - reserved - (H - q)
      = quota - used - reserved - H
      = free
```

This explains why `free >= q` is not checked a second time to consume the already-held amount: `free` has already excluded `q`. Instead, verify that the hold is still active, matches the source, amount, and revision, has not yet been consumed or released, and that the remaining invariants still hold.

Conversely, when initially creating the hold, verify that unheld free capacity is at least `q`. Never treat any arbitrary hold of the same amount as proof for the current transfer.

Required constraints:

- An active hold is tied to the exact transfer and authorized revision.
- Hold consumption, hold release, and state changes are coordinated inside a transaction.
- The expiration worker and the execute request contend on the same hold or transfer state; only one branch commits.
- After completion, the expiration worker must not release free quota a second time.
- Cancellation only releases the hold; it does not add back source quota if quota was never subtracted.

Expiration time must be based on a server-side clock or designated time source, not a client-supplied `now`. If the system tracks total holds on the allocation, releasing upon expiration must update that total consistently. Merely deleting a cache record via TTL does not prove quota was released properly.

Holds are also a resource susceptible to abuse. Users could create thousands of incomplete requests to lock up all free capacity. Set hold durations, limits on count and total held quantity within appropriate scopes, and hold-creation permissions. Optionally hold only after full approval if that fits the business experience.

## 9. Events, external systems, and reverse transfers

### 9.1. Emitting events after transfer

After completion, the system may need to update reports or notify other services. If quota commits first and the event is sent directly afterward, a process crash between the two steps can lose the event. If sent before commit, a consumer might receive a transfer that subsequently rolls back.

One implementation writes to an outbox in the same transaction as the transfer. A worker reads the outbox and emits events after commit. Because delivery may repeat, consumers must deduplicate using the event identifier or effect identifier.

In the model in section 6, the completion event only reports the outcome: the destination quota was already credited in the original transaction. Consumers must not credit the destination quota again upon receiving the event. If a distributed design delegates crediting quota to a consumer, a different ownership and state model is needed; do not arbitrarily mix the two approaches.

### 9.2. Two databases do not automatically share atomicity

If source and destination belong to two systems without a shared transaction, wrapping two HTTP calls in a transaction annotation does not make it an atomic transfer.

A business protocol is needed—for example, holding at the source, recording the in-transit amount in an intermediary account, granting at the destination via a command with a unique identifier, and confirming the outcome. When modeling the in-transit amount, the invariant can be:

```text
source quota + in-transit amount + destination quota = managed total
```

Define the authoritative data source for each quantity and ownership transition rules between steps. Do not count an amount in both the destination quota and the in-transit amount simultaneously when computing the logical total. Reporting replicas may lag; they should not be used for authoritative allocation decisions.

Commands and confirmations can be resent, so each step must prevent duplicate effects. When the source times out while calling the destination, the outcome is **unknown**, not implicitly failed. Returning quota to the source when the destination actually succeeded will increase total usable quota.

A saga must specify intermediate states, how to query outcomes by identifier, how to resume or compensate, and reconciliation for stuck steps. Compensation is also a business operation that can fail; it is not equivalent to a database transaction rollback. If the problem does not yet require cross-system transfers, confining transfers within the same transactional domain generally keeps invariants clearer.

### 9.3. Reverse transfer is not rewriting history

After a transfer is `COMPLETED`, do not change it to `CANCELLED` and directly edit quotas to hide the effect. If business rules allow reversal, create a new transfer in the reverse direction referencing the original transfer, applying current permissions, approvals, and free capacity.

For example, B may have already used the newly received quota to run workloads. A forced reversal could drop B's quota below its active usage. This case requires a dedicated revocation or exception-handling workflow; the original amount cannot always be subtracted back immediately.

## 10. Abuse scenarios to test

Tests must inspect persisted state after commit or rollback, not just HTTP status codes. For the single-database model, verify both sides' quotas, transfer state, movements, and idempotency results.

| Scenario | Required outcome |
| --- | --- |
| Valid transfer of 8 units when source has 10 free | Source decreases by 8, destination increases by 8, total unchanged, one effect |
| Amount is 0, negative, wrong unit, or overflows numeric type | Rejected before producing any effect; quotas unchanged |
| Source equals destination | Rejected; not used to consume approvals or skew transfer statistics |
| Transfer 12 when quota is 60 but free is only 10 | Rejected; used and job-reserved portions remain intact |
| Selecting a source from another tenant or an unauthorized project | Rejected per permissions and object scope; no unauthorized data leakage |
| Authorized on source but destination is barred from receiving | Rejected; do not check only one side |
| Calling execute while still `DRAFT` or `PENDING_APPROVAL` | No movement created, quotas unchanged |
| Approve revision 1 then edit amount or destination | Cannot execute the new revision using the old approval |
| Self-approve when policy requires another person | Rejected even if the caller holds multiple roles |
| Two concurrent transfers both move 8 from a source with 10 free | At most one transfer completes; the other must not credit the destination |
| Workload increases usage while transfer reduces quota | Final outcome still covers all valid used, reserved, and held amounts |
| Same key and same payload after losing response | Returns original result; no extra effect |
| Same key but changed transfer or revision | Conflict rejected, new command not executed |
| Two different keys execute the same transfer | Only one movement and one two-sided update |
| Inject fault after source update, before destination update | Source, destination, state, movement, and success request record roll back uncommitted |
| Cancel or expire concurrently with execute | Only one valid outcome; cannot both release hold and complete |
| Run expiration worker twice for the same hold | Released only once |
| Re-emit or re-consume completion event | Quota is not credited again |
| Split into multiple transfers to bypass periodic total limits | Aggregate limit is still enforced when requests run concurrently |

For concurrency tests, actively create contention points so two transactions compete for the same source. Sending two requests sequentially does not prove race conditions are handled. Each test should use isolated data and assert final invariants rather than assuming which request must win.

When simulating faults, distinguish two positions:

- **Before commit:** no completion effect exists; all writes in the transaction must roll back.
- **After commit, before the client receives the response:** the effect already exists; retries must retrieve that result.

If using holds or multi-system workflows, add recovery tests after worker crashes at every state boundary. Eventual convergence must be verified alongside the condition that excess free capacity is never granted during recovery.

## 11. Monitoring and reconciliation

A completed transfer should trace at least:

- Transfer identifier, revision, and effect identifier.
- Tenant, pool, resource type, unit, source, destination, and amount.
- Requester, approver, policy basis, and executing subject if different.
- Approval timestamp, commit timestamp, and snapshots or movement references needed to explain the change.
- Correlation ID for the request and related events.

Do not record access tokens or authentication secrets in audit logs. Log read permissions must also match tenant scope. For rejected requests, record enough reason for investigation without returning full details of unauthorized objects in error messages.

Signals worth monitoring include: rejections due to insufficient free capacity, attempts targeting unauthorized sources or destinations, key conflicts with differing payloads, clusters of requests just below approval thresholds, long-lived holds, and overdue in-transit transfers.

Reconciliation can verify:

```text
Every allocation sufficiently covers used + reserved + outboundHeld.
Total quota and unallocated portion match the pool model.
Every COMPLETED transfer has exactly one corresponding effect.
Every consumed or released hold matches its final state.
Completion events can be traced back to committed effects.
```

Reconciliation is an additional detection and recovery mechanism. An alert a few minutes later does not replace blocking over-allocation right at commit time. When discrepancies are detected, do not auto-fix by adding quota based on a potentially stale snapshot; identify what effects actually occurred and perform audited adjustments.

## 12. End-to-end example and self-check questions

Using data A and B from section 2, a safe transfer proceeds as follows:

1. An authenticated user creates a request to transfer 8 units from A to B with creation key `create-01`.
2. The backend resolves the tenant scope, verifies permissions on both sides, and saves revision 1.
3. An authorized approver approves revision 1; no quota has moved yet.
4. The execute command locks the request and both allocations, re-checking state, permissions, and free capacity.
5. In the same transaction, A's quota becomes 52, B's quota becomes 48, transfer becomes `COMPLETED`, and the movement and request result are persisted.
6. The client loses the response and retries with the same execute key. The backend returns the original result after checking read permission; quotas remain 52 and 48 if no other operations occurred.
7. Another transfer attempting to move 8 more from A is rejected because A now has only 2 units free.

Questions to answer before implementation:

- Which fields represent active usage, job reservations, and outbound transfer holds? Could anything be double-counted?
- Which permission allows taking quota from the source and which allows granting into the destination?
- Which revision is approval bound to, and what happens when permissions or policies change?
- Do all paths that increase usage or decrease quota share the same conflict-control mechanism?
- If the process crashes after commit, where does the next request find the result?
- When two different keys execute the same transfer, what blocks the second effect?
- If holds exist, how are the execute branch and expiration branch arbitrated?
- If the two sides live in different systems, who owns the in-transit amount and who has authority to grant availability?

Allocation transfers are protected when quantity, authorization, state, and effect rules are enforced at the appropriate execution boundary. Correctness must hold even when callers attempt to reorder steps, send concurrent requests, or replay requests after an ambiguous outcome.

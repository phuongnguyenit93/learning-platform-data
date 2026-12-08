# Credit allocation: safe credit allocation under business rules

## 1. Objectives and scope

In the **Credit Rules** chapter, credit allocation is the act of granting an amount of credits from an authoritative source to an authorized recipient. Credits may represent API calls, compute resources, feature uses, or internal promotional units. A successful allocation request changes resource usage entitlements, making it a sensitive business logic operation.

Running example throughout this lesson: an organization has a budget of 10,000 credits for a period. Administrators allocate credits to members; members spend credits to run tasks. The goal is to ensure nobody can grant themselves extra credits, exceed quotas, receive credits from another organization, or exploit retries and concurrent requests to be allocated multiple times.

This lesson treats credits as an internal resource unit, without modeling loans, credit scoring, or financial products. Even if credits convert into money or valuable resources, all allocation rules must still be decided server-side.

After this lesson, you should be able to:

- Distinguish credit allocation from reservation, consumption, and reclamation.
- Write business invariants verifiable at commit time.
- Bind allocation permissions to tenant, budget source, recipient, and approval state.
- Design transactions that prevent over-allocating the budget under concurrent requests.
- Combine idempotency with business identifiers to prevent duplicate grants.
- Build test scenarios targeting abuse behaviors.

## 2. Distinguishing operations in the credit lifecycle

### 2.1. Allocation does not equal consumption

Suppose the shared budget has 10,000 credits remaining. When 300 credits are allocated to An, the shared budget has 9,700 left and An has 300 available credits. When An consumes 40 credits, the shared budget still has 9,700; within An's allocated portion, 260 are available and 40 are consumed.

Subtracting from the shared budget again upon consumption double-counts. Returning funds to the shared budget immediately after allocation while the recipient keeps usage rights creates unbacked credits out of thin air.

| Operation | Meaning | Change in the example |
| --- | --- | --- |
| Allocate | Transfers usage rights from the shared budget to a recipient | Shared −300, An's available +300 |
| Reserve | Holds credits for an unfinished task | Available −50, reserved +50 |
| Consume | Confirms the task has consumed the reserved portion | Reserved −40, spent +40 |
| Release | Cancels the unused reserved portion | Reserved −10, available +10 |
| Reclaim | Reclaims allocated but unencumbered credits | Available −100, shared budget +100 |
| Refund | Restores consumed credits per policy | Must clearly define whether it returns to recipient or shared pool |

A refund does not automatically mean creating new budget. Returning from the spent portion to the available portion transitions credits between two states within the same source and period.

### 2.2. Defining units and budget boundaries

Every pool—that is, budget source—must have:

- Owning tenant.
- Budget period, such as an immutable epoch code.
- Credit type and unit of measure.
- Total budget, remaining allocatable portion, and active status.
- Recipient, quota, and approval policies.

Do not add credits of two different units simply because both are integers. Model-A execution credits and storage credits may carry different usage values. If conversion exists, the rate and rounding rules must come from authoritative configuration and be persisted within the same transaction.

In this example, credits are positive integers. Java uses `long`, and PostgreSQL uses `BIGINT`. The system must reject fractions, negative numbers, zero, out-of-range values, and arithmetic overflow. If the business requires fractional units, define a smallest unit or use an exact decimal type; never use floating-point numbers for balances.

## 3. Write business invariants before writing APIs

### 3.1. Budget conservation

Consider one pool within one tenant, one period, and one unit:

- `B`: total capacity of the pool.
- `F`: free credits remaining for allocation.
- `A_i`: available credits of the `i`-th allocation.
- `R_i`: reserved credits of the `i`-th allocation.
- `C_i`: consumed credits of the `i`-th allocation.

Across the set of allocations belonging to that pool:

~~~text
B = F + Σ(A_i + R_i + C_i)

B >= 0
F >= 0
A_i >= 0
R_i >= 0
C_i >= 0
~~~

This is a fixed-period budget model: spent credits remain part of the committed total budget and do not automatically return to the free portion.

If an allocation has `G_i` as its initially granted amount and `T_i` as the amount reclaimed back to the pool:

~~~text
G_i = A_i + R_i + C_i + T_i
T_i >= 0
~~~

When allocating `x` more:

~~~text
Condition: x > 0 and F >= x
F' = F - x
Create allocation: G = x, A = x, R = 0, C = 0, T = 0
~~~

When reclaiming `x` available credits:

~~~text
Condition: x > 0 and A_i >= x
A_i' = A_i - x
T_i' = T_i + x
F' = F + x
~~~

Do not directly reclaim reserved or spent credits. Handling those must go through dedicated reservation cancellation or conditional refund workflows.

### 3.2. Recipient quota

Suppose a recipient has a quota cap `Q_u` in this pool:

~~~text
U_u = Σ(A_i + R_i + C_i), across allocations i belonging to recipient u
0 <= U_u <= Q_u
~~~

When allocating `x`, the condition must be `U_u + x <= Q_u`. Checking only the available balance is wrong because spent or reserved portions still count against the period's quota.

For example, a recipient has a quota of 500, has spent 400, and has 100 available. Seeing only the 100 balance and allocating 400 more makes total committed credits 900 even though the quota cap is still 500.

In this model, reclaiming unused portions decreases `U_u`. If policy also caps **cumulative allocations** within the period, maintain a separate counter that increments only on allocation. Do not use `U_u` in place of a cumulative counter, because allocate-then-reclaim cycles could be repeated endlessly.

### 3.3. Authority and source invariants

Every allocation transaction must simultaneously satisfy:

1. The actor is authenticated and still holds permission to allocate from that specific pool.
2. Pool, recipient, quota record, and approval decision belong to the same tenant.
3. The recipient remains eligible to receive this credit type.
4. The pool is open and within its effective time window.
5. The allocation amount is within the actor's, the recipient's, and the budget's limits.
6. If approval is required, the decision is still valid, matches the exact request contents, and has not been consumed.
7. One business command produces only one allocation effect.
8. Every balance change has traceable evidence durably recorded in the same transaction.

Invariants must hold when the transaction commits. Checking them earlier in a controller does not guarantee they remain true after waiting for locks or after approval state changes.

### 3.4. Top-ups and period rollovers are separate operations

If increasing the budget is allowed, both `B` and `F` must increase by the same amount within an authorized and documented transaction. Never modify only `F`.

When rolling over to a new period, create a new pool or period identity per policy. Do not mutate the epoch code of an old pool containing existing allocations and reservations. Carry-over, if supported, is an explicitly recorded source-transfer transaction; never silently add balances from the prior period.

## 4. Threat model and trust boundaries

### 4.1. What the client must never decide

The client can send an intent "allocate 120 credits to this recipient". The client must never self-assert facts like:

~~~json
{
  "tenantId": "another-tenant",
  "actorRole": "ADMIN",
  "approved": true,
  "poolRemaining": 999999,
  "recipientLimit": 999999,
  "conversionRate": 100,
  "skipApproval": true
}
~~~

Those fields must be rejected or omitted from the allocation command DTO. Tenant and actor come from the verified authentication context; budget, quotas, roles, and approvals come from authoritative data.

A minimal request might look like:

~~~http
POST /credit-pools/{poolId}/allocations
Authorization: Bearer <access-token>
Idempotency-Key: <client-generated-key>
Content-Type: application/json

{
  "beneficiaryId": "user-123",
  "units": 120,
  "commandRef": "approved-request-456",
  "reason": "Trial execution budget"
}
~~~

`commandRef` is the identifier of a business command or request generated and validated by the system. A client sending a string that looks like an approval ID does not prove an approval exists.

For direct allocation flows that do not require approval, the server still needs a rule to identify the grant if the business requires deduplication independent of HTTP keys. For example, periodic grants can use a unique identity combining pool, recipient, period, and program code.

### 4.2. Common attacks

| Abuse behavior | Common vulnerability | Required constraint |
| --- | --- | --- |
| Changing recipient to an account in another tenant | Checking only a generic role | Authorize per pool and recipient; tenant-scoped foreign keys |
| Sending `approved=true` | Trusting status from payload | Read and consume approval decision server-side |
| Allocating negative units to inflate shared pool | Missing range validation | Validate `units > 0` and enforce database constraints |
| Sending two concurrent commands | Reading balance then writing without synchronization | Lock or conditionally update inside a transaction |
| Retrying after timeout | Every call creates a new allocation | Durable idempotency |
| Changing idempotency key for the same approved command | Deduplicating only by HTTP key | Unique business identifier and single-use approval consumption |
| Splitting allocations to bypass approval thresholds | Thresholds checked per request only | Cumulative limits per policy scope and time window |
| Repeatedly canceling and re-allocating for rewards | Tying rewards to raw allocation events | Reward rules tied to net entitlement and campaign identity |
| Calling legacy internal endpoints | Only new endpoints enforce checks | All write paths share the same business command boundary |

Rate limiting helps reduce abuse but does not replace authorization, quota, and budget-conservation constraints. Two valid requests well within rate limits can still cause over-allocation if transactions are wrong.

## 5. Object-level authorization and approval

### 5.1. Roles are only an entry condition

An actor holding an admin role is not automatically permitted to allocate every credit type to every organization.

| Principal | Typical capabilities | Object-level conditions |
| --- | --- | --- |
| Member | View own credits, request allocation | Is owner or holds delegated read permission |
| Allocator | Allocate within assigned limits | Pool is in managed scope; recipient is eligible |
| Approver | Approve requests needing extra control | Has authority over the specific pool and allocation tier |
| Automated job | Allocate by scheduled program | Valid service identity, tenant, period, and program code |
| Auditor | Read history and reconcile | Has read permission for the scope under audit |

Policy may forbid self-allocation or self-approval. That must be checked via the relationship between the actor and the recipient or requester, not by role name alone.

Every query fetching an object by ID must include the tenant or an equivalent authorization predicate:

~~~sql
SELECT *
FROM credit_pool
WHERE tenant_id = :tenant_id
  AND pool_id = :pool_id;
~~~

Do not fetch a pool solely by `pool_id` and rely on an unguessable UUID to prevent cross-object access. UUIDs do not replace authorization checks.

### 5.2. Binding approved content

An approval decision must bind to at least:

- Tenant, pool, period, and credit type.
- Specific recipient or defined recipient set.
- Approved credit amount or ceiling.
- Request content version.
- Approver, expiration time, and status.

If the recipient or amount is modified after approval, the request must return to pending approval or create a new version. Never apply an old approval stamp to modified content.

A minimal model:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING: Submit request
    PENDING --> APPROVED: Authorized user approves
    PENDING --> REJECTED: Reject
    APPROVED --> ALLOCATED: Allocate and consume approval
    APPROVED --> CANCELLED: Cancel before allocation
    APPROVED --> EXPIRED: Past expiration
    ALLOCATED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

`ALLOCATED` means the allocation effect has committed. It does not mean the recipient has consumed the credits.

Inside the allocation transaction, lock the approval record, verify state and contents, and transition `APPROVED → ALLOCATED` atomically with the budget update. Another request must never reuse that approval.

If policy permits approving a reusable ceiling, explicitly model `approved_units` and `consumed_units` and check the remaining allowance inside the transaction. Never take a single-use approval model and loosely reinterpret it as multi-use.

### 5.3. Permissions changing while a transaction runs

Early permission checks allow fast rejection, but the final decision must evaluate business state under an appropriate synchronization mechanism.

If the requirement is "permission revocation must take effect before any subsequent allocation", revocation and allocation must share a synchronization point—such as locking the permission record or checking a policy version under a consistent protocol. Merely calling an authorization service prior to the transaction provides no such guarantee.

Changes such as closing a pool, lowering quotas, or revoking approvals must also participate in the chosen locking protocol. Never design an allocation endpoint carefully while letting admin tasks bypass the same conditions.

## 6. Allocation state, reservation, and expiration

### 6.1. Allocations have multiple balance components

A single allocation can simultaneously have an available portion, a reserved portion, and a spent portion. Therefore, a simple status field like `ACTIVE/USED` cannot replace balance components.

The allocation record should retain the original granted amount alongside `available`, `reserved`, `spent`, and `returned` components. Status serves to block new operations or describe lifecycle phase; quantities remain the data determining allowed transfers.

Reservations have their own identities and transition unidirectionally:

~~~mermaid
stateDiagram-v2
    [*] --> HELD: available to reserved
    HELD --> CONSUMED: reserved to spent
    HELD --> RELEASED: reserved to available
    HELD --> EXPIRED: Released per policy
    CONSUMED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
~~~

The example above models a reservation settled once. If partial consumption is allowed, add dedicated counters and constraints for the total settled amount; never repeat a full `HELD → CONSUMED` transition.

Only one of consume, release, or expire may win when contending on the same reservation. Use row locks or status-conditional updates; handlers must not credit funds back again after a reservation has already terminated.

### 6.2. Expiration must have concrete semantics

For this lesson, adopt the following policy:

1. Do not create new reservations after the allocation's expiration.
2. Reservations must be settled or released by the deadline fixed when reserved.
3. Upon expiration, reclaim the available portion back to the exact original pool.
4. Complete closing an allocation only once no open reservations remain.

When expiration determines whether allocation or reservation is allowed, use server or database time at the decision point under locks. In PostgreSQL, `CURRENT_TIMESTAMP` is fixed at transaction start; a transaction waiting long for a lock may need `clock_timestamp()` to check expiration at processing time.

A program might choose to burn expired credits instead of returning them to the pool. In that case, add a `burned` component to the conservation equation and record the corresponding state transition. Do not simply erase balances and treat the discrepancy as normal.

## 7. Minimal data model

The following example uses PostgreSQL and focuses on allocation. It omits membership, authorization, approval, reservation, ledger, and outbox tables; those checks must still exist in a complete implementation.

~~~sql
CREATE TABLE credit_pool (
    tenant_id UUID NOT NULL,
    pool_id UUID NOT NULL,
    epoch_code TEXT NOT NULL,
    unit_code TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'CLOSED')),
    capacity_units BIGINT NOT NULL CHECK (capacity_units >= 0),
    free_units BIGINT NOT NULL CHECK (free_units >= 0),
    PRIMARY KEY (tenant_id, pool_id),
    CHECK (free_units <= capacity_units)
);

CREATE TABLE credit_quota (
    tenant_id UUID NOT NULL,
    pool_id UUID NOT NULL,
    beneficiary_id UUID NOT NULL,
    cap_units BIGINT NOT NULL CHECK (cap_units >= 0),
    allocated_units BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, pool_id, beneficiary_id),
    FOREIGN KEY (tenant_id, pool_id)
        REFERENCES credit_pool (tenant_id, pool_id),
    CHECK (allocated_units >= 0 AND allocated_units <= cap_units)
);

CREATE TABLE credit_allocation (
    tenant_id UUID NOT NULL,
    allocation_id UUID NOT NULL,
    pool_id UUID NOT NULL,
    beneficiary_id UUID NOT NULL,
    command_ref UUID NOT NULL,
    granted_units BIGINT NOT NULL CHECK (granted_units > 0),
    available_units BIGINT NOT NULL CHECK (available_units >= 0),
    reserved_units BIGINT NOT NULL DEFAULT 0 CHECK (reserved_units >= 0),
    spent_units BIGINT NOT NULL DEFAULT 0 CHECK (spent_units >= 0),
    returned_units BIGINT NOT NULL DEFAULT 0 CHECK (returned_units >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, allocation_id),
    UNIQUE (tenant_id, pool_id, command_ref),
    FOREIGN KEY (tenant_id, pool_id, beneficiary_id)
        REFERENCES credit_quota (tenant_id, pool_id, beneficiary_id),
    CHECK (
        granted_units =
        available_units + reserved_units + spent_units + returned_units
    )
);
~~~

Purpose of these constraints:

- Composite foreign keys carrying `tenant_id` prevent tying an allocation to a quota or pool in another tenant.
- Per-pool quota records give concurrent requests a single contention point for quota enforcement.
- Unique `command_ref` prevents the same business command from creating another allocation, even if the HTTP key changes.
- `CHECK` constraints enforce per-row value domains and local relationships.

Here `command_ref` identifies **a single grant to one recipient within one pool**. If one approval covers multiple recipient lines, use the line ID or an equivalent composite key—do not reuse the same ID across multiple grants and drop the unique constraint when conflicts occur.

Quota records must be created through a trusted flow, with checks that the recipient belongs to the tenant. In a full schema, add a composite foreign key to the membership table. Having a quota row does not prove the member is still active, so credit eligibility must still be checked at allocation time.

Per-row constraints do not automatically prove the conservation equation across multiple tables. Every write path must perform all changes in one transaction; a ledger and reconciliation are needed to detect drift caused by implementation bugs or operational actions.

## 8. Allocation transactions and concurrency control

### 8.1. Why check-then-write is easily exploited

The following logic is unsafe when multiple transactions run concurrently:

~~~java
long free = poolRepository.readFreeUnits(poolId);

if (free >= requestedUnits) {
    allocationRepository.insert(beneficiaryId, requestedUnits);
    poolRepository.writeFreeUnits(poolId, free - requestedUnits);
}
~~~

Suppose the pool has 100 remaining, and two requests both want to allocate 80:

~~~text
T1 reads free = 100
T2 reads free = 100
T1 creates allocation 80
T2 creates allocation 80
T1 writes free = 20
T2 writes free = 20

Result: 160 allocated and still reports 20 remaining, while the budget was only 100.
~~~

The `free_units >= 0` constraint does not catch this lost-update bug because the final balance remains positive. Replacing absolute writes with relative subtraction without guarding against negative results could cause two subtractions to end at −60.

A `synchronized` lock inside one Java process also fails to protect against other application instances or background jobs accessing the same data.

### 8.2. A verifiable strategy: pool-level locking

In this lesson's reference model, balance write paths on the same pool lock the pool row first. This establishes a clear serialization point, at the cost of limiting parallelism on a very hot pool.

Execution order:

1. Authenticate, parse, and validate input domains; determine tenant from trusted context.
2. Open transaction.
3. Claim processing rights for the idempotency key, or resolve an existing outcome.
4. Lock the pool; verify status, unit, period, and effective window.
5. Verify current permissions, recipient status, and approval under the chosen synchronization mechanism.
6. Lock the recipient's quota; verify remaining allocatable quota.
7. Deduct from the shared pool, increment allocated total for the recipient, and create the allocation.
8. Consume approval if applicable; write ledger, idempotency result, and outbox event.
9. Commit before returning success to the client.

A consistent lock order could be pool → related permission data → approval → quota → allocation/reservation. When multiple pools or recipients are involved, lock by stable ID order within each group. Administrative, reclamation, and settlement flows must also adhere to the same convention.

Below is the core SQL inside the transaction. This illustrates balance mechanics, not a complete endpoint:

~~~sql
-- Runs in the same transaction as idempotency, permissions, and approval.
SELECT status, epoch_code, unit_code, capacity_units, free_units
FROM credit_pool
WHERE tenant_id = :tenant_id
  AND pool_id = :pool_id
FOR UPDATE;

SELECT cap_units, allocated_units
FROM credit_quota
WHERE tenant_id = :tenant_id
  AND pool_id = :pool_id
  AND beneficiary_id = :beneficiary_id
FOR UPDATE;

-- Enforced at the command layer: :units is a valid positive integer.
UPDATE credit_pool
SET free_units = free_units - :units
WHERE tenant_id = :tenant_id
  AND pool_id = :pool_id
  AND status = 'OPEN'
  AND free_units >= :units
RETURNING free_units;

UPDATE credit_quota
SET allocated_units = allocated_units + :units
WHERE tenant_id = :tenant_id
  AND pool_id = :pool_id
  AND beneficiary_id = :beneficiary_id
  AND allocated_units <= cap_units - :units
RETURNING allocated_units;

INSERT INTO credit_allocation (
    tenant_id, allocation_id, pool_id, beneficiary_id, command_ref,
    granted_units, available_units, reserved_units, spent_units, returned_units
) VALUES (
    :tenant_id, :allocation_id, :pool_id, :beneficiary_id, :command_ref,
    :units, :units, 0, 0, 0
);

-- Next: transition approval state, write ledger,
-- complete idempotency and write outbox, then COMMIT.
~~~

Each `SELECT` must find the exact object; each `UPDATE` must return exactly one row. If the pool is missing, quota is missing, budget is exhausted, or quota is exceeded, the entire transaction must roll back. Never ignore affected row counts and proceed to create an allocation.

If the quota update fails after deducting from the shared pool, rollback restores the shared pool as well. If inserting the allocation violates the unique constraint on `command_ref`, rollback must likewise undo all prior balance changes.

In Java, never catch an exception and return a normal failure result inside a transaction if doing so causes the framework to commit changes already made. Error handling must genuinely mark rollback or exit the transaction boundary with an appropriate exception.

### 8.3. Java command-layer sketch

This is pseudocode illustrating responsibilities and ordering; repositories must be implemented under the same locking protocol:

~~~java
AllocationResult allocate(Actor actor, AllocateCommand cmd, String key) {
    inputValidator.requirePositiveBoundedUnits(cmd.units());
    inputValidator.requireValidKey(key);

    TenantId tenant = actor.verifiedTenant();
    access.requireCanAttemptAllocation(actor, tenant, cmd.poolId());

    RequestHash hash = requestHasher.canonicalHash(
        "ALLOCATE_V1", tenant, cmd
    );

    return transactionRunner.required(() -> {
        IdempotencyDecision idem = idempotency.claimOrReplay(
            tenant, actor.id(), "ALLOCATE_V1", key, hash
        );

        if (idem.isReplay()) {
            access.requireCanReadStoredResult(actor, idem.result());
            return idem.result();
        }

        CreditPool pool = pools.lock(tenant, cmd.poolId());
        access.lockAndRequireAllocationPermission(actor, pool);
        membership.lockAndRequireEligible(tenant, cmd.beneficiaryId());

        ApprovalDecision approval =
            approvals.lockAndValidateIfRequired(actor, pool, cmd);

        CreditQuota quota = quotas.lock(
            tenant, pool.id(), cmd.beneficiaryId()
        );

        // Read time after acquiring required locks.
        Instant decisionTime = databaseClock.currentInstant();
        policy.requireAllocationAllowed(
            pool, quota, approval, cmd, decisionTime
        );

        pools.decreaseFreeOrFail(pool, cmd.units());       // exactly 1 row
        quotas.increaseAllocatedOrFail(quota, cmd.units()); // exactly 1 row

        Allocation allocation = allocations.insert(
            pool, cmd.beneficiaryId(), cmd.commandRef(), cmd.units()
        );

        approvals.consumeIfRequired(approval, allocation.id());
        ledger.appendAllocation(allocation, actor);
        outbox.appendCreditAllocated(allocation);

        AllocationResult result = AllocationResult.created(allocation);
        idempotency.complete(idem.requestId(), hash, result);
        return result;
    });
}
~~~

`lockAndRequireAllocationPermission` and similar names represent synchronization commitments, not mere naming conventions. If the real adapter performs an unlocked read, the design's guarantee is not upheld.

Transaction boundaries must be invoked through an effective mechanism of the framework in use. For example, in some proxy-based Spring configurations, calling a `@Transactional` method internally from the same object bypasses the proxy. Verify that the transaction genuinely spans all changes.

### 8.4. Choosing an appropriate concurrency mechanism

| Mechanism | Condition for correctness | Caveats |
| --- | --- | --- |
| Pessimistic locking on pool and quota | All write paths follow lock order | Easy to reason about; may bottleneck on hot pools |
| Conditional updates | All related updates in one transaction, checking row counts | One successful `UPDATE` does not prove the whole business operation is valid |
| Optimistic locking via version | Check version on all protected data and retry entire command | Checking only allocation version does not protect a shared pool |
| Serializable isolation | Complete transaction boundaries, proper serialization-failure handling | Does not replace authorization, approval, or idempotency |

The pool-locking model in this lesson can be implemented under PostgreSQL Read Committed when all write paths follow the protocol and critical conditions are re-read under locks. If you change isolation levels or remove locks for optimization, re-analyze all interactions.

On deadlocks or serialization failures, retry the entire transaction under a bounded policy. Do not re-run only the last statement. Side effects outside the database must be deferred or have deduplication protocols; otherwise transaction retries could send duplicate notifications or duplicate grants in external systems.

## 9. Idempotency: one request, one effect

### 9.1. Timeouts do not prove a transaction failed

Typical scenario:

~~~text
Client sends command to allocate 120 credits.
Server commits successfully.
Connection drops before client receives the response.
Client resends the command.
~~~

If the second request always creates a new allocation, the recipient gets 240 credits. If the client is disallowed from retrying, a network glitch can leave them uncertain whether the operation succeeded.

Idempotency allows re-sending the same intent without producing additional committed business effects.

### 9.2. Key scope and request fingerprint

A reasonable key scope for the example:

~~~text
(tenant_id, actor_id, operation_version, idempotency_key)
~~~

Within that scope, the server stores:

- Hash of the canonicalized request contents.
- Request identifier and created allocation.
- HTTP status and business response body to replay.
- Processing timestamp and linkage data for tracing.

The hash must include fields affecting the outcome: pool, recipient, credit amount, `commandRef`, and other business fields. Explicitly specify field ordering, defaults, and numeric formatting; do not hash raw JSON that depends on whitespace or property ordering.

If `reason` is recorded into the allocation and audit, include its canonical form in the fingerprint. Do not let a retry alter the reason of an already-committed effect.

Same key with a different fingerprint must be rejected, such as `409 IDEMPOTENCY_KEY_REUSED`. Never execute new content under an old key.

### 9.3. Durable idempotency records

~~~sql
CREATE TABLE credit_idempotency (
    tenant_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    operation_code TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_id UUID NOT NULL,
    request_hash BYTEA NOT NULL,
    response_status INTEGER,
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (
        tenant_id, actor_id, operation_code, idempotency_key
    ),
    UNIQUE (tenant_id, request_id),
    CHECK (
        (response_status IS NULL AND response_body IS NULL)
        OR
        (response_status IS NOT NULL AND response_body IS NOT NULL)
    )
);
~~~

In this lesson's single-transaction design, the record is inserted before business mutations and the response is populated before commit:

1. Attempt `INSERT ... ON CONFLICT DO NOTHING` by the scope key.
2. If the insert succeeds, this transaction owns processing.
3. If a record already exists, read and lock it, compare fingerprints, and replay the completed result.
4. If two transactions arrive with the same key, the unique constraint makes the second wait for the first's decision.
5. If the first transaction rolls back, no committed allocation effect remains tied to that attempt.
6. If the first transaction commits, the second observes the stored result.

Under PostgreSQL Read Committed, the read after an insert conflict should be a subsequent statement so it sees a fresh snapshot. Under other isolation levels, handle potential serialization failures according to the chosen mechanism.

Do not commit a row without a response and process the allocation in a separate transaction while still using this design. If choosing asynchronous processing, design a dedicated request state machine with statuses, claiming, and recovery; that is a different architecture.

A committed idempotency row without a complete result violates the synchronous flow's contract. Do not treat it as permission to allocate again; block it and investigate or recover through a designed procedure.

In this example, **successful outcomes** are stored alongside the effect. Business validation errors roll back the new record as well. Consequently, a retry after conditions change may be re-evaluated. If a product wants to replay deterministic errors too, specify when and how errors are stored; do not promise every response is remembered when the design only stores successes.

### 9.4. HTTP keys and business identities solve two different layers

An idempotency key handles retries from a client within a defined scope. It does not prove a user is allowed to create a new grant.

For instance, the same approved request is submitted by two different actors or with two different keys. Both idempotency rows may be valid, yet only one allocation may exist for that `commandRef`. Combine:

- Uniqueness of the business identifier.
- One-time approval state transition.
- Quota and budget conditions.
- Verification of the approved command's contents.

In a one-command-to-one-allocation model, a `commandRef` conflict must roll back the new transaction. The API can return `409 COMMAND_ALREADY_ALLOCATED`, or return the previous result if it fully verifies that it is the same command and the actor is authorized to read the result. Never catch a unique violation and continue using a PostgreSQL transaction that is in an aborted state.

Key retention must also be designed carefully. After purging idempotency records, an old key can appear brand new. Therefore, never delete the sole proof preventing re-execution of an entitlement that is still valid. Business identities and consumed-approval markers must persist for the appropriate lifecycle of the allocation program.

### 9.5. Replaying results still requires authorization

Do not look up a key and return the response before performing permission checks. The user may have had permissions revoked or changed organizations.

A retry must verify the actor, tenant, and read permission for the result at the current time. If policy allows reading historical transactions created before losing allocation permission, model that history permission separately. Replaying a result must never create additional effects or restore a lost permission.

## 10. Ledger, outbox, and reconciliation

### 10.1. Recording evidence in the same transaction

A ledger represents credit movements between accounts or states. An allocation of 120 can be modeled as:

~~~text
Transfer:
  source = pool.free
  destination = allocation.available
  units = 120
  tenant, pool, epoch, unit = same scope
  business_reference = commandRef
  actor = executing user or service
~~~

The source decreases and destination increases by the same amount. If implementing balanced double-entry entries, define signs and balance-sum rules consistently; do not let each handler choose its own format.

An evidentiary ledger should have these properties:

- Never modify or delete history to "fix balances"; use referencing offsetting entries.
- Attach business identifier, allocation, actor, tenant, and policy version needed for tracing.
- Have appropriate unique keys so one movement cannot be recorded twice.
- Be written in the same transaction as materialized balances.

There is no need to store access tokens, secrets, or entire payloads containing unnecessary data in audit logs.

### 10.2. Events must not precede commit

A common mistake is emitting `CreditAllocated` before commit. Consumers might unlock usage rights while the allocation transaction subsequently rolls back.

If events must go to a broker, write to an outbox in the same transaction. A worker publishes events after commit and may redeliver on retry. Consumers must deduplicate by event ID or appropriate business identifier before applying effects.

An outbox supports reliable event delivery, not "exactly once" across the entire distributed system. If granting credits at an external provider, use a dedicated protocol for command correlation, receiver-side idempotency, and recovery when outcomes are ambiguous.

### 10.3. Reconciling within the same scope

Minimum reconciliation checks for a pool:

~~~text
pool.capacity_units
  = pool.free_units
    + SUM(allocation.available_units
          + allocation.reserved_units
          + allocation.spent_units)

quota.allocated_units
  = SUM(available_units + reserved_units + spent_units)
    for the exact pool and beneficiary

allocation.granted_units
  = available_units + reserved_units + spent_units + returned_units
~~~

Read the tables in a consistent snapshot to avoid false alarms from transactions committing between reads. `SUM` queries must also use wide enough types so summing many rows does not overflow.

Reconciliation is a detection layer, not a substitute for transaction protection during allocation. If discrepancies are found, do not automatically adjust a user's credits downward just to make the equation look clean. Follow a procedure to halt or restrict the faulty write path, identify the root discrepancy, and record an authorized adjustment.

## 11. Designing API and error contracts

Success responses should identify the specific allocation created, credit units, unit code, and period. Do not return only a total balance that is easily mistaken for always-current state.

~~~json
{
  "allocationId": "allocation-789",
  "poolId": "pool-001",
  "beneficiaryId": "user-123",
  "units": 120,
  "unitCode": "TASK_CREDIT",
  "epochCode": "PERIOD-A",
  "commandRef": "approved-request-456"
}
~~~

If the original response includes post-allocation balances, a replayed response reflects the time of the original transaction. To inspect current balances, the client calls the appropriate read API.

An illustrative error contract:

| Scenario | Suggested response | Business effect |
| --- | --- | --- |
| Malformed or out-of-range units | `400 INVALID_UNITS` | None |
| Unauthorized object access | `403` or `404` per existence-hiding policy | None |
| Pool closed or expired | `409 POOL_NOT_ALLOCATABLE` | None |
| Insufficient budget or quota exceeded | `409 INSUFFICIENT_CREDIT` / `QUOTA_EXCEEDED` | Full rollback |
| Approval no longer valid | `409 APPROVAL_NOT_USABLE` | Full rollback |
| Same key, different content | `409 IDEMPOTENCY_KEY_REUSED` | Does not execute new content |
| Business command already used | `409 COMMAND_ALREADY_ALLOCATED` or authorized replay | No extra grant |
| Unknown result due to dropped connection | Client retries with same key and content | Resolves or completes exactly one effect |

This is a convention for the example API, not a mandatory mapping for every system. Agree on semantics with clients and avoid leaking balances or object existence outside authorized scope.

For batch allocations, explicitly define whether the entire batch is atomic or each line has an individual outcome. If lines are processed independently, each line needs its own business identifier and deduplication mechanism; retrying the whole batch must not re-allocate lines that already succeeded.

## 12. Testing logic-attack scenarios

Tests must inspect both the response and committed state. Returning the right error code while the shared pool was still deducted is still a failure.

### 12.1. Data and authorization

| Test case | How to exercise | Result to prove |
| --- | --- | --- |
| Negative, zero, fractional, out-of-range units | Send payload directly, bypassing UI | Rejected; no allocation or ledger created |
| Integer overflow | Use values near type bounds, try overflowing cap | No wrap-around, no out-of-policy credit grant |
| Switch pool to another tenant | Tenant A actor calls tenant B pool | Neither accesses nor modifies tenant B data |
| Switch recipient to another tenant | Keep valid pool but swap beneficiary | Rejected before effects; does not auto-create quota for outsider |
| Self-assert role or approval | Add `actorRole`, `approved`, `skipApproval` | Does not alter server decision |
| Self-allocate when forbidden | Allocator sets beneficiary to themselves | Blocked per actor–beneficiary relationship |
| Modify request after approval | Change units, pool, or recipient | Old approval cannot be used |
| Split requests to evade threshold | Send multiple commands below threshold in one period | Cumulative total enforced if policy requires |
| Replay after losing permission | Complete transaction then revoke permission before retry | No extra allocation; history access follows policy |

### 12.2. Concurrency and duplicate requests

Use a real database with the same locking behavior as production. Mock repositories usually cannot reproduce race conditions.

**Case A — Two different keys contending for the shared pool**

~~~text
Initial:
  Pool: capacity = 100, free = 100
  Two recipients: quotas sufficiently large
  Two distinct commandRefs, each allocating 80

Run two transactions concurrently.

Expected:
  Exactly one allocation succeeds.
  The other fails because only 20 remains.
  Total allocated = 80.
  free = 20.
  No ledger or outbox remnants from the rolled-back command.
~~~

**Case B — One recipient contending for quota**

~~~text
Initial:
  Pool: free = 1,000
  Recipient: cap = 100, allocated = 0
  Two distinct commands, each allocating 80

Expected:
  Exactly one allocation of 80.
  quota.allocated = 80.
  pool.free = 920.
  Failed command causes no additional pool reduction.
~~~

**Case C — Same key, same content**

Send multiple parallel requests with the same actor, tenant, operation, key, and fingerprint. After handling or retrying transient errors per contract:

- Only one allocation is committed.
- Only one ledger effect exists for the grant.
- All successful responses point to the same allocation.
- Pool and quota change only once.

**Case D — Same key, different content**

Have two requests contend on the same key with different recipients or credit amounts. Only one fingerprint attaches to a successful effect; the request with differing content hits a conflict. No second grant occurs.

**Case E — Different keys, same commandRef**

Submit the same approved command with two keys, potentially via two authorized actors. The result must be a single allocation; approval is consumed only once.

**Case F — Approval or pool changes while waiting**

Make an allocation command wait on a lock, then close the pool or expire the decision via the appropriate protocol. Once the command acquires the required locks, it must evaluate current state and time per policy, not stale pre-wait check results.

Use barriers or latches to steer transactions to the contention point. Sequential runs or random `sleep` calls do not prove concurrency correctness.

### 12.3. Mid-step failures and recovery

Inject faults at meaningful points:

1. After deducting the pool but before updating quota.
2. After increasing quota but before inserting the allocation.
3. After creating the allocation but before consuming approval.
4. After writing the ledger but before completing idempotency.
5. After commit but before the client receives the response.
6. After the outbox publishes an event but before marking it sent.

For points 1–4, the entire transaction must roll back: no orphaned balance change, allocation, approval, or durable event remains.

For point 5, retrying with the same key must return the committed allocation. For point 6, the consumer receives a duplicate event without producing duplicate effects.

In addition, pit release and consume against each other on the same reservation; only one branch may win. Test reclaim concurrently with reserve to prove a credit cannot simultaneously return to the pool and be reserved for a user.

### 12.4. Sequence-based invariant testing

Instead of testing single endpoints in isolation, generate action sequences:

~~~text
allocate → reserve → release → reserve → consume → reclaim
~~~

After each committed step, verify:

- All balance components are non-negative.
- The conservation equation holds per pool, period, and unit.
- Quotas match total recipient commitments and never exceed cap.
- No two allocations share the same business identity.
- No single-use approval is consumed multiple times.
- Failed commands leave no partial changes.

This is model-based or property-based testing. It is especially useful when individually valid operations produce invalid states in combination, such as repeated release followed by reclaiming credits that were already returned.

## 13. Design flaws to catch during review

| Problematic design | Why it creates risk | Fix |
| --- | --- | --- |
| UI disables allocate button while API still accepts | Client is not a trust boundary | Enforce command rules on server and database |
| Read balance, check, then store new value | Lost updates under concurrency | Lock or conditional update in a transaction |
| Lock only the newly created allocation row | Leaves shared pool and quota unprotected | Synchronize on contended resources |
| Split pool deduction and allocation creation into two transactions | Mid-way failure breaks conservation | Single transaction for complete local effects |
| Redis cache as sole deduplication proof | Cache loss or key expiry enables re-allocation | Durable proof in the same transaction as the effect |
| Trust JWT role to approve every pool | Role does not describe current object relationships | Check pool scope, tenant, and policy |
| Uniqueness only on idempotency key | Two new keys still reuse the same entitlement | Add business identifier and approval state |
| Write audit or emit event before commit | Leaves evidence or side effects of failed transactions | Ledger in transaction, outbox for external systems |
| "Fix" balances by deleting history | Destroys traceability and recovery | Authorized adjustment entries |
| Optimize by removing pool locks without changing verification model | Increases parallelism while dropping safety point | Redesign atomic mechanism and test for races |

## 14. Completion criteria for an allocation flow

Before considering a credit allocation flow production-ready, clearly answer:

- Which tenant, unit, period, and source do the credits belong to?
- What are the conservation and quota formulas?
- On which objects, for whom, and up to what limit can the actor allocate?
- Does the approval content match the exact command being executed?
- How is a business allocation identified when the client changes keys?
- Where are two requests contending for pool or quota serialized?
- If any write step fails, do all effects roll back?
- If a response is lost after commit, how does the client retrieve the outcome?
- Do reserve, consume, release, reclaim, and expiry uphold the same invariants?
- Can ledger, events, and balances be reconciled in a consistent snapshot?

The essence of safe allocation is that every grant must have **a valid source, a valid recipient, valid authority, and an atomic, traceable effect**. Idempotency handles retries; business identifiers prevent reusing the same entitlement; transactions keep invariants true when multiple operations run concurrently.

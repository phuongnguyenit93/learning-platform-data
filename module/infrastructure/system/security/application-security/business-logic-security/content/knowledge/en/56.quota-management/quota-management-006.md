# Quota delegation: delegating limits without inflating the total budget

## 1. What is quota delegation?

In the **Quota Management** chapter, quota delegation allows an authorized subject to allocate a portion of its own limit to another subject. For example, an organization has 1,000 report exports per month, grants 400 to group A and 300 to group B. Group A may be allowed to sub-allocate a portion to project A1.

This is a business rule, not just a numeric update. If the system lets two groups claim the last remaining budget slice, refunds already consumed quota upon revocation, or permits out-of-scope sub-delegation, total consumption can exceed the contract even though every individual request looks valid.

This lesson falls under **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**: protecting business invariants, state machines, object-level authorization, transactions, and idempotency against approval bypass, parameter tampering, misuse of permissions, and duplicate requests.

Three permissions must be separated:

| Permission | Meaning | Does not automatically include |
| --- | --- | --- |
| Use quota | Execute work and consume an allowed amount | Permission to grant quota to others |
| Manage allocation | Grant, increase, or reclaim budget within scope | Permission to mint additional root budget |
| Delegate management authority | Allow recipients to sub-allocate downward | Permission to expand tenant, resource, or duration |

A group holding 400 exports does not automatically have permission to delegate 400 exports. Management authority and managed quantities must be verified independently.

## 2. Choose the model before writing formulas

### 2.1. Model used in this lesson: pre-earmarked budget

This lesson uses a **periodic consumable hard quota**, measured in integer report export counts:

- Each tree belongs to one tenant, one resource type, one unit, and one period.
- Root receives budget from a contract or valid add-on purchase.
- When granting to a child, the parent earmarks that amount; the parent can no longer spend it elsewhere.
- Each node has at most one parent within the same tree/period.
- Only authorized nodes may sub-delegate; depth limits are enforced by the server.
- Moving a node to another parent within the same period is disallowed in this example model.
- All mutations are decided on a primary DB under a unified transaction protocol.

These choices keep conservation clear. They are design policies for the example, not universal mandates for every quota system.

### 2.2. Do not mix with shared caps

Another model only sets caps per group while letting all groups contend for the organization's shared budget. The sum of group caps can then exceed the root cap, provided every usage atomically checks and deducts the shared budget.

That is a different model from pre-earmarking. Never let a parent spend budget already earmarked to a child while letting the child check only its own balance, and expect total usage to stay below root.

Consumable count quotas also differ from concurrency limits. A slot may be reclaimed only when work no longer holds it per execution protocol; an expired TTL does not by itself prove work on another machine has stopped. This lesson does not use a concurrency slot model.

## 3. Allocation tree example and conservation formulas

### 3.1. Meaning of quantities

For each node in a period:

~~~text
B = budget_amount       : budget currently held by the node
U = used_amount         : amount consumed directly at the node
R = reserved_amount     : amount directly reserved at the node
D = delegated_amount    : total budget currently held by direct child nodes
F = free_amount         : remaining amount the node can delegate or spend itself

F = B - U - R - D
~~~

Invariants:

~~~text
B >= 0, U >= 0, R >= 0, D >= 0
U + R + D <= B
D(parent) = SUM(B(child)) within the same tree and period
~~~

`U` is **direct** consumption, not the subtree sum. `D` includes all budgets children still hold for that period, including portions children already spent or reserved. Do not sum only children still in active state.

A child consuming quota does not automatically reduce its parent's `D`. If `D` were reduced by what a child just spent, the parent could grant that already-spent portion to another child.

### 3.2. Illustrative tree

~~~mermaid
flowchart TD
    O["Organization: B = 1000"]
    A["Group A: B = 400"]
    B["Group B: B = 300"]
    A1["Project A1: B = 120"]
    O --> A
    O --> B
    A --> A1
~~~

Suppose:

| Node | B | Direct U | Direct R | D to children | F |
| --- | ---: | ---: | ---: | ---: | ---: |
| Organization | 1,000 | 0 | 0 | 700 | 300 |
| Group A | 400 | 60 | 40 | 120 | 180 |
| Group B | 300 | 0 | 0 | 0 | 300 |
| Project A1 | 120 | 50 | 10 | 0 | 60 |

Group A only has 180 left to spend itself or grant anew, not 300. The 120 earmarked to A1 cannot simultaneously sit in A's spendable wallet.

Branch A's total used amount is 110, consisting of 60 directly at A and 50 at A1. The number 110 serves aggregate reporting; never overwrite `U(A)=60` with 110 while still subtracting `D(A)=120` in the formula.

### 3.3. Tree-wide formula

Assuming no adjustments or new root budget in the period:

~~~text
B(root)
= SUM(U(node)) + SUM(R(node)) + SUM(F(node))
  across all nodes in the tree
~~~

In the table above:

~~~text
1000 = 110 used + 50 reserved + 840 free across nodes
~~~

Do not add `D` to the right-hand side because it represents the same budget already counted in child nodes. The tree-wide formula detects both budget duplication and double-counting bugs.

## 4. Business invariants on scope and authority

### 4.1. Delegated rights can only narrow

A delegation must satisfy:

~~~text
child.tenant = parent.tenant
child.resource_type = parent.resource_type
child.unit = parent.unit
child.period_id = parent.period_id

child.allowed_scope ⊆ parent.allowed_scope
child.valid_from >= parent.valid_from
child.expires_at <= parent.expires_at
child.expires_at <= period.end_at
~~~

If a hard contract expiration exists, child expiration must not exceed it either. Period and delegation bounds must be checked at operation admission time, not only when creating the record.

A child's sub-delegation authority must not exceed what the parent is allowed to pass down. The server checks depth and `can_delegate` policy; never trust client-submitted fields like `admin=true` or `delegation_depth=0`.

For complex scopes, "subset" is not mere string comparison. For example, access to workspace W does not imply another workspace with the same name; access to model X does not include a costlier model just because they share a product family.

### 4.2. Object-level authorization checks

Being logged in or holding a "team admin" role is insufficient. Verify the caller has management authority over the source node, permission to grant to the target node, and valid node relationships within the current tenant/tree.

Receiving quota does not automatically grant membership, data access, or resource operation permissions. A user with 10 export credits still needs read permission on the data they want to export.

OWASP recommends default-deny and checking authorization on every request. For delegation, parent/child relationships and object scopes must be verified at the actual operation. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 4.3. No cycles and no cross-branch shortcuts

The tree must contain no self-loops or cycles like `A → A1 → A`. Never give a node multiple parents if the accounting model assumes a single parent.

The example disables reparenting within a period. If a product requires moving branches, a dedicated business workflow must settle budgets, reservations, and history; never mutate `parent_id` via a generic object-update API.

Depth and node-count limits also bound inspection and revocation costs. Rate limits only aid operations; they do not replace cycle-free or budget-cap invariants.

## 5. Data and state machines

### 5.1. Minimal entities

| Entity | Notable fields | Role |
| --- | --- | --- |
| `quota_pool` | Tenant, resource, unit, period, root budget, status/version | Budget source and tree guard |
| `quota_bucket` | Pool, subject, parent, B/U/R/D, scope, validity, version | Quota account of a node |
| `quota_delegation` | Parent/child, scope, policy snapshot, state | Management basis and allocation source |
| `quota_reservation` | Bucket, job, quantity, deadline, state | Pre-execution quantity hold |
| `quota_command` | Key, payload hash, operation kind, outcome | Duplicate effect prevention |
| `quota_ledger` | Grant, return, reserve, capture, release, adjustment | Quantity origin reconciliation |
| `outbox_event` | Event ID, aggregate version, command | Post-commit change emission |

Bucket records and delegation edges must point to the same verified relationship; never maintain two conflicting parent/child structures and pick whichever is convenient per API.

`delegated_amount` is an aggregate figure enabling fast conditional updates. Every change to `B(child)` must update `D(parent)` in the same transaction. Periodic reconciliation verifies aggregate values against detailed sources.

### 5.2. Delegation lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Active: Atomic approval and budget grant
    Requested --> Rejected: Ineligible
    Active --> RevokedDraining: Revoke new-work admission rights
    Active --> ExpiredDraining: Delegation reached expiration
    RevokedDraining --> Closed: Reservations and subtree settled
    ExpiredDraining --> Closed: Reservations and subtree settled
    Rejected --> [*]
    Closed --> [*]
~~~

`REQUESTED` is merely an intent and grants no spending right yet. In the example, budget is not reserved at request time; at approval time, re-check free amount, scope, and current version.

`CLOSED` does not mean spent budget is deleted from the period. Records and accounting links must remain so consumed amounts continue occupying root budget.

Time can invalidate a delegation even while its status column still says `ACTIVE`. Checking a new request must validate timestamps rather than waiting for a background job to flip the status.

### 5.3. Reservation lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Held
    Held --> Captured: Valid job completed
    Held --> Released: Valid hold cancellation
    Held --> TimedOut: Deadline reached per policy
    Captured --> [*]
    Released --> [*]
    TimedOut --> [*]
~~~

Reserving `q` changes `F -= q, R += q`. Capturing changes `R -= q, U += q`. Releasing changes `R -= q, F += q` without reducing `U`.

A reservation deadline must not outlive the accepted delegation chain or quota period. The example model lets reservations accepted before revocation finish within their locked scope before the deadline. Revocation blocks new work; it does not automatically turn accepted reservations into free budget.

If the product needs to cancel running work too, it must coordinate stopping workers and confirming results. Never refund quota solely on a timeout while workers can still commit external effects.

## 6. Granting or increasing delegation in a transaction

### 6.1. A shared guard for the tree

The example prioritizes correctness with an easily verified protocol:

1. Resolve the pool from tenant-verified server data.
2. Lock the `quota_pool` row.
3. Lock affected buckets in a deterministic ID order.
4. Re-read ancestor paths, permissions, and states after acquiring locks.
5. Obtain the decision timestamp from the authoritative clock.
6. Verify and persist all changes in the same transaction.

Every writer must obey the protocol, including consumption, sub-delegation, returns, revocations, expirations, adjustments, and admin jobs. Locking the pool does not lock every bucket automatically; it works because every writer passes through that guard.

PostgreSQL `SELECT ... FOR UPDATE` locks selected rows and makes conflicting writers/lockers wait. See [PostgreSQL 18 Row Locking Documentation](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

This baseline can reduce throughput on very hot pools. Partitioning locks or delegating budgets across regions requires a differently proven conservation protocol, never simply dropping the root lock while keeping the same formulas.

`quota_pool` holds the guard and contractual budget basis; `B(root)` is the accounting figure of the root bucket. If storing both, update them consistently from valid budget-grant operations rather than letting them drift into two independently editable sources.

### 6.2. Flow for granting to a child node

~~~text
BEGIN on primary DB
  Lock pool and buckets per protocol.
  Verify tenant, actor, parent/child relationship, and scope.
  Check prior command:
    same key, same payload -> return history, do not re-grant;
    same key, different payload -> report conflict.

  Re-read states, expirations, and permissions along the full ancestor path.
  Verify approval remains valid if required by policy.
  Verify matching resource/unit/period and no cycle.
  Verify amount > 0 and amount <= F(parent).

  Increase D(parent) by amount.
  For new child node: create B(child) = amount, child U/R/D = 0.
  For budget increase: increase B(child) by same amount.
  Insert/update delegation edge and version.
  Write ledger, command, audit, outbox.
COMMIT
~~~

If creating the child fails after incrementing `D(parent)`, the entire transaction must roll back. Never keep one side written and hope a later event fixes the other.

Approval flows must also re-check current balances. "200 was free at request time" does not prove "200 is free at approval time." An executed request needs uniqueness or a terminal state so it cannot be re-applied under a different command key.

### 6.3. Conditional update on the parent node

Illustrative SQL for reserving budget for a child:

~~~sql
UPDATE quota_bucket
SET delegated_amount = delegated_amount + :amount,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND pool_id = :pool_id
  AND id = :parent_bucket_id
  AND status = 'ACTIVE'
  AND :amount > 0
  AND budget_amount
      - used_amount
      - reserved_amount
      - delegated_amount >= :amount
RETURNING id, version;
~~~

Placeholders must be bound via the driver. The query assumes counters are valid and time, ancestry, scope, and approval conditions were checked under the guard.

Each new grant must update exactly one parent row. If zero rows return, do not create the child. If a row returns but child creation/update fails, roll back both.

Row-level arithmetic constraints can use non-negativity checks and progressive subtraction to avoid integer addition overflow:

~~~text
used_amount <= budget_amount
reserved_amount <= budget_amount - used_amount
delegated_amount <= budget_amount - used_amount - reserved_amount
~~~

Counters must be `NOT NULL`. In PostgreSQL, `CHECK` is not a mechanism to guarantee sums across other rows remain valid; documentation explicitly notes the limits of checks referencing data outside the current row. See [PostgreSQL CHECK Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html#DDL-CONSTRAINTS-CHECK-CONSTRAINTS).

Therefore, the `D(parent) = SUM(B(child))` invariant requires an atomic update protocol, relational constraints, and proper reconciliation; never declare safety solely because each row has `CHECK >= 0`.

### 6.4. When using Serializable or optimistic locking

PostgreSQL Serializable may force applications to retry upon serialization conflicts. Never assume setting an isolation level removes error-handling responsibilities. See [PostgreSQL 18 Transaction Isolation Documentation](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-SERIALIZABLE).

With version/CAS, conflicts must trigger re-reading all required bases, including free capacity and ancestor state. Never blindly retry a decision computed before a delegation was revoked.

All retries still require command idempotency. Never perform HTTP calls or non-rollbackable side effects mid-transaction and expect transaction retries to be safe.

## 7. Consuming delegated quota

### 7.1. New admission must inspect the entire ancestor path

A request consuming quota at A1 must check:

- The subject is authorized to use bucket A1 for this job.
- The pool is accepting new work and matches the period.
- A1 and all ancestor delegations remain valid.
- Resource, unit, scope, and business conditions match.
- Requested quantity is positive and does not exceed `F(A1)`.
- No equivalent command/job effect has already been accepted.

Do not check only that A1 is `ACTIVE`. If A has been revoked, A1 must not keep accepting new work through another endpoint or a stale token.

In the pre-earmarked model, do not deduct root quota again each time A1 spends. That budget is already held in its ancestors' `D`. Deducting earmarked budget and summing child usage in the same formula double-charges the cost.

### 7.2. Reserve, capture, and release

For example, A1 has `B=120, U=50, R=10, D=0`, so `F=60`.

- Admit a new 20-unit job: `R=30, F=40`.
- Job finishes and captures 20: `U=70, R=10, F=40`.
- If cancelled before spending and releasing 20 instead of capturing: `U=50, R=10, F=60`.

None of the three actions changes `B(A1)` or `D(A)=120`.

Capture must link to a real reservation, matching bucket, job, and held quantity. Clients must not submit another group's reservation or a capture amount larger than what remains held.

If a job consumes only part of a hold, define a policy for capturing/releasing the remainder. The lesson assumes closing reservations from verified outcomes; there is no self-service API letting callers arbitrarily claim "used less" to reclaim budget.

### 7.3. Unknown outcome does not mean unconsumed

If a worker times out after an external system may have accepted the job, do not auto-release quota and grant it to someone else. Query, reconcile, or hold an unsettled state that still occupies `R`.

To release at deadline, guarantee the job can no longer produce external effects beyond what was recorded. Without that guarantee, the deadline stops new intake/execution while the uncertain budget stays held for reconciliation.

A quota reservation only records earmarked quantity. It does not replace data access permissions or an independent safety lock capable of halting work for risk reasons.

## 8. Returning quota and revoking delegation

### 8.1. Return only free capacity

For a child to return Δ to its parent:

~~~text
0 < Δ <= F(child)

B(child) -= Δ
D(parent) -= Δ
~~~

Both updates share the same transaction. Do not increase `B(parent)`: the parent already owned that budget; it merely moves from child-earmarked to parent-free.

Example where A has 180 free. Return 180 to root:

~~~text
B(A): 400 -> 220
D(root): 700 -> 520
F(root): 300 -> 480

U(A)=60, R(A)=40, D(A)=120 remain unchanged
~~~

Returning 400 would be wrong because that budget backs spent, reserved, or sub-delegated work down to A1.

Releasing a reservation at a child can increase `F(child)`. That portion becomes `F(parent)` only after a valid return operation; a release does not automatically credit both levels.

### 8.2. Revocation comprises blocking authority and settling quantities

Revoking branch A can follow two phases:

1. Under the guard, transition A to `REVOKED_DRAINING` and bump its version. All new admissions in the branch must see that A no longer permits intake.
2. Reclaim free capacity bottom-up from leaves; continue processing already accepted reservations per policy while retaining consumed amounts and unsettled obligations.

In the example, A1 can return 60 free to A:

~~~text
B(A1): 120 -> 60
D(A): 120 -> 60
~~~

After A returned the initial 180, A now has another 60 free to return up to root:

~~~text
B(A): 220 -> 160
D(root): 520 -> 460
F(root): 480 -> 540
~~~

The remaining 160 in branch A backs 110 used and 50 reserved. Never treat all 160 as re-allocatable merely because the branch was revoked.

When the 50 reserved finishes:

- If validly captured, it becomes used and continues occupying the period's budget.
- If verified released, it becomes free and can return upward across edges.
- If outcome is unknown, keep holding the obligation to prevent double re-allocation.

### 8.3. Never delete history to manufacture balance

Do not compute `D(parent)` by filtering only active delegations. Revoked/closed nodes that still hold spent budget remain part of conservation for the period.

Never delete child nodes or edges so spent amounts vanish from totals. History can be archived to another reconciliation structure, but must preserve the same budget obligations without creating new free capacity.

In the example model, revocation does not automatically refund `U`. If a product allows refunding spent quota due to service errors, that is a separate adjustment command citing the original transaction, bounding refund amounts, and requiring approval if needed.

## 9. Expiration, period rollover, and root budget changes

### 9.1. Timestamps and quota periods

A new admission must satisfy:

~~~text
valid_from <= decision_at < expires_at
period.start_at <= decision_at < period.end_at
~~~

Check time after acquiring necessary locks. A request arriving before period end that waits on a lock past the boundary must not use request arrival time to bypass the deadline.

When a delegation expires, free capacity may return to the parent if policy and parent validity still allow usage. However, the child's consumed amount must stay in the old period's accounting.

Delayed background jobs must not extend admission authority. When the status column still says `ACTIVE` past expiration, new requests must still be blocked.

### 9.2. Create new period buckets instead of resetting old rows

Use a stable `period_id` across all buckets, reservations, commands, and ledgers. At period rollover, create a new budget and allocation tree per policy; never set `U=0` on rows still referenced by old-period workers.

Which period a job outcome belongs to must be determined from the accepted reservation/command, not when a callback arrives. Late callbacks must not reduce or inflate the new period's balance simply because it is current.

Unsettled obligations from the old period must stay in the old period. If rollover exists, execute it via source/target ledger entries with unique identifiers and clear rules on eligible amounts. Never carry over used or uncertain amounts as if unspent.

### 9.3. Raising or lowering root budget

Only authoritative sources may raise `B(root)`, such as a confirmed purchase or approved admin decision. Delegation is not a quota minting source.

Lowering root budget must not make invariants negative. If the new budget is below current used, reserved, and branch-delegated amounts, follow an explicit policy: apply next period, reclaim free capacity first, or block new admissions and reconcile.

Never edit limits directly and ignore existing obligations. Plan changes also must not erase usage history or recreate budgets for the same period.

## 10. Abuse sequences to detect

| Action sequence | Goal | Protection point |
| --- | --- | --- |
| Two parallel delegations claiming the last slice | Grant beyond parent budget | Guard, conditional update, and transaction |
| Retrying quota grant with same or different keys | Receive budget multiple times | Command idempotency and business request uniqueness |
| Receiving quota then toggling `can_delegate` | Gain unauthorized sub-delegation rights | Server-decided management authority |
| Swapping `parent_id`, tenant, or source bucket | Draw quota from another branch | Object-level authorization and tree relationships |
| Creating cycles or multiple parents | Multiply budget sources / bypass ancestor checks | Topology constraints and edge-creation protocol |
| Swapping resource/unit | Use cheap quota for expensive work | Check resource type, unit, and scope |
| Sending negative, huge, or null amounts | Inflate balance, overflow, or skip checks | Data types, `NOT NULL`, and arithmetic checks |
| Revoking child after child spent quota | Reclaim spent amounts to re-grant | Return only `F`, keep `U/R/D` obligations |
| Deleting/closing edge so parent ignores it | Make consumed amounts vanish | Period-based accounting, not filtering active only |
| Using old token after ancestor revocation | Keep admitting work at leaf node | Check ancestor path status and versions |
| Timing out worker then requesting release | Reuse potentially spent capacity | Reconcile uncertain outcomes, no early refund |
| Routing old-period callback into new bucket | Spend or refund in wrong period | Reservations/commands bind to original pool and period |
| Self-creating and self-approving exceptions | Bypass governance limits | Independent approval authority if policy requires |
| Changing plan to reset counters | Get fresh quota in same period | Buckets and ledger stay tied to grant sources |

Test these sequences in a controlled environment with test tenants and accounts. Valid JSON, signed tokens, or generic admin roles do not prove a budget operation is valid.

## 11. Idempotency, approvals, and distributed processing

### 11.1. Identifying commands and source business actions

An idempotency scope can be:

~~~text
(tenant_id, pool_id, operation_type, idempotency_key)
~~~

Canonicalized payload hashes must include source/target nodes, quantity, resource, unit, period, scope, expiration, and business-relevant approval references.

Same key with different payload must conflict. Same key with same completed payload returns historical results after checking read permission, without re-running the budget transfer.

An old successful delegation result does not prove the delegation is currently active. Never reopen a revoked branch just because a client retried its creation command.

Client-chosen idempotency keys do not prevent submitting multiple new keys for the same allocation ticket. Add source-business invariants, such as allowing an approval request to apply once or capturing a reservation once.

### 11.2. Approvals must bind to current evidence

If large grants require approval, the approval record must specify requester/approver, tenant, source/target nodes, max quantity, scope, duration, and expected version.

At execution time, still re-verify:

- Approver holds authority within this scope.
- Request was not cancelled, expired, or previously used.
- Node and ancestor path have not transitioned to invalid states.
- Sufficient `F(parent)` exists at execution time.
- Payload was not modified post-approval to target another node or raise quantity.

Never use one approval ID as a blanket permission for all delegations. A root-budget top-up exception must also remain distinct from authority merely to distribute existing budget.

### 11.3. Events are not fresh budget mints

Write ledger, command, and outbox in the same local transaction. Consumers may receive duplicate or out-of-order events; event IDs and versions help identify them, but must never add quota again upon every "granted" notification.

Caches may display trees/budgets, yet admission and delegation still require the authoritative source per chosen model. A delayed cache event must not restore revoked sub-delegation authority.

If consumers reconstruct state from deltas, check sequence numbers or reload snapshots on missing events. Never take the highest version alone and assume all intermediate quantity changes applied.

### 11.4. Delegating budgets to independent regions or agents

Pre-earmarking can extend to allocating dedicated chunks to regions. Delegated budget remains locked at the parent until evidence proves unused portions were returned or settled.

Disconnection does not prove an agent has not spent budget. Never re-grant the entire chunk to another agent while the old agent can still spend it.

Signed tokens/leases require quantity caps, scope, period, expiration, unique identifiers, and consumption controls at the execution site. Signatures do not prevent spending the same token multiple times if receivers do not coordinate or lack separate budget grants.

Fencing/versions work only when the effect executor actually checks them. If a disconnected agent can act without checking current generation, bumping a central version alone does not permit safe reallocation.

Multi-region models need clear rules for revocation, lease expiration, clocks, and uncertain work. Never claim a global hard quota just because every region maintains a local counter.

## 12. Java illustration: checking quantities before planning a grant

The code below calculates only the arithmetic portion for a new delegation. It does not handle permissions, periods, topology, DB locks, or commits:

~~~java
public final class QuotaDelegationMath {
    public record Balance(
            long budget,
            long used,
            long reserved,
            long delegated) {

        public Balance {
            if (budget < 0 || used < 0 || reserved < 0 || delegated < 0) {
                throw new IllegalArgumentException("Negative quota");
            }

            // Progressive subtraction check; never sum counters before checking.
            if (used > budget
                    || reserved > budget - used
                    || delegated > budget - used - reserved) {
                throw new IllegalArgumentException("Inconsistent quota");
            }
        }

        public long free() {
            return budget - used - reserved - delegated;
        }
    }

    public record NewDelegationPlan(
            long parentDelegatedAfter,
            long childBudget) {}

    public static NewDelegationPlan planNewDelegation(
            Balance parent, long amount) {
        if (parent == null) {
            throw new IllegalArgumentException("Missing parent");
        }
        if (amount <= 0 || amount > parent.free()) {
            throw new IllegalArgumentException("Insufficient free quota");
        }

        return new NewDelegationPlan(
                Math.addExact(parent.delegated(), amount),
                amount);
    }
}
~~~

With `Balance(400, 60, 40, 120)`, `free()` is 180:

- Granting 180 plans `parentDelegatedAfter=300` and `childBudget=180`.
- Granting 181 must be rejected.
- Negative or zero amounts must be rejected.
- Inconsistent counters must never be silently rounded or clamped to 0.

In a real service, read balances under the transaction protocol, verify full context, then write both parent and child atomically. Never compute plans from cached responses or client payloads and update multiple independent endpoints.

If quotas support fractional values, use fixed decimal types and explicit unit-conversion/rounding rules. Avoid inconsistent conversions where delegating one unit down allows returning more than one unit up.

## 13. Testing invariants and attack scenarios

### 13.1. Business test matrix

| Category | Scenario | Outcome to prove |
| --- | --- | --- |
| Allocation | Grant exactly `F(parent)` | Parent has `F=0`, child gets exact amount |
| Over-limit | Grant `F+1` | No counter or edge changes |
| Arithmetic | Amount 0, negative, null, huge | No reverse addition or overflow |
| Scope | Different tenant/resource/unit/period | Rejected; no leak or cross-budget transfer |
| Permissions scope | Child requests broader scope than parent | Scope never widens |
| Sub-delegation | Recipient lacks `can_delegate` | Cannot create new child nodes |
| Topology | Self-loop, cycle, second parent | Tree model remains unbroken |
| Approval | Mutate amount/node post-approval | Payload outside approved basis never applies |
| State | Ancestor revoked while leaf is active | No new jobs admitted |
| Validity | At deadline or period end | No new admissions |
| Usage | Child captures reserved amount | `U` rises, `R` drops, parent `D` unchanged |
| Return | Child has U/R/D and tries returning full B | Only free portion can be returned |
| Revocation | Revoke branch with spent and reserved quota | Remaining obligations are never re-allocated |
| History erasure | Close delegation that spent quota | Parent does not gain extra `F` |
| Late callback | Old-period result arrives after reset | Settles to original period |
| Retry | Lost response after commit | Never grants or returns quantity twice |
| Different keys | Same business request, multiple keys | Business invariant blocks duplicate effects |
| Rollback | Error after raising `D` before creating child | Parent/child/ledger/command all roll back |
| Ambiguous worker | Timeout where external effect may have occurred | Never releases unverified quantity |
| Root change | Lower below current obligations | Never makes invariants negative or deletes history |

Verify figures after commit/rollback, not just HTTP status codes. Reconcile B/U/R/D/F, parent/child edges, reservations, ledger, commands, and events.

### 13.2. Coordinated concurrency testing

Use two DB connections and synchronization barriers in the test suite:

1. Parent only has `F=100` left.
2. Two requests with different keys both request granting 80.
3. Force them to contend on the guard/update step rather than running sequentially by chance.
4. Confirm only one succeeds; the other re-reads and gets rejected or retries to a valid outcome.
5. Total `D` increases by 80, never 160.

Also test:

- Child grant and parent self-reserve racing for the last slice.
- Child return and child reserve racing for the same free capacity.
- Ancestor revocation racing new admission at a leaf node.
- Concurrent double capture or double release of the same reservation.
- Revocation racing a sweeper on the same branch.
- Period rollover racing callbacks from old reservations.

Expectations must be written relative to the serialization point. If admission committed before revocation under the guard, the reservation may proceed per policy. If revocation committed first, new admission must be blocked.

### 13.3. Sequence and tree-wide reconciliation testing

Generate sequences:

~~~text
grant root budget
→ grant to A
→ A grants to A1
→ A1 reserves
→ retry delegation
→ A1 captures or releases
→ revoke A
→ return free capacity bottom-up from leaves
→ late callback
→ cross into new period
~~~

After each step, verify:

~~~text
F(node) >= 0
D(parent) = SUM(B(child))
no cycles, no cross-tenant/pool/period links
B(root) = SUM(U) + SUM(R) + SUM(F)
~~~

If top-ups or adjustments occur, extend reconciliation with valid source entries. Every budget increase must trace to a valid basis, never appearing simply because a status transitioned from active to closed.

The code/SQL and pseudocode in this lesson are design illustrations, not a complete integrated implementation.

## 14. Operations, audit, and data remediation

Delegation audits should answer who transferred how much, from which source to whom, and under which permission/approval:

- Tenant, pool, period, resource, and unit.
- Actor, source/target nodes, ancestor path, and relevant versions.
- Requested amount, applied amount, before and after B/U/R/D.
- Command ID, properly handled idempotency key, and original business reference.
- Approval, policy snapshot, decision time, and effective expiration.
- Related ledger, reservation, job, and event entries.

Do not log tokens or unnecessary sensitive data. Clients must never supply audit fields like approver or actual version for the server to trust directly.

Useful operational metrics:

| Metric | What to watch for |
| --- | --- |
| Drift between D and sum of child B | Update bug or write path bypassing protocol |
| Negative F or total obligations exceeding root | Conservation violation needing intervention |
| Revoked branch still admitting new work | Ancestor check or cache bug |
| Expired/uncertain reservations | Held budget and risk of premature release |
| Guard wait time, deadlock/retry rate | Concurrency cost of the design |
| Duplicate/conflicting commands | Retry bugs or abuse attempts |
| Revocation/sweep/outbox lag | Coordination and reconciliation health |

Reconciliation detects discrepancies, but does not replace transactions blocking over-allocation at write time. A bug fixed only by a nightly job can still be exploited during the day.

Remediation tools must run authorized, idempotent, ledgered commands. Never zero out U/R/D or delete edges to make numbers look balanced. When actual consumption cannot yet be determined, retain uncertain obligations and restrict new admissions per policy until settlement evidence arrives.

Safe delegation preserves two properties simultaneously: delegated rights never exceed source authority, and every unit of budget always occupies exactly one accounting location within the same period, even under duplicate requests, lagging workers, or full-branch revocations.

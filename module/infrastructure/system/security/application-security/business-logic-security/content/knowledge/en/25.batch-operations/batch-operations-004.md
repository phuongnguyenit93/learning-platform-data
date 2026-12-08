# Batch atomicity policy

An API accepting multiple elements needs to state clearly what happens when one element fails. Are all of them canceled, is only that element blocked, or have earlier groups already committed? If the contract is unclear, clients can misinterpret results, retry already-succeeded parts, or pick a weaker mode to bypass business rules.

In business logic security, batches can also be used to mix in unauthorized objects, split quotas, submit duplicate IDs, or exploit failures between writes. A loop calling a single-item function does not automatically produce a correct atomicity policy.

This lesson belongs to the **Batch Operations** chapter. The focus is defining the commit unit, handling errors and retries under an authoritative policy, while upholding tenant isolation, object permissions, state machines, approvals, and aggregate invariants.

The primary example is batch-approving purchase requests within the same tenant. The illustrative model uses single-level approval; each valid request transitions from `SUBMITTED` to `APPROVED`.

## 1. Atomicity must be defined by scope

An atomic unit at a transactional source means the changes belonging to that unit commit together or roll back together according to the source's contract.

Specify exactly which changes belong to the unit:

```text
approved requests
approver decisions
quota consumption
change history
outbox
idempotency outcome
```

If only the request state rolls back while quota usage or the decision remains stored, the business atomicity contract has not been upheld.

### 1.1. Distinguish from other properties

| Property | Question |
|---|---|
| Atomicity | Which changes commit together or roll back together? |
| Isolation and concurrency control | What happens when transactions concurrently read and write related facts? |
| Authorization | Who may act on each object and action type? |
| Idempotency | Do retries create additional business outcomes? |
| Durability and reconcilability | After a failure or restart, how are committed outcomes determined? |

An atomic transaction can still persist an unauthorized command or violate a quota if checks are wrong. An idempotent batch can still leave half a result if parts commit separately.

Someone reading multiple records across different points in time can also observe data before and after a commit. If a consistent read snapshot is needed, an appropriate read mechanism is required; do not infer all visibility guarantees from the word "atomic."

### 1.2. Three-request example

```text
Batch:
    PR-A: caller permitted to approve, data valid
    PR-B: caller permitted to approve, data valid
    PR-C: insufficient permission or state not allowed
```

Under an all-batch-atomic policy, A and B must not retain the `APPROVED` state from this command.

Under a per-element policy, A and B may commit if the contract permits; C fails individually. The response must reflect this accurately.

You cannot return the same word "failed" and leave the client guessing whether A and B changed.

## 2. Common policies and their limits

| Policy | Commit unit | When one part fails |
|---|---|---|
| ALL_OR_NOTHING | Entire batch within the published transaction scope | Roll back all business changes of the batch |
| PER_ITEM | Each element | Other elements may commit per contract |
| PER_CHUNK | Each defined group | Failing chunk rolls back; prior chunks may have committed |
| SAGA or compensating flow | Multiple steps or systems committing separately | Continue orchestration, compensate, or reconcile; partial states possible |

Policy names are contract examples, not features automatically enabled by a JSON field.

### 2.1. All-batch atomic

Appropriate when business semantics require all parts to be accepted together or none at all.

If in the same database and appropriate scope, a local transaction can cover the required changes. Out-of-transaction effects still require separate orchestration.

Never send emails, grant external permissions, or disburse funds inside a loop and hope a database rollback will revoke them.

### 2.2. Per-item

Appropriate when parts are genuinely independent in outcome. Each element must still be validated and saved intact.

Partial success does not mean dropping invalid fields, skipping authorization on one element, or saving only a few attributes of that element.

Shared invariants such as total quota must still be protected. Splitting into smaller transactions does not make the aggregate limit disappear.

### 2.3. Per-chunk

Chunking may be necessary for large volumes, but it alters the atomicity scope.

If chunk 1 committed and chunk 2 failed, never describe the whole batch as having produced no effect. Retain enough progress and outcome data to retry the remainder without repeating earlier chunks.

Do not silently switch to chunking in a performance optimization if the API still promises `ALL_OR_NOTHING`.

### 2.4. Compensation is not rollback

When multiple systems have separate outcomes, an already-executed step may require a new compensating action.

Compensation has its own permissions, states, errors, and history. It can fail or have an indeterminate outcome, and does not guarantee erasing all traces or restoring every effect.

Never label a flow "atomic" merely because code invokes an undo function on error.

## 3. Server-controlled policy

A request might propose:

```http
POST /purchase-request-approval-batches
Idempotency-Key: approval-batch-attempt-01
Content-Type: application/json

{
  "requestedPolicy": "ALL_OR_NOTHING",
  "items": [
    {
      "itemKey": "row-1",
      "requestId": "PR-A",
      "expectedVersion": 7
    },
    {
      "itemKey": "row-2",
      "requestId": "PR-B",
      "expectedVersion": 9
    }
  ]
}
```

The server must decide which policy is accepted for the action, actor, and context. An `allowPartial` parameter must not be used to waive atomicity requirements mandated by the business.

If the client selects an unsupported policy, respond clearly. Never silently downgrade from `ALL_OR_NOTHING` to `PER_ITEM` after encountering an error.

### 3.1. Batch manifest must be stable

A manifest can hold:

```text
authoritative tenant and actor
batchId
action
acceptedPolicy
itemKeys and targets
per-item preconditions
order if meaningful
related contract or workflow version
fingerprint
```

The body never self-determines tenant, approval permission, amount for quota calculation, or approver.

If creating a background job, the scope and items must be locked per contract. Do not let a worker read a list that can be mutated into new targets after authorization was granted.

### 3.2. ItemKey and duplicate targets are two distinct problems

`ItemKey` links results back to inputs. `RequestId` identifies the business object.

Two different itemKeys can still point to the same request. If the action may only be applied once to an object, reject duplicate targets or define explicit merging rules.

Never silently discard duplicates and still use the raw input count for quota calculation or to conclude everything was processed.

Detection must use the system's canonical identifier. Two representations pointing to the same target must not become a way to approve or claim benefits twice.

### 3.3. Processing order differs from lock acquisition order

An independent batch may not require a business ordering. A batch of dependent actions may need an explicit order or dependency graph.

Lock acquisition order for concurrency coordination can be chosen separately, provided it does not alter command semantics. Sorting IDs for locking does not mean dependent commands may be reordered.

In the main example, a batch has only one action and each target appears at most once to avoid this ambiguity.

## 4. Per-object invariants and scope-wide invariants

Each request still requires:

- Correct tenant and approver scope.
- `SUBMITTED` state and matching version.
- Valid finalized content.
- Approver with sufficient limit, independent per policy.
- No conflicting existing decision or outcome.

In addition, there may be aggregate limits, such as the total value one person may approve in a day or total project budget.

Numbers and limits in this lesson are illustrative rules, not universal requirements for every business domain.

### 4.1. Do not split to evade control thresholds

If an aggregate amount requires higher-level approval, submitting single rows, changing chunk size, or choosing `PER_ITEM` must not bypass that rule.

Determine the true aggregation scope: batch, period, project, or another business relationship. Summing only the amounts in the current request may be insufficient if a user splits across multiple batches.

Amounts and currencies must come from server sources; totals require consistent calculation, units, and overflow protection.

### 4.2. Locking individual requests does not protect shared totals

Two transactions approving two disjoint sets of requests can both read the same remaining quota and together exceed the limit.

If an invariant relies on a shared resource, apply appropriate locking, conditional updates, or isolation mechanisms to that resource itself.

Atomicity of each transaction does not automatically solve this race.

## 5. ALL_OR_NOTHING in a local transaction

A flow can consist of:

1. Validate structure of the entire envelope and items, size limits, duplicate keys and duplicate targets.
2. Determine the manifest along with the server-accepted policy.
3. Open a transaction and verify authoritative batch capability.
4. Detect replay or claim command execution authority.
5. Lock shared resources and targets using a consistent protocol.
6. Verify complete targets, permissions, state, version, and aggregate invariants.
7. Plan changes without executing external effects yet.
8. Write all changes, decisions, quota usage, history, outbox, and command result.
9. Commit before returning the applied-success result.

Out-of-transaction preflight can catch errors early, but does not prove data remains valid at write time. Mutable conditions must be checked or guarded at the proper boundary.

### 5.1. Java example

This is pseudocode using Java syntax. The example uses a shared daily approver budget in a policy-selected currency. Data ports and transactions are not a standalone runnable implementation.

```java
BatchApprovalResult approveAtomicBatch(
        BatchApprovalCommand command,
        ActorContext actor) {

    BatchManifest manifest = inputPlanner.prepare(command);

    return transactions.required(() -> {
        memberships.requireActiveTenantAccess(actor);

        atomicityPolicy.requireAllowed(
                actor, manifest, Atomicity.ALL_OR_NOTHING);

        authorizer.requireBatchApprovalCapability(actor);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "APPROVE_PURCHASE_REQUEST_BATCH",
                command.idempotencyKey(), fingerprintOf(manifest));

        if (claim.isCompletedReplay()) {
            receiptPolicy.requireMayRead(actor, claim.savedResult());
            return claim.savedResult();
        }

        // Every path touching the same budget and requests needs the same lock protocol.
        DailyApprovalBudget budget = dailyBudgets.lockFor(actor);

        List<PurchaseRequestSnapshot> requests =
                requestRepository.lockInCanonicalOrder(
                        actor.tenantId(), manifest.targetIds());

        accessPolicy.requireExactAccessibleTargets(
                actor, manifest, requests);

        // Validate every item and produce a plan without mutating the domain yet.
        List<ApprovalChange> changes = approvalPlanner.planAll(
                actor, manifest, requests, budget);

        Money charge = budgetCharges.totalOf(changes);
        budget.requireAvailable(charge);

        for (ApprovalChange change : changes) {
            int changed = requestRepository.approveIfUnchanged(change);

            if (changed != 1) {
                throw new BatchRejected(
                        "CONCURRENT_ITEM_CHANGE", change.itemKey());
            }

            decisions.insert(change.decision());
            transitionHistory.append(change.transition());
            outbox.append(change.event());
        }

        int charged = dailyBudgets.consumeIfVersionMatches(
                budget, charge);

        if (charged != 1) {
            throw new BatchRejected("BUDGET_CHANGED");
        }

        BatchApprovalResult result =
                BatchApprovalResult.allApplied(manifest, changes);

        commandLog.complete(claim, result);
        return result;
    });
}
```

Contracts to maintain:

- Actor and tenant come from authenticated sources, never self-declared per item.
- `InputPlanner` checks schema, accepted fields, `itemKey`, duplicate targets, and static factors; it does not mutate the domain.
- `AtomicityPolicy` does not trust `requestedPolicy` as authority to relax rules.
- `LockInCanonicalOrder` must actually acquire locks appropriately; sorting a list after locking provides no lock-ordering guarantee.
- `RequireExactAccessibleTargets` checks the exact target set within scope, not just the first element or a meaningless count.
- `PlanAll` checks each item, version, state, evidence, individual limit, and compatibility with the shared budget. It never accepts a list that silently dropped failing items.
- If multiple budgets or currencies exist, group and guard each corresponding scope separately. Never add incompatible quantities.
- All local writes in the example share one transaction. `Transactions.required` returns the result externally only after commit.
- Exceptions used for rejection paths must actually trigger rollback under the transaction configuration and contract.
- Never call external systems inside the write loop. Outbox only stores accepted intent.
- Permission or policy data external to the transaction needs appropriate validity rules; locking a budget does not lock the identity system.

### 5.2. Per-item writes must preserve conditions

An illustrative statement:

```sql
UPDATE purchase_request
SET state = 'APPROVED',
    approved_content_revision = content_revision,
    row_version = row_version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND state = 'SUBMITTED'
  AND row_version = :expected_row_version
  AND content_revision = :submitted_content_revision;
```

Placeholders are bound parameters. The statement reinforces certain preconditions; it does not replace per-object authorization or independent-approver checks.

If any item fails to update exactly one row, the atomic command must roll back all earlier changes in the batch.

Never return a list reporting A succeeded, B succeeded, C failed from inside a transaction and let an adapter treat it as a normal return and commit A and B. That changes the policy if the API promises `ALL_OR_NOTHING`.

### 5.3. A matching count does not prove business correctness

An `UPDATE` over a list of IDs may fail to express per-item versions, scopes, or individual guards.

Even `affectedRows` equaling the number of unique targets does not prove:

- Every target is an object the caller is permitted to approve.
- Every version and revision matched.
- The approver is independent of each submitter.
- Total quota was protected.
- Companion decisions and events were fully stored.

If using optimized bulk operations, preserve equivalent designed semantics rather than just comparing a single number.

### 5.4. Known rollback failures and indeterminate outcomes

When a transaction is known to have rolled back, no item from that transaction may be reported as committed.

When a failure at commit makes the outcome indeterminate, do not claim the whole batch was not applied and advise the client to create a new command. Reconcile via `commandId` or scoped key before deciding.

An error report may distinguish the offending item, unapplied items, and rolled-back tentative writes if the caller is permitted to know. Never use `SUCCESS` for an item merely because its `UPDATE` ran before the rollback.

## 6. PER_ITEM and PER_CHUNK require different contracts

### 6.1. Each item is an independent transaction

A `PER_ITEM` flow might look like:

```text
valid envelope
    → item 1: check and commit independently
    → item 2: check and roll back independently
    → item 3: check and commit independently
    → store results reflecting each unit
```

Verify that transactions are genuinely independent. If calls merely join an outer transaction, they do not form separate commit units as the contract intends.

Conversely, using separate per-item transactions in an `ALL_OR_NOTHING` API is also wrong even if each item is individually safe.

### 6.2. Aggregate invariants must still be checked

Each item may need to lock or update a shared budget. Two items in separate transactions must not consume the same remaining quota without coordination.

If rules require the entire set to be approved at a higher level, `PER_ITEM` cannot waive that requirement. Policy must inspect the appropriate business scope, not just individual values.

Some operations look like multiple items but are actually one action with dependent legs. In that case, choose an atomic unit or an orchestration workflow matching the semantics instead of splitting out of loop convenience.

### 6.3. Chunks must be stably identified

With `PER_CHUNK`, track which chunks and items were accepted. Retries should not produce a new partitioning that re-processes an item or loses its preconditions.

Manifest, `itemKey`, `chunkId`, and durable outcomes must suffice to resume the remainder per contract.

An already-committed chunk must never be reported as a whole-batch rollback when a later chunk fails. If earlier effects must be reversed, that is a new compensating action and must be modeled separately.

### 6.4. There are more than just two states: success and failure

Each item or chunk can be in:

```text
not started
in progress
committed or accepted
rejected
rolled back
indeterminate outcome
```

If external effects exist, add appropriate execution states. An item that committed local intent has not necessarily completed external effects.

Results must retain input `itemKey` and processing basis. Never drop error rows and renumber positions such that the client mispairs outcomes with targets.

## 7. External effects and compensating workflows

A batch can atomically commit local decisions and emit multiple external tasks. That does not mean external systems execute atomically together.

For example, three external order-creation intents were written in the same transaction. A worker might complete two intents while the third has an indeterminate outcome. The system must accurately represent this state.

### 7.1. Outbox protects local intent, not global rollback

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Batch coordinator
    participant D as Local database
    participant W as Worker
    participant X as External system

    C->>A: Batch + policy + key
    A->>D: Transaction: all local changes and outbox
    A->>D: Commit
    A-->>C: Receipt within local scope
    W->>D: Read accepted executions
    W->>X: Execute each stable operation
    X-->>W: Result, error, or indeterminate
    W->>D: Record result and continue orchestration
```

If the contract only promises atomicity of local acceptance, say so clearly. Never use a single success label to imply every external party has finished.

Events can be redelivered, so workers and receivers need execution identifiers along with duplicate-handling contracts. A method or header alone does not provide this guarantee.

### 7.2. Compensation is a new workflow

With a saga or similar mechanism, retain:

- Steps confirmed executed.
- Steps pending or indeterminate.
- Permitted compensating actions.
- Permissions and preconditions of each compensating action.
- Idempotency for both execution and compensation.
- Needs-reconciliation state when no conclusion can be reached.

If an external step times out, it is not guaranteed not to have run. Auto-compensating or retrying without reconciling can create further discrepancies.

Never erase original audit trails or flip all items to `ROLLED_BACK` when some actually happened externally. States like `COMPENSATING` or `NEEDS_RECONCILIATION` may be necessary per the model.

### 7.3. Prepare and publish can be separated, with safeguards

Some workflows prepare data in a staging area and publish through a controlled commit point.

This preserves the contract only if unpublished data cannot be used by another path as already effective, and required conditions are verified at the appropriate milestone.

A publish flag cannot recall money or permissions already granted externally during preparation. Do not use staging techniques to claim all effects never happened.

## 8. Batch-level and element-level idempotency

### 8.1. Identify the manifest accurately

Batch-level keys require an authoritative scope, such as tenant, actor or appropriate principal, and action type.

The fingerprint must capture `acceptedPolicy`, targets, `itemKey`, preconditions, and all meaningful content. Order may be normalized only if the contract genuinely treats order as meaningless.

Reusing the same key while changing policy, removing failed items, adding targets, or altering versions must never be silently treated as an identical replay.

To modify a manifest, require a new command or defined mechanism; never mutate an accepted batch while workers are running.

### 8.2. Partial results require per-item identification

With `PER_ITEM` or `PER_CHUNK`, resending the entire batch must recognize which parts already committed.

Identifiers scoped by tenant, `batchId`, and `itemKey` with an appropriate fingerprint can be used. Stored data must suffice to avoid re-executing already-applied items just because an earlier aggregate response was lost.

A resume mechanism can pull unfinished items from the saved manifest. If creating a new batch to retry a subset, preserve the original source semantics and business constraints; never mint fresh decisions or benefits for old items.

A client-assigned `itemKey` is only an input-correlation identifier. It proves neither permissions nor object ownership.

### 8.3. Keys do not replace business constraints

Someone can send the same target in a different batch or with a different key. State machine, version, and decision constraints must still block rule-violating effects.

For multi-person approvals, a retry by the same person must not increase quorum as if they were a new independent approver.

Constraint scopes must match workflow rounds, revisions, and action types. Never use an overly broad constraint that blocks legitimate resubmissions and then open bypasses to work around it.

### 8.4. Failure outcomes and indeterminate outcomes

Distinguish:

```text
rejected before effect
transaction unit rolled back
partially committed per policy
in progress
indeterminate commit or external effect outcome
```

Never collapse all of these into one `FAILED` status that prompts the client to retry with a new key.

If the first attempt committed and only the response was lost, replay must link to the existing outcome. If the transaction definitely rolled back, retrying requires current data and accurate preconditions.

Once a key store's retention expires, domain invariants must still protect outcomes that already occurred. A cache MISS does not prove something was never approved or executed.

### 8.5. Receipt read permissions still need verification

Batch results can contain information about multiple objects. The batch creator is not automatically permitted to read them forever if policy requires current permissions or scope has changed.

An appropriate receipt-read action is needed, potentially limiting content per contract. Never treat knowing a key as a credential for anyone who possesses it.

If an item is inaccessible, the returned error must not leak the object's owner, amount, or real tenant.

## 9. Concurrency, timeouts, and batch cancellation

### 9.1. Lock protocols must be shared between single and batch paths

A single-item path locking request then budget, while the batch path locks budget then request, can create a wait cycle.

Choose a compatible ordering or coordination mechanism across all involved paths. Having an ordering does not mean deadlocks never occur; classify errors and apply bounded retries per contract.

After a conflict rollback, re-read and re-check relevant permissions, state, version, and budget. Never reuse guard results from the failed attempt or silently overwrite `expectedVersion` with the latest version.

### 9.2. Stopping waiting does not prove rollback

A client stopping waiting or dropping the connection is insufficient to conclude the transaction or worker stopped.

Provide command identifiers and reconciliation paths. When state is indeterminate, discourage resending a new batch that discards reference to the prior attempt.

Timeouts at the API, queue, and external system carry different meanings. Tasks must retain granular enough state to handle them properly.

### 9.3. Cancellation must have a clear effective boundary

| Moment | What must be defined |
|---|---|
| Not started | Whether work acceptance can be blocked per protocol |
| Transaction running | Whether a stop-request and rollback-confirmation mechanism exists |
| Unit already committed | Cannot assume no effect occurred |
| `PER_ITEM` or `PER_CHUNK` partially committed | Stopping remaining work does not erase earlier units |
| External effects running | Requires separate state, stop capability, or compensation |

Simply flipping an in-memory flag does not guarantee workers or the final transaction will observe it.

If the contract forbids new items from committing after cancellation takes effect, work-acceptance or commit steps must coordinate on version, lease, or batch state in the proper scope. Do not check a flag just once at the start of the loop.

### 9.4. Volume limits must not silently alter policy

Caps on item count, size, lock hold time, and concurrent batches may be required.

If a batch is too large for the supported atomic policy, the API can reject it or use a background flow with the same appropriate contract. Running in the background does not automatically make transactions smaller or permit switching to chunking.

Quotas must also bind to the right tenant and actor. If a quota must hold strictly under contention, counters or slot allocation must be consistent rather than check-then-increment separately.

An empty item list or one where everything was filtered out must not be treated as having fulfilled the original request. No-op is only valid if explicitly defined by the contract.

## 10. Responses and audits must reflect the real commit unit

A `PER_ITEM` response might look like:

```json
{
  "batchId": "BATCH-410",
  "acceptedPolicy": "PER_ITEM",
  "status": "PARTIAL",
  "items": [
    {
      "itemKey": "row-1",
      "status": "APPLIED",
      "receiptId": "REC-810"
    },
    {
      "itemKey": "row-2",
      "status": "REJECTED",
      "code": "ITEM_NOT_APPLICABLE"
    }
  ]
}
```

Specific error codes are returned only to the extent the caller is permitted to know. Identifiers and statuses in the example are server-side outcomes, not fields for the client to self-assert success.

### 10.1. Do not report rollback when merely stopping processing

`ALL_OR_NOTHING` definitely rolled back has a different meaning from `PER_CHUNK` having committed two chunks and then stopped.

An `appliedCount` field must count outcomes confirmed per contract, not items iterated in a loop or preflighted.

If `UNKNOWN` items remain, the summary must not read as if every item has a final outcome. Processing progress and business state are distinct quantities.

### 10.2. Batch-level and item-level audit

You can link:

```text
batchId, acceptedPolicy, and manifest
actor, tenant, and authoritative permissions
itemKey, target, version, and revision
transaction unit or chunk
decisionId, executionId, and eventId
commit, rollback, or indeterminate outcome
```

Successful business audits must align with the commit unit. Logs of blocked attempts can be kept via a separate observability path, never confused with applied items.

Replays may generate access or retry trails, but should not add synthetic business decisions for an already-processed item.

Never log full sensitive data of out-of-scope items in errors or logs just to explain why a batch was rejected.

## 11. Preserve policy across implementation layers

An atomic coordinator needs domain and persistence functions capable of joining the right unit of work. If `approveOne` always opens and commits an independent transaction, calling it inside a batch loop does not produce `ALL_OR_NOTHING`.

Planning changes and applying them within a unit of work can be separated, letting the coordinator choose boundaries per allowed policy. That does not remove authorization checks or single-item guards.

Legacy routes, admin tools, imports, and consumers must uphold the same invariants. Never let a mode parameter or alternative adapter open a path that skips checks.

When changing policies across versions, treat it as an API semantic change. Clients must know what parts may have committed, how to reconcile, and how to retry.

Do not optimize by disabling history, skipping versions, or emitting external effects early while keeping the same atomicity promise. Optimizations must preserve the contract or change the contract explicitly.

## 12. Testing atomicity policies against real data

### 12.1. Scenario matrix

| Scenario | What to verify |
|---|---|
| `ALL_OR_NOTHING` with last item in wrong state | No item of the batch retains business changes |
| `ALL_OR_NOTHING` with out-of-scope target | Does not approve valid portion while reporting total failure |
| Caller selects `PER_ITEM` when action requires atomicity | Policy is not downgraded based on parameter |
| `PER_ITEM` with two valid items and one failing item | Exact per-transaction outcomes per contract |
| `PER_CHUNK` fails on later chunk | Preserves truth that earlier chunks committed; retry does not repeat them |
| Saga has external effects then compensation fails | Does not report all effects rolled back |
| Two different `itemKey`s pointing to same target | Detected or handled per defined duplicate rule |
| Two items using same `itemKey` | Produces no ambiguous result |
| Count matches but target or version is wrong | Identity and precondition checks still block |
| Individual values under limit but sum exceeds | Does not bypass aggregate invariant |
| Splitting same business action across multiple batches or chunks | True scope limit still protected |
| Two batches consuming the same remaining budget | Together do not exceed total limit |
| Two requests with same key | Recognized as same command, adds no extra decision |
| Same key but changed policy or manifest | Not misidentified as replay |
| Retrying partially committed batch | Does not repeat succeeded items |
| Binding error on last row | Does not save earlier read portion under atomic command |
| Single function self-commits independently inside atomic batch | Test must detect loss of `ALL_OR_NOTHING` |
| `PER_ITEM` accidentally joins outer transaction | Does not report items committed separately when they actually were not |
| Cancel racing with next unit's commit | Matches published effective boundary |
| Response lost after commit | Reconcile or replay, never assert definitely not applied |
| Worker re-picks up execution | Creates no new effects outside contract |
| Oversized batch | Does not silently switch to `PER_CHUNK` |
| Empty manifest or items filtered away | Does not report full original request applied |

### 12.2. Fixture for detecting partial writes

Prepare three same-tenant requests in `SUBMITTED` state, known content and versions; sufficient budget.

Authorize the approver for A and B, while causing C to fail a guard. Call the endpoint with `ALL_OR_NOTHING`.

After the request completes, re-read:

```text
state and version of A, B, C
new decisions
budget consumption
transition history
outbox
saved command outcomes
```

Expect zero committed business changes from the failed batch. Do not check only status codes or an error list.

For `PER_ITEM`, use a similar fixture but assert per published unit: valid units may commit, failing units leave no partial changes.

### 12.3. Synchronized concurrency testing

Key integration cases:

1. Two batches with different targets sharing the same budget.
2. Batch and single-request approval API touching the same request.
3. Two batches with partially overlapping targets and same version.
4. Job cancellation while a unit is about to commit.
5. Role or scope changing between preflight and effective step.
6. Retry or resume while previous worker has not finished.
7. Two attempts concurrently recording outcome for the same item or chunk.

Generate real contention and use a database with deployment-appropriate characteristics. Running two sequential calls does not prove race resistance.

If using ordered locking, test both single and batch paths. Do not merely assert that a method named `sorted` was called in a mock.

### 12.4. Fault injection at commit boundaries

Points to test:

- After writing first item, before next item.
- After writing decision, before updating budget.
- After updating budget, before outbox or command log.
- After all writes, before commit.
- Commit succeeds, then response is lost.
- External side executed, before worker records it.
- Compensation sent, outcome indeterminate.

Each case must verify the right atomic unit. For local `ALL_OR_NOTHING`, the local portion rolls back together before commit. For `PER_ITEM` or `PER_CHUNK`, previously committed units remain real outcomes.

Do not let a test suite's auto-rollback transaction mask mutations the real handler actually committed. Re-read from storage across an appropriate processing boundary, not just inspecting objects held in memory.

### 12.5. Data that must remain unchanged on confirmed atomic rollback

```text
no request approved by the failed batch
no partial version or revision increments
no new decisions from the batch
no business quota consumed by the batch
no fake success history
no success outbox from the rolled-back unit
no execution or external effect launched prematurely
no erasure of valid outcomes from earlier commands
```

Rejection logs, attempt counts, or protective counters may change per operational policy. They must be distinguished from business consumption.

With indeterminate outcomes, never assert the lines above solely because the client received an error. Reconcile before concluding.

### 12.6. Testing the outcome contract

Confirm response and stored data agree on:

- Actually accepted policy.
- Committed units.
- Rejecting item and permitted detail level.
- Unstarted, rolled-back, or indeterminate items.
- Accepted item count distinct from completed external effect count.
- Receipt used for replay or resume.
- Outcome when the same key is reused with a different manifest.

A `PARTIAL` response is not itself a design bug if the contract allows partial. Conversely, a generic error response does not turn a partial commit into an atomic one.

## 13. Applied exercise

Design a batch purchase-request approval flow with per-object authorization and a daily approver limit.

1. Choose the policy for each batch type and explain why the client cannot relax it.
2. Define manifest, `itemKey`, duplicate targets, and preconditions.
3. Distinguish per-item invariants from shared limits across multiple batches.
4. Diagram an `ALL_OR_NOTHING` transaction covering decisions, budget, history, outbox, and command outcomes.
5. Show how to reuse single-item logic without letting inner items self-commit.
6. Design `PER_ITEM` and `PER_CHUNK` results, including errors and indeterminate states.
7. Describe replay, resume, and behavior after a lost response.
8. Define cancellation boundaries and how to reconcile committed or externally executed parts.
9. Write tests for last-item failure, two batches contending for budget, and a single function self-committing against the contract.
10. Choose audits and re-read assertions to prove the policy truly holds.

An atomicity policy is valuable when client and server share the same understanding of what was accepted, what may have occurred, and how to continue safely after failure. Commit boundaries must work alongside permissions, state machines, aggregate invariants, and command identification so batches never become a bypass around controls already enforced on single operations.

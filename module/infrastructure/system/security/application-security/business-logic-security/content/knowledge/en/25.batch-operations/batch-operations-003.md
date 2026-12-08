# Batch partial success

## 1. Partial success is a contract, not an error-catching loop

A batch can contain multiple business requests: file approvals, payout instructions, refunds, or order updates. Not every element has the same access permissions, state, or validity level.

For example, a user submits three payment execution requests:

- Element A is eligible and accepted.
- Element B is outside the permitted processing scope.
- Element C is eligible and accepted.

If the API supports **batch partial success**, A and C can persist durably even if B is rejected. The system must express this clearly and help the client retry safely.

An implementation that merely loops with `for` over each element, runs `catch Exception`, and returns `successCount` easily causes business logic security flaws:

- Reporting partial success while the transaction ultimately rolls back everything.
- Returning an error for an element after it has already created a command or external side effect.
- Retrying the batch re-executes A and C.
- Checking permissions on the first element and applying that decision to the entire list.
- Two elements both passing the remaining-quota check and accepting a total amount beyond the limit.
- Collapsing timeouts, missing permissions, and unprocessed items into the same failure status.

This lesson uses a payment-execution request batch to design the semantics, transactions, idempotency, and testing for those scenarios.

## 2. Choose the atomic unit before processing

| Model | Unit accepted or rolled back | Consequence |
| --- | --- | --- |
| All or nothing | Entire batch within the promised atomic scope | One error causes the protected portion of the whole batch not to be accepted |
| Partial success | Each item or defined item group | Committed items are not automatically undone when another item fails |
| Asynchronous processing | Command or item with a durable lifecycle | Accepting the batch does not mean each item has succeeded |
| Multi-service workflow with compensation | Individual steps with distinct protocols and obligations | Compensation is not a local rollback of the whole batch |

This lesson's example chooses each item as one atomic command acceptance in the local database. An item succeeding means its execution command has been accepted, not that the money has been transferred.

Do not automatically switch from atomic mode to partial mode upon encountering an error. If the client expects the whole set to be accepted together, silently falling back to per-item continuation changes the business meaning.

### 2.1. Cases where partial success should not be used

If elements are only valid when they exist together, they must be evaluated as a larger unit. For example, two legs of a balanced accounting entry should not be split into two independent transactions just to increase the count of reported successes.

Partial success is appropriate when the business accepts uneven outcomes and has ways to track and recover each intent. Code speed or convenience cannot decide this on its own.

## 3. Distinguish batch acceptance, item acceptance, and effect completion

In the example, there are three result layers:

```text
Batch is registered
  → each item is accepted or rejected
    → execution command continues execution and reconciliation
```

Keep these statements separate:

| Statement | What is known |
| --- | --- |
| Batch accepted | The manifest or orchestration job is persisted per contract |
| Item accepted | The item's command committed having met acceptance conditions |
| Payment succeeded | There is evidence that the payment effect completed |
| Batch item processing completed | All items have stable outcomes per the orchestration contract |

If an item is an action requesting execution, the outcome should mean `ACCEPTED`, not `PAID` merely because an outbox entry was written.

### 3.1. Item states

One possible model:

| State or outcome | Meaning |
| --- | --- |
| `PENDING` | No completed processing acceptance yet |
| `PROCESSING` | Currently being handled by a worker or orchestrator per protocol |
| `ACCEPTED` | Command durably accepted with an operation reference |
| `REJECTED` | Concluded item rejection with no corresponding effect accepted per contract |
| `UNKNOWN` | Insufficient evidence about outcome; requires re-read or reconciliation |
| `SKIPPED` | Not processed due to a clearly defined stop or cancellation decision |

Not every system needs to store all intermediate states. What is mandatory is not collapsing them into a single failure flag that leads the client to choose the wrong retry strategy.

If the database cannot be reached to confirm commit, the system may only be able to return an `UNKNOWN` observation without persisting it. Never overwrite an existing `ACCEPTED` outcome with a new rejection conclusion.

### 3.2. Batch states

These can include `REGISTERED`, `RUNNING`, `COMPLETED`, and `NEEDS_RECONCILIATION`. In the example, a batch only completes the item-processing step when every element has a stable outcome such as ACCEPTED, REJECTED, or SKIPPED per contract.

`COMPLETED` does not mean every item was accepted, nor does it mean every payment has been settled. If items remain with indeterminate outcomes, the summary and state must express that obligation.

## 4. Requests must identify both the batch and each intent

Example:

```http
POST /payment-execution-batches
Authorization: Bearer <access-token>
Idempotency-Key: batch-2026-12-01-001
Content-Type: application/json

{
  "mode": "PARTIAL",
  "items": [
    {
      "clientItemId": "row-001",
      "itemIntentKey": "89a8ee21-6d99-471a-946c-3525802e8214",
      "paymentRequestId": "request-101",
      "expectedVersion": 18,
      "approvalRound": 3
    },
    {
      "clientItemId": "row-002",
      "itemIntentKey": "fe2c7386-d942-43ec-97ea-adbbd502af98",
      "paymentRequestId": "request-102",
      "expectedVersion": 9,
      "approvalRound": 2
    }
  ]
}
```

| Identifier | Role |
| --- | --- |
| Batch idempotency key | Identifies registration attempts for the same manifest |
| Server-issued `batchId` | Looks up progress and results of a registered batch |
| `clientItemId` | Correlates rows in the manifest and UI |
| `itemIntentKey` | Identifies the same item intent across retries, even when sent in a different batch per contract |
| Operation or execution ID | Tracks the accepted business command |

`clientItemId` is not itself an access permission or a key preventing all duplicate effects. Array index is also not a durable identifier when the user reorders the list.

### 4.1. Do not accept permissions or computed results from the batch payload

Tenant, effective actor, approval state, and authoritative amount must come from appropriate sources. An `allApproved` flag, `skipItemAuthorization`, or client-sent total amount cannot replace per-object verification.

## 5. Validate at both the envelope level and the item level

### 5.1. If the envelope is invalid, do not begin accepting items

Checks that can run upfront include:

- Unsupported mode.
- Unreadable schema or base data types.
- Item count exceeding the published limit.
- Duplicate `clientItemId` within the same manifest.
- Duplicate `itemIntentKey` violating the contract within the same manifest.
- List repeating the same target and action where batch policy forbids it.

For example, the entire envelope can be rejected if it is not clear enough to identify or process. Do this before starting to accept items, rather than processing several rows before discovering a contradictory manifest structure.

Checking for duplicate IDs inside the payload must not reveal whether objects exist. Object-dependent checks and read permissions must be enforced within the permitted scope.

### 5.2. Invalid items receive individual outcomes

Issues such as wrong scope, stale version, missing approval, or changed state are evaluated at the item's gate according to policy.

Accepting batch registration does not prove every item is authorized. If the API accepts asynchronous processing, this must be clearly communicated in the response and documentation.

### 5.3. Freeze the registered manifest

After accepting the batch, store a canonical representation or digest along with the immutable data to be processed. Do not let the client alter the item list of a running `batchId` while reusing the same receipt.

The batch fingerprint must include the mode, items, and ordering semantics if order is meaningful. Do not automatically sort before hashing if the policy commits to processing in the user-submitted order.

## 6. Authorization must be applied to every item

A `BATCH_EXECUTION_REQUEST` permission only allows using the batch mechanism; it does not automatically grant permission over every payment request in the list.

For each item, verify:

```text
correct_tenant
AND valid_object_and_relationship
AND has_action_permission
AND satisfies_separation_of_duties
AND correct_version_and_approval_round
AND sufficient_evidence_at_gate
AND sufficient_quota_or_required_resources
```

A batch may contain a cross-tenant ID on the last line. Do not check only the first element or query a set of objects and silently skip unreturned IDs while still reporting overall success.

### 6.1. Permissions can change while the batch is running

The example chooses the contract of evaluating current permissions at each item's gate. If permission is revoked mid-batch, already-accepted items remain work with their own history; new items must be handled according to current permissions and the corresponding stop or rejection policy.

A system may use a permit issued for the entire manifest, but the permit must explicitly bind scope, content, expiration, and revocation mechanism. A single role check at the start of the loop does not automatically create that guarantee.

### 6.2. Permission to read results is a separate decision

Knowing a batch ID or item key does not replace read authorization. Summaries, details, and export files must all obey current access policy.

If an item was `ACCEPTED` but the caller can no longer read its details, the system can redact the returned portion per policy; never alter the stored business outcome to `REJECTED` and imply the command was never accepted.

## 7. Transaction design for partial success

An easy-to-explain architecture is:

```text
Batch registration transaction:
  save manifest and initial items
COMMIT

Item A transaction:
  check permissions and preconditions
  accept command A + item A outcome + audit + outbox
COMMIT

Item B transaction:
  check and detect ineligibility
ROLLBACK B's effect acceptance

Transaction to record B's conclusion if still unresolved:
  save REJECTED and safe error
COMMIT
```

If A has committed, B's failure does not automatically roll back A. This is the chosen semantics, not an error condition to hide behind a generic response.

### 7.1. Why is catching exceptions inside one large transaction error-prone?

If all items participate in one physical transaction, one scope marking the transaction rollback-only can cause the outer commit to fail even though the code caught the error and incremented the success counter. In Spring, this scenario can lead to `UnexpectedRollbackException` when propagations share a transaction. [Spring: Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)

On the other hand, catching a domain exception without rolling back already-written data can cause code to commit half an item and still return REJECTED. Both violate the per-item atomic contract.

### 7.2. New transactions must be genuinely independent

In the illustrative model, each item runs via a separate bean with `REQUIRES_NEW`; sub-operations must join the item transaction rather than independently committing partially. [Spring: PROPAGATION_REQUIRES_NEW](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html#tx-propagation-requires-new)

If using savepoints or nested transactions, remember that items do not become independent commits before the outer transaction commits. Never describe provisional results as durable under this lesson's per-item model.

## 8. Java example: orchestrating outside the item transaction

### 8.1. Assumptions

The following snippets are an illustrative design, not a complete batch application:

- The batch is already registered and the manifest is committed.
- The orchestrator holds no outer transaction spanning the whole batch.
- The actor comes from a protected context or initiation evidence, not an arbitrary field in an item.
- Command, item outcome, local reservation, audit, and acceptance outbox share the same database and transaction manager.
- Money-transfer providers are not called inside the item transaction.
- The action engine enforces the full permissions and invariants of the single-item endpoint.

### 8.2. Orchestrator

```java
@Service
public class PartialBatchOrchestrator {
    private final BatchManifestRepository manifests;
    private final BatchItemExecutor executor;
    private final BatchRejectionRecorder rejectionRecorder;
    private final BatchOutcomeObserver outcomeObserver;
    private final BatchProgressService progress;
    private final BatchResultReader results;

    // Constructor injection omitted.
    // This method does not hold an outer batch-wide transaction.
    public BatchResult process(VerifiedActor actor, UUID batchId) {
        BatchManifest manifest = manifests.loadAuthorizedImmutable(
                actor, batchId);

        for (BatchItemRef item : manifest.itemsInDeclaredOrder()) {
            try {
                executor.acceptOne(actor, item);
            } catch (DefinitiveItemRejection ex) {
                // The transactional bean call has already ended before entering here.
                rejectionRecorder.recordUnlessAlreadyResolved(
                        actor, item, ex.safeError());
            } catch (Exception ex) {
                // Do not assume infrastructure errors mean the item was definitely not accepted.
                outcomeObserver.resolveOrMarkUnknown(actor, item, ex);
                if (outcomeObserver.mustStopProcessing()) {
                    break;
                }
            }
        }

        progress.recomputeFromDurableItems(actor.tenantId(), batchId);
        return results.readAuthorized(actor, batchId);
    }
}
```

The `final` dependencies require a real constructor. Helpers for errors, halting, and authorization must have concrete contracts; never let `catch Exception` turn every incident into `REJECTED` and loop endlessly.

If data sources are failing en masse, orchestration may need to stop and keep unrun items as `PENDING`. Without evidence evaluating an item, never fabricate a validation error for it.

`DefinitiveItemRejection` should only be used when there is certainty that the corresponding acceptance did not commit and no unresolved out-of-transaction side effects exist. If rollback or commit is indeterminate, it must go to observation or reconciliation.

### 8.3. Single-item executor

```java
@Service
public class BatchItemExecutor {
    private final BatchItemRepository items;
    private final BatchExecutionAuthorization authorization;
    private final PaymentExecutionEngine executionEngine;
    private final BatchAuditRepository audits;

    // Constructor injection omitted.

    @Transactional(
            propagation = Propagation.REQUIRES_NEW,
            rollbackFor = Exception.class)
    public InternalItemReceipt acceptOne(
            VerifiedActor actor,
            BatchItemRef itemRef) {

        BatchItem item = items.lockForExecution(
                actor.tenantId(), itemRef.batchId(), itemRef.itemId())
            .orElseThrow(BatchItemNotFoundException::new);

        authorization.requireProcessingAuthority(actor, item);

        if (item.hasStableOutcome()) {
            return item.internalReceipt();
        }
        item.requireProcessable();

        // Must participate in this exact item transaction.
        // Internally includes authorization, version, approval, quota,
        // idempotency, and business obligation constraints of the single action.
        AcceptedExecution execution =
                executionEngine.acceptInCurrentTransaction(
                        actor,
                        item.immutableCommand(),
                        item.itemIntentKey());

        items.markAccepted(item, execution);
        audits.appendItemAccepted(actor, item, execution);
        return InternalItemReceipt.accepted(item.id(), execution.id());
    }
}
```

`internalReceipt()` is an internal result for orchestration. Before returning over the API, the reader must still apply current disclosure permissions; do not treat having a stable outcome as permission to read all related data.

The action engine needs the same transaction and transaction manager. A contract requiring an existing transaction at that layer can be used to detect misconfiguration. If it commits the command in a different transaction and then the item write fails, the example's atomicity guarantee between command and item outcome no longer holds.

### 8.4. Separate bean and proxy boundaries

With standard Spring proxies, an internal call within the same instance does not trigger the called method's transaction. Ensure calls go through a managed bean as in the illustrative design or use an appropriate explicit transaction mechanism. [Spring: Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)

Do not merely add `REQUIRES_NEW` to a private helper and assume each loop iteration commits separately.

## 9. Recording rejections must not overwrite concurrent successes

After item B's transaction rolls back, a separate transaction may record `REJECTED` so the batch reader sees a durable outcome. However, between those two steps, another worker may have already re-processed the same item.

A dangerous schedule:

```text
T1 hits a domain error, rolls back the item.
T2 re-processes the item and commits ACCEPTED.
T1 opens a transaction to record the error, overwriting the item as REJECTED.
```

The recorder must lock or conditionally update, read the current outcome, and never overwrite an already-resolved result. If already `ACCEPTED`, preserve the corresponding operation reference.

For errors around commit, the observer must re-read the item and command ledger using stable identifiers. If unconfirmed, keep the reconciliation obligation or return `UNKNOWN`; do not create a new command to probe whether it succeeded.

### 9.1. Do not infer physical outcomes from exceptions

A connection error can occur before commit, after commit, or when the client simply missed the response. Only a layer with sufficient evidence may conclude non-acceptance.

Do not catch every exception and save `REJECTED: INVALID_INPUT`. Doing so is both untruthful and pushes users to tweak payloads and create new intents when the old command may already exist.

### 9.2. If the observer also fails to write

When the database is unavailable, you cannot promise that `UNKNOWN` or `REJECTED` was saved. An indeterminate response with the batch ID, retry mechanism, or operational reconciliation may be required.

Durable data must be re-read when the system recovers. A failure to write an error status must not lose previously accepted batch or item identifiers.

## 10. Two layers of idempotency and one layer of business invariants

### 10.1. Batch idempotency

One possible scope:

```text
UNIQUE(tenant_id, initiating_subject_id, batch_action, batch_key)
```

Same key and same manifest returns the already-registered batch. Same key with changed mode, items, meaningful order, or intent-determining data must be handled as a conflict per contract.

### 10.2. Item idempotency

An illustrative scope:

```text
UNIQUE(tenant_id, initiating_subject_id, item_action, item_intent_key)
```

The item fingerprint binds target, expected version, approval round, and relevant data. Batch ID is excluded from this scope so the same intent can be recognized when retried in a different batch.

If another scope is chosen, state it clearly. Using only `batchId + rowIndex` can prevent duplicates within one run but fails to recognize the same intent when the client creates a new batch or reorders the array.

### 10.3. Obligation-level invariants

A user may try changing both the batch key and the item key. Business constraints are therefore still needed—for example, one payment intent has at most one primary payment command in the illustrative model.

Actor-scoped idempotency alone does not stop two different actors from accepting the same obligation without this constraint layer. For partial payments, the model must protect the remaining acceptable amount rather than applying an inappropriate unique constraint.

### 10.4. Replays must not create additional consumption

An item returning an old execution ID must not reserve quota again, emit another payment outbox event, or increment new command counts.

A summary may count a row with outcome `ACCEPTED` even if it is a replay result. If you need to measure net-new effects, use a separately defined metric; do not infer new command counts from the number of successful response rows.

## 11. Shared quotas and item acceptance order

Suppose remaining quota is 100, and two items need 70 and 50 respectively. Both may be valid individually, but they cannot both reserve within that limit.

```text
If the 70 item is accepted first: 30 remains, the 50 item is ineligible.
If the 50 item is accepted first: 50 remains, the 70 item is ineligible.
```

Partial success accepts such outcomes when policy allows, but you must define whether order or priority is guaranteed. Parallel execution may cause the accepted subset to differ from array order.

### 11.1. Do not check quota once and write multiple times

Usage must be reserved via an appropriate transaction, lock, or conditional update for each acceptance. Every single-item and batch endpoint sharing the quota must obey the same invariant.

If totals are taken from the payload, in-flight acceptances are ignored, or only completed amounts are checked, concurrent batches can exceed the limit together.

Amounts must come from an authoritative source in the correct currency. Do not sum different currencies into a meaningless total, and guard against representation overflow when summing.

### 11.2. Lock ordering and concurrency limits

Quotas, items, and business objects may require multiple locks. Design compatible lock acquisition orders across paths to reduce deadlocks; handle contention errors with bounded retries on the exact command.

Independent transactions do not imply unlimited database resources. Holding an outer transaction while opening multiple `REQUIRES_NEW` transactions keeps outer connections and locks held; manage pool sizing and concurrency accordingly. [Spring: Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)

This lesson's orchestrator model avoids an outer transaction, yet still must bound worker counts and item transaction duration.

## 12. Responses must tell precisely what was accepted

Example of a batch whose items are all resolved:

```json
{
  "batchId": "batch-123",
  "mode": "PARTIAL",
  "state": "COMPLETED",
  "summary": {
    "requested": 3,
    "accepted": 2,
    "rejected": 1,
    "pending": 0,
    "unknown": 0
  },
  "results": [
    {
      "clientItemId": "row-001",
      "outcome": "ACCEPTED",
      "executionRequestId": "exec-101"
    },
    {
      "clientItemId": "row-002",
      "outcome": "REJECTED",
      "error": {
        "code": "ITEM_NOT_ACCESSIBLE",
        "recovery": "REVIEW_ACCESS_OR_REMOVE_ITEM"
      }
    },
    {
      "clientItemId": "row-003",
      "outcome": "ACCEPTED",
      "executionRequestId": "exec-103"
    }
  ]
}
```

An envelope-level success response can be returned when accurately delivering partial results. If only registering asynchronous work, the response should indicate pending processing and provide a status-lookup path per contract, never fabricating final outcomes.

### 12.1. Item errors need accurate recovery guidance

| Error group | Appropriate action |
| --- | --- |
| Missing permission or out of scope | Do not auto-retry hoping to gain access; obtain permission or remove item |
| Invalid business data | Fix data and create a new intent per contract after confirming prior attempt was not accepted |
| Stale version | Reload object and re-confirm contents |
| Transient error with clear proof of no effect | Retry exact command per policy |
| UNKNOWN | Look up or reconcile with the same identifier; do not change keys |
| PENDING | Resume or wait for the existing item; do not assume rejection |

Do not give the client only a `retryable` boolean without indicating whether to use the same content, which key to use, or whether to look up the operation first.

### 12.2. Summary is a derived result

Compute summaries from durable items or an idempotently updated projection. Incrementing `acceptedCount++` on every callback or retry can double-count the same item.

When pagination or read restrictions apply, summaries and returned data must follow disclosure policy. Redacting data must never alter the recorded business outcome.

## 13. Retry only unresolved items

A safe strategy:

1. Re-read the batch using batch ID and current permissions.
2. For `ACCEPTED`, track the existing operation; do not recreate the intent.
3. For `UNKNOWN`, reconcile or retry the exact item intent per supported protocol.
4. For `PENDING`, resume the already-registered item if the system permits.
5. For `REJECTED`, distinguish whether data needs fixing, version needs refreshing, or permissions must change.
6. When creating a corrected intent, use a new key per contract; never attach a different payload to an already-accepted intent.

Do not rely on the last response the client saw to determine server state. The client may lose the response after some items have committed.

### 13.1. Retrying in a new batch

If the system allows it, keep the item intent key for the same intent so the ledger recognizes the prior command. A new batch key only identifies the new manifest; it does not erase item history.

Do not resend all elements with all new keys just because one row failed. Business constraints must still guard against that behavior, but the client should not default to creating duplicate situations.

### 13.2. Can a rejected item be re-evaluated?

Explicitly decide whether a `REJECTED` outcome is permanently stored for that intent or allowed to be retried under certain conditions. A transient error should not be permanently stored as a business error if the contract expects retries.

When fixing input, updating expected version, or creating new business conditions, there is usually a new intent that needs binding to the new content. Key policy and result ledger must reflect that choice accurately.

## 14. Halting, canceling, and mid-batch incidents

### 14.1. Client disconnect

Some items may have committed before the connection dropped. Do not automatically roll them back by resetting state or releasing resources without evidence.

A durable batch and manifest allow the client or worker to re-read and resume precisely the unresolved items. Do not unintentionally create an entirely new batch just because the response did not arrive.

### 14.2. Halting due to infrastructure errors

If policy sources, data, or required connections cannot be fetched, halt and leave unrun items in a state that truthfully reflects reality. Do not mark the entire remainder as invalid input.

If the system cannot recover safely on its own, transition to an operations-intervention state with item identifiers and needed evidence.

### 14.3. Canceling a batch

Canceling orchestration can block items not yet accepted, but does not mean canceling `ACCEPTED` commands. Those commands require their own cancellation or compensation workflow if supported by the business.

Unprocessed items can be marked `SKIPPED` with a cancellation reason, not labeled as a validation error. `ACCEPTED` items retain their operation references and accountability history.

### 14.4. Do not create an implicit saga

If the user wants to reverse succeeded items because another item failed, that is a separate compensation workflow with its own permissions, limits, idempotency, and failure modes. It is no longer a "partial success where the succeeded parts vanish automatically" promise.

## 15. Resource limits, observability, and audit

### 15.1. Batches multiply load beyond request counts

One request with thousands of items can trigger thousands of authorization checks, locks, audits, and commands. Limit size, total cost, and concurrency within appropriate scopes.

Rate limits counting only requests may fail to reflect impact. Per-item or business limits must be calculated server-side and do not replace per-object authorization.

### 15.2. Audits need both batch and item context

Retain batch ID, client item ID, item intent key or safe reference, original actor, tenant, action, target, policy revision, gate, outcome, and operation ID.

Item success audits must reflect the item's own commit. Never log "batch succeeded" before knowing how individual commits turned out.

Rejected attempts must be distinguished from accepted commands. Never log tokens or full sensitive payment data solely to aid bulk reconciliation.

### 15.3. Signals to monitor

| Signal | What to investigate |
| --- | --- |
| Summary mismatches durable item count | Projection is double-counting or updating inconsistently |
| Item `REJECTED` yet an execution command was accepted | Transaction boundary flaw or overwriting recorder |
| Lingering `UNKNOWN` items | Lookup mechanism, commit observation, or provider is failing |
| New batches creating multiple commands for the same intent | Missing idempotency scope or business constraint |
| Cross-tenant errors concentrated in a few rows | Scope mixing, buggy client, or object enumeration |
| Pool exhaustion under higher concurrency | Transaction durations and worker caps need review |
| Many unprocessed items marked validation-failed | Infrastructure errors may be misclassified |

## 16. Testing partial success with controlled faults

### 16.1. Baseline scenario

Prepare three independent items: A valid, B violating a deterministic rule, C valid. In `PARTIAL` mode, prove:

- A and C have committed commands and `ACCEPTED` outcomes.
- B has no remaining command or invalid reservation.
- Summary reflects two `ACCEPTED`, one `REJECTED`.
- No claim that all payments have completed if only commands were accepted.

Actor, payload, and preconditions outside the test target must be valid. If all items are blocked by authentication or schema checks, the test has not reached partial success.

### 16.2. Fault injection at each boundary

| Fault point | Result to prove |
| --- | --- |
| Before accepting B | A remains durable, B not accepted |
| B partially written, then mandatory audit or outbox fails | B's entire acceptance rolls back; A is not rolled back |
| B commits but response is lost | Lookup or retry recognizes old operation, creates no new command |
| Process halts before C | C remains unprocessed, not fabricated as validation failure |
| Writing `REJECTED` races with a worker that `ACCEPTED` | Recorder does not overwrite the succeeded outcome |
| Summary update fails | Committed items are neither lost nor re-executed; projection can be rebuilt |
| Database unavailable around commit | Never asserts `NOT_ACCEPTED` without evidence |

Re-read data using appropriate transaction boundaries. An outer test transaction that auto-rolls back can mask whether items truly committed independently.

### 16.3. Idempotency and item copies

1. Retrying the same batch key and manifest returns the existing batch.
2. Same batch key with modified content results in a conflict.
3. Same item intent in a new batch creates no additional command or quota reservation.
4. Changing keys does not bypass constraints limiting the same payment intent.
5. Duplicate client item ID or contract-violating target is detected before item acceptance.
6. Summary does not increment on redelivery of outcomes or callbacks.
7. Losing read permission does not change `ACCEPTED` to `REJECTED` in the ledger.

### 16.4. Authorization and concurrency

Use independent transactions or workers with barriers or latches to control scheduling:

```text
A. Two items contend for remaining quota insufficient for both.
   Result: total accepted and reserved does not exceed the limit.

B. Two workers pick up the same item or same intent across two batches.
   Result: only the permitted effect occurs and operation references remain consistent.

C. Permission or approval is revoked between items.
   Result: each gate obeys the chosen policy;
   initial role snapshot is not treated as indefinite authority.

D. Item transaction fails, then recorder encounters a newer outcome.
   Result: committed success is not overwritten.
```

Do not use `sleep` as proof of having tested a race condition. Inspect commands, quotas, assignment scopes, audits, and outbox, not just the response.

### 16.5. Testing transaction wiring

Prove that calls actually pass through the transaction bean, each item commits independently, and the action engine joins the right item transaction. Verify rollback configuration for the exceptions used.

Mocking the action engine to return a receipt does not prove atomicity between the command and the item outcome. Those guarantees require integration tests against the real data engine and transaction manager.

## 17. Design pitfalls to avoid

| Approach | Why it fails for partial success | Alternative |
| --- | --- | --- |
| One large transaction, catch and increment successCount | Final commit can roll back parts reported as succeeded | Transaction unit matching the contract |
| Item writes command in a different transaction from outcome | Easy to have an accepted command while item reports not accepted | Command and outcome commit together or explicit reconciliation protocol |
| Turning every exception into `REJECTED` | May have committed or never been evaluated | Classify definitive, pending, and unknown |
| Error recorder overwrites a newer outcome | Destroys the truth of an accepted command | Lock or conditional update plus re-read |
| Batch-level idempotency only | New batch re-executes old items | Item-intent key plus obligation constraint |
| Checking permission on first item only | Lets out-of-scope objects slip through | Guard per item |
| Checking quota once then running in parallel | Elements consume the same remaining quota together | Atomic reservation per acceptance |
| Counting only requests for load limits | One request multiplies workload massively | Cap items, cost, and concurrency |
| Treating client disconnect as nothing happened | Some items may have committed | Durable manifest and outcomes to re-read |
| Canceling batch deletes all effects | Accepted commands have their own lifecycle | Separate orchestration cancel and compensation |
| Incrementing summary on every retry | Double-counts items or commands | Idempotent projection from durable data |
| Displaying `ACCEPTED` as `PAID` | Confuses command acceptance with effect completion | Status aligned with the exact business stage |

## 18. Design exercise

Design a batch for accepting payout execution commands across multiple units within the same tenant. The API supports `PARTIAL`, each item has its own version and approval round, shares a common quota, and can be processed asynchronously by workers.

Describe:

1. Is the atomic unit an item or an item group, and what qualifies as `ACCEPTED`?
2. Which envelope issues are rejected before any processing, and which errors become per-item outcomes?
3. How do batch key, client item ID, item intent key, and execution ID differ?
4. How are command, item outcome, quota, audit, and outbox committed together?
5. How does the recorder behave if another worker committed before the rejection conclusion is written?
6. When a response is lost or commit is unclear, which identifiers do clients and workers use to look up or retry?
7. How do changing permissions, quota contention, and item ordering affect outcomes?
8. Which tests prove A and C succeed, B fails, and retrying does not re-create A or C?

A sound design preserves the truth of each business acceptance: which parts committed, which were not accepted, which are indeterminate, and how to resume without duplicating effects or bypassing per-object authorization.

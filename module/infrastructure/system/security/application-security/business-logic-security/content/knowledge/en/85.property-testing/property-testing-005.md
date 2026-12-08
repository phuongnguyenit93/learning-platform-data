# Idempotency property — Ensuring no extra effects on resubmission

## 1. Lesson objectives

Users clicking a button twice, browsers retrying after a timeout, workers reprocessing messages, or attackers replaying requests can all cause an operation to arrive multiple times. If each reception charges money, deducts limits, or creates another order, the system can violate business rules even when every individual request is completely valid.

**Idempotency property** is the property stating that executing the same identified operation again produces no additional business effects beyond the permitted effect of that operation. Property-based testing verifies this property across diverse data, repetition counts, action sequences, and interruption points, rather than merely sending two identical requests in a fixed example.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, connecting idempotency with business invariants, state machines, object-level authorization, approvals, and transactions. The focus is on writing accurate properties, generating meaningful scenarios, and observing sufficient evidence to detect logic abuse.

After this lesson, you will be able to:

- Define what constitutes the same operation and the scope of an idempotency key.
- Distinguish business effects from request counts, attempt counts, and response payloads.
- Design generators, reference models, and oracles for idempotency properties.
- Test sequential replay, concurrent submission, post-failure replay, and replay across external services.
- Shrink counterexamples while preserving the conditions that trigger the bug.

## 2. From the mathematical property to business commands

### 2.1. Why the familiar formula is not enough

For a state transformation `f`, idempotence is often expressed as:

```text
f(f(S)) = f(S)
```

Setting a target status to `CANCELLED` may satisfy this if setting it again causes no additional side effects. However, a business command typically does multiple things: checks authorization, modifies data, posts ledger entries, emits events, and returns a result. Looking only at the final status field can miss sending two refund commands or creating two reservations.

A command like "debit 200000 VND" is not inherently idempotent. A system can provide an identified operation, such as "execute charge `op-42`", so that replays all reference the same single effect. The property to test belongs to that operation's processing contract, not to an HTTP method name or the mere fact that the client sent a special header.

### 2.2. Observing the meaningful portion of state

Let `B(S)` extract the protected business state: money ledger, order count, consumed limits, and related effects. Given the same initial state, the same environmental conditions, and the same identified command `C`, a sequential property can be written as:

```text
B(execute(S0, [C, C, ..., C])) = B(execute(S0, [C]))
```

This comparison does not require the entire database to match byte-for-byte. Attempt counts, access logs, and observation timestamps may legitimately increase. You must determine beforehand which fields belong to business effects and which changes are purely operational.

If the environment changes between submissions—for instance, permissions are revoked or a quote expires—do not mechanically compare two runs under different conditions. Instead, check the history-based property: a replay does not re-execute the already completed effect, and result data is returned only to callers still authorized to access it per policy.

## 3. Identifying an operation

### 3.1. A key does not stand alone

An idempotency key requires an explicit scope. An illustrative example:

```text
K = (tenantId, operationKind, callerNamespace, idempotencyKey)
```

Where:

- `tenantId` identifies the organization from a trusted context.
- `operationKind` distinguishes command types, such as charge vs. refund.
- `callerNamespace` is the identifier space chosen by policy, which may bind to a user or an integrated application.
- `idempotencyKey` identifies the operation attempt within that space.

This is an illustrative design, not a mandatory formula for every API. If the same operation needs to resume after re-authentication, do not accidentally bind operation identity to a short-lived session token. If multiple subjects may collaborate on the same operation, explicitly define appropriate permissions and key scope.

Organization or subject components must not be trusted merely because the client sent them in the body. Tests should confirm that altering client-supplied fields cannot shift an operation into a different scope.

### 3.2. Keys must bind to meaningful content

Once a key is bound to a command, sending the same key while changing the amount, recipient, or target object must not turn the old operation into a different one.

A common implementation stores a fingerprint of the canonicalized command content. Test properties must rely on the defined canonicalization rules, not solely on raw JSON strings.

| Component | Question to clarify |
| --- | --- |
| Order ID, billing period, recipient | Does changing it create a different business intent? |
| Amount and currency | Which unit represents them, and are multiple equivalent representations accepted? |
| Revision or quote reference | Does it bind the command to previously confirmed content? |
| List element ordering | Is order semantically meaningful or merely representational? |
| Request trace ID | Is it just transport metadata or part of business decisions? |
| Default fields, ignored fields | Are two differing representations considered the same command? |

Do not exclude a field from the fingerprint just to reduce conflicts if that field can alter business outcomes. Nor should you automatically sort every list if element order carries meaning.

### 3.3. Same content is not always the same operation

Two transfers with the same recipient and amount can still be two valid intents if separately confirmed by the user. Do not deduplicate every identical payload system-wide.

Conversely, an order permitted only one charge per billing period may require a business constraint on the billing period, even if the caller changes keys. Key-based idempotency and object-level limits are two separate protective layers that must be tested independently.

## 4. Locking down the result contract before writing properties

You cannot define "correct replay" without knowing which results the application persists and when re-evaluation is permitted.

| Operation state | Illustrative behavior when resending same key and command |
| --- | --- |
| Not yet durably registered | May accept a new operation atomically |
| Key bound, currently processing | Return in-progress status or track the same operation; do not run uncontrolled parallel execution |
| Already succeeded | Return permitted published result of the old operation; create no extra effects |
| Finally rejected and contract stores this result | Replay stored rejection result per access policy |
| External outcome indeterminate | Continue tracking or reconciling; do not default to starting a new effect |

Input validation failures occurring before key binding might not be stored as an operation result. Therefore, requiring "same key, different content must conflict" needs the precondition that the key was bound under the contract. Do not blindly apply that property to a key that was never accepted.

A minimal lifecycle model:

```mermaid
stateDiagram-v2
    [*] --> UNBOUND
    UNBOUND --> PROCESSING: Bind key and command
    PROCESSING --> SUCCEEDED: Record final success
    PROCESSING --> REJECTED_FINAL: Record final rejection
    PROCESSING --> RECONCILING: External outcome unknown
    RECONCILING --> SUCCEEDED: Reconciliation confirms success
    RECONCILING --> REJECTED_FINAL: Confirm final rejection
    SUCCEEDED --> SUCCEEDED: Replay creates no new effect
    REJECTED_FINAL --> REJECTED_FINAL: Replay per stored contract
```

This is a reasoning model and does not cover every implementation state. A client-side `Timeout` does not automatically revert the server-side operation to `UNBOUND`. Similarly, a technical error with unknown side effects must not be arbitrarily classified as a final rejection.

## 5. Property suite to verify

### 5.1. At most one effect per logical operation

For an operation permitted to create at most one charge, let `N(K)` be the number of effective charges tied to that operation identity:

```text
N(K) <= 1
```

This property applies to sequential sends, concurrent sends, and post-failure replays within the contract scope. However, checking `N(K) <= 1` alone is insufficient: a system that always rejects also passes this condition.

Therefore, a control property is needed: given valid preconditions and eventually available system and dependencies, the operation must reach a successful outcome within test bounds and create exactly one effect. This tests liveness/completion alongside non-duplication.

### 5.2. Do not mutate already bound content

If `K` is bound to `C1`, a semantically different command `C2` must not modify the amount or target object of the effect tied to `K`. When the caller is authorized to receive conflict details, the response must follow the conflict contract.

Inspect operation records, business ledgers, and parameters sent to external services. Checking only the conflict response can miss cases where old content was overwritten before returning the error.

### 5.3. Business outcome remains stable after completion

If the first attempt successfully charged `200000 VND`, a replay must not return a new transaction with a different amount because current pricing changed. Immutable outcome fields—such as charge ID, currency, and captured amount—must continue reflecting the original operation.

Every response does not have to be byte-identical. Request trace IDs may be new; the first call may return processing while a later one returns completed. If permissions were revoked, the application may need to deny returning the result rather than replaying private data. Regardless of response, the old effect must not execute again.

### 5.4. Do not bypass authorization or break other invariants

An idempotency key is not an authorization credential. Anyone knowing the key must still satisfy permissions to look up results or execute new operations. A new command must also re-check the state machine, approved revision, current prices, and current limits.

Replaying a completed operation differs from executing a new command. If a record has moved to a state that no longer permits charging, the system may still return the old charge result to an authorized caller, but must not use the replay path to create a new charge.

## 6. Preparing fixtures and independent oracles

### 6.1. A hand-calculable example

Suppose an internal ledger model has:

- Initial balance: `1000000 VND`.
- Record approved at the right revision for a `200000 VND` charge.
- No fees, refunds, or unrelated concurrent operations in this example.

After one successful charge and any number of valid replays:

```text
effective charges for K = 1
total debited for K = 200000 VND
final balance = 800000 VND
```

If you check only the balance, a double-debit followed by an erroneous compensating credit can hide an illegal history. Observe both the transaction ledger and effect identities. If you check only a single operation row, calling an external charge API twice can still slip through.

### 6.2. Choosing the business projection

A snapshot can include:

- Count and total value of charges committed for the operation.
- Status of the relevant billing period or order.
- Referenced revision and approval decision.
- Related limit reservation or release effects.
- Logical events recorded for integration.

Exclude permitted variations such as attempt counts or access timestamps from equality checks. Any exclusion must be justified by the contract to avoid accidentally excluding a field that reveals duplication.

Snapshots compared across two independent runs may contain different randomly generated IDs. Normalize by role and logical identity rather than directly comparing all physical IDs. Within the same completed operation, business outcome identifiers must remain stable per contract.

### 6.3. Avoiding self-confirming oracles

Do not use the production function that decides "is this request a duplicate" to compute the test's expectation. The reference model should be smaller and specification-based: which keys are bound, which commands are equivalent, and which effects are allowed to exist.

For numeric examples, expectations can be fixture constants or simple independent calculations. For complex systems, add conservation relationships between balances and ledgers while accurately accounting for real business fees, currencies, and transaction types.

## 7. Designing meaningful data generators

Property-based testing is more than repeating random strings many times. Generators must produce valid data, boundary data, and abuse variants with clear preconditions.

| Data group | Variants to generate |
| --- | --- |
| Initial state | Unprocessed, processing, succeeded, finally rejected |
| Subject | Authorized, same org out-of-scope, different org, permission revoked after first send |
| Command content | Valid amount, boundary limit, different currency, stale revision, different target object |
| Key | Same key in same scope, different key, same key string in different scope |
| Send count | Single send as control, multiple sequential sends, concurrent send batches |
| Representation | Different JSON field order, default fields, contract-equivalent encodings |
| Failure point | Before binding, after binding, before commit, after commit, after external effect |

Prefer generating states that satisfy preconditions directly, rather than generating huge volumes of data and discarding most of it. For example, a "replay a successful charge" property should regularly start from a command that can actually succeed, not from an unauthorized or unapproved record.

For repetition counts, choose a small range for easy shrinking and add large counts purposefully. Increasing try counts does not replace targeting the right failure points or concurrency schedules.

Monitor the distribution of generated cases: how many succeed initially, how many share a key with different content, how many run concurrently, and how many lose the response after commit. If most cases fail before reaching the idempotency mechanism, large test runs carry little value.

## 8. Sequential replay and payload mutation properties

The snippets below are pseudocode illustrating test structure, independent of any specific property testing library.

### 8.1. Replaying the same command

```text
forAll validApprovedCharge, repeatCount >= 1:
    environment = isolatedFixture(validApprovedCharge)
    K = freshOperationIdentity()

    submit(K, validApprovedCharge)
    awaitFinalOutcome(K, deadline)
    firstResult = readAuthorizedResult(K)
    firstSnapshot = committedBusinessSnapshot(K)

    repeat repeatCount times:
        submit(K, equivalentEncoding(validApprovedCharge))
        awaitFinalOutcome(K, deadline)

    assert successfulEffectCount(K) == 1
    assert committedBusinessSnapshot(K) == firstSnapshot
    assert immutableResultFields(K) == immutableFields(firstResult)
```

Preconditions are that the subject retains appropriate permissions in this test and that generated encodings are genuinely equivalent per contract. Testing permission revocation is a separate property so two distinct expectations are not mixed.

If the API does not return the final result immediately, `awaitFinalOutcome` must wait with a bounded deadline. Timing out while the operation remains stuck is a failure or investigation trigger, not proof that the property held.

### 8.2. Same key, mutated command

```text
forAll validCommand C1, semanticMutation C2:
    bindAndComplete(K, C1)
    before = committedBusinessSnapshot(K)

    response = submit(K, C2)

    assert response matches authorizedConflictContract
    assert committedBusinessSnapshot(K) == before
    assert noEffectCreatedForMutation(K, C2)
```

`semanticMutation` must ensure `C2` differs meaningfully from `C1`. Changing JSON field order is not a semantic mutation if the contract treats them as equivalent. Conversely, changing the recipient or currency typically does not represent the same command.

If the key is still only in processing state, the exact conflict response may differ per contract. The core property remains: never overwrite bound content and never create effects for the replacement command.

### 8.3. Different keys on the same object

Generate two distinct keys targeting a billing period that may be paid only once. After both commands, total effects must obey the billing period's rules. This is a complementary business-invariant property; do not cite it as proof that two keys always represent the same operation.

For domains permitting repeated valid intents, add a control test verifying that two new keys can produce two effects when all conditions hold. This catches overly broad deduplication that drops legitimate transactions.

## 9. Generating histories with a state model

To catch bugs appearing after multiple steps, use a model holding minimal state per key: unbound, bound content, processing, and final outcome. The model does not need to replicate production locking or transaction algorithms.

Commands generated in a history may include:

```text
Submit(K, C)
Replay(K, equivalent(C))
Submit(K, changed(C))
ReadOutcome(K)
DropClientResponse(K)
CrashWorkerAt(point)
RecoverWorker()
AdvanceControlledTime(delta)
RevokeReadPermission(actor, resource)
```

Fault-injection, time, and permission control commands are exposed only in an appropriate test environment. They are not user-facing recovery APIs.

After each step, check observable invariants. After steps where the system can finish, await the outcome per contract and verify progress. Checking only at the end of a sequence can allow a later step to mask an intermediate duplicate effect.

A notable history:

```text
Submit(K, C)
  -> server commits successfully
  -> response never reaches client
Replay(K, C)
ReadOutcome(K)
```

The model expects one effect and the same completed business outcome. A client failing to receive a response is no reason to reset the model to "never executed".

Another history:

```text
Complete(K, C)
RevokeReadPermission(actor, resource)
ReadOutcome(K)
Replay(K, C)
```

Expect data disclosure to follow active permission policy while generating no new effects. Tests must distinguish being denied read access to results from treating the old operation as never having occurred.

## 10. Testing concurrent submissions

Two requests with the same key can both see "no existing operation" if the implementation performs check-then-write without atomicity. Sequential testing does not produce this scenario.

### 10.1. Properties to observe

Given a valid command and a defined key, start multiple requests nearly simultaneously. After the system finishes processing:

- At most one logical operation is bound within the key scope.
- Exactly one successful effect exists when success and liveness conditions hold.
- Responses match the contract, potentially including processing, success, or lookup instructions.
- Every published success result references the same business effect.
- No extra debits, orders, or reservations exist.

Every request does not have to return success immediately unless the API contract mandates it. What matters is that outcomes do not contradict each other regarding the operation and do not create duplicates.

### 10.2. Controlling concurrency schedules

Use entry synchronization points or a test execution-schedule controller to increase the chance that two requests hit the contention window. Relying on arbitrary `sleep` calls commonly creates flaky tests.

Avoid placing a wait barrier after the first request has already acquired a lock that the second request needs to reach that same barrier. Otherwise, the test induces an artificial deadlock unrelated to the bug under investigation.

For complex concurrent histories, record invocation times, return times, and outcomes. Compare against a valid serialization order per specification. Overlapping requests need not have a fixed order; do not force a specific worker to always win if business logic does not require it.

Read evidence from committed data in a fresh appropriate context. Mock repositories or a database with different locking semantics from the target environment cannot prove concurrency properties of the real deployment.

## 11. Failures, transactions, and recovery workflows

Even a good locking mechanism can fail if recording effects and persisting results are unsafely split.

| Interruption point | Risk | Property after recovery and replay |
| --- | --- | --- |
| Before binding key | Unclear whether request was accepted | Per contract, may accept without creating duplicates |
| After binding, before effect | Operation stuck in processing | Clear path to resume or finalize when recovery conditions hold |
| After writing effect in transaction, before commit | Partial data | Uncommitted changes roll back; retry does not double-apply |
| After commit, before response | Client thinks it was not processed | Replay identifies old result without re-executing |
| After external effect, before saving internal result | Charge may have already occurred | Track, reconcile, or replay with same external ID per contract |
| When old worker resumes after recovery worker | Both workers create effects | Ownership and effect-control mechanisms prevent duplicate processing |

For pure-database commands, business effects, operation records, and outbox events can be designed to commit in the same transaction. Tests must prove they do not diverge at relevant failure points. Writing a row to an idempotency table first and blindly assuming all retries succeeded can lose the operation if the process crashes before creating the effect.

If leases allow another worker to take over, lease expiry does not prove the old worker has stopped. Test the old worker waking up and attempting to continue. Depending on design, conditional updates, fencing/generation tokens, or checks at the effect target must prevent the stale owner from producing invalid results.

Do not turn every technical error into a final rejection and delete the key. When the effect is unknown, doing so lets the next submission create an extra transaction. The model must preserve the distinction between not executed, processing, completed, and unknown outcome.

## 12. External services and redelivered messages

### 12.1. Observing effects outside the system

Idempotency in an internal database does not automatically guarantee a payment gateway charges only once. In integration tests, use a simulator that records external operation IDs, call counts, and accepted charges.

A counterexample to generate:

```text
external service receives and creates charge
  -> response is lost
  -> internal worker recovers
  -> worker resends
```

If the external service supports deduplication via an appropriate ID and the application uses the contract properly, multiple calls can still correspond to one charge. The property to verify is effect count and internal consistency, rather than assuming network call count must equal one.

If there is no deduplication or reliable lookup at the external boundary, do not infer an exactly-once effect guarantee solely from local tests. Scope your claims and verify the reconciliation or compensation workflow the design actually provides.

### 12.2. Outbox and idempotent consumers

A logical event can be delivered multiple times. A consumer property can state: reprocessing the same event ID does not add extra funds or recreate an already recorded effect.

Inject failures between checking whether an event was processed and writing business state. Without proper protection across both steps, two consumers can both apply the effect. Storing a `processedEventIds` set in memory is only a weak oracle if processes can restart or multiple instances run concurrently.

Having one logical event in the outbox does not mean only one technical delivery occurs. Tests must distinguish logical events produced, delivery attempts, and effects applied by consumers. Assuming messages are eventually delivered and recovery components run, the system must both avoid double-counting and make progress toward the required effect.

## 13. Key retention limits, permissions, and environment changes

### 13.1. Testing near and past expiration

If the contract specifies a key retention TTL, use a controllable clock in tests to generate timestamps before, right at, and after expiration. There is no need to wait real-world durations to test expiration behavior.

Replay properties within the promised window differ from behavior after records are purged. After retention expires, the system may no longer replay the result by key. However, historical financial effects or orders still exist; long-term business constraints must continue holding within policy scope.

Test record cleanup concurrently with replay. The outcome must never be that a key bound to an indeterminate effect is freed in a way that permits creating a new rule-violating transaction.

### 13.2. Testing scope isolation

Generate the same key string in two distinct valid scopes. If the contract isolates them, operations must not return each other's results. Also attempt swapping `tenantId` from the client or reusing another subject's key to ensure isolation is enforced from trusted context.

Do not equate allowing keys in different scopes to exist with allowing a subject to act on the same target object. Object-level permissions and order invariants still need verification.

### 13.3. Changing quotes and approvals

After a success, replaying the old operation must preserve the outcome that occurred, rather than recomputing the charge using a new quote. Before a new operation, the system must re-verify price, status, and approved revision under current policy.

If a final rejection result is stored, granting the user additional permissions does not automatically turn a replay of the old key into a newly succeeded command. Tests should clearly specify when a new operation must be created and intent re-confirmed.

## 14. Shrinking counterexamples and reproducing bugs

A property testing run may uncover a bug after dozens of steps. Its value increases when reduced to a short, stable, explainable history.

An example minimal counterexample might be:

```text
1. Submit K to charge 200000 VND
2. External service charges successfully but drops response
3. Restart worker
4. Replay K and create an extra charge
```

When shrinking, preserve:

- The same operation identity across related replays.
- Truly equivalent or truly distinct content depending on the property under test.
- Required permission, status, and approval preconditions.
- Failure points or overlap relationships that create contention.
- Time windows or key states if the bug depends on them.

If a shrinker turns two keys into different values, a "same key duplicates effect" bug turns into a different problem. If it shrinks an amount to a value rejected by validation, the sequence stops reaching the buggy code. Shrinkers suited to constrained data are needed.

Save the seed, shrunk data, fault schedule, and necessary execution markers. Seeds reproduce random generation choices, not always OS or network scheduling. For concurrency bugs, add mechanisms to control or record meaningful schedules.

After fixing the bug, keep a clear regression case for the minimal counterexample and continue running general properties. Do not merely tweak generators to avoid the sequence that failed.

## 15. Placing tests at the layer capable of proving the property

| Layer | Appropriate evidence | Limitations to remember |
| --- | --- | --- |
| Unit or model | Command equivalence, lifecycle, replay rules | Does not prove real database atomicity |
| Integration with suitable DB | Key constraints, transactions, recovery, contention | Requires controlling commits and data between runs |
| API | Key scope, lookup authorization, payload conflict, public contract | Must be paired with observing committed effects |
| External service integration | Timeout after effect, external IDs, reconciliation | Simulator must reflect behaviors needing verification |
| Selective end-to-end flows | Retries across multiple components and duplicate messages | High cost, hard to cover every failure schedule |

Place generators and command-equivalence checks in the fast suite. Run transaction, concurrency, and boundary-failure properties whenever sensitive processing mechanisms change. Long histories or large seed counts can belong to extended suites, but do not replace minimal regression cases run regularly.

Each try requires isolated data and cleanup that does not affect other runs. For crash tests, re-initializing the service's in-memory state is necessary to catch implementations holding keys only in RAM; durable scenario data must survive to test recovery.

Do not let a test framework's outer transaction wrap mask real commits or serialize requests meant to contend. Never conclude concurrency properties of a real database solely from an alternative engine with different locking behavior.

Common signs of weak testing:

- Sending only two sequential requests and checking for the same HTTP status code.
- Checking only that one idempotency row exists without inspecting the ledger or external service.
- Checking only non-duplication without a valid control case that must complete.
- Using the same production function to classify commands and compute all expectations.
- Creating a fresh key on every retry so the replay path is never tested.
- Bypassing current authorization checks because the client knows the key.
- Using network call counts instead of business effect counts in a retryable design.
- Passing tests while operations are still processing without a final outcome.

## 16. Checklist for idempotency properties

- Operation identity, key scope, and payload equivalence rules are clearly defined.
- When keys are bound and which outcomes are stored are specified.
- Business state expected to stay invariant on replay is described.
- Same key/same command, same key/different command, and equivalent encoding variants are tested.
- Valid control cases prove operations can complete exactly once.
- Result access authorization and cross-scope isolation are tested.
- Object-level invariants are tested when callers rotate keys.
- Concurrent requests are generated and committed data is observed.
- Failures are injected before commit, after commit, and at relevant external effect boundaries.
- Process recovery, key retention TTL, and indeterminate outcomes are tested per contract.
- Requests, message deliveries, and business effects are distinguished.
- Seeds, shrunk data, and fault schedules sufficient for reproduction are preserved.

The property to protect is that each identified operation produces only its permitted effect, while valid operations still complete and results are disclosed only when authorized. Property-based testing turns that statement into many verifiable histories, including retries occurring at the exact moments when systems most easily lose consistency.

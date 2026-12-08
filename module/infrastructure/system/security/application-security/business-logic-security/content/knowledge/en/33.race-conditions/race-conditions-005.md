# Check use gap

## 1. A check result can become stale before it is used

An application verifies that a refund request has been approved, then reads the amount and sends the execution command. Between those two steps, another request modifies the amount or revokes the approval. Each endpoint may check permissions individually, yet the execution chain can still rely on a conclusion that no longer applies to the data being used.

A **check use gap** is the window between when a condition is checked and when an effect is produced based on that condition. If data, object identity, permissions, or state can change during this window, the check result can become invalid.

This is the core idea behind **time-of-check to time-of-use**, commonly abbreviated as **TOCTOU**. MITRE describes CWE-367 as a condition where a resource's state changes between checking and using it, invalidating the earlier check result. [MITRE CWE-367](https://cwe.mitre.org/data/definitions/367.html)

In business logic security, the issue does not occur solely between threads sharing in-memory variables. It can span two HTTP requests, two transactions, a queue, a worker, or an approval wait lasting several minutes. Java code with zero in-memory data races can still have business-level races.

What must be guaranteed is not "the check function was called", but rather:

> The effect executes on the exact object, exact content, and exact conditions covered by a valid authorization decision.

The point of use must also be specifically defined. In one design, it is committing a database change; in another, it is finalizing a durable execution command or dispatching an irreversible task to an external service. These points are not automatically identical.

## 2. An interleaving schedule that approves the wrong content

Suppose refund request `refund-81` has an amount of 100,000 minor units, a defined currency, and a defined original transaction reference. That content is approved by a manager at revision 4. An unsafe implementation stores only `approved=true` without binding the approval to the content.

The execution flow might look like:

```java
// Unsafe example: separate reads are not bound to each other.
if (approvalService.isApproved(refundId)) {
    Refund current = refundRepository.findById(refundId);
    gateway.executeRefund(
            current.originalPaymentRef(),
            current.amount(),
            current.currency());
}
```

An adverse interleaving schedule:

| Time | Request A: execute | Request B: edit request |
|---|---|---|
| T1 | Checks `approved=true` for revision 4 content | |
| T2 | | Edits amount, creates revision 5, yet keeps approved flag |
| T3 | Reads current amount from revision 5 | |
| T4 | Sends command with revision 5 based on revision 4 approval | |

The flaw has two connected sides: the edit path fails to invalidate the approval properly, and the execution path fails to verify which approval covers the content being used. Fixing only one side while leaving another write path bypassing the rule can still leave a vulnerability.

Even if the approved flag is cleared properly at T2, A may still retain the conclusion read at T1 and proceed. If A read the entire request before T2, you must determine whether business rules allow using that finalized snapshot or require the new edit to block execution. Using the old copy is not inherently right or wrong; it must match the published versioning, cancellation, and authorization contract.

Another variant does not edit the amount but cancels the request after A checks. Another changes tenant relationships or object references. The common thread is that A assumes an attribute still holds without a mechanism to retain or verify that attribute at the point of use.

## 3. Identify invariants and mutable facts

### 3.1. Invariants of the refund example

For clear discussion, the example uses the following invariants:

- Execute only within the granted tenant and on a request the principal is authorized to act on.
- Executed content must match approved content: amount, currency, original transaction, and other critical fields.
- Approval must remain valid at the system-defined execution commitment point.
- One revision must not produce multiple logical refund effects due to duplicates or retries.
- Cancellation or content modification must compete with execution commitment under an explicit rule.
- An unknown outcome from a remote effect must never be interpreted as "definitely not executed".

If there is an aggregate invariant such as total refunds not exceeding the captured amount, you must additionally protect the original transaction resource or corresponding limit ledger. Locking one refund request alone does not hold the sum across multiple requests. The examples below focus on the check-use gap, without assuming a single request lock solves every refund rule.

### 3.2. Mapping check and use

An analysis table helps locate the exact gap:

| Checked condition | Point where result is used | What can change in between |
|---|---|---|
| Request is approved | Commit execution command | Content, approval validity, cancellation state |
| Principal has permission on request | Update or publish data | Group membership, target tenant, delegation scope |
| Balance is sufficient | Record reservation or deduct limit | Another request consuming the same resource |
| Object belongs to a case/record | Read, modify, or delete resource | Object relationship, content revision, references |
| Single-use code is unused | Record effect and mark used | Another request consuming the same code |
| File passed inspection | Import, download, or process file | Content at the same name or key replaced |

For each row, identify who can change the fact, via which endpoints, workers, and data sources. A valid change by another user suffices to create a race; a wholly unauthorized endpoint is not required.

The gap is not measured solely in milliseconds. Caches holding stale decisions, lagging replicas, or messages waiting in queues can make decision data far staler than the gap between two lines of code.

## 4. Fixes that feel safe yet fail to close the gap

| Approach | Why it is insufficient |
|---|---|
| Checking twice in a row | Facts can still change after the final check without coordination |
| Moving check closer to use | Narrows the window, does not eliminate bad interleavings |
| Adding `@Transactional` while keeping queries unchanged | Isolation level and resource scope may not protect required conditions |
| Locking only when starting to write | Data used to decide may already be stale before acquiring the lock |
| Using `synchronized` in the service | Does not coordinate across JVMs, workers, or external writers |
| Using unpredictable UUIDs | Does not preserve permissions, state, or object version |
| Disabling button or debouncing on frontend | Other clients can still send competing requests |
| Reducing network latency or upgrading hardware | Not proof that all execution schedules are valid |
| Adding audit after the effect | Aids investigation, does not stop unauthorized effects already executed |
| Using an idempotency key alone | Does not bind permissions and approved content if the initial command was wrong |

A final check is valuable when bound to the execution step via a mechanism that holds conditions, compares versions, consumes a one-time right, or commits an immutable command. It does not become atomic merely by being called a "final check".

OWASP recommends a final control point tied to execution and requiring re-authorization when critical transaction data changes. How this applies to a database or external service must still be designed around actual boundaries. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

## 5. Binding conditions to the update operation

### 5.1. Use conditional updates when conditions live on the right data

For state and version conditions on a single request, checks can be embedded into the state transition statement:

```sql
UPDATE refund_request
SET state = 'EXECUTION_QUEUED',
    execution_id = :execution_id,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND id = :refund_id
  AND state = 'APPROVED'
  AND content_revision = :expected_content_revision
  AND approved_content_revision = content_revision
  AND row_version = :expected_row_version
RETURNING id, tenant_id, execution_id,
          content_revision, amount, currency, original_payment_ref;
```

This example uses PostgreSQL syntax with placeholders; real implementations must bind parameters. One returned row indicates the command passed those predicates within the transaction—not yet that it committed or refunded at the target service.

Zero rows returned means do not proceed to create an effect based on old assumptions. It could be a version conflict, wrong state, or missing object in scope; caller responses must follow information-disclosure policy rather than querying broadly to explain using another tenant's data.

The statement above only protects predicates encoded on that row. It does not prove current permissions, unexpired approval, remaining limit on the original transaction, or absence of other blocking conditions. Those facts need corresponding predicates or coordination protocols; never tack on an unprotected read and declare the whole workflow atomic.

### 5.2. Separate content revision from state version

In the example:

- `content_revision` increments on edits meaningful to approval, such as amount, currency, or original transaction.
- `approved_content_revision` identifies the revision covered by a valid approval; clients must never set this field directly.
- `row_version` increments on changes the protocol needs to detect, including state transitions.

Separating the two concepts avoids confusing a `DRAFT -> APPROVED` transition bumping a technical version with content actually changing. Another versioning model may be used as long as it clearly defines what approval covers and every important edit path participates.

If a field affects the outcome without incrementing the revision and without entering the snapshot, a gap remains. For instance, versioning only the amount while letting a worker re-lookup a mutable destination can still execute the wrong intent.

### 5.3. Commit the result and next command in the same transaction

After the conditional update succeeds, values from the transitioned row serve as the source to build the execution snapshot and outbox. They must be saved in the same transaction as the state transition. Never commit `EXECUTION_QUEUED` first and read current data again in another transaction to build the command.

If creating the snapshot or writing the required outbox fails, roll back the state transition. Never call a remote service before knowing the command-commitment transaction has committed. A unique constraint matching the execution domain—such as tenant, request, and revision in a once-per-revision execution model—is an extra defense layer against duplicate effects.

For other optimistic locking mechanisms, verify update outcomes and ensure checked versions belong to the right facts. A version on the request will not detect permission or limit changes elsewhere unless they participate in the protocol.

## 6. Keeping checked state stable with locks

### 6.1. Acquire locks before checking decision data

Another way to protect the decision chain is acquiring appropriate locks, reading state after locking, checking, and writing in the same transaction:

```text
BEGIN
  lock resources needing coordination in a common order
  read or refresh protected state
  verify approved content, permissions, and state machine
  finalize snapshot and execution command
COMMIT
```

All writers capable of invalidating conditions must follow the protocol or be blocked by an equivalent constraint. Locking the request only in the execution endpoint while letting edit, cancel, or import endpoints update via uncoordinated paths still fails to preserve invariants.

After waiting for a lock, do not use stale conclusions computed prior to waiting. Re-read/refresh data inside the protected region and re-evaluate. Isolation rules and ORM caches also affect the data actually received; a method named `lock()` does not automatically replace every stale object held in code.

### 6.2. Lock the right scope for the condition

Locking the request root may suffice to coordinate content edits, approvals, and command commitment if they all follow that protocol. If total refunds for an original transaction must be checked, other requests compete for the same resource, so the corresponding aggregate must be protected.

If permissions depend on a membership table or parent object state, locking the request does not automatically lock those facts. If the condition is "no record exists yet", a row lock finding zero rows does not lock absence. You may need unique constraints, an existing guard row, aggregate versioning, or appropriate isolation.

Consider inserts, deletes, and relationship changes, not just updates to a known row. An aggregate check over the current set can be altered by a newly inserted row that locks on existing rows do not cover.

### 6.3. Do not extend transactions across remote effects

Holding database locks while calling a gateway does not make two systems commit together. The gateway may execute and then the database rolls back; or the database times out while the gateway still processes.

The locked region should finalize decisions and durable commands needed, then end. Remote effects are coordinated separately via stable identifiers, state machines, target-side idempotency, and reconciliation. When using pessimistic locks, wait timeouts, consistent lock ordering, and rollback/deadlock handling remain necessary; that is the cost of the mechanism, not a reason to skip checks.

## 7. Building an execution snapshot from the exact approved data

### 7.1. Which fields should the snapshot lock down?

An execution snapshot is a durable representation of the authorized execution intent. Example:

```json
{
  "executionId": "execution-904",
  "tenantId": "tenant-17",
  "refundId": "refund-81",
  "contentRevision": 4,
  "approvalRef": "approval-233",
  "amountMinor": 100000,
  "currency": "VND",
  "originalPaymentRef": "payment-502",
  "policyVersion": "refund-policy-v6",
  "requestedBy": "user-42"
}
```

This is synthetic data. The snapshot contains no gateway credentials. Values come from server-verified data, never by copying raw client payloads and marking them approved.

Once the snapshot is finalized, the worker must not swap amount, currency, or original transaction by reading a mutable "current" profile. If a reference inside the snapshot still points to replaceable data, lock down the exact version or immutable identifier of the real target.

Snapshots must also be protected from arbitrary tampering. A digest helps detect changes if verified against a trusted source, but does not by itself authenticate permissions or prove data was approved. Never accept a client-supplied `approvalRef` or digest as sufficient proof.

### 7.2. Illustrating a commit point in Java

The pseudocode below illustrates design boundaries; dependencies are contracts to implement. `tx.required` returns success only after commit.

```java
public QueueReply queueRefundExecution(
        VerifiedContext context,
        ExecuteRefundCommand command) {

    ValidatedCommand input = commands.validate(command);
    access.requireExecutionFunction(context);

    return tx.required(() -> {
        LockedExecutionContext locked = repository.lockExecutionContext(
                context.tenantId(), input.refundId());

        access.requireCanAccessExecutionWorkflow(context, locked);

        IdempotencySlot slot = idempotency.reserveOrLock(
                context.tenantId(), context.subjectId(),
                "QUEUE_REFUND_EXECUTION", input.idempotencyKey());
        String fingerprint = fingerprints.forExecutionIntent(input);

        if (slot.hasResult()) {
            slot.requireSameFingerprint(fingerprint);
            return slot.authorizedResultFor(context);
        }

        Instant decisionTime = clock.instant();
        ExecutionDecision decision = rules.evaluateQueueGate(
                context, locked, input, decisionTime);

        if (!decision.allowed()) {
            QueueReply denied = QueueReply.denied(decision.publicReason());
            slot.complete(fingerprint, denied);
            outbox.append(events.executionQueueDenied(
                    context, locked, decision));
            return denied;
        }

        ExecutionSnapshot snapshot = snapshots.fromLockedApprovedData(
                ids.newExecutionId(), locked, decision);

        executions.insertUnique(snapshot);
        locked.refund().queueExecution(snapshot.executionId());
        QueueReply queued = QueueReply.queued(snapshot.executionId());

        slot.complete(fingerprint, queued);
        outbox.append(events.refundExecutionRequested(snapshot));
        return queued;
    });
}
```

Conditions making this example meaningful:

- `lockExecutionContext` protects the rows required by the decision in a consistent order with edit, approve, cancel, and other writers. If related quota or permission resources are missing, the code does not yet hold those invariants.
- `evaluateQueueGate` verifies tenant, object-level permissions, expected revision, content-matched approval, state, and time conditions per contract. It does not merely check an `approved` boolean.
- Decision time is captured after completing required lock waits. A timestamp from request start may already be stale by the time processing proceeds.
- Snapshot, state transition, idempotency result, and outbox share the same transaction of the same database resource. Commit failures must not return as successfully queued.
- `insertUnique` carries a constraint matching the real business domain. If each request may only be refunded once in its entire lifecycle, protect by tenant and request; unique by revision alone does not prevent re-execution on another revision.
- Idempotency handles races when a key does not yet exist, binds fingerprints, and prevents replays from reading outcomes outside current permissions.
- The denied branch returns a result so audits inside the transaction can commit. If throwing an exception rolls back, use a different audit path; never assume a deny record survives on its own.

This commit point ensures the queued command matches accepted content. It does not confirm the gateway has refunded, nor automatically satisfy policies allowing cancellation or approval revocation while waiting in a worker queue.

### 7.3. Every significant change must affect approval validity

An easy-to-reason-about policy is permitting content edits only in draft state. Editing approved content must open a new revision and invalidate old approvals before that revision can be queued.

Once an execution is pending, do not allow direct edits to the snapshot. If the product requires editing or canceling, process the old execution per the state machine, confirm it has not crossed the point of no return, and create a new intent per contract. Never reuse an execution ID for a different payload.

Even a field hidden on the approval screen can matter if it affects the effect. Trace backward from data the gateway actually uses to approved data, rather than versioning only currently visible UI fields.

## 8. Closing gaps across queues and external services

### 8.1. A final gate at the API does not cover worker queue wait time

An illustrative workflow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> APPROVED: approve content revision
    APPROVED --> DRAFT: edit content and invalidate approval
    APPROVED --> CANCELLED: cancel before queueing
    APPROVED --> EXECUTION_QUEUED: finalize snapshot
    EXECUTION_QUEUED --> CANCELLED: cancel before dispatch commit point
    EXECUTION_QUEUED --> DISPATCH_COMMITTED: worker passes execution gate
    DISPATCH_COMMITTED --> SUCCEEDED: target confirms completion
    DISPATCH_COMMITTED --> FAILED: confirmed terminal failure
    DISPATCH_COMMITTED --> RECONCILING: outcome unknown
    RECONCILING --> SUCCEEDED: reconciliation completed
    RECONCILING --> FAILED: reconciliation terminal failure
```

This is a simplified model. `DISPATCH_COMMITTED` means the system committed authority to send a specific execution, not proof the request reached the gateway. Terminal `FAILED` may only be set with matching evidence, never assigned from an unknown-outcome timeout.

If policy permits canceling while queued, the worker must coordinate with cancellation before transitioning `EXECUTION_QUEUED -> DISPATCH_COMMITTED`. Both use the same coordination point or conditional update so only one decision wins.

If cancel wins first, the worker must not send the command. If dispatch wins and crosses the boundary where cancellation is no longer guaranteed, the API must not promise "canceled, so definitely not refunded". It can record a late cancellation request and process per actual gateway capabilities.

### 8.2. Immutable snapshots protect content, not automatically all current permissions

The worker must verify command source, execution ID, tenant, and state. If business rules require the approval to remain valid or the requester to remain authorized up to the dispatch point, the worker must evaluate that condition using appropriate data and coordination mechanisms at this point.

Another option is creating a durable business mandate after approval. The mandate must have explicit scope, expiration, consumption rules, and revocation conditions; the worker checks mandate validity. A captured role or stale session does not automatically become a mandate.

If you merely check a permission service and then call the gateway, a revocation can still occur in between. When policy demands revocation take effect up to a specific boundary, design that boundary with the executor or an appropriate reservation/authorization-commit protocol. A local database transaction does not automatically guarantee atomicity with decisions on remote systems.

### 8.3. The side-effect executor must prevent duplicate execution

Outbox can redeliver the same message. A worker can crash after the gateway completes but before saving the result. Therefore, a stable execution ID must be used under the idempotency or deduplication contract supported by the execution target.

You must know how long the target retains deduplication keys, whether payloads are bound, and which reconciliation APIs exist. Setting a header named `Idempotency-Key` does not prove the target actually provides those guarantees. If the target lacks required capabilities, do not claim no-duplicate guarantees purely from a source-side outbox.

When outcomes are unknown, hold `RECONCILING`, look up by original identifier, and retry under the same safe contract. Never swap execution IDs to bypass a wait or "start over". Compensation, if any, is a separate business operation that may require permissions and can fail; it does not make the original effect never happen.

## 9. Preserve object identity, not just the read value

### 9.1. The same external ID can point to different content

Suppose the system scans a file at object key K, and an import worker later reads K. If K is overwritten after scanning, the worker consumes uninspected content even though the key did not change. Similarly, a recipient alias could be repointed to a different target between approval and execution.

Use immutable identifiers/versions or platform-guaranteed handles pointing to the exact resource, alongside controls blocking out-of-protocol replacements. For files, bind scan results to content version or content digest and execute on that exact version. Never treat `scanPassed=true` on a logical record as proof that all content under the same name was scanned.

If you merely compare digests before use and then reopen a mutable key, a new gap exists between comparison and read. The mechanism must bind usage to the exact verified version/handle, or make content immutable within the required scope.

### 9.2. State returning to an old value does not prove nothing changed

An object can transition `APPROVED -> CANCELLED -> APPROVED`. Checking only that final state equals `APPROVED` does not tell whether it is still the old approval or went through an edit, cancel, and re-approval.

Monotonically increasing revision/generation numbers and version-bound approvals help identify meaningful change history. Never reset versions or reuse execution tokens from an old cycle to make data appear unchanged. This is the problem class commonly called ABA when the visible value returns to its initial value yet context has changed.

### 9.3. Time-based conditions need a defined evaluation point

Expiring quotes, expiring approvals, or released reservations can alter conditions without any data-editing request. Specify whether validity is required at queueing, at dispatch commitment, or at target intake.

Use a trusted server clock and understand the instant a timestamp represents. A timestamp taken from the client or transaction start is not automatically valid after waiting for locks. If commitments require validity at an external target, the target must participate in checking or the authorization-commit contract must cover that duration.

Likewise, short TTLs only narrow the window for using a stale capability. They do not provide instant revocation and do not automatically make a capability single-use. Single-use conditions must be enforced atomically at the authority producing the effect.

## 10. Choosing a mechanism based on what must stay invariant

Not every check-to-use interval must be eliminated with a long-held lock. You can make conditions immutable, bind use to versions, or define an explicitly scoped committed execution authority. What matters is that the mechanism genuinely guarantees the chosen invariant.

| What to preserve | Design direction | Limits to remember |
|---|---|---|
| State transitions only once | Conditional update, state machine, unique constraint | Protects only defined predicates and key domains |
| Executed content matches approved content | Approval-bound revision, immutable snapshot | Every field and reference affecting the effect must be in scope |
| Resource remains sufficient at commit | Conditional update, reservation, or appropriate aggregate lock | Per-request locks do not hold sums across multiple requests |
| Multi-row conditions stable during brief decision | Locking protocol, shared version, or appropriate isolation | Every competing writer must participate; analyze inserts and absence |
| Permissions remain valid to a specific boundary | Coordinate permissions with commit/gate or valid mandate | Role caches and one permission-service call do not create remote atomicity |
| Object not swapped under the same name | Immutable handle/content version, replacement controls | Comparing then reopening by name can create a new gap |
| Effects do not repeat on retries | Stable execution ID and deduplication at effect point | Source-side outbox or locks do not automatically guarantee target single-execution |
| New changes cancel a pending command | State machine and coordination point competing with dispatcher | Past the point of no return, respond honestly about actual capability |

One way to self-check a design is answering in order:

1. Which exact facts does the decision rely on?
2. Which facts can still change, and who has permission to change them?
3. Which lock, predicate, version, or constraint does every competing change hit?
4. After committing authority, exactly what data does the effect use; are any mutable lookups left?
5. If a process crashes right after committing or right after the effect, how does the next handler know the outcome?

If the answer is merely "check again one more time" or "requests usually run very fast", the design has not shown what stops an adverse interleaving. Conversely, a command may wait a long time while keeping content safe if the durable snapshot and execution authority are genuinely permitted by policy; wait duration is not itself a vulnerability.

## 11. Testing check use gaps with deliberate execution schedules

The scenarios below are suggested test specifications for an implementation. They are not test results run inside this lesson.

### 11.1. Pick a pause point after the check

For a vulnerable implementation, insert a test-environment hook right after reading approval. Use two threads and independent connections/transactions:

```text
Setup: refund-81 at revision 4, approval covers revision 4.

T1: reads approval condition, signals it reached the pause point.
T2: performs a valid content edit along the path under test.
T2: commits and signals completion of the edit.
T1: continues to the point of use.

Observe: does the execution command use data not covered by the approval?
```

You do not need high load or random waits to reproduce the exact gap. A deliberate schedule demonstrates why two individually valid operations produce an invalid effect when interleaved.

Hooks are controlled test instruments, never a delay mechanism enabled in production. When reproducing in realistic environments, use test objects and mock or sandbox targets appropriately to avoid producing real business effects.

### 11.2. Once locked, drive tests according to the new contract

Do not pause T1 inside a locked region and force T1 to wait for T2 to finish editing a row T1 itself has locked. That test creates a circular wait of its own rather than proving a flaw in the new protocol.

Test both orderings separately:

- **Change wins first**: T2 edits, creates a new revision or invalidates approval, and commits. T1 must refuse committing new content with the old approval, or handle the conflict per contract.
- **Execution commit wins first**: T1 commits the snapshot and state first. T2 must be blocked from directly editing that execution, or go through an allowed cancel/edit workflow. Committed commands must never silently mutate payloads.

The main assertion is that no effect exceeds authorized content and permissions, not that one specific transaction always wins. Cases allowed to execute an old snapshot must verify that authority to commit that snapshot remained valid per contract, not just check identical bytes.

### 11.3. Key scenario matrix

| Scenario | Expectation to verify |
|---|---|
| Amount changed after approval | New content does not execute under old approval |
| Currency or original payment reference changed | These fields participate in revision/snapshot and are bound like amount |
| Hidden field edited that gateway actually uses | No effect-influencing input falls outside approved scope |
| Request canceled between check and queue gate | Does not commit command based on pre-cancel state |
| Cancel racing with worker dispatch | Clear effective ordering; never both confirm guaranteed cancel and send command against commitment |
| Approval expires while waiting for lock | Evaluated at policy-compliant time, not unfounded stale timestamp |
| Permission revoked while command sits in queue | Obeys current permission contract or defined mandate |
| Two requests using the same approval | Does not create multiple executions violating business domain, even with different idempotency keys |
| Same key but changed expected revision | Returns conflict, not treated as retry of same intent |
| Snapshot committed yet worker re-reads new profile | Effect still uses exact target/version covered by snapshot |
| Same object key but file content replaced | Does not consume content differing from inspected version |
| State returns to `APPROVED` after cancel/edit cycle | Old approval or generation cannot be reused illegally |
| Command-commit transaction rolls back | No valid queue command claims that portion committed |
| Required outbox write fails | Does not leave queued-success state lacking durable command |
| Relay redelivers and worker reruns | Execution target creates no new effect outside deduplication contract |
| Gateway succeeds but worker loses ACK | Keeps original identity, reconciles; does not immediately create a new command |
| Replica returns stale version | Stale data never used as evidence of current state at authoritative point |
| A worker or import bypasses main endpoint | Invariant remains constrained or that write path is blocked |

Testing scenarios involving locks/isolation requires a database and driver with matching semantics; a mock repository cannot prove that. Gateway tests should inspect actual received payloads, execution IDs, logical effect counts, and post-reconciliation state rather than just counting function calls.

Tests with latches/barriers need deadlines and release logic on failure branches. Random load tests can supplement, yet one clean run without errors does not prove every gap is closed.

## 12. Audits and reports must reflect the exact commitment point

### 12.1. Retain evidence about data and decisions

Events can be distinguished as:

| Illustrative event | What it asserts |
|---|---|
| `REFUND_APPROVED` | Approval for specific content/revision committed |
| `REFUND_EXECUTION_QUEUED` | Snapshot and execution command durably persisted |
| `REFUND_QUEUE_DENIED` | A request failed to pass the queue gate |
| `REFUND_DISPATCH_COMMITTED` | Dispatcher committed authority to send execution per contract |
| `REFUND_CANCELLED_BEFORE_DISPATCH` | Cancellation won before defined dispatch boundary |
| `REFUND_OUTCOME_UNRESOLVED` | Effect outcome not yet conclusively determined |
| `REFUND_SUCCEEDED` | Completion confirmed per service and business criteria |

Useful identifiers include tenant, refund ID, content revision, approval reference, execution ID, policy version, generation/row version, correlation ID, and decision timestamp. Record executing actor and initiator appropriately to distinguish intent creators from privileged workers.

Do not copy personal data, tokens, or full gateway payloads into logs. If content reconciliation is needed, use snapshots or permission-controlled evidence references alongside version identification. Audits must also enforce read permissions by tenant and function; knowing an execution ID does not grant permission to view details.

### 12.2. Do not use an earlier event as proof of a later step

`QUEUED` does not prove sent, `DISPATCH_COMMITTED` does not prove the gateway received it, and a timeout does not prove the gateway rejected it. UI copy should state honestly: "request recorded", "processing", or "verifying outcome" when that is the level of evidence available.

Similarly, one revision being approved does not mean every subsequent revision is approved. Audits should link the exact approval to snapshot and effect, rather than seeing any approved event with a refund ID and assuming the chain is valid.

Signals to reconcile include executions without matching approvals, snapshots differing from approved revisions, multiple executions for the same deduplication domain, effects arriving after a definitively reported cancellation, and rising unresolved commands. These may reflect logic bugs, logging bugs, or ingestion lag; inspect durable sources before concluding.

## 13. Questions to answer before considering the gap closed

A design can be explained clearly when it answers:

1. What precisely does the check confirm: permissions, content, state, object identity, expiration, or resources?
2. Where does use occur: database update, durable command commitment, or external system effect?
3. Which facts can change between the two points, and via which writers?
4. Which mechanism holds conditions or detects changes right inside the authoritative operation?
5. Does approval cover the exact revision and every input actually affecting the outcome?
6. After creating the snapshot, is any mutable name, alias, or record still looked up later?
7. Up to which boundary do cancellation, expiration, and permission revocation take effect; once crossed, what can the system promise?
8. Which identifier do retries preserve and which source reconciles unknown outcomes?
9. Have tests deliberately driven failing interleavings and verified real effects, or only run the happy path?

A check use gap is closed when the authorization decision and effect are connected by a concrete enforcement commitment: atomic operations, locking protocols, version checks, immutable snapshots, or properly scoped committed authority. Checking multiple times only helps when the necessary check genuinely binds what will actually be used.

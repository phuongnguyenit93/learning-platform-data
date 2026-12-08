# Check time definition — determining the check point in TOCTOU

A check step returning “allowed” only proves that the condition was met on the data that step used. It does not prove the condition still holds when the application modifies data or produces external effects. To protect business rules against TOCTOU, we must first specify clearly: what is checked, based on which version, at which point in time, and for which action the result is used.

In the **TOCTOU Defense** chapter, this lesson focuses on the concept of **check time**. The goal is not merely attaching a timestamp to a function call, but defining the basis and validity scope of a decision before a business action is executed.

After this lesson, you will be able to:

- Distinguish the time of reading data, evaluating conditions, deciding to write, committing, and producing effects.
- Recognize when a check result is stale even though a request just arrived or a check function just finished running.
- Write time contracts for permissions by object, state, expiration, and content approval.
- Identify what must be protected between checking and using the result.
- Design order-controlled tests to prove that the contract is upheld.

## 1. From a correct check to a wrong action

Suppose Mai is allowed to approve purchase requests for department A. The system requires this permission to still be valid when the request is accepted for approval.

```text
09:00  Mai opens request PR-101 and sees the Approve button.
09:02  An administrator revokes Mai's approval permission.
09:03  A job executes the approval using the result checked at 09:00.
```

The check at 09:00 may have been completely accurate. The mistake is using that result as authority to act at 09:03 without a retention contract or an appropriate protection mechanism.

The race window does not need to be minutes long:

```text
T1: Request A reads permissions and concludes Mai is allowed.
T2: Request B revokes the permission, then commits.
T3: Request A writes the APPROVED state, then commits.
```

If the product requires current permission at the write decision, checking only at T1 and then writing unconditionally at T3 lacks protection. A gap of just a few milliseconds can still be exploited via concurrent requests.

TOCTOU stands for **time of check to time of use**: the gap between the moment a condition is checked and the moment the result of that check is used. In business logic security, the condition may be a permission, approval state, price, limit balance, right to use a voucher, or an unconsumed code.

## 2. Check time is not synonymous with request arrival time

A request has many different milestones. Collapsing them into a single `requestTime` timestamp strips away security meaning.

| Milestone | Question it answers |
|---|---|
| `t_received` | When did the system receive the request? |
| `t_read` | When did the execution path read each input fact? |
| `snapshot_revision` or data milestone | Which state does the read data represent? |
| `t_evaluated` | When did the check function compute the result? |
| `t_decision` | At what point does the system acquire the right to execute or accept the state transition? |
| `t_commit` | When are the changes committed? |
| `t_effect` | When does an observable effect, such as granting an external benefit, occur? |

These milestones can be milliseconds apart or hours apart. A queued processing step often has a very early `t_received` but very late `t_evaluated` and `t_effect`.

### Distinguishing evaluation time from data freshness

Suppose at 09:03, the function `canApprove()` runs and reads a permission cache created at 09:00. The evaluation timestamp is 09:03, but the permission basis is still the old data snapshot.

```text
A function having just run does not mean the data just became current.
```

Similarly, a transaction can read a consistent snapshot, yet that snapshot does not contain changes that occurred outside its visibility scope. Read consistency and freshness relative to business requirements are two properties that must be examined separately.

Therefore, a useful check time description needs to state both **evaluation time** and **basis version**. Simply recording `checkedAt = now()` is not enough.

## 3. Modeling a check decision

A condition can be described as follows:

```text
P(subject, action, object, context, business_time)
```

Where:

- `subject`: the authenticated identity, tenant, and relevant delegation relationships.
- `action`: the specific action such as modifying an amount, approving, or redeeming a voucher.
- `object`: the target object and content version affected by the action.
- `context`: permissions, policies, related states, and other business facts.
- `business_time`: the point in time used to apply time-based conditions, if the action has a validity period.

A check result can express:

```text
P(data observed at check) = true
```

That result does not automatically imply:

```text
P(data at use) = true
```

To infer the second, there must be a basis showing that critical conditions have not changed in a way that invalidates the decision, or that the action is authorized to use an accepted snapshot under an explicit contract.

### What should check evidence be bound to?

The following Java example only illustrates decision-describing data, not a complete synchronization mechanism:

```java
record CheckEvidence(
    UUID subjectId,
    UUID tenantId,
    String action,
    UUID objectId,
    long objectVersion,
    String contentRevision,
    long authorizationRevision,
    long policyRevision,
    Instant evaluatedAt,
    boolean allowed
) {}
```

In a real system, evidence may also bind related objects, purpose, command key, or validity window. The values must originate from an authoritative source.

Recording revisions does not prevent TOCTOU by itself. Without comparing or protecting them at the decision point, a `CheckEvidence` remains merely a description of the past. Digitally signing evidence can protect integrity, but it does not prove that permission has not been revoked or that the object has not changed.

## 4. A check is often a window reading multiple facts

In real business workflows, `canApprove()` may sequentially read:

1. The user's membership in the tenant.
2. The department scope authorized for approval.
3. The request's amount and status.
4. The limit by approval level.
5. The revision of attached supporting documents.

These reads do not necessarily represent the same consistent state. Placing a timestamp after the last step does not make all earlier data belong to the same point in time.

For example:

```text
T1: Reads the request amount as 80 million.
T2: Another transaction changes the content to 150 million and increments the revision.
T3: Reads the policy allowing Mai to approve up to 100 million.
T4: Concludes allowed based on the 80 million amount.
T5: Approves the current content worth 150 million.
```

The condition was computed accurately on 80 million, but applied to an object with different content. This is a mismatch of basis between check and use.

### Listing decision dependencies

A dependency table helps determine what needs protection:

| Basis | Who can change it? | What invalidates the old result? |
|---|---|---|
| Department permission | Administrator or permission management flow | Revoking permission or changing scope |
| Request status | User, another approver, worker | Canceling, editing, approving, or reopening |
| Amount and line items | Content editing flow | Exceeding limit or changing the approved content |
| Approval policy | Policy configuration flow | Changing limits or applicable rules |
| Supporting documents | File and relationship management flow | Changing revision, being blocked, or no longer usable |

Protection methods may differ per dependency: locks, versions, immutable revisions, bound snapshots, or other coordination mechanisms. There is no need to hold locks on immutable data; nor can independently changing permissions be protected solely by the request's version.

## 5. Determining the check point from the business contract

There is no single answer like “always check at request arrival” or “always check at the end”. You must determine what must be true at which milestone.

| Condition | Validity milestone typically needing review | What early-only checks may miss |
|---|---|---|
| Action permission on object | Action acceptance point per revocation contract | Permission revoked while request is waiting |
| User-confirmed content | When binding decision to the exact revision | Content changed after opening the screen |
| Source state | When executing the state transition | Object already canceled or processed by someone else |
| Inventory quantity or quota | When allocating resources for the command | Resources consumed by another transaction |
| Voucher expiration | Decision milestone defined by policy | Voucher expired in queue or while waiting for a lock |
| File download permission | When issuing download grant or on each access, depending on model | Issued URL still used after permission changes |

### Three types of contracts to distinguish

**Evaluation on current state at decision time.** For example, the user must still hold approval permission when the operation is accepted. Permission read from an old screen is insufficient.

**Use of an intentionally bound snapshot.** For example, a price quote has its own version and expiration that the system accepts within its validity window. A new catalog price does not necessarily replace the price in an issued quote. Retention must be an explicit policy, not an accidental side effect of caching.

**Scoped and time-bounded grant or reservation.** For example, a portion of a resource is set aside for a command prior to further processing. There must be a reservation identity, usage conditions, completion, and release. A `checked=true` flag does not create a reservation.

These contracts can be combined. A command may use a price from an immutable quote, while still checking current permission and current inventory at the resource allocation point.

## 6. The decision point must be ordered against concurrent changes

“Checking right before writing” still leaves a race window if another transaction can alter the basis after the check and before the write.

```text
A: reads current permission, sees allowed
B: revokes permission and commits
A: UPDATEs request by ID, with no related protection
```

Two statements in A sitting next to each other do not prove B cannot interleave. A **decision point** must be established where contending operations are placed in a clear order.

### Example of a permission revocation contract

Suppose the approval transaction and the permission revocation transaction both participate in a locking protocol protecting the permission basis. Two valid schedules could be:

```text
Schedule 1:
  Revocation acquires the lock, updates, and commits first.
  Approval reads the permission afterward, sees it is gone, and is rejected.

Schedule 2:
  Approval acquires the permission-protecting lock first and holds it until commit.
  Revocation must wait; after approval, it updates and commits.
  Subsequent approval commands are rejected.
```

Under this contract, submitting a revocation request does not mean every in-flight transaction must be aborted immediately. What is guaranteed is the effective ordering among transactions participating in the protocol.

If the product requires canceling or blocking jobs already accepted that have not yet produced effects, an additional mechanism is needed at that stage. Do not claim that guarantee solely from locks used in the initial update step.

### Mechanisms that can establish a basis

- **Conditional update:** attach the checked version and state into the write statement itself.
- **In-transaction locking:** hold mutable data under a protocol until the decision completes.
- **Immutable revision:** bind the decision to the exact content that cannot be overwritten underneath.
- **Aggregate coordination point:** protect conditions spanning multiple rows, such as a shared quota.
- **Reservation or capability:** issue a clearly scoped right instead of assuming a check result lives indefinitely.

Each mechanism protects only what it actually covers. `object.version` does not detect ACL changes in another table. Locking a membership row does not protect a shared role that can change independently. Merely storing `policyRevision` does not preserve that policy.

## 7. Time conditions: choosing the clock and sampling point

A check time may need a physical time value to apply conditions such as:

```text
valid_from <= decision_time < expires_at
```

That is a business condition, distinct from merely recording a timestamp for logging.

### Do not use client-supplied time as the basis for granting rights

`submittedAt` from a browser may be useful for display or reconciliation, but it is insufficient to prove a voucher was accepted before expiration. The server needs an authoritative time source and a clear acceptance milestone.

If policy preserves rights for requests received before the deadline, that intake operation must actually create an authoritative binding, such as a reservation or controlled acceptance record. Do not merely stamp a timestamp when the request hits the gateway and allow all subsequent business conditions to proceed.

### Waiting for locks can make an earlier timestamp stale

```text
10:00:00  Request reads a timestamp and begins waiting for a lock.
10:00:05  Voucher expires.
10:00:10  Request acquires the lock and continues using the 10:00:00 timestamp.
```

If policy requires validity at the decision point after waiting, the old timestamp does not satisfy the contract. Obtain or evaluate time at the appropriate milestone, while understanding the time semantics of the database or time service in use. Do not assume a function named `now` always reflects the latest instant of each statement.

### Distinguishing validity at decision time vs. at commit time

One policy may allow accepting a voucher when a valid decision is made, even if the transaction commits shortly after expiration. Another policy may require an effect to complete before expiration.

The two requirements are not equivalent. An expiration check before an UPDATE does not prove an external service will execute before the deadline. If the business requires a guarantee at the final effect, appropriate bindings or checks must be designed where the effect is produced.

Clock synchronization helps control time skew, but it does not prevent another transaction from interleaving. Matching timestamps across two logs also do not prove two actions were simultaneous or occurred in a particular order. Use versions, locking protocols, and ordering relationships when data coordination must be proven.

## 8. Java example: explicitly naming the check point and basis of approval

The following snippet illustrates architecture. The abstractions belong to the application; they do not describe a specific framework's API and are not a standalone program.

The example model requires the approver to still hold permission under the current effective protocol, the request to be `SUBMITTED`, and the content to match the revision the approver reviewed.

```java
ApprovalResult approve(AuthenticatedContext requestContext,
                       ApproveCommand command) {
    return tx.required(() -> {
        AuthContext auth = authority.lockAndLoadCurrent(requestContext);
        PurchaseRequest request = requests.lockInTenant(
            auth.tenantId(), command.requestId())
            .orElseThrow(ResourceUnavailableException::new);

        PolicySnapshot rules = policies.loadUnderDecisionProtocol(auth, request);
        Instant evaluatedAt = decisionClock.nowAfterRequiredWaits();

        policy.requireApprovalPermission(auth, request, rules, evaluatedAt);
        workflow.requireState(request, SUBMITTED);
        revisions.requireReviewedContent(
            request.contentRevision(), command.reviewedContentRevision());
        invariants.requireApprovalRules(auth, request, rules);

        int changed = requests.markApprovedIfUnchanged(
            auth.tenantId(), request.id(), request.metadataVersion(),
            request.contentRevision(), SUBMITTED);
        if (changed != 1) {
            throw new ApprovalConflictException();
        }

        ApprovalRecord record = approvals.insert(
            auth.actorId(), auth.tenantId(), request.id(),
            request.contentRevision(), rules.revision(), evaluatedAt);
        audit.recordApproval(record);
        outbox.appendApprovalCommitted(record.id());
        return ApprovalResult.accepted(record.id());
    });
}
```

### Reading the code's meaning accurately

- `evaluatedAt` describes the evaluation milestone after required waits. It is not automatically the commit time or the time an external party receives notification.
- `lockAndLoadCurrent` must have a real protocol with flows that modify permissions. If permissions also come from an independently changing source, the abstraction must handle that source or limit the claimed guarantee.
- `loadUnderDecisionProtocol` does not just load an arbitrary policy from cache. The policy must be protected or retained according to contract so it is not misused between check and write.
- `lockInTenant` reads the right tenant from an authoritative source. Related content changes must also increment the revision or participate in an aggregate protection protocol.
- `reviewedContentRevision` comes from content the user was allowed to view and confirm. The server does not silently replace it with a new revision to make the command succeed.
- `markApprovedIfUnchanged` checks tenant, object, version, revision, and source state in the write statement. A row count other than 1 must not be treated as success.
- Request state, approval record, success audit, and outbox are in the same transaction; if rolled back, no approval is accepted.
- Other write paths must use a compatible protocol. Naming a function with `lock`, `current`, or `protocol` creates no guarantee if the implementation ignores relevant dependencies.

In this model, the write point is a protected transition within the transaction that ultimately commits. The evaluation step is the basis for that transition. If the transaction rolls back, there is no successful approval decision merely because the check function returned true.

A complete endpoint must also handle duplicate requests according to business semantics. Returning the result of an already committed approval is reading an old result, not a new approval; that read path still requires current view permission.

## 9. When is a recheck needed at a new stage?

There is no need to repeat the same check on every line of code. Re-evaluation is needed when crossing a boundary that alters the basis, the meaning of permission, or the scope of guarantee.

### From screen to write command

Showing the Approve button helps user experience, but it is not the final decision. The write command must verify identity, object, revision, and state under its own contract.

### From request intake to worker

A job may run after the user loses permission, the object is canceled, or the policy changes. The worker must use the server-bound actor and tenant, then evaluate current required conditions at execution time. A service account's privileges do not replace the requester's business permission.

If the job intentionally uses an accepted policy snapshot, store the exact snapshot and validity rules. Do not assume all data at enqueue time is automatically preserved.

### From DB commit to external effect

Outbox protects recording the intent to emit work within the same transaction. It does not guarantee that permissions, expiration, or external state remain suitable when the work is received.

You must determine whether the effect executes an already accepted and retained decision, or is a new action requiring re-evaluation. If cancellation is possible during the wait window, order must be coordinated between the cancellation command and the execution site, rather than checking a flag and sending an irreversible command.

### From issuing a URL to using the URL

An application may check permission when issuing a file download URL. Subsequent downloads may use the issued right without going through the application again. In that case, check time is at URL issuance, and use time is at download.

If the product requires current permission on every access, it must use a control path or revocation mechanism that actually supports that requirement. A short URL lifetime only narrows the window; it does not create immediate revocation.

## 10. Misleading ways to describe check time

| Description or practice | What is missing |
|---|---|
| “Already checked in the controller” | Are permission and state still suitable when the service writes? |
| “Checked right before save” | Can another transaction change the basis between the two steps? |
| “Function just ran so data is fresh” | Which cache, replica, or snapshot did the function read? |
| “There is a transaction so no TOCTOU” | Do the isolation level and protocol protect the necessary dependencies? |
| “Object has a version” | Are permissions, policy, and related rows also covered? |
| “Evidence is signed and unexpired” | Signature proves integrity; was permission revoked or content changed? |
| “Request arrived before the deadline” | Did the intake point actually reserve the benefit or accept the business action? |
| “Rechecked on retry” | Were dependencies fully re-read and recomputed, or was the version just swapped to write old payload? |

### Unprotected rechecks can still be raced

Two consecutive reads only create two observations. If the condition can still change after the second read, the vulnerability remains. A recheck must be paired with a conditional decision point or an appropriate validity-holding mechanism.

### Cache TTL is not a permission validity window

TTL is a data refresh policy. A permission can be revoked immediately after the cache is populated. If the business accepts revocation delay, that must be an explicit contract; otherwise, a short TTL still fails to meet the requirement.

### Individually valid versions may still be insufficient

Checking the version of individual rows does not protect aggregate invariants across rows. Two transactions modifying two different rows may have no version conflict yet collectively exceed a limit. When defining check time for an aggregate condition, identify both the dataset and the shared coordination point.

## 11. Testing by effective ordering instead of timestamps alone

A meaningful TOCTOU test must introduce a change between check and use. Use independent transactions or connections and controlled synchronization points; do not merely fire many requests hoping to hit a race window.

### Revocation-wins-first scenario

```text
1. Have transaction B revoke permission and commit under the proper protocol.
2. Start A's approval decision point.
3. Verify A reads the new basis and is rejected.
4. Verify no APPROVED state, approval record, or new effect exists.
```

### Approval-acquires-protection-first scenario

```text
1. A acquires locks protecting permission and required dependencies.
2. B begins revocation under the same protocol and must wait at the conflict point.
3. A completes checks and commits the approval.
4. B resumes revocation and commits.
5. Subsequent new approval commands are rejected.
```

This expectation matches the contract in the earlier section. If the product chooses a different revocation contract, the test must express that exact contract rather than assuming every revocation request aborts already-started transactions.

### Scenario test matrix

| Change or boundary | Evidence to verify |
|---|---|
| Permission revoked after opening screen | Old button does not grant authority to a new command |
| Content changed after user viewed | New revision is not approved using decision for old revision |
| Status changed after first read | Conditional transition or lock prevents using old state |
| Permission cache still holds stale data | Decision path satisfies the chosen freshness contract |
| Policy changed while request is processing | Uses protected or retained policy properly, without mixing bases |
| Deadline passes while waiting for lock | Does not use pre-wait timestamp if policy requires post-wait time |
| Job runs late relative to enqueue | Evaluates current conditions or accepted snapshot properly |
| Transaction passes check then rolls back | No corresponding business decision or successful effect |
| Outbox processed after cancellation command | Outcome obeys ordering contract with effect execution site |
| Issued URL used after permission change | Behavior matches actual revocation guarantees, not just DB state |
| Retry after conflict | Does not silently swap reviewed revision or drop conditions to force write |

In deadline tests, use a controllable time source in the test environment to set exact milestones. There is no need to wait real minutes, nor use random `sleep` as proof of ordering.

Audit logs should record subject, tenant, action, object, relevant revisions, outcome, `evaluatedAt`, and an appropriate transaction or command identifier. If uncommitted, do not label an evaluation timestamp as “executed”. Logs help explain decisions; they do not replace mechanisms that keep decisions valid.

## 12. Check time definition checklist

For each sensitive command, complete the following questions:

- Which predicate am I checking for which subject, action, and object?
- Where is each basis read from, which revision does it belong to, and is it consistent with other bases?
- Must the result be true at intake, write decision, commit, or external effect?
- Must the object be the content the user viewed, or the latest state that the command allows re-evaluating?
- Which changes can invalidate the check result?
- Which mechanism prevents, detects, or coordinates those changes up to the point of use?
- If using a snapshot or time-bounded grant, what are the retention scope and revocation conditions?
- Which source provides business time, and is it before or after significant waits?
- Do retries, workers, and late events remain within the same validity scope?
- Are there tests proving both competing outcomes (winning before and winning after)?

A well-defined check time must connect the evaluation to the right basis and the right accepted action. Only when that connection is clear does the application have a sound basis for choosing locks, versions, transactions, or reservations to protect business rules between check and use.

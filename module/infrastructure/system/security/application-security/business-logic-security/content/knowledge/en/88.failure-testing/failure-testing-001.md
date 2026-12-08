# Database failure scenario — Testing database failures in business logic

## 1. Objectives and scope

A database does more than store data for display. It can be the place that decides who is allowed to operate on which object, whether a record has been approved, how much limit remains, and whether a transaction has already been executed. When the database fails, a flawed fallback path can turn an operational incident into a business logic vulnerability.

For example, the system cannot read an approval yet still allows placing an order, cannot look up an idempotency key and therefore creates a new transaction, or reports a payment failure even though the effect has already been recorded. These scenarios must be tested through business state, not merely by whether the application catches an exception.

A **Database failure scenario** is a scenario that actively injects a failure at a boundary related to the database, then verifies that the system still upholds its rules, communicates the outcome at the proper level of certainty, and has an appropriate recovery path.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on business invariants, state machines, object-level authorization, transactions, idempotency, and business logic abuse testing under failure conditions. The fault-injection actions described in this lesson are intended only for a controlled testing environment.

After this lesson, you will be able to:

- Distinguish between not yet executed, confirmed rollback, successful commit, and uncertain outcome.
- Design failure scenarios before, during, and after a transaction.
- Prevent failures in reading permissions, state, or limits from becoming a default allow path.
- Verify that retries do not create duplicate effects or bypass approval.
- Observe committed data, the outbox, and external effects to reach accurate conclusions.

## 2. Classifying outcomes before designing recovery

Not every database error means "nothing changed." Actual state must be distinguished from what the application or client currently knows.

| Scenario | Certainty level | Business handling direction |
| --- | --- | --- |
| Unable to acquire a connection before sending commands | Can determine that this unit of work was not sent | Do not skip checks; return an appropriate error and retry according to the contract |
| Transaction rolled back and rollback outcome confirmed | Evidence exists that changes within the transaction were not committed | May evaluate a safe re-execution if there are no uncertain external effects |
| Database confirms successful commit | Known that changes were accepted under the system's durability guarantees | Do not re-execute as a new operation |
| Connection lost during commit or commit acknowledgment lost | Uncertain whether the transaction committed or not | Keep an uncertain state; look up or retry with the same identity using a safe mechanism |
| Database committed but HTTP response lost | Server may have completed, client does not know | Recover the prior operation's result; do not create a new effect |

A query timeout or cancellation request does not always prove that the entire transaction rolled back. You must rely on the behavior of the database, the driver, and the confirmed transaction state in the specific implementation.

Similarly, an error code returned to the client is not sufficient proof. An error response may appear after commit; a success response constructed before commit may never become a durable result.

## 3. Business example and invariants to preserve

Suppose a system places an order from an approved purchase request. In this database-only example, creating the order, reserving budget, reserving inventory, storing the operation result, and writing to the outbox are executed within the same transaction.

Initial fixture:

- Request `PR-1`, revision 7, validly approved for the exact current content.
- Caller has permission to place an order on the request within organization A.
- Quantity to order is 2; server-verified total amount is `300000 VND`.
- Available budget is `1000000 VND`, with no reservation for this operation yet.
- Available stock is 10 units, with no reservation for this operation yet.
- No corresponding order exists yet; the illustrative policy allows only one order from `PR-1`.

Invariants:

1. Only content that satisfies approval conditions and object-level permissions may be ordered.
2. Budget and inventory must not be over-allocated.
3. A request must not produce two orders due to retries or concurrency.
4. Changes within the transaction are consistent: no recorded order missing a required reservation, and no orphaned reservation from an incomplete rollback.
5. The stored operation result must correspond to the actual business effect.
6. The order-placed event must not be published as completed if the related transaction has not committed.

Expected state upon single completion:

| Data | Initial | After success |
| --- | --- | --- |
| Number of orders from PR-1 | 0 | 1 |
| Available budget | 1000000 VND | 700000 VND |
| Budget reserved for operation | 0 | 300000 VND |
| Available stock | 10 | 8 |
| Stock reserved for operation | 0 | 2 |
| Operation success result | None yet | Linked to the exact order |
| Order-placed logical event in outbox | 0 | 1 |

If a failure occurs before commit and the entire transaction has rolled back, the business changes from this execution attempt must return to the initial state. Error logs or retry traces may legitimately exist by design; not every piece of operational data is required to be immutable.

## 4. Matrix of failure points to test

Instead of merely shutting down the database and calling an API, choose points that are meaningful to business decisions and effects.

| Fault injection point | Logic risk | Evidence to verify |
| --- | --- | --- |
| Acquiring connection or starting transaction | Application enters a fallback path that skips checks | No effect created, no default permission granted |
| Reading permissions or object scope | Read failure interpreted as allowed | No unauthorized reads or writes |
| Reading state, revision, or price | Using client-supplied values or uncontrolled stale data | Approval and price verification are not bypassed |
| After reserving budget, before writing order | Reservation left behind if handling is not atomic | No orphaned reservation after rollback |
| After writing order, before reserving stock or writing outbox | Incomplete order, missing event, or erroneous emission | Records within the same transaction are consistent |
| During commit | Uncertain outcome leading to re-execution | Lookup or retry creates no additional effect |
| After commit, before returning result | Client thinks it was not done and resends | Recognizes prior operation, returns result per permissions |
| When worker reads or marks outbox | Missed delivery or duplicate message delivery | No lost logical events, consumer does not erroneously double-apply |
| Reading data after server failover | Stale or missing data causes wrong conclusions | Observe against authoritative source and committed failover guarantees |

Each failure point requires its own expectation. Do not use a single "return an error and make no changes" expectation for both pre-commit errors and post-commit lost responses.

## 5. Pre-commit rollback scenario

### 5.1. Injecting a failure after partial writes

Using the fixture above, let the transaction reserve `300000 VND`, then inject a controlled failure before completion and commit. The test structure can be described in pseudocode:

```text
given:
  PR-1 is eligible for ordering
  budget 1000000 VND, available stock 10
  K is the stable identifier of the ordering operation

when:
  begin transaction
  reserve budget for K
  inject failure at the pre-commit test point
  wait for confirmed rollback result

then:
  no order from this execution attempt
  available budget remains 1000000 VND
  no budget or stock reservation remaining from this attempt
  no committed success result or order-placed event for K
  no hidden side effects outside the transaction
```

Read back using an appropriate observation context after the transaction ends. If a test only inspects objects residing in memory, it may see modified values even though the database rolled back, or fail to see data that actually committed.

### 5.2. Verifying the recovery path

After removing the fault-injection point, re-execute according to the contract with the same operation identity and unchanged content. With the fixture still valid, the system must be able to complete exactly once.

This control case detects flawed deduplication: writing a "processed" flag outside the transaction before doing business work, and then always ignoring retries after an error. That approach avoids duplicates by losing valid operations.

Do not assume every design must delete the intake record after an error. A system may store an in-progress or needs-recovery state outside the business transaction; in that case, the test must verify the specified lifecycle and continuation path, rather than forcing the single-transaction example's snapshot onto every architecture.

## 6. Commit response loss scenario: uncertain outcome

This is a boundary prone to creating duplicate transactions. The database may have committed while the application receives a connection error or fails to receive the acknowledgment.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Application
    participant D as Database
    U->>A: Place order PR-1 with K
    A->>D: Write order, reserve budget, reserve stock, store result
    A->>D: COMMIT
    Note over D: Transaction committed
    D--xA: Commit acknowledgment does not reach application
    A-->>U: Outcome uncertain
    U->>A: Query or resend same K
    A->>D: Check operation and result per permissions
    D-->>A: K completed, order O-1
    A-->>U: Result of O-1, no new order created
```

To properly test this situation, you must establish evidence that the commit occurred and then lose the corresponding acknowledgment or response. Throwing an exception before calling commit only tests rollback; it does not represent a successful commit with a lost acknowledgment.

Key expectations:

- The application does not definitively claim "no changes were made" without evidence.
- No new operation identity is generated merely because the old connection failed.
- Once an authoritative data source confirms the outcome, every authorized replay points to the same effect.
- The outcome is disclosed only to principals authorized to view it.

Not seeing a record in a single read does not always prove the prior transaction failed to commit. The transaction may not have finished yet, or the read source may be lagging behind the write source. The operation registration mechanism, business constraints, and reconciliation process must handle that uncertainty window.

## 7. Database errors must not become default permissions

### 7.1. Unable to read is different from having no constraint

A dangerous line of reasoning:

```text
Unable to read the assigned approver
  -> treat as no approver required
  -> allow placing the order
```

An infrastructure failure is not evidence that the caller is authorized or that the record was approved. For actions requiring a trustworthy security decision, the system must keep execution within what can be verified under policy.

If the design uses a pre-stored permission or policy snapshot during disconnects, it must specify upfront the action types, scope, expiration, and risk limits. Tests must verify that exact policy—neither arbitrarily banning all cached data nor treating any arbitrary cache as a valid source for granting permissions.

### 7.2. Variants to test

- Database fails when reading permissions on the specific object, while the caller holds a general role.
- Unable to read the approved revision, yet the client sends `approved=true` or an old approval ID.
- Failure reading the quote; client resends a lower price in the payload.
- Unable to read the quota/limit; fallback path picks a very large default.
- Idempotency key lookup fails; application treats the key as never having existed.
- Failure reading organization scope; fallback query drops the tenant condition.

The expectation is no unauthorized effect and no violated invariant. Public messages may state that the operation cannot be completed temporarily; there is no need to leak permission details, SQL, or out-of-scope object data.

### 7.3. Do not turn infrastructure errors into false conclusions about the user

Being unable to read a policy also does not prove the user is actually forbidden. Distinguish a business denial decision from temporarily being unable to evaluate. This distinction helps UX, retries, and operations behave properly without allowing unverified actions.

## 8. Retry, idempotency, and re-checking conditions

### 8.1. Retry only at an appropriate level of certainty

A deadlock or serialization conflict can be handled by re-running the transaction if the implementation has confirmed the prior attempt rolled back and there are no external effects to resolve. A connection error during commit requires different handling because the outcome may be uncertain.

The retry policy needs limits on attempt count, backoff intervals, and total deadline. When many requests encounter database errors simultaneously, uncontrolled retries can trigger a new wave of load that makes recovery harder.

### 8.2. Preserve identity and content binding

For the same operation, retries must use a stable identity per contract. If a key is already bound to ordering PR-1, it must not be reused to alter the amount, target object, or recipient.

During retries, permissions, prices, limits, and state may have changed. For a fresh execution that has not yet taken effect, the server must re-evaluate current conditions against policy while ensuring content is not silently altered outside confirmed intent.

For an already-completed operation, the replay path returns the prior result to authorized callers without recalculating prices and executing again. These two paths must be clearly distinguished in tests.

### 8.3. Do not blindly treat unique constraint violations as success

A key conflict may indicate the operation already exists, but it is not enough to conclude the content matches or the caller is authorized to view the result. You must verify identity, bound content, state, and permissions per contract.

Test both two concurrent requests with the same key and two different keys targeting PR-1. Idempotency protects the identified operation; business constraints on the record must also prevent creating an extra order by changing the key.

## 9. Effects outside the database: local rollback is not enough

Suppose the application calls a payment service, the service captures the funds, and then the database fails when saving the result. A database rollback does not automatically undo the external charge.

A scenario to test:

```text
external service creates effect for externalOperationId E
  -> internal result write fails
  -> worker or client retries
  -> system must recognize, look up, or reconcile E
```

If the external service supports deduplication by identifier, verify that the application continues using the exact identifier and respects that service's guarantee window. If lookup is supported, tests must simulate both an already-occurred outcome and an uncertain outcome.

If the design uses compensation, compensation is another business operation that can also fail or be re-sent. Test permissions, state, and idempotency of the compensation step, rather than assuming a single undo call always succeeds.

Do not claim absolute duplicate prevention solely from an internal database when an external boundary lacks a corresponding mechanism. Test conclusions must be bounded by the actual guarantees provided by the design and integration environment.

In the database-only ordering example at the beginning of this lesson, there was no external charge yet. When adding payment to the flow, expand invariants and oracles rather than continuing to apply "rollback means no effect anywhere" to the entire system.

## 10. Outbox and failures during event publishing

Writing events to be published into an outbox within the business transaction helps avoid the state where an order is committed but the data needed to publish the event was not saved. However, an outbox does not by itself make every message delivery happen exactly once.

Scenarios to test:

1. Order-creation transaction rolls back: no committed order-placed event from that transaction.
2. Order and outbox commit, worker has not run yet: after recovery, the event can still be processed.
3. Worker sends successfully, but database fails when marking as sent: re-delivery does not cause the consumer to erroneously double-apply business effects.
4. Two workers race to claim the same job: the assignment mechanism and consumer preserve invariants.
5. Database fails when the consumer saves both the effect and proof of processing: recovery neither drops the event nor applies it twice against the contract.

Distinguish the number of logical events, number of deliveries, and number of effects on the receiving side. There may be multiple deliveries of the same event, but the count of related orders or reservations must be correct.

Observe after a meaningful completion point: related operations and messages have finished in the test environment. A check for "no duplicate notifications" immediately after the API response is insufficient if the worker is still running.

## 11. Designing controlled fault-injection mechanisms

### 11.1. Fault points inside the application

Test-only control points can throw an error after a write step or pause a transaction at a checkpoint to create concurrency. This is useful for reproducing rollbacks and specific execution schedules.

It does not by itself represent real network errors or lost commit acknowledgments. Document what each control point simulates, while avoiding altering business decisions or bypassing protective mechanisms to force an outcome.

### 11.2. Failures in connections and data components

In an appropriate test environment, you can simulate connection refusals, latency, dropped connections, stale pooled connections, process termination, or server failover. Choose a mechanism corresponding to the boundary under verification, with a recovery path and a timeout.

You do not need to inject multiple faults simultaneously at the start. One deterministic fault point with a good oracle usually aids diagnosis better than making every component unavailable at once.

### 11.3. Guardrails for the test suite

- Fixtures and external side effects must be isolated per test run.
- Fault-injection points must operate only in an appropriate testing environment.
- Every wait point must have a deadline and a release path if the test fails.
- Client timeouts do not replace database statement timeouts or the ability to stop remote work.
- Do not clean up data while old requests, transactions, or workers can still write to it.

Canceling a task on the test runner does not prove the database rolled back. When a deadline expires, keep the result inconclusive until suitable evidence is obtained.

## 12. Oracle: verifying actual state and effects

| Observation layer | What to verify |
| --- | --- |
| Public response | Accurate certainty level; no SQL, token, or out-of-scope data leakage |
| Business object | State, revision, and order comply with rules |
| Budget and inventory | Available amounts, reservations, and history reconcile |
| Identified operation | Content unchanged; result points to the exact effect |
| Outbox and consumer | No lost required events or erroneous double-application |
| External service | Actual effect count is accurate within contract scope |
| Audit | Required trail exists; no secrets logged |

### 12.1. Use independent expectations

With the PR-1 fixture, compute expectations from the established `300000 VND` amount and quantity of 2. Do not call the same production budget-reservation code to compute the "expected budget." An identical bug on both sides can cause a test to pass falsely.

Verify both aggregates and identities. A correct balance does not rule out two reservations followed by an invalid compensating entry; a single operation-result row also does not prove only one effect occurred externally.

### 12.2. Read from an appropriate source

After a commit error or failover, do not treat a single read from a cache or lagging replica as definitive proof that a transaction does not exist. Understand the observation source, consistency level, and when the transaction finished.

A test running inside an outer wrapping transaction can mask real commits or hold a stale snapshot. For integration tests, commit the fixture first, let requests have real transaction boundaries, and read back in a new context when needed.

### 12.3. Verify forward progress

Avoiding duplicates is not enough. After the database recovers and preconditions remain valid, the operation must be able to complete or reach a clear terminal outcome per contract. An in-progress record stuck forever is a defect to catch, even if no quantity invariant was violated.

## 13. Combining failures with concurrency and failover

### 13.1. Old request uncertain, new request arrives

Hold the first transaction at the commit boundary or drop the acknowledgment, then send a replay request with the same identity to another instance. Verify the handling mechanism prevents both from creating an order or reserving budget twice.

Also test two different keys targeting the same PR-1 to verify that business constraints do not rely solely on the retry key.

### 13.2. Worker recovery and stale ownership

A database failure can cause a worker to lose its lease or fail to renew processing ownership. Another worker takes over, while the old worker may still wake up and continue.

Tests must verify that the stale owner creates no additional effects after processing ownership has transferred per contract. An expired lease does not prove the old process stopped running. Conditional updates, fencing tokens/versions, or controls at the effect-creation point must be verified at the appropriate boundary.

### 13.3. Durability guarantees during failover

If the system commits to preserving transactions confirmed as successful across a supported type of failover, tests must record those transactions before the fault and verify them after failover. Check both business data and related deduplication evidence.

If a configuration can lose a portion of acknowledged writes during a type of incident, state that limitation when evaluating idempotency. An external effect may still exist while the internal deduplication record was lost; do not infer safety simply because the new database does not see the operation.

Do not generalize conclusions beyond the tested incident type and configuration. A new connection working again does not prove that data, permissions, and operation results are consistent.

## 14. UX, error messages, and investigability

Messages must reflect what is known:

| Available evidence | Illustrative message |
| --- | --- |
| Operation not yet accepted | "Unable to submit request temporarily. Please try again later." |
| Confirmed no commit and no external effect | "Request was not completed. You may try again." |
| Outcome uncertain | "Outcome not yet determined. The system is checking the submitted operation." |
| Prior result recovered | "Request was completed previously. Here is the result of that operation." |

Use definitive statements only when the system actually has the corresponding evidence. Tracking IDs and lookup paths may be provided, but an ID does not replace permission checks. If the user has lost view permissions, the recovery path must still enforce data-disclosure policies.

Retain drafts or input data according to sensitivity and retention policies. Do not restore prices, roles, or approval status by trusting an old payload again.

Investigation data should include the operation ID, fault point, known transaction state, retry count, and related effect identifier. Do not include stack traces, SQL statements containing private data, connection details, or tokens in unprotected responses and reports.

Support staff must verify outcomes from appropriate sources, not click "re-run" merely because the client reported an error. If a corrective action exists, it must have separate authorization, clear scope, and an audit trail while preserving business invariants.

## 15. Organizing the test suite and conclusion criteria

Select the testing layer according to the evidence needed:

- Unit or domain tests for rules when required data is unavailable and how outcomes are classified.
- Integration tests with an appropriate database for rollback, commit, constraints, and concurrency.
- API tests for retries, lookup authorization, and public messages.
- External integration tests for effects that occurred while internal results failed to save.
- Selective recovery or failover scenarios for committed durability guarantees.

Mocking exceptions is useful for testing handler branches, but it does not prove a real database rolled back or that lost commit acknowledgments are handled properly. Certain boundaries require more directly controlled integration tests.

For each case, clearly report one of the following conclusions:

1. **Pass:** invariants preserved, outcome determined, and recovery matches the contract.
2. **Business or security defect:** unauthorized or invalid-state effect, duplicate creation, or inconsistent data.
3. **Inconclusive:** operation still stuck, observation source insufficient, or environment failed to trigger the intended fault point.

Do not mark an inconclusive case as passing simply because no bad effect was seen yet. When a real defect is found, keep a minimal reproduction with clear fault point and expectations; after fixing, re-run both the regression case and the valid control case.

Recovery testing also needs thresholds for time, retry count, and remaining uncertain operations per project requirements. Operational thresholds do not replace strict invariants on permissions and effect counts.

## 16. Checklist for database failure scenarios

- Identified whether the fault point lies before commit, during commit, or after commit.
- Distinguished not yet executed, confirmed rollback, success, and uncertain outcome.
- Included fixtures and a valid control case for the same action without fault injection.
- Defined invariants for permissions, revision, price, limits, and related effect counts.
- Verified that data-read errors do not open an out-of-policy default allow path.
- Read actually committed data using an appropriate source and context.
- Verified retries preserve identity and do not alter bound content.
- Tested replaying the same key and changing keys against the same business entitlement.
- Observed outbox, consumers, and external services when they participate in the effect.
- Verified that recovery can complete the work, not merely avoid duplicates.
- Defined timeouts, fault-point release paths, and handling for in-flight tasks.
- Preserved reproduction evidence without leaking sensitive data or credentials.

Database failure testing proves its value when it demonstrates that storage incidents do not turn into extra permissions, duplicate transactions, or invalid business states. Conclusions must rest on transaction certainty levels, committed data, and actual effects across the entire processing flow.

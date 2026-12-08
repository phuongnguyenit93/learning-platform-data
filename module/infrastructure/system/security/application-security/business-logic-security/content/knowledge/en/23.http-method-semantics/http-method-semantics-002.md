# Idempotent method assumptions

An API using PUT or DELETE can still refund twice, grant entitlements repeatedly, or lose another user's update if the application relies solely on the method name. Conversely, an operation using POST can be designed to receive retries safely when the server accurately identifies a single business intent.

This lesson belongs to the **HTTP Method Semantics** chapter in business logic security. The focus is distinguishing HTTP semantics from execution mechanisms, recognizing assumptions prone to abuse, and designing appropriate controls for state machines, transactions, object permissions, and idempotency.

The scenarios, data models, and pseudocode below are design analyses for an illustrative application; they are not automatic behaviors provided by a framework or network.

## 1. What does idempotent describe?

Idempotent describes that the requested effect remains the same upon repetition. PUT, DELETE, and safe methods belong to this group; responses may differ. [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

A mental model:

```text
apply(apply(S, R), R) ≈ apply(S, R)
```

Here, equivalence considers the state and meaningful effects for request R. The model does not say the handler only runs once or that every byte of the response must be identical.

It also does not prove the outcome when another independent command is interleaved between two invocations of R. Ordering and stale data are issues requiring separate protection.

### 1.1. A brief orientation table

| Method | Safe under standard semantics? | Idempotent under standard semantics? |
|---|---|---|
| GET, HEAD, OPTIONS | Yes | Yes |
| PUT, DELETE | No | Yes |
| POST | No | No general guarantee |

Table based on [RFC 9110, Method Properties](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2).

PATCH is neither inherently safe nor idempotent; a specific PATCH request can be designed to be idempotent. [RFC 5789, Section 2](https://www.rfc-editor.org/rfc/rfc5789.html#section-2).

### 1.2. Business effects and request traces

Each idempotent request can still have its own log or revision. [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

In application design, distinguish:

```text
received the request a 2nd time
    differs from
cancelled a 2nd time or accepted another refund
```

There can be two access logs for two transmissions. However, if the request only intends to cancel a reservation, the application needs controls so a retry does not become another independent refund.

A timestamp or counter also needs to be classified by meaning. If it is only for observability, handling differs from a field that extends entitlements, incurs fees, or resets an approval deadline.

## 2. Error-prone assumptions

| Assumption | Why it is insufficient | What must be designed in addition |
|---|---|---|
| Using PUT means the server automatically deduplicates | The method does not create a command recognition store or data constraints | Handlers and persistence must preserve the intended effect |
| Repeating DELETE never has new effects | Cancellation code might issue a refund or return inventory each time | Only produce effects from a single valid state transition |
| Idempotent means identical responses | State, permissions, and observability data may change | Clear response and replay contract |
| POST can never be retried safely | An API can define command identity and durable deduplication | Clients must know the exact contract |
| Having an Idempotency-Key is enough | The header does not automatically store results or handle contention | Key scope, fingerprint, transaction, and lifecycle |
| Same body means same intent | Target, tenant, precondition, or execution attempt may differ | Bind full business context |
| No response received means it didn't run | The server may have committed before the connection dropped | Reconcile or replay the right command |
| Idempotency prevents overwriting newer data | A retry may carry a stale representation | Appropriate versioning or conditional writes |
| Deduplication replaces authorization | A key is not a credential | Check permissions for new commands and permission to read results |
| Outbox guarantees external execution runs only once | Events can be redelivered | Execution identity and receiver-side deduplication |

Mechanisms must coordinate at the actual scope. An in-memory lock on a single instance does not protect other instances or state across restarts.

## 3. Safe, idempotent, and business permissions are different dimensions

Safe means the client does not request a state change. [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

In the illustrative API, the following URLs are problematic if they actually perform the actions suggested by their names:

```http
GET /purchase-requests/PR-410/approve
GET /reservations/RES-410/cancel
```

A crawler, link preview tool, or prefetch mechanism can access the path without the user's intent to approve or cancel.

Actions should be expressed with an appropriate contract and permissions enforced in the handler. Changing GET to POST or DELETE only fixes how it is expressed; it does not automatically provide authority, transactions, or duplicate-processing protection.

### 3.1. An operation can modify data while repetition does not amplify the effect

For example, a request to delete an active reservation binding can cause the resource to no longer exist at that URI. That is a requested change, not a read operation.

Repeating the request must not be used as an opportunity to create additional refunds for the same cancellation. However, the server may still record each call for observability per policy.

### 3.2. A wrong contract is not fixed by a method label

If a handler uses PUT yet actually adds an amount on every call, fix the design or choose a contract that accurately expresses intent.

Conversely, if the body contains an `APPROVED` state declared by the client, the repeatability of writing the same state does not prove the caller is allowed to approve.

An unauthorized action executed only once is still unauthorized. The goal is right permissions, right workflow, and right effect count—not just one of the three.

## 4. PUT, PATCH, and stale updates

### 4.1. Setting a value differs from incrementing

Consider two intents in a hypothetical API:

```text
Set line L's quantity to 3

Add 3 to line L's quantity
```

Repeating the first intent can maintain the value 3. Repeating the second intent can successively produce 3, 6, 9 without a command-recognition mechanism.

What must be verified is what the handler actually does. Do not infer from bodies having the same number or endpoint names that two intents share the same property.

For PATCH, the format and operations determine how changes apply; collision risks must be evaluated per the specific contract. [RFC 5789, Section 2](https://www.rfc-editor.org/rfc/rfc5789.html#section-2).

### 4.2. A stale retry can overwrite a newer update

Example:

```text
A sends content "address X", server saves it but response is lost.
B updates it to "address Y".
A retries the stale representation "address X".
```

That a set-value command is repeatable does not mean it knows Y should be preserved. This is a conflict and stale-data intent issue.

`If-Match` combined with an ETag helps limit overwriting a representation that has already changed. [RFC 9110, Section 13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).

Contract example:

```http
PUT /purchase-requests/PR-410/draft-content
If-Match: "draft-v17"
Content-Type: application/json

{
  "purpose": "Equipment for deployment team",
  "lines": [
    { "productId": "PRD-10", "quantity": 2 }
  ]
}
```

The ETag here is an illustrative value associated by the server with the appropriate representation. It is not a role, ownership, or proof of permission to edit.

### 4.3. A precondition is not an idempotency key

| Mechanism | Primary question |
|---|---|
| Version or representation condition | Does the current data still match the baseline the command relied on? |
| Command idempotency | Is this a retransmission of the same intent already processed? |
| Business constraint | Is this outcome allowed to occur another time? |

A retry may receive a precondition error after the first attempt changed the version, without creating additional effects. That does not by itself prove the endpoint lost repeatability of effect.

Do not automatically replace `If-Match` or `expectedVersion` with the latest value and resubmit a sensitive decision. If the content has changed, the user may need to review and reconfirm.

## 5. DELETE: right final state but effects may repeat

The illustrative API uses:

```http
DELETE /reservations/RES-410
```

to remove an active reservation. The system may still retain internal history records, cancellation status, and refund basis according to the data model.

A dangerous implementation:

```java
// Pseudocode: each call can create a new refund.
Reservation reservation = repository.find(id);
reservation.setState(CANCELLED);
refunds.createNewRefund(reservation.capturedAmount());
repository.save(reservation);
```

After two requests, the reservation remains CANCELLED, yet there are two refunds. Checking only the final state fails to detect all business effects.

### 5.1. Bind refunds to a single state transition

The design must identify the accepted transition:

```text
ACTIVE → CANCELLED
    → create cancellationId
    → if eligible, create refundExecutionId
    → record refund intent under that execution
```

A subsequent request arriving and seeing it is already cancelled must not create a new cancellation or refundExecution for the same cancellation.

Refunding may be asynchronous. A cancellation command being accepted does not prove the money has already been refunded; execution outcome must be tracked separately.

### 5.2. Responses may vary per the API contract

The API may choose to return success when there is no longer an active reservation, or return a not-found status on subsequent calls. This is a choice that needs to be clearly documented in the application contract.

What must be verified is that no new refund, inventory return, or entitlement grant occurs merely because the request was resent.

If the response says the same cancellation was accepted, it must reference the appropriate basis. Do not record the second caller as if they were the actor who performed the original transition.

### 5.3. Do not skip authorization on the already-cancelled branch

The branch handling a resource already in the target state can still leak data or outcomes.

Tenant and corresponding permissions must be checked before returning information such as `cancellationId`, amount, or refund status. Hard-to-guess keys or IDs do not replace credentials.

If the record no longer exists, do not run a global query and disclose which tenant it previously belonged to. Receipts or tombstones, if retained, also require separate read policies.

## 6. Retrying after timeout: do not infer outcome from a missing response

A request can fall into these situations:

| Situation | What may have happened |
|---|---|
| Blocked before processing | No business effect created |
| Transaction rolled back | Corresponding local changes were not committed |
| Committed, response lost | The command was accepted even though the client doesn't know |
| External effects queued | Durable intent exists; external result may not be finished |
| External system call timed out | Effect may have occurred, not yet confirmed |
| Failure at commit point | Application may not know whether transaction committed |

One cannot lump every row into "not executed, resend a new command."

Clients should not automatically retry non-idempotent methods without knowing whether the request can be repeated safely or has not yet been applied. [RFC 9110, Section 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).

### 6.1. Retrying the same intent differs from creating a new intent

If the API has a command-recognition contract, the client must retain the appropriate identifier for the retransmission.

Generating a new key after every timeout can cause the server to treat it as a new command, especially on payment or request-creation endpoints. Conversely, reusing an old key for a genuinely different transaction can return the wrong result or be rejected.

An intent identifier needs to be stable within its defined scope and time window. It is not necessarily the `requestId` of an access log.

### 6.2. Do not compare only the body

Two submissions with the same body can differ in:

- Target object in the path.
- Tenant or represented principal.
- Preconditions and revision.
- Business period such as billing cycle.
- Command type or operation source.

Two submissions differing by some bytes can also be the same intent—for example, key ordering or refreshed credentials—if the contract does not treat those differences as business content.

Fingerprints must be based on defined semantics, neither omitting critical fields nor merging payloads that merely look similar.

### 6.3. Current state does not always prove which command won

Seeing a reservation cancelled may suffice to conclude there is no active reservation under one contract. However, it does not prove that the request currently being reconciled was the agent of cancellation.

Similarly, seeing an order APPROVED does not prove the current caller approved it or that all preconditions of their submitted command were met.

When an accurate receipt is needed, use linked `commandId`, `cancellationId`, `decisionId`, or `executionId`. Do not infer from a generic status field to fabricate unsubstantiated audits or entitlements.

## 7. Three control layers at the application level

| Layer | Role | Limitations |
|---|---|---|
| State or resource with stable effect | E.g., only one active reservation binding to remove | Does not automatically handle all external effects or other intents |
| Command log and idempotency key | Recognize retries with matching scope and content | Requires transactions, contention handling, and lifecycle management |
| Durable business constraints | Prevent an outcome violating rules even if requests use different keys | Must choose the right business scope |

Not every endpoint needs the exact same schema. However, it must be explainable which layer prevents duplication at each boundary.

### 7.1. The idempotency key contract must be sufficiently explicit

Specify:

- Key scope: tenant, actor or appropriate principal, action type.
- Fingerprint: target, input, precondition, and meaningful attributes.
- Same key with different fingerprint.
- First attempt still in flight.
- Which results are stored and for how long.
- How permission to read stored results is protected.
- Behavior after the key retention period expires.
- How errors or ambiguous commits are reconciled.

The `Idempotency-Key` header name in examples simply represents that the API has a command-recognition mechanism. Sending the header does not automatically enable that feature if the server has not implemented the corresponding contract.

### 7.2. Uniqueness must not rely solely on the key

Suppose for the same cancellation, the caller sends two different keys. If business rules only allow one refund per cancellation, data constraints and execution must protect that.

A scope may rely on tenant, `cancellationId`, and effect type. Exact scope depends on whether the business permits single refunds, partial refunds, or other valid cases.

Do not place a uniqueness rule on `paymentId` if the business allows multiple valid partial refunds, and then write code to bypass the constraint. Model it properly with total-amount controls and meaningful executions.

### 7.3. Key expiration does not erase invariants

After key records are purged, an old request may no longer be recognized by the command log layer.

The cancelled reservation, cancellation record, and execution constraints must still prevent rule-violating new effects. Do not allow refunding again just because "the key is absent."

If IDs or URIs are reused for a new resource lifecycle, consider generation, version, or lifecycle identifiers. A very old DELETE should not be inadvertently interpreted as cancelling a new object the caller did not intend to touch.

### 7.4. Do not use in-memory locks as a system-wide guarantee

Two instances or two workers may process requests concurrently. Restarts also lose in-memory state.

When durable guarantees are needed, use state and conditional writes, unique constraints, or appropriate coordination protocols. Transactions must cover related local changes.

A mechanism that picks a winner yet lets two branches call external payments beforehand still fails to solve the problem.

## 8. Java example: cancelling a reservation without creating new refunds on retry

The pseudocode below illustrates a domain where each reservation lifecycle has at most one accepted cancellation. Historical records may be kept even after the active reservation resource is removed from its URI.

This is skeleton code in Java syntax, excluding implementations of HTTP conditions, repositories, or payment integration.

```java
CancellationResult cancel(
        CancelReservationCommand command,
        ActorContext actor) {

    return transactions.required(() -> {
        Reservation reservation = reservations
                .findForUpdate(actor.tenantId(), command.reservationId())
                .orElseThrow(ResourceNotFound::new);

        accessPolicy.requireMayAccessCancellationContext(
                actor, reservation);

        // Use the representation state of the HTTP target; do not assume
        // a remaining history record means the resource is still active.
        httpConditions.requireSatisfied(
                command.conditions(),
                targetViews.currentReservation(reservation));

        if (reservation.isCancelled()) {
            resultPolicy.requireMayReadCancellation(
                    actor, reservation);
            return CancellationResult.existing(reservation);
        }

        authorizer.requireMayCancel(actor, reservation);
        cancellationPolicy.requireCancellable(reservation);

        CancellationChange change = cancellations.plan(
                reservation, actor, clock.instant());

        int changed = reservations.cancelIfActiveAndVersionMatches(
                reservation, change.cancellationId());

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        cancellations.insert(change);

        if (change.refundRequired()) {
            refundExecutions.insertForCancellation(
                    change.refundExecution());

            outbox.appendRefundRequested(
                    change.refundExecution().id());
        }

        audit.appendReservationCancelled(
                actor, reservation, change);

        return CancellationResult.accepted(change);
    });
}
```

Required contracts:

- Actor, tenant, and delegation relationships come from verified authentication and authorization sources.
- `findForUpdate` scopes by tenant and holds coordination mechanisms with related write paths.
- HTTP conditions, if present, are evaluated against the appropriate target and are not silently skipped by the already-cancelled branch.
- Commands without conditions must still pass permission and business checks.
- `plan` uses amounts, currency, captured funds, and refund rules from server sources; the body does not decide how much gets refunded.
- `cancelIfActiveAndVersionMatches` enforces source state and version; exactly one row wins the transition.
- Cancellation, `refundExecution`, success audit, and outbox share the local transaction in this design.
- `transactions.required` returns results only after commit. Errors must roll back related changes.
- The handler does not call external payment services during this check-and-write block.
- An accepted result represents that the cancellation was accepted and refund intent, if any; it does not claim funds have arrived in the account.

In the illustrative contract, an unmet condition prevents the request from executing. Therefore, a retry with a stale condition may not receive the same result as the first attempt, yet still creates no new effect.

If an additional command log or prior-success recognition policy is added, its interaction with HTTP conditions must be designed per contract. Do not assume the cache branch is allowed to bypass all preconditions.

### 8.1. Conditional update at the source

An illustrative write:

```sql
UPDATE reservation
SET state = 'CANCELLED',
    cancellation_id = :cancellation_id,
    row_version = row_version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :reservation_id
  AND lifecycle_generation = :expected_generation
  AND row_version = :expected_row_version
  AND state = 'ACTIVE';
```

Placeholders are bound parameters. Expected values must be tied to the verified object and context.

Zero updated rows may mean version, generation, or state no longer matches. It does not automatically mean "already cancelled, so go ahead and refund."

If reclassification is needed, read state within permitted scope and apply the appropriate policy. Do not create a `refundExecution` when the command did not win the state transition.

### 8.2. Do not test only sequentially

Two requests can both read ACTIVE if locking or appropriate conditional mechanisms are absent.

Both branches can simultaneously see it as cancellable and both prepare refunds. An `if` statement passing in a single-threaded run does not prove the invariant under contention.

Verify the winner at persistence and roll back losing branches. Cancellation or execution constraints help reinforce the model and must not be caught as an ignorable error while continuing to issue a refund.

## 9. External effects and transaction boundaries

A local transaction does not cover the payment system merely because the method is DELETE or PUT.

If a refund is called before commit and the transaction rolls back, money may already be refunded while the reservation is still not recorded as cancelled. On retry, the application can produce additional effects.

A flow using an outbox can look like:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    participant W as Refund worker
    participant P as Payment service

    C->>A: DELETE reservation
    A->>D: Transaction: cancel, create execution, audit, outbox
    A->>D: Commit
    A-->>C: Accepted result or lost response
    W->>D: Read execution to perform
    W->>P: Execute with stable operation identifier
    P-->>W: Result or ambiguous outcome
    W->>D: Record, retry, or reconcile per contract
```

The outbox ensures local intent is persisted alongside the change in that design. It does not automatically create an exactly-once execution guarantee across the whole system.

### 9.1. Redelivered worker jobs must not create new intents

Events can be redelivered. The worker must recognize the same `executionId` and not turn each delivery into an independent refund request.

If the target system supports an operation-identification contract, calls must preserve the identifier and conditions of that contract. Otherwise, an appropriate reconciliation and control strategy is needed instead of assuming methods or headers solve it automatically.

Timeouts from external systems require an ambiguous state. Do not mark it definitively failed, discard traces, and create a new execution.

### 9.2. Do not redo a state transition to retry notifications

After cancellation has committed, email or notification delivery failures should retry only that work.

Do not flip the reservation back to ACTIVE and cancel it again to send an email. Doing so can reopen conditions to create refunds, return inventory, or grant entitlements.

If compensation is needed, model the compensating action with its own permissions, state, and basis.

### 9.3. Effect scope must be checked completely

A cancellation business process can affect:

- Refund money and related ledgers.
- Returned inventory quantities.
- Loyalty points or vouchers.
- Granted usage entitlements.
- Notifications and downstream workflows.

Do not merely count handler invocations or check reservation state. Determine which effects are single business outcomes and which effects are permitted to repeat for observability.

## 10. Authorization, routing, and stale data still must be protected

### 10.1. Methods do not create object permissions

A PUT or DELETE request still requires authentication, tenant scope, resource permissions, and appropriate guards.

The same local path can appear across multiple tenants. Queries, command logs, and stored results must preserve tenant isolation so another party's key or result is never used.

A blocked request must not return a `cancellationId` or unauthorized payment result simply because the server found a matching key record.

### 10.2. Protect replays with result-reading actions

Someone who previously had permission may have had it revoked, changed groups, or no longer own the object.

A completed replay does not re-execute the state transition, yet still returns data. Check permission to access the result under current policy or a separately defined receipt grant.

Do not treat an idempotency key as an unintended bearer credential. Key scope partitions recognition; it does not replace authentication.

### 10.3. No alternative method path bypassing the same policy

A bug can occur when only POST goes through approval checks, while PUT or a legacy route invokes the same logic without checking.

Define the business action at the application boundary and enforce the corresponding policy across all adapters. Accept only methods supported by the contract.

If the architecture has method override, determining the effective method must be consistent between the router and security layers. A field or header must not cause the security layer to see one action while the handler executes another.

Do not fix duplicate-processing bugs by opening additional methods on a handler lacking a complete contract.

### 10.4. DTOs and state machines must not be bypassed

A PUT sending a full representation does not mean every entity field can be written. Owner, tenant, role, price, and approval milestones still require separate sources and authority.

Simply resetting state to the same value can mask missing mandatory steps. Use domain commands or policies to prove a state transition is permitted.

If the payload contains out-of-contract fields, alias conflicts, or binding errors, handle them before turning the rest into an accepted command.

### 10.5. Response caching differs from command deduplication

A cache storing representations for reads and a command result store serve different purposes.

Do not use a shared cache keyed by URL or raw key to return sensitive results across actors or tenants. Permissions, scope, and semantics of returned data must be kept clear.

Similarly, a cache MISS does not prove a command has never executed. Cache eviction or expiration must not become a reason to create additional effects forbidden by business invariants.

## 11. Responses and observing exact counts

A system must distinguish at least:

| Metric | Meaning |
|---|---|
| Requests received | Number of transmissions arriving at the API |
| Commands accepted | Number of business intents recorded per contract |
| State transitions | Number of times the object actually crossed a valid edge |
| Executions | Number of identifiable external operations created |
| External deliveries or calls | May include technical retries |
| Confirmed effects | Actual business outcomes requiring reconciliation |

Having multiple access logs does not prove multiple cancellations. Having one successful response also does not prove an external effect happened only once.

### 11.1. Responses must accurately state what is known

A contract can return that cancellation was accepted along with a pending refund status. Afterward, the client tracks the execution through a permitted path.

Do not use a single word "success" to conflate request receipt, cancellation commit, and confirmed refund.

If the outcome is ambiguous, the UI and API need a reconciliation path. Do not prompt users to create consecutive new intents simply because no response arrived.

If the API stores the original result for replay, clarify that it is the command receipt. If the API returns current state, maintain the contract and read permissions as well. The two choices may yield different data over time.

### 11.2. Link transmissions to the same basis

Audits and logs can link tenant, actor, resource, `commandId`, `cancellationId`, `executionId`, request correlation, and an appropriate fingerprint or reference.

Do not log raw credentials or sensitive data merely to recognize retries. A client-supplied correlation value is not by itself a basis for permissions.

The already-cancelled branch should not create an additional business event claiming the new caller performed the transition again. It may be recorded as an access or duplicate attempt under observability policy.

### 11.3. Retries require limits and coordination across layers

SDKs, gateways, APIs, and workers may have separate retry policies. Without coordination, transmission counts or load can spike sharply.

Define where responsibility lies, retry conditions, limits, backoff intervals, and how stable identifiers are preserved. Do not assume all tools share the same defaults merely because they see the same method name.

Idempotence does not replace quotas or resource protection. A command producing no extra benefit can still consume locks, CPU, log storage, or queries.

Protective limits must derive from the authorized tenant and principal; do not use an arbitrary parameter to shift cost onto another scope.

## 12. Testing idempotent assumptions

### 12.1. Scenario matrix

| Scenario | Outcome to verify |
|---|---|
| Repeat the same valid cancel command multiple times | Only one transition and new effect per the model |
| State stays CANCELLED while each call creates a new refund | Test must detect via executions and ledger |
| First response succeeds, subsequent responses differ | Evaluate effects, not just status codes |
| POST with dedup contract, response lost then resent | Same command result or reconciliation path, no extra intent |
| Send Idempotency-Key to an endpoint without that contract | Do not infer guarantees from header presence |
| Two different keys for the same cancellation | Business constraints still prevent rule-violating effects |
| Same key with different target, amount, or precondition | Not misidentified as the same command |
| Same key in a different tenant or actor | No cross-mixing of results, scope, or read permissions |
| Key expires, old cancel request arrives | No new refund created merely because command log is gone |
| Retry stale PUT after a newer update | Conditional or versioning mechanism upholds anti-overwrite contract |
| Retry condition is no longer met | Do not bypass condition trying to return the same response |
| One value-setting patch operation and one incrementing operation | Test per the actual semantics of each contract |
| ID reused for a new resource lifecycle | Old commands or grants not applied outside the issued generation |
| Retry after caller loses permissions | Do not leak results or create effects outside policy |
| Outbox event redelivered | Stable execution and appropriate duplicate handling |
| Notification delivery fails after commit | Do not reopen and re-cancel business state to retry |
| Switch method or use legacy route | Policy for the same action is not bypassed |
| Cache cleared or instance restarted | Invariants do not depend solely on memory |
| Request logs or technical revision increase | Do not misjudge if permitted and no rule-violating effects occur |

### 12.2. Synchronized concurrency testing

Run two cancel requests on the same reservation, covering both same-key and different-key cases.

Force them to genuinely contend at the data boundary, then verify:

1. Only one transition from ACTIVE to CANCELLED is accepted for the lifecycle under test.
2. Only the corresponding valid cancellation exists.
3. `RefundExecution` or other effects match the exact count under policy.
4. The losing branch creates no separate effects.
5. Results and audits do not misattribute the actor.
6. No wrong tenant or generation linkage exists.

Running multiple threads sequentially against a mock does not prove correctness of locks, versions, or constraints.

Re-read committed state from an authoritative source and inspect related records, not just in-memory handler objects.

### 12.3. Fault injection at critical boundaries

Points worth testing:

- Before writing the first change.
- After updating the reservation but before creating cancellation or `refundExecution`.
- After writing the outbox but before commit.
- Commit succeeds but the response connection drops.
- Worker sends external request but loses response.
- Target system executed, worker has not yet recorded outcome.
- Event redelivered after restart.
- Key record expires before old request is replayed.

For errors before commit, related local changes must roll back. For errors after commit, retry or reconciliation must recognize the accepted result. For ambiguous external effects, never spontaneously create a new intent.

External call counts can exceed one in a protocol allowing retries. What must be proven is that identifiers and handling preserve the business effect, not merely a call-count number in a test.

### 12.4. Define the dataset to compare

For the cancellation domain in this lesson, inspect:

```text
reservation state and lifecycle
accepted cancellation
refundExecution and reconciliation results
ledger or refund-recording data
returned inventory or entitlements
business events and outbox
transition audit and transmission logs
scope and permission to read results
```

Do not require every timestamp or technical revision to match identically if the contract allows them to change. Conversely, if a timestamp extends an entitlement or alters benefits, it must be included in the verified business effects.

### 12.5. A test property for a fixed fixture

Given a valid reservation, without interleaving another independent intent and maintaining appropriate context:

```text
n >= 1 retransmissions of the same cancel intent

    → at most one accepted cancellation for that lifecycle
    → no increase in financial effects violating policy
    → never exceed permitted refund amount or benefits
```

This property does not mean all requests at all times represent the same intent. Changing tenant, target, generation, or content can be a different operation requiring its own contract.

## 13. Applied exercise

Design a reservation cancellation API capable of asynchronous refunds.

1. Choose methods and describe the requested effect, not just endpoint names.
2. Distinguish access logs, state transitions, executions, and refund results.
3. Define constraints preventing duplication when requests use the same key and when they use different keys.
4. Design interactions among conditions, versions, replays, and already-cancelled state.
5. Indicate which records are covered by the local transaction.
6. Describe how the worker handles redelivery and timeouts with the payment system.
7. Define behavior when keys expire, permissions are revoked, or IDs are reused.
8. Write a stale PUT retry overwriting a newer update case and a DELETE creating duplicate refunds case.
9. Identify which data must be re-read to prove correct effects after a commit error or lost response.

A sound design must explain which effects are kept stable, what basis identifies the same intent, and which layer protects each boundary. Method names express the HTTP contract; upholding business rules still requires appropriate data, permissions, state machines, and execution mechanisms.

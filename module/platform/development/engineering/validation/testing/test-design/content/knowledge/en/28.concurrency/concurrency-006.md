# Duplicate Requests and Atomicity of Idempotency Mechanisms

## Purpose and scope

A request can be sent multiple times even though the user performed only a single action. A client may time out after the server finished processing without receiving the response; a proxy or network library may retry; a user may click a button multiple times; a message broker may redeliver a message; or two workers may pick up the same job. If every delivery triggers a new side effect, the system might charge twice, create multiple orders, deduct inventory repeatedly, send duplicate notifications, or record one transaction multiple times.

Idempotency is the property allowing an operation to be repeated without producing unintended additional business effects. In APIs, mechanisms often use an idempotency key to identify attempts belonging to the same logical operation. When multiple requests sharing the same key arrive nearly concurrently, the system must determine uniquely which request has the right to initiate processing; the rest must wait, receive an in-progress status, or receive the stored result per contract. Checking the key and writing the result as two separate operations creates a race condition: two requests both see the key absent and both execute side effects.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on testing duplicate requests and the atomicity of idempotency mechanisms. Topics include key scope and lifecycle, payload fingerprinting, processing states, operation ownership, transactions and unique constraints, response replay, mid-step failures, external side effects, and concurrency testing. The goal is to verify that a logical operation creates no duplicate effects across retries, timeouts, crashes, and concurrency. Never assume simply having an idempotency key makes a system safe; verify synchronization points, durable storage, and failure windows.

After this lesson, learners can:

- Distinguish duplicate requests from new business operations.
- Define idempotency key scope, lifetime, and usage rules.
- Distinguish same-key same-payload from same-key different-payload cases.
- Design stable payload fingerprints aligned with request semantics.
- Describe the state machine of an idempotent operation.
- Verify that key claiming and creating side effects are atomic.
- Test two or more concurrent requests sharing the same key.
- Verify response replay and in-progress status handling.
- Analyze crash windows before and after side effects.
- Distinguish internal transactions from external provider side effects.
- Use unique constraints, transactions, outboxes, and reconciliation appropriately.
- Test key expiration, reuse, and tenant/operation scopes.
- Design concurrency tests with deterministic synchronization.
- Trace every guarantee to requirements and observable evidence.

## 1. Idempotency and duplicate prevention requirements

### 1.1. What is idempotency?

An idempotent operation can be executed multiple times under the same logical identifier without altering business effects beyond the first execution. For example, if a client resends a create-payment-intent request with the same key and payload, the system does not create a new payment intent on each retry. Subsequent attempts receive the recorded operation result or the status of the in-flight operation.

Distinguish two dimensions:

- **Request attempts:** the number of times a client, proxy, or worker tries sending the same operation.
- **Business effect:** the meaningful business outcome such as creating an order, capturing a payment, or deducting inventory.

One operation can have many request attempts yet only one business effect. Idempotency usually does not block requests from reaching the server; it prevents requests recognized as the same operation from generating duplicate business effects.

### 1.2. Idempotency is not simple deduplication

Deduplication may drop identical messages or requests based on hashes, time windows, or IDs. Idempotency requires defining operation semantics and outcomes:

- Same key, same logical request: share one operation.
- Same key, different payload: handle per conflict rules, usually reject.
- New key: new operation, even if payload matches a prior request.
- Same key currently in progress: do not initiate a second side effect.
- Same key already completed: return the stored result per contract.
- Same key failed: whether to retry or replay the error depends on failure type and policy.

Comparing raw request bytes alone can treat two semantically identical JSON objects with different field orders as different. Conversely, over-normalizing can wrongly merge two genuinely distinct requests.

### 1.3. Order creation example

Suppose a client sends an order creation command with key K-100. The server creates order O-500, deducts inventory, and returns a response. The response is lost in transit. The client resends the same request with the same key.

Desired behavior may be:

1. The server recognizes key K-100 was already processed.
2. Does not create a second order.
3. Does not deduct inventory again.
4. Returns order O-500 or the stored result.
5. Preserves the link between the key and the original operation.

If a repeated request carries a different key, the system may treat it as a new operation. If the client reuses K-100 with a different payload, the system must never silently return order O-500 as though the new payload had been processed.

### 1.4. Guarantee scope must be written explicitly

The phrase "do not process duplicates" is insufficient for test design. Clarify:

- Prevent duplicate records only, or prevent any duplicate side effects?
- Does the guarantee apply within a process, one instance, the whole cluster, or the entire key retention window?
- Is the key scoped by user, tenant, endpoint, or operation type?
- Must replayed responses match the first response?
- What response do concurrent requests receive?
- Can errors occurring before side effects be retried with the same key?
- How are unknown outcomes reconciled after timeouts?
- When does a key expire and can it be reused afterward?

Tests can verify only defined guarantees. Flag ambiguities for requirement clarification.

## 2. Identifying idempotency keys and scope

### 2.1. Keys identify logical operations

An idempotency key is an identifier generated by the client or caller to represent one logical operation. Keys should be sufficiently unique within their defined scope and remain stable across retries of the same operation.

Examples:
- Client generates a key once when the user confirms checkout.
- If the request times out, the client resends that exact key.
- If the user intentionally initiates a new transaction, the client generates a new key.
- If a worker retries a message for the same logical command, the worker keeps the same command ID or idempotency key.

Never generate a new key on each retry, as the server would have no way to recognize attempts as belonging to the same operation.

### 2.2. Key scope

A key typically needs scoping to avoid collisions across callers or operations. Scope may include:

- Tenant or organization.
- Authenticated principal or client application.
- Operation name or endpoint.
- Resource type.
- API version.
- Business command type.

For instance, the internal identifier may combine tenant ID, operation name, and client key. You do not need to concatenate sensitive values directly into a string key; composite database keys or appropriate hashes work well.

Determine whether the same key string across two different tenants represents two independent operations. If tenant is part of scope, tenant A's key K-1 must never block or return tenant B's result.

### 2.3. Never use keys as proof of authorization

An idempotency key does not replace authentication or authorization. The server must still verify the caller is authorized to access the operation and stored result. Even if a key is guessable, another caller must never retrieve a prior request's response simply by supplying the same key.

Tests must verify:
- Unauthorized callers cannot read replayed results.
- Tenant A's key never returns data to tenant B.
- Changing principals does not leak responses.
- Replays still enforce current authorization policies per contract.

### 2.4. Key quality and format

Requirements may specify:
- Minimum/maximum length.
- Permitted character set.
- Entropy or randomness.
- Header or field carrying the key.
- Behavior when missing.
- Behavior when empty or malformed.

Do not place passwords, tokens, or personal information inside keys. Keys should be opaque identifiers. If clients generate keys, test that clients preserve keys across retries and generate fresh keys for new operations.

### 2.5. Missing or invalid keys

Cases:
- Missing key on an operation requiring idempotency.
- Empty key.
- Key exceeding length limit.
- Key containing illegal characters.
- Same format differing only in case.
- Header stripped by a proxy.
- Key mutated between retries.

Expected behavior may be rejecting the request before any side effect or applying another declared policy. Never auto-generate a random default key on the server if doing so prevents retries from being recognized.

## 3. Payload fingerprints and detecting key misuse

### 3.1. Why fingerprint?

If the same key arrives with a different payload, the system needs to know whether the request actually represents the same operation. A fingerprint is a stable digest of the business-meaningful parts of a request. The server can store a hash of the canonical request alongside the key.

For example, key K-100 is first sent with amount 50,000 VND. Later, the client accidentally sends K-100 with amount 75,000 VND. The server must neither return the 50,000 transaction's result as though 75,000 were processed, nor create a second transaction under the same key.

### 3.2. Canonicalization

Fingerprints should be computed from a normalized representation per contract:

- Normalize JSON object key ordering if key order carries no semantics.
- Normalize encoding per specification.
- Preserve array ordering if ordering carries semantics.
- Preserve duplicate elements if multiplicity carries semantics.
- Normalize monetary amounts per defined units and scales.
- Distinguish absent fields from `null` fields if the contract distinguishes them.
- Handle default values per API semantics.
- Include only headers/fields that affect the operation in the fingerprint.

Never drop a field merely because it changes the hash. Fields like currency, tenant, resource ID, or quantity determine business meaning.

### 3.3. Volatile fields vs. business fields

Some values change on every request without changing the operation:
- Trace ID.
- Request ID.
- Network timestamp.
- Client retry counter.
- Logging headers.

These values should typically be excluded from the fingerprint if the contract treats them as transport metadata.

Values that usually carry meaning:
- Amount and currency.
- Product/resource ID.
- Quantity.
- Destination account.
- Tenant or owner.
- Operation type.
- Business date if it affects the outcome.
- Rule or quote version if committed.

Explicitly list included and ignored fields. Otherwise, two implementations may compute divergent fingerprints.

### 3.4. Same key, same payload

Expectations:
- No new operation created.
- No repeated business effect.
- If already completed, replay the stored result.
- If currently in progress, return status per policy.
- Fingerprint matches the original request.
- All request attempts are logged if auditing is enabled.

### 3.5. Same key, different payload

Common expectations:
- Return a conflict or idempotency key reuse error.
- Do not execute the operation a second time.
- Do not overwrite the original fingerprint.
- Do not mutate the response/result attached to the original operation.
- Optionally record an audit event for key misuse.

The HTTP status does not strictly have to be 409; status and error codes must follow the API contract. What matters is unambiguous behavior and zero new side effects.

### 3.6. Fingerprint collisions and sensitive data

Hashes carry theoretical collision risks. Pick algorithms and digest lengths aligned with your threat model. Avoid storing raw sensitive payloads purely for comparison when a hash or protected canonical form suffices. When payloads must be stored for replay or audit, apply encryption, access controls, and retention policies.

### 3.7. Canonicalization tests

| Request pair | Expected fingerprint |
|---|---|
| JSON objects with same fields, different key order | Equal if key order has no semantics |
| Arrays with same elements, different order | Different if array order has semantics |
| Amount `1000` vs. representation `10.00` | Per currency/scale contract |
| Missing field vs. `null` field | Different or equal per schema semantics |
| Different trace ID, identical business payload | Equal if trace ID is excluded |
| Different tenant, identical key and body | Scope/fingerprint must isolate tenants |
| Different currency, identical amount | Different |
| Different quantity | Different |

## 4. State machine of an idempotent operation

### 4.1. Why are states needed?

A key does not merely exist or not exist. An operation may be in progress, completed, failed retryably, or failed terminally. With only a single "key seen" flag, a system could block valid retries or allow duplicate side effects.

Illustrative state machine:

~~~text
ABSENT
  |
  | atomic claim
  v
IN_PROGRESS
  | \
  |  \ terminal failure
  |   v
  |  FAILED_FINAL
  |
  | success + result persisted
  v
COMPLETED

IN_PROGRESS -- recoverable failure/lease expiry --> RETRYABLE
RETRYABLE -- atomic reclaim --> IN_PROGRESS
COMPLETED -- same key + same fingerprint --> REPLAY
COMPLETED -- same key + different fingerprint --> CONFLICT
~~~

Actual state names and transitions depend on design. Some systems omit a distinct `FAILED_FINAL` state; some store error responses for replay; some allow retries after confirming no side effect occurred.

### 4.2. ABSENT

No record exists for the scope and key. A valid request can attempt to claim it. Checking absence and claiming must be protected atomically, such as via a unique constraint and competing insert.

### 4.3. IN_PROGRESS

One request won processing ownership. Duplicate requests with the same key need defined behavior:
- Wait for the result within a bounded timeout.
- Receive 202 or a "processing" response.
- Receive a conflict/in-progress response.
- Poll status via an operation ID.

Never let a second request execute business logic in parallel. When leases are used, specify expiration, renewal, and fencing so stale workers cannot write after ownership transfers to a new worker.

### 4.4. COMPLETED

The outcome and replayable details are durably stored. Duplicate requests with a matching fingerprint can receive:
- HTTP status.
- Response body.
- An allowed set of headers.
- Resource/operation ID.
- Business status.

Not all headers should be replayed. Headers containing trace IDs, `Date`, connection metadata, or ephemeral tokens may need regeneration or exclusion from replay. The contract must define which response elements are stable.

### 4.5. FAILED and RETRYABLE

Distinguish:
- **Terminal failure:** a business failure that cannot succeed even if repeated with the same request, such as validation failure or policy decline.
- **Recoverable failure:** a transient failure where retrying may proceed.
- **Unknown outcome:** the system cannot tell whether side effects occurred, such as timing out after calling an external provider.

Never automatically delete a record on failure. If side effects may have occurred, deleting the key and retrying can create duplicates. Unknown outcomes require reconciliation or safe retries using the same key at the provider.

### 4.6. Transitions must be tested

Every transition requires conditions and evidence:
- `ABSENT → IN_PROGRESS`: only one claimant succeeds.
- `IN_PROGRESS → COMPLETED`: only after outcomes and side effects are confirmed per policy.
- `IN_PROGRESS → RETRYABLE`: only when safe to retry.
- `COMPLETED` never reverts to `IN_PROGRESS` due to repeated requests.
- `FAILED_FINAL` cannot be retried into success if marked terminal by contract.
- Lease reclaim prevents old workers from committing after losing ownership.

## 5. Atomic claim: acquiring processing ownership atomically

### 5.1. Check-then-act race condition

An unsafe implementation:

~~~text
if key_not_found(key):
    perform_business_operation()
    save_result(key)
~~~

Requests A and B can interleave:

1. A checks key: not found.
2. B checks key: not found.
3. A executes side effect.
4. B executes side effect.
5. Both A and B save results or overwrite each other.

Both requests bypassed the check. An unlocked read never guarantees exclusive processing ownership.

### 5.2. Atomic claim using a unique constraint

A common pattern inserts an idempotency record with a unique key on `scope + key`. Two concurrent requests attempt to insert:
- One request inserts successfully and becomes the owner.
- The other encounters a conflict/duplicate key error or reads the existing record.
- The losing request must not execute business effects.

Illustrative schema:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(100) NOT NULL,
    operation_name  VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    state           VARCHAR(30) NOT NULL,
    owner_token     VARCHAR(100),
    response_code   INTEGER,
    response_body   TEXT,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
~~~

Real schemas must tailor column types, indexes, retention, and data protection. The unique constraint serves as the final arbiter for creating a single record per scope; application-level checks alone fail when multiple processes or instances run concurrently.

### 5.3. Insert-if-absent and conflict handling

You can use atomic operations such as insert-if-absent or conditional upserts. Avoid upserts that accidentally overwrite the current owner's fingerprint, state, or response.

On insert conflict:
1. Read the record for the exact scope and key.
2. Compare fingerprints.
3. If different, return a conflict per contract.
4. If `COMPLETED`, replay the result.
5. If `IN_PROGRESS`, return status or wait per policy.
6. If `RETRYABLE`, reclaim only under atomic conditions and valid ownership.

Reading the record after conflict requires honoring the database's isolation and transaction semantics. Tests must run against a database compatible with production behavior.

### 5.4. Claim and business mutation in the same transaction

If side effects reside entirely within the same database, all steps can occur inside one transaction:
- Insert idempotency claim.
- Perform business writes.
- Record response/result.
- Transition state to `COMPLETED`.
- Commit everything together.

If any step fails before commit, the transaction rolls back both the claim and business writes, or persists a failure state per a dedicated design policy. The critical rule is that "completed" status must never exist without committed business mutations, nor should business mutations commit without the idempotency result if replay is guaranteed.

### 5.5. Never hold long transactions across network calls

Calling external providers while holding a database transaction open risks long locks, deadlocks, timeouts, and complex crash recovery. Databases cannot roll back side effects already executed on external systems. A local transaction does not provide distributed atomicity.

For external side effects, design durable state, outboxes, provider idempotency, sagas, or reconciliation. Tests must verify each boundary instead of assuming one transaction spans all systems.

## 6. Atomicity of internal business effects

### 6.1. Atomicity between claim and business data

If an order and its idempotency result live in the same database, one transaction can ensure:
- Either both the order and idempotency result commit;
- Or both roll back.

This avoids invalid states:
- Key `COMPLETED` with no order.
- Order created yet key never saved.
- Retried request creates a second order because the first record vanished.

### 6.2. Unique business constraints as an extra layer of defense

Alongside idempotency records, the domain can enforce unique constraints:
- One order per checkout command.
- One capture per payment command.
- One shipment per fulfillment request.
- One ledger entry per source transaction ID.

Idempotency handles retries by key; unique business constraints protect domain invariants even if a client generates a new key or another code path bypasses idempotency. These two layers address distinct risks and often complement each other.

### 6.3. Lost updates and concurrency

An idempotency key prevents duplicates only for the same key. Two requests with two different keys can still contend on the same resource—for instance, two customers buying the last unit of inventory using their own keys. You still need locking, optimistic concurrency, atomic updates, or constraints to protect inventory invariants.

Never substitute idempotency tests for business-resource concurrency tests. Distinguish:
- Duplicate command: same key.
- Competing commands: different keys targeting the same resource.
- Duplicate delivery: same message/command re-processed.
- Conflicting updates: two valid operations that cannot both succeed.

### 6.4. Inspecting data after rollback

If a transaction fails, verify:
- No partial business rows exist.
- No invalid outbox events exist.
- No counters or inventory changed.
- Idempotency state allows retry per policy.
- No success response was stored.
- Unique constraints did not leave records in a broken state.

Checking only that an exception was thrown is insufficient to prove atomicity.

## 7. Handling in-flight duplicates and replaying results

### 7.1. Second request arrives while first is IN_PROGRESS

The contract may define one of these behaviors:
- Wait for the first request to finish and then replay.
- Return processing status with an operation ID.
- Return conflict/in-progress so the client retries later.
- Return 202 and provide a status polling endpoint.

Tests must verify status code, body, retry hints, and zero duplicate side effects. Ensure the second request does not hang forever.

### 7.2. Request arrives after COMPLETED

With matching scope, key, and fingerprint:
- Do not re-run business logic.
- Do not produce new side effects.
- Return the stored result per contract.
- Do not alter the original completion timestamp or business resource ID.

If replayed responses are not byte-for-byte identical, requirements must specify which fields stay stable. For instance, trace ID may vary while order ID, business status, and status code remain constant.

### 7.3. Response replay and headers

Consider:
- HTTP status.
- `Content-Type`.
- Response body.
- `Location` or resource ID.
- Idempotency status header.
- `Retry-After` when `IN_PROGRESS`.
- Correlation/trace ID.
- `Date` and cache headers.

Never replay sensitive headers or headers carrying expired values. Tests should verify a header allowlist rather than copying all headers blindly.

### 7.4. Replay after business state has changed

Suppose an order-creation request reached `COMPLETED`, and later the order was cancelled. Should replaying the original creation request return the original creation response or the current order state? These are two distinct semantics:
- Replay the outcome of the original operation.
- Return the resource's current representation.

Idempotency usually replays the outcome of the executed operation, though an API may define returning current resource state. Tests must follow the contract without altering semantics arbitrarily.

### 7.5. Replay must not bypass authorization

If caller permissions change after the first request, the system may need to verify permissions before returning stored responses. Never allow idempotency records to become a backdoor for reading unauthorized data. Test different callers, different tenants, and revoked principals.

## 8. Failure windows and crash recovery

### 8.1. Crash before claim

If the process stops before persisting the claim, no business effects occur. A retry with the same key can claim and process normally.

Tests verify:
- No idempotency record in a bad state.
- No business data created.
- Retry can execute once.

### 8.2. Crash after claim but before business effects

If the claim committed separately and the process dies before running side effects, the key can remain stuck in `IN_PROGRESS`. Policy must specify:
- Lease with expiration.
- Recovery worker.
- Owner token/fencing.
- Manual reconciliation.
- Retry after verifying no effects occurred.

Tests must verify claims are not stuck indefinitely and old workers cannot continue writing once a lease is reassigned.

### 8.3. Crash mid-way through business writes

If writes share one transaction, crashing before commit must roll back. If writes span multiple systems, define partial states and compensation or continuation mechanisms.

Inject faults at each step:
- After inserting order.
- After inserting order items.
- After updating inventory.
- Before commit.
- Immediately after commit.

After each stop point, re-read state and verify invariants.

### 8.4. Crash after side effect but before storing response

This is a dangerous failure window. For example, a payment provider captured funds, yet the server crashed before recording `COMPLETED`. Retrying might call the provider again.

Safeguards:
- Pass the same provider idempotency key.
- Store external operation IDs when possible.
- Query provider status before retrying.
- Run reconciliation jobs for unknown outcomes.
- Persist durable intent before calling the provider.

Tests must simulate timeout/crash after the provider accepted the request yet before the server stored the response. Verify retries do not trigger a second capture.

### 8.5. Crash after commit but before returning response

The business operation finished and the idempotency result committed, yet the client never received the response. Retrying with the same key must replay the stored result. This is the classic problem idempotency solves.

Test:
1. Complete the transaction.
2. Simulate response loss.
3. Resend the same key and fingerprint.
4. Verify no new business effects occur.
5. Verify the stored response/resource ID is replayed.

### 8.6. Failure window summary table

| Crash point | Possible state | Retry behavior to verify |
|---|---|---|
| Before claim | No record/effect | Claim and process |
| After claim, before effect | `IN_PROGRESS` | Safe recovery or lease reclaim |
| Inside transaction before commit | Rolled back if atomic | No partial data |
| After external effect, before result | Uncertain outcome | Provider idempotency/reconciliation |
| After commit, before response | `COMPLETED` | Replay result, do not repeat effect |
| During event publishing | Outbox or delivery pending | Safe republish, idempotent consumer |

## 9. External side effects, outbox, and saga

### 9.1. No shared ACID transaction across independent systems

A database transaction cannot roll back a provider-confirmed payment or a sent email. If an application:
1. Commits an idempotency record.
2. Calls a provider.
3. Provider executes side effect.
4. Application crashes before saving result.

The system needs a continuation or reconciliation path. Simple database rollbacks cannot undo external effects.

### 9.2. Durable intent and outbox

One pattern persists the business command, idempotency record, and an outbox message in the same transaction. A worker reads the outbox and makes the external call using a stable key. The result is persisted upon confirmation.

Tests must verify:
- Outbox records commit atomically with business intent.
- Rollbacks leave no outbox messages behind.
- Workers can retry the same message.
- External calls reuse the same provider key.
- Messages are marked complete at the right moment.
- Crashes after provider effects do not produce a second effect.
- Reconciliation resolves unknown outcomes.

### 9.3. Consumer idempotency

Brokers can deliver the same message multiple times. Consumers should maintain a deduplication key or durable business invariant. Test:
- Same message ID delivered twice.
- Same business command ID with different message IDs.
- Two concurrent deliveries.
- Consumer crashes after commit before ACK.
- Redelivery after a lost ACK.
- Out-of-order messages if broker guarantees allow it.

### 9.4. Saga and compensation

Multi-service workflows may use sagas:
- Reserve inventory.
- Authorize payment.
- Confirm order.
- If a later step fails, release inventory or void authorization.

Compensation is not an instantaneous rollback and may fail or be retried. Tests must verify each forward step and compensating action has its own identifier/idempotency so saga replays never duplicate side effects.

### 9.5. Exactly-once effect vs. delivery

Never promise a broker or network delivers only once if the underlying platform permits retries. Systems achieve effectively-once business outcomes through:
- At-least-once delivery.
- Idempotent consumers.
- Atomic persistence of deduplication records and business effects.
- Reconciliation for external side effects.

Tests must distinguish delivery count from business effect count.

## 10. Leases, locks, and operation ownership

### 10.1. Lease for IN_PROGRESS

For long-running processing, records may track:
- Owner token.
- Lease expiration.
- Heartbeat/updated timestamp.
- Attempt number.
- Fencing token or version.

Leases let another worker take over when an owner stops functioning. Yet lease expiry does not prove the old worker is dead; it may merely have paused and later resume.

### 10.2. Fencing tokens

Each claim/reclaim can issue a monotonically increasing fencing token. Storage or downstream resources accept mutations only from the newest token. This stops stale owners from overwriting after ownership transferred.

Test:
1. Worker A claims token 1.
2. Lease expires.
3. Worker B claims token 2.
4. Worker A resumes and attempts to commit.
5. Storage rejects token 1.
6. Worker B completes per policy.
7. Only one business effect is recorded.

If no fencing exists, verify other locking/lease mechanisms sufficiently protect the resource per guarantee. Never assume a lease alone blocks stale owners.

### 10.3. Distributed locks do not replace unique constraints

Distributed locks assist coordination, yet depend on the lock service, timeouts, renewals, and partitions. A unique constraint in durable storage remains the primary guard against creating two idempotency records in the same scope.

When using locks:
- Lock keys must match idempotency key scope.
- TTL must be sufficient or support renewal.
- Owners must verify authority before writing.
- Lock release must be safe.
- Stale owners must be blocked from committing.
- The system must handle lock service unavailability.

Testing lock mechanisms does not replace testing unique constraints or business invariants.

## 11. Expiration, retention, and key reuse

### 11.1. Key lifetime

Idempotency records are typically retained for a defined window. Once retention ends, the key may be treated as new or remain blocked by a business unique constraint. Requirements must state:
- Does TTL start at creation or completion?
- Does replaying extend TTL?
- How long are `COMPLETED` and `FAILED` records kept?
- Can `IN_PROGRESS` expire?
- On what schedule does cleanup run?
- Once deleted, can the old key produce a new side effect?

### 11.2. Key expiration does not erase the business effect

If a payment was captured, deleting the idempotency record does not undo the transaction. If a client retries after TTL, the system could create a second capture unless business-level uniqueness or provider idempotency retention remains active.

For high-risk operations, key retention must match retry windows and business lifecycles. You may need to keep business command IDs longer than cached response payloads.

### 11.3. TTL boundary tests

- Immediately before expiry.
- Exactly at expiry per inclusive/exclusive rules.
- Immediately after expiry.
- Cleanup running before or after a request.
- Whether replays reset retention.
- Requests staying `IN_PROGRESS` past TTL.
- Two requests racing with cleanup.

Use a fixed clock and controlled cleanup jobs. Never sleep through a real TTL in tests.

### 11.4. Reusing a key after expiry

If key reuse is allowed, verify:
- Same scope and fingerprint?
- Does the business resource still exist?
- Is a new operation ID created?
- Is there risk of duplicate business effects?
- Does the provider still retain the old key?

Do not test only that the idempotency row was purged; verify business invariants after key reuse.

## 12. Deterministic concurrency testing

### 12.1. Why sequential tests are insufficient

Two requests sent sequentially rarely trigger races. The first request stores `COMPLETED` before the second reads the key. Sequential tests prove post-completion replay, not atomic claiming when two requests simultaneously see the key absent.

Drive two or more executions to compete at the exact sensitive point.

### 12.2. Using barriers or latches

A concurrency test can:
1. Spin up two workers with independent connections.
2. Have both prepare the same scope, key, and fingerprint.
3. Use a barrier so both initiate claims nearly simultaneously.
4. Let the database enforce inserts/unique constraints.
5. Collect both workers' outcomes.
6. Re-read idempotency records and business state.
7. Verify one owner and one business effect.

Never use fixed sleeps to "hope" a race happens. Barriers, latches, channels, or test hooks enforce deterministic ordering and curb flakiness.

### 12.3. Using real databases and independent connections

To verify unique constraints and transaction concurrency, use a real database or test engine matching production semantics. Each worker requires an independent connection; sharing a connection or transaction fails to simulate real contention.

Check:
- Isolation level.
- Unique violation behavior.
- Transaction retries.
- Deadlocks.
- Lock wait timeouts.
- Read-after-conflict behavior.
- Visibility of committed records.

### 12.4. Post-race assertions

Do not check only that one request returned success. Verify:
- Exactly one idempotency record exists in scope.
- Exactly one business resource was created.
- Exactly one business effect occurred.
- Stored fingerprint matches the original.
- Stored result/response is consistent.
- Losing request received proper `IN_PROGRESS` or replayed result.
- No duplicate outbox events exist.
- No partial state exists.
- No stale worker continued writing.

### 12.5. Multi-request test matrix

A test matrix may cover:
- Two concurrent requests.
- Multiple concurrent requests with the same key.
- Same key and same payload.
- Same key but different payloads.
- Same key across different tenants.
- Same payload with different keys.
- Retry while record is `IN_PROGRESS`.
- Retry immediately after commit.
- Duplicate requests racing with cleanup/expiry.

### 12.6. Testing exact orderings with test hooks

Hooks can sit at:
- After reading record.
- Before atomic insert.
- After claiming.
- Before business writes.
- After external provider response.
- Before commit.
- After commit before returning response.

Tests pause a worker at the hook, let the other worker run, then resume. Hooks exist solely for testing and must never alter production semantics.

## 13. Idempotency test matrix

| ID | Scenario | Expected behavior | Evidence |
|---|---|---|---|
| IDEM-01 | New key, valid request | Claim and process once | One record, one effect |
| IDEM-02 | Same key, same payload after `COMPLETED` | Replay result | Same resource/result |
| IDEM-03 | Same key, different payload | Conflict, no new effect | Fingerprint unchanged |
| IDEM-04 | Same key arriving concurrently | Single owner | Single business effect |
| IDEM-05 | Second request while `IN_PROGRESS` | Wait/status per policy | No parallel execution |
| IDEM-06 | Crash before claim | Retry succeeds cleanly | No partial state |
| IDEM-07 | Crash after claim before effect | Safe recovery | Lease/state transitions |
| IDEM-08 | Crash after external effect before result | No second effect | Provider key/reconciliation |
| IDEM-09 | Crash after commit before response | Replay result | Single resource |
| IDEM-10 | Different key, identical payload | New operation if contract specifies | Two command IDs |
| IDEM-11 | Same key in different tenant | Independent scopes | No data leak |
| IDEM-12 | Expired key | Per retention policy | TTL boundary |
| IDEM-13 | Cleanup racing with request | No duplicates created | Unique/business invariant |
| IDEM-14 | Two different keys targeting same resource | Business concurrency policy | Stock/unique constraint |
| IDEM-15 | Consumer receives duplicate message | Single logical effect | Dedup + state |
| IDEM-16 | Old worker after lease reclaim | Stale write blocked | Fencing token |

This matrix is a guiding framework. Select cases matching your system's real guarantees; do not assume every API uses leases, outboxes, or TTLs.

## 14. Practical example: concurrent payment intent creation

Suppose a create-payment-intent API has the contract:
- Scope includes tenant, operation, and idempotency key.
- Same key and same payload return the same payment intent.
- Same key and different payload return a conflict.
- Two concurrent requests must not create two payment intents.
- A second request arriving during processing receives processing status.
- Completed outcomes replay within the retention period.

### 14.1. Sequential post-completion test

~~~python
def test_same_key_replays_completed_payment():
    first = api.create_payment(
        key="K-100",
        payload={"orderId": "O-1", "amountMinor": 50000, "currency": "VND"}
    )
    second = api.create_payment(
        key="K-100",
        payload={"orderId": "O-1", "amountMinor": 50000, "currency": "VND"}
    )

    assert first.status == 201
    assert second.status == 201
    assert second.body["paymentIntentId"] == first.body["paymentIntentId"]
    assert payment_intent_count(order_id="O-1") == 1
~~~

This verifies sequential replay. It does not prove claim atomicity when both requests run simultaneously.

### 14.2. Same key with different payload test

~~~python
def test_same_key_with_different_amount_conflicts():
    first = api.create_payment(
        key="K-101",
        payload={"orderId": "O-2", "amountMinor": 50000, "currency": "VND"}
    )
    second = api.create_payment(
        key="K-101",
        payload={"orderId": "O-2", "amountMinor": 75000, "currency": "VND"}
    )

    assert first.status == 201
    assert second.status == 409
    assert payment_intent_count(order_id="O-2") == 1
~~~

Status `409` is illustrative based on the assumed contract. Real tests must check the published status/error codes.

### 14.3. Concurrency test with barrier

~~~python
def test_two_concurrent_requests_create_one_payment(db, api, barrier):
    results = []

    def submit():
        barrier.wait()
        results.append(api.create_payment(
            key="K-102",
            payload={
                "orderId": "O-3",
                "amountMinor": 90000,
                "currency": "VND"
            }
        ))

    workers = [Thread(target=submit), Thread(target=submit)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    assert payment_intent_count(db, order_id="O-3") == 1
    assert idempotency_record_count(db, key="K-102") == 1
    assert business_effect_count(db, order_id="O-3") == 1
    assert results_match_contract(results)
~~~

Illustrative pseudocode must use independent connections and a database enforcing a real unique constraint. Never assert only that one response succeeded; verify durable state and side effects. If the losing request is permitted to receive `IN_PROGRESS` rather than the winner's result, `results_match_contract` must verify that exact policy.

### 14.4. Testing failure after provider execution

Simulate provider:
1. Receives request with provider key P-K102.
2. Creates payment effect.
3. Response is lost.
4. Service times out or crashes before saving result.
5. Client retries with the same key.
6. Provider receives the same provider key.
7. Provider returns the previous result.
8. System saves `COMPLETED` and does not capture twice.

Evidence:
- Provider business effect count equals one.
- Provider key remains identical across retries.
- Local idempotency record ends in `COMPLETED`.
- Payment intent links to the right order.
- No duplicate success events outside policy.

## 15. Testing failures, retries, and outcome states

### 15.1. Validation errors before claim

If a request is invalid and produces no side effects, you may skip creating an idempotency record or store a terminal result per contract. Tests must verify:
- Validation runs at the right tier.
- No invalid claim occurs if policy validates first.
- No business effect occurs.
- Retrying the same payload receives consistent behavior.

### 15.2. Failure after claim before effect

If the claim committed, the record may sit in `IN_PROGRESS`. Test recovery or lease expiration. Never immediately delete the record without knowing whether the worker is still running.

### 15.3. Terminal failure

For example, a payment decline is the final business result for that command. If the contract requires replaying declines, requests with the same key must receive the decline again without re-calling the provider. A new command requires a new key.

### 15.4. Retryable failure

For example, the provider returns a transient error before processing. If certain no effect occurred, the operation can transition to `RETRYABLE`. Verify:
- Retries preserve the same key.
- Retry attempts are bounded.
- Re-claiming is atomic.
- No two workers retry simultaneously.
- Error metadata is recorded.
- Deadlines and backoff adhere to policy.

### 15.5. Unknown outcome

A timeout after a request left the client usually does not reveal whether the provider executed it. Never treat timeout as proof of failure. Must:
- Query provider by external operation ID or key.
- Retry with the same provider idempotency key if supported.
- Transition to a reconciliation state.
- Never create a new operation with a fresh key just to retry.

Tests must simulate both cases: provider executed before timeout and provider did not execute before timeout.

## 16. Testing observability and auditability

### 16.1. Logs and traces

To investigate duplicates, log:
- Operation ID.
- Masked or hashed idempotency key.
- Scope/tenant.
- Fingerprint version.
- Attempt number.
- Owner token or fencing version.
- State transitions.
- Correlation ID.
- Provider operation ID.
- Reconciliation status.

Never log raw secrets or unnecessary sensitive payloads.

### 16.2. Metrics

Useful metrics:
- Request attempts count.
- Idempotency replays count.
- Different-payload conflicts count.
- Requests hitting `IN_PROGRESS` count.
- Lease reclaims count.
- Unknown outcomes count.
- Reconciliation success/failure counts.
- Duplicate business effects blocked count.

Metrics uncover anomalies yet do not replace correctness tests. Never cite a single metric count as proof of atomicity.

### 16.3. Audit trail

For financial or high-privilege operations, trace across:
- Client command.
- Idempotency record.
- Business resource.
- Provider operation.
- Ledger/outbox event.
- Replay attempts.

Tests must verify identifiers link consistently and no duplicate audit records misrepresent real transaction volume.

## 17. Security and data in the idempotency store

Idempotency records may hold responses or request data. Address:
- Encryption at rest.
- Access control.
- Retention.
- Redaction.
- Key entropy.
- Tenant isolation.
- Preventing key guessing to read responses.
- Avoiding storing card data, passwords, or tokens unless strictly required.
- Avoiding putting raw keys into high-cardinality metric labels.

If responses hold PII or payment data, replays must enforce current authorization. Tests must check logs, traces, and response storage for data leaks.

## 18. Idempotency test design workflow

1. **Read the contract:** identify operations needing idempotency and exact guarantees.
2. **Define scope:** tenant, principal, operation, API version, and key.
3. **Define key lifecycle:** creation, retry, expiry, and reuse.
4. **Define fingerprint:** business fields, normalization, and ignored fields.
5. **Define state machine:** `ABSENT`, `IN_PROGRESS`, `COMPLETED`, `FAILED`, or `RETRYABLE`.
6. **Define atomic claim:** unique constraints, transactions, or synchronization mechanisms.
7. **Define business invariants:** one resource/effect per logical command.
8. **Classify side effects:** local database, external provider, broker, or multi-system.
9. **Analyze failure windows:** pre-claim, post-claim, pre/post side effect, pre/post commit.
10. **Define replay behavior:** status, body, headers, authorization, and `IN_PROGRESS` handling.
11. **Define recovery:** leases, fencing, provider lookups, outboxes, or reconciliation.
12. **Design sequential tests:** post-completion replay, payload conflicts, fresh keys.
13. **Design concurrency tests:** barriers, independent connections, and durable assertions.
14. **Fault injection:** stop at sensitive steps and verify recovery.
15. **Verify retention:** TTL boundaries and competing cleanup.
16. **Test business concurrency separately:** distinct keys targeting the same resource.
17. **Save evidence:** requests, fingerprints, state transitions, DB rows, provider effects, and traces.
18. **Traceability:** map tests to requirements, API contracts, and operational policies.

## 19. Practical templates

### 19.1. Idempotency contract template

| Field | Content |
|---|---|
| Requirement ID | IDEM-001 |
| Operation | Command/API name |
| Key location | Header or request field |
| Key scope | Tenant / principal / operation |
| Key format | Length, character set, entropy |
| Retention | TTL and start point |
| Fingerprint fields | Meaningful fields |
| Ignored fields | Trace ID or excluded metadata |
| Same key/same payload | Replay or processing behavior |
| Same key/different payload | Conflict behavior |
| In-progress behavior | Wait / 202 / conflict / polling |
| Terminal failure | Replay or alternate policy |
| Retryable failure | Retry conditions |
| External provider key | Propagation and stability rules |
| Evidence | Records, responses, and business effects |

### 19.2. State transition test template

| Field | Content |
|---|---|
| Test ID | TC-IDEM-001 |
| Initial state | `ABSENT` |
| Trigger | Request with key K |
| Expected state | `IN_PROGRESS` or `COMPLETED` |
| Owner | Claiming worker/request |
| Competing request | Key/payload/scope |
| Expected transition | State and conditions |
| Forbidden transition | E.g., `COMPLETED` reverting to `IN_PROGRESS` |
| Durable evidence | Database record |
| Side effect evidence | Resource/provider/outbox |
| Recovery behavior | Retry/lease/reconcile |

### 19.3. Concurrency test template

| Field | Content |
|---|---|
| Test ID | TC-CONC-IDEM-001 |
| Worker count | Concurrent request count |
| Connection model | Independent connections |
| Synchronization | Barrier / latch / deterministic hook |
| Shared scope/key | Shared value |
| Payload relation | Same / different |
| Start condition | Point where competition starts |
| Expected winners | Number of claimants |
| Expected effects | Business effect count |
| Expected records | Idempotency record count |
| Loser behavior | Replay / in-progress / conflict |
| Final invariant | Durable state condition |

### 19.4. Failure injection template

| Failure point | Injected failure | Expected durable state | Retry behavior |
|---|---|---|---|
| Before claim | Process crash | No claim/effect | New claim |
| After claim | Worker crash | `IN_PROGRESS`/lease | Safe recovery |
| Before DB commit | DB error | Rollback | Retry per policy |
| After provider effect | Response lost | Outcome unknown | Same provider key/reconcile |
| After commit | Client disconnect | `COMPLETED` | Replay |
| During outbox publish | Worker crash | Outbox pending | Republish safely |

### 19.5. Duplicate effect triage template

| Field | Content |
|---|---|
| Incident ID | DUP-001 |
| Operation ID | Logical command |
| Idempotency key | Masked/hashed key |
| Scope | Tenant/operation |
| Fingerprint | Hash and version |
| Request attempts | Total attempt count |
| Claim owners | Worker/lease history |
| Business effects | Observed effect count |
| Provider operation IDs | IDs from external system |
| State history | State transitions |
| Root cause | Atomicity / scope / retry / recovery |
| Evidence | DB, traces, provider statement |
| Corrective action | Fix and regression case |

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Check key then insert as two non-atomic operations | Two requests both process | Unique constraint/atomic claim |
| Generate new key per retry | Server treats retries as new operations | Keep the same key across all retries |
| Replay even when same key has different payload | Returns wrong result for new request | Compare fingerprints and return conflict |
| Hash raw JSON bytes | False conflicts from key order/formatting | Canonicalize per semantics |
| Drop business fields from fingerprint | Merges two distinct operations | Explicitly define meaningful fields |
| Store `COMPLETED` before business commit | Replay succeeds even though effect is absent | Commit state/result with business writes |
| Commit business effect before saving key | Retries create duplicate effects | Same transaction or recovery pattern |
| Assume DB rollback undoes external payment | Cannot undo provider effects | Provider keys, outbox, saga, reconciliation |
| Delete `IN_PROGRESS` on timeout | Old worker might still be running | Leases/fencing and recovery |
| Lease without fencing | Stale workers still write | Fencing tokens or stale-owner blocking |
| Test only sequential retries | Misses race conditions | Concurrent tests with barriers |
| Use sleep to induce races | Flaky tests | Barriers, latches, and test hooks |
| Mock database to prove unique constraint | Fails to verify database semantics | Database integration tests |
| Check only HTTP responses | Misses duplicate side effects | Assert durable business state |
| Confuse exactly-once delivery with once effect | Misses redelivery duplicates | Idempotent consumers and effect invariants |
| Purge keys after TTL ignoring business uniqueness | Late retries create new transactions | Retention and domain constraints |
| Replay responses bypassing authorization | Data leakage | Enforce authorization on every replay |
| Share keys across tenants | Cross-tenant collisions/leaks | Tenant scoping and isolation tests |
| Skip testing crashes after external effects | Duplicate payments on retry | Fault injection and provider reconciliation |

## 21. Handover checklist

- [ ] Requirements state which operations need idempotency.
- [ ] Key scope is defined.
- [ ] Clients preserve the same key across retries of the same operation.
- [ ] New operations use new keys per contract.
- [ ] Key format, length, and origin are specified.
- [ ] Keys are not used in place of authentication/authorization.
- [ ] Fingerprints cover all business-meaningful fields.
- [ ] Volatile fields follow explicit exclusion rules.
- [ ] Same key/same payload has clear expected replay behavior.
- [ ] Same key/different payload has clear expected conflict behavior.
- [ ] State machine and transitions are documented.
- [ ] Atomic claims are protected by unique constraints or equivalent mechanisms.
- [ ] Claims and internal business writes are atomic per guarantee.
- [ ] Business unique constraints are evaluated for critical invariants.
- [ ] Concurrent requests with the same key yield only one owner.
- [ ] `IN_PROGRESS` requests have timeouts and response policies.
- [ ] `COMPLETED` requests are not re-executed.
- [ ] Replayed responses do not leak sensitive data or headers.
- [ ] Authorization is enforced on replays.
- [ ] Crashes pre-claim, post-claim, post-effect, and post-commit are tested.
- [ ] External side effects use provider keys or reconciliation when needed.
- [ ] Outbox/consumers handle duplicates per contract.
- [ ] Leases include recovery and stale-owner protection when used.
- [ ] TTL, cleanup, and key reuse have boundary tests.
- [ ] Concurrency tests use barriers/latches and independent connections.
- [ ] Tests verify durable state, business effects, and responses.
- [ ] Business concurrency with distinct keys is tested separately.
- [ ] Logs, metrics, and audits support triage without leaking secrets.
- [ ] All expected behaviors trace back to requirements/API contracts.
- [ ] Test failures distinguish duplicate requests, duplicate deliveries, and duplicate business effects.

## Conclusion

Idempotency is reliable only when a system accurately identifies attempts belonging to the same operation and claims processing ownership atomically. Same key and same payload must share an outcome or state; same key with different payload must trigger conflict policy. Unique constraints, transactions, and state machines protect claims and internal data, yet do not create shared transactions with external providers or brokers.

Test design must cover concurrent requests, retries, replays, crashes across every failure window, expired keys, and external side effects. Use barriers or latches to create deterministic contention, real databases with independent connections to verify true constraints, and fault injection to verify recovery. Always assert durable business effects alongside responses; request or delivery counts alone never prove idempotency. Every guarantee must be tied to scope, fingerprints, state transitions, retention, and concrete evidence for traceability.

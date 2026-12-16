# Duplicate Inputs, Lost Updates, and Version Conflicts

Data-processing systems frequently receive concurrent requests, retried requests after timeouts, or simultaneous edits by multiple users to the same record. These situations can produce three categories of bugs that are hard to catch with ordinary sequential tests:

- **Duplicate inputs:** the same operation is submitted or processed multiple times, leading to duplicate records, charges, inventory deductions, or events.
- **Lost updates:** two actors read the same state and then write changes sequentially; the later write accidentally overwrites the earlier write's change.
- **Version conflicts:** an actor submits an update based on stale data while the current data has already been modified by someone else.

These three bug categories are related but not identical. Idempotency and deduplication control repeated operations; concurrency control protects concurrent updates; version checks detect stale data. Test design must accurately model event ordering, initial state, read/write timing, and expected outcomes.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn business rules into test cases with clear inputs, expected results, and traceability. This article explains how to construct tests for duplicate inputs, lost updates, and version conflicts; distinguish protection mechanisms; and verify final data, responses, side effects, and recovery capabilities.

## 1. Failure Model When Multiple Requests Affect the Same Data

A business operation typically follows a sequence: receive request, check conditions, read current data, compute, write data, and emit side effects. If requests run concurrently or are resent, these steps can interleave in different orders.

For example, an account has a balance of 1,000,000 VND. Two requests simultaneously read the balance, each deducting 700,000 VND. If both observe sufficient balance and write new balances based on the old value, the system may permit a total spend of 1,400,000 VND or overwrite one transaction. A test calling each request sequentially might never uncover this bug.

Another example: a client sends an order creation request, the server creates the order successfully, but the response is lost on the network. The client resends the request thinking the first attempt failed. If the server does not recognize duplicate requests, the system may create two orders.

When designing tests, distinguish:

| Category | Question to Answer | Properties to Protect |
|---|---|---|
| Duplicate input | Is the same business intent processed multiple times? | Idempotency, uniqueness, deduplication |
| Lost update | Is one actor's change overwritten by another actor? | Atomic updates, locking, transaction isolation |
| Version conflict | Is the client writing based on an outdated version? | Version checks, optimistic concurrency, conflict responses |

## 2. Duplicate Inputs and Idempotent Processing

Duplicate inputs can arise from client retries, double-clicks by users, message broker redeliveries, resent webhooks, or integration systems transmitting the same event multiple times.

An operation is called **idempotent** when repeating the same intent under defined conditions does not increase business effects beyond the first execution. That does not necessarily mean every call's response must match byte-for-byte. Responses can carry differing metadata such as processing timestamps or flags indicating the request was previously received, provided state and side effects honor the contract.

### 2.1. Distinguishing Idempotency from Uniqueness

- **Uniqueness** ensures a value or key combination does not appear multiple times in data, usually via a unique constraint.
- **Deduplication** identifies an already-processed message or request to avoid reprocessing.
- **Idempotency** is an operation property: repeating the same intent generates no extra business effects.

A unique constraint can prevent two records with the same key, yet fail to guarantee full operation idempotency. For instance, a service might charge a payment provider first and then write the idempotency key to the database. If the database write fails, a retry could charge the customer again. Tests must check all side effects, not merely record counts.

### 2.2. Idempotency Keys

Payment or order creation APIs may require clients to send an idempotency key. The server persists the key alongside the outcome to recognize subsequent calls.

~~~http
POST /payments
Idempotency-Key: pay-intent-7f31
Content-Type: application/json

{
  "orderId": "ORD-204",
  "amount": 250000,
  "currency": "VND"
}
~~~

The contract must specify:

- Key uniqueness scope: system-wide, per account, per tenant, or per endpoint.
- Retention period for keys and outcomes.
- How same key with a different payload is handled.
- How concurrent requests using the same key are coordinated.
- Whether retry responses return the stored result or an in-progress status.
- When the first attempt partially fails, how the next retry is handled.
- Rules for key expiration or reuse.

Do not assume every API uses the same policy. Expected results must come from the endpoint's contract.

### 2.3. Same Key, Same Payload

If the contract states that the same key and same payload represent one intent, resending must reference the same business outcome.

Example tests:

| Test ID | Action | Expected Result |
|---|---|---|
| DUP-KEY-01 | Send valid request first time with key K1 | Create one transaction and save result |
| DUP-KEY-02 | Resend exact request with K1 | Do not create new transaction; return result per replay policy |
| DUP-KEY-03 | Resend multiple times with K1 | Transaction count and side effects still correspond to one intent |

Verify responses, record counts, transaction references, provider call counts, and order states. Do not check HTTP status alone.

### 2.4. Same Key, Different Payload

If the same key is used for two differing payloads, the server needs a clear policy. Many APIs reject because the key is bound to the first request; some systems might return the stored result without processing the subsequent payload. Tests must verify the system does not silently execute a different intent under the same key.

| Test ID | Input | Expected Result |
|---|---|---|
| DUP-KEY-04 | K1 + original payload | Create or start one operation |
| DUP-KEY-05 | K1 + different amount | Reject conflict per contract; do not create second transaction |
| DUP-KEY-06 | K1 + different `orderId` | Reject or handle per published key scope; do not misbind outcome |

If the system compares payloads via hashes, verify canonicalization: whether JSON field order, whitespace, or equivalent representations count as the same payload. The contract must define normalization rules before hashing.

### 2.5. Duplicate Messages and Webhooks

Message brokers may redeliver messages when a consumer processes them without acknowledging, or when connections drop. External providers may also deliver webhooks multiple times.

Tests should verify:

- Receiving the same event ID multiple times creates only one business effect.
- The event is recorded as processed within an appropriate transaction alongside the business update.
- If processing fails before commit, the message can be safely retried.
- If commit succeeds but ack fails, redelivery creates no second side effect.
- Out-of-order events are handled per state machine and version policy.

Do not only mock the consumer calling a repository once. Test with real persistence or broker integration when the properties being proven depend on transactions, uniqueness, or redelivery semantics.

## 3. Lost Updates

A lost update occurs when two actors read the same data version, each computes a change, and writes back based on the same old state. The later write can overwrite the earlier write's modification.

### 3.1. Inventory Quantity Update Example

Initial inventory is 10. Two requests simultaneously read 10:

1. Request A sells 3 items, computing the new value as 7.
2. Request B sells 4 items, also reading old value 10 and computing 6.
3. A writes 7.
4. B writes 6.

The final value is 6, whereas if both transactions are valid, stock should be 3. A's modification has been lost.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: Read stock = 10
    B->>DB: Read stock = 10
    A->>A: Compute 10 - 3 = 7
    B->>B: Compute 10 - 4 = 6
    A->>DB: Write stock = 7
    B->>DB: Write stock = 6
    Note over DB: Final = 6; A's update overwritten
~~~

Sequential tests may run A then B; B reads 7 and writes 3, so the test passes. To catch lost updates, control both requests to read the same state before allowing writes.

### 3.2. Creating Controlled Interleaving

To reproduce the bug:

1. Prepare a record with a known initial value.
2. Launch request A and request B.
3. Synchronize so both finish reading before writes proceed.
4. Allow both to update in a deterministic order.
5. Read back final state from the data source.
6. Compare against business invariants.

Use barriers, latches, test hooks, or transaction coordination in the test environment to establish synchronization points. Do not rely on fixed sleeps as execution timing varies across runs.

### 3.3. Business Invariants to Verify

Examples:

- Inventory is non-negative and reflects total sold quantity.
- Balances do not drop below allowed thresholds after accepted transactions.
- Total coupon uses do not exceed the quota.
- Attempt counters do not lose increments.
- Two people editing a profile concurrently do not lose a validly modified field.

Expected results must be derived from accepted operations and concurrency policies. If a request must be rejected for insufficient stock, the test must verify the rejection response and ensure final state reflects only the remaining transaction.

## 4. Version Conflicts and Optimistic Concurrency

A version conflict occurs when a client reads a record at version V1, another actor updates it to V2, and then the first client sends changes based on V1. If the server accepts blind writes, newer data can be overwritten.

**Optimistic concurrency control** typically attaches a version number, timestamp, or ETag to a record. When updating, the client sends the version it read. The server writes only if the current version still matches.

~~~text
Client A reads record version 4
Client B reads record version 4
Client A updates with expected version 4 -> accepted, current version becomes 5
Client B updates with expected version 4 -> conflict, no overwrite
~~~

### 4.1. Version Column

A record may store:

~~~text
id = 42
name = "Project Alpha"
status = "DRAFT"
version = 4
~~~

Conditional update:

~~~sql
UPDATE projects
SET name = :new_name,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

If updated rows equal 0, either the record does not exist or the version no longer matches. The service should distinguish both cases if required by the contract; do not automatically treat all cases as the same error.

### 4.2. HTTP ETag and If-Match

REST APIs can return an ETag representing the resource version:

~~~http
GET /projects/42
~~~

~~~http
ETag: "v4"
~~~

The client sends a conditional update:

~~~http
PUT /projects/42
If-Match: "v4"
Content-Type: application/json

{
  "name": "Project Alpha - revised",
  "status": "DRAFT"
}
~~~

If the resource has changed and the current ETag is no longer v4, the server typically returns a precondition failed error per HTTP/API contract (often `412`). An API may use status `409` for business conflicts; tests must adhere to the specific contract.

### 4.3. Never Blindly Overwrite on Version Conflict

When a conflict is detected, the system may:

- Reject the update and return new version info.
- Return the current representation so the client can compare and merge.
- Require the client to reload and submit a new operation.
- Apply automatic merging if business rules permit.

Do not infinitely auto-retry the same payload with the old version. If the client reloads the fresh version and reapplies its intent, that constitutes a new operation requiring verification against merge rules and update permissions.

## 5. Pessimistic Locking vs. Optimistic Locking

Both mechanisms aim to reduce conflicts but exhibit different behavior.

| Mechanism | How It Works | Test Focus |
|---|---|---|
| Optimistic locking | Reads version; writes only if version unchanged | One update succeeds; stale-version update is rejected |
| Pessimistic locking | Locks data for the transaction duration | Second request waits, times out, or is rejected per lock policy |
| Atomic conditional update | Updates via a single conditional statement | Condition evaluated atomically with write; no read-then-write gap |
| Serializable transaction | Database ensures outcome matches a serial order | Conflicting transactions may abort and need proper retry |

No single mechanism fits every situation. Optimistic locking fits when conflicts are rare and clients can handle conflicts. Pessimistic locking suits high contention or operations needing serialization, but requires testing deadlocks and lock hold times.

Tests must run on supported database engines and isolation levels. Fake repositories generally cannot prove real lock semantics or transaction isolation.

## 6. Transactions and Side-Effect Boundaries

An operation may update a database and then emit a message or call a payment service. If steps are poorly coordinated, the system can persist data without emitting events, or emit events despite transaction rollback.

### 6.1. Updating Database and Emitting Messages

Example service confirming an order:

1. Update order status to `CONFIRMED`.
2. Emit `OrderConfirmed` event.

If the database commits while publishing fails, the system enters a confirmed state unknown to consumers. If publishing occurs first and the database rolls back, consumers may process an event lacking committed state.

Tests may need to verify transactional outbox or an equivalent mechanism:

- Status update and outbox write occur in the same transaction.
- Worker publishes outbox events.
- If publish fails, the event remains for retry.
- If publish succeeds but marking the outbox fails, retries do not produce duplicate business effects at consumers.

### 6.2. Do Not Assume End-to-End Exactly-Once

In many distributed systems, messages may be delivered at least once and consumers must be idempotent. A broker may offer strong guarantees within a bounded scope, yet that does not automatically give the full database, broker, and provider flow a single side effect.

Test design should define:

- Scope of the guarantee: producer, broker, consumer, or full business flow.
- Commit points for each component.
- Failure windows between commit and acknowledgement.
- Deduplication keys and retention limits.
- Reconciliation procedures when state diverges.

## 7. Designing Tests for Duplicate Inputs

A duplicate test must specify business intent, request identifiers, submission order, initial state, and side effects to check.

### 7.1. Scenario Matrix

| Test ID | Scenario | Expected Result |
|---|---|---|
| DUP-01 | Send a valid request | One business operation created |
| DUP-02 | Resend same request and same key after success | No extra operation created; return result per replay policy |
| DUP-03 | Two concurrent requests with same key | Only one operation committed |
| DUP-04 | Same key with different payload | Conflict or response per contract; second payload not executed |
| DUP-05 | First request times out at client, server committed; client retries | No second side effect created |
| DUP-06 | First request fails before commit then retries | Can reprocess per retry policy; no partial state left |
| DUP-07 | Webhook/event ID delivered repeatedly | One business effect applied |
| DUP-08 | Key expires and is reused | Behavior per published key expiration and scope rules |

### 7.2. Multi-Layer Verification

For each scenario, check:

- Responses from initial and retried calls.
- Count of created business records.
- Count of transactions or payment references.
- Count of provider calls or emitted messages.
- Final object state.
- Deduplication/idempotency records.
- Logs and correlation IDs linking calls.

Identical responses alone do not prove idempotency if side effects occurred twice.

## 8. Designing Tests for Lost Updates

Lost-update tests require controlled concurrency. Data must be chosen so two independent changes are each meaningful and the final outcome can be computed.

### 8.1. Example: Updating Two Different Fields

A profile has two fields: address and phone number. User A updates address; user B updates phone number. If both send the whole object from the same snapshot and the server overwrites the entire record, the later write can erase the earlier change.

Test:

1. Create profile version 1 with address A0 and phone P0.
2. A and B both read version 1.
3. A sends address A1.
4. B sends phone P1 based on the old snapshot.
5. Verify policy: server merges by field, or rejects B due to version conflict.

Do not assume the server must merge. If the API uses optimistic locking, the correct result may be A succeeding, B receiving a conflict, and data retaining address A1 and phone P0. The client then reloads and reapplies P1 in a new request if both are desired.

### 8.2. Counter or Balance Example

If requirements state a counter increments by 1 per accepted event, sending N concurrent operations must raise the value by N. If some operations are rejected due to quota limits, the expected value must reflect the exact count of committed operations.

For financial accounts, do not inspect only the final balance. Reconcile the transaction ledger, total debits/credits, and overdraft invariants. A seemingly valid final value can still mask a lost transaction in the ledger.

### 8.3. Test Matrix

| Test ID | Concurrency Condition | Expected Result |
|---|---|---|
| LOST-01 | Two requests increment counter concurrently | Counter increases by exact count of accepted operations |
| LOST-02 | Two requests deduct stock exceeding available total | Only valid quantity accepted; stock non-negative |
| LOST-03 | Two users edit different fields on same snapshot | Merge or conflict per update contract; no silent loss |
| LOST-04 | Two requests update the same field | Last-write-wins, conflict, or serialization enforced explicitly |
| LOST-05 | One transaction rolls back after holding a lock | No partial update or indefinitely held lock remains |

## 9. Designing Tests for Version Conflicts

Version-conflict tests must verify the read version, the version sent on update, responses, and post-conflict data.

### 9.1. Basic Cases

| Test ID | Action | Expected Result |
|---|---|---|
| VER-01 | GET record version 4; PUT with version 4 with no changes | Update succeeds; version increments to 5 |
| VER-02 | GET version 4; another actor updates to 5; PUT with version 4 | Conflict rejected; version 5 data not overwritten |
| VER-03 | PUT omitting version/`If-Match` when contract requires it | Precondition rejected |
| VER-04 | PUT with version higher than current version | Rejected; does not fabricate future versions |
| VER-05 | PUT with malformed ETag or another resource's ETag | Rejected per contract; no accidental update |
| VER-06 | Client reloads version 5 and sends new update | Succeeds if current conditions remain valid |

### 9.2. Verifying Proper Version Increments

Versions usually increment upon a successful business update. Clarify:

- Does it increment on a no-op update?
- Does it increment when only metadata updates?
- Does it increment when an operation rolls back?
- Does it increment per row or per aggregate?
- Does delete-and-recreate reset version or assign a new identifier?

Tests must follow the persistence contract. Do not assume every database row version increments across all operation types.

### 9.3. The ABA Problem

Some systems compare only current data values. Data may change from A to B and back to A; an old client sees A and assumes no change happened. Version counters or ETags distinguish two states sharing the same value but having different update histories.

Tests can:

1. Client A reads value A at version 1.
2. Client B changes A to B, version 2.
3. Client C changes B back to A, version 3.
4. Client A submits update with version 1.
5. Verify the server detects the conflict even though the current value equals A again.

Test ABA only if the versioning mechanism or concurrency requirements guard against this case.

## 10. Combining Duplicate Inputs, Lost Updates, and Version Conflicts

All three bug categories can appear in the same flow. For example, a client sends an update, the server commits but loses the response; the client retries with the old version. If the server checks only the version without recognizing the idempotency key, the retry may receive a conflict even though the initial operation succeeded; if the server bypasses version checks on replay, it might overwrite a newer update.

The contract must define precedence:

- Identify already-processed requests via idempotency key.
- Verify the retry payload matches the original request.
- Return the stored result for the same intent.
- Apply version preconditions only to new operations.
- Do not repeat side effects.

Example tests:

| Test ID | Action Sequence | Expected Result |
|---|---|---|
| MIX-01 | Update version 4 with key K; server commits version 5 but response lost; retry same key K and payload | Replay committed outcome; do not increment version or fire side effects again |
| MIX-02 | Update version 4 with key K; another actor updates version 5; retry key K with different payload | Reject key reuse/payload mismatch; do not overwrite version 5 |
| MIX-03 | Two distinct keys concurrently update version 4 | One update succeeds; the other conflicts or serializes per contract |

## 11. Transactions, Isolation, and Testing on a Real Database

Test doubles rarely suffice to prove lost-update prevention or version checks work on the real database engine. Integration tests are required with the same database type, schema, unique constraints, and isolation levels supported by the application.

Different isolation levels produce different behaviors. For instance, in some `READ COMMITTED` configurations, two transactions can read the same value and overwrite each other if the application executes read-compute-write without locking or version checks. `SERIALIZABLE` may abort one transaction to preserve serializability, requiring the application to handle serialization failures properly.

Tests should record:

- Database engine and version.
- Isolation level.
- Relevant indexes and constraints.
- Transaction boundaries.
- Synchronization method between workers.
- Commit/rollback order.
- Retry policy on deadlock or serialization failure.

Do not conclude concurrency correctness from a single passing run. Repeat runs with controlled barriers, verify invariants each time, and retain logs detailed enough to analyze interleaving.

## 12. Data and Evidence to Capture

For concurrency tests, isolated requests/responses are rarely enough. Traces are needed to reconstruct read/write ordering.

| Evidence | Purpose |
|---|---|
| Initial state / fixture ID | Know starting data |
| Request ID and idempotency key | Identify repeated requests |
| Actor / client ID | Know which actor performed each action |
| Version / ETag | Determine read and written versions |
| Start/end timestamps | Aid timeline reconstruction |
| Read/write event logs | Determine interleaving |
| Transaction ID | Link database operations |
| Message/event ID | Detect duplicates or redelivery |
| Final database state | Verify final invariants |
| External side-effect references | Verify no duplicate charges/notifications |

Clock timestamps may lack precision to order operations occurring closely together or across machines. When needed, use sequence numbers, trace spans, or test barriers to record causal ordering.

## 13. Test Design Process

1. **Define invariants:** explicitly state what must never happen, e.g., one intent creates only one transaction.
2. **Identify keys:** request ID, idempotency key, event ID, or version.
3. **Define initial state:** records, versions, balances, stock, history, and existing side effects.
4. **Design execution order:** sequential, retries, concurrent, interleaved reads/writes, or redeliveries.
5. **Select protection mechanisms:** uniqueness, deduplication, atomic updates, locks, or optimistic version checks.
6. **Place sync points:** use barriers/latches or hooks to reproduce race conditions.
7. **Determine responses:** success, replay, conflict, precondition failed, retryable error, or reject.
8. **Verify final state:** data, versions, ledgers, messages, and side effects.
9. **Run controlled repetitions:** verify test stability without relying on random timing.
10. **Traceability:** link tests to requirements, API contracts, invariants, and concurrency mechanisms.

### 13.1. Review Checklist

- Through which key is the same intent identified?
- How is the same key with a different payload handled?
- Do concurrent requests with the same key produce exactly one operation?
- Can retries after timeouts repeat side effects?
- Do two actors reading the same version and writing cause lost updates?
- Does version increment cleanly on commit and stay unchanged on rollback?
- Do clients using stale versions receive conflicts per contract?
- Do conflicts leave partial data or side effects behind?
- Have transactions, locks, and isolation been tested on a real engine?
- Do tests control interleaving with barriers instead of sleeps?
- Are invariants verified on final data and ledgers/events?
- Are request IDs, versions, transaction IDs, and timelines saved for reproduction?

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only retry request responses | Misses duplicate transactions or side effects | Verify data and external effects |
| Concluding idempotency solely from unique constraints | Out-of-database side effects can still repeat | Verify full flow and commit points |
| Testing concurrency only by firing requests close together | Does not guarantee hitting the race window | Use controlled barriers or test hooks |
| Checking only final state without a ledger | Can miss lost or duplicate entries | Reconcile ledger and events |
| Using last-write-wins without a requirement | Silent loss of edits | Lock down conflict/merge policy |
| Auto-retrying updates with stale versions | Overwrites newer data or repeats side effects | Reload, merge, and send a new operation per contract |
| Treating 409 and 412 as always equivalent | Client mishandles conflict types | Verify API status and error schemas |
| Mocking databases to prove locking | Misses real engine semantics | Run integration tests on an appropriate database |
| Using fixed sleeps for interleaving | Flaky and hard-to-reproduce tests | Use barriers/latches and event coordination |
| Skipping rollback verification | Partial data after errors | Verify atomicity and cleanup |

## 15. Conclusion

Duplicate inputs, lost updates, and version conflicts represent distinct concurrency problems. Idempotency keys and deduplication help process repeated requests or messages safely. Atomic updates, transactions, locking, and optimistic concurrency protect changes when multiple actors write concurrently. Versions or ETags detect when clients update from stale data.

Test design must specify exact initial states, request identifiers, versions, read/write sequences, and side effects to protect. Construct controlled interleavings, verify invariants on final data, check conflict responses, and execute transaction/locking-dependent cases against a real database. When every test has clear expected results, evidence, and links to requirements, teams can uncover concurrency flaws and prevent regressions reliably.

# Duplicate Inputs, Lost Updates, and Version Conflicts

A data system may receive the same request multiple times, or multiple users may simultaneously read and update the same record. Without rules for identification and contention control, the system can create duplicate records, overwrite someone else's changes, miscalculate inventory deductions, or persist a state that violates business rules.

Three common scenarios must be distinguished when designing tests:

- **Duplicate inputs:** the same data or intent is submitted multiple times, creating the risk of duplicate records or side effects.
- **Lost updates:** two transactions read the same old value and write separate results; the later write can erase the earlier write's effect.
- **Version conflicts:** a client submits changes based on an outdated data version; the system must detect this and require handling per rules.

These bugs can occur individually or in combination. For example, an order creation request might be submitted twice concurrently while two workers update stock quantities simultaneously. Test design must model initial data, execution schedules, contention conditions, expected results, and invariants that must hold across all transactions.

## 1. Why Are Duplicate Inputs and Data Conflicts Dangerous?

In multi-user or multi-worker applications, duplicate submissions or concurrent updates to the same record are normal. Networks time out, users open multiple tabs, message brokers redeliver messages, and processes run in parallel.

If the system assumes every request arrives once and all updates execute sequentially, race conditions will produce hard-to-reproduce defects.

Examples:

- A user clicks the create order button twice, creating two identical orders.
- Two workers process the same restock message, adding inventory twice.
- Two staff members edit the same profile; the later save overwrites the earlier change.
- Two transactions book the last remaining slot simultaneously and both succeed.
- A client submits an update based on an old version, wiping out the latest edit.
- An import file has two rows with the same reference code, creating two records for the same business entity.

Consequences extend beyond duplicate or wrong data. They can lead to double payments, duplicate notifications, inaccurate reports, authorization breaches, or failed reconciliations.

## 2. Classifying Duplicate Inputs

Not every pair of requests with identical payloads is a duplicate. Before writing tests, determine whether the system identifies duplicates by intent, identifier, or business rules.

| Type | Description | Example | Test Design Question |
|---|---|---|---|
| Retry of same operation | Same intent resent | Payment POST after timeout | Is only a single effect created? |
| Duplicate business identifier | Two requests with same external reference | Two orders with same code from source system | Is there a uniqueness constraint? |
| Duplicate rows within a batch | A file has the same key on multiple lines | CSV repeats an employee code | Reject, skip, or merge per which rule? |
| Duplicate across batches | A record was imported previously | Re-running an import file | Does it create a new record? |
| Redelivered message | Same event received multiple times by consumer | `OrderCreated` event redelivered | Does consumer apply the effect twice? |
| Same payload, new intent | Two independent operations with identical data | Two orders with same product and quantity | Are they mistakenly merged? |
| Duplicate after normalization | Different representations, same normalized key | Emails differing by case | Are normalization rules applied consistently? |

### 2.1. Same Payload Does Not Necessarily Mean Same Intent

Two users may validly create two identical orders. If the system deduplicates solely on payload content, it might mistakenly drop a legitimate new operation.

Conversely, the same intent may arrive with different request IDs due to client retries. If the server compares only request IDs, it may miss the retry.

Therefore, identify the logical operation's identifier, such as:

- Idempotency key.
- External reference provided by the source system.
- Business key like order code or transaction code.
- Event ID inside a message.
- Natural key after normalization.

Each identifier type has a different scope and lifetime. Do not replace them with a generic payload comparison rule.

### 2.2. Duplicates Due to Data Normalization

Some values differ in representation but are business-equivalent:

- Emails may be case-insensitive per system policy.
- Customer codes may trim leading/trailing spaces.
- Phone numbers may be normalized to an international format.
- Unicode strings may have multiple equivalent compositions.
- Datetimes may represent the same instant across different timezones.

Tests must verify normalization rules before checking uniqueness. Do not assume every field should be lowercased or stripped of diacritics; normalization rules must come from the contract.

## 3. What Is a Lost Update?

A lost update occurs when two transactions read the same data version, compute separate changes, and write back. One transaction can overwrite the other's result even though both executed successfully.

Suppose initial stock is 10:

1. Transaction A reads stock 10.
2. Transaction B also reads stock 10.
3. A sells 2 items and writes stock 8.
4. B sells 3 items based on its read value of 10 and writes stock 7.

The final result is 7, whereas correct stock should be 5. A's update was lost.

~~~text
Time         Transaction A           Transaction B           Stored Stock
T0           -                       -                       10
T1           READ -> 10              -                       10
T2           -                       READ -> 10              10
T3           Compute 10 - 2 = 8      -                       10
T4           WRITE 8                 -                       8
T5           -                       Compute 10 - 3 = 7      8
T6           -                       WRITE 7                 7

Actual result:   7
Expected result: 5
~~~

The bug does not necessarily fail requests. Both responses can return success while the final state is wrong. Thus, tests checking only HTTP 200 or API call counts are insufficient.

### 3.1. Lost Update vs. Duplicate Request

A duplicate request is one operation executed multiple times. A lost update involves two or more distinct operations concurrently writing based on stale data.

For example:

- Sending the same request to add 5 units twice may be a duplicate.
- One person adding 5 units and another deducting 3 units are two valid operations; if their results overwrite each other, that is a lost update.

A system may handle duplicates via idempotency keys yet still suffer lost updates if versions are unchecked. Conversely, optimistic locking can catch stale-version writes without automatically blocking a logical operation resent with a new key.

### 3.2. Lost Update and Write Skew

Write skew is another anomaly: two transactions read the same dataset and then update different records, yet the combined result violates an invariant.

For example, a rule requires at least one doctor on duty:

- A sees doctor B is on duty, then updates A's status to off duty.
- B sees doctor A is on duty, then updates B's status to off duty.
- The two transactions write separate records so they may not overwrite the same row.
- The final state leaves nobody on duty.

This is not a lost update on the same field. Tests must verify invariants at the dataset level and check appropriate protection mechanisms, such as locking a shared coordination resource or stronger isolation.

## 4. What Is a Version Conflict?

A version conflict occurs when a client reads data at version V, another client updates it to a newer version, yet the first client sends changes based on the old version.

Customer profile example:

1. Staff A reads profile version 12.
2. Staff B also reads version 12.
3. B changes the phone number and saves as version 13.
4. A changes the address but sends the update with version 12.

If the server accepts A's update without checking version, B's data may be overwritten. If the server checks version, it detects the data has changed and returns a conflict so A can reload, compare, or merge.

### 4.1. How Versions Can Be Represented

Common approaches:

- Incrementing integer in a `version` column.
- Server-managed timestamp or revision number.
- ETag representing a resource representation.
- Sequence number or generation ID.
- Version token within an API contract.

Versions must change under consistent rules. Timestamps can be inadequate if resolution is low or two updates happen closely together; incrementing integers or revision tokens are usually easier to compare.

### 4.2. Optimistic Concurrency Control

Optimistic concurrency control (OCC) assumes conflicts occur infrequently. Clients read data with its version, modify locally, and submit updates along with the read version. The server accepts only if the current version still matches.

SQL example:

~~~sql
UPDATE inventory
SET quantity = 8,
    version = version + 1
WHERE sku = 'SKU-01'
  AND version = 12;
~~~

If one row updates, the request wrote successfully against the expected version. If zero rows update, either the version changed or the record no longer exists; the API must distinguish these cases per contract.

OCC is often used for profiles, documents, configs, or data with relatively low contention. Tests must verify both success cases and stale-version cases.

### 4.3. Pessimistic Locking

Pessimistic locking assumes contention is likely and locks resources so competing transactions must wait or cannot update concurrently.

Example inside a transaction:

~~~sql
BEGIN;

SELECT quantity
FROM inventory
WHERE sku = 'SKU-01'
FOR UPDATE;

UPDATE inventory
SET quantity = quantity - 2
WHERE sku = 'SKU-01';

COMMIT;
~~~

Row locking serializes updates on the record per database semantics. This fits high-contention inventory or balances, but requires testing wait times, deadlocks, timeouts, and recovery.

Do not write tests asserting the system must use one specific lock type if the contract requires only the invariant. Integration tests should verify observable outcomes; testing internal mechanisms is needed only when required by architecture or operational constraints.

## 5. Detecting Conflicts Through Versions

### 5.1. Version Column

Client reads:

~~~json
{
  "id": "profile-42",
  "displayName": "An",
  "version": 12
}
~~~

Client sends update:

~~~http
PUT /profiles/profile-42
Content-Type: application/json

{
  "displayName": "An Nguyen",
  "version": 12
}
~~~

If the current version is still 12, the server updates and increments to 13. If the version is already 13, the server rejects writing on stale data.

### 5.2. ETag and If-Match

HTTP APIs can use ETag to represent a resource's version:

~~~http
GET /profiles/profile-42
~~~

Response:

~~~http
HTTP/1.1 200 OK
ETag: "profile-v12"
Content-Type: application/json

{"id":"profile-42","displayName":"An"}
~~~

When updating, the client sends the precondition:

~~~http
PUT /profiles/profile-42
If-Match: "profile-v12"
Content-Type: application/json

{"id":"profile-42","displayName":"An Nguyen"}
~~~

If the representation changed and the ETag no longer matches, the server can return `412 Precondition Failed`. This indicates the update condition no longer holds.

An API may also use `409 Conflict` for business or version conflicts per its own contract. Tests must rely on published status codes and error bodies rather than assuming every conflict uses the same code.

### 5.3. Distinguishing 409 and 412

| Code | Common Meaning | Test Example |
|---|---|---|
| 409 Conflict | Request cannot complete due to current resource state or business conflict | Creating an object with an already-existing business key |
| 412 Precondition Failed | Request precondition such as `If-Match` is unmet | Updating a resource with a stale ETag |

APIs may define specific details differently. Tests should verify status, error code, current version details if permitted in the response, and that no unintended changes occurred.

## 6. Unique Constraints to Guard Against Duplicate Data

Duplicate checks solely at the application layer can be insufficient. Two concurrent requests can both check "does not exist yet" before either writes data.

Example:

1. Request A checks `external_order_id = EXT-100`, not found.
2. Request B also checks `EXT-100`, not found.
3. A inserts.
4. B inserts.

Without a unique constraint, both can create duplicate records.

### 6.1. Unique Constraints as the Final Line of Defense

A constraint can be defined as:

~~~sql
CREATE UNIQUE INDEX uq_orders_external_ref
ON orders (tenant_id, external_order_id);
~~~

The scope in this example is tenant plus external reference. Pick the right keys per business rules. If external reference is unique only per merchant, do not place a system-wide constraint or omit tenant from the key.

### 6.2. Testing Unique Constraints Under Concurrent Load

Tests should send two requests with the same business key concurrently, then verify:

- Only one record is created.
- The other request receives a conflict error or existing outcome per contract.
- No extra side effects execute twice.
- No partial records remain.
- A request in another tenant with the same external reference is still permitted if scope dictates.

Do not test only twice sequentially. Sequential tests can pass even while race conditions exist.

### 6.3. Unique Constraints and Idempotency Keys Solve Different Goals

Idempotency keys recognize retries of the same logical operation. Business unique constraints protect data uniqueness according to business rules.

For instance, two requests might have different idempotency keys but the same `external_order_id`. Idempotency does not merge them because keys differ; the unique constraint still prevents creating two orders with the same external reference.

Conversely, two retries with the same idempotency key but different external references must be handled per key mismatch rules. Both mechanisms should be tested separately and in combined scenarios.

## 7. Transaction Isolation and Anomalies to Know

Transaction isolation defines the degree to which one transaction sees changes from another. Isolation levels and exact behavior depend on the database engine, configuration, and statement types.

Common phenomena:

| Phenomenon | Description | Risk |
|---|---|---|
| Dirty read | Reading uncommitted data from another transaction | Relying on data that may roll back |
| Non-repeatable read | Reading the same row twice in a transaction and receiving different values | Decisions made on an unstable snapshot |
| Phantom read | Re-running a predicate query yields a changed set of rows | Set-level invariants may be broken |
| Lost update | Overwriting another transaction's change | Lost modifications |
| Write skew | Transactions update different rows based on the same stale assumption | Overall invariant violated |
| Serialization failure | Database detects an unserializable execution schedule | Transaction must retry or report error |

### 7.1. Do Not Infer Isolation Solely from Level Names

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` have differing semantics across database systems. Some databases use snapshot isolation; some lock rows or predicates differently.

When designing tests:

- Identify the database engine and isolation used in the target environment.
- Read relevant transaction contracts or configurations.
- Build an explicit execution schedule triggering the scenario.
- Verify final state and invariants.
- Do not assume an isolation level automatically blocks all write skew or lost updates.

### 7.2. Serialization Failures Are Not Necessarily Product Bugs

Under strict isolation, the database may intentionally abort a transaction to prevent unsafe schedules. If the contract permits transaction retries, the application must retry the entire unit of work with fresh data.

Tests need to distinguish:

- Database rejecting a transaction as a protective measure.
- Application retrying properly.
- Application returning an understandable error when unable to retry.
- No out-of-transaction side effects duplicated during retry.

### 7.3. Deadlocks and Lock Timeouts

Two transactions may lock resources in opposite orders and wait on each other. The database typically picks a victim transaction or raises a timeout error.

Tests should:

- Create a controlled locking schedule.
- Determine which transactions may roll back.
- Verify transactions are retried or return errors per contract.
- Check data after rollback.
- Verify out-of-database side effects are not repeated.
- Log transaction IDs and error codes for investigation.

Do not use fixed sleeps to attempt creating deadlocks. Use barriers or hooks at lock acquisition points to build a reproducible schedule.

## 8. Designing Oracles for Data and Transactions

Oracles must check what the system guarantees, not just individual request responses.

Oracle categories:

- **Uniqueness:** record count per business key does not exceed rules.
- **Conservation:** total quantities or balances change strictly per committed transactions.
- **Version monotonicity:** versions increase per rules and never regress.
- **No lost updates:** every accepted operation takes effect in the final state or explicitly reports a conflict.
- **Atomicity:** successful transactions include all changes; rolled-back transactions leave no partial changes.
- **Isolation:** callers or transactions do not read/write out-of-scope data.
- **Auditability:** history shows who changed what, which version, and what outcome occurred.

### 8.1. Checking Final State with an Independent Model

For inventory, maintain a test ledger:

~~~text
Opening stock:              20
Committed restocks:         +8
Committed shipments:        -5
Committed release holds:    +2
Expected stock:             25
~~~

After running concurrent transactions, read state from an authoritative data source and compare against the ledger. Do not count rejected or rolled-back requests as committed transactions.

### 8.2. Checking Every Request

For each request, record:

- Request ID and actor.
- Business key or operation ID.
- Initial version read.
- Version sent on update.
- Response and error code.
- Transaction commit or rollback.
- Emitted side effects.

From that data, classify requests as succeeded, conflicted, duplicated, retried, or environment error. Do not conclude a request was lost solely from final state without knowing whether the contract allows conflict rejections.

## 9. Designing Tests for Duplicate Inputs

A basic matrix should cover:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| DUP-01 | New key | Non-existent business key | Creates exactly one record |
| DUP-02 | Same key, same payload | Resend request | Does not create second record or side effect |
| DUP-03 | Same key, different payload | Modify business field | Conflict or mismatch error per contract |
| DUP-04 | New key, existing business key | Different idempotency key but duplicate external ref | Business constraint prevents duplicate record |
| DUP-05 | Same payload, new key | Two independent intents | Processed per contract; not merged merely for identical payload |
| DUP-06 | Two concurrent requests | Same business key | Only one record or clear conflict result |
| DUP-07 | Duplicate within one file | Two rows with same key | Rejected, skipped, or handled per import rules |
| DUP-08 | Duplicate across two imports | Re-run file | Does not create duplicates outside policy |
| DUP-09 | Normalization | Different spelling, same normalized key | Handled per canonicalization rules |
| DUP-10 | Different tenant | Same key in another scope | Isolated per tenant |

### 9.1. Example Duplicate Import Test

Suppose each employee has a unique `employee_code` within a company.

| Field | Content |
|---|---|
| Test ID | TC-DUP-IMPORT-001 |
| Requirement | REQ-IMPORT-UNIQUE-01 |
| Preconditions | Company `C-01` already has `employee_code` `E-100` |
| Input | File containing two rows for `E-200` and one row for existing `E-100` |
| Action | Import file |
| Expected | Outcome per policy: reject whole batch, skip duplicates, or report row-level errors |
| Invariant | Each `employee_code` has at most one employee in `C-01` |
| Oracle | Employee table, import report, and audit |

Importantly, the import policy must be confirmed beforehand. A system may process atomically per batch or allow partial success; expected results differ accordingly.

## 10. Designing Tests for Lost Updates

To reproduce a lost update, get two transactions to read the same version before either writes. Running two requests back-to-back lets the second read the fresh value and fails to create contention.

### 10.1. Controlled Execution Schedule

Example of two users editing a profile concurrently:

~~~text
Setup: profile version=5, address="A", phone="111"

Client A                  Client B                  Server
GET profile               GET profile               returns version 5 to both
Edit address="B"          Edit phone="222"
PUT version=5             -                         A accepted, version=6
-                         PUT version=5             B gets conflict
GET latest                -                         returns version=6
Merge changes             -                         if policy permits
PUT version=6             -                         version=7

Result: address="B", phone="222"
~~~

Without version checking or proper locking, B's request could write a stale representation and wipe out A's address change.

### 10.2. Sample Test Case: Optimistic Locking

| Field | Content |
|---|---|
| Test ID | TC-CONC-OPT-001 |
| Requirement | REQ-DATA-VERSION-01 |
| Preconditions | Profile exists at version 5 |
| Input | Two clients both read version 5; A changes address, B changes phone |
| Action | A updates first; B sends update with version 5 afterward |
| Expected A | Succeeds; version increments to 6 |
| Expected B | Conflict per contract; does not overwrite A's data |
| Invariant | A's edit remains intact; B does not get a false success |
| Oracle | Resource representation, version, audit, and response |

This test must clarify whether B's update is rejected entirely or if the system performs field-level merging. Do not assume merging unless specified in the contract.

### 10.3. Sample Test Case: Concurrent Quantity Updates

Suppose initial stock is 10, and two requests attempt to ship 2 and 3 units respectively.

| Field | Content |
|---|---|
| Test ID | TC-CONC-LOST-002 |
| Requirement | REQ-INVENTORY-CONSISTENCY-02 |
| Preconditions | `SKU-01` has quantity 10 |
| Input | Two requests shipping 2 and 3 units |
| Action | Synchronize so both read initial state before updating |
| Expected | If both accepted, stock is 5; if one conflicts, stock reflects only the committed request |
| Invariant | No accepted transaction lost; quantity non-negative |
| Oracle | Inventory ledger, quantity, version, and responses |

If the API uses optimistic locking, one request may conflict. If the contract auto-retries the transaction after reloading, both may succeed and the final stock must be 5. Tests must follow published policy.

## 11. Testing Version Conflicts at the API Layer

An API with version checks must define:

- Whether version lives in the body, header, or ETag.
- Which version the client must send.
- Error code when version is no longer current.
- Whether the response returns the new version or current resource.
- Whether clients may auto-merge or must prompt users to resolve.
- Whether there is a retry limit under repeated conflicts.

### 11.1. Testing Current Version

Send an update with the latest version. Expected: update succeeds, version changes per contract, and audit reflects the change.

### 11.2. Testing Stale Version

Send an update with an old version after another client committed. Expected: conflict, newer changes are not overwritten, and forbidden side effects are not emitted.

### 11.3. Testing Future or Invalid Version

Send a version higher than current, missing version, null, wrong type, or malformed token. Expected behavior must follow validation contracts. Data must not be updated merely because version checks were skipped when the field was missing.

### 11.4. Testing Deleted Resources

Client reads version 5, then the resource is deleted. Client sends an update with version 5. Server must return an appropriate response such as `404` or conflict per contract; it must not accidentally recreate the resource if the endpoint does not support upsert.

## 12. Testing Conflicts During Data Merging

Some applications support automatic merging of changes. Distinguish field-level merging from full-resource replacement.

Example:

- Client A edits address.
- Client B edits phone number.
- Both edits affect independent fields.

The system may merge both if the contract specifies it. However, if A and B both edit address, a resolution policy is needed—such as last-write-wins, version priority, user selection, or domain-specific merge.

### 12.1. Merge Matrix

| Client A | Client B | Outcome to Determine |
|---|---|---|
| Edits field A | Edits field B | Mergeable if fields are independent |
| Edits same field, same value | May yield same result, though audit/version still follows contract |
| Edits same field, different values | Conflict or published priority policy |
| Deletes resource | Edits resource | Conflict or behavior per deletion rules |
| Edits resource | Deletes resource | Conflict or tombstone policy |
| Modifies parent field | Modifies child field | Requires explicit merge rules |

### 12.2. Do Not Arbitrarily Use Timestamps as the Winner

Timestamp-based last-write-wins can fail when client clocks skew, time resolution is coarse, or two operations share identical timestamps. If timestamps are used, specify time source, tie-breakers, and clock-skew handling.

Tests should generate two updates with equal timestamps, differing timezones, out-of-order arrivals, and skewed client clocks if the system supports those scenarios.

## 13. Testing Invariants Across Multiple Records

Not all conflicts occur on the same row. A rule may depend on multiple records or aggregated data.

Examples:

- Total confirmed seats do not exceed capacity.
- Total budget allocations do not exceed approved budget.
- A person has at most one primary login session per policy.
- A shift always has at least one staff member on duty.
- An order does not have two active payments.

### 13.1. Write Skew in On-Duty Scheduling

Suppose two staff members A and B exist, and the invariant requires at least one person in `ON_DUTY` state.

Two transactions both read that A and B are on duty:

- Transaction A sets A to `OFF_DUTY`.
- Transaction B sets B to `OFF_DUTY`.

Because the two transactions update separate rows, some isolation levels allow both to commit. The final state violates the invariant.

Tests must verify the invariant across the entire staff set after both transactions finish. If the contract requires someone always on duty, both requests returning success is a bug even though no same-row lost update occurred.

### 13.2. Protecting Aggregate Invariants

Depending on architecture, systems may:

- Lock a row representing the shared resource.
- Use sufficiently strong transaction isolation.
- Use constraints or triggers if expressible.
- Use a single coordinator service.
- Design commands to check and update atomically.

Tests must verify the invariant and conflict behavior without mandating a specific internal technique if the design permits multiple implementations.

## 14. Testing Retries After Conflicts

When the server rejects an update due to a stale version, the client can reload fresh data, merge changes, and resubmit. Retries must use the new version and avoid repeating side effects.

Workflow may be:

1. Client A reads version 8.
2. Client B reads version 8.
3. B updates successfully to version 9.
4. A submits version 8 and receives a conflict.
5. A loads version 9.
6. A merges changes per rules.
7. A submits update with version 9.
8. Server accepts and increments to version 10 unless another update intervenes.

### 14.1. Never Blindly Retry the Old Payload

If a client merely resends the old payload without reading the new version, the request may conflict indefinitely or overwrite data if the server skips version checks.

Tests should verify:

- Client recognizes the conflict.
- Client fetches the latest state.
- Merge preserves necessary edits.
- Retry uses the current version.
- On further conflicts, client respects retry limits.
- No duplicate side effects occur during retries.

### 14.2. Transaction Retries Differ from Request Retries

Database serialization failures usually require retrying the entire transaction against a fresh snapshot. Retrying only a single `UPDATE` statement is insufficient if business decisions were calculated from earlier reads.

Tests should simulate serialization failures and verify the application re-runs the entire business unit of work or returns an actionable error. If the transaction sends emails or calls external providers, those side effects must not blindly execute again.

## 15. Designing Reproducible Concurrency Tests

Concurrency bugs depend on execution schedules. Tests need enough ordering control to create contention conditions deterministically.

### 15.1. Use Barriers Instead of Sleeps

Barriers allow two workers to wait at a point and then proceed together. You can place a barrier after both read the version or after both check the business key.

Fixed sleeps do not guarantee two requests pass through the same point together. Timing depends on CPU, network, CI environment, and background load; tests may pass or fail randomly.

### 15.2. Use Hooks at Key Boundaries

In test environments, hooks can be inserted:

- After `SELECT` but before `UPDATE`.
- After checking business key but before `INSERT`.
- After creating idempotency record but before side effect.
- Before commit.
- After commit but before response.

Hooks should exist only in test seams or controlled test harnesses. Do not leave arbitrary transaction-pausing mechanisms on production endpoints.

### 15.3. Recording Execution Schedules

When a test fails, record:

- Each worker's ID.
- Request or transaction ID.
- Timestamps crossing each barrier.
- Read version and written version.
- Relevant SQL or operations if collectible.
- Responses and database errors.
- Final state and audit.

This data enables reproducing the exact sequence rather than guessing.

### 15.4. Repetition and Stability Checks

A concurrency test can run multiple iterations under the same controlled schedule and across different schedules. When randomization is used in scheduling, save the seed or trace to replay.

Do not judge a test solely on passing 100 times with zero errors. Ensure the execution schedule actually hits the contention window and the oracle verifies invariants.

## 16. Testing Batch Imports and Duplicate Data Handling

Data imports can encounter duplicates within the same file, between the new file and database, or between two concurrent import jobs.

Common policies:

- **Reject all:** if duplicates exist, reject the entire batch.
- **Partial success:** process valid rows and report per-row errors.
- **First wins:** keep the first row per defined order.
- **Last wins:** later row overwrites per policy.
- **Upsert:** insert if absent, update if existing.
- **Ignore duplicates:** skip duplicate records and report counts.

There is no single default policy for all domains. Tests must verify the exact published policy, including ordering, error reporting, and transaction boundaries.

### 16.1. Import Cases to Test

- File with one valid row.
- File with two rows sharing a business key.
- File with duplicate key but differing payload.
- File with different keys resolving to the same value after normalization.
- Re-running the exact already-imported file.
- Two import jobs running the same file concurrently.
- An import job failing midway.
- Database rejecting an insert due to a unique constraint.
- Mixed valid and invalid rows.

### 16.2. Testing Import Atomicity

If the contract mandates batch-wide atomicity, one invalid row must roll back all batch changes. If the contract permits partial success, valid rows must commit and the report must pinpoint failed rows.

Tests must verify record counts, job status, success/failure row counts, and re-run safety.

## 17. Boundary Cases for Versions and Data Keys

Versions and business keys also have boundary cases to verify:

- Version 0 or initial version.
- Maximum version supported by the storage type.
- Missing or null version.
- Non-integer version if the contract requires integers.
- Negative version or version higher than current.
- Weak vs. strong ETags if supported by the API.
- Resource deleted and recreated with the same ID.
- Keys reused after retention.
- Business keys containing whitespace, mixed casing, or Unicode.
- Missing or mismatched tenant ID.

If versions use bounded integers, verify behavior near overflow. If timestamps are used, verify resolution and updates sharing identical timestamps.

## 18. Testing Audits and Traceability

When multiple actors modify data, audit trails help determine which edits succeeded and which were rejected.

Useful information:

- Resource ID and business key.
- Actor or service identity.
- Request ID and correlation ID.
- Before and after versions.
- Changed values or modified fields.
- Server receive and commit timestamps.
- Transaction ID.
- Outcome: success, conflict, rollback, or retry.
- Change source: UI, API, import, or worker.

Sensitive data need not always be stored in audits. Follow security and retention policies.

### 18.1. Distinguishing Request Success from Committed Change

A success response can be sent before async side effects finish if the contract allows `202 Accepted`. Tests must distinguish:

- Request received.
- Transaction committed.
- Event published.
- Consumer processed.

Do not treat `202` as proof that final data has updated. Poll state or wait for completion conditions per contract.

## 19. Complete Example: Two Staff Updating the Same Profile

Suppose an employee profile has fields:

- `employee_id`
- `display_name`
- `phone`
- `address`
- `version`

Rules:

- Every update must include the read version.
- Update only if version is still current.
- On successful update, version increments by one.
- On stale version, API returns `412` and leaves data unchanged.
- Client may reload and submit a new edit with the new version.

### 19.1. Sequential Update Test

| Step | Action | Expected |
|---|---|---|
| 1 | GET profile | Returns version 4 |
| 2 | PUT version 4, change phone | Succeeds, version 5 |
| 3 | GET profile | New phone, version 5 |
| 4 | PUT version 4, change address | 412, address unchanged |
| 5 | GET profile | New phone intact, old address intact, version 5 |

### 19.2. Test: Two Clients Editing Different Fields

Clients A and B both read version 5. A edits address; B edits phone.

Under a full-resource optimistic locking contract:

- A updates version 5 successfully; version becomes 6.
- B updates version 5 and receives 412.
- B reads version 6 and merges changes if business rules permit.
- B submits update with version 6, succeeding; version becomes 7.
- Final state retains both A's address and B's phone.

If the contract uses field-level versioning or automatic merging, expected results differ and must be specified separately.

### 19.3. Test: Two Clients Editing the Same Field

Clients A and B both read version 7. A changes address to X; B changes address to Y.

Under a full-resource optimistic locking contract:

- One update succeeds.
- The other receives a conflict.
- No silent overwrite occurs.
- User or business rules decide the final value.

Do not assert who wins based solely on when clients clicked Save. Server commit order and the contract govern the result.

## 20. Complete Example: Inventory and Two Shipment Transactions

Suppose `SKU-01` has quantity 10 and negative stock is disallowed. Two orders request shipping 6 and 5 units.

Valid outcomes:

- One order is accepted, the other rejected for insufficient stock.
- One order processes first; the second re-reads quantity and is rejected.
- If the system supports a backorder policy, the second order enters pending state instead of deducting stock.

Invalid outcomes:

- Both orders confirmed with stock becoming -1.
- Both orders confirmed with stock ending at 4 due to a lost update.
- An order rejected yet still emitting a shipment event.
- Retrying an order deducts stock twice.

### 20.1. Sample Test Case

| Field | Content |
|---|---|
| Test ID | TC-INVENTORY-CONC-001 |
| Requirement | REQ-INVENTORY-AVAILABLE-01 |
| Preconditions | `SKU-01` quantity 10; no reservations |
| Input | Order A needs 6; Order B needs 5 |
| Action | Submit both requests concurrently at the stock-check point |
| Expected | At most one order confirmed if backorders are disallowed |
| Invariant | Quantity non-negative; total committed shipped quantity does not exceed 10 |
| Oracle | Inventory ledger, order status, reservations, and events |

### 20.2. Combining Duplicates and Concurrency

Add another scenario: Order A's request is sent twice with the same operation ID while Order B also requests stock.

Tests should verify:

- Both submissions of Order A create only one reservation.
- Order B competes with A's reservation per actual commit order.
- Total shipped quantity does not exceed stock.
- Retry response is distinguished from a new operation.
- Ledger and events contain no duplicates.

## 21. Triaging Incorrect Data Discovered by Tests

When tests uncover duplicates, lost updates, or version conflicts, identify the root cause before concluding.

| Symptom | Potential Cause to Investigate |
|---|---|
| Two records with same business key | Missing unique constraint, wrong scope, or check-time race |
| Same request creates two side effects | Unrecognized retry or flawed transaction boundary |
| A change disappears | Lost update or stale representation overwrite |
| API returns success with stale version | Skipped or non-atomic version check |
| API returns conflict yet data changed | Side effect ran before check or incomplete rollback |
| Two different rows break invariant | Write skew or missing dataset-level lock |
| Test fails only in parallel runs | Race condition, locking, or shared fixtures |
| Frequent conflicts | Faulty client retry, overly coarse version, or high contention |
| Import job leaves partial data | Incorrect transaction boundary or partial-success contract |

Collect execution schedules, versions, transaction IDs, actors, request IDs, ledgers, and audits before categorizing.

## 22. Test Design Checklist

| Category | Review Question |
|---|---|
| Business key | Which business keys must be unique and within what scope? |
| Duplicate intent | How are retries of the same operation identified? |
| Same payload | Can two identical payloads represent two independent intents? |
| Normalization | Are key normalization rules clear and consistent? |
| Unique constraint | Is there atomic database protection where needed? |
| Lost update | Can a schedule force two transactions to read the same version? |
| Version | How are versions passed, validated, and incremented? |
| Conflict | Does the API return 409, 412, or a custom error per contract? |
| Locking | How are waiting, timeouts, and deadlocks handled? |
| Isolation | What are the actual database engine and isolation level? |
| Write skew | Can multi-row invariants be broken by two transactions? |
| Retry | Do clients reload and use the new version after conflict? |
| Atomicity | Does rollback undo all related changes cleanly? |
| Side effects | Can events, emails, ledgers, or providers duplicate? |
| Import | Are reject, partial success, upsert, or ignore policies clear? |
| Oracle | Are final states and invariants checked independently? |
| Concurrency | Do barriers or hooks reliably reproduce contention schedules? |
| Traceability | Are requirements, risks, requests, transactions, and tests linked? |

## 23. Common Mistakes

- **Testing only sequential requests:** misses race conditions.
- **Using sleep to induce concurrency:** produces unstable execution schedules.
- **Checking only responses:** misses corrupted final data.
- **Deduplicating by payload:** erroneously merges two valid intents.
- **Checking duplicates only at the application layer:** two concurrent requests can pass the check together.
- **Omitting unique constraints when needed:** business keys can be duplicated.
- **Skipping version checks:** clients overwrite newer edits.
- **Auto-retrying stale payloads:** can erase others' data or conflict endlessly.
- **Treating 409 and 412 as identical:** ignores contract semantics.
- **Assuming isolation levels prevent every anomaly:** misses write skew or engine-specific behavior.
- **Checking only a single row:** misses multi-row invariants.
- **Retrying a partial transaction:** business decisions may still rely on stale snapshots.
- **Ignoring out-of-database side effects:** payments or notifications can duplicate.
- **Not saving traces:** makes failure schedules hard to reproduce.
- **Not distinguishing rollback from conflict:** misjudges valid outcomes.

## 24. Practical Workflow

When designing tests for duplicate inputs, lost updates, and version conflicts:

1. Identify business keys, logical operation IDs, and uniqueness rules.
2. Distinguish retries of the same intent from two new operations with identical payloads.
3. Define data normalization rules and key scopes.
4. Read contracts for versions, ETags, `If-Match`, and conflict responses.
5. Model transactions across read, compute, write, and commit.
6. Define invariants at both row and dataset levels.
7. Select execution schedules inducing duplicates, lost updates, write skew, or deadlocks.
8. Use barriers or hooks rather than sleeps to coordinate concurrency.
9. Verify each request's response and final state from an authoritative data source.
10. Verify transaction rollbacks, retries, and side effects at commit boundaries.
11. Test duplicate imports, redelivered messages, and concurrent submissions where applicable.
12. Record versions, request IDs, transaction IDs, actors, and audits for reproducibility.
13. Link tests to requirements, risks, and business invariants.
14. Turn confirmed findings into regression tests with reproducible execution schedules.

Duplicate inputs, lost updates, and version conflicts all stem from multiple processing attempts on the same data, yet each bug demands its own model and oracle. Unique constraints and idempotency enforce duplicate detection rules; version checks and locking detect or serialize competing updates; transaction isolation and invariants protect data consistency. A strong test suite establishes controlled contention schedules, verifies individual responses alongside final state, and traces every outcome back to contracts or business rules.

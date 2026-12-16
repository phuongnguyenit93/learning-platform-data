# Verifying Absence of Side Effects After Failed Transactions

## Learning Objectives

After this lesson, you will be able to identify which side effects must be absent when a transaction fails; distinguish rolled-back data states from external effects that cannot roll back directly; design tests verifying balances, ledgers, orders, inventory, events, and notifications; inject controlled faults at different points in a transaction flow; test retries, timeouts, and concurrency; and record evidence proving the system leaves no out-of-contract business effects.

## 1. What Must a Failed Transaction Protect Against?

A transaction commonly executes multiple related changes. For example, a money transfer might:
- Debit funds from the source account.
- Credit funds to the target account.
- Record two entries in the ledger.
- Create a transfer record.
- Emit an event to notification or reconciliation systems.

If the transaction fails mid-flight, the system may leave a partial state: the source account was debited while the target was not credited; an order was created without reserving inventory; or the database recorded a success state even though the payment service declined.

**Verifying the absence of side effects after a failed transaction** is a postcondition check confirming that prohibited business mutations did not happen when a transaction was rejected or rolled back. Depending on the contract, tests may need to prove:
- Balances remain unchanged.
- No debit or credit ledger entries exist.
- No successful order or transaction was created.
- No inventory was reserved or deducted.
- No success event was emitted.
- No confirmation email, SMS, or notification was sent.
- No downstream fulfillment job was spawned.
- No business counters or quotas incremented.
- No partial state was left that clients could misinterpret as success.

First determine **which business side effects are forbidden**—do not assume every record must vanish. Systems may be allowed to write audit logs, security logs, records of rejected requests, or operational metrics. Classify those records separately per contract.

For instance, a transfer rejected for insufficient funds might write an audit entry with outcome `DECLINED`. That is valid if required by policy. Yet balances must not drop, no successful transfer entries may exist, and no `TransferCompleted` event may fire.

## 2. Distinguishing Transaction Failures, Rollbacks, and Side Effects

These terms are related but distinct.

- **Failed transaction:** an operation that does not reach a successful outcome per contract. Causes include validation errors, insufficient funds, conflicts, dependency failures, or system errors.
- **Rollback:** the database discards uncommitted changes belonging to a transaction, restoring data to pre-transaction state per guaranteed mechanism and scope.
- **Side effect:** an observable change or action outside pure computation, such as database writes, emitted events, sent notifications, payment provider calls, or resource reservations.
- **Atomicity:** changes within a transaction apply completely or not at all, according to designed transaction boundaries.
- **Compensation:** a new business action designed to undo the impact of an action that already occurred, such as issuing a refund after a payment provider captured funds.

Database rollbacks do not automatically undo every side effect. If code sends an email before committing and the transaction subsequently rolls back, the email was still sent. If an external payment gateway captured funds, a database rollback cannot claw back that capture.

Therefore, tests must pinpoint transaction boundaries and where each side effect sits.

## 3. Listing Side Effects to Verify

Before writing tests, map the operation's effects. Each effect should note its trigger condition, owning system, and observation method.

Example order placement flow:

| Side Effect | On Success | On Pre-Commit Failure |
|---|---|---|
| Create order | One order in valid status | No successful order |
| Reserve inventory | Exact quantity reserved | Zero inventory reserved |
| Write ledger | Entries per contract | Zero successful payment entries |
| Emit `OrderCreated` | Emitted post-commit | No success event emitted |
| Send confirmation email | Sent per policy | No confirmation email sent |
| Audit log | May write | May write failure outcome if policy requires |
| Error metric | May increment | May increment for failed requests |

This table avoids two mistakes:
1. Checking only one database table while ignoring queues, events, or external services.
2. Asserting zero records exist anywhere when audit or failure logs are permitted.

### 3.1. Categorizing Effects

Effects fall into four groups:

1. **Transactional data:** balances, orders, ledger entries, statuses, inventory.
2. **Inter-system effects:** events, message queues, webhooks, calls to other services.
3. **User-facing effects:** emails, SMS, push notifications, invoices, or success alerts.
4. **Operational and audit records:** audit logs, security logs, metrics, traces, and rejection history.

Each group uses different storage and consistency guarantees. Querying only the primary database cannot prove queues or external providers stayed untouched.

### 3.2. Writing Explicit Postconditions

Postconditions should state what must hold after a failed transaction. Examples:

- Post-transfer source balance equals pre-transfer source balance.
- Post-transfer target balance equals pre-transfer target balance.
- No transfer exists in `COMPLETED` status.
- No ledger entries belong to the rejected transfer.
- No `TransferCompleted` message exists in the outbox.
- No success message was published.
- No transfer confirmation notification was sent.
- An audit record with outcome `DECLINED` may exist.

Distinguish "no record" from "no successful record." A system may store rejected transaction attempts in `REJECTED` status for traceability. When allowed by the contract, verify that record carries the proper status and triggers no success effects.

## 4. End-to-End Example: Transfer with Insufficient Funds

Suppose account A holds 100.00 VND and account B holds 50.00 VND. Client requests transferring 150.00 VND from A to B.

Rules:
- Transfer amount must be positive.
- Source and target accounts must be active.
- A's available balance must be sufficient.
- If funds are insufficient, reject the transaction.
- Rejection must not alter balances or create transfer ledger entries.
- The system may record an audit entry for the rejection.

Initial state:

| Component | Value |
|---|---:|
| Balance A | 100.00 |
| Balance B | 50.00 |
| Ledger entries for transfer | 0 |
| Completed transfers | 0 |
| `TransferCompleted` events | 0 |
| Request audit records | 0 |

Request:

~~~json
{
  "fromAccountId": "A",
  "toAccountId": "B",
  "amount": "150.00",
  "currency": "VND"
}
~~~

Expected result:
- API returns contract error, e.g., `INSUFFICIENT_FUNDS`.
- Balance A remains 100.00.
- Balance B remains 50.00.
- Zero debit/credit ledger entries for this transfer.
- Zero transfers in `COMPLETED` status.
- No `TransferCompleted` event emitted.
- No transfer success notification sent.
- If auditing is required, one record exists with outcome `DECLINED` and matching reason.

Crucially, the test does not stop at asserting HTTP `4xx`. The status code verifies only the response; postcondition assertions prove no business side effects occurred.

## 5. Structuring Tests with Arrange – Act – Assert

A side-effect verification test should cleanly separate three phases.

### Arrange: Establish Pre-Transaction State

- Create account A with a known balance.
- Create account B with a known balance.
- Clear or isolate test ledgers, outbox, and notification recorders.
- Configure dependencies if needed.
- Capture a pre-action state snapshot.

### Act: Execute the Failing Operation

- Call the API or service with an amount exceeding balance.
- Or configure a dependency to return a scenario-specific failure.
- Capture the response or exception.

### Assert: Verify Both Failure and Postconditions

- Check error code per contract.
- Re-read balances of both accounts.
- Verify ledger contains no new entries.
- Verify no success events exist.
- Verify no notification was sent.
- Verify audit record if required by rules.

Illustrative Python example:

~~~python
from decimal import Decimal

def test_transfer_with_insufficient_funds_has_no_business_side_effects(
    account_repository,
    ledger_repository,
    transfer_repository,
    outbox_repository,
    notification_gateway,
    transfer_service,
):
    source = account_repository.create("A", balance=Decimal("100.00"))
    target = account_repository.create("B", balance=Decimal("50.00"))

    source_before = account_repository.get_balance(source.id)
    target_before = account_repository.get_balance(target.id)
    ledger_before = ledger_repository.count_entries()
    transfers_before = transfer_repository.count_completed()
    outbox_before = outbox_repository.count_event("TransferCompleted")

    result = transfer_service.transfer(
        source_id=source.id,
        target_id=target.id,
        amount=Decimal("150.00"),
    )

    assert result.error_code == "INSUFFICIENT_FUNDS"
    assert account_repository.get_balance(source.id) == source_before
    assert account_repository.get_balance(target.id) == target_before
    assert ledger_repository.count_entries() == ledger_before
    assert transfer_repository.count_completed() == transfers_before
    assert outbox_repository.count_event("TransferCompleted") == outbox_before
    notification_gateway.send_transfer_success.assert_not_called()
~~~

This example assumes test-injected repositories and gateways reliably observe data. In real systems, filter by transaction ID or test correlation ID so parallel tests never skew counts.

## 6. Before/After Checks Instead of Global Counts Alone

Counting total rows before and after works in isolated environments. Under parallel tests or shared databases, global counts can shift due to other tests.

A better approach attaches a unique correlation ID or idempotency key to the operation.

Example:
- Send request with key `TEST-TRANSFER-008`.
- Query transfers by that key.
- Query ledger entries referencing the transfer.
- Query outbox by aggregate ID or correlation ID.
- Query the notification recorder by that key.

Expected outcomes:
- Zero completed transfers with that key.
- Zero related ledger entries.
- Zero related success events.
- Zero related success notifications.

If the system records rejected attempts, querying by key may return one `DECLINED` attempt. Verify that exact status instead of asserting a global count of zero.

### 6.1. Capturing Pre-Action Baseline State

With dynamic data, reading baseline state prior to acting is valid. Example:

~~~python
balance_before = repository.get_balance(account_id)

service.perform_operation(...)

balance_after = repository.get_balance(account_id)

assert balance_after == balance_before
~~~

Conditions:
- Snapshot is captured prior to acting.
- No concurrent valid operations mutate the same account.
- Fixtures isolate data.
- Expectations reflect contract rules, not copying actuals post-action to confirm themselves.

For values governed by exact rules, also verify absolute values for easier diagnostics.

## 7. Verifying Rollback at Database Transaction Boundaries

Database transactions generally ensure all changes within the same transaction commit together or roll back on pre-commit error.

A rollback test must trigger an error after at least one change executed but before commit. If an error occurs before the first write statement, the test does not prove rollback works.

Example flow:
1. Debit source balance.
2. Write debit ledger entry.
3. Credit target balance.
4. Write credit ledger entry.
5. Commit.

Inject a controlled error after step 2 or 3. Once the service returns the error, verify none of the transaction's changes remain.

### 7.1. Fault Injection

Fault injection intentionally induces failures at defined points to test system behavior.

Techniques:
- Mock a repository to throw an exception after writing the debit.
- Use test triggers or constraints to fail the subsequent statement.
- Drop the test transaction connection at a controlled point.
- Use a test-only hook immediately before commit.
- Force an internal dependency to return a deterministic error.

Do not inject errors solely before the transaction begins when trying to prove rollback of partial changes.

### 7.2. Transaction Rollback Example

~~~python
from decimal import Decimal

def test_failure_after_debit_rolls_back_both_accounts(
    account_repository,
    ledger_repository,
    transfer_service,
    fault_injector,
):
    source = account_repository.create("A", balance=Decimal("200.00"))
    target = account_repository.create("B", balance=Decimal("50.00"))

    fault_injector.fail_after_next_debit(
        RuntimeError("simulated failure")
    )

    result = transfer_service.transfer(
        source.id,
        target.id,
        Decimal("40.00"),
    )

    assert result.error_code == "TRANSFER_FAILED"
    assert account_repository.get_balance(source.id) == Decimal("200.00")
    assert account_repository.get_balance(target.id) == Decimal("50.00")
    assert ledger_repository.find_by_transfer_reference(result.request_id) == []
~~~

The fault injector here illustrates the pattern. In integration tests, ensure the failure occurs inside the same transaction and re-query via a fresh connection or transaction post-rollback. Querying via an old cached session may fail to reflect committed database state.

### 7.3. Verifying Real Transaction Boundaries

Tests using only mocked repositories bypass the transaction manager, isolation level, and real database rollbacks. For high-risk logic, write integration tests using a database appropriately matching production.

Verify:
- All statements requiring atomicity share one transaction.
- Exceptions trigger transaction rollback.
- No unexpected nested transactions or auto-commits occur.
- Post-rollback reads run on a fresh connection.
- Constraint violations leave no partial state.
- Test cleanup does not inadvertently mask rollback bugs.

## 8. Events, Message Queues, and Transactional Outbox

Successful transactions often emit events to other components. For example, after a successful transfer, the system emits `TransferCompleted` to update reports or send alerts.

If an event is published before database commit, the following can happen:
- Consumer receives the event cleanly.
- Consumer sends notifications or updates downstream systems.
- The database transaction later rolls back.
- Systems drift out of sync.

A common pattern to mitigate this is the **transactional outbox**:
- Write business changes and outbox events inside the same database transaction.
- Only upon transaction commit do outbox rows persist durably.
- A separate publisher reads the outbox and dispatches messages.
- Consumers process idempotently because messages may be redelivered.

### 8.1. Testing Failure Creates Zero Success Outbox Events

If a transaction rolls back, its outbox record must roll back too. Tests should verify:
- No `TransferCompleted` outbox event exists.
- No publisher message was produced from that outbox.
- Zero consumer side effects occurred.
- A separate rejection audit event may exist if contracted.

Do not merely mock a publisher and assert it was never called if the real architecture uses an outbox. Verify outbox rows and the publisher flow accordingly.

### 8.2. Testing Publishers and Consumers Separately

Split verification into:
- Transaction service tests recording outbox alongside business writes.
- Rollback tests confirming outbox rows vanish on failure.
- Publisher tests verifying only committed rows dispatch.
- Consumer tests verifying idempotent duplicate handling.

Each test targets one concern. Avoid bundling every layer into one giant test where root causes blur, while still maintaining at least one integration test proving the happy path end-to-end.

### 8.3. Published Messages Cannot Simply Be "Unpublished"

Once a message reaches a broker or consumer, database rollbacks cannot erase that effect. Design must ensure publishing happens post-commit or relies on compensation and explicit states.

Tests must model this exact boundary. You cannot prove "no event emitted" solely by checking database tables if messages go straight to the broker.

## 9. Notifications and External Service Calls

Emails, SMS, push notifications, webhooks, and payment providers lie outside database transactions. They do not roll back when the database rolls back.

### 9.1. Verifying Notifications Are Not Sent

For example, declined payments must not send payment confirmation emails.

Tests can use a notification gateway spy or sandbox:
- Configure the gateway to record every request.
- Execute a failing payment.
- Assert zero requests of type `PAYMENT_CONFIRMED`.
- If failure alerts are permitted, check exact type and content.
- Verify no success message sits in queues.

Do not check only total invocation counts. Systems may send audit alerts or decline notices per policy; distinguish notification types.

### 9.2. Testing Webhooks

Webhooks may fire after state transitions. On failed transactions:
- Do not fire `TransferCompleted`.
- Do not fire `PaymentSettled`.
- May fire `TransferRejected` if contracted.
- Do not send duplicate success webhooks on retries.

Use a fake receiver or sandbox endpoint recording payloads, event types, correlation IDs, and delivery counts.

### 9.3. Payment Providers and Uncertain States

A hard case arises when a payment provider request times out. Timeouts do not guarantee the provider did not act. The provider may have captured funds while the response dropped in transit.

Hence, never assert "no side effects" solely from a client-observed timeout.

Distinguish:
- **Definite decline:** provider returned `DECLINED`; zero capture.
- **Pre-send failure:** request never left the system; zero capture.
- **Timeout with unknown outcome:** uncertain whether provider processed.
- **Capture succeeded, DB update failed:** external effect occurred; needs reconciliation or compensation.

For unknown outcomes, tests must verify the system holds `PENDING`/`UNKNOWN` or appropriate state, queries the provider via idempotency key before retrying, and never triggers a second capture.

## 10. Compensation When External Effects Cannot Roll Back

In distributed architectures, workflows span multiple local transactions. When a later step fails, sagas or compensation may be needed.

Example:
1. Payment provider captures 100.
2. Database fails to persist order due to infra error.
3. System requests a refund of 100.
4. Final state records `COMPENSATED` or `REFUND_PENDING` per contract.

Here, tests must not demand the payment provider never captured funds. Capture happened. The proper expectation is that the system compensates, avoids charging the customer unfairly, and never falsely marks the order complete.

### 10.1. Distinguishing Rollback and Compensation

| Criterion | Rollback | Compensation |
|---|---|---|
| Scope | Changes inside a rollback-capable transaction | Business actions already completed in another step or system |
| Mechanism | Discard uncommitted changes | Execute a new compensating action |
| History | Uncommitted changes vanish from data state | Both original and compensating actions may remain logged |
| Example | Roll back debit on pre-commit error | Refund after payment capture |
| Test | Data state returns to baseline | Valid compensating entry exists; final state appropriate |

### 10.2. Testing Compensation

Verify:
- Original action executed exactly once.
- Downstream failure was recorded.
- Compensation requests the exact amount and references the original transaction.
- No successful order or transfer is created while workflow remains incomplete.
- Final state clearly reflects compensating, compensated, or intervention required.
- Retrying compensation never refunds multiple times.
- Audit trail preserves the link between original action and compensation.

Do not merely assert that a refund function was called. Verify compensation state and outcomes at observable integration boundaries.

## 11. Failure-Point Test Matrix

To verify side effects, map failure points across the flow and their corresponding postconditions.

Example transfer flow:

| Failure Point | Scenario | Outcome to Verify |
|---|---|---|
| Pre-transaction | Malformed request schema | Zero business changes |
| Domain validation | Insufficient funds | Balances, ledger, and transfer unchanged |
| Post-debit, pre-credit | Database error | Debit rolled back; zero credit |
| Writing credit ledger | Constraint violation | All changes in transaction roll back |
| Pre-commit | Transaction manager failure | No success status or outbox event |
| Post-commit, pre-response | Client timeout | State looked up via key; no second transaction |
| Publishing event | Temporary broker error | Outbox retains message for retry; no lost or doubled business effect |
| Sending notification | Gateway error | Delivery retried per policy; no erroneous success alert |
| Post-external capture | Database update fails | Compensation or reconciliation per saga |

This matrix drives fault injection and risk-based testing. Not every endpoint needs exhaustive simulation of every fault; prioritize points risking partial states or financial, data, and user harm.

## 12. Testing Timeouts and Retries

Timeouts are a prime cause of duplicate side effects. Clients missing a response retry even when the server already committed.

### 12.1. Pre-Commit Timeouts

If the server has not committed:
- Zero successful business changes.
- Retries with the same idempotency key may execute the transaction if permitted by contract.
- The first attempt must leave no partial effect.

### 12.2. Post-Commit Timeouts

If the server committed while the response dropped:
- Retrying with the same key must return the original logical transaction outcome or corresponding state.
- Do not create a new transfer.
- Do not write ledger entries twice.
- Do not re-emit success events or notifications beyond delivery policy.
- Clients can look up the transaction via key.

### 12.3. Retrying with the Same Key

A test can:
1. Send a valid request with key `K-1`.
2. Simulate response loss post-commit.
3. Resend identical payload with key `K-1`.
4. Verify both responses reference the same transaction.
5. Verify only one transfer and one ledger entry set exist.
6. Verify outbox/events obey published delivery semantics.

When brokers provide at-least-once delivery, messages can arrive repeatedly. Contracts typically demand idempotent consumers to avoid duplicating business effects. Tests should distinguish message delivery counts from applied business effect counts.

## 13. Testing Concurrent Transactions

Two concurrent requests may read the same state before either updates. Without proper locks, isolation, or version checks, both can clear balance checks.

Example:
- A holds 100.
- Two concurrent requests transfer 80 each.
- Both read balance 100.
- Both think funds suffice.
- The system risks debiting 160 total or creating two transfers.

Concurrency tests must verify:
- Only valid transaction counts per policy commit.
- Balances stay non-negative if required by invariant.
- Ledgers balance.
- No duplicated reservations or debits.
- Losing requests receive proper errors or statuses.
- Zero success events emit for uncommitted requests.

Use barriers or latches in tests to align both requests at read/write points. Avoid fixed sleeps due to flaky timing. With databases, use transactions and isolation matching production closely to verify actual race handling.

## 14. Testing Side Effects in Queues and Async Processing

An API might return an immediate error even though a job was already enqueued prior to the failure. Or a consumer might receive a message and fail mid-processing.

Tests must clarify:
- Are jobs enqueued before or after commit?
- Do messages carry correlation IDs and aggregate IDs?
- Can messages be redelivered?
- When do consumers mark messages processed?
- How do retries and dead-letter queues behave?
- Which idempotency keys guard side effects?

For instance, a rejected order must never enqueue `FulfillOrder`, yet it might enqueue `NotifyOrderRejected` if contracted. Inspect job types rather than merely counting total queue depth.

On consumer failure:
- If side effects haven't run, retries can re-execute.
- If side effects ran but ack failed, consumers may receive the message again.
- Idempotent handlers or deduplication prevent repeated effects.
- Verify final state, not solely consume counts.

## 15. Layered Testing: Unit, Integration, and End-to-End

Each test layer proves different guarantees.

| Test Layer | What It Can Verify | Limitations |
|---|---|---|
| Unit | Rollback orchestration logic, error branches, skipping gateways when checks fail | Does not prove real database transactions roll back |
| Integration | Database, transaction manager, outbox, and repositories cooperate cleanly | May not cover full brokers or external providers |
| Contract/component | Events, APIs, or notifications obey contracts without emitting wrong types | Does not always prove full system effects |
| End-to-end | User flows and integrated systems leave no bad effects | Slow, hard to isolate, hard to diagnose root causes |
| Chaos/fault test | Behavior under dependency or infra faults | Requires controlled environments and safety bounds |

A pragmatic strategy:
- Use unit tests for branching and orchestration.
- Use integration tests to prove transactions and rollbacks.
- Use outbox/queue tests for events.
- Use sandboxes or contract tests for external providers.
- Use targeted end-to-end tests for high-risk flows.

Never rely on mocks alone to conclude real database transactions work properly.

## 16. Avoiding False Positives and False Negatives

### 16.1. False Positives: Tests Pass Despite Side Effects Occurring

Causes:
- Checking only HTTP errors.
- Checking one account while forgetting the counterparty.
- Skipping ledger checks.
- Mocking a publisher while events emit via another path.
- Querying the wrong database or tenant.
- Inspecting queues before the publisher runs.
- Shared test data mixing records.
- Cleanup erasing failure evidence prior to assertions.

Fixes:
- Check every critical effect.
- Use correlation IDs.
- Read state from authoritative data stores.
- Wait on async conditions with explicit timeouts.
- Never clean up before assertions finish.
- Verify both durable state and boundary messages/notifications.

### 16.2. False Negatives: Tests Fail Despite Healthy Systems

Causes:
- Permitted audit logs or metrics exist while the test demands zero records.
- Parallel tests alter global counts.
- Valid messages are still in flight.
- Clocks or dynamic data skew assertions.
- Test doubles diverge from dependency contracts.
- Cleanup runs slowly or inconsistently.

Fixes:
- Separate business side effects from operational records.
- Filter by correlation IDs.
- Wait for terminal async state.
- Use deterministic clocks and fixtures.
- Validate test double contracts.
- Scope data resets to individual tests.

## 17. Test Case Design and Traceability

A test case checking post-failure side effects should document:

| Field | Content |
|---|---|
| Test ID | Unique test identifier |
| Requirement ID | Transaction or atomicity rule |
| Operation | Action under test |
| Failure point | Failure injection point or cause |
| Preconditions | Initial state |
| Input | Request or command |
| Expected response | Error code/status |
| Forbidden side effects | Prohibited business effects |
| Allowed records | Permitted audits, security logs, or metrics |
| Verification source | Repositories, ledgers, outbox, brokers, gateway recorders |
| Correlation ID | Run traceability key |
| Evidence | Before/after snapshots, responses, event logs |
| Cleanup | Post-test fixture restoration |

Example test case:

| Field | Value |
|---|---|
| Test ID | TRF-FAIL-008 |
| Requirement ID | TRF-ATOMIC-02 |
| Operation | Transfer 150 from A to B |
| Failure point | Balance validation |
| Preconditions | A = 100, B = 50, both ACTIVE |
| Input | amount = 150 VND |
| Expected response | `INSUFFICIENT_FUNDS` |
| Forbidden side effects | No debit, credit, success ledger, `TransferCompleted` outbox, or success notification |
| Allowed records | `DECLINED` audit record if configured |
| Verification source | Account repo, ledger, transfer repo, outbox, and notification recorder |
| Correlation ID | `TEST-TRF-FAIL-008` |
| Evidence | Before/after balances and queries by correlation ID |
| Cleanup | Delete fixtures in test transaction or reset sandbox |

## 18. Investigation Process When Tests Catch Unwanted Side Effects

1. **Preserve evidence:** save requests, correlation IDs, before/after state, events, and logs.
2. **Find the first mutation:** identify which change occurred before the transaction failed.
3. **Locate transaction boundaries:** check whether changes share the database transaction or hit external systems.
4. **Check commit timing:** did the error happen pre-commit, mid-commit, or post-commit?
5. **Trace event emission:** were events sent directly, via outbox, or through another queue?
6. **Check retries:** was the request or message reprocessed?
7. **Check idempotency:** did the same key trigger multiple effects?
8. **Check compensation:** if external effects happened, was compensation executed and recorded properly?
9. **Identify root cause:** wrong transaction boundary, premature commit, pre-commit publish, missing deduplication, or improper exception handling.
10. **Add a regression test:** lock down the failure point and postconditions as a repeatable test.
11. **Verify post-fix:** run tests at appropriate layers and verify all related effects.

Never delete data or logs before saving evidence. For payment or financial bugs, preserve links across requests, transaction IDs, ledger entries, and compensation records.

## 19. Common Mistakes

- **Asserting only API error responses:** responses do not prove data and side effects stayed unchanged. Check postconditions.
- **Checking only balances:** ledgers, outbox rows, or notifications can still leak. List every effect in the flow.
- **Assuming database rollbacks undo emails or payment captures:** external effects do not auto-roll back. Use outbox or compensation appropriately.
- **Injecting faults before any changes occur:** fails to prove partial-change rollback. Inject faults after an in-transaction write.
- **Replacing integration transaction tests with mocks:** mocks do not prove real database rollbacks. Add integration tests.
- **Counting entire shared queues or tables:** other jobs skew test counts. Filter by correlation ID or test scope.
- **Treating audit records as forbidden side effects:** breaks contracts. Separate permitted audits from business effects.
- **Skipping outbox verification:** database rollback may pass while events leak via another channel. Check where messages are created and published.
- **Treating timeouts as non-execution:** servers or providers may have committed/captured. Look up via idempotency keys and handle unknown states.
- **Retrying without idempotency:** duplicates debits, credits, events, or notifications. Test same keys and payloads.
- **Ignoring concurrency:** two requests can clear checks simultaneously before writing. Use controlled sync to test races.
- **Checking only that compensation was called:** invocations do not prove refunds or compensating actions succeeded. Verify states and outcomes.
- **Running cleanup before assertions:** erases the evidence you are trying to catch. Clean up only after capturing and verifying evidence.
- **Conflating message delivery with business effects:** brokers legitimately redeliver messages, yet consumers must apply effects only once if idempotency is contracted.

## 20. Pre-Handoff Checklist

- Are transaction flows and commit boundaries identified?
- Is the list of business side effects complete?
- Are permitted records like audits or metrics classified separately?
- Do tests have deterministic initial states and unique correlation IDs?
- Do tests verify responses or exceptions per contract?
- Are balances, statuses, ledgers, and related records verified before/after?
- Are outbox, queues, events, webhooks, and notifications checked where applicable?
- Are failures injected after at least one in-transaction change to verify rollback?
- Do integration tests use real transactions/databases at needed levels?
- Are timeouts and retries tested with idempotency keys?
- Are uncertain states distinguished from definite failures?
- Is compensation verified when external side effects already occurred?
- Are concurrency and duplicate message handling addressed per risk?
- Do tests avoid relying on global counts or execution order?
- Is evidence captured prior to cleanup?
- Are test IDs linked to requirements, defects, and fixes?
- Do regression tests confirm bugs do not reappear?

## 21. Practical Principles

When a transaction fails, tests must prove both what did not happen and what is permitted to be recorded. Start by mapping the flow's effects, defining transaction boundaries, and setting postconditions across data, ledgers, events, queues, and notifications.

Use fault injection to trigger errors at meaningful points—especially after in-transaction writes have occurred. Inspect state from authoritative sources and isolate runs with correlation IDs. For out-of-database effects, test outbox, idempotency, or compensation rather than assuming rollbacks reclaim them.

A strong test goes beyond checking error codes. It proves business state remains consistent after failures, prevents unintended success effects, and preserves sufficient evidence for reproduction, investigation, and traceability back to required rules.

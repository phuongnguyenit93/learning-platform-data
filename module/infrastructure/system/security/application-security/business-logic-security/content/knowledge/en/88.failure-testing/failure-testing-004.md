# Message duplication failure — Testing duplicate message failures

## 1. Objectives and scope

A message can be delivered multiple times even when a producer intended to announce only a single event. A broker accepting a message while the producer loses confirmation, a consumer committing and losing the ACK, or a worker restarting can all cause redelivery. If each receipt creates another effect, the system may credit funds, reserve inventory, refund, or create shipping requests multiple times.

In business logic security, redelivery paths can also be abused. Callers or integrated components may replay events, change identifiers, or exploit deduplication-store errors to claim extra benefits.

**Message duplication failure testing** verifies that the system handles duplicate messages properly under failure, concurrency, and recovery conditions. What must be protected is the count of business effects and correctness of state, while ensuring valid work is not dropped.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, connecting business invariants with state machines, object-level authorization, transactions, and idempotency. Scenarios are described solely for controlled test environments with managed data, brokers, databases, and integrations.

After this lesson, you will be able to:

- Distinguish duplicate deliveries, semantically duplicate events, and two distinct real effects.
- Identify deduplication keys across source, consumer, and business operation.
- Test failures between processing, commit, and ACK without mistaking uncertain outcomes for definitive failures.
- Verify inbox, outbox, and business constraints using committed data.
- Handle retries, dead-letter queues, and late-arriving messages without opening security bypasses.

## 2. Distinguishing messages, deliveries, and business effects

A system has at least three units to observe:

1. **Logical event:** an occurrence to announce, such as payment P-1 being recorded.
2. **Technical delivery:** one instance of the broker or transport mechanism delivering a message copy to a consumer.
3. **Business effect:** a recorded change, such as updating the payment ledger and creating fulfillment entitlement.

The same event may have multiple deliveries yet must create only the number of effects permitted by contract. Consumer callback invocation count should not be treated as the count of occurred business events.

| Case | Example | How to evaluate |
| --- | --- | --- |
| Duplicate delivery of same event | Event E-1 redelivered after lost ACK | Do not reapply an already-completed effect |
| Different event IDs, same effect | Two events both describing one payment transaction P-1 | Use an appropriate business identity to avoid recording the same funds twice |
| Different events on same object | Payment followed by refund for the same order | Do not deduplicate solely by order ID and drop valid events |
| Two genuinely distinct effects | Payment gateway captured both P-1 and P-2 for the same order | Do not hide the second charge by calling it a duplicate; record and handle per policy |

Distinguishing the last row is especially important. Message deduplication must not erase financial truth. If two genuinely distinct external charges occurred, the system may need to record an overpayment state and a resolution workflow, rather than ignoring the second charge as if it never existed.

## 3. Why do duplicate messages appear during failures?

### 3.1. Producer does not know broker accepted

The producer sends E-1, the broker stores the message, but the acknowledgment fails to return to the producer. The producer resends to avoid losing the event. If the resend generates a new event ID arbitrarily, the receiving side may no longer recognize the same logical event.

### 3.2. Consumer completes but ACK is lost

The consumer updates the database successfully and sends an ACK. If the connection drops before the broker records the ACK, the broker may redeliver E-1. The subsequent delivery must recover the processed outcome without re-executing the effect.

### 3.3. Process dies in between

A worker can crash after one write step or after calling an external service. After restart, in-memory state is gone. A `seenEventIds` set kept only in RAM protects neither this scenario nor other instances.

### 3.4. Retries, queue transfers, and operational recovery

Messages may pass through retry queues, dead-letter queues, or replay tools. Changing storage location grants no extra business authority. Reprocessing paths must retain necessary identifying information and obey the same rules.

"Redelivered" flags, delivery counts, or delivery tags are transport metadata per the broker's contract. Do not assume they are durable business identities, nor trust a sender-declared flag to decide whether security checks are required.

## 4. Business example and invariants

Suppose a consumer receives `PaymentCaptured` events from an authenticated payment source. In this example, the changes below reside in one database and one transaction:

- Record the payment in the internal ledger.
- Update the order's payment state.
- Write the fulfillment-request logical event to the outbox.
- Write proof that the consumer finished processing the event.

Fixture:

- Order O-1 belongs to organization A, awaiting a `300000 VND` payment.
- Payment P-1 binds to the exact order and installment I-1 per trustworthy data.
- Event E-1 confirms P-1 was captured, with matching amount and currency.
- No processing effect for E-1 exists yet in this consumer.
- Example policy grants only one fulfillment entitlement for O-1 once payment conditions are met.

After one success and duplicate deliveries:

```text
count of logical capture records P-1 = 1
total recorded payment for I-1 = 300000 VND
remaining amount due on I-1 = 0
order state = paid
count of logical fulfillment requests for O-1 = 1
```

Additional security invariants:

1. An event may affect only objects and scopes that the sending source is authorized to notify about.
2. An event ID bound to content must not be reused to change amount, organization, or order.
3. Paid state forms only from valid evidence and business conditions.
4. Duplicate messages create no additional shipping rights, refunds, or other out-of-policy effects.
5. Deduplication-store errors must not default to "never processed before."

Do not apply the numbers above to systems supporting partial payments or multiple installments without adjusting the model. Invariants must reflect the true effect unit of the actual business.

## 5. Choosing deduplication identity at the right scope

### 5.1. Identity of the received event

An illustrative inbox key can be:

```text
inboxKey = (consumerScope, verifiedSourceScope, eventId)
```

- `consumerScope` separates independent processing functions. Two different business consumers may both need to process the same E-1.
- `verifiedSourceScope` distinguishes sources or source accounts under an authenticated contract.
- `eventId` identifies the event within that source's namespace.

If an event ID is unique only per source account, treating it as globally unique can drop valid events from other accounts. Conversely, trusting an arbitrary `sourceScope` in the body may let a sender bypass deduplication by changing the scope.

### 5.2. Identity of the business effect

An inbox keyed by event ID is insufficient if the same capture P-1 appears in two different events. Constraints may be needed on payment source, account, effect type, and appropriate external transaction identifier.

Do not use only order ID across all event types. An order can have payments, refunds, cancellations, or multiple valid installments. Overly broad keys prevent double-counting by dropping legitimate work.

### 5.3. Content binding

Store a fingerprint or necessary data to detect the same event ID carrying meaningfully different content. Comparison rules should normalize fields equivalent under the contract while preserving business-deciding fields.

Delivery metadata such as delivery attempt count or network trace IDs may legitimately differ. Amount, currency, target object, and transaction identifier must not be excluded from comparison merely to reduce conflicts.

When a content conflict is detected, do not overwrite the old event and proceed. Produce a rejection or quarantine and appropriate investigation, without leaking out-of-scope data via error messages.

## 6. Inbox and effects need consistent boundaries

### 6.1. Processing model in a single transaction

The pseudocode below illustrates a consumer sharing a database between its inbox and business data. This is a design pattern, not a built-in API of any specific library.

```text
verifyEnvelopeAndAllowedSource(message)
command = parseAndValidateBusinessFields(message)

result = transaction:
    insert inboxKey with content fingerprint using an atomic uniqueness rule

    if the same completed event already exists:
        require equivalent bound content
        return ALREADY_PROCESSED

    load target order in the verified tenant scope
    validate source authority, payment reference, amount and state

    if the same business effect already exists:
        require consistency with that effect
        record this event as completed without applying the effect again
        return ALREADY_APPLIED

    record payment effect
    update order according to business rules
    append fulfillment event to outbox
    mark this inbox event completed
    commit

acknowledge delivery only after the transaction outcome is known
```

Unique-constrained insertion and reading concurrent outcomes must be implemented appropriately for the database in use. Do not catch any SQL error and keep running inside a transaction that may already be marked aborted.

If the transaction rolls back before commit, neither processing proof nor effects inside the transaction may appear as completed work. If commit succeeds, redelivery can recognize the prior outcome.

### 6.2. A "seen" flag does not equal "completed"

Two error-prone decoupled patterns:

```text
write processed -> process dies -> no effect yet -> next time skipped
```

```text
create effect -> process dies -> processed not written -> next time duplicated
```

A design registering intake in a separate transaction can be valid, but it requires a lifecycle—such as in-progress, completed, or needs-recovery—along with proper takeover mechanisms. Tests must not treat the mere existence of an inbox record as evidence that the effect completed.

## 7. Failure scenario between commit and ACK

This is the core case because redelivery can appear after a completely successful execution.

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Deliver E-1
    C->>D: Write inbox, capture, order state, outbox
    C->>D: COMMIT
    D-->>C: Success
    C--xB: ACK not recorded by broker
    B->>C: Redeliver E-1
    C->>D: Check processed identity and content
    D-->>C: E-1 already completed
    C-->>B: ACK, do not reapply effect
```

Expectations after redelivery: capture P-1, total amount, and fulfillment entitlement remain identical to after the first success. Delivery count logs may increase; logical effect counts must not increase against policy.

Throwing an exception before commit does not represent this case. You must establish evidence that commit succeeded and then block the ACK from being recorded or inject a failure at the equivalent boundary in the test environment.

If the connection drops during commit, the consumer may not know whether the commit occurred. Do not ACK as if nothing happened or delete processing proof solely based on a timeout. Redeliveries must be adjudicated via durable data and appropriate business constraints.

ACKing before necessary work is durably saved can lose operations when a process crashes. Deduplication and non-loss of work must be tested together.

## 8. Producer outbox and duplicate publishing

The publishing side also has an uncertainty window: the database committed the event to send, the broker accepted it, yet the producer has not marked sending complete.

With an outbox, writing business changes and the event to publish can sit in the same transaction. A worker reads the event and sends it to the broker. If the same logical event must be resent, required identifiers should be preserved per contract rather than generating a new business event just for a new technical send.

Cases to test:

1. Source transaction rolls back: no corresponding committed logical event.
2. Source transaction commits, worker has not run: event can still be sent after recovery.
3. Broker accepts but confirmation is lost: producer can republish without the consumer double-applying effects.
4. Producer sends successfully but fails marking outbox: subsequent send still identifies the same logical event.
5. Two workers publish concurrently: downstream effects still obey invariants.

An outbox row does not prove the broker delivers only once. A broker offering deduplication within some scope also does not automatically prove database or external service effects fall under that same guarantee.

Tests must clearly state which boundary was verified: source data, publishing, delivery, or downstream effect. Avoid concluding "the whole system processes only once" from one local feature.

## 9. Concurrent duplicate deliveries and worker recovery

### 9.1. Two consumers receive the same identity

Have two instances or independent tasks process E-1 nearly simultaneously. Both may read "not in inbox yet" if the mechanism is check-then-insert without an atomic constraint.

Expectations once operations finish:

- Only one logical effect for P-1 in the example.
- Bound content is not overwritten.
- Inbox, ledger, order, and outbox records are consistent.
- Competing requests or deliveries that lose the race are retried, validly skipped, or handled per contract without losing valid effects.

If two different event IDs both describe P-1, run that variant too to test business identity constraints. Constraints by event ID alone do not resolve that case.

### 9.2. Expired lease does not prove old worker died

A worker can stall, lose job ownership, and then resume after a new worker takes over. Construct this test schedule controllably to verify the old worker creates no extra effects outside current ownership.

Fencing/generation mechanisms, conditional updates, or controls at the effect-creation point must be evaluated per design. Merely waiting for a lease to expire and letting a new worker run is insufficient if the old worker can still call external services.

### 9.3. Do not create deadlocks in tests yourself

Synchronization points need deadlines and release paths. If worker A already holds a lock that B needs, do not require B to pass through that lock before letting A proceed. A correct implementation may intentionally serialize at that point.

Record meaningful milestones to know whether the test created overlap or merely ran sequentially. Seeing no failure across many runs is no substitute for evidence of reaching the hazardous schedule under test.

## 10. Effects outside the database and downstream consumers

If a consumer calls external shipping, payment, or refund services, local transactions do not automatically cover effects there.

Scenario to test:

```text
external service creates effect for operation X
  -> response lost or internal result write fails
  -> message redelivered
  -> consumer continues with the same business identity for X
```

If the external service supports deduplication by identifier, tests must confirm the application uses the right identifier and contract. If a lookup mechanism exists, test both occurred outcomes and uncertain states.

Do not create a new X solely because a call timed out. Do not treat an internal database rollback as having undone an external shipment or refund.

Test doubles for external services should record both call count and accepted effect count. Multiple technical calls may be legitimate alongside a single effect. Conversely, a single inbox row can still accompany two external effects if calling and recording results are improperly coordinated.

If the design uses compensation, the compensating operation also needs its own state, permissions, and idempotency. A failed or redelivered compensation must not silently create new problems.

## 11. Invalid messages and object-level authorization

### 11.1. Prevent pre-emptive identity hijacking

An unauthenticated message might try using a real message's event ID. If the system writes "processed" before verifying the source, a sender could cause a subsequent legitimate message to be skipped.

Test that unauthenticated or out-of-scope data cannot arbitrarily consume the deduplication identity of valid work. Which boundary verifies the source and which trusts verification results must be designed clearly.

### 11.2. Altering tenant, order, or amount

Replay the same event ID with modified content, use a source authorized only on organization A while claiming an object in B, or use a payment reference not tied to the target order.

Expectations are no history overwriting and no out-of-scope business entitlement creation. Do not use metadata like `redelivered=true` to bypass content or permission checks on an unbound message.

If payment evidence does not match expected amount or currency, do not automatically mark the order paid merely because the event type is named `PaymentCaptured`. Handle mismatches per policy without losing the trail of a real financial effect needing reconciliation.

### 11.3. Do not infinitely retry terminal errors

Distinguish transient errors, content conflicts, invalid data, and unauthorized sources. Limit retries for transient errors; unprocessable messages must be quarantined, rejected, or terminally handled per contract.

If ACKing to finish after routing to quarantine, verify that needed investigative data has been durably stored per policy. Do not blindly ACK and lose the trail, nor let a poisoned message loop infinitely and starve valid work.

## 12. Dead-letter queues, expired data, and event ordering

### 12.1. Reprocessing from dead-letter queue

Re-executing messages from an error area must not implicitly bypass the inbox or disable permission checks. Preserve necessary business identifiers; if editing content, have a workflow distinguishing old messages from authorized corrective commands.

Test sending an already-completed E-1 through the reprocessing path. Expect no second capture or shipping entitlement. Also test a previously incomplete message to confirm the recovery path can still perform valid work.

### 12.2. Retention window of deduplication data

Inbox retention should match redelivery, retry, recovery windows, and business requirements. Old messages may be replayed from archives or operational tools longer than a short cache TTL.

After deduplication data is pruned, long-term constraints on transactions or objects must still hold within policy scope. Deleting an event ID does not turn an old payment into a new payment.

Test near and past expiration using a controllable time source in an appropriate environment. State clearly what remains guaranteed after the retention window ends, rather than assuming all replays are supported infinitely.

### 12.3. Duplication differs from out-of-order delivery

Receiving an old state event after a new event can regress an object's state, even if the two event IDs differ and both are source-valid. Deduplication alone does not solve ordering.

Generate schedules with both duplicate deliveries and reordered events per source contract. Verify versions, state machines, or reconciliation processes used by the system. Do not simply drop every late-arriving event if it carries a real financial effect needing recording.

## 13. Designing the fault-injection test suite

A starter matrix can be:

| Code | Fault point or variant | Primary expectation |
| --- | --- | --- |
| D01 | Deliver E-1 twice sequentially | One effect, consistent historical outcome |
| D02 | Consumer commits, ACK lost | Redelivery applies nothing extra |
| D03 | Write inbox then fail before effect in same transaction | Rollback does not lose opportunity to reprocess |
| D04 | Write ledger then fail before commit in same transaction | No partial committed ledger |
| D05 | Two consumers process same E-1 concurrently | One effect, no content overwrite |
| D06 | Two event IDs both describing P-1 | Do not record same capture twice |
| D07 | Producer loses confirmation from broker | Republish keeps necessary identity, downstream does not double-apply |
| D08 | Worker dies after external effect, before recording result | Recovery tracks or reconciles same operation |
| D09 | Inbox store unavailable | Do not assume unprocessed and create uncontrolled effects |
| D10 | Replay from dead-letter queue or after restart | Preserves invariants and still completes unfinished work |
| D11 | Same event ID with changed content | Detects conflict, does not alter prior effect |
| D12 | Same event ID string in two valid source scopes | Does not drop events due to overly broad key |

Each case needs committed fixtures, source identity, and clear expected outcomes. For concurrent consumers, use genuinely independent transactions or instances; an outer test-framework transaction can mask commit and locking behavior.

Use control points inside the application to reproduce failures at deterministic positions, while distinguishing them from real network or broker errors. Throwing an exception before commit does not verify lost ACK after commit. Mocking a callback twice also does not prove the integrated broker's redelivery and recovery mechanics work as expected.

Wait points and external calls need deadlines. Canceling a task on the test runner does not prove remote requests stopped; identify or isolate still-running work before cleaning fixtures.

### 13.1. Specification for post-commit lost ACK case

Case D02 should demonstrate both the committed checkpoint and evidence the broker actually redelivered. The pseudocode below is a specification for a test harness, not an API of a specific broker or framework. The harness uses manual ACK and a test-only breakpoint placed after transaction commit but before the consumer sends ACK.

```text
fixture = commitFixture(
    tenant = A, order = O1, installment = I1,
    payment = P1, expectedAmount = 300000, currency = VND
)
message = validPaymentCaptured(eventId = E1, payment = P1)

try:
    workerA = startConsumer(
        manualAck = true,
        pauseOnce = afterCommitBeforeAck(E1)
    )
    publish(message)
    awaitWithDeadline(workerA.reachedPause(E1))

    beforeRedelivery = readCommittedSnapshotUsingNewConnection(fixture)
    assert beforeRedelivery.paymentCount(P1) == 1
    assert beforeRedelivery.paidAmount(I1) == 300000
    assert beforeRedelivery.outstandingAmount(I1) == 0
    assert beforeRedelivery.orderState(O1) == PAID
    assert beforeRedelivery.fulfillmentOutboxCount(O1) == 1
    assert beforeRedelivery.inboxState(E1) == COMPLETED

    terminateWithoutGracefulAck(workerA)
    awaitWithDeadline(brokerCanRedeliver(E1))
    workerB = startConsumer(manualAck = true)
    awaitWithDeadline(workerB.observedBrokerDelivery(E1))
    awaitWithDeadline(scenarioReachedDefinedCompletion(fixture))

    afterRedelivery = readCommittedSnapshotUsingNewConnection(fixture)
    assert afterRedelivery.paymentCount(P1) == 1
    assert afterRedelivery.paidAmount(I1) == 300000
    assert afterRedelivery.outstandingAmount(I1) == 0
    assert afterRedelivery.orderState(O1) == PAID
    assert afterRedelivery.fulfillmentOutboxCount(O1) == 1
    assert afterRedelivery.inboxState(E1) == COMPLETED
    assert observedBrokerDeliveries(E1) >= 2
finally:
    releaseAllTestGates()
    stopAndAccountForRemainingScenarioWork()
    cleanFixtureOnlyAfterWorkIsIsolated()
```

`terminateWithoutGracefulAck` must be implemented so the shutdown path does not send an ACK on behalf of the stopping worker. `brokerCanRedeliver` is a condition defined by the broker integration, such as the old connection having closed and the un-ACKed message being eligible for redelivery; it is not a call emitting a fresh copy from the test. Evidence that worker B received E1 must come from a broker delivery tied to the running fixture.

In this fixture, the outbox is retained to inspect the logical event row count. If a system deletes rows after sending, use a durable log or corresponding test sink to count created events, rather than concluding no effect from an empty outbox table. If the fulfillment flow is also enabled, the completion condition must include that flow and the oracle must verify actual fulfillment entitlements or effects.

Wait functions all have deadlines and record reached milestones. If worker A never reached the post-commit point, the test has not reproduced D02. If worker B never received the redelivery, the test also lacks evidence for lost ACK; do not rely solely on database assertions to mark it passing.

### 13.2. Control cases so valid work is not masked

Alongside fault cases, include control inputs with clearly differentiated outcomes:

| Control input | Outcome to verify |
| --- | --- |
| E1 fully rolled back before commit then redelivered | Next attempt still completes one capture P1 and fulfillment entitlement per fixture |
| E2 has a different event ID yet still describes P1 | Records receipt of E2 per design without adding another P1 capture |
| E3 describes a genuinely distinct capture P2 | Recorded or routed to reconciliation per policy; do not merge P2 into P1 solely because same order |
| A valid event from source B sharing the same event ID string as E1 from source A | Processed independently when contract states event IDs are unique only per source |
| Valid refund event for the same order after payment | Follows refund state machine and permissions; not blocked solely because order ID appeared before |

Each input needs its own fixture and expectation. Do not reuse O1's amounts or fulfillment entitlement counts across every scenario if multi-payment, refund, or reconciliation policies change valid outcomes.

## 14. Oracle, metrics, and observation endpoints

An oracle is the basis for determining whether a result is right or wrong. For duplicate messages, at least the following layers are needed depending on scenario scope:

| Layer | Evidence |
| --- | --- |
| Receipt and authentication | Valid source, content not altered outside contract |
| Inbox | Bound identity and content, proper completion status |
| Business ledger | Exact count of entries and total value matching real transactions |
| Object | Valid state, revision, and fulfillment entitlement |
| Outbox | Exact count of logical events to emit, none lost after recovery |
| Downstream consumer or external service | Exact count of effects, not just call count |
| Audit | Trail sufficient for investigation and leaks no secrets |

Compute expectations independently from fixtures and policy, without calling the same production function that determines "is it a duplicate." In the O-1 example, the amount is `300000 VND`; there is no need to invoke the ledger-posting function to compute the expected outcome.

Read committed data using an appropriate context. Observing an in-memory object or stale cache is insufficient to conclude what a transaction wrote.

Useful metrics include delivery count, logical event count, applied effect count, duplicate-skip count, content conflicts, retries, quarantined messages, and age of in-flight work. A high duplicate-skip rate is not automatically a success if the system is simultaneously dropping unfinished work.

Define completion points based on related operations and downstream work. An empty queue is insufficient if pulled messages remain unfinished or external requests are still running.

Wait on conditions with deadlines. If a deadline expires with results still hanging, report inconclusive or a recoverability defect; do not mark passing merely because no duplicate effect was visible at that moment.

## 15. Reporting bugs and turning them into regressions

Reports must show the broken invariant, not just state "consumer was called twice." A valuable report is: after a lost ACK, the same capture P-1 was recorded twice, total payment became `600000 VND`, and two fulfillment entitlements were created for O-1.

Save scenario ID, test source, event ID, business operation ID, fault injection point, delivery schedule, and committed snapshots. Mask tokens, signing keys, and private payloads. For external effects, record test operation identifiers and evidence from the corresponding test double or integration environment.

Distinguish:

- Business protection defect: double-application, lost work, wrong state, or unauthorized elevation.
- Flawed oracle: merging two genuinely distinct effects into one duplicate, or observing too early.
- Flawed fixture: source, state, or references not matching preconditions.
- Inconclusive environment: fault point did not fire or work outcome remains undetermined.

Minimize to the smallest number of deliveries and fault points. Keep the regression case after fixing, alongside a control case proving valid never-processed events can still complete.

Do not modify tests to accept duplicate effects solely because the transport mechanism permits redelivery. Redelivery may be normal behavior; how many business effects get applied must still follow the application's contract.

## 16. Checklist for message duplication failure

- Distinguished logical events, deliveries, and business effects.
- Defined keys across consumer, authenticated source, and appropriate event ID.
- Added business constraints for when multiple events describe the same effect.
- Avoided overly broad deduplication that drops other valid events on the same object.
- Tested same event ID with altered content and across different scopes.
- Tested pre-commit rollback, post-commit lost ACK, and uncertain commit outcomes.
- Tested concurrent duplicate deliveries, restarts, and stale workers resuming after recovery.
- Verified source outbox, target inbox, and relevant downstream effects.
- Observed external services by accepted effect count, not just call count.
- Tested retry paths, dead-letter queues, and deduplication data expiration per risk.
- Defined observation completion points with deadlines and handling for still-running work.
- Retained valid control cases to prove the system does not avoid duplicates by dropping work.

Message duplication failure testing proves its value when it demonstrates multiple deliveries do not turn into multiple unauthorized effects, while valid work still completes. Evidence must link event identity to transactions, business state, and actual effects across the entire processing flow.

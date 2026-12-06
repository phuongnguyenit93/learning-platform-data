# Preventing Duplicate Service Processing When Confirmation Is Resubmitted

In the **Data and Transactions** chapter, this lesson explains how to protect a confirmation operation when the same request can reach the service multiple times. In a Spring Web Flow journey, a user may click the button twice, the browser may resubmit a POST, the network may time out after the server already committed, or the client may retry automatically. If every request creates a new order, booking, or transaction, business data gets duplicated.

The **SPRING_WEB_FLOW** module uses states, events, transitions, and subflows to model multi-step workflows; form binding and validation collect data across requests. However, a `confirm` event can be resent at the HTTP layer, or the service may be called from multiple entry points. Therefore, duplicate protection must be enforced at the service/domain boundary and backed by transactions and data constraints.

## 1. Why can a confirmation event arrive multiple times?

Suppose a user reviews an order and clicks **Confirm**. The browser sends a POST containing `_eventId_confirm`. The server processes it successfully, creates the order, and commits the transaction, yet the response is lost in transit. Unaware that the operation succeeded, the user clicks again. The second request hits the server while the first order already exists.

Similar scenarios include:

- The user double-clicks the confirm button or presses Enter multiple times.
- A browser, proxy, or mobile app retries over an unstable connection.
- The user refreshes or resubmits the form past the browser's resubmit warning.
- Two tabs submit events for the same order or draft.
- A flow execution resumes after a timeout while the earlier request already committed.
- A message or background job is redelivered after a worker fails to acknowledge it.

This is normal behavior in distributed systems: the application cannot always be sure whether the client received the response. Never rely on assuming a request is delivered only once.

## 2. What is idempotency?

An **idempotent** operation produces the same business outcome whether the same intent is sent once or multiple times. If the same confirmation request is resent, the system returns the previously created result instead of creating another order or repeating side effects.

Examples:

| Request attempts for one intent | Expected outcome |
|---|---|
| First submission | Creates one confirmation and records the result. |
| Resent after response was lost | Returns the previously saved confirmation. |
| Near-simultaneous double-click | Only one business state transition commits. |
| Retry after error prior to commit | Later request can execute the operation if the prior attempt rolled back completely. |
| Reusing same key with different payload | Rejected, because one key cannot represent two different intents. |

Idempotency does not mean every request always returns identical HTTP status codes or identical response bytes. What must stay consistent is the business outcome and controlled side effects. The first request may return a newly created result; repeated requests may return the same resource ID or stored receipt.

## 3. Why must protection live in the service/domain layer?

You can disable the UI button after the first click, but that is merely a UX improvement. Users can still send requests directly, open multiple tabs, or retry from another client. Checking the event inside the flow is also insufficient, because the same business logic may be invoked by controllers, APIs, background jobs, or another flow.

The service/domain knows the semantics of the operation: which order is confirmed, which state transitions are allowed, which resources are consumed, and which result was already produced. Thus, the service must guard the operation itself before writing data.

The flow still orchestrates events and states. Upon receiving `confirm`, the flow calls the command service; the service verifies permissions, validity, idempotency, and transactions. The flow uses the service result to route to the confirmation or error screen.

## 4. Using an idempotency key for a confirmation intent

Each confirmation intent needs a unique key, commonly called `idempotencyKey` or `confirmationKey`. This key is generated on the server and bound to a single business confirmation attempt. Every retry of that same intent must reuse that exact key.

Key rules:

- Generate the key once when the confirmation intent begins; never generate a new key on every button click or request retry.
- Keep the key in flow scope throughout the execution so subsequent requests use the same value.
- If the flow execution can expire while the user can resume a draft, store the key or command intent server-side so a new flow can reuse it.
- Scope the key to the actor and operation type; optionally include the resource ID for tighter isolation.
- Never use session ID, flow execution key, or a client-chosen value as the sole proof of idempotency.
- Never put secret keys or sensitive info into URLs; pass them in the request body and keep them in server-side state whenever possible.

Example generating the key at flow start:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="orderId" type="java.util.UUID" required="true"/>

    <on-start>
        <evaluate expression="confirmationKeyFactory.createForOrder(flowScope.orderId)"
                  result="flowScope.confirmationKey"/>
    </on-start>

    <view-state id="review" view="order/review">
        <transition on="back" to="editOrder"/>
        <transition on="confirm" to="confirmOrder"/>
    </view-state>

    <action-state id="confirmOrder">
        <evaluate expression="orderConfirmationService.confirm(flowScope.orderId, currentActor.userId, flowScope.confirmationKey, flowScope.orderForm)"
                  result="flowScope.confirmationResult"/>
        <transition on="success" to="confirmed"/>
    </action-state>

    <end-state id="confirmed" view="order/confirmation"/>
</flow>
```

`confirmationKeyFactory` and `currentActor` are illustrative beans. The actor must come from the authenticated principal, not from a hidden field. When the user resends the event in the same flow, `flowScope.confirmationKey` stays unchanged. If a new flow execution must resume the same intent after the old execution expired, the service must restore the key from the server-side command/draft record rather than blindly generating a new key.

## 5. Storing receipts and unique constraints in the database

The service needs a receipt or command record to know whether a key has already been processed. You can dedicate a table to idempotent commands:

```sql
CREATE TABLE command_receipt (
    idempotency_key UUID NOT NULL,
    actor_id        VARCHAR(100) NOT NULL,
    operation       VARCHAR(80) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    result_id       UUID NULL,
    created_at      TIMESTAMP NOT NULL,
    completed_at    TIMESTAMP NULL,
    CONSTRAINT uq_command_receipt
        UNIQUE (actor_id, operation, idempotency_key)
);
```

`operation` distinguishes command types, e.g., `ORDER_CONFIRM` or `BOOKING_CONFIRM`. `request_hash` hashes normalized command-significant data; it detects cases where the same key is reused with a different payload. `result_id` points to the created business result. Data types, hash length, and SQL syntax should match your actual database.

The unique constraint is a mandatory guardrail. Code that simply runs `findByKey()` then `insert()` is unsafe: two transactions can both query before either writes, both concluding the key does not exist yet. A unique constraint forces the database to accept at most one record for the key's scope.

## 6. Processing workflow in the service

A confirmation command can follow these steps:

1. Obtain the actor from the security context and verify permission to act on the resource.
2. Normalize command inputs and compute `request_hash` from relevant business fields.
3. Atomically register the key via a unique-constrained insert/claim.
4. If the key exists, compare hashes. Reject if hashes differ; return the stored result if hashes match and processing finished.
5. If this is the first run, check domain state and apply changes inside the transaction.
6. Persist the business result, mark the receipt complete, and write any outbox event inside the same transaction.
7. Commit. If the response is lost, retried requests look up the receipt and return the saved result.

Authorization checks still must run before returning a stored receipt. If merely knowing a key granted access to the result, another actor might guess or retrieve a receipt they do not own.

## 7. Example service with an atomic repository claim

The example below defines the contract the repository must provide. `claimOrLoad` is not a built-in Spring Data API; your application must implement it using an appropriate database statement that enforces the unique constraint and handles contention inside the transaction.

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {

    private final OrderRepository orderRepository;
    private final OrderAccessPolicy accessPolicy;
    private final CommandReceiptRepository receiptRepository;
    private final CommandHasher commandHasher;
    private final OrderOutboxRepository outboxRepository;

    public OrderConfirmationService(
            OrderRepository orderRepository,
            OrderAccessPolicy accessPolicy,
            CommandReceiptRepository receiptRepository,
            CommandHasher commandHasher,
            OrderOutboxRepository outboxRepository) {
        this.orderRepository = orderRepository;
        this.accessPolicy = accessPolicy;
        this.receiptRepository = receiptRepository;
        this.commandHasher = commandHasher;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public ConfirmationResult confirm(
            UUID orderId, String actorId, UUID key, ConfirmOrderForm form) {

        var order = orderRepository.findByIdForUpdate(orderId)
                .orElseThrow(OrderNotFoundException::new);
        accessPolicy.assertCanConfirm(actorId, order);

        String requestHash = commandHasher.hash(
                orderId, form.getDeliveryOption(), form.getAcceptedQuoteVersion());

        var claim = receiptRepository.claimOrLoad(
                actorId, "ORDER_CONFIRM", key, requestHash);

        if (claim.isExisting()) {
            if (!claim.requestHash().equals(requestHash)) {
                throw new IdempotencyKeyReuseException();
            }
            if (claim.isCompleted()) {
                return ConfirmationResult.from(claim.resultId());
            }
            return ConfirmationResult.inProgress();
        }

        order.assertConfirmable();
        order.confirm(form.getDeliveryOption(), form.getAcceptedQuoteVersion());
        var confirmation = orderRepository.saveConfirmation(order);

        outboxRepository.addOrderConfirmed(confirmation, key);
        receiptRepository.complete(claim.id(), confirmation.getId());

        return ConfirmationResult.confirmed(confirmation);
    }
}
```

The repository, policy, hasher, and domain methods are illustrative components. `findByIdForUpdate` locks the record within the transaction; it can be replaced by optimistic locking or conditional updates when appropriate. `claimOrLoad` must rely on database atomicity—never simulate it with a separate read followed by a write without a unique constraint.

In this synchronous example, claiming, mutating the order, saving the confirmation, writing the outbox, and completing the receipt all share one transaction. If the transaction rolls back, both the claim and domain edits roll back. If the transaction commits and the response drops, the subsequent request sees the completed receipt and returns the result.

## 8. Handling contention when two requests arrive concurrently

Idempotency is not just for delayed retries. Two requests can arrive almost simultaneously carrying the same key. Both must compete at the database to claim the key.

Two common implementation approaches:

- **Unique-constrained insert:** the first transaction inserts the receipt; the second waits or hits a unique conflict depending on the database. Once the winning transaction commits, the losing request reads the completed receipt and returns that result.
- **Atomic upsert/claim or row lock:** use database-specific syntax to create or lock the receipt by key, then read status within the same transaction.

Do not rely solely on `synchronized` or an in-memory JVM map. That provides no protection across multiple app instances, restarts, or multi-node command processing.

With JPA, if `save()` on a receipt triggers `DataIntegrityViolationException`, the current transaction may already be marked rollback-only. Never catch that exception inside the same transaction and keep writing the order as if nothing happened. Let the losing transaction roll back, then read the committed receipt in a fresh transaction and return the corresponding result. Exact details depend on the database and how the transaction manager handles failures.

For long-running or asynchronous commands, you can store a `PROCESSING` status with a lease/heartbeat. Specify lease expiration, how another worker takes over, and how to verify whether the prior run finished. Never leave a `PROCESSING` record hanging forever with no recovery mechanism.

## 9. Distinguishing legitimate retries from improper key reuse

A key identifies one specific confirmation intent. If the same key is submitted with different data, the service must reject it instead of returning the old receipt or silently executing the new payload.

For example, the first attempt confirms an order with `STANDARD` shipping; a retry later sends the same key switched to `EXPRESS`. That is no longer a retry of the same command. Mismatched `request_hash` values must trigger a conflict error or require creating a fresh confirmation intent after user review.

Compute the hash from normalized, business-meaningful fields: resource ID, user choices, quote version, or mutable command fields. Avoid hashing raw JSON if field ordering, whitespace, or irrelevant fields can vary. Never store raw sensitive payloads solely to compare requests.

## 10. Coordinating transactions and external side effects

A database transaction protects changes within that same database. It cannot automatically roll back sent emails, payments captured by a provider, or messages published to another system.

For external side effects, use a transactional outbox:

1. Inside the confirmation transaction, save the order/confirmation, the receipt, and an outbox event with a stable event ID.
2. Commit everything together.
3. A worker reads the outbox and dispatches messages or calls external systems.
4. The worker marks it sent; on retry, pass the event ID or corresponding idempotency key to the receiving system.
5. Consumers must also deduplicate, because message brokers can redeliver messages.

Never send emails or call a payment gateway before the database commits hoping a transaction rollback will undo them. When payment is multi-step, track `PENDING`, `SUCCEEDED`, `FAILED` states and compensating actions per business design. Use provider-supported idempotency keys whenever available.

## 11. Choosing key scope and retention window

Receipts must remain stored at least as long as the system permits retries or users can resend requests. Deleting receipts too early allows an old retry to be mistaken for a brand-new command and produce duplicate effects.

When designing retention, consider:

- Lifetimes of flows, drafts, and sessions.
- Retry windows of browsers, mobile clients, gateways, or job queues.
- Transaction audit and retention compliance rules.
- Which data must be kept to return results and which can be purged/anonymized.
- How expired keys behave once the domain resource is already completed.

For critical operations like order confirmation or payment, final domain state and unique constraints on business IDs should still block a second execution even after the idempotency receipt expires. The idempotency key guards requests; domain invariants guard business rules.

## 12. Integrating with Spring Web Flow

In the flow, the confirmation event should invoke the command service once along the transition/action-state. If the flow re-renders the screen or receives duplicate requests, the key must stay stable. The service must never assume SWF will fire the transition strictly once.

Outcomes can be handled as follows:

| Service outcome | Flow behavior |
|---|---|
| `CONFIRMED` | Transition to end-state displaying the receipt. |
| `ALREADY_CONFIRMED` | Display the exact receipt created earlier. |
| `IN_PROGRESS` | Display in-progress status and allow polling/rechecking. |
| Key reused with different payload | Display conflict error and require a fresh intent. |
| Fixable business error | Return to an appropriate state for user correction. |
| Transient system failure | Keep retry capability with the same key after checking commit status. |

Never generate a fresh key each time a transition re-runs. If the service times out and the flow does not know whether the transaction committed, retry with the same key or query the receipt before creating a new command. Never use the flow execution key as a business key, since one command can be submitted from different executions.

## 13. Testing idempotency

Tests must prove both sequential and concurrent request behavior:

| Scenario | Expected outcome |
|---|---|
| Send key once | Creates one confirmation and one outbox event. |
| Resend same key and payload after success | Returns same confirmation ID; creates no new records. |
| Send same key with different payload | Rejects with key reuse/conflict error. |
| Two concurrent requests with same key | Only one transaction applies changes; the other gets stored result or in-progress status. |
| Two different keys confirming one order | Domain invariant blocks confirming the order a second time. |
| Transaction rolls back before commit | No completed receipt or partial domain edits; retry can succeed. |
| Commit succeeds but response is dropped | Retry reads receipt and returns stored result. |
| Worker sends outbox then loses acknowledgement | Retry causes no duplicate side effects at consumer/provider. |
| Different actor uses a known key | Forbidden from reading another actor's receipt or data. |
| Receipt past retention while order is complete | Domain state still blocks creating a second confirmation. |

Recommended test types:

1. Unit tests for command normalization, request hashing, and domain rules.
2. Integration tests against a real or equivalent database verifying unique constraints and transactions.
3. Concurrency tests with two transactions/threads racing to claim one key.
4. Service retry tests simulating dropped responses after commit.
5. Flow execution tests confirming repeated `confirm` events reuse the same key.
6. Outbox/consumer tests verifying redelivered messages do not duplicate side effects.

Do not merely mock `CommandReceiptRepository` and assert the service method was called once. Database tests are required to prove the unique constraint holds under real contention.

## 14. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Disabling only the confirm button | Direct requests or retries still create duplicates. | Enforce protection in the service and database. |
| Generating a new key on every retry | Each request looks like a brand-new intent. | Keep one stable key per command. |
| Using flow execution key as idempotency key | Same operation from another execution is not recognized as duplicate. | Use a domain-command-level key. |
| Calling `findByKey()` then `insert()` only | Race condition when two requests check concurrently. | Unique constraint and atomic claim. |
| Same key without checking request hash | Changed payload mistakenly receives old outcome. | Compare hashes and reject mismatched key reuse. |
| Catching unique error and continuing in broken transaction | May commit inconsistent state or hit rollback-only. | Roll back losing request and read receipt in a fresh transaction. |
| Sending emails/payments inside transaction before commit | External side effects do not roll back with the DB. | Transactional outbox and consumer idempotency. |
| Deleting receipts too early | Late retries can trigger duplicate work. | Align retention with retry window and keep domain invariants. |

## 15. Pre-production checklist for commands

- [ ] Clearly define one business intent and which requests share its key.
- [ ] Keys are server-generated and remain stable across retries, refreshes, and flow resumes.
- [ ] Keys are scoped appropriately by actor/operation/resource.
- [ ] Service checks authorization before returning a stored receipt.
- [ ] Request hash is computed from a normalized payload and compared when a key already exists.
- [ ] Database enforces a unique constraint; claim operations are atomic.
- [ ] Domain updates, receipts, and outbox commit atomically.
- [ ] Concurrent requests and unique-constraint errors are handled cleanly.
- [ ] Post-timeout retries reuse the key and retrieve committed outcomes.
- [ ] Consumers or external systems enforce duplicate-side-effect protection.
- [ ] Receipt retention matches retry windows and audit policies.
- [ ] Domain invariants still prevent duplicate business actions after keys expire.
- [ ] Database integration tests and real concurrency tests are in place.

## 16. Conclusion

When confirmation events can be resent, the flow alone cannot guarantee single execution. Generate a stable idempotency key per business intent, pass that key through the flow to the command service, persist a unique-constrained receipt, and apply domain changes inside a transaction. When duplicate requests arrive, the service verifies actor and payload and returns the stored outcome. For concurrent requests or non-database side effects, combine atomic claims, an outbox, and consumer-side idempotency. This design lets confirmations be retried safely without creating duplicate orders, transactions, or notifications.

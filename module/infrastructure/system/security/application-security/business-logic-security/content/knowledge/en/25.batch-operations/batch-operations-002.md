# Batch item isolation

## 1. What does item isolation protect?

In the **Batch Operations** chapter of Business Logic Security, batch item isolation means keeping the identity, input data, authorization decisions, state transitions, errors, and results of each element from bleeding into another element.

A `for` loop does not create isolation. Running each item on a separate thread is also not enough. Bugs can appear across many layers: accidentally using the tenant from the previous item, reusing a mutated entity, unintended shared rollback, recording a success status before commit, or retrying the entire batch and repeating the effects of already-completed items.

Consider an API to cancel multiple orders. The contract of the example is to process each eligible order independently:

| Item | Initial data | Expected result |
| --- | --- | --- |
| A | Actor permitted to cancel, order pending and version matches | Cancel order, release reservation exactly once |
| B | Order belongs to another tenant | No effect, do not disclose order details |
| C | Actor permitted to cancel, but version is stale | Do not write based on stale data |
| D | Actor permitted to cancel, data valid | Can still succeed even though B and C are rejected |

The goal of this lesson is to design processing boundaries to uphold invariants such as per-object authorization, state machines, inventory reservation counts, transactions, and idempotency when a single request contains multiple commands.

## 2. First, define the independent business unit

### 2.1. A JSON item is not necessarily the transaction unit

One item may involve multiple changes that must go together. Canceling an order may require:

```text
transition order state
+ record cancellation log
+ mark reservation released
+ update related quantities
+ write outbox
+ write deduplication receipt
```

If only the order state is committed while the reservation is left unhandled, the item is incomplete even though the loop has moved on to the next element.

Conversely, two items may belong to the same aggregate or jointly satisfy a group-wide condition. For example, transferring two legs of an asset to form a balanced transaction cannot be treated as two independent commands just because the client sent two lines.

### 2.2. Distinguish three processing models

| Model | Success boundary | Meaning when one element fails |
| --- | --- | --- |
| Whole batch atomic | All items accepted together or rolled back together | No item retains business changes |
| Per-item independent | One transaction per complete business unit | Other items may succeed per contract |
| Per-dependent-group | One transaction per defined group | Whole group rolls back; other independent groups can proceed |

This lesson focuses on the per-item independent and independent-group models. Do not apply separate per-item transactions to an API that promises whole-batch atomicity and treat it as an internal optimization.

### 2.3. Isolation does not eliminate shared resources

Two items that are independent in outcome can still consume the same quota or modify the same inventory row. Total constraints must be protected using locks, conditional updates, constraints, or appropriate concurrency mechanisms on the shared resource.

If both A and D are canceled and release two different reservations, each reservation needs exactly one release. If both point to the same reservation due to anomalous input data, the domain mechanism must not add the quantity back twice. Aggregate boundaries must reflect real relationships, not just client-claimed ones.

## 3. Information layers that must be isolated

| Layer | Typical bug | Design mechanism |
| --- | --- | --- |
| Identity and tenant | Later item uses previous item's tenant or privileges | Trusted, explicitly scoped context passed intentionally |
| Payload | Reused DTO/builder causes ID or amount overwrite | Immutable input, per-item structural validation |
| Object permission | Checks first item and applies to all | Per-unit actor–action–resource decision |
| Transaction | Failure in B rolls back A, or B commits partially | Contract-aligned transaction boundaries |
| ORM memory | Failed entity remains in context and flushes on next item | Transaction-scoped persistence context, never share entities across workers |
| Result | Attaches B's outcome to A's ID | Stable item reference and verified mapping |
| Retry | Retrying batch repeats already-completed items | Receipt and idempotency at the command unit level |
| External effects | Rejected item still sent email/charged payment | Outbox, deduplicating consumer, and reconciliation mechanism |
| Runtime resources | One oversized item starves all workers | Work limits, deadlines, and concurrency caps |

Object-level authorization checks remain mandatory. [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) describes the risk when an application accepts an ID without verifying permission to perform the action on the object. In batch operations, this flaw can be masked because most items in the same request are valid.

## 4. Input, reference, and per-item result contracts

### 4.1. Use stable references

Example request:

```json
{
  "items": [
    {
      "clientRef": "line-A",
      "operationId": "cancel-op-701",
      "orderId": "O-101",
      "expectedVersion": 7
    },
    {
      "clientRef": "line-B",
      "operationId": "cancel-op-702",
      "orderId": "O-102",
      "expectedVersion": 3
    }
  ]
}
```

`clientRef` is used to map results, not as proof of permission. `operationId` identifies command intent to support retries within server-defined scope. `orderId` and `expectedVersion` remain untrusted inputs that must be verified.

In the illustrative contract:

- `clientRef` must be unique within a request and have a length limit.
- Two commands targeting the same object in the same batch are rejected during envelope validation to avoid implicit ordering.
- Same `operationId` with a different payload is treated as a conflict rather than arbitrarily picking one payload.
- Actor and tenant come from the authenticated context and cannot be overridden by an item.
- Completion order may differ from submission order; results always carry explicit references.

If business rules allow multiple sequential commands on the same object, model the order and dependency conditions as an explicit workflow. Do not rely on the current stream happening to run sequentially.

### 4.2. Separate envelope errors from item business errors

An unparseable body, an over-limit list, or lack of permission to use the batch feature can cause the entire request to be rejected before processing. Do not start writing item A before knowing whether the rest of the request structure is valid, unless a streaming API explicitly defines that mechanism.

Once the envelope is valid, errors such as unauthorized item, stale version, or non-cancellable state are mapped according to the per-item contract.

### 4.3. Do not tie item success to the overall HTTP status

A batch response can describe multiple outcomes:

```json
{
  "results": [
    { "clientRef": "line-A", "outcome": "SUCCEEDED", "receiptId": "R-701" },
    { "clientRef": "line-B", "outcome": "REJECTED", "code": "NOT_PROCESSABLE" }
  ]
}
```

This is an example format, not a standard schema for every API. Error codes must reflect what the caller is authorized to know. For a cross-tenant ID, do not return owner, state, or order amount just to explain why it was not processed.

If a job runs asynchronously, job acceptance does not mean items have succeeded. The client needs to track post-commit results and have a way to reconcile after disconnects.

## 5. Separate transactions so errors do not spread beyond scope

### 5.1. Looping inside a shared transaction

```java
@Transactional
public List<ItemResult> processBatch(List<CancelItem> items) {
    for (CancelItem item : items) {
        try {
            cancel(item);
        } catch (RuntimeException ex) {
            // Continue to the next item.
        }
    }
    return results;
}
```

This code does not prove each item has its own transaction. An inner operation can mark the shared transaction rollback-only; earlier "succeeded" results collected in memory will not commit. Or if the exception is swallowed before the rollback mechanism notices, partial changes may still persist.

Do not solve this by catching every exception and continuing. Control transaction boundaries explicitly and only convert to an item result after knowing how the corresponding transaction ended.

### 5.2. Meaning of propagation in Spring

`REQUIRED` can join an existing transaction. `REQUIRES_NEW` uses an independent physical transaction. `NESTED` typically relies on savepoints inside a shared transaction, so work past a savepoint can still be lost if the outer transaction rolls back. Support depends on the transaction manager. See [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

For synchronous best-effort batches, a controllable structure is having the coordinator hold no batch-wide business transaction, while each item opens its own transaction via a service proxy or `TransactionTemplate`.

If using annotations on an item method, do not call `this.processItem(...)` and assume it went through the proxy. Self-invocation behavior in proxy mode is documented at [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

### 5.3. Do not return success before commit

Inside a transaction callback, calling `save()` does not guarantee it has flushed or committed. Outgoing receipts must be based on a completed transaction outcome. Constraint violations, deadlocks, or connection drops at commit can occur after the callback has already constructed an in-memory result object.

If the commit outcome is indeterminate from the application's perspective, do not mark the item definitely failed and create a new command. Check receipts, domain state, or reconciliation mechanisms to determine the outcome before continuing.

## 6. Java illustration with TransactionTemplate

The following example processes each cancel command independently against a single database. No external services are called inside the transaction; instead, an outbox entry is written. Repository and domain types are application components to be implemented.

Configuring a dedicated template for items:

```java
@Bean
TransactionTemplate batchItemTransaction(PlatformTransactionManager manager) {
    TransactionTemplate template = new TransactionTemplate(manager);
    template.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    return template;
}
```

Illustrative processing flow:

```java
public ItemResult processItem(TrustedBatchContext context, CancelItem input) {
    try {
        return Objects.requireNonNull(itemTransaction.execute(tx -> {
            Actor actor = identities.requireActiveActor(
                context.actorId(), context.tenantId());

            Order order = orders.lockInTenant(
                    context.tenantId(), input.orderId())
                .orElseThrow(ItemNotProcessableException::new);
            authorization.requireCancelPermission(actor, order);

            CommandKey key = new CommandKey(
                context.tenantId(), actor.id(), "CANCEL_ORDER", input.operationId());
            String fingerprint = fingerprints.forCancel(input);
            Optional<CommandReceipt> previous = receipts.find(key);
            if (previous.isPresent()) {
                previous.get().requireFingerprint(fingerprint);
                return ItemResult.succeeded(
                    input.clientRef(), previous.get().id());
            }

            order.requireVersion(input.expectedVersion());
            order.requireCancellable();
            order.cancelBy(actor.id());
            reservations.releaseOnce(order.reservationId());

            CommandReceipt receipt = receipts.insertUnique(
                key, fingerprint, order.id());
            outbox.appendUnique(OrderCancelled.from(order, receipt.id()));
            orders.flush();
            return ItemResult.succeeded(input.clientRef(), receipt.id());
        }));
    } catch (ItemNotProcessableException ex) {
        return ItemResult.rejected(input.clientRef(), "NOT_PROCESSABLE");
    } catch (StaleVersionException ex) {
        return ItemResult.rejected(input.clientRef(), "VERSION_CONFLICT");
    }
}
```

In the example, `ItemNotProcessableException` and `StaleVersionException` are runtime exceptions that exit the callback so the transaction rolls back before being mapped to a result. Persistence errors, connection drops, or indeterminate commit outcomes are not lumped into these two business rejection branches.

`TransactionTemplate` provides a callback for imperative flows and manages transaction boundaries around the callback, per [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html).

Important conditions of the example:

1. `TrustedBatchContext` is built from an authenticated request or trusted job record. The client cannot construct a context with an arbitrary actor/tenant.
2. `requireCancelPermission` checks object permissions and appropriate revocation mechanisms. The domain condition "order is cancellable" is checked separately after looking up the receipt so a valid replay is not misinterpreted as a new cancellation attempt.
3. Permission to retrieve a receipt must still comply with current policy. Never return another actor/tenant's receipt just because the operation ID string matches.
4. `releaseOnce` protects reservation state and quantity in the database; it is not an un-rollbackable external warehouse call.
5. Receipt, order, reservation, and outbox share the same appropriate transaction. Unique constraints protect the command key and event identifier.
6. The fingerprint is computed by the server from the normalized intent, including target object and relevant version; do not trust a client-supplied hash. `clientRef` is only for result mapping and does not alter command semantics.
7. Entities and `EntityManager` are not shared across item-processing tasks. Return values are immutable DTOs, never holding onto entities to serialize after the transaction.

If two concurrent requests share a key but differ in target object, a constraint may detect the conflict at insert/commit. The conflict handler must re-read the receipt in a new transaction and verify fingerprint and permissions before deciding whether to return the prior result or an error; do not blindly retry with a new key.

The coordinator proceeds only once it has reliably classified outcomes. On system-wide infrastructure errors, it may stop accepting new items and move unresolved items to pending or reconciliation status rather than recording bulk false rejections.

## 7. Isolate context, payload, and memory between items

### 7.1. Pass context intentionally

A typical batch operates within one authenticated tenant. If an administrative batch is allowed to span multiple tenants, each item must have a server-verified execution scope of its own. Do not take the first item's tenant and reuse it for the remaining items.

Context should be immutable and minimal: actor reference, tenant, restricted action, batch ID, item ID, or verified delegation. It should not carry a client-sent `isAdmin` field or a mutable entity modified by other items.

If a worker uses a service account, distinguish the worker's technical identity from the principal delegated to perform the business action. Broad database access held by the worker does not permit bypassing the requester's object permissions.

### 7.2. Be careful with ThreadLocal and thread pools

`ThreadLocal` binds a value to a thread; `remove()` clears the value for the current thread. Java documentation describes this behavior in [Java SE — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html).

Consequently, in worker designs that reuse threads, context set for item A can still linger when the thread picks up item B unless lifecycle is managed properly. Passing context explicitly is usually easier to verify. If thread-binding is unavoidable, use set/restore or clear in `finally`, including on exception and task cancellation paths.

Running a task on another thread also does not mean that thread automatically inherits the original request's session, tenant, or transaction. Use framework-supported context propagation mechanisms and test actual behavior. Do not treat `parallelStream()` as a way to automatically make batches safe.

### 7.3. Do not ambiguously reuse mutable data

Buggy example:

```java
MutableCommand command = new MutableCommand();
for (CancelItem item : items) {
    command.setOrderId(item.orderId());
    executor.submit(() -> cancel(command));
}
```

All tasks reference the same object; multiple tasks may see the last item's ID. Switch to a distinct immutable command per task and pass only the required values.

Similarly, an authorization decision cache must not key solely on `APPROVE=true` or `tenantId`. If caching is used, keys and invalidation policies must reflect actor, action, object, policy version, and the attributes actually governing permission. Immediate revocation requirements need a consistency mechanism that meets those requirements.

## 8. Errors, retries, and indeterminate outcomes

### 8.1. Classify by what can be proven

| Category | Example | Handling approach |
| --- | --- | --- |
| Definitive business rejection | Missing permission, invalid state, stale version | Roll back item; return safe error per contract |
| Transient error known not committed | Deadlock clearly rolled back | Bounded retry using the same command identifier |
| Indeterminate commit outcome | Connection lost during commit confirmation | Reconcile receipt/domain before re-executing |
| Configuration or system-wide error | Database unreachable, incompatible schema | Halt or throttle processing; do not treat all items as business-invalid |

Do not classify every timeout as "nothing happened." The request may have committed and then lost the response. Receipts and domain state are what prove the outcome.

### 8.2. Idempotency belongs to a stable command unit

Using only `(batchId, index)` as a deduplication key fails when the client creates a new batch or reorders items. `operationId` should identify the same command intent within the defined tenant and actor/action scope, even when the item is resubmitted in another batch.

However, a command identifier does not replace domain invariants. A caller can continuously generate new operation IDs; the state machine and reservation release constraints must still prevent unauthorized repeated cancellations or reversals.

Rules for keys must be clear:

- Same key, same payload, same permitted scope: return the recorded result or continue reconciliation.
- Same key, different payload: reject as conflict, do not modify an already-completed command.
- Different tenant or actor: never cross-access each other's receipts.
- Changed permissions: new executions and receipt reads apply the current published policy.

### 8.3. Do not reset the whole batch when one item needs retry

Suppose A committed, B hit a deadlock, and C has not run yet. Retrying the entire batch with new keys could cause A to release inventory a second time. Preserve A's result, retry B using its prior identifier, and continue C according to its own state.

If the client does not know A succeeded because the response was lost, the server looks up the receipt to return the existing outcome. Do not ask the client to guess from a generic HTTP code or infer from position in the response array.

## 9. Durable jobs: outcomes must survive worker crashes

For asynchronous processing, per-item state can be stored such as:

```text
PENDING → RUNNING → SUCCEEDED
                  → REJECTED
                  → WAITING_RETRY
                  → NEEDS_RECONCILIATION
```

This is an illustrative state machine. Re-processing transitions must be clearly defined; never reset a `SUCCEEDED` item back to `PENDING` just because the whole job was resubmitted.

### 9.1. Record outcomes alongside business evidence

If a worker commits an order cancellation and crashes before updating the item status, the next run must find the receipt instead of canceling again. There are two common designs within this lesson's scope:

- When in the same database, update item success state, receipt, domain, and outbox in one appropriate transaction.
- If job state lives in a separate store, the business receipt is the durable evidence; job state is reconciled or reconstructed from that evidence.

Do not claim atomicity across two storage systems simply because two calls sit next to each other in Java.

### 9.2. Claims and leases are insufficient without stale-worker protection

Two workers may both see a pending item, or an old worker may keep running after its lease expired and a new worker has picked up the item. You need atomic claiming plus duplicate-execution prevention at commit time, such as locking the command record, unique constraints, verifying an appropriate fencing token, or combining these mechanisms.

If using a fencing token, the actual resource being written must validate the token; merely logging the token does not stop a stale worker from mutating data. A recorded success state must not be overwritten by a late-arriving failed attempt.

### 9.3. External effects need separate identifiers and reconciliation

Email, external warehouses, or payment gateways do not share the database transaction. Record intent via an outbox, send a stable command identifier when the target service supports it, and handle duplicate delivery on the consumer side.

When an external system may have executed but the response is unclear, move to reconciliation rather than issuing a new unrelated command. If the business requires compensation, the compensating action is its own command with its own permissions, preconditions, and idempotency; it is not a remote database rollback.

## 10. Resource isolation and fairness protection

An item may be valid yet resource-intensive: a huge line-item list, many related objects, or a slow downstream service. Without limits, it can block other items or starve workers across other tenants.

Design appropriate limits:

- Items per batch and size of each item.
- Concurrent tasks globally and per tenant/actor.
- Execution time, lock hold duration, and retry budget.
- Related object count, result size, and audit payload size.
- Bounded backoff and circuit-breaking when dependencies are failing.

Do not spawn an unbounded thread or database connection per item. Even with separate transactions, connection counts and resource hold durations must still be budgeted. In particular, avoid holding an outer transaction in a coordinator while waiting for multiple child transactions to acquire additional connections.

Timeouts or task cancellations do not prove the database rolled back or the external service did not run. Cancellation paths must also go through outcome determination and reconciliation just like other transport errors.

## 11. Testing isolation with committed data

### 11.1. Oracles for individual items and shared resources

Prepare dedicated fixtures with defined actor, tenant, orders, reservations, and versions. Before/after snapshots should include:

```text
Per order: state, version, actor, cancellation record
Per reservation: held quantity, release state, application count
Per command: receipt, fingerprint, operation ID within the right scope
Per effect: outbox and consumer results
Per job: current state and attempt history
Per shared resource: inventory/quota after summing actually succeeded items
```

Re-read via a new transaction after processing, not using the same ORM-managed entity. Do not draw conclusions from an auto-rolling-back test transaction. Permissible access logs or rejection audits must be distinguished from forbidden business mutations.

### 11.2. Scenario matrix

| Scenario | How to trigger | Expected evidence |
| --- | --- | --- |
| Unauthorized B between valid A and D | Vary B's position at start/middle/end | A, D follow contract; B unchanged and issues no command |
| Failure writing B | Fault injection after entity mutation before commit | All B effects rolled back; A's commit not lost |
| Rollback-only transaction | Cause persistence error inside one item | No success reported for uncommitted data; next item scoped cleanly |
| Lingering context | Same thread processes two tenants sequentially | Later item receives no permissions or data from earlier item |
| Shared DTO | Delay task until after loop mutates ID | Each effect remains bound to the right order and clientRef |
| Out-of-order responses | Have later item finish first | ClientRef/receipt never cross-assigned |
| Resubmitting one item | Retry same operation ID in a new batch | One receipt and one business effect |
| Same key, different payload | Change order or version | Conflict per contract, new intent not executed |
| Worker crash after commit | Stop after domain/receipt write, before updating job projection | Re-run finds result, does not cancel a second time |
| Expired lease | Old and new workers both reach write point | Only valid effect commits; final outcome not overwritten wrongly |
| Indeterminate external reply | Fake executes but drops response | Reconciles by identifier, no blind new command |
| Shared resource | Multiple items contend for inventory/quota | Aggregate invariant still holds after all commits |

Every authorization test needs a positive control: same login, valid body, and real configuration, but targeting an allowed object so the command succeeds. If the request is blocked by malformed JSON or missing CSRF before reaching the service, it does not prove per-item authorization isolation.

To test races, use barriers/latches at controlled contention points. To test delayed effects, drain all related outbox entries through a controlled consumer and re-read data. Do not merely wait an arbitrary duration and assert nothing more can run.

### 11.3. Job aggregation must match item states

Each item has exactly one current state. Total job item count must match the sum of disjoint state buckets; multiple attempt histories must not inflate the item count.

A job where A succeeded and B was rejected must not be displayed as all items succeeded. If items still need reconciliation, the job must reflect that according to the chosen state model. Permissions to read, download errors, retry, and cancel a job must still be verified against the specific job's actor and tenant.

## 12. Practical exercise

A batch order cancellation system has the following characteristics:

```text
- The coordinator has @Transactional.
- processItem has @Transactional(REQUIRES_NEW) but is called via this.processItem.
- All tasks share one MutableCommand.
- On timeout, the client resends the entire batch with new operation IDs.
- The worker saves SUCCEEDED state before the business transaction commits.
```

Redesign the flow to meet these requirements:

1. Valid A is canceled, unauthorized B is unchanged, and valid C is still processed under the best-effort contract.
2. A persistence failure on B leaves no partially released reservation and does not lose A's commit.
3. Tenant B's task never uses tenant A's context on the same thread pool.
4. A worker crash after commit does not repeat the effect when the item is picked up again.
5. Losing an external service response produces an appropriate needs-reconciliation state rather than labeling it definitively failed.
6. Each item's result always maps to the right input reference, even when completing out of order.

For each requirement, specify the transaction unit, trusted context source, deduplication identifier, post-commit observable data, and how to trigger the fault in tests. Item isolation is proven by scoped permissions and effects on each business unit while preserving the invariants of the resources they share.

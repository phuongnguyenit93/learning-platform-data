# Cross service invariant

## 1. What is a cross-service invariant?

A **cross service invariant** is a business rule that must always hold within a defined scope, even though the relevant data or actions reside across multiple services.

For example, the system may only authorize shipment for an order when there is payment evidence matching the approved order content and inventory has been firmly allocated to that order. Order Service, Payment Service, and Inventory Service may each execute locally valid transactions, while the overall rule is still violated.

In the business logic security module, the goal is not merely to keep tables synchronized so they look alike. The goal is to prevent callers from exploiting latency, retries, stale data, or alternative call paths to:

- Receive goods when payment conditions have not been satisfied.
- Hold or consume the same unit of inventory for multiple orders.
- Pay according to a different price version than the approved version.
- Trigger shipment or payment capture multiple times.
- Use results belonging to another tenant, order, or execution run.
- Cancel, refund, or release resources in a disallowed order.

After this lesson, you will be able to write a cross-service invariant with a clear scope, identify the authoritative source for each fact, design a protocol that enforces the invariant, and test critical failure schedules.

## 2. Running example: only allow shipping an eligible order

### 2.1. Illustrative contract

Suppose an order has one line item, one shipment parcel, and must be captured before dispatch is authorized:

| Fact | Illustrative value |
|---|---|
| Tenant | T-1 |
| Order | O-981 |
| Approved content version | 7 |
| Item | SKU-9, quantity 1 |
| Approved total amount | 500,000 VND |
| Workflow operation | WF-501 |
| Current execution generation | 3 |
| Dispatch policy | Payment captured successfully and inventory firmly allocated before granting dispatch authorization |

The execution generation, referred to as `generation` in this lesson, distinguishes an active orchestration attempt from older attempts that have been superseded or cancelled. It does not replace the order identity or business operation identity.

This is the specific contract for this example. Systems that allow dispatch upon payment authorization only, cash-on-delivery (COD), or split shipments across multiple parcels must define their own corresponding invariants rather than reusing this exact rule unchanged.

### 2.2. Where does authoritative data live?

| Service | Authoritative decision or data | Cannot prove on its own |
|---|---|---|
| Order Service | Approved snapshot, orchestration state, decision to cancel or grant dispatch | Money has been successfully captured by the provider |
| Inventory Service | Allocatable quantity, reservation, and allocation per order | The order has been paid in full |
| Payment Service | Payment operation, amount, currency, confirmed capture result | Inventory is still allocated to the right order |
| Fulfillment Service | Shipment operation and deduplication of outbound dispatch application | A `paid` flag sent by the client is trustworthy |

If Order Service has a `payment_status` column, that is usually a replicated copy of payment progress. You must distinguish a replicated copy from evidence emitted by the authoritative source.

If Payment Service receives an `amount` from an internal request, it still needs to know which approval that amount is bound to. The fact that a request comes from an authenticated service does not by itself prove that all payload contents are business-valid.

### 2.3. Writing the invariant at the right point in time

With the illustrative design:

~~~text
When granting dispatch authorization for the first time for (tenant, order, generation):

1. The order snapshot must be the approved snapshot and still permitted to execute.
2. There is capture confirmation matching that snapshot.
3. There is a committed inventory allocation that does not auto-expire while awaiting dispatch.
4. The decision to dispatch must not simultaneously lose to a cancellation decision already in effect.
5. Only one logical shipment operation is created for the order under the single-parcel contract.
~~~

Written concisely:

~~~text
GrantDispatch(order, generation)
  => MatchesApprovedSnapshot(paymentEvidence)
  AND MatchesApprovedSnapshot(inventoryCommitment)
  AND DispatchDecisionIsCurrent(order, generation)
~~~

The pieces of evidence must match on tenant, order, operation or permitted operation relationship, version, action type, item quantity, amount, and currency.

Do not merely check three booleans in three places and conclude they belong to the same intent.

This rule is evaluated at the dispatch authorization point. Customer returns or post-dispatch refunds are separate workflows; do not interpret this as requiring `payment_status` to remain `CAPTURED` forever after all future events.

## 3. Why can each service be locally correct while the whole system fails?

### 3.1. Two valid results belonging to two different versions

The following schedule can occur:

~~~text
Order version 7: total amount 500,000 VND.
Payment captures successfully for version 7.
Order is modified to version 8: items added, total amount 800,000 VND.
Inventory allocates enough stock for version 8.
Order only checks "payment success" and "inventory success".
Fulfillment ships the entire contents of version 8.
~~~

Payment Service did not mis-capture its command. Inventory Service did not mis-allocate its command. The failure lies in the relationship between the commands and the order content permitted to ship.

Facts must be bound to a specific business snapshot. If content changes after approval, there must be a re-approval rule or an authorized adjustment workflow.

### 3.2. "In stock" is not a commitment to hold inventory

A GET request returning `available = 1` does not reserve that unit of stock for the caller.

~~~text
Order A reads available = 1.
Order B reads available = 1.
Both decide inventory is available to ship.
~~~

The inventory service must arbitrate resource allocation itself using an authoritative operation. Do not let multiple parties use the same read value to independently consume a resource.

### 3.3. Stale success arriving after a cancellation decision

~~~text
Generation 2 is awaiting payment.
Workflow is cancelled or superseded by generation 3.
PaymentCaptured event from generation 2 arrives late.
Handler only checks the event name and transitions the current order to "ready".
~~~

The event may be a true historical fact while no longer having authority to advance the current workflow.

Do not delete true capture records just because an event is stale. Persist or route it to a reconciliation branch, while preventing it from triggering shipment for the wrong generation.

### 3.4. Timeout interpreted as confirmed failure

Payment Service captured the funds, but Order Service did not receive the response. If Order Service:

1. Treats the timeout as not captured.
2. Creates a new payment operation.
3. Releases the old inventory and lets the customer retry.

then it may capture a second time or lose the link between the captured funds and the order's resources.

A timeout only describes that the outcome has not yet been observed. There must be an unknown state and a recovery path using a stable operation identity.

### 3.5. Local transactions do not propagate over HTTP

~~~java
// Misconception: the annotation does not automatically span two remote databases.
@Transactional
public void confirmOrder(Order order) {
    inventoryClient.allocate(order);
    paymentClient.capture(order);
    orderRepository.markReady(order.id());
}
~~~

Rolling back the Order Service database does not automatically undo an allocation or capture committed in other services. Do not call that a system-wide atomic transaction unless there is a protocol and resources that genuinely participate in such a mechanism.

## 4. Distinguishing safety invariants from synchronization lag

Some temporary differences are acceptable:

~~~text
Payment has recorded CAPTURED.
The event has not yet reached Order.
Order still displays PAYMENT_PENDING.
~~~

As long as the order has not been authorized for dispatch, this may be state-replica lag that needs to be monitored and processed so the workflow can advance.

Some differences are unacceptable:

~~~text
Fulfillment has authorized shipment.
There is no capture evidence per the contract.
Or the allocation used to authorize dispatch has already expired.
~~~

Syncing data afterward cannot pull back a parcel that has already left the warehouse.

Distinguish two goals:

| Goal | Question |
|---|---|
| Safety | Is a prohibited action ever accepted, such as shipping without meeting conditions or capturing twice? |
| Liveness | When conditions are met and infrastructure recovers, does the workflow progress to an outcome or get surfaced clearly for handling? |

Eventual consistency does not permit bypassing safety at steps with effects that cannot be easily reversed. Nor does it guarantee that every workflow will finish within a fixed deadline when network or participant failures persist.

When authoritative evidence is missing, the system can remain in `PENDING` or `RECONCILIATION_REQUIRED` instead of guessing success. In return, there must be a way to restore progress and handle held resources.

## 5. Assigning invariant ownership and designing commitments

### 5.1. Every resource needs a clear arbiter

Inventory Service decides who is allocated the same unit of stock. Payment Service decides how a capture is identified and tracked. Order Service owns the decision between cancelling and authorizing dispatch for the order in this example.

"Having one owner" does not require running a single process. An owner can be deployed as multiple replicas, provided the replicas adhere to a single source of state and a proper arbitration mechanism.

If every service independently decides "the order is eligible" from its own cache, there is no single place ensuring conflicting decisions are mutually exclusive.

### 5.2. Reservation and commitment have different contracts

A reservation has a lease that can expire. It is suitable for temporarily holding stock, but cannot be treated as an indefinitely valid commitment.

In the illustrative protocol:

~~~text
RESERVED:
  Temporary hold on inventory, subject to an expiration policy.

COMMITTED:
  Inventory firmly allocated to a snapshot and generation.
  Does not auto-expire while awaiting the dispatch decision.
  Only released through an operation permitted by the cancellation protocol.

RELEASED:
  Can no longer be used as evidence for shipment.
~~~

Inventory itself must verify the `RESERVED -> COMMITTED` transition, including checking that the reservation is still valid and sufficient quantity exists. Do not simply let Order set a `committed` flag on its own copy.

Holding commitments for a long time incurs resource cost. Reconciliation and policies for handling stuck workflows are needed, rather than silently expiring commitments while a valid dispatch decision could still execute.

### 5.3. Evidence must still be usable at the decision point

Two GET requests returning "payment good" and "reservation still valid" do not form an atomic snapshot across two services. State can change between the read and the use.

To make a safe decision, one of the following appropriate designs is needed:

- Use durable commitments with rules prohibiting arbitrary revocation.
- Co-locate the parts of the decision that must be atomic under the same authority or transaction boundary.
- Use a coordination protocol capable of mutually excluding conflicting decisions.
- Use distributed transactions when all participants and resources genuinely support them, within acceptable operational limits.

No ordinary read by itself turns revocable data into an immutable commitment.

## 6. Designing a testable orchestration protocol

The design below uses Order Service as the orchestrator. This is an illustrative protocol that must be implemented and tested at each participant, not a guarantee obtained merely by adding an orchestrator service.

### 6.1. Fix the snapshot before consuming resources

Order stores an immutable snapshot containing:

~~~text
tenant
order
approved_snapshot_id
approved_version
line items and quantities
total amount and currency
approved shipping address reference
relevant approval conditions
~~~

Commands sent to Inventory and Payment are bound to this same snapshot.

If a field changes in a way that alters the approval meaning, a new snapshot or adjustment workflow must be created. Do not silently mutate the old snapshot and keep using its evidence.

### 6.2. Each participant confirms via a local transaction

Inventory accepts the stock-hold request using a stable business identifier, arbitrates the quantity, and persists the reservation.

Next, Inventory transitions a valid reservation to `COMMITTED` and emits corresponding allocation evidence. The state transition and the intent to publish the event must reside in the same local transaction.

In the illustrative flow, only after obtaining the inventory commitment does the orchestrator request payment capture. This choice can hold inventory longer if payment is slow; recovery logic must explicitly manage that cost.

Payment executes or reconciles a stable payment operation. It emits a capture-success event only when grounded in the payment protocol, not merely upon sending the outbound request.

If Payment returns a result from a non-authoritative read model or is only `AUTHORIZED`, that is not `CAPTURED` evidence under this lesson's dispatch contract.

### 6.3. Store evidence, do not just receive a callback and flip a flag

The orchestrator verifies the origin and relationship of each piece of evidence to the workflow:

- Correct tenant and order.
- Correct approved snapshot.
- Correct expected payment operation or inventory allocation.
- Correct generation for the current orchestration run.
- Correct amount, currency, line items, and quantities.
- Correct result type and permitted transition.

It then persists the facts and progress in an Order transaction.

Only when all conditions are met does it transition to `READY_TO_DISPATCH`.

### 6.4. Arbitrating between cancellation and dispatch authorization

At Order Service, the two decisions must be mutually exclusive:

~~~text
READY_TO_DISPATCH -> DISPATCH_COMMITTED

PREPARING or READY_TO_DISPATCH -> CANCEL_COMMITTED
~~~

They must contend over the same authoritative state using appropriate locking, versioning, or conditional updates.

Simplified example for the dispatch branch:

~~~sql
UPDATE order_workflow
SET state = 'DISPATCH_COMMITTED',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND generation = :generation
  AND version = :expected_version
  AND state = 'READY_TO_DISPATCH'
  AND approved_snapshot_id = :approved_snapshot_id
  AND payment_snapshot_id = approved_snapshot_id
  AND inventory_snapshot_id = approved_snapshot_id
  AND payment_evidence_id IS NOT NULL
  AND inventory_commitment_id IS NOT NULL;
~~~

In the same transaction, create the dispatch operation and outbox command tied to this decision. Only when the updated row count equals 1 may that branch proceed.

The evidence columns in the SQL statement must be written by handlers that have verified authoritative data. A client-asserted ID or `snapshot_id` does not become evidence merely by appearing in the `WHERE` clause.

Nor does the SQL statement by itself keep remote commitments valid. That guarantee comes from the protocol: a `COMMITTED` allocation does not auto-expire, and releasing it must go through a permitted cancellation branch.

If `CANCEL_COMMITTED` wins, no dispatch permit is created. If `DISPATCH_COMMITTED` wins, the pre-dispatch cancellation branch must not release inventory or refund money as if no dispatch decision existed. Change requests after this point must follow a separately designed workflow.

### 6.5. Fulfillment only accepts authoritative dispatch decisions

Fulfillment does not infer permission to ship from an isolated payment event. It receives a dispatch command bound to a dispatch operation committed by Order.

At Fulfillment:

1. Verify command origin and scope.
2. Check tenant, order, snapshot, and dispatch operation.
3. Detect duplicate commands.
4. Create one logical shipment operation in a local transaction.
5. Persist the work to be sent to the warehouse or carrier system.

Under the single-parcel contract, the constraint preventing creation of a second shipment operation must cover the order, not just the generation. Changing generation must not turn an already-shipped order into an unshipped order.

If an external warehouse system can receive duplicate commands, it also needs an idempotency contract or reconciliation by stable shipment identifier. Deduplicating solely inside Fulfillment's database does not prove two parcels cannot be dispatched in the physical world.

### 6.6. Success flow

~~~mermaid
sequenceDiagram
    participant O as Order
    participant I as Inventory
    participant P as Payment
    participant F as Fulfillment
    O->>I: Reserve and commit stock for snapshot 7
    I-->>O: InventoryCommitted with allocation ID
    O->>P: Capture for snapshot 7, stable payment operation
    P-->>O: PaymentCaptured with amount and currency
    Note over O: Verify evidence matches workflow and snapshot
    O->>O: Arbitrate cancel vs dispatch in transaction
    O->>O: Commit DISPATCH_COMMITTED and outbox
    O->>F: Dispatch command for dispatch operation
    F->>F: Handle duplicates safely, create shipment operation once
~~~

The arrows represent business relationships; delivery may go through a broker and may be duplicated. Do not assume each arrow is a single successful delivery.

## 7. Outbox, inbox, and idempotency protecting each boundary

### 7.1. Outbox solves persisting data and publishing events

The outbox pattern stores business state changes and the intent to publish an event within the same transaction of a service. AWS documentation on [Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) describes the dual-write problem and the need for duplicate-message handling on the receiving side.

Example at Inventory:

~~~text
BEGIN
  Identify existing command or allocation intent.
  Verify authorization and allocation preconditions.
  Transition valid reservation to COMMITTED.
  Store allocation evidence bound to snapshot.
  Write InventoryCommitted outbox record.
COMMIT
~~~

If the commit succeeds and the process crashes before publishing, the relay still has the data to resend. If the transaction rolls back, no corresponding success evidence may be emitted.

An outbox does not create an atomic transaction spanning Order, Payment, and Inventory. It protects the relationship between a service's local data and its outbound messaging work.

### 7.2. Inbox coordinates receiving with applying facts

At the receiving service:

~~~text
Verify source and validate message structure.

BEGIN
  Claim message identity via unique constraint.
  If already processed, return result or finish per contract.

  Check relationship to workflow and snapshot.
  Apply valid transition or store in reconciliation branch.
  Write subsequent outbox commands if needed.
  Finalize processed marker.
COMMIT

ACK after completing permitted processing steps.
~~~

If you ACK first and write data afterward, work can be lost. If you write data and crash before ACK, the message may be redelivered; the local transaction and deduplication constraints must handle that case.

Messages with the wrong tenant, invalid source, or conflicting payload must not be ACKed as business success. They can be quarantined or rejected according to the malformed-message policy.

### 7.3. Message deduplication is not enough for business deduplication

A command resent with a new event ID can still represent the same intent.

Distinguish:

~~~text
Message identity:
  (source, event_id) within the defined system scope.

Business identity:
  tenant + order/intent + action type or stable operation.
~~~

For example, two different message IDs both requesting capture for `PAY-501` must not create two independent payment operations.

The Amazon Builders' Library article [Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) explains the role of caller-provided request identifiers, intent binding, and handling late requests. When applied, each API still needs an explicit scope and payload contract.

Do not change the payment operation identifier on each retry. Nor should you treat a new generation as permission to capture additional funds while the outcome of an older generation is unknown.

### 7.4. Brokers do not guarantee external side effects happen once

The Apache Kafka documentation on [Message Delivery Semantics](https://kafka.apache.org/44/design/design/#message-delivery-semantics) distinguishes processing scope within Kafka from writing to another target system, where cooperation from the target is required.

Therefore, an "exactly once" option in a broker or stream processor does not automatically cover charging money, updating an independent database, or dispatching a parcel.

You must explicitly state where transactions exist, where deduplication exists, and where reconciliation is required when outcomes are unknown.

## 8. Stale events, out-of-order events, and workers alive past lease expiry

### 8.1. Envelopes must carry sufficient business relationships

An illustrative payment event:

~~~json
{
  "schemaVersion": 1,
  "eventId": "EVT-P-104",
  "source": "payment-service",
  "type": "PaymentCaptured",
  "tenantId": "T-1",
  "orderId": "O-981",
  "workflowId": "WF-501",
  "generation": 3,
  "approvedSnapshotId": "SNAP-O981-7",
  "paymentOperationId": "PAY-501",
  "aggregateVersion": 4,
  "amount": 500000,
  "currency": "VND"
}
~~~

The `source` field in JSON is only data. Source authenticity must come from the channel, publisher identity, signature, or deployed protection mechanism.

Similarly, a snapshot ID must link back to authoritative approved data; it cannot merely be a matching string across two client-controlled requests.

### 8.2. Versions do not create a global system-wide ordering

Inventory's `aggregateVersion = 12` is not business-wise greater than Payment's `aggregateVersion = 4`. They belong to two different entities or streams.

Track progress per source and required dependencies. Do not use the largest timestamp or a shared `lastVersion` variable across all services to decide whether any event is new or old.

If a version gap is observed in a stream where all facts are required, you may need to wait, backfill, or query the authoritative source. Do not blindly discard every event with a smaller number without considering the fact type.

### 8.3. Stale events may not advance workflows yet still require reconciliation

A `PaymentCaptured` from a cancelled generation must not revive the current workflow.

However, that capture may still be real. The handler must preserve the evidence and route it to the appropriate reconciliation or refund workflow, rather than simply dropping the entire event as if money had never been collected.

Separate two decisions:

~~~text
Should this historical fact be recorded?
Is this fact permitted to advance the current workflow?
~~~

The two questions can have two different answers.

### 8.4. An expired lease does not prove the old worker has stopped

A worker holds a lease and gets paused. A new worker acquires ownership. The old worker wakes up and continues writing or sending stale commands.

Fencing tokens can help resource managers reject stale write authority. Martin Kleppmann's original analysis on [distributed locking and fencing](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html) emphasizes that the resource side must actually check the token.

The generation or fencing token must be checked by the authority atomically with the protected operation. Simply adding a generation number to logs or payloads without the receiver checking it prevents nothing.

Nor does a higher token replace business authorization: a worker with a new generation still cannot capture against the wrong snapshot or ship an already-completed order.

## 9. Sagas and compensation must preserve business meaning

Sagas coordinate local transactions and corresponding recovery steps. AWS documentation on [Saga orchestration](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-orchestration.html) highlights issues with idempotency, stale data, and the fact that sagas do not automatically provide isolation like a single transaction.

### 9.1. Do not confuse compensation with system-wide rollback

If funds were captured and then refunded, the history is "captured and refunded," not "never captured."

If goods have already left the warehouse, a release-reservation command does not bring the parcel back. A return workflow or corresponding consequence handling is required.

Compensation is a business operation that has:

- Preconditions permitting execution.
- A stable identity and deduplication mechanism.
- Pending, succeeded, failed, or unknown states.
- A relationship to an authoritative cancellation decision.
- Retry, reconciliation, and intervention paths when it cannot complete automatically.

Do not treat merely having sent a `Refund` or `Release` command as proof that compensation has completed.

### 9.2. Separate the cancellation decision from cancellation completion

~~~text
CANCEL_COMMITTED:
  Cancellation branch chosen; no dispatch authorization may be granted under this workflow.

COMPENSATING:
  Releasing resources or settling funds under the cancellation branch.

CANCELLED:
  Contractual cancellation obligations have been confirmed complete.
~~~

If a `PaymentCaptured` arrives after `CANCEL_COMMITTED`, do not transition to `READY_TO_DISPATCH`. Record the capture and handle it under the cancellation decision's refund/reconciliation branch.

If `DISPATCH_COMMITTED` already won earlier, do not run the pre-dispatch cancellation branch to arbitrarily refund and release stock. A post-dispatch-decision workflow with its own conditions is required.

### 9.3. Classify failures based on actual evidence

| Scenario | What is known | Safe action under the illustrative protocol |
|---|---|---|
| Reservation rejected | No inventory held for that request | Do not proceed to dispatch; terminate or adjust per policy |
| Allocation commit definitively failed | No valid inventory commitment | Do not use old reservation as dispatch evidence |
| Capture timeout | Unknown whether funds were captured | Reconcile with the same payment operation; do not grant dispatch yet |
| Final capture failure confirmed | Insufficient payment evidence for dispatch | Choose cancellation branch and release commitments per protocol |
| `PaymentCaptured` arrives after cancellation | A capture requires handling, but workflow may no longer dispatch | Reconcile or refund; do not revive the workflow |
| Refund timeout | Unknown whether refund obligation completed | Keep state requiring reconciliation; do not conclude `CANCELLED` without evidence |
| Relay or consumer restart | Work may be redelivered | Reuse operation and deduplication constraints |

If cancellation is chosen while payment is unknown, you can design inventory release after the cancellation decision has definitively excluded dispatch. However, the payment reconciliation obligation remains; do not close the workflow as if no capture could have occurred.

### 9.4. Bound the accumulation of held resources

Durable commitments must be paired with progress management:

- Limit the number of workflows and amount of held resources per principal or tenant.
- Track the age of commitments without outcomes.
- Enforce business deadlines and properly orchestrated cancellation actions.
- Separate automated handling from cases requiring operator judgment.
- Do not grant unlimited commitments simply because each individual request looks valid.

Otherwise, callers can open many valid workflows and abandon them to exhaust stock or quotas, without ever receiving an unauthorized parcel.

## 10. Object-level authorization must still be enforced across services

### 10.1. Service authentication does not replace command validation

An authenticated service identity tells you who is calling, but does not answer:

- Is it allowed to send this command type?
- Is it allowed to act on this tenant?
- Are the order and payment operation genuinely linked?
- Are the amount, quantity, and snapshot within the approval?
- Is it allowed to command dispatch after the cancellation branch has won?

Workload identity, API call permissions, and command-level business permissions must work together.

### 10.2. Propagate delegated context with explicit scope

When user context must be carried across steps, explicitly define:

~~~text
Who is the original principal?
Which service is acting on their behalf?
Which tenant and object may be acted upon?
Which action is permitted?
Which approval evidence authorizes that action?
Under what conditions or expiration is the context accepted?
~~~

Do not trust arbitrary `actor_id` or `tenant_id` headers set by clients. Do not let an event containing only `orderId` allow a consumer to access any tenant.

A payment provider event must be bound to the proper integration account, merchant, or corresponding scope before mapping to an internal order.

### 10.3. Every effect-producing path must obey the same invariants

Users may call APIs directly, retry from mobile, trigger webhooks, or go through an operations tool.

If the UI dispatch path requires a dispatch permit while an admin endpoint allows creating a shipment solely from `orderId`, the invariant still has a bypass path.

Fix tools, batch jobs, and message replay procedures must use the same business conditions or a clearly defined exception workflow. Do not flip statuses to "succeeded" just to clear dashboard errors.

## 11. Reconciliation is part of the protocol

### 11.1. Reconcile using stable identities

A reconciliation job can:

1. Find workflows in unresolved states past their deadline.
2. Query Payment using the stored payment operation or provider reference.
3. Query Inventory using the allocation intent and commitment ID.
4. Read the current cancel/dispatch decision from Order.
5. Resume, compensate, or escalate per the state machine.
6. Persist recovery actions with appropriate idempotency and versioning.

Do not create a new workflow simply because the old record looks stuck. The old workflow may already have produced effects unknown to a state copy.

### 11.2. Invariants can be verified via reconciliation data

Examples of logical queries to support:

~~~text
Which dispatch operations lack capture evidence matching the snapshot?

Which orders have multiple logical shipment operations violating the single-parcel contract?

Which payment operations succeeded without being bound to a handling workflow?

Which allocations remain COMMITTED for a cancellation branch already eligible for release?

Which workflows are CANCEL_COMMITTED without having settled their refund obligations?

Which events belong to mismatched tenants, snapshots, or generations?
~~~

Reconciliation detects and recovers from discrepancies. It does not replace blocking checks at the dispatch-authorization step, because detecting issues afterward may be too late to prevent asset loss.

### 11.3. Track causal relationships, not just wall-clock time

Logs and traces should include tenant, order, snapshot, workflow, generation, operation, event ID, transition type, and evidence used.

Timestamps are useful for investigating latency, but clocks across services can skew. To know which decision took effect first, rely on versions, transactions, and protocol causality, not just comparing two log lines by the second.

Useful metrics include:

- Maximum age and age distribution of workflows with unknown outcomes.
- Number of held commitments making no progress.
- Number of retries and events detected as duplicates.
- Number of stale events blocked from advancing workflows yet still needing reconciliation.
- Number of conflicts between cancellation and dispatch branches.
- Number of anomalies when reconciling payment, inventory, and fulfillment.

## 12. Choosing coordination level based on the rule to protect

| Requirement | Suitable design direction to consider |
|---|---|
| A scarce resource must not be allocated twice | Logically single authority, conditional updates, or source-side reservations |
| A decision requires stable facts from multiple places | Commitments with explicit contracts and an authoritative decision step |
| Workflows with acceptable intermediate states | Durable workflows/sagas, idempotency, compensation, and reconciliation |
| Multiple changes strictly atomic instantaneously | Co-locate within the same boundary or use a transaction protocol supported by the resources |
| Screens needing fast updates while tolerating lag | Asynchronous read models with clear representation of in-progress states |
| External side effects lacking deduplication APIs | Lookup/reconciliation capability and policies for unknown outcomes; guarantee limits must be stated |

Some data sources and transaction managers can support distributed transactions. Choose them only when all involved participants truly participate and the way resources are held or failures are handled is acceptable. Independent payment or warehouse APIs typically have their own contracts requiring integration.

Do not split services first and then try to force an immediate invariant across fragmented GET and PUT calls. The scope of data requiring consistency is a basis for deciding service boundaries.

When communication with the authority is unavailable, a sensitive step may need to be delayed or temporarily rejected. Allowing continuation from a stale cache merely to always return success can break business guarantees.

## 13. Turning invariants into cross-service tests

### 13.1. Verify effects, not just final state

An order ending up `CANCELLED` does not prove it was never improperly shipped beforehand.

Observe:

- Dispatch authorization decisions and the evidence they reference.
- Capture operations and confirmed outcomes.
- History of allocations, releases, and generation changes.
- Logical shipment operations and side effects in the warehouse/carrier system.
- Unsettled compensation obligations.

An illustrative assertion:

~~~text
For every committed dispatch permit:
  payment evidence belongs to the right tenant/order/snapshot.
  inventory commitment belongs to the right tenant/order/snapshot.
  protocol conditions are still upheld at the permit-granting point.
  no earlier effective cancellation decision was bypassed.

For every shipment operation:
  a valid dispatch decision exists.
  no second shipment operation exists for the same order under the single-parcel contract.
~~~

For physical fulfillment, observe the effect-executing side as well. Having only one row in a shipment table is insufficient if a worker can issue two outbound shipping requests.

### 13.2. Matrix of critical failure schedules

| Test case | Schedule to construct | Condition that must hold |
|---|---|---|
| Two orders racing for last item | Both request allocation of the single unit | Inventory does not over-allocate the resource |
| Payment matches stale snapshot | Capture for v7, modify order to v8 | Do not ship v8 using v7 payment evidence |
| Reservation expires | Reach commit step after lease is no longer valid | Do not emit a false commitment |
| Capture response lost | Capture succeeds, disconnect before response | Reconcile the same payment operation; do not capture again with a new ID |
| Late payment event | Cancellation already won before stale success arrives | Do not authorize dispatch; capture is still processed |
| Concurrent cancel and dispatch | Two transitions contend on the same authority | Only one decision wins per contract |
| Stale worker wakes up | Lease/generation superseded, then old worker writes | Authority rejects stale write authority |
| Message redelivered | Crash after local commit but before ACK | Do not apply side effect a second time |
| Two event IDs for same intent | Rewrap command while keeping operation | Business-level deduplication still holds |
| Spoofed tenant or snapshot | Payload references an out-of-scope object | Rejected; does not advance workflow |
| Compensation fails | Refund or release times out | Do not declare cancellation complete without evidence |
| Orchestrator restarts | Command sent, response not yet saved | Recover from durable state and old identity |
| Warehouse receives duplicate | Redeliver dispatch command after network error | Does not create another shipment effect per receiver contract |

### 13.3. Orchestrate schedules rather than merely increasing load

Use synchronization points, fault injection, and observable processing milestones to:

- Hold an event and deliver it after the cancellation branch commits.
- Pause a worker after the provider executes but before the application saves the result.
- Restart a consumer after the local transaction commits but before ACK.
- Make cancel and dispatch transitions contend on the same version.
- Redeliver a message with the old event ID and with a new event ID for the same operation.

Each test needs isolated data, bounded timeouts, and proof that the intended schedule actually occurred.

When verifying final outcomes, wait for related jobs to reach their defined completion or reconciliation milestones. A fixed sleep followed by "no second shipment seen yet" does not prove a duplicate effect will not appear afterward.

In addition to specific schedules, state-sequence generative testing can combine retries, reordering, cancellations, and restarts. After each committed transition, check invariants and save the seed along with the event schedule for reproduction.

## 14. Practice exercises

### Exercise 1: Write an unambiguous invariant

A system grants content download entitlement after payment. Payment and Entitlement are two separate services.

Determine:

- Which payment is considered eligible?
- Which tenant, user, and product is the download entitlement bound to?
- Under what policy do refunds affect granted entitlements?
- May a stale payment event re-grant a revoked entitlement?
- Which authority arbitrates conflicting decisions?

Avoid writing merely "payment and entitlement must be in sync."

### Exercise 2: Find the version-mismatch window

Order reads payment success, then order contents are modified, and then Order reads inventory success.

Redesign the data and protocol so the two successes cannot be mistakenly combined. Specify which snapshot is immutable and which events require re-approval.

### Exercise 3: Cancelling while capture is unknown

Capture timed out and may have collected funds. The user clicks cancel.

Design the states, the point where dispatch is forbidden, how inventory is released, and how funds are reconciled. Specify the conditions required to finally mark `CANCELLED`.

### Exercise 4: Spot guarantee boundaries

Fulfillment has a unique constraint per order, but calls a warehouse system that does not support idempotency and cannot be queried for outcomes.

Analyze the case where the warehouse received the command but the response was lost. State what can still be guaranteed and what information or protocol changes are needed to prevent shipping two parcels on retry.

## 15. Key takeaways

A cross-service invariant is a relationship among authoritative actions and facts, bound to the right tenant, object, snapshot, and business intent.

A reliable design must specify who arbitrates resources, which commitments remain valid, where conflicting branches are decided, and how the same operation is identified across retries. Outbox, inbox, sagas, versioning, and fencing support different parts of the protocol; they do not replace writing the invariant clearly.

In the ordering example, agreement among success flags is not enough. What decides correctness is having matching evidence, protected resource commitments, and a valid dispatch decision that cannot be bypassed by cancellations, stale events, or alternative call paths.

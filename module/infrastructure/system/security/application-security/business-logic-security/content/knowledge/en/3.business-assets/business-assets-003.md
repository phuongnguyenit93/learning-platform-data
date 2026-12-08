# Orders and Fulfillment Rights

## 1. Objective and Scope

In the **Business Assets** chapter, an order must be viewed as a collection of valuable commitments and entitlements. An erroneous mutation does not merely skew one record: it can cause a warehouse to ship extra goods, the system to grant extra licenses, another customer to receive the product, or a revoked entitlement to remain usable.

In this lesson, **fulfillment** is the execution of an order's obligations, such as shipping physical goods, issuing software licenses, or activating service access. A **fulfillment right** is the entitlement to receive that benefit under the application model and product policy; this is not a legal analysis of property ownership.

This lesson falls within Business Logic Security: protecting business invariants, processing order, object-level authorization, transactions, idempotency, and testing ways fulfillment flows can be abused.

After this lesson, you will be able to:

- Distinguish between order records, payment evidence, inventory, and fulfillment rights.
- Identify beneficiaries, quantities, contents, grant conditions, and revocation conditions.
- Model partial deliveries, request retries, cancellations, and unknown external outcomes.
- Protect entitlement budgets when multiple workers or multiple warehouses process orders concurrently.
- Design tests proving no over-delivery, no misdirected entitlements, and no entitlement resurrection via stale events.

The main example uses prepaid orders and allows splitting into multiple shipments. Postpaid, cash-on-delivery, exchanges, and replacement grants require separate policies. The Java and SQL snippets illustrate parts of the design, not a complete ready-to-deploy service.

## 2. Where Does the Real Asset Reside in an Order?

An order may contain the following data:

- Products, variants, quantities, and accepted terms.
- Total amount, currency, discounts, and quote version.
- Buyer, owning organization, and beneficiary.
- Shipping address, license-receiving account, or service scope.
- Approval evidence, payment evidence, and adjustment history.
- Quantities eligible for fulfillment, currently allocated, fulfilled, and revoked.

These fields are interdependent. Paying in full for one product does not create a right to receive a different product. Having permission to view an order does not implicitly grant permission to change the recipient. A paid order does not mean every delivery task attached to it is valid.

### 2.1. Four Concepts Easily Conflated

| Concept | Question It Answers | What It Does Not Automatically Prove |
| --- | --- | --- |
| Order | Which parties ordered what contents, under what terms? | Whether delivery conditions have been met |
| Payment evidence | Which payment was verified, and for what contents? | That the current caller may change the address or ship extra items |
| Inventory or supply resources | Does the system have goods, licenses, or capacity to supply? | That this customer has the right to receive that resource |
| Fulfillment right | Who gets which benefit, with what scope and quantity? | That a specific task succeeded externally |

Reserving inventory protects supply. Allocating fulfillment rights protects the quantity of benefits permitted to be granted. Both steps can be coordinated, but should not be used interchangeably.

### 2.2. Two Sides of Authorization That Must Be Checked

**Beneficiary entitlement:** which customer or account is entitled to receive the goods, licenses, or services.

**Execution authority:** which subject is permitted to command or confirm the delivery of that benefit. For example, a warehouse service may ship orders belonging to the stores and warehouses it manages.

A customer owning an order does not thereby gain permission to call an internal API to mark it paid. A warehouse service authorized to ship goods must not arbitrarily increase purchased quantities. Both sides must be bound to specific objects and policies.

## 3. Running Example: An Order with Physical Goods and a Digital Product

Suppose order `O-503` belongs to store `T-01`, created by customer `B-09`, with two lines:

| Line | Item | Quantity | Beneficiary | Fulfillment Mode |
| --- | --- | --- | --- | --- |
| `L-1` | Device `DEVICE-A` | 4 | Recipient at confirmed address | May be split across multiple shipments |
| `L-2` | License `LICENSE-B` | 1 | Account `B-09` | Grant entitlement to the exact account |

In the assumed model:

1. The server determines price, total amount, and currency from trusted data.
2. The order is finalized at a content revision before linking payment.
3. Once prepaid conditions and mandatory approvals are met, the system issues the original entitlement for each line exactly once.
4. Line `L-1` may be delivered in two shipments of 2 devices each, but total consumed entitlement cannot exceed 4.
5. The license is granted only to the identified beneficiary account; the caller cannot substitute another account.
6. Unallocated entitlement portions may be revoked via an authorized cancellation workflow.
7. Portions currently in progress or with unknown outcomes must not automatically become free entitlement for re-delivery.
8. Refunds, returns, and replacements are decisions requiring separate models; they do not automatically reset the original delivery budget.

These policies are learning assumptions. A valid free item, an approved credit-terms order, or a cash-on-delivery order may have different grant bases. What matters is that the basis is explicitly represented and controlled rather than letting an arbitrary flag unlock delivery.

### 3.1. Specifying a Right at a Verifiable Level

```text
Original right for line L-1:
  organization/store: T-01
  order and line: O-503 / L-1
  source content revision: 7
  product: DEVICE-A
  beneficiary and destination: per confirmed snapshot
  granted quantity: 4
  basis: payment acceptance decision and corresponding approvals
  usage conditions: not blocked, remaining unused quantity,
                    authorized executor, and matching contents
```

An entitlement must carry context, not merely `canShip = true`. For digital products, replace destination with account, organization, service scope, or usage duration per actual policy.

## 4. Granting Entitlements from Trusted Evidence

### 4.1. Creating an Order Is Not Granting Delivery Rights

An order creation endpoint typically accepts purchase intent. In a prepaid flow, it must not immediately create shipping rights just because the client sends `paid: true` or `status: READY_TO_SHIP`.

The following data are insufficient as payment evidence:

- A `success=true` parameter on the return URL from a payment page.
- A screenshot or user-entered transaction ID that has not been verified.
- An event name containing “completed” without checking the payment semantics of the method used.
- A callback whose origin has not been verified or matched against the provider account and environment.

OWASP recommends server-side payment verification, verifying callback sources, and matching amount, currency, and order ID before fulfilling orders. Do not rely on return-page parameters as the basis for delivering goods. [Source: OWASP Third Party Payment Gateway Integration](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html).

### 4.2. Evidence Must Bind to the Exact Contents

For the prepaid example, check at minimum:

```text
correct provider, receiving account, and environment
AND correct payment intent linked to the order
AND status eligible under policy
AND expected amount and currency
AND matching accepted content revision
AND mandatory approvals or blocking conditions resolved
```

Success at payment authorization does not automatically carry the same meaning as payment capture. You must define precisely which status establishes the grant basis for each payment method; do not apply one generic status sequence across all providers.

If quantity, product, price, or beneficiary changes, the system must treat it as a business-significant change. Do not attach old payment evidence to new contents merely because the order ID stays the same.

### 4.3. Return UI and Webhooks Serve Different Roles

The return page can prompt the server to check or query the outcome, but must not decide entitlement itself. At the same time, completion must not depend on the customer returning to the page: the customer might pay and then lose connectivity.

Stripe's fulfillment documentation describes using server-side handling and preparing for the same Checkout session to trigger multiple times, even concurrently. This is one integration example; event and status conditions must be applied according to the documentation of the provider in use. [Source: Stripe Fulfill orders](https://docs.stripe.com/checkout/fulfillment?ui=full-page).

### 4.4. One Event Does Not Equal One New Entitlement

One payment can generate multiple event types. Two payments mistakenly pointing to the same order also must not implicitly double the items of that order.

A business-level grant key is required. For example, in a model where each line has one original purchase right:

```text
UNIQUE (tenant_id, order_line_id, grant_kind, grant_sequence)

Original purchase right:
  grant_kind = ORIGINAL_PURCHASE
  grant_sequence = 0
```

Here `order_line_id` must uniquely identify a line within the tenant. If the system only guarantees line ID uniqueness per order, the key must also include `order_id`.

The content revision and payment evidence are stored in the right, but must not be arbitrarily added to the unique key so as to recreate the original right whenever the revision changes. An already-granted line must be adjusted through explicit business operations, not reset like a new line.

A valid replacement grant, if supported, must carry its own distinct kind and source decision so it cannot be confused with replaying the original purchase right.

## 5. Invariants to Protect at the Order-Line Level

### 5.1. An Entitlement Budget Can Be Partitioned

For physical entitlement `L-1`, let:

- `granted`: total granted entitlement, equal to 4 in the example.
- `available`: unallocated portion, still eligible to be claimed for processing.
- `claimed`: portion assigned to a fulfillment intent not yet clearly terminated.
- `consumed`: portion used at the system-defined fulfillment commit point.
- `revoked`: portion revoked, no longer usable.

Invariants of the simple model:

```text
granted = available + claimed + consumed + revoked

available >= 0
claimed >= 0
consumed >= 0
revoked >= 0
```

`claimed` is an allocation of fulfillment entitlement, not another name for reserved inventory. It answers “which portion of the entitlement has been assigned to this execution intent”, even if the warehouse system maintains its own stock reservation model.

### 5.2. “Entitlement Consumed” Needs a Concrete Commit Point

For physical goods, generating a shipping label does not necessarily mean the goods were handed over. For digital products, creating a task record does not necessarily mean the account received access.

The system must specify which point transitions entitlement from `claimed` to `consumed`, such as a trusted handover confirmation or committed license issuance. Shipping tracking data continues to follow progress afterward; `consumed` does not necessarily mean the customer has physically received the package in hand.

A task with an unknown outcome still keeps its portion in `claimed`. Releasing it too early lets another worker reuse entitlement that the prior task already executed externally.

### 5.3. Illustration of Allocation and Revocation

| Point in Time | Available | Claimed | Consumed | Revoked | Total |
| --- | --- | --- | --- | --- | --- |
| Initial grant | 4 | 0 | 0 | 0 | 4 |
| Intent A claims 2 for processing | 2 | 2 | 0 | 0 | 4 |
| A succeeds at commit point | 2 | 0 | 2 | 0 | 4 |
| Cancel 2 unallocated units | 0 | 0 | 2 | 2 | 4 |

After the last row, a stale payment event must not reset `available` back to 4. The two consumed units do not vanish from history merely because a refund request arrives.

## 6. Object-Level Authorization and Finalized Contents

### 6.1. Viewing an Order Is Not Fulfillment Authority

A control model can distinguish:

| Subject | Considered Action | Object-Level Condition |
| --- | --- | --- |
| Customer | View order and progress | Authorized viewer within the exact tenant |
| Customer | Request address change | Still within permitted window; re-validate affected data |
| Warehouse staff | Claim a portion of entitlement to process | Assigned to the right store, warehouse, and item type |
| Fulfillment service | Execute an allocated intent | Intent still valid, matches snapshot, not terminally processed |
| License service | Record usage entitlement | Matches beneficiary, product, scope, and granted quantity |
| Support staff | Request cancellation or replacement | Holds dedicated permission and follows corresponding workflow |

APIs must load orders, lines, rights, and intents within permitted scope themselves. Never trust `ownerId`, `tenantId`, `warehouseId`, or `isPaid` simply because they appear in the body or headers.

An unguessable order ID does not stop someone holding that ID from altering entitlements. An authenticated webhook also does not become blanket permission to write to any order; server-managed payment-to-order and tenant bindings are required.

### 6.2. Preventing Recipient Swapping After Entitlement Allocation

Suppose intent A was created for 2 devices going to address X. If the worker reads the current address from the order table at execution time, a later edit could cause an approved entitlement to ship to Y.

Two design directions must be weighed carefully:

- Lock significant delivery details after a point in the workflow.
- Permit changes via a dedicated operation: check authorization, evaluate fee and eligibility impacts, increment revision, cancel or replace unstarted plans, and re-issue valid plans.

Fulfillment intents should reference an immutable snapshot or accepted revision of recipient data. An old outbox message must not silently pair with a new address while bypassing validation.

For licenses, the same issue occurs when changing `beneficiaryAccountId`, receiving organization, or service tier. Charging the right price while issuing to the wrong account is still entitlement leakage.

### 6.3. Do Not Bind Requests Directly to Entities

A command requesting execution may take a plan-item ID and the revision the operator viewed. Fields such as granted quantity, fulfilled quantity, payment evidence, authoritative beneficiary, and system status must not be written directly from JSON.

If the API accepts a quantity, that quantity is a proposal to validate against remaining entitlement. If the API supports changing recipients, that must be a separately authorized operation; do not let a generic order-update handler silently do both.

## 7. Separating Order, Payment, and Individual Fulfillment States

### 7.1. A Single `status` Field Is Usually Insufficient

In `O-503`, the license may already be issued while physical goods are not fully shipped. An order might also have a partial refund while one package has already been handed over.

Distinguish at least:

- Order commercial progress: open, blocked, canceling, or closed per policy.
- Payment progress: ineligible, verified, refunding, or required integration states.
- Per-line entitlement budget.
- State of each fulfillment intent and external execution evidence.

Aggregate statuses like `PARTIALLY_FULFILLED` should be computed or updated consistently from underlying components. An event for package A must not mark the entire order shipped if package B or the license remains unfulfilled.

### 7.2. State Machine of a Fulfillment Intent

```mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> DISPATCHING: Atomic processing claim
    PREPARED --> CANCELLED: Cancel before external side effects
    DISPATCHING --> CONFIRMED: Evidence reaches commit point
    DISPATCHING --> UNKNOWN: Outcome undetermined
    DISPATCHING --> CANCELLED: Safe final failure verified
    UNKNOWN --> CONFIRMED: Reconciliation confirms success
    UNKNOWN --> CANCELLED: Verified no late execution possible
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

When creating `PREPARED`, the corresponding entitlement moves from `available` to `claimed`. Upon `CONFIRMED`, that portion moves from `claimed` to `consumed`. Upon safe cancellation, the allocated portion returns to `available` or transitions to `revoked`, depending on whether the original right remains valid or was revoked.

Budget changes and state transitions must stay consistent. Each cancellation or confirmation may update counters only once, bound to the exact intent and claim.

### 7.3. Contention Between Cancellation and Execution Start

Workers transition `PREPARED` to `DISPATCHING` only via a conditional operation. Cancellation flows also win only while the intent remains in a safely cancelable phase.

If cancellation wins, an existing outbox event is not enough for a worker to still call the warehouse: the worker must check or claim execution status properly. If the worker has already started, a cancellation request must not unilaterally release entitlement merely because confirmation has not arrived yet.

When external systems are involved, internal states must pair with receiver protocols to prevent duplicate processing or late execution after cancellation confirmation.

## 8. Java Example: Representing Entitlement Budgets as Immutable Values

The snippet below controls quantities only. It does not replace authentication, object authorization, payment condition checks, or database synchronization. Never bind client JSON directly into this domain type.

```java
public record FulfillmentBalance(
        long granted,
        long available,
        long claimed,
        long consumed,
        long revoked) {

    public FulfillmentBalance {
        if (granted <= 0 || available < 0 || claimed < 0
                || consumed < 0 || revoked < 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long total = Math.addExact(
                Math.addExact(available, claimed),
                Math.addExact(consumed, revoked));

        if (total != granted) {
            throw new IllegalArgumentException("UNBALANCED_RIGHT");
        }
    }

    public FulfillmentBalance claim(long quantity) {
        if (quantity <= 0 || quantity > available) {
            throw new IllegalArgumentException("INSUFFICIENT_RIGHT");
        }

        return new FulfillmentBalance(
                granted,
                available - quantity,
                Math.addExact(claimed, quantity),
                consumed,
                revoked);
    }

    public FulfillmentBalance revokeAvailable(long quantity) {
        if (quantity <= 0 || quantity > available) {
            throw new IllegalArgumentException("RIGHT_NOT_REVOCABLE_NOW");
        }

        return new FulfillmentBalance(
                granted,
                available - quantity,
                claimed,
                consumed,
                Math.addExact(revoked, quantity));
    }
}
```

For example, `new FulfillmentBalance(4, 4, 0, 0, 0).claim(2)` produces a state with 2 available and 2 claimed. Calling `claim(3)` on that result is rejected. The old value is never partially mutated if a check fails.

`Math.addExact` detects numeric overflow; the application layer must map errors appropriately and avoid saving partial changes. Quantities also need prior policy limits rather than relying solely on `long` bounds.

Do not expose a confirmation method taking an arbitrary quantity and decrementing `claimed` without identifying the intent. Upon completion, load the exact claim and verify its status and quantity so you do not accidentally consume entitlement reserved for another task.

### 8.1. In-Memory Copies Do Not Protect Against Concurrency

Two workers can both read `available = 4`, and each call `claim(3)` successfully on its own copy. With unconditional writes, the system could create two tasks each carrying the right to 3 items even though only 4 were purchased.

Budgets are protected only when the allocation decision and write are enforced atomically against remaining entitlement. Arithmetic checks on one record help spot corrupt data, but do not automatically constrain the sum of all claims if write paths do not coordinate.

## 9. Transactions for Entitlement Allocation

### 9.1. Orchestration Flow

For a single-line intent, a design can be:

```text
BEGIN TRANSACTION
  1. Load and lock the order within the right tenant.
  2. Verify operator permissions, content revision,
     recipient snapshot, and blocking conditions.
  3. Handle idempotency or re-identify a plan item that already has an intent.
  4. Allocate remaining available entitlement via conditional update.
  5. Create PREPARED intent and claim specifying exact right and quantity.
  6. Save outbox record containing the intent identifier.
COMMIT
```

Cancellation, revocation, block-condition changes, and allocation flows must honor the same locking or versioning protocol. Locking the order row does not automatically stop another SQL statement from editing the right row if that statement ignores the protocol.

If authorization or policy data lives outside this database, define freshness and revocation validity rules. Starting a transaction alone does not turn external sources into a consistent snapshot.

### 9.2. Conditional Budget Update

The SQL snippet below assumes loading/locking the order and checking authorization, contents, and recipient already passed within the transaction. Trusted parameters come from server-side context and records; never pass them straight from client requests.

```sql
UPDATE fulfillment_right
SET available_quantity = available_quantity - :quantity,
    claimed_quantity = claimed_quantity + :quantity,
    row_version = row_version + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :right_id
  AND order_id = :verified_order_id
  AND authorized_order_revision = :expected_order_revision
  AND beneficiary_id = :verified_beneficiary_id
  AND issuance_state = 'ACTIVE'
  AND row_version = :expected_right_version
  AND available_quantity >= :quantity;
```

`quantity` must be a positive integer within business limits. If `affectedRows != 1`, do not create a successful claim. A zero result may mean insufficient remaining entitlement, version mismatch, inactive right, or no matching record; never follow up with an unconditional `UPDATE`.

After a successful update, inserting the intent, claim, and outbox must remain in the same transaction. If any step fails, roll back the allocated entitlement quantity too.

For multi-line intents, normalize and merge duplicate lines, check for overflow, process in a deterministic order, and commit only when all mandatory parts succeed. Never let a client repeat the same `right_id` multiple times to bypass per-item checks.

### 9.3. Supporting Data Constraints

Constraints suitable for the model:

```sql
-- All quantity columns must be NOT NULL.
ALTER TABLE fulfillment_right
ADD CONSTRAINT ck_right_quantities CHECK (
    granted_quantity > 0
    AND available_quantity >= 0
    AND claimed_quantity >= 0
    AND consumed_quantity >= 0
    AND revoked_quantity >= 0
    AND granted_quantity = available_quantity + claimed_quantity
                         + consumed_quantity + revoked_quantity
);

-- All key columns must be NOT NULL.
ALTER TABLE fulfillment_claim
ADD CONSTRAINT uq_intent_right
UNIQUE (tenant_id, fulfillment_intent_id, right_id);
```

Relationships between orders, rights, and claims must be constrained within the exact tenant; composite foreign keys matching the schema can be used. `UNIQUE (tenant_id, fulfillment_intent_id, right_id)` alone does not prove the right belongs to the right order, the right beneficiary, or that total claims match counters.

Do not use `UNIQUE(order_id)` to block all additional fulfillment if business logic permits multiple shipments or multiple digital items in one order. Uniqueness must be placed on the exact original right, intent, claim, or external effect being protected.

## 10. Three Layers of Deduplication to Distinguish

| Layer | Typical Identifier | What It Prevents |
| --- | --- | --- |
| Event ingestion | Provider, account/environment, event ID | Re-processing the exact same received notification |
| Intent and business | Original right, fulfillment plan item, claim, and quantity budget | Re-issuing rights or over-allocating despite new request IDs |
| External effect | Stable intent identifier at warehouse or licensing system | Resends creating extra shipments or extra benefits at receiver |

### 10.1. Event Deduplication Is Insufficient to Protect Delivery

Two events with different IDs can both lead to the conclusion “order paid”. Storing only processed `event_id` values does not stop both paths from granting extra rights without an original-grant key and business guards.

Stripe notes that webhooks can be delivered repeatedly and do not guarantee arrival order. Therefore, ingestion code must identify events and downstream logic must resolve current business state. Never use arrival order or simple timestamps alone as the basis to re-grant rights. [Source: Stripe Webhooks](https://docs.stripe.com/webhooks#event-delivery-behaviors).

### 10.2. API Idempotency and Plan-Item Keys

An API key can be stored by `(tenant, actor, operation, key)`, bound to a fingerprint containing plan item, right, quantity, and recipient revision. Same key with modified payload must be rejected; reading back stored results still requires authorization checks.

To prevent the same plan item from getting two intents via two operators or two API keys, an additional stable business key is needed. For example, each server-accepted plan step corresponds to at most one intent. Valid split-shipment parts carry distinct identifiers and draw from the same entitlement budget.

If inserting an intent hits a unique-key conflict after quantities were updated, roll back or handle consistently inside the transaction. Never use `ON CONFLICT DO NOTHING` and commit the deducted entitlement without a corresponding claim.

### 10.3. Expired Keys Do Not Cause Entitlements to Be Re-Granted

API idempotency retention serves the retry window. Entitlement history, claims, revocation decisions, and confirmed effects have their own lifecycles. Cleaning up temporary keys must never make the system forget that a right was already consumed or an order canceled.

## 11. External Side Effects and Unknown Outcomes

### 11.1. Internal Transactions Do Not Cover Warehouses or Providers

A worker may send a command to the warehouse, the warehouse processes it, and the response is lost before the app saves the result. Rolling back the application database cannot retrieve a handed-over parcel or a license issued on another system.

The implementation flow needs:

1. Intent, claim, and outbox durably persisted before calling externally.
2. Worker claims execution rights via state condition; before starting, still check policy blocking conditions.
3. Same stable identifier across retries of the same intent.
4. Receiver has appropriate idempotency or lookup capability; its scope and retention must be understood.
5. Outcome evidence matches exact intent, product, quantity, and recipient.
6. Confirmation updates state and budget exactly once.

An outbox prevents losing dispatch intent after commit. It does not stop the receiver from executing twice. A worker may retry after crashing mid-flight; the integration protocol must tolerate that.

### 11.2. Timeouts Do Not Release Allocated Entitlements

When the outcome is unknown, the intent enters `UNKNOWN` or an equivalent recovery state. The entitlement stays in `claimed`, awaiting lookup, reconciliation, or controlled resolution.

Never transition `UNKNOWN` to `CANCELLED` merely because some time has elapsed. If cancellation is needed externally, verify the request can no longer execute late before reusing that portion of the entitlement.

An expired processing lease only permits reassigning a worker per the designed protocol; it does not prove external effects never happened. If two workers might send commands across a handoff, the same receiver-side identifier or fencing mechanism against the stale worker must prevent duplicate effects.

If the external party lacks reliable re-identification, deduplication, or lookup, the application cannot infer exactly-once guarantees solely from local transactions. You must design pause points, reconciliation, or manual handling with evidence appropriate to that limitation.

### 11.3. Confirmation Must Match Contents, Not Just Order ID

A success response for `O-503` is not enough to confirm every claim. Link it to the specific intent and verify relevant data, for example:

```text
tenant / integration account
fulfillment_intent_id
external reference
effect type
product and quantity
recipient snapshot or beneficiary account
status reaching commit point per contract
```

Do not reuse a tracking number or license key already linked to intent A to also confirm intent B, unless the business explicitly models consolidating multiple items into one effect with clear allocation links.

## 12. Cancellation, Revocation, Refunds, and Returns Are Distinct Operations

| Operation | Direct Effect | What Must Not Be Automatically Inferred |
| --- | --- | --- |
| Cancel unallocated entitlement | Moves `available` to `revoked` | That shipped portions also vanished |
| Cancel unexecuted intent | Terminates claim in a safe state | That entitlement can always return to free even if order was revoked |
| Refund | Creates or confirms monetary return per policy | That goods were recovered or licenses are no longer usable |
| Return | Records returned goods and inspects condition | Automatically generating rights to re-ship from the old order |
| Replacement/exchange | Creates a new right with dedicated basis | That all counters on the original right can be reset |

### 12.1. Contention Between Shipping and Cancellation

Suppose an order line still has `available = 2`. An operator creates an intent to ship 2, while the customer requests canceling 2.

Both operations must contend on the budget and business conditions. If cancellation wins, the entitlement transitions to `revoked` and shipping allocation fails. If shipping allocation wins, the cancellation request must not assume both units remain free; it must act on the progress of the created intent.

From an implementation standpoint, cancellation can set blocking conditions against new fulfillment and adjust unallocated portions in one transaction. Already-started claims are handled separately via the appropriate cancel/reconcile protocol.

### 12.2. Do Not Re-Open Entitlements Just Because a Financial Flag Changed

A refund may cover the entire order, one line, shipping fees, or another adjustment. Do not derive re-deliverable item count by dividing refund money by current unit price; discounts, taxes, and fee allocations can invalidate that calculation.

In the model under consideration, `consumed` is historical entitlement usage. After receiving returned goods, preserve that history and record a separate return workflow. If the business approves an exchange or replacement, create a new right with its own source decision and limits; do not make the original right appear never used.

### 12.3. Stale Events Must Not Resurrect Revoked Orders

A late payment notification may reflect funds that were actually processed. It must be verified and reconciled, not ignored just because the checkout session expired.

However, it must also not automatically re-open revoked entitlements or override an active cancellation decision. The system must take an explicit business path such as refunding, flagging for review, or continuing only after a valid new decision.

Preserving financial evidence and permitting delivery are related but distinct decisions.

## 13. Specifics of Digital Products

### 13.1. One-Time Grant Does Not Mean One-Time Use

For `L-2`, a license may allow multiple logins or downloads. The invariant is not issuing extra licenses or scope beyond the accepted transaction—not necessarily that every download consumes another purchase right.

Define the proper unit of value: seats, devices, beneficiary account, service duration, usage count, or content access right. A boolean `isPremium` flag cannot express all grant sources and revocation conditions.

### 13.2. Delivery Paths Are Sensitive Assets

Download links, activation codes, or gift-claim tokens can carry the capability to claim benefits. Do not treat knowing the order ID as sufficient to retrieve them.

When using tokens, restrict scope, recipient, lifetime, and reusability per policy; avoid logging tokens or placing them in unnecessary places. A signed URL protects content or lifetime per its mechanism, yet does not inherently support instant revocation once issued.

Changed rights must be reflected at relevant access points, such as license servers, entitlement caches, or download endpoints. Hiding a UI button does not stop an active token from still working.

### 13.3. Revocation Must Preserve Grant Source Identity

A customer might purchase the same product across two orders or receive additional entitlement from another contract. Revoking rights originating from order A must not accidentally wipe out valid independent rights from order B.

Store links between grant sources and revocation sources to compute effective rights per policy. For instance, revoking one license source does not mean setting the whole account to “unlicensed” if another source remains active.

Similarly, if a right expired or was revoked, replaying an old grant event must not reactivate it outside policy. Check the business identity of the grant decision and adjustment history, not merely whether a current cache is empty.

## 14. Audit Evidence and Asset Reconciliation

### 14.1. Being Able to Explain Why a Benefit Was Granted

For each right and fulfillment intent, trace:

```text
tenant_id, order_id, order_line_id
authorized_order_revision
right_id, grant_kind, source decision
beneficiary_id or recipient snapshot
actor_id / service identity
fulfillment_intent_id, claim_id, quantity
state_before, state_after
payment, approval, and external effect references as needed
correlation_id, timestamp, and reason code
```

Minimize sensitive data as needed. Do not log claim tokens, webhook secrets, credentials, or full payment details. For addresses and recipient details, consider referencing a protected snapshot instead of duplicating everywhere.

Evidence of successful mutations must stay consistent with business transactions, such as via history tables or outboxes. Audit trails of rejected attempts should exist appropriately without turning into fake delivery success logs.

### 14.2. Multi-Side Reconciliation

Periodically or on alert, verify:

- Every original right has a valid grant basis and is not duplicated under business keys.
- The sum of right buckets balances against granted quantity.
- Total open claims match `claimed`; total confirmations match consumed quantities per the model.
- Confirmed intents reference effects matching exact object, quantity, and recipient.
- Revoked portions are never further allocated.
- No orphaned outbox events, intents, or external results exist.
- No digital entitlement is issued to the wrong account or remains active against a revocation decision.

If totals diverge, do not adjust counters just to satisfy the formula without knowing the root cause. A balanced sum can still hide shipping to the wrong person or misapplying payment evidence.

### 14.3. Signals Requiring Investigation

Indicators include repeated allocation failures near limits, multiple shipping references for the same intent, address changes right before fulfillment, confirmations after cancellation, multiple grants from one line, and `UNKNOWN` states persisting beyond target durations.

Alerts aid detection; preventive controls must still block invalid mutations at execution points. Administrative authority to edit history or issue replacements must be segregated and controlled, never becoming a bypass around every guard.

## 15. Testing Based on Entitlement Leakage Paths

Every scenario must verify business outcomes, counters, intents, events, and external effects rather than checking response codes alone.

| Scenario | What Must Be Proven |
| --- | --- |
| Client sends `paid=true` or `READY_TO_SHIP` | No unauthorized original right or shipping command created |
| Swap order, line, or tenant ID to someone else's object | No unauthorized viewing, allocation, recipient edit, or cancellation |
| Use payment with wrong amount, currency, environment, or receiving account | No right granted from mismatched evidence |
| Modify SKU, quantity, or beneficiary after payment finalization | Blocked or routed through controlled change workflow |
| Replay the same webhook | No re-granted entitlement and no extra side effects |
| Two events with different IDs for the same payment/order | Original grant key still prevents doubling benefits |
| Two payments pointing to the same order | Does not automatically double quantity; enters proper financial reconciliation |
| Two workers both allocate 3 when only 4 remain | Total successful allocations do not reach 6 |
| Two valid shipments of 2 each within budget of 4 | Both allowed to complete without being misclassified as whole-order duplicates |
| Request repeating the same right across multiple lines | Quantities are normalized and do not exceed budget |
| Cancellation contends with allocation or execution start | Never both revoke and consume the same entitlement portion |
| Warehouse received command but response was lost | Remains in unknown state; reconciles with same intent without arbitrarily creating a new shipment |
| Worker crashes after deducting right before writing claim/outbox | Transaction rolls back or recovers consistently; no leaked entitlement |
| Unique-key error creating intent after updating quantities | Does not commit deducted quantity without corresponding claim |
| Confirmation or stale webhook arrives after cancel/refund | Does not revive revoked right; handled per current state |
| One shipment completes while other parts remain | Does not falsely mark the entire entitlement fulfilled |
| Revoke license from order A while order B still grants access | Affects only the target source and preserves independent valid rights |
| Temporary idempotency keys purged then old command reappears | History and business constraints still prevent duplicate effects |

### 15.1. Choosing the Right Test Layers

**Unit tests** verify budget transitions, quantity limits, grant/revocation policies, and state matrices. For all valid transitions, assert non-negative buckets and constant totals per the model.

**Database integration tests** verify transactions, constraints, locks, and conditional updates. Use independent transactions and synchronization barriers to trigger contention. Mock repositories do not prove real total claims will stay within entitlement.

**API and worker tests** verify identity context, tenant scope, non-bindable client fields, recipient snapshots, and consistent rule enforcement across all entry points.

**External integration and recovery tests** simulate retries, lost responses, out-of-order events, process restarts, and unknown states. Reconcile effect counts at the receiver against claims and budgets in the application.

### 15.2. Test Action Sequences Instead of Isolated APIs

Sequences like payment, partial allocation, canceling the remainder, and replaying webhooks often reveal flaws that single-API tests miss.

Properties you can assert:

```text
For every right:
  buckets are non-negative and sum to granted

For every confirmed intent:
  a valid claim and evidence match exact contents, recipient, and quantity

For every revoked entitlement portion:
  no new claims originate from that portion

For every line's original purchase right:
  replaying events creates no additional grant with the same business identity
```

These properties must be extended when products support replacements, exchanges, transfers, or multiple entitlement unit types. Never expand product capabilities by relaxing an invariant without explicitly modeling the new business decision.

## 16. Pre-Implementation Asset Specification Template

For each order type and fulfillment type, you can document:

```text
Asset:
  Which goods, licenses, seats, service duration, or benefits?

Grant source:
  Which payment decision, approval, contract, or policy?
  Which business identity prevents applying that decision twice?

Subjects:
  Who benefits? Who may allocate, execute, confirm, and revoke?
  What are the tenant, warehouse, account, and object scopes?

Accepted contents:
  Which order lines, revision, quantities, conditions, and recipient?

Budget:
  How much is available, claimed, consumed, and revoked?
  How are valid partial shipments identified and bounded?

Commit point and consistency:
  When is an entitlement considered consumed?
  Which transactions and concurrency mechanisms protect those mutations?

Retries and recovery:
  What are the event key, intent key, and external effect identifier?
  How are unknown outcomes, cancellations, and late effects handled?

Verification:
  What evidence explains granted benefits?
  Which scenarios prove no misdirected, excessive, or duplicate grants?
```

Secure orders must protect the link between **accepted contents, beneficiary, finite entitlement quantity, and execution evidence**. Every delivery, grant, cancellation, refund, and retry flow must preserve that link so a data mutation never becomes an off-policy benefit payout.

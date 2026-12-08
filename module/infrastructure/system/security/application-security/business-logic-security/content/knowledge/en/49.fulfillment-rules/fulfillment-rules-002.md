# Shipping destination rules

In the **Fulfillment Rules** chapter, the shipping destination is an input that determines whether an order can be fulfilled, which warehouse ships the goods, which carrier service is used, and how much the customer must pay. If the backend only checks that the address has all required fields, a user can still check out with an allowed address and then switch to an unserved region, apply a cheap quote meant for a different destination, or edit the address after the order has already been approved.

Business logic security here means keeping **the accepted address, the applied policy, the approved shipping price, and the actual shipping command aligned on the same valid destination**. This lesson uses a hypothetical e-commerce system to explain business invariants, state machines, object-level authorization, transactions, idempotency, and logic-attack testing. The regions, product restrictions, and shipping conditions in the examples are illustrative policies, not legal regulations or commitments of any specific carrier.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish a syntactically valid address, a normalized address, a verifiable address, and a policy-permitted destination.
- Design rules combining country, service zone, address type, product, warehouse, carrier service, and payment method.
- Bind quotes, approvals, and fulfillment to the exact destination snapshot and business context revision.
- Control address changes so they do not bypass authorization, skip approval steps, or generate shipping commands to stale destinations.
- Test abuse chains such as post-payment address swaps, quote reuse, label-creation race conditions, and stale event replay.

## 2. Shipping destination is multi-layered business data

A shipping request may contain:

```json
{
  "countryCode": "VN",
  "administrativeArea": "Sample Area A",
  "locality": "Sample Locality 1",
  "postalCode": "",
  "addressLine1": "18 Example Street",
  "addressLine2": "Building B, Apt 302",
  "recipientName": "Sample Recipient",
  "recipientPhone": "<contact number>",
  "destinationType": "STREET_ADDRESS"
}
```

This is merely user-declared data. You must not immediately infer that the address exists, falls within a deliverable zone, or is authorized for the current order.

| Validation layer | Question to answer | Example |
|---|---|---|
| Schema validation | Does the data have a supported structure? | Valid lengths, proper field types, no privileged fields |
| Normalization | Are equivalent representations handled consistently? | Whitespace, region code formats, country-specific address structure |
| Verification | Is there sufficient evidence to locate or confirm deliverability? | Address matches a high-confidence result; pickup point is still active |
| Policy evaluation | Is this destination allowed for this exact order and service? | Product requires doorstep delivery; selected service does not support that zone |
| Authorization | Is the caller allowed to use or edit this data on the order? | Saved address belongs to the right account or is validly shared |
| Fulfillment binding | Does the shipping command use the exact accepted data? | Snapshot, version, and service all match the approval |

A syntactically valid address does not prove it can receive shipments. A deliverable address also does not prove the caller has the right to change the order to that address.

### 2.1. Do not use a single string as the entire address model

A string like `"18 Example Street, Area A"` is useful for display but hard to use as a policy basis. Separate the necessary components and preserve semantics per country or supported destination type.

A server-side model may include:

```text
DestinationSnapshot
  snapshotId
  tenantId
  destinationType
  countryCode
  normalizedAddressComponents
  recipientContact
  pickupPointId, if applicable
  resolvedServiceZoneId
  verificationStatus
  verificationSourceVersion
  verifiedAt, evidenceExpiresAt
```

`resolvedServiceZoneId` is derived using server-trusted data. Do not take a client-selected `shippingZoneId` and treat it as truth.

### 2.2. Street addresses and pickup points are two different destination types

If delivering to a pickup point, the client should submit a `pickupPointId` and the server looks up the managed catalog. Do not allow the client to send both a pickup point ID and arbitrary overrides for its coordinates or address.

A pickup point may go out of service, not support the item type, or no longer belong to the selected carrier service. The fact that an ID was once valid does not guarantee it is still usable at label creation time. Store the accepted snapshot and re-check operational conditions per policy at the execution point.

## 3. Building destination policy from explicit conditions

### 3.1. Baseline policy for the example

Suppose a store has two internal service zones `ZONE_A` and `ZONE_B`, and two services `STANDARD` and `SPECIAL_HANDLING`:

- Standard items can be shipped to both zones via an appropriate service.
- Special-handling items can only be delivered to street addresses in `ZONE_A`, using `SPECIAL_HANDLING` from a qualified warehouse.
- Cash on delivery is only supported for specific store-configured combinations of zone, service, and order value.
- Addresses that cannot be verified with confidence go to pending review; they must not be treated as approved for label creation.
- Address changes are allowed before a label-creation intent is accepted, but the new destination must undergo policy evaluation and cost re-approval.
- After that milestone, a separate rerouting or label-void workflow must be used. Standard address-edit APIs must not modify an in-flight destination.

These rules belong on the backend. Options hidden in the UI can still be sent via direct HTTP requests.

### 3.2. Eligibility is a conjunction of conditions

For a fulfillment group, this can be expressed as:

```text
allowed = actorMayUseDestination
       AND destinationIsResolvedEnough
       AND destinationMatchesSupportedType
       AND countryAndZoneAreAllowed
       AND everyItemAllowsDestination
       AND selectedOriginCanServeDestination
       AND selectedCarrierServiceCanServeDestination
       AND paymentMethodAllowsDestination
       AND requiredApprovalIsSatisfied
```

This is a logical **AND**, not "as long as one carrier can deliver, accept it." Each condition enforces a different constraint.

For example, `STANDARD` serving `ZONE_A` does not mean it is permitted to carry special-handling items. A warehouse having stock also does not mean that warehouse is eligible to ship that item type to this destination.

With multiple items, the valid destination set generally must simultaneously satisfy the constraints of all items in the delivery group. If the system supports splitting groups, re-evaluate each group and order-level constraints; splitting does not automatically remove a prohibition on a specific item.

### 3.3. Distinguishing ALLOW, DENY, and REVIEW_REQUIRED

| Outcome | Meaning | Permitted behavior |
|---|---|---|
| `ALLOW` | All mandatory conditions have appropriate evidence | May proceed to cost approval and fulfillment per order state |
| `DENY` | A condition is explicitly not met | Reject the current combination and return appropriate reason |
| `REVIEW_REQUIRED` | Missing evidence or conflicting data | Hold proposal pending verification; do not emit shipping command |

When the zone-lookup service times out, do not default to the cheapest zone. If results return two candidate addresses in different zones, do not pick the most favorable candidate just to keep checkout moving.

Reviews require authorization, evidence, and clear outcomes. A staff member clicking approve must not automatically override a hard limit for which policy permits no exceptions.

## 4. Normalizing and verifying without creating bypasses

### 4.1. Consistent normalization across steps

Checkout, fee calculation, and label creation must use the same server-accepted canonical address form. If each service splits strings or resolves zones differently, the following can happen:

```text
Quoting service: reads countryCode and postalCode -> ZONE_A, low fee
Shipping service: reads addressLine1 -> actual address is in ZONE_B
```

Pricing policy and the shipping command are no longer based on the same truth.

Input handling principles:

- Limit lengths, line counts, and request sizes before calling verification systems.
- Define rules for whitespace and Unicode representation according to real data needs.
- Detect or reject control characters and unsupported data instead of silently stripping them to the point of altering address meaning.
- Do not strip diacritics, delete apartment numbers, or alter proper-noun spelling just to boost match rates.
- Do not apply a single postal-code regex to every supported country.
- Use managed reference codes when available; legacy data or renamed regions must have explicit mapping rules.

Normalization is a rule-based transformation, not proof that an address exists. If a provider suggests correcting to a different address with a different meaning, a new proposal confirmed by the user or an authoritative workflow is required.

### 4.2. Client-declared data must not determine zones

Do not accept the following fields as trustworthy conclusions:

```json
{
  "isVerified": true,
  "shippingZoneId": "ZONE_A",
  "deliveryAllowed": true,
  "latitude": 0,
  "longitude": 0,
  "shippingFee": 0,
  "requiresReview": false
}
```

Even if the app has a map-pin picker, client coordinates remain an input requiring cross-verification. Conflicts between map pin, postal code, and address text must lead to a clear decision, not combining a cheap zone from one field with an actual destination from another.

An IP address can be a risk signal, but it does not determine the delivery destination. A buyer may be traveling, using a corporate network, or ordering a gift for someone else.

### 4.3. Do not equate recipient with account owner

Gift policies may allow a recipient name different from the account holder. Conversely, certain deliveries may require separate recipient verification. These must be expressed as explicit rules rather than always requiring `recipientName == accountName`.

Order-edit authorization still rests on actor and object. Having a recipient name or phone number on an address does not automatically grant access to the order.

### 4.4. Protecting address data

Addresses and contact numbers are personal data. Restrict who can read them, control what is sent to providers, and store only necessary fields per system workflow.

Audits can use `snapshotId`, `destinationVersion`, and decision codes instead of full addresses. Do not put phone numbers, addresses, or tokens into logs for search convenience.

If a fingerprint is needed for internal matching, plain hashing does not anonymize an address: many addresses can be guessed and re-hashed. HMAC with a server-side key can be used within an appropriate matching scope, while still enforcing access controls and key management. Fingerprints do not replace securely storing the original snapshot.

## 5. Object-level authorization: saved addresses are not public data

### 5.1. Check both order and address book

The following request involves two objects requiring authorization:

```http
POST /orders/ord_2001/destination-proposals
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "savedAddressId": "addr_71"
}
```

The backend must verify:

1. The actor has permission to propose destination changes for `ord_2001` within the current tenant.
2. The actor has permission to use `addr_71`, via ownership or a defined sharing mechanism.
3. That address is permitted for this purpose; view permission does not necessarily include permission to attach it to an order.
4. Order state and policy allow the change.

Do not trust `tenantId` or `customerId` sent in the body to scope queries. Tenant and identity come from the trusted authentication context.

### 5.2. Create a snapshot instead of keeping a mutable reference

Suppose an order only stores `saved_address_id = addr_71`. After payment, the user edits that entry in their address book. The shipping worker reads `addr_71` again and accidentally uses unapproved new details.

The solution is to create an immutable snapshot from the accepted data:

```text
Address book addr_71, version 4
         |
         v
Destination snapshot dest_snap_91
         |
         v
Order ord_2001, destinationVersion 3
```

Editing the address book creates another version without mutating the order's snapshot. If the customer wants to change the order's destination, they must submit a separate change intent to re-evaluate authorization, state, policy, and cost.

### 5.3. Staff and internal endpoints must also preserve invariants

A permission like `order.destination.change_on_behalf` may allow support staff to act for a customer within their assigned scope. It does not equal permission to ship any item to any zone.

If an exception requires approval, the approval must bind to the order, destination snapshot, item scope, service, and exception condition. Changes to relevant data render the old approval inapplicable.

Do not expose an internal endpoint allowing direct submission of `destinationApproved = true`. An endpoint absent from the UI is still an execution path requiring proper authorization and policy enforcement.

## 6. Business invariants for shipping destinations

| Invariant | Enforcement meaning |
|---|---|
| Every used address belongs to an actor-authorized scope | Verify tenant, order, and address usage rights |
| Shipping commands use the approved snapshot | Never re-read current address book entries as a substitute |
| Quote applies to the exact destination and context | Bind quote to proposal, items, warehouse, service, payment, and expiry |
| No shipping command emitted from `DENY` or `REVIEW_REQUIRED` | Worker verifies valid approval, not merely presence of address data |
| Relevant changes invalidate old bindings | Bump versions and re-evaluate eligibility, quote, or approval |
| In-flight destinations cannot be modified via regular update APIs | State barriers and a dedicated rerouting protocol |
| One label-creation intent does not produce multiple active labels on retry | Stable business identifiers, unique constraints, and provider reconciliation |
| Stale commands do not overwrite current destination or label | Verify version, operation ID, and state on events/callbacks |

Invariants must hold across all write paths: customer, staff, batch import, worker, callback, and operational tools.

Rate limiting can curb zone probing or verification-service abuse. It does not fix using a quote for address A to ship to address B.

## 7. Binding quotes and approvals to context

### 7.1. Why a quote ID alone is not enough

A common abuse pattern:

```text
1. Select destination A in ZONE_A, receive low shipping fee.
2. Have quote_A accepted or pay based on quote_A.
3. Change address content to destination B in ZONE_B.
4. Submit quote_A to create a label to B.
```

If the server only checks "quote exists and is not expired", the chain above can succeed.

A server-managed quote should bind at minimum to the influential data in the system:

```text
quoteId, tenantId, orderId
proposedDestinationSnapshotId
cartOrOrderContentRevision
fulfillmentPlanRevision
originWarehouseId
carrierServiceId
paymentMethod
policyAndPricingVersion
amount, currency, expiresAt
```

Verifying bindings matters more than hiding the price inside an opaque token. A signed token can still be misused if order, snapshot, or service scope is missing from the signed payload.

### 7.2. Separating order version and fulfillment context revision

You can use:

- `orderVersion` to detect concurrent order update conflicts from the API.
- `destinationVersion` to identify destination acceptance iterations.
- `fulfillmentRevision` to change whenever address, items, warehouse, service, or shipping-related data changes.

Not every internal note change needs to invalidate shipping approval. Conversely, addresses are not the only thing affecting eligibility: increased weight or switching warehouses can also make the previous service unusable.

Choosing a single unified version for everything can be more conservative and simpler, but requires clear re-evaluation flows so orders do not get stuck after legitimate updates.

### 7.3. Route context and exact address are two different scopes

Two apartments in the same building share a zone and fee, yet remain two distinct delivery destinations. Do not use only `zoneId` or coordinates to conclude the address did not change.

You can have a fingerprint for zone-lookup purposes and an exact binding to the snapshot for delivery. Any change to fields used by the carrier or delivery workflow must follow the corresponding versioning rules, even if it does not alter the price.

### 7.4. Caches must not drop scope

Caching eligibility solely by `countryCode` can mix standard items with special-handling items. Caching quotes solely by `savedAddressId` can serve stale data after an address is edited.

Cache keys and TTLs must reflect the full decision context: normalized destination form, item class, warehouse, service, payment method, policy version, and relevant zone data. Do not put plaintext personal data into cache keys or cache logs.

In particular, a cache hit must not bypass authorization checks on the order and address.

## 8. Address changes require a state machine

### 8.1. Choosing a freeze milestone before emitting external commands

Illustrative shipping preparation lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DESTINATION_DRAFT
    DESTINATION_DRAFT --> DESTINATION_APPROVED: Eligible and cost accepted
    DESTINATION_APPROVED --> DESTINATION_APPROVED: Destination changed and re-approved
    DESTINATION_APPROVED --> LABEL_REQUESTED: Label-creation intent accepted
    LABEL_REQUESTED --> LABEL_CREATED: Provider confirms waybill
    LABEL_CREATED --> HANDED_OVER: Handover confirmed
    HANDED_OVER --> DELIVERED: Delivery confirmed
```

In the example, regular address-edit APIs only operate before `LABEL_REQUESTED`. This is an active policy choice: freeze before a worker can call the provider, rather than waiting until a callback reports the label was created.

If you only lock after `LABEL_CREATED`, a window exists where the provider has already received destination A while local state still permits editing to B.

### 8.2. Pending proposals are not active destinations

When a user requests an address change, create a separate `DestinationChangeProposal` containing the candidate, verification result, and new quote. An unaccepted proposal does not automatically replace the active snapshot.

If the change requires additional payment, exception approval, or verification, keep it pending. Fulfillment must not read the candidate and ship to it just because the record exists.

Once all conditions are satisfied, a new transaction atomically:

1. Verifies the order still allows changes and the version matches.
2. Accepts the new snapshot.
3. Increments `destinationVersion` and `fulfillmentRevision`.
4. Binds the corresponding quote, approval, and financial data.
5. Writes audit, idempotency, and outbox records.

### 8.3. After label creation, changing destination is a different business operation

Rerouting may require voiding the old label, confirming with the provider, recalculating costs, and coordinating with the warehouse. Do not merely update the `shipping_address` column and assume the parcel will automatically go to the new destination.

If it is unknown whether the provider has created or rerouted the label successfully, stay in a reconciliation-pending state. Only create a replacement label once the old label's validity has been cleanly handled per supported protocol.

Staff permissions do not make a label-void request instantaneous or guaranteed. Operational exceptions must still reflect external reality.

## 9. Transactions: blocking races between destination change and label creation

### 9.1. Dangerous interleaving schedule

```text
T1 - Destination change: reads DESTINATION_APPROVED, allows changing A -> B.
T2 - Label creation: reads address A and old approval.
T2 - Label creation: sends A to provider.
T1 - Destination change: saves B and returns success.
Result: order shows B, but parcel has a label created for A.
```

A transaction annotation on T1 is not enough if T2 does not participate in the corresponding synchronization protocol.

### 9.2. Using the same barrier when recording intent

In a single-database model, both flows can lock the order or fulfillment aggregate in a consistent order:

```text
Destination change flow:
  BEGIN
  lock order/fulfillment aggregate
  verify authorization, state, version, proposal, quote, approval
  update snapshot and related revisions
  write audit + idempotency + outbox
  COMMIT

Label creation flow:
  BEGIN
  lock same aggregate per same protocol
  read current snapshot and approval
  verify destinationVersion and fulfillmentRevision
  transition to LABEL_REQUESTED, generate unique labelOperationId
  write provider-call intent to outbox
  COMMIT
  call provider after commit with content bound to labelOperationId
```

If the destination change wins, the label flow will only use the newly accepted destination. If label creation wins, the regular destination-edit API sees the barrier and rejects or directs the caller to the rerouting workflow.

Conditional updates can also be used, provided affected row counts are checked. Illustrative SQL example:

```sql
UPDATE order_fulfillment
SET destination_snapshot_id = :approved_snapshot_id,
    destination_version = destination_version + 1,
    fulfillment_revision = fulfillment_revision + 1,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND order_id = :order_id
  AND state IN ('DESTINATION_DRAFT', 'DESTINATION_APPROVED')
  AND version = :expected_version;
```

If anything other than one row is updated, do not proceed to write a new approval based on stale conclusions. Re-read and re-evaluate in an appropriate retry protocol. Related quote, approval, financial, and outbox records must be updated atomically within the scope of data managed by the transaction.

### 9.3. Do not hold locks during long network verification calls

Candidate verification and quote fetching can happen outside the final update transaction. Results must be stored or protected server-side, with an expiration and bound to the exact proposal and context.

Before sending data to a provider, verify authorization on the order and address to be used. In the final transaction, re-verify current authorization, versions, evidence freshness, and any conditions that may have changed.

If data no longer matches, do not "force-use" an old quote to save an API call. Return a conflict or regenerate the proposal per the API contract.

## 10. Controlling money and payment on destination changes

Changing addresses can alter shipping fees, surcharges, free-shipping thresholds, services, and cash-on-delivery availability. These values must be calculated server-side from order data and applicable policy.

For example:

```text
Destination A: approved fee  30,000 VND
Destination B: newly calculated fee 70,000 VND
Difference to handle       40,000 VND
```

Do not switch the destination to B while keeping A's financial binding just because the order is already paid. Also do not auto-charge the difference without an approval and payment workflow appropriate to the product.

One design keeps proposal B pending until the adjustment is approved and settled per the payment contract. Only then is snapshot B activated along with its corresponding fulfillment approval. If that workflow fails, A remains the active destination or the order is placed on hold per published policy; do not let a worker pick between A and B.

For downward adjustments, refund or credit obligations also need a ledger and deduplication. Do not issue a new refund every time the user resends the address-change request.

Represent money using system-defined currency units and integers or appropriate decimal types. Do not add different currencies or use client-supplied `shippingFee` values to adjust the order total.

## 11. Idempotency at the API and external operations

### 11.1. Address-change requests need intent identification

An idempotency scope can be:

```text
(tenantId, actorId, operation, idempotencyKey)
```

The request fingerprint must include fields that change intent meaning:

```text
orderId
destinationProposalId
quoteId
expectedOrderVersion
operationVersion
```

| Case | Required behavior |
|---|---|
| Same key, same fingerprint | After checking current authorization, return stored result or in-progress status |
| Same key, different proposal or quote | Reject because key is reused for a different intent |
| Response lost after commit | Retry finds original result; does not bump version or charge again |
| Two concurrent requests with same key | Unique constraint and transaction prevent double execution |
| Client uses a different key for an already-accepted proposal | Return existing outcome or clear conflict; do not re-activate proposal |

Do not re-check "can destination be changed right now" and reject a valid replay just because the order progressed to label creation after the initial commit. Current access authorization must still be checked before replaying data; returning a past result is not a new mutation.

### 11.2. Preventing duplicate label creation with business identifiers

A `labelOperationId` is created when accepting the label-creation intent. It binds immutably to:

```text
shipmentId
destinationSnapshotId
destinationVersion
fulfillmentRevision
carrierServiceId
originWarehouseId
```

Worker retries of the same operation must use the same identifier and payload. If the provider supports idempotency, reuse the corresponding key per integration contract. If a timeout leaves the outcome unknown, query or reconcile before dispatching a new intent.

A unique constraint on `(shipmentId, destinationVersion)` alone may not suffice if the system allows multiple versions to coexist. You need an invariant limiting active labels per shipment scope, plus a workflow to terminate or void the old label before activating a replacement.

Expiration of HTTP idempotency keys must not weaken deduplication of obligations or labels. A client rotating keys also grants no permission to bypass state barriers.

## 12. Outbox, stale messages, and late callbacks

### 12.1. Durable intent emission

The destination-acceptance transaction can record an event:

```text
eventType: ShippingDestinationApproved
eventId: evt_501
tenantId: tenant_1
orderId: ord_2001
destinationSnapshotId: dest_snap_91
destinationVersion: 3
fulfillmentRevision: 8
approvalId: approval_42
```

The event describes a specific version, not merely a signal to "grab whatever address is there and create a label". The worker must read current state and verify the event still applies before claiming work.

Outbox ensures data commits alongside work-dispatch intent. It does not guarantee single message delivery; consumers still need deduplication and state-transition checks.

### 12.2. Preventing stale events from reverting the destination

Suppose an event for `destinationVersion = 3` is delivered late after version 4 has already been accepted. The consumer must not take version 3's payload to overwrite the order or create a new label to the old destination.

Depending on the contract, stale events can be logged as ignored and acknowledged. The flow accepting the new version must emit its own durable intent so valid work is not lost. Do not simply drop stale events without a mechanism ensuring the current version is processed.

### 12.3. Callbacks do not choose the active version on their own

Label-creation callbacks must be authenticated per integration mechanism and mapped to a known `labelOperationId`. The outcome of an old operation is recorded in that operation's history, without automatically swapping the current shipment's `activeLabelId`.

If the provider reports late success for a label being voided, handle the conflict and reconcile. Do not ignore the fact that the label was created, nor reactivate it just because the callback arrived last.

A local version integer does not automatically cancel an instruction the provider already received. Fencing only protects the executor if the executor actually checks the corresponding condition.

## 13. Pseudocode for accepting a shipping destination

The snippet below illustrates the processing order, not directly compilable Java code. It assumes proposals and quotes were created via server flows with authorization, verification, and context binding.

```java
DestinationReply acceptDestination(
        AuthenticatedActor actor,
        OrderId orderId,
        AcceptDestinationCommand command,
        String idempotencyKey) {

    validateAllowedFieldsAndLimits(command, idempotencyKey);

    return transactions.execute(() -> {
        Order order = orders.lockByTenantAndId(actor.tenantId(), orderId)
                .orElseThrow(this::notFound);
        authorization.requireCanChangeDestination(actor, order);

        RequestScope scope = scopeFor(actor, "ACCEPT_DESTINATION", idempotencyKey);
        Fingerprint fingerprint = fingerprintOf(orderId, command);

        StoredRequest previous = idempotency.find(scope);
        if (previous != null) {
            requireSameFingerprint(previous, fingerprint);
            return previous.originalReplyOrProcessingReply();
        }
        idempotency.claimWithUniqueConstraint(scope, fingerprint);

        DestinationProposal proposal = proposals.lockForOrder(
                actor.tenantId(), order.id(), command.proposalId());
        authorization.requireCanUseProposal(actor, proposal);

        if (proposal.isAlreadyAccepted()) {
            DestinationReply reply = replyForAcceptedProposal(proposal);
            idempotency.complete(scope, reply);
            return reply;
        }

        order.requireDestinationMutable();
        order.requireVersion(command.expectedOrderVersion());

        ShippingQuote quote = quotes.loadForOrder(
                actor.tenantId(), order.id(), command.quoteId());
        Instant decisionTime = databaseClock.currentDecisionTime();

        proposal.requireUnchangedAndUsableAt(decisionTime);
        quote.requireMatches(order, proposal, decisionTime);

        // Read only local evidence/policy within this transaction.
        Eligibility decision = destinationPolicy.evaluateCurrentContext(
                order, proposal, quote, decisionTime);
        decision.requireAllow();
        financialApproval.requireSatisfied(order, proposal, quote);

        // Save snapshot, quote, approval, and bump related revisions.
        ApprovedDestination approved = orders.applyApprovedDestination(
                order, proposal, quote, decision);
        proposals.markAccepted(proposal, approved);

        audit.recordDestinationAccepted(actor, order, approved);
        outbox.appendDestinationApproved(order, approved);

        DestinationReply reply = accepted(approved);
        idempotency.complete(scope, reply);
        return reply;
    });
}
```

Details to clarify during implementation:

- All locks and queries on proposals/quotes must be scoped to the right tenant and order; knowing an ID grants no usage rights.
- `claimWithUniqueConstraint` has a contention protocol. If the database forces a rollback on conflict, start a new transaction to read the outcome rather than continuing on a failed transaction.
- A proposal can only be activated once. Returning a reply for an already-accepted proposal gives the historical outcome; the order-read endpoint reflects the current destination if the order changed afterward.
- `quote.requireMatches` must verify actual context bindings, not just expiration.
- `evaluateCurrentContext` does not accept client-supplied `allowed` or `reviewApproved` flags.
- The new approval is bound to the post-update `destinationVersion` and `fulfillmentRevision`, along with the exact snapshot and service.
- `financialApproval` must not merely check "is the order paid". It must prove the current adjustment has been accepted and settled properly.
- Any mutable data affecting the decision needs compatible locking, versioning, or immutable evidence. Locking the order does not lock an independently edited configuration table.
- Do not call address or carrier providers inside this transaction.

## 14. Policy changes between checkout and fulfillment

Distinguish two groups of data:

| Group | Example | Handling when changed |
|---|---|---|
| Accepted commercial terms | Approved shipping fee, promotion version | Do not unilaterally change prices or charge extra without an adjustment workflow |
| Mandatory operational conditions at delivery time | Route suspended, pickup point closed, active hard limits | Check at execution boundary; may place on hold and require selecting a new option |

Do not use "approved at checkout" to bypass a mandatory constraint before emitting a shipping command. Also do not use "new policy" to unilaterally alter prices on already-paid orders.

The design must specify which conditions are locked in, which must be re-checked, and behavior when they change. If no valid option remains, transition to hold/review or an appropriate cancellation workflow; do not automatically swap the address to a nearby destination.

If integrations involve external condition data that updates slowly, the model must express data freshness and assurance limits. A local `ALLOW` cannot guarantee physical conditions the system has not yet observed.

## 15. Understandable API contracts and responses

An API flow may separate:

```text
POST /orders/{orderId}/destination-proposals
  -> receives candidate or savedAddressId, checks authorization, normalizes/verifies

POST /orders/{orderId}/shipping-quotes
  -> creates quote for verified proposal and context

POST /orders/{orderId}/shipping-destination-acceptances
  -> accepts proposal + quote in an idempotent transaction

GET /orders/{orderId}/shipping-destination
  -> reads active snapshot and related statuses
```

This is one way to structure it, not a requirement to use those exact endpoints. What matters is having no shortcut that writes an address onto an order while bypassing invariants.

An acceptance response may include:

```json
{
  "orderId": "ord_2001",
  "destinationSnapshotId": "dest_snap_91",
  "destinationVersion": 3,
  "fulfillmentRevision": 8,
  "destinationDecision": "ALLOW",
  "fulfillmentState": "DESTINATION_APPROVED"
}
```

Do not phrase the response as "shipped to new address" when only the destination was accepted. If awaiting review or payment adjustment, the response must reflect the corresponding pending state and not yet permit fulfillment.

Stable error codes can distinguish:

- `DESTINATION_NOT_SUPPORTED`: destination and current condition combination is disallowed.
- `DESTINATION_REVIEW_REQUIRED`: insufficient evidence to proceed.
- `SHIPPING_QUOTE_CONTEXT_MISMATCH`: quote does not match proposal or context.
- `SHIPPING_QUOTE_EXPIRED`: a new quote is needed.
- `DESTINATION_CHANGE_LOCKED`: past the normal change milestone.
- `ORDER_VERSION_CONFLICT`: order has changed.
- `IDEMPOTENCY_KEY_REUSED`: same key used for a different intent.

Messages should help authorized callers know the next step without leaking another user's address, sensitive internal data, or details enabling enumeration of restricted entities.

## 16. Logic-attack testing matrix

| Scenario | Test method | What must be proven |
|---|---|---|
| Using another user's address | Submit unshared `savedAddressId` | Not read, verified on caller's behalf, or attached to order |
| Cross-tenant access | Use order/proposal/quote from another tenant | No cross-tenant link created and no data leaked |
| Spoofed zone and approval state | Send `shippingZoneId`, `isVerified`, `approved` | Server does not use them as policy conclusions |
| Conflicting address fields | Country, postal code, coordinates point to different targets | Denied or sent to review, not cherry-picked to lower fee |
| Dual representations causing skew | Whitespace variants, Unicode, oversized fields | Quote and fulfillment use same canonical snapshot, no silent meaning shift |
| Ambiguous address result | Simulate multiple candidates or provider timeout | No label created from insufficiently verified data |
| Wrong service for item type | Special-handling item with standard service | Not based solely on general zone support |
| Quote reuse | Quote for destination A, confirm destination B | Binding conflict, A's fee not kept to ship to B |
| Warehouse or item swap | Reuse quote after changing context | Affected constraints must be re-evaluated |
| Address book modification | Edit `addr_71` after checkout | Active order snapshot is unaffected |
| Same-zone apartment change | Keep zoneId but change unit number | Exact address binding updated and properly approved |
| Post-payment destination swap | Switch to destination with surcharge | Adjustment obligation not skipped; no auto-charge without consent |
| COD condition change | Select destination not supporting current payment method | Does not inherit old destination's eligibility |
| Forged approval | Use approval from another proposal | Rejected outside approved scope |
| Replay same key | Send identical payload concurrently | Proposal activated once, no duplicate version bumps or charges |
| Same key, different payload | Swap proposalId or quoteId | Conflict returned, key not reinterpreted |
| Rotating keys | Resubmit already-accepted proposal | Proposal or fee adjustment not triggered twice |
| Destination edit vs label race | Controlled interleaving schedule | One destination claimed consistently or edit blocked by state machine |
| Stale event | Deliver version 3 after version 4 | No command emitted to version 3 destination |
| Stale callback | Report old label succeeded after replacement | Active label not overwritten; reconciled properly |
| Label-creation timeout | Provider creates label then drops response | Retry does not create an extra active label |
| Pickup point closed | Change status post-quote, pre-dispatch | Re-checked against defined operational conditions |
| Revoked access | Actor loses permission then replays old key | Order data not replayed outside current authority |
| Admin endpoint | Attempt direct address update | Cannot bypass fulfillment barriers and policy |

### 16.1. Testing concurrency with controlled schedules

Use barriers or latches to bring threads to the decision point. Do not just add `sleep` and hope to catch a race.

Two minimum schedules:

```text
Schedule A - Destination change wins:
  1. Change thread holds lock, accepts B, increments destinationVersion/revision.
  2. Label thread waits on same aggregate.
  3. Change commits.
  4. Label thread reads current binding and only claims B if eligible.

Schedule B - Label creation wins:
  1. Label thread holds lock, claims A, transitions to LABEL_REQUESTED.
  2. Change thread waits.
  3. Label creation commits.
  4. Change thread sees frozen state and cannot update B via regular API.
```

Add a mock provider that pauses after executing before returning a response. Restart workers, redeliver outbox messages, and send late callbacks to test recovery.

### 16.2. Assertions must verify business outcomes

Beyond HTTP status, verify:

- Active snapshot and version on the order.
- Proposal, quote, approval, and label operation all bound to the exact same context.
- No provider command used an unapproved or stale destination.
- Active label count per shipment and validity of replacement labels.
- Count of recorded fee adjustment obligations and actual ledger entries.
- No unauthorized personal data in responses, logs, or events.
- Presence of audit records and durable work intent after process crash.

Do not merely count HTTP calls to the provider. Retrying with the same identifier may be valid; what must be proven is that the number of effects and actual shipping destination are controlled.

## 17. Audit and operations

Audit records should answer who changed the destination, from which snapshot to which snapshot, under which policy version, and which shipping command was created.

Useful fields:

```text
tenantId, orderId, actorId, actorType
proposalId, oldSnapshotId, newSnapshotId
destinationVersionBefore, destinationVersionAfter
fulfillmentRevision, policyVersion, quoteId, approvalId
decision, reasonCode, decisionTime
labelOperationId, carrierReference, eventId, correlationId
```

Audit read permissions may differ from full address read permissions. Display only the personal data necessary for the job and avoid copying full addresses across multiple log systems.

Monitor signals:

- Repeated attempts to use quotes with mismatched proposals or unauthorized addresses.
- Frequent destination changes immediately after payment or near label creation.
- Proposals stuck in review, label operations with unknown outcomes, delayed outbox.
- Discrepancies between active snapshot and destination in provider data.
- Unusual frequency of manual exceptions or fee adjustments.

These signals aid abuse detection; they do not by themselves prove malicious intent. Buyers can legitimately change addresses. The system must enforce invariants for all users rather than relying on guessing intent.

During incident handling, use authorized business commands with audit trails. Editing an address directly in the database can leave labels, quotes, approvals, and fees pointing to the old version.

## 18. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| An address with all fields filled is deliverable | Schema, verification, and policy are distinct layers |
| Having coordinates means verified | Coordinates require a trusted source, accuracy, and cross-checks |
| A saved address can always be used | Still needs object-level authorization and per-order eligibility |
| A signed quote is safe to use anywhere | Signatures only protect signed content; missing bindings still allow misuse |
| Paid orders can freely change address | Changing destination can alter serviceability, cost, and risk |
| Same zone means same destination | Street number, building, unit, and specific pickup point still matter for delivery |
| Database locks invalidate old provider commands | External side effects require a separate void or reconciliation protocol |
| Idempotency keys prevent all duplicate labels | Business identifiers and active-label limits are also required |
| Staff can edit directly to resolve things fast | Every write path must preserve bindings and state barriers |

## 19. Practice exercises

### Exercise 1: Designing a decision table

A store supports `ZONE_A`, `ZONE_B`, standard items, and special-handling items. Special-handling items may only be delivered to doorstep addresses in `ZONE_A` via a dedicated service. A pickup point in `ZONE_A` supports standard items only.

Build a decision table covering combinations of zone, destination type, item type, and service. Indicate which cases are `DENY`, which must be `REVIEW_REQUIRED` due to insufficient data, and what evidence permits `ALLOW`.

Hint: a pickup point located in the right zone may still fail item-type constraints.

### Exercise 2: Blocking quote reuse

A customer receives a `30,000 VND` quote for address A. They then submit proposal B in a zone costing `70,000 VND`, attaching A's quote.

Identify:

1. Which fields the quote must bind to detect context mismatch.
2. Which transaction accepts the active destination.
3. The state of B while the customer has not accepted the fee adjustment.
4. Conditions required before a worker may create the shipping label.

Hint: checking only quote expiration or whether the order is paid is insufficient.

### Exercise 3: Handling late callbacks

The provider created a label for A, but the local request timed out. Staff want to switch to B and create a different label.

Describe the information requiring reconciliation, which identifiers must stay stable, how to handle label A's validity, and preconditions before activating label B. State the behavior if A's callback reports success after rerouting has begun.

Hint: you cannot conclude label A does not exist simply because local did not receive a response.

## 20. Implementation checklist

- [ ] Address usage permission and order modification permission are checked separately, within the right tenant.
- [ ] Schema, normalization, verification, eligibility, and approval are distinguished.
- [ ] Service zones, fees, and approval outcomes come from server-trusted data.
- [ ] Orders use immutable destination snapshots instead of re-reading mutable address book entries.
- [ ] Quotes and approvals bind to the exact destination, items, warehouse, service, payment, and relevant versions.
- [ ] Pending proposals are not used as active destinations.
- [ ] Destination changes and label creation participate in the same concurrency-control protocol.
- [ ] A freeze milestone exists before external dispatch along with a dedicated rerouting workflow.
- [ ] Idempotency protects APIs; business identifiers and reconciliation protect label creation and financial adjustments.
- [ ] Stale events and callbacks cannot overwrite active revisions or labels.
- [ ] Policy distinguishes finalized commercial terms from operational conditions requiring re-verification.
- [ ] Tests cover quote misuse, post-payment destination changes, races, retries, timeouts, and permission revocation.
- [ ] Audits and provider data support reconciliation without scattering addresses across logs.

Destination rules are protected when the system preserves the link between authorized actors, address snapshots, service conditions, costs, and shipping commands. Any change affecting that relationship must be re-evaluated and accepted via an explicit state transition before creating external side effects.

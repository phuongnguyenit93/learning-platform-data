# Delivery confirmation: confirming delivery by authorization, evidence, and business rules

## 1. Delivery confirmation is a business decision

**Delivery confirmation** is the system's acceptance that a specific delivery obligation has been fulfilled according to the service's policy. This is not merely updating a `delivered = true` field or accepting a `status: DELIVERED` string from a request.

In the Fulfillment Rules chapter, delivery confirmation typically triggers multiple effects: concluding a delivery attempt, updating order progress, notifying the customer, starting a post-sales processing window, or enabling delivery ratings. Some systems also use it as a condition for awarding bonuses or releasing payouts. If confirmed erroneously, an attacker can gain benefits before goods are delivered, deprive customers of dispute windows, or conceal lost goods.

For example, a courier assigned to shipment A takes the code from shipment B to confirm A. Or a buyer modifies `shipmentId` in a request to mark someone else's order as received. Both requests may pass normal authentication; the flaw lies in object-level authorization checks and binding evidence to the exact delivery attempt.

The goal of this lesson is to design delivery confirmation grounded in business invariants, state machines, transactions, and idempotency, while testing logic abuse scenarios. Digital evidence only establishes trust according to the chosen model; it does not absolutely guarantee that every physical event in the real world is accurate.

## 2. Distinguishing order, shipment, delivery attempt, and delivery obligation

| Concept | Role | Why distinguish them? |
|---|---|---|
| Order | Overall purchase transaction | One order may be delivered across multiple packages, warehouses, or waves |
| Shipment | Portion of goods organized to ship together | One shipment being delivered does not mean all shipments of the order are delivered |
| Delivery attempt | One attempt to deliver a shipment | A failed attempt followed by redelivery must create a new attempt or appropriate revision |
| Fulfillment allocation | Quantity portion of each order line assigned to delivery | Avoids counting an item as delivered multiple times when replacement packages or redeliveries exist |
| Proof of delivery | Evidence used to evaluate a delivery attempt | Must be bound to the corresponding shipment, attempt, and policy |
| Order delivery progress | Aggregated result of delivery obligation fulfillment | Must be computed from accepted allocations, not from a single flag on the order |

A failed delivery attempt is a valid outcome that must be recorded, not a successful delivery. Similarly, "carrier reports delivered", "customer confirms receipt", and "system accepts delivery completion" can be three distinct events.

Policy must clearly specify what evidence is sufficient for acceptance under each delivery method. Do not name every incoming event `DELIVERY_CONFIRMED` if the system has not completed its business validation.

## 3. Threat model: who can confirm erroneously and what do they gain?

| Actor or source | Possible behavior | What to protect |
|---|---|---|
| Buyer | Alters shipmentId, confirms another order, replays old requests | Object-level authorization and tenant scope |
| Courier or staff | Uses another package's code, confirms unassigned package, skips physical delivery step | Active assignment and evidence bound to the exact attempt |
| Abused admin account | Directly updates state to hit KPIs or trigger payouts | Privileged operations with conditions, reasons, and appropriate approvals |
| Untrusted client | Sends `otpVerified: true`, spoofed location, fake timestamp, or someone else's proofId | Server verifies evidence and constructs the decision itself |
| Spoofed or replayed webhook | Fakes carrier status or replays multiple times | Source authentication, object mapping, and replay protection |
| Two concurrent tasks | One side returns the goods while the other confirms delivery | Transactions, locks, or conditional version updates |
| Carrier integration | Delivers late, out of order, issues corrections, or reports inaccurately | Distinguish source assertions from system-accepted state |

Do not treat an internal account or a signed webhook as a reason to skip all business checks. Source identity is only one part of the decision: you must still verify the right package, right attempt, right state, and right delivery conditions.

## 4. Business invariants of delivery confirmation

### 4.1. Right object and right authorization

- The shipment belongs to a tenant that the caller or integration account is authorized to act upon.
- Customers only confirm shipments belonging to orders they are authorized to receive or represent per policy.
- Couriers only confirm shipments assigned to them or an authorized group, within an active assignment scope.
- Webhooks only affect shipments mapped from an authenticated carrier account; do not take an arbitrary tenant from the payload to widen privileges.
- Special privileges such as manual confirmation must be checked separately and not inferred from order-viewing permissions.

### 4.2. Right goods and right delivery attempt

- The shipment has a valid dispatch/handover basis per workflow; do not confirm a newly created package not yet authorized for transit.
- Confirmation is bound to `shipmentId`, `attemptId`, and active revision.
- Evidence must not be reused for another package, another delivery attempt, or a changed address without re-evaluation.
- Confirmed quantity must fall within valid dispatched allocations, never increased by the client.
- If partial delivery occurs, the system must represent the received portion and the remaining portion; do not label the entire shipment delivered when only part was received.

### 4.3. Right effects and right timing

- Each delivery obligation is recorded as completed only once under the chosen allocation model.
- Retries or duplicate messages must not grant extra bonus points, payouts, business notifications, or delivered-quantity increments.
- A shipment that is returning, returned, or cancelled must not transition to delivered via the standard confirmation path.
- Shipment state, accepted confirmation, challenge consumption, and event-emission intent must be consistent within an appropriate transaction boundary.
- Recording time comes from the server; source-reported time is stored separately and does not solely determine state ordering.

Confirming delivery does not mean full payment has been collected or settled. For COD, receiving goods, collecting cash at the door, and remitting funds from the carrier are distinct facts. Do not transition payment state to `PAID` merely because the shipment became `DELIVERED`.

## 5. Choosing an evidence policy instead of checking a single flag

No single type of evidence fits every delivery method. The system should map delivery method, risk level, and integration contract to an explicit policy.

| Evidence | What can it support concluding? | Limitations to understand |
|---|---|---|
| Customer confirms in a logged-in session | Authorized account acknowledged receiving a specific shipment | Account may be compromised; does not prove every physical detail on its own |
| OTP or pickup code | Confirmer possesses the code issued for a specific attempt | Code may be leaked, forwarded, or obtained before delivery |
| Authenticated carrier webhook | Trusted integration source reported an outcome | Does not guarantee physical outcome accuracy or correct shipment mapping on its own |
| Signature or delivery photo | Adds evidence per designed workflow | May be reused, misattributed, or faked; requires access control and link checks |
| Location, time, device info | Supporting signals for anomaly detection | Data may be inaccurate or spoofed; does not replace core authorization and verification |
| Manual inspection decision | Exception handling with basis and accountable owner | Requires separate permission, reason, and approval matching risk level |

For example, pickup-point delivery may require a valid pickup code. Delivery via a carrier with delegated proof mechanisms may accept their event after authentication and cross-checking. High-value deliveries may require an extra verification step.

These choices must be defined server-side. Requests must not select a weaker policy by sending `proofType: NONE` or `manualOverride: true`.

If a carrier reports `otpVerified: true`, accept that claim only when policy trusts and delegates code verification to that integration. A field with the same name sent by another client carries no equivalent weight.

## 6. State machine: confirming at the right stage

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PACKED: Validly packed
    PACKED --> HANDED_OVER: Handed over to carrier
    HANDED_OVER --> OUT_FOR_DELIVERY: Delivery attempt started
    OUT_FOR_DELIVERY --> OUT_FOR_DELIVERY: Failed attempt recorded, retried per policy
    OUT_FOR_DELIVERY --> DELIVERED: Delivery proof accepted
    OUT_FOR_DELIVERY --> RETURNING: Return initiated
    RETURNING --> RETURNED: Return confirmed
    CREATED --> CANCELLED: Cancelled before dispatch
    PACKED --> CANCELLED: Cancelled and stock released per workflow
```

The diagram illustrates the full delivery flow of a single shipment. For partial deliveries, appropriate allocation states or outcomes must be added. Overall order state need not use the exact same state set as shipment state.

A failed attempt must be closed with its corresponding outcome; if a new attempt is created, the old attempt's challenge can no longer be used. The self-loop in the diagram does not mean all attempts share one `attemptId` or one OTP.

If a `DELIVERED` notification arrives before an `OUT_FOR_DELIVERY` notification, do not arbitrarily backfill states or skip dispatch preconditions. You may hold the event for reconciliation, or apply a specifically designed terminal-event path once all required basis exists under the source contract. A missing intermediate message and genuinely skipping a business step are two cases that must be distinguished.

After delivery has been accepted, the customer may open a dispute or return. Record that workflow separately while preserving the original confirmation history and adjustment basis. Do not merely revert `DELIVERED` back to `OUT_FOR_DELIVERY` as if the confirmation never happened.

## 7. Designing a secure OTP or pickup code

OTP is a common mechanism, yet easy to misuse if implemented merely as comparing two strings and updating state.

### 7.1. Challenges must be bound to the exact context

A challenge should contain appropriate fields such as:

```text
challengeId
tenantId, shipmentId, attemptId
related deliveryRevision or addressRevision
purpose = CONFIRM_DELIVERY
recipientReference or validly selected receiving channel
issuedAt, expiresAt
maxAttempts, failedAttempts
verifier or protected verification data
consumedAt, revokedAt
```

Do not let the actor change the recipient phone number to their own inside the confirmation request. Changing recipient or address must go through an authorized workflow, increment the revision, and consider invalidating old challenges.

Codes must be generated with an appropriate cryptographic random source. Do not derive them from `orderId`, phone number, timestamp, or sequential numbers. Do not return the code to the courier via the same API the courier uses to confirm if the code's purpose is to prove the recipient provided it.

### 7.2. Expiration, attempt limits, and resends

The server checks expiration using an explicit convention, such as accepting only when `now < expiresAt`. The clock on the caller's device does not decide whether a code is still valid.

Failed guess attempts and resend rates must be limited across appropriate scopes: challenge, shipment/attempt, account, or receiving channel. Do not let resending a code infinitely reset the guess budget for the same delivery attempt. Issuing a new code must follow rate-limiting policy and revoke prior codes per design.

Short codes have a small value space. Storing a plain hash of an OTP is insufficient against offline brute-forcing if the database is leaked. A keyed verification mechanism can be used, with keys managed separately from data and explicitly bound context; meanwhile, expiration and online attempt limits are still required. Do not log plaintext codes in logs, tracing, event payloads, or error messages.

### 7.3. Single-use must be enforced atomically

Two concurrent requests can both read "code unused" and both pass if reading and marking are separated. You must lock the challenge record or use a conditional operation, coordinated with committing the shipment in the same local transaction if they share a database.

```text
Check shipment scope and state
  → lock or version-guard shipment/attempt
  → verify challenge matches context, is unexpired, unrevoked, unused
  → verify code within attempt limit
  → mark challenge consumed
  → transition shipment or allocation to accepted outcome
  → write confirmation and outbox
  → commit together
```

If transitioning the shipment fails, consuming the challenge must also roll back under this design. Do not consume the code and leave the shipment stuck in the old state merely because a subsequent write failed.

The wrong-code path has a different requirement: the failed-attempt counter must be persisted. If you increment `failedAttempts` and then throw an exception that rolls back the entire transaction, an attacker can guess codes without the counter increasing. You must design a rejection path that commits the counter, or an independent rate-limiting mechanism with suitable guarantees; do not create a successful confirmation on that path.

If the challenge lives in a separate service, consuming the code and updating the shipment do not automatically become atomic via the order transaction. A reservation/commit verification protocol, idempotency, expiration, and compensation handling suited to the service boundary are required.

## 8. Confirming from webhooks or uploaded evidence

### 8.1. Webhooks must pass both technical authentication and business validation

An intake flow may consist of:

1. Verify signature or source mechanism per provider contract, over the exact payload and integration account. Do not invent a payload canonicalization different from the verification contract.
2. Apply replay protection at the integration layer per supported mechanism; identify the source event and transaction.
3. Map the external shipment reference from the authenticated source account to the internal tenant/shipment.
4. Normalize the source status into internal facts, preserving source identifiers and receipt time.
5. Check attempt, revision, state, quantity, and evidence policy before accepting confirmation.
6. Persist processing outcome to distinguish received, pending reconciliation, rejected, and applied.

Do not take an arbitrary `tenantId` or `orderId` from the payload to look up and update directly. One carrier account may serve multiple customers; mapping must rely on configuration and references established when creating the shipment.

A valid webhook that arrives late may still be inapplicable to the current attempt. Keep a trace and route it to reconciliation rather than silently attaching it to the latest delivery attempt.

### 8.2. Photo or signature evidence must have authorization and linkage

If a request sends `proofId`, the server checks that the evidence belongs to the exact tenant, shipment, attempt, and authorized creator or source. An object existing in storage does not prove the caller has permission to use it for any package.

Do not accept an arbitrary URL as verified evidence. Separate file intake, policy-based content inspection, metadata binding, and the delivery decision step. If evidence evaluation is asynchronous, the state must reflect pending rather than writing `DELIVERED` upfront and hoping the review passes.

Photos, signatures, and location data may contain personal information. Store only what is needed, control view permissions and retention periods; do not put public URLs or sensitive contents into every message and log. A file's hash helps verify stored contents, but does not by itself prove the photo was taken at the right place or time.

## 9. Transactions and idempotency for a confirmation

### 9.1. Minimum data to link

| Data group | Illustrative fields | Role |
|---|---|---|
| Shipment | `tenantId`, `shipmentId`, `orderId`, `state`, `version` | Scope, state, and concurrent-update protection |
| Attempt | `attemptId`, `shipmentId`, `revision`, `assignedAgentId`, `state` | Identifies the active delivery attempt |
| Allocation | Order line, quantity, fulfilled obligation, replacement-package link | Prevents double-counting quantity and premature order completion |
| Confirmation | `confirmationId`, attempt, proof reference, policy, actor, accepted time | Persists decision and basis |
| Command idempotency | Subject/operation scope, key, fingerprint, outcome | Returns the result of the same intent |
| Source receipt | Authenticated source, event/reference, processing status | Reconciles webhooks and deduplicates per source contract |
| Outbox | Event ID, event type, confirmation link | Emits effects after commit |

Under a model with a single successful delivery for the entire shipment, a unique constraint can be enforced for an accepted confirmation per shipment, alongside the confirmation identifier. If the model supports multiple partial receipts, locks and invariants must be based on the corresponding allocation part or receipt; do not apply a single-confirmation constraint across every model.

Uniqueness on the idempotency key does not prevent two different keys from confirming the same obligation. Versions, state conditions, and business constraints at confirmation/allocation are still required.

### 9.2. Java example at the application layer

This code illustrates business gates, not a standalone compilable class. The example assumes full delivery of a single shipment; order, shipment, challenge, confirmation, command, and outbox share the same database. Evidence requiring network calls or file evaluation must be prepared via a separate protocol before entering this local transaction block.

```java
DeliveryResult confirmDelivery(DeliveryCommand command, Caller caller) {
    return transactions.required(() -> {
        var reference = shipments.requireScopedReference(
                caller.tenantId(), command.shipmentId());
        authorization.requireDeliveryConfirmation(caller, reference);

        var claim = commands.claimOrRead(
                caller,
                "CONFIRM_DELIVERY",
                command.idempotencyKey(),
                fingerprints.forDelivery(command));

        if (claim.isCompleted()) {
            authorization.requireReadConfirmation(caller, claim);
            return claim.savedResult();
        }

        var order = orders.lock(reference.orderId(), caller.tenantId());
        var shipment = shipments.lock(
                caller.tenantId(), command.shipmentId());
        var attempt = attempts.requireCurrent(shipment, command.attemptId());

        rules.requireEligible(shipment, attempt, command.expectedVersion());
        authorization.requireCurrentAssignment(caller, shipment, attempt);

        var verification = proofs.verifyWithLocalLocks(
                shipment, attempt, command.proof(), clock.instant());

        if (!verification.accepted()) {
            challenges.persistFailureIfApplicable(verification);
            var denied = DeliveryResult.denied(verification.publicReason());
            commands.completeRejected(claim, denied);
            return denied;
        }

        challenges.consumeIfRequired(verification);
        var confirmation = confirmations.fromVerifiedEvidence(
                shipment, attempt, verification, caller, clock.instant());

        shipments.markDeliveredIfVersionMatches(shipment, confirmation);
        attempts.completeSuccessfully(attempt, confirmation);
        confirmations.append(confirmation);
        orders.recomputeDeliveryProgressUnderLock(order);
        history.appendDeliveryAccepted(confirmation);
        outbox.appendDeliveryAccepted(confirmation);

        var result = DeliveryResult.accepted(confirmation);
        commands.completeAccepted(claim, result);
        return result;
    });
}
```

Conditions required for this example to be meaningful:

- Locking methods must follow the same order as cancellation, return, and other shipment confirmation paths to avoid conflicting lock designs.
- Assignment authorization and current state are rechecked inside the protected region; reference data read prior to locking is insufficient for deciding.
- `markDeliveredIfVersionMatches` must check that the updated row count is exactly one and throw an error triggering rollback if version/state no longer matches. Never ignore the update count.
- `consumeIfRequired` must fail if the challenge is no longer usable; never allow a confirmation to commit after consumption failed.
- The rejected-evidence path returns normally so the necessary failure counter persists in this transaction. Translating that result into an error response at the HTTP layer must not roll back the intentionally persisted counter.
- `claimOrRead` uses a unique constraint and handles concurrency in the adapter. Same key with a different fingerprint must be rejected; an in-progress key has an explicit wait/retry contract.
- The fingerprint must not store a plaintext OTP. If differentiating secret values in the intent is needed, use an appropriate protected representation and avoid storing an easily guessable hash of a short code.
- The business payload is constructed from server verification outcomes, never binding `accepted`, `verified`, or `actorId` fields from the request.

For webhooks, the caller in the equivalent flow is the authenticated service identity, not a customer or courier. Authorization and evidence policies must be selected according to the authoritative source, rather than impersonating a user to bypass checks.

### 9.3. External effects occur after commit

Do not send notifications, award points, or trigger payouts before attempting to persist the confirmation. If the transaction fails, effects outside the database may already have occurred while the shipment remains unconfirmed.

The outbox enables recording event-emission intent alongside the confirmation. Workers can deliver duplicates, so consumers still need deduplication and conditional state transitions. Payouts or rewards must also check their own policies; the delivery event is an input, not permission to bypass holding periods, fraud checks, or dispute workflows.

## 10. Partial delivery, multiple packages, and replacement packages

Suppose an order has three identical items, split into:

```text
Order line L1: 3 units required for delivery
Shipment S1: allocation A1 = 2 units
Shipment S2: allocation A2 = 1 unit
```

When S1 is accepted as delivered, the order only reaches 2/3 progress and must not be marked fully delivered. If S2 is returned, the order has an unfulfilled portion or an exception requiring handling per policy.

One way to express delivery obligation coverage is:

```text
requiredQty[line]
    = quantity required for delivery under the active obligation revision

creditedDeliveredQty[line]
    = accepted quantity bound to non-overlapping obligation parts

hasDeliveryCoverage
    = for every line: creditedDeliveredQty[line] == requiredQty[line]
```

This is a rule about fulfilling obligations, not a return-accounting formula. Valid partial cancellation before dispatch can change the obligation via revision; returning items after receipt is a separate workflow and does not erase past delivery events.

If S2 is lost and S3 is created as a replacement, S3 must be linked to the obligation S2 failed to fulfill. When a late delivery-success notification for S2 arrives, it must not be credited to the order as a new independent unit. Rules are needed for handling original/replacement packages, physically over-delivered goods, and reconciliation.

Two shipments confirmed concurrently can cause lost updates to total progress if each request reads and writes back a single number. You can lock the order during aggregation as in the example, use atomic updates with allocation constraints, or build an idempotent projection with convergence guarantees. If aggregated asynchronously, effects requiring full delivery must rely on authoritative outcomes and must not run prematurely merely because one shipment emitted an event.

## 11. Concurrency and exception scenarios requiring clear decisions

### 11.1. Delivery confirmation racing with return

Both operations must contend on the same shipment version or appropriate lock. One operation is accepted, while the other re-reads the state and enters reconciliation if real-world evidence conflicts.

Do not let one path write `RETURNING` and another write `DELIVERED` in a last-writer-wins fashion. Losing track of either report conceals information that needs resolution.

### 11.2. Pre-handover cancellation racing with delivery confirmation

Pre-dispatch shipment cancellation must coordinate with warehouse dispatch/handover. Once a shipment enters transit, a customer request may become a delivery interception or return request rather than a simple cancellation.

The confirmation flow must check the current basis and state rather than relying on data previously loaded by the client. If data indicates cancelled while the carrier still reports physical delivery, preserve the source event and handle as an exception; do not silently overwrite state to hide the conflict.

### 11.3. Changing recipient or address after issuing a code

Changes can invalidate the context of existing evidence. You must increment the appropriate revision, update delivery per workflow, and invalidate unused challenges/proofs when policy requires. Do not merely edit the address on the order while keeping all old attempts and codes active.

### 11.4. Missing OTP or customer disputes receipt

Do not use a default code or an admin account to bypass checks. Provide an exception path with proper authorization, supplemental evidence, reason, and approval. When basis is insufficient, hold the state as pending verification or disputed rather than asserting delivery succeeded.

If confirmation was already accepted and a dispute arises, preserve both the confirmation and the dispute case. A dispute does not automatically prove the prior confirmation was fraudulent; conversely, a valid OTP alone does not automatically refute every claim. Conclusions must rely on policy and consolidated evidence.

## 12. Audit: record decisions, not just requests

An accepted confirmation should make it possible to trace:

- Relevant tenant, order, shipment, attempt, allocation, and revision.
- Executing actor and authorization basis, including assignment or manual decision if any.
- Evidence type, reference to verified evidence, and applied policy version.
- Source event, command/idempotency key, and confirmation ID.
- Source-reported time, system receipt time, and acceptance time; do not collapse all three meanings into one arbitrary column.
- Before/after state and version, along with effects emitted from the outbox.

Do not record OTPs, authentication tokens, or full sensitive payloads in the audit. For external proofs, store identifiers and verification details needed per policy rather than duplicating data indiscriminately.

Signals to monitor include confirmations outside assignments, high failed-code counts, abnormal code resends, cross-attempt proof reuse, unmappable webhooks, version conflicts, under-delivered orders marked complete, and spikes in manual confirmations.

Logs of rejected actions must be distinguished from successful delivery history. Receiving a request does not mean the package was delivered or a confirmation committed.

## 13. Testing logic-attack scenarios

| Group | Setup and action | Result to prove |
|---|---|---|
| Happy path | Shipment out for delivery, right attempt, and valid evidence | Exact confirmation accepted; state/version and allocation updated consistently |
| Object-level authorization | Customer changes shipmentId to another user's or another tenant's order | Not confirmed and cannot read private proof/outcome |
| Assignment authorization | Courier confirms a package not belonging to active assignment | Rejected even though account is logged in and knows shipmentId |
| Spoofed verification result | Send `otpVerified: true`, `delivered: true`, or admin actorId | Server does not use those fields as authoritative evidence or identity |
| Skipping transit steps | Confirm newly created or cancelled shipment | Does not transition to DELIVERED and emits no success effects |
| Wrong-context code | Use valid code from another shipment/attempt/revision | Rejected, does not consume another object's authorization |
| Code expiration | Try before expiry, at exact expiry moment, and after expiry | Follows server clock convention, not client time |
| Code guessing | Submit many wrong codes, including parallel requests | Attempt limit takes effect and counter is not unintentionally rolled back |
| Code resends | Reissue multiple times then try old code | Enforces revocation policy and delivery attempt's guess budget |
| Concurrent code usage | Two requests concurrently submit the valid unused code | Only one business effect; the other receives retry result or appropriate conflict |
| Recipient change | Change address or recipient after issuing challenge | Old proof evaluated against revision, not automatically applied to new context |
| Spoofed webhook | Alter body, source, or reference to affect another shipment | Authentication and mapping block application; self-reported tenant not trusted |
| Duplicate/out-of-order webhook | Replay old event or send DELIVERED before prerequisite events | No duplicate effects, no bypassed invariants; pending/reconciliation state when needed |
| Proof reuse | Use valid proofId from another package or old attempt | Not accepted merely because the object exists |
| Partial delivery | Confirm only S1 covering 2/3 of example quantity | Order is not yet considered fully delivered |
| Replacement package | S3 delivers as replacement then late DELIVERED arrives for S2 | Does not double-credit one obligation; late event stored and reconciled |
| Return race | Synchronize RETURNING and DELIVERED requests on the same version | One decision wins; losing decision does not record false success |
| Mid-transaction failure | Inject failure writing confirmation/history/outbox after code consumption | Does not leave consumed code or new state orphaned outside design |
| Lost response | Commit completes then retry with same idempotency key | Returns saved result; does not confirm or award points a second time |
| Two different keys | Send two valid commands with two keys for the same obligation | Shipment/allocation invariants still prevent duplicate delivery effect |
| COD | Delivery succeeds without corresponding collection/settlement proof | Does not automatically mark funds collected or remitted |
| Manual exception | Unauthorized user sends manualOverride or omits reason | Cannot bypass policy; approved action has clear audit |
| Duplicate consumer | Redeliver message after notification or benefit was already applied | Does not create additional business effects for the same confirmation |

Tests must verify persisted data and external effects, not just HTTP status. In particular, a rejection response does not prove the OTP attempt counter was saved, nor does it prove no notification or benefit was created beforehand.

For race conditions, synchronization points are needed so two requests genuinely collide at the check/update region. For expiration, use a controllable clock. For failure injection, place faults right at the boundaries of challenge consumption, shipment update, and outbox write to verify the designed atomicity.

## 14. How to evaluate a trustworthy confirmation outcome

When reviewing a confirmation, verify the explanatory chain: which principal was authorized for this shipment, which delivery attempt and revision were active, which evidence was verified under which policy, which obligation was fulfilled, and which transaction committed the outcome.

Then check the aggregation: whether the order is fully delivered or only partially delivered, whether there are replacement packages or unreconciled late events, and whether financial/post-sales effects have passed their own conditions. Every step requires authoritative data and concrete invariants so a "delivered" signal never becomes a shortcut bypassing business rules.

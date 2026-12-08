# External status authority

## 1. Objectives and scope

In the **External Trust** chapter, *external status authority* answers the question: **what is an external source authorized to confirm, for which object, and what is the internal system allowed to do based on that confirmation?**

A webhook with a valid signature, an API response over a protected connection, or a `status=APPROVED` field is not enough to decide an entire business workflow. That source may only have authority over payment, shipping, or a risk check result. Decisions to lock pricing, release holds, grant permissions, or fulfill orders must still obey invariants and state machines owned by the application.

This lesson focuses on business logic security:

- Determining which source has authority over each fact.
- Distinguishing source authentication from authorizing state transitions.
- Binding external statuses to the right tenant, account, transaction, and business version.
- Combining external facts with pricing, approvals, and object-level permissions.
- Applying asynchronous results using transactions, idempotency, and abuse-case testing.

The matrices, status names, and code snippets below are **illustrative designs**. They must be adapted to actual API contracts, currency models, and policies; they are not universal guarantees for every partner.

## 2. How can a valid status be misused?

Suppose an order requires three conditions before fulfillment:

1. Pricing has been locked by the server for the order version.
2. Valid internal approval exists.
3. Payment matching the obligation has been confirmed.

The payment gateway sends:

```json
{
  "eventId": "evt_demo_71",
  "paymentId": "pay_demo_19",
  "status": "SUCCESS",
  "amountMinor": 1250000,
  "currency": "VND",
  "metadata": {
    "orderId": "order_demo_42"
  }
}
```

A dangerous handling pattern:

```java
// Anti-pattern: trusting payload beyond its scope of authority.
if (signatureIsValid(request)) {
    Order order = orders.findById(payload.metadata().orderId());
    order.setStatus(OrderStatus.APPROVED);
    order.setPaid(true);
    fulfillment.release(order);
}
```

Even with a genuine signature, this code can still be wrong because:

- `orderId` in metadata may have been set through another insufficiently controlled flow.
- The transaction may belong to an inappropriate merchant account or environment.
- The amount may not match the locked price, or the payment may belong to an old order version.
- The external status may only indicate success of an authorization step, not capture per policy.
- The order may not have been approved or may already be cancelled.
- Duplicate callbacks may generate another fulfillment order.

The core mistake is granting the payment source authority to decide both approval and fulfillment. The goal of a secure design is to ingest the exact payment fact, then re-evaluate internal conditions.

## 3. Distinguish observations, facts, and decisions

These three concepts should have separate representations in the design.

| Concept | Example | What cannot yet be inferred |
| --- | --- | --- |
| External observation | Received an event reporting `SUCCESS` for payment X | Whether the event is valid, for the right account, and for the right obligation |
| Accepted fact | Verified X completed capture of the right amount and currency for obligation Y | Does not yet mean Y satisfies all conditions for fulfillment |
| Domain decision | Order transitions to awaiting fulfillment because all conditions are met | Not a verbatim copy of external status |

A fact needs to carry provenance and scope. For example:

```text
Fact:
  type = PAYMENT_CAPTURE_CONFIRMED
  source = gateway-A
  merchantAccount = merchant-17
  environment = production
  externalObject = payment-19
  internalOperation = operation-88
  obligation = obligation-42-v3
  amountMinor = 1250000
  currency = VND
  evidence = observation-71
```

The names above are a proposed internal model, not a specific provider's schema.

Important distinctions:

- **"Webhook received"** is an ingestion state.
- **"Webhook verified"** is the result of checking source and integrity.
- **"Payment fact accepted"** additionally requires object binding and semantic checks.
- **"Allowed to fulfill"** additionally requires the remaining business conditions.

OWASP distinguishes authentication from authorization: establishing identity does not imply permission to perform every operation on every resource. This same distinction applies to partners sending statuses. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 4. Build an authority matrix by fact

Do not attach a generic `trusted=true` flag to a partner and trust every field they send. Specify which source is authorized to confirm which type of fact.

| Fact or decision | Source that may be granted authority | Binding conditions | Must not be inferred automatically |
| --- | --- | --- | --- |
| Payment transaction outcome | Configured payment gateway | Right account, environment, object, and obligation | Internal approval, new price, admin permission |
| Risk assessment result | Selected assessment provider | Right request profile, data version, and expiration | Guaranteed payment capture or approval bypass |
| Parcel status | Carrier of the linked shipment | Right tracking number and shipping account | Payment succeeded |
| Locked order price | Internal pricing domain layer or explicitly authorized service | Right order version and pricing policy | Client allowed to write its own price onto the order |
| Approval decision | Internal approval workflow | Right approver, permission, and approved data | A `SUCCESS` payment replaces all approval steps |
| Resource access permission | Application's authorization decision engine | Right subject, tenant, resource, and action | Self-declared role from an unauthorized source |
| Operational adjustment | Authorized admin workflow | Evidence, reason, and audit trail | Staff allowed to edit partner facts to any arbitrary value |

A system may intentionally delegate approval decisions to an external service. When doing so, explicit policy must define the decision type, target object, limits, expiration, and still-mandatory conditions. Authority delegation must not happen accidentally because two systems happen to use the string `APPROVED`.

Structure the rules explicitly:

```text
Source S, via channel C, within account A and environment E,
is authorized to confirm fact F for linked object O,
if evidence profile P is satisfied and policy version V permits.
```

For example: gateway A, via verified webhook or configured lookup API, is authorized to confirm payment outcomes belonging to merchant 17 in production. This rule does not grant authority to change prices, tenants, or approval decisions.

Do not build a global precedence table such as "partner always wins over internal data." Authority must be evaluated per fact: a payment source can be right that funds were captured while the internal system is simultaneously right that the order was cancelled. Both facts can coexist and require an exception-handling flow.

## 5. Four layers of checks before trusting a status

### 5.1. Are the source and channel right?

Determine the source from server configuration and protocol verification results. Do not take `source=trusted-partner` in the body as evidence.

Examples of acceptable channels:

- Webhooks verified according to the partner's protocol.
- API results called by the backend to a configured endpoint, with the right credentials and account context.
- Reconciliation files ingested through a process checking source, integrity, and scope.

A self-declared header, a standalone IP address, or a screenshot showing "success" cannot substitute for the specified evidence profile.

For protocols signing raw content, verify over the exact bytes specified by the provider. For instance, Stripe requires the raw body to verify signatures, not JSON that has been parsed and re-serialized. [Source: Stripe Webhooks](https://docs.stripe.com/webhooks).

### 5.2. Does the source have authority within this scope?

Different merchant accounts, connected accounts, tenants, or environments at the same provider can belong to different boundaries.

A test event can have a valid signature produced with a test secret. That does not give it authority to confirm production payments. Likewise, a result from merchant account A must not update an obligation belonging to B.

If an endpoint receives events for multiple accounts, verify the account context per contract and match it against the internal registry. Do not assume one endpoint secret means all events belong to a single tenant.

### 5.3. Which exact object does the status describe?

Use server-created and server-controlled bindings:

```text
(provider, account, environment, externalObjectId)
    -> internalOperationId
    -> obligationId
    -> tenantId + orderId + orderRevision
```

Do not look up globally by `externalObjectId` alone if the identifier is not guaranteed unique across all accounts. Do not switch the tenant in the processing context based on a self-declared `tenantId` field.

Metadata can assist correlation or diagnostics, but must match stored bindings. Partners must not gain authority to create a new link to an arbitrary order merely by sending an order ID in a callback.

### 5.4. Does the content match business semantics?

Check at least the fields affecting the decision:

- Object type and operation type.
- Status under a supported schema/protocol version.
- Amount, currency, and unit representation.
- Bound obligation or operation ID.
- Recipient or relevant account info if required by contract.
- Approved data version and expiration conditions.

A `SUCCESS` result with a valid signature but the wrong amount must be stored and routed for clarification per policy; it must not make the order eligible for fulfillment. At the same time, do not ignore the possibility that money actually moved: retain evidence for reconciliation or compensation.

## 6. Normalize meaning, not just status names

### 6.1. Separate technical status from business status

| Signal received | Possible meaning | Dangerous interpretation |
| --- | --- | --- |
| HTTP 200 | Request processed or notification accepted | Order is paid |
| `accepted` / `processing` | Work has no final result yet | Eligible for fulfillment |
| `authorized` | A protocol-level authorization exists | Full funds captured |
| `captured` / `succeeded` | Success as defined for that specific object type | All internal conditions are met |
| `failed` | A step or attempt failed | Entire obligation definitely produced no side effects |
| Timeout | Outcome of call unknown within wait window | Partner declined or cancelled |
| Dashboard shows "complete" | A summary label for display | Sufficient detail to automatically change internal state |

Adapters must map by the combination `provider + object type + operation + schema version`. A generic `status.contains("success")` check is unsafe.

For example, Stripe distinguishes `processing`, `requires_capture`, and `succeeded` on a PaymentIntent. `requires_capture` does not mean full funds have been captured; `succeeded` describes a completed payment flow. The object and related data must still be checked per the integration contract. [Source: Stripe Payment status updates](https://docs.stripe.com/payments/payment-intents/verifying-status).

Do not copy one provider's status table to another simply because names match. For partial payments, multiple captures, or split payment methods, a single `paid` boolean usually cannot represent enough facts to make decisions.

### 6.2. Unrecognized statuses must have dedicated handling

If a provider adds a new status:

- Do not treat out-of-enum values as success by default.
- Do not treat missing or null fields as `APPROVED`.
- Store valid evidence within allowed data-retention limits.
- Mark as uninterpretable and require a lookup or adapter update.
- Block sensitive steps depending on that fact.

Distinguish two things: **unable to confirm a condition** and **confirmed condition failed**. For instance, not understanding a payment status is not enough to conclude no money was captured and allow initiating a new collection obligation.

### 6.3. Display data is not an authoritative API

Do not use browser page content, `success=true` query parameters, the DOM, emails, or screenshots as sources for automatic business confirmation.

A suitable path for a return URL:

```text
User returns from partner
    -> Backend checks permissions on internal operation
    -> Reads verified state
    -> If needed, schedules lookup via configured adapter
    -> UI displays verifying or confirmed result
```

The client may report "I finished the external step" as a hint to check. The client must never transition an operation to success on its own.

## 7. Freshness, ordering, and finality of statuses

### 7.1. Multiple kinds of timestamps exist

| Timestamp | Meaning | Does not prove |
| --- | --- | --- |
| `occurredAt` | When the source claims the event occurred | That it is the latest or only version |
| Signing/delivery time | Used for protocol and replay checks per provider | That the business event just happened |
| `receivedAt` | When the internal system received it | Ordering at the source |
| `verifiedAt` | When evidence checks completed | That data cannot change afterward |
| `appliedAt` | When the internal decision committed | That the decision remains valid for all future tasks |

An old callback delivered late can still be important evidence of a capture. Do not apply a blanket TTL that discards all events with old `occurredAt`; handle according to fact type and replay contract.

Conversely, an old risk-scoring result may no longer qualify to approve an edited order. Freshness must be tied to **fact type and intended use**.

### 7.2. Do not use "last-arrival wins"

Stripe does not guarantee events are delivered in the order they were generated. Therefore, receiving `processing` after `succeeded` is not enough to conclude the payment reverted to processing. [Source: Stripe Webhooks — Event ordering](https://docs.stripe.com/webhooks#event-ordering).

Recommended rules:

- If the provider guarantees sequence/version per exact object, use it within its guaranteed scope.
- Do not infer sequence from event ID or timestamp if the contract does not specify it.
- Store old observations for audit; do not necessarily use them to overwrite current projections.
- If ordering cannot be determined or significant conflicts exist, perform an additional lookup or route to exception handling.
- Callbacks and lookup APIs must pass through the same fact-acceptance policy.

OWASP also recommends relying on sequence/version only when documented by the issuer; timestamps alone may not establish order. [Source: OWASP Webhook Security](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html).

A GET issued after a callback does not automatically provide the latest updates if the API has read/display lag. Do not let a stale lookup response erase verified success evidence simply because the response arrived most recently.

### 7.3. Distinguish historical facts from current status

Example:

```text
Historical fact:
  Capture C succeeded for amount X.

Subsequent fact:
  Refund R refunded X for capture C.

Current state:
  The obligation no longer has sufficient net funds to continue service delivery,
  if that is the product policy.
```

A refund does not make the historical fact "capture occurred" false. It adds another event that must be accounted for in the ledger and current policy.

Do not place all statuses onto a linear number line and pick the maximum. `CAPTURED`, `REFUNDED`, `DISPUTED`, and `DELIVERED` can belong to different dimensions with no universal total ordering.

The system should store history and build projections per domain: payment, refund, dispute, approval, fulfillment. Business decisions read the relevant projections rather than one `status` column overloaded with every meaning.

## 8. Internal invariants decide the next step

For a single-payment, full-amount order example, fulfillment eligibility can be expressed as:

```text
mayFulfill(order) =
    order is in an allowed state
    AND price is locked for the exact orderRevision
    AND approval is valid for that data
    AND an accepted payment fact exists for the exact obligation
    AND amount/currency match the obligation
    AND no hold/block invalidates payment eligibility
    AND inventory/fulfillment capacity remains valid
    AND no corresponding fulfillment effect has been created yet
```

This is a policy example, not a universal formula for every product. With partial payments or split shipments, a more detailed money and obligation allocation model is needed.

Some invariants should be written as concrete requirements:

1. **No external source changes prices on its own.** Payment results are compared against the locked price, not used to overwrite the amount due.
2. **Payment does not replace approval.** Only the authorized workflow records approval decisions.
3. **Do not change object bindings from a callback.** A payment bound to operation A must not move to order B based on new metadata.
4. **Do not reuse evidence across different obligations.** One payment does not pay for two independent orders.
5. **Do not apply old approvals to changed data.** Editing critical fields must invalidate or re-evaluate approval per policy.
6. **Do not create duplicate effects.** Multiple deliveries or multiple events about the same transaction must not fulfill goods multiple times.

OWASP requires server-side transaction state transition checks with verification gates tied to execution steps. This helps prevent step skipping and time-of-check to time-of-use flaws. [Source: OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

For example, if a success callback arrives after an order is cancelled: record the fact that money was captured, but do not automatically reopen the order. Open a handling case or initiate a refund operation per policy. Refusing fulfillment does not mean erasing the trace of collected funds.

## 9. Design a controlled ingestion pipeline

```mermaid
flowchart TD
    R["External observation"] --> V["Verify protocol and input limits"]
    V --> S["Resolve source, account, and environment"]
    S --> B["Bind to internal operation and obligation"]
    B --> M["Check semantics and authority policy"]
    M --> F["Record accepted fact"]
    F --> G["Evaluate internal invariants and state machine"]
    G --> D["Commit state, audit, and outbox"]
    V --> X["Reject invalid data"]
    S --> X
    B --> Q["Hold for clarification or bounded quarantine"]
    M --> Q
    G --> H["Hold pending or handle exception"]
```

Not every source needs to provide the same kind of evidence. However, every ingestion path requires an explicit verification profile.

Example of two profiles:

| Profile | Verification method | Decision scope |
| --- | --- | --- |
| Full-result webhook | Signed protocol, schema, account/environment, binding, and required data | May confirm fact if contract is sufficiently strong |
| Thin change notification | Verify source and notification ID, then schedule object fetch | Only flags lookup needed; does not confirm final fact on its own |

Additional lookups are not necessarily mandatory for every webhook. If the contract specifies the payload is authoritative and all checks pass, it can be used directly. Conversely, an event name or ID alone in a notification cannot substitute for missing data.

When making a lookup call, endpoints and credentials must come from a server-managed registry. Do not call an arbitrary "verify status" URL provided by the client or callback. External IDs are treated as data identifiers per contract, not permission to pick the verification server.

## 10. Data model for evidence and decisions

### 10.1. Separate observation storage from facts used for decisions

| Record | Illustrative content | Role |
| --- | --- | --- |
| `ExternalObservation` | Verified source, account, environment, event/object ID, payload fingerprint, timestamps | Evidence of what was received |
| `ExternalBinding` | External object key and internal operation/obligation | Maintains controlled object link |
| `AcceptedFact` | Fact type, normalized value, scope, and related observation | Policy-accepted input |
| `DomainDecision` | Invariants evaluated, policy version, outcome, and reason | Explains why state changed or stayed |
| `DomainEffect` / outbox | Next action with a unique effect key | Emits tasks safely across transaction boundaries |

Exactly five tables are not strictly required; this is a separation of responsibilities. Other structures can be used as long as provenance of facts and decisions remains traceable.

A single `verified=true` flag is usually too ambiguous. Did it verify the signature, account, object, or business acceptance? Use explicit outcomes such as `SOURCE_VERIFIED`, `BINDING_RESOLVED`, `FACT_ACCEPTED`, `REVIEW_REQUIRED` and store reasons.

### 10.2. Illustrative data constraints

```text
UNIQUE (provider, account, environment, external_object_id, object_type)
UNIQUE (provider, account, environment, event_id)
UNIQUE (provider, account, environment, external_capture_id) in allocation table
UNIQUE (obligation_id) in accepted allocation table for single-full-payment model
UNIQUE (internal_operation_id, ledger_action)
UNIQUE (order_id, fulfillment_action)
```

These are conceptual constraint descriptions, not complete DDL. The allocation table in the example accepts only one full capture per obligation. Overpayments or unallocatable captures must still be recorded and routed to exception handling. For partial payments, redesign constraints and total allocated amounts.

Do not rely on event IDs alone. Two different event IDs can describe the same capture; conversely, one payment object can have multiple genuinely distinct event types.

The effect deduplication key must represent the **business action**, not just delivery. If there are split shipments, the effect key must be per shipment/obligation rather than blocking all shipments for the order.

Evidence data must be retained according to inspection and reconciliation lifecycles. Bound storage size, retention duration, and access; do not copy sensitive payloads endlessly into logs. Fingerprints help verify content integrity, but do not substitute for signatures, object bindings, or business permissions.

## 11. Apply state atomically with the state machine

### 11.1. Recommended processing flow

Before the transaction:

1. Enforce input limits and verify source protocol.
2. If needed, fetch additional data from partner APIs using configured endpoints/credentials.
3. Construct an observation object with verified source; do not treat it as a business decision yet.

Inside a short transaction:

1. Check active authority policy and object binding.
2. Lock or use optimistic concurrency for the operation, obligation, and related order.
3. Write inbox/observation checking duplicates and identity conflicts.
4. Validate semantics against the stored original intent.
5. Accept, hold, or quarantine the fact per policy.
6. Re-evaluate internal invariants on consistent data.
7. Commit facts, decisions, state, audit, and corresponding outbox.

After the transaction:

- Return an acknowledgement appropriate to the protocol.
- Workers process the outbox with effect keys and their own guards.
- Reconciliation continues for cases still lacking evidence.

Do not hold a database transaction open while waiting on network calls. An internal transaction does not turn the external source and the database into a single atomic system.

### 11.2. Java pseudocode

The snippet below illustrates structure, not complete framework code. Repository and transaction functions must be implemented according to the actual data model.

```java
void applyExternalStatus(SourceVerifiedObservation observation) {
    database.inTransaction(() -> {
        AuthorityPolicy policy =
            policies.lockEffectivePolicy(observation.verifiedSource());

        policy.requireAllowedChannelAndScope(observation);

        Binding binding = bindings.requireExisting(
            observation.provider(),
            observation.account(),
            observation.environment(),
            observation.objectType(),
            observation.externalObjectId()
        );

        DomainContext context = domain.lockContext(binding);
        policy.requireAuthorityFor(observation.claimType(), binding);

        ObservationReceipt receipt =
            observations.registerOrFind(observation);

        if (receipt.sameContentAlreadyApplied()) {
            return;
        }
        if (receipt.identityConflict()) {
            reviewCases.openOnce(binding, receipt);
            return;
        }

        Claim claim = normalizer.interpret(observation, policy);

        if (!claim.matchesOriginalOperation(context.operation())) {
            observations.markUnresolved(receipt);
            reviewCases.openOnce(binding, receipt);
            return;
        }

        FactDecision factDecision =
            factPolicy.evaluate(context.facts(), claim, policy);

        if (factDecision.requiresClarification()) {
            observations.markUnresolved(receipt);
            reconciliationOutbox.enqueueOnce(binding);
            return;
        }

        acceptedFacts.applyOnce(binding, receipt, factDecision);

        DomainDecision decision =
            domainPolicy.evaluateCurrentInvariants(context, factDecision);

        stateMachine.applyAllowedTransition(context, decision);
        domainOutbox.enqueueEffectsOnce(context, decision);
        observations.markApplied(receipt, policy.version(), decision);
    });
}
```

Meaning of the boundaries:

- `SourceVerifiedObservation` only proves source verification; it must not be constructed from controller JSON via a client-sent `verified=true`.
- `requireExisting` does not create a binding on the fly to an order declared in a callback.
- `matchesOriginalOperation` checks against the original intent, including amount and currency where relevant.
- `factPolicy` handles freshness, conflicts, and authority by fact type.
- `domainPolicy` reads the facts after prospective application along with current state to decide the business step.
- `enqueueEffectsOnce` uses a business key; do not use a single event ID as the entire deduplication mechanism.

If an observation has no stable event ID, the adapter needs an identifier strategy matching the contract. Do not fabricate a new UUID on every receipt and claim deduplication is handled.

Unapplied observations must have a processing status and recovery schedule. Marking something merely "seen" and ignoring all subsequent arrivals can lose facts on crashes or when bindings were not yet saved.

### 11.3. Concurrent callbacks and lookup tasks

Suppose both paths confirm a capture simultaneously:

- Both must resolve to the same operation and obligation.
- Locks or version checks prevent overwriting based on stale data.
- Fact/ledger constraints prevent recording the same effect twice.
- Outbox and consumer constraints prevent executing the same action twice.
- If an optimistic update fails, reload and re-evaluate; do not drop guards and force-write.

Idempotency handles repetition. It does not replace authority checks: a wrong-object event occurring only once is still a successful attack if accepted.

## 12. Prevent flaws between check and execution

A fact valid upon receipt does not guarantee all internal conditions remain unchanged when a worker runs later.

Example:

```text
t0: Order revision 7 is approved.
t1: Payment operation bound to revision 7's obligation is created.
t2: User edits critical data, creating revision 8.
t3: Callback confirms capture for revision 7.
```

At `t3`, the capture may be a valid financial fact for the old operation. However, it must not be used to automatically approve revision 8 or change the new price into paid.

Policy must specify:

- When an order is locked against modification.
- Which field changes create a new revision/obligation.
- Which approvals are invalidated upon edits.
- Under what workflow old funds are held, reallocated, or refunded.
- Whether prepared but unexecuted tasks are cancelled or require rechecking.

If a fulfillment outbox item was created when conditions held, the worker must still confirm it remains permitted at claim time per system rules. An outbox item is not a pass to bypass order cancellation, fraud blocks, or approval revocation.

Define an explicit **action commit cutoff**: before which point cancellation/revocation is permitted, and after which point compensation handling applies. Claiming and action state must be coordinated atomically internally. Merely re-reading with a GET before calling an external service still leaves a window if data can change between the two steps.

A version token can stop a stale worker from writing internal state. It does not automatically stop a request already sent to a partner unless the partner supports a corresponding mechanism. Therefore, idempotency, reconciliation, and rules for external effects are still needed.

## 13. Handling conflicts, missing evidence, and trust revocation

### 13.1. Rules when two observations differ

| Situation | Recommended handling |
| --- | --- |
| Same source, same event ID, same content | Safely acknowledge receipt; do not repeat effects |
| Same event ID but different business content | Retain conflict trace; block new application and investigate |
| Older event per guaranteed version | Store history; do not overwrite newer projection |
| Two sources report on two different domains | Keep both facts; evaluate combined invariants |
| Two authoritative pieces of evidence conflict on the same effect | Hold in clarification-needed state and lookup/reconcile per contract |
| A source loses authority to confirm new facts | Do not accept new ones per revoked policy |
| No final evidence | Keep undetermined; do not self-grant conditions or fabricate financial conclusions |

Do not use arbitrary majority voting. Three caches reading from one API are not three independent sources; multiple unauthorized sources cannot outvote one properly scoped piece of evidence by sheer count.

"API always wins over webhook" is also too broad. An event may record a historical occurrence while the API shows current state or suffers lag. Determine whether they genuinely speak about the same fact type and point in time.

### 13.2. When a partner or verification key has an incident

There must be a way to pause acceptance of a fact type by source/account/environment while retaining evidence for later processing.

Example policy:

1. Stop automatically creating sensitive effects from the suspected source.
2. Record the incident timestamp and the scope of evidence requiring review.
3. Verify through an approved alternative channel, considering channel independence.
4. Re-examine affected decisions by policy version and evidence ID.
5. Restore automation once confirmation authority and configuration are verified.

Do not delete all historical facts just because a secret was rotated. Nor assume every validly signed event during a key-exposure window remains trustworthy. Assess by time window and forgery likelihood.

Verification incidents must not degrade into a "temporarily trust every SUCCESS" mode. Users may be shown a pending status or continue independent operations; steps requiring the missing evidence must stay blocked.

### 13.3. Manual adjustments must not forge external-source truth

If staff are permitted to waive a payment under policy, that is an internal decision such as `PAYMENT_REQUIREMENT_WAIVED`, not evidence that the payment gateway captured funds.

If staff confirm a result from a reconciliation document, record the document source, confirmer, scope, and reason. Do not edit an `externalStatus` field to look as though a webhook reported success.

Permissions to view cases, confirm evidence, and approve exceptions may differ. For high-risk operations, policy may require two-person review. Every decision must preserve an audit trail without erasing prior information.

## 14. API design and object-level authorization

### 14.1. Do not expose arbitrary status-write endpoints

Endpoints of this form create dangerous bypasses:

```http
POST /orders/order_demo_42/status

{
  "status": "PAID",
  "source": "payment-provider",
  "verified": true
}
```

A user who knows an order ID has no authority to confirm it was paid. Changing the method from PATCH to POST or hiding a button in the UI does not solve the issue.

Design around semantic actions:

- Users request initiating or querying operations within their permission scope.
- Partners deliver observations through configured integration channels.
- Reconciliation workers fetch evidence through adapters.
- Staff perform a specifically authorized type of adjustment.

Each path has a distinct principal and scope. Webhooks do not need to impersonate a logged-in user, yet still must be restricted to objects linked to the verified partner account.

### 14.2. Refresh endpoints must not become read or write access to any order

For `POST /orders/{id}/refresh-payment`:

1. Authenticate the user and verify authorization on that exact order.
2. Use the operation already linked in the database.
3. Do not accept arbitrary merchant accounts, endpoints, or replacement external payment IDs.
4. Enforce rate limits to prevent lookup abuse.
5. Return only display-allowed data without leaking partner payloads or credentials.
6. Apply new facts through the same policy/state machine.

Authorization checks must occur on both status-lookup endpoints and reprocess-request paths. OWASP recommends verifying authorization on every request and on the specific resource. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 15. Authority policy management and decision audit trails

### 15.1. Source configuration is part of business controls

A source registry should describe at minimum:

| Component | Example content |
| --- | --- |
| Identity and scope | Provider, account, environment, tenant/object scope served |
| Allowed channels | Webhook, lookup API, or reconciliation file |
| Allowed fact types | Capture, refund, risk outcome, shipment status |
| Data contract | Object type, schema/API version, required fields |
| Timing rules | Fact validity, old-event handling, and reconciliation policy |
| Conflict rules | When to hold, when an additional channel is needed |
| Operational control | Active/suspended policy, version, modifier, and audit |

Permission to alter the registry must not be given to everyone with permission to view orders. Changing "notification only requires lookup" to "authorized to confirm payment directly" is a significant authority change.

When replaying from a dead-letter queue, do not automatically assume an old observation should still be applied under current source authority. Define clear policy on which version interprets the message and which version authorizes new effects. Store both if they differ.

A message carrying `sourceVerified=true` does not become trustworthy merely by residing on an internal network. Consumers must verify message origin, channel write permissions, and references to stored evidence. Flags set by clients or unauthorized services must never be promoted to valid evidence.

### 15.2. Audit trail must explain "why"

A decision should be traceable to:

```text
Who/what supplied the observation?
Through which verification profile?
Which exact account, environment, and object?
Which original intent and obligation were matched?
Which observations were accepted, ignored, or held?
Which policy version was used?
Which invariants passed or failed?
Before/after states and which effects were created?
```

Logging only "payment success" is insufficient to investigate a tenant being updated by another tenant's event.

Useful metrics include:

- Count of observations with invalid signatures, wrong scope, or unresolvable bindings.
- Count of unrecognized statuses/schemas.
- Count of mismatches in amount, currency, object type, and revision.
- Count of conflicts, facts awaiting clarification, and oldest wait age.
- Count of blocked duplicate effects.
- Count of internal decisions held despite a payment source reporting success.

Do not put order IDs or event IDs into unbounded metric labels. Use access-controlled logs/traces for specific identifiers while avoiding logging secrets and sensitive payloads.

## 16. Testing external-status abuse scenarios

Tests should inspect facts, states, and final effects; do not check only whether an endpoint returns 200 or 400.

| Scenario | Input or fault injection | Condition to prove |
| --- | --- | --- |
| Client self-claims success | Return URL contains `status=SUCCESS` | No accepted payment fact created |
| Spoofed source in body | `source=trusted`, `verified=true` | Self-declared flags are not used as evidence |
| Invalid signature | Body modified after signing | Business state not updated |
| Valid signature, wrong environment | Sandbox event for production order | Not used to confirm production obligation |
| Valid signature, wrong account | Payment from another merchant | Does not update out-of-scope obligation |
| Altered order ID in metadata | Payment bound to A but payload declares B | Does not change binding or update B |
| Reuse payment for another order | Same external object attached to two independent obligations | Blocked by data constraints and policy |
| Wrong amount/currency | Success but mismatches original intent | Retain evidence for clarification; do not allow fulfillment |
| Only authorization completed | Status does not prove full capture | Not treated as full payment |
| Unsupported new status | Value outside mapping | Does not default to success |
| Unapproved order | Valid payment but approval missing | Funds may be recorded; order still not fulfilled |
| Order revision changed | Callback for old revision's operation | Old approval/price not used to execute new revision |
| Cancelled order | Late success arrival | Retain capture fact; open exception handling, do not reopen order |
| Duplicate event delivery | Repeat same event and content | No duplicate ledger entry or fulfillment |
| Conflicting event ID | Same identity but different business content | Conflict recorded and new application blocked |
| Multiple events for one capture | Two different IDs with the same financial effect | One allocation and one corresponding effect |
| Out-of-order arrival | Pending arrives after confirmed success | Projection does not regress by arrival order |
| Concurrent query and webhook | Two workers apply results simultaneously | Version/lock and unique constraint preserve invariants |
| Lagging lookup API | GET returns old snapshot after new event | Newer evidence not erased just because GET arrived later |
| Unauthorized refresh | User A refreshes B's order | Blocked before reading or modifying object |
| Source revocation | Replay facts from a suspended source | Does not bypass active authority policy |
| Crash while applying | Stop between inbox, fact, and outbox writes | Changes commit or roll back together |
| Late outbox item | Order held/cancelled before worker claims | Old task does not bypass execution guards |

A good test suite varies one dimension independently at a time. The "valid signature but wrong account" case must actually pass signature verification; if the signature was already invalid, the account-authority boundary was never tested.

Similarly, the "paid but unapproved" case must have a valid payment fact, proper binding, and matching amount. Only then does it prove payment status cannot bypass approval.

Properties to preserve across the entire event chain:

1. No source can produce facts outside its authorized type and scope.
2. No evidence can be redirected to another obligation via metadata alone.
3. No internal condition is considered satisfied merely because an external source reports success in another domain.
4. Repeated observations do not create duplicate effects.
5. Inconclusive observations still have a handling path; they do not vanish just because they were marked "received."
6. Every sensitive decision traces back to evidence and a policy version.

## 17. Timeline analysis exercise

An order requires approval before fulfillment. The system allows accepting payment beforehand, but must not fulfill if approval is not yet valid.

```text
t0: Create order revision 4, price 1,250,000 VND.
t1: Create operation P bound to revision 4's obligation.
t2: Gateway reports P succeeded via verified callback.
t3: User opens return URL containing status=SUCCESS.
t4: An old callback for P reports processing.
t5: Staff edit critical data, creating revision 5.
t6: Workflow returns approval decision for revision 4.
t7: Worker prepares fulfillment action.
```

Answer:

- At each timestamp, what observations exist and which facts may be accepted?
- Which sources hold authority for payment, price, and approval?
- Why does the return URL at `t3` grant no additional authority?
- Why does the callback at `t4` not regress the payment status?
- Does the approval at `t6` apply to revision 5?
- Which binding, revision, and guards must the worker at `t7` check?
- By what workflow are funds for revision 4 held or reallocated?
- Which effects must have deduplication keys?

In the stated model, the payment result at `t2` can be recorded for revision 4's obligation. It does not replace approval. The approval decision for revision 4 at `t6` does not automatically approve revision 5; if the change belongs to the group that invalidates approvals, the system must hold or re-run the corresponding workflow.

Reusing old funds for a new obligation, if permitted by the product, must be a controlled allocation operation with an audit trail. Do not overwrite P's binding to erase history.

## 18. Questions to finalize before implementation

- Which facts is each source allowed to confirm, for which accounts/environments and objects?
- Which channels carry notifications only, and which provide sufficient evidence to confirm facts?
- Does status mapping depend on object type and schema version?
- Which bindings prevent using payments from another tenant or an old obligation?
- How are unknown, stale, or conflicting statuses handled?
- Which pricing, permission, and approval conditions remain mandatory when payment reports success?
- Where are facts, decisions, and effects committed/deduplicated?
- Who is allowed to modify authority policies or confirm exceptions, and how is the trail stored?

A design that controls external status authority must embody these answers in policies, data bindings, and verifiable guards. External statuses may act only within their delegated scope; every subsequent business step still requires its own conditions to hold.

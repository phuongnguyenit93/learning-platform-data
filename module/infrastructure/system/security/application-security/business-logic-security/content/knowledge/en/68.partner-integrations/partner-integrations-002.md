# Partner capability scope — Limiting partner business capabilities

## 1. Problem to solve

A partner calling an API with valid credentials can still perform damaging actions if the system grants overly broad permissions. For example, a returns processor allowed to submit refund proposals might abuse the same connection to self-approve refunds, change payout accounts, or access another seller's orders.

In the Partner Integrations chapter of the business logic security module, **partner capability scope** is the range of capabilities the system actually permits a partner to exercise: which actions, on which objects, under which conditions, and within which limits. This scope must be enforced wherever business data changes, whether requests arrive via API, webhook, queue, or background job.

Lesson objectives:

- Distinguish partner authentication, token scopes, and effective business permissions.
- Design permission scopes bound to tenant, seller, object, state, and quotas.
- Protect approval rules, transactions, and idempotency in partner integrations.
- Test abuse of APIs that are syntactically valid and properly authenticated.

## 2. From identity to business authorization

### 2.1. Four distinct layers of checks

| Layer | Question to answer | Example |
|---|---|---|
| Authentication | Who is sending the request? | Credential belongs to `partner-a` in production |
| Action permission | What function may the partner call? | Permitted to create refund proposals |
| Object permission | Which resources may be operated on? | Only order lines belonging to `seller-17` in `tenant-1` |
| Business conditions | Under what circumstances is execution allowed? | Return received confirmed, sufficient remaining budget, no overlapping request |

No layer can substitute for another. A valid webhook signature does not prove the sender can transition an order to arbitrary states. A token containing `refund.request` does not prove every `orderId` in the payload belongs to the partner's scope.

### 2.2. Token scopes are only one input

Suppose an authenticated token contains these claims:

```json
{
  "partner_id": "partner-a",
  "aud": "returns-api",
  "scope": "returns.read refund.request"
}
```

This token does not express authorized sellers, eligible order lines, remaining limits, contract status, or whether a grant was just revoked. Scope names also do not create business meaning by themselves; the system must define and enforce that meaning.

Effective permissions can be conceptualized as:

```text
Effective permissions = intersection of:
  permissions allowed by the valid auth channel
  ∩ partner's currently active grants
  ∩ authorization within the specific tenant/seller
  ∩ permitted actions and object set
  ∩ capability constraints
  ∩ business rules at execution time
```

This is a conceptual model. When multiple grants exist, either select one grant covering the entire operation or apply explicitly designed combination rules. Do not arbitrarily combine action permissions from seller A's grant with object scope from seller B's grant.

Permissions not explicitly granted must be denied. Partners must not add scopes to themselves via request bodies, headers, or events they emit.

## 3. Capability and grant model

A **capability** describes a class of business action; a **grant** is a record awarding that capability to a subject within a specific scope. In this lesson, capability is an authorization design concept, not necessarily a distinct bearer token type.

A grant may require the following components:

| Component | Meaning and usage |
|---|---|
| `grantId`, `revision` | Identifier and policy version for enforcement, revocation, and audit |
| `partnerId`, `credentialBinding` | Authorized subject; credential mapped from trusted source |
| `environment`, `audience` | Permitted runtime environment and receiving service |
| `tenantId`, `sellerId` | Organization boundary and data owner unit |
| `action` | Specific action such as `refund.request` |
| `resourcePredicate` | Resource selection condition, e.g., return lines owned by authorized seller |
| `fieldPolicy` | Fields allowed to be sent, modified, and returned |
| `constraints` | Limits, currency, item types, states, or allowed time windows |
| `validFrom`, `validUntil`, `status` | Grant lifecycle: pending, active, expired, or revoked |
| `delegationPolicy` | Whether further delegation is allowed, to whom, and within what maximum scope |

Example platform-managed policy record:

```yaml
grantId: grant-returns-a-seller17
revision: 4
partnerId: partner-a
environment: production
audience: returns-api
tenantId: tenant-1
sellerId: seller-17
action: refund.request
resourcePredicate: seller_owned_return_lines
constraints:
  currency: VND
  maxPerRequestMinor: 500000
  maxPartnerReservedAndRefundedPerOrderMinor: 800000
  requireReturnReceived: true
  requireInternalApproval: true
delegationPolicy: forbidden
status: ACTIVE
```

The example uses VND's minor unit. In multi-currency systems, determine minor units per currency; never assume every currency has two decimal places. Amounts and currencies must be validated together.

`maxPartnerReservedAndRefundedPerOrderMinor` is the partner's cumulative limit per order, including reserved and already refunded amounts. This is separate from the order's overall refund limit. Checking only that each individual request is under 500,000 VND while ignoring the total across multiple requests is insufficient.

## 4. Designing scope from real workflows

### 4.1. Returns processor partner example

The sales platform allows `partner-a` to receive returned goods for `seller-17`. The partner submits a refund proposal after return receipt is confirmed. An internal team decides approval; the payment service executes the refund.

| Action | Returns partner | Internal approver | Payment service |
|---|---|---|---|
| View fields needed for returns | Within assigned scope | Per internal permissions | Only data needed for payment |
| Submit refund proposal | Yes, when conditions hold | Per internal workflow | Does not use partner capability |
| Approve proposal | No | Holds matching approval permission | Does not self-approve |
| Execute refund command | No | No direct call if workflow forbids | Executes valid decisions |
| Modify paid price | No | Not via refund flow | No |
| Choose new payout account | No | Separate workflow if business supports | Follows valid refund destination |

Do not collapse these permissions into a single scope like `orders.write` or `refund.full_access`. Separating by business meaning prevents partners from using data-manipulation rights to grant themselves decision authority.

### 4.2. Invariants that must always hold

An invariant is a condition true before and after every related transaction, regardless of request origin.

1. Partners operate only on return lines belonging to authorized tenants and sellers. If an order spans multiple sellers, permission over one seller does not cover the whole order.
2. Partners only create proposals; partners cannot approve their own proposals via any endpoint or event.
3. Requested refund quantity does not exceed the received and still eligible quantity.
4. Amounts are calculated server-side from transaction snapshots and policy, accounting for discounts, taxes, fees, and prior refunds per defined rules.
5. Total refunded plus reserved amounts do not exceed the actual refundable amount from the captured transaction.
6. Partner limits are checked across the exact period, object, and action set defined by policy.
7. One business proposal creates at most one financial effect, even under retries or duplicate messages.
8. Refund destinations cannot be altered by partner-supplied fields in the proposal command.

If the workflow has a return-receipt confirmation step, define who can confirm receipt and what evidence is accepted. Letting the partner submit `returnReceived=true` in the refund request is insufficient to uphold the third invariant.

## 5. Binding permissions to objects, fields, and tenants

### 5.1. Query within established scope

Dangerous design:

```text
order = findOrder(request.orderId)
if token.hasScope("refund.request"):
    createRefund(order, request)
```

Required design:

```text
actor = identityContextFromVerifiedCredential()
grant = loadApplicableActiveGrant(actor, "refund.request")
order = findOrderWithinTenant(request.orderId, grant.tenantId)
lines = findRequestedLinesOwnedBySeller(order, grant.sellerId)
require every requested line is present and authorized
authorize(actor, grant, order, lines, "refund.request")
```

`identityContextFromVerifiedCredential()` never reads `partnerId` directly from the payload to determine the caller. A tenant or seller parameter can act as a scope selector, but is accepted only after matching against server-side authorizations.

Validate the entire submitted line set. If a batch contains nine valid lines and one line belonging to another seller, do not accidentally process all ten. For atomic refund operations, reject the whole batch; if partial results are supported, document that clearly and protect each item independently.

### 5.2. Field-level restrictions

Endpoint checks alone are insufficient. A `refund.request` endpoint remains dangerous if its DTO accepts `approved`, `amount`, `currency`, `sellerId`, and `paymentDestination` and maps them all onto the business entity.

Partner commands should express narrow intent:

```json
{
  "returnId": "ret-91",
  "items": [
    { "orderLineId": "line-3", "quantity": 1 }
  ],
  "reasonCode": "DAMAGED_ITEM"
}
```

The server determines the order, refund amount, currency, owner, initial state, and refund destination. Explicitly define whether out-of-contract fields are rejected or safely ignored; sensitive fields like `approved` must never map onto decision states.

Read permissions also require field restrictions. A returns partner may need item codes and return receipt status, but not card details, full customer profiles, or purchase history from other sellers. Data minimization must apply to responses, exports, outbound webhooks, and logs exposed to partners.

## 6. Protecting state transitions and approval authority

Permission to call an API is not permission to choose target states. Instead of exposing `PATCH status` to partners, provide business commands with explicit preconditions and permitted actors.

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL: Valid proposal and reservation
    PENDING_APPROVAL --> APPROVED: Authorized internal actor approves
    PENDING_APPROVAL --> REJECTED: Reject and release reservation
    PENDING_APPROVAL --> CANCELLED: Valid cancellation and release reservation
    APPROVED --> PROCESSING: Payment service picks up command
    PROCESSING --> SUCCEEDED: Payment outcome confirmed
    PROCESSING --> RECONCILIATION_REQUIRED: Outcome undetermined
    RECONCILIATION_REQUIRED --> SUCCEEDED: Reconciliation confirms refunded
    RECONCILIATION_REQUIRED --> FAILED_FINAL: Confirmed definitely not refunded
```

This is an illustrative state machine for a refund proposal. Policies for handling reservations upon post-approval cancellation or final failure must be defined explicitly, never inferred from state names.

At every state transition, verify:

- Is the current actor authorized to perform this exact transition?
- Are the proposal and related objects still within permitted scope?
- Does the source state match the requested transition?
- Has the data version changed since it was read?
- Do invariants on money, quantity, and separation of duties still hold?

A webhook carrying `status=APPROVED` from a partner is merely partner-declared data. It must never become an internal approval decision. Consumers must likewise avoid using broad-privilege service accounts to execute partner-dictated commands verbatim. This pattern of abusing a privileged service to bypass the initiator's authority is known as a **confused deputy**.

If a payment is in an undetermined state, do not automatically release reservations merely because of an HTTP timeout. Money may already have been refunded externally; allowing immediate reuse of that budget could lead to over-refunding.

## 7. Permission checks and data mutations within one consistency boundary

### 7.1. Why pre-transaction checks still fail

Suppose remaining budget is 500,000 VND. Two distinct requests read the remaining budget concurrently, each requesting 400,000 VND. Both pass individual checks, yet the combined 800,000 VND violates policy.

Similarly, a grant may be revoked after a gateway check but before a worker executes. Previously checked data can be stale by the time state is persisted.

For data within the same database, choose suitable mechanisms such as row locks, conditional updates, optimistic locking, or sufficiently strong isolation. Multi-row invariants require locks or conflict mechanisms covering the right dataset; locking only the newly inserted proposal row does not protect the order's total budget.

Example conditional update for an order's shared budget ledger:

```sql
UPDATE order_refund_budget
SET reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND currency = :currency
  AND :amount_minor > 0
  AND captured_minor - refunded_minor - reserved_minor >= :amount_minor;
```

Verify that affected rows equal one. If zero, abort the transaction and determine the reason within what the caller is permitted to know. This is only one monetary condition; grants, eligible item quantities, and partner limits must still be checked.

Budget ledgers, reserved quantities, refund proposals, idempotency records, and outbox entries must update consistently. If one update fails, all others in the same transaction must roll back. Also guard against integer overflow and enforce non-negative constraints matching the data model.

### 7.2. Illustrative Java flow

Below is Java-style pseudocode illustrating responsibilities and check ordering. Repositories, locks, and transactions are conceptual interfaces to be implemented against the actual database.

```java
RefundReceipt requestRefund(
        VerifiedPartnerContext actor,
        RefundRequest command,
        String idempotencyKey) {

    validateShapeAndKey(command, idempotencyKey);
    String fingerprint = canonicalFingerprint(command);

    return transaction.required(() -> {
        Grant grant = grants.lockApplicableActiveGrant(
                actor, "refund.request");

        ReturnCase returnCase = returns.lockWithinTenant(
                command.returnId(), grant.tenantId());
        Order order = orders.lockWithinTenant(
                returnCase.orderId(), grant.tenantId());

        permission.requireActionAndResourceBinding(
                actor, grant, returnCase, order, command.items());

        IdempotencyIdentity identity = new IdempotencyIdentity(
                actor.partnerId(), grant.tenantId(),
                "refund.request", idempotencyKey);

        StoredResult previous = idempotency.find(identity);
        if (previous != null) {
            previous.requireSameFingerprint(fingerprint);
            permission.requireCanReadReceipt(actor, grant, previous);
            return previous.receipt();
        }

        // Read confirmed return receipt data from an authoritative source.
        EligibleReturnLines lines = returns.lockEligibleLines(
                returnCase, command.items());
        Money amount = refundPolicy.calculateFromPaidSnapshot(
                order, lines, command.reasonCode());

        permission.requireBusinessConstraints(grant, order, lines, amount);

        // Lock/conditionally update both partner limits and shared budget.
        budgets.reserveOrFail(grant, order, lines, amount);

        RefundProposal proposal = refunds.createPendingApproval(
                actor.partnerId(), grant.id(), grant.revision(),
                order, lines, amount);

        RefundReceipt receipt = RefundReceipt.from(proposal);
        idempotency.insertUnique(identity, fingerprint, receipt);
        outbox.appendApprovalRequested(proposal.id());
        return receipt;
    });
}
```

Conditions required for this flow to be genuinely safe:

- `VerifiedPartnerContext` is built by the trusted authentication layer and cannot be forged by clients.
- `requireActionAndResourceBinding` thoroughly verifies tenant, seller, order lines, and the relationship between the return case and order.
- Locking the grant prevents concurrent revocation only if revocation operations follow the same synchronization mechanism. When authorization relies on multiple records, protect all relevant decision records.
- Lock acquisition order is consistent across flows to reduce deadlocks; transaction retries must preserve the same idempotency identity.
- `insertUnique` relies on a database unique constraint. On concurrent conflict, roll back the entire attempt and re-read the result per defined retry protocol; never swallow errors and commit the reservation.
- Outbound message dispatch runs from the outbox after commit. Proposal creation does not mean funds have been refunded.

Do not make network calls to partners or payment gateways while holding long-lived business locks. When a single shared transaction is impossible, use authoritative reservations, compensation, and explicit reconciliation; do not substitute multiple independent "check-then-write" steps.

## 8. Idempotency must also be scoped by authorization

Idempotency allows a business intent to be retried without creating extra side effects. It does not prove the sender is authorized to execute that intent.

### 8.1. Request identity

An identity may be:

```text
(partnerId, tenantId, operation, idempotencyKey)
```

In this model, `operation` also incorporates necessary namespace or contract versioning. Never share a bare `idempotencyKey` across all partners. Never tie the namespace to a short-lived access token such that token rotation breaks recognition of the same operation.

Fingerprints must cover the full business-change semantics: target object, line items, quantities, reason code, and outcome-affecting parameters. Use a deterministic canonical representation; do not hash only part of the body or omit `orderId` from the URL. If element ordering carries business meaning, do not sort in a way that erases that meaning.

| Scenario | Expected behavior |
|---|---|
| Same identity, same fingerprint, completed | Return stored receipt if caller still has read permission |
| Same identity, different fingerprint | Report conflict; do not modify or create business state |
| Same identity, in progress | Return processing status or published retry behavior |
| Different partner using same key string | Independent namespaces; do not leak each other's results |
| Permissions revoked | Apply current authorization policy; do not blindly return cached data just because the key exists |

The Java flow requires active permissions on the action and object before returning a prior result. A system may define a separate receipt-read permission after revoking creation rights; if so, verify that read permission explicitly rather than assuming prior permissions persist.

### 8.2. Retries differ from new proposals

For an already completed request, do not recheck creation-only preconditions such as remaining budget or "no prior proposal," because the first execution itself consumed the budget and changed state. Verify current read/access permissions, validate the fingerprint, and return the stored result.

For a new request using a different key, run all state, quantity, and limit checks. Partners must not inflate refund totals by rotating keys continuously.

Key-based idempotency also does not prevent two different keys from targeting the same business intent. Add appropriate invariants or constraints, such as one active proposal per return and item unit set, or ledgers tracking reserved/refunded quantities.

Set idempotency record retention according to retry windows and reconciliation needs. Once keys expire, order, quantity, and payment invariants must still block duplicate processing. Workers dispatching payment commands also need business locks or proposal-stable keys when calling payment systems that support idempotency.

## 9. Carrying permission scope across webhooks and async processing

### 9.1. Inbound webhooks

When receiving events, bind credentials or signing keys to the partner, environment, and accepted event types. Protocol-level signature, freshness, and replay checks protect only part of message authenticity; permitted resources and business transitions must still be verified.

For example, a partner may send `return.parcel_received` for an assigned shipment. They must never emit `refund.approved` or `payment.refunded` to replace internal decisions or payment service evidence.

If a partner is authorized to confirm a specific event type, define the business trust level of that event. A parcel-received notification may trigger further inspection, rather than automatically proving every item is eligible for refund.

### 9.2. Queues do not erase origin identity

After intake, the system may write an internal envelope containing:

```json
{
  "originPartnerId": "partner-a",
  "tenantId": "tenant-1",
  "grantId": "grant-returns-a-seller17",
  "grantRevisionAtAcceptance": 4,
  "operation": "refund.request",
  "commandId": "cmd-287",
  "resourceId": "ret-91"
}
```

The envelope must be created by the system from authentication and authorization results, never copied verbatim from partner-declared metadata. Brokers and producers also require proper access controls.

Before a worker mutates business state, enforce runtime permission validity policy. For commands not yet committed as durable business decisions, recheck the current grant and resource. `grantRevisionAtAcceptance` supports traceability; by itself it does not prove the grant remains active.

For committed proposals that are validly approved and converted into internal payment obligations, partner revocation may block only new operations while allowing already accepted workflows to proceed. This must be an explicit policy decision with clear states and evidence, avoiding two extremes: letting every old job continue unconditionally, or halting mid-flight and stranding reserved funds.

### 9.3. Outbound webhooks also have scope

Subscribing to webhooks does not imply receiving every event. Both at event generation and delivery time, enforce policies on partner, tenant, event type, resource, and fields—especially if events were queued before revocation.

Callback URLs and changes to them must be managed via authorized workflows. Never let a partner use a parameter in a business command to redirect order data to an arbitrary destination.

## 10. Grant lifecycle and revocation mechanisms

Capability scopes must be managed throughout the integration lifecycle:

1. **Provisioning:** driven by specific business need, approved by an owner; separate grants for test and production environments.
2. **Modification:** expanding tenants, objects, fields, or limits must be treated as a permission change. Partners never self-escalate via their own configuration.
3. **Suspension and revocation:** block new commands, define handling for queued jobs and in-flight workflows.
4. **Expiration:** enforced against authoritative server time, not partner-supplied timestamps.
5. **Review:** remove unused capabilities and audit effective permissions against active contracts.

Do not share one credential across multiple partners when permissions, quotas, and audits must be separated. When one partner serves multiple sellers, each authorization relationship must be modeled and checked independently; permissions on `seller-17` do not extend to `seller-18`.

If permissions are cached, define maximum revocation lag, invalidation mechanisms, or revision checks. For financial operations requiring immediate revocation by policy, an unexpired cache entry is not sufficient to skip authoritative checks. When grants reside in a separate service, design decision points and consistency levels; do not claim immediate revocation while flows still accept stale data.

Locks and transactions must also define ordering between committing operations and revocation operations. Commands decided prior to revocation effective time may be allowed to complete, provided that decision point is clearly defined and evidence is preserved for reconciliation.

## 11. Common abuse patterns

| Abuse pattern | Condition enabling exploitation | Required control |
|---|---|---|
| Swapping `orderLineId` for another seller's line | Checking scope only at endpoint level | Verify tenant, seller, and full object relationships |
| Sending `approved=true` in payload | Direct DTO-to-entity mapping | Narrow commands, explicit field allowlists, domain state machine |
| Splitting refunds into small requests | Per-request cap only | Cumulative limits and atomic reservation ledgers |
| Concurrent duplicate requests | Checking balance before transaction | Locks or conditional updates covering invariants |
| Retrying with a different key | Relying solely on idempotency cache | Quantity, amount, and business-identity invariants |
| Reusing another partner's key | Unscoped idempotency keys | Scope keys to principal and tenant |
| Spoofing permission or approval events | Consumers trusting all webhook fields | Allowed event mapping and authority checks |
| Enqueuing jobs before revocation then waiting | Workers trusting enqueue-time permissions | Runtime permission validity policy |
| Calling legacy API version to bypass new limits | Rules implemented only in new controller | Shared domain controls, contract-governed grants |
| Calling exports or webhooks to over-fetch data | Protecting only write permissions | Read scopes, field policies, and outbound channel controls |

Request-rate limiting helps curb load and abuse, but does not replace business limits. A single request can still create an unauthorized large refund.

## 12. Testing from a logic-attack perspective

Build test data with at least two partners, two tenants, two sellers within the same tenant, and a multi-seller order. Include active, expired, revoked, and test-environment-only grants.

| Test case | Required observable outcome |
|---|---|
| Valid proposal within scope | Creates one pending-approval proposal, reserves accurately, no direct refund command yet |
| Valid scope but no grant for seller | Rejected; no new proposal, reservation, or business outbox event |
| Swapping tenant or resource ID | No out-of-scope data access; no sensitive details leaked |
| Batch with one out-of-scope line | Follows published atomicity policy; no unauthorized effects |
| Injecting price, approval, or payout destination fields | Server-controlled values remain unchanged |
| Two requests with different keys exceeding remaining funds | Only invariant-preserving requests commit |
| Two concurrent requests with same key and payload | One proposal, one reservation, consistent retry results |
| Same key with altered lines or quantities | Conflict; no additional changes |
| Retry after first attempt changed state | Returns receipt per current permissions; no second reservation |
| Multiple keys for the same already-refunded item units | Cannot exceed eligible quantity or amount |
| Revoke grant before worker creates proposal | Rejected or halted per policy; does not rely on stale revision |
| Proposal approved prior to revocation | Continues or cancels per accepted-obligation policy with explicit reservation handling |
| Validly signed webhook with wrong event type | No state transition outside capability |
| Payment service times out then responds late | No duplicate refund dispatched and no premature fund release |
| Failure while writing idempotency or outbox | No partial commit of proposal and reservation ledger |

Concurrency tests must create genuine contention on the same budget or item units. Mocking a permission check to return `true/false` does not prove transactions uphold invariants.

After every test, inspect persisted data: total refunded and reserved, consumed quantities, proposal status, idempotency records, and outbox messages. A rejected HTTP status can still accompany a wrongly committed data mutation.

## 13. Auditing to explain authorization decisions

An audit record should contain enough detail to answer who exercised what permission, on which resource, under what policy, and with what outcome:

- Partner identity, safe credential identifier, tenant, and involved seller.
- Action, resource, grant ID, revision, and authorization basis used.
- Before/after states, amount, currency, and relevant limits.
- Allow/deny decision with stable reason codes such as `RESOURCE_OUT_OF_SCOPE`, `GRANT_REVOKED`, `PARTNER_LIMIT_EXCEEDED`.
- Correlation ID, command ID, and safe idempotency reference linking API, queue, and payment steps.
- Approving principal separate from proposing principal where separation of duties applies.

Do not log access tokens, signing keys, or sensitive payment data. Internal explanation details also should not necessarily be returned verbatim to partners, as they may disclose the existence or attributes of out-of-scope resources.

Auditing supports investigation and reconciliation; it does not replace blocking unauthorized actions before commit.

## 14. Implementation checklist

- [ ] Each capability expresses a clear business intent with concrete objects and constraints.
- [ ] Partner identity and authorization relationships come from trusted sources; client-sent tenants are not trusted by default.
- [ ] Permissions are enforced down to order lines and fields, covering all inbound and outbound channels.
- [ ] Partners cannot choose approval states, refund values, or out-of-contract payout destinations.
- [ ] State machines control permitted actors, source states, and invariants for every transition.
- [ ] Quotas, quantities, and reservations update consistently under concurrent contention.
- [ ] Idempotency has scoped namespaces, complete fingerprints, and durable unique constraints.
- [ ] Different keys still cannot bypass business limits on the same object.
- [ ] Workers preserve origin identity and enforce runtime permission validity policies.
- [ ] Revocation, caching, pending jobs, and accepted obligations have explicitly defined behaviors.
- [ ] Tests verify persisted database state, outbox, and payment system effects beyond HTTP status codes.

Partner capability scope is thoroughly protected when every partner action is bound to current permissions, specific objects, and business rules at the decision point. Tokens, gateways, and signatures establish verified inputs; domain logic, transactions, and deduplication ensure valid intents never escalate into unauthorized operations or unintended financial effects.

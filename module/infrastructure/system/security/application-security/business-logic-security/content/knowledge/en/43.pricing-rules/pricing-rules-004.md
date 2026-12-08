# Price change authorization

## 1. Changing prices is a business action with financial impact

In the **Pricing Rules** chapter, price change authorization ensures that only an authorized subject acting on the right object can propose, approve, and put a price into use. Successfully logging in or having access to an admin portal is not enough to modify every selling price.

A change can reduce revenue, increase customer payment obligations, break quote commitments, or enable insiders to purchase goods at self-set prices. Therefore, defenses must combine object-level authorization, price invariants, state machines, data versioning, transactions, and idempotency.

This lesson uses a model with price lists, proposals, and an approval workflow. A product may allow certain minor changes to be auto-approved under policy. That remains a server-controlled decision, never permission to bypass checks.

## 2. Distinguishing actions often lumped into price-editing permission

| Action | Object modified | Blast radius |
| --- | --- | --- |
| Edit catalog price | Price of an SKU in a specific price list, channel, currency, and time window | Eligible future price calculations |
| Create contract price | Price dedicated to a designated customer or group | Only subjects and conditions under that contract |
| Override price on one order | One line or one obligation of an order | One specific transaction, with separate justification and limits |
| Change promotions | Discount rules, eligibility scope, stacking behavior | Effective price across many orders or products |
| Edit issued quote | Commitment snapshot awaiting acceptance/execution | May require re-issuance and re-confirmation |
| Post-payment correction | Transaction that already created financial effects | Requires adjustment/refund workflow, not a simple price-history edit |

Permission to edit catalog prices does not automatically include permission to issue refunds or modify finalized orders. Permission to create promotions also does not automatically include permission to edit floor prices or cost data used to check profit margins.

One person may hold multiple permissions, but each permission must be granted explicitly by action, object, and condition. A global `canEditPrice = true` flag rarely captures the boundaries that must be protected.

## 3. Abuse scenarios and invariants to maintain

### 3.1. Bypassing approval by altering content

Suppose a product's current price is 1,000,000 VND. An employee creates a proposal to lower it to 950,000 VND and gets approval. Afterward, that person changes the payload to 95,000 VND and calls the publish API.

If the system only checks `approved = true`, the executed price is no longer the approved price. An approver's signature on a different request or an old revision does not solve this flaw either.

Invariants to preserve:

```text
Published content = content of the validly approved revision.
Published object and scope = scope the approver is permitted to approve.
No post-approval content changes may retain the old approval validity.
```

### 3.2. Exceeding limits via multiple small changes

Suppose policy limits total campaign reduction to 5% off the locked base price. If the implementation only checks that each individual drop is at most 5% below the immediately preceding price:

```text
Change 1: 1,000,000 -> 950,000  : 5% reduction
Change 2:   950,000 -> 902,500  : another 5% reduction
Relative to 1,000,000 base: reduced by 9.75%
```

Both operations pass the local check while violating the campaign limit. Policy must specify the base price, cumulative scope, and applicable window; changes within the same scope must be coordinated so they do not exceed the allowed total.

Per-change limits can also be an intentional product rule. In that case, document it explicitly as a per-change limit rather than claiming it enforces a cumulative cap that the implementation does not check.

### 3.3. Additional invariants

- The caller is authorized for the right tenant, SKU, price list, channel, and customer group.
- Currency, unit, price type, and applicability conditions are verified from authoritative data.
- Effective price stays within defined bounds, including the effect of discounts and stacking.
- New prices are non-negative, do not overflow numeric ranges, and do not become free outside permitted flows.
- Two concurrent publishers must not silently overwrite each other's decisions.
- Each publish action takes effect only as many times as policy allows.
- Order history, quotes, and finalized transactions are not rewritten by current price changes.

## 4. Action-, object-, and context-based authorization model

### 4.1. Roles are the starting point of the decision

A role such as `PRICING_EDITOR` may allow creating proposals. The concrete decision also needs to evaluate:

```text
subject: identity, account status, roles, and granted scope
resource: tenant, price list, SKU, category, channel, currency, customer group
action: create, edit draft, submit, approve, schedule, publish, cancel
context: time, change magnitude, state, policy, and relationship to creator
```

Authorization must be checked against the server-looked-up object. Never use client-declared `tenantId`, `role`, or `approvedBy` as proof of authority.

OWASP recommends default deny when no allow rule exists, least privilege, and checking authorization on every request—including requests accessing specific objects. These principles form the foundation of this lesson's model. See [OWASP: Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 4.2. Illustrative permission matrix

| Action | Example subject and conditions |
| --- | --- |
| Create/edit draft | Editor granted the right SKU/price-list scope |
| Submit for review | Subject authorized to submit, complete data passing pre-approval checks |
| Approve | Approver with authority level matching value, scope, and risk |
| Publish immediately | Authorized service or operator, revision already approved |
| Schedule | Scheduling permission, valid effective period, approved content |
| Cancel unactivated change | Cancellation permission and state still permits |
| Change floor price or approval rules | Separate policy administration permission, not inherited from price-editing |
| Change price on a single order | Order-specific exception permission and variance limit, does not edit catalog |

If policy requires separation of creator and approver, the system must check that using trusted identity. A second login session by the same person does not create an independent approver.

Re-authentication or step-up authentication can raise session confidence, but does not grant permissions on products or limits the subject was never assigned.

### 4.3. Enforce checks across every write path

Admin portals, REST APIs, GraphQL mutations, imports, batch jobs, ERP sync tasks, consumers, and support tools must pass through the same business gate or a dedicated gate with equivalent policy.

Hiding buttons and blocking URLs in the UI does not protect the API directly. Checking permissions only in controllers is also insufficient if background jobs call repositories directly to update prices while bypassing the validation gate.

Service accounts need explicit scopes and must record the origin of the request. A request arriving from an internal network does not prove it was approved by an authorized person.

## 5. Define pricing policy before defining approvers

### 5.1. Condition set of a change

| Category | Conditions to define |
| --- | --- |
| Scope | SKU, price list, tenant, market/channel, customer group, and currency |
| Price domain | Min/max, unit, scale, free-item rules, and pricing type |
| Change magnitude | Absolute increase/decrease, percentage, base price, and cumulative limits |
| Effective price | Interaction with discounts, coupons, quantity tiers, taxes/fees per model |
| Timing | Start/end, lead time, handling overlapping intervals |
| Approval | Count, approval tier, independence, expiration, and evidence requirements |
| Dependent data | Floor price, cost, exchange rate, or policy versions that affect evaluation |
| Execution | Atomic batch vs. per-item publication, conflict rules, and replay |

Do not assume only price reductions need control. Out-of-scope price increases or changing tax/fee inclusivity can also create unauthorized obligations.

### 5.2. Check effective price rather than list price alone

For example, list price is 1,000,000, campaign discount is 45%, plus a 10% coupon if stackable:

```text
1,000,000 × 0.55 × 0.90 = 495,000
```

If the floor price for this scope is 600,000, checking list price alone still misses a final price below the floor. Policy must define applicable combinations and the quantity used for comparison.

When promotion combinations are decided at checkout, the system needs both rule-publication controls and final-price checks when creating payment obligations. Approving a catalog price once does not prove every subsequent combination is valid.

### 5.3. Protect policy inputs

If a price editor can simultaneously lower the floor price, alter costs, or raise auto-approval thresholds, they can make a dangerous change appear "valid" to checks.

Separate management permissions for these facts by risk level, version them, and control dependencies. Never pull base prices or allowed thresholds from a hidden field in a client form.

When computing percentage changes, explicitly handle zero base prices, units, and overflow. Never use `double` or integer division that accidentally truncates remainders when deciding threshold boundaries. Quantized money values and comparison rules must be consistent.

## 6. Approvals must bind to an immutable snapshot

### 6.1. Three version types to distinguish

The following identifiers can be used:

```text
binding_version: version of the binding selecting the currently active price
proposal_revision: content version of the proposal
price_revision_id: snapshot of the price and conditions to be put into use
```

The proposal also stores `base_binding_version` and `base_price_revision_id`, representing the price state the creator/approver used as the basis for evaluating the change. If that basis changes before publication, re-evaluate per policy instead of assuming the old delta still holds.

### 6.2. Content must fall within the approved scope

A minimal snapshot typically contains:

```text
proposal_id, proposal_revision, price_revision_id
binding_id, tenant_id, SKU, price list, channel, customer group
currency, amount_minor, price_type, unit_of_measure
quantity_tiers and applicability conditions if any
tax/fee inclusivity and promotion interaction
base_binding_version, base_price_revision_id
effective_from, effective_until
reason_code, evidence_reference, pricing_policy_version
```

The approval references the exact snapshot or hash of a canonical representation, along with approver, scope, timestamp, and expiration. Fields that do not change numbers directly, such as customer group or effective window, still alter business impact and must be part of the approved content.

A hash detects differing content; it does not by itself prove the approver had authority. Snapshots, checksums, and approval records must be protected from arbitrary concurrent modification.

OWASP recommends protecting confirmed data, enforcing step ordering, and having an authorization gate prior to execution. Binding approvals to a specific revision applies those principles to price changes. See [OWASP: Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 6.3. Post-approval edits and permission revocation

Meaningful content changes create a new revision and re-run approval per policy. Never copy the approved flag onto a new price or widen the scope of an old version.

Before publishing, verify account status, execution rights, approval validity, and active restrictions under the system's revocation policy. For scheduled commands, this occurs at activation time, not only when scheduling.

If permissions live in another service, define revocation latency and how permission/policy versions are detected. A remote check before writing does not by itself create an atomic boundary with the database commit. Strict revocation requirements need appropriate coordination or fencing/epoch mechanisms at the write point; never claim "current permission" checks are stronger than the architecture's actual guarantees.

## 7. State machine prevents skipping approval steps

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: Submit revision
    IN_REVIEW --> APPROVED: Meets approval criteria
    IN_REVIEW --> REJECTED: Reject
    IN_REVIEW --> DRAFT: Create revised revision
    APPROVED --> PUBLISHED: Final checks and publish immediately
    APPROVED --> SCHEDULED: Schedule activation
    APPROVED --> EXPIRED: Expires
    SCHEDULED --> PUBLISHED: Due and re-checked
    SCHEDULED --> CANCELLED: Cancel before activation
    SCHEDULED --> STALE: Base price or conditions no longer match
    APPROVED --> STALE: Base changed
    PUBLISHED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    STALE --> [*]
```

This is an illustrative state machine. If minor changes are auto-approved by policy, the system still creates a justified approval decision and transitions states along allowed paths.

Never let clients set `status = PUBLISHED`. The publish gate must verify state transition, revision, and permissions, even when invoked from a trusted worker.

Once a proposal is `PUBLISHED`, that history does not transition back to `DRAFT` to run again. Reverting a price is a new change with its own basis, revision, and permissions; never erase evidence of the prior publication.

## 8. APIs must restrict editable fields

### 8.1. Avoid binding requests directly to price entities

If an API automatically copies all fields onto an entity, callers may submit `approvedBy`, `status`, `tenantId`, `floorPrice`, or `policyVersion` even though the UI has no corresponding inputs. An endpoint meant only to edit draft prices can inadvertently become a state- and policy-changing endpoint.

Use action-specific DTOs and allow-lists of writable fields. OWASP recommends DTOs or allow-lists to mitigate mass assignment, while emphasizing they do not replace object- and action-level authorization checks. See [OWASP: Mass Assignment](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).

Java example for proposing a price change on an existing binding:

```java
record ProposePriceChangeCommand(
        long expectedBindingVersion,
        long proposedAmountMinor,
        Instant effectiveFrom,
        Instant effectiveUntil,
        String reasonCode,
        String evidenceReference) {}
```

Tenant, SKU, currency, unit, creator, and policy are derived or verified from the binding and server context. Creating a new binding or changing currency/unit nature is a separate operation with corresponding permissions.

The DTO above only defines input fields. The business layer must still validate numeric bounds, format, timing, justification, permissions, and invariants. Unsupported fields can be explicitly rejected per contract; never let them silently affect entities via another mapping layer.

### 8.2. Separate proposal, approval, and publication

Proposal example:

```http
POST /price-bindings/pb-42/changes
Idempotency-Key: price-proposal-23c9
Content-Type: application/json
```

```json
{
  "expectedBindingVersion": 12,
  "proposedAmountMinor": 950000,
  "effectiveFrom": "2026-12-01T00:00:00Z",
  "effectiveUntil": "2026-12-08T00:00:00Z",
  "reasonCode": "APPROVED_CAMPAIGN",
  "evidenceReference": "campaign-81"
}
```

Timestamps illustrate format and effective windows only, not an actual rollout schedule. Minor-unit values must be interpreted per the binding's configuration, never multiplied by 100 out of habit.

Approval and publication commands can simply reference the revision:

```http
POST /price-changes/pc-79/approvals
Content-Type: application/json

{"expectedProposalRevision": 3}
```

```http
POST /price-changes/pc-79/publish
Idempotency-Key: price-publication-a491
Content-Type: application/json

{"expectedProposalRevision": 3}
```

The server looks up the approved snapshot itself; the publish endpoint does not accept another `newPrice` to overwrite it. Approvers must be shown the exact snapshot and delta relative to the base. Accepting `expectedProposalRevision` alone does not prove the UI presented the right content.

If the effective time has not yet arrived, the command must follow the scheduling policy rather than silently activating immediately. If the revision mismatches, return a conflict per contract instead of automatically picking the latest revision.

## 9. Atomic publication and conflict control

### 9.1. Checking then writing without protection can still fail

Suppose A and B both create proposals against base price version 12. A gets approval for 950,000 and B gets approval for 980,000. If both merely read version 12 and write afterward, the last writer can overwrite the other decision without any re-evaluation.

Similarly, an approval can be revoked or a revision edited between checking and writing if those states are unprotected. Identify which data must be locked or version-checked at the execution gate.

### 9.2. An illustrative transaction flow

The pseudocode below is for immediately publishing an existing priced binding. Functions describe responsibilities, not complete Java code:

```text
authenticate actor
validate command shape and access to the price-change object

BEGIN
  claim idempotency scope using a unique constraint
  compare normalized command fingerprint
  if publication result already exists:
      verify access to that result and return it after transaction ends

  coordinate relevant local policy/authorization epoch if required
  lock price binding
  lock proposal and the approval state used by this decision

  verify tenant and complete resource scope
  verify proposal revision, state and immutable snapshot
  verify base binding version and base price revision
  verify executor permission and effective approval policy
  verify approvers, approved payload, independence and expiry
  recheck current business restrictions and activation time
  verify amount, effective-price constraints and cumulative limits

  switch active revision using a guarded update
  record one publication with old/new versions
  mark this proposal revision PUBLISHED
  save command result and mandatory audit facts
  write PriceChanged into transactional outbox
COMMIT
return committed publication result
```

Locking order must be consistent across publication, cancellation, approval, and related tasks. If multiple bindings or cumulative counters are involved, lock in a stable order covering the exact invariant. Avoid holding long transactions merely to make unnecessary network calls.

Checking a cumulative cap by reading the sum and writing separately still has a race condition. A coordination row, conditional update, or isolation level matching that scope is required. Simply adding `@Transactional` does not choose a protection mechanism for competing decisions.

### 9.3. Conditional update by version

Suppose `price_binding` holds `active_revision_id` and `version`. After checks inside the transaction, the active price can be switched via:

```sql
UPDATE price_binding
SET active_revision_id = :approved_price_revision_id,
    version = version + 1
WHERE id = :server_binding_id
  AND tenant_id = :authenticated_tenant_id
  AND version = :expected_base_binding_version
  AND active_revision_id = :expected_base_price_revision_id
RETURNING active_revision_id, version;
```

Names `:...` are bind parameters. The approved revision ID must be verified by the server to belong to the right binding and tenant. This statement protects switching the price pointer; it does not replace permission or approval-content checks.

Under PostgreSQL `READ COMMITTED`, a contending `UPDATE` on the same row waits and re-evaluates the predicate against the updated row version. The version predicate ensures a write based on a stale basis does not silently succeed after an earlier write. See [PostgreSQL 18: Read Committed](https://www.postgresql.org/docs/18/transaction-iso.html#XACT-READ-COMMITTED).

Outcomes must be handled explicitly:

- One row: binding updated in the current transaction; report success only after related records and commit complete.
- Zero rows: no object matches all conditions; inspect and classify using authorized data, never silently overwrite with the new version.
- Technical failure or lost connection around commit: roll back if still determinable, or look up the outcome using the same command identity when outcome is unknown.

If the base price changed, mark the proposal as needing re-evaluation per policy. Never retry by silently replacing `expectedVersion` with the latest version while keeping an approval conclusion based on the old price.

Data constraints are needed so revisions cannot cross-reference tenants/bindings and a single publish action cannot produce duplicate records. Database constraints are a supplementary layer; a valid foreign key does not prove the caller had permission to publish.

## 10. Scheduling, bulk changes, and caches

### 10.1. Scheduled is not published

A change approved today for next week may encounter a new base price, a canceled campaign, revoked permissions, or changed policies before activation. Workers must re-check the exact defined conditions.

Do not point the active price pointer to a future revision and leave every consumer to guess when it takes effect. Either store schedules and activate via transaction, or use a model of approved effective windows with an explicit price-selection algorithm.

If using `[effective_from, effective_until)` intervals, define non-overlapping rules or precedence rules for the same price scope. Use authoritative time and the system's decision-time convention; client time must never decide whether a price is active.

Overlapping multiple intervals requires corresponding protections and is not solved merely by a version on a single current-price row. When a worker activates late, handle it per policy rather than silently backdating to pretend the price took effect earlier.

### 10.2. Batch approval must cover the exact change set

An import file may contain thousands of rows. Checking that the caller has import permission does not prove they have permission over every row or every price level.

Create a versioned manifest containing the set of bindings, old/new prices, base versions, timing conditions, and item count. Approval attaches to that exact manifest. Never allow editing the file after approval and reusing the old batch ID as proof.

Each item still requires scope, price-condition, and conflict checks. Policy must define whether the whole batch succeeds atomically or individual items may succeed independently. If partial results are supported, report per-item status and never claim the entire batch published while rows were rejected.

On retry, continue processing only incomplete actions by stable identity. Never re-apply all already-succeeded rows or switch a failed row into an approval-bypass mode to finish the batch.

### 10.3. Caches are not proof of authorization or approval

Price cache keys must include sufficient scope such as tenant, price list, SKU, channel, customer group, currency, and appropriate version. Missing a dimension can cause one group's price to appear for another group.

Emit change events via outbox for post-commit forwarding. Consumers must handle duplicates and out-of-order events using versions/deliberate rules; stale price events must never overwrite newer prices.

Display caches do not determine authoritative prices when finalizing obligations. The finalization layer must verify prices or quotes per contract. If the product honors unexpired old quotes, use that exact snapshot; do not force every request onto the latest price in violation of commitments.

## 11. Protecting prices at checkout and on finalized orders

Customers may submit `skuId`, quantity, coupon, or quote ID. The server must calculate or verify prices from trusted sources and eligibility rules. A client-sent `unitPrice` or `priceVersion` field must never allow selecting the lowest historical price.

If committed quotes are supported, bind snapshots to subject, quantity/scope, currency, timing, and reuse limits. Choosing between current catalog price and quote snapshot is an explicit business rule, not an arbitrary fallback when version checks fail.

For single-order price overrides, record exception type, justification, amount, beneficiary, approver, and impact on total obligations. Never use this permission to update catalog-wide prices or let other orders inherit the exception.

Paid orders retain their historical amounts and snapshots. Catalog price changes must not alter collected amounts, invoice history, or refund entitlements. Post-finalization corrections require a linked adjustment workflow with corresponding permissions.

## 12. Idempotency, rollbacks, and emergency paths

### 12.1. Distinguishing command retries from new price changes

One can store:

```text
scope = (tenant_id, actor_id, operation, idempotency_key)
command_fingerprint
proposal_id, proposal_revision
publication_id, previous_binding_version, resulting_binding_version
result_state, response_payload
```

The key scope needs a unique constraint. Same key and same command retrieve the existing result; same key with a different proposal or revision must be rejected as a conflict.

A business constraint on publishing a proposal/revision blocks callers who switch keys. Never let an already-published proposal be published again simply because the second call uses a different key.

Replaying an old publication must not revert the current price back to that value. The old result may state that publication succeeded at version 13, whereas the current version is already 14. The historical state "was published" and the current state "currently active" must be distinguished.

### 12.2. Reverting via a new decision

To return to a previously used price, create a new change against the current basis and check permissions/policy. The price content may match an old revision, but the decision to put it back into use occurs in a new context.

Never decrement `binding_version`, delete events, or edit old prices to pretend a change never happened. Monotonically advancing versions detects cases where the pointer returns to an old price with intermediate publications in between.

### 12.3. Scoped emergency handling

If the product needs authority to halt a dangerous price or perform an emergency replacement, define its actions, scope, duration, justification, and separate auditing. Post-incident review may be required by policy.

Emergency permissions should not simultaneously allow editing/deleting history, self-assigning approvers, and bypassing all limits across all tenants. An unscoped `force = true` parameter creates a bypass around the authorization gate.

## 13. Audit trails must explain active prices

A publication record should be traceable to:

- Proposer, approver, executing person or service, and permission scope.
- Binding, tenant, SKU, price list, channel, customer group, and currency.
- Before/after prices and conditions, revision, base version, and resulting version.
- Approved snapshot, policy, effective window, reason, and evidence.
- Idempotency scope, publication ID, emitted events, and per-item results if batched.

Restrict editing/deleting finalized facts, segregate sensitive data such as cost/commercial evidence by access rights, and monitor exports too. Never log tokens or authentication secrets.

Monitor indicators such as consecutive changes near thresholds, unusual cumulative discount ratios, creators always pairing with the same approvers, many proposals turning `STALE`, attempts to inject status fields, or out-of-scope publications. Signals must be viewed in business context, not automatically treated as abuse solely due to high change volume.

Mandatory audit facts and event-emission intent must be durably written together with the publication decision. A plain text log that can be dropped or disabled cannot replace authoritative publication history.

## 14. Testing logic attack scenarios

### 14.1. Permissions and input fields

| Scenario | Result to verify |
| --- | --- |
| Regular user calls price-edit API directly | Creates no unauthorized changes |
| Tenant A editor targets tenant B binding | Rejected, neither alters data nor leaks unauthorized snapshots |
| Authorized for one category, edits out-of-category SKU | Object-level permission checked and rejected |
| Injects `approvedBy`, `status`, `floorPrice`, or policy | Protected fields are not modified |
| Creator self-approves when policy requires independence | Approval is insufficient |
| Approver exceeds value tier or wrong channel/customer group | Approval has no validity for that proposal |
| Calls publish from `DRAFT` or `IN_REVIEW` | Creates no publication and does not alter binding |
| Changes price, customer group, or timing after approval | Old revision does not authorize executing new content |

Test admin APIs, imports, batches, and consumers alike. One write path missing checks can break every invariant even when the main UI is secure.

### 14.2. Price conditions and cumulative scope

- Changes exactly at threshold boundaries and exceeding by one smallest unit.
- Two consecutive small reductions that exceed the total campaign cap.
- Price and promotion combinations pushing effective price below the floor.
- Increases exceeding limits, not only decreases.
- Negative prices, zero outside free flows, wrong units, or numeric overflows.
- Zero base price during percentage calculations.
- Editing cost/floor data to alter approval eligibility.
- Changing currency or tax/fee inclusivity while keeping the numeric value unchanged.

Each scenario must verify post-processing data, not just error strings or button colors.

### 14.3. Concurrency, schedules, and retries

Take two approved proposals on the same base version 12 and publish them via two independent transactions/connections. Expect only one decision to advance the binding from version 12 per this lesson's model; the other must not auto-rebase to overwrite.

Additional scenarios:

- One flow cancels or revokes approval while another publishes: result obeys the ordering guaranteed by the system.
- Same key sent concurrently: no double publication.
- Different key for an already-completed action: no re-publication.
- Lost response after commit: lookup/replay finds result without changing the price again.
- Failure writing audit, state, or outbox: leaves no partially committed internal decision.
- Worker triggers repeatedly, late, or after base changed: handled per policy and state.
- Batch modified after approval or retried after partial success: neither widens approval scope nor duplicates succeeded rows.
- Stale cache event arrives after newer event: does not roll back the price.

Contention tests require barriers or synchronization points against the target database; merely adding `sleep` to a mocked repository does not prove transaction safety.

### 14.4. Post-commit invariants

```text
Every publication has a valid approval/policy for the exact snapshot.
Active price belongs to the right binding, tenant, and scope.
Published versions neither decrement nor lose updates.
No single publish action is applied twice.
Every effective change traces to before/after facts and decision principal.
Finalized orders are not rewritten by catalog price changes.
Final price used at checkout satisfies authorized price/quote contracts.
```

## 15. Criteria for operational price authorization

A complete design must clearly state who may perform which action on which scope; which snapshot was approved; which conditions are re-checked at publication; and how to handle changed bases, permissions, or policies.

Those mechanisms must live in the business gate, state machine, versioned data, transactions, and abuse tests. When they do, changing a price becomes an authoritative and traceable decision rather than a value assignment guarded only by an admin page.

# Price override approval: controlled price-change approval

## 1. What must price override approval protect?

A sales representative needs to quote an exception price to handle a negotiation or fix a quoting mistake. If the system allows editing `unit_price` directly, anyone permitted to manipulate orders can discount beyond their authority. If it merely adds an `approved = true` flag, they can obtain approval for a small reduction and then alter the quantity, buyer, or price before applying it.

*Price override approval* is the workflow that allows overriding a standard price via an authoritative decision bound to specific content and re-verified at execution time.

In business logic security, the goal is not merely storing an approver's name. The following invariants must hold:

- Right proposer, right approver, and right data scope.
- Decision applies to the exact content that was reviewed.
- Total financial benefit stays within the approval tier's real authority.
- Non-overridable constraints remain in force after approval.
- One decision cannot be replayed, applied twice, or applied to another order.
- History is sufficient to explain who requested, who approved, which prices changed, and what effect occurred.

This lesson uses an example of overriding unit price on an order where payment has not yet started. Thresholds and roles are illustrative product policies, not universal rules for every business.

## 2. Distinguishing proposal, approval, and execution permissions

### 2.1. Three distinct actions

| Action | Responsibility | What must not be inferred |
|---|---|---|
| Propose price | Select order, lines to modify, desired price, and reason | Permission to propose does not mean permission to self-apply |
| Approve | Evaluate content, scope, and risk level within authority | Permission to approve one tier does not mean permission to approve all tiers |
| Apply | Verify decision and update financial state per protocol | Executing service account does not become the business approver |

Hiding an edit-price button in the UI is not an authorization mechanism. The backend must check each action by actor, tenant, order object, role, and policy.

Never bind raw JSON onto an entity letting clients write `approved_by`, `approval_level`, `status`, `discount_limit`, or `effective_price`. These fields must be determined from server-side identity and workflow.

### 2.2. Separating requester and approver

If policy requires dual control, the person creating the request must not approve it. One person holding two roles also does not count as two independent approvers when policy requires two individuals.

Compare normalized authoritative identities from the identity system, not merely display names or emails in the request. If one person holds multiple accounts, identifying the same individual must rely on the organization's identity model; comparing two different account IDs is insufficient to prove independence.

Proxy or delegation flows must record both the acting person and the represented principal. Never allow using a service account as an intermediary to disguise a requester self-approving through another path.

### 2.3. Scope matters as much as role name

A team lead might only be allowed to approve orders for their branch or managed price list. Having the `MANAGER` role does not prove authority over all tenants, customers, and products.

Authorization decisions must examine the specific object. Knowing an approval ID or order ID—even a UUID—grants no permission to view, approve, or apply that object.

## 3. Calculating exact risk before choosing the approval tier

### 3.1. Explicitly define the price override point

In this example, staff propose a **unit price prior to automatic promotions**. Afterward, the system still computes stackable offers to determine the final payable amount.

Another product might allow overriding the final price after all offers. The two approaches have different meanings and must be distinguished in schema, approval UI, and calculations. Never use one `new_price` field interpreted differently across services.

The backend must resolve reference prices, quantities, currency, and adjustments from authoritative data. Client-calculated discount percentages or deltas can only be display information, never deciding the approval tier.

### 3.2. Example of stacked offers exceeding thresholds

Suppose there is a line of 5 items:

| Component | Value |
|---|---:|
| Reference unit price | 100,000 VND |
| Quantity | 5 |
| Reference total | 500,000 VND |
| Proposed override unit price | 85,000 VND |
| Total after unit price override | 425,000 VND |
| Stackable 10% promotion applied next | 42,500 VND |
| Final merchandise amount after offers | 382,500 VND |
| Total benefit vs. reference price | 117,500 VND, or 23.5% |

Looking only at the unit price drop from 100,000 to 85,000 shows a 15% reduction. However, the example's policy evaluates total concession relative to the reference price, so the approval tier must be based on 23.5% and 117,500 VND.

If prior to the override the customer already received a 10% discount, normal merchandise price was 450,000 VND. The incremental reduction from the override is 67,500 VND. That is a different metric from the 117,500 VND total benefit; the system must choose the exact metric specified by policy rather than mixing the two.

Taxes, fees, and shipping are omitted from the example calculation. In real products, which components count as benefits, subsidies, or costs must be explicitly modeled.

### 3.3. Illustrative approval thresholds

Suppose policy uses total benefit relative to the reference price, combining both percentage and monetary thresholds:

| Tier | Condition | Required approval |
|---|---|---|
| Tier 1 | At most 5% **and** at most 50,000 VND | One authorized sales supervisor, distinct from requester |
| Tier 2 | Not Tier 1; at most 20% **and** at most 500,000 VND | One authorized finance manager, distinct from requester |
| Tier 3 | Remaining cases still satisfying hard limits | One finance manager and one commercial lead, being two independent individuals both distinct from requester |

The 23.5% example falls into Tier 3 even though the absolute amount is under 500,000 VND. Using `OR` instead of `AND` in threshold conditions can let high-risk requests slip through a lower tier.

When comparing percentages against thresholds, do not round 20.004% down to 20.00% and pass a 20% cap if policy evaluates exact values. Compare via cross-multiplication on overflow-checked integers or `BigInteger`, rather than using `double`.

### 3.4. Hard limits must remain enforced

Hard limits may include minimum effective line price, non-overridable products, mandatory currency, non-negative amounts, or absolute maximum product discount.

If a floor price is defined after all offers, checking unit price prior to promotions is insufficient. Evaluate the final result and allocations within the floor price's exact scope.

Senior approval does not automatically unlock bypassing all limits. If a separate exception workflow exists for hard limits, it must be an explicitly defined permission and action—never inferred from this workflow's `approved` flag.

## 4. Approved content must be immutable and versioned

### 4.1. What must a decision bind?

An override-request revision should contain or reference:

| Data group | Contents to retain |
|---|---|
| Scope | Tenant, order, buyer, and specific lines |
| Original price | Base price snapshot, order price version, reference price for risk evaluation |
| Proposed price | Proposed unit price or final price, currency, and unit |
| Line contents | Product, variant, quantity, and price-affecting attributes |
| Total impact | New payable amount, benefits under policy metrics, stacked offers |
| Policies | Versions of pricing calculation, rounding, limits, and approval rules |
| Justification | Reason code, explanation, and appropriate evidence reference |
| Workflow | Requester, expiration, revision number, and prerequisites at application time |

Changing the buyer can alter price lists or promotional eligibility. Changing the quantity can exceed monetary thresholds. Changing a variant can invalidate the old price. Such changes must never reuse an old decision by default.

### 4.2. Proposal payload differs from decision data

The client may submit desired price choices as follows; amounts are integer strings in VND in the example:

```json
{
  "lines": [
    {
      "line_id": "L1",
      "requested_unit_price_minor": "85000"
    }
  ],
  "reason_code": "NEGOTIATED_PRICE",
  "comment": "Price proposal per stored negotiation notes.",
  "supporting_evidence_ref": "EVIDENCE-82"
}
```

The backend must verify permissions on the order and evidence, fetch quantities, reference prices, offers, and currency from trusted sources, and then create a revision with computed results and required approval tier.

Freeform text in `comment` is not a policy override command. A note saying "approved by director" does not replace an authenticated approval record.

### 4.3. Editing content creates a new revision

When changing the proposed price or a material fact, create a new revision and invalidate usability of the old revision's decisions. Never update prices inside the same revision that already holds approvals.

A digest of canonicalized content can aid matching, but the digest must be generated and verified by the server. Canonicalization rules are needed for line ordering, amounts, currency, and schema version. A client sending a hash of a modified payload proves nothing.

Storing the revision or immutable reference is essential. A hash does not replace data needed to explain what the approver actually saw.

### 4.4. Distinguish application base price from risk reference price

The order's current price version detects whether data changed before application. The risk reference price used to evaluate total concession may be the original price or another basis defined by policy.

Never reset the risk reference price to the already-reduced price after each override. If each additional reduction is measured only against a new lower basis, multiple small adjustments can hide a massive total discount relative to the proper baseline.

Snapshots and history must preserve both version lineage and the risk baseline so subsequent proposals accurately compute cumulative impact.

## 5. State machine for approval requests

An illustrative state machine:

```text
DRAFT -> SUBMITTED -> APPROVED -> APPLIED
                   -> REJECTED
                   -> CANCELLED
                   -> EXPIRED

APPROVED -> REVOKED
APPROVED -> EXPIRED
APPROVED -> STALE
```

Meanings of states:

- `DRAFT`: not yet submitted for review; content may be changed per permissions.
- `SUBMITTED`: revision is locked for review; may have partial decisions, not yet sufficient.
- `APPROVED`: holds all required decisions for the revision, not yet creating price effects.
- `APPLIED`: business price change created and outcome linked.
- `REJECTED`, `CANCELLED`, `REVOKED`, `EXPIRED`: no longer applicable for the corresponding reason.
- `STALE`: content or mandatory conditions no longer match; requires re-evaluation or a new revision.

Do not let clients transition states via a generic entity-update endpoint. Every action must have dedicated transition conditions.

If two approvers are required, the first approver's consent must not transition straight to `APPROVED`. The backend must verify sufficient roles, independent individuals, and all decisions belonging to the same revision.

Real products may need extra state branches. What matters is distinguishing "sufficient approval decisions" from "financial change applied".

## 6. Recording decisions with proper authority

### 6.1. Decisions do not take identity from the request

An approval endpoint might accept expected revision and choice:

```json
{
  "revision": 2,
  "decision": "APPROVE"
}
```

Actor and roles must come from authentication and authorization. The request must never choose `approver_id`, declare approval tier, or downgrade a two-approver requirement to one.

Before recording a decision, the backend must verify:

1. The request belongs to the right tenant, order, and scope managed by the approver.
2. The revision is still eligible for review, unexpired, and in an appropriate state.
3. The approver differs from the requester per separation-of-duties policy.
4. The approver holds the role, limits, and object-level permission for the real price impact.
5. One individual is not counted multiple times as multiple independent decisions.
6. The content displayed for review matches the content for which the decision is recorded.

If the UI displayed revision 2 while the server moved to revision 3, reject or prompt a reload. Never apply an old "approve" click to new content.

### 6.2. Immutable decisions and preventing duplicate counting

Store one immutable decision per individual per revision, with verified role, scope, policy, and timestamp. A unique constraint on `(tenant_id, request_id, revision, approver_person_id)` prevents retries from being counted as extra approvers.

A unique constraint does not by itself prove authorization or identity independence. Those conditions still must be checked before writing.

If a decision must be withdrawn, use an audited revocation event or action and update state per policy; never silently edit or delete old decisions. A re-review flow can create a clearly identified new revision or review round.

### 6.3. Permissions may change before application

Define whether approvers must still hold authority at application time or only at decision time. In this example, the system requires permissions and mandatory conditions to remain valid when applied; if revoked, re-evaluate rather than using the old decision.

To handle concurrent changes, use a suitable synchronization protocol: lock relevant permission data, check permission versions, or use an authorization mechanism with clear decision points. A transaction on the order table does not automatically lock permission sources in an external identity service.

If approval policy tightened, do not silently apply old rules merely because the revision recorded an older version. For example, require the approval policy version to remain permitted by the server; on mismatch, transition the request to require re-evaluation. Continuing to accept an old version, if any, must be an explicit policy decision.

## 7. Applying prices in a controlled transaction

### 7.1. Conditions to re-check

Before applying an approved revision, the backend must verify:

- The right actor or service is authorized to execute the application step.
- Request is `APPROVED`, matching revision, unexpired, unrevoked, and unapplied.
- Order and buyer still match approved scope, price version, and fingerprint.
- Order remains in a state permitting price changes.
- Final calculation, hard limits, and approval tier still satisfy policy.
- No offer, quantity, or context changes altered the approved content.
- Reservations or shared entitlements can be updated consistently.

Never merely check an `APPROVED` flag and write whatever price happens to sit on the order entity.

### 7.2. Never edit prices underneath an active payment

In this example, orders accept overrides only in `DRAFT` or `QUOTED`, before any active payment instruction exists. A timed-out payment may still succeed externally, so never treat a timeout as proof that it is safe to change prices.

If authorization, capture, invoice, or monetary transactions already exist, use a dedicated modification workflow: verify outcomes, cancel per contract where allowed, surcharge, or refund accordingly. Never alter the order total and then reconcile an old callback against the new number.

Order-state and payment-processing checks must coordinate with payment-initiation paths. If both flows do not share locking or versioning protocols, one can change the price while the other dispatches a charge for the old price.

### 7.3. Illustrative control flow

```text
BEGIN
  Recognize idempotency and check permission on existing result if present.
  Lock order and request in a system-wide consistent order.
  Load exact immutable revision and related decisions.
  Verify status, expiration, versions, authority, and content.
  Recalculate or re-verify results using defined sources and policies.
  Verify hard limits, total impact, and sufficient approval tiers.
  Create new price snapshot linked to the approved revision.
  Update order to new snapshot and increment price version.
  Invalidate old quotes per policy.
  Record unique application effect and transition request to APPLIED.
  Write audit and outbox if post-commit messages are needed.
COMMIT
```

This is a control model, not verbatim runnable code. If source data lies outside the transaction, use versioning, data commitments, or change-detection mechanisms; never make slow remote calls while holding long locks and assume distributed atomicity.

### 7.4. Conditional updates

The PostgreSQL example below illustrates part of concurrency protection. Assume checks and snapshot creation occurred in the same transaction, all monetary values originate from the server, and related locks and constraints are in place.

```sql
UPDATE orders
SET price_snapshot_id = :new_price_snapshot_id,
    total_minor = :server_computed_total_minor,
    price_version = price_version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :verified_order_id
  AND price_version = :approved_base_price_version
  AND status IN ('DRAFT', 'QUOTED');

-- Backend requires exactly one row updated.
-- Zero rows: roll back the entire application.

UPDATE price_override_requests
SET status = 'APPLIED',
    applied_snapshot_id = :new_price_snapshot_id,
    applied_at = statement_timestamp()
WHERE tenant_id = :verified_tenant_id
  AND id = :verified_request_id
  AND order_id = :verified_order_id
  AND revision = :approved_revision
  AND status = 'APPROVED'
  AND expires_at > statement_timestamp();

-- Backend also requires exactly one row; otherwise roll back order changes too.
```

Both `UPDATE` statements must belong to the same transaction as the application effect and mandatory data. Running them in separate transactions risks updating the order price without marking the request, or vice versa.

This SQL does not by itself verify sufficient approvers, permissions, active payments, or full content matching. Those conditions must reside in the full protocol. The time check in the example evaluates at statement start; products must define acceptance timing clearly, especially under lock waits.

### 7.5. Idempotency and single application effect

Use a unique constraint for application effects scoped to `(tenant_id, request_id, revision)`. Retries after commit with a lost response must return the created effect after verifying permission, rather than creating another applied snapshot.

Changing the idempotency key must not re-apply the same revision. Idempotency identifies re-sent identical actions; effect uniqueness and the state machine guard the revision across distinct actions.

If mandatory audit writes or related updates fail, rollback must leave the order at its prior price and never leave the request half-`APPLIED`. If rejected attempts must be logged, record the appropriate event type properly rather than logging success for a rolled-back transaction.

## 8. Preventing splitting changes to evade thresholds

### 8.1. Splitting lines or splitting revisions

An attacker can reduce each line by a small amount so individual lines stay below thresholds while the order total exceeds authority. If policy evaluates the whole order, approval tiers must be based on the total impact across affected lines.

They can also request 25,000 VND reductions repeatedly on the same order. If the system only evaluates the delta against the price right before each edit, each step looks small even when cumulative reduction against the reference price is large.

Store the risk baseline per policy and include existing adjustments. New versions detect data changes; they do not by themselves prevent resetting the baseline to evade thresholds.

### 8.2. Splitting orders or rotating operators

If limits are per customer within a period, splitting into multiple orders or asking multiple employees to create requests must not multiply limits. Aggregate and reserve budgets across the exact defined scope.

Not every product has cross-order ceilings. What matters is clearly defining whether thresholds apply per line, order, customer, contract, or period—and enforcing that exact scope rather than using one generic check for all cases.

### 8.3. Adding offers after approval

A revision approved when total benefit was 15% can become 23.5% if promotions are added afterward. Promotion-modification flows must re-check bindings and authority rather than treating price approval as permission to stack arbitrary offers.

If a program allows stacking within an approved band, model that band and its conditions explicitly. This lesson uses approvals bound to specific content; flexible contract-pricing authority is a different model needing separate limits.

## 9. Price snapshots, payments, and post-application adjustments

### 9.1. Retain both before and after

The pre-application snapshot must be retained to explain the baseline and impact. The post-application snapshot must identify the change source (which request and revision) along with the authorizing decisions.

Never mutate prices in old snapshots. Invalidate or handle old quotes per policy so two payment paths with different financial content cannot exist for the same order.

### 9.2. Payments use the finalized price

Payment instructions read amount and currency from the accepted order content, never from a `requested_price` field in an arbitrary request. When receiving callbacks, reconcile against the right instruction and financial content version.

If the proposal or decision expires after successful application, never revert or alter the order price. Validity window for application and post-application order lifecycle are two distinct concerns.

### 9.3. Refunds and revoking overrides

Refunds rely on actual collected amounts, allocations, and policies of the finalized order. Never refund using a higher reference price simply because it was the pre-override catalog price.

Revoking an unapplied approval can block application. For an already-active price, never just set status to `REVOKED` and assume collected funds automatically change. A separate adjustment workflow with corresponding permissions, evidence, and monetary effect is required.

Snapshots and audits must preserve the history of decisions, price changes, payments, and adjustments rather than editing old data to make them look as if they never happened.

## 10. Data, constraints, and auditing

### 10.1. Minimal relational model

| Component | Responsibility |
|---|---|
| Request | Workflow identifier, tenant, order, requester, status, and expiration |
| Revision | Immutable proposal content, baseline and computed results, versions |
| Decision | Approver, verified role/scope, revision, outcome, and timestamp |
| Application | Unique application effect, before/after snapshots, order version, and related idempotency key |
| Audit events | History of submissions, approvals, rejections, revocations, expirations, applications, and notable attempts |

Composite foreign keys or equivalent relations must preserve matching tenant, order, and revision. Separate foreign keys for request ID and snapshot ID do not prove the snapshot belongs to the applied request.

Local constraints can protect non-negative amounts, state domains, and uniqueness. Requiring two valid-role individuals is a multi-record rule and cannot be enforced alone by a `CHECK` on the request row.

### 10.2. Audits must explain decisions

Audits should show:

- Who proposed, who approved, who executed; any delegation or representation.
- Reference price, prior price, proposed price, and final result.
- Quantity, currency, offers, and impact used for threshold evaluation.
- Policy, approval tier, revision, and accepted content.
- Justification, evidence, and timestamps from trusted sources.
- Snapshot, order, application effect, and related monetary transactions.

Do not log only `override approved` or a manager's name. Those lines fail to prove authority over the specific order and specific price.

Restrict editing or deleting approval data, preserve adjustment records, and monitor administrative actions. Content hashes do not stop privileged actors from modifying both data and hash; appropriate permissions and retention are needed.

Never log authentication tokens, payment secrets, or unnecessary personal data into audits. Negotiation evidence and internal prices also need separate access permissions.

### 10.3. Reconciliation to detect workflow bypasses

Periodic checks can detect:

- Orders with override prices lacking a valid application record.
- Applications lacking sufficient decisions for the exact revision.
- Requesters counted as approvers in violation of policy.
- Two required roles fulfilled by the same individual when two independent people are required.
- Actual impact exceeding the thresholds of the stored decision.
- Post-application snapshots mismatching revision content.
- One revision producing multiple effects or unauthorized orders.

Reconciliation helps uncover historical anomalies and unguarded write paths. It does not replace enforcement at approval and application time.

## 11. Error handling and exception workflows

Insufficient permission, changed revision, expired request, and order already in payment are distinct internal causes. User-facing responses should indicate the next action clearly without leaking out-of-scope orders or evidence.

Example error when content no longer matches:

```json
{
  "code": "PRICE_OVERRIDE_STALE",
  "message": "Price content has changed. Please resubmit the approval request."
}
```

Never automatically downgrade a two-approver requirement to one because the second approver is unavailable. Route to another person with equivalent authority or use an authorized delegation flow while maintaining independence and evidence.

Admin accounts must also follow action policies. If the product has an emergency mechanism, define dedicated permissions, scope, reason, duration, and compensating controls; never create an `isAdmin` condition that bypasses this entire workflow.

When permission sources or mandatory data cannot be verified, never default to applying simply because the request was once approved. Return a pending state or error response per design.

## 12. Testing based on logic attack scenarios

### 12.1. Authorization and content matrix

| Scenario | What must be proven |
|---|---|
| Requester self-approves | Blocked by authoritative identity |
| Same individual uses two accounts or two roles | Not counted as two independent people per identity model |
| Approver has right role, wrong branch/tenant | Checked by object-level scope |
| Client sends `approved_by` or `APPROVED` | Cannot control identity or state machine |
| Changes price or quantity after decision | Old content's approval cannot be reused |
| Applies decision to another order or buyer | Blocked by scope binding |
| One of two required approvals granted | Insufficient to become applicable |
| Pre-offer unit price down 15%, total benefit 23.5% | Tier chosen per total-impact policy, not manual ratio alone |
| Final price below floor after stacking offers | Hard limit continues to block |
| Ratio near threshold, e.g., slightly over 20% | Not rounded down to exceed authority |
| Approver permission revoked prior to application | Handled per chosen permission-validity policy |
| Policy requires higher tier after approval | Does not silently apply disallowed version |

### 12.2. Threshold-evasion and state-machine tests

- Split a large change across multiple lines or multiple edits on the same order.
- Try resetting the reference price to the discounted price so each step looks like a minor exception.
- Split across multiple orders or requesters when policy has shared limits.
- Add coupons, swap variants, or alter context after approval.
- Call the apply API directly from an insufficiently approved state.
- Use an expired, revoked, or already-applied request.
- Try updating prices via admin endpoints, imports, or background jobs to bypass application records.

Expectations go beyond error codes. No active new snapshot, altered order total, or erroneous payment message may be emitted after a rejection.

### 12.3. Concurrency and crash tests

| Execution schedule | Result to preserve |
|---|---|
| Two requests applying the same revision | At most one committed effect |
| Retry after commit with lost response | Returns old effect per idempotency and permissions |
| Approving old revision concurrently with creating new revision | Old decision is never bound to new content |
| Revoking decision concurrently with application | Obeys defined locking, versioning, and permission timing protocol |
| Modifying cart concurrently with application | Old approval is never paired with new content |
| Initiating payment concurrently with changing price | Does not dispatch old-price charge on updated order without consistent handling |
| Expiration near application or during lock wait | Matches policy's acceptance-timing definition |
| Failure after updating order before writing application/audit | Rollback leaves no partial price change |

Use two connections and deliberate synchronization points to trigger races. Inspect post-commit state, application effect, snapshots, old quotes, audits, and outbox—not just HTTP responses.

### 12.4. Invariants that must always hold

```text
APPLIED -> has a unique application for request and revision.

Application -> matches order, tenant, revision, and approved snapshot.

Post-application snapshot -> matches authorized content and calculation result.

Approval tier -> satisfies total impact per policy.

Hard limits -> remain valid after all offers and related allocations.

Rejected action -> leaves no price or monetary effect.
```

If a product uses a different authorization model, adjust properties accordingly. Never assume someone is always authorized to approve simply because they held a role at another time.

## 13. Decisions to finalize during implementation

- Is the override on pre-offer unit price or final price, and what is the risk metric?
- Do thresholds evaluate per line, order, customer, or what aggregation scope?
- Is the reference price reset after each discount or preserved per policy?
- Who may propose, who may approve, and how many independent individuals suffice?
- Which immutable content and revision does the decision bind to?
- How are permissions, expirations, and policy versions checked at approval and application?
- Does the price-change flow coordinate with payments, quotes, and shared entitlements?
- Do retries, rollbacks, and post-application adjustments preserve an explainable financial history?

A price override approval has security value when it permits the exact action, on the exact content, within exact authority, and takes effect only through the defined workflow. When those conditions are verified server-side and at write time, approval flags stop being shortcuts to bypass pricing rules.

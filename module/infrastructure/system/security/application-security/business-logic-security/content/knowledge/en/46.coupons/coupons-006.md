# Coupon revocation

Coupon revocation is the act of removing the right to use a coupon or group of coupons according to a defined policy. It may be necessary when issued to the wrong audience, when personal codes leak, when misconfigured business conditions are discovered, or when a campaign must be halted.

In business logic security, revocation is more than toggling a flag in an admin UI. The system must ensure every coupon redemption confirmation path respects that decision, including concurrent requests, stale quotes, late payment notifications, and retried operations.

## 1. Revocation differs from expiration, pausing, and transaction reversal

| Concept | Meaning | Does it automatically alter completed transactions? |
| --- | --- | --- |
| Expiration | Right is no longer usable after the policy timestamp | No |
| Pause | Temporarily halt certain actions for a period or until resumed | No |
| Revocation | Withdraw usage rights within the specified scope | Not implicitly |
| Hold release | Return resources from an unconsumed reservation | No |
| Cancel or refund | Adjust orders, payments, or benefits already incurred | Separate business workflow |
| Reissuance | Grant a new entitlement under a new decision | Does not erase old entitlement history |

For example, a coupon that already discounted 50,000 VND on an order confirmed prior to revocation does not automatically increase that order's total by 50,000 VND. If the business wants to adjust historical transactions, separate grounds, permissions, and workflows are required.

Conversely, an unused coupon that has been revoked must never be accepted merely because its format or signature remains valid.

### Example policy used in this lesson

Suppose a simulated campaign `GIFT50`:

- Issues personal 50,000 VND discount coupons to eligible accounts.
- Each grant is single-use and subject to campaign limits.
- Checkout may hold an entitlement for ten minutes.
- Immediate-mode revocation blocks all new confirmations not yet successfully recorded, including active reservations.
- Already-redeemed entitlements are not automatically reversed; resolving associated transactions happens separately.

These are learning assumptions. Another system might honor holds created prior to revocation, but that exception must be modeled explicitly.

## 2. Identifying the exact revocation target and scope

A user-entered code is not necessarily a single usage entitlement. Distinguish campaigns, codes, personal grants, reservations, and redemptions.

| Scope | Example | What to avoid |
| --- | --- | --- |
| One personal grant | Entitlement mistakenly issued to one account | Revoking everyone merely because they share a code pattern |
| One issuance batch | Group of grants created from a bad config | Missing grants distributed under aliases |
| One shared code | Stop accepting further uses via a public code | Treating a public code as a personal grant |
| One campaign | Halt all new entitlements in GIFT50 | Blocking only in the UI while letting another API confirm |
| One subject's rights in a campaign | Block an entitlement following a valid decision | Affecting the wrong account or crossing tenants |
| One issuance generation | Revoke tokens from a specific issuance event | Letting old tokens reactivate after reissuance |

Every scope must bind to the tenant and authoritative business identifiers. Never use fuzzy code-string matching to infer a bulk revocation command.

If a coupon has multiple alternate codes or entry paths, all must normalize to the same underlying entitlement ID. Revoking one display string while letting an alias use the same entitlement is a logic flaw.

### Signed codes still require a revocation mechanism

A signature proves signed data was untampered and came from a key holder. It does not prove the entitlement was not revoked after signing.

A token carrying `grant_id` and `generation` must still be checked against authoritative state or versions if the system promises pre-expiration revocation. Waiting for tokens to expire naturally only satisfies delayed revocation, not immediate revocation.

## 3. Precisely defining when revocation takes effect

Distinguish at least three milestones:

1. **Request received:** The API or queue accepted the command.
2. **Approved:** An authorized actor or mechanism permitted application.
3. **Applied:** Authoritative state was updated and committed.

Only the third milestone justifies reporting that the command has taken effect under this lesson's model. An “accepted” acknowledgment does not mean in-flight requests are already blocked.

### Invariant for immediate revocation mode

Within the revoked scope:

```text
Once the revocation decision has committed at the authoritative point,
no new consumption may be confirmed after it
while ignoring that revoked state.
```

“After” here means protected processing order at the business decision point, not merely HTTP arrival time or log emission order.

If a consumption transaction won processing ownership and committed before the revocation transaction, it is a pre-revocation usage. If revocation committed first, subsequent confirmations must observe the disallowed state.

This cannot be guaranteed merely by comparing two timestamps recorded independently by different machines.

### Two policies for active reservations

| Policy | New reservations | Confirming existing reservations |
| --- | --- | --- |
| Immediate revocation | Disallowed | Blocked if not yet successfully consumed |
| Honor valid held entitlements | Disallowed | Allowed only for policy-protected reservations, unexpired and meeting conditions |

Under the second policy, persist immutable proof of the protected reservation: scope, version or epoch at allocation, deadline, and specific benefit. Never trust client-declared hold timestamps.

A non-reserving preview or quote does not become a protected reservation. Requests replaying an old quote after revocation remain subject to current policy.

Avoid overloading an `active=false` flag with different meanings across APIs. Stopping new intake and handling existing holds need dedicated data and rules.

## 4. State model and revocation history

Grant state can be separated from reservation state:

```mermaid
stateDiagram-v2
    state "Grant" as G {
        [*] --> ACTIVE
        ACTIVE --> REDEEMED: successfully used
        ACTIVE --> REVOKED: revoked
    }

    state "Reservation" as R {
        [*] --> HELD
        HELD --> COMMITTED: permitted confirmation
        HELD --> RELEASED: canceled or released due to revocation
        HELD --> EXPIRED: hold expired
    }
```

This is an illustrative model for a single-use grant. Campaign or batch state acts as an additional check layer; an `ACTIVE` grant can still be unusable if its campaign was revoked.

Principles:

- Never change `REDEEMED` to `REVOKED` and act as if the entitlement was never used.
- Never delete redemptions to adjust counts after a revocation command.
- Never release consumed quota via the active-reservation release path.
- Never flip `REVOKED` back to `ACTIVE` via an ungoverned support action.
- Any reissuance, adjustment, or exception must reference the original history.

Useful fields include:

```text
scope_id
tenant_id
status
config_version
revocation_epoch
revocation_mode
revocation_operation_id
reason_code
applied_at
actor_id
approval_id
```

`config_version` prevents overwriting configuration with stale decisions. `revocation_epoch` identifies the revocation decision generation. They are not necessarily the same field and do not replace each other.

Recorded timestamps aid traceability, while transaction ordering or an equivalent coordination mechanism protects against races with redemption confirmation.

## 5. Protecting admin permissions and approval workflows

Revocation can strip benefits from many customers. Verify permissions per target object and scope, not merely “logged into the admin portal.”

An example permission policy might allow:

- Support staff to revoke a single grant within an assigned scope.
- Campaign operations to draft a batch revocation request.
- Another authorized approver to approve revoking an entire campaign.
- The execution service to apply only validly approved decisions.

This is an illustrative policy choice. Not every single-item command requires dual control, but if the system mandates approval, no API path may bypass it.

### Binding approval to exact contents

An approval decision must bind to:

```text
tenant + target_scope + target_id + revocation_mode
+ expected_version + reason and critical parameters
```

Never approve “revoke one grant” and allow the requester to swap the target to the entire campaign before execution.

If critical parameters change, prior approval is no longer valid grounds. Likewise, a valid `approvalId` from another tenant confers no authority over the current tenant's resources.

Actor and approver come from authenticated identities. Client-sent fields like `approved=true`, `approverId`, or `isAdmin` are not evidence.

### Command state vs. coupon state

An admin command might traverse:

```text
DRAFT -> PENDING_APPROVAL -> APPROVED -> APPLIED
                        -> REJECTED
```

Coupons are affected only when the command is applied successfully. UI should clearly show “pending application” rather than reporting revoked as soon as the request is submitted.

Even for commands not requiring dual approval per policy, verify execution permissions, scope, version, and audit logging.

## 6. Handling races between revocation and redemption

A typical flaw:

```text
A reads campaign = ACTIVE
B revokes campaign and commits
A updates grant to REDEEMED and commits
```

If A does not protect the condition it read, the grant is still consumed after the revocation decision. Placing A's two statements in a single transaction does not automatically eliminate this bug; appropriate concurrency control is required.

A conditional `UPDATE` on the grant only protects grant state. It does not automatically protect campaign state residing in another record.

### Passing through a single authoritative checkpoint

A straightforward design has both consumption and revocation flows lock the same scope record before deciding.

Example within the same database:

```text
Confirm coupon:
  lock campaign
  verify campaign still permits confirmation
  lock grant and verify authorization, state
  verify reservation, order, and related conditions
  update consumption, benefit, and limits
  commit

Revoke campaign:
  lock campaign
  verify permissions, approval, and version
  persist revoked status, history, and outbox
  commit

Revoke grant:
  lock campaign
  lock grant
  verify permissions, approval, and state
  revoke grant; resolve holds per policy
  commit
```

Lock ordering must stay consistent across all flows touching the same resources, including reservations and quota buckets. Do not define lock order only for two APIs while ignoring workers or support flows.

Locking the campaign on every redemption can create contention. It is used here to illustrate correct boundaries; any optimization must preserve the same invariants rather than swapping in cached reads without coordination.

### Two valid concurrent outcomes

**Confirmation wins first:**

```text
A locks scope and confirms usage entitlement
A commits
B acquires lock, revokes, and commits
```

A's redemption belongs to pre-revocation usage. B does not automatically erase it.

**Revocation wins first:**

```text
B locks scope, revokes, and commits
A acquires lock and reads disallowed state
A creates no new redemption
```

If the database returns serialization or deadlock errors during coordination, retry the appropriate transaction unit. Never handle them by dropping state checks to “let the transaction through.”

### Example campaign state update

The SQL snippet uses PostgreSQL syntax, assuming campaign has a unique key on `(tenant_id, campaign_id)`. It illustrates the transaction portion for first-time application, not replacing full application permission and approval checks.

```sql
BEGIN;

SELECT status, config_version, revocation_epoch
FROM coupon_campaign
WHERE tenant_id = :authenticated_tenant_id
  AND campaign_id = :campaign_id
FOR UPDATE;

-- Application checks scope, approval, and version under lock.
-- If any fail, ROLLBACK and do not run the update below.

UPDATE coupon_campaign
SET status = 'REVOKED',
    revocation_mode = 'IMMEDIATE',
    revocation_epoch = revocation_epoch + 1,
    config_version = config_version + 1,
    revoked_at = clock_timestamp(),
    revocation_operation_id = :operation_id
WHERE tenant_id = :authenticated_tenant_id
  AND campaign_id = :campaign_id
  AND status = 'ACTIVE'
  AND config_version = :expected_version
RETURNING campaign_id, config_version, revocation_epoch;

-- Record APPLIED only when UPDATE returns exactly one row.
-- Persist operation result, audit, and outbox in the same transaction.
-- If any mandatory step fails, ROLLBACK everything.

COMMIT;
```

Parameters are bound. Tenant comes from authoritative context, not solely the body. Recorded timestamps assist investigations; synchronization with confirmation still relies on shared locking and committed transactions.

If `UPDATE` returns zero rows, handle missing record, stale version, already revoked, or invalid state. Never write an audit log claiming a change took effect when none did.

The confirmation flow must read and verify state under matching protection. Adding locks only to the revocation API while the redemption API performs unprotected reads is insufficient.

## 7. Bulk revocation and releasing reservations

Revoking a campaign can affect hundreds of thousands of grants. It is not always necessary to update every grant before blocking usage.

You can separate:

1. **Authoritative block:** Commit revoked status at the campaign or batch level; all confirmations must check this layer.
2. **Resource cleanup:** Workers locate affected reservations, transition states, and release held capacity.
3. **UX and secondary data updates:** Refresh caches, coupon lists, and display info.

Under this design, a grant still having its own `ACTIVE` status does not mean it can be used; the parent scope status has authority to block it.

### Resource cleanup is not the revocation decision point

A slow cleanup worker may keep quota held longer, temporarily reducing availability. However, grants must never remain redeemable just because the worker has not reached them yet.

Conversely, never bulk-decrement hold counters and then let the worker decrement them again. Release effects must bind to a unique state transition:

```text
HELD -> RELEASED due to revocation
```

Within one transaction unit:

- Win transition from `HELD`.
- Decrement reserved quantity per the exact allocation.
- Persist final status and reason.
- Emit event if needed.
- Commit.

If a reservation is already `COMMITTED`, the release path must not decrement consumed capacity. If already `RELEASED` or `EXPIRED`, rerunning produces no extra effect.

### Batching work while preserving stable scope

Workers can process in batches, checkpoint progress, and retry. Data must show which tenant, scope, generation, and revocation policy a reservation belongs to.

Do not rely merely on “all reservations with `created_at` before time X” if it is not bound to the exact scope and authoritative decision. Rules honoring held entitlements must also align consistently with cleanup filters.

An old command must never release reservations of a newly reissued entitlement merely because they share the same display code.

## 8. Idempotency, versioning, and admin operation outcomes

Revocation requests may be retried due to double-clicks, network failures, or worker restarts. Ensure retries do not keep incrementing epochs, releasing quota, or triggering duplicate compensations.

Idempotency keys can bind to:

```text
tenant + authenticated_actor + operation_type + idempotency_key
```

Compared contents include target, scope, mode, expected version, and key approval details.

| Situation | Handling |
| --- | --- |
| Same key, same content, committed | Return prior operation result |
| Same key, changed target or mode | Reject conflict |
| Different key, already revoked target | Return revoked status without repeating effects |
| Request with stale `expected_version` | Reject or require re-evaluation; do not overwrite |
| Grant already `REDEEMED` before command applied | Record unchanged due to prior consumption; do not pretend transaction was reversed |
| Lost response after commit | Look up operation for outcome; do not blindly reapply |

Multiple audit entries can log retry attempts if needed, but clearly separate **command submission attempts** from **effective business state changes**.

### An illustrative admin API

```http
POST /admin/coupon-revocations
Idempotency-Key: revoke_req_027
Content-Type: application/json

{
  "scopeType": "CAMPAIGN",
  "scopeId": "GIFT50",
  "mode": "IMMEDIATE",
  "expectedVersion": 12,
  "reasonCode": "ISSUANCE_POLICY_ERROR",
  "approvalId": "approval_318"
}
```

The server must still verify actor, tenant, approval scope, and approved contents. Presence of fields in the body does not prove validity.

If processed asynchronously, the response should indicate the operation was accepted or is pending application and provide a status lookup path. Report effective completion only after the authoritative decision point has truly updated.

## 9. Caches, tokens, and external services

### Caching ACTIVE status can defeat revocation

A service reading `ACTIVE` from a five-minute cache can keep granting benefits for five minutes post-revocation. If that is the official confirmation path, the system cannot claim immediate revocation.

Events can refresh UIs and reduce queries, yet async events can lag, duplicate, or drop before recovery. They do not replace decision-point checks when strict guarantees are required.

Architectural options:

- Route all consumption decisions through a single authoritative source.
- Use consistent coordination across all confirming nodes.
- Accept bounded revocation propagation delay and publish that exact guarantee in policy.

If the decision source is unavailable, never default to allowing coupon usage when policy demands immediate blocking.

### Epochs only help when checked against fresh data

A token or quote carrying epoch 4 can be rejected once the authoritative source reaches epoch 5. Yet if both the token and a stale cache hold epoch 4, equality comparison proves no absence of revocation.

Never cite the presence of a version field as proof of distributed consistency.

Across multiple confirmation-capable regions, enforce mechanisms preventing stale writers from granting entitlements after the reported effective milestone. Waiting for a few caches to process events does not prove every confirmation node is blocked.

### Do not let revocation data vanish and revive rights

If `REVOKED` state is evicted from a cache or blocklist, the primary data source must still prove the entitlement cannot be used. “Not found in blocklist” does not equal “permitted.”

Revocation records or terminal states must be retained long enough to handle returning tokens, quotes, reservations, and retries. Purged data requires safe lifecycle policies; a missing grant must never default to a fresh valid grant.

Entitlement identifiers and issuance generations should never be reused in a way that blurs old and new entitlements.

## 10. Every completion path must respect revocation

An application may have multiple coupon consumption paths:

- Web or mobile checkout APIs.
- Post-hold confirmation APIs.
- Notifications from payment systems.
- Abandoned-order recovery workers.
- Customer support order workflows.
- Transaction import or sync jobs from other systems.

If any path trusts stale eligibility results or writes benefits directly, revocation can be bypassed even when primary checkout behaves properly.

Share a common decision point or enforce the exact same rules and protections everywhere consumption can be recorded. Never treat an internal endpoint as safe merely because ordinary users cannot see it.

### Payment and coupon consumption do not always share one transaction

Suppose:

```text
hold coupon
start payment
revocation takes effect
receive payment success notification
```

Under the example's immediate revocation policy, an unconsumed reservation must not automatically convert into a redemption post-revocation. Yet money may have been captured externally, requiring a workflow to resolve the mismatch.

Depending on design, you may need to:

- Delay a payment capture step until benefit confirmation.
- Use a policy honoring valid holds if that is the right commitment.
- Route the transaction into exception handling and compensate or refund per workflow.

Never silently collect the discount difference, lose track of the payment, or pretend a database rollback undid external provider effects.

Payment notifications must verify origin and link to the exact order and original operation. Retries or forged client callbacks must never bypass revoked states.

### Distinguishing two milestones to avoid mishandling

“Paid” and “coupon consumed” can be distinct milestones. Checkout workflows must specify when benefits commit, when they remain revocable, and what happens if notification order reverses.

A redemption committed before revocation does not become a violation merely because its HTTP response or reporting event arrives afterward. Investigations must use business-ordering evidence rather than log arrival timestamps alone.

## 11. Reopening campaigns and reissuing entitlements

Pausing and revoking should carry distinct semantics. If the business needs a reversible toggle, model it as pausing with its own rules rather than silently undoing a revocation decision.

For revoked entitlements, a traceable design issues a new entitlement with a new grant ID or generation:

```text
grant_old: REVOKED
grant_new: issued from a new decision
grant_new.replaces = grant_old
```

Reissuance must verify:

- Who holds decision authority and whether approval is needed.
- Whether the account remains eligible.
- Whether limits and campaign entitlements permit reissuance.
- Whether any redemption already consumed the original right.
- Whether old revocation or reservation-cleanup jobs could touch the new entitlement.

If each account is limited to one usage in the campaign, issuing a new grant does not erase prior consumption history. Exceptions must be justified business decisions, not bypassing constraints via another ID.

Old quotes, reservations, and idempotency results remain bound to the old entitlement. Never interpret an old request as operating on the new grant merely because they share a display code.

## 12. Testing revocation as a stateful workflow

Tests must cover admin permissions, concurrency races, secondary paths, and resource effects.

| Scenario | Expected result |
| --- | --- |
| Unauthorized user sends revocation command | No state or resource changes |
| Tenant A admin targets tenant B resource | Rejected by scope |
| Client sends `approved=true` without valid approval | Does not bypass approval step |
| Approval for one grant used to revoke campaign | Rejected due to content mismatch |
| Target object version changed post-approval | Stale command cannot overwrite outside policy |
| Revocation commits before confirmation acquires lock | No new redemption under immediate mode |
| Confirmation commits before revocation applies | Redemption preserved; not auto-reversed |
| Unexpired old quote after immediate revocation | Insufficient to redeem |
| Validly signed token for a revoked grant | Rejected at decision point |
| Grant still `ACTIVE` while campaign is revoked | Unusable through any secondary API |
| `ACTIVE` cache misses revocation event | Cannot bypass authoritative decision source |
| Cleanup worker receives event twice | Decrements held quota only once |
| Cleanup worker encounters `COMMITTED` reservation | Does not decrement consumed quota |
| Same idempotent command retried after lost response | Returns old result; epoch not incremented again |
| Same key with altered target or mode | Conflict reported; new content not applied |
| Revoking an already `REDEEMED` grant | Records appropriate outcome; never deletes redemption |
| Policy honoring held entitlements | Exception applies only to explicitly protected holds |
| Protected hold has expired | Exception does not extend indefinitely |
| Payment success arrives post-revocation | Follows designed mismatch workflow; never revives right unlawfully |
| New grant reissued while old worker runs | Unaffected despite identical display code |
| Revocation data evicted from cache | Primary source state still blocks old right |
| Direct call to completion API skipping apply page | Still enforces revocation state and scope |
| Payment or revocation events replayed | Creates no extra redemptions, releases, or financial adjustments |

For concurrency tests, control lock acquisition order or use synchronization barriers between sessions. Waiting a random duration and seeing no failures does not prove both critical orderings are protected.

After each test, reconcile:

```text
no unauthorized post-revocation usage past the protected boundary
no historical redemptions lost
each reservation produces at most one release effect
held and consumed quotas match the business ledger
a revocation command is not reapplied on retries
scope matches the exact tenant, object, and entitlement generation
```

Also test process crashes before commit, after commit before responding, and after commit before emitting events. Every stop point must have a clear recovery outcome.

## 13. Audit and observability proving effect

An internal post-application event might look like:

```json
{
  "event_id": "evt_482",
  "event_type": "coupon.scope_revoked",
  "operation_id": "revoke_op_731",
  "tenant_id": "tenant_a",
  "scope_type": "CAMPAIGN",
  "scope_id": "GIFT50",
  "mode": "IMMEDIATE",
  "revocation_epoch": 8,
  "config_version": 13,
  "reason_code": "ISSUANCE_POLICY_ERROR",
  "actor_id": "operator_193",
  "approval_id": "approval_318",
  "applied_at": "2026-11-22T03:15:10Z"
}
```

This is simulated data. The timestamp provides traceability, not ordering guarantees against consumption transactions.

Audit records must link request, approval, application, prior/new states, and impact scope. Restrict audit modification or deletion; never allow the revocation API itself to rewrite trails to hide actions.

Do not log secret personal coupon codes or payment tokens when grant IDs and transaction references suffice. Actor and affected-subject data also need appropriate access controls and retention limits.

### Metrics to separate

| Metric | Meaning |
| --- | --- |
| Commands pending approval or application | Shows requests not yet effective |
| Latency from approval to application | Measures enforcement turnaround |
| Confirmations blocked by revocation | Measures checkout impact |
| Reservations needing cleanup and backlog age | Tracks unreleased resources |
| Quota vs. allocation drift | Detects missing or duplicate releases |
| Outbox, consumer, and cache update errors | Tracks secondary data recovery |
| Post-revocation policy violations | High-priority integrity signal |

The last metric must compare scope, epoch, business ordering, and guaranteed exceptions. Never filter every event timestamped after `revoked_at` and declare all of them violations.

Events may be delivered multiple times. Consumers must deduplicate by appropriate identifiers; marking an event processed and applying related updates must be atomic or safely rerunnable.

### Incident response when revocation appears ineffective

1. Verify whether the operation reached `APPLIED` or was only received.
2. Verify exact scope, tenant, generation, and mode.
3. Correlate suspect redemptions with decisions, reservations, and transaction order.
4. Identify whether a write path bypassed the checkpoint or read stale state.
5. Halt further unauthorized grants via authoritative controls.
6. Reconcile affected resources and transactions; process adjustments via separate workflows.
7. Recover failed events, caches, or workers without reapplying business effects.

Never reopen entitlements merely to lower checkout error counts before understanding the root cause. Distinguish legitimate policy rejections from technical failures preventing enforcement.

## 14. End-to-end walkthrough

Suppose campaign GIFT50 is at epoch 7:

1. Order A holds a quote and a `HELD` reservation.
2. Immediate revocation is approved and committed; campaign moves to `REVOKED`, epoch 8.
3. The customer's UI still shows the coupon due to unrefreshed cache.
4. Order A's confirmation request reaches the decision point, locks the scope, and reads the revoked state.
5. The system creates no redemption for A; the worker releases the hold via a single state transition.
6. Order B, which committed a redemption before step 2, retains its history and confirmed price.
7. If A's payment arrives late, it enters the designed mismatch workflow without regenerating coupon eligibility.

Protection resides at the authoritative business decision point, not in how fast the UI hides the code from screen.

A complete revocation mechanism must prove: **who decides → which scope is revoked → when it takes effect → how concurrent requests are ordered → which resources are released → how prior transactions are handled**. When these seams are protected, stale codes, stale caches, or retried requests cannot resurrect withdrawn rights.

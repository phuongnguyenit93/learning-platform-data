# Cancellation timing — Subscription cancellation timing and security invariants

## 1. Why is cancellation timing a business-logic security issue?

**Cancellation timing** is the set of rules determining when a subscription cancellation request is accepted, when renewals stop, when usage access ends, and which billing obligations remain in effect.

A single "Cancel subscription" button can trigger several distinct changes. Being allowed to cancel does not mean the user is allowed to pick an arbitrary end date, void already-incurred invoices, or receive a full refund. If the backend collapses every change into a single `canceled` flag, the system can easily mis-bill or grant usage access outside policy.

In the **Subscription Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, this lesson focuses on protecting cancellation rules against abuses such as timestamp tampering, approval bypass, canceling someone else's subscription, duplicate requests, and exploiting races between cancellation and renewal.

The policies in this lesson are product-design examples, not mandatory universal rules for every service. Before implementation, the engineering team must lock down concrete policies so APIs, workers, billing systems, and access checks enforce one consistent meaning.

After this lesson, you will be able to:

- Distinguish a cancellation request, effective cancellation, access rights, and payment obligations.
- Accurately describe period boundaries and cancellation acceptance conditions.
- Design transactions, idempotency, and state machines for the cancellation flow.
- Handle duplicate events, late-arriving events, and undetermined billing outcomes.
- Test timing races capable of breaking business invariants.

## 2. Separate timestamps that have different meanings

### 2.1. Milestones to define

| Milestone | Meaning | Authoritative source |
|---|---|---|
| `received_at` | System receives the request | Trusted ingress component |
| `accepted_at` | Cancellation decision is accepted and persisted | Orchestration service under transaction rules |
| `current_period_start` | Start of the current period | Established subscription period data |
| `current_period_end` | End of the current period | Established subscription period data |
| `cancellation_cutoff_at` | Cutoff boundary to block the designated renewal | Policy applicable to that period |
| `cancel_effective_at` | Time when cancellation takes effect per policy | Server computed from state and policy |
| `access_end_at` | Boundary when granted access ends | Entitlement management service |
| `renewal_decision_at` | Time when renewal decision is established | Renewal orchestration service |
| `provider_confirmed_at` | Time when billing provider state is confirmed | Verified result or event |

All of these columns do not have to live in the same table. What matters is distinguishing their meanings and being able to trace the relevant timestamps.

The moment a user clicks a button in the browser is not a trustworthy timestamp for deciding refunds or pricing. Clients can adjust system clocks or replay old requests with arbitrary timestamps.

### 2.2. Immediate vs. end-of-period cancellation

| Mode | Stopping renewals | Access rights | Fees and invoices |
|---|---|---|---|
| `IMMEDIATE` | Stops future renewals per confirmed state | Ends at server acceptance or policy-designated boundary | Handled separately per incurred obligations and refund rules |
| `END_OF_PERIOD` | Blocks renewal at the accepted boundary | Retains access until the end of the valid period | Does not automatically void current-period fees |

Immediate cancellation does not by itself prove the user is entitled to a full refund. End-of-period cancellation likewise does not allow extending access for another period merely because a termination worker runs late.

In some products, users only have one of the two options. The API must validate permitted modes rather than accepting any arbitrary value as a policy decision.

### 2.3. Half-open time intervals

A period can be represented as an interval:

```text
[period_start, period_end)
```

In this model, the period's entitlement is active when:

```text
period_start <= server_now < access_end_at
```

For example, a simulated period starts `2026-12-01T00:00:00Z` and ends `2027-01-01T00:00:00Z`. With end-of-period cancellation, that period's access expires at the exact end boundary, not after a cron job finishes running. The boundary `2027-01-01T00:00:00Z` corresponds to 07:00 on 2027-01-01 in Vietnam time.

Whether the cutoff uses `<` or `<=` must be explicitly decided. This lesson uses `accepted_at < cancellation_cutoff_at` for blocking renewal before the deadline; a request at the exact cutoff does not qualify as accepted before the deadline.

## 3. Lock down policy before writing processing flows

A cancellation contract must answer at least:

1. Which cancellation modes are supported for each plan or subscription state?
2. Must the request be received or accepted before the cutoff?
3. Is the cutoff at period end or earlier, and how is the user notified?
4. Which charges were already established prior to cancellation?
5. When does access end, and is there a grace period?
6. Can a scheduled cancellation be withdrawn, before when, and by whom?
7. At what step is a cancellation involving an external provider considered complete?
8. If refunds apply, what are the formula, limits, and approval rules?

To follow the upcoming technical examples, assume the product chooses this policy:

```text
- Supports immediate and end-of-period cancellation.
- End-of-period cancellation accepted before period_end blocks that renewal.
- cancellation_cutoff_at = current_period_end.
- Acceptance decision uses server time within the synchronized processing region.
- Does not create a billing obligation for the next period before the cutoff in this model.
- Cancellation does not automatically refund fees or void established period obligations.
- Withdrawing an end-of-period cancellation is only permitted before cancellation takes effect.
```

If the service creates billing obligations earlier than period end, the policy and orchestration must change accordingly. Never promise "canceling before period end prevents renewal" while running an uncancelable billing process ahead of that boundary.

Products that promise evaluation by `received_at` must design durable ingestion and mechanisms ensuring pre-cutoff received requests are evaluated before finalizing renewal. Logging a request receipt timestamp while still letting a scheduler bypass an unprocessed queue fails to uphold that promise.

An `accepted_at`-based policy must also operate fairly: avoid holding locks too long or delaying processing so valid requests are pushed past the cutoff. The UI should display the server-confirmed timestamp alongside the concrete result instead of treating a button click as proof of successful cancellation.

## 4. Invariants to protect

### 4.1. Right object and right permission

- Only an authorized principal may cancel subscriptions belonging to the corresponding tenant and account.
- A user allowed to cancel a subscription is not automatically granted permission to issue refunds or waive payment obligations.
- Administrative actions on behalf of a user must record requester, actor, and reason.
- Where approval is required, the cancellation decision must reference an approval matching the exact object and scope.

Unpredictable subscription IDs do not replace object-level authorization. Every endpoint for cancellation, withdrawal, result lookup, and history viewing must enforce the same access scope.

### 4.2. Right time and right state

- Clients must not set their own end date or alter the active period.
- Timely accepted end-of-period cancellation must block the renewal obligation the policy promised to block.
- End-of-period cancellation must not strip access already granted prior to the end boundary.
- An effective cancellation must not be reversed by old callbacks or stale timers.
- Access must not persist past the valid boundary merely because the stored status is still `ACTIVE`.

### 4.3. One intent does not produce multiple effects

- Retries must not create multiple effective cancellation requests, multiple refunds, or multiple access revocations.
- A renewal period may only incur billing obligations permitted by the model.
- Withdrawing a cancellation and canceling again are new decisions with explicit versions; never blindly reuse old timers.

### 4.4. Distinguish stopping renewal from clearing debt

```text
renewal_disabled != all_invoices_void
cancellation_accepted != refund_completed
access_ended != external_charge_failed
```

These relationships prevent turning a valid cancellation request into a payment-bypass path. Conversely, do not use an open invoice as a reason to automatically keep renewing against an accepted cancellation decision.

## 5. State and data model

### 5.1. Do not collapse everything into one flag

A reference model separates the parts:

```text
subscription
  tenant_id, subscription_id
  service_status: ACTIVE | SUSPENDED | ENDED
  renewal_enabled
  current_term_id
  current_period_start, current_period_end
  cancellation_cutoff_at
  cancel_effective_at
  access_end_at
  cancellation_generation
  version

cancellation_request
  cancellation_id, subscription_id, tenant_id
  mode, target_term_id, generation
  status: SCHEDULED | EFFECTIVE | SUPERSEDED | REJECTED
  received_at, accepted_at, effective_at
  policy_version, actor_id, reason_code

billing_obligation
  obligation_id, subscription_id, term_id
  status, amount, charge_reference
```

If external confirmation is needed, add a request status such as `PENDING_EXTERNAL` with clear semantics. Do not display that external billing has stopped when the system has only recorded local intent.

`service_status = SUSPENDED` may relate to access blocking or payment issues; by itself it does not mean the subscription is canceled. Similarly, `renewal_enabled = false` can coexist with access remaining valid until period end.

### 5.2. Cancellation intent lifecycle

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED: End-of-period cancellation accepted
    [*] --> EFFECTIVE: Immediate cancellation accepted
    SCHEDULED --> EFFECTIVE: Effective time reached
    SCHEDULED --> SUPERSEDED: Valid cancellation withdrawal
    EFFECTIVE --> [*]
    SUPERSEDED --> [*]
```

In this model, re-subscribing after termination is a new business flow. Never use an old "activation" callback to revert an already-effective cancellation back to an uncanceled state.

### 5.3. Decision versioning to invalidate stale work

Suppose:

```text
generation 8: schedule end-of-period cancellation
generation 9: withdraw cancellation
generation 10: schedule new cancellation
```

A timer from generation 8 no longer has authority to alter generation 10's outcome. Delayed messages or tasks should carry `subscription_id`, `target_term_id`, and `generation`; before writing changes, verify they match the current active decision.

Do not merely check "whether the subscription currently has a cancellation request", because the current request may have a different timestamp and term than the stale timer.

## 6. Cancellation APIs and untrusted client data

A reference request:

```http
POST /subscriptions/sub-420/cancellations
Idempotency-Key: cancel-sub-420-91
Content-Type: application/json

{
  "mode": "END_OF_PERIOD",
  "expectedTermId": "term-2026-12",
  "reasonCode": "NO_LONGER_NEEDED"
}
```

The server independently determines tenant, subscription permissions, current term, policy, cutoff, and effective time. `expectedTermId` indicates the term the user is acting on, not proof that the term is valid.

The following fields must never be treated as authoritative decisions from public requests:

```json
{
  "acceptedAt": "2026-12-31T23:59:00Z",
  "effectiveAt": "2026-12-01T00:00:00Z",
  "periodEnd": "2028-01-01T00:00:00Z",
  "refundAmount": 999999,
  "invoiceStatus": "VOID",
  "skipApproval": true
}
```

Backdating `effectiveAt` to the start of the period can be abused to claim refunds for already-consumed usage. Pushing `periodEnd` into the future can extend access. Sending `skipApproval` can bypass workflows if the backend binds JSON directly onto internal entities.

An end-of-period cancellation response should help the user understand what behavior has been confirmed:

```json
{
  "cancellationId": "cancel-812",
  "status": "SCHEDULED",
  "mode": "END_OF_PERIOD",
  "targetTermId": "term-2026-12",
  "acceptedAt": "2026-12-20T03:00:00Z",
  "effectiveAt": "2027-01-01T00:00:00Z",
  "accessEndsAt": "2027-01-01T00:00:00Z",
  "renewalEnabled": false
}
```

If tasks are still awaiting an external provider, the response must reflect the pending portion per the API contract. An idempotency key does not authorize reading another user's result, nor does it prove the provider has confirmed cancellation.

## 7. Transactions between cancellation and renewal

### 7.1. Check-then-act race flaw

These two flows can interleave:

```text
Cancellation flow:
  read renewal_enabled = true
  decide to cancel
  update renewal_enabled = false

Renewal flow:
  read renewal_enabled = true
  create next-period billing obligation
  send charge command
```

If both read stale state, the system may report renewal blocked while simultaneously creating the charge that policy says must be blocked. UI-level checks or single-process locks do not solve this race across multiple instances.

### 7.2. Single authoritative arbitration point

The cancellation flow and renewal-obligation creation flow must guard the same state with appropriate coordination, such as row locking or versioned conditional updates in the database.

Pseudocode for end-of-period cancellation under the example policy:

```text
authenticate caller
validate request structure

BEGIN
  lock subscription in caller's authorized tenant
  verify object permission

  find idempotency record in the authorized scope
  if same key and different fingerprint:
      reject conflict
  if same key and same fingerprint:
      return stored result after ending transaction

  obtain authoritative time after entering the protected decision section
  ensure current term and due boundary are resolved consistently
  validate expectedTermId and applicable policy

  if same cancellation intent is already scheduled:
      store mapping from new key to existing result
  else:
      verify now < cancellation_cutoff_at
      disable renewal for the target boundary
      set effectiveAt and accessEndsAt from the accepted term
      advance generation and version
      write cancellation history and audit evidence
      write outbox command if external coordination is needed
      store idempotency result
COMMIT

return committed result
```

The time captured inside the protected section is the logical decision timestamp; it becomes proof of acceptance only if the transaction commits. It does not necessarily match when the response reaches the browser. Choose a clock source with appropriate semantics, and do not assume every database time function returns the latest time after waiting on a lock.

Once at a period boundary, stop using the old `period_end` to promise blocking a renewal that may already be established. The service must resolve overdue boundaries through the orchestration mechanism first, then apply policy to the proper term. If the request context is stale, return a clear status or conflict; never silently retarget the intent to another period without the user knowing.

### 7.3. Renewal must participate in the same protocol

The renewal flow must lock or verify the same subscription version, validate the due period and current cancellation decision before creating the next period's obligation. The obligation and related outbox commands must be written atomically per the data model.

Under the example policy, the scheduler does not create the next period's billing obligation prior to cutoff. If cancellation was accepted before cutoff, the scheduler must observe that decision and avoid creating the blocked obligation.

If renewal was validly established before a cancellation request arrives, handle cancellation under the new state and corresponding policy. Never delete obligation history or forge acceptance timestamps to pretend the request arrived before the deadline.

Never hold a database transaction locking the subscription across a network call to a provider. Persist the decision durably first, then handle external effects using retryable and reconcilable mechanisms.

## 8. Idempotency for cancellation requests

### 8.1. Key scope and payload

A reference scope:

```text
(tenant_id, authenticated_subject_id, operation_type, idempotency_key)
```

The fingerprint is computed over normalized business fields, including subscription, cancellation mode, target period, and decision-affecting options. Reusing the same key while changing `END_OF_PERIOD` to `IMMEDIATE` must be treated as a conflict, not an equivalent retry.

A unique constraint or equivalent mechanism at the authoritative store must prevent two concurrent requests from claiming the same key. An unprotected `SELECT-not-found -> INSERT` flow still has a race condition.

### 8.2. Retrying across a period boundary

Suppose cancellation was accepted on Dec 20 and the response was lost. The client retries with the same key on Jan 02, after the target period has ended.

After verifying permissions and matching fingerprints, the system must return the original operation's result or reference. Do not apply cancellation again to the current period, do not trigger another refund, and do not reject merely because `expectedTermId` in the retry is now old.

This explains the order in the pseudocode: look up already-processed operations before enforcing timing checks meant for new requests. Retrieving the result must still verify current permissions; a key must not become an authorization bypass after the caller's access has been revoked.

### 8.3. Different keys with the same intent

A user may click cancel twice, or two devices may send two different keys. If the subscription already has that exact cancellation intent scheduled, the API may return the same scheduled outcome rather than creating an additional business effect.

For derived operations such as refunds, enforce a separate business lock keyed by the refunded obligation and refund event. Endpoint idempotency on cancellation alone is insufficient to stop a worker from refunding multiple times via messages with different keys.

Do not add a constraint like "a subscription can only be canceled once in its lifetime". Users can validly withdraw a cancellation and request a new one later. Identify decisions by generation, term, and operation type per the product model.

Key retention must match the committed retry window. When keys expire, cancellation request history and business locks must still suffice so old requests cannot produce out-of-policy effects.

## 9. Provider coordination and asynchronous events

### 9.1. Local transactions do not span network calls

A local transaction cannot roll back a charge that a provider has already successfully collected. Therefore separate:

```text
Local decision committed
    -> External command emitted
    -> Provider processes
    -> Result verified
    -> Local state reconciled
```

An outbox guarantees the decision and command intent are saved in the same transaction. It does not guarantee exactly-once message delivery. Consumers must deduplicate, and commands to the provider should use stable operation keys if the external protocol supports them.

If the provider is authoritative for the billing schedule, a local `renewal_enabled = false` does not prove external billing has stopped. The system needs confirmation and recovery workflows; the UI must distinguish a received request from a confirmed result when that difference affects commitments.

### 9.2. Queued renewal commands

A worker may hold a renewal message created before the cancellation decision. Before executing, it must check the period, version or generation, and the status of the related obligation.

However, merely "re-checking the cancel flag and then calling the charge API" still leaves a race window: a cancellation could be accepted between the check and the network call. Define the point at which an obligation or charge command is considered committed/established, and have cancellation participate in the same arbitration before that point.

One pattern is persisting conditional dispatch state inside the synchronized processing block. Past the point of commitment, if the command may already be in flight externally, the system must treat it as in-progress or unknown and apply separate cancellation/refund rules. Never promise that a local flag can recall every outbound network request.

In models where the provider auto-renews independently, understand and verify the integration protocol's guarantees. Never infer guarantees simply because an internal API returned success.

### 9.3. Charge timeout does not mean uncharged

When a charge command times out, at least two possibilities exist:

- The provider never executed it.
- The provider executed it, but the response was lost.

Do not issue a new charge command with a different key "just to be sure", and do not immediately claim everything is refunded merely because the client just requested cancellation. Use the original operation key, query or wait for an authoritative result, and then decide per policy.

Cancellation can prevent future renewals while a current obligation remains in an undetermined state. Present the status clearly to the user and retain correlation IDs for investigation.

### 9.4. Duplicate and out-of-order events

Example:

```text
1. An old activation event is generated.
2. The system accepts cancellation.
3. The old activation event is delivered afterward.
```

If the consumer sets `ACTIVE` simply because the message arrived later, it will resurrect a canceled subscription.

Consumers must:

- Authenticate the event source and verify tenant, subscription, term, or matching obligation.
- Prevent replay using a stable event identifier.
- Check state transitions and relevant decision generation.
- Use source versioning when the source genuinely guarantees per-object ordering.
- If ordering metadata is insufficient, reconcile against authoritative state rather than guessing by arrival time.

A valid signature proves the message came from a source holding the matching key; it does not prove the message is fresh or authorized to overturn current decisions. A unique event ID is likewise not automatically a sequence number.

## 10. Access rights at cancellation time

### 10.1. Do not rely solely on a termination worker

Workers can lag due to queues, outages, or retries. If access checks only look at `service_status = ACTIVE`, users can continue using the service past `access_end_at` before the worker updates status.

Access decisions must evaluate both status and validity interval:

```text
authorized_for_resource
AND service_state_allows_access
AND entitlement_start_at <= authoritative_now
AND authoritative_now < access_end_at
```

This expression is illustrative. Unlimited entitlements or overlapping entitlements must be modeled explicitly rather than assigning an arbitrary infinite timestamp to bypass rules.

End-of-period cancellation must preserve access until the end boundary. Immediately revoking tokens or blocking all requests on the day a user schedules cancellation strips already-granted entitlement.

### 10.2. Tokens and caches also carry time constraints

If tokens embed subscription entitlements valid for days, immediate cancellation may not take effect in time. Design options include online status checks, revocable entitlement versions, or short-lived tokens combined with appropriate checks.

For end-of-period entitlements, subscription-scoped token lifetimes must be capped by the corresponding entitlement boundary. However, capping token lifetime at period end does not solve an earlier immediate cancellation; additional mechanisms are needed if the product promises faster revocation.

If caches are used, define maximum revocation lag and invalidation mechanisms. A "stop immediately" guarantee cannot be enforced with stale entitlement caches whose TTL is uncontrolled.

### 10.3. Work started before cancellation time

A report started before `access_end_at` but completing afterward requires explicit rules:

- Is work that was already authorized allowed to finish?
- Is starting new work after the cancellation boundary allowed?
- Until when can outputs be downloaded?
- Under what conditions is incurred usage billed?

Do not assume cancellation must simultaneously delete data, kill all tasks, and refund all fees. Those actions may relate, but each requires distinct decisions and permissions.

## 11. Withdrawal, plan changes, and refunds

### 11.1. Withdrawing a cancellation does not grant a free period

Under the example policy, withdrawing an end-of-period cancellation before it takes effect only re-enables renewal intent for the still-valid boundary. It does not push `period_end` out by an extra month and does not re-grant trial offers.

This flow also requires object-level authorization, idempotency, state checks, and incrementing generation. If withdrawal races with the termination timer, only one transition may win under the chosen arbitration mechanism.

After cancellation takes effect, re-subscribing or restoring requires an explicit business flow. Never let a withdrawal endpoint reopen an old plan for free merely because history once contained a cancellation request.

### 11.2. Plan changes must not overwrite cancellation decisions

A plan upgrade or downgrade running concurrently with cancellation can clobber `renewal_enabled = false` if the backend saves the entire entity from a stale snapshot.

Define the relationships clearly:

- Does the new plan apply in the current period or only from the next period?
- Is a plan change allowed to withdraw cancellation, or does that require a separate decision?
- Which version governs access and pricing for the remainder of the period?
- If the next period is already canceled, is a scheduled plan change still meaningful?

Version checks or shared locking on subscription state expose conflicts. Never re-enable renewal merely because the user updated another field.

### 11.3. Refunds are a separate, bounded business operation

If policy permits prorated refunds for unused time, lock down the calculation timestamp, precision, rounding method, refundable fee portion, and payment basis. Never use client-supplied `effectiveAt` to calculate unused time.

Every refund must reference the original charge, carry proper authorization, use a deduplicating operation key, and respect total refund caps. Calling cancel repeatedly or toggling modes must never grant extra refund eligibility.

Do not assume every monthly period is exactly 30 days when computing used portions. Use actual period intervals and product rules. Representations in local calendar time must account for timezones and daylight-saving transitions where applicable, rather than arbitrarily adding fixed second counts.

## 12. Auditing and recovery when timestamps mismatch

A useful history must link:

```text
subscription_id + tenant_id + target_term_id
cancellation_id + mode + generation
received_at + accepted_at + effective_at
cutoff_at + policy_version
actor_id + authorization/approval reference
previous_version + resulting_version
idempotency operation reference
billing obligation + external command/event reference
```

Traceability does not require logging secret tokens or sensitive payment data. History-reading endpoints must also enforce object-level authorization.

Signals worth reconciling include:

- A policy-prohibited renewal obligation exists after cancellation was accepted for that boundary.
- A subscription is canceled locally while the external system still keeps renewal active.
- Access extends past the end boundary without a valid new entitlement.
- End-of-period cancellation stripped access before the deadline.
- An old timer acted after a withdrawal or new subscription.
- Multiple refunds reference the same charge and exceed the cap.
- An undetermined state persists beyond the defined recovery SLA.

When reconciling across multiple sources, consider propagation lag and observation windows. An undelivered message may warrant an awaiting-evidence state, but must not wait indefinitely without an owner.

If compensatory entitlement or refunds are needed due to a bug, record a compensating action with a reason and incident reference. Never rewrite `accepted_at` or delete charge history to pretend a race never occurred. Recovery tools also need idempotency and authorization checks so retries do not double-compensate.

## 13. Logic-attack test scenarios

The table below is a test design for this lesson, not execution results on a specific system. Expected outcomes reflect the example policy: cutoff equals period end, cancellation accepted before cutoff blocks that renewal, and refunds are not automatic.

| Scenario | How to set up | Guarantee to verify |
| --- | --- | --- |
| Cancel someone else's resource | Swap subscription ID or tenant | Rejected; target schedule and access unchanged |
| Tamper with timestamps | Send arbitrary `acceptedAt`, `effectiveAt`, `periodEnd` | Ignored for policy decisions |
| Bypass approval | Send internal flags or call admin paths directly | Unauthorized/unapproved actions rejected |
| Cancel before cutoff | Fix decision time earlier than cutoff | Prohibited renewal obligation not created; access kept to period end |
| Cancel exactly at cutoff | Set decision time equal to cutoff | Handled per boundary rule; never backdated as pre-cutoff |
| Lock wait crossing cutoff | Received before deadline but decided after deadline | Enforces chosen `accepted_at` or durable-ingress guarantee accurately |
| Cancel racing renewal | Synchronize both flows at decision step | Outcomes strictly consistent with arbitration order and policy |
| Retry after lost response | Commit cancel then drop response | Same key returns original action; no repeated effect |
| Retry after period rollover | Replay old key after new period appears | Does not cancel new period or issue another refund |
| Same key, different mode | Change end-of-period to immediate with same key | Conflict reported; intent not silently altered |
| Different keys, same intent | Send two equivalent cancel requests concurrently | No duplicate side effects or refunds |
| Withdraw then new cancel | Trigger old-generation timer after new generation | Old timer does not affect new decision |
| Late activation callback | Deliver stale event after effective cancel | Does not reopen access or renew |
| Charge command timeout | Provider processes but drops response | Retains unknown state, reconciles via original key, no ad-hoc recharge |
| Delayed termination worker | Pause worker past `access_end_at` | Access checks still block right at boundary |
| Stale cache or token | Use credentials issued prior to immediate cancel | Revoked per design guarantees with verified lag |
| Concurrent plan change and cancel | Two flows read the same stale version | Cancel decision not lost; conflict handled cleanly |
| Replayed refund | Replay refund message post-cancellation | Total refunded never exceeds cap; no duplicate effect |

Time-based tests should use a controllable clock rather than waiting until midnight or using `sleep` hoping to hit boundaries. Concurrency tests require synchronization barriers so threads genuinely overlap at the decision point rather than running API calls sequentially.

For transactions, locks, and unique constraints, run integration tests against a real database engine. For external systems, simulate processed-but-lost-response, duplicate, late, and out-of-order events. After each case, verify the response, subscription state, access rights, billing obligations, cancellation history, and side effects.

## 14. Applied exercise and design criteria

A subscription has a period from `2026-12-01T00:00:00Z` to `2027-01-01T00:00:00Z`, with renewal enabled. Policy follows the exact assumptions in Section 3.

Consider each scenario independently:

1. End-of-period cancellation is accepted at `2026-12-31T23:59:59Z`; the renewal worker runs at `2027-01-01T00:00:01Z`.
2. Request is received before period end but waits on a lock, getting evaluated at `2027-01-01T00:00:01Z`.
3. Cancellation was accepted on Dec 20; client retries with the same key on Jan 02.
4. Generation 4 cancellation is withdrawn by generation 5; a generation 4 timer is delivered afterward.
5. Provider executed the charge command, the app timed out, and then received an immediate cancellation request.

For scenario 1, the cancellation decision must block the renewal obligation at the designated boundary, while the old period's access ends exactly at `2027-01-01T00:00:00Z` even though the worker runs late.

For scenario 2, the example policy uses acceptance time, so receipt time must not be treated as pre-cutoff acceptance. The service must resolve the period boundary first and return a result matching the true state, while investigating if lock wait times indicate an operational issue. If a product commits to receipt-time evaluation, it must use a different ingestion and arbitration design as noted in Section 3.

For scenario 3, the retry returns the Dec 20 operation's result or reference after authorization checks, without creating a cancellation for a different period. For scenario 4, the old timer becomes a no-op and must not terminate the subscription based on a withdrawn decision.

For scenario 5, immediate cancellation does not prove the charge failed. Verify the obligation and outcome via the original operation key, then handle access rights, future renewals, and refund eligibility under their separate rules.

A design can be evaluated through this chain of questions:

```text
Who is allowed to cancel this object?
    -> Under which mode and policy version?
    -> Which timestamp determines timeliness?
    -> Which period or obligation is actually blocked?
    -> Where are cancellation and renewal arbitrated?
    -> How are retries, stale timers, and callbacks identified?
    -> By what mechanism does access expire?
    -> How are undetermined external outcomes recovered?
```

The answers must align consistently across APIs, databases, schedulers, billing systems, and access enforcement points. Whenever any entry point can alter timestamps or state while bypassing the same rules, the cancellation flow remains exploitable even if the UI displays success.

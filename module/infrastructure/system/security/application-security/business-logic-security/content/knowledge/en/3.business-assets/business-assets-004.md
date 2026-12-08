# Subscriptions and Service Access

## 1. Why Are Subscriptions Business Assets That Must Be Protected?

A system selling software as a service does not just protect data and payment funds. It must also protect **the right to use the service**: who can use which features, in which organization, for how long, and under what limits.

If a caller can change one field to turn a free plan into a paid plan, extend an expiration date, or add members beyond purchased seats, they have captured a valuable asset even without directly withdrawing money from the system.

In the **Business Assets** chapter, subscriptions and service access must be viewed as entitlements with a lifecycle:

- Created from a valid basis: payment, trial, contract, or exceptional approval.
- Carrying a clear beneficiary and scope.
- Having start times, end times, and change policies.
- Having usage limits such as seats, call counts, or concurrent tasks.
- Capable of being revoked or replaced according to rules.
- Enforced where effects are produced, not merely in the UI.

Typical risks include off-policy free usage, escalation to premium features, cross-organization sharing, exceeding seat limits, resetting quotas, and retaining access past expiration.

This lesson presents a payment-provider-agnostic model. Plans, numbers, and policies below are all learning examples.

## 2. Separating Four Concepts Easily Merged into One

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Subscription** | Which service delivery agreement is being managed? | Organization Alpha subscribes to the Team plan per period. |
| **Billing/payment** | What are the payment obligations and collection results? | The period's invoice has confirmed payment collection. |
| **Entitlement** | Which features/limits is the subject entitled to over which window? | Alpha can export reports and use up to 10 seats until period end. |
| **Authorization** | Is the actor permitted to perform this action on this object? | Current member of Alpha may export reports belonging to Alpha. |

These four concepts are related, not equivalent:

- An existing subscription does not prove active entitlements exist.
- A successful payment does not prove those funds belong to the right tenant or current period.
- A tenant holding an entitlement does not mean every user may access all of that tenant's data.
- An administrator authorized to purchase plans is not implicitly authorized to read sensitive reports.
- A subscription may validly grant entitlements without immediate per-period collection if backed by a trial, invoiced contract, or approved exception.

Therefore, `subscription.status == ACTIVE` should not be used as the sole answer for all access decisions.

### Running Example

A report management service has:

- Free plan: basic features.
- Team plan: report export, up to 10 seats, and 100,000 processing units per entitlement period.
- A 7-day trial for eligible subjects per policy.
- Plan purchase permission belongs to billing admins; inviting members and reading/exporting data are checked separately.
- Cancel at period end keeps granted entitlements until the end timestamp without automatically granting the next period.
- Plan upgrades take effect only when meeting payment or approval conditions enforced by the server.

“Processing unit” and “entitlement period” must have dedicated definitions. Do not assume one request always equals one unit or that a period always starts when the client clicks buy.

## 3. Inventorying Assets and Authoritative Sources

### 3.1. Data Carrying Business Value

| Asset | What Must Be Kept Accurate | Risk If Manipulated |
| --- | --- | --- |
| Plan and pricing catalog | Features, price, currency, units, and policy version. | Buying a high tier at the wrong price or self-assigning features. |
| Subscription | Owning organization, plan, change schedule, relevant periods. | Shifting entitlements to another organization. |
| Invoices and payments | Amount, currency, payer, line items, and authoritative result. | Reusing another transaction as proof to unlock access. |
| Entitlement grant | Grant source, subject, features, limits, window, and validity. | Using features beyond the granted basis. |
| Seat counts | Purchased seats and seats currently occupied per policy. | Adding users past the limit. |
| Usage ledger | Consumed/reserved amount in the exact period and resource type. | Exceeding quota or resetting counters. |
| Trials and promotions | Eligibility, beneficiary, redemption count, and scope. | Creating infinite free-trial loops. |
| Admin exceptions | Approver, reason, scope, and expiration date. | Premium access persisting indefinitely without basis. |

An entitlement grant record is often called an **entitlement grant**. It does not have to be a single row containing every feature; it can be represented across multiple records or a controlled projection. Either way, the system must be able to explain why current access exists.

### 3.2. Each Type of Truth Has Its Own Source

- Server-side catalog and policies determine which plans exist and which prices/limits are accepted.
- Authentication and membership determine who the actor is and which organization they belong to.
- Billing data reconciled against an authoritative party determines which obligations have been paid.
- Grant policies translate those bases into service usage entitlements.
- Access enforcement components read relevant entitlements and check object permissions.
- Authoritative usage ledgers determine whether budget remains to accept a consuming task.

The client may propose `planId` or request cancellation. The client must not self-assert `paid=true`, `seatLimit`, `validUntil`, or beneficiary `tenantId` without server verification.

Data stored in the database must also have its provenance considered. An `isPremium` column once bound straight from JSON does not become trusted evidence merely by being saved.

## 4. An Entitlement Model Sufficient for Decision-Making

A conceptual model:

```text
EntitlementGrant
  id
  beneficiaryTenantId
  featureOrResource
  validFrom
  validUntil
  limitDefinition
  sourceType
  sourceReference
  sourceRevision
  policyVersion
  revocationState
```

Meaning of each part:

- **Beneficiary:** the party receiving the entitlement, distinct from the actor performing payment if purchasing on someone else's behalf is supported.
- **Feature/resource:** which feature access or resource budget is granted.
- **Validity interval:** server-established effective window.
- **Limit definition:** seats, processing units, concurrent tasks, or other calculation rules.
- **Source:** invoice/line item, trial, contract, or approval that created the right.
- **Revision/policy:** version basis to explain updates and handle stale messages.
- **Revocation:** policy-based revocation state, not merely inferred from expiration date.

Not every system needs to store these exact fields. This is the checklist of questions the data model must be able to answer.

### 4.1. Half-Open Validity Intervals

Validity intervals can be defined as `[validFrom, validUntil)`:

```text
validFrom <= trustedNow < validUntil
```

Accordingly, right at `validUntil`, the entitlement is no longer valid. This representation gives adjacent periods crisp boundaries.

Time zones and time sources must be unified. If a contract relies on local calendar dates, convert start/end dates into concrete instants per policy before enforcement. Never use client-supplied clocks or dates as the basis.

### 4.2. Coexisting Entitlements Do Not Always Add Together

A tenant may simultaneously hold a base plan, a trial, a main subscription, and add-ons. Combination rules must be defined:

- Features may be the union of active grants.
- Seat counts may be the base plan plus purchased add-ons.
- Two records describing the same transaction must not be added twice.
- Mutually exclusive tiers may use precedence rules rather than summing quotas.
- Revoking an add-on does not necessarily revoke the entire base plan.

Do not use `MAX(validUntil)` or sum every `limit` and treat that as a complete policy. Results depend on entitlement type and grant source.

## 5. Invariants Protecting Subscriptions and Service Access

The following invariants illustrate turning assets into testable requirements:

```text
I1. Every access decision binds the exact actor, tenant, action, and resource.

I2. Only grants with a valid source and active validity
    participate in current entitlement decisions.

I3. Reprocessing an event or transaction
    creates no extra entitlement beyond its business meaning.

I4. Time-bounded entitlements cannot be extended from client data
    or by replaying stale messages.

I5. Active seats + reserved invitation seats
    <= effective seat limit, in models counting both.

I6. Consumed + reserved budget + new request
    <= quota for the exact resource and period, before accepting a task.

I7. Cancel at period end does not auto-create entitlements for the next period.

I8. Every grant addition, limit change, or revocation
    has appropriate basis and audit trail.
```

I5 requires transition rules for downgrades. If an organization currently has 10 members and downgrades to a 5-seat plan, you cannot keep all 10 seats while claiming a hard limit of 5 applies unconditionally right away. You can schedule the downgrade after user reduction, reject the operation, or define a controlled over-limit state. The decision must be explicit.

Similarly, I6 applies according to the committed quota type. Overage-billing systems may allow exceeding a soft threshold, yet still require hard caps or separate approval mechanisms per policy.

## 6. Commercial Lifecycle and Access Validity Are Two Separate Axes

A subscription may have commercial states like pending activation, trial, active service, renewal issue, or ended. Yet a single status flag rarely captures granted durations, cancellation schedules, payment arrears, and per-feature entitlements.

| Scenario | Basis to Evaluate | Access Under Illustrative Policy |
| --- | --- | --- |
| Checkout created, no payment/trial basis yet | Purchase intent only. | Paid access not yet granted. |
| Active trial | Valid trial, not expired or revoked. | Access features allowed by trial. |
| Current period paid | Grant for exact tenant, exact period, still valid. | Access features per grant; still enforce authorization. |
| Cancel at period end requested | Current grant and end timestamp. | Retain access until expiration; no auto-renewal. |
| Renewal failed before current period ends | Already-granted right for current period. | Do not revoke early by default unless policy requires. |
| Period ended, in grace period | Policy-permitted grace window. | Grant only defined grace features and duration. |
| Both period and grace ended | No accepted grants remain. | Downgrade to basic access or deny corresponding features. |
| Refund, dispute, or exceptional revocation | Revocation policy and authoritative events. | Handle per specific rules; do not guess from a generic label. |

### 6.1. Cancel at Period End Differs from Immediate Cancellation

Cancel at period end usually modifies service continuation scheduling:

```text
cancelAtPeriodEnd = true
currentGrant.validUntil = previously established end timestamp
```

Do not set `validUntil = now` if the user is entitled to use the remainder of the purchased period.

Conversely, immediate cancellation or revocation for another reason requires dedicated permissions and policies. Whether a refund occurs is a related decision, not automatically implied merely because access ended.

### 6.2. Grace Periods Must Have an Anchor

Grace periods do not mean “add a few days whenever a payment failure arrives”.

A policy can define:

```text
graceStart = timestamp when the eligible period ended
graceEnd = graceStart + policy-permitted grace duration
```

Payment retries or duplicate failure notifications must not reset this anchor. Otherwise, callers or integration failure loops could preserve free access indefinitely.

You must also define whether grace applies to all features or only a subset. Reading data, creating resource-heavy jobs, and changing configuration may carry different policies.

## 7. From Purchase Intent to Entitlement Grant

A safe flow never lets the client self-declare payment completion:

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Business API
    participant B as Payment Provider
    participant W as Outcome Handler
    participant E as Entitlement Store

    U->>A: Select plan and request purchase
    A->>A: Check billing admin, tenant, catalog, and eligibility
    A->>B: Create transaction tagged with business ID
    B-->>U: Display outcome to user
    B->>W: Notify outcome
    W->>W: Verify source and match transaction
    W->>E: Update basis and grant in transaction
    U->>A: Request feature usage
    A->>E: Read active entitlement and check scope
```

Display outcomes shown to the user are not grant sources. Return URLs with `success=true`, “payment successful” screens, or browser requests can all be replayed or forged.

### 7.1. What the Server Must Reconcile

After verifying a message per the integration mechanism, still confirm:

- The message belongs to the accepted integration account/environment.
- The payment or invoice ID matches a validly created/recorded business transaction.
- The transaction belongs to the right payer and beneficiary tenant per server-managed mapping.
- Line items, currency, amount, and status meet established rules.
- Service delivery window and granted entitlement type match the agreement.
- No authoritative revocation or change renders the outcome inapplicable as before.

Never rely solely on a client-controlled metadata field to decide which tenant receives entitlements. Link to a business record of controlled origin.

Adjustments such as taxes, discounts, or processing fees must be reconciled per the chosen model. Do not arbitrarily compare net settled cash after fees against a list price and treat that as the entire check.

### 7.2. Source Verification Does Not Replace Business Checks

A webhook with a valid signature proves something about source and integrity per its configured mechanism. It does not by itself prove:

- This payment belongs to the tenant requesting access.
- The payment is sufficient to grant that exact feature.
- The event has not already been processed.
- The event belongs to the current period.
- The status in the message has not been superseded by newer information.

Likewise, an internal service must not arbitrarily grant entitlements just because a request traversed an internal network. Verify service identity, grantable scope, and business basis.

## 8. Renewals, Duplicate Events, and Out-of-Order Events

### 8.1. Renewals Must Be Based on the Purchased Period

Dangerous pattern:

```text
On payment_succeeded:
    validUntil = validUntil + one month
```

If the same message arrives twice, the system may grant an unpurchased period. If it arrives late, adding to the current timestamp can also drift the schedule.

Better formulation:

```text
Identify authoritative transaction/line item.
Identify the service interval that transaction pays for.
Create or update the corresponding entitlement under a stable business ID.
Reprocessing the same basis creates no additional time or quota.
```

For example, an invoice paying for 01/02 to 01/03 is confirmed on 03/02. Under the chosen policy, entitlement can be restored for the remainder through 01/03. Do not turn it into a new month starting from 03/02.

Calendar months do not always equal 30 days. Start/end boundaries must originate from the agreement and system calendar policy, not a convenient day-count addition.

### 8.2. Deduplication at Two Levels

Two kinds of keys may be needed:

| Level | Identifier Example | Role |
| --- | --- | --- |
| Message | Integration account + source event ID. | Avoid reapplying the same message. |
| Business effect | Grant source + invoice line + beneficiary + relevant entitlement type/period. | Avoid granting twice when distinct events describe one transaction. |

Exact keys depend on the model. An invoice with multiple valid lines must not be mistakenly merged into one grant; conversely, multiple messages for the same line must not multiply entitlements.

Recording message processing, updating the basis, and granting entitlement need an appropriate transaction boundary. Marking “processed” first and granting in an unprotected step can lose entitlements if the process crashes between steps.

If queuing messages first for later processing, ensure durable persistence and retry paths. Receiving a message does not mean granting has finished.

### 8.3. Do Not Use Arrival Order as Business Order

Example:

1. The system already received a change effectively ending the subscription.
2. Later, an old payment message is redelivered.
3. The handler sets `ACTIVE` and adds duration as a new event.

Result: the terminated subscription is erroneously reactivated.

This can be handled using trusted source revisions, re-querying authoritative state, or deriving entitlements from periodic business facts. The chosen approach must match the integration contract.

Timestamps inside payloads do not automatically establish a trusted total order. Do not mechanically discard all “old” events if they remain valid facts to record, such as payment of a prior invoice; what must be prevented is corrupting current access.

## 9. Upgrades, Downgrades, and Entitlement Changes

### 9.1. A Plan-Change Request Is Intent, Not a New Right

A client might send:

```json
{
  "targetPlanId": "team",
  "expectedSubscriptionVersion": 12
}
```

The server must determine:

- Whether the actor has permission to modify this tenant's subscription.
- Whether the target plan is selectable in this context.
- Price, seat count, and terms from the authoritative catalog/policy.
- Effective time: immediately, next period start, or post-approval.
- How old entitlements, used quota, and pending transactions are handled.
- Whether subscription version still matches what the user confirmed.

Never let the body write `seatLimit`, `featureFlags`, `paidThrough`, or payment status.

If the workflow requires approval for pricing or limit exceptions, approval must bind to the exact tenant, change contents, and version. Never reuse approval for a cheaper plan to apply a higher-value change.

### 9.2. Upgrading Is Not a Quota Reset Button

Suppose a tenant has used 80,000 units in a period with a 100,000 quota. After upgrading, the same period's quota is set to 200,000.

If the policy increases the period's total allowance, remaining budget may be:

```text
200,000 - 80,000 = 120,000
```

Resetting the counter to 0 would grant extra capacity beyond policy intent. A product may pick a different rule, but must explicitly model and test it.

Callers must not upgrade and downgrade repeatedly to regain one-time quotas, trials, or promotions.

### 9.3. Downgrades Must Handle Existing Obligations

Before lowering limits, consider used seats, running jobs, over-limit storage, and current-period entitlements.

Options include scheduling downgrade at period end, requiring usage reduction first, or transitioning to a defined restricted state. Do not silently delete data or kill running jobs merely because a plan field changed without corresponding policy.

A failed plan change must also not accidentally wipe out valid existing entitlements. State changes, grant updates, and basis recording must remain consistent per designed workflow.

## 10. Enforcing Service Entitlements Where Effects Occur

A report export request must pass both data authorization and feature entitlement:

```text
allowExport =
    actor is authenticated
    AND actor holds valid membership in tenant
    AND actor is permitted to export this specific report
    AND tenant holds active export entitlement
    AND no other policy restrictions apply
```

If report export consumes quota, accepting the task must also reserve budget atomically. Reading `remaining > 0` and creating a job in separate steps can let multiple requests exceed the limit together.

A Java sketch:

```java
// Architectural illustration; repositories/policies are not a specific library API.
ExportResult requestExport(
        Actor actor, UUID tenantId, UUID reportId, ExportCommand command) {

    return transaction.required(() -> {
        memberships.requireActive(actor.id(), tenantId);

        Report report = reports.loadInTenant(reportId, tenantId)
            .orElseThrow(NotFound::new);
        reportPolicy.requireCanExport(actor, report);

        EffectiveEntitlement entitlement = entitlements
            .requireFeature(tenantId, Feature.EXPORT, clock.instant());

        // Must reserve budget and create job under the same invariant protection.
        UsageReservation budget = usage.reserveForExport(
            tenantId, entitlement.usagePeriodId(),
            report, command.operationId()
        );

        ExportJob job = jobs.create(report, actor, entitlement, budget);
        outbox.appendExportRequested(job);
        return ExportResult.from(job);
    });
}
```

Key assumptions:

- `Actor` comes from authentication, not the body.
- Selected tenant is still checked against membership and objects.
- `requireFeature` uses entitlements with proper basis, validity, and revocation policies.
- `reserveForExport` coordinates idempotency, quota, and concurrency; the method name alone does not guarantee those.
- `operationId` identifies the operation per contract, not as proof of entitlement.
- Job, budget, and outbox are written within the designed transaction boundary.

If membership or entitlements can change concurrently, determine the guarantee level at job acceptance and execution time. Locking a job row does not automatically lock state in a separate entitlement service.

For long-running tasks, define clear rules: is checking entitlement at acceptance enough to finish, or must the worker re-check before a sensitive side effect? Retries must not spawn multiple jobs or multiple budget reservations for the same operation.

## 11. Seats and Quotas Are Assets Vulnerable to Exhaustion

### 11.1. Seat Count Is Not Only Completed Registrations

Define when a seat is occupied. In the example, pending invitations holding seats are also counted:

```text
activeSeats + reservedInvitationSeats <= effectiveSeatLimit
```

If two admins both see one seat left and each sends an invitation, a UI pre-check is insufficient.

A conditional update can illustrate reserving a seat:

```sql
UPDATE tenant_seat_usage
SET reserved_seats = reserved_seats + 1,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND active_seats + reserved_seats < :trusted_seat_limit;
```

The application must verify exactly one row updated and create the invitation in the same transaction. If creating the invitation fails, seat reservation must roll back. The usage row must be unique for the exact scope; counts must not be negative or NULL.

This example does not yet handle concurrent plan changes. If the effective limit can change, coordinate versioning/locks or transition policies with seat allocation rather than passing a stale previously read value.

Invitation lifecycles must also be clear:

- Accepting an invitation converts a reserved seat into an active seat without consuming an extra seat.
- Cancellation or expiration returns the hold exactly once.
- Never both accept and refund the same invitation concurrently.
- Resending an invitation email does not automatically extend the seat hold beyond policy.
- Inviting the same member multiple times must not create limit bypasses.

Define whether disabling membership frees a seat. “Cannot log in” and “no longer occupies a commercial seat” can be distinct states.

### 11.2. Quotas Need Stable Periods

A consumption record needs full scope, for example:

```text
tenantId
resourceType
usagePeriodId
operationId
reservedUnits
consumedUnits
status
```

Callers must not choose an old period with remaining balance or declare a new period to reset budget.

For tasks starting near period end and finishing in the next period, define policy for which period receives the usage. If budget was reserved in the prior period, retries must not silently switch to the current period and create a second reservation for the same task.

Quotas by invocation count, storage volume, and concurrent tasks have different refund rules:

- Consumed processing turns may not be refundable.
- Holds for jobs verified never to have caused effects may be released.
- Storage volume depends on existing data per measurement rules.
- Concurrency slots return when tasks terminate or are confirmed stopped.

Do not use a generic “decrement counter” function ignoring each resource type's lifecycle.

## 12. Trials, Promotions, and Exceptional Grants

### 12.1. A Trial Is a Basis-Backed Grant

A trial is more than setting `trialEndsAt = now + 7 days` when a user asks. Define:

- Trial beneficiary: account, customer, or organization.
- Trial scope: product, campaign, or policy version.
- Which traces determine prior trial usage.
- Granted features, limits, and duration.
- Behavior upon account deletion, email change, ownership transfer, or creating a new tenant.
- Handling multiple simultaneous activation requests.

If policy is one trial per customer while counters attach only to tenants, the same customer can create new tenants to claim again.

The system can enforce limits only on subjects it can distinguish. Unlinked multiple accounts may require additional verification or eligibility checks; a single IP is unreliable as a unique human identifier.

### 12.2. Prior Trial Usage Markers Must Remain Consistent

A business key can be:

```text
(eligibilitySubjectId, productId, trialCampaignId)
```

Claiming the trial and creating the grant must be protected together. Checking “not present” and then writing across two contending requests can create two trials.

Deleting operational records must not accidentally restore one-time entitlements unless policy permits. Marker retention and data deletion requests must be designed to match real product requirements.

Trials must also resist extension via retry: the same grant must not continually shift its end date.

### 12.3. Exceptions Must Have Scope and Expiration

Support may need to grant extra time or features. An exception should specify:

```text
beneficiary tenant
granted features/limits
validity window
reason and ticket reference
requester and approver per policy
approved content revision
```

An unexpiring `premiumOverride=true` flag easily turns into permanent forgotten access.

If an exception requires approval, modifying seats, tenant, or duration after approval must trigger corresponding re-approval rules. Support tools and batch jobs must also pass through controlled grant paths.

## 13. Tokens, Caches, and Changed Entitlements

### 13.1. Token Signatures Do Not Guarantee Fresh Entitlements

A token with a valid signature and `plan=TEAM` claim might have been issued before the tenant downgraded or lost access. Signatures verify source/integrity per token mechanisms; they do not make claims reflect current live state.

If storing entitlements in tokens or caches, define:

- Acceptable staleness tolerance.
- Access duration cannot exceed the granted entitlement boundary.
- How change/revocation events are handled.
- Whether entitlement versions detect stale tokens/caches.
- Which actions require checking the authoritative source.
- Behavior when fresh state cannot be fetched.

Caches read within their TTL must still check the grant's validity end timestamp. An unexpired cache entry must not permit feature usage past `validUntil`.

### 13.2. Immediate Revocation Is an Architectural Requirement

If policy tolerates entitlements remaining usable briefly after a change, state that bound explicitly and design caches/tokens accordingly.

If an action requires immediate revocation effect, event-driven cache invalidation or short-lived tokens alone may not suffice. A consistent check/mechanism meeting that requirement is needed where the effect is decided.

When the entitlement service fails, do not auto-create new grants or extend deadlines assuming “the customer probably paid”. The system may rely on already-verified still-valid bases within policy, reject actions lacking sufficient basis, or enter an appropriate pending state.

### 13.3. Every Surface Must Enforce the Same Policy

UI gating only controls display. Paid features might still be invoked via:

- Public APIs or legacy API versions.
- File downloads via URL.
- Background tasks.
- WebSockets or long-lived connections.
- Bulk imports/exports.
- Jobs created before the subscription changed.
- Internal tools and admin endpoints.

For instance, hiding a report download button is insufficient if an old download URL stays usable off-policy. Define lifetime and scope of download rights, plus whether those rights stay valid after subscription changes.

For long-lived connections, define re-check or termination rules upon changes; checking only at connection handshake allows access to persist longer than intended.

## 14. Common Abuse Sequences

| Action Sequence | Misplaced Trust | Required Protection |
| --- | --- | --- |
| Create checkout then call “success” callback yourself. | Trusting client-supplied outcome. | Reconcile authoritative outcome before granting. |
| Pay for cheap plan while sending high-tier metadata. | Trusting selection field over established transaction. | Server-side mapping of catalog, transaction lines, and grant types. |
| Use tenant A's invoice to unlock tenant B. | Missing beneficiary binding. | Bind transaction to tenant and check modification authority. |
| Replay payment succeeded notification. | Adding one period per message. | Deduplicate messages and effects by business grant source. |
| Deliver stale event after termination. | Assigning state by arrival order. | Handle revisions/periods and authoritative state. |
| Upgrade–downgrade to reset budget. | Quota as a counter tied to current plan label. | Period-bound usage ledger; policy-based entitlement transitions. |
| Retry trial repeatedly to shift end date. | Each request creates a new trial. | One-time claim per subject/scope and stable grant. |
| Invite users concurrently. | Every request reads one remaining seat. | Atomic seat reservation, including pending holds. |
| Use old token after revocation. | Treating stale claims as live state. | Freshness contracts and suitable check/revocation mechanisms. |
| Use legacy endpoint or background job. | Checking entitlements only in new UI/API. | Same policy at all effect-producing points. |

These cases do not require malformed payloads. Many sequences use strictly valid requests in an order or data relationship the design failed to guard.

## 15. Testing by Lifecycle and Effects

Do not only check whether endpoints return success or denial. Observe grants, entitlement periods, memberships, seat counts, usage, jobs, and related events.

### 15.1. Core Test Matrix

| Scenario | Outcome to Prove |
| --- | --- |
| Non-billing user changes plan. | No subscription change, transaction, or unauthorized grant created. |
| Tenant A billing admin uses tenant B's subscription ID. | Cannot mutate B's subscription. |
| Tenant has paid plan but actor lacks permission to read report. | Feature entitlement does not bypass data authorization. |
| Client sends arbitrary price, expiry, or seat count. | Cannot control server-managed facts. |
| Unpaid checkout with return URL claiming success. | No paid entitlement granted off-policy. |
| Valid webhook not matching transaction. | No grant for wrong tenant/plan/period. |
| Same event delivered multiple times. | Does not multiply duration, seats, or quota. |
| Two events with different IDs describing one grant basis. | Does not create two business effects for the same basis. |
| Crash between writing basis and creating grant. | Retry/rollback neither loses nor duplicates entitlement. |
| Stale event arrives after revocation/termination. | Does not wrongly restore current entitlement. |
| Cancel at period end. | Usable until defined boundary; no auto-created next period. |
| Renewal fails and retries repeat. | Does not extend grace period infinitely. |
| Upgrade after consuming quota. | Consumed portion handled per policy, not auto-reset. |
| Downgrade when active seats exceed new limit. | Follows defined transition rules; no undefined state. |
| Two invitations contend for the last seat. | Active plus reserved seats do not exceed effective limit. |
| Invitation acceptance contends with expiration. | Only one valid transition; never both consume and refund seat. |
| Concurrent trial or after changing linked account. | Cannot exceed trial entitlement per server-verifiable subject. |
| Stale cache/token after entitlement change. | Effective staleness obeys published contract. |
| Retry job into the next period. | Does not duplicate jobs or shift the same operation's budget wrongly. |
| Call legacy API, worker, or long-lived connection. | No bypasses around service gating. |

### 15.2. Testing Time Boundaries

Use a controllable clock in the test suite to verify:

```text
just before validFrom
exactly at validFrom
just before validUntil
exactly at validUntil
just after graceEnd
```

If rules use half-open intervals, at `validUntil` entitlement has ended. Tests should also cover varying month lengths, product time zones, and late payments. Do not wait for real wall-clock days to confirm these behaviors.

### 15.3. Concurrency and Recovery Testing

Synchronize two threads to contend for the same seat or quota portion. Verify post-commit data preserves invariants; mock repositories do not prove correctness of locks, constraints, and isolation.

Simulate process crashes after receiving payment outcomes but before updating grants. After retry or reconciliation, the system must converge on the right entitlement without duplicate grants.

Tests must distinguish “insufficient basis to grant” from “payment operation definitively failed”. Timeouts can leave outcomes unknown; never auto-create new transactions or new entitlements to mask that uncertainty.

## 16. Audit Trail and Entitlement Reconciliation

A critical access decision should be explainable via:

```text
actorId, tenantId, action, resourceId
grantIds / effectiveEntitlementVersion
sourceReference, usagePeriodId
decision, reasonCode, serverTimestamp
operationId, correlationId
```

Logging the entire list for every request is not always necessary; choose based on audit needs, cost, and sensitivity. Avoid logging unnecessary payment details or tokens.

Periodic or anomaly-triggered reconciliation can look for:

- Valid payment/contract bases missing corresponding grants.
- Grants lacking an accepted basis.
- Duplicate grants from the same source multiplying quota.
- Expired entitlements still allowed by enforcement points.
- Seats or budgets diverging from operation ledgers.
- Recorded commercial changes not yet reflected in entitlement projections.

Reconciliation must rely on validity policies and authoritative sources, not merely comparing an `ACTIVE` label between two systems. It supports detecting and repairing discrepancies; it does not replace live checks when accepting actions.

## 17. Applied Exercise

An application has columns `plan`, `isPremium`, `expiresAt`, and `memberCount`. The payment handler always adds 30 days to `expiresAt`. Canceling a plan only hides the upgrade button. Invitations only check `memberCount < seatLimit` before sending email. Every upgrade resets used calls to 0.

Redesign on paper:

1. Identify which data represents the subscription agreement, payment basis, and entitlements.
2. Write three invariants for duration, seat counts, and quotas.
3. Define a business key preventing duplicate grants from the same transaction line.
4. Describe how cancel at period end differs from immediate cancellation.
5. Handle two invitations contending for one remaining seat.
6. Decide how consumed quota transfers during an upgrade.
7. Write one test for late webhooks and one test for tokens holding stale entitlements.

Signs of a clear design:

- Can answer “why is this tenant entitled to use this feature at this moment?”.
- Does not rely on request bodies, checkout screens, or a single premium flag as proof.
- Retries do not multiply duration, budget, or seats.
- All effect-producing paths check proper permissions and scope.
- Entitlement changes have defined effective timestamps and stale-data handling.

## 18. Key Takeaways

A subscription is an agreement; payment is a basis; an entitlement is the granted service scope; authorization decides what an actor can do on specific data. Keeping these four concepts distinct prevents misgranting access merely because of a convenient status or message.

Protecting subscription assets requires tightly linking **grant source, beneficiary, features, validity window, and usage limits**. Renewals, plan changes, trials, member invitations, and background processing must preserve that link across duplicate requests, late events, and concurrent processing.

# Plan eligibility — Conditions for subscribing and switching plans

## 1. Purpose and scope

In the **Subscription Rules** chapter of the business logic security module, **plan eligibility** is the set of conditions determining whether a principal is permitted to perform an action on a subscription plan. The action may be a new subscription, starting a trial, upgrading, downgrading, renewing, or reactivating a subscription.

Merely existing in the database, appearing on a pricing page, or being accepted by a payment provider does not mean every customer is allowed to use a plan. If the backend only accepts `planId` and creates a subscription, callers can pick internal plans, reuse new-customer promotions, or jump straight to activation to bypass approvals.

This lesson uses a hypothetical SaaS product to explain how to protect these rules. Plan names, quantity thresholds, and conditions below are illustrative policies, not universal requirements for all products or legal regulations.

After this lesson, you will be able to:

- Distinguish billing account management permissions from plan eligibility conditions.
- Model rules by principal, action, plan revision, and execution time.
- Prevent parameter tampering, promotion reuse, stale decision reuse, and concurrent race requests.
- Combine transactions, idempotency, and state machines when payment occurs asynchronously.
- Define tests based on business invariants and committed data.

## 2. Three questions to answer independently

### 2.1. Does the actor have permission to perform the operation?

**Authorization** answers: does the calling user or workload have permission to manage subscriptions for this specific billing account?

For example, Binh is a member of workspace A but lacks the `MANAGE_SUBSCRIPTION` permission. Even if workspace A is eligible for the Team plan, Binh cannot create a billing obligation on its behalf. Conversely, a billing administrator with permission to act does not automatically have an account eligible for a new trial program.

| Concept | Question | Verification example |
| --- | --- | --- |
| Authentication | Who is calling? | Authenticated session or workload identity |
| Authorization | What can the actor do on which account? | Has permission to manage the billing account within the active tenant |
| Eligibility | Is the principal allowed to perform this action with this plan right now? | Correct customer type, contract, seat count, and trial history |
| Settlement | Have the transaction's payment conditions been satisfied? | Payment or credit terms confirmed |
| Entitlement | Which features are actually granted right now? | Feature rights generated from a validly applied subscription |

OWASP recommends checking permissions on every request and enforcing deny-by-default. For subscriptions, that check must bind to the exact tenant, billing account, and action, not just a broad role like `ADMIN`. [Source: OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 2.2. Which principal receives benefits and obligations?

At a minimum, separate these identifiers:

```text
actor_id           = acting user or service
tenant_id          = backend-verified tenant scope
billing_account_id = account bearing the payment obligation
benefit_subject_id = principal used to enforce one-time benefits
subscription_id    = active subscription
product_family     = product group with independent subscription rules
```

Identifiers must be managed separately: a company can have multiple administrators; changing an administrator does not create a new customer. One actor may manage multiple companies; the fact that the actor used a trial for Company A does not prove Company B has used a trial.

`benefit_subject_id` must be mapped by the backend from the entity the policy actually intends to restrict. Do not default to using email, cookies, or login user ID. In the SQL example in this lesson, promotions are limited per **benefit subject within a tenant and a benefit group**. That design does not inherently stop a subject from creating multiple tenants; if policy requires cross-tenant limits, an identity resolution service and a benefit ledger with matching scope are required.

### 2.3. Which action do the conditions apply to?

Do not use a single `isEligible(customer, plan)` function for all operations:

```text
evaluate(subject, action, target_plan_revision, context, decision_time)

Example actions:
NEW_SUBSCRIPTION, START_TRIAL, UPGRADE, DOWNGRADE, RENEW, REACTIVATE
```

A plan closed to new signups may still allow existing customers to renew under contract. A first-time-purchase promotion must not reappear simply because a customer cancels and re-subscribes. Downgrading must also evaluate current data or usage rather than only checking new-signup eligibility for the target plan.

## 3. From product requirements to an explicit eligibility matrix

Suppose a product has three plans:

| Illustrative plan | Action | Business conditions |
| --- | --- | --- |
| Starter | New subscription | Billing account is active; plan is open for the corresponding signup channel |
| Team | New subscription or upgrade | Verified business customer; seat count from 1 to 50; no overdue debt blocking new purchases per policy |
| Enterprise Contract | Subscribe or upgrade | Active contract, matching billing account, product scope, and approved revision |
| Team Trial | Start trial | Meets program-specific criteria; has not consumed `TEAM_TRIAL` benefit; no pending request holding that benefit |
| Legacy Team | Renewal | Has an existing eligible legacy subscription; closed to new buyers |

These conditions combine with **AND** unless the specification explicitly states an alternative branch. Never silently convert them to OR, such as "verified business **or** provided a payment card."

Each rule should document its data source and how missing data is handled:

| Fact | Authoritative source | When missing or failing |
| --- | --- | --- |
| Tenant and billing account management rights | Server-side authentication context and delegation relationships | Reject out-of-scope operations |
| Customer type and verification status | System-verified profile | Require profile completion or route to review |
| Sale status, plan revision, and purchase channel | Server-side catalog | Reject unknown revisions or channels |
| Custom contract or approval | Approved record with scope and expiration | Never treat client-declared data as approval |
| Trial history | Durable benefit ledger | Do not infer unused solely because a query failed |
| Relevant seat count and usage | Authoritative membership or usage source | Without sufficient facts, do not apply changes that could exceed limits |
| Debt or purchase-restriction status | Authoritative billing system | Return a temporary undecided outcome per policy |

If a product restricts by region, define which regional attribute is authoritative and how it is verified. IP address, browser locale, or a self-entered `country` field are not inherently trustworthy proof. This lesson does not prescribe regional legal rules; this is a requirement to specify the data source for product policy.

## 4. Invariants to protect

### 4.1. Scope and data invariants

```text
trusted_tenant = billing_account.tenant = subscription.tenant

actor has permission for action on billing_account at the designated decision point

operation.billing_account = authorized billing_account
operation.target_plan_revision = server-approved plan revision

price, currency, term, and entitlements must match the finalized transaction revision
```

IDs from the request are only selection proposals. Never allow the client to set `eligible=true`, `isNewCustomer=true`, `approved=true`, `trialConsumed=false`, or the final subscription status.

### 4.2. Benefit-count and contention invariants

In a one-subscription-per-product-family model:

```text
per (tenant, billing_account, product_family):
    at most one current subscription per policy
    at most one change request occupying the processing slot

per (tenant, benefit_subject, benefit_group):
    at most one trial claim in RESERVED or CONSUMED state
```

The single-subscription rule is a choice for this illustrative model. Products supporting multiple parallel subscriptions must define a different scope, such as per workspace or per contract; do not force a single-subscription rule where business logic allows multiple.

`benefit_group` is a stable benefit identifier, such as `TEAM_TRIAL`. Do not use `plan_revision` alone as the deduplication key, because publishing a new revision could accidentally let every customer take the trial again. A campaign granting a new benefit round requires an intentionally approved new benefit group.

### 4.3. Side-effect invariants

```text
APPLIED => valid eligibility decision exists per enforced policy
           and corresponding payment/credit/trial conditions are satisfied

receiving request or creating checkout != granting entitlement

retrying the same command != a new benefit or payment obligation
```

Free plans or trials may not require collecting money. In those cases, the policy branch must explicitly state why access is granted; never use "amount equals 0" as a blanket bypass for all checks.

## 5. Attack scenarios and endpoint design

### 5.1. Hidden plans can still be selected via API

Abusable design:

```http
POST /api/subscriptions
Content-Type: application/json

{
  "billingAccountId": "BILL-A",
  "planId": "ENTERPRISE_INTERNAL",
  "price": 0,
  "eligible": true,
  "trialDays": 365
}
```

If the backend trusts these fields, a caller can obtain a plan not meant for them or extend a trial. Checking only that `planId` exists validates selection syntax; it does not prove purchase authority or eligibility.

Unsafe pattern:

```java
Plan plan = catalog.findById(request.planId());
Subscription subscription = subscriptions.create(
    request.billingAccountId(), plan.id(), request.price());
entitlements.enable(subscription);
```

Besides lacking object-level authorization, this snippet conflates "creating a request" with "granting access" and fails to protect trial history.

### 5.2. Narrower input contract

An API might accept:

```http
POST /api/billing-accounts/BILL-A/subscription-changes
Idempotency-Key: team-upgrade-attempt-1
Content-Type: application/json

{
  "action": "UPGRADE",
  "targetPlanRevision": "TEAM-2026-01",
  "seats": 12,
  "billingInterval": "MONTHLY",
  "expectedSubscriptionVersion": 8,
  "quoteId": "QUOTE-A"
}
```

The identifiers in HTTP are readable symbols; implementations may use UUIDs. The backend must:

1. Verify the actor is authorized to perform `UPGRADE` on `BILL-A` within the trusted tenant.
2. Verify the target plan and billing interval are valid choices for the principal, action, and active channel.
3. Look up the quote belonging to the exact billing account, verify it is unexpired, and verify it matches seat count, plan revision, and approved terms.
4. Check subscription state and remaining relevant business conditions.
5. Accept the command idempotently and orchestrate an operation with explicit state.

Do not bind requests directly to internal entities. The API contract should reject fields outside an allowlist such as `approved`, `price`, `status`, or `trialEnd`. If a use case allows inputting a sensitive value, it requires separate authorization and verification flows.

All write paths—REST, GraphQL, mobile, imports, jobs, and support portals—must pass through the same rule enforcement point. Hiding a button in the UI or blocking in a single controller does not protect the remaining paths.

OWASP notes that business logic flaws can arise when users skip steps or invoke requests out of order even if each request is technically valid. Conditions and state transitions must be enforced server-side. [Source: OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 6. Designing explainable eligibility results

### 6.1. Do not return just a boolean

A useful model:

```java
enum EligibilityOutcome {
    ALLOW, DENY, REVIEW, UNAVAILABLE
}

record EligibilityDecision(
    EligibilityOutcome outcome,
    String reasonCode,
    String policyVersion,
    String planRevision,
    Instant evaluatedAt,
    Instant validUntil,
    Map<String, Long> factVersions
) {}
```

The outcomes have distinct meanings:

| Outcome | Meaning | Handling |
| --- | --- | --- |
| `ALLOW` | Eligible based on evaluated facts, action, and revision | Proceed through execution flow; do not auto-grant entitlements |
| `DENY` | Facts confirm rule criteria are not met | Return appropriate reason code; create no new obligations |
| `REVIEW` | Requires review or additional evidence | Create or link a review workflow; do not treat as allowed |
| `UNAVAILABLE` | Cannot evaluate reliably due to technical error or missing data | Allow retry or handle per defined fail-safe policy |

Never write `catch (Exception) { return ALLOW; }`. Nor should every dependency error be persisted as a permanent conclusion that the customer is ineligible. For new purchases or grants, this lesson avoids producing side effects when critical facts are undetermined.

Public codes like `PLAN_NOT_AVAILABLE` or `VERIFICATION_REQUIRED` can be returned, while internal audits store check details. Avoid turning the eligibility endpoint into an oracle for probing contracts, debt statuses, or another account's benefits.

### 6.2. Rules should be independent of data fetching

An evaluator can accept a snapshot built from authoritative sources:

```java
EligibilityDecision evaluate(EligibilityInput in, Instant now) {
    if (!in.requiredFactsAvailable()) {
        return unavailable("FACTS_UNAVAILABLE", in, now);
    }
    if (!in.planSupportsActionAndChannel()) {
        return deny("PLAN_ACTION_NOT_AVAILABLE", in, now);
    }
    if (in.requiresVerifiedBusiness() && !in.businessVerified()) {
        return review("BUSINESS_VERIFICATION_REQUIRED", in, now);
    }
    if (in.seats() < in.minSeats() || in.seats() > in.maxSeats()) {
        return deny("SEAT_COUNT_NOT_ALLOWED", in, now);
    }
    if (in.requiresContract() && !in.hasMatchingValidContract(now)) {
        return deny("CONTRACT_REQUIRED", in, now);
    }
    if (in.isTrialAction() && in.trialBenefitUnavailable()) {
        return deny("TRIAL_NOT_AVAILABLE", in, now);
    }
    if (!in.currentStateAllowsAction()) {
        return deny("SUBSCRIPTION_STATE_NOT_ALLOWED", in, now);
    }
    return allow(in, now);
}
```

This is pseudocode for an illustrative rule set. `planSupportsActionAndChannel`, contract status, and trial history must not be copied straight from client-submitted booleans. The order of reason codes and what information is disclosed must be decided intentionally.

A pure evaluator makes boundary testing and result explanation straightforward. However, an `ALLOW` result computed on a snapshot does not by itself eliminate race conditions at write time. That guarantee belongs to the execution protocol in the next sections.

## 7. Stale decisions, quotes, and execution timing

### 7.1. A preview is a hint, not a perpetual permit

An endpoint like `GET /available-plans` or `POST /eligibility-preview` helps the UI display options. However, between preview and subscription:

- Billing account management permissions may be revoked.
- Another administrator may change the subscription or consume the trial benefit.
- Quotes, contracts, or plan invitations may expire.
- Seat counts may increase, rendering a downgrade invalid.
- A plan may close for sale or be withdrawn due to an incident.

Never accept `eligible=true` from a preview and skip all checks during mutation. Server-stored decisions or signed tokens must also bind the tenant, billing account, action, plan revision, key parameters, and expiration. A signature protects integrity; it does not guarantee the decision remains valid for current state or is single-use.

### 7.2. Separating committed facts from re-checked conditions

| Fact category | Illustrative handling |
| --- | --- |
| Prices and terms committed in a quote until an expiration | Store snapshot and apply within exact committed scope |
| Actor permissions at command acceptance time | Check per revocation policy; do not assume stale tokens always suffice |
| Trial not yet reserved or consumed | Check and reserve benefit atomically |
| Seat count or usage governing downgrade | Re-check at the time downgrade takes effect; block exceeding limits if needed |
| Emergency plan withdrawal or account safety restrictions | Check at execution time per published rules |
| Legacy customer continuation rights | Based on stored contract or history, never arbitrary request flags |

Do not re-evaluate everything against a newer catalog and accidentally change a committed price. Nor should everything be frozen in a quote and mandatory revocation orders ignored. The design must explicitly distinguish committed facts from remaining execution conditions.

In this example, the operation is accepted along with a versioned snapshot. The worker subsequently applies it only when commitments remain valid and mandatory conditions at execution time are still met. If an external side effect occurred with the provider but the plan cannot be applied, the operation must enter compensation or reconciliation rather than silently marking success.

OWASP recommends protecting approved transaction data and controlling execution steps. For subscriptions, changing the target plan or seat count after approval must invalidate the old decision if those fields fall within the approved scope. [Source: OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 8. Preventing contention with transactions and data constraints

### 8.1. One coordination slot per account and product family

Suppose two administrators concurrently upgrade and start a trial. If both read "no operation currently in progress" and create an operation, the system could create two subscriptions or two billing obligations.

One design approach is to maintain a `subscription_slot` row for each `(tenant, billing_account, product_family)`. Lock that row when evaluating state and accepting operations. Do not lock only the result of an "active subscriptions" query, because when no subscription exists yet there is no row to lock.

```sql
SELECT tenant_id, billing_account_id, product_family,
       current_subscription_id, active_change_id, version
FROM subscription_slot
WHERE tenant_id = :trusted_tenant_id
  AND billing_account_id = :authorized_billing_account_id
  AND product_family = :server_product_family
FOR UPDATE;
```

The slot row is created via a unique-key workflow when initializing the billing account or via conflict-safe insert followed by re-query. All create, change, cancel, and apply subscription paths must follow the same protocol. If eligibility rules depend on other tables, protect those facts via locks, versioning, or an explicit approval mechanism.

PostgreSQL holds `FOR UPDATE` row locks until transaction end and causes conflicting lock/write operations to wait. Consistent lock ordering, deadlock handling, and avoiding open transactions during network calls are required. [Source: PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

### 8.2. Abbreviated schema for slots, operations, and trials

The following DDL illustrates the coordination layer, not a complete billing schema. Tables for billing account, catalog, subscription, command, audit, and outbox are assumed to exist. In production, add tenant-scoped foreign keys to those tables and constrain remaining links.

```sql
CREATE TABLE subscription_slot (
    tenant_id                UUID NOT NULL,
    billing_account_id       UUID NOT NULL,
    product_family           TEXT NOT NULL,
    current_subscription_id  UUID,
    active_change_id         UUID,
    version                  BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    PRIMARY KEY (tenant_id, billing_account_id, product_family)
);

CREATE TABLE subscription_change (
    tenant_id           UUID NOT NULL,
    id                  UUID NOT NULL,
    billing_account_id  UUID NOT NULL,
    product_family      TEXT NOT NULL,
    actor_id            UUID NOT NULL,
    action              TEXT NOT NULL,
    plan_revision       TEXT NOT NULL,
    seats               INTEGER NOT NULL CHECK (seats > 0),
    decision_snapshot   JSONB NOT NULL,
    state               TEXT NOT NULL CHECK (state IN (
                            'PENDING_EXECUTION', 'APPLIED', 'REJECTED',
                            'COMPENSATING', 'CANCELED')),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, billing_account_id, product_family)
        REFERENCES subscription_slot (
            tenant_id, billing_account_id, product_family)
);

CREATE TABLE trial_claim (
    tenant_id           UUID NOT NULL,
    id                  UUID NOT NULL,
    benefit_subject_id  UUID NOT NULL,
    benefit_group       TEXT NOT NULL,
    change_id           UUID NOT NULL,
    state               TEXT NOT NULL CHECK (state IN (
                            'RESERVED', 'CONSUMED', 'RELEASED')),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, change_id, benefit_group),
    FOREIGN KEY (tenant_id, change_id)
        REFERENCES subscription_change (tenant_id, id)
);

CREATE UNIQUE INDEX uq_trial_benefit_live
ON trial_claim (tenant_id, benefit_subject_id, benefit_group)
WHERE state IN ('RESERVED', 'CONSUMED');
```

The partial unique index preserves history of `RELEASED` attempts while permitting at most one claim currently reserving or consuming the benefit. `CONSUMED` is retained after the trial ends or the subscription is canceled; never flip it to `RELEASED` to turn the customer into a "new" user.

Per-row `CHECK` constraints do not prove a trial was granted under valid conditions or that an account had permission to choose a plan. Cross-table relationships and policy decisions still require business enforcement points. PostgreSQL offers different constraint types; do not use `CHECK` to emulate aggregate guarantees across other rows. [Source: PostgreSQL 18 — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

### 8.3. Reserving the trial inside the acceptance transaction

Once an uncommitted operation exists, the benefit can be claimed via:

```sql
INSERT INTO trial_claim (
    tenant_id, id, benefit_subject_id, benefit_group, change_id, state
) VALUES (
    :trusted_tenant_id, :new_claim_id, :server_benefit_subject_id,
    :server_benefit_group, :change_id, 'RESERVED'
)
ON CONFLICT (tenant_id, benefit_subject_id, benefit_group)
WHERE state IN ('RESERVED', 'CONSUMED')
DO NOTHING
RETURNING id;
```

If no new row is returned, trial creation must not proceed. The operation can be recorded as `REJECTED` and the command return a denial result, provided neither the slot nor an outbox producing side effects for a rejected request is committed.

When actually granting the trial and entitlements, transition `RESERVED -> CONSUMED` in the same apply transaction. Only transition `RESERVED -> RELEASED` once confirmed that the benefit was not granted and no external side effect can still complete. A timeout calling the provider is not sufficient proof of that.

Changing benefit subjects, merging accounts, or deleting and recreating customers requires an authoritative workflow. If every recreation receives a new `benefit_subject_id` without checking history, the unique index remains technically intact while the "once per principal" policy is bypassed.

## 9. Idempotency and Java service outline

### 9.1. Separating duplicate-request protection from duplicate-benefit protection

A command design might use keys:

```text
command_scope = (tenant_id, billing_account_id, action, idempotency_key)

request_hash = hash(canonical_encode(
    tenant_id, billing_account_id, action,
    target_plan_revision, seats, billing_interval,
    expected_subscription_version, quote_id
))
```

The scope above uses the billing account so two administrators can recognize the same command if they use the same key and parameters. The initiating actor is still recorded in the audit log. Any actor reading back the result must have current authorization over that account and command data.

- Same scope, key, and fingerprint: return the stored acceptance result, creating no new operation.
- Same scope and key but different fingerprint: reject as a conflict.
- Different key: distinct command; still constrained by the slot, subscription state, and trial ledger.
- Same command in outbox delivered multiple times: worker uses the stable operation identifier to prevent re-creating external side effects.

The fingerprint is based on the normalized initial request, not on current seat counts or subscription state after the command has been applied. The replay result can be an `operationId` receipt; current status is read via a separate endpoint. There is no need to mutate old receipts every time the operation progresses.

Commands need a unique constraint by scope, fingerprint, and durable outcome storage. Temporary "in progress" records during the intake transaction must finish before commit, or have an explicit recovery mechanism if the design allows persisting them long-term.

### 9.2. Intake flow within a single transaction

The following is Java pseudocode. It focuses on validation order and commit points rather than implementing repositories or every business branch:

```java
ChangeReceipt requestChange(TrustedContext ctx, UUID billingAccountId,
                            String key, ChangeRequest req) {
    // The entire method runs within a local transaction.
    validateRequestShapeAndKey(req, key);

    BillingGrant grant = authorization.lockGrantForAction(
        ctx, billingAccountId, req.action());
    BillingAccount account = accounts.lockScoped(ctx.tenantId(), billingAccountId);
    SubscriptionSlot slot = slots.lockForUpdate(
        ctx.tenantId(), account.id(), serverProductFamily(req));

    String fingerprint = canonicalRequestHash(ctx.tenantId(), account.id(), req);
    CommandClaim command = commands.claimOrLoad(
        ctx.tenantId(), account.id(), req.action(), key, fingerprint, ctx.actorId());
    if (!command.isNew()) {
        requireSameFingerprint(command, fingerprint);
        requireCanReadReceipt(ctx, grant, command);
        return command.storedReceipt();
    }

    // Only check execution preconditions the first time after replay handling.
    requireExpectedVersion(slot, req.expectedSubscriptionVersion());
    requireNoActiveChange(slot);

    EligibilityInput facts = factsLoader.loadForAcceptedAction(
        ctx, account, slot, req); // Server source; versioned facts.
    EligibilityDecision decision = evaluator.evaluate(facts, clock.instant());

    if (decision.outcome() == EligibilityOutcome.UNAVAILABLE) {
        throw new RetryableEligibilityFailure(); // Rollback, allow retry.
    }
    if (decision.outcome() != EligibilityOutcome.ALLOW) {
        ChangeReceipt denied = receiptForDeniedOrReview(decision);
        commands.complete(command, denied);
        audit.recordDecision(ctx, account, req, decision);
        return denied; // Commit decision outcome, create no plan side effects.
    }

    SubscriptionChange change = changes.insertPending(
        ctx, account, req, decision, facts.committedTermsSnapshot());

    if (req.action() == Action.START_TRIAL) {
        boolean claimed = trials.tryReserve(
            ctx.tenantId(), facts.benefitSubjectId(),
            facts.benefitGroup(), change.id());
        if (!claimed) {
            changes.reject(change, "TRIAL_NOT_AVAILABLE");
            ChangeReceipt denied = ChangeReceipt.denied("TRIAL_NOT_AVAILABLE");
            commands.complete(command, denied);
            audit.recordTrialConflict(ctx, account, change);
            return denied;
        }
    }

    slots.attachChangeAndAdvanceVersion(slot, change);
    outbox.enqueueExecuteChange(change.id(), ctx.tenantId());
    ChangeReceipt accepted = ChangeReceipt.accepted(change.id());
    commands.complete(command, accepted);
    audit.recordAcceptedChange(ctx, account, grant, change);
    return accepted; // Commit before returning the receipt to the client.
}
```

`factsLoader` does not automatically guarantee consistency merely by executing inside a transaction. Mutable facts require corresponding locks or version checks. For instance, if administrative permissions can be revoked concurrently, the revocation flow must coordinate on the grant record locked by the intake flow, or an explicit permission-version acceptance rule must exist.

Replay is handled before checking "no change in progress" and comparing the current version. Doing it in reverse could cause retries of an already succeeded command to be rejected because the earlier command already occupied the slot or incremented the version.

Any technical error after creating an operation or reserving a trial must roll back the entire intake transaction, including command, slot, claim, and outbox. Business outcomes intended to replay deterministically are persisted and committed intentionally. Never catch a unique violation and continue writing inside an aborted PostgreSQL transaction; map or retry outside that transaction.

## 10. State machine for asynchronous execution

### 10.1. Operation state differs from subscription state

A plan-change operation can follow this lifecycle:

```mermaid
stateDiagram-v2
    [*] --> REJECTED: Ineligible
    [*] --> PENDING_EXECUTION: Accepted and resources reserved
    PENDING_EXECUTION --> APPLIED: Conditions met and applied
    PENDING_EXECUTION --> CANCELED: Confirmed no side effects to keep
    PENDING_EXECUTION --> COMPENSATING: External effects require compensation
    COMPENSATING --> CANCELED: Compensation and reconciliation completed
    REJECTED --> [*]
    CANCELED --> [*]
    APPLIED --> [*]
```

`PENDING_EXECUTION` does not grant access to new features merely because the client received an HTTP success response. A trial may be applied without a payment provider; a paid or contracted plan must follow its recorded conditions.

If an external call's outcome is unclear due to a timeout, keep it pending and reconcile. Never assume it definitely failed and open the slot for another command to create an additional subscription. `COMPENSATING` is used once side effects needing compensation are confirmed, such as when an external obligation was created but the plan cannot be applied under valid conditions.

### 10.2. Workers and payment providers

A worker processing an operation should:

1. Acquire processing rights via a lease or queue mechanism; delivery may be reassigned.
2. Read the transaction snapshot and verify mandatory execution preconditions, never reusing browser booleans.
3. Call the provider using server parameters and a stable idempotency key tied to the operation, within the scope and retention window supported by the provider.
4. Persist the mapping between the provider identifier and the operation, tenant, and billing account.
5. Receive proof that apply conditions are satisfied, then open a short transaction to lock the slot and operation, re-check state, and apply once.
6. Update the subscription, entitlements, trial claim if applicable, operation status, and release the slot in the same local transaction.

Do not hold database locks across network calls. Leases reduce duplicate work but are not a uniqueness guarantee; an old worker can resume after its lease expires. The final write needs state or version preconditions so a stale worker cannot overwrite a finished operation.

Specifically, Stripe API v1 supports idempotency keys and validates parameters when keys are reused; keys may be pruned after the documented retention window. Therefore, the application still needs its own operation ledger and reconciliation workflow when retries exceed the provider's guarantee window. [Source: Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

### 10.3. Webhooks do not replace eligibility

A valid payment webhook only provides evidence of an external object or event. It does not prove the billing account is permitted to use whatever plan a client selected.

Receivers and consumers must:

- Authenticate events per the provider's mechanism, matching the exact environment and integration account.
- Persist to a durable inbox or apply transactionally before acknowledging receipt; never ACK and drop processing.
- Map the payment object to a backend-created operation; never trust metadata written by an uncontrolled client path.
- Prevent re-processing the same event while also blocking duplicate business effects triggered by distinct events.
- Prevent stale events from resurrecting a canceled operation or overwriting newer state.

Stripe explicitly notes that webhooks can be duplicated and arrival order is not guaranteed. Event IDs help identify duplicate deliveries; event creation timestamps alone should not be relied upon to infer total ordering. When needed, fetch authoritative state and reconcile related objects. [Source: Stripe — Webhooks](https://docs.stripe.com/webhooks).

## 11. Plan changes, renewals, and exceptions need dedicated policies

### 11.1. Downgrades are not just changing `plan_id`

Suppose the current plan allows 30 seats, the target plan allows at most 10 seats, and there are currently 18 billable members. You must decide explicitly:

- Reject until usage drops within allowed limits.
- Or schedule the downgrade and require resolving excess seats before the effective date.
- Or provide a well-defined over-limit restriction mode; never silently delete data or randomly strip access from members.

If scheduled, eligibility today does not prove eligibility at period end. Member-addition flows and downgrade-application flows must coordinate on the same quota or version. An unlocked member count while another flow keeps adding users can breach limits immediately after checking.

The operation schema in this lesson focuses on change intake and execution. End-of-period scheduling requires schedule records, effective timestamps, cancellation policies, and appropriate re-checks; do not assume the illustrative fields cover all those capabilities.

### 11.2. Renewals and reactivations differ from new signups

`RENEW` on a legacy subscription may use contractual continuation rights, whereas `NEW_SUBSCRIPTION` on the same plan is rejected. `REACTIVATE` after cancellation may preserve prior trial usage history and enforce separate debt-settlement rules.

Define whether canceling and re-subscribing keeps old pricing, which plans remain eligible for reactivation, and who can grant exceptions. Never reset benefit history simply because a new subscription record has a different ID.

### 11.3. Overrides must be controlled objects

Avoid a `force=true` field or an `if (isAdmin) return ALLOW` branch. If an exception is needed for an Enterprise plan, create an approval record containing:

```text
billing_account + action + plan_revision + seat/term scope
requester + approver + justification
expiration + usage limit + revocation status
```

The enforcement point must verify the exception matches the exact request. If policy requires two independent people, the requester must not self-approve. Changing the plan, seat count, or account outside the approved scope requires a new decision.

Support portals, migrations, and internal jobs also require service identities, narrow permissions, and auditing. An "internal" call path does not automatically justify bypassing eligibility.

## 12. Business logic attack test scenarios

Prepare tenants A and B; each tenant has its own billing account. Inside tenant A, create two benefit subjects, a read-only actor, a billing admin actor, an account that already used a trial, a legacy account, and valid/invalid contracts.

| Scenario | Observable outcome required |
| --- | --- |
| Read-only actor attempts signup or plan change | Rejected; no billing obligation or entitlement created |
| Account A admin changes path to out-of-scope account B | Access denied; B's decisions or receipts are not leaked |
| Directly requesting an internal plan absent from UI | Backend rejects based on object, action, and channel |
| Injecting `eligible`, `price`, `trialDays`, `approved` | Does not alter eligibility or benefits; illustrative API rejects extra fields |
| Using another account's quote or changing seats after quote | Quote is not applied to mismatched request |
| Using an expired quote or stale decision after mandatory revocation | Plan is not granted based on a no-longer-valid decision |
| Picking a new revision to re-claim the same trial program | Blocked by the benefit ledger keyed by benefit group |
| Two concurrent trial requests, same or different keys | At most one reserved/consumed claim; at most one trial granted |
| Two billing accounts with the same benefit subject claiming the same trial | Blocked by uniqueness on benefit subject within policy scope |
| Canceling a trial and re-subscribing | `CONSUMED` claim remains; benefit not granted again |
| Recreating an account to change benefit subject | Identity resolution and history linking must align with policy; not just checking new email |
| Same key, same payload after lost response | Returns old receipt; no new operation created |
| Same key but changed plan or seats | Fingerprint conflict; new parameters not applied |
| Two administrators concurrently upgrade and downgrade | Only one operation occupies the slot; version and outcome stay consistent |
| Preview ALLOW then critical fact source disconnects | Never turn errors into ALLOW or false permanent denials |
| Failure between trial reservation and outbox write | Entire intake transaction rolls back; no orphan claim remains |
| Provider creates successfully but worker times out | Retry/reconciliation recovers prior effect; never arbitrarily open a new command |
| Duplicate or out-of-order webhooks | No double entitlement grant or resurrection of terminal states |
| Payment succeeds for an operation that can no longer be applied | Plan not auto-granted; handled via compensation/reconciliation per policy |
| Downgrading while seats exceed limit, or adding seats concurrently | Never commit a state violating target plan usage rules |
| New customer calls renew on a legacy plan | Cannot abuse action to claim legacy customer rights |
| Support staff uses override on wrong account or past expiration | Rejected and properly audited |

For concurrency tests, use two real transactions or clients with a barrier at the contention point. Sequential requests do not prove unique claims, slots, or versioning work under race conditions.

Post-stabilization assertions should verify:

```text
no new entitlements exist solely because an operation is in PENDING_EXECUTION

every APPLIED operation has a valid decision snapshot and application preconditions

each slot points only to a subscription and change matching tenant/account/product family

no two RESERVED or CONSUMED claims exist for the same benefit scope

every granted trial has a CONSUMED claim whose history is never deleted on cancellation

an operation creates at most the external side effects defined by rules

every replayed receipt points back to the original command without mutating accepted parameters
```

Reconcile against a consistent snapshot or once related flows have settled; reading tables at different times during ongoing writes can yield false conclusions.

## 13. Audit, caching, and abuse monitoring

Audits should be able to answer: who requested it, on whose behalf, which plan was chosen, under which policy, based on which fact versions, and what was the final effect?

Useful fields include tenant, actor, billing account, benefit subject, action, plan revision, policy version, decision ID, reason code, quote ID, fact versions, operation ID, subscription ID, and provider reference. For overrides, also store the approval and used scope.

Never log authentication secrets, sensitive payment data, or raw verification documents unnecessarily. Public responses and internal audits may have different levels of detail based on access rights.

If eligibility is cached, cache keys must include the exact principal, action, plan revision, and decision-affecting parameters. A cache keyed only by `planId` can apply Customer A's decision to Customer B. TTL only bounds staleness; it never replaces authorization checks, atomic claims, or write-time versioning.

Monitor signals such as:

- Repeated attempts with internal plan IDs or out-of-scope account IDs.
- Repeated trial attempts across multiple plans, administrators, or related billing accounts.
- Frequent fingerprint or version conflicts on the same account.
- Long-pending operations, `RESERVED` claims making no progress, or unreconciled external effects.
- Entitlements mismatched with applied subscriptions, or support staff using overrides unusually often.

Rate limiting and fraud detection slow down abuse; they do not replace constraints that block invalid grants on the very first attempt. Reconciliation jobs detect drift between providers, subscriptions, and entitlements, but data fixes must use justified ledger entries or state transitions rather than resetting trial history to "clean up."

## 14. Design checklist

- [ ] Actor permissions, payer entity, and benefit subject are clearly separated.
- [ ] Eligibility is defined per action and plan revision, not just `planId`.
- [ ] Rules specify authoritative data sources and missing-fact handling.
- [ ] Backend determines price, term, trial days, and entitlements within policy bounds.
- [ ] Previews, quotes, and approvals bind the exact account, parameters, versions, and expiration.
- [ ] Policy distinguishes committed facts from conditions that must be re-checked.
- [ ] A slot or equivalent mechanism protects subscription state against contention.
- [ ] One-time benefits have a durable ledger, proper principal scoping, and atomic claims.
- [ ] Idempotency protects replays; slot and trial rules still block abuse across new keys.
- [ ] Request intake, payment, and entitlement granting are steps with explicit state transitions.
- [ ] Worker retries and duplicate webhooks never trigger duplicate effects or overwrite newer state.
- [ ] Downgrades, renewals, reactivations, and exceptions have dedicated rules enforced across all write paths.
- [ ] Tests cover ID tampering, step skipping, stale decisions, race conditions, and partial failures.
- [ ] Audits and reconciliation can explain why each plan was applied.

Plan eligibility is protected when the system verifies the **right principal, right action, right plan, and right time**, and maintains those necessary conditions throughout side-effect execution. A hidden signup button, an ALLOW boolean, or a successful payment must all sit inside that business workflow.

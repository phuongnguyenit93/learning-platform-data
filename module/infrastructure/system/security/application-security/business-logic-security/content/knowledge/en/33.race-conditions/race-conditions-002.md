# Double claim race — Preventing a benefit from being claimed multiple times

## 1. What is a double claim race?

A **double claim race** occurs when competing requests simultaneously claim a benefit or seize a limited-allocation resource, causing the system to accept multiple effects against the rules.

Examples:

- One person receives two rewards from a one-time-only campaign.
- Two people are both granted ownership of a single unique promo code.
- Two requests both take the "last remaining slot" of a program.
- A worker retry issues an extra reward because it did not see the previous response.

This lesson belongs to the **Race Conditions** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The focus is on business invariants, beneficiary identity, object-level permissions, state machines, transactions, and idempotency.

After this lesson, you will be able to accurately define the "once-only" scope, protect the claim operation at the write point, coordinate individual limits with campaign-wide quotas, and test both internal effects and reward fulfillment through external systems.

In this lesson, a **claim** is a request to receive or establish a business benefit, not a claim inside a JWT.

## 2. Scenario: each employee receives one reward

An enterprise runs a course-completion reward campaign:

- Eligible employees may receive one benefit in the campaign.
- Each employee may claim only once, even across multiple login sessions.
- Total claimed benefits must not exceed the campaign quota.
- Course completion eligibility is verified by the server; users cannot self-assert it.
- Resending after a connection drop must return the existing benefit, not create a new one.

The application stores an entitlement as a record of eligibility to receive, generated from the eligibility verification workflow. A flawed implementation:

```java
// Bug illustration: no concurrency-safe uniqueness enforcement point.
if (!claims.exists(campaignId, employeeId)) {
    Reward reward = rewards.createFor(employeeId);
    claims.insert(campaignId, employeeId, reward.id());
    return reward;
}
```

Execution schedule:

| Step | Request A | Request B |
|---|---|---|
| 1 | Check no claim exists | |
| 2 | | Check no claim exists |
| 3 | Create benefit G-1 | |
| 4 | | Create benefit G-2 |
| 5 | Record claim for G-1 | |
| 6 | | Record claim for G-2 |

One employee receives two benefits. If the benefit is created in an external service before inserting the claim, adding a unique constraint to the claim table afterward does not automatically revoke the already-issued G-2.

Both the **claim decision** and the **benefit issuance effect** must be protected.

## 3. Defining "once for whom, for what?" accurately

### 3.1. Three common scopes

| Business rule | Key or resource to protect |
|---|---|
| Each beneficiary claims once per campaign | tenant + campaign + beneficiary |
| A code or asset has only one claimant | tenant + resource ID |
| Entire campaign issues at most N benefits | Protected quota row or aggregate mechanism |

A system may require all three. A per-beneficiary unique constraint does not prevent 1,001 different people from exceeding a 1,000-slot quota.

Conversely, remaining campaign quota does not permit one person to claim twice.

### 3.2. An account is not always the beneficiary

If the policy states "per employee", keying by `userAccountId` can fail when one employee has two validly linked accounts.

For example, use `beneficiaryId` as a system-managed employee identifier. The server maps the authenticated principal to the beneficiary within the tenant according to verified relationships.

The client must not pass `employeeId` itself and be trusted to represent that person. Knowing an entitlement ID is also not sufficient to claim that entitlement.

If the product genuinely specifies "per account", keying by account can be correct. One person creating multiple accounts to abuse a promotion is an identity-scope and anti-abuse problem, not purely a race condition. Lock down the policy rather than using an unclear technical key.

### 3.3. Claim identity differs from request identity

Two tabs can send two different request IDs for the same entitlement. A user can also intentionally generate two different idempotency keys.

The business key `(tenant, campaign, beneficiary)` must still block the second benefit. Idempotency keys only help recognize retries of the same transport intent; they do not replace the uniqueness scope of the benefit.

## 4. Invariants of the example

### 4.1. Per-beneficiary invariants

1. Each tenant, campaign, and beneficiary has at most one accepted claim.
2. An entitlement may only be claimed when current eligibility permits.
3. The claimant must be authorized to represent the corresponding beneficiary.
4. An accepted claim always points to a benefit with a stable identifier.
5. Retries do not create additional grants or consume extra quota.

### 4.2. Per-campaign invariants

In a model where each claim uses one slot:

```text
0 <= allocatedCount <= capacity

allocatedCount
    = number of accepted claims in the campaign
```

"Accepted" differs from "reward delivered to recipient". A claim that has been allocated while reward delivery is pending still holds a slot in this model.

If different benefit types consume different unit counts, track allocated units and verify consumed amounts rather than merely incrementing a counter by 1 per claim.

### 4.3. Per-outcome invariants

```text
one committed claim
    -> one stable business grant
    -> multiple delivery attempts for the same grant if needed
    -> never create a new grant just because a response was lost.
```

Two HTTP success responses do not by themselves prove a double claim bug: both may return the same claim ID and grant ID. You must inspect the actual number of effects created.

## 5. State machine: eligibility to claim differs from reward delivery

### 5.1. Entitlement lifecycle

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> CLAIMED: Claim accepted
    AVAILABLE --> REVOKED: Eligibility revoked
    AVAILABLE --> EXPIRED: Expired per policy
    CLAIMED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

This is the one-time model of this lesson. CLAIMED does not automatically revert to AVAILABLE when sending an email fails or the reward-issuing service times out.

If cancellation or adjustment is needed after claiming, there must be a separate command with clear semantics for quota, benefits, and history. Do not "reset a flag" as a retry operation.

### 5.2. Separate fulfillment lifecycle

```text
PENDING -> DELIVERED
PENDING -> FAILED_RETRYABLE -> PENDING
PENDING -> UNKNOWN_REQUIRES_RECONCILIATION
```

These states belong to fulfilling or delivering an already-granted benefit. They do not recreate the entitlement.

If an external service may have already issued the benefit, the UNKNOWN state requires reconciliation by claim or grant ID. Do not release the slot and issue another benefit without knowing the previous outcome.

### 5.3. Do not use UI state as proof

A "Claim reward" button disabled after the first click does not block direct requests. The UI may display stale data, the user may open multiple tabs, or a mobile app may resend.

OWASP recommends keeping workflow state on the server and using appropriate constraints for one-time benefits. This lesson applies that principle to entitlement, claim, and grant. See [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 6. Unique constraints must reflect policy

### 6.1. Simplified claim schema

```sql
CREATE TABLE reward_claim (
    tenant_id       uuid NOT NULL,
    id              uuid NOT NULL,
    campaign_id     uuid NOT NULL,
    beneficiary_id  uuid NOT NULL,
    entitlement_id  uuid NOT NULL,
    grant_id        uuid NOT NULL,
    claimed_at      timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, campaign_id, beneficiary_id),
    UNIQUE (tenant_id, entitlement_id),
    UNIQUE (tenant_id, grant_id)
);
```

A full schema requires tenant-scoped foreign keys and related tables. The example assumes the entitlement already exists, also unique per tenant, campaign, and beneficiary.

A different random claim ID on each call does not prevent double claims. A unique key along the business scope is the condition that must hold.

Key columns must not be accidentally nullable. In PostgreSQL, default UNIQUE handling of NULL does not treat all NULL values as a single shared entity; NOT NULL clarifies the model in the example. See [PostgreSQL — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

### 6.2. Checking existence does not lock "absence"

A `SELECT` finding no claim does not mean another transaction cannot insert one. `SELECT FOR UPDATE` on a query returning zero rows also creates no row for all parties to lock against.

Two common options:

- Pre-created entitlement: lock that entitlement, verify state, and create the claim in the same transaction.
- On-demand claim creation: use a unique constraint to arbitrate the insert; remaining effects must share the transaction and handle conflicts properly.

An INSERT illustrating the second option:

```sql
INSERT INTO reward_claim (
    tenant_id, id, campaign_id, beneficiary_id,
    entitlement_id, grant_id, claimed_at
)
VALUES (
    :tenantId, :claimId, :campaignId, :beneficiaryId,
    :entitlementId, :grantId, :serverTime
)
ON CONFLICT (tenant_id, campaign_id, beneficiary_id)
DO NOTHING
RETURNING id;
```

This is only the lock-arbitration step, not the whole reward-issuance workflow. If the insert fails to insert a row, do not proceed to issue a new grant.

Under PostgreSQL READ COMMITTED, when an insert conflicts with a just-committed transaction, a subsequent SELECT may be needed to read the existing record. Do not assume `DO NOTHING` automatically returns the old row. See [PostgreSQL — INSERT](https://www.postgresql.org/docs/18/sql-insert.html).

### 6.3. Keys prone to creating vulnerabilities

- Unique only by idempotency key: changing the key allows claiming again.
- Unique only by account when policy is per employee.
- Adding the current date into the key when the rule is once per entire campaign.
- Unique only over ACTIVE claims and then soft-deleting to retry.
- Deleting the old claim when benefit delivery fails.
- Omitting tenant from the key or looking up objects outside tenant scope.

A partial unique index can fit a "only one active benefit" rule, which differs from "claim only once in campaign history". Choose the right semantics.

## 7. Campaign quota needs its own write point

A conditional update pattern:

```sql
UPDATE reward_campaign
SET allocated_count = allocated_count + 1
WHERE tenant_id = :tenantId
  AND id = :campaignId
  AND status = 'OPEN'
  AND policy_version = :expectedPolicyVersion
  AND opens_at <= :decisionTime
  AND :decisionTime < closes_at
  AND allocated_count < capacity;
```

Parameters are data-access layer bindings. `decisionTime` is established by the server per the time contract, not supplied by the client.

You need the constraint `0 <= allocated_count <= capacity` and must check that exactly one row was updated. When not met, do not proceed with the claim as if slots remained.

Incrementing quota, creating the claim, creating the grant, updating entitlement, and saving the receipt must commit together. If the unique claim constraint is violated after incrementing quota, roll back the increment; do not simply return "already claimed" while committing a wrong counter.

Time rules must also be clear: whether checked at intake time, allocation decision time, or requiring another deadline. A server timestamp captured at the start of a job sitting long in a queue is not by default a valid claim decision time. Holding a row lock does not stop the clock.

## 8. Java claim service illustration

### 8.1. Input does not self-declare beneficiary or eligibility

```java
public record ClaimCampaignReward(
        UUID campaignId,
        String idempotencyKey
) {}
```

Actor and tenant come from the authenticated context. Beneficiary comes from server-verified relationships. Reward value, eligibility, and limits come from campaign configuration, not the request body.

The code below assumes the entitlement already exists. Grant is the internal benefit record; issuing or sending via an external service occurs via outbox after commit.

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public ClaimResult claim(
        ClaimCampaignReward command,
        AuthenticatedActor actor
) {
    validation.requireValid(command);

    BeneficiaryBinding binding =
            beneficiaries.lockVerifiedBinding(actor);

    CampaignSnapshot campaign = campaigns.loadCurrent(
            actor.tenantId(), command.campaignId());

    Entitlement entitlement = entitlements.lockByScope(
            actor.tenantId(),
            campaign.id(),
            binding.beneficiaryId())
            .orElseThrow(NotEligibleForClaimException::new);

    access.requireAccessEntitlement(
            actor, binding, campaign, entitlement);

    CommandScope scope = new CommandScope(
            actor.tenantId(), actor.id(), "CLAIM_CAMPAIGN_REWARD");

    String digest = fingerprints.forClaim(
            scope, command, binding.beneficiaryId());

    ReceiptClaim receipt = receipts.claimOrLoad(
            scope, command.idempotencyKey(), digest);

    if (receipt.isReplay()) {
        receipt.requireSameIntent(digest);
        access.requireReadClaimResult(actor, receipt.resultId());
        return results.loadClaim(receipt.resultId());
    }

    if (entitlement.isClaimed()) {
        ClaimResult existing =
                results.loadByClaimId(entitlement.claimId());

        access.requireReadClaimResult(actor, existing.id());
        receipts.complete(receipt, existing.id());
        audit.appendExistingClaimReturned(actor, entitlement);
        return existing;
    }

    entitlement.requireAvailable();
    entitlement.requireEligibleFor(campaign, binding);

    Instant decisionTime = clock.instant();

    int allocated = campaigns.allocateIfOpenAndCapacity(
            actor.tenantId(),
            campaign.id(),
            campaign.policyVersion(),
            decisionTime);

    if (allocated != 1) {
        throw new CampaignUnavailableException();
    }

    UUID claimId = receipt.effectId();

    RewardGrant grant = grants.createUniqueForClaim(
            actor.tenantId(), claimId,
            binding.beneficiaryId(), campaign.rewardDefinition());

    claims.insertUnique(
            actor.tenantId(), claimId, campaign.id(),
            binding.beneficiaryId(), entitlement.id(),
            grant.id(), decisionTime);

    int marked = entitlements.markClaimedIfAvailable(
            actor.tenantId(), entitlement.id(),
            entitlement.version(), claimId);

    if (marked != 1) {
        throw new ClaimConflictException();
    }

    ClaimResult result = results.createClaim(
            claimId, grant.id(), entitlement.id());

    receipts.complete(receipt, result.id());
    audit.appendClaimAccepted(actor, entitlement, claimId, grant.id());
    outbox.appendFulfillReward(claimId, grant.id());

    return result;
}
```

### 8.2. Contracts that must be implemented properly

The repositories and domain types are illustrative, not a standalone runnable program.

- `lockVerifiedBinding` verifies current linked identity. Paths that edit or revoke relationships must use a compatible synchronization protocol.
- Entitlement is locked by the exact tenant, campaign, and beneficiary; do not lock an entitlement that the client self-asserts as theirs.
- `requireAccessEntitlement` verifies object access permission, separated from conditions that apply only to a new claim.
- `requireEligibleFor` verifies eligibility evidence and scope; do not rely on an `eligible=true` field from the client.
- `allocateIfOpenAndCapacity` performs a conditional UPDATE, including policy version. When policy has changed, the attempt must re-evaluate rather than using a stale reward definition.
- Grant, claim, quota, entitlement state, receipt, DB audit, and outbox share the same transaction.
- `markClaimedIfAvailable` checks state and version, and must verify the updated row count.
- Any error invalidating conditions must roll back the entire transaction.
- Grant ID is an internal identifier in this example, not by default a secret sufficient for redemption.

The "already CLAIMED" branch allows an authorized new request to receive the original result again. It does not increment quota, create a grant, or write another fulfillment request.

### 8.3. Idempotency still needs a unique constraint

`claimOrLoad` needs a unique key scoped like:

```text
(tenantId, authenticatedActorId, operation, idempotencyKey)
```

The digest binds the established campaign and beneficiary. Do not include request IDs or attempt IDs that change across retries in the intent content.

With this model, a new receipt only commits once a result exists. If a crash happens before commit, the receipt and effects roll back together. Competing requests must use a unique constraint and read the committed result, not use an "in-progress" cache and assume success.

Returning an old receipt must still check current permissions. Two accounts belonging to the same beneficiary may have different receipt scopes, yet the unique claim per beneficiary still prevents claiming an extra benefit.

### 8.4. Transactions and lock ordering

In the example, the main order is binding, entitlement, receipt, then campaign quota. Claim, revocation, and admin paths need a compatible protocol; multi-object commands need consistent lock ordering and deadlock handling.

Do not call external issuance services or wait on user input while holding locks. If using Spring, ensure calls pass through real transaction management and rollback configuration matches the exceptions. See [Spring — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

If eligibility evidence lives in an external system, a local transaction cannot lock it automatically. You need policies for snapshots, versions, revocation, or authoritative verification; do not keep assuming "all current conditions are locked".

## 9. Revocation, expiration, and policy changes competing with claims

### 9.1. Revoking an entitlement

Claim and Revoke must compete on the same eligibility right:

- Revoke commits while entitlement is still AVAILABLE first: claim must not be granted.
- Claim commits first: entitlement is already CLAIMED; handling benefit clawback afterward must follow a separate workflow.

Do not let Revoke set REVOKED and then have a worker using an old snapshot overwrite it back to CLAIMED.

If revocation and claim use two tables or two systems with no shared ordering point, merely reading an `eligible` flag before creating a grant provides no concurrency guarantee.

### 9.2. Expiration does not mean reward delivery failed

A claim accepted within the valid window may still be awaiting delivery after the campaign closes. The product must specify whether subsequent delivery is permitted.

Do not default to canceling an already-accepted claim just because the campaign is no longer open for new claims. Conversely, a new claim job sitting in a queue must not skip current deadline checks simply because the user clicked the button earlier.

If the requirement is that commit must complete before an absolute timestamp, design and evaluate that guarantee properly. A timestamp generated before waiting on a lock does not prove that condition.

### 9.3. Changing rewards or quota

When campaign policy changes, increment the version for impactful changes: eligibility, reward definition, beneficiary scope, or slot calculation.

Reducing capacity must not result in `allocatedCount > capacity`. Quota updates and claims must compete through the same authoritative resource.

Do not silently pick up a new reward definition after reserving a slot under an old version while skipping semantic checks. An accepted grant needs to store enough information to know exactly which benefit was issued.

## 10. Delivering benefits via external systems

### 10.1. DB claim and external issuance are two boundaries

```mermaid
flowchart LR
    U[Authenticated principal] --> C[Claim transaction]
    C --> D[Entitlement, quota, claim, grant, receipt, outbox]
    D --> W[Worker reads committed outbox]
    W --> P[Benefit issuance service]
    P --> R[Reconcile by claim ID or grant ID]
```

The worker must use a stable effect identifier as the deduplication basis on the receiving side. Do not generate a new provider request identity on each delivery attempt for the same grant.

An outbox message delivered multiple times must not issue multiple promo codes for the same claim. The receiver needs idempotency support or an appropriate reconciliation mechanism.

### 10.2. Unknown outcomes

Scenario:

1. External service already issued the benefit.
2. Response was lost.
3. Worker did not record DELIVERED state.

Handling is to query or retry using the same identity and the receiver's rules. Do not reset the entitlement back to AVAILABLE and create a new grant.

If the receiver has no idempotency, no result lookup, and no reliable reconciliation method, the application cannot promise a single external effect purely from a unique claim in the DB. Change the protocol or recovery workflow before promising that guarantee.

### 10.3. Claiming a benefit and redeeming it are two actions

A valid claim creating one grant does not automatically mean the reward code can only be used once at redemption. The redemption endpoint needs its own invariant, such as atomically transitioning UNUSED to REDEEMED.

Preventing double claim at issuance does not replace preventing double redeem at usage. Both steps should link via authoritative identifiers and sufficient history for reconciliation.

## 11. Incomplete fixes

| Measure | Why is it insufficient? |
|---|---|
| Disabling "Claim" button after first click | Does not block multiple tabs, multiple devices, or direct requests |
| SELECTing no claim then INSERTing | Two transactions both see none |
| Unique only on idempotency key | User changing the key creates a new intent |
| Unique only per beneficiary | Does not enforce campaign-wide quota |
| Enforcing only campaign-wide quota | One person can consume multiple slots |
| Generating code at provider before recording claim | Second code may already be issued before unique error |
| Locking entitlement with `synchronized` | Other instances and workers do not share the JVM lock |
| Resetting CLAIMED when email fails | Reopens claim right even though the old grant already exists |
| Retrying with a new claim ID | Receiver struggles to recognize the same effect |
| Single consumer per user | Multiple users still compete for the last slot |
| Deleting claims when receipts expire | Removes the guardrail from business history |

Rate limiting, multi-account controls, and alerting are useful for anti-abuse. They do not replace an atomic enforcement point for benefits and quota.

If using a lease for a worker to pick up a job, the lease is temporary processing authority for the worker, not the user's entitlement. An expired worker lease does not entitle the user to claim again. The stale worker must also be blocked at the write point if it keeps running after losing processing authority.

## 12. Testing double claims at the right scope

### 12.1. Same beneficiary, two keys

Prepare an AVAILABLE entitlement, a campaign with remaining quota, and two different command identities for the same beneficiary.

Run two concurrent transactions. After completion:

```text
accepted claims for beneficiary = 1
business grants = 1
quota increment = 1
entitlement = CLAIMED
new issuance outbox requests = 1
```

Responses may be one fresh success and one "already claimed", or both returning the same result per contract. What must be prevented is a second grant or quota consumption, not necessarily every second success response.

### 12.2. Two beneficiaries, one slot

Prepare two eligible entitlements for two people and a campaign with only one slot left. Assuming no other technical errors:

```text
new successful claims = 1
allocatedCount does not exceed capacity
only the allocated person has a grant
unallocated person's entitlement is not marked CLAIMED
```

Also test with two remaining slots: both must be able to succeed. A solution that accidentally locks or rejects everyone after the first request fails business requirements.

### 12.3. Test matrix

| Scenario | Expected outcome |
|---|---|
| Two requests, same key, same beneficiary | One effect, same original result |
| Two different keys, same beneficiary | Does not issue an extra grant |
| Two verified accounts for the same employee | Still one claim per beneficiary |
| Client self-declares someone else's beneficiary | Rejected or self-declared field not used for authorization |
| Entitlement belongs to another tenant | Cannot claim or read result |
| Same key but changed campaign | Intent conflict |
| Two people race for the last slot | Capacity is not exceeded |
| Exclusive asset claimed by two people | Only one owner per resource rules |
| Claim insert fails after quota increment | Quota and all changes roll back |
| Grant creation fails before commit | Does not leave entitlement CLAIMED without result |
| Response lost after commit | Retry receives old grant |
| Entitlement revocation commits before claim | Does not create a new grant |
| Policy changes between read and allocation | Version or locking protocol prevents using invalid config |
| Reward delivery worker retries | Does not issue additional benefit at provider |
| Provider issued but timed out | Reconcile with same identity; do not reopen entitlement |
| Old receipt purged per retention policy | Business claim still prevents re-claiming |
| Old worker continues after losing lease | Does not create or publish unauthorized results |
| Delivery status changes to failed | Does not automatically revert CLAIMED to AVAILABLE |

This table describes criteria for an implementation, not a claim that the example has been tested.

### 12.4. Creating concurrency in a test environment

Use the same database engine as production, separate connections, and a sufficiently sized connection pool. A latch or barrier before invoking handlers can help start them close together.

Avoid placing a barrier after transaction A already holds a lock that transaction B needs to reach the barrier. That situation can hang the test itself.

Re-read using a fresh transaction after attempts finish. Check claim, grant, quota, entitlement, receipt, and outbox together; if a test provider exists, verify the actual effect count there.

"Lost response after commit" must be simulated strictly after commit. Exceptions before commit only test rollback. For claims and quota, also test a case where one attempt rolls back to confirm the remaining attempt can still validly receive the slot.

## 13. Audit, history retention, and decisions to lock down

Audits should attach actor, beneficiary, tenant, campaign, entitlement, claim, grant, policy version, and outcome. Do not log secret redemption codes or full HR records purely for troubleshooting convenience.

Signals worth monitoring include the same beneficiary making multiple attempts, same key with different intents, abnormally linked multiple accounts, claims after revocation, and repeated UNKNOWN outcomes at issuance.

Receipt retention periods may differ from the period needed to retain business constraints. If the rule is once per entire campaign, purging receipts must not erase claim evidence and let users claim again. Keep history or an authoritative trace consistent with data policy.

Before deployment, determine:

- Does "once" apply to an account, beneficiary, campaign, or specific resource?
- By what mechanism does the server establish beneficiary and delegation authority?
- What is the eligibility evidence and how does revocation compete with claims?
- Which atomic point protects uniqueness and quota?
- When benefit delivery fails, which states are retryable?
- When the provider may have executed, which identifier is used for reconciliation?
- Can a slot be reused after cancellation, and does that allow the same person to claim again?
- Which API, worker, and admin paths must all enforce the invariants?
- Does the returned result describe the historical claim or current delivery status?

In the employee example, one eligibility right leads to one claim and one business grant. Multiple requests or multiple redeliveries may only continue fulfilling that benefit; they must not create additional claim rights.

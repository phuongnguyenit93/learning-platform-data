# Promotion audience — Protecting the eligible audience of a promotion

## 1. What question does promotion audience answer?

**Promotion audience** is the set of subjects a promotional campaign is permitted to target. A subject may be a customer account, a purchasing organization, or a clearly defined membership group. Determining which subjects belong to this set is part of business policy and must be enforced on the server.

For example, an enterprise sends a win-back offer to customers who have not transacted for a long time. People outside the group might see the promotional banner, learn the code, or receive a forwarded link. None of those automatically grant entitlement to the offer.

A logic flaw occurs when the system selects the right group for sending notifications yet allows any account knowing the code to apply the promotion. The messaging flow and the benefit-granting flow used two different rules.

Within business logic security, the following invariant must hold:

```text
Every benefit commitment for a campaign
  => the exact beneficiary belongs to the accepted audience
  AND the decision uses the right scope and policy version
  AND entitlement has not been revoked at the policy-defined commitment point.
```

Displaying a campaign may use suggestive data. Committing a benefit requires authoritative data and sufficient consistency to protect the invariant above.

## 2. Distinguishing audience, order eligibility, and action authorization

| Concept | Question answered | Example |
| --- | --- | --- |
| Marketing segment | What characteristics define a customer group for analysis or outreach? | Customers who viewed sports products |
| Promotion audience | Is this subject in the group permitted by the campaign? | Customers listed in the win-back offer batch |
| Order applicability conditions | Do the order and current context satisfy remaining rules? | Cart meets minimum spend, right items, valid time window |
| Object-level authorization | Is the actor allowed to operate on that order or account? | Whether a support agent may modify this customer's order |
| Usage rights and limits | Does the subject have remaining uses and the campaign have budget? | One use per customer; total budget not exhausted |

A segment used for advertising is not automatically an authorization source. Analytics data may lag, be partially incomplete, or be designed to tolerate approximations. If such a segment is used as the official audience, version publication, data completeness, and effective decision timing must be defined.

Being in the audience also does not guarantee a discount. An eligible-group customer may still fail minimum spend, have exhausted their usage limit, or have a conflicting promotion applied.

Conversely, holding admin or support privileges does not turn an employee into the beneficiary of a customer offer. Distinguish between:

- **Actor:** the principal performing the action, taken from server-side authentication context.
- **Beneficiary:** the subject actually receiving the benefit, typically derived from the order owner or purchasing organization.

In delegated flows, actor and beneficiary may differ. The system must authorize the actor on the target object, then evaluate the audience against the policy-defined beneficiary.

## 3. Writing an audience policy clear enough to verify

Consider an illustrative campaign `RECONNECT15`. The rules below are chosen for illustration, not as defaults for every campaign.

| Component | Illustrative policy |
| --- | --- |
| Beneficiary | Customer account owning the order |
| Scope | Same tenant and store configured on the campaign |
| Inclusion group | VIP customers at `T0`, **or** customers with prior payment and no new `PAID` order in the 90 days before `T0` |
| 90-day boundary convention | Returning group requires `lastPaidAt <= T0 - 90 days`; at least one prior payment |
| Audience selection method | Freeze the inclusion group in a published snapshot with a specific version |
| Exclusion group | Staff accounts or test accounts per the audience version's exclusion data |
| Current guards | Account is active, verified, not blocked, and not revoked from the program |
| Precedence | Exclusion or revocation takes precedence over inclusion |
| Final check point | Immediately when creating the benefit commitment for the order; successful commitment is persisted in the business transaction |
| Post-commitment | Do not retroactively alter an old commitment merely because the audience updates; revoking an existing commitment, if any, is a separate workflow |

The example policy distinguishes two kinds of data:

1. Inclusion and exclusion groups frozen in an audience version.
2. Safety conditions that must still hold at commitment time, such as blocked accounts or revoked access.

A customer who was VIP at `T0` losing VIP status later does not automatically remove their membership in this snapshot. Conversely, a currently blocked account is still rejected even if it appeared in the earlier snapshot.

If the business wants becoming staff after `T0` to also disqualify a customer immediately, staff status must be included in current guards or trigger a revocation event. Never change the policy phrasing while still deciding from the old snapshot alone.

### 3.1. Inclusion and exclusion rules

The example policy expression can be written as:

```text
inclusion = VIP_AT_T0 OR RETURNING_INACTIVE_AT_T0
exclusion = STAFF_AT_T0 OR TEST_ACCOUNT_AT_T0
currentGuards = accountActive AND accountVerified AND NOT accountBlocked

audienceAllowed = correctScope
                  AND inclusion
                  AND NOT exclusion
                  AND currentGuards
                  AND NOT programRevoked
```

In the returning group, the condition is having paid before **and** having gone long enough without a new payment. An account that has never purchased must not be inferred as a returning customer simply because `lastPaidAt` is null.

For unknown data, never simply substitute `false` everywhere. If `accountBlocked` could not be read and gets defaulted to `false`, the expression `NOT accountBlocked` inadvertently grants access.

### 3.2. Using three outcomes instead of an ambiguous boolean

| Outcome | Meaning | Behavior at commitment step |
| --- | --- | --- |
| `ALLOW` | Sufficient evidence that the subject is in the audience and required conditions hold | Proceed to check order conditions, usage limits, and budget |
| `DENY` | Evidence of not being in the group, being excluded, out of scope, or revoked | Do not create benefit commitment |
| `INDETERMINATE` | Missing required data, snapshot not yet published, or decision source unreadable | Do not grant benefit; return appropriate status for retry or error handling |

An indeterminate result must not be treated as eligible. However, it also should not be permanently persisted as “customer not in group,” since the cause may be a transient service outage.

When a denying condition is already known, such as wrong tenant or revoked entitlement, that condition is sufficient to block the benefit. There is no need to wait for other data sources to recover to consider the request rejected.

## 4. Identifying the exact subject and data sources

### 4.1. A subject is a scoped key

An identifier like `customer-42` may not be globally unique. The key used to look up audience membership should express full scope:

```text
(tenant_id, subject_type, subject_id)
```

In the example there are only customer accounts, so `subject_type` may be fixed in the model. For organizational audiences, an organization key must be distinct from an individual account key, even when the identifier strings match.

Never use unverified email addresses, display names, or phone numbers as definitive proof that two records represent the same subject. Those values can change, be recycled, or normalize differently. Account merging requires an explicit entitlement-transfer workflow; do not copy audience membership merely because a contact attribute matches.

### 4.2. Which data is used to decide?

| Data | Authoritative source for commitment step | Data insufficient to grant entitlement |
| --- | --- | --- |
| Actor | Server-side authenticated session and permission info | Arbitrary `actorId` in the request |
| Beneficiary | Authorized order owner or purchasing organization | Client-selected `customerId` |
| Tenant and store | Scoped order object and campaign configuration | Unverified tenant header or parameter |
| Inclusion group | Membership in a published audience version | Segment name in cookie or local storage |
| Verification status | Account service or record responsible for that status | Flag `verified=true` sent from browser |
| Block or revocation | Current control source with appropriate consistency guarantees | Stale replica not reflecting revocations |
| Personal code entitlement | Grant record bound to the exact subject | Knowing the code or having a forwarded email |

A request may simply express intent:

```http
POST /orders/order-203/confirm-promotion
Idempotency-Key: promotion-attempt-903
Content-Type: application/json

{
  "campaignCode": "RECONNECT15",
  "expectedOrderVersion": 8
}
```

The server extracts the actor from the session, loads the order within authorized scope, verifies action permissions, and derives the beneficiary from the order. Only then does it select the campaign and corresponding audience.

Client-sent fields such as `audienceId`, `segment=VIP`, `beneficiaryId`, or `audienceApproved=true` must never replace server-side evaluation. If an API intentionally allows selecting a purchasing organization, that selection must be authorized as a business-object change before evaluating promotions.

## 5. Choosing dynamic audience vs. point-in-time snapshot audience

Both design approaches are valid when policy and technical guarantees align.

| Characteristic | Dynamic audience | Snapshot audience |
| --- | --- | --- |
| Determination method | Evaluates conditions against current data at a defined point | Looks up a set of subjects frozen at a point in time |
| Example | Active paid-plan subscribers | VIP customers on campaign launch day |
| When data changes | Subjects can enter or leave the group | Membership of a frozen version does not auto-change |
| Primary risk | Reading data at mismatched times or stale updates | Using wrong version, incomplete data, or forgetting revocation |
| Evidence to store | Rule version and key facts at evaluation time | Audience version, subject, and membership lookup result |

### 5.1. Snapshot does not mean ignoring all subsequent changes

A policy may freeze marketing conditions while still checking revocation or blocked status at redemption time. This is an explicit policy choice, not an excuse to arbitrarily mix old and new data.

With `RECONNECT15`, the system does not recalculate inactivity duration at every confirmation because the inclusion group was frozen at `T0`. It still reads current account status and program revocation. These two check types should be named and logged separately.

If the business shifts to requiring the customer to still be inactive for 90 days at confirmation time, that is a different policy. It requires a new version, user-facing explanation, and impact assessment on existing commitments.

### 5.2. Publishing a complete snapshot

A snapshot is often built in multiple batches. While loading the first batch, not finding a customer in that batch does not prove the customer is absent from the final set.

A publication flow can be:

```mermaid
stateDiagram-v2
    [*] --> BUILDING: Create audience version
    BUILDING --> VALIDATED: Check structure and completeness
    VALIDATED --> RELEASED: Release for commitment step
    BUILDING --> REJECTED: Source or ingestion error
    VALIDATED --> REJECTED: Fails release criteria
    RELEASED --> RETIRED: Retire from new commitments
```

Only the `RELEASED` version is used to evaluate membership in the example. `BUILDING` must not be used as a complete allowlist. A manifest table can record the source version, expected batch count, record count, freeze timestamp, and release state.

When publishing a new version, the version pointer used by the campaign must switch consistently. Never read the inclusion list of a new version alongside the exclusion list of an old version.

An empty set must have a concrete meaning. For a targeted campaign, an empty inclusion set means nobody receives it, or the configuration is invalid if policy forbids empty sets. It does not mean “applies to all customers.” Public campaigns should have an explicit `PUBLIC` mode, separately configured and authorized.

## 6. Java example: evaluating a frozen audience

The example uses Java 17 and illustrates only the decision logic over data prepared by the application layer. It does not load data, check usage limits, or check order authorization itself. The records below are not DTOs permitted to be bound directly from clients.

`Facts` contains membership for the exact snapshot and read results of current conditions. `ReadState.COMPLETE` is assigned only when all required data was successfully read per the data source contract. Membership sets are supplied as immutable collections.

```java
import java.util.Objects;
import java.util.Set;

public final class PromotionAudience {
    public enum IncludeGroup {
        VIP_AT_T0,
        RETURNING_INACTIVE_AT_T0
    }

    public enum ExcludeGroup {
        STAFF_AT_T0,
        TEST_ACCOUNT_AT_T0
    }

    public enum ReadState {
        COMPLETE,
        UNAVAILABLE
    }

    public enum Outcome {
        ALLOW,
        DENY,
        INDETERMINATE
    }

    public record Subject(
        String tenantId,
        String customerId
    ) {}

    public record Policy(
        String tenantId,
        String campaignId,
        long audienceVersion,
        boolean released
    ) {}

    public record Facts(
        String tenantId,
        String campaignId,
        long audienceVersion,
        String customerId,
        ReadState readState,
        Set<IncludeGroup> includedBy,
        Set<ExcludeGroup> excludedBy,
        boolean accountActive,
        boolean accountVerified,
        boolean accountBlocked,
        boolean programRevoked
    ) {}

    public record Decision(Outcome outcome, String reason) {}

    public static Decision evaluate(
        Subject subject, Policy policy, Facts facts
    ) {
        Objects.requireNonNull(subject);
        Objects.requireNonNull(policy);

        if (!hasText(subject.tenantId())
                || !hasText(subject.customerId())
                || !hasText(policy.tenantId())
                || !hasText(policy.campaignId())
                || policy.audienceVersion() < 1) {
            return deny("INVALID_CONTEXT");
        }
        if (!subject.tenantId().equals(policy.tenantId())) {
            return deny("OUT_OF_SCOPE");
        }
        if (!policy.released()) {
            return unknown("AUDIENCE_NOT_RELEASED");
        }
        if (facts == null) {
            return unknown("FACTS_UNAVAILABLE");
        }

        boolean correctlyBound =
            policy.tenantId().equals(facts.tenantId())
            && policy.campaignId().equals(facts.campaignId())
            && policy.audienceVersion() == facts.audienceVersion()
            && subject.customerId().equals(facts.customerId());

        if (!correctlyBound) {
            return deny("FACTS_BINDING_MISMATCH");
        }

        // Known exclusions can deny even when another read failed.
        if (facts.programRevoked()) {
            return deny("PROGRAM_REVOKED");
        }
        if (facts.accountBlocked()) {
            return deny("ACCOUNT_BLOCKED");
        }
        if (facts.excludedBy() != null && !facts.excludedBy().isEmpty()) {
            return deny("EXCLUDED_GROUP");
        }

        // False primitive fields must never turn incomplete facts into ALLOW.
        if (facts.readState() != ReadState.COMPLETE
                || facts.includedBy() == null
                || facts.excludedBy() == null) {
            return unknown("INCOMPLETE_FACTS");
        }
        if (!facts.accountActive() || !facts.accountVerified()) {
            return deny("ACCOUNT_NOT_READY");
        }

        boolean included =
            facts.includedBy().contains(IncludeGroup.VIP_AT_T0)
            || facts.includedBy().contains(
                IncludeGroup.RETURNING_INACTIVE_AT_T0);

        if (!included) {
            return deny("NOT_IN_AUDIENCE");
        }
        return new Decision(Outcome.ALLOW, "AUDIENCE_MATCHED");
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    private static Decision deny(String reason) {
        return new Decision(Outcome.DENY, reason);
    }

    private static Decision unknown(String reason) {
        return new Decision(Outcome.INDETERMINATE, reason);
    }
}
```

A customer in both `VIP_AT_T0` and `STAFF_AT_T0` is denied because exclusion takes precedence. A customer in no inclusion group is denied even if the account is verified. Facts for the right customer under the wrong `audienceVersion` are also never used to grant access.

The example uses a single completeness flag for the whole facts bundle to keep the model concise. If a system needs to report the state of each source separately, types such as `KNOWN_TRUE`, `KNOWN_FALSE`, `UNKNOWN` or per-condition read results can be used. Never let default boolean values mask data read errors.

The `released` flag in the example indicates that the audience is ready to serve decisions. Campaign status, schedule, store, cart rules, and usage limits remain separate checks. `ALLOW` from this function only permits continuing the flow, not issuing the final discount.

## 7. Binding the decision to the business commitment point

### 7.1. Do not check only on the listing page

Endpoints can serve different purposes:

- Suggested campaign list: helps customers discover offers.
- Detail or quote page: explains eligibility against currently available data.
- Confirming an offer on an order: creates an entitlement or benefit with business value.
- Callback or completion step: consumes the reserved entitlement per the state machine.

You cannot protect step three merely by filtering campaigns out of the list in step one. A request hitting the confirmation API directly must still run full verification.

If the detail page is public content, being able to read it does not mean being entitled to the offer. If the campaign itself is private information, read endpoints also require separate access control to avoid leaking customer lists or internal campaigns.

### 7.2. Commitment flow with data in the same transaction boundary

The pseudocode below illustrates check placement. It assumes critical data can be coordinated within the same database or a mechanism with equivalent guarantees.

```text
confirmPromotion(actor, orderId, campaignCode, expectedVersion, key):
    begin transaction

    load order in actor's authorized scope
    authorize actor to confirm this order
    derive beneficiary from the order

    claim idempotency key scoped to actor + tenant + operation
    bind key to order, expected version and requested campaign
    if an identical intent already committed:
        return its stored result after access checks
    reject the same key with a different intent

    acquire campaign and beneficiary decision guards in a fixed order
    lock order; verify state, ownership and expected version
    load the campaign and its released audience version
    load complete membership for that beneficiary and version
    load current account restrictions and program revocation

    evaluate audience
    continue only for ALLOW
    check campaign time, store, cart conditions and stacking rules
    reserve usage rights and budget atomically

    persist promotion commitment and its audience evidence
    persist resulting order state and idempotent result
    commit
    return stored result
```

Authorization checks and beneficiary derivation must be re-verified when locking or checking the order version, since the order owner or state may change between the initial read and the commitment point.

### 7.3. Contention between revocation and confirmation

Consider this scenario:

```text
A: reads that the customer has not been revoked
B: revokes the customer's access and commits
A: creates a benefit commitment based on the stale read
```

If policy requires blocking all new commitments after revocation, A's stale read is insufficient. Both revocation and commitment paths must contend on the same coordination point, such as a stable customer/campaign guard record, or use versioning and conditional updates with equivalent guarantees.

Valid ordering is determined at the consistency-guaranteed commitment point:

- Revocation completes before commitment creation: the new request must be rejected.
- Commitment completes before revocation: handle the existing commitment under a separate policy; do not assume revocation automatically voids it.

A transaction annotation alone does not prove this ordering. One must inspect what data is read, how locks are taken, isolation levels, and whether all revocation paths participate in the same protocol.

If a revocation record does not yet exist, querying and finding nothing does not automatically prevent another transaction from inserting that record in all databases. A stable existing guard or equivalent anti-conflict mechanism avoids relying on that assumption.

### 7.4. Do not equate retry with a new commitment

A request resent after a successful commit should receive the prior result under the idempotency contract. It neither creates extra entitlement nor becomes a new commitment simply because the previous response was lost.

For uncommitted intents, retrying must re-evaluate current conditions. Never use an `ALLOW` record from a failed attempt as a permanent pass to bypass revocation.

If the business wants to cancel reserved entitlements when a customer is removed from the audience, an explicit state machine and cancellation workflow are required: define cancellable states, handle in-flight payments, and prevent stale callbacks from restoring cancelled entitlements.

## 8. Caches, tokens, and multi-service architectures

### 8.1. Caches must be bound to the full context

An audience decision cache key may require:

```text
tenant_id
campaign_id
audience_version
subject_type + subject_id
revision of current conditions if the decision relies on them
```

Using only `campaignCode` as the key can cause one customer's result to be served to another customer or tenant. Using only `customerId` can mix decisions across two campaigns.

Immutable snapshot membership can be cached by exact version. Current revocation and block status have different requirements. Short TTLs only bound the staleness window; they do not guarantee immediate revocation across all commitments.

If the system accepts a revocation delay window, that must be explicitly defined in policy. If immediate revocation is required for new commitments, the final step must read or verify the version from an authoritative source using an appropriate consistency protocol.

When a snapshot changes versions, ensure old negative decisions do not linger under keys lacking the version. Caching `NOT_IN_AUDIENCE` in the wrong context is also a business flaw, even though it does not directly grant extra benefits.

### 8.2. Signed tokens do not replace current authorization

A signed offer link helps prevent tampering with its payload. If a token is used as entitlement proof, it must bind to purpose, issuer, beneficiary, tenant, campaign, audience or grant version, expiration, and an identifier for usage tracking if needed.

The server must still verify the token is used for the right action and right subject. A token signed for customer A must not be accepted on customer B's order solely because the signature is valid.

Signatures do not by themselves solve:

- A token being forwarded to someone else.
- Entitlement being revoked after token issuance.
- A token being replayed to create additional commitments.
- The order or beneficiary having changed.
- Budget and usage limits being exhausted.

If the product intentionally supports transferable offers, a dedicated entitlement-transfer model is needed. Do not silently turn every personal code into a transferable entitlement simply because anyone possessing the code can call the API.

### 8.3. When audience and checkout belong to separate services

If a `checkAudience` call returns `ALLOW` and checkout then writes the order in another database, a window remains in which entitlement can be revoked. Those two operations do not automatically form an atomic transaction.

One option is for the entitlement-owning service to issue a time-bounded decision or grant bound to the order and subject, explicitly defining what commitments have been secured. Grant redemption checks state or consumes conditionally; on downstream failure, a release or compensation flow runs.

Another option is designating a final coordination point at one service responsible for the invariant, with other services honoring that contract. Regardless of choice, explicitly specify the ordering between revocation, grant issuance, and order creation. Best-effort sync events or a single cache read are not substitute guarantees.

## 9. Protecting audience creation and editing paths

Vulnerabilities do not lie solely in buyer APIs. If someone with report-viewing permissions can also edit an active audience, they can add their own account to the beneficiary group.

Separate permissions for operations with different impact:

| Operation | Protection requirement |
| --- | --- |
| View audience counts | Return information only within authorized scope |
| View detailed list | Check customer data permissions; prevent list leaks via export |
| Author rules and import lists | Check tenant scope, subject type, and source format |
| Publish version | Check permission to modify active policy; log actor and version |
| Switch campaign to public | Dedicated action, never inferred from empty lists or config errors |
| Revoke or grant exceptions | Specific permission, reason, and audit trail; follow commitment protocol |

Do not allow browser requests to pass `skipAudienceCheck=true` to bypass all conditions. If valid customer-support exceptions exist, model them with a scoped exception permission or program with limits and clear evidence.

### 9.1. Common pitfalls during list import

- Rows missing `tenant_id` get assigned to an inappropriate default tenant.
- Duplicate records inadvertently multiply granted entitlements.
- Email columns are used as account keys without resolving identity mismatches.
- An import fails mid-way yet the version still gets published.
- Exclusion sets are skipped because their source timed out.
- Invalid rules are turned into “match all” by the evaluator.
- An older slow-finishing import overwrites the pointer to a newer version.

Publishing must verify the right source version, completeness, scope, and conflicts with concurrent releases. Previewing inclusion, exclusion, and overlap counts helps operators understand impact before activation per organizational process.

### 9.2. Membership locks are not usage-limit locks

For snapshots, a unique constraint on `(tenant, campaign, audienceVersion, subject)` avoids duplicate memberships when modeling one row per subject. If a subject has multiple qualification reasons, those reasons can be stored in a child structure with an appropriate key.

That membership constraint does not prevent a customer from receiving benefits twice. Usage limits still require an entitlement ledger or consumption records with separate keys and transactions. Audience proves “who is in the group”; the usage ledger proves “how much has been reserved or used.”

## 10. Scenarios to test

Tests must inspect both API responses and committed data. A proper rejection message in the UI is insufficient if the request still creates a grant or discounted order in the backend.

| Scenario | Test data or action | Expected outcome |
| --- | --- | --- |
| Direct API call | Out-of-group account learns code and skips suggestion page | No benefit commitment created |
| Spoofed segment | Client sends `segment=VIP` or `audienceApproved=true` | Does not alter server-side outcome |
| Valid VIP group | Customer has exact-version membership, not excluded | Audience allows; still must pass order conditions |
| Overlap of two groups | Customer is both VIP and test account | Exclusion wins over inclusion |
| Never purchased | No `lastPaidAt`, not VIP | Not automatically classified as returning customer |
| Time boundary | Last payment at exact `T0 - 90 days` | Included per chosen boundary convention |
| Wrong tenant | Same customer ID string in a different tenant | Does not share membership or cache |
| Wrong beneficiary | A acts on B's order or swaps beneficiary after quote | Authorization and audience checked against actual beneficiary |
| Delegated staff | Actor is support staff, beneficiary is customer | Does not use actor's membership to grant to customer |
| Forwarded token | A's token used on B's order | Rejected due to subject mismatch |
| Snapshot still loading | Customer not yet present in ingested batches | Does not decide against an incomplete set |
| Version mismatch | v3 membership used with campaign on v4 | Does not grant access from version-mixed data |
| Empty inclusion set | Complete targeted snapshot with 0 subjects | Does not open campaign to all customers |
| Missing exclusion set | Exclusion source unreadable | Does not grant access based on inclusion group alone |
| Another user's cache | Two customers invoke the same code consecutively | Does not reuse prior customer's ALLOW result |
| Revoked after preview | Preview offer then revoke before commitment | New commitment blocked per policy |
| Concurrent revocation | Coordinate revocation and confirmation to contend | Outcome obeys ordering at commitment point |
| Replay after success | Commit completes but response lost, retry with same key | Returns old result; grants no extra entitlement |
| Retry after failure | First attempt did not commit, customer then revoked | New attempt does not reuse old ALLOW decision |
| Two different keys | Two orders for same eligible customer | Audience passes, yet usage limit still enforced separately |
| Unauthorized import | Report-viewer role attempts to publish audience | Blocked before changing active version |

### 10.1. Concurrency tests must verify ordering and side effects

For revocation and confirmation, synchronization points can be placed in the test environment to force two controlled orderings:

1. Revocation commits before confirmation is allowed to create a commitment.
2. Confirmation commits before revocation takes effect.

Verify the right outcome for both orderings per policy. Beyond response codes, check the commitment record, audience version, revocation revision, and reserved or used usage counts.

When a confirmation transaction rolls back, no consumable benefit may remain as if committed. If a grant was issued across another service, also test release or reconciliation flows per the chosen distributed model.

### 10.2. Useful properties for the decision evaluator

Under the same policy and holding other facts constant:

- Adding an exclusion reason must never turn a denial into an allowance.
- Changing tenant or beneficiary to a value mismatching facts must never produce `ALLOW`.
- Changing element order in membership sets must not change the decision.
- Omitting a required source from facts must not retain `ALLOW` via default values.
- Membership from one version must not automatically satisfy a policy requiring another version.
- When all data is complete, a customer belonging to no inclusion group must receive `DENY`.

These properties test the decision function. Object-level authorization, caches, imports, and transactions require testing at their respective integration boundaries.

## 11. Explaining decisions without leaking customer lists

A message like “This offer does not apply to the current account” can be appropriate for targeted campaigns. There is no need to return internal group names, invited account names, or full abuse-scoring reasons.

Indeterminate errors, such as inability to read the audience, should have distinct codes so clients know they can retry. Never fall back to making the offer public; nor silently charge a higher amount than the customer confirmed when an offer cannot apply.

To explain a commitment later, the decision record may contain:

- Request, order, tenant, actor, and beneficiary identifiers within authorized log access scope.
- Campaign, policy version, and audience version used.
- Outcome `ALLOW`, `DENY`, or `INDETERMINATE` with internal reason code.
- Revision or reference to revocation data and account state at decision time.
- Grant or commitment reference and transaction outcome.

Store only data necessary for explanation and reconciliation. Never copy the entire audience list into every log, log access tokens, or use email addresses as per-customer metric labels.

Monitoring spikes in `FACTS_BINDING_MISMATCH`, missing-data errors, rate of out-of-group accounts trying the same code, and version conflicts helps detect integration bugs or abuse. Rate limits slow code guessing and abnormal load, but never replace audience checks at benefit issuance.

## 12. Implementation anti-patterns to avoid

| Anti-pattern | Vulnerability or discrepancy introduced | Better design approach |
| --- | --- | --- |
| Email only the target group; API accepts anyone knowing the code | Audience exists only in the messaging channel | Check membership by beneficiary at commitment |
| Trusting segments inside a JWT indefinitely without refresh policy | Stale group roles keep granting access after changes | Define freeze point, TTL, and needed live checks |
| Taking customer ID from client to look up membership | Allows claiming another account's eligibility | Derive beneficiary from an authorized object |
| Empty list or parse error treated as all customers | Data error widens entitlement | Distinguish `PUBLIC`, empty set, and config errors |
| Reading new inclusions with old exclusions | Produces decisions that never existed in any complete version | Publish and query consistently by version |
| Returning `true` when the segment service times out | Outage becomes an offer-granting bypass | Return indeterminate and create no commitment |
| Using TTL while claiming immediate revocation | Leaves a window accepting stale data | Check live source at required consistency point |
| Revoking by merely deleting from cache | Backing source can still re-issue entitlement | Persist authoritative revocation state, then invalidate replicas |
| Treating valid audience as having remaining uses | Eligible customer can claim multiple times | Protect usage limits and consumption state machine separately |
| Editing a published snapshot version in place | Cannot reconstruct past decisions | Create a new version and record change history |

## 13. Applying to a real-world campaign

When reviewing a targeted campaign, clearly define the beneficiary, identifier scope, inclusion groups, exclusion groups, and unknown-data handling. Next, pin down when membership is evaluated, what data must still hold at benefit issuance, and whether revocation affects new commitments only or also existing entitlements.

Then trace the path from request to committed data: actor authorization on the order, where beneficiary is derived, which audience version is selected, whether caches carry full context, and whether revocation contends properly with the commitment step.

A campaign with solid audience protection preserves the right beneficiary group even when codes are shared, clients call APIs directly, segment data lags, or concurrent requests race. That requires enforcing object rules in the business flow alongside the relevant authorization, transaction, idempotency, and usage-limit controls.

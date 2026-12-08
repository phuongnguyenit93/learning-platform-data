# Reputation and Trust Signals

## 1. Why Is Reputation a Business Asset?

In the **Business Assets** chapter of the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), assets requiring protection are not limited to money, inventory, or private data. **Reputation** and **trust signals** can also determine what users buy, whom they choose, and whether they continue using the platform.

A marketplace may use star ratings, review counts, order completion rates, and seller badges to support decisions. Another application may use “verified” labels, contribution scores, or request-handling histories.

If these signals can be fabricated, altered, or miscounted, abusers can:

- Manufacture a trustworthy image to win more orders or privileges.
- Damage competitors' reputations with ineligible contributions.
- Reuse old evidence for another object or content.
- Submit duplicate requests to inflate review counts.
- Edit content after moderation while retaining the previously approved label.
- Cause users to interpret a badge more broadly than what the system actually verified.

These are business logic security problems: individual requests may be syntactically valid and come from authenticated accounts, yet the sequence of actions produces a false assertion of trustworthiness.

The goal is protecting **the meaning, provenance, scope, and consistency of signals**, while keeping clear boundaries on what the system can actually prove.

## 2. Distinguishing Reputation, Signals, and Evidence

### 2.1. Three Related but Distinct Concepts

**Reputation** is the accumulated perception of a subject, product, or organization. It is shaped by real-world experience, displayed information, and how the system aggregates data.

**Trust signal** is information presented by the system so others can evaluate trustworthiness, such as an average rating or a badge.

**Evidence** is data with provenance and context supporting a specific claim: a delivery event, verification result of an attribute, moderation decision, or transaction history.

The relationship can be pictured as:

```text
Authoritative evidence
    → apply policy
    → create or update signal
    → influence user perception and decisions
```

Errors at any step can harm reputation or erode trust in the platform itself.

### 2.2. Every Signal Must Carry a Clear Claim

| Signal | What Can Be Asserted Under Policy | What Cannot Be Automatically Inferred |
| --- | --- | --- |
| “Verified Purchase” | Transaction evidence meets platform rules and binds to reviewer and product | That the review text is accurate or unbiased |
| Average rating | Aggregated result of eligible contributions per published formula | That all customers are represented or the product fits everyone |
| “Verified Info” | A specific attribute was checked by a defined process | That all attributes, behavior, and capabilities of the subject are trustworthy |
| Seller badge | Criteria defined for the badge are met within corresponding scope and window | That every future transaction will succeed |
| Years active | Account or subject has stored history back to that milestone | That the same operator always controlled it or had no violations |
| Completed transactions | Counted transactions reached the rule-defined status | That each transaction corresponds to an independent customer |

A secure system does not turn narrow evidence into an absolute guarantee. For instance, checking an email address is insufficient to display “fully verified seller”.

### 2.3. Signal Correctness Does Not Equal Human Truth

The system can ensure a review came from an account tied to an eligible transaction. Usually it cannot guarantee from that alone that the author is independent from the seller, unbribed, or objective.

Separate:

- **Enforceable guarantees:** evidence provenance, operation authorization, eligibility conditions, uniqueness, and aggregation formulas.
- **Risk assessment:** collusion indicators, content quality, or hard-to-verify links across multiple accounts.

Conflating these two layers easily creates overly broad badges and defenses that look stronger than they really are.

## 3. Running Example: Product Reviews Backed by Purchase Evidence

This lesson uses a product review system within a tenant. To reason concretely, the illustrative policy is:

1. Only a buyer linked to a paid and delivered order line may create an eligible review.
2. Each `(tenantId, buyerId, productId)` tuple has at most one active review. Buying multiple orders does not create extra independent score votes for the same account and product.
3. Rating is an integer from 1 to 5.
4. Only content that passed the system's publication workflow, at the exact approved revision, is publicly displayed and included in aggregate scores.
5. When editing rating or body, the new revision must pass the publication workflow again; the old decision does not carry over automatically.
6. Accounts linked to the selling organization in platform-managed data cannot create self-attesting reviews for that organization's products.
7. Post-delivery refunds do not automatically erase purchase history or remove negative reviews. Hiding, excluding from aggregation, or revoking labels must follow dedicated defined reasons and workflows.

Condition 7 prevents one distortion: sellers issuing refunds so the system automatically deletes unfavorable reviews even though the customer genuinely experienced the product.

This is a policy choice for the example. Another system may choose different rules, provided they are clearly documented and consistently enforced.

### 3.1. Core Data

```text
Review
    tenantId
    reviewId
    buyerId
    productId
    purchaseLineId
    rating
    body
    contentRevision
    approvedRevision
    publicationStatus
    eligibilityStatus
    rowVersion

PurchaseEvidence
    tenantId
    purchaseLineId
    buyerId
    productId
    transaction eligibility confirmation event
    evidence source and identifier

ProductRatingProjection
    tenantId
    productId
    publishedCount
    ratingSum
    projectionVersion
```

`publicationStatus` describes publication state. `eligibilityStatus` describes whether the contribution is eligible to participate. Both dimensions must be considered explicitly, though a simple implementation may represent them with a combined state model.

### 3.2. Signal Flow

```mermaid
flowchart LR
    T[Transaction Evidence] --> E[Authorization & Eligibility Check]
    E --> R[Versioned Review]
    R --> M[Publication Decision]
    M --> C[Eligible Contribution]
    C --> P[Score Aggregation]
    P --> U[Displayed Score & Labels]
    R --> A[History & Evidence]
    M --> A
    C --> A
```

Every arrow is a boundary to guard. The frontend must not pick an arbitrary `purchaseLineId` and tell the server to attach a “Verified Purchase” label.

## 4. Invariants to Protect

### 4.1. Evidence Must Match Subject and Object

For eligible review `r` and evidence `e`:

```text
r.tenantId = e.tenantId
r.buyerId = e.buyerId
r.productId = e.productId
r.purchaseLineId = e.purchaseLineId
```

Beyond identifier matching, evidence must prove transaction status per policy. An order line created but unpaid or undelivered fails the example's condition.

Identifiers from a request only point to the object to inspect. They do not prove the caller owns the transaction.

### 4.2. One Subject Must Not Create Extra Contributions Outside Policy

In the example:

```text
Active review count for (tenantId, buyerId, productId) <= 1
```

This differs from “one review per idempotency key”. A user can rotate keys or send two concurrent requests.

“Active” must be defined when soft deletes or history exist. You can maintain one primary record per triple and store revisions separately instead of letting users create unlimited new records after each deletion.

### 4.3. Publication Decisions Must Bind to the Exact Content

```text
review is published
⇒ valid publication decision
   ∧ approvedRevision = contentRevision
```

If a review was approved at revision 3 and content moves to revision 4, the system must not continue treating the revision 3 decision as applying to revision 4.

### 4.4. Aggregate Scores Must Compute from the Exact Contribution Set

Let `EligiblePublished(p)` be the set of reviews for product `p` that are both eligible and published at their approved revision:

```text
publishedCount(p) = cardinality of EligiblePublished(p)

ratingSum(p) = sum of ratings in EligiblePublished(p)

If publishedCount > 0:
    average = ratingSum / publishedCount
If publishedCount = 0:
    no score yet; do not interpret as 0 stars
```

Since ratings range from 1 to 5:

```text
publishedCount >= 0
publishedCount <= ratingSum <= 5 × publishedCount
```

These inequalities are only basic consistency checks. Wrong totals can still lie within valid bounds; reconciling against source data is required to verify the contribution set is accurate.

### 4.5. Signals Must Match Scope and Validity

A badge granted to one store does not automatically apply to every other store managed by the same owner. Evidence for one product does not automatically apply to a newly substituted product.

For time-bounded badges:

```text
displayed as valid
⇒ exact subject
   ∧ exact claim type
   ∧ meets validity conditions
   ∧ not revoked per policy
```

The system must also distinguish a **historical event** from a **current assertion**. “Completed a transaction last month” and “currently meets all trusted seller criteria” carry different validity requirements.

## 5. Abuse Patterns to Include in Threat Modeling

| Abuse Pattern | Logic Flaw Exploited | Affected Asset |
| --- | --- | --- |
| Reviewing with someone else's order | Only checking `purchaseLineId` exists | Authenticity of contribution source |
| Creating multiple reviews for one eligibility | Missing business uniqueness | Score, count, and ranking |
| Self-attaching badges | Letting clients set verification flags or badge codes | Meaning of the signal |
| Editing after moderation | Decisions not bound to `contentRevision` | Quality and integrity of public content |
| Using multiple accounts for fake influence | Equating accounts with independent people | Representativeness of reputation |
| Colluding via formally valid trades | Transaction rules narrower than the implied claim | Reliability of reviews |
| Deleting and recreating to recount | Soft delete or restore drops contribution identity | Aggregation formula |
| Replaying publication events | Consumer increments count on every received event | Projection accuracy |
| Applying labels to wrong product or tenant | Unscoped evidence binding | Target object's reputation |
| Admins arbitrarily editing scores | Overly broad operational rights, missing audit trail | Both data and trust in platform |

**Sybil** describes a single actor controlling multiple identities to create the appearance of many independent participants. Limiting one review per account and product only caps accounts; it does not prove each account is a distinct person.

Similarly, requiring real transactions proves an eligibility condition, yet does not by itself eliminate collusive trades or undisclosed sponsored content per platform policy.

The right modeling approach defines what hard controls can guarantee, then layers risk detection and review workflows for what cannot be settled by a single check.

## 6. Authoritative Sources and Object-Level Authorization

### 6.1. What the Client May Send

Clients may submit desired content, such as:

```text
productId
purchaseLineId proposed as evidence
rating
body
expectedContentRevision when editing
idempotencyKey
```

The server must independently determine or verify:

```text
tenantId and buyerId from authenticated identity context
authority over active review
relationship among purchaseLine, buyer, and product
transaction eligibility conditions
self-review relationship per policy
publication status
evidence label
contentRevision and rowVersion
inclusion in aggregate score
```

Disallow mass assignment of fields such as `verifiedPurchase`, `approvedRevision`, `publicationStatus`, `ratingSum`, or `publishedCount`. Mass assignment here means automatically binding fields the caller has no right to decide from the request into persistence models.

Renaming a field to `trusted` or placing it in a separate DTO offers no guarantee if it is still bound from client data.

### 6.2. Commands Require Distinct Permissions

| Action | Typical Permission Scope |
| --- | --- |
| Create review | Eligible buyer on corresponding product |
| Edit review | Review owner, matching revision and allowed status |
| Publish or hide | Moderation role with proper scope and justified decision |
| Grant badge | Component or staff authorized to verify that exact evidence type |
| Revoke badge | Workflow authorized to revoke on the specific object |
| Recalculate scores | Controlled task applying canonical formula and source data |

Sellers should not directly edit star ratings or strip negative reviews from aggregate scores. Content reports filed by sellers are review requests, not deletion decisions.

An admin account also should not implicitly hold every power to alter evidence. Separating review/moderation permissions from operational data edits may be necessary based on impact.

### 6.3. Evidence Must Not Transfer Outside Policy

To prevent reusing evidence out of scope, bind it to specific subjects and objects. When merging products, transferring store ownership, or changing business identities, an appropriate mapping and signal-handling workflow is required.

For example, migrating all reviews from an old product to a different product merely because an internal SKU was recycled can mislead users. Technical identifiers must preserve the object identity referenced by reputation history.

## 7. Review Lifecycle and Publication Decisions

### 7.1. Representing Meaningful Steps

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PUBLISHED: Eligible, approved at exact revision
    PUBLISHED --> PENDING: Edit body or rating
    PUBLISHED --> HIDDEN: Justified hide decision
    HIDDEN --> PENDING: Valid re-review request
    PENDING --> REMOVED: Removal decision
    HIDDEN --> REMOVED: Removal decision
    REMOVED --> [*]
```

This is an illustrative model. In this lesson, `REMOVED` cannot be auto-restored via normal edit commands. If the business supports appeals or restoration, add explicit edges and guards.

Every edge must verify actor, scope, source state, and revision. Owning a review does not grant self-publication rights.

### 7.2. Never Reuse Decisions for Changed Content

Suppose:

```text
reviewId = R
contentRevision = 8
approvedRevision = 8
rating = 5
status = PUBLISHED
```

The user edits rating to 1 and changes the body:

```text
contentRevision = 9
approvedRevision no longer applies to the new revision
status = PENDING
```

Handle revision 8's contribution per policy. The lesson's example temporarily excludes the review from public display and aggregate scores until revision 9 is approved.

Another system might continue displaying revision 8 while pending. In that case, store which revision is currently public rather than displaying revision 9's body under a decision made for revision 8.

This is a product choice directly affecting the data model and score formula.

### 7.3. Badges Also Have a Lifecycle

Badges should be modeled as structured decisions:

```text
badgeId
tenantId
subjectType and subjectId
claimType
evidenceReference
policyVersion if reconstruction is needed
issuedAt
validUntil if applicable
revokedAt and reason if revoked
```

`evidenceReference` should not point to mutable data that could be arbitrarily edited and still interpreted as original evidence. Snapshots or revisions may be needed.

If a badge describes a current attribute, expiration and re-verification rules are required. If it describes a historical event, avoid presenting it as an ongoing guarantee for all current behavior.

Badge caches must obey validity and revocation policies. If latency tolerance exists, define it explicitly; if a sensitive action requires immediate blocking, do not use potentially stale display copies as authorization proof.

## 8. Preserving Uniqueness and Eligibility Under Concurrency

### 8.1. Do Not Just Check “No Review Yet”

Error-prone pattern:

```text
if no active review found:
    create new review
```

Two concurrent requests can both find no record and both create one.

With a one-primary-record-per-buyer-and-product model, part of the enforcement can be:

```sql
UNIQUE (tenant_id, buyer_id, product_id)
CHECK (rating BETWEEN 1 AND 5)
```

Participating columns must have proper nullability constraints. If storing separate history, this constraint sits on the primary record or structure representing the active contribution.

Idempotency handles retries of the same command; unique constraints enforce the rule when the user changes keys. These two layers solve different problems.

### 8.2. Eligibility Decisions Must Use Accurate Data

Within a transaction or equivalent consistency mechanism:

```text
1. Identify actor and tenant.
2. Load purchaseLine and historical evidence within scope.
3. Match buyerId, productId, and transaction conditions.
4. Check self-review rules per policy.
5. Create or update primary review with appropriate uniqueness.
6. Persist evidence and required outbox.
7. Commit.
```

If policy inspects live mutable data, use locking, version checks, or suitable coordination for that data.

Immutable delivery history behaves differently from a revocable `eligible` flag. Mechanisms must reflect each datum's true semantics rather than reading once and trusting forever.

### 8.3. Concurrent Editing and Publishing

Example:

```text
A reads review revision 8 to publish.
B edits review to revision 9.
A writes status = PUBLISHED via an unconditional update.
```

Unreviewed revision 9 content could appear publicly.

Protect by locking during decision or updating conditionally on revision and status:

```sql
UPDATE review
SET publication_status = 'PUBLISHED',
    approved_revision = :reviewed_revision,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND review_id = :review_id
  AND content_revision = :reviewed_revision
  AND row_version = :expected_row_version
  AND publication_status = 'PENDING'
  AND eligibility_status = 'ELIGIBLE';
```

Consider it successful only when updating exactly one row. This command illustrates guards on the review; moderation authority and evidence validity still need checks within the same correctness reasoning.

If zero rows are updated, do not swap `reviewed_revision` to the new revision and keep publishing. An old decision does not cover content the reviewer never saw.

## 9. Aggregating Scores from Stateful Contributions

### 9.1. Avoid Incrementing Counters by Event Name

Consumers are often written as:

```text
On ReviewPublished:
    count += 1
    sum += event.rating
```

If the event is redelivered, count and sum double. If content is edited and republished, the same review can be counted as a brand-new review.

Model **each review's current contribution** instead:

```text
ReviewContribution
    tenantId
    reviewId
    productId
    sourceVersion
    included
    rating
```

`included = true` when the review belongs to the eligible and published set. For excluded contributions, normalize `rating = 0` in the contribution projection; this does not alter the original rating submitted by the user.

Every change replaces the old contribution with the new contribution:

```text
newCount = oldCount - contributionCountBefore + contributionCountAfter

newSum = oldSum - contributionRatingBefore + contributionRatingAfter
```

### 9.2. Java Example Computing Deltas

```java
record RatingContribution(boolean included, int rating) {
    RatingContribution {
        if (included && (rating < 1 || rating > 5)) {
            throw new IllegalArgumentException("INVALID_RATING");
        }
        if (!included && rating != 0) {
            throw new IllegalArgumentException("EXCLUDED_MUST_BE_ZERO");
        }
    }

    static RatingContribution excluded() {
        return new RatingContribution(false, 0);
    }

    int countValue() {
        return included ? 1 : 0;
    }

    int sumValue() {
        return included ? rating : 0;
    }
}

record RatingDelta(int countChange, int sumChange) {
    static RatingDelta between(
            RatingContribution before,
            RatingContribution after) {
        return new RatingDelta(
                after.countValue() - before.countValue(),
                after.sumValue() - before.sumValue());
    }
}
```

An example sequence:

| Change | Before Contribution | After Contribution | Delta count | Delta sum |
| --- | --- | --- | ---: | ---: |
| First publish, 5 stars | Excluded | Included 5 | +1 | +5 |
| Edit and await re-review | Included 5 | Excluded | −1 | −5 |
| Publish new revision, 4 stars | Excluded | Included 4 | +1 | +4 |
| Hide via valid decision | Included 4 | Excluded | −1 | −4 |

The Java snippet only illustrates arithmetic. It does not provide idempotency, event provenance checks, concurrency control, or guarantee that `before` matches the stored contribution.

### 9.3. Applying Replacements Atomically

A consumer consuming snapshot events with monotonic per-review versions can run:

```text
BEGIN

1. Load and protect the review's current contribution.
   If absent, create or claim creation via unique key.

2. If event.sourceVersion <= contribution.sourceVersion:
       do not reapply the change.

3. If newer version:
       determine new contribution from trusted-source snapshot;
       compute delta relative to stored contribution;
       update product totals;
       save new contribution and sourceVersion.

COMMIT
```

Locks or conditional updates must prevent two consumers from reading the same `before` and both applying deltas. Updating the contribution and product totals must share the chosen consistency boundary.

Source version must increment on every change affecting contribution, including publish, edit, hide, eligibility revocation, and restore. Relying on `contentRevision` alone fails if hiding does not change text.

Skipping older versions works when newer events carry full snapshots sufficient to compute contribution state. If events carry only deltas or sequential steps, never skip intermediate steps without an appropriate ordering or recovery mechanism.

### 9.4. Deletion and Restoration Are Also Contribution Changes

When removing a review from scores, retain sufficient version trace. If you hard-delete the contribution record and forget its version, a stale event can bring the review back into scores.

Maintain tombstones or processed version watermarks by design. Restoration requires a new event or command with a higher version and valid eligibility.

Never mint a new `reviewId` merely to bypass resolving the old lifecycle, as that can break uniqueness and create extra contributions for the same subject.

### 9.5. Define Consistency Levels for Displayed Scores

Distinguish two models:

- **Same-transaction update:** source data, contribution, and totals update in the same local decision; aggregate invariants hold at that decision's commit boundary.
- **Asynchronous projection:** totals may lag source data. Track applied versions or processing watermarks, monitor lag, and verify accuracy against matching source state.

You cannot accept lagging queues while promising every display replica matches source instantly. Asynchronous projections require recomputation or reconciliation processes against canonical sources.

When comparing numbers in tests or reconciliation, use the same consistency watermark to avoid false conclusions caused by one side already processing a newer update.

Store exact `count` and `sum` only, computing averages for display. Never update averages via repeated rounded arithmetic, which accumulates drift and hinders recovery.

## 10. Anti-Manipulation Without Overpromising Signal Guarantees

### 10.1. Hard Constraints and Risk Detection

| Layer | Example | Limitation |
| --- | --- | --- |
| Business constraints | One contribution per buyer and product | Does not identify how many accounts one person owns |
| Transaction evidence | Right buyer, right product, valid status | Does not prove opinions are objective |
| Rate controls | Limit submission or edit velocity | Does not stop slow-paced colluding rings |
| Risk analysis | Notable graph, transaction, content, or timing patterns | False positives possible; requires context |
| Review and appeals | Authorized staff evaluate flagged cases | Requires authorization controls and decision consistency |

A useful control does not have to prove everything. It must curb targeted abuse without misleading users about its actual guarantees.

Network, device, or relational signals can inform risk scoring, yet never equate a network address with one person. Independent users can share infrastructure.

### 10.2. Do Not Treat Positive Sentiment as “Valid”

A negative review does not become fraud merely for lowering scores. Participation and moderation rules must separate disallowed content from valid unfavorable opinions.

Similarly, a user receiving a refund does not prove they never bought or used the product. Policies excluding reviews on financial events must examine the evidence's meaning to avoid creating ways to buy off or erase negative history.

If sponsored content or incentivized review programs exist, classification and presentation must reflect chosen policy; never blend them into contributions readers assume are independent if that is untrue.

### 10.3. Reputation Scores Are Not Access Permissions

High scores can inform risk scoring or prioritize workflows per policy. They do not replace authentication and object-level authorization.

For instance, a high-rated seller still cannot:

- Read buyers' private data out of scope.
- Self-approve transactions requiring separation of duties.
- Edit their own scores or evidence.
- Bypass limits merely because the UI displays a badge.

If a score participates in granting a privilege, define an explicit server rule, authoritative data source, and matching consistency boundary. A display cache is insufficient to authorize sensitive actions.

## 11. Designing Presentation to Preserve Signal Meaning

### 11.1. Labels Must State Exactly What Was Verified

Instead of broad labels like “Trustworthy”, identify which attribute users need to know and which evidence supports it.

Explanatory details can state:

- What was verified.
- Which subject the signal applies to.
- Core criteria or scope.
- Last updated timestamp or expiration if relevant to interpretation.
- Count and type of contributions forming the score.

You do not need to expose fraud-detection internals to explain a badge's meaning.

### 11.2. Average Scores Need Context

A 5.0 from one review means something different from 4.8 across thousands of reviews. Showing counts, distributions, or time windows helps users interpret data.

If formulas apply weights, time decay, or statistical confidence adjustments, distinguish that score from a simple arithmetic mean. Formulas should be versioned and reproducible as needed.

When no contributions exist, displaying “no reviews yet” is clearer than turning it into 0 stars or a default score resembling real reviews.

### 11.3. Filtered Totals Must Be Interpreted Consistently

Star ratings, published review counts, transaction counts, and customer counts are distinct metrics. Never label them in ways that imply they are identical.

If a filter displays only recent reviews while the overall score aggregates all history, display scopes clearly. If certain reviews are excluded from scoring per policy, calculation and explanation must stay aligned.

For revoked or pending-review cases, define what remains visible and what still contributes. Leaving stale labels in cache after source revocation can make assertions false despite fixed underlying data.

## 12. Testing Trust-Signal Abuse Scenarios

| Guarantee | Test Scenario | Observed Result Required |
| --- | --- | --- |
| Right buyer | Submit another user's `purchaseLineId` | No eligible review or verified-purchase label created |
| Right tenant | Use transaction from another tenant | Cannot read or use out-of-scope evidence |
| Right product | Use product A transaction to review product B | Evidence not misbound |
| Eligible state | Use unpaid or undelivered order | Fails example policy guard |
| No self-attestation | Recognized actor belonging to seller org | Cannot create off-policy self-review contribution |
| Uniqueness | Two concurrent requests with different idempotency keys | At most one primary review per buyer and product |
| Anti-mass-assignment | Send `verifiedPurchase`, `approvedRevision`, or `status` in body | Client cannot set authoritative fields |
| Exact revision | Edit content after moderation but before publication | Unapproved revision not published |
| No recount | Replay publication event | Count and sum do not increment again |
| Out-of-order resilience | Newer hide event arrives before stale publish event | Stale state does not restore contribution |
| Accurate score edits | Edit published review then republish | Removes old contribution and adds new one exactly once |
| Proper delete and restore | Sequence hide, delete, restore, and replay commands | No negative count, no duplicated contribution |
| Preserve historical proof | Refund after delivery | Handled per stated policy; does not auto-erase negative reviews |
| Scoped badges | Use another object's `badgeId` | No misapplied label or wrong-subject display |
| Expiration and revocation | Cache holds stale data when source changes | Behavior honors validity policy and defined lag bounds |
| Moderation permissions | Seller calls hide endpoint on own review | Store management rights do not become review deletion rights |
| Projection recovery | Recompute from source and compare at matching watermark | Count, sum, and contribution set match |
| Scores do not grant access | High-score account invokes out-of-scope action | Object-level authorization still enforced |

### 12.1. Inspect Data Post-Commit

Do not check only HTTP codes or stars on one screen. Read back the primary review, revision, publication decision, evidence source, contributions, and corresponding totals.

For asynchronous projections, wait for a deterministic processing watermark or check matching consistency state. Never rely on fixed sleeps as proof that all events were applied.

Concurrency tests need real databases and synchronization primitives to actively reproduce two requests creating reviews simultaneously or one editing while another publishes.

### 12.2. What Technical Tests Alone Cannot Prove

A test suite can prove counting and source bindings match the model. It cannot automatically prove all authors are independent or all reviews are honest.

That part must be governed by policy, risk analysis, human review, and transparent communication of signal limitations. Test results should not be turned into a badge claiming guarantees wider than what was tested.

## 13. Operations, Reconciliation, and Handling Compromised Signals

Signals influencing many users' decisions require investigation and recovery capabilities.

Useful observability data includes:

- Rejections for wrong buyer, product, or tenant evidence.
- Duplicate review creation conflicts and revision conflicts.
- Projection lag, events skipped as stale, and application errors.
- Count, sum, and contribution mismatches upon recomputation.
- Grant, revocation, publish, and hide history with actor, reason, and scope.
- Anomalous spikes requiring review under risk policies.

Store only data needed for defined goals, control access, and avoid logging secrets or unnecessary personal data.

When miscounted scores are detected, never just patch the displayed number. Identify source contributions, the flawed mechanism, affected revisions, and how to recompute without double-applying incoming changes.

When an invalid badge is found, address source records, replicas, caches, and active decisions relying on the badge across the blast radius. Recovery must go through authorized paths with audit trails equal to normal mutations.

Fixing a projection does not automatically undo reputational harm already done. Decision explainability and dispute-review workflows are part of maintaining trust in the platform.

## 14. Asset Profile for a Trust Signal

Before adding a score or badge, document it as a business asset:

| Component | Questions to Finalize |
| --- | --- |
| Claim | What exact conclusion is a reader led to draw from the signal? |
| Subject | Which account, seller, product, or organization does the signal describe? |
| Evidence | Which source is authoritative, versioned, and reconcilable? |
| Eligibility | Who may contribute, when, and how many times? |
| Lifecycle | When is it granted, published, edited, expired, hidden, revoked, or restored? |
| Invariants | Which relationships must hold after every decision and at aggregation points? |
| Permissions | Who may create, moderate, adjust, and view sensitive evidence? |
| Concurrency & retries | Where are locks, revisions, uniqueness, and idempotency enforced? |
| Aggregation | What are the source set, formula, rounding rules, and projection version? |
| Abuse detection | Which risk signals need review, what are their limits and false-positive risks? |
| Recovery | Can we recompute, reconcile, and repair with full audit trails? |
| Limitations | What does the signal lack sufficient evidence to claim? |

Reputation has value because others use it to make decisions. Protecting this asset requires preserving the integrity of the link between claims and evidence, from individual commands to aggregated projections and final presentation.

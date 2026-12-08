# Price effective period

## 1. Objectives and scope

A price effective period is the time window during which a price is permitted to apply within a specific business scope. In business logic security, storing two start and end columns is not enough: the system must determine **which price, for whom, in which context, is selected at what time, and until when it remains executable**.

This lesson belongs to the **Pricing Rules** chapter, focusing on preventing the use of prices that have not started or have already expired, backdating purchase times, unauthorized schedule edits, indefinite retention of old prices, and exploiting races between quoting and payment. Guardrails include business invariants, state machines, object-level authorization, transactions, idempotency, and time-boundary testing.

After this lesson, you will be able to:

- Define effective periods unambiguously at start and end boundaries.
- Distinguish expiration times of price lists, quotes, approvals, and payments.
- Design price schedules to avoid overlaps or nondeterministic selection.
- Check authoritative time at the execution gate.
- Protect price schedules and finalized results against content edits, retries, and concurrent requests.

Timestamps and prices in this lesson are hypothetical examples. Decisions such as honoring a price after a campaign ends must come from product policy, never inferred simply because the client already opened the checkout screen.

## 2. A valid value used at the wrong time

A product has a price schedule, on the same day and in UTC:

| Window | Price |
| --- | --- |
| Before 10:00 | 100,000 VND |
| From 10:00 to before 11:00 | 80,000 VND |
| From 11:00 onward | 100,000 VND |

Common abuse patterns:

- Sending `effectiveAt = 10:30` at 11:20 so the server re-selects the promotional price.
- Taking the `priceId` of an unstarted campaign and calling checkout directly.
- Opening a cart at 10:59 and holding the request for hours before paying at the old price.
- Changing `expiresAt` in the payload or requesting repeated extensions without repricing.
- Sending a request before 11:00, letting it wait on a lock, and then using the pre-11:00 time check result after 11:00.
- Abusing operational permissions to backdate effective dates or edit the amount of a price version already approved by the customer.

We cannot conclude that every payment after 11:00 at 80,000 is wrong. A valid quote might be committed until 11:04. What must be checked is **which commitment was issued and which conditions permit execution**, rather than comparing time against an arbitrary column.

## 3. Using half-open intervals: inclusive start, exclusive end

A clear convention for price schedules is:

```text
[start_at, end_at)

isEffective(t) = start_at <= t AND t < end_at
```

If there is no end deadline, check only `start_at <= t`. A finite interval must satisfy `start_at < end_at`.

Two consecutive intervals:

```text
P1: [10:00, 11:00)
P2: [11:00, 12:00)
```

At exactly 11:00, P1 is no longer in effect and P2 begins. Do not use `BETWEEN start_at AND end_at` if it includes both endpoints and makes two prices valid at the boundary.

| Decision time | Is P1 in effect? |
| --- | --- |
| Before 10:00 | No |
| Exactly 10:00 | Yes |
| Immediately before 11:00 at storage precision | Yes |
| Exactly 11:00 | No |
| After 11:00 | No |

Do not represent end-of-day as `23:59:59.999` and hope no smaller fraction exists. For daily schedules, represent the end as the start of the next day, after converting from the business timezone to an absolute instant.

A matching time window alone does not uniquely determine a price. Price scope may also include tenant, SKU, currency, sales channel, customer segment, contract type, and quantity tier. An active price belonging to another tenant or reserved for VIP customers must not apply to everyone.

## 4. Distinguishing timestamps and validity types

| Field/concept | Meaning | Must not be confused with |
| --- | --- | --- |
| `valid_from`, `valid_until` | Window in which a price is eligible for selection | Time when staff entered the price |
| `published_at` | Time when configuration was published | Time when the campaign starts |
| `recorded_at` | Time when the system recorded the entry/event | Business effective date |
| `quoted_at` | Time when the server issued a quote | Indefinite price-lock commitment |
| `quote_expires_at` | Quote usage deadline per policy | External payment deadline |
| `approval_expires_at` | Expiration of approval or execution authority | Expiration of the underlying price schedule |
| `accepted_at` | Time of crossing the command acceptance gate | Time the client clicked a button |
| `posted_at` | Time when the result was posted | Time used to re-select historical prices |
| `service_at` | Date/time of service usage if the product has one | Defaulting to purchase time |

A record may be published today yet start next week. `PUBLISHED` status is not synonymous with `effective now`.

In this lesson, instant-purchase prices are selected using server time. For tickets, rentals, or services priced by usage date, the pricing time may be `service_at`. The client may propose a usage date, but the server must verify it is a valid part of the purchased service; never allow an arbitrary `effectiveAt` detached from the order to roll back to an old price.

When required to answer both "which price was effective on day X" and "since when did the system know that information", store the effective schedule and the recording/change history separately. A single `updated_at` column cannot answer both questions. Retroactive edits require dedicated permissions and workflows, and must never alter the history of completed orders.

## 5. Authoritative time and timezones

### 5.1. The client does not decide the transaction clock

In an instant-purchase flow, fields like `clientNow`, browser timezone, caller-sent HTTP `Date`, or a request signing timestamp do not determine current prices. Identity, price scope, and decision time must be checked server-side.

The client may send `priceId`, but the server must load that price and verify its scope, publication status, version, and effective period. An unguessable ID is not authorization to use the price.

Choose a consistent time source for final decisions, such as the transactional database clock. Clock synchronization across nodes and drift monitoring remain necessary; using UTC solves representation only, not clock accuracy on its own.

### 5.2. Converting business hours to absolute instants

Schedules entered by operators need an explicit business timezone. After validation, convert them to absolute instants for comparison while retaining the original timezone/inputs for explanation.

Do not infer the timezone from the machine running a background job. When serving regions with daylight saving transitions, a local time may not exist or may occur twice; define explicit rules to accept, reject, or select a specific offset. Java describes gap/overlap cases in the [ZonedDateTime API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/ZonedDateTime.html).

If prices recur on a schedule like "daily from 09:00 to 17:00 in region X", store the governed schedule rule and timezone, then resolve each window. Never assume a calendar day is always exactly 86,400 seconds in every region.

### 5.3. Precision and when to sample the clock

Standardize timestamp precision across the API, Java, database, and signed payloads. If the database uses microseconds while a token holds nanoseconds, apply a consistent conversion rule before finalizing content; never let each layer round differently at boundaries.

In PostgreSQL, `CURRENT_TIMESTAMP`/`now()` reflects transaction start time; `statement_timestamp()` is statement start, while `clock_timestamp()` reads the time when called. Thus, a transaction started before a price expires can mischeck if it uses the transaction-start timestamp after a long lock wait. See [PostgreSQL — Current Date/Time](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

Capture an appropriate decision timestamp after acquiring necessary locks, use it consistently at the final gate, and persist it. Never take a timestamp at the API edge and reuse that exact value across all retries or queue waits.

## 6. Two quote policies to distinguish

### 6.1. Price must still be effective at acceptance time

Under a strict campaign-window policy, a quote must not outlive the source price's expiration:

```text
quote_expires_at = min(
    quoted_at + allowed_quote_ttl,
    source_price_valid_until,
    other_required_deadlines
)
```

If a price is selected at 10:59:50, the campaign ends at 11:00, and max TTL is 5 minutes, the quote is usable only before 11:00. A quote does not automatically create an exception to the campaign.

### 6.2. Price-lock commitment of a quote

Another product may allow issuing a quote during the campaign and holding the price for an extra 5 minutes:

```text
quoted_at = 10:59:50
source_price_valid_until = 11:00:00
quote_expires_at = 11:04:50
```

Execution at 11:02 can be valid if the quote was issued properly, is unexpired, unused, and unrevoked under the defined contract. This is a separate price commitment, not evidence that the old price list is still effective.

Quote policies must define revocability, expiration conditions, quantity limits, and scope of guarantee. Holding a price does not automatically hold inventory, promotional budget, or extend debit authorization. Those resources have their own states and deadlines and must be coordinated.

### 6.3. Do not extend old prices through technical operations

Do not refresh `quoted_at` or `expires_at` every time the client opens the cart, sends a heartbeat, or retries. A new quote must be repriced and authorized under currently applicable conditions, or go through an explicitly permitted renewal business flow.

Policies can limit open quotes, item quantities, and held budgets to prevent quote hoarding for excessive benefit. Shared counters must be protected against concurrent requests; per-node in-memory limits are insufficient for a system-wide commitment.

A quote should bind at least:

```text
quote_id, tenant_id, authorized_subject
order/cart ID + content version
SKU, quantity, channel, customer eligibility
price_scope_id, price_period_id, pricing_policy_version
currency, unit_price_minor, discount, tax, fees, total_minor
quoted_at, not_before, expires_at
state, consumed_by_order_id
```

If using a signed token, the signature protects content integrity. It does not prevent reuse, check current permissions, or replace revocation/consumption state when required by business logic. Never trust unsigned copies of the same fields sent alongside by the client.

## 7. Java example for effective periods

The illustrative code uses `Instant` and the `[start, end)` convention. A `null` end deadline means no upper bound in this model.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

record EffectivePeriod(Instant startsAt, Instant endsAt) {
    EffectivePeriod {
        Objects.requireNonNull(startsAt, "startsAt");
        if (endsAt != null && !startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("Invalid effective period");
        }
    }

    boolean contains(Instant decisionAt) {
        Objects.requireNonNull(decisionAt, "decisionAt");
        return !decisionAt.isBefore(startsAt)
                && (endsAt == null || decisionAt.isBefore(endsAt));
    }
}

final class PriceTimeGate {
    private final Clock clock;

    PriceTimeGate(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    boolean isEffective(EffectivePeriod period) {
        Instant decisionAt = clock.instant();
        return period.contains(decisionAt);
    }
}
```

In a decision involving multiple conditions, capture `decisionAt` once at the proper point and pass it to related checks. Do not call `now()` on every line and let some conditions evaluate before a boundary while others evaluate after it.

`Clock.fixed(...)` can be injected to test exact start, exact end, or immediately before end without waiting in real time. `Clock` supports swapping the time source for testing; it does not by itself ensure a decision is authoritative. See [Java Clock API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html).

The snippet does not yet check published status, customer price entitlement, tenant, amounts, or data contention. Application-level checks make the design clear; execution gates and single-use state must still be enforced where data is written.

## 8. Writing invariants according to the chosen policy

| Code | Invariant | Protection mechanism |
| --- | --- | --- |
| P1 | At most one price selected in the same scope at a given time | Non-overlapping schedule or explicit precedence rules |
| P2 | Selected price matches tenant, SKU, currency, and customer conditions | Server resolves scope and checks permissions/eligibility |
| P3 | Only published prices are used to issue quotes | Publication workflow and object-level authorization |
| P4 | Selection/execution time comes from an authoritative source | Never trust client-declared timestamps |
| P5 | New commands do not consume quotes outside the allowed window | Final gate check and conditional state transition |
| P6 | Executed content matches the quoted and approved content | Immutable snapshot, version, and fingerprint |
| P7 | Each quote is single-use per the example contract | Locking/state transition and business constraints |
| P8 | Retries of committed outcomes do not create new transactions | Durable idempotency and original result |
| P9 | Schedule changes do not silently alter accepted orders | Order snapshot and schedule change audit trail |
| P10 | Expiration or condition failures leave no partial monetary changes | Transaction covering all local effects |

"In the same scope" must be fully defined. If both a regular price and a contract price can match a customer, an approved precedence rule is required. Never pick the lowest price or latest record simply because a query returned multiple rows.

A single base-price selection model may forbid overlaps. A base-price-plus-promotion model has independent layers; layers permitted to overlap in time should not be mechanically forbidden. Control application order and stackability of each layer.

## 9. Illustrating non-overlapping price schedules in PostgreSQL

The following schema is for a **single published base price per scope** model and does not yet model promotion layers. The sample scope includes SKU, currency, channel, and segment; if products have quantity tiers or dedicated contracts, those must be represented in the pricing scope.

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE pricing_scope (
    tenant_id UUID NOT NULL,
    scope_id UUID NOT NULL,
    sku_id UUID NOT NULL,
    currency VARCHAR(3) NOT NULL,
    channel TEXT NOT NULL,
    segment_key TEXT NOT NULL,
    schedule_revision BIGINT NOT NULL DEFAULT 0,
    revocation_epoch BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, scope_id),
    UNIQUE (tenant_id, sku_id, currency, channel, segment_key)
);

CREATE TABLE price_period (
    tenant_id UUID NOT NULL,
    price_period_id UUID NOT NULL,
    scope_id UUID NOT NULL,
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    publication_state TEXT NOT NULL
        CHECK (publication_state IN ('DRAFT', 'PUBLISHED')),
    effective_window TSTZRANGE GENERATED ALWAYS AS (
        tstzrange(valid_from, valid_until, '[)')
    ) STORED,
    PRIMARY KEY (tenant_id, price_period_id),
    FOREIGN KEY (tenant_id, scope_id)
        REFERENCES pricing_scope(tenant_id, scope_id),
    CHECK (isfinite(valid_from)),
    CHECK (valid_until IS NULL OR
           (isfinite(valid_until) AND valid_from < valid_until)),
    EXCLUDE USING gist (
        tenant_id WITH =,
        scope_id WITH =,
        effective_window WITH &&
    ) WHERE (publication_state = 'PUBLISHED')
);
```

`tstzrange` represents a timezone-aware time range; an exclusion constraint with the overlap operator `&&` prevents published intervals from overlapping in the same scope. See [PostgreSQL — Range Types](https://www.postgresql.org/docs/18/rangetypes.html). The [btree_gist](https://www.postgresql.org/docs/18/btree-gist.html) extension supports scalar equality components like UUID in this composite index.

Zero price is allowed by the schema to illustrate products with free items; if the business forbids it or requires separate approval, add corresponding constraints. Currency registry, price change permissions, auditing, and full version management are omitted from this simplified schema.

Price-selection query using authoritative time:

```sql
SELECT p.price_period_id, p.unit_price_minor, s.currency,
       p.valid_from, p.valid_until, s.schedule_revision
FROM price_period AS p
JOIN pricing_scope AS s
  ON s.tenant_id = p.tenant_id AND s.scope_id = p.scope_id
WHERE p.tenant_id = :verified_tenant_id
  AND p.scope_id = :server_resolved_scope_id
  AND p.publication_state = 'PUBLISHED'
  AND p.effective_window @> CAST(:decision_at AS timestamptz);
```

Exactly one price is expected for the requested scope. If no price exists, halt pricing or apply a policy-defined fallback. Never select an expired price to fill a gap. Multiple results indicate an invariant violation to handle, not something to mask by adding `ORDER BY ... LIMIT 1`.

The exclusion constraint prevents overlaps, not gaps. If a product must be sold continuously, the publication workflow must check schedule coverage across the committed horizon. Different scopes may also match the same customer; that must be resolved by routing/precedence rules.

To transition an open-ended price to a new price, close the old interval and publish the new interval in the same transaction. Publication operations must lock the same scope record or use an equivalent protocol. Never perform a "check-not-overlapping" followed by an unconstrained two-step write without concurrency control.

Published price amounts and contents must not be edited arbitrarily. Changing future schedules or ending early requires versioning/auditing and authorized workflows; history used for accepted orders must remain traceable. The DDL above does not by itself implement all invariant policies or bitemporal history.

## 10. The acceptance gate must sit after lock waits

Suppose a quote expires at 11:00:

```text
10:59:59  Request arrives at API, preliminary check sees it unexpired
10:59:59  Request waits for lock on quote or order
11:00:03  Lock is granted
11:00:03  Final gate must use fresh time
```

If the contract requires acceptance before 11:00, the request above must not execute as a new command. Reaching the gateway or starting a transaction before the deadline does not mean it has been accepted.

A design flow could be:

```text
acceptPricedOrder(actor, quoteId, approvalId, key):
    requireAuthenticated(actor)
    validateCommandShape()

    begin transaction
        command = canonicalCommandFromVerifiedContext(actor, IDs)
        idem = claimOrLoadIdempotency(actor, operation, key)
        requireSameFingerprintIfExisting(idem, command)

        order = lockOrderInVerifiedTenant()
        requireActorMayAccessOrder(actor, order)
        if idem has a committed result:
            requireActorMayReadResult(actor, idem.result)
            commit and return stored result

        quote = lockQuote(quoteId)
        approval = lockApproval(approvalId)
        lockRelevantPricingControlAndPermissionState()
        lockMoneyInventoryAndLimitStateInStableOrder()

        requireQuoteBelongsToActorAndOrder(quote, actor, order)
        requireExactContentVersionAndMoneyMatch(order, quote, approval)
        requireCurrentPermissionsAndEligibility()
        requirePriceGuaranteePolicyAndRevocationStateAllow(quote)
        requireOtherResourcesReadyForAcceptance()

        accepted = consumeQuoteOnceAtFreshAuthoritativeTime()
        requireExactlyOneRowConsumed(accepted)
        requireOtherDeadlineGuardsAtSameDecisionPoint(accepted.at)

        createImmutableOrderPriceSnapshot(quote, accepted.at)
        applyLocalMoneyAndResourceEffects()
        appendBalancedLedgerIfMoneyIsPosted()
        markApprovalConsumedAndOrderAccepted()
        appendOutboxEvent()
        saveIdempotencyResult(idem)
    commit
    return committed result
```

A specific locking order must be chosen consistently across the whole system. Cancellation, revocation, publication, and execution paths must coordinate on shared data rather than each path locking in a different order. Conditions on mutable objects must be protected with appropriate locks or versions.

### Conditional quote transition at a single decision point

The PostgreSQL example below assumes **the quote and required control records have already been locked in the transaction** and expensive checks have completed. Column names illustrate fields required on the quote table.

```sql
WITH gate AS MATERIALIZED (
    SELECT clock_timestamp() AS decision_at
)
UPDATE price_quote AS q
SET state = 'CONSUMED',
    accepted_at = gate.decision_at,
    consumed_by_order_id = :verified_order_id
FROM gate
WHERE q.tenant_id = :verified_tenant_id
  AND q.quote_id = :quote_id
  AND q.subject_id = :verified_subject_id
  AND q.order_content_version = :approved_content_version
  AND q.state = 'ISSUED'
  AND q.not_before <= gate.decision_at
  AND gate.decision_at < q.expires_at
  AND q.revocation_epoch = :current_locked_revocation_epoch
RETURNING q.quote_id, q.accepted_at, q.currency, q.total_minor;
```

Subject, version, and epoch parameters come from verified/locked data, never directly from the client. Exactly one row must be returned; if zero rows, do not proceed with monetary effects.

If the quote was not locked beforehand, the timestamp captured in the CTE could occur before a lock wait on the `UPDATE` itself. Do not copy the statement while omitting its preconditions on locking and clock-sampling placement. `MATERIALIZED` ensures a consistent gate value in the example, without solving all contention on its own.

The epoch in the example is a policy-driven revocation mechanism. Do not increment it for routine schedule changes if price-lock commitments require honoring old quotes. Emergency revocation authority, blast radius, and epoch-update flows must be defined separately and coordinated with this gate.

### Acceptance before deadline differs from commit before deadline

The condition at the gate proves the command was accepted at the recorded time in a successful transaction. It does not prove commit, external capture, or delivery all finished before the price deadline. A `now < expires_at` check does not guarantee those other milestones.

If the transaction rolls back, quote consumption also rolls back. Retries must re-check if no committed result exists. If already committed and the response was lost, retries simply return the old result; do not treat a used/expired quote as a reason to create a new payment.

## 11. Publishing, rescheduling, and revoking prices

Price schedules may allow multiple drafts, but only approved configurations may be published. Permissions should consider tenant, SKU/scope, and operation type rather than relying solely on a generic `ADMIN` role.

A publication workflow may require:

1. Checking edit and approval permissions per policy; if separation of duties is required, forbid self-approval.
2. Validating currency, price bounds, timestamps, coverage, and conflicts within the same scope.
3. Checking the schedule version read by the operator to prevent overwriting someone else's changes.
4. Locking the scope, updating affected intervals, incrementing schedule revision, and recording audit logs in one transaction.
5. Emitting change events via outbox to update caches and read models.

Past start dates or retroactive changes require dedicated permissions and workflows. Never offer clients an `overrideEffectiveAt` option allowing support staff to turn a new transaction into one belonging to an old pricing period.

If an erroneous price must be revoked, distinguish impact on issuing new quotes versus already-committed quotes. One can stop issuing new quotes while honoring existing ones; or revocation under a predefined clause may be necessary. The system must express both behaviors without silently modifying quote amounts.

Publication commands racing with quote issuance must have a clear ordering of effects. If the requirement is that no new quotes may be issued from a superseded schedule, both flows must read/lock the revision or use an equivalent coordination mechanism at quote issuance. Reading a stale replica and writing a quote can miss the change.

## 12. Caches, queues, and asynchronous payments

### Caches are not an entitlement gate for price usage

Caches must contain scope, revision, and effective period, not just `SKU -> unitPrice`. TTL can be capped at the nearest schedule boundary, but does not replace server-side time and condition checks.

A price cached for 10 minutes at 10:58 is not automatically permitted until 11:08 when the campaign ends at 11:00. Invalidation reduces stale data but can arrive late or be replayed; gate checks still require authoritative data or a valid quote commitment.

Read replicas are suitable for display within acceptable lag, but should not decide new entitlements from stale data if policy requires revocations/publications to take effect immediately. Cache keys must also distinguish currency, segment, channel, and relevant versions.

### Queues do not hold prices by themselves

Requests enqueued before a deadline whose worker runs after the deadline must still obey the defined acceptance point. To guarantee a price at enqueue time, there must be a durable acceptance step holding commitments/resources per policy at that point. A producer-declared timestamp creates no commitment.

Job retries must use the same intent/quote and business identifier. Do not re-request a quote at the old price by reusing `quoted_at` or changing `expires_at` in the message. Consumers must verify source versions and statuses rather than fully trusting a queued copy.

### Payments arriving after source price ends

If an order was validly accepted with a price lock, a callback arriving after the price schedule ends can complete the order using the original snapshot within its separate payment deadline. Do not re-price against current lists simply because the callback arrived late.

Conversely, an unaccepted command must not be legitimized by a client-screen timestamp or an event not bound to the right payment attempt. Reconcile merchant, reference, currency, amount, and authoritative monetary state. Unknown external outcomes require reconciliation; never create a new charge simply because the prior price/quote expired after a timeout.

Payment deadlines, inventory-hold deadlines, and quote deadlines need separate states. Extending one deadline must not silently extend all of them. An accepted order past its payment deadline may need cancellation or re-quoting under a defined workflow.

## 13. Attack patterns and corresponding guardrails

| Action | Design flaw | Guardrail |
| --- | --- | --- |
| Submitting a past timestamp | Trusting `effectiveAt` in instant-purchase flow | Use authoritative time and context |
| Selecting a future price by ID | Only checking price existence | Check status, scope, and effective period |
| Editing quote amount or expiresAt | Trusting client-sent copy | Server data or integrity token with state check |
| Opening a cart to lock prices indefinitely | No clear commitment/TTL | Time-bounded quote, content binding, and renewal rules |
| Spamming quotes at campaign end | Unlimited committed resources | Quantity/budget limits and concurrency control |
| Changing SKU/quantity after getting a quote | Quote unbound from content | ID/version, fingerprint, and re-approval |
| Waiting out a lock past deadline then executing | Checking time too early | Gate after necessary lock waits |
| Using old epoch/revision after revocation | Reading only cache/replica | Revocation protocol and authoritative version check |
| Replaying a quote with a new key | Deduplicating only by request key | Single-use quote and business uniqueness |
| Two people publishing overlapping schedules | Check-then-insert without locks/constraints | Scope locking, revisions, and suitable constraints |
| Accessing another's contract price | Checking only time | Object-level authorization and customer eligibility |

If a clock steps backward or drifts significantly, detect and handle it per operational policy. Never reopen a quote already in a terminal state like `EXPIRED` or `CONSUMED` simply because a node currently reads an earlier time. Monotonic clocks help measure elapsed intervals within one process, but do not replace absolute timestamps stored and shared across machines.

## 14. Logic attack test specification

The following cases guide test construction during implementation, not a report of executed tests. Inspect selected price, state, accepted_at, order snapshot, monetary changes, and retry outcomes.

| Test case | Setup/action | Required outcome |
| --- | --- | --- |
| Before start | `t < start_at` | Price is not selected |
| Exactly at start | `t = start_at` | Price selected if other conditions hold |
| Immediately before end | Last point before end at chosen precision | Price remains effective |
| Exactly at end | `t = end_at` | Old price is no longer selected |
| Two adjacent intervals | P1 ends right when P2 starts | Only P2 matches at boundary |
| Invalid interval | Start equal to or after end | Publication rejected |
| Open-ended | No end, t after start | Effective per status and scope |
| Overlapping intervals | Two published schedules in same scope | Constraint/workflow rejects overlapping publication |
| Schedule gap | No matching price | Never silently use expired or future price |
| Client backdates time | Sends old `effectiveAt` in instant purchase | Does not alter pricing time source |
| Out-of-scope privilege | Other VIP/tenant price still active | Does not apply to ineligible subject |
| Strict-window quote | Issued near campaign end, executed after end | Rejects new command |
| Guaranteed quote | Validly issued, executed after source end but before quote expiry | Accepted if price lock and other conditions permit |
| Lock wait past expiry | Request enters before deadline, gate runs after | Rejects new command per gate timestamp |
| Retry after commit | Already committed, quote now expired | Returns old result, no extra debit |
| Retry before commit | Prior attempt rolled back, now expired | Re-checks and prevents late acceptance |
| Old key, changed content | Swaps quote, order version, or amount | Conflict, does not execute new content |
| Two parallel executions | Same quote, different keys | At most one consumption/business mutation |
| Stale cached price | Cache not invalidated past boundary | Gate does not grant wrong entitlement from cache |
| Concurrent schedule edit | Publish/revocation races quote issuance or execution | Obeys defined ordering and price-lock contract |
| Unusual timezone | Local time gap/overlap in supported region | Handled per chosen rule, never guessed offset |
| Precision mismatch | API and database have different precisions | Boundary behavior matches normalization rules |
| Late callback | Order accepted price, callback within payment window | Uses original snapshot, no arbitrary repricing |

Use `Clock.fixed` or a controllable time source for domain tests. Integration tests must verify how the database samples time, precision, and lock-wait behavior; mocking Java `Clock` alone does not prove the SQL gate.

Create contention using barriers or transaction coordination rather than merely adding `sleep` and waiting for real-time expiration. Testing the same quote with two different keys verifies the business guardrail; testing the same key verifies idempotency. The two groups do not replace each other.

## 15. Logging and design review

A pricing decision must be explainable:

```text
actor/workload + tenant
  -> SKU, quantity, channel, customer eligibility
  -> scope + schedule revision
  -> price period + valid interval
  -> quote + content version + guarantee policy
  -> authoritative decision time + accepted_at
  -> approval, order snapshot, posting/payment attempt
  -> idempotency result
```

Log rejection reasons such as `PRICE_NOT_YET_EFFECTIVE`, `PRICE_PERIOD_ENDED`, `NO_APPLICABLE_PRICE`, `AMBIGUOUS_PRICE`, `QUOTE_EXPIRED`, `QUOTE_CONTENT_CHANGED`, `QUOTE_REVOKED`, or `PRICE_SCOPE_NOT_ALLOWED`. External API responses must avoid leaking contract prices or other tenants' data; internal audits retain details per access permissions.

Watch for many requests near deadlines, frequent extensions, unusual volumes of unused quotes, repeated attempts to backdate time, and latency between `received_at` and `accepted_at`. These are signals to analyze alongside policy, not standalone proof of fraud.

During review, verify:

1. Which timestamp is used to select prices and which is used to accept commands.
2. Boundary conventions, timezone, precision, and authoritative clock source.
3. Scope, precedence rules, and handling of overlapping or missing schedules.
4. Whether quotes hold prices past source expiry and whether they can be revoked/extended.
5. Lock placement, final checks, and state transitions inside transactions.
6. Behavior of retries, late callbacks, and schedule changes after order acceptance.

Price effective periods must be enforced as a business rule with clear scope and decision points. When price schedules, quote commitments, and order snapshots are properly separated in role, changing a timestamp or delaying a request is no longer enough to extend a price beyond granted authority.

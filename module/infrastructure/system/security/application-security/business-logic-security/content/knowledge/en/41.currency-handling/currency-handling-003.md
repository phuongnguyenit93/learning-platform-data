# Exchange rate freshness: protecting rate recency

## 1. A well-formed rate can still be wrong in business logic

In the **Currency Handling** chapter, *exchange rate freshness* is the ability to determine whether an exchange rate is still recent enough to be used for a specific action. The question to answer is not just "what is the rate," but also:

> What point in time does this rate reflect, which source did it come from, and until when is the system still allowed to accept a new transaction based on it?

A rate can be positive, have sufficient decimal places, and come from a valid provider yet already be too stale. If the backend keeps accepting it, users can pick advantageous times to buy at an old price, hold a quote for too long before executing, or resubmit expired requests. This is a business logic risk: individual requests are syntactically valid yet violate the terms the product committed to.

Illustrative example, not market data:

- Reference data states `1 USD = 25,000 VND` at `09:00:00Z`.
- Product policy allows using that data to create and accept new quotes for at most 120 seconds.
- At `09:05:00Z`, the cache still returns the same value.
- If the backend only checks for a cache hit and `rate > 0`, a caller can still trade on data past its limit.

Rate freshness ties into business invariants, state machines, object-level authorization, transactions, idempotency, and abuse testing. It is not a UI property that can be enforced with a countdown timer in the browser.

This lesson examines two situations that must be distinguished: quotes accepted only while data remains fresh, and quotes backed by a separate guarantee commitment. Do not assume all systems share the same expiration rules.

## 2. Distinguishing timestamps and price types

### 2.1. A single timestamp field is not enough

| Timestamp | Meaning | What it does not prove |
|---|---|---|
| `observedAt` | Time the rate reflects an observation or price determination per source definition | Not necessarily when the backend just received the data |
| `publishedAt` | Time the source published the data record, if provided | Republishing does not guarantee a fresh observation |
| `receivedAt` | Time the connector or backend received the data record | Does not make the source data any fresher |
| `cachedAt` | Time written into the cache | Must not replace the age of market data |
| `quoteCreatedAt` | Time the server created a quote for a business action | Does not prove the input rate is still fresh |
| `expiresAt` | Final deadline for accepting the quote under policy | Not implicitly valid if supplied by the client |
| `acceptedAt` | Time the system decides to accept the order per defined protocol | Does not necessarily match commit time or external settlement |

The data contract must clarify whether `observedAt` is the latest trade time, snapshot time, daily fixing, or effective start time. You cannot rename every provider timestamp to `observedAt` and infer the same meaning.

If a source provides only receipt time without reliable information about the data's own timestamp, the system cannot assert the rate's true age from local timestamps alone. A dedicated policy is needed based on upstream latency commitments, data type, and risk level; never stamp current time onto old data to make it look fresh.

### 2.2. Reference rate vs. executable rate

- **Reference rate:** an indicative price used for pricing, display, or as an input.
- **Executable rate:** an actionable rate for buying or selling, potentially reflecting spreads and product terms.
- **Quote:** a price offer for a specific transaction, bound to an amount, currency pair, direction, fees, rounding rules, and expiration.
- **Guaranteed quote:** a quote backed by a separately effective commitment, such as a rate-hold or rate-lock mechanism.

A fresh reference rate does not automatically become a rate at which the system can trade without limit. Quotes must bind to appropriate amounts or limits. Nor does an unexpired quote prove the source data still satisfies freshness rules, unless the expiration formula guaranteed that or a separate commitment permits it.

### 2.3. Cache TTL differs from business acceptance expiry

Cache TTL governs how long a cache entry is stored or can be reused. Business expiry governs whether a monetary obligation may be created.

For example, a cache TTL might be 5 minutes for display purposes, while the maximum data age for a transaction is only 30 seconds. The backend must not accept transactions across the full 5 minutes simply because the cache has not expired.

The reverse also requires attention: a cache with a 10-second TTL holding data that was already 20 minutes old when received from the source. Refreshing the cache continuously does not make that data fresh.

## 3. Defining invariants and freshness policies

### 3.1. Strict model used in the examples

This lesson uses a **quote without a separate rate-hold commitment** model, with these conditions:

~~~text
source is allowed for the operation type
currency pair and rate direction match the order
rate > 0
observedAt <= receivedAt <= decisionTime
decisionTime < observedAt + maxRateAge
decisionTime < quote.expiresAt
quote belongs to the authorized actor or subject
quote has not been used for another business order
order contents match the immutable quote contents
~~~

`decisionTime` is the server timestamp used for the acceptance decision. In this model, future timestamps are rejected rather than extending data lifetime. Real systems may tolerate slight clock skew, but must explicitly define the tolerance and compute conservative deadlines; never implicitly add clock tolerance onto the trading window.

Timestamps and durations must use consistent units, timezones, and precision. Exchange using UTC instants and format in the user's timezone only for display. Never compare local time strings lacking date or offset.

### 3.2. Data age and quote expiration

Under rules without separate rate holds:

~~~text
rateDeadline = observedAt + maxRateAge

quote.expiresAt =
    min(quoteCreatedAt + quoteTtl, rateDeadline)
~~~

If slack is needed for clock skew or processing, subtract a defined buffer from the appropriate deadline. The buffer must be smaller than the allowed window and managed as policy, not an arbitrary constant hardcoded per service.

Example:

| Attribute | Illustrative value |
|---|---|
| `observedAt` | `09:00:00Z` |
| `receivedAt` | `09:00:02Z` |
| `maxRateAge` | 120 seconds |
| `quoteCreatedAt` | `09:01:45Z` |
| `quoteTtl` | 60 seconds |
| Deadline by data age | `09:02:00Z` |
| Deadline by quote TTL | `09:02:45Z` |
| Effective `quote.expiresAt` | `09:02:00Z` |

This quote has only 15 seconds remaining to be accepted. If the product requires every quote to have at least 20 usable seconds, the server must fetch fresher data or decline to issue the quote; it must never push `expiresAt` past `rateDeadline`.

Use a half-open interval: valid when `decisionTime < expiresAt`, expired when `decisionTime >= expiresAt`. All components must agree on the same convention, including at the exact expiration millisecond.

### 3.3. Choosing the commitment timestamp

In the lesson's example, validity is evaluated at `acceptedAt`, established inside a locked region or conditional update and saved with the transaction.

If an order is accepted at `09:01:59Z` and commits at `09:02:01Z`, it can still be valid under an "accepted before deadline" policy. Do not describe this design as guaranteeing "committed before deadline."

Conversely, merely enqueueing an HTTP request at `09:01:59Z` does not mean the quote was accepted. If the worker only decides at `09:02:10Z`, the worker must check the deadline at that time.

If the product requires a different milestone—such as confirmation by the provider before the deadline—an appropriate protocol with the provider is required. An API-level clock comparison alone cannot guarantee that condition.

### 3.4. Freshness does not imply a reasonable price

Data can be fresh yet have the wrong pair direction, wrong source, wrong units, or an anomalous value. Data can also be within the age limit even while the market moved sharply during that window.

Therefore, also check source, rate direction, value bounds, operation type, and product-defined volatility thresholds. Age limits do not replace those controls. Nor does an anomaly detector authorize using data indefinitely.

## 4. Data model: rate snapshot and immutable quote

Source data records can be separated from business quotes:

~~~text
RateSnapshot
  rateId
  providerId
  providerSequenceOrRevision
  baseCurrency
  quoteCurrency
  rate
  observedAt
  publishedAt (if provided by source)
  receivedAt
  sourceKind
  qualityStatus

FxQuote
  quoteId
  tenantId
  actorId or authorized subjectId
  sourceAccountId
  destinationAccountId or beneficiaryReference
  sourceCurrency
  targetCurrency
  sourceAmount
  sourceFee
  totalDebitAmount
  targetAmount
  executableRate
  rateSnapshotId
  pricingPolicyVersion
  createdAt
  expiresAt
  status
  version
~~~

A quote row can store just the final rounded amounts and enough references to reconstruct the calculation. Exact design depends on the product, but it must preserve evidence of the accepted price and terms.

Illustrative example:

~~~text
Rate direction: 1 USD converts to 25,000 VND at reference rate.
Example pricing policy: executableRate = referenceRate × 0.996.
Executable rate: 24,900 VND/USD.

Source amount to convert: 100 USD.
Additional fee on source account: 1 USD.
Total debit: 101 USD.
Target amount received: 2,490,000 VND.
~~~

These numbers and spread formula are purely illustrative. If the fee is deducted from the converted amount or charged in another currency, the quote must represent that calculation accurately. Rounding must follow rules stored with the policy, not left for each client to decide.

Once a quote is created, do not update its rate or amounts in place. When pricing terms change, create a new quote with a new ID. The user must re-confirm if price, fees, or target amount change outside accepted terms.

Quotes must bind to the source account and usage conditions so that someone holding a favorable quote cannot apply it to another account, recipient, or amount. Read access to quotes must also be protected, as quotes may contain transaction or account details.

## 5. From source data to acceptance decision

### 5.1. Validating on receipt

The connector must confirm the source is allowed and verify:

- Currency pair and rate direction are mapped unambiguously.
- Numeric value is valid, positive, and within processable range.
- Timestamp makes sense under the source contract and is not in the future beyond policy.
- Sequence or revision is valid, if supplied by the source.
- Late updates do not accidentally overwrite a newer snapshot with an older one.
- Quality status permits transactional use, rather than display or analytics only.

If the provider supports restating published data, a new revision may correct the price for the same observation time. Corrections must be recorded and updated according to source rules; naively comparing timestamps and dropping equal timestamps can discard valid corrections.

Store both the source timestamp and receipt timestamp. Upstream-to-system latency is an operational signal, not permission to rewrite observation history.

### 5.2. Validating at quote creation

When a user requests a conversion:

1. Authenticate identity, tenant, and permissions on the source account.
2. Normalize currency pair, conversion direction, amount, and fee policy.
3. Select a snapshot matching the source, data type, and quality conditions.
4. Check data age right when creating the quote.
5. Compute final amounts with deterministic precision and rounding.
6. Compute `expiresAt` from both data age and quote TTL.
7. Save the immutable quote and return its ID and terms for user confirmation.

Checking only at the connector leaves the snapshot able to go stale before the user requests a quote. Checking only at quote creation lets the user wait too long before confirming.

### 5.3. Re-checking at acceptance

A confirmation command may only need:

~~~http
POST /fx-conversions
Authorization: Bearer <token>
Idempotency-Key: fx-operation-001
Content-Type: application/json

{
  "quoteId": "quote-001"
}
~~~

The backend does not need to receive the rate again as an authoritative value. If the request includes user-seen amounts for verification, they must match the stored quote; they must never overwrite the quote.

Inside the acceptance transaction, the backend must:

- Check read and usage permission for the quote in the proper scope.
- Check state and expiry at the decision timestamp after waiting on required locks.
- Re-check debit permission, account status, available funds, approvals, and limits.
- Bind the quote to the exact order, preventing double consumption.
- Debit, credit, or record the conversion obligation per the product model.
- Persist ledger entries, idempotency result, and outbound events within the same local atomic boundary.

Freshness does not grant debit permission. An unexpired quote must still be rejected if spending permissions were revoked under the system's concurrency protocol.

### 5.4. Quote state machine

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Create valid quote
    ACTIVE --> CONSUMED: Accepted with authority before expiry
    ACTIVE --> EXPIRED: Usage deadline reached
    ACTIVE --> CANCELLED: Cancelled per policy
    ACTIVE --> REPLACED: Replacement quote created and old invalidated
    CONSUMED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    REPLACED --> [*]
~~~

Not every system needs to persist every state above. `EXPIRED` can be derived on read from `expiresAt`. Whether or not an expiration job runs, the acceptance path must still check the timestamp; a lagging job must never extend validity.

Creating a new quote does not automatically invalidate old quotes. If the product allows only one active quote per transaction intent, persist the superseding relationship and enforce it atomically. If multiple valid quotes are allowed, explicitly accept the risk of the user picking the most favorable quote within the committed window.

## 6. Java illustration of freshness evaluation

The following snippet illustrates the strict model above. It omits repositories, authorization checks, transactions, full input error handling, and provider integration.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;

record RateSnapshot(
        String rateId,
        String providerId,
        String baseCurrency,
        String quoteCurrency,
        BigDecimal rate,
        Instant observedAt,
        Instant receivedAt) {}

record FreshnessPolicy(
        Duration maxRateAge,
        Duration quoteTtl) {}

final class RateFreshness {
    static Instant expiryForNewQuote(
            RateSnapshot rate,
            FreshnessPolicy policy,
            Instant createdAt) {

        if (policy.maxRateAge().isZero()
                || policy.maxRateAge().isNegative()
                || policy.quoteTtl().isZero()
                || policy.quoteTtl().isNegative()) {
            throw new IllegalArgumentException("Invalid freshness policy");
        }

        if (rate.rate().signum() <= 0) {
            throw new IllegalArgumentException("Invalid exchange rate");
        }

        // Strict model: do not accept future timestamps.
        if (rate.observedAt().isAfter(rate.receivedAt())
                || rate.receivedAt().isAfter(createdAt)) {
            throw new IllegalArgumentException("Invalid rate timestamps");
        }

        Instant rateDeadline =
                rate.observedAt().plus(policy.maxRateAge());

        if (!createdAt.isBefore(rateDeadline)) {
            throw new StaleRateException();
        }

        Instant quoteDeadline = createdAt.plus(policy.quoteTtl());

        return quoteDeadline.isBefore(rateDeadline)
                ? quoteDeadline
                : rateDeadline;
    }

    static void requireAcceptableAt(
            RateSnapshot rate,
            Instant storedQuoteExpiresAt,
            FreshnessPolicy effectivePolicy,
            Instant acceptedAt) {

        // Also enforce current limit if product policy requires it.
        Instant currentRateDeadline =
                rate.observedAt().plus(effectivePolicy.maxRateAge());

        if (rate.observedAt().isAfter(rate.receivedAt())
                || rate.receivedAt().isAfter(acceptedAt)
                || !acceptedAt.isBefore(storedQuoteExpiresAt)
                || !acceptedAt.isBefore(currentRateDeadline)) {
            throw new ExpiredQuoteException();
        }
    }
}
~~~

Conditions that cannot be inferred from the snippet alone:

- Snapshots must come from a trusted store matching the source and currency pair; clients must never forge a `RateSnapshot` with fresh timestamps.
- Configuration must be thoroughly validated, including null values, out-of-range durations, maximum caps, and timestamp parse errors. Time errors must reject the transaction, not degrade to "skip freshness."
- `effectivePolicy` must be the effective policy determined by the server. Never accept `maxRateAge` or `quoteTtl` from the request.
- In the example, the current policy can shorten the acceptance window, but never extends `storedQuoteExpiresAt`. If a product guarantees the policy active at quote issuance, appropriate versioning and commitment mechanics are needed rather than arbitrarily applying new rules.
- `acceptedAt` must be sampled after acquiring locks and right at the decision point. Never pass a client timestamp, request-arrival timestamp, or stale value from before queue waiting.

Pass a `Clock` or controllable time source into the domain layer for testing. When using database time, know whether the DB function returns statement execution time or transaction start time. A value frozen at transaction start may already be stale after waiting on locks.

A solid implementation principle is using the same authoritative time source for both validating and persisting `acceptedAt`. Multi-node systems must also monitor clock drift; using UTC formatting does not synchronize physical clocks.

## 7. Atomic acceptance and retry handling

### 7.1. Do not separate expiry checks from quote consumption

Dangerous flow:

~~~text
Read quote → looks unexpired.
Wait for account locks or call external service.
Time elapses.
Mark quote used and transfer funds without re-checking.
~~~

Fix with a protocol such as:

~~~text
BEGIN
  Claim idempotency right within the proper scope.
  Lock quote, accounts, and authorization data in consistent order.
  Sample fresh decisionTime.
  Check permissions, quote contents, state, expiry, and data age.
  Consume quote via conditional state transition.
  Record conversion, ledger, limits, command result, and outbox.
COMMIT
~~~

Locking the quote stops two transactions from consuming the same quote, but does not freeze time. Expiry validation must sit at the chosen decision point after any required waits. All other write paths must follow the same state protection mechanism.

Illustrative SQL for the state transition once remaining conditions are satisfied:

~~~sql
UPDATE fx_quote
SET status = 'CONSUMED',
    accepted_at = :decision_time,
    conversion_id = :conversion_id,
    version = version + 1
WHERE quote_id = :quote_id
  AND tenant_id = :tenant_id
  AND actor_id = :actor_id
  AND status = 'ACTIVE'
  AND expires_at > :decision_time
  AND version = :expected_version;
~~~

The example binds the quote to an individual actor. For corporate accounts or delegated authority, replace the `actor_id` predicate with the appropriate object policy. Never drop authorization checks simply to support multiple users.

Affected rows must equal one. The statement does not check full data age, spending authority, or available funds; those conditions must still be guarded in the same protocol. If financial posting fails, the quote state change must also roll back.

### 7.2. Retries after expiry are not always new commands

Suppose a conversion committed before expiry, yet the client never received the response. The client retries after `expiresAt`:

- If it is the same already-committed command, return the prior result after read-authorization checks; do not reprice or move funds again.
- If the command was never successfully accepted, the expired quote must be rejected.
- If the same idempotency key is reused with a different `quoteId` or command-affecting content, return a conflict.

An idempotency key should have an appropriate scope, such as:

~~~text
unique(tenantId, actorId, operationType, idempotencyKey)
fingerprint = canonical representation of quoteId and relevant command contents
~~~

The constraint that a quote can only be consumed for one conversion must still exist independently. Relying solely on the request's idempotency key lets a caller supply a new key to attempt consuming the quote again.

Never silently create a new quote under the same key and execute with a different target amount. Accepting a new price must abide by user consent or price-tolerance limits granted by the user.

### 7.3. Approval does not make a quote live forever

In organizational workflows, a request may wait for an approver longer than the quote's lifetime. Choose one of the clear policies:

- Allow approval only while the quote is unexpired, and still re-check at acceptance time.
- Approve the intent or limit, then generate a new quote and re-confirm pricing terms per defined rules.
- Use a true rate-hold mechanism with sufficient duration and backing guarantee.

Never alter a quote's timestamp after approval. Never allow an approval for 100 USD and a specific recipient to apply automatically to another amount or recipient.

## 8. When may a quote outlive its source data?

Not every quote must expire at `observedAt + maxRateAge`. A quote may be backed by a separate agreement valid for longer. In that case, old data is not being "refreshed"; the system is relying on **a different commitment basis**.

You must store terms such as:

~~~text
guaranteeReference
guaranteeingParty
guaranteedRate or guaranteed target amount
guaranteedSourceAmount or cap
validUntil
usage authority and cancellation conditions
providerQuoteId (if any)
state: reserved, used, cancelled, or uncertain outcome
~~~

The invariant becomes: the transaction must use the exact valid commitment, matching subject, matching amount, and matching execution terms. Never just accept a client-sent `guaranteed=true` flag and skip data-age checks.

If the system itself bears the rate-hold risk, model the corresponding budget, limits, and obligations. If a provider guarantees it, know when the provider considers an order accepted. Being accepted by an internal API before the deadline does not prove the provider will execute it later.

For example, an outbox worker lagging 30 seconds may dispatch the order past the provider's deadline. An outbox guarantees persisting the intent to send alongside the local transaction; it does not extend an external commitment's validity.

When the external outcome is unclear due to a timeout, do not assume the quote was unused and allow a second conversion order. Query, reconcile, or continue with the same command identifier per the provider's mechanism. Repricing, reversing, or releasing funds must all be grounded in state evidence to avoid both executing externally and refunding internally.

## 9. Caches, fallback sources, and market schedules

### 9.1. Principles for using stale data

| Situation | Appropriate handling |
|---|---|
| Cache hit, but data is too old for transactions | Do not accept new orders based on that snapshot |
| Source failed, yet snapshot is still within defined bounds | May use if source policy and quality still allow |
| Snapshot expired with no valid fallback source | Pause creating or accepting quotes under the strict flow |
| UI showing reference information only | May display stale data if product allows and time/status are clearly labeled |
| Separate valid rate-hold commitment exists | Handle per commitment and its state; do not alter source data age |
| Source delivers newer record late or out of order | Apply sequence, revision, and timestamp rules per source contract |

A refresh task running every minute does not prove data is always under one minute old. The task can fail, the source can return stale records, or queues can lag.

A "serve stale while revalidating" pattern can help display flows, but must not automatically become the acceptance policy for monetary transactions. Separate flows that tolerate stale data from flows with strict age bounds.

### 9.2. Fallback sources must be semantically compatible

Do not swap source A for source B simply because B returns a fresher number. Match:

- Same currency pair and conversion direction.
- Same rate type, such as reference, bid, ask, or executable rate.
- Timestamp semantics and source latency.
- Spread, fee, limit, and rounding policies.
- Source acceptance criteria and quality thresholds.

If a rate must be inverted, define direction and rounding per policy. Never take the bid price of one direction and assume its reciprocal is the executable ask price in the opposite direction.

Issued quotes must retain their own source and pricing terms. Switching sources for new quotes must not silently modify existing quotes.

### 9.3. Do not misuse market schedules

A source may publish prices per session, daily, or event-driven. Outside active sessions, a clock-time-old price may still be the latest published record.

"Latest published" and "fresh enough to trade" are two different concepts. The product must define whether closing or fixing prices are allowed out-of-hours, during which windows, for which operation types, and under what limits.

If allowed, store `sourceKind` and the corresponding policy so that data is not labeled as a freshly observed live market price. Never loosen thresholds arbitrarily during a source outage; planned market schedules and source outages are two distinct situations that must be identified separately.

### 9.4. Detecting anomalous clocks and latency

Monitor at least:

- Age of snapshots used to create quotes and accept conversions.
- Delay between source timestamp and receipt timestamp.
- Elapsed time from data receipt until quote consumption.
- Queue lag and lock wait times.
- Frequency of future timestamps or out-of-order records.
- Rejection counts for stale rates, expired quotes, or invalid sources.
- Fallback rate and instances where fallback sources fail criteria.

These metrics distinguish "provider is slow" from "worker is lagging" or "node clock drifted." Alert thresholds must derive from the product's actual acceptance window, not just HTTP error rates.

In conversion audit records, store quote ID, snapshot ID, source, policy version, `observedAt`, `expiresAt`, and `acceptedAt`. Storing only the numeric rate does not prove the transaction was accepted within its deadline.

## 10. Abuse patterns to recognize

### 10.1. Altering rate or deadline in the request

The caller sends a more favorable `rate`, extends `expiresAt`, or changes `observedAt` to the current time.

The defense is using server-stored quotes or quote contents integrity-protected by a server-verified mechanism. Client-returned data serves only as a reference or comparison check. Even a valid quote signature does not replace checking unused state, object-level permission, and current expiration.

If using self-contained signed quotes, verify the key, usage scope, version, expiry, and bound fields. You still need a consumption mechanism or business identifier to prevent replay when the product requires single-use quotes.

### 10.2. Refreshing timestamps without a new observation

A process reads a stale cache entry and rewrites `cachedAt=now`. Downstream services then use `cachedAt` to compute rate age, keeping the data alive forever.

Preserve the source timestamp and data provenance across all cache layers. Copying a value must never count as a new price observation.

### 10.3. Holding multiple quotes and picking the best one

A user repeatedly requests quotes at different times and only executes the best one after the market moves. Within limits approved by the product, this may be legitimate behavior; if the pricing model did not price in that optionality, the system faces unexpected exposure.

Define expirations, active-quote counts, amount scopes, replacement rules, or rate-hold costs. Rate limiting reduces resource abuse, yet does not replace expiry and quote-scope controls.

### 10.4. Bypassing approval or using another user's quote

Someone extracts a `quoteId` from logs, history, or another account and confirms it under their own identity. Another changes the source account after a quote was approved.

The backend must verify object relationships, spending permission, and approved contents. An unpredictable quote ID does not grant permission to use it. Changes affecting the monetary obligation must invalidate prior approvals or pass through a defined amendment workflow.

### 10.5. Flooding the queue before expiration

Callers submit bursts of requests right before expiry expecting the HTTP arrival timestamp to suffice. If workers use that timestamp instead of the decision point, quotes can be accepted long after the allowed window.

Record `requestReceivedAt` and `acceptedAt` separately. Never substitute the first for the second in this lesson's model.

### 10.6. Exploiting feed errors to extend stale prices

Users wait for a provider outage or try to stress refresh pipelines to exploit a "on error, use the last known price indefinitely" rule.

Never extend deadlines on error. If the product has an approved fallback pricing mode, it must carry its own age limits, caps, source, and conditions, and be recorded in the audit log.

## 11. Testing attack scenarios and time boundaries

The examples below use a controllable clock rather than waiting in real time. Fix the data at `09:00:00Z`, `maxRateAge=120s`, quote created at `09:01:45Z` with `quoteTtl=60s`. The valid deadline is `09:02:00Z`.

| Scenario | Result to prove |
|---|---|
| Create quote from already-stale data | Rejected; no pseudo-valid quote issued |
| Create quote at 09:01:45 | Expiry is 09:02:00, not 09:02:45 |
| Accept right before 09:02:00 | Can succeed if all other conditions are valid |
| Accept at exact 09:02:00 | Rejected under boundary expiration rule |
| Accept after 09:02:00 | Rejected; no monetary movement |
| Client extends `expiresAt` or edits `observedAt` | No impact on server conditions |
| Client shifts clock or timezone | Does not extend quote |
| Source data has future timestamp | Rejected or quarantined per policy; negative age is not treated as fresh |
| Cache just rewritten from old snapshot | `observedAt` unchanged; data still treated as stale |
| Provider returns same old record after refresh | Not treated as a new observation |
| Older snapshot arrives after newer snapshot | Does not roll back cache or store outside revision rules |
| Quote submitted before deadline, worker decides after deadline | Rejected in this lesson's acceptance model |
| Request waits on lock past expiration | Checked after acquiring lock and rejected |
| Another user uses an unexpired quote | Rejected by object authorization; no out-of-scope details leaked |
| Change amount, direction, or account after approval | Old quote and approval cannot be reused against policy |
| Two concurrent requests consume the same quote | Only one conversion can be accepted |
| Use a different idempotency key to re-consume quote | Does not create a second conversion |
| Retry after expiry for an already-committed order | Returns old result per read permissions; no extra funds moved |
| Retry after expiry for an unaccepted order | Rejected; does not use old request timestamp |
| Same idempotency key, swapped quote | Reports conflict; does not silently alter the order |
| Error writing ledger or credit inside transaction | Rolls back balance movement, quote consumption, and related limit data |
| Provider outage, snapshot expired | Does not create or accept new orders under the strict flow |
| Fallback has different rate direction or price type | Rejected before creating monetary obligation |
| Provider timeout after possible execution | Does not auto-create a second order or assume no conversion happened |
| Guaranteed quote with expired commitment or wrong amount | Rejected even if historical snapshot remains stored |
| Freshness window tightened while quote is active | Follows published versioned policy; does not silently extend stored deadline |

Concurrency tests must control when requests collide, such as using a barrier in the test environment. Never rely on random sleeps and conclude a race condition is fixed.

Verify durable outcomes, not just HTTP status codes:

~~~text
Number of accepted conversions.
Which quote was consumed and which conversion it bound to.
Balances, holds, and consumed limits.
Ledger entries with currency and conversion direction.
Idempotency record with fingerprint.
acceptedAt compared to expiresAt and rateDeadline.
Outbound command status and reconciliation trail.
~~~

For orders rejected due to expiry, an audit rejection may be recorded, but there must be no monetary impact or out-of-policy limit consumption. For retries of committed orders, prove that only a single monetary effect occurred.

Properties to verify across multi-operation sequences:

~~~text
Every new conversion in the strict model satisfies:
  acceptedAt < quote.expiresAt
  acceptedAt < snapshot.observedAt + effectiveMaxRateAge

No single-use quote binds to two successful conversions.
No retry alters the accepted values of a committed conversion.
No cache operation increments the observation time of source data.
Every conversion traces back to its quote, snapshot, source, and pricing policy.
~~~

When switching to a guaranteed rate-hold model, replace the data-age invariant at acceptance with the corresponding commitment invariants. Never leave a test unconditionally bypassing freshness checks simply because a `guaranteed` field exists.

## 12. Reviewing an exchange-rate processing path

A currency conversion flow can be traced along this chain:

~~~text
Data source and timestamp semantics
    → snapshot with exact currency pair and direction
    → data age per policy
    → immutable quote with usage authority
    → deadline computed from valid basis
    → check at actual acceptance point
    → atomic quote consumption and balance update
    → retries, external systems, and reconciliation
~~~

At each step, identify which data is server-proven, which timestamp is being used, and what can change before the decision is durably persisted.

A sound rate-freshness defense can explain **which data was used, what point in time it reflects, what basis authorized using it, and when the order was accepted**. Having just a numeric rate and a cache hit is not enough to protect business logic.

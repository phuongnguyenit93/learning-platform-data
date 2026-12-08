# Coupon expiration — Protecting promotional code validity periods

## 1. Expiration is a business rule that must be enforced

A promotion advertised as “valid through 22/11” that can still be applied after the end time is a business logic vulnerability. A request may be well-formed, the account validly authenticated, and the code present in the database; none of those prove the right to use the code is still active.

**Coupon expiration** is defining and enforcing the time boundary of a code's usage right. This boundary must hold when a customer adds a code to a cart, confirms an order, retries a request, pays, cancels an order, or receives a code back after a refund.

In the **Coupons** chapter of the business logic security module, the goal is not merely storing an `expires_at` column. Expiration must become a server-side invariant bound to object-level authorization, state machines, transactions, and idempotency to prevent holding stale quotes, using self-reported timestamps, or exploiting concurrent requests to extend benefits.

After this lesson, you will be able to:

- Define start time, end time, and the business step that must occur before expiration.
- Represent time accurately in Java and storage layers.
- Enforce expiration at the decision point, even after waiting on locks or queues.
- Distinguish coupon expiration, reservation expiration, quote expiration, and idempotency retention periods.
- Design boundary time tests without relying on real-clock waits.

The policies in this lesson are design examples. Each product must publish its actual handling, especially for near-deadline payments and already-held commitments.

## 2. Defining the time contract before writing conditions

### 2.1. Choosing a half-open validity interval

An easily testable representation is:

```text
not_before <= decision_at < expires_at
```

The interval `[not_before, expires_at)` includes the start timestamp and excludes the end timestamp. At the exact instant `expires_at`, a new usage has already expired.

Example `expires_at = 2026-11-22T17:00:00Z`:

| Decision timestamp | Expiration check result |
| --- | --- |
| Before `not_before` | Not started yet |
| Exact `not_before` | Inside validity interval |
| `2026-11-22T16:59:59.999Z` | Still valid if past start time |
| `2026-11-22T17:00:00Z` | Expired |
| `2026-11-22T17:00:00.001Z` | Expired |

A “valid” time result is only a necessary condition. The code must still match the right owner, tenant, campaign, cart, state, and usage limits.

Never use different boundary predicates across services—for instance, a code-apply API using `now <= expires_at` while a confirmation API uses `now < expires_at`. Boundary discrepancies produce inconsistent, hard-to-reproduce behavior.

### 2.2. “End of day” requires a specific date and timezone

If a code is valid through **22/11/2026 in `Asia/Ho_Chi_Minh`**, the exclusive end timestamp is:

```text
2026-11-23T00:00:00+07:00
= 2026-11-22T17:00:00Z
```

Do not store “23:59:59” as the last valid instant. That drops fractional seconds or depends on precision differences across layers. Use the start of the following day as the exclusive boundary.

Also never interpret calendar dates using the default timezone of a server or client device. A process running in UTC and one running in Vietnam must arrive at the exact same end instant.

### 2.3. Distinguishing different expiration types

| Expiration type | Meaning | Must not be inferred that |
| --- | --- | --- |
| Campaign expiration | Active period of the program | Every personal coupon stays valid until campaign end |
| Personal coupon expiration | Right to use a code or issuance | A code in a cart has already been consumed or reserved budget |
| Quote expiration | Window during which pricing output may be used | A quote can outlive coupon expiration |
| Reservation expiration | Duration holding a usage or budget slice | Capacity can be held indefinitely by resending the same request |
| Payment expiration | Lifetime of a payment session or attempt | A late payment outcome revives an expired coupon |
| Idempotency retention | How long the server stores operation results for retries | This grants a new coupon usage window |

When multiple limits apply simultaneously, define which acts as a hard bound. For example, a contract may specify a personal coupon expires 48 hours after issuance without exceeding campaign end time.

### 2.4. Explicitly choosing which step must occur before expiration

At least two models are valid if clearly designed and published:

| Model | Time condition |
| --- | --- |
| Re-check at usage finalization | Applying a code to a cart is provisional; the code must still be valid at finalization |
| Honor an accepted reservation | A valid reservation created before expiration grants completion until its own hold deadline, potentially past coupon expiration |

This lesson uses the first model by default: **a reservation does not automatically extend a coupon**. Hold expiration is capped by coupon expiration, and the finalization step checks both. The payment section analyzes consequences and the alternative model.

In the default model, `decision_at` is an authoritative timestamp captured within the data-protected processing block, after acquiring required locks and immediately before persisting the usage decision. It is not when the user clicked the button, when the request reached the gateway, or when the transaction began.

This contract evaluates at the defined decision point. The transaction may commit slightly after that point; it does not guarantee all physical operations, commits, and payments finish before expiration. If a product requires a different milestone, model and enforce that milestone explicitly.

## 3. Time invariants to protect

### 3.1. Validity intervals must be well-formed and authoritative

For time-bounded coupons:

```text
not_before < expires_at
issued_at and expires_at are determined from server sources
A new usage is valid only if:
    not_before <= decision_at < expires_at
```

If a code has an issuance-based TTL bounded by campaign schedule:

```text
not_before = max(issued_at, campaign_starts_at)
expires_at = min(issued_at + ttl, campaign_expires_at)
```

TTL in this example starts at issuance, not when the customer opens a page or first applies the code. If policy counts from activation, activation must be an authorized, once-only business step persisted durably.

If the formula yields an empty interval, reject issuing a usable coupon or clearly mark it unavailable; never silently shift dates to manufacture validity. `null`, parse errors, or out-of-range values must never default to “never expires.” Non-expiring mode, if it exists, requires an explicit policy type and dedicated configuration permissions.

### 3.2. Expiration must not be extended by access or retries

The following actions must not alter `issued_at` or `expires_at` outside policy:

- Reloading the coupon list page.
- Adding the code to another cart.
- Re-applying the code after a quote expires.
- Resending the same request with a new idempotency key.
- Re-syncing records from cache or replaying an issuance event.

A sliding TTL like `expires_at = now + 48 hours` on each read lets customers keep codes valid forever. Persist the original issuance timestamp and established deadline rather than recomputing from current access time.

### 3.3. Expiration does not replace state and authorization

```text
Can initiate usage =
    Authorized for coupon and order
    AND coupon is in an allowed state
    AND campaign and conditions remain valid
    AND not_before <= decision_at < expires_at
    AND usage limits and budget are sufficient
```

A redeemed or revoked code must not reactivate simply because expiration configuration was extended. If a clock steps backward, an already-finalized expired state must not revert to available. Reopening a code or issuing a replacement is a separate business action with history and permission checks.

## 4. Representing time and timezones in Java

### 4.1. Store absolute instants, preserve display context

`Instant` represents a point on the timeline, ideal for comparing validity across hosts. Human-readable calendar dates require a business timezone to convert into absolute instants. This representation aligns with [Instant in Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html).

Example converting “valid through 22/11/2026 in Vietnam”:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate lastUsableDate = LocalDate.of(2026, 11, 22);

Instant expiresAt = lastUsableDate.plusDays(1)
        .atStartOfDay(businessZone)
        .toInstant();

System.out.println(expiresAt); // 2026-11-22T17:00:00Z
```

`LocalDate` carries neither time-of-day nor timezone; `atStartOfDay(zone)` uses zone rules to find the valid start of the day per [LocalDate documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/LocalDate.html). In regions with daylight saving transitions, one calendar day is not always 24 elapsed hours.

Consequently, “48 hours from issuance” and “through the next two calendar days” are two different contracts. Use `Duration` for elapsed time; use date and timezone arithmetic for calendar conditions. If an input local time falls in a DST gap or overlap, apply an explicit resolution policy and persist the resolved instant.

At the storage layer, pick a type representing absolute instants, such as `timestamp with time zone` in PostgreSQL. When calendar rules must be reconstructed, store the business zone and policy version alongside it; the instant column alone does not replace that context.

### 4.2. Standardize precision

Java can represent sub-second fractions finer than some database columns or protocols. Define supported precision, normalize when issuing and storing deadlines, and compare consistently.

Never round `expires_at` upward on every serialization, guess epoch milliseconds vs. seconds, or compare timestamps as formatted display strings. Test the full path across API, driver, and database right around stored boundaries.

## 5. A testable time checker

Instead of calling a static clock everywhere, pass the decision timestamp into business logic. When obtaining time in the application layer, inject a `Clock`; `Clock.fixed` enables deterministic boundary testing per [Java SE 21 Clock documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html).

The example below targets Java 17+. It checks only the time window; permissions, state, limits, and writes belong in separate business logic layers.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Objects;

public final class CouponTimePolicy {
    private CouponTimePolicy() {}

    public enum TimeStatus {
        NOT_STARTED, ACTIVE, EXPIRED
    }

    public record Window(Instant notBefore, Instant expiresAt) {
        public Window {
            Objects.requireNonNull(notBefore, "notBefore");
            Objects.requireNonNull(expiresAt, "expiresAt");
            if (!notBefore.isBefore(expiresAt)) {
                throw new IllegalArgumentException("empty validity window");
            }
        }
    }

    public static Window issuedWindow(
            Instant issuedAt,
            Instant campaignStartsAt,
            Instant campaignExpiresAt,
            Duration ttl) {

        Objects.requireNonNull(issuedAt, "issuedAt");
        Objects.requireNonNull(campaignStartsAt, "campaignStartsAt");
        Objects.requireNonNull(campaignExpiresAt, "campaignExpiresAt");
        Objects.requireNonNull(ttl, "ttl");

        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("ttl must be positive");
        }
        if (!campaignStartsAt.isBefore(campaignExpiresAt)) {
            throw new IllegalArgumentException("invalid campaign window");
        }

        Instant start = issuedAt.isAfter(campaignStartsAt)
                ? issuedAt : campaignStartsAt;
        Instant personalExpiry = issuedAt.plus(ttl);
        Instant end = personalExpiry.isBefore(campaignExpiresAt)
                ? personalExpiry : campaignExpiresAt;

        return new Window(start, end);
    }

    public static TimeStatus evaluateAt(Window window, Instant decisionAt) {
        Objects.requireNonNull(window, "window");
        Objects.requireNonNull(decisionAt, "decisionAt");

        if (decisionAt.isBefore(window.notBefore())) {
            return TimeStatus.NOT_STARTED;
        }
        if (!decisionAt.isBefore(window.expiresAt())) {
            return TimeStatus.EXPIRED;
        }
        return TimeStatus.ACTIVE;
    }

    public static TimeStatus evaluateWithClock(Window window, Clock clock) {
        Objects.requireNonNull(clock, "clock");
        Instant decisionAt = clock.instant();
        return evaluateAt(window, decisionAt);
    }

    public static void main(String[] args) {
        Instant end = Instant.parse("2026-11-22T17:00:00Z");
        Window window = new Window(end.minus(Duration.ofDays(1)), end);

        for (Instant time : List.of(
                end.minusMillis(1), end, end.plusMillis(1))) {
            Clock fixedClock = Clock.fixed(time, ZoneOffset.UTC);
            System.out.println(evaluateWithClock(window, fixedClock));
        }
        // ACTIVE
        // EXPIRED
        // EXPIRED
    }
}
```

Key details:

- `!decisionAt.isBefore(expiresAt)` covers exact equality at expiration. Checking only `decisionAt.isAfter(expiresAt)` leaks the exact expiration instant.
- Use one `decisionAt` per evaluation. Calling the clock multiple times within a single check can straddle a boundary and yield hard-to-explain results.
- `issuedWindow` does not substitute `issuedAt` with the call time. Use it at issuance or to reconstruct from original data, never letting event replay slide the deadline.
- Empty windows after clamping to campaign expiration are rejected. Excessively large TTLs causing time-range overflow must also be treated as invalid configuration, never catching and ignoring exceptions to allow usage.
- `ACTIVE` here refers solely to time. Never cache this result and assume the code stays usable for subsequent steps.

When taking the decision time from the database, pass the database-returned `decisionAt` into the checker. An application-level `Clock.systemUTC()` provides an absolute instant but does not guarantee synchronization across nodes or concurrency protection.

## 6. Checking on the server and at the effect-recording step

### 6.1. Never accept authoritative time from the client

A code application request might contain only the code, order, and expected version:

```http
POST /orders/order-demo-42/coupon
Idempotency-Key: apply-demo-42
Content-Type: application/json

{
  "couponCode": "WELCOME-DEMO",
  "expectedOrderVersion": 8
}
```

Fields like `clientNow`, `expiresAt`, `issuedAt`, `isExpired`, `approved`, or `ignoreExpiration` must never determine validity. Users can alter device clocks, headers, cookies, or payloads. Reject or ignore out-of-contract fields without mapping them into authoritative records.

Before checking expiration and writing effects, the server verifies:

1. Customer identity, tenant, and permissions for the coupon and order.
2. Coupon belongs to the right recipient, is unused, and is not revoked.
3. Order version allows modification; prices and products come from server sources.
4. Policy version, conditions, and actual deadline from authoritative sources.
5. Time at the decision point, not self-reported time.
6. Finalizing coupon, limits, budget, and order atomically in an appropriate transaction mechanism.

A “check coupon” API can improve UX, but its success response does not replace checking at the actual consumption step. The principle of tying authorization gates directly to transaction execution is covered in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html); here that idea prevents relying on stale expiration checks.

### 6.2. Avoiding TOCTOU gaps between check and write

An unsafe flow:

```text
16:59:59.900  Read coupon: still valid
16:59:59.950  Wait on lock for order or budget counter
17:00:01.000  Lock acquired
17:00:01.010  Use old check result to record usage
```

If the contract checks at the decision point after acquiring locks, this request must be rejected. Simply arriving at the server before the deadline is insufficient.

Reference flow with a transactional database:

```text
BEGIN
  Verify permissions and claim idempotency lock.
  If exact operation already completed: return prior result per access permissions.
  Lock coupon, order, and related records in uniform order.
  Read/lock policy version or verify equivalent versioning mechanism.
  Reconstruct eligibility and amounts; verify state and limits.
  Capture decision_at from authoritative time source after lock waits.
  Verify not_before <= decision_at < expires_at.
  Transition coupon state and persist decision with decision_at.
  Persist order, limits, promotion ledger, idempotency result, and outbox.
COMMIT
```

If further lock acquisition or slow external calls occur after capturing `decision_at`, reposition the decision point per contract. Never carry an old timestamp across an unbounded wait and call it “current time.” Writes after the decision point should be short; external payment calls do not belong inside this long-locked transaction.

### 6.3. Be careful with the meaning of `now()` in databases

In PostgreSQL, `CURRENT_TIMESTAMP` and `now()` reflect transaction start time; `statement_timestamp()` reflects statement start time; `clock_timestamp()` returns real wall-clock time at invocation. This distinction is documented in [PostgreSQL 18 Current Date/Time documentation](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

Thus, a transaction starting before expiration and waiting on a lock past expiration may still observe `now()` before expiration. If the contract requires checking time after acquiring locks, fetch the time appropriately at that exact point, for example:

```sql
-- Run after acquiring required locks in the same transaction.
SELECT clock_timestamp() AS decision_at;
```

The application receives this value and binds it into the write statement rather than taking a client parameter. Simplified example for direct personal coupon consumption from `AVAILABLE`:

```sql
UPDATE coupon_instance
SET state = 'REDEEMED',
    redeemed_at = :decision_at,
    redeemed_order_id = :order_id,
    version = version + 1
WHERE coupon_instance_id = :coupon_id
  AND tenant_id = :tenant_id
  AND owner_customer_id = :customer_id
  AND version = :expected_coupon_version
  AND state = 'AVAILABLE'
  AND not_before <= :decision_at
  AND :decision_at < expires_at
RETURNING coupon_instance_id, redeemed_at, version;
```

Only when exactly one row transitions may corresponding effects proceed. If zero rows return, roll back the operation's changes; classify the cause using only authorized data. The statement above illustrates only the final predicate, not the entire redeem flow: order authorization, campaign, budget, locks, pricing, and duplicate prevention must still be enforced.

For reserved coupons, the predicate must require `RESERVED` with matching `reservation_id`, order, customer, and hold expiration; never drop binding checks merely to reuse a sample query. Multi-use public codes need individual redemption records and separate counters rather than marking the entire public code `REDEEMED` after the first customer.

## 7. Reservations and state machines around expiration

### 7.1. Reservation expiration must not slide infinitely

Under this lesson's default model:

```text
reservation_expires_at = min(
    reservation_created_at + reservation_ttl,
    coupon.expires_at
)

Finalizing a reservation requires:
    coupon.not_before <= decision_at < coupon.expires_at
    AND decision_at < reservation_expires_at
    AND reservation is active, matching coupon, order, and customer
```

For example, a coupon expires at 17:00, and a customer holds it at 16:58 with a 5-minute TTL. The actual hold deadline is 17:00, not 17:03. If created at 16:50 with a 5-minute TTL, it expires at 16:55 even though the coupon lasts until 17:00.

Retrying the hold creation returns only the existing record; never change `reservation_created_at`. If a product allows hold extensions, enforce total bounds, re-check conditions, and do not exceed coupon expiration under this model. Never let UI heartbeats extend entitlements automatically.

### 7.2. Reference state model

For a single-use personal coupon, you can model:

```mermaid
stateDiagram-v2
    [*] --> AVAILABLE
    AVAILABLE --> RESERVED: Hold while still valid
    RESERVED --> REDEEMED: Valid finalization before both deadlines
    RESERVED --> AVAILABLE: Release while coupon remains valid
    RESERVED --> EXPIRED: Coupon expired
    AVAILABLE --> EXPIRED: Passed expiration unused
    AVAILABLE --> REVOKED: Authorized revocation
    RESERVED --> REVOKED: Revoke and resolve hold
```

The diagram omits not-started states and system-specific operational steps. `AVAILABLE` does not prove time validity by itself: a record not yet updated by a background job must still be rejected if `decision_at >= expires_at`.

A `REDEEMED` coupon is usage history, not an available code to transition to `EXPIRED` once the clock passes the deadline. For refunds or cancellations, link to the original transaction and apply restoration policy; never run bulk jobs overwriting already-used states.

Expiration jobs, finalization, release, and revocation must safely contend on the same record or version. Only one corresponding transition may win. Never let a later release job overwrite `REDEEMED` back to `AVAILABLE`.

### 7.3. Persisted EXPIRED status is supporting data

A job can update unused expired codes to aid search, notifications, or hold cleanup. Redemption APIs must still compare time directly against stored deadlines.

Checking only `state != EXPIRED` opens the door to expired codes whenever the job lags, disconnects, or halts. Conversely, deleting expired records immediately can destroy evidence needed for retries, refunds, and investigations.

Separate clearly:

- **Loss of usage right:** decided by time policy and state.
- **Derived status update:** aids operations and queries.
- **Data deletion or archival:** follows system history retention schedules.

## 8. Payments and retries after coupon expiration

### 8.1. Finalized before expiration vs. awaiting finalization

In one implementation of the default model, the system finalizes coupon usage when the customer confirms the order and locks pricing, prior to opening a payment session. The coupon must be valid at that decision point. Once the transaction finishes, the order stores the locked price version and references the used coupon.

If the customer pays for this order after coupon expiration yet within the separate payment deadline, this can be completing a transaction whose benefit was validly committed, not a new coupon usage. The server matches the exact order, price version, and payment state without creating another redemption.

If the customer only added the code or held it before expiration, then confirms the order after expiration, there is no prior committed finalization to honor. Reject the promotion or re-quote per policy. When the payable amount changes, require customer confirmation of the new price before proceeding with payment; never silently alter the amount of an already-confirmed payment order.

Another system might finalize coupons upon payment success. Then define explicitly whether “succeeded before expiration” means internal confirmation time or the authoritative payment event timestamp. Never take client-sent `paidAt` as proof, and do not substitute webhook arrival time for business time if the contract specifies otherwise.

### 8.2. If choosing to honor holds past expiration

An alternative model may let a hold accepted at 16:59 complete until 17:04 even though the coupon ends at 17:00. To keep this a controlled entitlement:

- Record acceptance timestamp, separate completion deadline, and policy version immediately upon hold success.
- Hold corresponding usage capacity and budget; bind completion rights to one order, customer, and price version.
- Disallow transferring the hold to another cart or creating new holds after coupon expiration.
- Never auto-extend on retries, device changes, or repeated API calls.
- Distinguish rights to complete an old hold from rights to apply a new coupon.
- Handle expiration, cancellation, and late payment outcomes via safe state transitions.

This is a different policy from capping hold expiration by coupon expiration. Never mix one model's formula with implicit exceptions from the other.

### 8.3. Retrying prior success does not revive a code

Suppose an operation validly finalized a coupon at 16:59:59 but the HTTP response was lost. The customer resends the same key after 17:00. If the server finds the exact committed result of that same operation, it may return that result after checking access permissions.

This does not grant the promotion again. The returned result must reference the exact same order and usage record.

| Post-expiration situation | Handling |
| --- | --- |
| Same key and payload, committed before expiration | Return old result; write no new effects |
| Same key, different payload | Conflict error; not a valid retry |
| Same key, prior attempt rolled back with no committed result | If executed anew, check new time and reject as expired |
| New key attempting first-time use | Check current expiration; never borrow old request time |
| New key, coupon already used on another order | Reject per state and business constraints |
| Unknown whether prior transaction committed | Look up durable outcome; never guess and reissue |

Idempotency retention does not replace single-use constraints. Once keys are pruned from storage, state and business keys must still prevent re-finalizing the same entitlement.

### 8.4. Payment timeout does not prove transaction failure

If a payment command was dispatched and its outcome is unknown, the coupon or payment session passing expiration does not prove it is safe to restore the code and release all commitments.

Verify or resolve the ambiguous state per the payment gateway protocol. A late success webhook must reconcile transaction, amount, order, price version, and current state. Never allow a webhook to attach an expired coupon to another order or bypass finalization rules.

If the transaction cannot complete under valid commitments, use designed business workflows such as re-verification, cancellation, or refund. These actions require permissions, idempotency, and audit history rather than editing `expires_at` to retroactively legitimize the outcome.

## 9. Caches, queues, and distributed time sources

### 9.1. Caches only accelerate reads

A cached code list may show a coupon as valid, yet redemption operations must re-verify expiration and state at the authoritative source. A cache entry still holding a key with an unexpired TTL does not prove the usage right still exists.

When caching coupon data, bound TTL by remaining validity and freshness requirements. However, early revocation, shortened deadlines, or policy changes still require versioning or proper invalidation. Refreshing a cache entry must never extend the original deadline.

Signed quotes or tokens protect integrity of signed fields, yet expiration, subject, state, and prior usage must still be checked. A signature does not make an expired quote valid or authorize altering a revoked coupon.

### 9.2. Queue enqueue time is not implicitly usage time

If a command enters a queue before expiration but a worker processes it after expiration, a decision-point check model will reject it. Never trust an untrusted producer's `requestedAt` field to backdate an operation.

If a product commits to honoring rights from acceptance time, the acceptance step must write a durable acceptance record after verifying conditions, deduplicating, and holding required resources. A timestamp attached to a raw message alone cannot replace that protocol.

### 9.3. Clock skew and backward steps

Choose an authoritative time source for finalization, keep it synchronized, and monitor clock health. Two services with skewed clocks can disagree near boundaries. A centralized source reduces drift, though unavailability or skew on that source still needs handling.

If reliable time cannot be determined within defined operational bounds, never default to skipping expiration checks. Return a temporary error for the coupon operation; continuing checkout at a different price must go through corresponding price confirmation.

Monotonic process uptime clocks like `System.nanoTime()` suit local timeouts, not UTC instants stored or compared across hosts and restarts. Absolute wall clocks also must not be assumed strictly monotonic; finalized history and states prevent resurrecting codes on backward clock steps, while time-source health needs separate monitoring.

Never add a hidden “30-second grace tolerance” to every check to mask clock skew. A grace period alters business entitlements; if used, it must be explicitly modeled, bounded, and audited as policy rather than hidden technical config.

## 10. Extensions, revocations, and refunds

### 10.1. Extending expiration is a privileged operation

Changing `expires_at` modifies valuable entitlements. Admin flows must check permissions on the specific tenant, campaign, and coupon while recording old deadline, new deadline, actor, reason, timestamp, and version.

Decide clearly whether extensions apply only to unused coupons or can reopen already-expired codes. If reopening is allowed, make it an explicit authorized state transition or replacement coupon issuance, not an automatic side effect of date comparison.

Extensions must not implicitly reopen redeemed or revoked coupons. They must also not exceed campaign expiration if the contract treats campaign expiration as a hard bound, unless campaign policy is modified via an authorized workflow.

When modifying deadlines, handle existing caches, quotes, and holds by version. For instance, shortening a deadline cannot merely update one column while ignoring completion rights already accepted under a hold-outliving-expiration model.

### 10.2. Refunds do not reset issuance dates

If policy returns code usage rights upon order cancellation, keep the original expiration. Post-expiration cancellation must never turn into:

```text
issued_at = cancellation_time
expires_at = cancellation_time + original_TTL
state = AVAILABLE
```

That behavior enables order-then-cancel loops to extend codes. A restored code can only be used again if policy permits, state transitions safely, and the original validity window remains open.

If the business wants to grant goodwill compensation, issue a replacement entitlement with its own identifier, deadline, reason, and reference to the old code. Prevent duplicate goodwill grants from replayed webhooks or support requests. Never rewrite original usage history to pretend the transaction never happened.

## 11. Testing time boundaries and abuse scenarios

### 11.1. Unit testing with fixed timestamps

For interval `[S, E)`, test at minimum:

| Timestamp or configuration | Expectation |
| --- | --- |
| `S - 1` supported precision unit | Not started yet |
| `S` | Valid with respect to time |
| `E - 1` supported precision unit | Still valid |
| `E` | Expired |
| `E + 1` supported precision unit | Expired |
| `S = E` or `S > E` | Reject validity interval configuration |
| Zero, negative, or out-of-range TTL | Reject configuration or issuance |
| Personal expiration past campaign expiration | Effective expiration capped per policy |
| Issuance timestamp after campaign ended | Do not create a usable coupon |
| Changing process default timezone | Determined expiration instant unchanged |
| Serialize then deserialize deadline | Neither extended nor shortened beyond precision contract |

Use `Clock.fixed` or pass `Instant` directly to test exact boundaries. Never write tests that wait until midnight or sleep for seconds; they are slow, flaky, and usually miss exact equality at expiration.

If operating across regions, add DST transition dates, missing/ambiguous local times, month/year rollovers, and leap years. Expectations must follow the chosen calendar-time or elapsed-time contract.

### 11.2. Integration tests and logic attack scenarios

Execute these cases in a test environment with coupons, orders, and a simulated payment gateway:

| Scenario | What to verify |
| --- | --- |
| Altering device clock before expiration | Server outcome unchanged |
| Sending `clientNow`, `expiresAt`, or `ignoreExpiration` | Does not override authoritative clock or deadline |
| Using another customer's or tenant's coupon | Rejected by authorization, even if unexpired |
| Adding code before expiration, confirming after | Rejected under finalization re-check model |
| Transaction starts before expiration, waits on lock past expiration | Uses post-wait timestamp; does not slip through via stale `now()` |
| Two near-deadline requests for single-use code | At most one finalizes; winner satisfies time contract |
| Stopping the `EXPIRED` updater job | Overdue coupons remain unusable |
| Cache still returns expired code | Effect-creating API still rejects |
| Retrying reservation multiple times | Hold expiration does not slide and stays within hard bounds |
| Operation succeeded before expiration, retried after | Returns old result; creates no new effect |
| Prior operation rolled back, retried after expiration | Evaluated as fresh execution and rejected |
| Command enqueued before expiration, processed after | Follows decision-point policy or stored acceptance entitlement |
| Expiration job and redeem race | One valid state transition; never overwrites redeemed history |
| Post-expiration refund/cancel and replayed webhook | Does not start a fresh TTL or issue duplicate compensation |
| Extending a revoked or redeemed code | Does not reactivate outside authorized flows |
| Shortening deadline while old quotes exist | Stale version cannot bypass finalized policy |
| Late payment success webhook | Does not create a new redeem or attach code to another transaction |
| Time source faulty or skewed beyond tolerance | Does not skip expiration check; explainable error returned |

For the waiting-on-lock-past-expiration case, use one test transaction holding the lock, advance the test time source, then release the lock so the contending request proceeds. Verify `decision_at`, coupon state, usage records, order, and limits—not just the HTTP status code.

Transaction tests must verify rollbacks leave neither a redeemed coupon with an unrecorded order nor a discounted order with a still-available coupon. Idempotency tests must verify post-expiration replays reference the exact original effect.

### 11.3. Properties testable across datasets

```text
Given a fixed window and no extension:
    every decision_at >= expires_at disallows a new usage.

Advancing time must not automatically extend expires_at.
Changing display timezone does not change Instant comparisons.
Retries do not change issued_at, expires_at, or committed effects.
Hold expiration in the default model never exceeds expires_at.
Redeemed or revoked coupons do not automatically become available again.
```

Separate fixed-time properties from authorized-extension tests. When policy genuinely changes, verify version and change history rather than treating differing results as random bugs.

## 12. Audit and operational telemetry

To explain why a customer was rejected near expiration, persist:

| Group | Suggested fields |
| --- | --- |
| Objects | Internal coupon ID, tenant, customer, order, campaign |
| Validity | `issued_at`, `not_before`, `expires_at`, business zone, and policy version |
| Decision | `decision_at`, time source, outcome, and reason code |
| Transaction | Prior/new state, version, usage and reservation records |
| Deduplication | Operation ID, idempotency scope, reference to original result |
| Modifications | Extender/revoker actor, old/new deadlines, reason, and permissions used |
| Payment | Session and transaction references for reconciliation, free of payment secrets |

Use reason codes like `NOT_STARTED`, `EXPIRED`, `RESERVATION_EXPIRED`, `ALREADY_REDEEMED`, `REVOKED`, `VERSION_CONFLICT`, or `TIME_SOURCE_UNAVAILABLE` to distinguish incidents. Return only information matching caller permissions; never let code-validation APIs leak other users' personal coupons.

Do not log plaintext secret coupon codes. Internal identifiers or protected representations still support reconciliation when designed consistently.

Monitor finalizations with `decision_at >= expires_at` violating policy, holds exceeding hard bounds, codes reviving after refunds/cancellations, lock wait durations, worker lag, and clock skew. Separate retries returning cached results from new redemptions to avoid false alarms.

Clearing caches, running expiration jobs, or sending customer notices does not prove the redeem flow enforced time accurately. Reconciliation must rely on actual decisions, effects, and policy versions.

## 13. Coupon expiration implementation checklist

- [ ] Contract specifies which business step must precede expiration and the authoritative clock.
- [ ] Validity intervals use clear boundaries, consistent at the exact end instant.
- [ ] Calendar expiration dates carry a business timezone; comparison instants are stored absolutely.
- [ ] TTL binds to the originating event rather than sliding on access or retries.
- [ ] Coupon, order, customer, and tenant undergo object-level authorization.
- [ ] Time checks sit at the protected decision point after required lock waits.
- [ ] Quote, hold, payment, and idempotency lifetimes are clearly separated.
- [ ] Retries returning old results create no new usage; new keys cannot bypass business constraints.
- [ ] Caches and background jobs are not the sole expiration enforcement layer.
- [ ] Extensions, revocations, refunds, and goodwill reissues carry permissions, versions, and history.
- [ ] Tests cover boundaries, lock waits across expiration, late processing, and state races.
- [ ] Evidence is sufficient to explain decisions and monitor the time source.

A coupon loses its usage right because the business contract reached its validity boundary, not because the UI hid the code or a background job ran in time. Checking at the exact benefit-granting checkpoint, paired with appropriate states and transactions, upholds that commitment across every transaction path.

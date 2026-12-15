# Clock skew handling

## 1. Why does clock skew affect recovery?

An account recovery request can pass through multiple components: request intake API, verification service, token issuer, email worker, and the service executing password or MFA changes. Those components do not necessarily observe the same current time.

**Clock skew** is the difference between compared clocks. **Clock drift** is the tendency for error to accumulate over time as a clock runs faster or slower than a reference source. Clock adjustments can also cause wall-clock time to jump forward or backward.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, clock skew can cause a token to be treated as not yet valid, prematurely expired, or usable longer than intended. It also affects evidence expiration, approval requests, single-use grants, timeouts, and correlating security events.

The goal is not to make every request always succeed despite untrusted time. The system must define clear expirations, bound errors, and have a way to pause sensitive operations when evidence is insufficient to confirm a grant remains valid.

Example: the token-issuing node runs 40 seconds fast, while the verifying node runs 20 seconds slow. A token issued with a 5-minute lifetime could be accepted up to 6 real minutes, even if the verifier does not actively add any leeway.

## 2. Three types of time with different roles

| Type | Use for | Do not use for |
|---|---|---|
| Absolute time, such as UTC instant | Issuance time, expiration, and cross-system correlation | Definitively inferring causal order solely from timestamps |
| In-process monotonic clock | Measuring wait intervals, timeouts, or local durations | Storing deadlines for other nodes or restarted processes to read |
| Logical order, version, or sequence | Version control, event relationships, and concurrency handling | Proving a grant has expired in real time |

In Java, `Instant` is suitable for representing an absolute point in time. It does not by itself make the server clock accurate. `System.nanoTime()` is suitable for measuring elapsed differences within the same JVM per its contract, but its raw value is not a Unix timestamp and cannot be compared across two nodes.

Local duration measurement example:

```java
long started = System.nanoTime();
// Execute a bounded processing step.
long elapsedNanos = System.nanoTime() - started;
```

Do not store `started` in a database for another worker to calculate expiration. Also understand how the platform handles sleep, suspend, and measurement range limits; a monotonic clock does not replace all distributed deadline policies.

Sequences and case versions are useful when explaining which approval preceded a grant issuance. They cannot answer whether a token is still within its UTC validity period.

## 3. Define validity windows and time boundaries

A recovery grant may contain or reference these timestamps:

```text
issued_at: when the grant was issued.
not_before: earliest time use is permitted, if present.
expires_at: time when the grant is no longer accepted.
consumed_at: time when the grant was successfully consumed, if present.
```

A clear boundary rule is the half-open window:

```text
not_before <= check_time < expires_at
```

At exactly `expires_at`, it is expired. Apply this consistently across APIs, executing services, and authoritative data sources, avoiding `<` in one place and `<=` in another.

Timestamps must have explicit units and encodings. Seconds, milliseconds, and nanoseconds are not interchangeable. An integer misinterpreted by unit can make a token expire immediately or remain valid far longer.

Do not use `LocalDateTime` lacking time zone context to compare expirations across regions. Store instants in a unified UTC model; convert to the user's time zone only for display. Changing display time zones must not change token validity.

Expirations are established upon issuance or per the authoritative policy source. Verification retries must not reset `expires_at = now + TTL`, because each attempt would extend the grant.

## 4. Leeway can extend access rights

Suppose the verifier reads time `T_v` and the system allows leeway `L`. A common check is:

```text
not_before <= T_v + L
T_v < expires_at + L
```

Those two relaxations have different effects: allowing earlier at the start of the window and later at the end of the window. Do not combine them into one "tolerance" setting without understanding the consequences.

If the issuer grants TTL `D`, issuer clock error is `e_i`, and verifier clock error is `e_v`, the expiration time accepted by the verifier in a simple model can reach:

```text
actual_issue_time + D + e_i - e_v + L
```

If both clock errors are known to have absolute value not exceeding `B`, the extension can reach `2B + L`. This result relies on assuming bounded error, not a guarantee that real clocks always remain within those bounds.

Illustrative example:

| Event | Real time | Relevant clock |
|---|---|---|
| Issue token | 12:00:00 | Issuer reads 12:00:40 |
| Record expiration with 5-minute TTL | 12:00:00 | `expires_at = 12:05:40` |
| Verifier 20 seconds slow | 12:06:00 | Verifier just reads 12:05:40 |

With strict checking and no leeway added, the verifier may accept before 12:06:00 real time. If 15 seconds are also added at the end, the limit in the example shifts to 12:06:15.

Therefore, a short TTL does not automatically create a short real-world window if clock error is unmanaged. Do not configure huge tolerances just to make "token expired" errors disappear. Define an error budget appropriate for the grant type and factor the leeway into accepted risk duration.

## 5. Choose an authoritative time source

A design must state which component decides grant expiration and which component decides a grant has been used.

Options may include:

- A grant-issuing and verifying service with a managed time source.
- Database time used at the point of state checking and grant consumption.
- Nodes synchronized within monitored bounds, with an explicit error policy.

Do not take client time, the `Date` header, or a requester-submitted timestamp as the clock deciding recovery. Clocks on user devices can be wrong or manipulated.

Database time helps reduce skew between application nodes at a single decision point, but does not by itself solve a misbehaving database clock, failover to a node with different time, or restoring old data.

An authoritative source also is not necessarily a function that always returns "now" in the expected sense. For instance, in PostgreSQL, `CURRENT_TIMESTAMP` is bound to the start of the transaction, not a clock advancing across statements within the transaction. If a transaction is held long, checking expiration using a stale timestamp may be inappropriate. Choose the function and check placement per actual contract.

Do not call an external time service on every request while ignoring latency, disconnection, and reliability risks. The architecture needs bounded time operation and defined reactions when bounds are exceeded.

## 6. Synchronize and monitor clock health

Time synchronization is an operational responsibility that must be designed alongside the application. Maintain a managed reference source, monitor offsets, synchronization status, and abnormal adjustment events.

Useful signals:

- Estimated offset relative to the system's reference source.
- Uncertainty of the estimate and time since the last valid synchronization.
- Clocks jumping backward, jumping forward, or slewing abnormally fast.
- Nodes newly booted, resumed, or restored from snapshots.
- Changes in time synchronization status after failover or network incidents.

"Time sync enabled" does not mean error is always zero. Applications need to know when conditions no longer justify trusting the error bound assumed by policy.

Production clocks should not be arbitrarily adjusted mid-recovery flow. When time is insufficiently reliable, stop issuing new grants, route decisions to another designed authoritative source, or pause sensitive operations.

A node can continue serving non-sensitive content while ineligible to issue recovery grants. Availability policy should differentiate by action rather than using a system-wide "skip all time checks" mode.

## 7. Conservative checking using a bounded time interval

Instead of assuming the current clock is exact, the system can represent estimated real time as lying within an interval:

```text
earliest <= current_real_time <= latest
```

This interval is only meaningful when operational mechanisms genuinely support those bounds. Do not hardcode error to 0 just to simplify the algorithm.

To accept only when the entire interval lies inside the validity window, require:

```text
earliest >= not_before
latest < expires_at
```

When the interval overlaps the expiration boundary, the system cannot be sure the grant remains valid. A conservative response is not executing and requiring re-verification through a sufficiently trusted source, rather than adding unbounded leeway.

Example, token expires at 12:05:00:

| Estimated time interval | Conclusion under conservative model |
|---|---|
| 12:04:40 to 12:04:50 | Eligible by time if past `not_before` |
| 12:04:55 to 12:05:05 | Uncertain, because it overlaps the expiration boundary |
| 12:05:00 to 12:05:10 | Expired |

This design trades some availability near the boundary to avoid late acceptance beyond known limits. Not every product uses the same strategy; what is essential is describing the risk level rather than accidentally extending deadlines.

## 8. Illustrative Java time checker

The example below only classifies time conditions. Inputs must be verified claims or authoritative server records, along with a time interval obtained from a trusted mechanism.

```java
import java.time.Instant;
import java.util.Objects;

public final class RecoveryTimeGate {
    public enum Result {
        ELIGIBLE_BY_TIME,
        NOT_YET_VALID,
        EXPIRED,
        TIME_UNCERTAIN,
        INVALID_WINDOW
    }

    public record TimeWindow(Instant earliest, Instant latest) {
        public TimeWindow {
            Objects.requireNonNull(earliest);
            Objects.requireNonNull(latest);
            if (latest.isBefore(earliest)) {
                throw new IllegalArgumentException("Invalid time estimate");
            }
        }
    }

    public Result check(Instant notBefore, Instant expiresAt, TimeWindow now) {
        Objects.requireNonNull(notBefore);
        Objects.requireNonNull(expiresAt);
        Objects.requireNonNull(now);

        if (!expiresAt.isAfter(notBefore)) {
            return Result.INVALID_WINDOW;
        }
        if (now.latest().isBefore(notBefore)) {
            return Result.NOT_YET_VALID;
        }
        if (now.earliest().isBefore(notBefore)) {
            return Result.TIME_UNCERTAIN;
        }
        if (!now.earliest().isBefore(expiresAt)) {
            return Result.EXPIRED;
        }
        if (!now.latest().isBefore(expiresAt)) {
            return Result.TIME_UNCERTAIN;
        }
        return Result.ELIGIBLE_BY_TIME;
    }
}
```

`ELIGIBLE_BY_TIME` does not mean recovery is permitted to complete. The backend must still verify correct token purpose, subject, tenant, case, revocation status, and single-use conditions.

The snippet does not compute uncertainty, verify signatures, or measure clock health. Those are external responsibilities; a client-sent `TimeWindow` must never be used as a trusted time source.

Constraints at issuance must also be checked: valid window, TTL within policy limits, and proper ordering of timestamps. A verifier seeing `expires_at` in the future does not prove the issuer granted the right duration for that grant type.

When checking an `issued_at` claim far in the future, use defined error bounds and verified results. Do not treat an arbitrary timestamp in an unverified token as evidence that the system's clock is wrong.

## 9. Time checks and single-use consumption must be consistent

Two nodes may both see a token as unexpired. They still must not use the token twice. Clock skew handling does not replace concurrency control and consumption state.

One design keeps grants in an authoritative data source, locks the record before deciding, and checks time within a consistent processing region. Conceptual PostgreSQL example:

```sql
BEGIN;

SELECT id, state, not_before, expires_at
FROM recovery_grant
WHERE tenant_id = :tenant_id
  AND id = :grant_id
FOR UPDATE;

WITH check_time AS MATERIALIZED (
    SELECT clock_timestamp() AS checked_at
)
UPDATE recovery_grant AS g
SET state = 'CONSUMED',
    consumed_at = check_time.checked_at
FROM check_time
WHERE g.tenant_id = :tenant_id
  AND g.id = :grant_id
  AND g.state = 'ACTIVE'
  AND g.not_before <= check_time.checked_at
  AND check_time.checked_at < g.expires_at
RETURNING g.id;

-- Proceed only when exactly one grant is consumed.
-- Write authentication changes and related audit in the same appropriate transaction.
-- If an error occurs in a required step, ROLLBACK; do not report completion.

COMMIT;
```

The SQL only illustrates time and state. A real flow must also verify permissions, token verification value, scope, case state, and policy. Do not execute the update solely based on a caller-supplied `grantId`.

Reading the time after acquiring the lock avoids using a stale timestamp collected while waiting on lock contention. Transactions must remain short, avoiding waiting on emails or calling external services while holding locks.

Define the **effective decision point**: for example, the moment the grant is checked and consumed in the transaction. Commit may happen after that point; do not describe the system as guaranteeing all external effects finish before `expires_at` if the design does not provide that guarantee.

If the operation executes in another service, do not consume the token and pass an unbounded command through an unlimited queue. Scoped commands or capabilities with idempotency, execution conditions, and final validation at the authoritative party are needed.

## 10. Queues, caches, and expiration jobs

An email-sending worker may pick up work later than token creation time. Token lifetime must not restart from when the worker sends or when the user opens the email, unless that is a clearly designed new grant issuance flow.

If a token already expired before sending, do not deliver content as if the token were still usable. Delivery can be skipped, appropriate state recorded, or an allowed re-issuance flow executed. Retries must not automatically create a new token on each attempt.

Jobs marking cases expired or cache TTLs help clean up data, but are not final security gates. Schedulers may run late and caches may not have expired yet due to differing clocks or storage mechanisms. The party using the grant must check current conditions.

Conversely, an entry disappearing from cache does not necessarily prove the grant was revoked everywhere. Revocation and consumption state require an authoritative source rather than relying solely on cache entry existence.

Do not recalculate grant age from event receipt time when an event arrives late. Preserve original issuance time and deadline semantics; delivery time is only operational metadata.

## 11. TOTP and user device clocks

Some recovery flows use time-based codes from an enrolled device. In such cases, distinguish device clock skew from skew between servers.

Code acceptance windows must be dictated by the authentication method's policy. Allowing more time steps increases accepted codes and widens guessing opportunities; do not open indefinitely just because a user reports an invalid code.

Handling must combine attempt limits, replay prevention when required by design, and checks that the device or secret is validly enrolled. Do not automatically synchronize a huge offset solely from a few codes submitted by an unverified user.

Device timestamps do not become the backend's authoritative time. Users can be guided to check automatic time settings, but never ask users to send MFA secrets, OTPs to staff, or backup codes over chat to "fix the clock."

TOTP leeway and recovery token leeway have different semantics. Do not copy one shared leeway configuration across every authentication mechanism.

## 12. Clock jumps, restarts, failovers, and restores

If a clock jumps backward, `now - issued_at` can become negative. Do not clamp it to 0 and grant a full extra TTL, as that can extend the grant. Detect the untrusted time state and apply the defined policy.

If a clock jumps forward, many grants may be considered prematurely expired. When the clock is corrected, do not automatically restore all terminated grants as if no decision occurred. Business state and time must be reconciled rather than merely rechecking a timestamp.

After a restart, do not use deadlines from the old process's monotonic clock. After failover, confirm the new node meets time requirements before issuing or consuming sensitive grants.

Restores carry another risk: used or revoked states may roll back to an older snapshot. Even if current wall time is accurate, an unexpired token in a snapshot may already have been used in a newer state. Reconcile security watermarks and authoritative history; checking `expires_at` alone is insufficient.

A highest-seen timestamp can aid rollback detection in specific designs, but does not by itself prove real time. The watermark must come from a trusted source, be protected, and not be easily pushed into the future by forged timestamps.

## 13. Responding when time cannot be trusted

A clock incident should not be turned into a conclusion that the user is fraudulent or identity evidence is wrong.

| Scenario | Appropriate response options |
|---|---|
| Node skew exceeds limit | Stop handling sensitive recovery operations on that node |
| Time interval overlaps expiry boundary | Recheck via sufficiently trusted source or do not execute |
| Unable to read single-use state source | Wait or reject in a controlled way; do not use stale cache to authorize |
| Clearly expired token | Guide toward permitted re-issuance path |
| Unit or policy misconfiguration | Block new grant issuance and fix configuration via ops procedure |

If failing over regions or nodes, only route to places guaranteeing the same security state and time requirements. Do not pick a "more permissive" node by trying sequentially until one succeeds.

User-facing responses should distinguish temporary errors from no-longer-valid requests within allowed disclosure limits. Internally, reasons like `TIME_SOURCE_UNHEALTHY` or `TIME_BOUNDARY_UNCERTAIN` can be logged; externally, detailed time configuration need not be exposed.

When a recovery path is paused due to time, fallback support options must still maintain verification standards. Staff must not use the incident as an excuse to skip MFA or issue manual grants with no expiration.

## 14. Audits and system observability

Useful fields for a time decision may include:

```text
operation_reference / grant_reference
issuer_reference / verifier_reference
policy_version / time_policy_version
issued_at / not_before / expires_at
checked_at or time_window_reference
estimated_uncertainty
time_source_health_reference
outcome / controlled_reason_code
case_version / consumption_reference
```

Do not log plaintext tokens or OTPs to make comparing timestamps easier. Grant references and minimal decision data usually suffice for tracing.

Metrics worth tracking include requests blocked for uncertain time, rate of tokens with anomalous issuance times after authentication, per-node offset, queue lag, and re-issuances due to delivery delays.

A spike in expired tokens can be caused by a slow email queue rather than clock skew. Cross-check multiple sources before changing leeway. Do not increase leeway just to pull an error chart down.

When building timelines, store both occurrence time and recording time, and use operation, revision, and state relationships. Do not sort timestamps and assert an action was definitely approved simply because its displayed time is smaller.

## 15. End-to-end scenario

An MFA replacement token is issued in region A and used in region B. The system uses server-side grants with fixed expiration and shared consumption state.

1. Issuer checks time health before issuance, recording `issued_at`, `expires_at`, case, and scope in the authoritative source.
2. Notification worker runs late. It does not extend the grant to send time; if the grant is no longer eligible to send, handle per re-issuance policy.
3. Region B authenticates the request and token, then checks the grant context instead of trusting the client clock.
4. One node in B has uncertainty exceeding limits and does not execute MFA replacement. The request is only handled via another route if that route holds the required state and guarantees.
5. At the authoritative consumption point, the system checks expiration together with single-use state within a consistent boundary.
6. Two requests with the same token cannot both succeed; the second sees the grant already consumed, even if according to its own clock the token was still unexpired.
7. Decisions and completed operations are audited by reference without logging tokens.
8. If an old snapshot is later restored, the system does not revive grants merely because the snapshot shows an unused state.

When users encounter errors because a node lacks sufficient time trust, guide them to continue through official channels. Do not ask them to change their clock to an arbitrary value or send secret codes to support.

## 16. Common design mistakes

- **Trusting client time:** the caller controls validity conditions.
- **Adding large leeway everywhere:** accidentally extends recovery privileges beyond the risk budget.
- **Resetting TTL on retries or email sends:** each processing attempt makes the grant live longer.
- **Using monotonic clocks across nodes:** comparing values that lack a shared origin.
- **Using timestamps as the sole decision order:** misinterpreting relationships between approval and execution.
- **Trusting schedulers as expiration gates:** delayed jobs allow old grants to remain usable.
- **Checking expiry before waiting on long locks:** operations act on stale timestamps.
- **Checking time only without consumption state:** two nodes can both use one token.
- **Restoring old state without reconciling revocations:** revives used or cancelled grants.
- **Blaming users when time sources fail:** misdiagnoses root cause and can lead to manual control bypasses.

Safe clock skew handling combines authoritative time sources, monitored error bounds, clear expiration semantics, and consistent recovery state. Time conditions are only one part of access authority; they must be verified alongside scope, decisions, revocations, and single-use enforcement right where the security change actually executes.

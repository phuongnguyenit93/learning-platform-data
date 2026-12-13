# Clock skew tolerance

## 1. Why is time tolerance a security rule?

In the **Time Based Rules** chapter, many business decisions depend on time: whether a price quote is still valid, whether a reservation has expired, whether an approval may be used to execute a transaction, or whether a request arrived within an allowed window.

Participating machines do not necessarily display the exact same instant. **Clock skew tolerance** is the margin permitted by policy when comparing timestamps between clocks that may diverge. Tolerance helps reduce false rejections near the boundary, while at the same time it can permit actions earlier or later than the timestamp recorded on the data.

In business-logic security, the question is not only “how far apart are the clocks”, but also “what entitlements are extended when the system accepts that skew”. One second of tolerance on a login token and one second of tolerance on a price-lock deadline can have very different impacts.

### Running example

A user holds three task-execution slots until `10:05:00Z`. They authenticate using a token issued by another service. The token-verification service has its own time tolerance to handle clock differences.

If the development team reuses the token tolerance to confirm the reservation, the user can keep using the reservation after `10:05:00Z`, while the system has already started reclaiming or allocating those slots to someone else. Similarly, a token having a valid issuance time does not prove that a quote or approval inside the workflow is still valid.

This lesson focuses on how to determine the time source, acceptance boundaries, tolerance scope, and decision points so they do not open a path to bypassing business deadlines, states, object-level authorization, or anti-replay controls.

## 2. Distinguishing concepts that are easily conflated

| Concept | Meaning | Design consequence |
|---|---|---|
| Clock offset | Difference of one clock relative to a chosen reference | Requires knowing the reference source and the measurement's trustworthiness |
| Clock skew | In this lesson, difference in readings between clocks at the same instant | Cross-service decisions must account for relative difference |
| Clock drift | Offset changing over time due to differing clock rates | An old measurement does not prove the clock currently remains within bounds |
| Network latency | Time data spends traversing the network | Not identical to clock difference |
| Queueing delay | Time spent waiting in a queue or waiting for processing resources | Must not automatically turn into a deadline extension |
| Timestamp precision | Granularity of time representation | Seconds, milliseconds, or nanoseconds do not by themselves guarantee actual accuracy |
| Time zone | Rule for representing local wall-clock time | Two different local time strings can refer to the same instant |
| Grace period | Extension window proactively permitted by business policy | Must be an explicit policy, not hidden under a technical config name |

Other literature may use the terms skew and drift slightly differently. What matters is identifying the quantity being measured: difference in readings versus difference in clock rate.

A request arriving late due to the network still arrives late relative to the server's receipt timestamp. To accept based on an earlier point, the system must have reliable proof of receipt and a matching business contract. A `sentAt` field self-reported by the client does not create that proof.

### Absolute instants and elapsed durations

- Use absolute instants with clear semantics to check deadlines like `expires_at` or `approval_valid_until`.
- Use an appropriate duration source to measure internal timeouts or a single process's execution budget.
- Do not compare two values directly just because both are integers: they may differ in units, origin epoch, or clock type.

Normalizing absolute instants to `Instant` or an equivalent type reduces representation confusion. Using UTC does not automatically synchronize clocks across machines.

## 3. Writing out the valid interval and two-sided tolerances

Suppose an entitlement has a start time `S` and an end time `E`. In this lesson's model, the baseline valid interval is half-open:

```text
S <= now < E
```

That means at exactly `S` it can start; at exactly `E` it has already expired. This rule must be consistent across the API, workers, database, and tests.

If policy permits:

- `L_early`: amount of time acceptable before the start point.
- `L_late`: amount of time acceptable after the end point.

then the condition is modeled as:

```text
S - L_early <= now < E + L_late
```

The two tolerances need not be equal. A feature may allow ending slightly late while strictly forbidding opening early. Putting a single `clockSkew` variable on every check without distinguishing the two sides hides this difference.

### Boundary example

Suppose `S = 10:00:00Z`, `E = 10:05:00Z`, `L_early = 2 seconds`, and `L_late = 2 seconds`. These numbers only illustrate the formula, not values that should be applied universally to real systems.

| `now` reading at verifier | Outcome per model |
|---|---|
| `09:59:57.999Z` | Rejected because earlier than lower bound |
| `09:59:58.000Z` | Accepted at the relaxed lower bound |
| `10:00:00.000Z` | Accepted |
| `10:05:00.000Z` | Accepted thanks to end-side tolerance |
| `10:05:01.999Z` | Accepted inside the relaxed window |
| `10:05:02.000Z` | Rejected at the relaxed upper bound |

Accepting at `10:05:00Z` in the example is an intentional consequence of `L_late`, not a default property of all deadlines. For a business deadline with no extension, the condition remains `now < E`.

### Precision must accompany rounding rules

If a deadline is stored in seconds while a service compares in milliseconds, the conversion rule must be defined. Do not arbitrarily round the current time down to seconds to “reduce errors”, because doing so can create an extra acceptance window.

Test both seconds and milliseconds right at conversion boundaries. A timestamp with the wrong unit must not be retried through multiple interpretations until one produces a valid value. Unparseable or out-of-range time data must be handled as invalid input per contract.

## 4. Calculate the effective expansion, not just the config value

For analysis, let `t` be ideal reference time and machine `i`'s reading be:

```text
C_i(t) = t + delta_i(t)
```

Within an assumed operating interval, if:

```text
|delta_issuer| <= epsilon_issuer
|delta_validator| <= epsilon_validator
```

then the difference in readings between the two machines can reach up to:

```text
|C_issuer(t) - C_validator(t)|
  <= epsilon_issuer + epsilon_validator
```

Two machines both “within one second” of the same reference does not mean they are within one second of each other. One machine fast by one second and the other slow by one second can differ by two seconds.

These upper bounds are assumptions for reasoning. Average or percentile measurements in monitoring do not automatically turn into absolute guarantees at every instant, especially during desynchronization or after a large clock step.

### Case A: the deadline is a fixed instant

Suppose `E` is an absolute business deadline, independent of the issuer's clock. The validator accepts when:

```text
C_validator(t) < E + L_late
```

If the validator's clock can run slow by at most `epsilon_validator`, the true instant accepted late can approach:

```text
E + L_late + epsilon_validator
```

Therefore `L_late = 0` does not prove the system has absolute accuracy relative to reference time. It only states that policy does not proactively add an extra buffer onto the chosen clock reading.

### Case B: the deadline is generated from the issuer's clock

Suppose the issuer creates the deadline using its reading at issuance time `t0`:

```text
E = C_issuer(t0) + TTL
```

The validator accepts if `C_validator(t) < E + L_late`. Substituting into the model:

```text
t < t0 + TTL + L_late + delta_issuer(t0) - delta_validator(t)
```

Under the stated upper-bound assumptions, the true age of an entitlement while it can still be accepted can approach:

```text
TTL + L_late + epsilon_issuer + epsilon_validator
```

For example, with a thirty-second TTL, two-second end-side tolerance, an issuer fast by one second, and a validator slow by one second: the entitlement can still be accepted near a true age of thirty-four seconds. This is derived from the model, not a guarantee about a specific infrastructure's skew.

The two cases have different origins, so components must not be summed mechanically. Before computing a security budget, you must know whether the deadline is a fixed instant, generated by a specific clock, or derived from an event.

The start side requires similar analysis: a fast validator clock and `L_early` together increase the chance of accepting before the origin point. If the business forbids early execution, start-side tolerance must be evaluated separately.

## 5. Choosing tolerance scope and budget

No single tolerance value fits every module, every endpoint, and every kind of entitlement. The decision must consider both the controllable skew range and the impact of the widened window.

A design process may include:

1. Identify the machines and time sources involved in creating, checking, and enforcing the condition.
2. Determine the skew bound to satisfy, how it is measured, measurement freshness, and behavior when that bound can no longer be trusted.
3. Determine the maximum early or late acceptance the business permits.
4. Check the effective expansion under the origin model and across service handoffs.
5. Configure separately per condition type, with bounds, versions, and audit trails for changes.

If infrastructure skew exceeds what the business accepts, increasing tolerance does not resolve the conflict. You may need better clock synchronization, centralized decision points, changed ingestion flows, or temporary rejection of operations depending on that timestamp.

### Policy types that must be separated

| Condition type | How to reason about tolerance |
|---|---|
| Authentication token validity window | May have tolerance per authentication policy and token type semantics |
| Reservation confirmation deadline | Relies on business time source and decision point; does not inherit token config |
| Price quote deadline | If extensions are allowed, must specify both price and conditions held during that window |
| Promotion start time | Start-side relaxation may open benefits before the announced time |
| Approval validity window | Must not let tolerance bypass version, object, or revocation conditions |
| Message anti-replay window | Must combine with single-use identifiers or replay protection; timestamps alone are insufficient |
| Internal timeout | Based on processing budget and an appropriate elapsed-time source |

Policy invariants should include:

- Tolerances are non-negative and do not exceed approved configuration caps.
- Clients must not pass a tolerance value for the server to apply directly.
- If per-tenant configuration exists, modification authority and maximum caps remain system-controlled.
- Do not automatically increase tolerance with retry count or current request latency.
- Do not mutate the original deadline on every check.
- A valid time window does not replace object authorization, state, or approval checks.

### Business grace periods must have an explicit name and conditions

If customers are given thirty extra seconds to complete payment after a cutoff, model this as a grace period with specific eligibility conditions. You can store `original_deadline`, `grace_until`, `grace_policy_version`, and the applied decision.

Do not hide that extension privilege inside a generic setting named `clock_skew_seconds`. Operators might raise that setting to fix a sync issue and inadvertently alter financial entitlements or resource holds.

## 6. Time sources, authentication, and trust boundaries

The server must define the time source used for decisions. That source may be a monitored service clock, a database clock, or a dedicated time component. No source becomes infallible merely because it is called server-side.

A client may send `clientTime`, timezone, or displayed timestamps to support UX and investigation. Those fields must not decide whether a reservation is still valid, an approval is still active, or a transaction was accepted before the deadline.

Similarly, signed data only proves that a key holder produced the content under the corresponding verification mechanism. It does not by itself prove the source clock was accurate, the deadline matches policy, or the caller still holds permissions on the object.

### Example with JWT

RFC 7519 specifies checking `exp` by requiring current time to be before the expiration time; `nbf` permits starting at or after the not-before time. The RFC also allows a small leeway for clock skew. This is not a requirement that every application use a fixed number of seconds. [RFC 7519, sections 4.1.4–4.1.5](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4).

In an application, token verification and business decisions are two steps with separate policies. A token passing its time check does not allow bypassing a quote deadline, a cancelled state, or reservation ownership checks.

If `iat` is used to bound the maximum age of a token or message, you must additionally define acceptance conditions for future-dated issuance times and maximum age. Checking `exp` alone may not enforce the maximum-age policy the application intends. Never trust `iat` or `exp` from a payload that has not passed mandatory token verification steps.

### Avoiding compounding across layers

Suppose a gateway accepts `E + 2 seconds`. If it creates a new internal credential by taking the relaxed deadline and adding another two seconds, a downstream service may add more again. Access gets stretched at every hop even though nobody intended such a long extension.

Preserve the original deadline and each condition's own policy. If a new credential must be issued for an internal task, it must be an explicit authorization decision with its own expiration, scoped purpose, scoped object, and traceability—not an automatic consequence of an old token having just been accepted via tolerance.

Independent services checking the same original deadline with the same tolerance do not create arithmetic compounding. Compounding risk arises when a layer alters the deadline, re-issues credentials, or treats an upstream check result as permission to skip downstream conditions.

## 7. Placing time checks at the business decision point

A condition that was true when a request entered the API may no longer hold when the resource is modified. The request may wait for locks, wait in queues, or run other checks.

Error-prone flow:

```text
10:04:59.800  API reads time and concludes the reservation is still valid.
10:04:59.900  API starts waiting for the allocation lock.
10:05:00.000  Reservation expires per policy.
10:05:01.000  API acquires lock and confirms using the stale check result.
```

If the contract requires the reservation to be valid at decision time on the locked state, the final outcome must be rejection. Clock tolerance is no reason to reuse an earlier check result indefinitely.

### Define which instant is the meaningful instant

The development team must choose and publish the semantics, for example:

- Requests **durably accepted before the deadline** are admitted for processing, even if completed afterward.
- Confirmation decisions on **protected current state** must occur before the deadline.
- The external resource or action must **actually complete before the deadline**.

These three contracts differ. A controller timestamp does not prove durable admission; an in-transaction check does not by itself prove commit or external completion before an absolute instant.

In the reservation example, choose the second contract: decision time is fetched after acquiring exclusive control over the required state, and the reservation must still be in a confirmable state.

### Transaction example with PostgreSQL

PostgreSQL distinguishes transaction start time, statement start time, and time at function invocation. `CURRENT_TIMESTAMP` and `now()` are tied to transaction start; `statement_timestamp()` is tied to statement start; `clock_timestamp()` reads time when called. A transaction that waited a long time must choose the right semantics instead of assuming every function returns post-lock time. [PostgreSQL, Current Date/Time](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

The outline below applies no business grace period:

```sql
BEGIN;

SELECT id, tenant_id, owner_id, state, expires_at, version
FROM reservation
WHERE tenant_id = :verified_tenant_id
  AND id = :reservation_id
FOR UPDATE;

-- Application checks object authorization and guards on the locked row.
-- After acquiring required business locks, fetch a fresh decision time:
SELECT clock_timestamp() AS decision_at;

-- :decision_at is bound from the server result just fetched,
-- never taken from client-supplied body or headers.
UPDATE reservation
SET state = 'CONFIRMED',
    confirmed_at = :decision_at,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :reservation_id
  AND state = 'RESERVED'
  AND version = :locked_version
  AND expires_at > :decision_at;

-- Must check affected_rows = 1 before writing subsequent side effects.
-- Write idempotency, audit, and outbox results in the same transaction if present.
COMMIT;
```

This is a transaction skeleton with application control flow. Do not proceed as confirmed if no row exists or affected rows differs from one. Any error failing the mutation must roll back related writes per transaction configuration.

Fetching a fresh time after locking solves the stale-reading bug in the example, but cannot fix a database clock skewed outside trusted bounds. If the operation must acquire further locks after measuring time, re-measure or redesign to satisfy the chosen contract.

Limiting transaction duration and post-decision steps helps minimize the gap between decision and commit. If the requirement truly is committing or completing an external action before the deadline, design a mechanism meeting that requirement; do not rename `decision_at` to `completed_at` to simulate evidence.

## 8. Representing time windows in Java

Extracting window logic into a component with explicit inputs and boundaries avoids arithmetic scattered across services. Tolerance must come from server-side policy, never from the request.

The following example models the half-open interval described above. `record` types require a Java version supporting records:

```java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

record TimeWindow(Instant startsAt, Instant expiresAt) {
    TimeWindow {
        Objects.requireNonNull(startsAt);
        Objects.requireNonNull(expiresAt);
        if (!startsAt.isBefore(expiresAt)) {
            throw new IllegalArgumentException("Invalid time window");
        }
    }
}

record SkewPolicy(Duration early, Duration late) {
    SkewPolicy {
        Objects.requireNonNull(early);
        Objects.requireNonNull(late);
        if (early.isNegative() || late.isNegative()) {
            throw new IllegalArgumentException("Negative tolerance");
        }
    }

    static SkewPolicy bounded(
            Duration early, Duration late, Duration configuredMaximum) {
        Objects.requireNonNull(configuredMaximum);
        if (configuredMaximum.isNegative()) {
            throw new IllegalArgumentException("Invalid maximum");
        }
        SkewPolicy policy = new SkewPolicy(early, late);
        if (early.compareTo(configuredMaximum) > 0
                || late.compareTo(configuredMaximum) > 0) {
            throw new IllegalArgumentException("Tolerance exceeds maximum");
        }
        return policy;
    }
}

final class TimeWindows {
    private TimeWindows() {}

    static boolean contains(
            Instant now, TimeWindow window, SkewPolicy policy) {
        Objects.requireNonNull(now);
        Objects.requireNonNull(window);
        Objects.requireNonNull(policy);
        try {
            Instant lower = window.startsAt().minus(policy.early());
            Instant upper = window.expiresAt().plus(policy.late());
            return !now.isBefore(lower) && now.isBefore(upper);
        } catch (DateTimeException | ArithmeticException ex) {
            throw new IllegalArgumentException("Time range overflow", ex);
        }
    }
}
```

In a real implementation, configuration loading must use a bound check like `bounded`, and also bound timestamps and TTLs per data type. A constructor checking only non-negativity is insufficient to make every tolerance value valid. If separate limits are needed for early and late sides, express two maxima in the policy.

The `contains` method only answers a single question about a time window. It does not verify token signatures, check tenants, acquire locks, or determine whether an operation is still permitted by the state machine.

### Using a substitutable clock in tests

Inject `Clock` or an equivalent time interface instead of calling system time arbitrarily. At the decision point, capture one `Instant` and use it consistently for conditions requiring the same instant.

Illustrative service sketch choosing the application clock as the authoritative time source per contract:

```java
@Transactional
public Confirmation confirm(Actor actor, UUID reservationId) {
    Reservation reservation = reservations.lockInTenant(
        actor.tenantId(), reservationId
    ).orElseThrow(NotFoundException::new);

    policy.requireCanConfirm(actor, reservation);
    policy.requireCurrentApprovalIfNeeded(reservation);
    timeHealth.requireWithinAcceptedBounds();

    // Fetch after potentially blocking steps and after acquiring required locks.
    Instant decisionAt = clock.instant();

    if (reservation.state() != RESERVED) {
        throw new InvalidTransitionException();
    }
    if (!decisionAt.isBefore(reservation.expiresAt())) {
        throw new ReservationExpiredException();
    }

    reservations.confirmOrThrow(reservation, decisionAt);
    audit.recordConfirmation(actor, reservation, decisionAt);
    return Confirmation.of(reservation.id(), decisionAt);
}
```

The repositories and policy are illustrative interfaces. They must ensure version checks, rollback, and consistency of approvals and required guards. `Clock` is a software dependency; injecting it does not by itself prove the time source is synchronized. `timeHealth` represents a clock-health control mechanism that must genuinely be designed.

If the contract chooses the database clock, `decisionAt` must come from that source under the corresponding flow, rather than mixing an application-clock check with a database-clock update without analyzing skew between them.

The example does not add `L_late` to the reservation because the chosen policy has no grace extension. The authentication token's separate tolerance does not appear in this deadline check.

## 9. Elapsed-time clocks do not replace absolute deadlines

For internal timeouts within a single JVM, elapsed differences can be measured using `System.nanoTime()`. Per the Java API, this value measures elapsed time, has an arbitrary origin within the JVM, and is not a calendar timestamp. [Java SE 21, System.nanoTime()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()).

```java
long started = System.nanoTime();
long timeoutNanos = Duration.ofSeconds(2).toNanos();

// ... execute an internal step ...

if (System.nanoTime() - started >= timeoutNanos) {
    throw new ProcessingTimeoutException();
}
```

Do not store `nanoTime()` as `expires_at`, do not send it to another JVM for comparison, and do not treat it as UTC time. Durations must have sensible bounds and be checked before unit conversion.

The two types of measurement serve two different requirements:

| Question | Appropriate data source |
|---|---|
| Has a local processing step run longer than two seconds? | Elapsed difference from a local duration source |
| Is the reservation still valid at the decision point? | Absolute deadline and the business's authoritative time source |
| Was the request durably accepted before the deadline? | Reliable admission record and the policy for that instant |
| Has an external task stopped? | Runtime state evidence, not merely an elapsed timeout |

If converting an absolute deadline into a local wait duration to optimize scheduling, still retain the original deadline and check per contract when acting. The conversion must not turn an expired or revoked entitlement into one that can still be used.

Do not assume all environments handle machine or JVM pauses identically. Host suspend, VM restoration, and time-source loss scenarios must be included in operational assumptions and relevant real-system tests.

## 10. Retries, queues, and state machines near the deadline

### A valid timestamp does not prevent replay

A message with a timestamp inside the allowed window can be sent multiple times within that same window. You also need an operation identifier, single-use nonce, uniqueness constraint, or appropriate idempotency mechanism.

With idempotency, distinguish:

- If the intent has already committed successfully, a retry may retrieve the result per current access policy without performing new side effects.
- If the intent was not yet accepted or executed, processing after the deadline depends on the ingestion contract and is not automatically exempt from time checks.
- A new idempotency key does not make an expired reservation valid again.
- Same key with a different object or different contents must be handled as an intent conflict.

Do not extend `expires_at` every time a retry arrives. If a genuine extension is needed, it must be a separate action with authorization, conditions, count limits, and an audit trail.

### Queues have two common contracts

**Execution-time processing:** the worker fetches current state, required permissions, and the authoritative time source, then checks before deciding. Messages sitting in the queue for a long time may be rejected when processed.

**Admission-time processing:** the server durably records an admission decision before the deadline, bound to the right actor, contents, and operation ID. The worker is allowed to finish afterward within the accepted commitment scope.

The second contract must also define what happens if the user cancels, permissions are revoked, or the resource changes after admission. Not every guard can be “frozen” at admission time. Which entitlements are committed and which conditions must be re-checked need explicit specification.

Do not use client-sent `submittedAt` or a message broker timestamp by default to prove the application accepted the business operation before the deadline.

### Expiration jobs are only state-transition processors

A reservation may still carry the `RESERVED` state after `expires_at` because the cleanup job has not run yet. The confirmation endpoint must check the deadline itself; an uncleaned state does not prove the entitlement is still valid.

Conversely, once a reservation has transitioned to `EXPIRED`, a backward clock jump must not revive it automatically. Always check both state and deadline.

When an expiration job races against confirmation, they must use the same boundary definition and state-transition protection mechanism. Only one outcome commits per policy; never both confirm usage and return capacity to the pool.

### An expired lease does not prove the holder has stopped

With distributed resources, an old process may keep operating after the system considers its lease expired. Clock skew tolerance is even less proof that safe reassignment is possible.

If you must guard against stale holders, you need mechanisms such as effective access revocation or fencing/generation tokens checked by the component actually controlling the resource. Increasing or decreasing tolerance only alters time evaluation; it does not prevent an old process from continuing to write to the resource.

## 11. Clock anomalies, observability, and loss-of-trust policies

Time sources may step forward, step backward, or lose synchronization information. A good offset reading at startup does not guarantee the entire service lifecycle.

Signals to monitor include:

- Estimated offset, measurement error margin, and time of last synchronization.
- Reference-source status and significant clock-step events.
- Divergence between sources participating in the same decision.
- Count of decisions accepted only thanks to tolerance, split by start and end sides.
- Near-boundary rejection rates, queue latency, and retries to separate root causes.
- Policy versions, tolerance values, and configuration changes active on each instance group.

Do not infer a reliable offset by taking `serverTime - clientTime` from arbitrary requests. Clients can misreport and round-trip network times are not necessarily symmetric. Such data should only be a secondary signal within a defined scope.

### When a time uncertainty interval is known

If the system genuinely has a basis guaranteeing reference time lies within:

```text
[clock_reading - uncertainty, clock_reading + uncertainty]
```

and the safety requirement is never to act earlier than `S` or at/after `E`, the conservative conditions can be:

```text
clock_reading - uncertainty >= S
clock_reading + uncertainty < E
```

This narrows the acceptance region to avoid the uncertain zone. It serves the opposite goal of leeway, which widens the acceptance region to reduce false rejections. Both require an appropriate model and reliable data sources; assigning a small number to `uncertainty` does not create real guarantees.

If the business contract specifies using a specific source's reading rather than ideal reference time, state that explicitly. The system should not promise absolute precision that infrastructure has not proven.

### Behavior on loss of trust must be predefined

| Condition | Handling to consider per policy |
|---|---|
| Skew within accepted bounds, measurement fresh | Use configured time source and tolerance |
| Skew exceeds limit or error bound unknown | Block or reroute decisions depending on critical deadlines |
| One instance's time source is anomalous | Remove instance from relevant decision paths and investigate |
| Queue slow while time source remains healthy | Apply the admission/execution contract; do not increase clock tolerance to mask latency |
| Multiple tolerance versions active simultaneously | Control rollouts, identify decision policy, and prevent clients from picking wider-window nodes |

The degree of halting or continuing must fit the business impact. Read-only operations may behave differently from price-confirmation or resource-allocation operations. Never fall back to client time for deadlines when server time sources fail.

### Audit data for time-based decisions

Record operation ID, object and tenant, relevant state/version, time source, `decision_at`, original deadline, per-side tolerances, policy version, and decision code. If a business grace period applies, separately record the reason and grace expiration.

Retain enough data to explain near-boundary acceptances without logging tokens or secret credentials. Audit timestamps aid traceability; by themselves they do not prove the clock was accurate at that moment.

## 12. Testing boundaries and abuse scenarios

Test with controllable time rather than sleeping to try to land on a specific millisecond. Separate window-formula tests from transaction, authorization, state-machine, and recovery tests.

### Boundary table for the half-open window

Let `lower = S - L_early`, `upper = E + L_late`. Choose `tick` as a test resolution matching the stored data.

| Test timestamp | Result |
|---|---|
| `lower - tick` | Rejected |
| `lower` | Accepted |
| A point between the two bounds | Accepted |
| `upper - tick` | Accepted if that point still lies inside the window |
| `upper` | Rejected |
| `upper + tick` | Rejected |

Separately test zero tolerances on both sides, single-sided relaxation, and windows shorter than the uncertainty intervals under consideration. In Java you can use `Clock.fixed` per timestamp or a controllable test clock; changing a test clock must not alter the time configuration of a shared host.

### Logic-flaw and contention matrix

| Scenario | Outcome to prove |
|---|---|
| Client sends a slower time to keep the reservation valid | Does not affect server decision time source |
| Client sends large tolerance, negative numbers, or wrong units | Not used as policy; invalid input rejected per contract |
| Token still accepted due to tolerance while quote has expired | Transaction not executed at stale price outside policy |
| Changing tenant or allocation in a request with valid time | Still enforces object-level authorization |
| Missing approval or approval revoked inside the time window | Business guards must not be bypassed |
| Request checks before deadline then waits for lock until after | Decision uses contract-mandated timestamp, not stale result |
| Transaction starts before deadline but acquires lock after | Does not confuse transaction start time with fresh decision time |
| Expiration job has not run yet | Endpoint still blocks overdue confirmations |
| Expiration job and confirmation run concurrently | Only one valid transition commits; capacity is not double-spent |
| Clock jumps backward after state is already `EXPIRED` | Reservation does not revive |
| Clock desynchronizes beyond accepted bounds | Executes untrusted-clock policy properly, does not silently widen window |
| Retrying an already succeeded intent after deadline | Creates no new side effects; returns result only if current access allows |
| Previously unaccepted intent resent after deadline | Not exempted from time checks merely by reusing a key |
| Same valid message sent multiple times inside window | Anti-replay/idempotency controls prevent repeated side effects |
| Gateway then worker sequentially process the same deadline | Does not cumulatively add tolerance across layers |
| One instance has a larger tolerance config | Misconfiguration detected; routing cannot become a way to pick a weaker policy |
| Huge timestamp, wrong unit, or overflowing addition | Error does not turn into an allow decision |
| Two strings with different timezone offsets representing the same instant | Yield the same result after normalization |
| Worker processes slowly under pre-deadline admission contract | Executes only durably admitted entitlements while still respecting re-checked guards |
| Lease expired while old process remains active | Time check alone is not treated as proof to reassign resources safely |

### Testing the two-clock model

Create an issuer clock and a validator clock with independent offsets. Test at least the combinations: both accurate to reference, issuer fast / validator slow, issuer slow / validator fast, and both skewed in the same direction.

Measure results against the test's reference timeline, not solely one machine's reading. With the example of a thirty-second TTL, `L_late = 2 seconds`, issuer fast by one second, and validator slow by one second, you should observe the late-acceptance upper bound matching the model near thirty-four seconds, with an exclusive upper bound as defined.

This testing proves the formula and implementation under the constructed assumptions. It does not prove production clocks always stay within those same offset bounds; that also depends on monitoring and operational policy.

## 13. Design self-check questions

Before applying clock skew tolerance, the development team should be able to answer:

1. Where do start and end timestamps come from; which source is authoritative, and can clients influence deadlines?
2. Is the valid interval closed or open on each side; are rounding and units consistent?
3. Why is start-side, end-side, or two-sided tolerance needed, and which entitlements are relaxed?
4. How are skew bounds between sources known; when trust is lost, which operations are blocked?
5. Do token expiration, approval expiration, quote expiration, and reservation expiration have independent policies?
6. Does the decision rely on durable admission time, execution time on current state, or action completion time?
7. Does the check occur after significant blocking steps and bind to an atomic state transition?
8. Can retries, duplicate message delivery, lagging expiration jobs, and backward clock steps revive old entitlements?
9. Is tolerance compounded across gateways, services, workers, or credential re-issuance?
10. Are tests and audits sufficient to explain a near-boundary decision without relying on client-reported time?

Clock skew tolerance is under control when the acceptance interval is explicitly defined, time sources have concrete trust assumptions, entitlement expansion stays within the allowed budget, and every decision still obeys object authorization, the state machine, transactions, and duplicate-processing controls.

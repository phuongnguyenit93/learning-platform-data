# Effective date boundary — Effective Date Boundaries

## 1. One millisecond can alter business entitlements

A discount campaign ends at 00:00 on January 1. A user clicks pay before this instant, but the request waits for a data lock and is processed only afterward. Which price should the system apply? If the user resends the same request after the campaign expires, should another discounted order be created? If a new pricing policy starts at the exact instant the old policy ends, which version is selected?

These are questions about **effective date boundaries**: the start and end validity boundaries of a business rule. Such rules appear in pricing, promotions, contracts, temporary access rights, submission deadlines, approval validity periods, and launch schedules.

Flaws at effective boundaries can allow applying expired promotions, using rights not yet in effect, picking a favorable price version by switching time zones, or holding a stale check result to execute an action past the deadline. These are logic vulnerabilities even when inputs contain no malicious code and the caller is validly authenticated.

In this lesson, the primary example is a tenant promotional pricing program with explicit policy versions and effective periods. The goal is to bind time checks to object-level permissions, approval states, transactions, idempotency, and testing of adversarial event timelines.

## 2. Distinguishing business dates, instants, and durations

### 2.1. A date is not a single instant

`2026-12-01` is a calendar date. It does not specify a global instant without a time zone and conversion rules. Conversely, `2026-11-30T17:00:00Z` is a definite instant; it corresponds to 00:00 on 2026-12-01 in `Asia/Ho_Chi_Minh`.

| Concept | Example | Role |
| --- | --- | --- |
| Business calendar date | `2026-12-01` | Contract or UI configured by date |
| Business time zone | `Asia/Ho_Chi_Minh` | Interpreting local dates and times |
| Absolute instant | `2026-11-30T17:00:00Z` | Comparing and storing execution boundaries |
| Time window | Start of month to start of next month | Defining the set of eligible instants |
| Duration | 15 minutes from quote issuance | Limiting the length of a temporary entitlement |

Do not use the application host's default time zone to interpret policies. The same record must not take effect differently simply because requests land on instances in different regions.

### 2.2. Distinguishing two types of requirements

"Effective on December 31 in the store's time zone" is a calendar rule. "Quote valid for 15 minutes from issuance" is a duration rule. Both may share how `Instant` boundaries are compared, but how their end instants are constructed differs.

For calendar dates, build start-of-day instants in the business time zone. For durations, determine the issuance instant and add the duration per contract. Do not replace a calendar day with a fixed 24-hour addition across all time zones, because daylight saving transition days are not always 24 hours long.

## 3. Half-open interval convention: start inclusive, end exclusive

A convention that composes cleanly across versions is the **half-open** interval:

```text
[validFrom, validUntil)

Applies when:
    validFrom <= decisionAt
    and decisionAt < validUntil
```

`validFrom` is included in the interval; `validUntil` is the first instant that is no longer effective. This convention must be documented as a shared contract across backend, admin APIs, UI, and background jobs.

Example of a campaign effective throughout December 2026 in Vietnam time:

```text
Boundaries in business time zone:
    validFrom  = 2026-12-01T00:00:00+07:00
    validUntil = 2027-01-01T00:00:00+07:00

Corresponding absolute boundaries:
    validFrom  = 2026-11-30T17:00:00Z
    validUntil = 2026-12-31T17:00:00Z
```

| Decision Instant in Business Time | Outcome |
| --- | --- |
| Immediately before `2026-12-01T00:00:00+07:00` | Not yet effective |
| Exactly `2026-12-01T00:00:00+07:00` | Effective |
| Immediately before `2027-01-01T00:00:00+07:00` | Still effective |
| Exactly `2027-01-01T00:00:00+07:00` | Expired |

"Immediately before" must be interpreted at the precision supported by the system. Do not assume the database stores every nanosecond just because Java data types can represent nanoseconds.

### 3.1. Why not set the end to 23:59:59.999?

An "end of day" boundary like this depends on precision. With microsecond data, instants after `.999000` still belong to that day yet would be excluded. If a layer rounds instead of truncating fractional parts, the boundary could even shift into the next day.

If the UI says "applies through the end of December 31", convert it into an exclusive boundary at the start of January 1 in the business time zone. Do not construct boundaries by guessing the largest fractional second.

### 3.2. Adjacent versions

```text
V1: [t0, t1)
V2: [t1, t2)

At t1: only V2 is effective.
```

For two valid finite intervals A and B, they overlap when:

```text
A.from < B.until && B.from < A.until
```

Two intervals touching at one endpoint do not overlap. If open-ended future intervals without an end date are supported, model the open future bound explicitly and adjust comparisons; do not pick an arbitrary date like year 9999 and assume every component handles it identically.

## 4. Which instant should be used to decide?

An operation may involve multiple valid timestamps with different meanings.

| Milestone | Who creates or observes it? | What can it serve as evidence for? |
| --- | --- | --- |
| `clientSentAt` | User device | Diagnostics; does not prove promotional eligibility |
| `gatewayReceivedAt` | System-controlled ingress gateway | Intake basis if the contract and recording mechanism specify so |
| `decisionAt` | Authoritative component locking the decision | Selecting policy version and confirming business rules |
| `committedAt` | Storage system per specific recording mechanism | Investigation or contracts requiring persistence completion time |
| `providerEventAt` | External provider | Event basis once source, event type, and acceptance rules are defined |
| `processedAt` | Consumer or worker | Tracking processing time, which may lag event occurrence |

Do not name every column `createdAt` and use them interchangeably. Field names and contracts must state what each milestone measures.

### 4.1. Illustrative contract: lock in when processing authority is held

In the promotional pricing example, define:

> The system selects the policy at `decisionAt`, after acquiring the locks needed to finalize the order. Version and price are stored alongside the decision. Commit may happen afterward; committing does not retroactively alter the price-selection instant.

Event timeline:

```text
23:59:59.800  Request arrives at API.
23:59:59.850  Request begins waiting for lock.
00:00:00.020  Lock acquired.
00:00:00.021  Read decisionAt from authoritative time source.
00:00:00.025  Select policy using decisionAt.
```

The old promotion has expired under this contract. Using the timestamp from before the lock wait would base the promotional claim on a check no longer valid at the finalization milestone.

If `decisionAt` precedes the boundary and commit occurs after the boundary, the decision can still be valid under the stated contract. Do not silently turn the requirement into "must commit before the deadline" while still checking with a pre-commit timestamp.

### 4.2. Intake time can be chosen, but must be enforced properly

An intake gateway may specify that submissions are valid if received by the system before the deadline, even if processed later. In that case, a trusted component must record receipt time, bind it to the exact submission, and ensure durable acceptance per contract.

Do not accept a client-supplied timestamp as a certificate of timely submission. Do not permit creating a "placeholder shell" before the deadline and replacing all substantive contents after the deadline, unless policy allows and strictly controls amendments.

### 4.3. Quotes and payments are two separate windows

A quote may be issued while a campaign is active and held for its own duration. Decide whether the quote is held until `quoteExpiresAt` independently or capped by campaign end:

```text
If holding price past campaign end is disallowed:
    quoteExpiresAt = min(issuedAt + holdDuration, campaign.validUntil)

If holding price past campaign end is allowed:
    quoteExpiresAt is created under a dedicated price-hold policy,
    bound to policyVersionId and a validly issued quote snapshot.
```

At payment time, verify quote ownership, unused state, quote expiration, and remaining mandatory conditions. A quote token or URL must not turn into a right to alter amounts or reuse multiple times. Signatures only detect tampering; the server must still enforce state and single-use rules.

## 5. Write invariants before writing time conditions

Invariants for a pricing policy may include:

```text
validFrom < validUntil for finite windows.

A new decision only uses a version in an eligible publication state.
That version must belong to the exact tenant and business object.
validFrom <= decisionAt < validUntil.

For the same tenant and businessKey, no two versions are selected
for the same decisionAt, unless an explicit combination rule is defined.

Price, policyVersionId, decisionAt, and operation must be persisted consistently.
Retries of the same intent create no extra effects and do not re-select price.

Clients cannot set decisionAt, backdate effective dates, or pick expired versions.
```

If the business requires continuous coverage with no gaps, that is an additional invariant. Non-overlapping does not imply gap-free. When no matching version is found, a clear outcome is needed: reject, apply a defined base price, or follow an approved fallback rule.

Valid timing also does not replace permissions and state. A revoked campaign must not apply merely because `decisionAt` still falls between two boundaries. A user in tenant B must not use tenant A's policy just by knowing `policyVersionId`.

## 6. Time zones, daylight saving time, and precision

### 6.1. Separate calendar input data from comparison boundaries

For date-based configuration UIs, preserve the original configuration intent:

```text
startDate:        2026-12-01
endDateExclusive: 2027-01-01
businessZone:     Asia/Ho_Chi_Minh

validFrom:        2026-11-30T17:00:00Z
validUntil:       2026-12-31T17:00:00Z
```

Dates and time zones explain the rule; absolute instants ensure consistent enforcement. The time zone must come from authorized tenant or object configuration, independent of the calling browser's time zone.

An offset like `+07:00` describes the offset at a point in time. A zone name like `Asia/Ho_Chi_Minh` represents the time-zone rules used to interpret calendars. When policy is defined on a local calendar, do not arbitrarily replace the zone name with a fixed offset for all future instants.

### 6.2. DST creates non-existent or twice-occurring hours

In regions with daylight saving transitions, a day may last 23 or 25 hours. A local hour may not exist when clocks spring forward, or may have two valid offsets when clocks fall back.

For date-only inputs, the boundary can be defined as the first valid instant of that day in that zone. For full date-and-time inputs, define how missing and ambiguous hours are handled: reject so the configurator re-selects, or require specifying an explicit valid offset.

Do not let differing defaults between frontend and backend libraries silently decide effective dates. If a calendar date is skipped due to a time-zone change, verify the conversion output and invariants instead of assuming every input date yields a positive-length window.

### 6.3. Deliberately normalize precision

Java `Instant` has nanosecond resolution, while storage or protocols may keep only milliseconds or microseconds. Supported precision and input acceptance rules must be defined.

- Normalize or reject precision exceeding the contract when configuring policies.
- Read back stored timestamps and verify `validFrom < validUntil` still holds.
- Test exact boundaries at the precision that actually passes through API, driver, and database.
- If rounding alters boundary semantics, raise an error or require reconfiguration rather than silently loosening limits.

When using epochs, units must be unambiguous. Epoch seconds read as milliseconds or vice versa can skew effective bounds drastically. Validate data type, unit, value range, and overflow; do not merely check whether a field is numeric.

### 6.4. Time-zone rules can change

For future schedules, choose one of the following meanings: keep the approved `Instant` fixed, or preserve local-time intent and allow recalculation when time-zone rules change. The choice must be documented in governance policy.

If recalculation alters effective instants, create an adjustment version with audit logging rather than silently mutating published schedules. For past decisions, persist absolute instants and applied versions so history is never reinterpreted under new rules.

## 7. Representing effective windows in Java

### 7.1. A data type with explicit invariants

Example uses Java records and `java.time`; records require a Java version supporting this syntax. The type below models only a finite interval, excluding permissions, states, or transactions.

```java
import java.time.Instant;
import java.util.Objects;

public record EffectiveWindow(Instant from, Instant until) {
    public EffectiveWindow {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(until, "until");
        if (!from.isBefore(until)) {
            throw new IllegalArgumentException("from must be before until");
        }
    }

    public boolean contains(Instant decisionAt) {
        Objects.requireNonNull(decisionAt, "decisionAt");
        return !decisionAt.isBefore(from) && decisionAt.isBefore(until);
    }
}
```

Do not use `decisionAt <= until` in one branch and `< until` in another. Consolidating checks in one type reduces drift, but SQL queries, consumers, and admin tools must use the same convention.

### 7.2. Converting calendar dates to absolute boundaries

```java
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

public final class EffectiveWindows {
    private EffectiveWindows() {}

    public static EffectiveWindow forDates(
            LocalDate startDate,
            LocalDate endDateExclusive,
            ZoneId businessZone) {

        Objects.requireNonNull(startDate, "startDate");
        Objects.requireNonNull(endDateExclusive, "endDateExclusive");
        Objects.requireNonNull(businessZone, "businessZone");
        if (!startDate.isBefore(endDateExclusive)) {
            throw new IllegalArgumentException("invalid date range");
        }

        return new EffectiveWindow(
                startDate.atStartOfDay(businessZone).toInstant(),
                endDateExclusive.atStartOfDay(businessZone).toInstant());
    }
}
```

`atStartOfDay(zone)` picks the valid start instant of the date per zone rules; it is not a guarantee that 00:00 always exists on every date in every zone. `EffectiveWindow`'s constructor further blocks outputs that do not form a strictly increasing interval. If the contract mandates rejecting any date adjusted relative to entered clock time, add explicit checks rather than relying solely on this method.

If a user inputs an inclusive end date, convert it to `endDateExclusive = inclusiveEndDate.plusDays(1)` after validating supported date bounds. Do not add 24 hours to an `Instant` as a substitute for "next calendar day" across time zones.

### 7.3. Reading time once per decision

```java
import java.time.Clock;
import java.time.Instant;

public final class WindowDecision {
    private final Clock clock;

    public WindowDecision(Clock clock) {
        this.clock = clock;
    }

    public boolean isEffective(EffectiveWindow window) {
        Instant decisionAt = clock.instant();
        return window.contains(decisionAt);
    }
}
```

Injecting `Clock` enables testing exact instants without waiting in real time. In a full service, call it at the exact milestone selected by the contract. If the database is the authoritative time source for the transaction, use the timestamp returned by the database instead of independently sampling JVM time.

Do not write checks with two separate clock reads:

```java
// The two checks may observe two different instants.
boolean effective = !clock.instant().isBefore(window.from())
        && clock.instant().isBefore(window.until());
```

Even if the interval is only milliseconds apart, each decision needs a single `decisionAt` for comparisons, persistence, and later explanation.

## 8. Binding time checks to transactions and versions

### 8.1. Checking early and acting later creates a gap

```text
T1: Check promotion is still valid.
T2: Wait for lock, call external service, or sit in queue.
T3: Create order using promotional price checked at T1.
```

If the contract requires finalizing at T3, the T1 check is insufficient. Beyond crossing a time boundary, the policy could be revoked or version-switched during the wait.

Place the decision point inside the transaction that writes the outcome, coordinated with relevant policy mutations. One approach is locking a pre-existing policy-scope record for `(tenantId, businessKey)`. Publishing, revoking, and version-selection operations all follow the same coordination rule.

Locking only currently existing versions does not necessarily stop a new overlapping version from being inserted. Locking a zero-row query also does not automatically create a "lock on absence" in every database engine. Lock the parent scope, use exclusion constraints, or use isolation levels with proper retry rules.

### 8.2. Sketch of a transaction with an explicit decision point

The SQL below illustrates PostgreSQL syntax and operation order. Variables prefixed with `:` are backend-controlled parameters; this is not yet a complete implementation.

```sql
BEGIN;

-- All schedule-mutation paths for businessKey coordinate through this row.
SELECT business_key
FROM policy_scope
WHERE tenant_id = :trusted_tenant_id
  AND business_key = :business_key
FOR UPDATE;

-- Sample a single instant after acquiring necessary decision locks.
SELECT clock_timestamp() AS decision_at;

-- Backend binds the exact value received as :decision_at.
SELECT policy_version_id, price, currency
FROM price_policy_version
WHERE tenant_id = :trusted_tenant_id
  AND business_key = :business_key
  AND publication_state = 'PUBLISHED'
  AND valid_from <= :decision_at
  AND :decision_at < valid_until;

-- Verify exactly one version, or handle missing version per policy.
-- If unexpectedly multiple versions exist: do not pick arbitrarily.
-- Persist operation, decision_at, policy_version_id, price snapshot, and outbox
-- within the same transaction, after checking other business conditions.

COMMIT;
```

In PostgreSQL, `CURRENT_TIMESTAMP` and `now()` represent transaction start time; a transaction that waits a long time does not advance those values to when locks were acquired. `statement_timestamp()` binds to statement start time. `clock_timestamp()` reads wall-clock time when called. When post-lock-wait time is needed, pick the right function and placement, then retain a single result.

Do not call `clock_timestamp()` independently in different clauses or rows and then store a different timestamp as decision evidence. The sketch above reads the instant via a separate statement after locking. Any additional locks required for the decision point must also be acquired before that instant in a consistent order.

The transaction must still handle idempotency, object authorization, row-count verification, and rollback on failure. If the `policy_scope` row does not exist, handle it explicitly; do not proceed as if the scope were locked.

### 8.3. Do not call external services assuming the transaction covers everything

A database transaction cannot automatically roll back funds already captured at an external provider. You can persist the order, snapshot, and outbox event first, then execute payment under the quote's or order's conditional state machine.

If payment requires its own validity window, enforce that window at the corresponding state transition. Do not infer from a successful order-creation transaction that all future actions are exempt from deadline checks.

## 9. Calendar versions, overlaps, and backdating effective dates

### 9.1. An approved version should not be silently edited

Changing the price, effective dates, or scope of a published version can make history unexplainable. Create a replacement version capturing editor, reason, scope, recording instant, and corresponding approval workflow.

```text
DRAFT -> APPROVED -> PUBLISHED
                       |
                       +-> REVOKED

Time status at decisionAt is derived separately:
    SCHEDULED: decisionAt < validFrom
    EFFECTIVE: validFrom <= decisionAt < validUntil
    ENDED:     validUntil <= decisionAt
```

`PUBLISHED` indicates clearance to enter the schedule, not that it is currently effective at all times. Likewise, falling within the time range does not automatically turn a draft into an approved policy.

### 9.2. Overlap prevention must cover concurrent updates

Two administrators may simultaneously read "no overlapping windows", and each insert a new version. Pre-write query checks without concurrency control do not protect the invariant.

Publishing paths must coordinate on the exact `(tenantId, businessKey)` and inspect all relevant windows under the same protection mechanism. If the database supports exclusion constraints fitting the data model, add them as an extra layer of defense. If policy allows multiple promotional tiers concurrently, define explicit precedence or combination rules instead of taking "the first row read".

### 9.3. Backdating effective dates is a distinct business permission

Allowing `validFrom` to be set into the past can trigger refunds, fee recalculations, or changes to previously approved outcomes. Do not grant this permission simply because a user can edit a campaign name.

Separate **business effective time** from **system recording time**:

```text
validFrom / validUntil: period to which the change is specified to apply
recordedAt:             when the system learned of and recorded the change
decisionAt:             when a specific operation selected the policy
```

For example, an adjustment decision is recorded on the 10th but effective from the 1st. That does not mean the system knew about this policy on the 5th. When old transactions must be adjusted, execute a referenced adjustment workflow rather than overwriting snapshots as if the new price had always been applied.

Backdating permissions require proper scope, justification, approval, and audit. Do not accept an arbitrary `effectiveAt` field in standard purchase APIs and substitute it for the server's decision instant.

## 10. Retries, queues, and late-arriving events

### 10.1. Retries are not new decisions if the outcome is already locked

Suppose an order creation succeeds at 23:59:59, but the response is lost. The user retries with the same idempotency key at 00:00:01. If the system checks current promotion validity before looking up prior outcomes, it may return "expired" even though the discounted order was created, causing the user to submit a new request or get charged twice.

Processing flows must distinguish replaying an existing outcome from executing a new side effect:

```text
1. Authenticate caller and verify permissions on the relevant operation.
2. Look up idempotency by tenant, operation type, and key.
3. Verify hash of canonicalized business parameters.
4. If a final stored result exists: return it per API contract; create no new order.
5. If no final decision exists: coordinate processing and check validity
   at the decision point specified for this execution.
6. Persist outcome, policy snapshot, and business side effects atomically.
```

Same key with different parameters must be treated as a conflict, never reusing an old price snapshot to buy a different product or quantity. Replaying an outcome also does not grant data-read access to a principal who lost access rights; verify result-read permissions per current security contract.

Creating an `IN_PROGRESS` record before the deadline does not automatically reserve the promotion. If business rules require locking in the benefit at intake, create a validly issued reservation or quote with its own snapshot, expiration, and usage limits.

Deduplication retention must cover relevant retry and delivery windows. If idempotency records are purged while an old event can still be replayed, business constraints or operation trails must suffice to avoid duplicating side effects. "Key expired" does not mean an already completed purchase may execute again unintentionally.

### 10.2. Entering a queue before the deadline does not guarantee post-deadline execution

If the contract uses `decisionAt` at the consumer, enqueue time does not decide entitlement. The consumer must evaluate at the finalization point rather than trusting an `eligible=true` flag from an earlier API step.

If the contract uses durable intake time, the consumer may process after the deadline based on a trusted receipt. The receipt must bind to the locked content and prevent clients from altering timestamps or payloads afterward.

Both models can be valid. Bugs arise when the API assumes one model and the consumer assumes the other, or when retries inadvertently shift the reference milestone.

### 10.3. Event time vs. processing time

A payment webhook may arrive after the boundary while the provider recorded an event before the boundary. Define precisely which event is meaningful: payment initiation, authorization, successful capture, or another status. They are not interchangeable merely because all carry timestamps.

If using provider timestamps is permitted, you must:

- Verify message origin and integrity per the provider's protocol.
- Reconcile tenant, order, amount, currency, and event ID.
- Record `providerEventAt`, `receivedAt`, and `processedAt` separately.
- Define late-event acceptance windows and handling for invalid events.
- Deduplicate and prevent backward state transitions when events arrive out of order.

A validly signed notification does not automatically prove every timestamp inside it is suitable as a business milestone. You must understand the semantics of the chosen field. A user-injected metadata timestamp does not become authoritative time merely by being echoed in a webhook.

If a grace period is added, model it as an approved business window. For example, the deadline to receive notifications may differ from the deadline for events to occur. Do not scatter "add 30 seconds just in case" throughout code, as that silently alters effective boundaries.

## 11. Common abuse vectors

| Behavior | Exploited Flaw | Defense |
| --- | --- | --- |
| Changing phone clock | Backend trusts `clientSentAt` | Read time from authoritative source; client timestamps are diagnostic only |
| Changing request offset or time zone | Same date interpreted differently | Server-controlled business time zone, explicit API format |
| Submitting before deadline and delaying processing | Checked at request entry, used after wait | Pin decision point clearly or create time-limited reservation |
| Calling API directly after UI button disables | Only frontend checks countdown | Backend enforces conditions at side-effecting operation |
| Manually selecting an old price version | Server trusts client `policyVersionId` | Server selects version; checks tenant, state, and effective window |
| Retrying across boundary to create multiple outcomes | Deduplication unbound from business effects | Idempotency, operation ID, and unique constraints |
| Publishing two overlapping windows concurrently | Intersection check lacks synchronization | Scope-level coordination, transactions, and appropriate constraints |
| Backdating campaign start | Overly broad config edit permissions | Separate backdating permission, approval, and audit |
| Using cached revoked promotion | Decisions rely on stale cache | Verify state or version at authoritative source |
| Reusing an already paid quote | Validly signed token lacks usage state | Verify ownership, expiration, and atomic state transition |

These actions typically hit legitimate endpoints with valid data types. Testing only for SQL injection strings or route access will miss temporal and business-ordering vulnerabilities.

## 12. Testing boundaries with controllable clocks

### 12.1. Minimum matrix for a finite interval

With `from < until`, pick `epsilon` matching supported precision and smaller than the interval length:

| Test Milestone | Expected Outcome |
| --- | --- |
| `from - epsilon` | Not yet effective |
| `from` | Effective |
| `from + epsilon` | Effective, if still less than `until` |
| `until - epsilon` | Effective |
| `until` | Expired |
| `until + epsilon` | Expired |
| `from == until` | Invalid configuration |
| `from > until` | Invalid configuration |

If pure Java checks use nanoseconds while the database stores microseconds, include storage round-trip tests with corresponding `epsilon`. An in-memory unit test passing does not prove database round-trips preserve boundaries.

Example creating a fixed clock at the exact end milestone:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Instant from = Instant.parse("2026-11-30T17:00:00Z");
Instant until = Instant.parse("2026-12-31T17:00:00Z");
EffectiveWindow window = new EffectiveWindow(from, until);

Clock atEnd = Clock.fixed(until, ZoneOffset.UTC);
WindowDecision decision = new WindowDecision(atEnd);

// Must be asserted as false in the test suite.
boolean effectiveAtEnd = decision.isEffective(window);
```

Do not use `sleep` hoping tests hit midnight cleanly. Controllable clocks reproduce exact milestones; transaction tests additionally require controlling lock and event ordering.

### 12.2. Testing calendars, parsers, and time zones

- Convert dates using the configured business time zone; changing JVM default time zone must not alter results.
- A `Z` string and an offset string representing the same `Instant` must yield the same outcome.
- Month-end, year-end, and leap days transition via calendar rules, not fixed second counts.
- DST transition dates are tested at both start and end boundaries; do not assume 24-hour length.
- Non-existent or dual-offset local times follow the published input policy.
- Inputs missing offsets when the API expects absolute timestamps, wrong epoch units, or out-of-range values must be clearly rejected.
- Boundaries after save and readback retain precision, ordering, and inclusive/exclusive endpoint results.

### 12.3. Concurrency and boundary-crossing tests

| Event Schedule | What Must Be Proven |
| --- | --- |
| Request arrives before deadline, acquires lock after deadline | Picks milestone per contract; does not misuse pre-wait time |
| Decided before deadline, committed after deadline | Outcome adheres to the defined decision-time policy |
| Two admins publish overlapping intervals | Cannot both commit into an invariant-violating schedule |
| Policy revocation races with order creation | Operations have consistent ordering; outcome binds to locked version |
| Post-deadline retry of an operation succeeded before deadline | Creates no new order or charge; returns old outcome if still authorized to view |
| Pre-deadline request only reached `IN_PROGRESS` | Not automatically treated as having locked in the offer |
| Webhook arrives after deadline while event qualified before deadline | Applies event-time and late-acceptance rules properly |
| Webhook redelivered or reordered | No double writes or unauthorized resurrection of terminal states |
| Cache still shows old policy | Side-effecting path still uses authoritative checks |
| Client sends past timestamp and old policy ID | Cannot backdate decision point or bypass object authorization |

A useful adversarial scenario:

```text
Given:
    V1 effective [t0, t1)
    V2 effective [t1, t2)
    contract selects decisionAt after acquiring locks

When:
    request X enters system before t1
    X blocks on lock until after t1
    X commits, but response is lost
    client retries same key and same payload

Then:
    X creates only one operation
    X's snapshot uses V2
    retry does not revert X to V1 and creates no additional order
    audit explains decisionAt and chosen version
```

Also test cases where object permissions are revoked during the wait. A correct time check must not mask changed authorization conditions.

## 13. Operations: clocks, caches, and background jobs

### 13.1. Time sources must have consistent semantics

Storing in UTC standardizes representation; it does not synchronize clocks across hosts. If instances drift, the same end `Instant` can still produce different decisions when each instance samples its own "now".

Select an authoritative time source aligned with transaction boundaries, monitor skew, and define behavior when clock reliability no longer meets requirements. Boundary-sensitive operations may be paused or routed to a designated source rather than blindly adding leeway to let every request pass.

Wall clocks can be stepped forward or backward. Completed terminal state transitions must not reopen merely because a subsequent time check evaluates differently. For local duration measurements like a wait timeout, an appropriate monotonic clock can be used; those values do not replace absolute timestamps for business schedules and must not be persisted and compared across processes.

### 13.2. Cron is not a validity enforcement mechanism

A midnight job may be delayed, rerun, or halted. Never rely solely on an `active=true` flag that cron has not flipped yet. At the time of side-effecting execution, always verify the effective window and eligible states.

Cron can handle notifications, cache refreshes, or cleanup. If proactively materializing effective status for optimization, enforce boundary guards equivalent to the invariants; never assume cron "usually runs on time" as security proof.

Caches with TTL set to `validUntil` also do not handle early revocations or policy edits. Invalidation rules, versioning, and final checks matching consistency requirements are needed. Display caching and pricing decisions may have different acceptable staleness tolerances.

### 13.3. Audits must reconstruct decisions

A critical decision should persist enough data:

```text
operationId, tenantId, businessObjectId
policyVersionId, policyRevision
validFrom, validUntil, businessZone
decisionAt, timeSource
applied price or condition snapshot
receiptAt / providerEventAt if actually a relevant basis
outcome and reason code
```

Do not overwrite `decisionAt` with retry time. Do not reconstruct historical prices simply by querying whichever version is active today. Snapshots and version references must be stored with the business result under an appropriate retention policy.

Useful metrics include rejection counts for not-yet-effective or expired policies, intake-to-decision lag, lock wait times near boundaries, blocked overlapping intervals, and webhook latency. When investigating, logs must identify which rule was used; avoid placing sensitive data or payment tokens in logs.

## 14. Design exercise

Design a pricing API for a campaign with start and end dates in the tenant's time zone. Users can create quotes, pay later, and retry on lost responses. Admins can revoke the campaign before the deadline.

Make the following design decisions:

1. How is the end date on the UI converted into an exclusive boundary?
2. At quote creation and at payment, which milestones decide entitlement?
3. Can a quote be held past campaign end, and up to what maximum?
4. Does revoking the campaign invalidate already issued quotes? If so, how is state coordinated?
5. What does a post-deadline retry with the same key return when the first attempt succeeded, is in progress, or was never finalized?
6. Do permissions for editing future schedules differ from backdating permissions?
7. Which transactions, data constraints, and audits protect the invariants?

A satisfactory design must answer these questions with testable rules. Simply saying "store UTC" or "compare with current date" does not specify behavior under lock waits, revocations, retries, or late-arriving events.

## 15. Takeaways

Effective date boundaries are part of business execution entitlement. Protecting them requires defining the time zone and date semantics, standardizing on `[from, until)`, and identifying the authoritative time source and decision point.

Time checks must accompany policy versions, approval states, object-level permissions, and side-effecting transactions. Idempotency preserves locked outcomes; reservations and quotes create bounded entitlements; audits record actual evidence. When these pieces connect properly, crossing midnight, lock contention, or retrying requests can no longer shift entitlements outside policy.

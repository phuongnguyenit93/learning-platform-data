# Business day calculation — Safe Business Day Calculation in Business Rules

## 1. Why is business day calculation a business logic security issue?

In the **Time Based Rules** chapter, business day calculation is not just a date-display utility. Its output can decide whether a request can still be approved, an order can still be edited, a hold limit must be released, or a user can still perform a conditional operation.

If the backend trusts a client-submitted due date, ignores the business time zone, or recalculates the deadline from the time of each retry, users can extend operation rights beyond limits. Even a calculation that works in isolation cannot protect the system if an expiration job and an execution request modify the same object without conflict control.

This lesson focuses on invariants, object-level authorization, state lifecycles, transactions, idempotency, and abuse-case testing related to business days. The calendar policies in the examples are hypothetical conventions to illustrate software design, not official holiday calendars or legal regulations.

After this lesson, learners will be able to:

- Precisely specify the start date, counted days, cutoff time, and expiration instant.
- Separate business calendars from client-supplied time data.
- Build reproducible calculations keyed to calendar and policy versions.
- Bind deadlines to business objects so retries do not create extra time.
- Control contention between execution, expiration, and deadline changes.
- Design tests at time boundaries, holidays, permissions, and states.

## 2. Business days are not fixed durations

### 2.1. Three problems to separate

| Rule | Interpretation |
| --- | --- |
| After 48 hours | Add an actual 48-hour duration to the start instant |
| After 2 calendar days | Shift dates according to the specified time zone and time-of-day rule |
| After 2 business days | Skip non-business days according to a specific business calendar |

"2 business days" cannot be replaced with `2 * 24 * 60 * 60` seconds. The waiting period may cross weekends, holidays, or local clock transitions. Even "business day" does not have a single universal calendar for every tenant, market, service type, or department.

A Saturday may be declared a makeup working day. A Monday may be a service-specific closure day. Checking solely `dayOfWeek != SATURDAY && dayOfWeek != SUNDAY` cannot represent those cases accurately.

### 2.2. Business days and business hours are two different quantities

Suppose a day only operates in the morning. Under a day-counting policy, that day may still count as one business day, while its intake cutoff and closing time may be earlier.

If a contract specifies "16 business hours", you must sum durations inside valid opening intervals, subtract closed intervals, and avoid double-counting overlapping spans. The business-day addition algorithm in this article does not solve the business-hours problem and should not be used in its place.

### 2.3. Minimum input data

A calculation needs to identify:

```text
acceptedAt          Business start instant, recorded by the server
businessZone        Authoritative time zone of the business
calendarId          Calendar applicable to the exact scope
calendarVersion     Immutable calendar version used for calculation
calculationPolicy   Rules for choosing anchor date, counting days, and expiry time
policyVersion       Calculation rule version
businessDays        Number of days permitted by policy
```

`acceptedAt` is not `clientCreatedAt`. A signed timestamp from another system is only usable if policy recognizes that system as an authoritative source for this start event.

## 3. Specifying the policy before writing the algorithm

### 3.1. Mandatory questions to settle

| Component | Question to Lock Down |
| --- | --- |
| Start event | Count from draft creation, valid submission, full approval, or complete dossier? |
| Time zone | Use the object's, service's, market's, or tenant's time zone? |
| Anchor date | Does the intake day count as day one? |
| Cutoff time | Is an intake at the exact cutoff part of today's batch? |
| Closed day | Shift anchor date to next business day or handle by another rule? |
| Expiration time | Expire at closing time, cutoff time, or a separate time? |
| Expiration boundary | Are operations still allowed at the exact deadline instant? |
| Calendar change | Do open items keep the old calendar or recalculate under control? |
| Missing data | Pause pending processing or apply an approved fallback? |

A requirement stating only "2 business days deadline" is insufficient for implementation. Different interpretations of anchor date and cutoff can shift results by one day or several days across a long holiday.

### 3.2. Illustrative policy for this article

To keep examples consistent, this article uses the following policy:

1. The server records one `acceptedAt` when the submission is first validly accepted.
2. Convert `acceptedAt` to a local date in `businessZone`.
3. If that day is a business day and intake is **before** cutoff, that date is `anchorDate`.
4. If that day is closed or intake is at or after cutoff, take the next business day as `anchorDate`.
5. Add `N` business days **after** `anchorDate`, excluding `anchorDate` itself from `N`.
6. The deadline sits at the configured expiration time of the resulting date.
7. Time-based operation entitlement uses a half-open interval: `decisionAt < dueAt`. At exact `dueAt`, it is expired.

For `N = 0`, the resulting date is `anchorDate`. This is an explicitly stated choice, not a universal default. If business rules count the intake day as day one, a different policy and distinct version identifier must be used.

In the Java example later, each business day has one cutoff time and one deadline time on the same date, with cutoff no later than deadline. Shifts spanning midnight require a separate operating-interval model.

### 3.3. Example with hypothetical holidays

Suppose the service calendar uses `Asia/Ho_Chi_Minh`, both cutoff and expiration are 17:00. Saturdays and Sundays are closed; Monday **2026-03-09** is also closed per the example's hypothetical data. The number of days to add is `N = 2`.

| Intake Instant in Business Time | Anchor Date | Counted Days | Deadline |
| --- | --- | --- | --- |
| Friday 2026-03-06, 16:59:59 | 03/06 | 03/10 is day 1, 03/11 is day 2 | 2026-03-11, 17:00 |
| Friday 2026-03-06, 17:00:00 | 03/10 | 03/11 is day 1, 03/12 is day 2 | 2026-03-12, 17:00 |
| Saturday 2026-03-07, 10:00:00 | 03/10 | 03/11 is day 1, 03/12 is day 2 | 2026-03-12, 17:00 |

The difference between 16:59:59 and 17:00:00 is a direct consequence of the "before cutoff" rule, not an error to round away. If the product has a grace period, specify the grace period and its applicability conditions separately.

## 4. Authoritative sources and security invariants

### 4.1. Do not let clients choose rules favorable to themselves

Clients can send an intent such as "submit processing request for case X". The backend must derive tenant, service type, calendar, and policy from the case and authenticated context.

The fields below must not be accepted as authoritative decision inputs from a request:

```json
{
  "acceptedAt": "2026-03-06T09:59:59Z",
  "businessDays": 30,
  "calendarId": "calendar-with-long-holidays",
  "calendarVersion": "old-version",
  "timeZone": "Pacific/Honolulu",
  "dueAt": "2026-12-31T23:59:59Z",
  "approved": true
}
```

If an administrative API permits modifying these values, that is a separate workflow requiring object authorization, reason checks, bounds, audit trail, and appropriate approval. A field having valid ISO syntax does not prove the caller is allowed to set it.

### 4.2. Invariants to preserve

- **Reproducibility:** the same start event, policy, and calendar snapshot must yield the same result.
- **No auto-extension on retry:** resending the same operation does not change the locked `acceptedAt`, calendar, or deadline.
- **Proper scope:** the applied calendar belongs to the exact tenant, service type, and market selected by policy.
- **Do not skip state:** still having time is one condition; object permissions and allowed state must simultaneously hold.
- **Do not trust client clocks:** expiration decisions use server time or a system-recognized time source.
- **Do not grant rights from missing data:** missing calendar data or unsupported local times must never default to "not yet expired".
- **Traceability:** stored deadlines are linked to the inputs and versions that generated them.

Under the counting policy in Section 3 and the same calendar snapshot, increasing `N` must never make the deadline earlier. However, one should not compare monotonicity across two calendars with different cutoffs or opening patterns and generalize.

### 4.3. Calendar administration is also an attack surface

If a user can edit the calendar applied to their own case, they can add holidays to extend deadlines or mark business days to expire someone else's case early. Edit and publish permissions, scope limits, and review of high-impact changes must be enforced.

Do not silently edit a calendar version already used to lock deadlines. Publish a new version and record the change source. If updates must apply to open objects, execute a controlled recalculation flow, as analyzed in Section 8.

## 5. Time model and calendar snapshots

### 5.1. Role of each data type

In Java, quantities can be separated as follows:

| Type | Role in This Article |
| --- | --- |
| `Instant` | Intake instant, decision instant, and deadline compared on a shared timeline |
| `ZoneId` | Named business time zone, such as `Asia/Ho_Chi_Minh` |
| `LocalDate` | Date used to look up the working calendar |
| `LocalTime` | Cutoff time or closing deadline time of a day in the calendar |
| `LocalDateTime` | Combining local date and time before applying time-zone rules |

`LocalDate` carries no time zone. A `LocalDateTime` also does not uniquely identify an actual instant. Do not use the default time zone of the application host or browser as a business rule; two differently configured instances can produce different deadlines.

Converting a known `Instant` to a time zone to get the intake date is deterministic. In the reverse direction, from local date and time to `Instant`, watch out for time zones with clock transitions: some local times do not exist or occur twice.

In the example, the policy is to **reject automatic calculation if cutoff or expiration time falls on a non-existent or ambiguous local time**. The system transitions to controlled calendar error handling instead of guessing an offset that could extend the deadline. Another policy might pick the earlier or later offset, but that must be separately specified and tested.

### 5.2. Distinguishing closed days from unknown data

A calendar snapshot should return one of clear outcomes:

- A business day, with valid cutoff and deadline times.
- A closed day per the published calendar.
- No data available for that date, or snapshot unusable.

The last case is neither a closed day nor a business day. Treating every missing day as a holiday can push an addition far out or loop indefinitely. Treating missing days as business days can set deadlines earlier than promised.

Snapshots can be built from weekly schedules, holidays, makeup working days, and operating-hour exceptions. Precedence rules must be specified, e.g., published exceptions for a date override that date's weekly schedule. Whether stored as rules or precomputed date maps, the snapshot used within a calculation must be consistent and immutable.

If caching calendars, keys must fully distinguish scope, identifier, and required version. Do not use a shared key like `holidays` across tenants. Use an old snapshot as fallback only when policy permits, the snapshot matches the version, and it covers sufficient dates for the calculation.

### 5.3. Reconstructing across time-zone data updates

The rules mapping local times to real instants are also part of the calculation. When the environment's time-zone data is updated, recalculating a future date may differ from earlier results.

Therefore, store the locked `dueAt` as the authoritative outcome, alongside local date, time zone, calendar version, and policy version. If exact reproduction across time-zone data updates is needed, also store or manage the time-zone rule version used. Reproducibility here assumes the same time-mapping rules, not just the same time-zone name string.

## 6. Java algorithm example

The example below uses Java 17 syntax with no framework dependencies. This is a pure calculator: it receives an already determined start instant, does not call the current clock, and does not read HTTP requests.

`CalendarSnapshot` has a contract to return data for an immutable version. `ruleFor` returns `null` when a date is outside available data; the calculator treats that as an error. The limits of 365 business days and 3,660 search days are server-side illustrative bounds, not universal product limits.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Objects;

public final class BusinessDayCalculator {
    private static final int MAX_BUSINESS_DAYS = 365;
    private static final int MAX_SEARCH_DAYS = 3_660;
    private static final String POLICY_VERSION = "EXCLUDE_ANCHOR_STRICT_TIME_V1";

    public interface CalendarSnapshot {
        String id();
        String version();
        ZoneId zone();
        DayRule ruleFor(LocalDate date);
    }

    public record DayRule(
        boolean businessDay, LocalTime cutoff, LocalTime deadline
    ) {
        public DayRule {
            if (businessDay) {
                Objects.requireNonNull(cutoff, "cutoff");
                Objects.requireNonNull(deadline, "deadline");
                if (cutoff.isAfter(deadline)) {
                    throw new IllegalArgumentException("Cutoff after deadline");
                }
            }
        }
    }

    public record Result(
        String calendarId,
        String calendarVersion,
        String policyVersion,
        ZoneId zone,
        Instant acceptedAt,
        int businessDays,
        LocalDate anchorDate,
        LocalDate dueDate,
        Instant dueAt
    ) {}

    public static Result calculate(
        Instant acceptedAt, int businessDays, CalendarSnapshot calendar
    ) {
        Objects.requireNonNull(acceptedAt, "acceptedAt");
        Objects.requireNonNull(calendar, "calendar");
        if (businessDays < 0 || businessDays > MAX_BUSINESS_DAYS) {
            throw new IllegalArgumentException("Unsupported business day count");
        }

        String calendarId = Objects.requireNonNull(calendar.id(), "calendarId");
        String version = Objects.requireNonNull(calendar.version(), "version");
        ZoneId zone = Objects.requireNonNull(calendar.zone(), "zone");
        LocalDate receivedDate = acceptedAt.atZone(zone).toLocalDate();
        LocalDate limitExclusive = receivedDate.plusDays(MAX_SEARCH_DAYS);

        DayRule receivedRule = requireRule(calendar, receivedDate, limitExclusive);
        LocalDate anchorDate;
        if (receivedRule.businessDay()) {
            Instant cutoffAt = strictInstant(
                receivedDate, receivedRule.cutoff(), zone
            );
            anchorDate = acceptedAt.isBefore(cutoffAt)
                ? receivedDate
                : nextBusinessDay(calendar, receivedDate, limitExclusive);
        } else {
            anchorDate = nextBusinessDay(calendar, receivedDate, limitExclusive);
        }

        LocalDate dueDate = anchorDate;
        for (int count = 0; count < businessDays; count++) {
            dueDate = nextBusinessDay(calendar, dueDate, limitExclusive);
        }
        DayRule dueRule = requireRule(calendar, dueDate, limitExclusive);
        Instant dueAt = strictInstant(dueDate, dueRule.deadline(), zone);

        return new Result(
            calendarId, version, POLICY_VERSION, zone, acceptedAt,
            businessDays, anchorDate, dueDate, dueAt
        );
    }

    private static LocalDate nextBusinessDay(
        CalendarSnapshot calendar, LocalDate current, LocalDate limitExclusive
    ) {
        LocalDate candidate = current;
        while (true) {
            candidate = candidate.plusDays(1);
            DayRule rule = requireRule(calendar, candidate, limitExclusive);
            if (rule.businessDay()) {
                return candidate;
            }
        }
    }

    private static DayRule requireRule(
        CalendarSnapshot calendar, LocalDate date, LocalDate limitExclusive
    ) {
        if (!date.isBefore(limitExclusive)) {
            throw new IllegalStateException("Calendar search limit exceeded");
        }
        DayRule rule = calendar.ruleFor(date);
        if (rule == null) {
            throw new IllegalStateException("Calendar data unavailable");
        }
        return rule;
    }

    private static Instant strictInstant(
        LocalDate date, LocalTime time, ZoneId zone
    ) {
        LocalDateTime local = LocalDateTime.of(date, time);
        List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);
        if (offsets.size() != 1) {
            throw new IllegalStateException("Ambiguous or missing local time");
        }
        return local.toInstant(offsets.get(0));
    }
}
```

Key points to uphold during integration:

- `acceptedAt` is issued once by the server for the start event; do not take it from the user's request body.
- `businessDays` is determined by policy. Range validation does not replace authorization checks on choosing day counts.
- `calendar` is selected per business object and pinned to a version.
- `requireRule` ensures missing calendar data is never silently skipped.
- The search loop is bounded by a server-side horizon, even if the calendar is configured as closed indefinitely.
- Conversion to an actual instant occurs only after the date and time are selected per policy.

The example contains only one policy version in code. When multiple counting methods are needed, select the calculator using the version stored on the object rather than modifying an old version's meaning in place. Policy selection and result persistence sit outside this calculator.

## 7. Binding deadlines to transactions, state, and idempotency

### 7.1. Lock the deadline at the start event

An object with a deadline may store:

```text
id, tenantId, state, objectVersion
acceptedAt, businessDays
calendarId, calendarVersion, businessZone
policyVersion, anchorDate, dueDate, dueAt
deadlineRevision
```

On initial intake, the backend verifies permissions, identifies the start event, selects the calendar and policy, computes the deadline, and persists it alongside the appropriate business state. `acceptedAt` and `dueAt` become controlled data of the object.

Idempotency of the create or submit command must return the same object and deadline when the same key and content are resent. Same key with different content must be rejected. Keys must be scoped to tenant, principal, and command type, with a unique constraint to stop two requests from both creating new records.

Key-based retry protection is insufficient if a user can use a new key to repeat an event meant to start only once. Business rules are also needed, e.g., a case can have only one active valid submission or a unique submission event identifier.

Mistake to avoid:

```java
// Wrong if rerun every time the user retries or re-invokes the execution command.
Instant acceptedAt = Instant.now();
Instant dueAt = calculateFrom(acceptedAt, policy.businessDays());
```

If the deadline is recomputed from the current time on every call, the action window might never close. In execution commands, read the locked deadline; do not regenerate it from the current clock.

### 7.2. Which instant decides whether the request is on time?

Distinguish when the client clicks the button, when the gateway receives the request, when the server decides, and when the transaction commits. Under this article's policy, the decision point is **the server-sampled time after locking the object and right before deciding the state transition**. This instant is stored as `decisionAt`.

The condition is:

```text
state permits the action
AND caller has permission on the object
AND decisionAt < dueAt
```

A transaction validly decided before the deadline may commit or respond after the deadline. That remains valid under the chosen policy. Do not describe this condition as a guarantee that "every commit happens before the deadline".

If the product promises accepting requests received before the deadline even if processed later, a different intake policy must be used: authoritative receipt time is durably recorded, bound to the exact authenticated request, and clients cannot self-declare or create infinite hold placeholders. Do not mix the two interpretations when resolving disputes.

### 7.3. Checking and transitioning state within the same transaction boundary

The pseudocode below illustrates control placement only, not a ready-made framework API:

```java
return transaction.required(() -> {
    RequestRecord request = idempotency.claimOrLock(
        authenticatedScope, operationKey, canonicalCommandFingerprint
    );
    request.requireSameFingerprint(canonicalCommandFingerprint);

    BusinessObject object = repository.lockByTenantAndId(
        authenticatedTenantId, command.objectId()
    );
    authorization.requireCanAccess(currentActor, object);

    if (request.isCompleted()) {
        authorization.requireCanReadResult(currentActor, object);
        return request.storedResult();
    }

    authorization.requireCanPerform(currentActor, object);
    object.requireExpectedVersion(command.expectedVersion());
    object.requireState(OPEN);

    Instant decisionAt = trustedClock.instant();
    if (!decisionAt.isBefore(object.dueAt())) {
        throw new BusinessWindowExpired();
    }

    BusinessResult result = object.performAndRecord(decisionAt);
    repository.save(object);
    audit.appendAction(object, decisionAt, object.deadlineRevision());
    idempotency.complete(request, result);
    return result;
});
```

Keep business effects, state transitions, required audit trails, and idempotency results in the same transaction. If the action spans multiple objects or produces effects in another system, add corresponding transaction controls or protocols; the snippet does not automatically make external calls atomic.

Row locking only works when related update paths cooperate under the same rules. If using optimistic locking or conditional updates, detect conflicts and re-evaluate permissions, state, and time on the new attempt. Do not use a stale `decisionAt` from a rolled-back transaction to bypass the deadline on a retry.

### 7.4. Expiration workers are just one state-transition path

A worker can find `OPEN` objects past due and transition them to `EXPIRED`, releasing reservations or emitting necessary events. This flow must contend with execution commands via locks or equivalent version conditions.

- If the execution command decides validly and completes first in transaction order, the worker sees the completed state and does not expire that object.
- If the worker expires first, the execution command must re-read and reject because the state is no longer `OPEN`.
- If the worker has not yet run even though `dueAt` passed, the API must still reject based on `decisionAt`; do not treat `OPEN` state as proof that time remains.

If expiration releases a held resource, the release operation must also be idempotent. Events sent via outbox can be redelivered; consumers need effect identifiers to avoid releasing or refunding resources a second time.

## 8. Calendar changes and recalculating deadlines

### 8.1. Keep locked outcomes or apply the new calendar?

There are two main approaches, chosen per business contract:

| Application Approach | Behavior |
| --- | --- |
| Keep locked outcomes | Open objects keep their stored deadline and calendar version; new objects use the new version |
| Controlled recalculation | A dedicated workflow identifies affected objects, computes new deadlines, and updates with audit trail |

Do not let the same object receive two different deadlines simply because requests hit two instances caching different calendar versions. Detail views should read the object's locked deadline rather than recalculating from the latest calendar.

A recalculation workflow must specify:

- Which objects and states are eligible.
- Whether announced deadlines may be shortened or only extended.
- Whether already-expired objects may be reopened.
- Who has permission to propose and who has permission to approve.
- Which original start event the new result is based on.
- How scheduled tasks, reservations, and related notifications are handled.

A new calendar version does not automatically grant permission to reopen closed cases. If reopening is needed, it must be an authorized state transition with a corresponding resource restoration policy.

### 8.2. Approvals must bind to specific changes

A recalculation proposal may contain:

```text
objectId, currentDeadlineRevision
oldDueAt, proposedDueAt
oldCalendarVersion, proposedCalendarVersion
policyVersion, reason, requestedBy
approvalRevision
```

Approvers must approve the exact content. If after approval the requester alters the calendar, proposed deadline, or object set, a new revision and approval are required per policy. Do not use a generic `approved=true` flag reusable for any change.

When applying, lock the object or conditionally update on `currentDeadlineRevision`, verify current state, and save the new deadline with an incremented revision. If an execution command completed the object while awaiting approval, do not overwrite that outcome with stale snapshot data.

### 8.3. Prevent stale tasks from applying outdated deadlines

An expiration task scheduled before an extension may still sit in the queue. It should carry `objectId` and the expected `deadlineRevision`, and re-read the object before acting.

```text
Expire only when:
    state == OPEN
    AND currentDeadlineRevision == expectedDeadlineRevision
    AND authoritativeNow >= currentDueAt
```

A worker scanning the database directly does not necessarily have a revision from a message, yet it still must evaluate current state and deadline within the same conflict-controlled operation. A due timer or message is only a trigger to check, not an unconditional mandate to close the object.

## 9. Missing data, clocks, and operational limits

### 9.1. Do not fabricate favorable deadlines when calendars fail

When a deadline cannot yet be calculated for a new object, either reject intake or place it in a calendar-pending state per product policy. A pending state must not grant permissions to perform actions that require a valid deadline.

If the system already acknowledged intake and saved `acceptedAt`, subsequent processing must use that timestamp, not the time the calendar service recovered as a new start date. Otherwise, calendar outages silently extend deadlines.

For objects with already-locked deadlines, a temporary calendar service outage does not invalidate their deadlines. If policy permits using stored outcomes, the API can check that `dueAt` without reloading the calendar per operation. Distinguish this from a snapshot explicitly revoked by an administrative decision.

### 9.2. Time sources must be managed

Instances need a consistently operated time source. If using database time, know whether the value is captured at transaction start or statement execution; do not assume every "current time" function shares the same semantics.

Server clocks can still skew or be adjusted. Monitor drift, handle abnormal jumps per policy, and investigate when decision instants move backward unreasonably relative to persisted data. Do not solve this by allowing clients to pass a substitute timestamp.

Monotonic clocks are useful for measuring durations within a process, but their values cannot replace durable `Instant`s for comparing deadlines across processes and restarts.

### 9.3. Standardize precision

APIs, databases, calculators, and validation paths need compatible precision conventions. If one place keeps nanoseconds, another truncates to milliseconds, and another rounds up to seconds, requests near boundaries can get conflicting results.

Store and compare using proper temporal types; do not compare locale-formatted date strings. The UI may display to the minute, while the backend must enforce boundaries using authoritative data. If a grace buffer is desired for precision or UX reasons, make it an explicit policy.

### 9.4. Prevent abuse of the calculator

Do not let clients request adding an unbounded number of days, pick out-of-scope calendars, or trigger expensive bulk previews. Day limits and search horizons belong to server configuration; continuously closed calendars must fail cleanly with a controlled error.

Preview endpoints can help UX, but preview results grant no entitlement and do not replace locked deadlines. Upon real submission, the backend must bind the result to the intake event and appropriate versions. If the product commits to honoring a quoted or previewed deadline, a dedicated time-bounded commitment object with tamper protection is required.

## 10. Abuse scenarios and testing

### 10.1. Testing pure calculations

Use hypothetical calendar snapshots and fixed input instants. Do not call the real clock in calculation tests. With the calendar in Section 3, outputs must match the published counting policy.

| Scenario | Expected Outcome |
| --- | --- |
| Received 2026-03-06 at 16:59:59, `N=2` | Deadline 2026-03-11 at 17:00 business time |
| Received 2026-03-06 at exact 17:00, `N=2` | Deadline 2026-03-12 at 17:00 |
| Received on closed day 2026-03-07, `N=2` | Anchor date 03/10; deadline 03/12 at 17:00 |
| `N=0`, received before cutoff on a business day | Due date is the anchor date itself |
| `N=0`, received at exact cutoff | Due date is the next business day per policy |
| Weekend day opened as makeup in snapshot | That day is counted as a business day |
| Business day with an early cutoff | Anchor date chosen using that day's specific cutoff |
| Crossing month-end, year-end, or leap day | Counted per valid calendar dates, not fixed month lengths |
| Snapshot missing a queried date | Reports calendar data error; does not treat as holiday or business day |
| Entire configured horizon is closed | Stops at search limit; does not loop infinitely |
| `N` negative or exceeding server limit | Input rejected |
| Cutoff or deadline time falls in missing or ambiguous local time | Rejected per the example's strict time policy |
| Two calculations with identical inputs and time rules | Identical outputs |

For clock-transition tests, fixtures must deliberately pick a zone and transition date compatible with the test environment's time-zone data. Test both non-existent and dual-offset cases separately; do not test only ordinary days and conclude clock transitions are supported.

### 10.2. Testing authorization, state, and retries

| Attack or Failure Scenario | Invariant to Verify |
| --- | --- |
| Client changes time zone, calendar, or day count in body | Does not alter backend's authoritative selection |
| Client sends far-future `dueAt` or backdated `acceptedAt` before cutoff | Does not overwrite server-managed values |
| Selecting a calendar or object from another tenant | Rejected by scope and object authorization |
| Changing browser clock or locale | Does not alter deadline or entitlement outcome |
| Retrying same intake command days later | Same object, start time, and locked deadline |
| Same key with altered content | Rejected as key conflict; does not extend or create another object |
| Using a new key to resubmit an event allowed only once | Business uniqueness rule still blocks restarting the window |
| Within deadline but user lacks permission | Rejected; time condition does not replace authorization |
| Within deadline but state is already completed or cancelled | Side effect is not executed again |
| Past `dueAt` while worker has not updated state | API rejects per authoritative time |
| Response lost after commit, then retried | Returns original outcome if authorized to read; does not rerun effects |
| Editing proposed deadline after extension approval | Cannot apply using old revision's approval |
| Expiration task carrying old revision after an extension | Does not close object under old deadline |
| Expiration event redelivered | Does not release reservation or refund resources again |

Users intentionally submitting after cutoff to obtain a later anchor date may be allowed by policy. Treat it as a vulnerability only if it violates committed rules, such as tampering with intake time or restarting a non-repeatable event. Tests must distinguish valid user choice from bypassing business conditions.

### 10.3. Boundary and concurrency testing

With `tick` as the agreed precision unit, test at least:

```text
decisionAt = dueAt - tick  -> allowed if permissions and state are valid
decisionAt = dueAt         -> expired
decisionAt = dueAt + tick  -> expired
```

For contention, deliberately coordinate threads to meet at locking or conditional update points:

1. Execution command vs. expiration worker.
2. Execution command vs. deadline recalculation command.
3. Two executions on the same object with the same or different idempotency keys.
4. Stale worker vs. newer worker after deadline revision increments.

Verify final state, effect counts, revision, and time audit trails. Do not force one specific thread to win if transaction rules permit both orderings; only allow outcomes satisfying invariants.

When a transaction fails due to conflict and retries after the deadline, it must sample a new decision time and may be rejected. A committed success whose response was lost must still retrieve the stored result even if the retry arrives past the deadline. That is reading back an earlier valid effect, not authorizing a new effect after the deadline.

## 11. Audit trails and operational observability

To explain why a request was on time or expired, one should be able to trace:

- Business object, tenant, start event type, and original `acceptedAt`.
- Calendar, calendar version, time zone, and calculation policy version.
- Day count, anchor date, resulting date, and locked `dueAt`.
- `deadlineRevision`, state before and after the operation.
- `decisionAt`, acting principal, allow or deny outcome.
- Reason and approval when deadlines are adjusted.

Do not log access tokens, secrets, or full sensitive case payloads. Access to logs and audit records must also follow appropriate object, tenant, and role scopes.

Signals worth monitoring include missing-calendar error rates, horizon exceeded counts, client attempts to alter time fields, repeated restarts of the same workflow, revision conflicts, workers using stale deadlines, and time-source skew.

Reconciliation can detect `OPEN` objects long past due, objects missing deadline metadata, or reservations unreleased after terminal states. However, a reconciliation job does not replace checking deadlines directly in execution commands.

## 12. End-to-end walkthrough and self-check questions

Suppose a case may be edited for 2 business days under the illustrative policy, with hypothetical holidays as in Section 3:

1. Server validly accepts intake at `2026-03-06T09:59:59Z`, corresponding to 16:59:59 in `Asia/Ho_Chi_Minh`.
2. Backend identifies the service calendar and published snapshot, ignoring client-selected calendars.
3. Anchor date is 2026-03-06. Skipping the weekend and hypothetical closure on 03/09, the calculator counts 03/10 and 03/11.
4. Deadline is locked at `2026-03-11T10:00:00Z`, corresponding to 17:00 on 03/11 in business time; the case stores calendar version, policy version, and deadline revision.
5. Client resends the intake command the next day. Backend returns the same case without restarting the 2 days.
6. When editing the case, backend locks the object, checks permissions, state, and `decisionAt < dueAt` before writing effects.
7. If the decision occurs at exactly `2026-03-11T10:00:00Z`, the new edit request is rejected as expired even if the worker has not processed the case.
8. If an edit validly commits before the deadline and the client loses the response, a controlled retry returns the original outcome without performing a new edit.

Before introducing business-day rules into a workflow, you must be able to answer:

- Which event starts the clock, and may it occur again?
- Who selects the calendar, time zone, and day count? Who may change those choices?
- Is the anchor date counted? How is exact cutoff handled?
- In what time unit, precision, and boundary convention is the deadline expressed?
- If calendar data is missing or local time is invalid, what state does the object enter?
- How do calendar changes affect open objects, and how are stale tasks invalidated?
- At which single decision point are permissions, state, and time checked together?
- Can pre-commit or post-commit retries alter the deadline or create duplicate effects?

A business-day rule is protected when the calendar is authoritative, counting rules are unambiguous, deadlines are bound to specific events and versions, and side effects occur only through transactional decisions satisfying authorization, state, and time. The day calculator is one piece of business control; the entire flow must preserve those conditions under request tampering, retries, and concurrency.

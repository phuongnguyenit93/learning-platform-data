# Time zone policy — Time Zone Policy in Business Logic Security

## 1. Why are time zones part of security rules?

In the **Time Based Rules** chapter, a time zone policy defines how requirements such as "once per day", "before cutoff", or "until the end of the final day" are translated into conditions the server can enforce consistently.

Wrong time zones can corrupt entitlements and business decisions:

- A user changes their profile time zone to claim a promotion again within the same cycle.
- One node accepts a transaction after the deadline because it uses a different OS time zone than another node.
- A local hour occurs twice during a daylight saving transition, causing a payout job to run twice.
- A client sends a past date or a different offset to make a request appear within the deadline.
- A worker reprocesses an event using a new time zone configuration and creates extra side effects.

What must be protected is the **time-dependent business invariant**, not just date-time formatting. A sound policy must work together with object-level authorization, state machines, transactions, and idempotency.

After this lesson, readers should be able to distinguish an absolute instant from a business date; choose an authoritative time zone source; clearly specify expiration times; and design checks so that changing display settings never grants additional rights.

## 2. Distinguishing concepts before writing conditions

| Concept | Example | Design Meaning |
|---|---|---|
| Absolute instant | `2026-11-21T17:00:00Z` | A point on the timeline; used for comparing validity boundaries |
| UTC offset | `+07:00` | Offset at a single point in time; does not fully describe a region's history and rules |
| Named time zone | `Asia/Ho_Chi_Minh` | Rule set converting between local time and instants |
| Local date | `2026-11-22` | A calendar date label; does not by itself identify an instant |
| Local date-time | `2026-11-22T09:00:00` | Lacks an offset or time zone to identify a unique instant |
| Duration | 30 minutes from issuance | Elapsed time span, not a calendar date label |
| Business cycle | Promotional claim day of a campaign | Entitlement unit defined by business policy |

In Java, the corresponding types are typically `Instant`, `ZoneOffset`, `ZoneId`, `LocalDate`, `LocalDateTime`, and `Duration`. Do not pick a type merely because it is easy to serialize; choose based on data semantics.

A date of birth may fit `LocalDate`. A payment expiration timestamp usually needs `Instant`. A recurring opening schedule in local time needs both the calendar clock time and the applicable time zone.

### 2.1. "Storing UTC" is not enough to define business logic

UTC enables consistent storage and comparison of instants. However, from a single instant alone you cannot infer whether a campaign calculates days in the store's, tenant's, or user's time zone.

Two questions must be answered separately:

1. **Which rule generates the effective window?** For example: November 22 in the campaign's time zone.
2. **Which instants correspond to that window?** For example: from `2026-11-21T17:00:00Z` to before `2026-11-22T17:00:00Z`.

Storing UTC boundaries while discarding the policy that produced them makes it difficult to explain, reconcile, or adjust future schedules.

### 2.2. Time zone, language, and location are distinct settings

`LANG=vi` or a Vietnamese locale does not mean every rule must use Vietnam time. A user may read in Vietnamese while processing a contract for an entity in another country.

Do not automatically infer business time zones from:

- UI language or `Accept-Language`.
- IP address or current location.
- Device or browser time zone.
- A client-supplied `Time-Zone` header or value.
- The default time zone of the JVM, container, or database session.

These signals can assist display or suggest defaults. They do not grant authority to alter how deadlines or entitlement cycles are calculated.

## 3. Identifying the authoritative time zone source

### 3.1. Bind the time zone to the object owning the rule

No single precedence order fits every system. Each rule type must designate its authoritative owner:

| Rule | Authoritative Source in an Illustrative Design |
|---|---|
| Campaign offer | Time zone approved and locked on the campaign |
| Branch intake hours | Configured time zone of the relevant branch |
| Tenant accounting cutoff date | Delegated accounting or operations configuration |
| 5-minute OTP validity | Issuance instant and duration; independent of display time zone |
| User-created appointment | Appointment time zone confirmed at creation, per scheduling permissions |
| Profile display time | User's display preference |

The server must retrieve the configuration from the exact object the caller is authorized to act upon. Do not trust `tenantId`, `campaignId`, or `zoneId` in the request body while bypassing ownership and authorization checks.

Someone authorized to change their display time zone may not be authorized to edit the campaign's time zone. Even an administrator may only be permitted to edit configurations with future effect, never reinterpreting finalized transactions.

### 3.2. Lock the policy to the object or cycle

A policy can be described as follows:

~~~text
Policy name: campaign-local-day-v1
Owning object: approved campaign
Business time zone: taken from the policy version on the campaign
"Current" source: server-side time source selected by the system
Business date: date of the decision instant in the campaign's time zone
Effective window: start inclusive, end exclusive
Profile time zone change: changes display only
Campaign policy change: does not retroactively affect issued entitlements
Non-existent local date: do not synthesize an entitlement cycle for that date
~~~

Additional elements must be specified if the system supports local-time schedules: handling non-existent hours, repeated hours, catch-up runs, and time-zone data updates.

If a required time zone is missing or invalid, do not silently default to UTC or host time. Report a configuration error per operational procedures; switching to another time zone could extend usage rights or reopen a cycle.

## 4. Converting a business date into an effective window

### 4.1. Using half-open intervals

An easily testable choice is:

~~~text
[startInclusive, endExclusive)

Valid when:
    now >= startInclusive
    AND now < endExclusive
~~~

For an illustrative campaign running on 2026-11-22 in `Asia/Ho_Chi_Minh`:

~~~text
Local start:         2026-11-22T00:00:00+07:00
Exclusive local end: 2026-11-23T00:00:00+07:00

UTC start:           2026-11-21T17:00:00Z
UTC end:             2026-11-22T17:00:00Z
~~~

| Decision Instant | Window Check Result |
|---|---|
| `2026-11-21T16:59:59Z` | Not yet started |
| `2026-11-21T17:00:00Z` | Included in window |
| `2026-11-22T16:59:59Z` | Still within window |
| `2026-11-22T17:00:00Z` | Outside window |

This table evaluates time only. The caller still needs valid permissions, valid state, and not to have already claimed the cycle's entitlement.

Avoid representing "end of day" as `23:59:59` or `23:59:59.999`. That depends on system precision and easily drops the final fraction of the day. Using the start of the next day as an exclusive bound is cleaner.

### 4.2. One calendar day differs from a 24-hour duration

These two conditions are not equivalent:

~~~text
A. Expires after exactly 24 hours from receipt.
B. Expires at the start of the next local day.
~~~

A is a duration. B is a calendar rule and depends on time zone. In Java, `Duration.ofDays(1)` represents exactly 24 hours; do not use it to assume the length of every local day. [Java Duration](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Duration.html)

Even in regions without offset transitions in the example, creating an entitlement at 23:50 leaves only about 10 minutes under "until end of day", whereas "24 hours" stretches into the next night. Therefore, choose the semantic intent before choosing the addition operation.

Similarly, "three business days" requires a holiday calendar and business rules; a `ZoneId` alone does not solve that requirement.

## 5. Non-existent hours and repeated hours

### 5.1. Not every local time maps one-to-one

When offset rules change, a local date-time value may have:

- One valid offset: normal mapping.
- No valid offset: falls in a skipped hour range, called a **gap**.
- Two valid offsets in a typical overlap case: clocks moved back, so that hour occurs twice.

Java provides `ZoneRules.getValidOffsets(localDateTime)` to inspect valid offsets instead of guessing from a fixed offset. [Java ZoneRules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/zone/ZoneRules.html)

In a hypothetical region shifting clocks from 02:00 to 03:00, 02:30 on that day does not exist. If clocks shift back from 02:00 to 01:00, 01:30 can refer to two different instants.

This is a transition illustration, not a claim that all regions switch clocks at these hours.

### 5.2. Policy must specify clear behavior

| Situation | Possible Options | What to Avoid |
|---|---|---|
| User schedules a time inside a gap | Reject and ask to re-select; or shift according to a disclosed rule | Library auto-shifts while UI still promises the old time |
| Scheduled time falls in an overlap | Require offset confirmation or choose earlier/later occurrence per contract | Each service independently picks a different occurrence |
| Daily schedule hits a repeated hour | Run once for the cycle, or twice if business genuinely requires it | Double payout just because the scheduler fires twice |
| Local date is skipped completely | Skip the cycle or transition per approved policy | Creating a synthetic entitlement for a non-existent day |
| Start-of-day boundary has an offset change | Use policy-defined boundary and record it | Always assuming start of day must be a valid 00:00 |

Some `ZonedDateTime` constructors have rules that automatically resolve gaps or overlaps. For sensitive deadlines or schedules, explicitly choose the behavior; `ofStrict` validates the consistency of local date-time, offset, and zone. [Java ZonedDateTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZonedDateTime.html)

Do not let callers choose how to resolve an overlap to extend a server-locked deadline. Allowing offset selection is only appropriate for operations that genuinely let users pick a schedule.

## 6. Java illustration: day windows and local-time checks

### 6.1. Creating a day window per approved policy

The Java 17+ snippet below illustrates the rule: a day starts at its earliest valid instant; a completely skipped day is rejected. The time zone and policy version must come from server-side authorization-checked configuration.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

final class BusinessCalendar {
    record Window(
            Instant startInclusive,
            Instant endExclusive,
            ZoneId businessZone,
            String policyVersion) {

        Window {
            Objects.requireNonNull(startInclusive);
            Objects.requireNonNull(endExclusive);
            Objects.requireNonNull(businessZone);
            Objects.requireNonNull(policyVersion);

            if (!startInclusive.isBefore(endExclusive)) {
                throw new IllegalArgumentException("Empty business window");
            }
        }

        boolean contains(Instant decisionAt) {
            return !decisionAt.isBefore(startInclusive)
                    && decisionAt.isBefore(endExclusive);
        }
    }

    static Window calendarDay(
            LocalDate day,
            ZoneId approvedZone,
            String policyVersion) {

        var start = day.atStartOfDay(approvedZone);
        var end = day.plusDays(1).atStartOfDay(approvedZone);

        if (!start.toLocalDate().equals(day)) {
            throw new IllegalArgumentException("Local date does not exist");
        }

        return new Window(
                start.toInstant(),
                end.toInstant(),
                approvedZone,
                policyVersion);
    }
}
~~~

`LocalDate.atStartOfDay(zone)` finds the earliest valid time according to zone rules, so the result is not always 00:00. The code above accepts that adjustment within the same date, but rejects shifting the start of day onto a different date. This is an illustrative policy that requires business sign-off. [Java LocalDate](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/LocalDate.html)

If the next day is skipped, the end boundary may fall at the start of the valid day thereafter. Do not infer the duration in hours from subtracting two date labels; continue using the resolved `Instant` boundaries.

This snippet does not include locking, authorization, or entitlement persistence. A correct `contains` check alone does not stop two concurrent requests from claiming the offer.

### 6.2. Resolving local-time input explicitly

When an operation is permitted to accept a schedule from a user, strict handling like the following can be used:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

final class StrictLocalSchedule {
    static Instant resolve(
            LocalDateTime local,
            ZoneId approvedZone,
            ZoneOffset selectedOffset) {

        var offsets = approvedZone.getRules().getValidOffsets(local);

        if (offsets.isEmpty()) {
            throw new IllegalArgumentException("Local time does not exist");
        }

        if (selectedOffset == null) {
            if (offsets.size() != 1) {
                throw new IllegalArgumentException("Offset confirmation required");
            }
            selectedOffset = offsets.get(0);
        }

        if (!offsets.contains(selectedOffset)) {
            throw new IllegalArgumentException("Offset conflicts with zone");
        }

        return ZonedDateTime.ofStrict(
                local, selectedOffset, approvedZone).toInstant();
    }
}
~~~

The security value of this example is confirming consistency across three pieces of data: local time, offset, and allowed zone. A syntactically valid offset does not prove it matches the zone at that date and time.

A real API must translate input validation errors into stable error codes and verify scheduling permissions. Do not use this method to accept an arbitrary `expiresAt` for a server-issued promo code.

## 7. Preventing time-zone changes from re-granting benefits

### 7.1. Abuse scenario

Suppose a system enforces "one code per account per day", but implements it as:

~~~text
businessDate = current date in profile.timeZone
if no record exists for (accountId, businessDate):
    issue code
~~~

A user claims a code, changes their profile time zone to a region in a different date, and claims again. If the time zone is sent per request, they do not even need to edit their profile.

Using a valid `ZoneId` or storing all timestamps in UTC does not automatically block this behavior. The flaw is allowing the beneficiary to choose the cycle boundary.

### 7.2. Server-managed cycle identifiers

An illustrative campaign design:

~~~text
campaignId: campaign identifier
entitlementCycleId: server-generated and locked cycle identifier
businessDate: date label for explanation and reporting
businessZone: zone locked in policy
startInclusive / endExclusive: resolved absolute boundaries
policyVersion: applied rule version

Entitlement constraint:
    UNIQUE(campaignId, accountId, entitlementCycleId)
~~~

The server selects the cycle from the campaign and the decision instant, not from an arbitrary date or cycle ID declared by the client. In multi-tenant setups, all queries and constraints must maintain proper tenant scoping per the system's key model.

Do not add `zoneId` or `policyVersion` into the unique constraint in a way that turns a previously claimed entitlement into a fresh entitlement after a config change.

Generating a stable cycle ID is still insufficient if a time-zone transition accidentally creates overlapping cycles. Migration policies must specify how open entitlements are preserved and guarantee the same entitlement cannot be re-issued.

### 7.3. Transaction protecting the decision

Reference flow for claiming an offer:

~~~text
1. Authenticate caller and determine tenant/account from server context.
2. Verify campaign access permissions.
3. Open transaction and coordinate access to relevant data.
4. Check idempotency key within the proper principal and operation scope.
5. If a result already exists, verify read permission and return the prior result.
6. If it is a new intent:
   - read effective campaign policy and state;
   - obtain decision instant from the system-selected time source;
   - check start <= decisionAt < end;
   - determine the locked cycle;
   - check business eligibility and budget;
   - record entitlement with a unique constraint;
   - store idempotency result and outbox if there are side effects.
7. Commit; external side effects are handled with deduplication.
~~~

Two requests with different idempotency keys must still be blocked by the entitlement constraint if they share the same account and cycle. Idempotency prevents repeating the same intent; business constraints prevent creating multiple intents to over-claim.

Campaign state and budget checks must be safe under concurrent modifications. `@Transactional` does not automatically provide every lock or isolation level required.

## 8. Choosing the deadline evaluation milestone

### 8.1. Receiving a request, accepting a command, and finishing processing are distinct milestones

A request may reach the gateway before the deadline, sit in a queue, and reach the application after the deadline. Or the application may check before the deadline but commit after the deadline.

The policy must define the meaningful milestone:

| Specification | Consequence to Handle |
|---|---|
| Based on when an authoritative server receives the request | Requires trustworthy time evidence from ingress, not public headers |
| Based on when the business command is accepted | Binds the timestamp to the decision and acceptance record |
| Requires completion before the deadline | Requires defining completion, controlling execution, and failing after deadline |
| Based on when an external event occurred | Requires authenticating the event source, anti-replay, and late-event rules |

In the offer-claim example, one can choose the **acceptance decision time**, after acquiring necessary data and coordination locks, and persist `acceptedAt` with the decision. If the transaction is allowed to commit after closing time, that must be part of the contract, not described as "committed before deadline".

If the business requires a different milestone, design accordingly. Reading `now` at request entry and performing slow work afterward does not prove the operation was actually accepted before the deadline.

### 8.2. Do not use client time as default evidence

Fields like `clientSentAt`, `deviceTime`, and `localDate` can be useful for diagnostics. They do not inherently carry authority to determine whether a request is on time.

If offline events or partner notifications must be accepted, specify separately:

- Which sources are trusted and how they are authenticated.
- Which times represent event time, receipt time, and processing time.
- Maximum acceptable delay.
- Handling of duplicates, corrections, disputes, and reconciliation.
- Authorization for retroactive recording and audit evidence.

Do not add a hidden "grace buffer" to every deadline. If tolerance is permitted, it is part of the policy and must have a clear scope.

### 8.3. Clock is a system dependency

`Clock` can be injected to centralize time reads and test with `Clock.fixed`. `Clock.systemUTC()` uses the system clock with UTC zone; it does not guarantee all nodes are accurately synchronized. [Java Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html)

Distributed designs must choose the time source and acceptable skew bounds. If using database time, understand whether the chosen function returns transaction start time, statement start time, or actual invocation time. Do not assume they mean the same thing.

Changing time zones does not fix clock skew. Two distinct issues must be monitored separately: wrong conversion rules and wrong "current" time source.

## 9. Consistent storage, API, and display

### 9.1. Minimum data to explain a decision

For time-sensitive objects, depending on business needs, store:

| Field | Purpose |
|---|---|
| `createdAt`, `acceptedAt` | Record events as absolute instants |
| `startInclusive`, `endExclusive` | Resolved effective boundaries |
| `businessZone` | Zone used to interpret rules |
| `businessDate`, `entitlementCycleId` | Date label and entitlement identifier |
| `policyVersion` | Reconstruct the applied rules |
| Original local time and chosen offset | Explain entered schedules when necessary |
| Time-zone database version of the compute environment | Support reconciling future schedules when rules change |

Not every record needs all fields. The goal is to store sufficient evidence to explain the decision without fetching current config and assuming the past looked the same.

Verify the time-type semantics of the database, driver, and serializer. A type name containing "time zone" does not prove the database preserves the zone name supplied by the application; an offset likewise cannot replace `businessZone`.

Standardize storage and comparison precision. If the application keeps nanoseconds while the database keeps only microseconds or milliseconds, an explicit normalization policy and boundary tests are required.

### 9.2. Illustrative API contract

~~~json
{
  "campaignId": "campaign-example",
  "cycleId": "cycle-example",
  "businessDate": "2026-11-22",
  "businessZone": "Asia/Ho_Chi_Minh",
  "startInclusive": "2026-11-21T17:00:00Z",
  "endExclusive": "2026-11-22T17:00:00Z",
  "policyVersion": "campaign-local-day-v1"
}
~~~

This is a policy-read response for an object the caller is authorized to view, not a set of fields the client may submit back to decide the deadline.

The client can display both business time and the viewer's local time:

~~~text
Ends at 00:00 on Nov 23 in Asia/Ho_Chi_Minh.
The end instant is excluded from the claim window.
~~~

Do not just display "expires today" when the viewer and the campaign may be on two different calendar dates. UI countdowns aid UX; the server still decides validity.

### 9.3. Caching and data locking

Effective-window caches must be keyed to the exact object and approved policy version. Avoid caching solely by date name and reusing across tenants or campaigns with different zones.

TTL helps evict caches; it does not replace checking `endExclusive` when processing operations. A record not yet evicted by a scheduler may already be expired, and delayed eviction must not extend usage rights.

## 10. Time-zone changes and rule data updates

### 10.1. Two different types of changes

1. **Business configuration change:** a tenant or campaign is moved to a different time zone.
2. **Time-zone rule data update:** same zone name, but future calendar rules are updated.

IANA maintains historical data and time-zone rules; change decisions can be announced on short notice. Thus, a zone name is not a promise that every future schedule will map identically to deployment time. [IANA Time Zone Database](https://data.iana.org/time-zones/tz-link.html)

For a deadline already locked as an `Instant`, the committed milestone usually remains unchanged unless there is an approved business change. For a "09:00 local time every day" schedule, the system may need to apply updated zone rules to future runs. These two interpretations must be distinguished in the contract.

### 10.2. Configuration migration must not recreate entitlements

A reference procedure:

- Authorize the editor and record reason, old config, and new config.
- Pick a future effective milestone; do not arbitrarily reinterpret finalized transactions.
- For active short-term campaigns, consider keeping the existing policy until completion.
- For long-term programs, specify how the old cycle closes and the new cycle opens.
- Check overlaps or gaps and entitlements already issued during the transition period.
- Preserve links to past entitlements; do not reset counters merely because the policy version changed.
- Synchronize scheduling components and check affected future schedules.

Setting `effectiveFrom` alone does not guarantee no extra entitlements are granted. If a new cycle begins right after a zone switch and everyone can claim again despite just claiming in the old cycle, the transition policy is still flawed.

Do not silently recompute all `endExclusive` values from the current profile time zone. Locked deadlines require explicit change history.

## 11. Schedulers, retries, and state machines

A scheduler only emits a due signal; it is not final proof that the operation is allowed.

When executing, workers still need to:

1. Read the exact object and the policy attached to it.
2. Verify current state and task execution authorization.
3. Verify the timestamp against the intake or execution contract.
4. Use a stable run or cycle identifier.
5. Record state transitions and protect side effects against duplication.

For example, a daily payout worker needs a business key equivalent to `(payoutProgramId, entitlementCycleId)`. Two triggers during an overlap hour or a retry after connection loss must not produce two payouts.

For operations accepted before the deadline where the worker runs after the deadline, apply the defined contract: continue completing the accepted command, or require validity checks at execution time. Do not silently change the choice simply because the worker runs in a different time zone.

Reference states may look like:

~~~mermaid
stateDiagram-v2
    [*] --> Scheduled
    Scheduled --> Active: reaches startInclusive
    Active --> Closed: reaches endExclusive
    Active --> Suspended: suspension decision
    Suspended --> Closed: expired
    Active --> Cancelled: authorized cancellation
~~~

Do not allow changing the display time zone to move `Closed` back to `Active`. If policy allows reopening, that must be an authorized and audited state transition, not a side effect of date conversion.

## 12. Abuse-case testing scenarios

This table describes test requirements for an implementation, not claims that any specific system has been tested.

| Scenario | What Must Be Verified |
|---|---|
| Changing browser, profile, or header time zone | Does not alter the locked cycle or deadline |
| Submitting a valid `zoneId` not belonging to the object's policy | Not applied to extend entitlement |
| Tampering with `campaignId` or tenant in request body | Cannot bypass object authorization or read wrong policy |
| Two nodes with different default time zones | Same instant and same policy yield the same decision |
| Exact start milestone | Included in window if other conditions hold |
| Exact end milestone | Excluded from window |
| Before/after boundary at storage precision | No error from rounding or truncation |
| Day with an offset transition | Calendar bounds calculated correctly, not blindly adding 24 hours |
| Non-existent local date or time | Follows the defined rejection or adjustment policy |
| Local time with multiple valid offsets | Resolved explicitly without creating two entitlements |
| Two concurrent requests with different keys | Only one entitlement per cycle constraint |
| Retry of same intent across midnight | Returns prior result per authorization, does not become a new claim |
| Request arrives before deadline but waits long in queue | Decided using the contract-selected milestone |
| Client declares a past send time | Does not automatically prove timeliness |
| Policy changed mid-cycle | No extra claims from changing zone, version, or cycle |
| Worker reprocessing and duplicate scheduler triggers | Only one business side effect |
| Clock skew or a node using stale zone rules | Skew detected and handled per operational policy |
| Delayed cleanup or cache expiration | Does not extend effective validity |

Time can be pinned with `Clock.fixed` and explicit `ZoneId` passed in test suites. For gaps and overlaps, choose test fixtures matching the test environment's time-zone data version and document that assumption.

Beyond HTTP status, inspect the entitlement ledger, state transitions, and committed side effects. An API returning the right error on the second call may still have issued the entitlement twice before failing.

## 13. Invariants to preserve

A time zone policy supporting business logic security must uphold:

- Display changes do not alter granted entitlements or locked deadlines.
- Callers cannot choose schedules or time zones to bypass object rules.
- The same policy and instant yield consistent decisions across components.
- Each cycle grants at most the specified entitlement, even under retries or concurrency.
- Time-zone and version transitions do not create extra entitlements outside policy.
- Expiration does not bypass state checks; timeliness does not replace authorization checks.
- Decisions carry enough evidence to be explained by the instant, zone, cycle, and version used.

The core is deciding **who has authority to determine the time zone**, **which calendar rule applies**, and **which instant determines validity**, then storing and enforcing those choices alongside business invariants. Converting to UTC is only one part of this process.

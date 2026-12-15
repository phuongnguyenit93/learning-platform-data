# Designing Multi-Time-Zone Appointments in Java

## 1. Learning objectives

Designing multi-time-zone scheduling is not merely "adding or subtracting a few hours." A meeting created for 20:00 in Ho Chi Minh City may display as 09:00 in New York and 14:00 in London, yet **all three views must point to the exact same point in time**. Furthermore, when users book weekly recurring meetings, time zones can change offsets due to Daylight Saving Time (*DST*), and a local time may not exist or may occur twice.

This lesson thoroughly addresses practical design challenges using the `java.time` API:

- Distinguishing **absolute points in time**, **local date-times**, **UTC offsets**, and **IANA time zones**.
- Creating a one-time appointment from `LocalDateTime` + `ZoneId` and resolving a unique `Instant`.
- Displaying the same appointment to multiple participants in their respective time zones.
- Handling **DST gaps** and **DST overlaps** with explicit policies to avoid unintended automatic data modification.
- Distinguishing **one-time** appointments from **local-time recurring** schedules, especially across DST transition weeks.
- Storing data to support rescheduling, conflict detection, and tracking time-zone rule changes.
- Comparing time intervals on the timeline, avoiding the assumption that users' local times can be compared directly.
- Structuring error codes, validation, testing, schedule synchronization, and appropriate notification policies.

`java.time` has been in Java since Java 8 and **remains the standard supported API in modern Java**. Complete examples run on **JDK 17 or later**; the example using `record` requires Java 16+. Practices built on `ZoneId`, `Instant`, `ZonedDateTime`, `Duration`, and `ZoneRules` continue to apply in current Java.

> **Golden rule:** A **confirmed one-time** appointment should have a definite `Instant`. A **local-time recurring** schedule must store **local time rules + ZoneId**, not simply repeat an Instant every 168 hours.

## 2. Temporal model to understand before writing code

| Java Type | What does it store? | Pinpoints a moment on the timeline? | Role in scheduling |
| --- | --- | --- | --- |
| `Instant` | UTC point in time on the timeline | Yes | Start/end anchor of a confirmed meeting |
| `LocalDate` | Calendar date, no time/zone | No | Date selected by the organizer |
| `LocalTime` | Time of day, no date/zone | No | Recurring time like 09:00 every Monday |
| `LocalDateTime` | Local date + time, no offset/zone | **Not yet** | What the organizer enters on the form |
| `ZoneId` | Region identifier and timezone rules | No standalone timestamp | `Asia/Ho_Chi_Minh`, `America/New_York`, `Europe/Paris` |
| `ZoneOffset` | Fixed offset, e.g., `+07:00` or `-04:00` | No standalone timestamp | Specific offset at one occurrence |
| `ZonedDateTime` | Local date-time + ZoneId + resolved offset | Yes | Concrete appointment in a local region |
| `OffsetDateTime` | Local date-time + offset, does **not** retain region ZoneId | Yes | APIs needing to pass timestamps with an offset |
| `Duration` | Time span measured in seconds/nanos | Not a timestamp | Meeting length in elapsed time |
| `Period` | Time span in **calendar days/months/years** | Not a timestamp | Calendar arithmetic; must consider DST policy |

**Distinguishing ZoneId from ZoneOffset:** `+07:00` does not tell you which region the participant is in. `ZoneId.of("Europe/Paris")` enables looking up the right offset on a **specific date**, which can be `+01:00` or `+02:00` depending on summer rules. A fixed offset carries neither history nor future regulatory changes of a locality.

**Distinguishing Instant from LocalDateTime:** `Instant.parse("2024-06-10T13:00:00Z")` has a unique meaning on the timeline. `LocalDateTime.of(2024,6,10,13,0)` does not identify the same instant for every zone; at minimum a valid offset or a ZoneId with resolution policy is needed.

### 2.1. Why not just store an hour difference to add/subtract?

Setting a time by city name and doing:

```text
other person's time = organizer's time + estimated difference
```

is error-prone. The difference between two regions can change depending on the time of year; two regions can switch DST on different dates. Local laws can also be amended by new legislation.

Instead of hardcoding "New York is 12 hours behind HCMC", compute:

```text
Organizer's LocalDateTime
       + ZoneId + DST policy
                    |
                    v
                  Instant
            /         |          \
           v          v           v
       ZoneId A   ZoneId B    ZoneId C
           |          |           |
           v          v           v
      Displayed time for each participant
```

Once you have an `Instant`, convert to different zones using `instant.atZone(viewerZone)`. **Do not convert from one user's local time string to another user's local time string with manual arithmetic.**

## 3. Standard workflow for a one-time appointment

Suppose the organizer picks "20:00 on 2024-06-10 in HCMC, 90-minute meeting":

1. **Receive structured input:** `2024-06-10T20:00` and `Asia/Ho_Chi_Minh`, duration 90 minutes.
2. **Validate ZoneId:** the region exists and is supported by the application.
3. **Validate local time against ZoneRules:** verify there is exactly one valid offset; if gap/overlap, apply the published policy.
4. **Resolve into `ZonedDateTime`** and obtain `startInstant = zoned.toInstant()`.
5. **Compute end:** if length is defined as 90 minutes of real time, use `endInstant = startInstant.plus(Duration.ofMinutes(90))`.
6. **Check schedule conflicts on the timeline** using the two start/end Instants.
7. **Persist record:** Instant and duration/endInstant; keep necessary source fields like ZoneId, intended local time, and chosen offset for auditing.
8. **Display:** convert `startInstant` to each user's ZoneId on read.
9. **Notifications:** use Instant for reminder delivery timing, never letting the server rely on its default timezone.

This is a clean flow for a **one-time finalized** event, because every participant references the exact same timestamp.

### 3.1. Instant as the "single source of truth" for a finalized appointment

Storing only `"2024-06-10T20:00"` leaves the absolute point in time unknown. Storing only `"+07:00"` without date and time is also insufficient. Storing `Instant` tells us precisely when the meeting occurs on the timeline.

However, if you need to explain "what 20:00 region the organizer booked in", **do not discard all initial input metadata**. `Instant` preserves the timestamp but not the timezone the organizer picked; that data can be important for editing schedules, UI display, and auditing.

## 4. Example 1 — the same appointment in HCMC, New York, London

Create file **MeetingAcrossZonesDemo.java**:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;

public class MeetingAcrossZonesDemo {
    public static void main(String[] args) {
        Instant start =
            Instant.parse("2024-06-10T13:00:00Z");

        Duration length = Duration.ofMinutes(90);

        ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId newYork = ZoneId.of("America/New_York");
        ZoneId london = ZoneId.of("Europe/London");

        System.out.println("startUTC=" + start);

        System.out.println("hcm=" +
            start.atZone(hcm));

        System.out.println("newYork=" +
            start.atZone(newYork));

        System.out.println("london=" +
            start.atZone(london));

        System.out.println("endUTC=" +
            start.plus(length));

        System.out.println("sameStart=" +
            start.atZone(hcm).toInstant().equals(
                start.atZone(newYork).toInstant()
            ));
    }
}
```

Compile and run:

```bash
javac MeetingAcrossZonesDemo.java
java MeetingAcrossZonesDemo
```

Output verified with 2024 time-zone rules:

```text
startUTC=2024-06-10T13:00:00Z
hcm=2024-06-10T20:00+07:00[Asia/Ho_Chi_Minh]
newYork=2024-06-10T09:00-04:00[America/New_York]
london=2024-06-10T14:00+01:00[Europe/London]
endUTC=2024-06-10T14:30:00Z
sameStart=true
```

**Interpretation:**

- In HCMC, the meeting starts at 20:00 with offset +07:00.
- In New York on this historical date, DST rules use offset -04:00, displaying 09:00.
- In London on this historical date, offset is +01:00, displaying 14:00.
- Three different displayed times, yet `toInstant()` all equal `2024-06-10T13:00Z`.
- End Instant `14:30Z` comes from **90 minutes of elapsed time**, not 90 minutes on an arbitrary local clock.

**Note:** Strings with `[Asia/Ho_Chi_Minh]`, `[America/New_York]`, and `[Europe/London]` are `ZonedDateTime` representations. Converting to `OffsetDateTime` **drops** the bracketed ZoneId. When needing to retain ZoneId, prefer `ZonedDateTime` or store the zone ID separately in data.

## 5. Receiving proper input: never guess timezone from the server

For a scheduling form, the API should clearly define required fields. One viable contract for a one-time schedule:

```json
{
  "startLocal": "2024-06-10T20:00:00",
  "zoneId": "Asia/Ho_Chi_Minh",
  "durationMinutes": 90,
  "disambiguation": "REJECT_AMBIGUOUS"
}
```

This is an **example application schema**, not a structure defined by `java.time` itself.

- `startLocal` is the date and time the organizer sees on their clock.
- `zoneId` is an **IANA time zone**, not an ambiguous abbreviation.
- `durationMinutes` specifies length in real elapsed time.
- `disambiguation` dictates what happens if the local time does not exist or has multiple offsets.

Avoid:

```java
// Illustrative anti-pattern; do not apply when zone is undetermined.
LocalDateTime start = LocalDateTime.parse(input);
Instant timestamp = start.atZone(ZoneId.systemDefault())
                         .toInstant();
```

because `ZoneId.systemDefault()` is the timezone of the **server/host running the program**, not necessarily the region chosen by the user. Results can differ across a developer's laptop, CI, or production.

### 5.1. ZoneId differs from offsets and abbreviations

Strings to use: `Asia/Ho_Chi_Minh`, `America/New_York`, `Europe/Paris`, `Europe/London`. They let Java look up the installed rules for the **specific appointment date**.

Abbreviations like `CST`, `EST`, or `IST` can be ambiguous across regions. Never assume an abbreviation has a single global meaning. If the UI lets users pick a city/zone, store the **validated IANA ID** and show friendly labels separately in the UI.

If input only supplies `+07:00`, you can create an `OffsetDateTime` for a specific point in time, yet **cannot reliably recover the geographical region** or apply that region's DST policy across future recurrences.

### 5.2. Validating ZoneId

`ZoneId.of(userInput)` can throw `DateTimeException` if the ID is malformed or lacks rule data in the runtime. Avoid accepting custom-invented IDs if the system needs full region data.

For public APIs, you can combine an application-managed allowlist of regions with `ZoneId.of(...)` for validation. Never assume the host always has the latest timezone data. Region rules can be updated in the JDK or runtime environment.

## 6. DST gap/overlap: the hardest part of picking a local time

A `LocalDateTime` such as `2024-03-31T02:30` is valid in **numeric fields**, yet may not exist in a region. Java provides `ZoneRules` to discover which offsets can actually apply.

Call:

```java
// Illustrative snippet.
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDateTime local =
    LocalDateTime.of(2024, 3, 31, 2, 30);

List<ZoneOffset> valid =
    zone.getRules().getValidOffsets(local);
```

Result of `getValidOffsets(local)`:

| Valid offset count | Status | Business decision |
| --- | --- | --- |
| `0` | **Gap**: time was skipped and does not exist | Reject, or shift time per published policy |
| `1` | Normal time, unique UTC point | Pick the single offset |
| `2` in common DST situations | **Overlap**: clock fell back, local time occurs twice | Ask user to pick earlier/later pass, or apply a published default policy |

In general, the API returns a list of offsets rather than a three-value enum. Javadoc notes that theoretically rare cases with more than two offsets could occur if multiple transitions happen close together; robust logic should treat **`size()>1`** as ambiguous instead of assuming only two offsets in all possible worlds.

### 6.1. Historical example: gap in Paris

On 2024-03-31, `Europe/Paris` transitioned to summer time; `2024-03-31T02:30` did not exist. `local.atZone(zone)` typically **auto-adjusts to 03:30** per `ZonedDateTime`'s policy without throwing an exception.

For appointments, silently changing 02:30 to 03:30 without asking can lead to organizers disagreeing with the stored time. A booking system can choose **REJECT_GAP** and request another time.

### 6.2. Historical example: overlap in Paris

On 2024-10-27, clocks fell back. `2024-10-27T02:30` corresponds to:

```text
2024-10-27T02:30+02:00[Europe/Paris]
    -> 2024-10-27T00:30Z

2024-10-27T02:30+01:00[Europe/Paris]
    -> 2024-10-27T01:30Z
```

Two Instants **60 minutes apart**, despite both showing `02:30` in Paris. Without an offset-selection policy, you have not uniquely identified a single appointment.

The default of many `ZonedDateTime` factories in an overlap is to choose the **earlier offset** when there is no preferred offset. Yet this policy is only sensible when business logic **permits automatic selection**. For committed bookings, a clear option is asking the user to confirm the first or second pass.

### 6.3. Strict resolution

`ZonedDateTime.ofStrict(local, offset, zone)` only succeeds if the offset is genuinely valid for the local time/zone. In a gap there is no valid offset; in an overlap you can pass one of the valid offsets after the user selects it.

Do not rely solely on `zone.getRules().getOffset(local)` as a strict validation mechanism: in gaps/overlaps, this method can return a "best offset", not necessarily confirming a unique and valid value. `getValidOffsets` is the direct API for detecting gaps/overlaps.

## 7. Example 2 — rejecting unselected gaps and overlaps

Create file **StrictResolveDemo.java**:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public class StrictResolveDemo {
    static ZonedDateTime resolve(
        LocalDateTime local,
        ZoneId zone,
        ZoneOffset preferred
    ) {
        List<ZoneOffset> allowed =
            zone.getRules().getValidOffsets(local);

        if (allowed.isEmpty()) {
            throw new IllegalArgumentException("GAP");
        }

        if (allowed.size() > 1 && preferred == null) {
            throw new IllegalArgumentException("OVERLAP");
        }

        ZoneOffset offset = preferred == null
            ? allowed.get(0)
            : preferred;

        return ZonedDateTime.ofStrict(local, offset, zone);
    }

    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        LocalDateTime gap =
            LocalDateTime.of(2024, 3, 31, 2, 30);

        LocalDateTime overlap =
            LocalDateTime.of(2024, 10, 27, 2, 30);

        try {
            resolve(gap, paris, null);
        } catch (IllegalArgumentException ex) {
            System.out.println("gap=" + ex.getMessage());
        }

        try {
            resolve(overlap, paris, null);
        } catch (IllegalArgumentException ex) {
            System.out.println("overlap=" + ex.getMessage());
        }

        System.out.println("early=" +
            resolve(overlap, paris, ZoneOffset.ofHours(2)));

        System.out.println("late=" +
            resolve(overlap, paris, ZoneOffset.ofHours(1)));

        System.out.println("normal=" +
            resolve(
                LocalDateTime.of(2024, 4, 1, 9, 0),
                paris,
                null
            ));
    }
}
```

```bash
javac StrictResolveDemo.java
java StrictResolveDemo
```

Verified stdout:

```text
gap=GAP
overlap=OVERLAP
early=2024-10-27T02:30+02:00[Europe/Paris]
late=2024-10-27T02:30+01:00[Europe/Paris]
normal=2024-04-01T09:00+02:00[Europe/Paris]
```

**Analysis:**

1. Gap is rejected because `allowed.isEmpty()`.
2. Overlap without a chosen offset is rejected because `allowed.size()>1`.
3. Once `+02:00` or `+01:00` is passed, `ofStrict` ensures the offset is among those accepted by the zone at that local time.
4. Normal times have exactly one offset, so the appointment can be created immediately.
5. Passing an invalid offset even at a normal local time causes `ofStrict` to throw `DateTimeException`; do not ignore this error.

This is **one illustrative policy**: REJECT gap, REQUIRE_SELECTION overlap. Another system might choose to shift gaps per rule and notify clearly, but that behavior must be specified and tested. Throwing `IllegalArgumentException("GAP")`/`"OVERLAP"` is for pedagogical simplicity; production code should use structured error types/enums such as `NONEXISTENT_LOCAL_TIME` and `AMBIGUOUS_LOCAL_TIME` rather than relying on message strings.

## 8. Pitfall when a string contains both offset and ZoneId

Suppose a client sends:

```text
2024-06-10T09:00-04:00[America/New_York]
```

On this historical date, -04:00 is the matching offset in New York. The string can be parsed with `ZonedDateTime.parse(...)`.

Yet if the client sends a **conflicting offset**:

```text
2024-06-10T09:00+02:00[America/New_York]
```

`ZonedDateTime.parse(...)` per ISO can **use the offset to pinpoint the Instant and then re-express it in the zone**, causing the **local time to change** to another value. Parsing succeeding does not mean `(09:00, +02:00, America/New_York)` was verified as faithful to the original input intent.

Example verified with the JDK:

```java
// Illustrative snippet, java.time.* imported.
ZonedDateTime parsed = ZonedDateTime.parse(
    "2024-06-10T09:00+02:00[America/New_York]"
);
// 2024-06-10T03:00-04:00[America/New_York]
```

If your API contract requires that **the sender's local time and offset must be strictly valid in the zone**, parse the components and verify with:

```java
// Illustrative snippet.
ZonedDateTime strict = ZonedDateTime.ofStrict(
    LocalDateTime.of(2024, 6, 10, 9, 0),
    ZoneOffset.ofHours(2),
    ZoneId.of("America/New_York")
);
// Throws DateTimeException: +02:00 is invalid for this local time in New York.
```

**Lesson:** You must define the schema: accept an offset timestamp and trust the offset as source of truth? Or require local timestamp and ZoneId to be consistent? The two approaches have different contracts. Do not let parser behavior decide an unstated business choice.

## 9. One-time schedules vs. periodic recurring schedules

This is a design point that makes many calendar systems work for weeks and then break when seasons change.

### 9.1. One-time schedule

For a meeting "20:00 on 2024-06-10 in HCMC", after resolving, you can store a single `Instant`. Changing only the display zone leaves the timestamp unchanged.

### 9.2. Weekly schedule by local time

For the requirement "09:00 AM every Sunday Paris time", the core intent is **keeping 09:00 on the Paris clock**.

If you only store the first week's Instant and always do:

```java
// Wrong for recurrences that must keep local time across DST.
Instant next = firstInstant.plus(Duration.ofDays(7));
```

then the gap is **168 UTC hours**, yet the local time can drift to **10:00** or **08:00** after a DST transition.

The right approach for a recurring wall-clock meeting:

1. Store `LocalTime.of(9,0)` and day-of-week rule.
2. Store `ZoneId.of("Europe/Paris")`.
3. Generate **each occurrence date** on the local calendar, e.g., `LocalDate.plusWeeks(1)`.
4. Combine each date with the time into a `LocalDateTime`.
5. Resolve per ZoneRules on the **specific date**, applying gap/overlap policy.
6. Emit the `Instant` for the resolved occurrence for notifications and display.

### 9.3. Duration and Period: two different meanings

| Concept | Use when | Effect |
| --- | --- | --- |
| `Duration.ofMinutes(90)` | Meeting lasts 90 minutes of elapsed time | `Instant.plus(duration)` gives end Instant |
| `Duration.ofDays(7)` | Need exactly 168 hours of elapsed time | Does not guarantee repeating at the same local time |
| `LocalDate.plusWeeks(1)` | Need next week on the calendar | Preserves day-of-week rule |
| `ZonedDateTime.plusWeeks(1)` | Want to add calendar days in the zone | Adjusts offset per timezone rules when needed |
| `Period.ofWeeks(1)` | Express one calendar week | Not a fixed elapsed-time span across DST |

When DST shifts, a local calendar day can correspond to **23 or 25 hours** of elapsed time in that zone. Hence "one calendar day" and "24 elapsed hours" are not always synonymous.

## 10. Example 3 — recurring 09:00 Paris across a DST switch week

Create file **RecurringWeeklyDemo.java**:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class RecurringWeeklyDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Europe/Paris");
        LocalDate first = LocalDate.of(2024, 3, 24);
        LocalTime wall = LocalTime.of(9, 0);

        for (int i = 0; i < 3; i++) {
            LocalDate date = first.plusWeeks(i);

            ZonedDateTime slot =
                LocalDateTime.of(date, wall).atZone(zone);

            System.out.println(
                "weekly" + i + "=" + slot +
                " | utc=" + slot.toInstant()
            );
        }

        Instant fixedNext =
            LocalDateTime.of(first, wall)
                .atZone(zone)
                .toInstant()
                .plus(Duration.ofDays(7));

        System.out.println("fixedNext=" +
            fixedNext.atZone(zone));
    }
}
```

```bash
javac RecurringWeeklyDemo.java
java RecurringWeeklyDemo
```

Stdout:

```text
weekly0=2024-03-24T09:00+01:00[Europe/Paris] | utc=2024-03-24T08:00:00Z
weekly1=2024-03-31T09:00+02:00[Europe/Paris] | utc=2024-03-31T07:00:00Z
weekly2=2024-04-07T09:00+02:00[Europe/Paris] | utc=2024-04-07T07:00:00Z
fixedNext=2024-03-31T10:00+02:00[Europe/Paris]
```

**Very important comparison:**

- All three occurrences built from **calendar date + 09:00 + ZoneId** display **09:00 Paris**.
- The offset transitions from `+01:00` to `+02:00` in the DST week; the second occurrence's Instant is `07:00Z`, not `08:00Z`.
- Adding exactly 168 hours to the first Instant puts `fixedNext` at **10:00 Paris**, off by one hour from the 09:00 local requirement.

**Note:** The example uses `atZone` because local time `09:00` does not fall into a gap/overlap on the historical dates shown. For general applications, use a resolver with explicit gap/overlap policies like in Section 7 when generating each occurrence.

## 11. Recurring schedules can also hit overlaps

If a user schedules "02:30 every Sunday in Paris", late October has a week where 02:30 happens **twice**. The recurrence rule must define whether the appointment has:

- **One** occurrence picking the earlier offset.
- **One** occurrence picking the later offset.
- **Two** occurrences on the overlap day (if business logic truly wants both).
- Or **reject/pause** the ambiguous date and request confirmation.

Do not automatically generate two meetings just because the API reports two offsets when the user only wants one meeting per week; nor silently skip that week without their agreement.

### Example 4 — FallOverlapDemo.java

Create file **FallOverlapDemo.java**:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public class FallOverlapDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Europe/Paris");
        LocalTime wall = LocalTime.of(2, 30);
        LocalDate first = LocalDate.of(2024, 10, 20);

        for (int i = 0; i < 3; i++) {
            LocalDateTime local =
                LocalDateTime.of(first.plusWeeks(i), wall);

            List<ZoneOffset> offsets =
                zone.getRules().getValidOffsets(local);

            System.out.println(
                "day" + i + "=" + local +
                " | offsets=" + offsets
            );

            if (offsets.size() > 1) {
                System.out.println("candidate0=" +
                    ZonedDateTime.ofStrict(
                        local, offsets.get(0), zone
                    ).toInstant());

                System.out.println("candidate1=" +
                    ZonedDateTime.ofStrict(
                        local, offsets.get(1), zone
                    ).toInstant());
            }
        }
    }
}
```

```bash
javac FallOverlapDemo.java
java FallOverlapDemo
```

Stdout:

```text
day0=2024-10-20T02:30 | offsets=[+02:00]
day1=2024-10-27T02:30 | offsets=[+02:00, +01:00]
candidate0=2024-10-27T00:30:00Z
candidate1=2024-10-27T01:30:00Z
day2=2024-11-03T02:30 | offsets=[+01:00]
```

Only the week of 2024-10-27 has two offsets. These two candidates are one hour apart on the timeline. A well-designed recurring schedule must persist the policy determining **which candidate becomes the occurrence** and apply it consistently on every schedule recalculation.

**Do not simply store "first week's UTC time + 7 days"** for future occurrences when business rules want 02:30 Paris. DST rules cannot be fully reconstructed from the first week's offset.

## 12. Data model for storing appointments

### 12.1. A finalized one-time appointment

A viable design:

| Field | Type/meaning | Why needed |
| --- | --- | --- |
| `meeting_id` | Unique ID | Identification and updates |
| `start_instant` | `Instant` or standard UTC timestamp | Real start point |
| `end_instant` or `duration` | End instant or `Duration` | Busy intervals and reminders |
| `organizer_zone_id` | IANA ZoneId string | Recover organizer's chosen region |
| `requested_local` | Original LocalDateTime | Audit organizer's intent |
| `resolved_offset` | Accepted offset at occurrence | Record overlap resolution |
| `dst_resolution_policy` | Policy code | Explanation and testing |
| `status` | scheduled/cancelled/rescheduled... | Avoid treating cancelled meetings as active |
| `version` | Version number/ETag | Safe concurrent updates |

This is a **recommended schema** example, not a default table from Java or a specific database.

If storing both `start_instant` and `end_instant`, verify `end > start` and validate the expected duration. If storing duration, validate positive duration and compute end consistently. For meetings with **pauses** or multiple segments, a simple single-interval model may not suffice.

### 12.2. A recurring schedule rule

A recurrence needs to capture **calendar intent**, such as:

- Schedule's `ZoneId`.
- Local start date.
- Local time (e.g., 09:00).
- Recurrence rule (weekly on Sunday, monthly on the 15th...).
- Series end date/time, occurrence count, or generation limit.
- Gap policy: REJECT, SKIP, SHIFT_FORWARD, or another business rule.
- Overlap policy: EARLIER, LATER, ASK, or BOTH if genuinely needed.
- Exception list: holidays, cancelled individual occurrences, one-off time edits.
- Series ID, occurrence ID, and version for tracking updates.

**Do not treat just `Instant` + `Duration.ofDays(7)` as an entire recurrence** when the goal is "same local time each week." Generated occurrences for a window can be cached, but there must be a way to update them when time-zone rules or schedules change.

### 12.3. The reality of timezone rule updates

IANA tzdb rule data updates because governments change clocks/offsets. For example, IANA published **tzdb 2026f on 2026-10-27**, including adjustments to Cuba's rules regarding the upcoming period. This is real-world proof that **future offsets should not be hardcoded long-term**.

JDKs and deployment environments can hold different tzdb versions. When laws change, a recurrence defined as "09:00 local time" may correspond to a **new Instant** after rules update. The system needs to decide:

1. Keep **local time under the new law** and recalculate the Instant.
2. Or keep the **already-communicated Instant** for committed occurrences.
3. Whom to notify when an occurrence shifts.
4. How to verify synchronization across servers/timezone databases and version audits.

No single conversion function can answer all cases; this is a **product policy** that must be documented explicitly.

## 13. Example 5 — storing Instant and source data for audit

Create file **MeetingRecordDemo.java**:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

record MeetingRecord(
    Instant start,
    String zoneId,
    LocalDateTime requestedLocal,
    ZoneOffset chosenOffset,
    Duration duration
) {}

public class MeetingRecordDemo {
    public static void main(String[] args) {
        ZoneId organizer =
            ZoneId.of("Asia/Ho_Chi_Minh");

        LocalDateTime requested =
            LocalDateTime.of(2024, 6, 10, 20, 0);

        ZonedDateTime resolved =
            ZonedDateTime.ofStrict(
                requested,
                ZoneOffset.ofHours(7),
                organizer
            );

        MeetingRecord record = new MeetingRecord(
            resolved.toInstant(),
            organizer.getId(),
            requested,
            resolved.getOffset(),
            Duration.ofMinutes(90)
        );

        System.out.println("storedUTC=" +
            record.start());

        System.out.println("storedZone=" +
            record.zoneId());

        System.out.println("storedLocal=" +
            record.requestedLocal());

        System.out.println("storedOffset=" +
            record.chosenOffset());

        System.out.println("restored=" +
            record.start().atZone(
                ZoneId.of(record.zoneId())
            ));

        System.out.println("london=" +
            record.start().atZone(
                ZoneId.of("Europe/London")
            ));

        System.out.println("minutes=" +
            record.duration().toMinutes());
    }
}
```

```bash
javac MeetingRecordDemo.java
java MeetingRecordDemo
```

Stdout:

```text
storedUTC=2024-06-10T13:00:00Z
storedZone=Asia/Ho_Chi_Minh
storedLocal=2024-06-10T20:00
storedOffset=+07:00
restored=2024-06-10T20:00+07:00[Asia/Ho_Chi_Minh]
london=2024-06-10T14:00+01:00[Europe/London]
minutes=90
```

Here:

- `start` is the absolute point needed for synchronization and conflict checks.
- `requestedLocal` + `zoneId` + `chosenOffset` retain the input decision details.
- `duration` accurately describes the chosen 90 minutes.
- `restored` is built from the stored Instant and ZoneId. If timezone rules change later, **the re-displayed time may reflect the new rules**, so the source fields help audit why the booking was resolved that way at that time.

The `record` syntax requires Java 16+; for projects mandating Java 8, use an immutable data class with corresponding constructor/getters. The `java.time` APIs used in the conversions still apply in Java 8.

## 14. Schedule conflicts must be evaluated by Instant, not local string

When checking whether two appointments overlap, convert intervals onto the same timeline. Never compare strings like `"09:00"` in New York against `"20:00"` in HCMC: two local times are not in the same frame of reference.

For busy intervals defined as **[start, end)** (inclusive of start, exclusive of end), two non-empty intervals intersect when:

```text
aStart < bEnd  AND  bStart < aEnd
```

This is a pragmatic scheduling contract: a meeting ending at exactly `14:00Z` can sit immediately before another starting at `14:00Z` **without being flagged as a conflict**.

Validate:

- `startInstant != null` and `endInstant != null`.
- `endInstant.isAfter(startInstant)`.
- Positive duration within allowed bounds.
- If the system adds buffers before/after meetings, expand the busy interval per defined policy **before** applying the overlap check.

### Example 6 — OverlapDetectorDemo.java

Create file **OverlapDetectorDemo.java**:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;

public class OverlapDetectorDemo {
    static boolean overlaps(
        Instant aStart,
        Instant aEnd,
        Instant bStart,
        Instant bEnd
    ) {
        return aStart.isBefore(bEnd)
            && bStart.isBefore(aEnd);
    }

    public static void main(String[] args) {
        Instant a =
            Instant.parse("2024-06-10T13:00:00Z");

        Instant aEnd =
            a.plus(Duration.ofHours(1));

        Instant b =
            Instant.parse("2024-06-10T13:30:00Z");

        Instant c =
            Instant.parse("2024-06-10T14:00:00Z");

        System.out.println("ab=" +
            overlaps(
                a,
                aEnd,
                b,
                b.plus(Duration.ofHours(1))
            ));

        System.out.println("ac=" +
            overlaps(
                a,
                aEnd,
                c,
                c.plus(Duration.ofHours(1))
            ));

        System.out.println("viewerB=" +
            b.atZone(ZoneId.of("America/New_York")));
    }
}
```

```bash
javac OverlapDetectorDemo.java
java OverlapDetectorDemo
```

Stdout:

```text
ab=true
ac=false
viewerB=2024-06-10T09:30-04:00[America/New_York]
```

A runs from 13:00Z to 14:00Z, B starts at 13:30Z so it **overlaps**, C starts at 14:00Z so it **does not overlap** under [start,end) semantics. B's New York time is merely a view; the conflict condition does not change.

**Transaction note:** Running a conflict check before writing **does not by itself prevent** double-booking when two requests execute concurrently. With multiple workers/servers, the system also needs database transactions, locking, exclusion constraints, or an atomic reservation mechanism. Correct time logic and safe concurrency are **two independent problems**.

## 15. Displaying schedules to participants and updating timezones

Each user should have a display `ZoneId` determined by account settings or explicit selection. When displaying:

```java
// Illustrative snippet.
ZonedDateTime visible =
    meetingStartInstant.atZone(viewerZone);
```

`meetingStartInstant` is the stored `Instant`; `viewerZone` is the viewer's `ZoneId`. There is no need to convert sequentially through the organizer's timezone and then to the user's, because from `Instant` you can convert directly to any supported zone.

### 15.1. What if a user travels?

If a user moves from `Asia/Ho_Chi_Minh` to `Europe/London`, a meeting **committed by Instant** still occurs at the exact same absolute moment. Only the displayed clock changes if the user chooses to view in their new zone.

However, a recurring schedule "for me every morning at 09:00 wherever I am" means something different from "09:00 weekly HCMC time." The system must know whether the timezone **binds to the person/device at view time** or **binds to the appointment rule**. That is a product choice, never inferred from `ZoneId.systemDefault()`.

### 15.2. Meeting invites and notifications

In invitations:

- Send the start point in **ISO-8601 with offset** or UTC Instant to avoid ambiguity.
- If a calendar protocol such as iCalendar is used, follow DATE-TIME/VTIMEZONE or UTC rules per the standard and chosen library.
- Display the **time zone** in human-readable text when needed, not just `09:00`.
- When a schedule is updated/rescheduled, notifications should carry the exact occurrence/meeting ID and version to avoid overwriting with stale payloads.
- A reminder "15 minutes before the meeting" should usually be calculated from the **occurrence's Instant** via `minus(Duration.ofMinutes(15))`, not by subtracting 15 minutes from a local string ignoring DST.

Never assume a recipient's email client displays the same timezone as the server; store/exchange standard timestamps and let clients handle localized presentation.

## 16. Parsing ZoneId, offset strings, and bad data

Input strings carry three kinds of meaning:

```text
2024-06-10T13:00:00Z
    -> Instant, already has UTC anchor

2024-06-10T09:00-04:00
    -> OffsetDateTime, already has offset

2024-06-10T09:00-04:00[America/New_York]
    -> ZonedDateTime, has ZoneId

2024-06-10T09:00
    -> LocalDateTime, missing offset/ZoneId
```

When an API **requires a timestamp**, never default a bare local string `2024-06-10T09:00` to UTC or the server's local zone unless the contract explicitly says so.

Some validation cases:

| Input | Issue | Handling |
| --- | --- | --- |
| `Mars/Base` | Zone ID does not exist in runtime data | Reject `INVALID_ZONE` |
| `2024-06-10T09:00` passed to `OffsetDateTime.parse` | Missing offset | Reject `MISSING_OFFSET` |
| `2024-02-30T09:00+07:00` | Non-existent date | Reject `INVALID_DATE_TIME` |
| Paris `2024-03-31T02:30` | Gap | Reject or shift per clear policy |
| Paris `2024-10-27T02:30` | Overlap | Require offset or pick per policy |
| `2024-06-10T09:00+02:00[America/New_York]` | Local, offset, and region are inconsistent | Parse fields then `ofStrict` if contract requires exact match |

### Example 7 — ScheduleValidationDemo.java

Create file **ScheduleValidationDemo.java**:

```java
import java.time.DateTimeException;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeParseException;

public class ScheduleValidationDemo {
    public static void main(String[] args) {
        try {
            ZoneId.of("Mars/Base");
        } catch (DateTimeException ex) {
            System.out.println("invalidZone=" +
                ex.getClass().getSimpleName());
        }

        try {
            OffsetDateTime.parse("2024-06-10T09:00");
        } catch (DateTimeParseException ex) {
            System.out.println("missingOffset=REJECTED");
        }

        ZonedDateTime confirmed =
            ZonedDateTime.parse(
                "2024-06-10T09:00-04:00[America/New_York]"
            );

        System.out.println("confirmed=" + confirmed);
        System.out.println("confirmedUTC=" +
            confirmed.toInstant());
    }
}
```

```bash
javac ScheduleValidationDemo.java
java ScheduleValidationDemo
```

Stdout:

```text
invalidZone=ZoneRulesException
missingOffset=REJECTED
confirmed=2024-06-10T09:00-04:00[America/New_York]
confirmedUTC=2024-06-10T13:00:00Z
```

**Note:** Do not catch every `DateTimeException` and turn all issues into user errors. `ZoneRulesException` sometimes reflects **a runtime timezone-data configuration problem**; `DateTimeParseException` usually indicates malformed input. Applications must classify errors at the right layer.

## 17. When changing a schedule, which policy re-applies?

An appointment can change under several different intents:

| User-requested change | What to preserve | Handling |
| --- | --- | --- |
| View in a different timezone | Instant | `instant.atZone(newViewerZone)` |
| Move meeting to **10:00 organizer time** | Selected local time and ZoneId | Re-resolve to Instant per rules |
| Postpone meeting by **30 elapsed minutes** | Duration on timeline | `instant.plus(Duration.ofMinutes(30))` |
| Repeat at same **09:00 weekly** | LocalTime, day of week, ZoneId | Generate each LocalDate then resolve |
| Change organizer zone while **keeping the same event** | Instant | Update only appropriate display zone/metadata |
| Change organizer zone while **keeping 09:00 on new zone's clock** | LocalDateTime in new zone | May produce a different Instant; requires confirmation |
| Change DST policy of recurring schedule | Versioned recurrence rule | Recompute affected occurrences |

**Ask the right business question:** Does "change timezone" mean changing the **display perspective** or changing the **real time of occurrence**? One ambiguous UI button can cause severe bugs if both operations are conflated.

### 17.1. OffsetDateTime does not replace ZoneId in recurrences

`OffsetDateTime` holds local time and offset sufficient to determine one timestamp, yet carries no zone ID to look up future DST. To recur "09:00 in Paris", store `Europe/Paris` as the rule; do not store only the first occurrence's `+01:00` offset.

### 17.2. If timezone rules change after booking

An occurrence whose invites have been sent by Instant may be considered **locked**, or may have to be recalculated to keep local time under new rules. The system should define:

- When to auto-update future occurrences?
- When must the organizer approve?
- Should the old timestamp be kept for auditing?
- Should time-change notifications be sent to participants?
- What is the synchronization process across services running different tzdb versions?

There is no single "default right" answer for every product. What is right is a **defined and tested policy**, not accidentally depending on the JDK version installed on each server.

## 18. Meeting duration and busy intervals across DST

For a **one-time** appointment lasting 90 elapsed minutes:

```java
// Illustrative snippet.
Instant end = start.plus(Duration.ofMinutes(90));
```

This operation keeps exactly **90 minutes** on the timeline even if the local clock jumps across a DST hour.

Yet other business cases exist:

- A workshop running "09:00–17:00 local time" needs both **local start** and **local end** defined by date/region, because elapsed length can differ on DST transition days.
- An appointment crossing midnight may display **an end date different from the start date** in some zones.
- A meeting spanning a DST overlap may have an ending local clock **that looks smaller** than the start clock, even though timeline time moved forward.
- When participants are across the International Date Line, the same appointment can show **different calendar dates** in the UI.

**Principle:** Clarify whether duration is **elapsed time** or **wall-clock span**. Never assume the two definitions are equivalent across DST.

## 19. Testing multi-time-zone systems

You must test both pure Java logic and data flows across API/database/UI.

### 19.1. Essential test matrix

| Test case | Expected |
| --- | --- |
| Fixed Instant converted to HCMC, London, New York | All `toInstant()` equal original Instant |
| One-time meeting with participants in multiple zones | Each sees different local time, same event |
| LocalDateTime without offset/zone | Does not turn into an Instant automatically |
| Paris gap `2024-03-31T02:30` | No valid offset |
| Paris overlap `2024-10-27T02:30` | Two valid offsets in historical data |
| Offset rejected by zone | `ZonedDateTime.ofStrict` rejects |
| Recurrence 09:00 Paris before/after DST | Keeps 09:00, UTC Instant shifts |
| Adding `Duration.ofDays(7)` to pre-DST occurrence | Keeps 168 real hours, local clock can drift |
| Intervals [13:00,14:00) and [14:00,15:00) UTC | Do not overlap |
| Intervals [13:00,14:00) and [13:30,14:30) UTC | Overlap |
| Meeting crossing midnight for a viewer | Displays exact **local date** |
| User changes display timezone | Meeting Instant stays unchanged |
| Save and reload UTC Instant with zone metadata | No loss of timestamp or display contract |
| Load a different TZDB version | Detects future occurrences needing review |
| Server running in different timezone from organizer | Does not alter results when code uses explicit ZoneId |
| Concurrent requests booking the same slot | Prevents double-booking via transaction/constraint |

### 19.2. Using Clock for current-time-dependent tests

If logic compares against "now", inject `Clock` instead of calling uncontrolled `Instant.now()` in many places:

```java
// Illustrative snippet.
Clock fixed = Clock.fixed(
    Instant.parse("2024-06-10T12:00:00Z"),
    ZoneId.of("UTC")
);

Instant now = Instant.now(fixed);
// 2024-06-10T12:00:00Z
```

Fixing `Instant` and zone makes tests reproducible across CI and different machines. When testing "the user's today", use `LocalDate.now(clock.withZone(userZone))` or equivalent user-zone logic, never the server's default date.

### 19.3. Important property

For a validly resolved occurrence:

```java
// Illustrative snippet.
Instant original = resolved.toInstant();
Instant restored = original.atZone(resolved.getZone()).toInstant();

boolean same = original.equals(restored); // true.
```

This is a valuable invariant: **converting an Instant to a zone and back must preserve the exact Instant**. Still, it does not replace testing gap/overlap policies from an unresolved `LocalDateTime`.

## 20. Common mistakes when designing multi-time-zone schedules

### Mistake 1 — storing only the string `"2024-06-10 20:00"`

Without ZoneId/offset, a local string does not pinpoint a UTC moment.

**Fix:** store the resolved Instant together with necessary source metadata.

### Mistake 2 — hardcoding offsets between two cities

Regional offsets can change due to DST or new laws.

**Fix:** use `ZoneId` and look up rules at the **date/Instant** of the appointment.

### Mistake 3 — using the server's default timezone

`ZoneId.systemDefault()` is not automatically the organizer's or viewer's timezone.

**Fix:** pass explicit ZoneIds into every processing step.

### Mistake 4 — treating offset and ZoneId as the same

`+02:00` does not prove it is Paris or any single specific geographic region.

**Fix:** when recurring schedules/DST are needed, store the IANA ZoneId.

### Mistake 5 — letting atZone adjust gaps without notifying the user

`local.atZone(zone)` can move the local clock to a valid time.

**Fix:** check `getValidOffsets` and choose a gap policy before saving.

### Mistake 6 — not handling overlaps

One local wall-clock time can have two Instants.

**Fix:** require picking an offset, or use a consistent published policy.

### Mistake 7 — calling getOffset(local) and assuming it validates the time

In gaps/overlaps, `ZoneRules.getOffset(local)` can return a best-effort value, not an unambiguity check.

**Fix:** use `getValidOffsets`, or `ofStrict` when an offset is already selected.

### Mistake 8 — adding 7 × 24h for weekly 09:00 recurrences

Across DST, local time can drift.

**Fix:** generate each calendar date and re-resolve local time in the ZoneId.

### Mistake 9 — dropping ZoneId when converting to OffsetDateTime

`OffsetDateTime` only keeps an offset; it cannot infer region rules for recurrences.

**Fix:** store ZoneId separately or use `ZonedDateTime` when needed.

### Mistake 10 — comparing two users' local times

`09:00` New York and `20:00` HCMC can be the same Instant; string comparison reports wrong answers.

**Fix:** convert both intervals to `Instant` before checking conflicts.

### Mistake 11 — using closed intervals [start,end] on both ends inconsistently

If the end is inclusive, two back-to-back meetings touching at the boundary may be falsely flagged as conflicting.

**Fix:** declare `[start,end)` and test the `end == nextStart` boundary case.

### Mistake 12 — running only a "check conflict" query before INSERT

Two concurrent requests can both see the slot as free and both insert.

**Fix:** combine transactions, locks, or database constraints appropriate to the data.

### Mistake 13 — turning a UTC timestamp into local and dropping offset too early

`Instant -> LocalDateTime` loses the data needed for round-trip.

**Fix:** keep `Instant` for confirmed timestamps, and use local only for display or editing per intent.

### Mistake 14 — assuming successful parse means offset and ZoneId are consistent

When a string contains an offset conflicting with the region, the parser can re-resolve the local clock.

**Fix:** use `ZonedDateTime.ofStrict(local, offset, zone)` if the contract requires all three components to match.

### Mistake 15 — assuming every "60-minute" appointment is one local hour

Across DST, the local clock can jump or fall back.

**Fix:** state explicitly whether duration is elapsed-time or wall-clock interval.

### Mistake 16 — not storing recurrence/DST policy

Recomputing occurrences after a TZDB update can yield different results with no trace of why.

**Fix:** store rules and policies, version/resolution conditions, audit logs, and notifications.

### Mistake 17 — using only the first occurrence's offset

That offset is insufficient for future dates when timezone rules shift.

**Fix:** generate each occurrence by date based on ZoneId and local schedule.

### Mistake 18 — sending notifications on "server time" instead of Instant

Moving or running servers in another region can trigger reminders at the wrong time.

**Fix:** compute reminders on the timeline using Instant and Duration.

### Mistake 19 — assuming all JVMs use the same tzdb

JDKs/containers can update independently; future resolutions can diverge.

**Fix:** manage environment versions and updates, testing key regions.

### Mistake 20 — not separating one-time appointments from recurring rules

A one-time meeting and a weekly local-time schedule have different contracts.

**Fix:** separate data models and APIs instead of sharing a single duration-addition algorithm for every case.

## 21. Implementation checklist

Before shipping a scheduling feature:

1. Is the user creating **a single appointment** or **a recurring rule**?
2. Is the organizer's/recurrence's IANA ZoneId identified?
3. Is input a local date-time, OffsetDateTime, or Instant? Are fields clearly labeled?
4. If local date-time + zone, were gap/overlap checks performed?
5. On overlap, which policy selects the offset and is the decision recorded?
6. On gap, does the system reject, skip, or shift? Is the user notified?
7. Is meeting length measured in elapsed time or wall-clock hours?
8. Are start/end Instants stored for synchronization and conflict checks?
9. Are requested local, ZoneId, and offset/policy persisted when needed for edits/audits?
10. For recurrences, are local rule + ZoneId persisted and occurrences generated by calendar rather than merely adding seconds?
11. When a user changes display timezone, does the Instant stay unchanged?
12. Does conflict logic use `[start,end)` on `Instant`?
13. Does slot reservation use transactions/constraints to prevent concurrent double-booking?
14. Are timezone rule updates handled with a clear recalculation policy?
15. Were Paris gaps/overlaps, DST and non-DST zones, and midnight crossings tested?
16. Are inputs missing zone/offset rejected instead of guessing the server's timezone?
17. Are ISO-8601 fields validated and exceptions handled at the appropriate layer?
18. Do invites/reminders carry event ID, Instant, and version to deliver on schedule?
19. Is user data protected and are error codes used rather than logging raw input strings indiscriminately?
20. Was round-trip tested across JVMs, databases, APIs, and clients?

## 22. Knowledge self-check

**Question 1.** A meeting starts at `2024-06-10T13:00Z`. What times do New York and HCMC show on this historical date?

**Answer:** New York 09:00 with `-04:00`, HCMC 20:00 with `+07:00`. Both share the same Instant.

**Question 2.** Why shouldn't `ZoneId.systemDefault()` be used to guess the organizer's time zone?

**Answer:** Because that is the timezone of the machine running the program, not the user's intent.

**Question 3.** What should a resolved one-time schedule use as the shared anchor across participants?

**Answer:** `Instant`, optionally accompanied by ZoneId and input local time for auditing.

**Question 4.** What does `ZoneRules.getValidOffsets(local)` returning an empty list mean?

**Answer:** The local time falls in a gap; there is no valid offset for the zone at that time.

**Question 5.** In an overlap, why can the same 02:30 refer to two different Instants?

**Answer:** Because clocks fell back and two valid offsets exist. An offset or explicit policy must be selected.

**Question 6.** To reject an invalid local-time and offset pair for a ZoneId, what should you use?

**Answer:** `ZonedDateTime.ofStrict(local, offset, zone)` after checking/defining policy.

**Question 7.** For a weekly 09:00 Paris schedule, should you add `Duration.ofDays(7)` to the first Instant?

**Answer:** No, if 09:00 local must be kept across DST. Generate calendar dates and resolve in `Europe/Paris`.

**Question 8.** Does `OffsetDateTime` store the Paris zone name to automatically apply DST rules over multiple years?

**Answer:** No; it only holds local date-time and offset. ZoneId is required for regional schedules.

**Question 9.** Do two meetings `[13:00,14:00)` and `[14:00,15:00)` UTC overlap?

**Answer:** No, when using half-open intervals `[start,end)`.

**Question 10.** Why isn't checking conflicts by Instant alone enough to prevent double-booking?

**Answer:** Two concurrent requests can both pass the check and then both write; transactions/constraints are required.

**Question 11.** If a user changes their viewing timezone, should `startInstant` change?

**Answer:** No. Changing display zone only alters `ZonedDateTime` at presentation time.

**Question 12.** If a user changes the meeting time from 09:00 Paris to 10:00 Paris, should the same Instant be kept?

**Answer:** Normally no; that is changing the meeting time, so the new local time must be resolved in ZoneId.

**Question 13.** Why shouldn't you store only offset `+01:00` for an entire recurring Paris schedule?

**Answer:** Because the zone's offset can change to `+02:00` across DST or change under future laws.

**Question 14.** Does `ZonedDateTime.parse` with an offset conflicting with ZoneId guarantee keeping the sender's local time?

**Answer:** No. The parser may take the offset to determine the Instant and then re-express it per region rules; to validate all three components, use `ofStrict`.

**Question 15.** How should you compute a reminder 15 minutes before a finalized meeting?

**Answer:** `meetingInstant.minus(Duration.ofMinutes(15))`, never using the server's default time.

**Question 16.** If a recurring rule's Instant changes after a tzdb update, what should the system do?

**Answer:** Apply the published product policy: keep local time and recalculate or keep locked timestamp, tag version/audit, and notify affected users as needed.

## 23. Official documentation

- [Oracle Java SE 26 — ZonedDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): Instant conversion, DST gap/overlap, `ofStrict`, and offset handling.
- [Oracle Java SE 26 — ZoneRules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html): `getValidOffsets`, `getTransition`, `isValidOffset`, and region rules.
- [Oracle Java SE 26 — ZoneId](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html): timezone ID, offset rules, and zone errors.
- [Oracle Java SE 26 — Instant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): timeline points, adding/subtracting Duration, and zone conversions.
- [Oracle Java SE 26 — LocalDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html): local date-time without zone/offset.
- [Oracle Java SE 26 — Duration](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html): elapsed-time duration.
- [IANA — Time Zone Database](https://www.iana.org/time-zones): source of time-zone rules updated periodically per legal changes.
- [IANA — Time Zone Database Releases](https://www.iana.org/time-zones/releases): tzdb release history demonstrating the need to manage regional data updates.

**Conclusion:** Proper multi-time-zone scheduling design separates **local intent** from **absolute points in time**. One-time schedules resolve to Instant and display in each participant's ZoneId; recurring schedules preserve local schedule + ZoneId and resolve each occurrence under DST rules. Checking gaps/overlaps, accepting only valid offsets, comparing conflicts on Instant, distinguishing elapsed duration from local calendar, and preparing for tzdb changes are the principles that keep scheduling systems accurate as users, servers, and time-zone laws evolve.

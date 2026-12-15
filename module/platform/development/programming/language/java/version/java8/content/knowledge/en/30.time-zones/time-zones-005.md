# Preserving the Same Instant or Same Local Time When Changing Zones (`ZonedDateTime`)

A zoned date-time tells two different stories: **which exact moment on the timeline does it point to?** and **what time is the clock showing at a given location?** When converting from `Asia/Ho_Chi_Minh` to `Europe/Paris` or `America/New_York`, two common requirements are:

1. **Preserve the same instant (same instant):** the event still occurs at the exact original moment; only the date, time, and offset representation change for the new region. For example, changing the time zone **to display** a past transaction to someone in another country.
2. **Preserve the same local time (same local):** tries to keep the chosen calendar date and clock time unchanged while applying the new region's offset rules; thus **the actual point in time usually changes**. For example, moving **the venue of an appointment at 09:30** from Vietnam to Paris, where organizers require the meeting at the new location to also occur at 09:30 local time.

Java 8 provides two primary methods in `ZonedDateTime`: `withZoneSameInstant(ZoneId)` and `withZoneSameLocal(ZoneId)`. They remain current APIs. In addition, `OffsetDateTime` provides `withOffsetSameInstant(ZoneOffset)` and `withOffsetSameLocal(ZoneOffset)`; when converting from an offset-based timestamp to a regional time zone, there are also `atZoneSameInstant(ZoneId)` and `atZoneSimilarLocal(ZoneId)`.

**Important note:** `withZoneSameLocal` means "try to keep the same local time **if valid**", not a promise that every wall-clock time exists in the target zone. At daylight saving time (DST) transitions, a time may be **skipped (gap)** or **repeated twice (overlap)**. This lesson explains exactly that and how to test it.

The APIs below have existed since Java 8 and remain applicable on modern JDKs; the complete example can compile and run on JDK 17+.

## 1. Four components to distinguish

| Type | Data it carries | What can be inferred |
| --- | --- | --- |
| `Instant` | A real point in time in UTC | Can be converted to any `ZoneId` for display |
| `LocalDateTime` | Date + wall-clock time, **no zone/offset** | Not enough to determine an `Instant` |
| `ZoneId` | Region name and time-zone rules, e.g., `Europe/Paris` | Tells the exact offset at an instant or valid offsets of a local date-time |
| `ZonedDateTime` | Local date-time + region + applied offset | Has both `toLocalDateTime()` and `toInstant()` |
| `ZoneOffset` | Fixed UTC offset, e.g., `+07:00` | Does not carry a region's DST transition schedule |
| `OffsetDateTime` | Local date-time + fixed offset | Determines an `Instant`, does **not** store the IANA region name |

For example:

```text
Instant:         2026-01-20T02:30:00Z
ZoneId:          Asia/Ho_Chi_Minh
ZonedDateTime:   2026-01-20T09:30+07:00[Asia/Ho_Chi_Minh]

Instant:         2026-01-20T02:30:00Z
ZoneId:          Europe/Paris
ZonedDateTime:   2026-01-20T03:30+01:00[Europe/Paris]
```

Those are **two views of the same `Instant`**. If you force Paris's clock to stay at 09:30, the result becomes:

```text
ZonedDateTime:   2026-01-20T09:30+01:00[Europe/Paris]
Instant:         2026-01-20T08:30:00Z
```

Compared to the original `02:30Z`, the event **shifted to a different moment, 6 real hours later**. There is no way to preserve both `Instant` and `LocalDateTime` when the two regions have different offsets at that point in time.

### Formula reminder

```text
local date-time = UTC date-time + offset
UTC date-time   = local date-time - offset
```

With source `09:30+07:00`: UTC = `02:30Z`. Keeping **same instant** when moving to `+01:00`: new local time = `03:30`. Keeping **same local 09:30** when moving to `+01:00`: new UTC = `08:30Z`.

## 2. Comparing the two `ZonedDateTime` methods

```java
ZonedDateTime sameInstant = original.withZoneSameInstant(targetZone);
ZonedDateTime sameLocal   = original.withZoneSameLocal(targetZone);
```

These are two illustrative lines; `original` is a `ZonedDateTime` and `targetZone` is a `ZoneId`.

| Criterion | `withZoneSameInstant(targetZone)` | `withZoneSameLocal(targetZone)` |
| --- | --- | --- |
| Goal | Preserve **real point in time** | Preserve **local calendar time if valid** |
| `getZone()` | Changes to target zone | Changes to target zone |
| `getOffset()` | Computed via target zone rules **at the old instant** | Chooses offset matching **old local date-time**, may adjust during DST |
| `toInstant()` | **Unchanged** | **Usually changes** if offset differs; may coincide by chance |
| `toLocalDateTime()` | Usually changes date/time | Preserved if valid; **shifts forward** if falling in a gap |
| DST gap/overlap | Unambiguous because starting from a known instant | Needs resolution rules for local time in target zone |
| Business example | Displaying a transaction to someone in another time zone | Moving an appointment to another location while keeping 09:30 locally |

Both methods create **new immutable objects**; they do not modify `original`. `ZonedDateTime` is immutable and should be used by value, not by instance identity.

### A note on the word "same"

- With `same instant`, **the new `toInstant()` equals the old one**. This is the invariant of the conversion.
- With `same local`, **the new `toLocalDateTime()` equals the old one if that time exists in the target zone**. In a gap, you cannot satisfy both "same local" and "valid within the zone"; the API prioritizes producing a valid date-time by adjusting it.
- For two regions that happen to share the same offset on that day, both conversions may coincidentally return the same instant and the same local fields. Matching results in one test **do not prove** the two methods are equivalent in all cases.

## 3. Baseline example: Vietnam to Paris

The source data is an event at `2026-01-20T02:30:00Z`, represented in Vietnam:

```java
ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
ZoneId paris = ZoneId.of("Europe/Paris");

Instant event = Instant.parse("2026-01-20T02:30:00Z");
ZonedDateTime source = event.atZone(vietnam);
// 2026-01-20T09:30+07:00[Asia/Ho_Chi_Minh].
```

### 3.1. Changing zones just so Paris users view **the same event**

```java
ZonedDateTime displayInParis = source.withZoneSameInstant(paris);
// 2026-01-20T03:30+01:00[Europe/Paris].

boolean sameEvent =
    source.toInstant().equals(displayInParis.toInstant());
// true.
```

On January 20, 2026, Paris is at offset `+01:00`. Thus the same `02:30Z` displays as `03:30` in Paris, not `09:30`. This is the **correct** conversion for event logs, transactions, and past events.

### 3.2. Changing the **location** of an appointment while keeping 09:30

```java
ZonedDateTime rescheduledInParis = source.withZoneSameLocal(paris);
// 2026-01-20T09:30+01:00[Europe/Paris].

Instant newInstant = rescheduledInParis.toInstant();
// 2026-01-20T08:30:00Z.
```

On the same date January 20, both Vietnam and Paris show 09:30 locally, but the two appointments have **different instants**. The new result occurs 6 real hours after the Vietnam appointment.

You can verify with:

```java
boolean sameClock = source.toLocalDateTime()
    .equals(rescheduledInParis.toLocalDateTime()); // true

long differenceHours =
    Duration.between(source.toInstant(), newInstant).toHours();
// 6.
```

**Typical business bug:** a user selects "display transaction in Paris time", and the backend calls `withZoneSameLocal(paris)`. That **alters the transaction's moment**, potentially corrupting audits, SLAs, or daily totals. You must call `withZoneSameInstant(paris)` or start from `Instant.atZone(paris)`.

## 4. Changing zones can also change the **calendar date**

If the initial instant is near midnight, `withZoneSameInstant` can produce a different date in the new zone. This is **correct**, not a conversion bug.

```java
Instant atUtcMidnight = Instant.parse("2026-01-20T00:30:00Z");

ZonedDateTime hcm = atUtcMidnight.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh"));
// 2026-01-20T07:30+07:00[Asia/Ho_Chi_Minh].

ZonedDateTime ny = atUtcMidnight.atZone(
    ZoneId.of("America/New_York"));
// 2026-01-19T19:30-05:00[America/New_York].
```

For an event, **the displayed date belongs to the viewer's or business's zone**; do not assume the UTC date is every user's date. When aggregating revenue reports by a branch's `LocalDate`, apply the exact `ZoneId` when grouping.

Conversely, for data that is a **pure calendar date** (birthday, holiday), **do not** turn `LocalDate` into `Instant` at 00:00Z and then convert zones. Use `LocalDate` directly to avoid accidentally shifting a birthday to the previous day in negative-offset zones.

## 5. `OffsetDateTime`: same rules, but only with an offset

`OffsetDateTime` holds local date-time and a **fixed offset**, without a region's DST rules. Its corresponding methods are:

```java
OffsetDateTime offsetView = source.toOffsetDateTime();

OffsetDateTime asUtcSameInstant =
    offsetView.withOffsetSameInstant(ZoneOffset.UTC);

OffsetDateTime asUtcSameLocal =
    offsetView.withOffsetSameLocal(ZoneOffset.UTC);
```

With `source` `09:30+07:00`:

```text
offsetView:        2026-01-20T09:30+07:00
asUtcSameInstant:  2026-01-20T02:30Z
asUtcSameLocal:    2026-01-20T09:30Z
```

The first **converts the representation to UTC** while remaining `02:30Z`. The second **reassigns the UTC offset to the 09:30 clock time**, making the real moment `09:30Z`, 7 hours off from the original event.

| API | Preserves | Contract |
| --- | --- | --- |
| `OffsetDateTime.withOffsetSameInstant(offset)` | `Instant` | Local fields change by the offset difference |
| `OffsetDateTime.withOffsetSameLocal(offset)` | `LocalDateTime` | Instant changes when the new offset differs |
| `OffsetDateTime.toInstant()` | Real moment | Extracts the instant from the displayed offset |
| `Instant.atOffset(offset)` | Input instant | Creates a representation with a fixed offset |

**Do not use `withOffsetSameLocal(UTC)` to "normalize a timestamp to UTC"** unless the business logic genuinely wants to **reinterpret** the user's local clock as UTC. To normalize an instant, use `toInstant()` or `withOffsetSameInstant(ZoneOffset.UTC)`.

### Comparing `equals` and `isEqual`

`OffsetDateTime.equals(...)` checks both local date-time and offset. Two representations with different offsets may **not be `equals`** yet represent the **same instant**:

```java
OffsetDateTime a =
    OffsetDateTime.parse("2026-01-20T09:30:00+07:00");
OffsetDateTime b =
    OffsetDateTime.parse("2026-01-20T02:30:00Z");

boolean fullRepresentationEqual = a.equals(b);  // false
boolean timelineEqual = a.isEqual(b);           // true
```

For `ZonedDateTime`, the same rule applies: `equals` checks local date-time, offset, and zone; `isEqual` or `toInstant().equals(...)` checks the real point in time.

When testing `withZoneSameInstant`, compare `Instant`. When testing the goal of preserving local time, compare `toLocalDateTime()` **and test gaps/overlaps separately**, rather than just comparing formatted strings.

## 6. Converting `OffsetDateTime` to a region **ZoneId**

If you receive an API timestamp with an offset and need to place it into an IANA zone, Java also offers:

```java
OffsetDateTime input =
    OffsetDateTime.parse("2026-01-20T09:30:00+07:00");

ZonedDateTime targetSameInstant =
    input.atZoneSameInstant(ZoneId.of("Europe/Paris"));

ZonedDateTime targetSimilarLocal =
    input.atZoneSimilarLocal(ZoneId.of("Europe/Paris"));
```

For 2026-01-20:

- `atZoneSameInstant(paris)` → `2026-01-20T03:30+01:00[Europe/Paris]`.
- `atZoneSimilarLocal(paris)` → `2026-01-20T09:30+01:00[Europe/Paris]` if the local time is valid.

The second method's name **is `SimilarLocal`**, not `SameLocal`; it tries to keep local fields per `ZonedDateTime.ofLocal(...)` rules because DST may prevent preserving them identically.

If an `OffsetDateTime`'s original offset matches **one of the valid offsets at the target zone's local time** during an overlap, `atZoneSimilarLocal` **prefers the original offset**. This can determine the earlier/later occurrence of a repeated time. If the original offset is invalid for the new local time, the resolver picks an appropriate offset under the `ofLocal` contract.

**Be careful with `toZonedDateTime()`:** when called on `OffsetDateTime`, it creates a `ZonedDateTime` whose ZoneId is **the fixed offset itself**, not automatically inferring a region like `Europe/Paris`. To get a specific region, use `atZoneSameInstant(region)`/`atZoneSimilarLocal(region)` according to business intent.

## 7. DST: why doesn't `withZoneSameLocal` guarantee keeping local time 100%?

A region `ZoneId` has **offset-changing rules**. At DST transitions, every `LocalDateTime` can have:

| State | `getValidOffsets(local)` | Meaning |
| --- | --- | --- |
| Normal | 1 offset | One local time maps to exactly one instant |
| **Gap** | 0 offsets | Wall-clock time **does not exist** |
| **Overlap** | 2 offsets | Same local time occurs **twice** |

`ZoneRules.getValidOffsets(local)` helps distinguish these cases. For a known `Instant`, `ZoneRules.getOffset(instant)` determines one offset; there is no ambiguity like when starting from `LocalDateTime`.

### 7.1. Gap in New York: 02:30 does not exist

In `America/New_York`, on `2024-03-10` clocks jumped from near 02:00 to 03:00. The local time `2024-03-10T02:30` falls in a gap:

```java
ZoneId ny = ZoneId.of("America/New_York");
LocalDateTime missing = LocalDateTime.of(2024, 3, 10, 2, 30);

List<ZoneOffset> offsets = ny.getRules().getValidOffsets(missing);
// [].
```

Suppose a user selected local time `02:30` in Vietnam before moving the appointment to New York:

```java
ZonedDateTime source = ZonedDateTime.of(
    missing, ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime result = source.withZoneSameLocal(ny);
// 2024-03-10T03:30-04:00[America/New_York].
```

**Notable point:** the request to "keep 02:30 on New York's clock" is **impossible** on that day. Under the default resolver, Java shifts the local time **forward by the gap duration** (one hour in this example), yielding `03:30`.

If calling:

```java
ZonedDateTime sameEvent = source.withZoneSameInstant(ny);
// 2024-03-09T14:30-05:00[America/New_York].
```

It keeps **the instant of 02:30 in Vietnam** and simply finds the corresponding New York local time, without needing to resolve New York's missing `02:30`. Because it starts from a valid instant, `withZoneSameInstant` avoids the gap/overlap ambiguity of local input.

**API consequence:** do not tell users they booked exactly `02:30` in the target zone if the backend automatically shifted it to `03:30`. You can **reject** the input or announce the auto-shift policy and record the resolved time.

### 7.2. Overlap: 01:30 has two instants

In New York on `2024-11-03`, clocks fell back from DST to standard time. `2024-11-03T01:30` occurred twice:

```java
LocalDateTime overlap = LocalDateTime.of(2024, 11, 3, 1, 30);
List<ZoneOffset> valid = ny.getRules().getValidOffsets(overlap);
// [-04:00, -05:00].
```

Two ways to resolve:

```java
ZonedDateTime earlier = overlap.atZone(ny);
// 2024-11-03T01:30-04:00[America/New_York].

ZonedDateTime later = earlier.withLaterOffsetAtOverlap();
// 2024-11-03T01:30-05:00[America/New_York].
```

Same **01:30 local**, but:

- `earlier.toInstant()` = `2024-11-03T05:30:00Z`.
- `later.toInstant()` = `2024-11-03T06:30:00Z`.
- The two instants are **60 real minutes** apart.

You can explicitly call `withEarlierOffsetAtOverlap()` or `withLaterOffsetAtOverlap()` when business logic has a policy for the two passes. For booking apps, if user intent cannot be deduced automatically, ask them to select the **offset/occurrence of 01:30** rather than picking the default silently.

### 7.3. `withZoneSameLocal` and preferred offset

Under the hood, `withZoneSameLocal` uses logic equivalent to `ZonedDateTime.ofLocal(localDateTime, targetZone, preferredOffset)`, with the old offset as the **preferred candidate**:

- If the local date-time is **uniquely valid**, the target zone's valid offset is used.
- If in an **overlap** and the old offset is **still valid** in the new zone, it can **retain the old offset**; otherwise, the resolver picks the earlier offset per rules.
- If in a **gap**, it shifts the local time **forward by the gap duration**, using the post-transition offset.
- If changing to the same zone already present, there is no reason to alter the instant or local fields (the same object may be returned).

For `OffsetDateTime.atZoneSimilarLocal`, the `OffsetDateTime`'s own offset is also used as the **preferred offset** when compatible with the target zone.

Example demonstrating retaining the later offset during an overlap:

```java
OffsetDateTime chosenLater =
    OffsetDateTime.parse("2024-11-03T01:30:00-05:00");

ZonedDateTime result =
    chosenLater.atZoneSimilarLocal(ZoneId.of("America/New_York"));
// 2024-11-03T01:30-05:00[America/New_York].
```

Here `-05:00` is a valid offset at `01:30`, so the resolver does not switch back to `-04:00`. Still, this is not a mechanism for validating an ambiguous choice at an API boundary: when accepting new bookings, **verify both local time and valid offset** per business policy.

## 8. When you need to **forbid** automatic adjustment or offset guessing

A ticketing system, financial transaction, or work schedule may require **strict validation**:

1. Receive `LocalDateTime` and target `ZoneId`.
2. Call `zone.getRules().getValidOffsets(local)`.
3. If 0 offsets: reject the non-existent time or ask the user to choose another time.
4. If 2 offsets: ask the user to choose a permitted offset or apply a published "first/second pass" policy.
5. If exactly 1 offset: use `ZonedDateTime.ofStrict(local, offset, zone)`.
6. Only then determine `Instant` to store/schedule.

An illustrative function accepting only **unambiguous** times:

```java
static ZonedDateTime resolveStrict(LocalDateTime local, ZoneId zone) {
    List<ZoneOffset> valid = zone.getRules().getValidOffsets(local);
    if (valid.size() != 1) {
        throw new IllegalArgumentException(
            "Local time is missing or ambiguous");
    }
    return ZonedDateTime.ofStrict(local, valid.get(0), zone);
}
```

This method uses `java.time.*` and `java.util.*`, and is an example placed inside a class, not a standalone program. It rejects both gaps and overlaps; if business rules allow overlaps, add a `selectedOffset` parameter and validate before `ofStrict`.

If moving a schedule to another zone and *strictly requiring the exact local clock time to stay unchanged*, **check validity before switching**, instead of calling `withZoneSameLocal` and silently using a shifted result.

### Why is `ZoneRules.getOffset(LocalDateTime)` not enough?

When the input is a `LocalDateTime`, there may be 0 or 2 offsets. `getOffset(local)` returns a **best-fit offset per default policy**, without proving the local time is unique or even exists. To validate user-entered data, use `getValidOffsets(local)` and/or `getTransition(local)`.

## 9. Choosing the conversion according to business requirements

| Scenario | Correct initial action | Why |
| --- | --- | --- |
| Transaction occurred at 02:30Z, Paris customer wants local time | `instant.atZone(paris)` or `zoned.withZoneSameInstant(paris)` | Keeps the event, only changes display |
| System logs for cross-region auditing | Store `Instant`, convert zone for display | Real moment must not change when picking display timezone |
| Grouping events by user's **local date** | `instant.atZone(userZone).toLocalDate()` | Local date can differ from UTC date |
| Meeting moves venue yet still runs at 09:30 at new place | Combine local 09:30 + new `ZoneId` and **resolve DST with policy** | Real moment changes per new zone's offset |
| Recurring schedule "Monday 09:30 in New York" | Store `LocalTime`, calendar rule, `ZoneId`; resolve each occurrence | Cannot add a fixed number of seconds across DST |
| SLA of exactly 24 hours after an event | `Instant.plus(Duration.ofHours(24))` | Measures elapsed time, not calendar days |
| "Same time tomorrow" at one location | Local calendar arithmetic with DST policy | A local day can be 23 or 25 hours |
| Client only sends zoneless `LocalDateTime` | Require zone or contract rule | Cannot infer a unique instant |
| API receives offset timestamp and needs to view in IANA zone | `OffsetDateTime.atZoneSameInstant(zone)` | Original offset already determined the instant |
| API receives offset timestamp and must **reassign** wall clock to new zone | `atZoneSimilarLocal(zone)` + gap/overlap validation | Tries to keep local time, must specify resolution policy |

### Changing display zone must not turn into editing the event

In code reviews, method names like `convertTimeZone` or `toLocal` are often ambiguous. Name them after the **invariant to preserve**:

- `displayInstantAtZone(instant, viewerZone)`.
- `moveLocalAppointmentToZone(localDateTime, targetZone, policy)`.
- `resolveScheduledLocalTime(localDateTime, zoneId, selectedOffset)`.

Semantics live in the contract, not in seeing the word "zone" in an API name. If only the viewer's location changes, no operation should alter the stored timestamp.

## 10. API and storage design: preserving input intent

### 10.1. Past events: underlying data is `Instant`

ISO payload with explicit offset:

```json
{
  "eventId": "evt-42",
  "occurredAt": "2026-01-20T02:30:00Z"
}
```

To display for someone in Paris, return or compute `2026-01-20T03:30:00+01:00` from **the same instant**. Never overwrite `occurredAt` with a different instant just because a client chose a new display zone.

If the input is `2026-01-20T09:30:00+07:00`, parse `OffsetDateTime` then extract `toInstant()`; same `02:30Z` anchor. If needed for original documentation, store the **input offset/string separately** per audit policy; `Instant` does not retain the original display zone/offset.

### 10.2. Planned schedules: store `LocalDateTime + ZoneId`

Location-based scheduling payload:

```json
{
  "localStart": "2026-01-20T09:30:00",
  "timeZoneId": "Europe/Paris"
}
```

The backend must resolve under Paris rules on that date, handle gaps/overlaps explicitly, and store `Instant` once finalized. For future appointments subject to tzdb updates, the application should decide whether to **keep the confirmed instant** or **keep the local intent** when zone rules change.

Different data needs may require different fields:

- `createdAt`/`confirmedAt`: `Instant`.
- `plannedLocalStart`: `LocalDateTime`.
- `plannedTimeZoneId`: IANA zone string, e.g., `Europe/Paris`.
- `resolvedStartAt`: `Instant` after confirmation.
- `chosenOffset`: store separately only if needed to distinguish overlaps/audit or replay exact selection.

Do not use one ambiguous `TIMESTAMP` column for all three meanings. PostgreSQL `timestamptz` represents a real moment but **does not store the original IANA region name**; to recover the chosen schedule region, store the zone ID in a separate field. Specific JDBC/ORM/DB mapping behavior must be verified against the real implementation.

### 10.3. Do not infer timezone from `ZoneOffset`

`+01:00` is not synonymous with `Europe/Paris` because that offset can belong to many regions; Paris can also be `+02:00` in summer. `OffsetDateTime` is insufficient to model recurring appointments under IANA rules.

If a user requests "09:30 in Paris", store region `Europe/Paris`. If a user only sends `09:30+01:00`, you know an instant when a date is present, but **you do not know the geographic location or future rules with certainty**.

## 11. `plusDays`, `Duration`, and keeping wall-clock time

Beyond zone switching, a common source of bugs is using timeline addition when business logic wants to keep the local clock time.

| Requirement | Usually appropriate operation |
| --- | --- |
| Next 24 real hours | `instant.plus(Duration.ofHours(24))` |
| Same local time tomorrow | `zoned.plusDays(1)` with DST policy |
| Meeting every Monday at 09:30 | Calendar rules using `LocalDate/LocalTime/ZoneId`, resolved per occurrence |
| Real elapsed length between two points | `Duration.between(a.toInstant(), b.toInstant())` |
| Span by calendar days/months/years | `Period` or calendar operations |

With DST, a day in New York can be 23 or 25 real hours long. `ZonedDateTime.plusDays(1)` operates on the **local timeline** and resolves the offset per rules; whereas adding `Duration.ofDays(1)` on the instant timeline is **24 real hours**. The two results differing does not mean one is wrong; the question is **which invariant the business logic requires**.

## 12. Testing the right invariants without OS dependence

Do not just check string output after a timezone conversion. Tests should assert specific **invariants**:

```java
ZonedDateTime original = /* a datetime that already has a zone */;
ZoneId target = ZoneId.of("Europe/Paris");

ZonedDateTime view = original.withZoneSameInstant(target);
if (!original.toInstant().equals(view.toInstant())) {
    throw new AssertionError("Instant changed");
}
```

This is an illustrative snippet: replace the comment with a real `ZonedDateTime` before running.

For same-local at a **valid time**:

```java
ZonedDateTime moved = original.withZoneSameLocal(target);
boolean localKept =
    original.toLocalDateTime().equals(moved.toLocalDateTime());
```

However, if the target local time falls in a gap, `localKept` can validly be `false`. Do not test `withZoneSameLocal` by asserting local time is preserved **for every zone and every date**; instead test the business decision during gaps/overlaps.

### Test cases to include

- Vietnam → Paris conversion in winter and summer (Paris offset differs).
- Conversion to a negative UTC zone to test **that the date can shift backward**.
- Keeping instant across same/different zones and comparing `toInstant()`.
- Keeping valid local time and comparing `toLocalDateTime()`.
- Gap in `America/New_York` `2024-03-10T02:30`: **no valid offsets**, same-local shifts to 03:30 per resolver.
- Overlap `2024-11-03T01:30`: two offsets `-04:00`, `-05:00`; both are local 01:30 yet one hour apart in instant.
- Preserving preferred offset when `atZoneSimilarLocal` encounters an overlap and the original offset is still valid.
- `OffsetDateTime.withOffsetSameInstant` vs `withOffsetSameLocal`.
- Invalid zone ID/offset inputs and null fields; clear error responses.
- `Clock.fixed(...)` sources in tests involving current time, instead of relying on CI machine date/time.
- For DB/API, round-tripping timestamps with different offsets yet the same instant; define precision before using `equals`.
- When changing UI display zone, **the stored moment does not change** and event ordering remains by instant.
- For recurring schedules, cases before/after DST by local clock.
- If relying on environment-specific tzdb versions, test with known data/config and define an update policy.

## 13. Complete Java program and real run output

Create file **`ZoneConversionSemanticsDemo.java`**. The program uses APIs available since Java 8 and runs on JDK 17+; no external libraries required. It tests both conversions, `OffsetDateTime`, gap/overlap, and preferred offset in overlap. The `check(...)` calls throw `AssertionError` if invariants fail.

```java
import java.time.*;
import java.util.*;

public class ZoneConversionSemanticsDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");
        ZoneId paris = ZoneId.of("Europe/Paris");
        ZoneId ny = ZoneId.of("America/New_York");
        Instant event = Instant.parse("2026-01-20T02:30:00Z");

        ZonedDateTime source = event.atZone(vietnam);
        ZonedDateTime sameInstant = source.withZoneSameInstant(paris);
        ZonedDateTime sameLocal = source.withZoneSameLocal(paris);

        check(source.toInstant().equals(sameInstant.toInstant()),
                "same-instant changed the instant");
        check(source.toLocalDateTime().equals(sameLocal.toLocalDateTime()),
                "same-local changed a valid local date-time");
        check(!source.toInstant().equals(sameLocal.toInstant()),
                "same-local should represent another instant");

        System.out.println("source VN: " + source);
        System.out.println("Paris same instant: " + sameInstant);
        System.out.println("Paris same local: " + sameLocal);
        System.out.println("preserved instant: " +
                source.toInstant().equals(sameInstant.toInstant()));
        System.out.println("preserved local: " +
                source.toLocalDateTime().equals(sameLocal.toLocalDateTime()));
        System.out.println("same-local instant: " + sameLocal.toInstant());
        System.out.println("instant difference hours: " +
                Duration.between(source.toInstant(), sameLocal.toInstant())
                        .toHours());

        OffsetDateTime offsetView = source.toOffsetDateTime();
        OffsetDateTime offsetSameInstant =
                offsetView.withOffsetSameInstant(ZoneOffset.UTC);
        OffsetDateTime offsetSameLocal =
                offsetView.withOffsetSameLocal(ZoneOffset.UTC);
        System.out.println("offset same instant: " + offsetSameInstant);
        System.out.println("offset same local: " + offsetSameLocal);
        System.out.println("offset instant preserved: " +
                offsetView.toInstant().equals(offsetSameInstant.toInstant()));

        LocalDateTime missing = LocalDateTime.of(2024, 3, 10, 2, 30);
        ZonedDateTime missingFromVn = ZonedDateTime.of(missing, vietnam);
        ZonedDateTime adjusted = missingFromVn.withZoneSameLocal(ny);
        ZonedDateTime displaySameEvent =
                missingFromVn.withZoneSameInstant(ny);

        System.out.println("NY gap offsets: " +
                ny.getRules().getValidOffsets(missing));
        System.out.println("gap same local adjusted: " + adjusted);
        System.out.println("gap same instant: " + displaySameEvent);
        System.out.println("gap local identical: " +
                missing.equals(adjusted.toLocalDateTime()));

        LocalDateTime ambiguous = LocalDateTime.of(2024, 11, 3, 1, 30);
        ZonedDateTime early = ambiguous.atZone(ny);
        ZonedDateTime late = early.withLaterOffsetAtOverlap();
        System.out.println("NY overlap offsets: " +
                ny.getRules().getValidOffsets(ambiguous));
        System.out.println("NY overlap earlier: " + early);
        System.out.println("NY overlap later: " + late);
        System.out.println("overlap instant gap minutes: " +
                Duration.between(early.toInstant(), late.toInstant())
                        .toMinutes());

        OffsetDateTime chosenLater =
                OffsetDateTime.parse("2024-11-03T01:30:00-05:00");
        System.out.println("similar local preferred offset: " +
                chosenLater.atZoneSimilarLocal(ny));
        System.out.println("same instant conversion: " +
                chosenLater.atZoneSameInstant(ny));

        check(ny.getRules().getValidOffsets(missing).isEmpty(),
                "DST gap should have no valid offsets");
        check(ny.getRules().getValidOffsets(ambiguous).size() == 2,
                "DST overlap should have two valid offsets");
        check(adjusted.toLocalTime().equals(LocalTime.of(3, 30)),
                "gap adjustment");
        check(Duration.between(early.toInstant(), late.toInstant())
                .equals(Duration.ofHours(1)), "overlap difference");
        System.out.println("all checks passed");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ZoneConversionSemanticsDemo.java
java ZoneConversionSemanticsDemo
```

Verified standard output:

```text
source VN: 2026-01-20T09:30+07:00[Asia/Ho_Chi_Minh]
Paris same instant: 2026-01-20T03:30+01:00[Europe/Paris]
Paris same local: 2026-01-20T09:30+01:00[Europe/Paris]
preserved instant: true
preserved local: true
same-local instant: 2026-01-20T08:30:00Z
instant difference hours: 6
offset same instant: 2026-01-20T02:30Z
offset same local: 2026-01-20T09:30Z
offset instant preserved: true
NY gap offsets: []
gap same local adjusted: 2024-03-10T03:30-04:00[America/New_York]
gap same instant: 2024-03-09T14:30-05:00[America/New_York]
gap local identical: false
NY overlap offsets: [-04:00, -05:00]
NY overlap earlier: 2024-11-03T01:30-04:00[America/New_York]
NY overlap later: 2024-11-03T01:30-05:00[America/New_York]
overlap instant gap minutes: 60
similar local preferred offset: 2024-11-03T01:30-05:00[America/New_York]
same instant conversion: 2024-11-03T01:30-05:00[America/New_York]
all checks passed
```

### Interpreting easily confused results

1. **VN → Paris same instant:** 09:30 Vietnam corresponds to 03:30 Paris, still `02:30Z`.
2. **VN → Paris same local:** both show 09:30 on the clock, but the new moment is `08:30Z`, 6 hours later.
3. **UTC offset:** `withOffsetSameInstant(UTC)` produces `02:30Z`; `withOffsetSameLocal(UTC)` produces `09:30Z`.
4. **Gap:** 02:30 on 2024-03-10 in New York does not exist, so `withZoneSameLocal` returns 03:30; `withZoneSameInstant` from Vietnam's instant is 2024-03-09 at 14:30 New York.
5. **Overlap:** 01:30 in New York has `-04:00` and `-05:00`, two moments 60 minutes apart.
6. **Preferred offset:** `OffsetDateTime` 01:30-05:00 converted to New York with `atZoneSimilarLocal` keeps `-05:00` because it is valid within the overlap.
7. **Assertion:** the program prints `all checks passed` only when all invariant and DST checks succeed.

The DST examples above use timezone rules for New York in 2024; Java retrieves rules from the tzdb supplied by the JDK. For applications requiring legal historical reproducibility when tzdb may change, specify the rule version and corresponding audit policy.

## 14. Common mistakes and how to handle them

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Using `withZoneSameLocal` to change an event's display timezone | Changes the transaction/event instant | `withZoneSameInstant` |
| Using `withZoneSameInstant` to keep 09:30 when moving venue | Wall-clock time in new region shifts | Local date-time + `ZoneId` + resolution policy |
| Thinking `withZoneSameLocal` guarantees local time never changes across DST | Gaps have no valid time; Java shifts forward | Check `getValidOffsets`, announce/reject per policy |
| Comparing only `toString()` to prove same instant | Strings may differ in zone/offset despite same moment | Compare `toInstant()` |
| Comparing only `equals` between two `ZonedDateTime`s in different zones | `equals` checks zone/local fields, not just the moment | `isEqual`/`toInstant` |
| Using `withOffsetSameLocal(UTC)` to normalize API UTC timestamps | Assigns UTC to wall-clock time, corrupting the instant | `toInstant` or `withOffsetSameInstant(UTC)` |
| Thinking `OffsetDateTime` contains a region name | It only has an offset, no IANA ZoneId | Store `ZoneId` separately if needed |
| Calling `OffsetDateTime.toZonedDateTime` and thinking Java picks Paris | It uses the fixed offset as the ZoneId | `atZoneSameInstant(paris)` |
| Not distinguishing `atZoneSameInstant` and `atZoneSimilarLocal` | Converts timestamp to the wrong moment | Choose invariant per business logic |
| Assuming New York's offset is always -05:00 | Summer DST uses -04:00 | Look up `ZoneRules` at the specific moment/date |
| Not handling 01:30 occurring twice in an overlap | May commit the wrong one of the two instants | Explicitly pick earlier/later offset/pass |
| Calling `getOffset(local)` to verify unambiguity | May return a preferred offset even in gap/overlap | `getValidOffsets(local)` and strict policy |
| Using `Duration.ofDays(1)` for "same time tomorrow" | May be off by 1 hour across DST | Local calendar operation and resolve |
| Thinking every local day is exactly 24 hours | Gaps/overlaps make 23/25-hour days | Compute boundaries by zone |
| Storing `LocalDateTime` as an absolute timestamp | No offset/zone, instant unknown | `Instant` or ISO offset-aware |
| Storing only instant for recurring local schedules | Loses desired wall-clock rule | LocalDate/LocalTime + ZoneId + recurrence |
| Using server default timezone as user's zone | Deploying to another region changes results | Accept ZoneId from domain/user config |
| Comparing timestamp strings with different offsets lexicographically | String order does not reflect timeline order | Parse `Instant` and compare |
| Converting times before handling DB precision | May lose nanos and break object equality tests | Standardize precision, integration test |
| Hardcoding subtracting 7/8 hours in code | DST and region rules can change | Use `java.time`, ZoneId/ZoneRules |
| Keeping a preferred offset that is invalid in the new region | Violates local time rules | `ofStrict` or valid resolver |
| Assuming all committed schedules must recalculate when tzdb changes | May shift already-confirmed instants | Define source of truth & policy explicitly |

## 15. Practice exercises with solutions

### Exercise 1 — Displaying the same event

An order is created at `2026-01-20T02:30:00Z`. Users in Vietnam and Paris must see two different times. Should two `Instant` values be created in the database?

**Answer:** No. Store one `Instant`. Each UI calls `instant.atZone(userZone)` or `withZoneSameInstant(zone)` for display. Vietnam time is 09:30, Paris winter time is 03:30, yet the real moment is identical.

### Exercise 2 — Moving a 09:30 meeting to Paris

A meeting planned for `2026-01-20T09:30+07:00[Asia/Ho_Chi_Minh]` has its **venue moved** to Paris, with the requirement "still at 09:30 local time." Which conversion makes sense?

**Answer:** Keep the local date-time and resolve in `Europe/Paris`; `withZoneSameLocal(paris)` can be used if the resolver is acceptable. On that date, 09:30 Paris is `08:30Z`, no longer `02:30Z`. For critical schedule data, validate DST before committing.

### Exercise 3 — Keep instant or keep local?

`2026-01-20T09:30+07:00` converted to UTC via `withOffsetSameInstant(UTC)` yields what? Via `withOffsetSameLocal(UTC)` yields what?

**Answer:** Same instant → `2026-01-20T02:30Z`; same local → `2026-01-20T09:30Z`. The two results are 7 hours apart.

### Exercise 4 — Gap in New York

Someone requests a schedule at exactly `2024-03-10T02:30` in New York. Can `withZoneSameLocal(ny)` keep 02:30 unchanged?

**Answer:** No. That time does not exist. Under the default resolver, it shifts forward to `03:30-04:00`. If business rules forbid auto-shifting, inspect `getValidOffsets(local)` and reject.

### Exercise 5 — Two choices in an overlap

What two offsets does `2024-11-03T01:30` in New York have, and how far apart are they?

**Answer:** `-04:00` and `-05:00`. The two corresponding instants are `05:30Z` and `06:30Z`, 60 minutes apart. You can choose via `withEarlierOffsetAtOverlap`/`withLaterOffsetAtOverlap` or a strict policy.

### Exercise 6 — Using `atZoneSimilarLocal`

An `OffsetDateTime` `2024-11-03T01:30-05:00` is converted to `America/New_York` via `atZoneSimilarLocal`. Which offset is chosen?

**Answer:** `-05:00`, because it is a valid offset within the overlap and is preferred from the original value. There is no reason to switch back to `-04:00`.

### Exercise 7 — Local date differs from UTC

An event is `2026-01-20T00:30Z`. What is the date and time in New York?

**Answer:** `2026-01-19T19:30-05:00`. Convert via `instant.atZone(ZoneId.of("America/New_York"))`; preserves the instant, while the local date steps back one day.

### Exercise 8 — Recurring schedule across DST

A class in New York starts at 09:00 every Monday. Can you store one instant and repeatedly add exactly 168 hours for each session?

**Answer:** No, if the requirement is **09:00 on New York's clock** every time. Store the calendar rule + `LocalTime 09:00` + `ZoneId`, and resolve each date with a DST policy.

### Exercise 9 — Testing invariants

Which field should each of the two `ZonedDateTime` methods be tested against?

**Answer:** `withZoneSameInstant` → compare `toInstant()` before and after. `withZoneSameLocal` → compare `toLocalDateTime()` **at valid times**, while separately testing gaps/overlaps to accept or reject per business logic.

### Exercise 10 — Offset only, missing region

An API receives `2026-01-20T09:30:00+07:00`; can you conclude with certainty that the zone is `Asia/Ho_Chi_Minh`?

**Answer:** No. Offset +07:00 can belong to multiple regions. If you need a region time zone to compute future schedules, the API must accept `ZoneId` separately.

## 16. Code review checklist

- [ ] Clearly stated whether the requirement is **keep same Instant** or **keep same LocalDateTime**?
- [ ] For events, logs, transactions, SLAs: prioritize the instant invariant when switching zones?
- [ ] For appointments/recurring schedules: preserve local intent + region and resolve properly per DST?
- [ ] Use `withZoneSameInstant` instead of `withZoneSameLocal` for UI-only zone changes?
- [ ] If using `withZoneSameLocal`, is the gap/overlap policy defined?
- [ ] When a missing time is entered, is it rejected or is the shifted time announced?
- [ ] When a time is repeated, is the offset/pass of 01:30 chosen per business logic?
- [ ] Check `getValidOffsets` instead of guessing the offset of a local time?
- [ ] Distinguished `OffsetDateTime.withOffsetSameInstant`/`withOffsetSameLocal`?
- [ ] When going from `OffsetDateTime` to a region, chosen `atZoneSameInstant`/`atZoneSimilarLocal` properly?
- [ ] Understood that `OffsetDateTime.toZonedDateTime()` only retains a fixed-offset zone?
- [ ] Absolute timestamp APIs carry explicit offsets (ISO), local schedules carry IANA ZoneId?
- [ ] DB schema preserves instant and/or local schedule per exact intent?
- [ ] No reliance on the default timezone of the server, driver, or UI?
- [ ] Points near midnight tested across multiple positive/negative UTC regions?
- [ ] Tested winter/summer of DST regions, recurring schedules, and 23/25-hour days?
- [ ] Compare `Instant` when checking "same point in time"; not just string comparison or full `equals`?
- [ ] Tests use fixed dates and ZoneIds, with a tzdb update policy?
- [ ] Example/prod code avoids obsolete APIs; standard `java.time` is supported?

**Key takeaway:** when switching zones, **`withZoneSameInstant` preserves the same event**, whereas **`withZoneSameLocal` tries to preserve the same local wall-clock time** and can **change the instant**; additionally, a DST gap can force the local time to adjust. Do not pick a method based on a generic "convert timezone" name; choose based on the **business invariant that must be preserved**.

### Official documentation still maintained

- [`ZonedDateTime` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): `withZoneSameInstant`, `withZoneSameLocal`, `ofLocal`, `ofStrict`, `withEarlierOffsetAtOverlap`/`withLaterOffsetAtOverlap`.
- [`OffsetDateTime` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html): `withOffsetSameInstant`, `withOffsetSameLocal`, `atZoneSameInstant`, `atZoneSimilarLocal`.
- [`ZoneRules` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html): `getValidOffsets(LocalDateTime)`, gap/overlap, and offset by instant.
- [`Instant` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): timeline and `atZone(ZoneId)`.
- [`ZoneId` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html): region IDs and offset rules.
- [`Duration` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html): measuring duration between two instants.

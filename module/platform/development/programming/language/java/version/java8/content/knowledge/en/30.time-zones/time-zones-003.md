# ZoneRules and ZoneOffsetTransition: Understanding Time-Zone Rules in Java

**`ZoneRules`** and **`ZoneOffsetTransition`** belong to the `java.time.zone` package in the Java Date and Time API introduced by JSR 310 in **Java 8**. They remain the standard API for answering two hard questions that a fixed UTC offset cannot solve:

- **At a known `Instant`, what UTC offset does a time-zone region have?**
- **At a local wall-clock time (`LocalDateTime`), how many valid offsets exist?** That time may occur **once**, **not at all** (*gap*), or **twice** (*overlap*) because clocks change according to regional regulations.

When scheduling appointments, accepting user timestamps, calculating cross-border meeting times, or checking operational hours across DST seasons, these two classes help determine the **actual rules of the region** and the **policy for handling non-existent/ambiguous times**.

This lesson presents the mechanics, API tables, runnable Java 17+ programs, deterministic stdout verified against TZDB data, common pitfalls, and how to design a local-time resolver that does not silently corrupt schedules. The core APIs have existed since Java 8 and are still used today; `java.util.TimeZone`/`Calendar` are not used as the primary model.

## 1. Three data types not to confuse

| Type | What does it represent? | Enough data to determine a unique moment? |
| --- | --- | --- |
| `Instant` | A specific point on the UTC timeline | **Yes**, is itself a moment |
| `LocalDateTime` | Date and wall-clock time, **without zone/offset** | **No** |
| `ZoneOffset` | UTC offset, e.g., `-05:00` or `+07:00` | Offset only, **no date or time** |
| `ZoneId` | Region identifier such as `America/New_York` | Must be combined with date/time or Instant |
| `ZonedDateTime` | Date-time + region + resolved offset | **Yes**, once resolved |
| `OffsetDateTime` | Date-time + a specific offset | **Yes**, but does not retain region rules |

`ZoneOffset.ofHours(7)` describes an exact `+07:00` offset. It does not guarantee that a territory used this offset throughout all of history. Conversely, `ZoneId.of("Asia/Ho_Chi_Minh")` is a **region ID**; `zone.getRules()` provides the time-dependent rules effective for that region.

`LocalDateTime.of(2024,11,3,1,30)` is a **calendrically valid** date-time value, but in New York it falls in the period when clocks fall back. Therefore, there is no single `Instant` unless an appropriate offset is chosen. This is why `ZoneRules` exists.

## 2. What is `ZoneRules` and where does it come from?

`ZoneRules` represents **the rules governing how a zone's offset varies over time**, including historical changes and algorithmic rules to project future offset transitions if provider data includes them. A rule set can contain:
- Standard offset and actual offset by `Instant`.
- Specific offset transitions, represented by `ZoneOffsetTransition`.
- Transition generation rules for years beyond the explicitly defined history, using `ZoneOffsetTransitionRule`.
- Information to determine whether a `LocalDateTime` has **0, 1, or multiple valid offsets**.

Standard way to retrieve it:

```java
ZoneId zone = ZoneId.of("America/New_York");
ZoneRules rules = zone.getRules();
```

This snippet belongs inside a method with `java.time.ZoneId` and `java.time.zone.ZoneRules` imported.

**`ZoneRules` is not `ZoneId`.** `ZoneId` is the zone name that applications store and pass around; `ZoneRules` is the rule dataset associated with that name. Rules are supplied via `ZoneRulesProvider`, typically backed by the time-zone data bundled with the JDK. They can change across TZDB versions or rule providers because local policies can change.

`ZoneRules` is an **immutable, thread-safe** class. You should not store a permanent snapshot copy of rules in a database in place of a region ID without an update strategy. Future DST laws are not eternal constants.

### `isFixedOffset()`

`rules.isFixedOffset()` returns true when the rule set **never changes offset across instants**. `ZoneOffset.ofHours(7).getRules().isFixedOffset()` returns true. Conversely, `America/New_York` has transitions and returns false.

**Do not infer from today's offset that a region has a fixed offset.** To know whether a rule set truly varies, query `isFixedOffset()`; note that regions may have historical offset changes even if they do not currently observe DST.

## 3. Two timelines and the origin of gaps/overlaps

A time zone connects two timelines:
- **Instant timeline**: the continuous sequence of real moments.
- **Local timeline**: the sequence of dates and times people see on local clocks.

Converting from an `Instant` to local time is **deterministic** under existing zone rules: at any specific moment, one offset applies. Hence `rules.getOffset(instant)` returns the corresponding offset.

The reverse direction **is not always deterministic**:

```text
Instant ── (ZoneRules) ──> LocalDateTime + ZoneOffset
                    one instant → one offset

LocalDateTime ── (ZoneRules) ──> [ZoneOffset]
                    can have 0, 1, or 2 offsets
```

Three typical states:

| State | Typical number of valid offsets | What happens? |
| --- | --- | --- |
| **Normal** | 1 | Local time occurs exactly once |
| **Gap** | 0 | Clock jumps **forward**; a stretch of local time never occurred |
| **Overlap** | 2 | Clock falls **back**; a stretch of local time occurs twice |

The `ZoneRules` documentation notes that theoretically there could be more complex situations with more than two offsets during unusual consecutive transitions; in practical time-zone data, it is typically 0/1/2. Therefore, when writing general logic, inspect the actual list size; if business rules only allow 1 or 2, handle unusual cases with an intentional error.

## 4. `ZoneRules` APIs to group by purpose

| Method | Parameter | Purpose |
| --- | --- | --- |
| `getOffset(Instant)` | Known moment | Get the actual offset active at that moment |
| `getOffset(LocalDateTime)` | Local clock | Get the *best-fit* offset, **does not prove uniqueness/validity** |
| `getValidOffsets(LocalDateTime)` | Local clock | Return list of valid offsets; empty in a gap |
| `getTransition(LocalDateTime)` | Local clock | Return `ZoneOffsetTransition` if inside a gap/overlap; normal → `null` |
| `isValidOffset(LocalDateTime, ZoneOffset)` | Local + specific offset | Check whether the offset is valid for that local time in this zone |
| `getStandardOffset(Instant)` | Known moment | **Standard** offset at that time |
| `getDaylightSavings(Instant)` | Known moment | Difference between actual offset and standard offset as a `Duration` |
| `isDaylightSavings(Instant)` | Known moment | Whether daylight saving time is in effect at that moment |
| `isFixedOffset()` | None | Whether the rule set has a fixed offset |
| `nextTransition(Instant)` | Point on timeline | Find the next offset transition, may be `null` |
| `previousTransition(Instant)` | Point on timeline | Find the previous offset transition, may be `null` |
| `getTransitions()` | None | List of **fully defined** transitions |
| `getTransitionRules()` | None | List of algorithmic rules for years beyond the explicit transition list |

**The most important method when receiving an appointment time from a user is `getValidOffsets`**, not merely `getOffset(localDateTime)`. The latter can return a "best-effort" offset inside a gap, even though that offset is **not valid for the queried local time**.

## 5. Reading the offset of an `Instant`: no ambiguity

Given a fixed `Instant` as input:

```java
ZoneId ny = ZoneId.of("America/New_York");
ZoneRules rules = ny.getRules();

ZoneOffset winter = rules.getOffset(
        Instant.parse("2024-01-15T12:00:00Z"));
ZoneOffset summer = rules.getOffset(
        Instant.parse("2024-07-15T12:00:00Z"));
```

Under New York's 2024 rules, `winter` equals `-05:00` and `summer` equals `-04:00`. There is no choosing between two offsets at **a known Instant**.

Do not take `LocalDateTime.now()` as the input for audit timestamp logic if the intent is the "real moment." Take `Instant.now(clock)`, then convert to the user's zone for display:

```java
Instant timestamp = Instant.parse("2024-07-15T12:00:00Z");
ZonedDateTime local = timestamp.atZone(ny);
// 2024-07-15T08:00-04:00[America/New_York]
```

`Instant` is also used to compare timeline order, measure elapsed time, and store transaction timestamps. `LocalDateTime` should be kept for requirements like "09:00 at a location" prior to resolving the zone and DST rules.

## 6. Standard offset and daylight saving time

`getStandardOffset(instant)` differs from `getOffset(instant)`. The **standard** offset is the region's baseline time at that instant; the actual offset may add a daylight saving adjustment (*daylight saving time*). `getDaylightSavings` returns a `Duration` representing this difference; do not assume every region is always +1 hour.

In the 2024 New York example:
- Winter: actual offset `-05:00`, standard `-05:00`, daylight savings `PT0S`.
- Summer: actual offset `-04:00`, standard `-05:00`, daylight savings `PT1H`.
- `isDaylightSavings(summerInstant)` returns true.

Do not deduce DST by seeing which offset "looks larger" or subtracting a country-hardcoded offset from the current offset. Use the APIs on `ZoneRules` at **the Instant of interest**. Historically, regions have shifted their **standard offset** as well without solely switching DST, and transition lengths are not required to be one hour.

## 7. Complete program: reading `ZoneRules` in winter/summer

Create `ZoneRulesLookupDemo.java`:

```java
import java.time.*;
import java.time.zone.ZoneRules;

public class ZoneRulesLookupDemo {
    public static void main(String[] args) {
        ZoneId ny = ZoneId.of("America/New_York");
        ZoneRules r = ny.getRules();

        Instant winter = Instant.parse(
                "2024-01-15T12:00:00Z");
        Instant summer = Instant.parse(
                "2024-07-15T12:00:00Z");
        LocalDateTime normal = LocalDateTime.of(
                2024, 2, 1, 12, 0);

        System.out.println("zone = " + ny);
        System.out.println("fixed = " + r.isFixedOffset());
        System.out.println("winter offset = " + r.getOffset(winter));
        System.out.println("summer offset = " + r.getOffset(summer));
        System.out.println("winter standard = " +
                r.getStandardOffset(winter));
        System.out.println("summer standard = " +
                r.getStandardOffset(summer));
        System.out.println("winter savings = " +
                r.getDaylightSavings(winter));
        System.out.println("summer savings = " +
                r.getDaylightSavings(summer));
        System.out.println("summer DST = " +
                r.isDaylightSavings(summer));
        System.out.println("normal valid offsets = " +
                r.getValidOffsets(normal));
        System.out.println("normal transition = " +
                r.getTransition(normal));

        ZoneRules fixed = ZoneOffset.ofHours(7).getRules();
        System.out.println("UTC+7 fixed = " + fixed.isFixedOffset());
        System.out.println("UTC+7 offset = " +
                fixed.getOffset(winter));
    }
}
```

```bash
javac -encoding UTF-8 ZoneRulesLookupDemo.java
java ZoneRulesLookupDemo
```

```text
zone = America/New_York
fixed = false
winter offset = -05:00
summer offset = -04:00
winter standard = -05:00
summer standard = -05:00
winter savings = PT0S
summer savings = PT1H
summer DST = true
normal valid offsets = [-05:00]
normal transition = null
UTC+7 fixed = true
UTC+7 offset = +07:00
```

The lines **normal valid offsets = [-05:00]** and **normal transition = null** illustrate a date-time outside a transition window. `ZoneOffset.ofHours(7)` creates a fixed offset; it is not a replacement for `ZoneId.of("Asia/Ho_Chi_Minh")` in data that requires regional history/rules.

All inputs in the example are fixed so they do not depend on the system timezone; the execution output was verified on JDK 24 with 2024 New York zone data. IANA/TZDB data can change when authorities revise laws; if a JDK update alters zone data, re-verify expectations tied to those zones.

## 8. Gap: when the clock jumps forward

In `America/New_York` on **March 10, 2024**, the clock jumped from **01:59:59-05:00** to **03:00:00-04:00**. The local range from **02:00** to just before **03:00** **did not occur**. This is a **gap**.

`LocalDateTime.of(2024,3,10,2,30)` is still a valid LocalDateTime object, but **there is no valid offset** to map 02:30 in New York to an Instant.

```java
ZoneRules r = ZoneId.of("America/New_York").getRules();
LocalDateTime gap = LocalDateTime.of(2024, 3, 10, 2, 30);

r.getValidOffsets(gap); // [] — empty list
r.getOffset(gap);       // -05:00 — only the "best" offset
r.isValidOffset(gap, ZoneOffset.ofHours(-5)); // false
r.getTransition(gap);  // non-null ZoneOffsetTransition
```

**Warning:** `getOffset(gap)` returns `-05:00` (the offset before the transition), but **that does not mean 02:30-05:00 is a real time in New York**. That is why you must inspect `getValidOffsets` and `getTransition` when validating local input.

A gap transition has:
- `offsetBefore = -05:00`.
- `offsetAfter = -04:00`.
- `getDateTimeBefore() = 2024-03-10T02:00`.
- `getDateTimeAfter() = 2024-03-10T03:00`.
- `getInstant() = 2024-03-10T07:00:00Z`.
- `getDuration() = PT1H` and `isGap() = true`.

Do not assume a gap is always one hour. `ZoneOffsetTransition.getDuration()` reports the actual difference; some time-zone histories contain shifts that are not 60 minutes.

## 9. What does `ZoneOffsetTransition` describe?

`ZoneOffsetTransition` is an object describing **an offset change that makes the local timeline discontinuous**, commonly seen at DST transitions. This class is **immutable, thread-safe**, and available since Java 8.

| API | Meaning |
| --- | --- |
| `getInstant()` | Transition instant; the new offset takes effect from this point |
| `getOffsetBefore()` | Offset immediately before the transition |
| `getOffsetAfter()` | Offset from the transition onward |
| `getDateTimeBefore()` | Local time representation at the boundary using the **before** offset |
| `getDateTimeAfter()` | Local time representation at the boundary using the **after** offset |
| `getDuration()` | Difference between the two offsets as a `Duration`: **positive for gap**, **negative for overlap** |
| `isGap()` | Clock jumps forward, producing non-existent local times |
| `isOverlap()` | Clock falls back, producing repeated local times |
| `isValidOffset(ZoneOffset)` | Whether the offset is valid during the transition under inspection |
| `toEpochSecond()` | Transition instant expressed in epoch seconds |

For a `-05:00 → -04:00` gap, duration is `+01:00`. For a `-04:00 → -05:00` overlap, duration is `-01:00`.

**The two representations `getDateTimeBefore` + `getOffsetBefore` and `getDateTimeAfter` + `getOffsetAfter` describe the same timeline boundary**, but in a gap, the "local time before" at the exact boundary is not an appointment that can exist under the old offset. Treat them as a **transition description**, and do not blindly create appointments on the boundary without checking.

Typically you obtain `ZoneOffsetTransition` from `ZoneRules.getTransition(local)`, `nextTransition(instant)`, or `previousTransition(instant)`. The factory `ZoneOffsetTransition.of(...)` is provided mainly for constructing `ZoneRules`; applications generally **do not invent time-zone laws** to replace IANA data for a real region.

## 10. Complete program: reading a gap transition

Create `GapTransitionDemo.java`:

```java
import java.time.*;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;

public class GapTransitionDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        ZoneRules rules = zone.getRules();
        LocalDateTime gap =
                LocalDateTime.of(2024, 3, 10, 2, 30);
        ZoneOffsetTransition t = rules.getTransition(gap);

        System.out.println("gap offsets = " +
                rules.getValidOffsets(gap));
        System.out.println("gap best offset = " +
                rules.getOffset(gap));
        System.out.println("gap transition instant = " +
                t.getInstant());
        System.out.println("gap before local = " +
                t.getDateTimeBefore());
        System.out.println("gap after local = " +
                t.getDateTimeAfter());
        System.out.println("gap offset before = " +
                t.getOffsetBefore());
        System.out.println("gap offset after = " +
                t.getOffsetAfter());
        System.out.println("gap duration = " + t.getDuration());
        System.out.println("gap isGap = " + t.isGap());
        System.out.println("gap isOverlap = " + t.isOverlap());

        System.out.println("gap offset valid = " +
                rules.isValidOffset(
                        gap, ZoneOffset.ofHours(-5)));
        System.out.println("gap atZone = " + gap.atZone(zone));

        try {
            ZonedDateTime.ofStrict(
                    gap, ZoneOffset.ofHours(-5), zone);
        } catch (DateTimeException ex) {
            System.out.println(
                    "gap strict = DateTimeException");
        }
    }
}
```

```bash
javac -encoding UTF-8 GapTransitionDemo.java
java GapTransitionDemo
```

```text
gap offsets = []
gap best offset = -05:00
gap transition instant = 2024-03-10T07:00:00Z
gap before local = 2024-03-10T02:00
gap after local = 2024-03-10T03:00
gap offset before = -05:00
gap offset after = -04:00
gap duration = PT1H
gap isGap = true
gap isOverlap = false
gap offset valid = false
gap atZone = 2024-03-10T03:30-04:00[America/New_York]
gap strict = DateTimeException
```

`gap.atZone(zone)` by default **shifts 02:30 forward one hour to 03:30-04:00**. That is `ZonedDateTime`'s gap-resolution behavior, **not confirmation that the user originally requested 03:30**.

If the business rule is "appointment at 02:30 exactly as selected by the customer", silently adjusting to 03:30 can be wrong. Use `getValidOffsets(gap).isEmpty()` to **reject or ask for another time**, or apply a gap-shift policy clearly documented in the product.

`ZonedDateTime.ofStrict(local, offset, zone)` requires the provided offset to be **truly valid** in the zone at that local time, so it throws `DateTimeException` for a local time inside a gap.

## 11. Overlap: a wall-clock time occurring twice

In New York on **November 3, 2024**, the clock fell back from near **02:00-04:00** to **01:00-05:00**. The local time `01:30` occurred twice:

| Local time | Offset | Instant |
| --- | --- | --- |
| `2024-11-03T01:30` | `-04:00` | `2024-11-03T05:30:00Z` |
| `2024-11-03T01:30` | `-05:00` | `2024-11-03T06:30:00Z` |

Both are **real times**, 60 minutes apart on the timeline. `LocalDateTime` is **not sufficient** to determine whether the appointment is the first or second occurrence.

```java
ZoneRules rules =
        ZoneId.of("America/New_York").getRules();
LocalDateTime overlap =
        LocalDateTime.of(2024, 11, 3, 1, 30);

rules.getValidOffsets(overlap); // [-04:00, -05:00]
rules.getOffset(overlap);       // -04:00, offset before transition
rules.getTransition(overlap);   // transition with isOverlap() == true
```

Per Javadoc, when there are two offsets, `getValidOffsets` returns the **earlier** offset at index 0 and the **later** offset at index 1. "Earlier/later" here refers to the order along the offset transition, not a numerical comparison of the strings `-04:00` and `-05:00`.

For the 2024 transition:
- `offsetBefore = -04:00`.
- `offsetAfter = -05:00`.
- `getDateTimeBefore() = 2024-11-03T02:00`.
- `getDateTimeAfter() = 2024-11-03T01:00`.
- `getInstant() = 2024-11-03T06:00:00Z`.
- `getDuration() = PT-1H` and `isOverlap() = true`.

**Overlap is not a data error in itself**. It is a valid phenomenon of time zones. Bugs happen when an application picks an instant **without stating a policy** or discards the user-selected offset.

## 12. Complete program: reading overlap and choosing two Instants

Create `OverlapTransitionDemo.java`:

```java
import java.time.*;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;

public class OverlapTransitionDemo {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");
        ZoneRules rules = zone.getRules();
        LocalDateTime overlap =
                LocalDateTime.of(2024, 11, 3, 1, 30);
        ZoneOffsetTransition t =
                rules.getTransition(overlap);

        System.out.println("overlap offsets = " +
                rules.getValidOffsets(overlap));
        System.out.println("overlap best offset = " +
                rules.getOffset(overlap));
        System.out.println("overlap transition instant = " +
                t.getInstant());
        System.out.println("overlap before local = " +
                t.getDateTimeBefore());
        System.out.println("overlap after local = " +
                t.getDateTimeAfter());
        System.out.println("overlap offset before = " +
                t.getOffsetBefore());
        System.out.println("overlap offset after = " +
                t.getOffsetAfter());
        System.out.println("overlap duration = " +
                t.getDuration());
        System.out.println("overlap isGap = " + t.isGap());
        System.out.println("overlap isOverlap = " + t.isOverlap());

        ZonedDateTime early = overlap.atZone(zone);
        ZonedDateTime late = early.withLaterOffsetAtOverlap();

        System.out.println("earlier = " + early);
        System.out.println("later = " + late);
        System.out.println("earlier instant = " +
                early.toInstant());
        System.out.println("later instant = " +
                late.toInstant());
        System.out.println("instants apart minutes = " +
                Duration.between(
                        early.toInstant(), late.toInstant())
                        .toMinutes());

        System.out.println("strict later = " +
                ZonedDateTime.ofStrict(
                        overlap, ZoneOffset.ofHours(-5), zone));
        System.out.println("overlap -05 valid = " +
                rules.isValidOffset(
                        overlap, ZoneOffset.ofHours(-5)));
    }
}
```

```bash
javac -encoding UTF-8 OverlapTransitionDemo.java
java OverlapTransitionDemo
```

```text
overlap offsets = [-04:00, -05:00]
overlap best offset = -04:00
overlap transition instant = 2024-11-03T06:00:00Z
overlap before local = 2024-11-03T02:00
overlap after local = 2024-11-03T01:00
overlap offset before = -04:00
overlap offset after = -05:00
overlap duration = PT-1H
overlap isGap = false
overlap isOverlap = true
earlier = 2024-11-03T01:30-04:00[America/New_York]
later = 2024-11-03T01:30-05:00[America/New_York]
earlier instant = 2024-11-03T05:30:00Z
later instant = 2024-11-03T06:30:00Z
instants apart minutes = 60
strict later = 2024-11-03T01:30-05:00[America/New_York]
overlap -05 valid = true
```

`atZone` picks the earlier offset in this case since there is no previous offset to retain, namely `-04:00`. `withLaterOffsetAtOverlap()` selects `-05:00`; both values keep the same `LocalDateTime` while `toInstant()` differs.

If an application stores a specific appointment, store the **committed Instant** along with **ZoneId/offset and LocalDateTime when preserving how the user booked it**. Keeping only the string `2024-11-03 01:30 America/New_York` without an overlap policy may not suffice to recover the chosen moment.

## 13. `getOffset(LocalDateTime)` is not a "validator"

This is the most important pitfall of `ZoneRules`:

| LocalDateTime in New York | `getValidOffsets` | `getOffset(local)` | Unique moment? |
| --- | --- | --- | --- |
| `2024-02-01T12:00` | `[-05:00]` | `-05:00` | Yes |
| `2024-03-10T02:30` | `[]` | `-05:00` | **No valid moment** |
| `2024-11-03T01:30` | `[-04:00, -05:00]` | `-04:00` | **Two valid moments** |

The contract of `getOffset(LocalDateTime)` states it returns a suitable offset: **the unique offset** when normal, **the offset before the transition** during a gap or overlap. In the two special cases, this is "best available" rather than a validity certification.

To handle properly:
1. Retrieve `List<ZoneOffset> offsets = rules.getValidOffsets(local)`.
2. If **empty**: gap encountered; depending on the domain, reject or shift to another time with notification.
3. If **one**: use that offset; `ZonedDateTime.ofStrict(...)` can be created.
4. If **multiple**: apply a selection policy (earlier/later offset, stored choice, or reject ambiguous schedules).
5. Validate the chosen offset with `isValidOffset` or use `ofStrict` to enforce the contract.

**Do not blindly take `getOffset(local)` in all branches and call `local.toInstant(offset)`.** `LocalDateTime.toInstant(ZoneOffset)` can construct an instant from any supplied offset, but it does not know whether that offset is valid in the region zone. Always verify with `ZoneRules` if time-zone accuracy is required.

## 14. Ways `ZonedDateTime` resolves local time

Common APIs serve different purposes:

- `local.atZone(zone)` or `ZonedDateTime.of(local, zone)`: uses default mechanics; **gap shifts forward** by the gap duration; **overlap picks the earlier offset** if there is no previous offset to preserve.
- `ZonedDateTime.ofLocal(local, zone, preferredOffset)`: allows passing a preferred offset. If that offset is valid in an overlap, it is used; if invalid, it falls back to default rules—**it is not a strict validator**.
- `ZonedDateTime.ofStrict(local, offset, zone)`: guarantees the `local + offset + zone` combination is valid, throwing `DateTimeException` otherwise.
- `zoned.withEarlierOffsetAtOverlap()` and `withLaterOffsetAtOverlap()`: switches between the two offsets in an overlap if present; outside an overlap, they have no corresponding effect.
- `instant.atZone(zone)` or `ZonedDateTime.ofInstant(instant, zone)`: starts from an **Instant**, so there is no LocalDateTime ambiguity.
- `zoned.withZoneSameInstant(otherZone)`: changes regional display, **preserving the moment**.
- `zoned.withZoneSameLocal(otherZone)`: tries to keep the local clock, **potentially changing the moment**.

A requirement like "user entered 02:30 in New York" differs from "event at Instant X needs to be displayed in New York time." Do not force one API to handle both without an explicit contract.

## 15. Practical example: an appointment resolver requiring explicit selection

Below is a **strict** policy for a single appointment:
- Time in a gap ⇒ return error, do not auto-shift.
- Time in an overlap without a chosen offset ⇒ return "ambiguous" error.
- Normal time ⇒ take the single valid offset.
- If the user provides an offset, verify it belongs to `getValidOffsets`; only create `ZonedDateTime` when the combination is valid.

Create `SchedulePolicyDemo.java`:

```java
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;

public class SchedulePolicyDemo {
    static ZonedDateTime resolveStrict(
            LocalDateTime local,
            ZoneId zone,
            ZoneOffset chosen) {

        ZoneRules rules = zone.getRules();
        List<ZoneOffset> valid =
                rules.getValidOffsets(local);

        if (valid.isEmpty()) {
            throw new IllegalArgumentException(
                    "Nonexistent local time");
        }
        if (valid.size() > 1 && chosen == null) {
            throw new IllegalArgumentException(
                    "Ambiguous local time");
        }

        ZoneOffset offset =
                chosen == null ? valid.get(0) : chosen;

        if (!rules.isValidOffset(local, offset)) {
            throw new IllegalArgumentException(
                    "Invalid offset for zone");
        }

        return ZonedDateTime.ofStrict(local, offset, zone);
    }

    public static void main(String[] args) {
        ZoneId ny = ZoneId.of("America/New_York");

        System.out.println("normal = " +
                resolveStrict(
                        LocalDateTime.of(2024, 2, 1, 12, 0),
                        ny, null));

        try {
            resolveStrict(
                    LocalDateTime.of(2024, 3, 10, 2, 30),
                    ny, null);
        } catch (IllegalArgumentException ex) {
            System.out.println("gap error = " +
                    ex.getMessage());
        }

        try {
            resolveStrict(
                    LocalDateTime.of(2024, 11, 3, 1, 30),
                    ny, null);
        } catch (IllegalArgumentException ex) {
            System.out.println("overlap error = " +
                    ex.getMessage());
        }

        ZonedDateTime choice = resolveStrict(
                LocalDateTime.of(2024, 11, 3, 1, 30),
                ny, ZoneOffset.ofHours(-5));

        System.out.println("chosen overlap = " + choice);
        System.out.println("chosen instant = " +
                choice.toInstant());
    }
}
```

```bash
javac -encoding UTF-8 SchedulePolicyDemo.java
java SchedulePolicyDemo
```

```text
normal = 2024-02-01T12:00-05:00[America/New_York]
gap error = Nonexistent local time
overlap error = Ambiguous local time
chosen overlap = 2024-11-03T01:30-05:00[America/New_York]
chosen instant = 2024-11-03T06:30:00Z
```

This is **a sample business policy**, not a Java mandate that every application must reject gaps/overlaps. A reminder app might want to shift times past a gap; a clinic booking app might need to ask the user to pick again. The mandatory point is that the policy must be **explicit, tested, and not lose the user's choice**.

The `chosen` argument in the example is allowed to be null to indicate no offset has been chosen yet, **not to map null to a default Instant**. In large APIs, consider modeling a return type with explicit status variants rather than passing raw `IllegalArgumentException` to the UI layer.

## 16. Finding the next and previous transition

`ZoneRules.nextTransition(Instant)` gets the offset change **after** a moment, and `previousTransition(Instant)` gets the change **before** a moment. Both can return `null` when there are no more/no known transitions in that search direction, such as in a fixed-offset zone.

They can be used to:
- Warn users about appointments near a clock-change date.
- Inspect transaction logs around transition boundaries.
- Determine whether an offset change occurs within a reporting range.
- Set tests for boundaries immediately before and after a transition.
- Analyze displayed hour differences between two days.

```java
ZoneRules rules =
        ZoneId.of("America/New_York").getRules();

ZoneOffsetTransition next =
        rules.nextTransition(
                Instant.parse("2024-01-01T00:00:00Z"));

ZoneOffsetTransition previous =
        rules.previousTransition(
                Instant.parse("2024-12-01T00:00:00Z"));
```

This illustrative snippet assumes `import java.time.*` and `java.time.zone.*`. Note that **the parameters of both methods are Instant**, not LocalDateTime. If you have an ambiguous local clock time, resolve it before searching for transitions along the timeline.

Do not loop calling `nextTransition` with the same unchanged Instant, as it will return the same transition repeatedly. If iterating through multiple transitions, advance the cursor to the transition instant or right after it depending on your goal, and always include a termination condition to avoid infinite loops.

## 17. `getTransitions()` and `getTransitionRules()` are different

`ZoneRules` holds two kinds of transition information:

1. **`getTransitions()`**: list of **fully defined** `ZoneOffsetTransition` instances in the rule set, typically used for history though it may also contain explicitly recorded future transitions.
2. **`getTransitionRules()`**: list of `ZoneOffsetTransitionRule` instances describing **the algorithm for generating transitions for years beyond the fully defined portion**, usually recurring annual DST rules.

**Do not assume `getTransitions()` contains every DST change date forever.** Future transitions can be generated on the fly from `ZoneOffsetTransitionRule` during lookups without being directly present in the historical transition list.

`ZoneOffsetTransitionRule` holds details such as month, day-of-month, day-of-week, time, time definition, and before/after offsets. It provides `createTransition(year)` to generate a transition for the requested year under current rules.

Illustrative example (**not a standalone program**):

```java
for (ZoneOffsetTransitionRule rule :
        zone.getRules().getTransitionRules()) {
    ZoneOffsetTransition candidate =
            rule.createTransition(2030);
    // Only a projection under the current rule set.
}
```

Do not hardcode that every region always has two rules per year or always shifts by exactly one hour. A region may have no DST, few or no modeled transitions, or a complex history of changes. **A 2030 rule in the current runtime is not a guarantee that the law in 2030 will stay the same**.

For actually retrieving the next transition, `nextTransition(instant)` is usually more direct and less error-prone than manually merging the historical list with recurring rules.

## 18. Complete program: next/previous transition and rule sources

Create `TransitionSearchDemo.java`:

```java
import java.time.*;
import java.time.zone.*;

public class TransitionSearchDemo {
    public static void main(String[] args) {
        ZoneRules rules =
                ZoneId.of("America/New_York").getRules();

        ZoneOffsetTransition next = rules.nextTransition(
                Instant.parse("2024-01-01T00:00:00Z"));
        ZoneOffsetTransition prev = rules.previousTransition(
                Instant.parse("2024-12-01T00:00:00Z"));

        System.out.println("next transition = " +
                next.getInstant());
        System.out.println("next type = " +
                (next.isGap() ? "GAP" : "OVERLAP"));
        System.out.println("previous transition = " +
                prev.getInstant());
        System.out.println("previous type = " +
                (prev.isGap() ? "GAP" : "OVERLAP"));

        System.out.println("recurring rules? = " +
                !rules.getTransitionRules().isEmpty());
        System.out.println("historical transitions available? = " +
                !rules.getTransitions().isEmpty());
    }
}
```

```bash
javac -encoding UTF-8 TransitionSearchDemo.java
java TransitionSearchDemo
```

```text
next transition = 2024-03-10T07:00:00Z
next type = GAP
previous transition = 2024-11-03T06:00:00Z
previous type = OVERLAP
recurring rules? = true
historical transitions available? = true
```

In the New York rule set of the tested JDK, both `getTransitions()` and `getTransitionRules()` are non-empty. **Do not rely on specific element counts in either list** as a general rule across all TZDB versions or zones.

When handling fixed zones, `nextTransition` can return `null`. For sources not guaranteed to have offset changes, check for null before calling `getInstant()`, rather than assuming every region observes DST.

## 19. Adding calendar days vs. adding elapsed hours across a transition

A `ZonedDateTime` combines local date-time with a region zone and a resolved offset. However, adding **one calendar day** and adding **24 elapsed hours** are two different calculations across DST:

```java
ZonedDateTime base = ZonedDateTime.of(
        2024, 3, 9, 12, 0, 0, 0,
        ZoneId.of("America/New_York"));

ZonedDateTime plusDay = base.plusDays(1);
ZonedDateTime plusHours = base.plusHours(24);
```

- `plusDays(1)`: preserves local date-time via calendar addition and resolves the zone; result is **12:00 the next day**, but elapsed time is only 23 hours across the 2024 DST spring jump.
- `plusHours(24)`: adds exactly 24 timeline hours; local result is **13:00 the next day**.
- `Duration.ofDays(1)` is 86,400 seconds and cannot substitute for the "next calendar day" rule in all regions.
- Conversely, at an overlap, a calendar day can be 25 hours.

If the application specifies "send report at 12:00 local time the next day", use date-based arithmetic and the region zone; if it specifies "expire after exactly 24 hours", use instant + `Duration.ofHours(24)`. Both policies can be right, but they solve different goals.

## 20. Complete program: calendar day vs. 24 elapsed hours

Create `CalendarVsElapsedDemo.java`:

```java
import java.time.*;

public class CalendarVsElapsedDemo {
    public static void main(String[] args) {
        ZonedDateTime base = ZonedDateTime.of(
                2024, 3, 9, 12, 0, 0, 0,
                ZoneId.of("America/New_York"));
        ZonedDateTime nextDay = base.plusDays(1);
        ZonedDateTime plus24h = base.plusHours(24);

        System.out.println("start = " + base);
        System.out.println("plusDays(1) = " + nextDay);
        System.out.println("plusHours(24) = " + plus24h);

        System.out.println("elapsed plus day = " +
                Duration.between(
                        base.toInstant(),
                        nextDay.toInstant()).toHours());
        System.out.println("elapsed plus hours = " +
                Duration.between(
                        base.toInstant(),
                        plus24h.toInstant()).toHours());
    }
}
```

```bash
javac -encoding UTF-8 CalendarVsElapsedDemo.java
java CalendarVsElapsedDemo
```

```text
start = 2024-03-09T12:00-05:00[America/New_York]
plusDays(1) = 2024-03-10T12:00-04:00[America/New_York]
plusHours(24) = 2024-03-10T13:00-04:00[America/New_York]
elapsed plus day = 23
elapsed plus hours = 24
```

`ZoneOffsetTransition` explains why this difference arises: the zone changed from `-05:00` to `-04:00` between the two days. Do not look for a "Java date-addition bug" when the requirement is actually mixing up **calendar time** with **elapsed time**.

## 21. A fixed offset is not a region name

`ZoneOffset.of("+07:00")` is a **fixed** offset that retains no historical rules of a region. It can be an appropriate choice if a protocol only transmits the actual UTC offset of a timestamp:

```java
ZoneOffset fixed = ZoneOffset.ofHours(7);
ZoneRules rules = fixed.getRules();

rules.isFixedOffset(); // true
```

However, a recurring meeting "09:00 daily in a city" usually needs a **region ZoneId** (e.g., `Asia/Ho_Chi_Minh` or `Europe/Paris`) because:
- A region may have historical changes or future policies.
- Today's offset is not automatically another day's offset.
- One offset can be used by multiple regions at the same time.
- You cannot infer a region from the offset `+07:00`.

Good appointment storage usually distinguishes:
- **Committed moment**: `Instant`.
- **User-selected local time**: `LocalDateTime`.
- **Region carrying rules**: `ZoneId`.
- **Chosen offset in an overlap**: `ZoneOffset` or resolved `ZonedDateTime`.

Depending on the product, you may not need to store all four fields; however, when needing to accurately reconstruct booking intent, do not discard region information or the overlap choice.

## 22. Time-zone data can change: managing TZDB and reproducibility

`ZoneRules` are supplied by the runtime's `ZoneRulesProvider`. Actual date-time data can be updated when:
- Authorities change DST, standard time, or effective dates.
- A JDK/TZDB release adds or corrects time-zone history.
- The application uses a different rules provider, depending on configuration and environment.

Therefore:
- **Do not hardcode the current year's DST schedule** and reuse it for every year. Query `ZoneRules` for the **actual date/Instant**.
- **Do not use the offset at the current moment** to convert a `LocalDateTime` months before or after.
- For **future schedules**, region policies may change; design how to adjust and notify users.
- For **past events**, keep the committed `Instant` as the timeline anchor so transaction history does not shift when region rules update.
- In tests, use points in time with verified rules; document the TZDB data if tests depend on historical details. Avoid assuming region rules are identical across machines running different JDK versions.
- `ZoneId.getRules()` can use a dynamic rules provider; long-lived caches must consider update policies. Do not mix inconsistent rule versions within a single decision without a strategy.

Do not infer "the zone has no DST today" as "there are never transitions"; `isFixedOffset` and historical lookups mean something different from `isDaylightSavings(Instant.now())`.

## 23. Common mistakes and how to fix them

| Mistake | Why is it wrong? | Better practice |
| --- | --- | --- |
| `local.toInstant(rules.getOffset(local))` everywhere | Returned offset may just be "best" in gap/overlap | `getValidOffsets` + policy |
| Treating `getValidOffsets(local).isEmpty()` as a `LocalDateTime.of` bug | LocalDateTime is calendrically valid but falls in a DST gap | Distinguish local validity from zone validity |
| Seeing `getOffset(local) == -05:00` and concluding the gap time is valid | A gap has **0 valid offsets** | `isValidOffset` or `getValidOffsets` |
| Handling overlap by picking the latest offset without saving | There are two real Instants | Choose explicitly; save the choice |
| Using `getTransition(local)` without null checking | Normal cases return null | Check gap/overlap or null |
| Using `nextTransition(...).getInstant()` without checking | Fixed zones/timeline edges may have no further transitions | Check for null |
| Thinking `getTransitions()` is the entire future | Future recurrences may live in `getTransitionRules()` | Use `nextTransition`/rules lookups |
| Hand-coding DST transitions using fixed Sundays | Historical/regional rules change | `ZoneRulesProvider`/TZDB |
| Assuming transitions are always 60 minutes long | Non-1-hour shifts exist | `getDuration()` |
| Assuming every zone has DST | Many zones have fixed offsets/no DST | `isFixedOffset` and rule queries |
| Confusing `getStandardOffset` with the summer active offset | Standard and actual can differ | `getOffset(Instant)` and `getDaylightSavings` |
| Confusing `+07:00` with `Asia/Ho_Chi_Minh` | Offsets lack region rules | Keep ZoneId when history/future schedules are needed |
| Using `withZoneSameLocal` to keep the moment | It can change the Instant | `withZoneSameInstant` |
| Using `plusHours(24)` to represent the next calendar day | Across DST the wall-clock hour can differ | `plusDays(1)` and calendar policy |
| Using `plusDays(1)` for a 24-hour timeout | Across DST elapsed time can be 23/25 hours | `Instant` + `Duration` |
| Catching all `DateTimeException`s and silently shifting the time | Hides ambiguous/non-existent input | Return explicit validation status |
| Storing only `LocalDateTime` for event timestamps | No zone/offset to recover the Instant | Store `Instant` or resolved offset/zone |
| Inferring transition dates from `now()`'s offset | Current offset does not state another year's offset | Look up at the actual date/Instant |

**Thread-safety** of `ZoneRules`/`ZoneOffsetTransition` does not automatically solve **policy selection**. Multiple threads reading the same rule set is safe, but deciding what to do on a gap/overlap remains business responsibility.

## 24. Checklist for building zone-aware schedules

Before deploying a zone-aware calendar or reminder feature:

1. **Identify input data**: is it a known `Instant`, or a user-selected `LocalDateTime` + `ZoneId`?
2. **Normalize the region ID** with `ZoneId.of(id)`; handle `DateTimeException`/`ZoneRulesException` errors if the ID or rules are unavailable.
3. **Do not replace a region with an offset** unless the contract truly only needs a fixed offset.
4. **Query `getValidOffsets(local)`** when receiving a local time that must map to the timeline.
5. **Define the gap policy**: reject, shift forward, or ask for another time; do not silently alter intent.
6. **Define the overlap policy**: pick earlier/later, keep a known offset, or ask the user to choose.
7. **Use `ZonedDateTime.ofStrict`** when needing to confirm a valid local+offset+zone combination, or use another factory with a documented policy.
8. **Store the committed Instant**, and keep zone/local/offset when needed to reconstruct how the event was booked.
9. **Separate recurring schedules from committed events**: a "09:00 local daily" rule is not a chain of instants 24 hours apart.
10. **Inspect transitions** using `nextTransition`, `previousTransition`; watch for possible nulls.
11. **Test normal/gap/overlap** and specific offsets, not just an arbitrary day.
12. **Monitor TZDB/runtime version** in production; have an update strategy when local laws change.

A minimal test suite can use the same three 2024 New York local date-times shown in this lesson. Verify `getValidOffsets` results, `ofStrict`, the two Instants of the overlap, and the difference between `plusDays` and `plusHours`.

## 25. Self-check questions

**Question 1.** What is the responsibility of `ZoneRules`?  
**Answer:** It provides the offset rules of a `ZoneId` over time, including transitions, enabling conversion from an Instant or handling LocalDateTime within the zone.

**Question 2.** How do `getOffset(Instant)` and `getOffset(LocalDateTime)` differ?  
**Answer:** An Instant pinpoints a moment so the offset is unique. A LocalDateTime may be in a gap/overlap, so the method only returns a best offset, not necessarily valid or unique.

**Question 3.** What does `getValidOffsets(local)` return for a gap?  
**Answer:** An empty list. There is no valid offset for that local time in that zone.

**Question 4.** What does `getValidOffsets(local)` return during New York's overlap on 2024-11-03 at 01:30?  
**Answer:** `[-04:00, -05:00]`, two offsets corresponding to two different Instants.

**Question 5.** Does `rules.getTransition(local)` return a transition on a normal date-time?  
**Answer:** No; it returns `null` if the local time does not fall within a gap or overlap.

**Question 6.** In New York's gap 2024-03-10 02:30, `rules.getOffset(local)` returns `-05:00`; is that offset valid for 02:30?  
**Answer:** No. `rules.isValidOffset(local, -05:00)` is false, and `getValidOffsets` is empty.

**Question 7.** What do `ZoneOffsetTransition.isGap()` and `getDuration()` return for `-05:00 → -04:00`?  
**Answer:** `isGap` is true, `getDuration` = `PT1H`; one hour of local time was skipped.

**Question 8.** What is `getDuration()` for the overlap `-04:00 → -05:00`?  
**Answer:** `PT-1H`; the negative value indicates the clock moved backward by one hour.

**Question 9.** Do `2024-11-03T01:30-04:00` and `2024-11-03T01:30-05:00` represent the same Instant?  
**Answer:** No; they are `05:30Z` and `06:30Z` respectively, 60 minutes apart.

**Question 10.** Which API is used when you must **reject** an invalid offset for a LocalDateTime in a zone?  
**Answer:** Check `getValidOffsets`/`isValidOffset` and use `ZonedDateTime.ofStrict(local, offset, zone)`. It throws `DateTimeException` if the offset is wrong.

**Question 11.** Why is `getTransitions()` not necessarily a list of every future DST transition?  
**Answer:** Future transitions may be modeled by `getTransitionRules()` and generated per year.

**Question 12.** Can a fixed time zone have a `nextTransition`?  
**Answer:** With a fixed-offset rule set, there are no transitions and `nextTransition` may return `null`.

**Question 13.** Why is a schedule for "12:00 tomorrow in New York" different from a 24-hour timeout?  
**Answer:** Across DST, a calendar day may span 23 or 25 hours. `plusDays(1)` preserves the local clock; `plusHours(24)` preserves 24 elapsed hours.

**Question 14.** Why can't storing only `+07:00` replace `Asia/Ho_Chi_Minh`?  
**Answer:** An offset contains no region name or historical/future rules. When regional scheduling is needed, keep `ZoneId`.

**Question 15.** Are next year's DST transition points guaranteed to match 2024?  
**Answer:** No. Rules belong to TZDB/providers and can be updated by law, so never hardcode for the future.

## 26. Conclusion

- **`ZoneRules`** knows the active offset at an `Instant` and how to handle `LocalDateTime` within a zone.
- **`getValidOffsets(LocalDateTime)`** is the gateway to identifying **normal / gap / overlap**; `getOffset(local)` only returns the best offset and is **insufficient** to validate appointments.
- **`ZoneOffsetTransition`** describes an offset-change moment, the two boundary local times, before/after offsets, positive duration for gaps, and negative duration for overlaps.
- **`ZonedDateTime.ofStrict`** is used when an explicit valid offset is required; `atZone` has gap/overlap auto-adjustment policies that applications must understand.
- **`nextTransition`/`previousTransition`** locate transitions along Instants; `getTransitions` and `getTransitionRules` model concrete transitions and recurring rules.
- **Do not equate a region ZoneId with a fixed ZoneOffset, do not equate a calendar day with 24 elapsed hours, and do not hardcode DST** when the API can query rules by date/Instant.
- These APIs **have existed since Java 8 and remain relevant**; always account for possible TZDB data changes when managing future schedules.

### Current official documentation (Oracle Java SE 26)

- [`java.time.zone.ZoneRules` — valid offsets, transitions, daylight savings](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html)
- [`java.time.zone.ZoneOffsetTransition` — gap, overlap, before/after/duration](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneOffsetTransition.html)
- [`java.time.zone.ZoneOffsetTransitionRule` — yearly transition generation rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneOffsetTransitionRule.html)
- [`java.time.zone.ZoneRulesProvider` — zone data source](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRulesProvider.html)
- [`java.time.ZoneId`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html), [`ZoneOffset`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneOffset.html)
- [`java.time.ZonedDateTime` — local timeline handling, `ofStrict`, and earlier/later overlap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
- [`java.time.Duration`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html) — elapsed time and Duration operators.

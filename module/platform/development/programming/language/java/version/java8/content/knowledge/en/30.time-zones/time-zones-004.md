# Daylight Saving Time Gaps and Overlaps (DST Gap and Overlap) — Java 8

In regions observing Daylight Saving Time (DST), local clocks can **jump forward** or **fall back** when changing their offset from UTC. Consequently, some local times **do not exist** on the transition day, and some times **occur twice**. If an application for scheduling, payments, timekeeping, or notifications only stores `LocalDateTime` and tries to infer a point in time, data can be corrupted even though the code throws no exceptions.

Examples under Berlin's time-zone rules in 2026:

- **Gap:** `2026-03-29T02:30` in `Europe/Berlin` never occurs on local clocks. The clock jumps from 02:00 to 03:00.
- **Overlap:** `2026-10-25T02:30` in Berlin occurs twice: once with offset `+02:00`, and once with `+01:00`. These two occurrences are one hour apart by `Instant`.

Java 8 provides modern APIs that remain in active use: `java.time.LocalDateTime`, `ZoneId`, `ZoneRules`, `ZoneOffsetTransition`, `ZoneOffset`, `ZonedDateTime`, and `Instant`. This lesson uses only currently applicable APIs within the module's scope. The focus is on **detection**, **policy decisions**, **safe conversion**, **testing**, and **preserving temporal semantics in storage**.

## 1. Distinguishing LocalDateTime, ZoneOffset, ZoneId, and Instant

| Component | Java Type | Meaning |
| --- | --- | --- |
| Wall-clock date and time | `LocalDateTime` | Date and time **without a time zone**, e.g., 2026-10-25 02:30 |
| Offset | `ZoneOffset` | Specific difference from UTC such as +02:00 |
| Region identity | `ZoneId` | A region like Europe/Berlin, with offset-transition rules |
| Real point in time | `Instant` | A unique point on the UTC timeline |
| Zone-resolved local time | `ZonedDateTime` | LocalDateTime + ZoneId + valid offset for that moment |

**A standalone LocalDateTime is not an Instant.** It does not tell you which region the time is in, and even after knowing the ZoneId there are cases with zero or two valid offsets.

Overlap example:

```text
LocalDateTime = 2026-10-25T02:30
ZoneId        = Europe/Berlin

02:30 +02:00  -> 2026-10-25T00:30:00Z
02:30 +01:00  -> 2026-10-25T01:30:00Z

Same 02:30 label, two Instants exactly one hour apart.
```

You cannot simply compare the string `"02:30"` to determine whether two transactions share the same real timestamp.

## 2. Gap: missing interval when the clock jumps forward

When the offset changes from +01:00 to +02:00, the clock may jump:

```text
01:59:59.999999999 +01:00
           ↓ jumps to
03:00:00.000000000 +02:00

Times 02:00–02:59:59.999999999 do not occur.
```

For `LocalDateTime.of(2026,3,29,2,30)` in Berlin, `LocalDateTime` is **syntactically and ISO-calendrically valid**, yet when combined with `Europe/Berlin` there is **no valid offset**. That is a gap. It differs from an invalid calendar date like Feb 31, which Java rejects immediately when constructing a LocalDate.

Applications may need different policies:

- **Reject (REJECT):** report that the user's chosen time does not exist and ask them to pick again.
- **Shift forward (SHIFT_FORWARD):** shift the time by the gap duration, e.g., 02:30 becomes 03:30 in Berlin.
- **Skip run (SKIP):** a recurring scheduler may skip an occurrence that falls inside a gap.
- **Custom business rules:** work shifts, timekeeping, or financial services may have specific regulations.

No single option fits every system. What matters is **not letting Java shift the time without the user knowing** when the application commits to preserving the chosen hour.

## 3. Overlap: repeated interval when the clock falls back

When the offset changes from +02:00 down to +01:00, the clock can repeat an interval:

```text
02:30 +02:00  -> 00:30Z  (earlier occurrence)
      ... clock falls back ...
02:30 +01:00  -> 01:30Z  (later occurrence)
```

A local time like 02:30 is **ambiguous** if only LocalDateTime and ZoneId are known. Both offsets are valid; each gives a different Instant.

Policies may include:

- **REQUIRE_CHOICE:** require the user to choose the earlier or later occurrence.
- **EARLIER:** choose the first Instant.
- **LATER:** choose the second Instant.
- For recurring schedules, **RUN_ONCE** or **RUN_TWICE** must be explicitly specified.

In Berlin, +02:00 gives an **earlier** Instant than +01:00 for the same local time. Do not infer from the numeric value `+02:00` being larger than `+01:00` that it happens later.

## 4. Detecting all three states with ZoneRules.getValidOffsets

Java 8 lets you read region rules accurately:

```java
// Illustrative snippet with import java.time.* and java.util.*.
ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDateTime requested =
    LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> valid =
    zone.getRules().getValidOffsets(requested);
```

| Valid offset count | Status | Interpretation |
| ---: | --- | --- |
| 0 | **Gap** | No Instant matches the chosen wall-clock time |
| 1 | **Normal** | LocalDateTime + ZoneId determines one Instant |
| 2 | **Overlap** | Two offsets exist; must decide which occurrence to pick |

When `getValidOffsets` returns two elements, the offsets are ordered from the earlier occurrence to the later occurrence on the timeline. To validate a client-supplied offset, use `zone.getRules().isValidOffset(local, offset)` or `ZonedDateTime.ofStrict(local,offset,zone)`.

To retrieve transition details during a gap or overlap:

```java
// Illustrative code; may return null if local is not in a transition.
ZoneOffsetTransition transition =
    zone.getRules().getTransition(requested);
```

When `transition` is non-null, you can inspect `isGap()`, `isOverlap()`, `getOffsetBefore()`, `getOffsetAfter()`, and `getDuration()`. Never call methods on `transition` without confirming it is non-null.

**Do not hardcode every DST transition to exactly one hour.** Transition length and schedule can vary by ZoneId, and some regions do not observe DST at all.

## 5. Default behavior of atZone and its limitations

`LocalDateTime.atZone(zone)` **does not necessarily reject** gaps or overlaps.

- **Gap:** shifts the local time **forward by the gap duration**. For example, Berlin 02:30 on 2026-03-29 becomes 03:30.
- **Overlap:** when there is no preferred offset, it picks the offset of the **earlier occurrence on the timeline**, e.g., Berlin +02:00 on 2026-10-25.
- **Normal:** uses the single valid offset.

Other important methods:

| Java 8 API | Used for |
| --- | --- |
| `local.atZone(zone)` | Resolves per default policy, may adjust gaps |
| `ZonedDateTime.ofStrict(local, offset, zone)` | **Only accepts** a valid offset, otherwise throws `DateTimeException` |
| `ZonedDateTime.ofLocal(local, zone, preferredOffset)` | Prefers an offset if valid, but is **not strict validation** |
| `zdt.withEarlierOffsetAtOverlap()` | Selects the offset for the earlier occurrence |
| `zdt.withLaterOffsetAtOverlap()` | Selects the offset for the later occurrence |
| `ZoneRules.getValidOffsets(local)` | Classifies gap/normal/overlap |
| `ZoneRules.getTransition(local)` | Reads transition details when present |
| `ZoneRules.isValidOffset(local, offset)` | Validates local + offset + region combination |

**Warning:** if the product requires "book exactly at 02:30 or report an error", simply calling `atZone` is insufficient; it may return 03:30 without raising an error.

## 6. Program 1: checking gap and overlap in Berlin

The file **`GapOverlapBasicsDemo.java`** below compiles and runs standalone on Java 8.

```java
import java.time.*;
import java.time.zone.*;
import java.util.*;

public class GapOverlapBasicsDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        ZoneRules rules = berlin.getRules();

        LocalDateTime gap = LocalDateTime.of(2026, 3, 29, 2, 30);
        List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
        ZoneOffsetTransition gapTransition = rules.getTransition(gap);
        ZonedDateTime gapAdjusted = gap.atZone(berlin);

        check(gapOffsets.isEmpty(), "gap has no valid offset");
        check(gapTransition != null && gapTransition.isGap(),
              "gap transition");
        check(gapTransition.getDuration().equals(Duration.ofHours(1)),
              "one hour gap");
        check(gapAdjusted.toLocalTime().equals(LocalTime.of(3, 30)),
              "atZone moves forward by gap duration");

        boolean strictRejected = false;
        try {
            ZonedDateTime.ofStrict(gap, ZoneOffset.ofHours(1), berlin);
        } catch (DateTimeException ex) {
            strictRejected = true;
        }
        check(strictRejected, "strict rejects nonexisting wall time");

        LocalDateTime overlap = LocalDateTime.of(2026, 10, 25, 2, 30);
        List<ZoneOffset> overlapOffsets = rules.getValidOffsets(overlap);
        ZoneOffsetTransition overlapTransition =
            rules.getTransition(overlap);
        ZonedDateTime earlier = overlap.atZone(berlin);
        ZonedDateTime later = earlier.withLaterOffsetAtOverlap();

        check(overlapOffsets.size() == 2, "two valid offsets");
        check(overlapTransition != null && overlapTransition.isOverlap(),
              "overlap transition");
        check(earlier.toLocalDateTime().equals(later.toLocalDateTime()),
              "same wall time");
        check(Duration.between(earlier.toInstant(), later.toInstant())
              .equals(Duration.ofHours(1)), "distinct instants");
        check(earlier.getOffset().equals(ZoneOffset.ofHours(2))
              && later.getOffset().equals(ZoneOffset.ofHours(1)),
              "chosen offsets");

        System.out.println("gapOffsets=" + gapOffsets);
        System.out.println("gapDuration=" + gapTransition.getDuration());
        System.out.println("gapAdjusted=" + gapAdjusted);
        System.out.println("strictRejected=" + strictRejected);
        System.out.println("overlapOffsets=" + overlapOffsets);
        System.out.println("earlier=" + earlier);
        System.out.println("later=" + later);
        System.out.println("instantDifference=" +
            Duration.between(earlier.toInstant(), later.toInstant()));
        System.out.println("PASS");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 GapOverlapBasicsDemo.java
java GapOverlapBasicsDemo
```

If using a newer JDK and wanting to verify Java 8 API compatibility only:

```bash
javac --release 8 -encoding UTF-8 GapOverlapBasicsDemo.java
java GapOverlapBasicsDemo
```

**Verified stdout:**

```text
gapOffsets=[]
gapDuration=PT1H
gapAdjusted=2026-03-29T03:30+02:00[Europe/Berlin]
strictRejected=true
overlapOffsets=[+02:00, +01:00]
earlier=2026-10-25T02:30+02:00[Europe/Berlin]
later=2026-10-25T02:30+01:00[Europe/Berlin]
instantDifference=PT1H
PASS
```

**Key findings:** the offset list is empty in a gap; there are two offsets in an overlap; the earlier and later moments are one hour apart; `ofStrict` rejects the gap instead of silently fixing the time. Those assertions verify the contract rather than relying on logs.

## 7. Designing an explicit policy for an application

A scheduling application needs to define upfront **whether adjusting user-entered times is allowed** and **whether choosing one of the two 02:30 occurrences is mandatory**.

Illustrative policy set:

```text
GapPolicy:
  REJECT         = reject non-existent time
  SHIFT_FORWARD  = shift to valid time by gap duration

OverlapPolicy:
  REJECT         = require another choice/confirmation
  EARLIER        = choose earlier Instant
  LATER          = choose later Instant
```

Workflow:

1. Receive user-chosen `LocalDateTime` and location `ZoneId`.
2. Retrieve `ZoneRules.getValidOffsets(local)`.
3. If 1 offset, resolve normally with `ofStrict`.
4. If 0 offsets, apply `GapPolicy` (reject or shift).
5. If 2 offsets, apply `OverlapPolicy` (reject or explicitly choose first/second).
6. Store the resolved Instant if this is an event with a fixed point in time; when needing to keep future civil-time intent, additionally store LocalDateTime + ZoneId and policy.

Do not use `ZoneId.systemDefault()` as the client's timezone without a contract permitting it. Deploying a server elsewhere does not mean appointments relocate.

## 8. Program 2: a policy-driven resolver

The file **`ExplicitDstPolicyDemo.java`** implements REJECT/SHIFT_FORWARD and REJECT/EARLIER/LATER.

```java
import java.time.*;
import java.time.zone.*;
import java.util.*;

public class ExplicitDstPolicyDemo {
    enum GapPolicy { REJECT, SHIFT_FORWARD }
    enum OverlapPolicy { REJECT, EARLIER, LATER }

    static ZonedDateTime resolve(LocalDateTime local, ZoneId zone,
                                 GapPolicy gapPolicy,
                                 OverlapPolicy overlapPolicy) {
        List<ZoneOffset> valid = zone.getRules().getValidOffsets(local);
        if (valid.size() == 1) {
            return ZonedDateTime.ofStrict(local, valid.get(0), zone);
        }
        if (valid.isEmpty()) {
            if (gapPolicy == GapPolicy.REJECT) {
                throw new DateTimeException("nonexistent local time");
            }
            // Java 8 atZone shifts a gap forward by its duration.
            return local.atZone(zone);
        }
        if (overlapPolicy == OverlapPolicy.REJECT) {
            throw new DateTimeException("ambiguous local time");
        }
        ZoneOffset chosen = overlapPolicy == OverlapPolicy.EARLIER
            ? valid.get(0) : valid.get(1);
        return ZonedDateTime.ofStrict(local, chosen, zone);
    }

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Europe/Berlin");
        LocalDateTime normal = LocalDateTime.of(2026, 2, 12, 9, 0);
        LocalDateTime gap = LocalDateTime.of(2026, 3, 29, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(2026, 10, 25, 2, 30);

        ZonedDateTime normalResult = resolve(
            normal, zone, GapPolicy.REJECT, OverlapPolicy.REJECT);

        boolean gapRejected = false;
        try {
            resolve(gap, zone, GapPolicy.REJECT, OverlapPolicy.EARLIER);
        } catch (DateTimeException ex) {
            gapRejected = true;
        }
        ZonedDateTime gapShifted = resolve(
            gap, zone, GapPolicy.SHIFT_FORWARD, OverlapPolicy.EARLIER);

        boolean overlapRejected = false;
        try {
            resolve(overlap, zone, GapPolicy.REJECT, OverlapPolicy.REJECT);
        } catch (DateTimeException ex) {
            overlapRejected = true;
        }
        ZonedDateTime earlier = resolve(
            overlap, zone, GapPolicy.REJECT, OverlapPolicy.EARLIER);
        ZonedDateTime later = resolve(
            overlap, zone, GapPolicy.REJECT, OverlapPolicy.LATER);

        check(normalResult.getOffset().equals(ZoneOffset.ofHours(1)),
              "winter normal");
        check(gapRejected && overlapRejected, "explicit rejection");
        check(gapShifted.toLocalTime().equals(LocalTime.of(3, 30)),
              "explicit shift");
        check(earlier.toLocalDateTime().equals(later.toLocalDateTime())
              && earlier.toInstant().isBefore(later.toInstant()),
              "choice changes moment");

        System.out.println("normal=" + normalResult);
        System.out.println("gapRejected=" + gapRejected);
        System.out.println("gapShifted=" + gapShifted);
        System.out.println("overlapRejected=" + overlapRejected);
        System.out.println("earlier=" + earlier);
        System.out.println("later=" + later);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 ExplicitDstPolicyDemo.java
java ExplicitDstPolicyDemo
```

**Verified stdout:**

```text
normal=2026-02-12T09:00+01:00[Europe/Berlin]
gapRejected=true
gapShifted=2026-03-29T03:30+02:00[Europe/Berlin]
overlapRejected=true
earlier=2026-10-25T02:30+02:00[Europe/Berlin]
later=2026-10-25T02:30+01:00[Europe/Berlin]
PASS
```

In a real environment, REJECT can be translated into a clear validation error for the UI/API instead of letting `DateTimeException` propagate raw to the client. The example uses exceptions to demonstrate the principle of rejecting ambiguous data.

The benefit of this resolver is that all policies live in **one named place**; you no longer accidentally pick `atZone`'s default on one screen and a different choice on another.

## 9. A calendar day is not always 24 hours

The requirements "tomorrow" and "after 24 hours" mean different things:

- **`ZonedDateTime.plusDays(1)`:** adds one calendar day, attempting to keep the local wall-clock time.
- **`plus(Duration.ofHours(24))`:** adds exactly 24 hours of elapsed time.
- **`Instant.plus(Duration.ofHours(24))`:** adds 24 hours from an absolute point in time.
- **`Period.ofDays(1)`:** calendar day amount, not always equivalent to 86,400 seconds in a region with DST.

In New York in spring 2026:

```text
2026-03-07T12:00-05:00 + one calendar day
    = 2026-03-08T12:00-04:00
      → only 23 hours of elapsed time.

2026-03-07T12:00-05:00 + exactly 24 hours
    = 2026-03-08T13:00-04:00.
```

A fall-back transition day can span 25 hours. This is a direct consequence of gaps and overlaps, not a bug in addition.

**Rule for choosing types:** TTL, timeouts, and processing durations usually use `Duration`; schedules running "at the same local time next day" usually use calendar operations with `ZoneId` and a DST policy. Never substitute one requirement for the other just because both contain the word "day."

## 10. Program 3: comparing calendar time and elapsed time

File **`CalendarVsElapsedDstDemo.java`**:

```java
import java.time.*;

public class CalendarVsElapsedDstDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        ZoneId ny = ZoneId.of("America/New_York");
        ZonedDateTime springStart =
            ZonedDateTime.of(2026, 3, 7, 12, 0, 0, 0, ny);
        ZonedDateTime calendarNext = springStart.plusDays(1);
        ZonedDateTime elapsedNext =
            springStart.plus(Duration.ofHours(24));

        LocalDate springDay = LocalDate.of(2026, 3, 8);
        Duration springDayLength = Duration.between(
            springDay.atStartOfDay(ny).toInstant(),
            springDay.plusDays(1).atStartOfDay(ny).toInstant());

        LocalDate fallDay = LocalDate.of(2026, 11, 1);
        Duration fallDayLength = Duration.between(
            fallDay.atStartOfDay(ny).toInstant(),
            fallDay.plusDays(1).atStartOfDay(ny).toInstant());

        check(calendarNext.toLocalTime().equals(LocalTime.NOON),
              "plus one calendar day keeps noon");
        check(elapsedNext.toLocalTime().equals(LocalTime.of(13, 0)),
              "24 hours elapsed becomes 13:00");
        check(springDayLength.equals(Duration.ofHours(23)),
              "spring day");
        check(fallDayLength.equals(Duration.ofHours(25)),
              "fall day");

        System.out.println("springStart=" + springStart);
        System.out.println("calendarNext=" + calendarNext);
        System.out.println("elapsedNext=" + elapsedNext);
        System.out.println("springDayLength=" + springDayLength);
        System.out.println("fallDayLength=" + fallDayLength);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 CalendarVsElapsedDstDemo.java
java CalendarVsElapsedDstDemo
```

**Verified stdout:**

```text
springStart=2026-03-07T12:00-05:00[America/New_York]
calendarNext=2026-03-08T12:00-04:00[America/New_York]
elapsedNext=2026-03-08T13:00-04:00[America/New_York]
springDayLength=PT23H
fallDayLength=PT25H
PASS
```

To compute the actual duration of a local day, for example create two boundary points using `LocalDate.atStartOfDay(zone)`, convert to Instant, and call `Duration.between`. This calculation does not assume a day must have 24 hours.

Note that `atStartOfDay(zone)` means **the valid start of day per region rules**, not necessarily 00:00 with a fixed offset; in some regions a transition can happen right at the day boundary.

## 11. Storing data during an overlap: keep enough info to distinguish

Two transactions created during Berlin's overlap can share the exact same local timestamp:

```text
2026-10-25T02:30+02:00[Europe/Berlin]
2026-10-25T02:30+01:00[Europe/Berlin]
```

If **only LocalDateTime** is stored, both show 02:30 and it is impossible to tell which occurred earlier or later. For past events:

- Store **`Instant`** or a timestamp with clear Instant semantics in the system.
- Keep the **original ZoneId/offset** if needed for reporting, reconciliation, or display in the place of occurrence.
- If an API passes both offset and region, verify that the offset is **valid for the ZoneId at that local time**.
- Do not assume a database column `TIMESTAMP WITH TIME ZONE` necessarily stores the IANA region name; DB/driver behavior can vary.

If a **future** appointment commits to a local wall-clock time, you may need to store `LocalDateTime + ZoneId + policy` alongside the resolved Instant. When timezone data is updated, decide whether to keep the **fixed Instant** or keep the **committed local time** and recalculate the Instant.

## 12. Program 4: two different Instants, same local time

File **`OverlapInstantStorageDemo.java`** tests both offsets and round-trip serialization of `ISO_ZONED_DATE_TIME`.

```java
import java.time.*;
import java.time.format.*;

public class OverlapInstantStorageDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);
        ZonedDateTime first =
            ZonedDateTime.ofStrict(local, ZoneOffset.ofHours(2), berlin);
        ZonedDateTime second =
            ZonedDateTime.ofStrict(local, ZoneOffset.ofHours(1), berlin);

        String firstSerialized =
            first.format(DateTimeFormatter.ISO_ZONED_DATE_TIME);
        ZonedDateTime roundTrip =
            ZonedDateTime.parse(firstSerialized,
                DateTimeFormatter.ISO_ZONED_DATE_TIME);

        boolean sameWall = first.toLocalDateTime()
            .equals(second.toLocalDateTime());
        boolean differentInstants =
            !first.toInstant().equals(second.toInstant());
        boolean zoneRoundTrip = first.equals(roundTrip);
        boolean invalidBerlinOffset =
            berlin.getRules().isValidOffset(
                LocalDateTime.of(2026, 3, 29, 2, 30),
                ZoneOffset.ofHours(1));

        check(sameWall && differentInstants, "overlap double time");
        check(zoneRoundTrip, "keep region and offset");
        check(!invalidBerlinOffset, "gap not allowed");

        System.out.println("sameWall=" + sameWall);
        System.out.println("firstInstant=" + first.toInstant());
        System.out.println("secondInstant=" + second.toInstant());
        System.out.println("differentInstants=" + differentInstants);
        System.out.println("zoneRoundTrip=" + zoneRoundTrip);
        System.out.println("gapOffsetValid=" + invalidBerlinOffset);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 OverlapInstantStorageDemo.java
java OverlapInstantStorageDemo
```

**Verified stdout:**

```text
sameWall=true
firstInstant=2026-10-25T00:30:00Z
secondInstant=2026-10-25T01:30:00Z
differentInstants=true
zoneRoundTrip=true
gapOffsetValid=false
PASS
```

The two `ZonedDateTime` values share the same LocalDateTime but do not share the same Instant. Notably, an `OffsetDateTime` with offset +01:00 does not automatically guarantee its local time is valid **in the Berlin region**: you must verify region rules if business logic requires the region ID.

The code uses Java's formatter to test round-trip inside the same Java environment; if an API communicates with other languages, verify whether clients support zone syntax like `[Europe/Berlin]`. Do not send a date-time string without an offset if overlaps must be distinguished.

## 13. DST does not always shift by exactly one hour

Some regions have offset transitions of **30 minutes**. For example, `Australia/Lord_Howe` under the 2026 rules in the tested JDK:

- `2026-10-04T02:15` falls in a 30-minute gap.
- When resolved using default rules, 02:15 becomes 02:45.
- `2026-04-05T01:45` falls in an overlap.
- Valid offsets are +11:00 and +10:30.
- The two Instants for 01:45 are 30 minutes apart.

This disproves hardcoding `plusHours(1)` for every gap or assuming every overlap has two Instants exactly 3,600 seconds apart. Retrieve the actual length from `ZoneOffsetTransition.getDuration()` or rely on region-rule-aware APIs.

## 14. Program 5: 30-minute gap/overlap in Lord Howe

File **`NonHourDstShiftDemo.java`**:

```java
import java.time.*;
import java.time.zone.*;
import java.util.*;

public class NonHourDstShiftDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        ZoneId lordHowe = ZoneId.of("Australia/Lord_Howe");
        ZoneRules rules = lordHowe.getRules();

        LocalDateTime gap = LocalDateTime.of(2026, 10, 4, 2, 15);
        LocalDateTime overlap = LocalDateTime.of(2026, 4, 5, 1, 45);
        List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
        List<ZoneOffset> overlapOffsets = rules.getValidOffsets(overlap);
        ZoneOffsetTransition gapTransition = rules.getTransition(gap);
        ZoneOffsetTransition overlapTransition =
            rules.getTransition(overlap);

        check(gapOffsets.isEmpty() && gapTransition.isGap(),
              "half-hour spring gap");
        check(gapTransition.getDuration().equals(Duration.ofMinutes(30)),
              "gap duration 30 minutes");
        check(overlapOffsets.size() == 2
              && overlapTransition.isOverlap(),
              "half-hour fall overlap");
        check(overlapTransition.getDuration().equals(
            Duration.ofMinutes(-30)), "overlap -30 minutes");

        ZonedDateTime adjustedGap = gap.atZone(lordHowe);
        ZonedDateTime earlier = overlap.atZone(lordHowe);
        ZonedDateTime later = earlier.withLaterOffsetAtOverlap();
        Duration delta = Duration.between(
            earlier.toInstant(), later.toInstant());

        check(adjustedGap.toLocalTime().equals(LocalTime.of(2, 45)),
              "gap move forward half an hour");
        check(delta.equals(Duration.ofMinutes(30)),
              "overlap instants half hour apart");

        System.out.println("gapOffsets=" + gapOffsets);
        System.out.println("gapDuration=" + gapTransition.getDuration());
        System.out.println("gapAdjusted=" + adjustedGap);
        System.out.println("overlapOffsets=" + overlapOffsets);
        System.out.println("overlapDuration=" +
            overlapTransition.getDuration());
        System.out.println("earlier=" + earlier);
        System.out.println("later=" + later);
        System.out.println("instantDifference=" + delta);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 NonHourDstShiftDemo.java
java NonHourDstShiftDemo
```

**Verified stdout:**

```text
gapOffsets=[]
gapDuration=PT30M
gapAdjusted=2026-10-04T02:45+11:00[Australia/Lord_Howe]
overlapOffsets=[+11:00, +10:30]
overlapDuration=PT-30M
earlier=2026-04-05T01:45+11:00[Australia/Lord_Howe]
later=2026-04-05T01:45+10:30[Australia/Lord_Howe]
instantDifference=PT30M
PASS
```

`overlapDuration=PT-30M` has a negative sign because the offset **stepped back**, while `instantDifference=PT30M` is the positive interval between the two occurrences. Do not confuse the sign of a transition duration with the chronological order of the two Instants.

## 15. Recurring schedules during DST transitions

A scheduler "running **at 02:30 daily in Berlin**" cannot simply add a fixed real-time day:

1. Normal day: 02:30 has one Instant.
2. Gap day: 02:30 has **no** Instant; must skip, shift, or report an error.
3. Overlap day: 02:30 has **two** Instants; must choose one or both.
4. If regional laws change, future runs may need to be re-resolved according to business meaning.

A sound scheduler model usually includes **LocalTime**, **ZoneId**, run-date rules, a gap/overlap policy, and execution-history storage. If the requirement is "run once per local day", deduplication keys should not rely solely on the string `"02:30"`; use calendar date rules and job IDs. If the requirement is **twice during an overlap**, distinguish the two Instants/offsets.

**Do not replace civil-time scheduling with Thread.sleep for 24 hours or repeatedly adding a 24-hour Duration** if you want to keep the exact local wall-clock time across DST.

## 16. Preserve Instant or preserve wall time for future schedules?

Suppose a user books a future meeting using local time and zone. There are two types of commitment:

- **Fixed Instant:** the meeting takes place at an already-committed absolute point in time. Even if timezone rules change, the Instant stays the same; the displayed local time may shift.
- **Fixed wall time:** the meeting is always at the exact local wall-clock time in that region. If transition laws change, the application may have to recalculate the Instant from LocalDateTime + ZoneId.

Do not treat these two commitments as the same. If the application stores LocalDateTime, ZoneId, confirmed offset, and resolved Instant, decide **which field is the source of truth** when the timezone database updates.

IANA timezone rules in the JDK can be updated per local laws. Unit tests use Berlin/New York/Lord Howe on specific dates to demonstrate mechanics, but scheduling far into the future requires a tzdb-change management policy rather than assuming daylight saving laws are immutable.

## 17. Scheduling APIs must accept sufficient data

A request containing only:

```json
{"localStart": "2026-10-25T02:30"}
```

is **insufficient** to determine the appointment's Instant without knowing the ZoneId and chosen offset. A more concrete contract:

```json
{
  "localStart": "2026-10-25T02:30",
  "zoneId": "Europe/Berlin",
  "gapPolicy": "REJECT",
  "overlapChoice": "LATER"
}
```

After user confirmation, the response can send:

```json
{
  "localStart": "2026-10-25T02:30",
  "zoneId": "Europe/Berlin",
  "selectedOffset": "+01:00",
  "instant": "2026-10-25T01:30:00Z"
}
```

This is only an illustrative schema, not a mandatory JSON standard. A real API must check:

- Whether the ZoneId exists and is permitted for the location.
- Whether the offset is valid for that local time and ZoneId.
- On a gap, whether the user must pick again or shifting is allowed with notification.
- On an overlap, whether the user picks EARLIER/LATER or the system has a published policy.
- Which Instant/ZoneId/local time to persist for display, auditing, and future scheduling.
- Never silently use the server machine's timezone as the ZoneId for a user-submitted request.

## 18. Storing and computing intervals across DST

For past logs/transactions, **`Instant`** is a good choice for storing timeline events; keep zone/offset for display or auditing when needed.

To measure elapsed time between two resolved points:

```java
// start and end are already-resolved ZonedDateTimes.
Duration elapsed = Duration.between(
    start.toInstant(), end.toInstant());
```

Do not use `Duration.between(localStart, localEnd)` to assert elapsed hours for a shift spanning DST without a ZoneId. Two LocalDateTimes in an overlap can be equal while their two Instants are 30 or 60 minutes apart.

To filter all events belonging to a local day, use a **half-open** interval:

```java
// day is LocalDate, zone is the branch's ZoneId.
Instant start = day.atStartOfDay(zone).toInstant();
Instant endExclusive =
    day.plusDays(1).atStartOfDay(zone).toInstant();
// Select Instants in [start, endExclusive).
```

This approach neither assumes 24-hour days nor requires ending at 23:59:59.999. Near `LocalDate.MAX`, handle specially because you cannot add another day.

## 19. Essential test matrix

| Case | Condition | Expected verification |
| --- | --- | --- |
| Normal | Berlin 2026-02-12 09:00 | Has one offset |
| Gap Berlin | 2026-03-29 02:30 | Has zero offsets |
| Gap + REJECT | Shifting not allowed | Clear validation error/exception |
| Gap + SHIFT_FORWARD | Shifting allowed | 03:30 in Berlin under test rules |
| Overlap Berlin | 2026-10-25 02:30 | Two offsets |
| Overlap + REJECT | Explicit choice required | Does not auto-commit Instant |
| Overlap + EARLIER | Pick earlier occurrence | 00:30Z |
| Overlap + LATER | Pick later occurrence | 01:30Z |
| Same wall time | Two overlap ZonedDateTimes | Equal LocalDateTime, distinct Instants |
| ofStrict with gap | Offset +01:00 | Throws DateTimeException |
| Lord Howe gap | 2026-10-04 02:15 | 30-minute gap |
| Lord Howe overlap | 2026-04-05 01:45 | Two offsets, 30 minutes apart |
| Spring DST day | New York 2026-03-08 | 23 real hours |
| Fall DST day | New York 2026-11-01 | 25 real hours |
| Add calendar day | plusDays(1) | Preserves local time per rules |
| Add real hours | plus(Duration.ofHours(24)) | Increases by exactly 24 hours |
| API missing zone | Only localDateTime | Cannot resolve accurately |
| API invalid zone offset | Client sends invalid offset | `isValidOffset=false` or `ofStrict` rejects |
| DB round-trip | Two overlap events | Preserves Instant difference |
| Scheduler gap | 02:30 daily | Follows skip/shift policy |
| Scheduler overlap | 02:30 daily | Follows run once/twice policy |
| Update tzdb | Region rules change | Respects wall-time vs. Instant commitment |

**Do not only test cases where parsing a LocalDateTime fails.** 02:30 inside a gap is still a valid LocalDateTime; the failure only arises when combining it with a ZoneId and checking region rules.

## 20. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using LocalDateTime as an Instant | Lacks zone/offset | Resolve, store Instant when appropriate |
| Calling atZone and treating it as strict validation | Gaps may be shifted | `getValidOffsets`/`ofStrict` |
| Assuming overlap has only one 02:30 | Two valid Instants exist | Explicitly select offset |
| Storing bare local time for logs | Loses event ordering | Instant and zone context |
| Using fixed ZoneOffset for DST region schedules | Lacks region rules | IANA ZoneId |
| Using systemDefault for client data | Server zone may differ | ZoneId from contract |
| Hardcoding a one-hour DST shift | Some regions shift 30 minutes | `ZoneOffsetTransition` |
| Adding 24 hours to keep daily local time | Drifts across DST | Calendar ops + policy |
| Recurring schedule without gap/overlap policy | Missed runs or duplicate runs | Define skip/shift/once/twice |
| Comparing LocalDateTime to compute real duration | Missing offset in gap/overlap | Duration between Instants |
| Thinking DB always stores region zone | May only store UTC/offset | Verify mapping and store ZoneId separately |
| Trusting any client-sent offset as valid | May not match ZoneRules | `isValidOffset`/`ofStrict` |
| Treating tzdb as never changing | Region laws can update | Check versions and policies |
| Testing only normal days | Misses 0/2-offset states | Test gap, overlap, normal |
| Assuming every ZoneId has DST | Many regions do not switch clocks | Use specific `ZoneRules` |

## 21. Applied exercises

**Exercise 1 — gapped schedule:** user picks 02:30 on 2026-03-29 in Berlin; policy disallows shifting.  
**Answer:** check `getValidOffsets`, see empty list, reject, and suggest valid times.

**Exercise 2 — choosing the second occurrence:** user picks 02:30 on 2026-10-25 in Berlin and confirms the later occurrence.  
**Answer:** offset +01:00, Instant `2026-10-25T01:30:00Z`.

**Exercise 3 — two transactions at the same 02:30:** one transaction has offset +02:00, one has +01:00. Are they the same timestamp?  
**Answer:** no. The two Instants are one hour apart. Never merge events just because their local times match.

**Exercise 4 — "09:00 every day in New York":** should you add Duration of 24 hours to find the next occurrence?  
**Answer:** no, if 09:00 local must be kept. Compute the next calendar date in ZoneId and resolve per policy.

**Exercise 5 — 30-minute gap:** 02:15 in Lord Howe on the spring-forward day. Should you always add one hour?  
**Answer:** no. The transition is only 30 minutes; if shifting is allowed, apply the actual gap duration.

**Exercise 6 — calculating work hours:** a shift spans DST, and payroll pays by actual elapsed time. What should you use?  
**Answer:** resolve both endpoints to Instants then compute `Duration.between`, rather than subtracting wall-clock hours.

**Exercise 7 — choosing what data to store:** a future appointment must always be at 09:00 Berlin time even if timezone rules change.  
**Answer:** preserve LocalDateTime, ZoneId, and policy; consider re-resolving Instant when rules change.

**Exercise 8 — client-supplied offset:** a client sends LocalDateTime 02:30 on 2026-03-29 in Berlin with offset +01:00. Should you use it right away?  
**Answer:** no. Check `isValidOffset` or `ofStrict`; that offset is invalid in that gap.

## 22. Self-check questions

**1. How many elements does getValidOffsets return in a gap, normal time, and overlap?**  
0, 1, and 2 respectively.

**2. Why can LocalDateTime 02:30 still be created inside a gap?**  
Because LocalDateTime carries no timezone rules. It only becomes invalid when attached to a specific region/date.

**3. What does atZone do in a gap?**  
It can shift the wall-clock time forward by the gap duration, per API rules.

**4. Which offset does atZone choose in an overlap when there is no other preference?**  
The offset for the earlier occurrence on the timeline.

**5. How does ofStrict differ from atZone?**  
`ofStrict` only accepts a valid local, offset, and zone triple; it does not silently shift the time.

**6. Must DST always shift by exactly 60 minutes?**  
No. There is the 30-minute example in Lord Howe.

**7. Does plusDays(1) always equal 24 real hours?**  
No; spring/fall DST days can be 23 or 25 hours long.

**8. When comparing two events that already happened, what should you use?**  
Instant or timestamps converted to valid Instants.

**9. Does a "02:30 daily" schedule always run once?**  
No; a gap day may have no 02:30, and an overlap day may have two.

**10. Should timezone rules be treated as permanently unchanging in the future?**  
No. Keep in mind tzdb data can change and product rules must be clear.

## Official Java SE 8 documentation

- [java.time package](https://docs.oracle.com/javase/8/docs/api/java/time/package-summary.html) — supported temporal model.
- [ZoneId](https://docs.oracle.com/javase/8/docs/api/java/time/ZoneId.html) — region identity and regional rules.
- [ZoneRules](https://docs.oracle.com/javase/8/docs/api/java/time/zone/ZoneRules.html) — `getValidOffsets`, `getTransition`, `isValidOffset`.
- [ZoneOffsetTransition](https://docs.oracle.com/javase/8/docs/api/java/time/zone/ZoneOffsetTransition.html) — gap, overlap, duration, and before/after offsets.
- [LocalDateTime](https://docs.oracle.com/javase/8/docs/api/java/time/LocalDateTime.html) — local time and `atZone`.
- [ZonedDateTime](https://docs.oracle.com/en/java/javase/8/docs/api/java/time/ZonedDateTime.html) — `ofStrict`, `ofLocal`, overlap offset selection.
- [ZoneOffset](https://docs.oracle.com/javase/8/docs/api/java/time/ZoneOffset.html) — UTC offset.
- [Instant](https://docs.oracle.com/javase/8/docs/api/java/time/Instant.html) — point on the timeline.
- [Duration](https://docs.oracle.com/javase/8/docs/api/java/time/Duration.html) and [Period](https://docs.oracle.com/javase/8/docs/api/java/time/Period.html) — elapsed duration and calendar amounts.

**Remember:** a `LocalDateTime` paired with a `ZoneId` can correspond to **zero, one, or two Instants**. Gaps require deciding to reject/shift/skip; overlaps require deciding earlier/later/run once or twice. Use `ZoneRules` to detect, `ofStrict` to confirm, `Instant` to compare and store past events, and distinguish a calendar day from exactly 24 hours.

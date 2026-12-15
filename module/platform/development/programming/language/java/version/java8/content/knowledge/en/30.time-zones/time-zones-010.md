# Testing Transition Boundaries and Time-Zone Rule Changes in Java

## 1. Learning objectives

Subtle time bugs rarely hide in a statement that adds minutes; instead, they stem from assuming that **every local time occurs exactly once** and **time-zone rules never change**. In some time zones, clocks springing forward leave an interval of local time **non-existent** (*gap*); clocks falling back cause an interval of local time to **occur twice** (*overlap*). Regulations governing time zones and daylight saving time (DST) can also be changed by authorities, then updated in the IANA TZDB database and new JDK releases.

With modern Java, you can accurately test these scenarios using `java.time`, especially `ZoneId`, `ZoneRules`, `ZoneOffsetTransition`, `LocalDateTime`, `ZonedDateTime`, `Instant`, and `Clock`.

After this lesson, you can:

- Distinguish an **instant on the timeline** from **local date-time** and **UTC offset**.
- Determine whether a local time has **0, 1, or 2 valid offsets** using `ZoneRules.getValidOffsets`.
- Handle non-existent times with intentional **reject** or **adjust** policies; test the default behavior of `LocalDateTime.atZone`.
- Resolve repeated times using **earlier/later** offsets or requiring explicit user selection.
- Write tests for **before, right at, and after** transition instants (including down to nanosecond boundaries).
- Compare calendar addition `plusDays(1)` with duration addition `plusHours(24)` across clock-change days.
- Test time-zone rule changes using **synthetic ZoneRules**, independent of the machine's installed TZDB version.
- Test code reading current time via `Clock.fixed` instead of `Thread.sleep` or OS dependence.
- Design regression tests and TZDB/JDK update processes without "nailing down" future rules that remain subject to change.

The core APIs were introduced in Java 8 and **remain supported**. Standalone programs in this lesson use **Java 17+** (with `List.of` from Java 9); only examples with verifiable timestamps and outputs are used. Historical scenarios in `Europe/Paris` (2024) and `Pacific/Apia` (2011) serve as illustrations, **not** predictions that future policies of those regions will stay the same.

## 2. One instant, yet potentially two readings of "local time"

An `Instant` pinpoints a unique spot on the UTC timeline. Passing an Instant into a `ZoneId` causes Java to apply the region's rules at that instant to compute date, time, and offset. The **Instant → ZonedDateTime** direction is unambiguous for a known rule set.

The reverse direction **LocalDateTime + ZoneId → Instant** can be ambiguous because `LocalDateTime` contains no offset:

| Situation | Valid offset count | Local time example | Business meaning |
| --- | ---: | --- | --- |
| **Normal** | 1 | Paris `2024-05-01T12:00` | Exactly one way to map to UTC |
| **Gap** | 0 | Paris `2024-03-31T02:30` | This time does not exist under region rules |
| **Overlap** | 2 | Paris `2024-10-27T02:30` | This time occurs twice, at two different instants |

In Paris under rules effective in 2024:

```text
Spring forward — 2024-03-31:
01:59:59.999...+01:00 → 03:00:00+02:00
No 02:00 through 02:59:59.999... exists in local time.

Fall back — 2024-10-27:
02:59:59.999...+02:00 → 02:00:00+01:00
The 02:00–02:59 range occurs first (+02:00)
and a second time (+01:00).
```

This does not mean UTC time breaks or runs backward. **The Instant timeline stays continuous**. It is the mapping onto local clocks that skips or repeats.

**Do not confuse `ZoneOffset.ofHours(1)` with `ZoneId.of("Europe/Paris")`.** An offset is merely a fixed shift, whereas a region zone uses time-dependent rules. If you only test a fixed offset, you skip the exact problem needing testing: offsets changing over time.

## 3. APIs to master

| API | Purpose |
| --- | --- |
| `ZoneId.of("Europe/Paris")` | Pick a region time zone; retrieve rules with `getRules()` |
| `ZoneRules.getValidOffsets(LocalDateTime)` | Return 0/1/2 valid offsets for a local time |
| `ZoneRules.getTransition(LocalDateTime)` | Return transition involving local time in gap/overlap; outside those, usually `null` |
| `ZoneRules.isValidOffset(LocalDateTime, ZoneOffset)` | Check whether a chosen offset is actually valid |
| `ZoneRules.nextTransition(Instant)` | Next transition **after** the passed instant |
| `ZoneRules.previousTransition(Instant)` | Most recent transition **before** the passed instant |
| `ZoneOffsetTransition.isGap()/isOverlap()` | Classify transition type |
| `ZoneOffsetTransition.getInstant()` | UTC instant where the transition takes effect |
| `ZoneOffsetTransition.getOffsetBefore()/getOffsetAfter()` | Offsets on both sides |
| `ZoneOffsetTransition.getDuration()` | Local-clock shift duration (can be positive/negative) |
| `LocalDateTime.atZone(zone)` | Build `ZonedDateTime` with default resolution policy |
| `ZonedDateTime.ofStrict(local, offset, zone)` | **Strictly check** local + offset against region rules; throws exception if invalid |
| `ZonedDateTime.ofLocal(local, zone, preferredOffset)` | Keep preferred offset if valid; otherwise apply default policy |
| `withEarlierOffsetAtOverlap()/withLaterOffsetAtOverlap()` | Choose first/second occurrence of a repeated time |
| `Clock.fixed(instant, zone)` | Simulate "now" at a fixed instant, making unit tests deterministic |

`ZoneRules.getOffset(LocalDateTime)` is a convenience method, **not a validity checker**. In a gap or overlap, it returns a "best-fit" offset (typically the pre-transition offset), insufficient to tell whether the time exists or is ambiguous. When correctness matters, use `getValidOffsets` and `getTransition`.

## 4. Writing the first check: 0, 1, or 2 offsets

Save as `DstBoundaryClassificationDemo.java`:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.zone.ZoneRules;
import java.util.List;

public class DstBoundaryClassificationDemo {
    private static void show(ZoneRules rules,
                             String label,
                             String localText) {
        LocalDateTime local = LocalDateTime.parse(localText);
        List<java.time.ZoneOffset> valid =
                rules.getValidOffsets(local);
        System.out.println(label + " = " + valid.size()
                + " " + valid);
    }

    public static void main(String[] args) {
        ZoneRules paris =
                ZoneId.of("Europe/Paris").getRules();

        show(paris, "beforeGap", "2024-03-31T01:59");
        show(paris, "inGap", "2024-03-31T02:30");
        show(paris, "afterGap", "2024-03-31T03:00");
        show(paris, "normal", "2024-05-01T12:00");
        show(paris, "inOverlap", "2024-10-27T02:30");
        show(paris, "afterOverlap", "2024-10-27T03:00");
    }
}
```

Compile and run:

```bash
javac DstBoundaryClassificationDemo.java
java DstBoundaryClassificationDemo
```

Stdout under 2024 Paris historical data:

```text
beforeGap = 1 [+01:00]
inGap = 0 []
afterGap = 1 [+02:00]
normal = 1 [+02:00]
inOverlap = 2 [+02:00, +01:00]
afterOverlap = 1 [+01:00]
```

Explanation:

1. In spring, `02:30` **does not exist** in Paris, so the offset list is empty.
2. After springing forward, `03:00` already carries offset `+02:00`.
3. In autumn, `02:30` has **two valid offsets**. `+02:00` is the occurrence before falling back, `+01:00` is the one after.
4. After `03:00` on the fall-back day, only `+01:00` remains.

**A minimal test suite** for a transition does not just test "day before/day after"; it must test right before, right after, **inside the gap/overlap**, and a normal day. For zones that do not switch offsets within a year, these situations may not arise; never assume every `ZoneId` observes DST.

## 5. Gap: how does Java resolve non-existent times?

With `LocalDateTime.parse("2024-03-31T02:30")` and `Europe/Paris`, Java cannot pinpoint an instant keeping the local time verbatim, because `02:30` never happened in this zone.

The default behavior of `local.atZone(zone)` is to **push the local time forward by the gap duration**. In this example, `02:30` becomes `03:30+02:00`. This policy is handy for certain display tasks, yet may **not** match business requirements: e.g., an exact-time wire transfer, medical appointment, or local cutoff rule may need to **reject** the input.

To reject instead of auto-adjusting, check `getValidOffsets(local).isEmpty()` or use `ZonedDateTime.ofStrict(...)` with a user-supplied offset.

Save `DstGapPolicyDemo.java`:

```java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;

public class DstGapPolicyDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");
        ZoneRules rules = paris.getRules();
        LocalDateTime local =
                LocalDateTime.of(2024, 3, 31, 2, 30);

        ZoneOffsetTransition transition =
                rules.getTransition(local);

        System.out.println("valid = " +
                rules.getValidOffsets(local));
        System.out.println("gap = " + transition.isGap());
        System.out.println("from = " +
                transition.getDateTimeBefore());
        System.out.println("to = " +
                transition.getDateTimeAfter());
        System.out.println("duration = " +
                transition.getDuration());

        ZonedDateTime adjusted = local.atZone(paris);
        System.out.println("adjusted = " + adjusted);

        try {
            ZonedDateTime.ofStrict(
                    local, ZoneOffset.ofHours(1), paris);
            System.out.println("unexpected");
        } catch (DateTimeException ex) {
            System.out.println("strict rejected gap");
        }
    }
}
```

```bash
javac DstGapPolicyDemo.java
java DstGapPolicyDemo
```

```text
valid = []
gap = true
from = 2024-03-31T02:00
to = 2024-03-31T03:00
duration = PT1H
adjusted = 2024-03-31T03:30+02:00[Europe/Paris]
strict rejected gap
```

Policy choices:

- **Reject:** input of a non-existent local time must be rejected and the user asked to select a valid time.
- **Shift forward:** if permitted by business rules, advance by the gap duration. Surface this policy transparently, avoiding silent "time edits" in sensitive ledgers.
- **Anchor to next valid instant:** some problems require running right at the transition instant rather than preserving the minute offset after the gap; this is **a different policy** from `atZone` and needs dedicated code using `ZoneOffsetTransition.getInstant()`.
- **Use Instant:** if the event is already anchored by a UTC timestamp, never round-trip through LocalDateTime and resolve ambiguity; `instant.atZone(zone)` has no gap problem in the display direction.

**Never call `rules.getOffset(local)` and assume `local` is valid.** In a gap, this method can return the pre-transition offset even though no instant corresponds to that local time under region rules.

## 6. Overlap: repeated times require a policy for which occurrence

In an overlap, `LocalDateTime.of(2024,10,27,2,30)` in Paris can pair with:

- `+02:00`: the earlier occurrence on the timeline.
- `+01:00`: the later occurrence on the timeline, **60 real minutes after the first**.

`local.atZone(zone)` usually selects the earlier offset (`+02:00` in the example). You can switch via `withEarlierOffsetAtOverlap()` or `withLaterOffsetAtOverlap()`, or use `ZonedDateTime.ofStrict(local, preferredOffset, zone)` to verify the exact offset the user chose.

Save `DstOverlapPolicyDemo.java`:

```java
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public class DstOverlapPolicyDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");
        LocalDateTime local =
                LocalDateTime.of(2024, 10, 27, 2, 30);

        ZonedDateTime defaultChoice = local.atZone(paris);
        ZonedDateTime earlier =
                defaultChoice.withEarlierOffsetAtOverlap();
        ZonedDateTime later =
                defaultChoice.withLaterOffsetAtOverlap();

        System.out.println("default = " + defaultChoice);
        System.out.println("earlier = " + earlier);
        System.out.println("later = " + later);
        System.out.println("earlierUTC = " +
                earlier.toInstant());
        System.out.println("laterUTC = " +
                later.toInstant());
        System.out.println("elapsedMinutes = " +
                Duration.between(
                        earlier.toInstant(),
                        later.toInstant()).toMinutes());
        System.out.println("sameLocal = " +
                earlier.toLocalDateTime().equals(
                        later.toLocalDateTime()));
        System.out.println("strictLater = " +
                ZonedDateTime.ofStrict(
                        local, ZoneOffset.ofHours(1), paris));
    }
}
```

```bash
javac DstOverlapPolicyDemo.java
java DstOverlapPolicyDemo
```

```text
default = 2024-10-27T02:30+02:00[Europe/Paris]
earlier = 2024-10-27T02:30+02:00[Europe/Paris]
later = 2024-10-27T02:30+01:00[Europe/Paris]
earlierUTC = 2024-10-27T00:30:00Z
laterUTC = 2024-10-27T01:30:00Z
elapsedMinutes = 60
sameLocal = true
strictLater = 2024-10-27T02:30+01:00[Europe/Paris]
```

**Business policy must state clearly:** is booking `02:30` in an overlap the first or second pass? For financial transactions, execution schedules, or event logs, store **`Instant` or `OffsetDateTime` with the chosen offset** so you never have to guess again. If the user supplies no offset and business rules have no valid default, **requiring an explicit choice** is better than choosing silently.

## 7. Boundaries at the instant level: before, right at, and after transition

When writing exact boundary tests, instead of relying on an ambiguous `LocalDateTime`, pick the **UTC instant** where the transition takes effect. In 2024 Paris data:

- Spring forward starts: `2024-03-31T01:00:00Z`.
- Fall back starts: `2024-10-27T01:00:00Z`.

`ZoneRules.nextTransition(instant)` and `previousTransition(instant)` find the corresponding instant for the zone data the system actually uses. Pay close attention to **"after"** and **"before"**: these methods do not treat the passed-in instant itself as included.

Save `TransitionInstantDemo.java`:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.zone.ZoneRules;

public class TransitionInstantDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");
        ZoneRules rules = paris.getRules();

        Instant spring =
                Instant.parse("2024-03-31T01:00:00Z");
        Instant autumn =
                Instant.parse("2024-10-27T01:00:00Z");

        System.out.println("springBefore = " +
                spring.minusNanos(1).atZone(paris));
        System.out.println("springAt = " +
                spring.atZone(paris));
        System.out.println("springAfter = " +
                spring.plusNanos(1).atZone(paris));

        System.out.println("autumnBefore = " +
                autumn.minusNanos(1).atZone(paris));
        System.out.println("autumnAt = " +
                autumn.atZone(paris));

        System.out.println("next = " +
                rules.nextTransition(
                        Instant.parse("2024-03-30T00:00:00Z"))
                        .getInstant());
        System.out.println("previous = " +
                rules.previousTransition(
                        Instant.parse("2024-11-01T00:00:00Z"))
                        .getInstant());
    }
}
```

```bash
javac TransitionInstantDemo.java
java TransitionInstantDemo
```

```text
springBefore = 2024-03-31T01:59:59.999999999+01:00[Europe/Paris]
springAt = 2024-03-31T03:00+02:00[Europe/Paris]
springAfter = 2024-03-31T03:00:00.000000001+02:00[Europe/Paris]
autumnBefore = 2024-10-27T02:59:59.999999999+02:00[Europe/Paris]
autumnAt = 2024-10-27T02:00+01:00[Europe/Paris]
next = 2024-03-31T01:00:00Z
previous = 2024-10-27T01:00:00Z
```

**At the transition boundary,** the transition instant itself already belongs to the **after** offset. Any point before the transition—even by 1 ns—still uses the **before** offset. Expressing timestamps at nanosecond precision does not imply real system clocks have 1-ns resolution; here all instants are **constructed deterministically** so the test accurately reflects library rules.

A fixed `ZoneId` may have no next transition. `nextTransition`/`previousTransition` may return `null` when none is found, so general code must never call `getInstant()` directly without confirming a non-null result.

## 8. Calendar addition vs. duration addition under DST

A classic mistake is equating "one local calendar day" with "exactly 24 elapsed hours." On the 2024 spring-forward day in Paris, the span from **12:00 on 2024-03-30** to **12:00 on 2024-03-31** is only **23 real hours**; on the fall-back day, the same clock-to-clock span across a day is **25 real hours**.

- `zoned.plusDays(1)`: adds **one day on the local timeline**, then resolves under region rules.
- `zoned.plusHours(24)`: adds **24 real hours on the instant timeline**, which can yield a different local clock time.
- `Duration.ofDays(1)` represents a span of exactly 24 hours, not every "calendar day."
- `Period.ofDays(1)` uses calendar units, suited for local calendar day addition rules.

Save `DstArithmeticDemo.java`:

```java
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class DstArithmeticDemo {
    private static void show(String label,
                             ZonedDateTime start) {
        ZonedDateTime calendar = start.plusDays(1);
        ZonedDateTime elapsed = start.plusHours(24);

        System.out.println(label + " calendar = " + calendar);
        System.out.println(label + " elapsed = " + elapsed);
        System.out.println(label + " calendarHours = " +
                Duration.between(
                        start.toInstant(),
                        calendar.toInstant()).toHours());
        System.out.println(label + " elapsedHours = " +
                Duration.between(
                        start.toInstant(),
                        elapsed.toInstant()).toHours());
    }

    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        show("spring", LocalDateTime.of(
                2024, 3, 30, 12, 0).atZone(paris));
        show("autumn", LocalDateTime.of(
                2024, 10, 26, 12, 0).atZone(paris));
    }
}
```

```bash
javac DstArithmeticDemo.java
java DstArithmeticDemo
```

```text
spring calendar = 2024-03-31T12:00+02:00[Europe/Paris]
spring elapsed = 2024-03-31T13:00+02:00[Europe/Paris]
spring calendarHours = 23
spring elapsedHours = 24
autumn calendar = 2024-10-27T12:00+01:00[Europe/Paris]
autumn elapsed = 2024-10-27T11:00+01:00[Europe/Paris]
autumn calendarHours = 25
autumn elapsedHours = 24
```

**Choose by business requirement:**

- Delivery schedule "every day at 12:00 local" → add days in the zone or build each day from `LocalDate` + `LocalTime` + `ZoneId`.
- Timeout "after exactly 24 hours" → duration `Duration.ofHours(24)` / `plusHours(24)`.
- Revenue report "by local day" → determine day boundaries in the region; **do not** assume every day is 86,400 seconds.

Clock-change days do not have to shift by ±1 hour. Some places have shifted offsets by 30 minutes, multiple hours, or **skipped an entire calendar day**; code should never hardcode transition lengths to 3,600 seconds.

## 9. Testing with `Clock.fixed` instead of relying on real wall time

If a service calls `ZonedDateTime.now()` directly, tests depend on execution time and the machine's default zone. Inject `Clock` instead:

```java
ZonedDateTime now = ZonedDateTime.now(clock);
```

*This is a snippet; `clock` must be supplied from outside and declared with the appropriate type.*

In unit tests, use `Clock.fixed(instant, zone)` to construct moments on both sides of a transition. Because the input is an **Instant**, there is no ambiguity over whether the clock is in the "first" or "second" pass of a repeated hour.

Save `FixedClockTransitionDemo.java`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class FixedClockTransitionDemo {
    private static ZonedDateTime read(Instant instant,
                                      ZoneId zone) {
        Clock fake = Clock.fixed(instant, zone);
        return ZonedDateTime.now(fake);
    }

    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");
        Instant justBefore =
                Instant.parse("2024-03-31T00:59:59Z");
        Instant atTransition =
                Instant.parse("2024-03-31T01:00:00Z");

        ZonedDateTime before = read(justBefore, paris);
        ZonedDateTime after = read(atTransition, paris);

        System.out.println("before = " + before);
        System.out.println("after = " + after);
        System.out.println("elapsedSeconds = " +
                Duration.between(
                        before.toInstant(),
                        after.toInstant()).toSeconds());
        System.out.println("clockHourJumped = " +
                (after.getHour() - before.getHour()));
    }
}
```

```bash
javac FixedClockTransitionDemo.java
java FixedClockTransitionDemo
```

```text
before = 2024-03-31T01:59:59+01:00[Europe/Paris]
after = 2024-03-31T03:00+02:00[Europe/Paris]
elapsedSeconds = 1
clockHourJumped = 2
```

Although local clocks jumped from hour 1 to hour 3, **only 1 real second** elapsed. This test is deterministic, needs no `Thread.sleep`, and passes even if the machine runs in a time zone other than Paris.

**Remember:** `Clock.fixed` mocks the current point in time, it does not create or alter region rules. If the JDK/TZDB alters a zone's rules, `ZonedDateTime.now(fixedClock)` results may change for future instants. To test rule-change policies independently of TZDB, see synthetic `ZoneRules` in Section 12.

## 10. Strict vs. default policies must be tested separately

`LocalDateTime.atZone(zone)` resolves input *best-effort*: on a gap, it pushes forward; on an overlap, it typically chooses the earlier offset if there is no prior offset to retain. `ZonedDateTime.ofStrict(local, offset, zone)` **only accepts** a valid local and offset under the rules, never auto-picking on behalf of the user.

`ZonedDateTime.ofLocal(local, zone, preferredOffset)` retains the preferred offset if valid for `local`; if invalid or `null`, it applies the default selection. It is **not a strict validator**.

Save `StrictResolutionDemo.java`:

```java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

public class StrictResolutionDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");
        LocalDateTime ambiguous =
                LocalDateTime.of(2024, 10, 27, 2, 30);

        ZonedDateTime preferredLater =
                ZonedDateTime.ofLocal(
                        ambiguous, paris, ZoneOffset.ofHours(1));
        ZonedDateTime invalidPreferred =
                ZonedDateTime.ofLocal(
                        ambiguous, paris, ZoneOffset.ofHours(3));

        System.out.println("preferredLater = " + preferredLater);
        System.out.println("invalidFallsBack = " +
                invalidPreferred);
        System.out.println("strictLater = " +
                ZonedDateTime.ofStrict(
                        ambiguous, ZoneOffset.ofHours(1), paris));

        try {
            ZonedDateTime.ofStrict(
                    ambiguous, ZoneOffset.ofHours(3), paris);
            System.out.println("unexpected");
        } catch (DateTimeException ex) {
            System.out.println("strictRejectedInvalidOffset");
        }
    }
}
```

```bash
javac StrictResolutionDemo.java
java StrictResolutionDemo
```

```text
preferredLater = 2024-10-27T02:30+01:00[Europe/Paris]
invalidFallsBack = 2024-10-27T02:30+02:00[Europe/Paris]
strictLater = 2024-10-27T02:30+01:00[Europe/Paris]
strictRejectedInvalidOffset
```

Lesson: if a user sends `2024-10-27T02:30` with offset `+03:00` yet the zone is Paris, do **not** silently accept another instant via fallback when policy requires validation. Use `ofStrict` or `isValidOffset` to report an exact error.

### 10.1. Be careful when parsing strings containing both offset and zone

An ISO-8601 string like `2024-10-27T02:30+01:00[Europe/Paris]` contains **both an offset and a region zone**. `ZonedDateTime.parse` can use the offset to determine the instant and then derive the zone's valid local time. Do not assume every string carrying a zone-mismatched offset will be strictly rejected.

If the API contract mandates "local + offset must match zone rules", parse into the needed components and check with `ZonedDateTime.ofStrict` and an explicit validation policy. Do not rely solely on whether `parse` throws an exception.

## 11. A transition does not have to be exactly one hour long

Notable historical example: `Pacific/Apia` skipped the local date **2011-12-30** when changing its offset. At `2011-12-30T12:00`, there is no valid offset, and the transition spans **24 hours**, not 1 hour.

Save `ApiaDateSkipDemo.java`:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;

public class ApiaDateSkipDemo {
    public static void main(String[] args) {
        ZoneId apia = ZoneId.of("Pacific/Apia");
        ZoneRules rules = apia.getRules();
        LocalDateTime skipped =
                LocalDateTime.of(2011, 12, 30, 12, 0);

        ZoneOffsetTransition transition =
                rules.getTransition(skipped);

        System.out.println("valid = " +
                rules.getValidOffsets(skipped));
        System.out.println("gap = " + transition.isGap());
        System.out.println("duration = " +
                transition.getDuration());
        System.out.println("resolved = " +
                skipped.atZone(apia));
    }
}
```

```bash
javac ApiaDateSkipDemo.java
java ApiaDateSkipDemo
```

```text
valid = []
gap = true
duration = PT24H
resolved = 2011-12-31T12:00+14:00[Pacific/Apia]
```

**From this example:** never hardcode `local.plusHours(1)` to handle every gap. To follow the "shift by exact gap duration" policy, read `ZoneOffsetTransition.getDuration()`. To run at the **first valid instant after the transition**, use `getInstant()` and convert to the zone; that can be a different time from preserving the minute of an input inside the gap.

Global system tests also need transitions that are **not at 02:00**, non-whole-hour offset changes, and regions with diverse political histories. Do not copy the assumption "DST is always Sunday at 02:00" from Paris to another region.

## 12. Testing **rule changes** with synthetic ZoneRules

When production code depends on the IANA TZDB version, guessing future rules is risky: governments can shift DST, alter standard offsets, or abolish DST. A regression test that hardcodes "date X of 2035 Paris definitely jumps clocks" can fail after a JDK data update, **even though the application code is still right**.

To test **rule-change handling logic** deterministically, use `ZoneRules.of(...)` and `ZoneOffsetTransition.of(...)` to construct two synthetic rule sets:

- Version A: fixed offset `+01:00`.
- Version B: at a simulated point in 2030, transitions from `+01:00` to `+02:00`, creating a 1-hour gap.

The example **does not claim** Paris or any country will actually switch clocks under this rule in 2030. The goal is to test how the application reacts to **two different rule sets**.

Save `SyntheticRuleChangeDemo.java`:

```java
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;
import java.util.List;

public class SyntheticRuleChangeDemo {
    public static void main(String[] args) {
        ZoneOffset before = ZoneOffset.ofHours(1);
        ZoneOffset after = ZoneOffset.ofHours(2);

        ZoneOffsetTransition transition =
                ZoneOffsetTransition.of(
                        LocalDateTime.of(2030, 3, 31, 2, 0),
                        before, after);

        ZoneRules versionA = ZoneRules.of(before);
        ZoneRules versionB = ZoneRules.of(
                before, before,
                List.of(), List.of(transition), List.of());

        LocalDateTime candidate =
                LocalDateTime.of(2030, 3, 31, 2, 30);

        System.out.println("versionA = " +
                versionA.getValidOffsets(candidate));
        System.out.println("versionB = " +
                versionB.getValidOffsets(candidate));
        System.out.println("becameGap = " +
                versionB.getValidOffsets(candidate).isEmpty());
        System.out.println("syntheticDuration = " +
                transition.getDuration());
        System.out.println("syntheticBefore = " +
                transition.getOffsetBefore());
        System.out.println("syntheticAfter = " +
                transition.getOffsetAfter());
    }
}
```

```bash
javac SyntheticRuleChangeDemo.java
java SyntheticRuleChangeDemo
```

```text
versionA = [+01:00]
versionB = []
becameGap = true
syntheticDuration = PT1H
syntheticBefore = +01:00
syntheticAfter = +02:00
```

For the same local timestamp, rule set A has **1** valid offset while set B has **0**. Hence results changing after a law update is **not necessarily a parser bug**. What should be tested is whether code defines handling **according to the active ruleset**, notifies when future appointments change instants, and has a version/rule policy mechanism.

`ZoneRules` is only a rule set, **not an automatically registered `ZoneId`**. Never install fake rules as "Paris's real timezone" or force `ZoneRulesProvider.registerProvider` inside an application just to run unit tests. For tests of a service taking `ZoneId`, extract the `local → result` conversion against `ZoneRules` into a pure function so synthetic rules can be passed in, then run separate integration tests with real `ZoneId`s.

### 12.1. Why are synthetic tests important?

They catch bugs such as:

- Code accessing `validOffsets.get(0)` without checking for an empty list.
- Code assuming gaps are always one hour.
- Code storing an offset from an old calculation and applying it to future schedules after rules change.
- Code treating `LocalDateTime + ZoneId` as always a unique instant.
- Code lacking a workflow/notification path when stored schedules shift instants due to a tzdb upgrade.

Specifically, when storing recurring schedules, store **local time + region zone + business rule**, while concrete instants may have to be **recomputed for future dates** when tzdb changes. For schedules committed as "an exact instant on the timeline", store Instant and treat offset as merely presentation. Those are two distinct policies.

## 13. TZDB/JDK updates: testing real data and future rules

Time-zone data typically comes from IANA TZDB via Java's provider. Each JDK release can bundle a different TZDB version; Java updates may adjust history or future projections when new information emerges.

`ZoneRulesProvider.getVersions(zoneId)` lets you query the versions a provider supplies for a region zone. **Do not assume a provider must keep the entire history of versions**; many systems only supply the currently packaged version. `ZoneRulesProvider.refresh()` is a mechanism for providers capable of dynamic updates, yet **the JDK's default provider does not support dynamic rule refreshing** per Javadoc; do not call `refresh()` expecting all containers/JVMs to swap rules without implementing a custom mechanism.

Save `ZoneRulesProviderDemo.java`:

```java
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRulesProvider;
import java.util.NavigableMap;

public class ZoneRulesProviderDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");
        NavigableMap<String, java.time.zone.ZoneRules> versions =
                ZoneRulesProvider.getVersions("Europe/Paris");

        System.out.println("hasParis = " +
                ZoneId.getAvailableZoneIds()
                        .contains("Europe/Paris"));
        System.out.println("hasVersion = " +
                !versions.isEmpty());
        System.out.println("parisFixed = " +
                paris.getRules().isFixedOffset());
        System.out.println("utcFixed = " +
                ZoneOffset.UTC.getRules().isFixedOffset());
    }
}
```

```bash
javac ZoneRulesProviderDemo.java
java ZoneRulesProviderDemo
```

```text
hasParis = true
hasVersion = true
parisFixed = false
utcFixed = true
```

The program intentionally **does not** print a specific version string because doing so would make stdout depend on the JDK/tzdb configuration. In CI/CD, record **runtime Java version, timezone rules provider, and TZDB version when available** as metadata for investigating when a real-rule test changes.

**Two layers of tests to have:**

1. **TZDB-independent unit tests:** use synthetic rules to test normal/gap/overlap/policy-change branches.
2. **Integration/regression tests on the deployment JDK:** run representative regions/histories, verify active rules, and detect shifts against business requirements.

When upgrading JDK/tzdb, if a future test changes, do not mechanically rewrite the test: confirm whether the new rule reflects an official policy change, then decide to adjust/accept/re-notify schedules. If before/after results no longer share the same instant, you may need to **move future schedules** or **keep old points in time** per contract.

## 14. Designing a local-time resolver with an explicit policy

Instead of calling `local.atZone(zone)` everywhere, define a resolver that "refuses ambiguous input":

- If **0 offsets**: reject gap.
- If **1 offset**: construct strict `ZonedDateTime` with the single offset.
- If **2 offsets**: require the caller to supply the desired offset; if missing, reject so the user can choose. The chosen offset must be one of the valid values.
- Never pull an offset from the machine's default timezone.

Save `StrictSchedulerResolverDemo.java`:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public class StrictSchedulerResolverDemo {
    private static ZonedDateTime resolve(
            LocalDateTime local,
            ZoneId zone,
            ZoneOffset preference) {
        List<ZoneOffset> valid =
                zone.getRules().getValidOffsets(local);

        if (valid.isEmpty()) {
            throw new IllegalArgumentException("gap");
        }
        if (valid.size() == 2 && preference == null) {
            throw new IllegalArgumentException(
                    "overlap needs offset");
        }

        ZoneOffset chosen =
                preference == null ? valid.get(0) : preference;

        return ZonedDateTime.ofStrict(local, chosen, zone);
    }

    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        System.out.println("normal = " + resolve(
                LocalDateTime.of(2024, 5, 1, 9, 0),
                paris, null));

        try {
            resolve(LocalDateTime.of(
                    2024, 3, 31, 2, 30), paris, null);
        } catch (IllegalArgumentException e) {
            System.out.println("gap rejected");
        }

        try {
            resolve(LocalDateTime.of(
                    2024, 10, 27, 2, 30), paris, null);
        } catch (IllegalArgumentException e) {
            System.out.println("overlap needs choice");
        }

        System.out.println("selected = " + resolve(
                LocalDateTime.of(2024, 10, 27, 2, 30),
                paris, ZoneOffset.ofHours(1)));
    }
}
```

```bash
javac StrictSchedulerResolverDemo.java
java StrictSchedulerResolverDemo
```

```text
normal = 2024-05-01T09:00+02:00[Europe/Paris]
gap rejected
overlap needs choice
selected = 2024-10-27T02:30+01:00[Europe/Paris]
```

Here, even for a normal time, if the caller supplies a wrong offset, `ZonedDateTime.ofStrict` still rejects it. The program cleanly separates **validation** and **normalization**, preventing an implicit conversion from altering a user's registered time without them knowing.

For other problems such as cron or systems with a rule "if a time is skipped, run at the next valid boundary", write a dedicated policy and test cases against `ZoneRules`. No single answer fits every domain.

## 15. What should the test matrix cover?

When implementing timezone-related code, test at least these categories (depending on product scope):

| Category | Example to verify | Assertion to write |
| --- | --- | --- |
| Normal | A normal day in the zone | Exactly one offset, local ↔ instant round-trip |
| Before gap | Right before spring forward | Uses before-offset |
| Inside gap | Non-existent local time | Empty offset list; resolver rejects/shifts per policy |
| Right at gap end | Transition instant | Uses after-offset |
| Before overlap | Right before fall back | Uses before-offset |
| Inside overlap | Repeated time | Two offsets; two different instants |
| After overlap | After repeated hour | Only one offset |
| Non-±1h transition | Apia skipping 24h | Do not hardcode 3600 seconds |
| Add 1 day | Spring/fall transition day | 23/25 real hours in Paris example |
| Add 24 hours | Same start instant | Always 24 elapsed hours, local time may differ |
| Fixed-offset zone | `ZoneOffset.UTC` | No transitions; do not call methods on null |
| Modified rules | Synthetic A/B | Same local can turn from normal into gap |
| Provider data | JDK/TZDB version upgrade | Detect and evaluate intentional changes |
| Midnight crossings | Offset shifts overnight | No lost day or instant shift from conversion bug |
| Multi-machine transactions | Logs and different offsets | Compare by Instant, not LocalDateTime or raw strings |
| Current-time tests | `Clock.fixed` on both sides of transition | No sleep or host-timezone reliance |

**For each transition:** verify both **instant boundaries** and **local-time ambiguity**. If you only test `atZone` on an instant, you miss that local time might lack an offset. If you only test a local time inside a gap, you have not verified which exact boundary takes effect.

## 16. Round-trip and precision of stored data

To store a past event, use `Instant` or a representation carrying complete date, time, and offset such as `OffsetDateTime`. When displaying again in a region zone:

```java
Instant stored = Instant.parse("2024-10-27T01:30:00Z");
ZonedDateTime displayed =
        stored.atZone(ZoneId.of("Europe/Paris"));
```

*This is a snippet; `Instant`, `ZonedDateTime`, and `ZoneId` must be imported. The displayed result is `2024-10-27T02:30+01:00[Europe/Paris]`.*

**Information loss to avoid:**

- `ZonedDateTime.toLocalDateTime()` strips offset and zone; in an overlap, **you cannot tell which occurrence** from local time alone.
- `ZonedDateTime.toOffsetDateTime()` keeps offset and full instant info, yet **drops the region zone name**, so future DST rules cannot be inferred.
- `Instant` preserves the UTC instant, yet does not retain "which time zone the user picked" to reconstruct recurring schedule intent.
- Converting timestamps to `epochMillis` can lose nanoseconds; when testing nanosecond boundaries, verify storage/serialization precision.

When scheduling into the future by local time, you may need to store **LocalDateTime/LocalTime + ZoneId + gap/overlap policy + chosen offset state if needed**, not solely a fixed Instant. If it is an event that already happened, storing Instant is usually better. Schema selection clearly depends on the requirement to "keep the point in time" vs. "keep local hour when laws change."

### 16.1. Do not infer from zone names or formatted strings

ISO strings with `[Europe/Paris]` region and offset carry meaningful data. Yet if parsing a string containing an **offset invalid for the zone's local time**, Java may use the offset to pinpoint an instant and convert to a different local time per rules, depending on the API. For data needing strict validation, **extract components and validate strictly**. Tests should cover wrong offsets, missing offsets, non-existent zones, and invalid dates.

Do not rely on lexicographical order of local timestamp strings to compare events from different time zones; normalize to `Instant` and compare on the timeline.

## 17. Common mistakes and how to avoid them

| Mistake | Risk | Fix |
| --- | --- | --- |
| Assuming every local time is valid | Schedule slips in a gap | `getValidOffsets` and gap policy |
| Assuming every local time has one instant | Overlap picks wrong pass | Require offset or earlier/later rule |
| Using `getOffset(local)` as validation | Returns "best" offset even in gap | `getValidOffsets`/`getTransition` |
| Using `local.atZone` when strictness is needed | Auto-shifts gap per default | `ofStrict` and clear error |
| Treating `ofLocal` as strict | Invalid offset falls back | `ofStrict` when validating input |
| Adding 24h to express 1 calendar day | Drifts across DST | Use `plusDays` or local calendar |
| Adding `plusDays` when 24h is actually needed | Elapsed time is 23/25h | Use `Duration`/`plusHours` |
| Hardcoding gap to 1 hour | Fails on 30-min/24-hour shifts | Read `ZoneOffsetTransition.getDuration` |
| Testing DST with `Thread.sleep` | Flaky, OS-dependent | `Clock.fixed`, fixed instants |
| Pulling zone implicitly from `ZoneId.systemDefault()` | Tests vary across machines | Inject `ZoneId`/`Clock` explicitly |
| Hardcoding future DST as immutable standard | Fails after tzdb updates | Synthetic unit tests + rule-versioned integration tests |
| Expecting `ZoneRulesProvider.refresh()` to update default immediately | Default provider has no dynamic refresh | Upgrade JDK/tzdb per rollout procedure |
| Attaching fixed offset to regional meeting times | Breaks when policies change | Store region zone name and specific date |
| Storing only `LocalDateTime` of overlap events | Cannot tell first from second event | Store Instant or accompanying offset |
| Treating `ZonedDateTime` as mutable | May discard `plusDays` result | Use the returned object |
| Catching exceptions and silently picking another time | Unintended business mutation | Publish policy and test |
| Using a fixed 2024 test suite to "prove 2035 laws" | Over-extrapolating | Separate known history from changeable future |

## 18. Self-practice exercises

**Exercise 1 — Classification.** Explain why `2024-03-31T02:30` in `Europe/Paris` has 0 offsets, whereas `2024-10-27T02:30` has 2 offsets. List the offsets of the overlap case and convert both to UTC.

**Exercise 2 — Boundary.** Write a test 1 ns before the transition, at the transition, and 1 ns after. Prove that instant progresses smoothly while local hour can jump.

**Exercise 3 — Policy.** If a clinic booking product requires honoring the exact time entered by the user, would you choose reject gap or shift forward? In an overlap, what additional info is needed to avoid misbooking?

**Exercise 4 — Arithmetic.** Why is the interval from 12:00 on March 30 to 12:00 on March 31, 2024 in Paris only 23 real hours? When should you use `plusDays(1)` instead of `plusHours(24)`?

**Exercise 5 — Rule change.** With synthetic version A (fixed +01) and version B (+01 → +02), the same local `2030-03-31T02:30` changes from 1 valid offset to 0. Design how to display a notification to users with future schedules if the backend just updated its rule set.

### Practical solution

Save `DstBoundaryPractice.java`:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.List;

public class DstBoundaryPractice {
    private static String classification(
            ZoneId zone, LocalDateTime local) {
        int count = zone.getRules()
                .getValidOffsets(local).size();
        return count == 0 ? "GAP"
                : count == 1 ? "NORMAL" : "OVERLAP";
    }

    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        LocalDateTime spring =
                LocalDateTime.of(2024, 3, 31, 2, 30);
        LocalDateTime normal =
                LocalDateTime.of(2024, 5, 1, 12, 0);
        LocalDateTime autumn =
                LocalDateTime.of(2024, 10, 27, 2, 30);

        System.out.println("spring = " +
                classification(paris, spring));
        System.out.println("normal = " +
                classification(paris, normal));
        System.out.println("autumn = " +
                classification(paris, autumn));

        ZonedDateTime first = autumn.atZone(paris)
                .withEarlierOffsetAtOverlap();
        ZonedDateTime second = autumn.atZone(paris)
                .withLaterOffsetAtOverlap();

        System.out.println("firstUTC = " + first.toInstant());
        System.out.println("secondUTC = " + second.toInstant());
        System.out.println("sameLocal = " +
                first.toLocalDateTime().equals(
                        second.toLocalDateTime()));
        System.out.println("sameInstant = " +
                first.toInstant().equals(second.toInstant()));
    }
}
```

```bash
javac DstBoundaryPractice.java
java DstBoundaryPractice
```

```text
spring = GAP
normal = NORMAL
autumn = OVERLAP
firstUTC = 2024-10-27T00:30:00Z
secondUTC = 2024-10-27T01:30:00Z
sameLocal = true
sameInstant = false
```

**Explanation:** the same local `02:30` in an overlap belongs to **two** different instants; when a product stores only local time without knowing the offset, the info distinguishing the two passes is lost. Test code must verify an explicit business choice rather than defaulting to one offset.

## 19. Pre-merge/deploy checklist

- Distinguished `Instant` input from `LocalDateTime` and `ZoneId`?
- Used `getValidOffsets(local)` to inspect 0/1/2 cases, not just `getOffset(local)`?
- Is the **gap** policy reject, shift by duration, or jump to next boundary? Are tests written?
- Is the **overlap** policy pick first/second/ask user to choose? Is offset stored when needed?
- Are there tests right before, right at, and after the transition instant?
- Are there tests for normal days and non-switching zones?
- Are there tests for non-1-hour transitions, such as skipping a calendar day?
- Distinguished adding 1 calendar day from 24 real hours across DST?
- Does code reading "now" inject `Clock` for deterministic tests?
- Are there unit tests using **synthetic ZoneRules** instead of only hardcoding future rules from TZDB?
- Are there integration tests for real regions and JDK/TZDB version metadata on upgrades?
- Avoided assuming `ZoneRulesProvider.refresh()` automatically updates the default provider?
- Is there a mechanism to detect future schedules whose instants shift when governments change laws?
- Avoided losing offset/zone when serializing timestamps, especially times inside overlaps?
- Distinguished "preserve instant" from "preserve local hour" in business requirements?
- Scoped tests to owned methods/data cells without creating side effects outside tests?

## 20. Current Java API references

- `ZonedDateTime`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html
- `ZoneId`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html
- `ZoneRules`, valid offsets and next/previous transition: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html
- `ZoneOffsetTransition`, gap/overlap, duration: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneOffsetTransition.html
- `ZoneRulesProvider`, versions and dynamic refresh: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRulesProvider.html
- `LocalDateTime`, atZone: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html
- `Instant`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html
- `Clock`, fixed/offset: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Clock.html

**Conclusion:** testing time zones is not merely testing hour addition. For a local time, first know whether it has **0, 1, or 2 valid offsets**; at transition boundaries verify both instant and local time, while separating **calendar days** from **duration**. Because region rules can update, test logic with synthetic rules and run integration tests against the deployment environment's TZDB; never treat future rules as immutable.

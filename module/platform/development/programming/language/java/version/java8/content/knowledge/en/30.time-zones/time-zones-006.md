# atZone and Choosing How to Resolve Non-Unique Times in Java

**Parent topic:** Time Zones (`java.time`). **Topic:** Understanding how `LocalDateTime.atZone(ZoneId)` attaches a time zone to a local date–time, and specifically how to choose a policy when a wall-clock time **does not exist** (*gap*) or **occurs twice** (*overlap*). The lesson distinguishes relying on Java's defaults from business decisions that must be made explicitly when booking schedules, recording events, reminders, transactions, and reports.

**Version:** The `LocalDateTime`, `ZoneId`, `ZoneRules`, `ZonedDateTime`, and `ZoneOffsetTransition` types in `java.time` have existed since Java 8 and remain supported APIs on modern JDKs. The standalone examples below are written for **Java 17+**. The illustrative data uses transitions that occurred in 2024 for `Europe/Berlin`, independent of the current date. Actual time-zone rules come from the JDK's tzdb database and may be updated per national decisions.

> **Key rule:** `LocalDateTime` only has year, month, day, hour, minute... **no time zone or offset**; by itself it does not pinpoint a unique UTC instant. `local.atZone(zone)` must use `ZoneRules` to resolve it. For a *gap*, Java **shifts the time forward by the gap duration**; for an *overlap*, it usually picks the **earlier of the two valid offsets**. These are **API default policies**, not automatically the right decision for every business requirement.

## 1. Separating local time, zone, offset, and instant

An example of a user entering an appointment: "October 27, 2024, at 02:30, in Berlin." That initial input is:

```java
LocalDateTime local = LocalDateTime.of(2024, 10, 27, 2, 30);
ZoneId zone = ZoneId.of("Europe/Berlin");
```

This is a **code snippet inside a method** with `import java.time.LocalDateTime` and `java.time.ZoneId`. It has not selected an `Instant` yet; time-zone rules are needed.

| Java Type | Data contained | Use when |
| --- | --- | --- |
| `LocalDate` | Year–month–day, no time/zone | Birthdays, delivery dates |
| `LocalTime` | Hour–minute–second, no date/zone | Opening hours |
| `LocalDateTime` | Local date + time, no offset/zone | User schedules by local clock |
| `ZoneId` | Time-zone region ID or fixed offset | `Europe/Berlin`, `Asia/Ho_Chi_Minh` |
| `ZoneOffset` | Fixed offset from UTC | `+01:00`, `+02:00`, `Z` |
| `ZoneRules` | Rule set of offsets and transitions over time for a zone | Checking valid offsets and transitions |
| `OffsetDateTime` | Local date-time + specific offset | A definite point in time, without keeping region history/future |
| `ZonedDateTime` | Local date-time + ZoneId + resolved offset | Date–time in a region under chosen rules |
| `Instant` | A point on the UTC timeline | Storing timestamps, comparing events, measuring duration |

**ZoneId differs from ZoneOffset.** `ZoneId.of("Europe/Berlin")` uses time-dependent regional rules, whereas `ZoneOffset.of("+01:00")` is **a fixed offset**, insufficient to describe Berlin's offset changes. `Asia/Ho_Chi_Minh` is a Region ZoneId; do not replace it with `+07:00` when the system requirement is to store region identity and apply historical/future rules.

### 1.1. Why might the same local time not have a single instant?

To convert `LocalDateTime` to `Instant`, you need the offset:

```text
Instant = LocalDateTime - ZoneOffset
```

For example, `2024-10-27T02:30` in Berlin has two valid offsets on the autumn fallback day:

- With `+02:00` → `2024-10-27T00:30:00Z`.
- With `+01:00` → `2024-10-27T01:30:00Z`.

One hour apart even though **the digits on the local clock are identical**. If you store only the string `2024-10-27T02:30` without storing zone/offset/policy, you cannot accurately reconstruct the chosen instant.

Conversely, starting from an `Instant` and a `ZoneId`, at any point in time there is **one offset actually in effect** per ZoneRules; converting to ZonedDateTime requires no gap/overlap choice like starting from LocalDateTime.

## 2. Three ZoneRules cases: normal, gap, overlap

The core of `atZone` is the number of valid offsets for `(localDateTime, zone)`.

| Case | `ZoneRules.getValidOffsets(local).size()` | Meaning | Strategy to consider |
| --- | ---: | --- | --- |
| **Normal** | 1 | Local time corresponds to exactly one instant | Use the single offset |
| **Gap** | 0 | Clock jumps forward; a range of local time **never occurred** | Reject, shift by gap, or take start of next valid range |
| **Overlap** | 2 | Clock falls back; a range of local time **occurs twice** | Reject, pick earlier or later offset, or prompt user to decide |

Test examples in `Europe/Berlin` for 2024:

| LocalDateTime | Status | Valid offsets |
| --- | --- | --- |
| `2024-01-15T12:00` | Normal | `[+01:00]` |
| `2024-03-31T02:30` | Gap | `[]` |
| `2024-10-27T02:30` | Overlap | `[+02:00, +01:00]` |

These are **specific historical points**, not a permanent rule that Berlin will forever switch clocks on those exact dates. Never hardcode "gap is always one hour" or "last Sunday of March/October" as a general algorithm: governments can change laws, and around the world there are non-hour offset shifts and even skipped calendar days.

### 2.1. Checking API

```java
ZoneRules rules = zone.getRules();
List<ZoneOffset> offsets = rules.getValidOffsets(local);

if (offsets.size() == 1) {
    // Normal: one offset.
} else if (offsets.isEmpty()) {
    // Gap: this local time does not exist.
} else {
    // Overlap: two offsets.
}
```

This is **illustrative code inside a method**, requiring imports for `java.time.zone.ZoneRules`, `java.time.ZoneOffset`, `java.time.ZoneId`, and `java.util.List`. `getValidOffsets` is the right API for **exact classification**, whereas `ZoneRules.getOffset(LocalDateTime)` only returns a "best-fit" offset for gaps/overlaps (usually the pre-transition offset) and **does not verify whether the local time is valid or unique**.

`rules.getTransition(local)` returns a `ZoneOffsetTransition` when `local` falls inside a gap/overlap, and typically returns `null` at normal times. From the transition you can read `isGap()`, `isOverlap()`, `getDuration()`, `getDateTimeBefore()`, `getDateTimeAfter()`, `getOffsetBefore()`, and `getOffsetAfter()`.

## 3. What exactly does `LocalDateTime.atZone(ZoneId)` do?

The call:

```java
ZonedDateTime resolved = local.atZone(zone);
```

**does not merely attach a time-zone label to a LocalDateTime**. Java looks up the offset via `ZoneRules`, constructing a `ZonedDateTime` with a determined instant.

### Normal case

If there is **one** valid offset, `atZone` uses that offset; the local date-time stays unchanged.

```text
2024-01-15T12:00 + Europe/Berlin
=> 2024-01-15T12:00+01:00[Europe/Berlin]
```

### Gap case: non-existent local time

On 2024-03-31 in Berlin, clocks jumped from `01:59:59... +01:00` to `03:00 +02:00`. The range `02:00–02:59:59...` did not exist.

```text
User input:          2024-03-31T02:30[Europe/Berlin]
Valid offsets:       []
atZone returns:      2024-03-31T03:30+02:00[Europe/Berlin]
```

Java **pushes the local time forward by the exact one-hour gap duration**, preserving the `:30` minutes. It does not throw an error by default.

**Distinguish two policies:** "Shift forward by the exact gap duration" yields 03:30, whereas "choose the first valid instant right after the gap" yields 03:00. Both can be reasonable in different domains. Do not mistakenly call both the same "shift to valid time" algorithm.

### Overlap case: local time has two meanings

On 2024-10-27 in Berlin, clocks fell back from `03:00 +02:00` to `02:00 +01:00`. Hence `02:30` occurred twice.

```text
User input:          2024-10-27T02:30[Europe/Berlin]
Valid offsets:       [+02:00, +01:00]
atZone default:      2024-10-27T02:30+02:00[Europe/Berlin]
Default instant:     2024-10-27T00:30:00Z
Later occurrence:    2024-10-27T02:30+01:00[Europe/Berlin]
Later instant:       2024-10-27T01:30:00Z
```

With `LocalDateTime.atZone`, when there is no "previous offset" to maintain, Java picks the **earlier valid offset**, typically the summer offset. "Earlier offset" here is an API term meaning the offset before the clock fell back, corresponding to the **chronologically earlier instant** in this example.

**Do not misunderstand `+02:00` being numerically greater than `+01:00` and assume it should mathematically be called the "later offset."** Earlier/later refers to the order along the clock transition and the two occurrences of the local time.

## 4. Complete program: default atZone and ZoneRules

Create file **`AtZoneDefaultDemo.java`**:

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;

public class AtZoneDefaultDemo {
    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        ZoneRules rules = berlin.getRules();

        LocalDateTime normal = LocalDateTime.of(
                2024, 1, 15, 12, 0);
        LocalDateTime gap = LocalDateTime.of(
                2024, 3, 31, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(
                2024, 10, 27, 2, 30);

        ZonedDateTime earlier = overlap.atZone(berlin);
        ZonedDateTime later =
                earlier.withLaterOffsetAtOverlap();

        System.out.println("Normal: " + normal.atZone(berlin));
        System.out.println("Gap offsets: "
                + rules.getValidOffsets(gap));
        System.out.println("Gap atZone: " + gap.atZone(berlin));
        System.out.println("Gap next valid: "
                + rules.getTransition(gap).getDateTimeAfter());
        System.out.println("Overlap offsets: "
                + rules.getValidOffsets(overlap));
        System.out.println("Overlap default: " + earlier);
        System.out.println("Overlap later: " + later);
        System.out.println("Earlier instant: "
                + earlier.toInstant());
        System.out.println("Later instant: "
                + later.toInstant());
    }
}
```

Compile and run:

```bash
javac --release 17 AtZoneDefaultDemo.java
java AtZoneDefaultDemo
```

**Verified stdout with tzdb data supporting 2024 Berlin transitions:**

```text
Normal: 2024-01-15T12:00+01:00[Europe/Berlin]
Gap offsets: []
Gap atZone: 2024-03-31T03:30+02:00[Europe/Berlin]
Gap next valid: 2024-03-31T03:00
Overlap offsets: [+02:00, +01:00]
Overlap default: 2024-10-27T02:30+02:00[Europe/Berlin]
Overlap later: 2024-10-27T02:30+01:00[Europe/Berlin]
Earlier instant: 2024-10-27T00:30:00Z
Later instant: 2024-10-27T01:30:00Z
```

**Analysis:**

1. `rules.getValidOffsets(gap)` is an empty list, yet `gap.atZone(berlin)` still returns a ZonedDateTime because by default it **adjusts** the time to 03:30.
2. `rules.getTransition(gap).getDateTimeAfter()` returns 03:00 — the **start** of the valid interval after the gap, not the default result 03:30.
3. `rules.getValidOffsets(overlap)` has two offsets: `+02:00` and `+01:00`.
4. `atZone` chooses `+02:00`; `withLaterOffsetAtOverlap()` switches to `+01:00` while preserving local `02:30`.
5. The two `Instant`s are exactly one hour apart. When a transaction system records occurrence times, it cannot store only a local string to distinguish the two 02:30s.
6. `getTransition` should only be called when you know `local` falls in a gap/overlap; in production, check the valid offset count or check `transition != null` before accessing it.

## 5. Rules when a time does not exist (gap): More than one choice

An appointment for "02:30 on clock-change day" has at least three technically reasonable policies. Pick the policy based on user requirements, not on whichever API is easiest to call.

| Gap policy | Handling | With Berlin 2024-03-31T02:30 |
| --- | --- | --- |
| **REJECT** | Reject input, ask to pick again | Report error "this time does not exist in the selected zone" |
| **SHIFT_FORWARD_BY_GAP** | Add exact transition duration | 03:30 +02:00 |
| **NEXT_VALID_LOCAL_TIME** | Pick first valid local point immediately after gap | 03:00 +02:00 |

**REJECT** suits departure times, appointments, class schedules, and transactions where the entered time must be honored strictly. If a user enters 02:30 and the system silently changes it to 03:30, confusion can result.

**SHIFT_FORWARD_BY_GAP** is the behavior of `LocalDateTime.atZone` and `ZonedDateTime.of(local, zone)`; it fits when the product contract explicitly states this rescheduling rule. Do not treat it as a universal business default.

**NEXT_VALID_LOCAL_TIME** ensures picking the **start** of the valid window right after the transition, useful for processing windows or "run as early as possible" rules. For the 2024 Berlin gap example, this chooses 03:00 rather than 03:30.

More generally, **gap lengths may not be exactly one hour**, and a zone can even skip an entire calendar day by political decree. `transition.getDuration()` and `getDateTimeBefore/After` are reliable sources for **a specific transition**; never hardcode "add one hour" or "02:00 is always special."

### 5.1. If using `ZonedDateTime.ofStrict`

`ZonedDateTime.ofStrict(local, offset, zone)` checks **local + offset + zone** together and throws `DateTimeException` if the offset is invalid under zone rules. In a gap, there is no valid offset at all; thus you cannot use `ofStrict` to "auto-shift" a gap.

```java
ZonedDateTime strict = ZonedDateTime.ofStrict(
        LocalDateTime.of(2024, 3, 31, 2, 30),
        ZoneOffset.ofHours(1),
        ZoneId.of("Europe/Berlin"));
```

This is an **intentionally failing code snippet** inside a method: `DateTimeException` occurs because 02:30 in the gap does not exist. Do not mistake this example for a program that compiles/runs without errors.

To guarantee **no silent adjustment ever happens**, **check valid offsets first**, then call `ofStrict` with the chosen offset. `ofStrict` by itself **does not resolve the choice** between two valid offsets in an overlap; it validates the choice you already supplied.

## 6. Rules when a time occurs twice (overlap)

An overlap has no "invalid local time": both 02:30 occurrences are **valid, yet have different instants**.

| Overlap policy | Meaning | Berlin 2024-10-27T02:30 |
| --- | --- | --- |
| **REJECT** | Do not accept ambiguous input, ask user to pick | Report error that two 02:30 occurrences exist |
| **EARLIER** | Choose the **earlier** occurrence | `+02:00` → `00:30Z` |
| **LATER** | Choose the **later** occurrence | `+01:00` → `01:30Z` |

You can apply `withEarlierOffsetAtOverlap()` or `withLaterOffsetAtOverlap()` on an already-resolved `ZonedDateTime` for the same local/zone:

```java
ZonedDateTime defaultValue =
        LocalDateTime.of(2024, 10, 27, 2, 30)
                .atZone(ZoneId.of("Europe/Berlin"));

ZonedDateTime first =
        defaultValue.withEarlierOffsetAtOverlap();

ZonedDateTime second =
        defaultValue.withLaterOffsetAtOverlap();
```

This is a snippet inside a method. Outside an overlap, both `with...OffsetAtOverlap` methods **have no effect**. They are not tools for fixing gaps; gaps require a separate policy.

### 6.1. `ofLocal` with a preferred offset

`ZonedDateTime.ofLocal(local, zone, preferredOffset)` lets you specify a **preferred offset**. In an overlap, when that offset is one of the two valid offsets, Java uses it; if the preference is invalid, Java falls back to the earlier offset. In a gap, it still shifts the time forward by the gap duration.

```java
ZonedDateTime chosen = ZonedDateTime.ofLocal(
        LocalDateTime.of(2024, 10, 27, 2, 30),
        ZoneId.of("Europe/Berlin"),
        ZoneOffset.ofHours(1));
```

This is a snippet inside a method: the result selects `02:30+01:00[Europe/Berlin]`. **Do not use `ofLocal` as a strict validation mechanism** if business logic wants to reject invalid offsets; use `ofStrict` or inspect `getValidOffsets`.

### 6.2. `ofStrict` with valid and invalid offsets

```java
ZonedDateTime late = ZonedDateTime.ofStrict(
        LocalDateTime.of(2024, 10, 27, 2, 30),
        ZoneOffset.ofHours(1),
        ZoneId.of("Europe/Berlin"));
```

This is a snippet inside a method and is **valid** because `+01:00` is the second offset of the overlap. If replaced with `+03:00`, `ofStrict` throws `DateTimeException` even though the local date-time is still in the overlap — `+03:00` is not in Berlin's valid list at that time.

**Avoid creating ambiguity from offset numbers alone:** For the two offsets `+02:00`/`+01:00`, describe them to users as "first 02:30 / second 02:30", or show both offset and timezone, rather than vaguely saying "larger offset" / "smaller offset."

## 7. Java 17+: Runnable, explicit policy resolution

Create file **`DstResolutionPoliciesDemo.java`**. The program demonstrates **all three normal/gap/overlap cases**, without hiding everything behind a default `atZone`, and without ignoring domain choices:

```java
import java.time.DateTimeException;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneOffsetTransition;
import java.time.zone.ZoneRules;
import java.util.List;
import java.util.Objects;

public class DstResolutionPoliciesDemo {
    enum GapPolicy {
        REJECT, SHIFT_FORWARD, NEXT_VALID
    }

    enum OverlapPolicy {
        REJECT, EARLIER, LATER
    }

    static ZonedDateTime resolve(
            LocalDateTime local,
            ZoneId zone,
            GapPolicy gapPolicy,
            OverlapPolicy overlapPolicy
    ) {
        Objects.requireNonNull(local, "local");
        Objects.requireNonNull(zone, "zone");
        Objects.requireNonNull(gapPolicy, "gapPolicy");
        Objects.requireNonNull(overlapPolicy, "overlapPolicy");

        ZoneRules rules = zone.getRules();
        List<ZoneOffset> offsets = rules.getValidOffsets(local);

        if (offsets.size() == 1) {
            return ZonedDateTime.ofStrict(
                    local, offsets.get(0), zone);
        }

        if (offsets.isEmpty()) {
            ZoneOffsetTransition transition =
                    rules.getTransition(local);

            return switch (gapPolicy) {
                case REJECT ->
                        throw new DateTimeException(
                                "nonexistent local time");
                case SHIFT_FORWARD -> local.atZone(zone);
                case NEXT_VALID ->
                        transition.getDateTimeAfter().atZone(zone);
            };
        }

        // Two valid offsets in overlap.
        return switch (overlapPolicy) {
            case REJECT ->
                    throw new DateTimeException(
                            "ambiguous local time");
            case EARLIER -> ZonedDateTime.ofStrict(
                    local, offsets.get(0), zone);
            case LATER -> ZonedDateTime.ofStrict(
                    local, offsets.get(1), zone);
        };
    }

    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        LocalDateTime gap =
                LocalDateTime.of(2024, 3, 31, 2, 30);
        LocalDateTime overlap =
                LocalDateTime.of(2024, 10, 27, 2, 30);

        System.out.println("Gap shift: " + resolve(
                gap, berlin,
                GapPolicy.SHIFT_FORWARD, OverlapPolicy.EARLIER));

        System.out.println("Gap next valid: " + resolve(
                gap, berlin,
                GapPolicy.NEXT_VALID, OverlapPolicy.EARLIER));

        System.out.println("Overlap earlier: " + resolve(
                overlap, berlin,
                GapPolicy.REJECT, OverlapPolicy.EARLIER));

        System.out.println("Overlap later: " + resolve(
                overlap, berlin,
                GapPolicy.REJECT, OverlapPolicy.LATER));

        try {
            resolve(gap, berlin,
                    GapPolicy.REJECT, OverlapPolicy.EARLIER);
            System.out.println("Gap rejected: false");
        } catch (DateTimeException ex) {
            System.out.println("Gap rejected: true");
        }

        try {
            resolve(overlap, berlin,
                    GapPolicy.REJECT, OverlapPolicy.REJECT);
            System.out.println("Overlap rejected: false");
        } catch (DateTimeException ex) {
            System.out.println("Overlap rejected: true");
        }
    }
}
```

Run on JDK 17+:

```bash
javac --release 17 DstResolutionPoliciesDemo.java
java DstResolutionPoliciesDemo
```

**Stdout under 2024 Berlin rules:**

```text
Gap shift: 2024-03-31T03:30+02:00[Europe/Berlin]
Gap next valid: 2024-03-31T03:00+02:00[Europe/Berlin]
Overlap earlier: 2024-10-27T02:30+02:00[Europe/Berlin]
Overlap later: 2024-10-27T02:30+01:00[Europe/Berlin]
Gap rejected: true
Overlap rejected: true
```

**Key design points:**

1. **Normal:** the single offset is used via `ZonedDateTime.ofStrict`. No need to apply gap/overlap policy.
2. **Gap:** `getValidOffsets` is empty; `NEXT_VALID` uses **the post-transition boundary** (`getDateTimeAfter()`), unlike `SHIFT_FORWARD` which is `atZone` keeping the minutes by adding the gap length.
3. **Overlap:** the list has two offsets ordered by before/after the transition; `ofStrict` verifies the chosen offset.
4. **REJECT:** the program throws `DateTimeException` instead of silently changing the time.
5. Two enums `GapPolicy` and `OverlapPolicy` make the contract clearer than a boolean flag `useLate` that would be ambiguous or inapplicable in a gap.
6. In real applications, replace printing a message with an understandable validation response for the user (e.g., displaying valid offsets/instants for selection).
7. The example code assumes standard ZoneRules behavior with 0/1/2 offsets. Always verify the exact region, date, and actual tzdb version in use and check system policy before putting it into production scheduling.

## 8. `ZoneRules.getValidOffsets` and `getTransition`: When to use each API?

**Checking a local date-time:**

```java
ZoneRules rules = ZoneId.of("Europe/Berlin").getRules();
LocalDateTime local = LocalDateTime.of(2024, 10, 27, 2, 30);

List<ZoneOffset> offsets = rules.getValidOffsets(local);
boolean validFirst = rules.isValidOffset(
        local, ZoneOffset.ofHours(2));
ZoneOffsetTransition transition = rules.getTransition(local);
```

This is a code snippet inside a method, requiring imports for `java.time.*`, `java.time.zone.*`, `java.util.List`.

- `getValidOffsets`: **0/1/2 valid offsets** for local time, sufficient to identify normal/gap/overlap.
- `isValidOffset(local, offset)`: checks whether a specific offset choice is valid.
- `getTransition(local)`: retrieves transition details when `local` is in a gap/overlap; may be `null` if there is no transition at that local time.
- `getOffset(local)`: provides a "best-effort" offset; in gaps/overlaps it usually returns the **pre-transition** offset. Do not use it to assert that a local time has a single meaning.
- `getOffset(instant)`: given an instant, looks up the actual offset per zone rules; there is no issue choosing between two instants because the instant is already determined.

### 8.1. Reading a transition without hardcoding 1 hour

```java
ZoneOffsetTransition transition =
        rules.getTransition(local);

if (transition != null && transition.isOverlap()) {
    ZoneOffset before = transition.getOffsetBefore();
    ZoneOffset after = transition.getOffsetAfter();
    // The system can display before/after for the user to choose.
}
```

This is an illustrative snippet inside a method. For Berlin's gap on 2024-03-31, the transition has `getOffsetBefore() == +01:00`, `getOffsetAfter() == +02:00`, and `getDuration() == PT1H`. For Berlin's overlap on 2024-10-27, the offset change direction reverses; `getDuration()` is negative, and `isOverlap() == true`.

These transitions are **historical data** in zone rules, not a universal law constant across all countries and years. If a gap length is half an hour or multiple hours, do not force it to one hour in code.

## 9. `Instant` first, then `atZone`: No input ambiguity

When a system already knows when something happened, such as a server event with a UTC timestamp, it **does not need a gap/overlap choice** when converting to a zone for display.

```java
Instant firstInstant =
        Instant.parse("2024-10-27T00:30:00Z");
Instant secondInstant =
        Instant.parse("2024-10-27T01:30:00Z");

ZonedDateTime first = firstInstant.atZone(
        ZoneId.of("Europe/Berlin"));
ZonedDateTime second = secondInstant.atZone(
        ZoneId.of("Europe/Berlin"));
```

This is a snippet inside a method. The two results are respectively:

```text
2024-10-27T02:30+02:00[Europe/Berlin]
2024-10-27T02:30+01:00[Europe/Berlin]
```

**Same local 02:30 yet two different offsets/instants**, and when starting from Instant, each result is uniquely determined.

Data storage principles:

- For **events that already occurred**: store `Instant` (or standard UTC timestamp) to compare times and establish ordering.
- For **future appointments entered by users before occurring**: store local date-time, region `ZoneId`, and **gap/overlap policy** (and possibly the resolved instant), because timezone rules can change across data versions.
- For **recurring schedules at 09:00 daily in a location**: store `LocalTime` + `ZoneId` + date/recurrence rule; **do not just add 24 hours to an Instant** if you want to keep 09:00 on the local clock across clock changes.

Choose the storage structure based on semantics: a *fixed instant*, a *local appointment*, or a *recurrence* that must be recomputed when regional calendars change.

## 10. `withZoneSameInstant` differs from `withZoneSameLocal`

Once you have a `ZonedDateTime`, you can switch to another zone with two different intents:

- `withZoneSameInstant(targetZone)`: **preserves the exact UTC moment**, changing the local clock for display in the new zone.
- `withZoneSameLocal(targetZone)`: **attempts to preserve the same date–time digits**, applying the new region's rules; **the instant usually changes** and if the new local falls in a gap it may shift.

Example 2024-07-01 10:00 in Berlin (offset `+02:00`), switching to `Asia/Ho_Chi_Minh`:

```text
Original Berlin:  2024-07-01T10:00+02:00[Europe/Berlin]
SameInstant:      2024-07-01T15:00+07:00[Asia/Ho_Chi_Minh]
SameLocal:        2024-07-01T10:00+07:00[Asia/Ho_Chi_Minh]
```

`SameInstant` keeps UTC `08:00Z`; `SameLocal` picks UTC `03:00Z`. Switching zones to **display a past transaction** must choose `withZoneSameInstant`, not `withZoneSameLocal`.

### 10.1. Standalone Java 17+ example

Create file **`ZoneConversionDemo.java`**:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class ZoneConversionDemo {
    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");

        ZonedDateTime summer = LocalDateTime.of(
                2024, 7, 1, 10, 0).atZone(berlin);

        ZonedDateTime sameInstant =
                summer.withZoneSameInstant(hcm);
        ZonedDateTime sameLocal =
                summer.withZoneSameLocal(hcm);

        System.out.println("Berlin summer: " + summer);
        System.out.println("Same instant: " + sameInstant);
        System.out.println("Same local: " + sameLocal);
        System.out.println("Instant kept: "
                + summer.toInstant()
                        .equals(sameInstant.toInstant()));
        System.out.println("Instant changed: "
                + !summer.toInstant()
                        .equals(sameLocal.toInstant()));

        Instant first =
                Instant.parse("2024-10-27T00:30:00Z");
        Instant second =
                Instant.parse("2024-10-27T01:30:00Z");

        System.out.println("First from instant: "
                + first.atZone(berlin));
        System.out.println("Second from instant: "
                + second.atZone(berlin));
    }
}
```

Run:

```bash
javac --release 17 ZoneConversionDemo.java
java ZoneConversionDemo
```

**Stdout:**

```text
Berlin summer: 2024-07-01T10:00+02:00[Europe/Berlin]
Same instant: 2024-07-01T15:00+07:00[Asia/Ho_Chi_Minh]
Same local: 2024-07-01T10:00+07:00[Asia/Ho_Chi_Minh]
Instant kept: true
Instant changed: true
First from instant: 2024-10-27T02:30+02:00[Europe/Berlin]
Second from instant: 2024-10-27T02:30+01:00[Europe/Berlin]
```

Point to remember: `ZoneOffset` and `ZoneId` are two different layers of information. A string with only `+02:00` determines an offset for one point in time, yet is insufficient to describe Berlin's future rules. When connecting systems, do not discard `ZoneId` just because the current offset is already known.

## 11. `plusDays(1)` does not always equal `plusHours(24)`

In regions with clock changes, **one local calendar day** is not always 24 actual hours. `ZonedDateTime.plusDays(1)` operates on the **local timeline** (shifts date, re-resolves zone), whereas `plusHours(24)` shifts **24 hours on the instant timeline**.

Example on Berlin's spring DST transition day:

```text
2024-03-30T12:00+01:00[Europe/Berlin]
  + 1 calendar day -> 2024-03-31T12:00+02:00[Europe/Berlin]
  + 24 hours       -> 2024-03-31T13:00+02:00[Europe/Berlin]
```

The actual span from the start to `plusDays(1)` is only **23 hours** because clocks jumped forward an hour. On many fall-back transitions, a calendar day can span **25 hours**.

When business logic requires:

- "Every day at 12:00 local time" → operate on **local date/time** and re-resolve the region per policy.
- "Exactly 24 hours after start" → use `Duration.ofHours(24)`/`plusHours(24)` or `Instant.plus(...)`.
- "By the end of the Nth business day" → need `LocalDate`, a work/holiday calendar, and zone.
- "After one calendar month" → use `plusMonths` with date-adjustment rules, **not multiplying a fixed day count**.

### 11.1. Deterministic Java 17+ example

Create file **`ZonedArithmeticDemo.java`**:

```java
import java.time.Duration;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class ZonedArithmeticDemo {
    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        ZonedDateTime start = ZonedDateTime.of(
                2024, 3, 30, 12, 0, 0, 0, berlin);

        ZonedDateTime calendarDay = start.plusDays(1);
        ZonedDateTime twentyFourHours =
                start.plusHours(24);

        long hoursInCalendarDay = Duration.between(
                start.toInstant(),
                calendarDay.toInstant()
        ).toHours();

        System.out.println("Start: " + start);
        System.out.println("Plus day: " + calendarDay);
        System.out.println("Plus 24h: " + twentyFourHours);
        System.out.println("Hours in day: "
                + hoursInCalendarDay);
    }
}
```

Run:

```bash
javac --release 17 ZonedArithmeticDemo.java
java ZonedArithmeticDemo
```

**Stdout:**

```text
Start: 2024-03-30T12:00+01:00[Europe/Berlin]
Plus day: 2024-03-31T12:00+02:00[Europe/Berlin]
Plus 24h: 2024-03-31T13:00+02:00[Europe/Berlin]
Hours in day: 23
```

Do not use `Duration.between(localBefore, localAfter)` as an accurate measure of **elapsed time** across timezone changes: `LocalDateTime` has no offset knowledge. Convert both resolved points to `Instant` before measuring `Duration`.

## 12. Ways to create ZonedDateTime: Choosing the right level of control

| API | Behavior | Best when |
| --- | --- | --- |
| `local.atZone(zone)` | Auto-shifts gap, prefers earlier offset in overlap | Default policy is already accepted |
| `ZonedDateTime.of(local, zone)` | Same gap/overlap rules as `atZone` | Preferring explicit factory call |
| `ZonedDateTime.ofLocal(local, zone, preferredOffset)` | Uses preferred offset **if valid**, otherwise falls back; auto-shifts gap | Have a preferred offset while allowing fallback |
| `ZonedDateTime.ofStrict(local, offset, zone)` | Offset must be valid, throws exception otherwise | Want to accept a selected offset and strictly verify |
| `instant.atZone(zone)` | Converts from a unique instant | Displaying a time that already occurred |
| `ZonedDateTime.ofInstant(instant, zone)` | Same, starting from Instant | System has a UTC timestamp |
| `zdt.withEarlierOffsetAtOverlap()` | Chooses earlier overlap offset, if in overlap | Policy selects first occurrence |
| `zdt.withLaterOffsetAtOverlap()` | Chooses later overlap offset, if in overlap | Policy selects second occurrence |
| `zone.getRules().getValidOffsets(local)` | Returns valid list without auto-selecting | Domain needs classification or to prompt user |
| `zone.getRules().getTransition(local)` | Returns transition of gap/overlap, if any | Need gap length and post-transition boundary |

**No single method "reads the user's mind."** Java defines defaults for convenient operations, while the rules "whether to shift, how to shift, and if the same time happens twice which one to pick" belong to the domain.

### 12.1. Distinguishing `ofInstant(local, offset, zone)` and `ofStrict`

There is an overload `ZonedDateTime.ofInstant(LocalDateTime, ZoneOffset, ZoneId)` that interprets the `(local, offset)` pair as **an already-determined instant**, then represents it in `zone`. If the supplied offset is **invalid** for that region's local time, **the resulting local time may change** to preserve the instant. This is not strict validation.

`ofStrict`, by contrast, **verifies** whether `(local, offset, zone)` is valid under region laws and rejects it if not. In booking APIs with local input from users, never treat these two overloads as synonymous.

## 13. Parsing/formatting: Preserving zone and offset when distinction is needed

The string `2024-10-27T02:30` is only a local date-time. The string `2024-10-27T02:30+02:00` carries an offset so it determines an instant; the string `2024-10-27T02:30+02:00[Europe/Berlin]` also carries **region identity**.

```java
ZonedDateTime first = ZonedDateTime.parse(
        "2024-10-27T02:30+02:00[Europe/Berlin]");
ZonedDateTime second = ZonedDateTime.parse(
        "2024-10-27T02:30+01:00[Europe/Berlin]");
```

This is a snippet inside a method; both represent two distinct instants and these offsets are valid in the 2024 Berlin overlap.

Notes when exchanging data:

1. If an API client only sends **local date-time**, the server needs `ZoneId` and a **policy**, or must ask the user to choose when ambiguous.
2. If the client sends an **offset**, an instant can be determined, yet you should still verify whether the offset is valid **for the region zone the user intended** if the contract requires it.
3. If the client sends an **Instant**, display local time in `zone`; no gap/overlap "choice" applies in this conversion direction.
4. For **recurrences**, a fixed offset cannot substitute for a region zone; the next occurrence may fall at a time with a different offset.
5. `DateTimeFormatter.ISO_ZONED_DATE_TIME` can be used for standard formatting/parsing containing offset and zone. Do not treat displays containing abbreviations like CET/CEST as immutable region keys in all contexts.

### 13.1. Do not use local formatting as a unique event key

If a database only uses `(zone, localDateTime)` as a unique key, two events in an overlap can be **wrongly merged**, even though they occurred at two different instants. When an event represents a resolved point in time, the key should be built from an event ID/Instant or from fields sufficient to distinguish **offset/occurrence** per contract.

Conversely, for a recurring schedule "daily at 02:30 in Berlin", storing only Instant loses the "02:30 on the local clock" intent on the next run. Typically both the source schedule and the gap/overlap policy are needed.

## 14. Choose policy by business logic, do not guess

### 14.1. In-person reservations

Users book medical/class/work appointments at a branch in local time. On a gap, **inform them that 02:30 does not exist and ask them to pick again**, or clarify the shift-forward rule to a valid time. On an overlap, **display the two specific options** if both 02:30 slots can be booked as separate slots.

Do not silently change the time or book the wrong slot if the change affects entitlements or causes schedule confusion.

### 14.2. A periodic recurring job

The requirement "run daily at 02:30 in Berlin" needs policies:

- On a gap day: **skip the run**, **shift by gap**, or **run at the next valid boundary**?
- On an overlap day: **run the first time**, **run the second time**, **run both**, or **run only once per policy**?
- If the government changes time zones in the future: stick to local 02:30 in the region or keep absolute intervals between executions?

Default `atZone` only picks **one** result; it does not decide how many times a job should run in an overlap. To **run both**, the domain must actively generate **two instants** from the two valid offsets. To **skip gaps**, the domain must reject/skip the slot instead of letting default `atZone` shift it.

### 14.3. Transactions, audit, logging

For past events, the system can record `Instant` to ensure accurate ordering, plus display `ZoneId`/offset when context is needed. Never use zoneless/offsetless local time as the sole audit timestamp in regions with overlaps.

### 14.4. Global booking and distributed systems

A service may have servers in multiple timezones. **Do not rely on `ZoneId.systemDefault()` or `LocalDateTime.now()`** for business rules without explicitly stating the zone. Use an injected `Clock`, the business location's `ZoneId`, or the user-selected zone per contract.

**Do not treat UTC time as local time:** If you store a correct UTC instant and then call `withZoneSameLocal` instead of `withZoneSameInstant`, you have altered the event's point in time while changing the display zone.

## 15. Managing time-zone rule changes and tzdb

A region `ZoneId` is the ID of a historical/future rule set; `ZoneRules` is provided by the JDK. Countries may revise daylight saving time, add/schedule transitions, or alter offsets, and **tzdb can update across JDK releases**.

Therefore:

- **Use `ZoneId.of("Europe/Berlin")`** instead of hardcoding `ZoneOffset.ofHours(1)` when you truly want Berlin's schedule.
- Do not write algorithms assuming every gap/overlap is one hour long; `ZoneOffsetTransition.getDuration()` retrieves the actual transition shift.
- The 2024 Berlin examples here are based on transitions **that already occurred**, suitable for learning mechanics; do not treat them as proof that future laws will never change.
- For schedules projected far into the future, define which service owns **updating schedules/recomputing Instants** if tzdb changes and how users are notified.
- For auditing, store the **executed Instant**; if needed to reconstruct why an appointment was initially chosen that way, additionally store local, zone, policy, and offset/rule source version when feasible.
- `ZoneRulesProvider` is the rule-lookup mechanism; do not manually fabricate offsets and assume they reflect a whole region's historical laws.

**Code correctness ≠ policy correctness.** Enterprise schedules need ambiguous cases clarified in product requirements before choosing APIs.

## 16. Boundary test suite to include

| Test case | Example | What must be verified |
| --- | --- | --- |
| Normal winter | Berlin 2024-01-15 12:00 | Exactly one offset +01 |
| Normal summer | Berlin 2024-07-01 12:00 | Exactly one offset +02 |
| Just before gap | Berlin 2024-03-31 01:59 | Time is still valid |
| Inside gap | Berlin 2024-03-31 02:30 | 0 offsets; policy is applied |
| Just after gap | Berlin 2024-03-31 03:00 | Valid time, offset +02 |
| Inside overlap | Berlin 2024-10-27 02:30 | 2 offsets, 2 instants |
| Before/after overlap | Berlin 2024-10-27 01:59/03:00 | One offset, correct phase |
| Strict gap | `ofStrict(gap, +01, zone)` | Throws exception |
| Strict overlap valid offset | `ofStrict(overlap, +01, zone)` | Accepted |
| Strict invalid offset | `ofStrict(overlap, +03, zone)` | Throws exception |
| Shift vs next valid | 02:30 gap | 03:30 differs from 03:00 |
| Change zone keep instant | Berlin → Ho Chi Minh City | `toInstant` unchanged |
| Change zone keep local | Berlin → Ho Chi Minh City | Instant may change |
| Add day/hours across DST | 2024-03-30 12:00 | `plusDays(1)` differs from `plusHours(24)` |
| Recurring across overlap | 02:30 | Execution count matches policy (1 or 2) |
| Fixed-offset zone | `ZoneOffset.UTC` | No region gap/overlap applied |
| tzdb change | Recalculate future schedules | Clear versioning policy |
| Null/unknown zone | `ZoneId.of("bad-zone")` | Input error reported, no fallback to server |

In unit tests, pin **specific dates**, **specific zones**, and expected conditions. Do not use `LocalDateTime.now()` or the current year's transition dates to build time-dependent tests. In real-time applications, check the tzdb version in the deployment environment if it affects business logic.

## 17. Java 17+: Automated checks independent of the -ea flag

Create file **`DstBoundaryChecks.java`**:

```java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.util.List;

public class DstBoundaryChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Europe/Berlin");
        ZoneRules rules = zone.getRules();

        LocalDateTime normal =
                LocalDateTime.of(2024, 1, 15, 12, 0);
        LocalDateTime gap =
                LocalDateTime.of(2024, 3, 31, 2, 30);
        LocalDateTime overlap =
                LocalDateTime.of(2024, 10, 27, 2, 30);

        check(rules.getValidOffsets(normal).size() == 1,
                "normal must have one offset");
        check(rules.getValidOffsets(gap).isEmpty(),
                "gap must have no offsets");
        System.out.println("Normal and gap: PASS");

        List<ZoneOffset> offsets =
                rules.getValidOffsets(overlap);
        check(offsets.size() == 2,
                "overlap must have two offsets");
        check(offsets.get(0).equals(ZoneOffset.ofHours(2)),
                "wrong earlier offset");
        check(offsets.get(1).equals(ZoneOffset.ofHours(1)),
                "wrong later offset");
        System.out.println("Overlap offsets: PASS");

        ZonedDateTime earlier = overlap.atZone(zone);
        ZonedDateTime later =
                earlier.withLaterOffsetAtOverlap();

        check(Duration.between(
                earlier.toInstant(), later.toInstant())
                .toHours() == 1, "wrong instant difference");
        System.out.println("Two instants: PASS");

        check(gap.atZone(zone)
                .toLocalDateTime()
                .equals(LocalDateTime.of(
                        2024, 3, 31, 3, 30)),
                "gap did not shift by duration");
        check(rules.getTransition(gap)
                .getDateTimeAfter()
                .equals(LocalDateTime.of(
                        2024, 3, 31, 3, 0)),
                "incorrect next valid local time");
        System.out.println("Gap policies: PASS");

        boolean rejectedGap = false;
        try {
            ZonedDateTime.ofStrict(
                    gap, ZoneOffset.ofHours(1), zone);
        } catch (DateTimeException ex) {
            rejectedGap = true;
        }
        check(rejectedGap, "ofStrict accepted gap");
        System.out.println("Strict validation: PASS");

        Instant instant =
                Instant.parse("2024-10-27T01:30:00Z");
        check(instant.atZone(zone)
                .toLocalDateTime().equals(overlap),
                "wrong local from instant");
        check(instant.atZone(zone)
                .getOffset().equals(ZoneOffset.ofHours(1)),
                "wrong offset from instant");
        System.out.println("Instant conversion: PASS");
    }
}
```

Run:

```bash
javac --release 17 DstBoundaryChecks.java
java DstBoundaryChecks
```

**Stdout:**

```text
Normal and gap: PASS
Overlap offsets: PASS
Two instants: PASS
Gap policies: PASS
Strict validation: PASS
Instant conversion: PASS
```

`check` explicitly throws `AssertionError` so the checks work without enabling `-ea`. The dataset illustrates Berlin 2024 transitions; similar tests can be written for the zones, histories, and edge cases actually supported by your product. Testing Java behavior **does not replace** testing business policy choices.

## 18. Common mistakes to avoid

1. **Calling `atZone` thinking it only attaches a ZoneId label:** the function can change the **local time** during a gap.
2. **Thinking every LocalDateTime in every zone has one instant:** gap has 0, overlap has 2.
3. **Thinking `atZone` throws an exception on a gap:** by default it shifts by the gap duration.
4. **Thinking `atZone` always chooses the later occurrence in an overlap:** by default it chooses the earlier offset.
5. **Conflating "shift by gap" and "first valid boundary":** Berlin 02:30 produces 03:30 and 03:00 respectively.
6. **Hardcoding a gap to always be one hour:** offset changes can differ from 1 hour; inspect the transition.
7. **Calling `ZoneRules.getOffset(local)` and assuming local is valid:** the API returns a best offset even in gaps/overlaps.
8. **Using `getTransition(local)` without null checks:** normal times have no corresponding transition.
9. **Using `ofLocal` as a strict validator:** an invalid preferred offset may be ignored and fall back.
10. **Using `ofInstant(local, offset, zone)` instead of `ofStrict`:** `ofInstant` preserves the instant without confirming `local + offset` is valid in the zone.
11. **Using `withLaterOffsetAtOverlap` to "fix" a gap:** it only takes effect in an overlap.
12. **Confusing earlier/later offset with numerical comparison of `+01`/`+02`:** the names refer to the two occurrences across the transition.
13. **Storing only `LocalDateTime` for audit transactions:** loses instant information during overlaps.
14. **Storing only a fixed offset for regional recurring schedules:** lacks rules for seasonal or legal offset changes.
15. **Changing timezones with `withZoneSameLocal` when wanting to display a past event:** the instant is altered.
16. **Treating `plusDays(1)` as always 24 hours:** a local calendar day across DST can be 23 or 25 hours.
17. **Storing two overlap events under the same local key:** two instants could collide/merge.
18. **Using `ZoneId.systemDefault()` for global contracts:** the server may run in a different zone from the venue.
19. **Treating 2024 Berlin laws as permanent laws:** tzdb and national regulations can change.
20. **Automatically changing a booked time without notifying:** can violate user intent.
21. **Thinking `ZonedDateTime` can be mutated in place:** `java.time` types are immutable; methods return new instances.
22. **Assuming two ZonedDateTimes with equal local fields represent the same instant:** compare `toInstant()` or use timeline comparison APIs.
23. **Assuming two ZonedDateTimes in different zones represent different points in time despite equal instants:** `equals` compares multiple components; for timeline equality use `toInstant().equals(...)` or `isEqual(...)`.
24. **Generating two executions in an overlap from a single `atZone` call:** you must inspect both offsets and explicitly produce 1 or 2 instants.
25. **Relying on current wall time to test clock changes:** use fixed dates and control tzdb in the environment.

## 19. Checklist for designing a system resolving non-unique times

Before passing a local time into a scheduler/booking/API, answer:

1. Is the input an **Instant** or a **LocalDateTime**? Only local times can require a gap/overlap choice when attaching a zone.
2. Are you storing a **region ZoneId** rather than just a fixed offset?
3. Are you checking `rules.getValidOffsets(local)` before committing the point in time?
4. If a **gap**, will you REJECT, SHIFT_FORWARD_BY_GAP, NEXT_VALID_LOCAL_TIME, or SKIP the run? Is this a decision the user knows about?
5. If an **overlap**, will you pick EARLIER, LATER, REJECT, or create **two** occurrences?
6. When the user supplies an offset, do you verify it belongs to `rules.getValidOffsets(local)` for that region?
7. Have you distinguished `ofStrict` from `ofLocal` and `ofInstant`?
8. Does "one day later" mean **local calendar day** or **24 absolute hours**?
9. Is the stored data sufficient to reconstruct both the **resolved Instant** and the user's intended schedule context?
10. If tzdb changes in the future, under what policy will recurring events and booked schedules be **recalculated or kept at the same instant**?
11. Are there tests for normal, gap, overlap, invalid offset, transition-adjacent days, zone switching, and durations?
12. When displaying two 02:30 occurrences, does the UI clearly indicate offset/occurrence so users understand the difference?

## 20. Self-check questions

1. Why doesn't `LocalDateTime.of(2024,10,27,2,30)` in Berlin pinpoint a unique Instant?
2. How many items can `rules.getValidOffsets(local)` return? What does each case mean?
3. What local time does `LocalDateTime.of(2024,3,31,2,30).atZone(Berlin)` produce in the example? Why not 03:00?
4. If business logic chooses the **first valid local boundary after the gap**, which API provides that boundary?
5. Which offset does `atZone` pick by default in an overlap? How do you select the second 02:30?
6. Does `ZonedDateTime.ofStrict(overlap, +03:00, Berlin)` succeed? Why?
7. Is `ZoneRules.getOffset(LocalDateTime)` sufficient to assert a time is valid and unique?
8. What two Instants does `2024-10-27T02:30` produce with `+02:00` and `+01:00`?
9. How does `withZoneSameInstant` differ from `withZoneSameLocal` when converting Berlin to Ho Chi Minh City?
10. Why does `plusDays(1)` differ from `plusHours(24)` across the spring DST jump?
11. If an application wants to run a job **twice** during an overlap, is a single `atZone` call enough?
12. When scheduling recurring events across multiple years, is storing only offset `+01:00` enough to preserve Berlin local time?

**Hints:** (1) it has two valid offsets. (2) 0 = gap, 1 = normal, 2 = overlap. (3) 03:30 because it shifts forward by one hour, keeping :30. (4) `getTransition(local).getDateTimeAfter()`. (5) earlier offset; use `withLaterOffsetAtOverlap()` or `ofStrict` with the later offset. (6) no; offset +03 is invalid in Berlin at that time. (7) no; the API returns a best offset for gaps/overlaps. (8) 00:30Z and 01:30Z. (9) the former keeps Instant, the latter keeps local fields and can change Instant. (10) the local calendar day has 23 hours in the example. (11) no; explicitly generate two Instants. (12) no, you need the region ZoneId and a policy.

**Conclusion:** `LocalDateTime.atZone` is a **resolution** of local date–time under region rules, not a harmless tagging operation. In normal times, there is one offset; in a gap, there is no offset and Java defaults to **shifting forward**; in an overlap, there are two offsets and Java defaults to the **earlier occurrence**. In real applications, specify explicit **gap policy / overlap policy**, inspect `ZoneRules`, choose `ofStrict` when offset verification is needed, keep `Instant` for past events, and keep `ZoneId` for regional schedules. That is how you avoid misbooking, duplicating, or losing events when local clocks change.

## Official Java documentation — current APIs

- `LocalDateTime.atZone` — gap/overlap resolution: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html
- `ZonedDateTime` — `ofLocal`, `ofStrict`, `ofInstant`, `withEarlierOffsetAtOverlap`, `withLaterOffsetAtOverlap`, and zone switching: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html
- `ZoneRules` — `getValidOffsets`, `getOffset`, `getTransition`, `isValidOffset`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html
- `ZoneOffsetTransition` — `isGap`, `isOverlap`, `getDuration`, `getDateTimeAfter`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneOffsetTransition.html
- `ZoneId` — region names and fixed offsets: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html
- `Instant` — a UTC point in time: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html
- `Duration` — actual elapsed duration between instants: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html
- Overview of `java.time` and local/zoned/instant types: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/package-summary.html

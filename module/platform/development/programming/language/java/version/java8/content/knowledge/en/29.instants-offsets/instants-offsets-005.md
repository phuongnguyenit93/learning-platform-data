# Converting Between Instant and Offset-Based Times in Java

## 1. Objectives and High-Level Overview

In `java.time`, multiple types can describe an event occurring at 12:30 UTC while displaying it differently according to a UTC offset. When building APIs, logging, exchanging events across systems, and rendering user interfaces, it is crucial to understand that **converting while preserving the point in time** and **reassigning a local time** are not the same operation.

Three concepts to distinguish:

- **`Instant`:** an **absolute point in time** on Java's timeline, measured from epoch `1970-01-01T00:00:00Z` with nanosecond resolution. It **does not store a timezone, UTC offset, or local display calendar**.
- **`ZoneOffset`:** a fixed difference relative to UTC, e.g., `Z`/`+00:00`, `+07:00`, or `-04:00`. It holds no history of offset transitions for a geographic region.
- **`OffsetDateTime`:** **local date + time + offset**. From these three components, a **single unique Instant** is determined when the value is valid.

One point in time represented across multiple offsets:

```text
Instant:          2024-06-01T12:30:45Z
                          |
         +----------------+------------------+
         |                                   |
  Offset +07:00                         Offset -04:00
         |                                   |
2024-06-01T19:30:45+07:00         2024-06-01T08:30:45-04:00
         |                                   |
         +---------------+-------------------+
                         |
                   Same Instant
               2024-06-01T12:30:45Z
```

The two views at the bottom **have different local clocks** yet share the same **actual point in time**.

This lesson covers current APIs:

- `instant.atOffset(offset)` or `OffsetDateTime.ofInstant(instant, offsetOrZone)`: from `Instant` to an offset-based date-time.
- `offsetDateTime.toInstant()`: from `OffsetDateTime` back to `Instant`.
- `localDateTime.atOffset(offset)` and `localDateTime.toInstant(offset)`: when the input has only local time, a **justified offset** must be supplied.
- `withOffsetSameInstant` and `withOffsetSameLocal`: two **completely different** transformations.
- Converting via geographic `ZoneId`, DST, parsing, checking timeline equality, precision, and data limits.

These APIs have existed since Java 8 and **remain appropriate in modern Java**. The complete programs use JDK 17+ and require no legacy techniques. This lesson does not use `java.util.Date`/`Calendar` to substitute modern representations.

## 2. Which Data Type Carries What Information?

| Type | What Value Does It Hold? | Directly Convertible to Instant? | When to Use? |
| --- | --- | --- | --- |
| `Instant` | Point in time on the timeline | It is already an Instant | Storing event timestamps, transferring points in time across systems |
| `ZoneOffset` | Fixed difference from UTC | Not a date-time | Describing a specific offset |
| `LocalDateTime` | Date + time, **no offset/zone** | No if offset/zone is missing | Local time without a way to determine the UTC point |
| `OffsetDateTime` | Local date + time + offset | **Yes**, via `toInstant()` | APIs or data carrying an already resolved offset |
| `ZonedDateTime` | Date-time + `ZoneId` and resolved offset | **Yes**, via `toInstant()` | Regional appointments, DST rules, and historical time zones |
| `OffsetTime` | Local time + offset, **no date** | Does not represent a standalone Instant | Time of day with offset when the date is not yet known |

The key point is that **OffsetDateTime does not store a geographic ZoneId**. For example, `2024-07-15T14:00+02:00` gives the offset at that time, yet does not tell whether it came from Paris, another region using `+02:00`, or direct user input.

`ZoneOffset` is a subclass of `ZoneId` in the Java API, so a `ZoneOffset` can be passed to some methods expecting `ZoneId`. However, if an application needs **date-dependent offset transition rules**, it must use a regional `ZoneId` such as `"Europe/Paris"` or `"Asia/Ho_Chi_Minh"`, not a fixed offset as a full stand-in.

### 2.1. Epoch, Z Notation, and Offsets

- `Instant.EPOCH` represents `1970-01-01T00:00:00Z`.
- `Z` in an ISO string means zero offset: `+00:00`.
- `+07:00` states that local time is **seven hours ahead of UTC**: to compute UTC, **subtract** 7 hours.
- `-04:00` states that local time is **four hours behind UTC**: to compute UTC, **add** 4 hours.

Example:

```text
2024-06-01 19:30:45 +07:00
-                  07:00
--------------------------------
2024-06-01 12:30:45 UTC
```

**Do not mistake "+07:00" as adding 7 hours when converting from local to UTC.** The offset sign expresses the relationship between **local time** and **UTC**, not an arbitrary addition instruction.

## 3. Core APIs for Bidirectional Conversion

### 3.1. Instant → OffsetDateTime

Direct syntax:

```java
// Illustrative snippet; import java.time.*.
Instant instant = Instant.parse("2024-06-01T12:30:45Z");
ZoneOffset offset = ZoneOffset.ofHours(7);

OffsetDateTime displayed = instant.atOffset(offset);
// 2024-06-01T19:30:45+07:00
```

Equivalent form passing a `ZoneOffset`:

```java
// Illustrative snippet.
OffsetDateTime displayed =
    OffsetDateTime.ofInstant(instant, offset);
```

You can use `OffsetDateTime.ofInstant(instant, ZoneId.of("Europe/Paris"))` to **look up the effective offset at that point in time** per time-zone rules. The result is still an `OffsetDateTime`, so it **does not retain the Paris ZoneId** after conversion.

### 3.2. OffsetDateTime → Instant

```java
// Illustrative snippet.
Instant restored = displayed.toInstant();
// 2024-06-01T12:30:45Z
```

This conversion **does not consult the system timezone**, because `OffsetDateTime` already contains the full date, time, and offset. It does not depend on `ZoneId.systemDefault()`.

### 3.3. Conceptual Formula

```text
Instant (UTC) + ZoneOffset -> local date-time + ZoneOffset
OffsetDateTime            -> equivalent Instant on the timeline
```

Written in simple mathematical notation:

```text
local clock = UTC instant + offset
UTC instant = local clock - offset
```

Actual arithmetic must also properly roll dates, months, and years across midnight, including month/year boundaries. Never manually add/subtract hour strings and forget to update the date: **use the `java.time` API**.

### 3.4. Not Every Instant Can Convert to OffsetDateTime

`Instant` supports a wider time range than `OffsetDateTime`'s maximum local date-time range. For an `Instant` at the far boundary, `instant.atOffset(offset)` can throw `DateTimeException` when the resulting local date exceeds representable bounds. This is a valid exception per Javadoc, **not a bug in UTC/offset arithmetic**.

## 4. Example 1 — Bidirectional Conversion Preserving the Point in Time

Create file **InstantOffsetBasicsDemo.java**:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

public class InstantOffsetBasicsDemo {
    public static void main(String[] args) {
        Instant point =
            Instant.parse("2024-06-01T12:30:45Z");

        OffsetDateTime hcm =
            point.atOffset(ZoneOffset.ofHours(7));

        OffsetDateTime west =
            OffsetDateTime.ofInstant(
                point,
                ZoneOffset.ofHours(-4)
            );

        System.out.println("instant=" + point);
        System.out.println("hcm=" + hcm);
        System.out.println("west=" + west);

        System.out.println("roundTrip=" +
            point.equals(hcm.toInstant()));

        System.out.println("equalInstant=" +
            hcm.isEqual(west));
    }
}
```

Compile and run:

```bash
javac InstantOffsetBasicsDemo.java
java InstantOffsetBasicsDemo
```

Verified stdout:

```text
instant=2024-06-01T12:30:45Z
hcm=2024-06-01T19:30:45+07:00
west=2024-06-01T08:30:45-04:00
roundTrip=true
equalInstant=true
```

**Explanation:**

1. `Instant.parse(...)` creates an explicit UTC point in time, independent of the host machine's date/time.
2. `atOffset(+07:00)` produces local clock 19:30:45 with offset +07:00.
3. `ofInstant(..., -04:00)` produces local clock 08:30:45 with offset -04:00.
4. `hcm.toInstant()` equals `point`: converting back to the timeline does not alter the event.
5. `hcm.isEqual(west)` returns `true` because both values describe **the same point in time** even though their local date-times and offsets differ.

**Do not misunderstand the variable name `hcm`:** It is named for an illustrative display at offset +07:00, and **does not mean** the object stores the timezone identifier `Asia/Ho_Chi_Minh`. An offset is not a regional identity.

## 5. Two Distinct Offset Changes: SameInstant and SameLocal

This is one of the most serious mistakes when converting timestamps with offsets.

`OffsetDateTime` provides:

```java
// Illustrative API signatures.
OffsetDateTime withOffsetSameInstant(ZoneOffset offset);

OffsetDateTime withOffsetSameLocal(ZoneOffset offset);
```

### 5.1. withOffsetSameInstant: Preserves the Instant

Suppose:

```text
2024-03-10T10:30+07:00
               |
         same Instant
               |
2024-03-09T22:30-05:00
```

Because the new offset is **12 hours** smaller than the old offset, the local clock must decrease by **12 hours** to point to the same Instant.

`withOffsetSameInstant(newOffset)` preserves the position on the timeline and adjusts the local date-time accordingly. This is usually **the right choice when displaying the same event at a different offset**.

### 5.2. withOffsetSameLocal: Preserves the Wall-Clock Time

```text
2024-03-10T10:30+07:00 = 2024-03-10T03:30Z

withOffsetSameLocal(-05:00)

2024-03-10T10:30-05:00 = 2024-03-10T15:30Z
```

`withOffsetSameLocal(newOffset)` keeps **the date/time fields** unchanged and only replaces the offset. Therefore, it typically creates **a different absolute point in time**.

It is only correct when the business requirement is to **reinterpret** the same local clock under a new offset, not to change the display view of an event that already happened.

| Need | Method |
| --- | --- |
| View an event's timestamp at another offset | `withOffsetSameInstant` |
| Keep local clock 10:30, assign a different offset to describe a new point in time | `withOffsetSameLocal` |
| Do not know the current offset yet, only have local date-time | Determine zone/offset before creating `OffsetDateTime` |
| Do not want to alter the event timestamp | Avoid `withOffsetSameLocal` |

### Example 2 — SameInstantVsSameLocalDemo.java

Create file **SameInstantVsSameLocalDemo.java**:

```java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

public class SameInstantVsSameLocalDemo {
    public static void main(String[] args) {
        OffsetDateTime base =
            OffsetDateTime.parse("2024-03-10T10:30+07:00");

        ZoneOffset west = ZoneOffset.ofHours(-5);

        OffsetDateTime sameInstant =
            base.withOffsetSameInstant(west);

        OffsetDateTime sameLocal =
            base.withOffsetSameLocal(west);

        System.out.println("base=" + base);
        System.out.println("sameInstant=" + sameInstant);
        System.out.println("sameLocal=" + sameLocal);

        System.out.println("baseInstant=" +
            base.toInstant());

        System.out.println("sameInstantUTC=" +
            sameInstant.toInstant());

        System.out.println("sameLocalUTC=" +
            sameLocal.toInstant());

        System.out.println("sameInstantEqual=" +
            base.toInstant().equals(sameInstant.toInstant()));

        System.out.println("sameLocalEqual=" +
            base.toInstant().equals(sameLocal.toInstant()));
    }
}
```

```bash
javac SameInstantVsSameLocalDemo.java
java SameInstantVsSameLocalDemo
```

Stdout:

```text
base=2024-03-10T10:30+07:00
sameInstant=2024-03-09T22:30-05:00
sameLocal=2024-03-10T10:30-05:00
baseInstant=2024-03-10T03:30:00Z
sameInstantUTC=2024-03-10T03:30:00Z
sameLocalUTC=2024-03-10T15:30:00Z
sameInstantEqual=true
sameLocalEqual=false
```

**Why does this difference matter?**

- `sameInstant` preserves the `03:30Z` timestamp, yet the local clock at offset `-05:00` is **22:30 the previous day**.
- `sameLocal` preserves the digits `10:30`, turning the timestamp into `15:30Z`—**12 hours later** than the original event.
- Changing an offset can **change the calendar date**, not just the hour number.

If an application displays payment, transaction, or audit event times, misusing `withOffsetSameLocal` can shift records to the wrong point in time. When you want to **preserve the event**, prefer `withOffsetSameInstant` or convert via `Instant`.

## 6. LocalDateTime Needs an Offset to Become an Instant

`LocalDateTime` only carries year-month-day-hour-minute-second-nanosecond fields. It **contains no timezone or offset**.

Example:

```text
LocalDateTime: 2024-01-02T09:15

If offset +07:00 -> Instant 2024-01-02T02:15Z
If offset -05:00 -> Instant 2024-01-02T14:15Z
```

The same local clock can correspond to many points on the timeline. Therefore, **a unique Instant cannot be inferred from a LocalDateTime when offset/zone information is missing**.

### 6.1. Valid Methods

```java
// Illustrative snippet: local and offset already exist.
OffsetDateTime withOffset = local.atOffset(offset);
Instant timestamp = local.toInstant(offset);
Instant timestampViaOffset = withOffset.toInstant();
```

Both paths for computing the Instant are equivalent for the same valid `local` and `offset`.

**Important:** `local.atOffset(offset)` only **attaches the specified offset** to the local time; it does not verify that the offset is the **correct one for a geographic region** on that date. If you only have a region name like `Europe/Paris`, use `ZoneId` and DST rules rather than picking an offset based on today's date.

### Example 3 — LocalDateTimeConversionDemo.java

Create file **LocalDateTimeConversionDemo.java**:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

public class LocalDateTimeConversionDemo {
    public static void main(String[] args) {
        LocalDateTime local =
            LocalDateTime.of(2024, 1, 2, 9, 15);

        OffsetDateTime east =
            local.atOffset(ZoneOffset.ofHours(7));

        OffsetDateTime west =
            local.atOffset(ZoneOffset.ofHours(-5));

        System.out.println("local=" + local);
        System.out.println("east=" + east.toInstant());
        System.out.println("west=" + west.toInstant());

        System.out.println("different=" +
            !east.toInstant().equals(west.toInstant()));

        System.out.println("explicit=" +
            local.toInstant(ZoneOffset.ofHours(7)));
    }
}
```

```bash
javac LocalDateTimeConversionDemo.java
java LocalDateTimeConversionDemo
```

Stdout:

```text
local=2024-01-02T09:15
east=2024-01-02T02:15:00Z
west=2024-01-02T14:15:00Z
different=true
explicit=2024-01-02T02:15:00Z
```

**Lesson from the example:** There is no zero-argument `local.toInstant()` on `LocalDateTime` to "guess an offset"; the method requires a suitable `ZoneOffset`. If the input is the time of a past event lacking offset/zone, **there is not enough data to accurately recover the timestamp**.

### 6.2. LocalDateTime Is Not Equivalent to OffsetDateTime

`LocalDateTime.parse("2024-01-02T09:15")` is valid, whereas `OffsetDateTime.parse("2024-01-02T09:15")` is invalid because the ISO offset parser requires an offset. Never silently fill in the server's timezone to "patch" a missing offset when the API contract requires an offset-aware timestamp.

## 7. Geographic ZoneId, UTC Offsets, and DST

### 7.1. Instant → OffsetDateTime from a Timezone Region

`OffsetDateTime.ofInstant(instant, ZoneId)` accepts a regional `ZoneId` such as `Europe/Paris`. Java consults timezone rules **at the exact Instant being converted** to pick the right offset for that time.

Example:

```text
2024-01-15T12:00:00Z in Europe/Paris -> 13:00+01:00
2024-07-15T12:00:00Z in Europe/Paris -> 14:00+02:00
```

Both start from 12:00 UTC, yet Paris time differs because of DST. Never choose Paris's offset **once for every day of the year**.

### 7.2. OffsetDateTime Does Not Retain Region Identity

After:

```java
// Illustrative snippet.
OffsetDateTime result =
    OffsetDateTime.ofInstant(instant, ZoneId.of("Europe/Paris"));
```

`result` holds a local date-time and an offset, **no longer `"Europe/Paris"`**. If you need to keep the geographic region to resolve future appointments, use:

```java
// Illustrative snippet.
ZonedDateTime zoned =
    instant.atZone(ZoneId.of("Europe/Paris"));
```

`ZonedDateTime` stores both the `ZoneId` and the effective offset; this is useful when handling appointments or recurring events under local rules.

### 7.3. DST Gaps/Overlaps: What Happens in the Reverse Direction?

Starting from an **Instant** and a valid `ZoneId`, the offset at that time is uniquely determined by the rules. Converting `Instant -> ZonedDateTime/OffsetDateTime` has no ambiguity about "which Instant".

However, starting from **`LocalDateTime` + `ZoneId`**:

- *Gap:* a local time may **not exist** in that region.
- *Overlap:* a local time may occur **twice** with two different offsets.
- Once you have both the local time and an offset **verified as valid for the region**, you can convert uniquely to an Instant.

To check a local time against a region, call `zone.getRules().getValidOffsets(local)`. If the list is empty, it is a gap; if there are two offsets, a policy must select one during the overlap. `ZonedDateTime.ofStrict(local, offset, zone)` rejects an invalid offset for the local/zone pair.

Never treat a fixed `ZoneOffset` as equivalent to full DST rules or assume a country name always corresponds to a single offset across all historical eras.

### Example 4 — RegionOffsetDemo.java

Create file **RegionOffsetDemo.java**:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;

public class RegionOffsetDemo {
    public static void main(String[] args) {
        ZoneId paris = ZoneId.of("Europe/Paris");

        Instant winter =
            Instant.parse("2024-01-15T12:00:00Z");

        Instant summer =
            Instant.parse("2024-07-15T12:00:00Z");

        OffsetDateTime w =
            OffsetDateTime.ofInstant(winter, paris);

        OffsetDateTime s =
            OffsetDateTime.ofInstant(summer, paris);

        System.out.println("winter=" + w);
        System.out.println("summer=" + s);

        System.out.println("regionInOffset=" +
            w.toString().contains("[Europe/Paris]"));

        System.out.println("zoned=" +
            winter.atZone(paris));

        System.out.println("sameWinterInstant=" +
            winter.equals(w.toInstant()));

        LocalDateTime ambiguous =
            LocalDateTime.of(2024, 10, 27, 2, 30);

        System.out.println("validOffsets=" +
            paris.getRules().getValidOffsets(ambiguous));

        System.out.println("early=" +
            ambiguous.toInstant(ZoneOffset.ofHours(2)));

        System.out.println("late=" +
            ambiguous.toInstant(ZoneOffset.ofHours(1)));
    }
}
```

```bash
javac RegionOffsetDemo.java
java RegionOffsetDemo
```

Stdout verified against the JDK's historical timezone rules for 2024:

```text
winter=2024-01-15T13:00+01:00
summer=2024-07-15T14:00+02:00
regionInOffset=false
zoned=2024-01-15T13:00+01:00[Europe/Paris]
sameWinterInstant=true
validOffsets=[+02:00, +01:00]
early=2024-10-27T00:30:00Z
late=2024-10-27T01:30:00Z
```

**Meaning:**

1. `winter` and `summer` are converted from specific Instants into offsets per the rules on each date.
2. `OffsetDateTime` does not keep the `[Europe/Paris]` suffix, whereas `ZonedDateTime` retains the region identifier.
3. During the overlap on 2024-10-27, the same `02:30` in Paris has two offsets, `+02:00` and `+01:00`; they yield **two Instants one hour apart**.
4. `LocalDateTime.toInstant(offset)` simply uses the supplied offset without checking whether Paris accepts that offset. If business validation is needed, call `ZoneRules.getValidOffsets(...)` or strict APIs.

**Reproducibility:** Timezone region results depend on the TZDB rule data bundled in the JDK. This example fixes historical dates in 2024; for long-term deployments, manage TZDB versions and test temporal data in the application's supported environment.

## 8. Comparison: equals vs. Same Instant

Given two values:

```text
a = 2024-06-01T19:30+07:00
b = 2024-06-01T08:30-04:00
```

They are two different representations of the same `2024-06-01T12:30Z`.

- `a.equals(b)` checks equality of **local date-time and offset**, so it is `false` in the example.
- `a.isEqual(b)` checks whether they share the same **Instant**, so it is `true`.
- `a.toInstant().equals(b.toInstant())` is also `true`.
- `a.isBefore(b)`/`isAfter(b)` are based on Instant; both are `false` when at the exact same point in time.

`OffsetDateTime.compareTo(...)` includes ordering logic to remain consistent with `equals`; it should not be used in place of `isEqual` when the business question is simply "do two records have the same timestamp?". For a pair with the same Instant but different offsets, `compareTo` is not guaranteed to return `0`.

### Example 5 — ComparisonDemo.java

Create file **ComparisonDemo.java**:

```java
import java.time.OffsetDateTime;

public class ComparisonDemo {
    public static void main(String[] args) {
        OffsetDateTime a = OffsetDateTime.parse(
            "2024-06-01T19:30+07:00"
        );

        OffsetDateTime b = OffsetDateTime.parse(
            "2024-06-01T08:30-04:00"
        );

        System.out.println("aInstant=" + a.toInstant());
        System.out.println("bInstant=" + b.toInstant());

        System.out.println("equals=" + a.equals(b));
        System.out.println("isEqual=" + a.isEqual(b));
        System.out.println("aBeforeB=" + a.isBefore(b));

        System.out.println("instantEquals=" +
            a.toInstant().equals(b.toInstant()));
    }
}
```

```bash
javac ComparisonDemo.java
java ComparisonDemo
```

Stdout:

```text
aInstant=2024-06-01T12:30:00Z
bInstant=2024-06-01T12:30:00Z
equals=false
isEqual=true
aBeforeB=false
instantEquals=true
```

**Takeaway:** When reconciling event timestamps from multiple regions, normalize comparison logic to **Instant** if only occurrence time matters. However, if comparing both the display representation and the originally selected offset, `OffsetDateTime.equals` distinguishes them.

Do not pick a comparison method merely because its name looks close; choose according to **the question's semantics**.

## 9. Epoch Seconds, Milliseconds, and Nanosecond Precision

`Instant` holds a `long` epoch-second along with a nanosecond part in `0..999,999,999`. It can represent points in time down to nanoseconds **at the data-structure level**, yet that **does not guarantee** the machine's physical clock provides actual nanosecond accuracy.

Commonly used APIs:

| API | Meaning |
| --- | --- |
| `Instant.ofEpochSecond(seconds)` | Creates Instant from seconds since epoch |
| `Instant.ofEpochSecond(seconds, nanoAdjustment)` | Creates Instant from seconds and nanosecond adjustment |
| `Instant.ofEpochMilli(millis)` | Creates Instant from milliseconds since epoch |
| `instant.getEpochSecond()` | Gets epoch seconds |
| `instant.getNano()` | Gets nanosecond part within the second |
| `instant.toEpochMilli()` | Converts to milliseconds, potentially dropping sub-millisecond fractions |
| `instant.atOffset(ZoneOffset.UTC)` | Displays at UTC offset without changing Instant |

**Be careful with units.** A JavaScript system or one API may send epoch **milliseconds**, while another API sends epoch **seconds**. Confusing the two units produces dates wildly far off.

### 9.1. Converting Through Milliseconds Can Lose Information

A timestamp `1970-01-01T00:00:00.123456789Z` contains 123,456,789 nanoseconds within the second. When converted to milliseconds, only `123` milliseconds remain. If recreated with `Instant.ofEpochMilli(123)`, the result is `.123Z`, missing the trailing `456789` nanoseconds.

**Do not treat round-tripping through `long millis` as lossless for every Instant.** If nanosecond precision must be preserved, store as `Instant`, ISO text with full precision, or a `seconds+nanos` pair per schema contract.

### Example 6 — PrecisionEpochDemo.java

Create file **PrecisionEpochDemo.java**:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

public class PrecisionEpochDemo {
    public static void main(String[] args) {
        Instant t =
            Instant.ofEpochSecond(0, 123_456_789);

        OffsetDateTime asUtc =
            t.atOffset(ZoneOffset.UTC);

        long millis = t.toEpochMilli();
        Instant coarse = Instant.ofEpochMilli(millis);

        System.out.println("instant=" + t);
        System.out.println("offset=" + asUtc);

        System.out.println("epochSecond=" +
            t.getEpochSecond());

        System.out.println("nano=" + t.getNano());
        System.out.println("millis=" + millis);
        System.out.println("coarse=" + coarse);

        System.out.println("lostNanos=" +
            !coarse.equals(t));

        System.out.println("fullRoundTrip=" +
            asUtc.toInstant().equals(t));
    }
}
```

```bash
javac PrecisionEpochDemo.java
java PrecisionEpochDemo
```

Stdout:

```text
instant=1970-01-01T00:00:00.123456789Z
offset=1970-01-01T00:00:00.123456789Z
epochSecond=0
nano=123456789
millis=123
coarse=1970-01-01T00:00:00.123Z
lostNanos=true
fullRoundTrip=true
```

Here `OffsetDateTime.toInstant()` preserves the entire nanosecond fraction. Data loss comes from the step **truncating down to milliseconds**, not from the offset conversion.

**Range limitation:** For some Instants very far in the past/future, `toEpochMilli()` can throw `ArithmeticException` because the millisecond value exceeds the `long` range. Never assume every `Instant` can be converted to a `long millis`.

## 10. Parsing: Offset Strings Must Have a Valid Offset

`Instant.parse(...)` normally parses ISO instant strings representing UTC points in time, e.g.:

```java
// Illustrative code.
Instant t = Instant.parse("2024-06-01T12:30:45Z");
```

`OffsetDateTime.parse(...)` uses an ISO format containing an **offset**:

```java
// Illustrative code.
OffsetDateTime t =
    OffsetDateTime.parse("2024-02-29T10:15:30+07:00");
```

A string containing only local date-time such as `"2024-02-29T10:15"` **lacks an offset**, and thus is unsuitable for default `OffsetDateTime` parsing. Nor should you arbitrarily append `"Z"` if you do not know whether the time is actually UTC.

`DateTimeParseException` is a subclass of `DateTimeException` thrown when parsing fails. Inputs such as Feb 30, out-of-range offsets, syntax errors, or missing offsets should be validated at the **data boundary**.

### 10.1. Handling Null and Invalid Dates

- `OffsetDateTime.parse(null)` is not treated as "no date"; a `null` argument violates the non-null contract.
- `ZoneOffset.ofHours(19)` is invalid because offsets have a maximum range of ±18 hours.
- `Instant.MAX.atOffset(ZoneOffset.UTC)` can throw `DateTimeException` because Instant's representable range is wider than local date-time with offset.
- `OffsetDateTime.parse("2024-02-30T10:15+07:00")` fails because the date does not exist.
- `OffsetDateTime.parse("2024-02-29T10:15")` fails because there is no offset.

**Do not catch a parse error and silently assign `ZoneOffset.UTC` when the user only supplied local time**, unless the API contract explicitly states that offset-less inputs **are interpreted as UTC**.

### Example 7 — OffsetValidationDemo.java

Create file **OffsetValidationDemo.java**:

```java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;

public class OffsetValidationDemo {
    static void tryParse(String input) {
        try {
            OffsetDateTime value =
                OffsetDateTime.parse(input);

            System.out.println("valid=" +
                value.toInstant());
        } catch (DateTimeParseException ex) {
            System.out.println("invalid=" + input);
        }
    }

    public static void main(String[] args) {
        tryParse("2024-02-29T10:15:30+07:00");
        tryParse("2024-02-30T10:15+07:00");
        tryParse("2024-02-29T10:15");

        try {
            ZoneOffset.ofHours(19);
        } catch (DateTimeException ex) {
            System.out.println("offset19=REJECTED");
        }

        try {
            Instant.MAX.atOffset(ZoneOffset.UTC);
        } catch (DateTimeException ex) {
            System.out.println("hugeInstant=REJECTED");
        }
    }
}
```

```bash
javac OffsetValidationDemo.java
java OffsetValidationDemo
```

Stdout:

```text
valid=2024-02-29T03:15:30Z
invalid=2024-02-30T10:15+07:00
invalid=2024-02-29T10:15
offset19=REJECTED
hugeInstant=REJECTED
```

**Logging note:** The example prints dummy inputs directly for easy inspection. In real applications, do not log raw user payloads or personal data if inconsistent with security policies; return error codes such as `INVALID_OFFSET_DATE_TIME` or `MISSING_OFFSET` and log diagnostics only at permitted levels.

## 11. Two Transformations That Look Similar Yet Have Different Contracts

| Code | Result | Preserves Instant? |
| --- | --- | --- |
| `instant.atOffset(+07:00)` | OffsetDateTime at +07:00 | Yes |
| `OffsetDateTime.ofInstant(instant, parisZone)` | OffsetDateTime with Paris's offset per rules at Instant | Yes |
| `offsetDateTime.toInstant()` | Instant of the same event | Yes |
| `odt.withOffsetSameInstant(-04:00)` | Different local time, new offset | **Yes** |
| `odt.withOffsetSameLocal(-04:00)` | Keeps local clock, new offset | **Not necessarily** |
| `local.atOffset(+07:00)` | Attaches chosen offset to LocalDateTime | No prior Instant to "preserve" |
| `local.toInstant(+07:00)` | Instant derived from local and offset | Cannot be known right if offset was guessed |
| `instant.atZone(parisZone)` | ZonedDateTime retaining ZoneId Paris | Yes |
| `odt.toLocalDateTime()` | Drops offset, leaving only local clock | **Loses information** |
| `odt.toEpochSecond()` | Epoch second of the Instant | Keeps seconds but **loses nanos** in the `long` alone |

**Quick rule of thumb:** If you are only **changing the representation of the same timestamp**, use APIs meaning "same instant". If you intentionally keep the local clock while assigning a new offset, understand that you are **changing the timestamp**.

### 11.1. Do Not Drop the Offset Too Early

The following loses information:

```java
// Illustrative snippet; odt is an OffsetDateTime.
LocalDateTime local = odt.toLocalDateTime();
```

From `local` alone, the original Instant cannot be accurately restored without knowing the old offset. Hence an event-transport schema containing only `"2024-06-01T19:30"` without specifying an offset, timezone, or UTC convention **is incomplete** for absolute points in time.

### 11.2. Do Not Manufacture an Offset from System Time

Code like:

```java
// Illustrative snippet of a dangerous intent:
// Using the current offset instead of the offset at the time of a past event.
ZoneOffset currentOffset =
    ZoneId.of("Europe/Paris").getRules()
        .getOffset(Instant.now());
```

If you take `currentOffset` and attach it to **an event with a different Instant**, the result may be wrong due to DST or local rule changes. When you already have the event's `Instant`, retrieve the offset **at that exact Instant**:

```java
// Illustrative code.
ZoneId zone = ZoneId.of("Europe/Paris");

OffsetDateTime correct =
    OffsetDateTime.ofInstant(eventInstant, zone);
```

Here `eventInstant` is the event's `Instant`, provided by the application context.

## 12. Comparison with ZonedDateTime in Production Systems

### 12.1. Storing Milestones of Past Events

For logs, transaction timestamps, and system events, `Instant` is a strong choice because it represents **a milestone independent of display region**. When returning a response to a user, convert to `OffsetDateTime` at the requested offset or `ZonedDateTime` at the user's timezone.

Example workflow:

```text
Event occurs
    |
    v
Instant (stored timestamp)
    |
    +----> client A: OffsetDateTime at +07:00
    |
    +----> client B: ZonedDateTime at Europe/Paris
    |
    +----> service C: Instant UTC for comparison/sorting
```

When using a database, verify column/driver types and timezone contracts; different SQL types and drivers behave differently. Never assume a column named `TIMESTAMP` in every database stores offsets or UTC with the same semantics.

### 12.2. Future Appointments in Local Time

For a recurring schedule "9:00 AM Paris time every Monday", **a single Instant lacks the semantics** to handle future DST changes or local recurrence. Store the schedule as `LocalDateTime`/`LocalTime` with `ZoneId` and recurrence rules, then compute concrete Instants when needed.

`OffsetDateTime` describes the resolved offset for **one specific date and time**, not a region name for reapplying DST rules across future recurrences.

### 12.3. When Business Rules Require Retaining the Original Offset

An API might want to preserve what the user sent, e.g., "local time and offset in transaction history". Immediately converting to `Instant` and discarding `OffsetDateTime` is **lossy with respect to the original representation**, even though no timeline precision is lost. If full auditing is required, consider storing **Instant** alongside the **original offset** or **ZoneId** and related metadata per requirements.

This is a **business schema** choice, not a precision limitation of `toInstant()`.

## 13. Immutability, Thread Safety, and Current Time

`Instant`, `OffsetDateTime`, and `ZoneOffset` in `java.time` are **immutable**. Conversion operations produce new values without mutating old ones.

Example:

```java
// Illustrative code.
OffsetDateTime original =
    OffsetDateTime.parse("2024-06-01T19:30+07:00");

OffsetDateTime changed =
    original.withOffsetSameInstant(ZoneOffset.UTC);

// original is still 2024-06-01T19:30+07:00.
// changed is 2024-06-01T12:30Z.
```

Because they are immutable, passing an instance across methods/threads does not by itself cause race conditions from internal object mutation. However, application logic or other objects can still hold shared mutable state.

### 13.1. Clock for Deterministic Testing

`Instant.now()` reads the system clock and changes on every run. To test conversions, use fixed timestamps or inject `Clock`:

```java
// Illustrative snippet.
Clock fixed = Clock.fixed(
    Instant.parse("2024-06-01T12:30:45Z"),
    ZoneOffset.UTC
);

Instant now = Instant.now(fixed);
// Repeatable result: 2024-06-01T12:30:45Z
```

**Do not infer from `Instant` supporting nanoseconds that the system clock has nanosecond accuracy.** Resolution and stability of the time source are separate concerns.

## 14. Exception Handling and Data Boundaries

The following cases are worth checking:

- `DateTimeParseException`: string does not match the ISO format or date-time values are invalid.
- `DateTimeException`: out-of-range offset, date-time exceeding limits when converting representations.
- `NullPointerException`: some APIs require non-null arguments yet receive `null`.
- `ArithmeticException`: converting a very large `Instant` to milliseconds or arithmetic overflowing `long`.
- `ZoneRulesException`: region rules or runtime timezone data not found.

**Do not catch all exceptions and default invalid inputs to `UTC` offset.** Doing so can shift points in time or mask configuration bugs.

A boundary strategy:

1. Check if input is missing or blank.
2. Parse `OffsetDateTime` according to the published format.
3. If an offset is missing when the API requires a timestamp, return `MISSING_OFFSET` instead of guessing.
4. Convert to `Instant` for storage/comparison.
5. When regional display is needed, use `Instant.atZone(zone)` or `OffsetDateTime.ofInstant(instant, zone)` with a valid zone policy.
6. Map technical errors to domain error codes where appropriate rather than treating `exception.getMessage()` as an API contract.

## 15. Common Mistakes

### Mistake 1 — Confusing Instant with Local Date-Time

`Instant` does not store a date/time in a user's timezone. To represent local time, supply an offset or zone.

### Mistake 2 — Thinking +07:00 Means Adding 7 Hours When Converting to UTC

The opposite is true: if local = UTC + 7 hours, then UTC = local − 7 hours. Use the API to avoid sign and date errors.

### Mistake 3 — Using withOffsetSameLocal to "Change How an Event Is Displayed"

`withOffsetSameLocal` can **change the Instant**. When an event timestamp must stay intact, use `withOffsetSameInstant`.

### Mistake 4 — Assuming OffsetDateTime Retains ZoneId

It retains an offset, not a region identifier. If you need `Europe/Paris` and DST, use `ZonedDateTime` or store `ZoneId` separately.

### Mistake 5 — Trying to Convert LocalDateTime to Instant Without an Offset

A local clock does not specify a unique point in time without an offset/zone. Do not guess the server's timezone.

### Mistake 6 — Using Today's Offset for Historical/Future Events

An offset for a `ZoneId` can change due to DST or local rules. Retrieve the offset **at the event's exact Instant**.

### Mistake 7 — Assuming Two OffsetDateTimes with the Same Instant Must Have `equals == true`

`equals` compares both local time and offset; `isEqual` or comparing `toInstant()` checks for the same timestamp.

### Mistake 8 — Converting Through Milliseconds and Assuming No Nanoseconds Are Lost

`Instant.toEpochMilli()` only preserves down to milliseconds. If higher resolution is needed, store `seconds+nanos` or an appropriate text representation.

### Mistake 9 — Confusing Epoch Seconds and Epoch Milliseconds

`Instant.ofEpochSecond(1_700_000_000)` is completely different from `Instant.ofEpochMilli(1_700_000_000)`. The system contract must specify the unit explicitly.

### Mistake 10 — Passing a Date-Time Without an Offset to OffsetDateTime.parse

`"2024-02-29T10:15"` is a local date-time, not a standard `OffsetDateTime` string with an offset. Never append `Z` arbitrarily without basis.

### Mistake 11 — Using a Fixed Offset for Appointments in a DST Region

A fixed offset lacks transition history/rules. For regional appointments, you need a `ZoneId` and a gap/overlap policy.

### Mistake 12 — Thinking LocalDateTime.atOffset Validates a Region's Offset

This method simply attaches the given offset; it **does not check** whether that offset is valid for a geographic zone. Use `ZoneRules` or strict APIs if needed.

### Mistake 13 — Assuming Every Instant Can Convert to OffsetDateTime

`Instant` has a wider range than offset local date-times; at boundaries it can throw `DateTimeException`.

### Mistake 14 — Calling OffsetDateTime.toLocalDateTime and Thinking the Instant Can Be Recovered

Dropping the offset **loses information** needed to convert back. If you need an absolute timestamp, keep `Instant` or `OffsetDateTime`.

### Mistake 15 — Writing Input Timezones/Offsets Inconsistently to a Database

Before designing the schema, decide whether the column stores an **Instant**, local date-time, or offset date-time; drivers and DBMSs can differ. Test read/write round-trips, especially around DST.

### Mistake 16 — Relying on the System Default Zone in Tests

Developer machines, CI, and production can have different timezones. For reproducible tests, use fixed `Instant`/`ZoneId`/`Clock`.

### Mistake 17 — Using compareTo Instead of isEqual to Check Same Point in Time

`OffsetDateTime.compareTo` defines a comparison order consistent with `equals` when local/offsets differ. Use `isEqual` or `toInstant().equals(...)` when only the Instant matters.

## 16. Code Review Checklist

1. Does the input represent an **Instant**, **OffsetDateTime**, **LocalDateTime**, or **ZonedDateTime**? Do variable names/signatures reflect this accurately?
2. When converting from `Instant`, is the chosen offset/`ZoneId` from a well-defined source?
3. When converting from `OffsetDateTime`, is `toInstant()` used instead of manually subtracting hour strings?
4. When converting from `LocalDateTime`, is the offset/zone **supplied per contract** rather than guessed?
5. When changing offsets, does business logic require preserving the **same Instant** or **same local clock**?
6. When using a regional `ZoneId`, is the offset retrieved **at the target date/Instant** rather than the system's current offset?
7. Are DST gaps/overlaps handled—rejected or prompted to the user—where needed?
8. Are timestamps compared via `isEqual`/`Instant` when the goal is timeline equivalence?
9. Is the original offset or `ZoneId` stored separately if business logic requires restoring the original display view?
10. Are epoch seconds/milliseconds units correct and nanosecond fractions preserved as required?
11. Are malformed formats, missing offsets, out-of-range offsets, and `DateTimeException` validated at boundaries?
12. Are cases crossing midnight, month/year ends, and negative/positive offsets tested?
13. Are conversions independent of the server's default timezone when reproducible results are required?
14. Are schema/database/API round-trips tested so offset meaning and precision are not lost?
15. Is `Clock.fixed` used when testing logic dependent on the current time?

## 17. Knowledge Self-Check

**Question 1.** What does `Instant.parse("2024-06-01T12:30:45Z").atOffset(ZoneOffset.ofHours(7))` return?

**Answer:** `2024-06-01T19:30:45+07:00`.

**Question 2.** What does `OffsetDateTime.parse("2024-06-01T19:30:45+07:00").toInstant()` return?

**Answer:** `2024-06-01T12:30:45Z`.

**Question 3.** Does `instant.atOffset(+07:00)` mutate the Instant itself?

**Answer:** No. It creates a new `OffsetDateTime` representing the same timestamp at the requested offset.

**Question 4.** How do `withOffsetSameInstant` and `withOffsetSameLocal` differ?

**Answer:** The former preserves the Instant and adjusts the local clock for the offset; the latter preserves the local clock and typically changes the Instant.

**Question 5.** Why can't `LocalDateTime` convert to a unique Instant on its own?

**Answer:** Because it lacks an offset/zone. The same local clock can take many offsets and correspond to many different Instants.

**Question 6.** Does `OffsetDateTime.ofInstant(instant, ZoneId.of("Europe/Paris"))` retain the Paris `ZoneId`?

**Answer:** No. It resolves the offset at that Instant and creates an `OffsetDateTime`. To retain the region, use `ZonedDateTime`.

**Question 7.** In Paris, why does the timestamp 12:00 UTC display different local times in January and July?

**Answer:** Because different offsets are in effect per time-zone rules (`+01:00` and `+02:00` in the historical example).

**Question 8.** Can two `OffsetDateTime` instances with different local clocks yet the same Instant have `equals == false`?

**Answer:** Yes. `equals` checks local + offset representation; `isEqual` checks same Instant.

**Question 9.** Since `Instant` supports nanoseconds, does `toEpochMilli` retain all nanoseconds?

**Answer:** No. It converts to milliseconds and can lose sub-millisecond fractions.

**Question 10.** Is `OffsetDateTime.parse("2024-02-29T10:15")` valid under the default ISO offset format?

**Answer:** No. The string lacks an offset.

**Question 11.** Is converting `Instant.MAX` to `OffsetDateTime` in UTC guaranteed to succeed?

**Answer:** No. It can throw `DateTimeException` due to local date-time range limits.

**Question 12.** Does `LocalDateTime.atOffset(ZoneOffset.ofHours(2))` verify whether +02:00 is valid for Paris on a specific date?

**Answer:** No. It attaches the specified offset; time-zone rules must be validated separately.

**Question 13.** When storing a past event and displaying it to users in multiple regions, which value should be kept as the comparison milestone?

**Answer:** `Instant` is usually appropriate because it stores an absolute milestone independent of display region.

**Question 14.** For an appointment "9 AM Paris time every Monday", does a single `OffsetDateTime` contain enough rules for future occurrences?

**Answer:** No. A regional `ZoneId` and recurrence/DST resolution rules are needed.

## 18. Current Official Java Documentation

- [Oracle Java SE 26 — Instant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html): `atOffset`, `atZone`, `getEpochSecond`, `getNano`, `toEpochMilli`, and range.
- [Oracle Java SE 26 — OffsetDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html): `ofInstant`, `toInstant`, `withOffsetSameInstant`, `withOffsetSameLocal`, `isEqual`, `equals`, and `compareTo`.
- [Oracle Java SE 26 — LocalDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/LocalDateTime.html): `atOffset`, `toInstant(ZoneOffset)`.
- [Oracle Java SE 26 — ZoneOffset](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneOffset.html): meaning of offsets and valid bounds.
- [Oracle Java SE 26 — ZoneId](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZoneId.html): region identifiers and timezone rules.
- [Oracle Java SE 26 — ZonedDateTime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html): preserving region, offset, and same Instant across zones.
- [Oracle Java SE 26 — ZoneRules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/zone/ZoneRules.html): verifying valid offsets in gaps/overlaps.

**Conclusion:** `Instant` is an **absolute point in time**; `OffsetDateTime` is **that point paired with a local time and offset**. Use `instant.atOffset(...)` or `OffsetDateTime.ofInstant(...)` to convert to an offset representation, and `offsetDateTime.toInstant()` to return to the timeline. When changing offsets, strictly distinguish `withOffsetSameInstant` (preserves the event) from `withOffsetSameLocal` (preserves the clock, typically changing the event). For geographic timezones and DST, use `ZoneId`/`ZonedDateTime` when regional rules must be preserved, rather than treating a fixed offset as full time-zone history.
